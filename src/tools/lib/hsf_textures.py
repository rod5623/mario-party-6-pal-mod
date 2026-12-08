"""Shrink an HSF V037 model's textures to CMPR (4 bits per pixel), in place of 16-bit and palette textures.

compress(blob) converts RGB565 and CI-RGB565 textures, and RGB5A3 and CI-RGB5A3 textures whose every pixel is
fully opaque or fully clear (CMPR has 1-bit alpha). Partial alpha, intensity formats, CMPR and sides that are not
multiples of 8 are kept. The bitmap and palette sections are rebuilt, unused palettes dropped, and the sections
after them moved; everything else is copied byte for byte. Pointers into bitmaps and palettes are indices, and
motion data is relative to its own section (src/game/hsfload.c), so moving those sections breaks nothing.
A model with nothing to convert is returned unchanged, so a second pass does nothing.

halve(blob, side) then halves each CMPR and RGB5A3 texture whose longer side is at least `side`. It is not
repeatable: apply it once, to a freshly converted model.
"""
import struct

from tools.lib import mpdata
from tools.lib.hsf_build import SECTIONS

RGB565, RGB5A3, CMPR, CI_RGB565, CI_RGB5A3 = 4, 5, 7, 9, 10
BITMAP = struct.Struct(">IIBBhhhIiII")    # name, maxLod, format, pixSize, w, h, palSize, tint, palette, unused, data
PALETTE = struct.Struct(">IiII")          # name, unused, entries, data offset (after the headers)
OBJECT_SIZE = 0x144
MESH_OBJECT = 2


