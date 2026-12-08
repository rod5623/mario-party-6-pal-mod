"""Board 13's car sounds (apply_koopa_car_sounds_patch): the track numbers koopa.h plays and the loop's making."""
import array
import re

import pytest

from tools.lib import extra_boards
from tools.lib.paths import ROOT
from tools.patches import apply_koopa_car_sounds_patch as cars


def test_koopa_h_plays_the_patch_tracks():
    header = (ROOT / "src" / "REL" / "w09Dll" / "koopa.h").read_text()
    for name, track in (("STREAM_CAR_ARRIVE", cars.ARRIVE_TRACK), ("STREAM_CAR_MOVE", cars.MOVE_TRACK)):
        assert int(re.search(rf"#define {name} (\d+)", header).group(1)) == track
    assert cars.ARRIVE_TRACK == extra_boards.KOOPAS_TYCOON_TOWN.music_track + 1
    assert cars.MOVE_TRACK == cars.ARRIVE_TRACK + 1


def test_trim_drops_only_the_quiet_ends():
    samples = array.array("h", [0, 5, 2000, 0, -3000, 7, 0])
    assert list(cars.trim(samples)) == [2000, 0, -3000]
    with pytest.raises(ValueError):
        cars.trim(array.array("h", [0, 1]))


def test_loop_joins_the_end_to_the_start():
    samples = array.array("h", range(0, 1000, 10))
    loop = cars.seamless(samples, 10)
    assert len(loop) == len(samples) - 10
    assert loop[0] == samples[-10]          # follows on from the loop's last sample
    assert loop[-1] == samples[-11]
    assert list(loop[10:]) == list(samples[10:-10])
    assert len(cars.repeated(loop, 200)) == 3 * len(loop)
