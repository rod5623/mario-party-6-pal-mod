"""Art the events need that MPDS's part models don't have, drawn here (no game art) as flat HSF models: the red ring
that marks where the cannon's shot lands, and the Star Zone's box of Star counts with the hand that points at them.

The box's models are centred on their own origin, in their x-y plane, facing +z. The REL places a row's model at the
box's centre plus ROW_Y[row] (src/REL/w08Dll/starzone.c), and the hand HAND_X to the left of it.
"""
import math

from PIL import Image, ImageDraw

from tools.mpds import bet_art

SUPER = 4
RING_SIDE = 340                       # board units the ring model covers: a little wider than a space
PANEL_SIZE = (230, 290)               # board units
ROW_SIZE = (180, 80)
ROW_Y = (85, 0, -85)                  # x1, x2, x3 from the box's middle
HAND_SIZE = (90, 70)
HAND_X = -125

RED, RED_DARK = (232, 40, 24, 235), (132, 8, 0, 235)


def _canvas(size):
    return Image.new("RGBA", (size[0] * SUPER, size[1] * SUPER), (0, 0, 0, 0))


def ring_image(side=128):
    image = _canvas((side, side))
    draw = ImageDraw.Draw(image)
    full = side * SUPER

    def circle(radius, fill=None, outline=None, width=1):
        r = radius * full
        draw.ellipse((full / 2 - r, full / 2 - r, full / 2 + r, full / 2 + r), fill=fill, outline=outline, width=width)

    circle(0.47, outline=RED_DARK, width=round(full * 0.12))
    circle(0.455, outline=RED, width=round(full * 0.09))
    for x, y in ((0, -1), (0, 1), (-1, 0), (1, 0)):       # four ticks pointing in
        inner, outer = full * 0.27, full * 0.40
        draw.line((full / 2 + x * inner, full / 2 + y * inner, full / 2 + x * outer, full / 2 + y * outer),
                  fill=RED, width=round(full * 0.05))
    return image.resize((side, side), Image.LANCZOS)


def _star(draw, cx, cy, radius):
    points = []
    for k in range(10):
        r = radius if k % 2 == 0 else radius * 0.5
        angle = math.radians(36 * k - 90)
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.polygon(points, fill=bet_art.GOLD_LIGHT, outline=bet_art.GOLD_DARK, width=3 * SUPER)
    for dx in (-0.14, 0.14):                              # the eyes
        x = cx + dx * radius
        draw.ellipse((x - radius * 0.06, cy - radius * 0.18, x + radius * 0.06, cy + radius * 0.14),
                     fill=(40, 24, 0, 255))


def panel_image(size=(128, 128)):
    """The white box the three rows stand on (stretched to PANEL_SIZE by its quad)."""
    image = _canvas(size)
    draw = ImageDraw.Draw(image)
    w, h = image.size
    draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=10 * SUPER, fill=bet_art.BORDER)
    draw.rounded_rectangle((5 * SUPER, 4 * SUPER, w - 5 * SUPER, h - 4 * SUPER), radius=7 * SUPER, fill=bet_art.WHITE)
    return image.resize(size, Image.LANCZOS)


def row_image(count, size=(256, 128)):
    """A Star, a cross and the count."""
    image = _canvas(size)
    draw = ImageDraw.Draw(image)
    w, h = image.size
    _star(draw, w * 0.2, h * 0.53, h * 0.46)
    for ends in (((0.41, 0.34), (0.55, 0.66)), ((0.55, 0.34), (0.41, 0.66))):
        line = [(x * w, y * h) for x, y in ends]
        draw.line(line, fill=bet_art.GOLD_DARK, width=round(h * 0.13))
        draw.line(line, fill=bet_art.GOLD, width=round(h * 0.08))
    digit = bet_art.digit_image(count, (h // 2, h))
    image.alpha_composite(digit, (round(w * 0.64), 0))
    return image.resize(size, Image.LANCZOS)


def hand_image(size=(128, 128)):
    """A gloved hand pointing right."""
    image = _canvas(size)
    draw = ImageDraw.Draw(image)
    w, h = image.size
    edge, glove, cuff = (40, 40, 52, 255), (250, 250, 252, 255), (200, 204, 216, 255)
    thick = 4 * SUPER

    def box(x0, y0, x1, y1, radius, fill):
        draw.rounded_rectangle((x0 * w, y0 * h, x1 * w, y1 * h), radius=radius * h, fill=fill, outline=edge,
                               width=thick)

    box(0.02, 0.28, 0.22, 0.86, 0.06, cuff)
    box(0.18, 0.22, 0.66, 0.90, 0.20, glove)
    box(0.44, 0.24, 0.98, 0.46, 0.11, glove)              # the finger
    for top in (0.46, 0.60, 0.74):                        # the folded ones
        box(0.46, top, 0.70, top + 0.16, 0.08, glove)
    return image.resize(size, Image.LANCZOS)


def ring():
    return bet_art.quad("target_ring", ring_image(), RING_SIDE, RING_SIDE)


def panel():
    return bet_art.quad("star_panel", panel_image(), *PANEL_SIZE)


def row(count):
    return bet_art.quad(f"star_row_{count}", row_image(count), *ROW_SIZE)


def hand():
    return bet_art.quad("star_hand", hand_image(), *HAND_SIZE)
