"""Board 13's pause logo / name card and results label (apply_koopa_identity_patch.py).

The pause logo (MP6 shows the same sprite as the opening name card) is the user's MP8 board card
(paths.KOOPA_CARD): its rounded frame, without the checkerboard around it that is part of the picture. The results
label is the logo's own lettering (tools.koopa.logo_art), one word per line.
"""
import numpy as np
from PIL import Image

from tools.koopa import logo_art
from tools.lib.board_identity import LOGO_SIZE

CARD_FIT = (252, 200)
BLACK, PALE = 40, 225       # outside the card: the black border and the white / light grey checkerboard
PALE_SPREAD = 12
LINE_BOXES = ((8, 2, 128, 21), (8, 19, 128, 38))        # on the 136x40 label


def cut_card(picture):
    """The card on transparency, cropped to its frame."""
    from scipy import ndimage      # here: importing scipy lists the working directory

    rgb = np.asarray(picture.convert("RGB")).astype(int)
    high, low = rgb.max(axis=2), rgb.min(axis=2)
    outside = (high < BLACK) | ((low > PALE) & (high - low < PALE_SPREAD))
    labels, _ = ndimage.label(outside)
    edge = np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])
    inside = ~np.isin(labels, edge[edge != 0])
    labels, _ = ndimage.label(inside)
    inside = labels == 1 + np.argmax(np.bincount(labels.ravel())[1:])       # only the card, no stray specks
    out = picture.convert("RGBA")
    out.putalpha(Image.fromarray((inside * 255).astype(np.uint8)))
    return out.crop(out.getchannel("A").getbbox())


def logo(picture):
    """The 256x240 sprite: the card, as large as CARD_FIT allows, in the middle."""
    card = cut_card(picture)
    scale = min(CARD_FIT[0] / card.width, CARD_FIT[1] / card.height)
    card = card.resize((round(card.width * scale), round(card.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGBA", LOGO_SIZE, (0, 0, 0, 0))
    canvas.alpha_composite(card, ((LOGO_SIZE[0] - card.width) // 2, (LOGO_SIZE[1] - card.height) // 2))
    return canvas


def results_label(pill, logo_picture):
    """The 136x40 results label: the logo's two words on `pill`."""
    canvas = pill.convert("RGBA")
    for (word, _), (x0, y0, x1, y1) in zip(logo_art.words(logo_picture), LINE_BOXES):
        word = word.copy()
        word.thumbnail((x1 - x0, y1 - y0), Image.LANCZOS)
        canvas.alpha_composite(word, (x0 + (x1 - x0 - word.width) // 2, y0 + (y1 - y0 - word.height) // 2))
    return canvas.convert("RGB")
