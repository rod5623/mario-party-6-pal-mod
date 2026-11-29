"""Bowser's Pinball Machine's board select art provider (tools.lib.board_select_files).

MPDS has no MP6-style select pictures, so they are made from a top-down render of the converted board model
(`python -m tools.scripts.hsf_preview ... --tilt 90`, saved as SOURCE by tools.scripts.mpds_model's folder), cropped
square around the board and fed through the same octagon / half-disc code as Pagoda Peak's (tools.pagoda.select_art).
The banner is the name in plain lettering (no MPDS lettering has been extracted): a placeholder.
"""
from PIL import Image, ImageDraw, ImageFont

from tools.lib.board_select_files import BoardArt
from tools.mpds.board_hsf import OUT
from tools.pagoda import select_art

SOURCE = OUT / "bmap_05_LZ" / "entry_20" / "model_preview_90.png"
BOARD_BOX = (315, 10, 965, 660)        # the board and its side lights in the 1200x748 render
RENDER_SIZE = 2000                     # select_art's crops are measured on a 2000 px render
NAME = "Bowser's Pinball Machine"
TEXT_FILL, TEXT_OUTLINE = (255, 214, 64), (90, 20, 20)


def available():
    return SOURCE.exists()


def render():
    """A RENDER_SIZE square of the board, as select_art.square expects of Pagoda Peak's render."""
    return Image.open(SOURCE).convert("RGB").crop(BOARD_BOX).resize((RENDER_SIZE, RENDER_SIZE), Image.LANCZOS)


def font(size):
    for name in ("impact.ttf", "arialbd.ttf", "C:/Windows/Fonts/impact.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def lettering(text=NAME, height=64):
    """The name in yellow with a dark outline on a transparent background, cropped to the letters."""
    canvas = Image.new("RGBA", (height * len(text), height * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.text((height // 2, height // 2), text, font=font(height), fill=TEXT_FILL, stroke_width=max(2, height // 12),
              stroke_fill=TEXT_OUTLINE)
    return canvas.crop(canvas.getbbox())


def art(icons, disc):
    picture = render()
    day, night = select_art.disc_pictures(picture, disc)
    name = lettering()
    return BoardArt(icon=select_art.icon_picture(picture, icons), day=day, night=night,
                    banner=lambda language_file, size: select_art.banner_picture(name, size))
