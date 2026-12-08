"""tools.lib.extra_boards: the registry's invariants, and that the scripts sized from it agree."""
import struct
from unittest import mock

import pytest

from tools.lib import extra_boards as eb
from tools.lib import minigame_port, minigames
from tools.mp5port import games as mp5_games
from tools.mp7port import games as mp7_games
from tools.patches import apply_clone_board_patch as clone
from tools.patches import apply_pagoda_board_patch as board
from tools.patches import apply_pagoda_peak_patch as peak
from tools.patches import apply_party_pages_patch as pages


def test_board_numbers_are_unique_ascending_from_11():
    numbers = [b.board_no for b in eb.BOARDS]
    assert numbers[0] == eb.FIRST_BOARD_NO == 11
    assert numbers == sorted(set(numbers))
    assert numbers == list(range(11, 11 + len(numbers)))
    assert numbers[-1] <= eb.MAX_BOARD_NO


def test_per_board_numbers_do_not_collide():
    for field in ("overlay", "data_dir", "music_track", "logo_file", "welcome_record", "orb_file", "label_bank",
                  "rel_name", "src_folder", "module"):
        values = [getattr(b, field) for b in eb.BOARDS if getattr(b, field) is not None]
        assert len(values) == len(set(values)), field


def test_next_free_numbers_are_past_every_row():
    assert all(b.logo_file < eb.NEXT_LOGO_FILE for b in eb.BOARDS if b.logo_file)
    assert all(b.welcome_record < eb.NEXT_WELCOME_RECORD for b in eb.BOARDS if b.welcome_record)
    assert all(b.label_bank < eb.NEXT_LABEL_BANK for b in eb.BOARDS if b.label_bank)
    assert all(b.orb_file < eb.NEXT_ORB_FILE for b in eb.BOARDS if b.orb_file)


def test_pagoda_peak_keeps_its_numbers():
    b = eb.PAGODA_PEAK
    assert (b.board_no, b.overlay, b.data_dir, b.music_track, b.logo_file, b.welcome_record, b.orb_file,
            b.label_bank) == (11, 0x70, 261, 111, 189, 19, 87, 6)
    assert b.orb_list == 0x140057
    assert (b.rel_name, b.src_folder, b.module) == ("w07dll.rel", "w07Dll", "w07dll")


def test_board_select_table_names_the_same_boards():
    assert [b.board_no for b in pages.EXTRA_BOARDS] == [b.board_no for b in eb.BOARDS]
    assert [b.overlay for b in pages.EXTRA_BOARDS] == [b.overlay for b in eb.BOARDS]


def test_scripts_take_their_numbers_from_the_registry():
    assert clone.NEW_BOARD_NO == peak.NEW_BOARD_NO == board.NEW_BOARD_NO == eb.FIRST_BOARD_NO
    assert peak.TRACK == eb.PAGODA_PEAK.music_track
    assert board.ORB_LIST == eb.PAGODA_PEAK.orb_list


def test_moved_tables_fit_section_21():
    assert peak.TABLES_END <= clone.BOARD_END
    assert len(board.label_stub()) * 4 <= clone.BOARD_TABLES - clone.LABEL_LOOKUP
    assert len(clone.sound_lookup()) * 4 <= clone.LABEL_LOOKUP - clone.SOUND_LOOKUP


def test_bowsers_pinball_machine_has_its_own_numbers():
    b = eb.BOWSERS_PINBALL
    assert (b.board_no, b.overlay, b.stub_path) == (12, 0x79, "dll/storyresultdll.rel")
    assert (b.music_track, b.logo_file, b.welcome_record, b.orb_file, b.label_bank) == (144, 192, 20, 89, 7)
    assert b.orb_list == 0x140059
    assert b.data_dir is None
    assert b.rel_name != eb.PAGODA_PEAK.rel_name


def test_without_content_strips_only_the_later_boards():
    first, *later = eb.without_content(eb.BOARDS)
    assert first == eb.PAGODA_PEAK
    for stripped, board_row in zip(later, eb.BOARDS[1:]):
        assert (stripped.music_track, stripped.logo_file, stripped.welcome_record, stripped.orb_file,
                stripped.label_bank) == (None,) * 5
        assert stripped.overlay == board_row.overlay


def test_derived_tables_from_before_a_boards_content_are_accepted():
    earlier = eb.without_content(eb.BOARDS)
    assert board.label_stub(earlier) != board.label_stub()


@pytest.mark.parametrize("kept", [1, 2, 3])
def test_write_derived_accepts_any_number_of_boards_with_content(kept):
    def build(boards):
        return bytes(b.label_bank or 0 for b in boards)

    dol = bytearray(build(eb.without_content(eb.BOARDS, kept)).ljust(8, b"\0"))
    with mock.patch.object(clone, "dol_offset", lambda *_: 0):
        clone.write_derived(dol, 0, 8, build, "test table")
        assert bytes(dol) == build(eb.BOARDS).ljust(8, b"\0")
        dol[0] = 99
        with pytest.raises(RuntimeError, match="unexpected"):
            clone.write_derived(dol, 0, 8, build, "test table")


def test_koopas_tycoon_town_has_its_own_numbers():
    b = eb.KOOPAS_TYCOON_TOWN
    assert (b.music_track, b.logo_file, b.welcome_record, b.orb_file, b.label_bank) == (145, 193, 21, 91, 8)


def test_every_board_has_a_path_string_slot_and_an_overlay():
    assert all(b.overlay for b in eb.BOARDS)
    assert all(b.stub_path for b in eb.BOARDS[:2])      # the two vanilla stubs; later boards take empty slots
    assert clone.BOARD_PATHS + 0x20 * len(eb.BOARDS) <= clone.BOARD_END
    assert peak.TABLES_END <= clone.BOARD_PATHS
    assert all(eb.data_path_address(b.board_no) for b in eb.BOARDS[1:])


def test_minigame_ports_stay_below_the_empty_slot_boards():
    ports = len(mp7_games.GAMES) + len(mp5_games.GAMES)
    last = minigame_port.FIRST_OVERLAY + ports + 1      # their rows and the terminator after them
    assert all(b.overlay > last and b.overlay < minigames.OVERLAY_SLOTS for b in eb.BOARDS if not b.stub_path)


def test_clone_board_fills_an_empty_overlay_slot_only():
    town = eb.KOOPAS_TYCOON_TOWN
    assert (town.board_no, town.overlay, town.stub_path) == (13, 0xF0, "")
    dol = bytearray(0x100 + 8 * minigames.OVERLAY_SLOTS + 0x1000)
    with mock.patch.object(clone, "dol_offset", lambda _, address: fake_offset(address)), \
            mock.patch.object(clone, "write_in_section") as write:
        clone.point_overlay(dol, town)
        row = fake_offset(clone.OVERLAY_TABLE + 8 * town.overlay)
        assert struct.unpack_from(">II", dol, row) == (clone.path_address(town), 0)
        clone.point_overlay(dol, town)                  # a re-run changes nothing
        struct.pack_into(">I", dol, row, 0x80001234)
        with pytest.raises(RuntimeError, match="in use"):
            clone.point_overlay(dol, town)
        assert write.called


def fake_offset(address):
    return 0x100 + address - clone.OVERLAY_TABLE
