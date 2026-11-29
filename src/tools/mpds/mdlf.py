"""Parse Hudson's MDLF model format (Mario Party DS) into triangles, materials and RGBA textures.

Nothing public documents this format; the layout below was worked out from bmap_05 (Bowser's Pinball
Machine) on 2026-11-28. All values are little-endian; fx32 = s32 / 4096.

MDLF (the body of the "MDLF" chunk inside an HBDF container, tools.lib.mpds.hbdf_chunks):
  +0x00  6 x fx32   bounding box (two corners; meaning of the first word still unclear)
  +0x18  4 x fx32   more box values
  +0x28  u16 objects, u16 materials, u16 texture slots, u16 0
  +0x30  materials x 0x18:   u32 name (STRB offset), u16 diffuse BGR555, u16 ambient, u32 specular/emission,
                             u32 polygon attr, u16 texture slot (0xFFFF = none), u16 0xFFFF, u16 0, u16 flags
  then   texture slots x 0x30: u32 name, u16 0, u16 param (bits 0-3: repeat S, repeat T, flip S, flip T),
                             3 x fx32 translate, 3 x s32 rotate, 3 x fx32 scale (UV transform), u16 0,
                             u16 texture name (STRB offset; matches a TEXO image name)
  then   chunks: OBJO x objects, STRB, TEXS
OBJO:  u16 kind (2 = has a mesh), u16 parent (0xFFFF = root), u32 flags, u32 name, 3 x fx32 translate,
       3 x s32 rotate, 3 x fx32 scale, then child chunks (MESH)
MESH:  3 x fx32, u32, 3 x fx32 (bounds), u16 draws, u16 display-list bytes,
       draws x (u16 material, u16 0, u16 word offset, u16 word count), then the packed NDS GX display list
STRB:  NUL-terminated strings
TEXS:  u16 images, u16 palettes, u16 textures, u16 0, then IMGO / PLTO / TEXO chunks, each starting with a
       NAME chunk ("NAME", u32 size, padded string)
IMGO:  NAME, u32 format (DS: 1 A3I5, 2 4-colour, 3 16-colour, 4 256-colour, 5 4x4, 6 A5I3, 7 direct),
       u16 width, u16 height, u32 DS TEXIMAGE_PARAM (bit 29: colour 0 transparent), u32 data bytes,
       u32 extra bytes (4x4 palette-index data, follows the texels), u32 0, texels[, extra]
PLTO:  NAME, u32 bytes, u32 0, BGR555 colours
TEXO:  u32 0, u32 0, NAME image, NAME palette
"""
import math
import struct
from dataclasses import dataclass, field

FX = 4096.0


def _cstr(buf, offset):
    end = buf.index(b"\0", offset)
    return buf[offset:end].decode("latin1")


