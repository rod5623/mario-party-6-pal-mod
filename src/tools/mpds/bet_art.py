"""The Wheel of Wonder's wager box, after MPDS's: a white box with a coin and "x", orange arrows above and below, and
the number's digits, as flat HSF models the board REL stands above the player's head (src/REL/w08Dll/bet.c).

All drawn here (no game art). Coordinates are pixels of a screenshot of the DS box, 485 wide; UNIT turns them into
board units, so the box is 260 units wide. Every model is centred on its own origin, in its x-y plane, facing +z.
"""
from PIL import Image, ImageDraw

from tools.lib import hsf_write
from tools.mpds.board_art import font

UNIT = 260 / 485                    # board units per screenshot pixel
CENTRE = (381, 255)                 # the box's middle
SIDE = 485                          # the panel model covers a square this wide
DIGIT_CELL = (90, 180)              # a digit model covers this much
DIGIT_HEIGHT = 115
# Where the two digit models go, from the box's middle, in board units (bet.c BET_TENS_X, BET_ONES_X)
TENS_X = round((462 - CENTRE[0]) * UNIT)
ONES_X = round((545 - CENTRE[0]) * UNIT)
SUPER = 4                           # drawn this much larger, then scaled down for smooth edges

WHITE, BORDER = (244, 244, 246, 255), (126, 132, 148, 255)
ORANGE, ORANGE_EDGE = (255, 168, 28, 255), (214, 116, 0, 255)
GOLD, GOLD_DARK, GOLD_LIGHT = (232, 182, 16, 255), (150, 104, 0, 255), (255, 232, 96, 255)


def panel_image(side=256):
    k = side * SUPER / SIDE
    left, top = CENTRE[0] - SIDE / 2, CENTRE[1] - SIDE / 2
    image = Image.new("RGBA", (side * SUPER, side * SUPER), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def at(*points):
        return [((x - left) * k, (y - top) * k) for x, y in points]

    def box(x0, y0, x1, y1, radius, fill):
        draw.rounded_rectangle(at((x0, y0), (x1, y1)), radius=radius * k, fill=fill)

    for points in (((381, 52), (472, 140), (290, 140)), ((381, 458), (290, 370), (472, 370))):
        draw.polygon(at(*points), fill=ORANGE, outline=ORANGE_EDGE, width=round(7 * k))
    box(139, 130, 623, 384, 22, BORDER)
    box(151, 142, 611, 372, 14, WHITE)
    # the coin: a rim, the face, and the raised bar
    draw.ellipse(at((157, 188), (283, 332)), fill=GOLD_DARK)
    draw.ellipse(at((166, 190), (283, 325)), fill=GOLD_LIGHT)
    draw.ellipse(at((178, 203), (272, 314)), fill=GOLD)
    box(214, 225, 238, 292, 11, GOLD_DARK)
    box(218, 227, 236, 286, 9, GOLD_LIGHT)
    for colour, thick in ((GOLD_DARK, 30), (GOLD, 20)):        # both outlines first, then both strokes
        for ends in (((312, 218), (386, 292)), ((386, 218), (312, 292))):
            draw.line(at(*ends), fill=colour, width=round(thick * k))
    return image.resize((side, side), Image.LANCZOS)


def digit_image(digit, size=(64, 128)):
    """The digit in gold, lighter at the top, on a transparent cell."""
    width, height = size[0] * SUPER, size[1] * SUPER
    tall = round(height * DIGIT_HEIGHT / DIGIT_CELL[1])
    # draw it large, then stretch its ink to the cell's digit box: the same whatever font is found
    canvas = Image.new("L", (800, 800))
    ImageDraw.Draw(canvas).text((200, 100), str(digit), font=font(480), fill=255)
    ink = canvas.crop(canvas.getbbox())
    wide = min(round(ink.width * tall / ink.height), round(width * 0.86))
    mask = Image.new("L", (width, height))
    mask.paste(ink.resize((wide, tall), Image.LANCZOS), ((width - wide) // 2, (height - tall) // 2))
    fill = Image.new("RGBA", (width, height))
    paint = ImageDraw.Draw(fill)
    top = (height - tall) // 2
    for y in range(height):
        t = min(max((y - top) / tall, 0.0), 1.0)
        shade = GOLD_LIGHT if t < 0.3 else GOLD if t < 0.65 else (196, 144, 4, 255)
        paint.line([(0, y), (width, y)], fill=shade)
    edge = Image.new("RGBA", (width, height), GOLD_DARK)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shifted = Image.new("L", (width, height))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
        shifted.paste(255, (dx * 3 * SUPER // 2, dy * 3 * SUPER // 2), mask)
    image.paste(edge, mask=shifted)
    image.paste(fill, mask=mask)
    return image.resize(size, Image.LANCZOS)


def quad(name, image, width, height):
    """HSF bytes of a textured width x height quad (board units) centred on the origin, facing +z."""
    x, y = width / 2, height / 2
    mesh = hsf_write.Mesh(
        positions=[(-x, -y, 0.0), (x, -y, 0.0), (x, y, 0.0), (-x, y, 0.0)],
        colours=[(255, 255, 255, 255)],
        uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)],
        triangles=[(0, (0, 0, 0), (1, 0, 1), (2, 0, 2)), (0, (0, 0, 0), (2, 0, 2), (3, 0, 3))])
    nodes = [hsf_write.Node(name), hsf_write.Node(f"{name}_quad", parent=0, mesh=mesh)]
    materials = [hsf_write.Material(name, 0, translucent=True, nocull=True)]
    return hsf_write.write(nodes, materials, [hsf_write.Texture(name, image, False, False)], name)


def panel():
    return quad("bet_panel", panel_image(), SIDE * UNIT, SIDE * UNIT)


def digit(number):
    return quad(f"bet_digit_{number}", digit_image(number), DIGIT_CELL[0] * UNIT, DIGIT_CELL[1] * UNIT)
