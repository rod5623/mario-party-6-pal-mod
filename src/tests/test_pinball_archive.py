"""Board 12's archive and REL: pinball.h matches apply_pinball_archive_patch, the data dir row and the view-board mesh."""
import re
import struct

import pytest

from tools.lib import extra_boards, hsf_write, minigame_port
from tools.lib.dol import dol_offset
from tools.lib.minigames import DATA_DIR_SLOTS, DATA_DIR_TABLE
from tools.lib.paths import ROOT
from tools.mpds import bet_art, scroll, spaces
from tools.patches import apply_pinball_archive_patch as archive
from tools.patches import apply_pinball_friend_patch as friend

HEADER = (ROOT / "src" / "REL" / "w08Dll" / "pinball.h").read_text()
TERMINATOR = struct.pack(">Ii", 0, -1)


def define(name):
    return int(re.search(rf"#define {name} +(0x[0-9A-F]+|\d+)", HEADER)[1], 0)


def test_header_matches_the_archive_and_the_spaces():
    files = {m[1]: int(m[2]) for m in re.finditer(r"#define (FILE_\w+) (\d+)", HEADER)}
    assert files == {name: i for i, (name, _) in enumerate(archive.FILES)}
    assert define("BOARD_NO") == archive.BOARD.board_no
    assert define("MASU_STAR_SPOT") == spaces.STAR_SPOT
    assert define("MASU_SPOT_SHIFT") == spaces.STAR_SHIFT
    assert define("MASU_SPOT_MASK") == spaces.STAR_MASK
    assert define("STAR_SPOTS") == len(spaces.STAR_SPOTS)


def test_header_matches_the_friend_patch_and_spaces():
    assert define("MASU_FRIEND") == spaces.FRIEND
    assert int(re.search(r"PINBALL_FRIEND_HOOK \(\*\(u32 \*\)(0x[0-9A-F]+)\)", HEADER)[1], 0) == friend.HOOK_WORD
    assert define("MES_FRIEND_CHOOSE") == friend.BANK << 16
    assert define("MES_FRIEND_COINS") == (friend.BANK << 16) + 1
    assert len(friend.friend_records()) == 2


def test_event_spaces_and_messages_match_the_board():
    board = (ROOT / "src" / "REL" / "w08Dll" / "board.c").read_text()
    cases = {int(n) for n in re.findall(r"case (\d+):", board)}
    # MPDS's green nodes, plus one
    green = {n + 1 for n in (11, 12, 22, 24, 41, 42, 46, 47, 48, 51, 52, 53, 54, 55, 56, 57)}
    assert cases == green
    names = ("FLIPPER", "CANNON", "PLUNGER", "STAR_ZONE", "BOWSER_ZONE", "FLAME", "FLAME_NOTHING", "STAR_REWARD")
    assert [define(f"MES_{name}") for name in names] == [(friend.BANK << 16) + i for i in range(2, 10)]
    wheel = ("INTRO", "NO_COINS", "WAGER", "SECTION", "SPIN", "HIT", "WIN2", "WIN3", "WIN5")
    assert [define(f"MES_WHEEL_{name}") for name in wheel] == [(friend.BANK << 16) + i for i in range(10, 19)]
    spinner = ("INTRO", "STOP", "MISS", "GREAT", "AMAZING")
    assert [define(f"MES_SPINNER_{name}") for name in spinner] == [(friend.BANK << 16) + i for i in range(19, 24)]
    extra = ("CANNON_HELP", "STAR_GOOD", "STAR_HERE", "FLAME_LAUGH", "FLAME_NAME")
    assert [define(f"MES_{name}") for name in extra] == [(friend.BANK << 16) + i for i in range(24, 29)]
    assert len(friend.records()) == 35
    # Bowser's lines are indented past his portrait; the bank a re-run may replace differs only there
    old, new = friend.previous_records(), friend.records()
    assert len(old) == 29 and [i for i in range(29) if old[i] != new[i]] == list(friend.BOWSER_SAYS)
    for i in friend.BOWSER_SAYS:
        body = new[i][4:].split(b"\xff")[0]
        assert all(part.startswith(b"    ") for part in body.split(b"\n")), i
    assert define("MASU_SPINNER") == 15 + 1 and define("MASU_STAR_ZONE") == 62 + 1


def test_the_rel_gives_bowser_the_indented_lines():
    rel = "".join((ROOT / "src" / "REL" / "w08Dll" / f"{name}.c").read_text() for name in ("flame", "plunger"))
    said = {define(f"MES_{name}") & 0xFFFF for name in re.findall(r"PinballSayAs\(MES_(\w+), SPEAKER_BOWSER\)", rel)}
    assert said == set(friend.BOWSER_SAYS)


def test_friend_draw_cave_branches():
    words = friend.cave_words()
    back = len(words) - 1
    for i, word in enumerate(words[:back]):
        if word >> 26 == 16:                       # conditional branches skip to the jump back
            assert i + (word & 0xFFFC) // 4 == back
    assert friend.CAVE + 4 * len(words) <= friend.CAVE_END


