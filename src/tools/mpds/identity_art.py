"""Board 12's logo / name card and results label (apply_pinball_identity_patch.py).

The logo comes from the user's picture of the DS name screen (paths.PINBALL_LOGO): a purple emblem and name
on a pink checked background, with houses and leaves in the corners. Only the name has a white outline all round,
so a pixel belongs to the emblem when it is white (outline, and the white diamond behind) or darker than the
background, inside a rough outline (HULL) that leaves out the corners. Anything those pixels enclose is kept too.

The results label is drawn: the name on two lines in the logo's colours, on a pill cleared by
tools/pagoda/label.py. The logo's own lettering is not legible at 136x40.
"""
from PIL import Image, ImageDraw, ImageFilter

from tools.mpds.board_art import font

EMBLEM_BOX = (190, 130, 890, 690)   # the emblem and name in the 1061x777 picture, clear of the corner art
SOURCE_SIZE = (1061, 777)           # EMBLEM_BOX is measured on this size
# Around the emblem, in EMBLEM_BOX pixels: it only has to miss the darker checks and art near the top corners
HULL = ((190, 10), (370, 10), (400, 75), (480, 80), (485, 150), (570, 140), (700, 240), (700, 560), (0, 560),
        (0, 200), (30, 145), (200, 150))
WHITE = 205                         # a pixel with every channel above this is white
DARK_RED = 182                      # the emblem's purples have less red than this, the background's pinks more
SPECK = 400                         # pieces of fewer pixels than this are compression noise (the ball is ~1500)
SIZE = (256, 240)                   # the pause logo / name card sprite
FIT = (252, 220)

LABEL = (136, 40)
LINES = ("Bowser's", "Pinball Machine")
LINE_BOXES = ((10, 2, 126, 20), (6, 20, 130, 38))
LETTER_FILL = (92, 20, 150, 255)    # the logo's purple
LETTER_OUTLINE = (255, 255, 255, 255)
DRAW_HEIGHT = 64                    # the lettering is drawn large, then scaled down


def _components(mask):
    """The 4-connected pieces of the set pixels of an "L" mask, each a list of pixel indices."""
    width, height = mask.size
    pixels = mask.tobytes()
    seen = bytearray(len(pixels))
    for start in range(len(pixels)):
        if not pixels[start] or seen[start]:
            continue
        seen[start] = 1
        piece, stack = [], [start]
        while stack:
            at = stack.pop()
            piece.append(at)
            x, y = at % width, at // width
            for near, inside in ((at - 1, x > 0), (at + 1, x < width - 1), (at - width, y > 0),
                                 (at + width, y < height - 1)):
                if inside and pixels[near] and not seen[near]:
                    seen[near] = 1
                    stack.append(near)
        yield piece


def cut_out(picture):
    """The emblem of `picture` (the EMBLEM_BOX crop, RGB) on transparency, cropped to what is left."""
    rgb = picture.convert("RGB")
    width, height = rgb.size
    r, g, b = (band.tobytes() for band in rgb.split())
    hull = Image.new("L", rgb.size, 0)
    scale = (width / (EMBLEM_BOX[2] - EMBLEM_BOX[0]), height / (EMBLEM_BOX[3] - EMBLEM_BOX[1]))
    ImageDraw.Draw(hull).polygon([(x * scale[0], y * scale[1]) for x, y in HULL], fill=255)
    solid = bytes(255 if inside and (red < DARK_RED or min(red, green, blue) > WHITE) else 0
                  for red, green, blue, inside in zip(r, g, b, hull.tobytes()))

    keep = bytearray([255]) * (width * height)
    empty = Image.frombytes("L", rgb.size, solid).point(lambda v: 255 - v)
    for piece in _components(empty):            # background: what the border reaches without crossing the emblem
        if any(at % width in (0, width - 1) or at // width in (0, height - 1) for at in piece):
            for at in piece:
                keep[at] = 0
    for piece in _components(Image.frombytes("L", rgb.size, bytes(keep))):
        if len(piece) < SPECK:
            for at in piece:
                keep[at] = 0

    alpha = Image.frombytes("L", rgb.size, bytes(keep)).filter(ImageFilter.GaussianBlur(0.8))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out.crop(alpha.getbbox())


def logo(picture):
    """The 256x240 pause logo / name card from the DS name screen."""
    scale = (picture.width / SOURCE_SIZE[0], picture.height / SOURCE_SIZE[1])
    box = tuple(round(v * scale[i % 2]) for i, v in enumerate(EMBLEM_BOX))
    emblem = cut_out(picture.convert("RGB").crop(box))
    emblem.thumbnail(FIT, Image.LANCZOS)
    canvas = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    canvas.alpha_composite(emblem, ((SIZE[0] - emblem.width) // 2, (SIZE[1] - emblem.height) // 2))
    return canvas


def lettering(text):
    """One line of the label: purple letters in a white outline, cropped to the letters."""
    stroke = DRAW_HEIGHT // 9
    canvas = Image.new("RGBA", (DRAW_HEIGHT * len(text), DRAW_HEIGHT * 2), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).text((DRAW_HEIGHT // 2, DRAW_HEIGHT // 3), text, font=font(DRAW_HEIGHT),
                                fill=LETTER_FILL, stroke_width=stroke, stroke_fill=LETTER_OUTLINE)
    return canvas.crop(canvas.getbbox())


def results_label(pill):
    """The 136x40 results label: the board's name on `pill`."""
    canvas = pill.convert("RGBA")
    for text, (x0, y0, x1, y1) in zip(LINES, LINE_BOXES):
        line = lettering(text)
        line.thumbnail((x1 - x0, y1 - y0), Image.LANCZOS)
        canvas.alpha_composite(line, (x0 + (x1 - x0 - line.width) // 2, y0 + (y1 - y0 - line.height) // 2))
    return canvas.convert("RGB")
