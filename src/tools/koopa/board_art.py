"""Koopa's Tycoon Town's board select art provider (tools.lib.board_select_files).

Both pictures are the user's (src/orig/koopa/, git-ignored): a render of MP8's board (render.png) for the octagon
icon and the half disc, by night the same picture tinted (select_art.night), and MP8's logo (logo.png), whose
lettering tools.koopa.logo_art sets on one line for the banner. The banner is BANNER_WIDTH wide, wider than the
vanilla 248, so the one line stays readable.
"""
from PIL import Image

from tools.lib.board_select_files import BoardArt
from tools.lib.paths import KOOPA_LOGO, KOOPA_RENDER
from tools.koopa import logo_art
from tools.mpds.board_art import RENDER_SIZE
from tools.pagoda import select_art

BANNER_WIDTH = 320
RENDER_BORDER = 11          # black columns down the left of the render


def available():
    return KOOPA_RENDER.exists() and KOOPA_LOGO.exists()


def town_square():
    """The middle square of the render, at the size select_art's crops are measured on."""
    render = Image.open(KOOPA_RENDER).convert("RGB")
    render = render.crop((RENDER_BORDER, 0, *render.size))
    side = min(render.size)
    left, top = (render.width - side) // 2, (render.height - side) // 2
    return render.crop((left, top, left + side, top + side)).resize((RENDER_SIZE, RENDER_SIZE), Image.LANCZOS)


def art(icons, disc):
    picture = town_square()
    day, night = select_art.disc_pictures(picture, disc)
    name = logo_art.one_line(Image.open(KOOPA_LOGO))
    return BoardArt(icon=select_art.icon_picture(picture, icons), day=day, night=night,
                    banner=lambda language_file, size: select_art.banner_picture(name, (BANNER_WIDTH, size[1])))
