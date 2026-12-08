"""The hotel bellboy as a flat card: MP6's Koopa Troopa message portrait cut from its background, behind a small
front desk drawn here. It stands at every street hotel (src/REL/w09Dll/hotel.c) and costs a few KB; MP8's 3D bellboy
cost about 150 KB of model memory.
"""
from PIL import Image, ImageDraw

from tools.lib import mpdata
from tools.lib.paths import DATA_ORIG
from tools.mpds import bet_art

ARCHIVE, PORTRAIT_FILE = "win.bin", 26
PORTRAIT_SIZE = (80, 72)
INSIDE = (5, 5, 75, 67)             # within the portrait's white frame
CMPR = 10
CELL = 128                          # pixels of the card's texture
SIZE = 190.0                        # board units: the card's side; hotel.c BELLBOY_LIFT is half of it
BLUE = 8                            # background: this much more blue than red
SUPER = 4


def cut_out(portrait):
    """The portrait without its frame and blue background: blue pixels reached from the edges become clear."""
    image = portrait.crop(INSIDE).convert("RGBA")
    width, height = image.size
    pixels = image.load()
    todo = [(x, y) for x in range(width) for y in (0, height - 1)] + [(x, y) for y in range(height)
                                                                     for x in (0, width - 1)]
    seen = set()
    while todo:
        x, y = todo.pop()
        if (x, y) in seen or not (0 <= x < width and 0 <= y < height):
            continue
        seen.add((x, y))
        red, _, blue, _ = pixels[x, y]
        if blue - red < BLUE:
            continue
        pixels[x, y] = (0, 0, 0, 0)
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return image


def draw_card(portrait):
    """CELL x CELL: the cut-out standing behind the desk, which reaches the bottom edge."""
    big = CELL * SUPER
    card = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    koopa = cut_out(portrait)
    wide = round(big * 0.72)
    koopa = koopa.resize((wide, round(wide * koopa.height / koopa.width)), Image.LANCZOS)
    counter = round(big * 0.66)
    card.alpha_composite(koopa, ((big - wide) // 2, counter + 2 * SUPER - koopa.height))
    draw = ImageDraw.Draw(card)

    def at(*values):
        return [v * SUPER for v in values]

    draw.rounded_rectangle(at(14, 88, 114, 127), radius=5 * SUPER, fill=(120, 24, 32, 255))
    draw.rectangle(at(22, 95, 106, 121), outline=(232, 184, 40, 255), width=3 * SUPER)
    draw.rounded_rectangle(at(8, 82, 120, 91), radius=4 * SUPER, fill=(240, 196, 56, 255))
    return card.resize((CELL, CELL), Image.LANCZOS)


def portrait():
    data, offsets = mpdata.read_archive(DATA_ORIG / ARCHIVE)
    blob = bytes(mpdata.read_file(data, offsets, PORTRAIT_FILE))
    bitmap = mpdata.parse_anm(blob)["bmps"][0]
    if (bitmap["w"], bitmap["h"], bitmap["fmt"]) != (*PORTRAIT_SIZE, CMPR):
        raise RuntimeError(f"{ARCHIVE} file {PORTRAIT_FILE} is not an 80x72 portrait")
    start = bitmap["data_o"]
    return mpdata.decode_cmpr(blob[start:start + bitmap["size"]], *PORTRAIT_SIZE)


def card():
    """The card's HSF model, centred on its origin."""
    return bet_art.quad("bellboy_card", draw_card(portrait()), SIZE, SIZE)
