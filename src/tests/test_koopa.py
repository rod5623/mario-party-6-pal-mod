"""Koopa's Tycoon Town: the space converter, the archive's file list and the REL header (no game files)."""
import re
import struct

import pytest

from tools.koopa import routes, spaces
from tools.lib import extra_boards
from tools.lib.paths import ROOT
from tools.pagoda import spaces as sp
from tools.patches import apply_koopa_archive_patch as archive
from tools.patches import apply_koopa_board_patch as board
from tools.patches import apply_koopa_hooks_patch as hooks
from tools.patches.test_aids import apply_koopa_coins_patch as coins_aid

HEADER = ROOT / "src" / "REL" / "w09Dll" / "koopa.h"


def space(kind=0, flags=0, colour=1, links=()):
    head = struct.pack(">9f", 0, 32, 0, 0, 0, 0, 1, 1, 1)
    return {"head": head, "type": kind, "flags": flags, "colour": colour, "links": list(links)}


def town_like():
    """99 spaces: start 26 -> 1 -> 2 -> ... a loop back to 26, with the shops' keeper nodes 86 and 87 off it."""
    keepers = {86, 87}
    loop = [spaces.START] + [i for i in range(1, spaces.SPACES + 1) if i not in keepers and i != spaces.START]
    table = {i: space() for i in range(1, spaces.SPACES + 1)}
    for here, onward in zip(loop, loop[1:] + loop[:1]):
        table[here]["links"] = [onward]
    table[spaces.START].update(type=sp.TYPE_START, colour=0)
    for shop, keeper in zip(spaces.SHOPS, (87, 86)):
        table[shop]["colour"] = spaces.KIND_SHOP
        table[shop]["links"].append(keeper)
        table[keeper].update(type=sp.TYPE_SHOP, colour=0)
    table[2].update(colour=8, flags=0x40000)
    table[20].update(colour=4, flags=0xC000)
    return [table[i] for i in range(1, spaces.SPACES + 1)]


def test_convert_maps_mp8_kinds_and_keeps_flags():
    out = spaces.convert(town_like())
    assert out[2 - 1]["colour"] == spaces.KIND_ORB and out[2 - 1]["flags"] == 0x40000
    assert out[20 - 1]["colour"] == spaces.KIND_HAPPENING and out[20 - 1]["flags"] == spaces.LUCKY | 0xC000
    assert not any(s["colour"] == 7 for s in out)       # no Star space
    assert [i for i, s in enumerate(out, 1) if s["flags"] & spaces.LUCKY] == [20]
    assert sp.parse(sp.build(out))[spaces.START - 1]["type"] == sp.TYPE_START


def streets_like():
    """MP8's second table's shape: two chains, records 1-9 and 10-17, then the two entry nodes."""
    out = [space(links=[n + 1] if n not in spaces.STREET_ENDS else []) for n in range(1, 18)]
    return out + [space(colour=0, links=[10]), space(colour=0, links=[1])]


def test_the_secret_streets_follow_the_main_table_and_lead_back_to_it():
    out = spaces.add_streets(spaces.convert(town_like()), streets_like())
    assert len(out) == spaces.SPACES + spaces.STREET_RECORDS == 118
    assert out[100 - 1]["links"] == [101]
    assert out[108 - 1]["links"] == [98] and out[116 - 1]["links"] == [99]
    found = defines()       # record 19 leads into the right street, record 18 into the left one
    assert (found["STREET_RIGHT_START"], found["STREET_LEFT_START"]) == (spaces.SPACES + 19, spaces.SPACES + 18)
    assert out[found["STREET_RIGHT_START"] - 1]["links"] == [100]
    assert out[found["STREET_LEFT_START"] - 1]["links"] == [109]
    with pytest.raises(RuntimeError):
        spaces.add_streets(spaces.convert(town_like()), streets_like()[:-1])


def test_the_drives_header_measures_and_lists_each_drive():
    points = routes.measure([(0, 0), (30, 40), (30, 100)])
    assert points == [(0, 0, 0), (30, 40, 50), (30, 100, 110)]
    out = routes.header([(points, 1, 2)], [(points[:2], 0, 1)])
    assert "#define TAXI_DRIVES 1" in out and "    { 0, 3, 1, 2 }," in out and "    { 3, 2, 0, 1 }," in out
    with pytest.raises(RuntimeError):
        routes.measure([(0, 0), (70000, 0)])


def test_convert_rejects_another_table():
    with pytest.raises(RuntimeError, match="expected 99"):
        spaces.convert(town_like()[:-1])


def test_a_table_already_using_the_lucky_flag_is_rejected():
    table = town_like()
    table[5 - 1]["flags"] = spaces.LUCKY
    with pytest.raises(RuntimeError, match="Lucky flag"):
        spaces.convert(table)


def test_a_dead_end_is_rejected():
    table = town_like()
    table[10 - 1]["links"] = []
    with pytest.raises(RuntimeError, match="dead end"):
        spaces.convert(table)