def decode_indices(data, w, h, bits):
    """The palette indices of a C4 (8x8 tiles) or C8 (8x4 tiles) texture, row by row."""
    out = [0] * (w * h)
    tile_h = 8 if bits == 4 else 4
    pos = 0
    for ty in range(0, h, tile_h):
        for tx in range(0, w, 8):
            for y in range(tile_h):
                for x in range(8):
                    if bits == 4:
                        value = data[pos // 2] >> (4 if pos % 2 == 0 else 0) & 15
                    else:
                        value = data[pos]
                    pos += 1
                    out[(ty + y) * w + tx + x] = value
    return out


def decode_ci(data, palette, w, h, bits, palette_format):
    """A C4 or C8 texture as an RGBA image. palette: the raw big-endian entries; palette_format: CI_RGB565 or
    CI_RGB5A3."""
    from PIL import Image
    values = struct.unpack(f">{len(palette) // 2}H", palette)
    if palette_format == CI_RGB565:
        colours = [mpdata._rgb565(v) + (255,) for v in values]
    else:
        colours = [mpdata._rgb5a3(v) for v in values]
    img = Image.new("RGBA", (w, h))
    img.putdata([colours[i] for i in decode_indices(data, w, h, bits)])
    return img


def decode_bitmap(fmt, pix, w, h, data, palette):
    """The RGBA image of a texture compress() can convert, else None."""
    if w % 8 or h % 8:
        return None
    if fmt == RGB565:
        return mpdata.decode_rgb565(data, w, h)
    if fmt == RGB5A3:
        img = mpdata.decode_rgb5a3(data, w, h)
    elif fmt in (CI_RGB565, CI_RGB5A3):
        img = decode_ci(data, palette, w, h, 4 if pix < 8 else 8, fmt)
    else:
        return None
    return img if set(img.getchannel("A").tobytes()) <= {0, 255} else None


def _sections(blob):
    if blob[:8] != b"HSFV037\0":
        raise ValueError(f"not an HSF V037 model: {bytes(blob[:8])!r}")
    return {name: struct.unpack_from(">II", blob, 8 + 8 * k) for k, name in enumerate(SECTIONS)}


def read_textures(blob):
    """[(bitmap header fields, data bytes, palette index)] and [(palette header fields, data bytes)]. A bitmap's
    data runs to the next bitmap's data (or the end of the section), so it can include padding."""
    head = _sections(blob)
    pal_off, pal_n = head["palette"]
    palettes = []
    pal_base = pal_off + PALETTE.size * pal_n
    for k in range(pal_n):
        fields = PALETTE.unpack_from(blob, pal_off + PALETTE.size * k)
        start = pal_base + fields[3]
        palettes.append((fields, bytes(blob[start:start + 2 * fields[2]])))

    bmp_off, bmp_n = head["bitmap"]
    base = bmp_off + BITMAP.size * bmp_n
    fields = [BITMAP.unpack_from(blob, bmp_off + BITMAP.size * k) for k in range(bmp_n)]
    end = pal_off if pal_n else _region_end(head, len(blob))
    starts = sorted({base + f[10] for f in fields}) + [end]
    bitmaps = []
    for f in fields:
        start = base + f[10]
        bitmaps.append((f, bytes(blob[start:starts[starts.index(start) + 1]]), f[8]))
    return bitmaps, palettes


def _region_end(head, size):
    """Where the first section after the bitmaps and palettes starts."""
    bmp_off = head["bitmap"][0]
    later = [off for name, (off, count) in head.items() if count and off > bmp_off and name != "palette"]
    return min(later, default=size)


def _check_object_pointers(blob, head, moved_from):
    """Mesh objects hold two file offsets (vtxtop, normtop); neither may point into data that moves."""
    off, count = head["object"]
    for k in range(count):
        o = off + OBJECT_SIZE * k
        if struct.unpack_from(">I", blob, o + 4)[0] != MESH_OBJECT:
            continue
        for pointer in struct.unpack_from(">II", blob, o + 0x134):
            if pointer != 0xFFFFFFFF and pointer >= moved_from:
                raise ValueError(f"object {k} points at {pointer:#x}, inside data that would move")


def compress(blob):
    """`blob` with its convertible textures as CMPR."""
    head = _sections(blob)
    bmp_off, bmp_n = head["bitmap"]
    pal_off, pal_n = head["palette"]
    if not bmp_n:
        return bytes(blob)
    if pal_n and pal_off < bmp_off:
        raise ValueError("palette section before the bitmap section")
    bitmaps, palettes = read_textures(blob)

    converted = {}
    for k, (f, data, pal) in enumerate(bitmaps):
        _, max_lod, fmt, pix, w, h = f[:6]
        if max_lod > 1:
            raise ValueError(f"bitmap {k} has mipmaps (maxLod {max_lod})")
        image = decode_bitmap(fmt, pix, w, h, data, palettes[pal][1] if 0 <= pal < len(palettes) else b"")
        if image is not None:
            converted[k] = (CMPR, w, h, mpdata.encode_cmpr(image))
    return _rebuild(blob, head, bitmaps, palettes, converted)


def halve(blob, side=128):
    """`blob` with its large CMPR and RGB5A3 textures at half the width and height."""
    from PIL import Image
    head = _sections(blob)
    if not head["bitmap"][1]:
        return bytes(blob)
    bitmaps, palettes = read_textures(blob)
    converted = {}
    for k, (f, data, _) in enumerate(bitmaps):
        _, _, fmt, _, w, h = f[:6]
        if max(w, h) < side or w % 16 or h % 16 or fmt not in (CMPR, RGB5A3):
            continue
        size = (w // 2, h // 2)
        if fmt == CMPR:
            image = mpdata.decode_cmpr(data[:w * h // 2], w, h).resize(size, Image.LANCZOS)
            converted[k] = (CMPR, *size, mpdata.encode_cmpr(image))
        else:
            image = mpdata.decode_rgb5a3(data[:w * h * 2], w, h).resize(size, Image.LANCZOS)
            converted[k] = (RGB5A3, *size, mpdata.encode_rgb5a3(image))
    return _rebuild(blob, head, bitmaps, palettes, converted)


def _rebuild(blob, head, bitmaps, palettes, converted):
    """`blob` with the bitmaps in `converted` ({index: (format, width, height, data)}) replaced."""
    bmp_off, bmp_n = head["bitmap"]
    pal_off, pal_n = head["palette"]
    if not converted:
        return bytes(blob)

    region_end = _region_end(head, len(blob))
    _check_object_pointers(blob, head, bmp_off)

    kept = sorted({pal for k, (_, _, pal) in enumerate(bitmaps) if k not in converted and pal >= 0})
    new_index = {old: new for new, old in enumerate(kept)}

    headers, body, placed = bytearray(), bytearray(), {}
    data_base = bmp_off + BITMAP.size * bmp_n
    for k, (f, data, pal) in enumerate(bitmaps):
        f = list(f)
        key = (f[10], k in converted, converted.get(k))     # bitmaps that shared data still do
        if k in converted:
            fmt, f[4], f[5], data = converted[k]
            f[2] = fmt
            if fmt == CMPR:
                f[3] = 4
            f[6], f[8] = 0, -1
        elif pal >= 0:
            f[8] = new_index[pal]
        if key not in placed:
            body += b"\0" * (-(data_base + len(body)) % 32)
            placed[key] = len(body)
            body += data
        f[10] = placed[key]
        headers += BITMAP.pack(*f)

    region = headers + body
    region += b"\0" * (-(bmp_off + len(region)) % 4)
    new_pal_off = bmp_off + len(region)
    pal_headers, pal_body = bytearray(), bytearray()
    for old in kept:
        (name, unused, entries, _), data = palettes[old]
        pal_body += b"\0" * (-len(pal_body) % 32)
        pal_headers += PALETTE.pack(name, unused, entries, len(pal_body))
        pal_body += data
    region += pal_headers + pal_body
    # later sections keep their alignment
    region += b"\0" * ((region_end - bmp_off - len(region)) % 32)
    delta = bmp_off + len(region) - region_end

    out = bytearray(blob[:bmp_off]) + region + blob[region_end:]
    for k, name in enumerate(SECTIONS):
        off, count = head[name]
        if name == "palette":
            off, count = new_pal_off, len(kept)
        elif off >= region_end:
            off += delta
        struct.pack_into(">II", out, 8 + 8 * k, off, count)
    return bytes(out)
