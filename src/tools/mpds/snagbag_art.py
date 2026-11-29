"""The Snag Bag's orb model (apply_pinball_snagbag_patch.py), from the user's picture of MPDS's item icon.

The picture (paths.PINBALL_SNAG_SPRITE, 50x60 on pale blue) is keyed out and enlarged into a texture, and put on
a puffy mesh: a grid over the bag's silhouette, swelling towards the middle, with a front and a back. MP6's orb
models are about 64 units across; the same model scaled up is the big bag of the orb's event (snagbag.c).
"""
import math

from PIL import Image, ImageDraw, ImageFilter

from tools.lib import hsf_write

KEY_DISTANCE = 135              # summed channel difference from the background that still counts as background
TEXTURE = 256                   # the square texture
PICTURE = (200, 240)            # the bag's size in it
HEIGHT = 66.0                   # model units
DEPTH = 15.0                    # front-to-middle thickness at the fattest point
GRID = (24, 28)                 # cells across and down
SHADE = 0.72                    # vertex brightness at the rim (the middle is 1.0)


def key_out(sprite):
    """The sprite with its background (what the border reaches in the corner's colour) transparent."""
    image = sprite.convert("RGB")
    background = image.getpixel((0, 0))
    mask = Image.new("L", image.size, 0)
    mask.putdata([255 if sum(abs(a - b) for a, b in zip(image.getpixel((x, y)), background)) < KEY_DISTANCE else 0
                  for y in range(image.height) for x in range(image.width)])
    # only background connected to the border: pad, then flood from the padding
    padded = Image.new("L", (image.width + 2, image.height + 2), 255)
    padded.paste(mask, (1, 1))
    ImageDraw.floodfill(padded, (0, 0), 128)
    outside = padded.crop((1, 1, image.width + 1, image.height + 1))
    out = image.convert("RGBA")
    out.putalpha(outside.point(lambda v: 0 if v == 128 else 255))
    return out.crop(out.getchannel("A").getbbox())


def texture(sprite):
    """The square texture: the bag centred, enlarged, with a hard-edged (0 / 255) alpha."""
    bag = key_out(sprite)
    # grow the colours outwards first, so the enlarged edge does not pick up the key colour
    solid = bag.copy()
    for _ in range(2):
        solid = Image.alpha_composite(solid.filter(ImageFilter.MaxFilter(3)), solid)
    colour = solid.convert("RGB").resize(PICTURE, Image.LANCZOS)
    alpha = bag.getchannel("A").resize(PICTURE, Image.LANCZOS).point(lambda v: 255 if v >= 128 else 0)
    colour = colour.convert("RGBA")
    colour.putalpha(alpha)
    out = Image.new("RGBA", (TEXTURE, TEXTURE), (0, 0, 0, 0))
    out.paste(colour, ((TEXTURE - PICTURE[0]) // 2, (TEXTURE - PICTURE[1]) // 2))
    return out


def swell(alpha):
    """Thickness (0 to 1) at each grid point: the root of the distance to the silhouette's edge, so it rounds off."""
    left, top = (TEXTURE - PICTURE[0]) // 2, (TEXTURE - PICTURE[1]) // 2
    small = alpha.crop((left, top, left + PICTURE[0], top + PICTURE[1])).resize((GRID[0] * 2 + 1, GRID[1] * 2 + 1))
    inside = {(x, y) for y in range(small.height) for x in range(small.width) if small.getpixel((x, y)) >= 128}
    outside = [(x, y) for y in range(-1, small.height + 1) for x in range(-1, small.width + 1) if (x, y) not in inside]
    distance = {}
    for gy in range(GRID[1] + 1):
        for gx in range(GRID[0] + 1):
            x, y = gx * 2, gy * 2
            distance[gx, gy] = (min(math.hypot(x - u, y - v) for u, v in outside) if (x, y) in inside else 0.0)
    most = max(distance.values()) or 1.0
    return {key: math.sqrt(value / most) for key, value in distance.items()}, inside


def mesh(alpha):
    thickness, inside = swell(alpha)
    width = HEIGHT * PICTURE[0] / PICTURE[1]
    positions, colours, uvs, triangles = [], [], [], []

    def point(gx, gy, side):
        fx, fy = gx / GRID[0], gy / GRID[1]
        t = thickness[gx, gy]
        positions.append(((fx - 0.5) * width, (0.5 - fy) * HEIGHT, side * DEPTH * t))
        value = round(255 * (SHADE + (1.0 - SHADE) * t))
        colours.append((value, value, value, 255))
        uvs.append(((TEXTURE - PICTURE[0]) / 2 / TEXTURE + fx * PICTURE[0] / TEXTURE,
                    (TEXTURE - PICTURE[1]) / 2 / TEXTURE + fy * PICTURE[1] / TEXTURE))
        k = len(positions) - 1
        return (k, k, k)

    for side in (1, -1):
        index = {(gx, gy): point(gx, gy, side) for gy in range(GRID[1] + 1) for gx in range(GRID[0] + 1)}
        for gy in range(GRID[1]):
            for gx in range(GRID[0]):
                if not any((2 * gx + dx, 2 * gy + dy) in inside for dx in range(3) for dy in range(3)):
                    continue
                a, b = index[gx, gy], index[gx + 1, gy]
                c, d = index[gx + 1, gy + 1], index[gx, gy + 1]
                for corners in ((a, d, c), (a, c, b)):       # counter-clockwise seen from +z
                    if side < 0:
                        corners = (corners[0], corners[2], corners[1])
                    triangles.append((0, *corners))
    return hsf_write.Mesh(positions, colours, uvs, triangles)


def centre_mesh():
    """A zero-size quad. Every MP6 orb model has one, named "center": mbCapObjBorderCreate hooks the orb's coloured
    frame onto it (no such node, no frame)."""
    corners = [(k, k, k) for k in range(4)]
    return hsf_write.Mesh([(0.0, 0.0, 0.0)] * 4, [(255, 255, 255, 255)] * 4, [(0.0, 0.0)] * 4,
                          [(0, corners[0], corners[1], corners[2]), (0, corners[0], corners[2], corners[3])])


def model(sprite):
    """The HSF file."""
    image = texture(sprite)
    nodes = [hsf_write.Node("center", mesh=centre_mesh()),
             hsf_write.Node("snagbag", parent=0, mesh=mesh(image.getchannel("A")))]
    return hsf_write.write(nodes, [hsf_write.Material("snagbag", texture=0)],
                           [hsf_write.Texture("snagbag", image, repeat_s=False, repeat_t=False)], name="snagbag")