def bgr555(value):
    return ((value & 0x1F) * 255 // 31, (value >> 5 & 0x1F) * 255 // 31, (value >> 10 & 0x1F) * 255 // 31)


def _chunks(buf, pos, end):
    """(tag, body_start, body_end) for consecutive tag/size chunks in buf[pos:end]."""
    out = []
    while pos + 8 <= end:
        tag = buf[pos:pos + 4].decode("latin1")
        size = struct.unpack_from("<I", buf, pos + 4)[0]
        out.append((tag, pos + 8, pos + 8 + size))
        pos += 8 + size
    return out


# ---------------------------------------------------------------- textures

@dataclass
class Image:
    name: str
    format: int
    width: int
    height: int
    param: int
    texels: bytes
    extra: bytes

    @property
    def transparent0(self):
        return bool(self.param >> 29 & 1)


@dataclass
class Texture:
    name: str
    image: Image
    palette: list = None          # list of (r, g, b)

    def rgba(self):
        """Width * height RGBA bytes (top row first)."""
        return decode_texels(self.image, self.palette or [])


def decode_texels(image, palette):
    w, h, data, fmt = image.width, image.height, image.texels, image.format
    out = bytearray(w * h * 4)

    def put(i, rgb, a):
        out[4 * i:4 * i + 4] = bytes((*rgb, a))

    def pal(i):
        return palette[i] if i < len(palette) else (255, 0, 255)

    t0 = image.transparent0
    if fmt in (2, 3, 4):
        bits = {2: 2, 3: 4, 4: 8}[fmt]
        per = 8 // bits
        for i in range(w * h):
            index = data[i // per] >> (bits * (i % per)) & ((1 << bits) - 1)
            put(i, pal(index), 0 if (t0 and index == 0) else 255)
    elif fmt in (1, 6):
        for i in range(w * h):
            v = data[i]
            if fmt == 1:
                index, alpha = v & 0x1F, (v >> 5) * 255 // 7
            else:
                index, alpha = v & 0x07, (v >> 3) * 255 // 31
            put(i, pal(index), alpha)
    elif fmt == 7:
        for i in range(w * h):
            v = struct.unpack_from("<H", data, 2 * i)[0]
            put(i, bgr555(v), 255 if v & 0x8000 else 0)
    elif fmt == 5:
        _decode_4x4(image, palette, out)
    else:
        raise ValueError(f"texture {image.name}: unknown format {fmt}")
    return bytes(out)


def _decode_4x4(image, palette, out):
    w, h, data, extra = image.width, image.height, image.texels, image.extra
    for block in range(w * h // 16):
        bx, by = block % (w // 4), block // (w // 4)
        word = struct.unpack_from("<I", data, 4 * block)[0]
        info = struct.unpack_from("<H", extra, 2 * block)[0]
        base, mode = (info & 0x3FFF) * 2, info >> 14

        def c(i):
            return palette[base + i] if base + i < len(palette) else (255, 0, 255)

        colours = [c(0), c(1)]
        if mode == 0:
            colours += [c(2), None]
        elif mode == 1:
            colours += [tuple((a + b) // 2 for a, b in zip(colours[0], colours[1])), None]
        elif mode == 2:
            colours += [c(2), c(3)]
        else:
            colours += [tuple((5 * a + 3 * b) // 8 for a, b in zip(colours[0], colours[1])),
                        tuple((3 * a + 5 * b) // 8 for a, b in zip(colours[0], colours[1]))]
        for p in range(16):
            px, py = bx * 4 + p % 4, by * 4 + p // 4
            colour = colours[word >> (2 * p) & 3]
            i = 4 * (py * w + px)
            out[i:i + 4] = bytes((*colour, 255)) if colour else b"\0\0\0\0"


# ---------------------------------------------------------------- model structure

@dataclass
class Material:
    name: str
    diffuse: tuple
    ambient: tuple
    polygon_attr: int
    slot: int                      # texture slot, or None


@dataclass
class TextureSlot:
    name: str
    param: int                     # bits 0-3 repeat S/T, flip S/T
    texture_name: str
    uv_translate: tuple
    uv_scale: tuple

    @property
    def repeat(self):
        return bool(self.param & 1), bool(self.param & 2)

    @property
    def flip(self):
        return bool(self.param & 4), bool(self.param & 8)


@dataclass
class Draw:
    material: int
    vertices: list = field(default_factory=list)   # (pos xyz, uv st in texels, rgb, normal or None)
    triangles: list = field(default_factory=list)  # (i, j, k) into vertices
    restores: set = field(default_factory=set)     # MTX_RESTORE indices seen (skinning; unhandled)


@dataclass
class Object:
    name: str
    kind: int
    parent: int
    flags: int
    translate: tuple
    rotate: tuple                  # raw s32, 65536 = 360 degrees (ROTATION_UNIT)
    scale: tuple
    draws: list = field(default_factory=list)


@dataclass
class Model:
    box: tuple
    materials: list
    slots: list
    objects: list
    textures: dict                 # texture (image) name -> Texture

    def texture_for(self, material_index):
        material = self.materials[material_index]
        if material.slot is None or material.slot >= len(self.slots):
            return None
        return self.textures.get(self.slots[material.slot].texture_name)


def _name_chunk(buf, pos):
    tag, start, end = _chunks(buf, pos, pos + 8 + struct.unpack_from("<I", buf, pos + 4)[0])[0]
    if tag != "NAME":
        raise ValueError(f"expected NAME at {pos:#x}, found {tag!r}")
    return _cstr(buf, start), end


def _parse_texs(buf, start, end):
    images, palettes, textures = {}, {}, {}
    for tag, s, e in _chunks(buf, start + 8, end):
        if tag == "TEXO":
            image_name, p2 = _name_chunk(buf, s + 8)
            textures[image_name] = _name_chunk(buf, p2)[0] if p2 < e else None   # direct colour: no palette
            continue
        name, pos = _name_chunk(buf, s)
        if tag == "IMGO":
            fmt, w, h, param, size, extra = struct.unpack_from("<IHHIII", buf, pos)
            texels = buf[pos + 24:pos + 24 + size]
            images[name] = Image(name, fmt, w, h, param, texels, buf[pos + 24 + size:pos + 24 + size + extra])
        elif tag == "PLTO":
            size = struct.unpack_from("<I", buf, pos)[0]
            palettes[name] = [bgr555(v) for v in struct.unpack_from(f"<{size // 2}H", buf, pos + 8)]
    out = {}
    for image_name, image in images.items():
        out[image_name] = Texture(image_name, image, palettes.get(textures.get(image_name, image_name)))
    return out


def parse(mdlf):
    """Parse an MDLF chunk body into a Model."""
    n_obj, n_mat, n_slot = struct.unpack_from("<3H", mdlf, 0x28)
    pos = 0x30
    mat_raw = []
    for _ in range(n_mat):
        mat_raw.append(struct.unpack_from("<IHHIIHHHH", mdlf, pos))
        pos += 0x18
    slot_raw = []
    for _ in range(n_slot):
        slot_raw.append(struct.unpack_from("<IHH3i3i3iHH", mdlf, pos))
        pos += 0x30
    chunks = _chunks(mdlf, pos, len(mdlf))
    strb = next(mdlf[s:e] for t, s, e in chunks if t == "STRB")
    textures = next((_parse_texs(mdlf, s, e) for t, s, e in chunks if t == "TEXS"), {})

    materials = [Material(_cstr(strb, r[0]), bgr555(r[1]), bgr555(r[2]), r[4], None if r[5] == 0xFFFF else r[5])
                 for r in mat_raw]
    slots = [TextureSlot(_cstr(strb, r[0]), r[2], _cstr(strb, r[13]), tuple(v / FX for v in r[3:6]),
                         tuple(v / FX for v in r[9:12])) for r in slot_raw]
    objects = []
    for tag, s, e in chunks:
        if tag != "OBJO":
            continue
        kind, parent, flags, name = struct.unpack_from("<HHII", mdlf, s)
        t = struct.unpack_from("<3i", mdlf, s + 12)
        r = struct.unpack_from("<3i", mdlf, s + 24)
        sc = struct.unpack_from("<3i", mdlf, s + 36)
        obj = Object(_cstr(strb, name), kind, -1 if parent == 0xFFFF else parent, flags,
                     tuple(v / FX for v in t), r, tuple(v / FX for v in sc))
        for ctag, cs, ce in _chunks(mdlf, s + 48, e):
            if ctag == "MESH":
                obj.draws += parse_mesh(mdlf[cs:ce])
        objects.append(obj)
    box = tuple(v / FX for v in struct.unpack_from("<10i", mdlf, 0))
    return Model(box, materials, slots, objects, textures)


def parse_mesh(mesh):
    """Draws of a MESH chunk. The GX list's vertices are normalised (|v| <= 5.625); the header's first three
    fx32 values scale them per axis back to model units. The next four are a bounding sphere (centre, radius)."""
    scale = tuple(v / FX for v in struct.unpack_from("<3i", mesh, 0))
    count, dl_bytes = struct.unpack_from("<HH", mesh, 0x1C)
    table = [struct.unpack_from("<HHHH", mesh, 0x20 + 8 * i) for i in range(count)]
    dl = mesh[0x20 + 8 * count:0x20 + 8 * count + dl_bytes]
    draws = []
    for material, _, offset, words in table:
        draw = Draw(material)
        run_gx(dl[4 * offset:4 * (offset + words)], draw)
        draw.vertices = [(tuple(p[k] * scale[k] for k in range(3)), uv, rgb, n) for p, uv, rgb, n in draw.vertices]
        draws.append(draw)
    return draws


# ---------------------------------------------------------------- GX display lists

PARAMS = {0x00: 0, 0x10: 1, 0x11: 0, 0x12: 1, 0x13: 1, 0x14: 1, 0x15: 0, 0x16: 16, 0x17: 12, 0x18: 16,
          0x19: 12, 0x1A: 9, 0x1B: 3, 0x1C: 3, 0x20: 1, 0x21: 1, 0x22: 1, 0x23: 2, 0x24: 1, 0x25: 1,
          0x26: 1, 0x27: 1, 0x28: 1, 0x29: 1, 0x2A: 1, 0x2B: 1, 0x30: 1, 0x31: 1, 0x32: 1, 0x33: 1,
          0x34: 32, 0x40: 1, 0x41: 0, 0x50: 1, 0x60: 1, 0x70: 3, 0x71: 2, 0x72: 1}


def _s(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def run_gx(dl, draw):
    """Decode a packed GX command list, appending vertices and triangles to `draw`."""
    words = struct.unpack(f"<{len(dl) // 4}I", dl[:len(dl) // 4 * 4])
    pos = [0.0, 0.0, 0.0]
    uv, colour, normal = (0.0, 0.0), (255, 255, 255), None
    prim, strip = None, []
    i = 0

    def emit():
        draw.vertices.append((tuple(pos), uv, colour, normal))
        strip.append(len(draw.vertices) - 1)
        n = len(strip)
        if prim == 0 and n % 3 == 0:
            draw.triangles.append(tuple(strip[-3:]))
        elif prim == 1 and n % 4 == 0:
            a, b, c, d = strip[-4:]
            draw.triangles += [(a, b, c), (a, c, d)]
        elif prim == 2 and n >= 3:
            a, b, c = strip[-3:]
            draw.triangles.append((a, b, c) if n % 2 else (b, a, c))
        elif prim == 3 and n >= 4 and n % 2 == 0:
            a, b, c, d = strip[-4:]
            draw.triangles += [(a, b, d), (a, d, c)]

    while i < len(words):
        commands = [words[i] >> (8 * k) & 0xFF for k in range(4)]
        i += 1
        for cmd in commands:
            if cmd not in PARAMS:
                raise ValueError(f"unknown GX command {cmd:#x} at word {i - 1}")
            n = PARAMS[cmd]
            args = words[i:i + n]
            i += n
            if cmd == 0x40:
                prim, strip = args[0] & 3, []
            elif cmd == 0x41:
                prim = None
            elif cmd == 0x20:
                colour = bgr555(args[0])
            elif cmd == 0x21:
                normal = tuple(_s(args[0] >> s, 10) / 512 for s in (0, 10, 20))
            elif cmd == 0x22:
                uv = (_s(args[0], 16) / 16, _s(args[0] >> 16, 16) / 16)
            elif cmd == 0x23:
                pos = [_s(args[0], 16) / FX, _s(args[0] >> 16, 16) / FX, _s(args[1], 16) / FX]
                emit()
            elif cmd == 0x24:
                pos = [_s(args[0] >> s, 10) / 64 for s in (0, 10, 20)]
                emit()
            elif cmd in (0x25, 0x26, 0x27):
                a, b = _s(args[0], 16) / FX, _s(args[0] >> 16, 16) / FX
                if cmd == 0x25:
                    pos[0], pos[1] = a, b
                elif cmd == 0x26:
                    pos[0], pos[2] = a, b
                else:
                    pos[1], pos[2] = a, b
                emit()
            elif cmd == 0x28:
                for k, s in enumerate((0, 10, 20)):
                    pos[k] += _s(args[0] >> s, 10) / FX / 8
                emit()
            elif cmd == 0x14:
                draw.restores.add(args[0] & 0x1F)


# ---------------------------------------------------------------- transforms

def _rotation(rx, ry, rz, unit):
    """3x3 rotation for XYZ Euler angles (raw values times `unit` radians), applied X then Y then Z."""
    cx, sx = math.cos(rx * unit), math.sin(rx * unit)
    cy, sy = math.cos(ry * unit), math.sin(ry * unit)
    cz, sz = math.cos(rz * unit), math.sin(rz * unit)
    mx = ((1, 0, 0), (0, cx, -sx), (0, sx, cx))
    my = ((cy, 0, sy), (0, 1, 0), (-sy, 0, cy))
    mz = ((cz, -sz, 0), (sz, cz, 0), (0, 0, 1))

    def mul(a, b):
        return tuple(tuple(sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)) for r in range(3))
    return mul(mz, mul(my, mx))


ROTATION_UNIT = 2 * math.pi / 65536   # 65536 = a full turn (bmap_05's side spotlights: +-2730 = +-15 degrees)


def world_transform(model, index):
    """Function mapping a local point of object `index` to model space (parents applied)."""
    chain = []
    while index >= 0:
        chain.append(model.objects[index])
        index = model.objects[index].parent
    mats = [(o.scale, _rotation(*o.rotate, ROTATION_UNIT), o.translate) for o in chain]

    def apply(p):
        x = list(p)
        for scale, rot, trans in mats:
            x = [x[k] * scale[k] for k in range(3)]
            x = [sum(rot[r][k] * x[k] for k in range(3)) + trans[r] for r in range(3)]
        return tuple(x)
    return apply
