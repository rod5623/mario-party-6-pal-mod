"""apply_pinball_identity_patch and the earlier steps' acceptance of its entries, on synthetic data."""
import struct

import pytest
from PIL import Image, ImageDraw

from tools.lib import minigame_port
from tools.mpds import identity_art
from tools.pagoda import label
from tools.patches import apply_pinball_identity_patch as identity


def row(orb):
    return bytes([orb]) + bytes(15)


def test_orb_list_drops_only_the_snack():
    out = identity.orb_list(row(0x00) + row(0x19) + row(0x1E) + row(0xFF))
    assert out == row(0x00) + row(0x19) + row(0xFF)


def test_orb_list_makes_only_the_mushrooms_rarer():
    def weighted(orb):
        return bytes([orb, 5, 5, 5]) + bytes([0, 5, 10, 15, 20, 25, 30, 0, 5, 10, 15, 20])
    out = identity.orb_list(weighted(0x03) + weighted(0x05) + row(0x1E) + row(0xFF))
    assert out[:16] == bytes([3, 5, 5, 5]) + bytes([0, 3, 7, 10, 13, 16, 20, 0, 3, 7, 10, 13])
    assert out[16:32] == weighted(0x05)


def test_orb_list_rejects_a_list_without_the_snack():
    with pytest.raises(RuntimeError):
        identity.orb_list(row(0x00) + row(0xFF))


def test_welcome_record_names_the_board_and_is_padded():
    record = identity.welcome_record(bytes.fromhex("00150003"))
    assert record.startswith(bytes.fromhex("00150003"))
    assert b"Bowser\\s\x10Pinball\x10Machine\x1e\x08\xc2\xff" in record
    assert len(record) % 4 == 0


def test_logo_keeps_the_emblem_and_drops_the_background():
    picture = Image.new("RGB", identity_art.SOURCE_SIZE, (240, 120, 230))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((400, 300, 700, 500), fill=(130, 40, 160))
    draw.rectangle((500, 360, 600, 440), fill=(250, 100, 250))      # enclosed by the emblem: kept
    out = identity_art.logo(picture)
    assert out.size == identity_art.SIZE
    assert out.getpixel((0, 0))[3] == 0
    assert out.getpixel((128, 120))[3] == 255


def test_results_label_is_a_label():
    pill = Image.new("RGB", identity_art.LABEL, (230, 115, 255))
    assert identity_art.results_label(pill).size == identity_art.LABEL


def sprite(colours):
    """A label sprite with one flat label per colour."""
    template = {"use": 0, "pats": [(1, 68, 20, label.W, label.H, 0, 0)],
                "layers": [(255, 0, 0, 0, 0, label.W, label.H, 0, 0, 0, 0, 136, 0, 136, 40, 0, 40)],
                "banks": [(1, 0, 0)], "frames": [(0, 1, 0, 0, 0, 0)],
                "bmp": (16, 1, 0, label.W, label.H, 0, 0, 0)}
    return label.build_sprite(template, [Image.new("RGB", (label.W, label.H), c) for c in colours])


def test_starts_with_means_more_labels_after_the_same_ones():
    short = sprite([(255, 0, 0), (0, 255, 0)])
    assert label.starts_with(sprite([(255, 0, 0), (0, 255, 0), (0, 0, 255)]), short)
    assert not label.starts_with(short, short)
    assert not label.starts_with(sprite([(0, 0, 255), (0, 255, 0), (255, 0, 0)]), short)
    assert struct.unpack_from(">h", short)[0] == 2


def test_followed_run_finds_thumbnails_with_files_after_them():
    files = [b"x", b"a", b"b", b"logo"]
    assert minigame_port.followed_run(files.__getitem__, len(files), [b"a", b"b"]) == 1
    assert minigame_port.followed_run(files.__getitem__, 3, [b"a", b"b"]) is None       # they end the archive
    assert minigame_port.followed_run(files.__getitem__, len(files), [b"a", b"c"]) is None
