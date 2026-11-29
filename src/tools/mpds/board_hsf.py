"""Convert a parsed MDLF model (tools.mpds.mdlf) into an MP6 HSF file (tools.lib.hsf_write).

  python -m tools.mpds.board_hsf [archive] [entry] [--passes N]   -> src/build/mpds/<archive>/entry_NN/model.hsf

- Scale: MPDS spaces are ~48 units apart, MP6's ~360-415 (median over w01-w06), so model units are multiplied by
  SCALE = 8, the same factor the space table needs.
- Every MDLF object with geometry becomes one HSF mesh under a root null. Its vertices are baked to world space
  (all DS transforms applied) relative to a pivot at the object's world origin, which becomes the HSF node's
  translation: a part (flipper, roulette) can then be moved or turned about its own origin by the board code.
- Materials: one HSF material per MDLF material, unlit with vertex colours (vtxMode 5; the DS board's lighting is
  baked into its vertex colours). Textures are flip-baked and upscaled (tools.mpds.textures); partial alpha makes
  the material translucent. Culling is off: the DS polygon attribute word is not decoded yet, and some DS
  geometry is single-sided both ways.
"""
import sys

from PIL import Image

from tools.lib import hsf_write, mpds
from tools.lib.paths import BUILD
from tools.mpds import mdlf, textures

SCALE = 8.0
OUT = BUILD.parent / "mpds"


MAX_SIZE = 1024   # GX's largest texture side


def uv_extents(model):
    """material index -> (min s, max s, min t, max t) in texels over every vertex that uses it."""
    out = {}
    for obj in model.objects:
        for draw in obj.draws:
            for _, (s, t), _, _ in draw.vertices:
                lo_s, hi_s, lo_t, hi_t = out.get(draw.material, (s, s, t, t))
                out[draw.material] = (min(lo_s, s), max(hi_s, s), min(lo_t, t), max(hi_t, t))
    return out


def convert(model, name="model", passes=2, scale=SCALE, overrides=textures.MPDS_TEXTURES, joints=(),
            lights=()):
    """(hsf bytes, report dict). `joints`: names of empty nodes to add under the root (for code that looks them up); `lights`: hsf_write.Light objects. A DS repeat/flip bit only counts when the material's UVs leave the texture on
    that axis (most slots set all four bits); a texture is upscaled by fewer passes if it would pass MAX_SIZE."""
    tex_list, tex_key, materials = [], {}, []
    baked_size = {}
    extents = uv_extents(model)
    for index, material in enumerate(model.materials):
        texture = model.texture_for(index)
        if texture is None:
            materials.append(hsf_write.Material(material.name, None, colour=material.diffuse, nocull=True))
            continue
        slot = model.slots[material.slot]
        w, h = texture.image.width, texture.image.height
        lo_s, hi_s, lo_t, hi_t = extents.get(index, (0, w, 0, h))
        out_s = lo_s < -0.01 or hi_s > w + 0.01
        out_t = lo_t < -0.01 or hi_t > h + 0.01
        flip_s, flip_t = slot.flip[0] and out_s, slot.flip[1] and out_t
        rep_s, rep_t = slot.repeat[0] and out_s, slot.repeat[1] and out_t
        key = (texture.name, flip_s, flip_t, rep_s, rep_t)
        if key not in tex_key:
            image = Image.frombytes("RGBA", (w, h), texture.rgba())
            fit = passes
            while fit and max(w * (2 if flip_s else 1), h * (2 if flip_t else 1)) << fit > MAX_SIZE:
                fit -= 1
            final, bw, bh = textures.prepare(texture.name, image, flip_s, flip_t, rep_s, rep_t, fit, overrides)
            if max(final.size) > MAX_SIZE:
                raise ValueError(f"texture {texture.name}: {final.size} is larger than {MAX_SIZE}")
            tex_key[key] = len(tex_list)
            label = texture.name + ("_fs" if flip_s else "") + ("_ft" if flip_t else "")
            tex_list.append(hsf_write.Texture(label, final, rep_s or flip_s, rep_t or flip_t))
            baked_size[tex_key[key]] = (bw, bh)
        t = tex_key[key]
        alphas = set(tex_list[t].image.getchannel("A").tobytes())
        materials.append(hsf_write.Material(material.name, t, translucent=not alphas <= {0, 255}, nocull=True))

    nodes = [hsf_write.Node(name)]
    for index, obj in enumerate(model.objects):
        if not obj.draws:
            continue
        apply = mdlf.world_transform(model, index)
        pivot = tuple(v * scale for v in apply((0.0, 0.0, 0.0)))
        mesh = hsf_write.Mesh([], [], [], [])
        pos_index, col_index, uv_index = {}, {}, {}

        def intern(table, values, key):
            if key not in table:
                table[key] = len(values)
                values.append(key)
            return table[key]

        for draw in obj.draws:
            t = materials[draw.material].texture
            bw, bh = baked_size.get(t, (1, 1))
            corners = []
            for p, uv, rgb, _ in draw.vertices:
                world = apply(p)
                xyz = tuple(round(world[k] * scale - pivot[k], 4) for k in range(3))
                st = (round(uv[0] / bw, 6), round(uv[1] / bh, 6)) if t is not None else (0.0, 0.0)
                corners.append((intern(pos_index, mesh.positions, xyz),
                                intern(col_index, mesh.colours, (*rgb, 255)),
                                intern(uv_index, mesh.uvs, st)))
            for a, b, c in draw.triangles:
                mesh.triangles.append((draw.material, corners[a], corners[b], corners[c]))
        nodes.append(hsf_write.Node(obj.name, parent=0, translate=pivot, mesh=mesh))
    nodes += [hsf_write.Node(joint, parent=0) for joint in joints]
    blob = hsf_write.write(nodes, materials, tex_list, name, lights)
    report = {
        "objects": len(nodes) - 1 - len(joints),
        "triangles": sum(len(n.mesh.triangles) for n in nodes if n.mesh),
        "textures": [(t.name, t.image.size) for t in tex_list],
        "texture_bytes": sum(len(hsf_write.bitmap_data(t.image)[2]) for t in tex_list),
        "bytes": len(blob),
    }
    return blob, report


def main(argv):
    passes = 2
    if "--passes" in argv:
        k = argv.index("--passes")
        passes = int(argv[k + 1])
        argv = argv[:k] + argv[k + 2:]
    archive = argv[0] if argv else "bmap_05_LZ"
    entry = int(argv[1]) if len(argv) > 1 else 20
    entries = mpds.read_archive(archive if "/" in archive else f"data/{archive}.bin")
    model = mdlf.parse(dict(mpds.hbdf_chunks(entries[entry]))["MDLF"])
    blob, report = convert(model, f"{archive}_{entry:02d}", passes)
    hsf_write.read(blob)                    # the loader's index checks
    folder = OUT / archive / f"entry_{entry:02d}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "model.hsf").write_bytes(blob)
    print(folder / "model.hsf", report["bytes"], "bytes;", report["objects"], "objects,", report["triangles"],
          "triangles,", len(report["textures"]), "textures,", report["texture_bytes"], "texture bytes")


if __name__ == "__main__":
    main(sys.argv[1:])