def test_only_the_blue_face_turns_amber():
    assert friend.amber((20, 40, 200, 255)) == (200, 146, 10, 255)
    assert friend.amber((230, 200, 60, 255)) == (230, 200, 60, 255)      # the gold rim
    starts, length = friend.cell_bytes(friend.FRIEND_CELL)
    assert (len(starts), length) == (16, 512) and starts[0] == (32 * 64 + 32) * 32


def test_friend_icon_is_two_mirrored_figures():
    icon = friend.friend_icon()
    assert icon.size == (friend.CELL, friend.CELL) and icon.getpixel((0, 0))[3] == 0
    for x in (23, friend.CELL - 24):
        assert icon.getpixel((x, 22))[:3] == friend.ICON_FILL[:3]      # inside each head
    left, top, right, bottom = icon.getchannel("A").getbbox()
    assert abs(left - (friend.CELL - right)) <= 1 and top >= 8 and bottom <= 56


def test_the_first_star_is_at_the_top_of_the_board():
    first = spaces.STAR_SPOTS[define("FIRST_SPOT"):define("FIRST_SPOT") + define("FIRST_SPOTS")]
    assert first == (25, 28, 31, 38)


def table(rows_before):
    """A fake DOL holding only the data dir table: `rows_before` used rows, then the terminator."""
    dol = bytearray(0x100 + 8 * DATA_DIR_SLOTS)
    struct.pack_into(">I", dol, 0x00, 0x100)                 # text section 0: offset, address, size
    struct.pack_into(">I", dol, 0x48, DATA_DIR_TABLE)
    struct.pack_into(">I", dol, 0x90, 8 * DATA_DIR_SLOTS)
    start = dol_offset(dol, DATA_DIR_TABLE)
    for i in range(rows_before):
        struct.pack_into(">Ii", dol, start + 8 * i, 0x80300000 + i, -1)
    dol[start + 8 * rows_before:start + 8 * rows_before + 8] = TERMINATOR
    return dol


def row(dol, number):
    start = dol_offset(dol, DATA_DIR_TABLE + 8 * number)
    return bytes(dol[start:start + 8])


def test_dir_row_is_appended_once():
    address = extra_boards.data_path_address(12)
    dol = table(302)
    assert archive.add_dir(dol, address) == 302
    assert row(dol, 302) == struct.pack(">Ii", address, -1)
    assert row(dol, 303) == TERMINATOR
    again = bytearray(dol)
    assert archive.add_dir(again, address) == 302
    assert again == dol


def test_the_ports_accept_the_board_row_on_a_re_run():
    address = extra_boards.data_path_address(12)
    dol = table(302)
    archive.add_dir(dol, address)
    ports = [row(dol, n) for n in range(minigame_port.FIRST_DIR, 302)]
    before = bytes(dol)
    minigame_port.append_rows(dol, DATA_DIR_TABLE, minigame_port.FIRST_DIR, ports, 8, minigame_port.ends_dirs, "dirs")
    assert bytes(dol) == before
    with pytest.raises(RuntimeError):
        minigame_port.append_rows(table(302), DATA_DIR_TABLE, 262, ports[:-1], 8, minigame_port.ends_dirs, "dirs")


def test_scroll_mesh_has_a_closed_grid_with_an_outer_border():
    positions = [(-2424.0, 0.0, -5192.0), (1992.0, 352.0, 8.0)]
    blob = scroll.scroll_mesh(positions)
    model = hsf_write.read(blob)
    (root,) = model["objects"]
    assert root["kind"] == 2 and root["parent"] == -1
    xs = [c[0][0] for _, corners in root["triangles"] for c in corners]
    zs = [c[0][2] for _, corners in root["triangles"] for c in corners]
    assert (min(xs), max(xs)) == (-2424 - scroll.MARGIN, 1992 + scroll.MARGIN)
    assert (min(zs), max(zs)) == (-5192 - scroll.MARGIN, 8 + scroll.MARGIN)
    edges = {}
    for _, corners in root["triangles"]:
        a, b, c = (corner[0] for corner in corners)
        assert (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]) > 0     # faces up
        for edge in ((a, b), (b, c), (c, a)):
            edges[edge] = edges.get(edge, 0) + 1
    assert set(edges.values()) == {1}
    # the camera limit divides by the stored face normal
    offset, count = model["head"]["face"]
    _, faces, data = struct.unpack_from(">IiI", blob, offset)
    for i in range(faces):
        assert struct.unpack_from(">3f", blob, offset + 12 * count + data + 0x30 * i + 0x24) == (0.0, 1.0, 0.0)
    border = [(a, b) for a, b in edges if (b, a) not in edges]
    assert border and all(a[0] == b[0] and a[0] in (min(xs), max(xs)) or a[2] == b[2] and a[2] in (min(zs), max(zs))
                          for a, b in border)


def test_wager_box_places_match_the_rel():
    source = (ROOT / "src" / "REL" / "w08Dll" / "bet.c").read_text()
    places = [float(re.search(rf"#define {name} +([0-9.]+)f", source)[1]) for name in ("BET_TENS_X", "BET_ONES_X")]
    assert places == [bet_art.TENS_X, bet_art.ONES_X]
    assert hsf_write.read(bet_art.panel()) and hsf_write.read(bet_art.digit(7))
