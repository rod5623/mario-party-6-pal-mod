"""Export or preview a Mario Party DS MDLF model (tools.mpds.mdlf). Writes only under src/build/mpds/.

  python -m tools.scripts.mpds_model obj [archive] [entry]      OBJ + MTL + PNG textures (open in Blender)
  python -m tools.scripts.mpds_model render [archive] [entry]   top-down flat-colour preview PNG (+ space table)
  python -m tools.scripts.mpds_model info [archive] [entry]     objects, materials and textures

archive defaults to bmap_05_LZ (Bowser's Pinball Machine), entry to 20 (the main board model).
"""
import sys

from PIL import Image, ImageDraw

from tools.lib import mpds
from tools.lib.paths import BUILD
from tools.mpds import mdlf

OUT = BUILD.parent / "mpds"


def load(archive, entry):
    path = archive if "/" in archive else f"data/{archive}.bin"
    entries = mpds.read_archive(path)
    return mdlf.parse(dict(mpds.hbdf_chunks(entries[entry]))["MDLF"]), entries


def texture_image(texture):
    image = texture.image
    return Image.frombytes("RGBA", (image.width, image.height), texture.rgba())


def world_draws(model):
    """(object, draw, [(world xyz, uv 0..1 with v up, rgb)], texture) for every draw."""
    for index, obj in enumerate(model.objects):
        apply = mdlf.world_transform(model, index)
        for draw in obj.draws:
            texture = model.texture_for(draw.material)
            w, h = (texture.image.width, texture.image.height) if texture else (1, 1)
            verts = [(apply(p), (uv[0] / w, 1 - uv[1] / h), rgb) for p, uv, rgb, _ in draw.vertices]
            yield obj, draw, verts, texture


def export_obj(model, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "textures").mkdir(exist_ok=True)
    for name, texture in model.textures.items():
        texture_image(texture).save(folder / "textures" / f"{name}.png")
    mtl = []
    for i, material in enumerate(model.materials):
        texture = model.texture_for(i)
        mtl += [f"newmtl {material.name}", "Kd {:.3f} {:.3f} {:.3f}".format(*(c / 255 for c in material.diffuse))]
        if texture:
            mtl += [f"map_Kd textures/{texture.name}.png", f"map_d textures/{texture.name}.png"]
    (folder / "model.mtl").write_text("\n".join(mtl) + "\n")
    lines, base = ["mtllib model.mtl"], 1
    for obj, draw, verts, _ in world_draws(model):
        lines.append(f"o {obj.name}_{model.materials[draw.material].name}")
        lines.append(f"usemtl {model.materials[draw.material].name}")
        for p, uv, rgb in verts:
            lines.append("v {:.4f} {:.4f} {:.4f} {:.3f} {:.3f} {:.3f}".format(*p, *(c / 255 for c in rgb)))
            lines.append(f"vt {uv[0]:.5f} {uv[1]:.5f}")
        for a, b, c in draw.triangles:
            lines.append(f"f {a + base}/{a + base} {b + base}/{b + base} {c + base}/{c + base}")
        base += len(verts)
    (folder / "model.obj").write_text("\n".join(lines) + "\n")
    return folder / "model.obj"


def render(model, spaces, path, scale=1.0):
    """Top-down view: +x right, -z up (the DS top-screen map's orientation). Triangles are filled with
    their texture's average colour times the vertex colour, lowest first; spaces are drawn on top."""
    tris = []
    averages = {}
    for _, draw, verts, texture in world_draws(model):
        if texture and texture.name not in averages:
            rgba = texture.rgba()
            pixels = [rgba[i:i + 4] for i in range(0, len(rgba), 4) if rgba[i + 3] > 128] or [(128, 128, 128, 255)]
            averages[texture.name] = tuple(sum(p[k] for p in pixels) // len(pixels) for k in range(3))
        base = averages[texture.name] if texture else (200, 200, 200)
        for t in draw.triangles:
            pts = [verts[k] for k in t]
            colour = tuple(base[k] * sum(p[2][k] for p in pts) // (3 * 255) for k in range(3))
            tris.append((sum(p[0][1] for p in pts) / 3, [(p[0][0], p[0][2]) for p in pts], colour))
    xs = [x for _, pts, _ in tris for x, _ in pts]
    zs = [z for _, pts, _ in tris for _, z in pts]
    x0, z0 = min(xs), min(zs)
    size = (int((max(xs) - x0) * scale) + 1, int((max(zs) - z0) * scale) + 1)
    image = Image.new("RGB", size, (20, 20, 30))
    draw = ImageDraw.Draw(image)
    for _, pts, colour in sorted(tris, key=lambda t: t[0]):
        draw.polygon([((x - x0) * scale, (z - z0) * scale) for x, z in pts], fill=colour)
    colours = {0x11: "blue", 0x17: "cyan", 0x12: "red", 0x14: "lime", 0x15: "purple", 0x16: "orange",
               0x18: "white", 0x19: "yellow"}
    for space in spaces:
        cx, cz = (space.x - x0) * scale, (space.z - z0) * scale
        for link in space.links:
            other = spaces[link]
            draw.line([(cx, cz), ((other.x - x0) * scale, (other.z - z0) * scale)], fill="white")
    for space in spaces:
        cx, cz = (space.x - x0) * scale, (space.z - z0) * scale
        r = 6 * scale
        draw.ellipse([cx - r, cz - r, cx + r, cz + r], fill=colours.get(space.type, "gray"), outline="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


def main(argv):
    command = argv[0] if argv else ""
    archive = argv[1] if len(argv) > 1 else "bmap_05_LZ"
    entry = int(argv[2]) if len(argv) > 2 else 20
    folder = OUT / archive / f"entry_{entry:02d}"
    if command == "obj":
        print(export_obj(load(archive, entry)[0], folder))
    elif command == "render":
        model, entries = load(archive, entry)
        spaces = mpds.parse_spaces(entries[3]) if entry == 20 else []
        print(render(model, spaces, folder / "top.png"))
    elif command == "info":
        model, _ = load(archive, entry)
        for i, obj in enumerate(model.objects):
            print(f"obj {i:2d} {obj.name:22s} parent={obj.parent:3d} t={tuple(round(v, 1) for v in obj.translate)} "
                  f"r={obj.rotate} s={obj.scale} draws={len(obj.draws)}")
        for i, material in enumerate(model.materials):
            texture = model.texture_for(i)
            print(f"mat {i:2d} {material.name:6s} texture={texture.name if texture else None}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
