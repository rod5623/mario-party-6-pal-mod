"""Render an HSF file written by tools.lib.hsf_write, read back from its bytes: python -m tools.scripts.hsf_preview
model.hsf [out.png] [--tilt DEGREES] [--width PX]

An orthographic software render (numpy z-buffer) of what the file actually contains: positions, vertex colours,
UVs, wrap modes and the encoded textures (CMPR / RGB5A3 decoded again). --tilt 90 looks straight down (default),
smaller values look at the board from the front at that elevation, like MP6's board camera. Only node translations
are applied (hsf_write's converters bake rotation and scale into the vertices).
"""
import math
import sys
from pathlib import Path

import numpy as np

from tools.lib import hsf_write, mpdata


def textures(model):
    out = []
    for b in model["bitmaps"]:
        w, h = b["size"]
        decode = mpdata.decode_cmpr if b["format"] == hsf_write.FMT_CMPR else mpdata.decode_rgb5a3
        out.append(np.asarray(decode(b["data"], w, h).convert("RGBA"), dtype=np.float32) / 255.0)
    return out


def world_triangles(model):
    objects = model["objects"]

    def offset(k):
        x = [0.0, 0.0, 0.0]
        while k >= 0:
            t = objects[k]["transform"]
            x = [x[i] + t[i] for i in range(3)]
            k = objects[k]["parent"]
        return x

    for k, obj in enumerate(objects):
        base = offset(k)
        for mat, corners in obj["triangles"]:
            yield mat, [((p[0] + base[0], p[1] + base[1], p[2] + base[2]), col, st) for p, col, st in corners]


def render(blob, tilt=90.0, width=1200):
    model = hsf_write.read(blob)
    texs = textures(model)
    a = math.radians(tilt)
    # view: x right; screen-up mixes -z (far) and +y (height); depth toward the viewer
    def project(p):
        x, y, z = p
        return x, -(-z * math.sin(a) + y * math.cos(a)) if tilt < 90 else z, y * math.sin(a) + z * math.cos(a)

    tris = list(world_triangles(model))
    pts = np.array([project(c[0]) for _, cs in tris for c in cs], dtype=np.float64)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    scale = (width - 1) / max(hi[0] - lo[0], 1e-6)
    height = int((hi[1] - lo[1]) * scale) + 1
    colour = np.zeros((height, width, 3), dtype=np.float32) + np.array([0.08, 0.08, 0.12], dtype=np.float32)
    depth = np.full((height, width), -np.inf)
    translucent = []
    for mat, corners in tris:
        m = model["materials"][mat]
        if m["pass"] & 0xF:
            translucent.append((mat, corners))
            continue
        _raster(corners, m, texs, project, lo, scale, colour, depth, blend=False)
    for mat, corners in translucent:
        _raster(corners, model["materials"][mat], texs, project, lo, scale, colour, depth, blend=True)
    from PIL import Image
    return Image.fromarray((np.clip(colour, 0, 1) * 255).astype(np.uint8), "RGB")


def _raster(corners, material, texs, project, lo, scale, colour, depth, blend):
    h, w = depth.shape
    sp = np.array([project(c[0]) for c in corners])
    sx = (sp[:, 0] - lo[0]) * scale
    sy = (sp[:, 1] - lo[1]) * scale
    sz = sp[:, 2]
    x0, x1 = int(max(math.floor(sx.min()), 0)), int(min(math.ceil(sx.max()), w - 1))
    y0, y1 = int(max(math.floor(sy.min()), 0)), int(min(math.ceil(sy.max()), h - 1))
    if x1 < x0 or y1 < y0:
        return
    area = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0])
    if abs(area) < 1e-9:
        return
    gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    w0 = ((sx[1] - gx) * (sy[2] - gy) - (sx[2] - gx) * (sy[1] - gy)) / area
    w1 = ((sx[2] - gx) * (sy[0] - gy) - (sx[0] - gx) * (sy[2] - gy)) / area
    w2 = 1 - w0 - w1
    inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
    if not inside.any():
        return
    z = w0 * sz[0] + w1 * sz[1] + w2 * sz[2]
    vc = np.array([(c[1] or (255, 255, 255, 255))[:3] for c in corners], dtype=np.float32) / 255
    rgb = w0[..., None] * vc[0] + w1[..., None] * vc[1] + w2[..., None] * vc[2]
    alpha = np.ones_like(w0)
    if material["bitmap"] is not None:
        tex = texs[material["bitmap"]]
        th, tw = tex.shape[:2]
        st = np.array([c[2] for c in corners])
        s = w0 * st[0, 0] + w1 * st[1, 0] + w2 * st[2, 0]
        t = w0 * st[0, 1] + w1 * st[1, 1] + w2 * st[2, 1]
        wrap_s, wrap_t = material["wrap"]
        u = np.floor(s * tw).astype(int)
        v = np.floor(t * th).astype(int)
        u = u % tw if wrap_s == 1 else np.clip(u, 0, tw - 1)
        v = v % th if wrap_t == 1 else np.clip(v, 0, th - 1)
        texel = tex[v, u]
        rgb = rgb * texel[..., :3]
        alpha = texel[..., 3]
    region_depth = depth[y0:y1 + 1, x0:x1 + 1]
    region_colour = colour[y0:y1 + 1, x0:x1 + 1]
    keep = inside & (alpha >= 1 / 255) & (z >= region_depth)
    if blend:
        a = alpha[..., None]
        region_colour[keep] = (rgb * a + region_colour * (1 - a))[keep]
    else:
        region_colour[keep] = rgb[keep]
        region_depth[keep] = z[keep]


def main(argv):
    tilt, width = 90.0, 1200
    if "--tilt" in argv:
        k = argv.index("--tilt")
        tilt = float(argv[k + 1])
        argv = argv[:k] + argv[k + 2:]
    if "--width" in argv:
        k = argv.index("--width")
        width = int(argv[k + 1])
        argv = argv[:k] + argv[k + 2:]
    if not argv:
        sys.exit(__doc__)
    src = Path(argv[0])
    out = Path(argv[1]) if len(argv) > 1 else src.with_name(f"{src.stem}_preview_{int(tilt)}.png")
    render(src.read_bytes(), tilt, width).save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1:])
