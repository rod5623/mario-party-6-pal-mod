"""The screen panel of everyone's coins in a hotel (src/REL/w09Dll/panel.c): its background, the row that marks the
owner and the digits, drawn here (no game art). Faces are the status bar's own sprites, copied by the archive step.

Sizes are screen pixels (576 x 480); panel.c has the same layout numbers.
"""
from PIL import Image, ImageDraw

from tools.mpds.board_art import font
from tools.pagoda.select_art import c8_sprite

WIDTH, ROW, PAD = 168, 48, 8
COIN_X = {4: 72, 2: 90}                 # the coin's middle from the left edge, by rows (solo, team)
DIGIT_W, DIGIT_H = 16, 24
SUPER = 4

FILL, EDGE, LINE = (28, 32, 78, 224), (244, 190, 40, 255), (255, 255, 255, 56)
OWNER = (250, 196, 40, 150)
GOLD, GOLD_DARK, GOLD_LIGHT = (240, 188, 20, 255), (146, 100, 0, 255), (255, 234, 110, 255)


def background_image(rows):
    height = PAD * 2 + ROW * rows
    image = Image.new("RGBA", (WIDTH * SUPER, height * SUPER), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def at(*values):
        return [v * SUPER for v in values]

    draw.rounded_rectangle(at(0, 0, WIDTH - 1, height - 1), radius=14 * SUPER, fill=EDGE)
    draw.rounded_rectangle(at(3, 3, WIDTH - 4, height - 4), radius=11 * SUPER, fill=FILL)
    for k in range(rows):
        middle = PAD + ROW * k + ROW / 2
        if k:
            draw.line(at(12, PAD + ROW * k, WIDTH - 12, PAD + ROW * k), fill=LINE, width=SUPER)
        x = COIN_X[rows]
        draw.ellipse(at(x - 9, middle - 11, x + 9, middle + 11), fill=GOLD_DARK)
        draw.ellipse(at(x - 7, middle - 9, x + 7, middle + 9), fill=GOLD)
        draw.rounded_rectangle(at(x - 2, middle - 6, x + 2, middle + 6), radius=2 * SUPER, fill=GOLD_LIGHT)
    return image.resize((WIDTH, height), Image.LANCZOS)


def owner_image():
    size = (WIDTH - 8, ROW - 4)
    image = Image.new("RGBA", (size[0] * SUPER, size[1] * SUPER), (0, 0, 0, 0))
    ImageDraw.Draw(image).rounded_rectangle([0, 0, size[0] * SUPER - 1, size[1] * SUPER - 1], radius=10 * SUPER,
                                            fill=OWNER)
    return image.resize(size, Image.LANCZOS)


def digit_image(digit):
    """A white digit with a dark outline on a clear cell."""
    width, height = DIGIT_W * SUPER, DIGIT_H * SUPER
    canvas = Image.new("L", (800, 800))
    ImageDraw.Draw(canvas).text((200, 100), str(digit), font=font(480), fill=255)
    ink = canvas.crop(canvas.getbbox())
    tall = height - 6 * SUPER
    wide = min(round(ink.width * tall / ink.height), width - 4 * SUPER)
    mask = Image.new("L", (width, height))
    mask.paste(ink.resize((wide, tall), Image.LANCZOS), ((width - wide) // 2, 3 * SUPER))
    outline = Image.new("L", (width, height))
    reach = 2 * SUPER
    for dx in (-reach, 0, reach):
        for dy in (-reach, 0, reach):
            outline.paste(255, (dx, dy), mask)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.paste(Image.new("RGBA", (width, height), (20, 20, 40, 255)), mask=outline)
    image.paste(Image.new("RGBA", (width, height), (255, 255, 255, 255)), mask=mask)
    return image.resize((DIGIT_W, DIGIT_H), Image.LANCZOS)


def sprite(template, image, banks=1):
    """A C8 sprite of `image` cut into `banks` equal columns, one bank each."""
    width = image.width // banks
    return c8_sprite(template, image, [(k * width, 0, width, image.height) for k in range(banks)])


def sprites(template):
    """{name: sprite bytes}: "panel" (four rows), "panel_teams" (two), "panel_digits" (bank = digit) and
    "panel_owner". `template` is any vanilla sprite (a face)."""
    digits = Image.new("RGBA", (DIGIT_W * 10, DIGIT_H), (0, 0, 0, 0))
    for n in range(10):
        digits.paste(digit_image(n), (DIGIT_W * n, 0))
    return {"panel": sprite(template, background_image(4)), "panel_teams": sprite(template, background_image(2)),
            "panel_digits": sprite(template, digits, 10), "panel_owner": sprite(template, owner_image())}