def test_a_shop_must_link_last_to_its_keeper():
    table = town_like()
    table[40 - 1]["links"].reverse()
    with pytest.raises(RuntimeError, match="space 40"):
        spaces.convert(table)


def test_the_keeper_moves_out_and_up():
    def head(x, y, z):
        return struct.pack(">9f", x, y, z, 0, 0, 0, 1, 1, 1)
    moved = spaces.keeper_head(head(100, 32, 100), head(100, 32, -100))
    assert struct.unpack(">9f", moved)[:3] == (100, 52, 100 - spaces.KEEPER_DISTANCE)
    far = spaces.keeper_head(head(0, 32, 0), head(600, 32, 0))
    assert struct.unpack_from(">3f", far) == (600, 52, 0)


def test_the_view_area_reaches_the_secret_hotels():
    source = (HEADER.parent / "hotel.c").read_text(encoding="utf-8")
    table = source[source.index("hotelPos[HOTEL_LOTS][2] = {"):source.index("};", source.index("hotelPos[HOTEL"))]
    lots = [(float(x), float(z)) for x, z in re.findall(r"\{ (-?[\d.]+)f, (-?[\d.]+)f \}", table)]
    assert len(lots) == 7 and tuple(lots[5:]) == spaces.SECRET_HOTELS
    reach = spaces.view_positions(town_like())
    assert min(p[0] for p in reach) == -6180 and max(p[0] for p in reach) == 6510


def defines():
    return {name: int(value, 0) for name, value in
            re.findall(r"^#define (\w+) (0x[0-9A-Fa-f]+|\d+)\b", HEADER.read_text(encoding="utf-8"), re.M)}


@pytest.mark.parametrize("prefix, files", [("FILE_", archive.BOARD_FILES), ("PLAY_", archive.PLAY_FILES)])
def test_header_matches_the_archives(prefix, files):
    found = {name: value for name, value in defines().items() if name.startswith(prefix)}
    assert found == archive.indices(files)


def test_every_mp8_file_is_in_one_archive_or_left_out_on_purpose():
    used = [source[1] for files in (archive.BOARD_FILES, archive.PLAY_FILES) for _, sources in files
            for source in sources if source[0] == "w05"]
    assert len(used) == len(set(used))
    # 29: a walk the Bandit's scene has no use for. 36-46: the bellboy, drawn as a card instead
    # 58-59: the propeller character, seen in none of the recordings (Bowser drives his own cab)
    # 49-55: the taxi driver's other motions. 82-101: Darts' sprites, until Darts is built
    assert set(range(104)) - set(used) == {1, 10, 29, *range(36, 47), *range(49, 60), 63, *range(82, 104)}


def test_header_matches_the_patches():
    found = defines()
    assert found["MASU_LUCKY"] == spaces.LUCKY
    assert f"#define MES(n) (0x{archive.BANK:04X}0000 | (n))" in HEADER.read_text(encoding="utf-8")
    assert archive.BANK == extra_boards.NEXT_MESSAGE_BANK - 1
    assert found["BOARD_NO"] == extra_boards.KOOPAS_TYCOON_TOWN.board_no == archive.BOARD.board_no == board.BOARD.board_no


def test_math_h_comes_after_the_address_names():
    """Included before p01_names.h renames atan2, its prototype is lost and the REL reads the result as an int."""
    header = HEADER.read_text(encoding="utf-8")
    assert header.index('#include "p01_names.h"') < header.index('#include "math.h"')
    for source in HEADER.parent.glob("*.c"):
        assert '#include "math.h"' not in source.read_text(encoding="utf-8"), source.name


def test_both_paths_fit_the_boards_slot():
    for name in (archive.ARCHIVE, archive.PLAY_ARCHIVE):
        assert len(f"data/{name}") < archive.PATH_SIZE
    assert archive.PLAY_PATH_ADDRESS + archive.PATH_SIZE <= extra_boards.DATA_PATHS_END


def test_description_fits_the_vanilla_empty_records():
    assert board.pages.DESC_FIRST + extra_boards.index(board.BOARD.board_no) == 17 < board.DESC_RECORDS
    assert all(len(line) <= 24 for line in board.DESCRIPTION.split("\n"))


def test_coins_stand_on_blue_red_question_and_dk_spaces_only():
    records = [space(colour=c) for c in (0, 1, 2, 3, 6, 8, 9)]
    assert spaces.coin_spaces(records) == [2, 3, 4, 5]
    out = spaces.coin_header([2, 100])
    assert "#define COIN_SPACES 2" in out and f"#define MAIN_SPACES {spaces.SPACES}" in out and "    2, 100\n" in out


def test_coin_test_aid_word_is_the_rels_and_past_the_hooks():
    word = re.search(r"#define KOOPA_COINS_TEST \(\*\(u32 \*\)(0x[0-9A-F]+)\)", HEADER.read_text(encoding="utf-8"))
    assert int(word[1], 16) == coins_aid.WORD
    assert hooks.LUCKY_CAVE + 0x40 <= coins_aid.WORD < hooks.CODE_END
