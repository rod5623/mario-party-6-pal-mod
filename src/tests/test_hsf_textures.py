"""tools.lib.hsf_textures on a small hand-built HSF (no game files)."""
import struct

import pytest

from tools.lib import hsf_textures as tx
from tools.lib import mpdata
from tools.lib.hsf_build import SECTIONS

pytest.importorskip("PIL")

RED565 = 0xF800
RED5A3 = 0xFC00
HALF5A3 = 0x3F00    # alpha 3 of 7
SYMBOLS = struct.pack(">2I", 11, 22)


def model(bitmaps, palettes=()):
    """An HSF with only bitmap, palette and symbol sections. bitmaps: (format, pixSize, w, h, palette, data);
    palettes: raw entry bytes."""
    out = bytearray(0xB0)
    out[:8] = b"HSFV037\0"
    sections = {"bitmap": (len(out), len(bitmaps))}
    data_base = len(out) + 32 * len(bitmaps)
    headers, body = bytearray(), bytearray()
    for k, (fmt, pix, w, h, pal, data) in enumerate(bitmaps):
        body += b"\0" * (-(data_base + len(body)) % 32)
        headers += tx.BITMAP.pack(k, 0, fmt, pix, w, h, 0, 0, pal, 0, len(body))
        body += data
    out += headers + body
    out += b"\0" * (-len(out) % 4)
    sections["palette"] = (len(out), len(palettes))
    headers, body = bytearray(), bytearray()
    for k, data in enumerate(palettes):
        headers += tx.PALETTE.pack(100 + k, 3, len(data) // 2, len(body))
        body += data
    out += headers + body
    out += b"\0" * (-len(out) % 4)
    sections["symbol"] = (len(out), 2)
    out += SYMBOLS
    for k, name in enumerate(SECTIONS):
        struct.pack_into(">II", out, 8 + 8 * k, *sections.get(name, (0, 0)))
    return bytes(out)


def sample():
    return model(
        [(tx.RGB565, 16, 8, 8, -1, struct.pack(">H", RED565) * 64),
         (tx.CI_RGB565, 4, 8, 8, 0, bytes(32)),
         (tx.RGB5A3, 16, 8, 8, -1, struct.pack(">H", HALF5A3) * 64),
         (tx.CI_RGB5A3, 8, 8, 8, 1, bytes(64))],
        [struct.pack(">H", RED565) * 16, struct.pack(">H", HALF5A3) * 16])


def headers(blob):
    off, n = struct.unpack_from(">II", blob, 8 + 8 * SECTIONS.index("bitmap"))
    return [tx.BITMAP.unpack_from(blob, off + 32 * k) for k in range(n)], off + 32 * n


def test_opaque_textures_become_cmpr_and_partial_alpha_stays():
    out = tx.compress(sample())
    fields, base = headers(out)
    assert [f[2] for f in fields] == [tx.CMPR, tx.CMPR, tx.RGB5A3, tx.CI_RGB5A3]
    assert all((base + f[10]) % 32 == 0 for f in fields)
    for f in fields[:2]:
        assert (f[3], f[8]) == (4, -1)
        data = out[base + f[10]:base + f[10] + 32]
        assert mpdata.decode_cmpr(data, 8, 8).getpixel((3, 5)) == (255, 0, 0, 255)


def test_only_the_used_palette_is_kept_and_later_sections_move_whole():
    blob = sample()
    out = tx.compress(blob)
    assert len(out) < len(blob)
    bitmaps, palettes = tx.read_textures(out)
    assert len(palettes) == 1 and bitmaps[3][2] == 0
    assert palettes[0][1] == struct.pack(">H", HALF5A3) * 16
    assert bitmaps[2][1].startswith(struct.pack(">H", HALF5A3) * 64)
    symbols = struct.unpack_from(">I", out, 8 + 8 * SECTIONS.index("symbol"))[0]
    assert out[symbols:symbols + len(SYMBOLS)] == SYMBOLS
    old = struct.unpack_from(">I", blob, 8 + 8 * SECTIONS.index("symbol"))[0]
    assert (symbols - old) % 32 == 0


def test_a_second_pass_changes_nothing():
    out = tx.compress(sample())
    assert tx.compress(out) == out


def test_opaque_rgb5a3_converts():
    out = tx.compress(model([(tx.RGB5A3, 16, 8, 8, -1, struct.pack(">H", RED5A3) * 64)]))
    assert headers(out)[0][0][2] == tx.CMPR


def test_c4_pixels_are_high_nibble_first():
    indices = tx.decode_indices(bytes([0x12]) + bytes(31), 8, 8, 4)
    assert indices[:3] == [1, 2, 0]
