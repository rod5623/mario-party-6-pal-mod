"""tools.lib.board_identity and label.with_bank, on synthetic data."""
import pytest
from PIL import Image

from tools.audio import pdt
from tools.lib import board_identity
from tools.pagoda import label


def test_set_entry_appends_replaces_and_keeps_later_entries():
    assert board_identity.set_entry(["a"], 1, "mine", lambda e: False, "x") == ["a", "mine"]
    assert board_identity.set_entry(["a", "old", "later"], 1, "mine", lambda e: e == "old", "x") == [
        "a", "mine", "later"]
    with pytest.raises(RuntimeError, match="orb list"):
        board_identity.set_entry(["a", "other"], 1, "mine", lambda e: False, "x")
    with pytest.raises(SystemExit):
        board_identity.set_entry([], 1, "mine", lambda e: True, "x")


def test_welcome_record_is_padded_and_names_the_board():
    record = board_identity.welcome_record(bytes(4), ("Welcome to", "Koopa's Tycoon Town"))
    assert b"Koopa\\s\x10Tycoon\x10Town\x1e\x08\xc2\xff" in record
    assert len(record) % 4 == 0


def test_add_track_refuses_a_missing_file(tmp_path):
    track = pdt.Track(1, 100, 0x40, 32000, 16, 2, bytes(8), bytes(8), (bytes(32), bytes(32)))
    with pytest.raises(SystemExit):
        board_identity.add_track(tmp_path / "missing.pdt", 0, track, "x")


def sprite(colours):
    template = {"use": 0, "pats": [(1, 68, 20, label.W, label.H, 0, 0)],
                "layers": [(255, 0, 0, 0, 0, label.W, label.H, 0, 0, 0, 0, 136, 0, 136, 40, 0, 40)],
                "banks": [(1, 0, 0)], "frames": [(0, 1, 0, 0, 0, 0)],
                "bmp": (16, 1, 0, label.W, label.H, 0, 0, 0)}
    return label.build_sprite(template, [Image.new("RGB", (label.W, label.H), c) for c in colours])


RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)


def test_with_bank_appends_then_replaces_keeping_later_labels():
    def blue(labels):
        assert len(labels) == 1
        return Image.new("RGB", (label.W, label.H), BLUE)

    assert label.with_bank(sprite([RED]), 1, blue) == sprite([RED, BLUE])
    assert label.with_bank(sprite([RED, GREEN, RED]), 1, blue) == sprite([RED, BLUE, RED])
    with pytest.raises(RuntimeError):
        label.with_bank(sprite([RED]), 2, blue)
