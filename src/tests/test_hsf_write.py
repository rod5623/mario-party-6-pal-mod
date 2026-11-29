"""tools.lib.hsf_write (write and read back), tools.mpds.textures and tools.mpds.board_hsf (synthetic data)."""
import struct

import pytest
from PIL import Image

from tools.lib import hsf_write
from tools.lib.hsf_build import SECTIONS
from tools.mpds import board_hsf, mdlf, textures


def checker(size=8, alpha=255):
    img = Image.new("RGBA", (size, size))
    img.putdata([((255, 0, 0, alpha) if (x + y) % 2 else (0, 0, 255, alpha)) for y in range(size) for x in range(size)])
    return img


def quad(material=0):
    mesh = hsf_write.Mesh(positions=[(0, 0, 0), (10, 0, 0), (10, 0, 10), (0, 0, 10)],
                          colours=[(255, 255, 255, 255), (128, 64, 32, 255)],
                          uvs=[(0, 0), (1, 0), (1, 1), (0, 1)],
                          triangles=[(material, (0, 0, 0), (1, 1, 1), (2, 0, 2)),
                                     (material, (0, 0, 0), (2, 0, 2), (3, 1, 3))])
    return mesh


def build():
    textures_ = [hsf_write.Texture("opaque", checker()), hsf_write.Texture("glass", checker(alpha=128), False, True)]
    materials = [hsf_write.Material("a", 0), hsf_write.Material("b", 1, translucent=True),
                 hsf_write.Material("plain", None, colour=(10, 20, 30), vertex_colours=False)]
    nodes = [hsf_write.Node("root"), hsf_write.Node("floor", 0, translate=(5, 0, 0), mesh=quad(0)),
             hsf_write.Node("pane", 0, mesh=quad(1)), hsf_write.Node("marker", 1)]
    return hsf_write.write(nodes, materials, textures_)


def test_round_trip_structure():
    blob = build()
    assert blob[:8] == b"HSFV037\0"
    model = hsf_write.read(blob)
    assert [o["name"] for o in model["objects"]] == ["root", "floor", "pane", "marker"]
    assert model["objects"][0]["children"] == [1, 2]
    assert model["objects"][1]["children"] == [3]
    assert model["objects"][1]["transform"][:3] == (5.0, 0.0, 0.0)
    floor = model["objects"][1]["triangles"]
    assert len(floor) == 2 and floor[0][0] == 0
    (p, col, st) = floor[0][1][1]
    assert p == (10.0, 0.0, 0.0) and col == (128, 64, 32, 255) and st == (1.0, 0.0)


def test_materials_attributes_and_bitmaps():
    model = hsf_write.read(build())
    a, b, plain = model["materials"]
    assert (a["vtx_mode"], a["pass"], a["bitmap"], a["wrap"]) == (5, 0, 0, (1, 1))
    assert (b["pass"], b["bitmap"], b["wrap"]) == (1, 1, (0, 1))
    assert (plain["vtx_mode"], plain["bitmap"]) == (1, None)
    formats = [bm["format"] for bm in model["bitmaps"]]
    assert formats == [hsf_write.FMT_CMPR, hsf_write.FMT_RGB5A3]


def test_buffer_data_is_32_byte_aligned():
    blob = build()
    head = {n: struct.unpack_from(">II", blob, 8 + 8 * k) for k, n in enumerate(SECTIONS)}
    for section in ("vertex", "normal", "st", "color"):
        offset, count = head[section]
        for k in range(count):
            data = struct.unpack_from(">I", blob, offset + 12 * k + 8)[0]
            assert (offset + 12 * count + data) % 32 == 0, section


def test_read_rejects_bad_indices():
    blob = bytearray(build())
    head = {n: struct.unpack_from(">II", blob, 8 + 8 * k) for k, n in enumerate(SECTIONS)}
    offset, _ = head["object"]
    struct.pack_into(">i", blob, offset + hsf_write.OBJECT_SIZE + 264, 99)   # floor's vertex buffer
    with pytest.raises((ValueError, IndexError)):
        hsf_write.read(bytes(blob))


