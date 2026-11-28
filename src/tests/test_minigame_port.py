"""tools.lib.minigame_port: numbering across several sources (no game files needed)."""
import dataclasses
import struct
from types import SimpleNamespace

from tools.lib import minigame_port as port
from tools.mp7port import games


def game(key, music=None, mg_type=0):
    return games.Game(key=key, rel=key, mp7_index=0, mg_type=mg_type, mp7_dir=0x40, data_numbers=0,
                      music=music or {}, words=(), inst_records=(1, 2, 3), instpic=0)


def source(tag, game_list, guarded=()):
    engine = SimpleNamespace(GUARDED={t: 0x200 for t in guarded}, VERIFIED={t: (0x80001000 + t % 0x100, "")
                                                                            for t in guarded})
    return port.Source(name=tag.upper(), tag=tag, read=None, games=tuple(game_list), engine=engine, calls=None,
                       shims=None, table=0, entry_size=0x7C, flag_of=None, dol_sections=18, dir_table=0,
                       dir_count=0, char_dirs={}, name_bank=0, inst_bank=0, bank_records=None, msm="", pdt="",
                       char_voices=())


def test_sub_game_pictures_and_second_pages_come_after_every_games_own(monkeypatch):
    mechs = dataclasses.replace(game("m9"), inst_records=(1, 2, 3, 4, 5), subgames=((7, "a.thp"), (8, "b.thp")))
    src = source("aa", [game("a1"), mechs, game("a3")])
    monkeypatch.setattr(port, "archive", lambda blob: (b"", []))
    monkeypatch.setattr(port.mpdata, "read_file", lambda data, offsets, i: bytes([i]))
    src.read = lambda path: b""
    [(k, _, g, pics, movies, second)] = port.extras([src])
    assert (k, g.key) == (1, "m9") and port.main_pages(mechs) == (1, 2, 4)
    assert pics == [(port.INSTPIC_FILES + 3, b""), (port.INSTPIC_FILES + 4, b"")]
    assert movies == [(1, "movie/m9_1.thp", "a.thp"), (2, "movie/m9_2.thp", "b.thp")]
    assert second == [(2, port.INST_RECORDS + 9, 3), (4, port.INST_RECORDS + 10, 5)]


def test_games_are_numbered_across_sources():
    a = source("aa", [game("a1"), game("a2")])
    b = source("bb", [game("b1")])
    assert [(k, s.tag, g.key) for k, s, g in port.ports([a, b])] == [(0, "aa", "a1"), (1, "aa", "a2"),
                                                                      (2, "bb", "b1")]


def test_tracks_are_per_source_and_shared_within_one():
    a = source("aa", [game("a1", {0x10: 0x3B}), game("a2", {0x20: 0x3B, 0x30: 0x40})])
    b = source("bb", [game("b1", {0x10: 0x3B})])            # the same number in another source: its own track
    tracks, order = port.resolve_tracks([a, b])
    first = port.FIRST_TRACK
    assert tracks[a] == {0x3B: first, 0x40: first + 1} and tracks[b] == {0x3B: first + 2}
    assert order == [(a, 0x3B), (a, 0x40), (b, 0x3B)]


def test_each_source_has_its_own_region():
    a = source("aa", [], guarded=(0x80030000,))
    b = source("bb", [], guarded=(0x80020000, 0x80010000))
    b.code_base, b.code_end = port.SECTION15_PORTS, port.SECTION15_PORTS + 0x1000
    ra, rb = port.region(a), port.region(b)
    assert ra.fx_shim == port.FX_SHIM and ra.fx_table == port.FX_TABLE and ra.zero == port.ZERO_HALFWORD
    assert rb.guards == port.SECTION15_PORTS + port.GUARDS_AT and rb.end == port.SECTION15_PORTS + 0x1000
    blob = port.guard_thunks(b)
    assert len(blob) == 2 * port.GUARD_SIZE
    assert struct.unpack_from(">I", blob, 12)[0] == 0x2C000200                         # cmpwi r0, limit
    # thunk 1 branches from its own address in b's region
    assert struct.unpack_from(">I", blob, port.GUARD_SIZE + 0x14)[0] >> 26 == 18


def test_battle_games_keep_their_global_index():
    a = source("aa", [game("a1"), game("a2", mg_type=port.MG_TYPE_BATTLE)])
    b = source("bb", [game("b1", mg_type=port.MG_TYPE_BATTLE)])
    assert [(k, g.key) for k, _, g in port.battle_games([a, b])] == [(1, "a2"), (2, "b1")]


