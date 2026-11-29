"""Pagoda Peak's board select art provider (tools.lib.board_select_files): the pictures of select_art.py's docstring."""
from tools.lib.board_select_files import BoardArt
from tools.pagoda import label, select_art


def art(icons, disc):
    """The icon and half-disc pictures from the user's render, and MP7's "Pagoda Peak" lettering as the banner."""
    render = select_art.load_render()
    day, night = select_art.disc_pictures(render, disc)
    return BoardArt(icon=select_art.icon_picture(render, icons), day=day, night=night,
                    banner=lambda language_file, size: select_art.banner_picture(label.mp7_name(language_file), size))
