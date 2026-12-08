"""tools.lib.hsf_trim: far-off meshes of a model are dropped and repeats merged (a model built here)."""
import struct

from PIL import Image

from tools.lib import hsf_textures, hsf_trim, hsf_write

SQUARE = [(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (10.0, 0.0, 10.0), (0.0, 0.0, 10.0)]


def mesh():
    return hsf_write.Mesh(positions=SQUARE, colours=[(255, 255, 255, 255)],
                          uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
                          triangles=[(0, (0, 0, 0), (1, 0, 1), (2, 0, 2)), (0, (0, 0, 0), (2, 0, 2), (3, 0, 3))])


def model(far_x=1000.0, side=16):
    nodes = [hsf_write.Node("root"), hsf_write.Node("near", parent=0, mesh=mesh()),
             hsf_write.Node("far", parent=0, mesh=mesh(), translate=(far_x, 0.0, 0.0)),
             hsf_write.Node("after", parent=0, mesh=mesh())]
    image = Image.new("RGBA", (side, side), (200, 100, 50, 255))
    return hsf_write.write(nodes, [hsf_write.Material("m", 0)], [hsf_write.Texture("t", image, False, False)], "t")


def test_only_the_far_mesh_goes():
    blob = model()
    assert hsf_trim.far_meshes(blob, (-100, 100, -100, 100)) == [2]
    out = hsf_trim.trim(blob, (-100, 100, -100, 100))
    assert len(out) < len(blob)
    assert hsf_trim.far_meshes(out, (-100, 100, -100, 100)) == []
    assert hsf_trim.world_box(out, 1) == hsf_trim.world_box(blob, 1) == (0.0, 10.0, 0.0, 10.0)
    assert hsf_trim.world_box(out, 3) == (0.0, 10.0, 0.0, 10.0)
    head = {s: struct.unpack_from(">II", out, 8 + 8 * k) for k, s in enumerate(hsf_trim.SECTIONS)}
    assert [struct.unpack_from(">i", out, head["face"][0] + 12 * k + 4)[0] for k in range(3)] == [2, 0, 2]


def test_a_model_with_nothing_far_is_unchanged():
    blob = model(far_x=20.0)
    assert hsf_trim.trim(blob, (-100, 100, -100, 100)) == blob


def test_halving_large_textures():
    blob = hsf_textures.compress(model(side=128))
    out = hsf_textures.halve(blob)
    assert len(out) < len(blob)
    sizes = [(f[4], f[5]) for f, _, _ in hsf_textures.read_textures(out)[0]]
    assert sizes == [(64, 64)]
    assert hsf_textures.halve(out) == out


def drawn(blob):
    """The colour and st bytes of every corner of every mesh."""
    head = hsf_trim._head(blob)
    out = []
    for k in range(head["object"][1]):
        if hsf_trim._kind(blob, head, k) != hsf_trim.MESH_OBJECT:
            continue
        for at in hsf_trim._corners(blob, head, hsf_trim._field(blob, head, k, "face")):
            for name, (slot, size) in hsf_trim.MERGED.items():
                offset, count = head[name]
                _, values, data = struct.unpack_from(">IiI", blob, offset + 12 * hsf_trim._field(blob, head, k, name))
                index = struct.unpack_from(">h", blob, at + 2 * slot)[0]
                assert 0 <= index < values
                start = offset + 12 * count + data + size * index
                out.append(bytes(blob[start:start + size]))
    return out


def test_merging_repeats_draws_the_same():
    repeats = hsf_write.Mesh(positions=SQUARE, colours=[(255, 255, 255, 255)] * 4,
                             uvs=[(0.0, 1.0), (1.0, 1.0), (0.0, 1.0), (1.0, 1.0), (0.5, 0.5)],
                             triangles=[(0, (0, 0, 0), (1, 1, 1), (2, 2, 2)), (0, (0, 0, 2), (2, 2, 3), (3, 3, 4))])
    nodes = [hsf_write.Node("root"), hsf_write.Node("a", parent=0, mesh=repeats),
             hsf_write.Node("b", parent=0, mesh=repeats)]
    image = Image.new("RGBA", (16, 16), (200, 100, 50, 255))
    blob = hsf_write.write(nodes, [hsf_write.Material("m", 0)], [hsf_write.Texture("t", image, False, False)], "t")
    out = hsf_trim.merge(blob)
    assert len(out) < len(blob)
    assert drawn(out) == drawn(blob)
    assert hsf_trim.world_box(out, 1) == hsf_trim.world_box(blob, 1)
    assert hsf_trim.merge(out) == out