def test_strings_keep_each_games_paths_and_add_each_sources_formats():
    a = source("aa", [game("a1")])
    b = source("bb", [game("b1")])
    where, pool = port.strings([a, b])
    assert where[("fx", "aa", 3)] == port.STRING_POOL
    assert where[("dll", "a1")] < where[("dll", "b1")] < where[("fx", "aa", 4)] < where[("fx", "bb", 3)]
    assert b"bb char sfx %x\n" in pool


def test_swap_routine_fits_ends_in_blr_and_writes_only_the_bank_row_and_group_bak():
    code = port.swap_routine()
    words = struct.unpack(f">{len(code) // 4}I", code)
    assert port.SWAP_CODE + len(code) <= port.SWAP_TABLE and words[-1] == 0x4E800020
    stores = [w for w in words if w >> 26 in (36, 44, 37, 38)]                          # stw, sth, stwu, stb
    assert len(stores) == 2
    assert stores[-1] == 0xB12D0000 | (port.SND_GROUP_BAK_R13 & 0xFFFF)                  # sth r9, -0x7258(r13)
    assert (port.MSM_STATE + port.MSM_BANK_TABLE) >> 16 == 0x802D


def test_swap_table_rows_and_terminator():
    entry = bytes(range(0x20))
    blob = port.swap_table({0x90: (126, entry), 0x8F: (126, entry)})
    assert len(blob) == 2 * port.SWAP_ROW + 2 and blob[-2:] == b"\xff\xff"
    assert struct.unpack_from(">HH", blob, 0) == (0x8F, 126) and blob[4:4 + 0x20] == entry
    assert struct.unpack_from(">H", blob, port.SWAP_ROW)[0] == 0x90
    assert port.SWAP_TABLE + 24 * port.SWAP_ROW + 2 <= port.SWAP_END                    # room for all 24 MP5 games


def test_the_sound_hook_calls_the_swap_routine_before_the_walk_continues():
    code = port.sound_hook()
    words = struct.unpack(f">{len(code) // 4}I", code)
    calls = [(i, w) for i, w in enumerate(words) if w >> 26 == 18 and w & 3 == 1]
    assert len(calls) == 1
    i, w = calls[0]
    assert w == port.encode_branch(port.SOUND_HOOK + 4 * i, port.SWAP_CODE, link=True)


def test_swap_games_share_one_template_row():
    row = port.swap_template()
    assert len(row) == port.SND_ROW and port.SWAP_TEMPLATE + len(row) <= port.SWAP_TABLE
    # what SND_FOUND reads: +4 aux group -1 (skipped), +8/+0xC aux words 0, +0x10/+0x11 -1
    assert struct.unpack_from(">hii", row, 4) == (-1, 0, 0) and row[0x10:0x12] == b"\xff\xff"


def test_the_swap_lookup_is_on_the_not_found_path():
    code = port.sound_hook()
    words = struct.unpack(f">{len(code) // 4}I", code)
    call = next(i for i, w in enumerate(words) if w >> 26 == 18 and w & 3 == 1)
    assert words[call + 1] == 0x2C030000                                          # cmpwi r3, 0
    assert words[call + 3] == port.LI_R29_MG601                                   # else MP6's fallback group
    routine = port.swap_routine()
    assert struct.unpack_from(">I", routine, 0)[0] == 0x38600000                  # li r3, 0 (not found)
    assert port.SWAP_CODE + len(routine) <= port.SWAP_TEMPLATE


def test_unlisted_dir_pairs_finds_a_shared_dir_number_the_game_did_not_list():
    lis = lambda r, hi: 0x3C000000 | r << 21 | hi            # lis rD, hi
    addi = lambda r, lo: 0x38000000 | r << 21 | r << 16 | lo  # addi rD, rD, lo
    words = [lis(3, 0xC3), addi(3, 0x31), lis(4, 0x32), addi(4, 1), lis(5, 0xC3), 0x60000000, lis(6, 0x99), addi(6, 2)]
    shared = {0xC3, 0x32}
    assert port.unlisted_dir_pairs(words, shared, ()) == [(0, 0xC3, 0x31), (8, 0x32, 1)]
    assert port.unlisted_dir_pairs(words, shared, (0xC3,)) == [(8, 0x32, 1)]
    assert port.unlisted_dir_pairs(words, shared, (0xC3, 0x32)) == []
