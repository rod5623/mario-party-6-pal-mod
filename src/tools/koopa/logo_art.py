"""MP8's Tycoon Town lettering, cut from the user's picture of the logo (paths.KOOPA_LOGO), on one line.

The picture is the two-line logo over its emblem, on a checkerboard that is part of the picture. Every letter has a
closed light grey rim, so a letter is what that rim encloses; its dark outline and drop shadow are drawn again.
All the boxes below are measured on a LOGO_SIZE picture.
"""
import numpy as np
from PIL import Image

LOGO_SIZE = (825, 310)
RIM_SPREAD = 30                     # the rim is grey: its channels differ by less than this ...
RIM_LIGHT = (130, 236)              # ... and its brightest one is in this range (the checkerboard is lighter)
# "Koopa's": rim pieces of at least this many pixels starting below TOP (the emblem's wings are above or smaller)
KOOPA_BOX, KOOPA_PIECE, KOOPA_TOP = (240, 60, 585, 146), 300, 60
TYCOON_BOX = (96, 140, 726, 232)    # "Tycoon Town": nothing but letters in here survives the opening
SPECK = 500                         # filled pieces of fewer pixels are emblem details
KOOPA_BASELINE, TYCOON_BASELINE = 134, 216
KOOPA_SCALE = 1.2                   # "Koopa's" is set smaller than "Tycoon Town"
WORD_GAP = 26
OUTLINE, SHADOW = 5, 4              # pixels of dark edge around a letter, and how far its shadow drops
EDGE = (52, 42, 14)


def _disc(radius):
    y, x = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    return np.hypot(x, y) <= radius + 0.2


def _rim(rgb):
    high, low = rgb.max(axis=2).astype(int), rgb.min(axis=2).astype(int)
    return (high - low < RIM_SPREAD) & (high > RIM_LIGHT[0]) & (high < RIM_LIGHT[1])


def _in_box(mask, box):
    x0, y0, x1, y1 = box
    out = np.zeros_like(mask)
    out[y0:y1, x0:x1] = mask[y0:y1, x0:x1]
    return out


def _big_pieces(mask, smallest, top=0):
    """The connected pieces of `mask` with at least `smallest` pixels whose first row is `top` or lower."""
    from scipy import ndimage      # here: importing scipy lists the working directory

    labels, _ = ndimage.label(mask, np.ones((3, 3)))
    keep = [i for i, area in enumerate(ndimage.find_objects(labels), 1)
            if area[0].start >= top and (labels[area] == i).sum() >= smallest]
    return np.isin(labels, keep)


def letter_masks(rgb):
    """(mask of "Koopa's", mask of "Tycoon Town") of the logo's pixels, an (h, w, 3) array."""
    from scipy import ndimage      # here: importing scipy lists the working directory

    rim = _rim(rgb)
    masks = []
    for box, pieces in ((KOOPA_BOX, True), (TYCOON_BOX, False)):
        mask = _in_box(rim, box)
        if pieces:
            mask = _big_pieces(mask, KOOPA_PIECE, KOOPA_TOP)
        mask = ndimage.binary_fill_holes(ndimage.binary_closing(mask, _disc(2)))
        masks.append(_big_pieces(ndimage.binary_opening(mask, _disc(2)), SPECK))
    return tuple(masks)


def _word(rgb, mask, baseline, scale):
    """(RGBA word with its dark edge, rows from its top to its baseline)."""
    from scipy import ndimage      # here: importing scipy lists the working directory

    edge = ndimage.binary_dilation(mask, _disc(OUTLINE))
    edge |= np.roll(edge, SHADOW, axis=0)
    mask = ndimage.binary_erosion(mask)         # the outermost pixels are blends with the checkerboard
    out = np.zeros((*mask.shape, 4), np.uint8)
    out[edge] = (*EDGE, 255)
    out[mask, :3] = rgb[mask]
    word = Image.fromarray(out)
    box = word.getchannel("A").getbbox()
    word = word.crop(box)
    word = word.resize((round(word.width * scale), round(word.height * scale)), Image.LANCZOS)
    return word, round((baseline - box[1]) * scale)


def words(logo):
    """The logo's "Koopa's" and "Tycoon Town", as [(RGBA word, rows from its top to its baseline)]."""
    if logo.size != LOGO_SIZE:
        logo = logo.resize(LOGO_SIZE, Image.LANCZOS)
    rgb = np.asarray(logo.convert("RGB"))
    koopa, tycoon = letter_masks(rgb)
    return [_word(rgb, koopa, KOOPA_BASELINE, KOOPA_SCALE), _word(rgb, tycoon, TYCOON_BASELINE, 1)]


def one_line(logo):
    """"Koopa's Tycoon Town" in the logo's lettering on one line, on transparency, at the logo's resolution."""
    parts = words(logo)
    above = max(rise for _, rise in parts)
    height = above + max(word.height - rise for word, rise in parts)
    canvas = Image.new("RGBA", (sum(word.width for word, _ in parts) + WORD_GAP, height), (0, 0, 0, 0))
    x = 0
    for word, rise in parts:
        canvas.alpha_composite(word, (x, above - rise))
        x += word.width + WORD_GAP
    return canvas