def test_light_is_an_object_outside_the_hierarchy():
    light = hsf_write.Light("sun", (-1.0, 2.0, 3.0), colour=(10, 20, 30))
    blob = hsf_write.write([hsf_write.Node("root")], [], [], lights=(light,))
    root, sun = hsf_write.read(blob)["objects"]
    assert root["children"] == []
    assert (sun["name"], sun["kind"], sun["parent"]) == ("sun", 8, -1)
    assert sun["light"] == {"position": (-1.0, 2.0, 3.0), "target": (0.0, 0.0, 0.0), "type": 2,
                            "colour": (10, 20, 30)}


def test_one_root_required():
    with pytest.raises(ValueError, match="root"):
        hsf_write.write([hsf_write.Node("a"), hsf_write.Node("b")], [], [])


def test_vertex_normals_face_up_for_counter_clockwise_from_above():
    mesh = hsf_write.Mesh([(0, 0, 0), (0, 0, 10), (10, 0, 0)], [(0, 0, 0, 255)], [(0, 0)],
                          [(0, (0, 0, 0), (1, 0, 0), (2, 0, 0))])
    assert hsf_write.vertex_normals(mesh)[0] == (0, 127, 0)


def test_bake_flip_and_scale2x():
    img = Image.new("RGBA", (2, 1))
    img.putdata([(1, 0, 0, 255), (2, 0, 0, 255)])
    wide = textures.bake_flip(img, True, False)
    assert list(wide.tobytes()[0::4]) == [1, 2, 2, 1]
    tall = textures.bake_flip(img, False, True)
    assert tall.size == (2, 2)
    # Scale2x keeps a diagonal edge sharp: a 2x2 diagonal becomes a 4x4 staircase with no new colours
    diag = Image.new("RGBA", (2, 2))
    diag.putdata([(255, 255, 255, 255), (0, 0, 0, 255), (0, 0, 0, 255), (255, 255, 255, 255)])
    big = textures.scale2x(diag, wrap_s=False, wrap_t=False)
    assert big.size == (4, 4)
    raw = big.tobytes()
    assert {raw[i:i + 4] for i in range(0, len(raw), 4)} == {bytes((255, 255, 255, 255)), bytes((0, 0, 0, 255))}


def test_prepare_uses_an_override(tmp_path):
    art = checker(32)
    art.save(tmp_path / "Tile.png")
    final, bw, bh = textures.prepare("Tile", checker(8), False, False, True, True, passes=2, overrides=tmp_path)
    assert final.size == (32, 32) and (bw, bh) == (8, 8)
    Image.new("RGBA", (24, 24)).save(tmp_path / "Odd.png")
    with pytest.raises(ValueError, match="power of two"):
        textures.prepare("Odd", checker(8), False, False, True, True, overrides=tmp_path)


def test_convert_minimal_model(tmp_path):
    tex = mdlf.Texture("T", mdlf.Image("T", 3, 8, 8, 0, bytes(32), b""), [(0, 0, 0), (255, 255, 255)])
    draw = mdlf.Draw(0, vertices=[((0, 0, 0), (0, 0), (255, 0, 0), None), ((1, 0, 0), (16, 0), (0, 255, 0), None),
                                  ((0, 0, 1), (0, 8), (0, 0, 255), None)], triangles=[(0, 1, 2)])
    obj = mdlf.Object("Floor", 2, -1, 0x23, (2.0, 0.0, 0.0), (0, 0, 0), (1.0, 1.0, 1.0), [draw])
    model = mdlf.Model((), [mdlf.Material("m0", (255, 255, 255), (0, 0, 0), 0x32, 0)],
                       [mdlf.TextureSlot("a0", 0xF, "T", (0, 0, 0), (1, 1, 1))], [obj], {"T": tex})
    blob, report = board_hsf.convert(model, passes=1, overrides=tmp_path)
    back = hsf_write.read(blob)
    floor = back["objects"][1]
    assert floor["transform"][:3] == (16.0, 0.0, 0.0)          # pivot = world origin x 8
    corners = floor["triangles"][0][1]
    assert corners[1][0] == (8.0, 0.0, 0.0)                     # (1, 0, 0) x 8, relative to the pivot
    assert corners[1][2] == (1.0, 0.0)   # s = 16 texels leaves the 8-wide texture, so it is mirrored to 16 wide
    assert back["bitmaps"][0]["size"] == (32, 16)               # 8x8, mirrored in s (16x8), one Scale2x pass
    assert report["triangles"] == 1
