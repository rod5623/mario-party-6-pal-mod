"""tools.lib.extra_boards: the registry's invariants, and that the scripts sized from it agree."""
from tools.lib import extra_boards as eb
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
    first, second = eb.without_content(eb.BOARDS)
    assert first == eb.PAGODA_PEAK
    assert (second.music_track, second.logo_file, second.welcome_record, second.orb_file, second.label_bank) == (None,) * 5
    assert second.overlay == eb.BOWSERS_PINBALL.overlay


def test_derived_tables_from_before_a_boards_content_are_accepted():
    earlier = eb.without_content(eb.BOARDS)
    assert board.label_stub(earlier) != board.label_stub()


def test_every_board_has_a_path_string_slot_and_overlay_stub():
    assert all(b.overlay and b.stub_path for b in eb.BOARDS)
    assert clone.BOARD_PATHS + 0x20 * len(eb.BOARDS) <= clone.BOARD_END
    assert peak.TABLES_END <= clone.BOARD_PATHS
