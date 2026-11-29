"""tools.mpds.mdlf: GX display lists, DS texture formats and the MDLF chunk layout (synthetic data)."""
import math
import struct

import pytest

from tools.mpds import mdlf


def gx(*commands):
    """Pack (command, [params]) pairs into a GX list, four command bytes per header word."""
    out = []
    for i in range(0, len(commands), 4):
        group = commands[i:i + 4]
        ids = [c for c, _ in group] + [0] * (4 - len(group))
        out.append(ids[0] | ids[1] << 8 | ids[2] << 16 | ids[3] << 24)
        for _, params in group:
            out += params
    return struct.pack(f"<{len(out)}I", *out)


def vtx16(x, y, z):
    q = [round(v * 4096) & 0xFFFF for v in (x, y, z)]
    return (0x23, [q[0] | q[1] << 16, q[2]])


def test_triangle_list_with_colour_and_uv():
    draw = mdlf.Draw(0)
    mdlf.run_gx(gx((0x40, [0]), (0x20, [0x001F]), (0x22, [(16 * 4) | (16 * 8) << 16]),
                   vtx16(1, 0, 0), vtx16(0, 1, 0), vtx16(0, 0, 1), (0x41, [])), draw)
    assert draw.triangles == [(0, 1, 2)]
    pos, uv, rgb, _ = draw.vertices[1]
    assert pos == (0.0, 1.0, 0.0)
    assert uv == (4.0, 8.0)
    assert rgb == (255, 0, 0)


def test_strip_winding_and_partial_vertex_commands():
    draw = mdlf.Draw(0)
    xz = (0x26, [(2 * 4096) & 0xFFFF | ((3 * 4096) & 0xFFFF) << 16])
    mdlf.run_gx(gx((0x40, [2]), vtx16(0, 0, 0), vtx16(1, 0, 0), vtx16(0, 1, 0), xz, (0x41, [])), draw)
    assert draw.triangles == [(0, 1, 2), (2, 1, 3)]
    assert draw.vertices[3][0] == (2.0, 1.0, 3.0)   # y kept from the previous vertex


def test_quad_list_and_diff():
    draw = mdlf.Draw(0)
    diff = (0x28, [8 | 0 << 10 | (-8 & 0x3FF) << 20])   # +8, 0, -8 in 1/32768 units
    mdlf.run_gx(gx((0x40, [1]), vtx16(0, 0, 0), vtx16(1, 0, 0), vtx16(1, 1, 0), diff, (0x41, [])), draw)
    assert draw.triangles == [(0, 1, 2), (0, 2, 3)]
    x, y, z = draw.vertices[3][0]
    assert x == pytest.approx(1 + 8 / 32768) and z == pytest.approx(-8 / 32768)


def test_unknown_command_is_an_error():
    with pytest.raises(ValueError, match="0x7f"):
        mdlf.run_gx(struct.pack("<I", 0x7F), mdlf.Draw(0))


def test_paletted_and_direct_textures():
    pal = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)]
    four = mdlf.Image("t", 3, 2, 1, 1 << 29, bytes([0x10]), b"")          # indices 0, 1; colour 0 transparent
    assert mdlf.decode_texels(four, pal) == bytes((0, 0, 0, 0, 255, 0, 0, 255))
    direct = mdlf.Image("d", 7, 1, 1, 0, struct.pack("<H", 0x8000 | 0x1F << 10), b"")
    assert mdlf.decode_texels(direct, []) == bytes((0, 0, 255, 255))
    a3i5 = mdlf.Image("a", 1, 1, 1, 0, bytes([7 << 5 | 2]), b"")
    assert mdlf.decode_texels(a3i5, pal) == bytes((0, 255, 0, 255))


def test_4x4_block_interpolated_mode():
    pal = [(0, 0, 0), (248, 248, 248)]
    texels = struct.pack("<I", 0b10_01_00 | 0b11 << 30)   # pixel 0 -> 0, 1 -> 1, 2 -> 2 (mean), 15 -> 3 (none)
    image = mdlf.Image("c", 5, 4, 4, 0, texels, struct.pack("<H", 1 << 14))
    out = mdlf.decode_texels(image, pal)
    assert out[0:4] == bytes((0, 0, 0, 255))
    assert out[4:8] == bytes((248, 248, 248, 255))
    assert out[8:12] == bytes((124, 124, 124, 255))
    assert out[60:64] == b"\0\0\0\0"


def chunk(tag, body):
    return tag.encode() + struct.pack("<I", len(body)) + body


def name_chunk(text):
    raw = text.encode() + b"\0"
    return chunk("NAME", raw + b"\0" * (-len(raw) % 4))


def test_parse_minimal_model():
    strb = b"m0\0a0\0Shell\0Bumper\0"
    material = struct.pack("<IHHIIHHHH", 0, 0x7FFF, 0, 0, 0x32, 0, 0xFFFF, 0, 5)
    slot = struct.pack("<IHH3i3i3iHH", 3, 0, 0xF, 0, 0, 0, 0, 0, 0, 4096, 4096, 4096, 0, 6)
    dl = gx((0x40, [0]), vtx16(1, 0, 0), vtx16(0, 1, 0), vtx16(0, 0, 1), (0x41, []))
    mesh = struct.pack("<7i", 2 * 4096, 3 * 4096, 4096, 0, 0, 0, 0) + struct.pack("<HH", 1, len(dl))
    mesh += struct.pack("<HHHH", 0, 0, 0, len(dl) // 4) + dl
    obj = struct.pack("<HHII", 2, 0xFFFF, 0x23, 12) + struct.pack("<3i", 4096 * 10, 0, 0)
    obj += struct.pack("<3i", 0, 16384, 0) + struct.pack("<3i", 4096, 4096, 4096) + chunk("MESH", mesh)
    image = name_chunk("Shell") + struct.pack("<IHHIIII", 3, 2, 1, 0, 1, 0, 0) + b"\x10" + b"\0\0\0"
    palette = name_chunk("Shell") + struct.pack("<II", 4, 0) + struct.pack("<2H", 0, 0x1F)
    texo = b"\0" * 8 + name_chunk("Shell") + name_chunk("Shell")
    texs = struct.pack("<4H", 1, 1, 1, 0) + chunk("IMGO", image) + chunk("PLTO", palette) + chunk("TEXO", texo)
    body = bytes(0x28) + struct.pack("<4H", 1, 1, 1, 0) + material + slot
    body += chunk("OBJO", obj) + chunk("STRB", strb) + chunk("TEXS", texs)

    model = mdlf.parse(body)
    assert [o.name for o in model.objects] == ["Bumper"]
    assert model.materials[0].diffuse == (255, 255, 255)
    assert model.slots[0].texture_name == "Shell" and model.slots[0].repeat == (True, True)
    texture = model.texture_for(0)
    assert texture.palette == [(0, 0, 0), (255, 0, 0)]
    assert texture.rgba()[4:8] == bytes((255, 0, 0, 255))
    draw = model.objects[0].draws[0]
    assert draw.vertices[0][0] == (2.0, 0.0, 0.0)        # mesh header scales x by 2
    assert draw.vertices[1][0] == (0.0, 3.0, 0.0)        # and y by 3
    apply = mdlf.world_transform(model, 0)                # rotate 90 degrees about y, then move +10 in x
    x, y, z = apply((2.0, 0.0, 0.0))
    assert (x, y, z) == pytest.approx((10.0, 0.0, -2.0), abs=1e-9)
    assert mdlf.ROTATION_UNIT * 65536 == pytest.approx(2 * math.pi)
