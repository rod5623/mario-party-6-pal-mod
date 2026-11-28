"""tools.mp7port: the REL rewrite and the MP7 minigame step's DOL pieces (no game files needed)."""
import dataclasses
import re
import struct

import pytest

from tools.lib import minigame_port as port
from tools.lib.ppc import ha, lo
from tools.mp7port import engine, games
from tools.mp7port import translate as tr
from tools.patches.apply_mp7_minigames_patch import MP7

TEXT_BASE = 0x100


def mp7_shims():
    return MP7.shims(engine, port.SHIM_CODE)


def fake_rel(text_words, relocs):
    """A REL with .text (section 1) and one module-0 import holding `relocs` [(offset, kind, addend)]."""
    text = struct.pack(f">{len(text_words)}I", *text_words)
    section_table = 0x50
    imports = TEXT_BASE + len(text)
    records = struct.pack(">HBBI", 0, 202, 1, 0)                 # R_DOLPHIN_SECTION, section 1
    previous = 0
    for offset, kind, addend in relocs:
        records += struct.pack(">HBBI", offset - previous, kind, 0, addend)
        previous = offset
    records += struct.pack(">HBBI", 0, 203, 0, 0)                # R_DOLPHIN_END
    rel = bytearray(imports + 8 + len(records))
    struct.pack_into(">II", rel, 0xC, 2, section_table)
    struct.pack_into(">III", rel, 0x24, imports + 8, imports, 8)
    struct.pack_into(">II", rel, section_table + 8, TEXT_BASE | 1, len(text))
    rel[TEXT_BASE:TEXT_BASE + len(text)] = text
    struct.pack_into(">II", rel, imports, 0, imports + 8)
    rel[imports + 8:] = records
    return bytes(rel)


def addends(rel):
    return [addend for _, _, _, _, addend in tr.module0(rel)]


def test_relocate_maps_calls_and_data():
    rel = fake_rel([0x48000001, 0x3C600000, 0x38630000],
                   [(0, 10, 0x80042138), (4, 6, 0x802B3748 + 0x14), (8, 4, 0x8003F640)])
    out = tr.translate(rel, {0x80042138: 0x80300000}, engine.DATA, engine.CODE_POINTERS, [])
    assert addends(out) == [0x80300000, 0x80282E48 + 0x14, 0x8003D578]


def test_relocate_refuses_unmapped_targets():
    rel = fake_rel([0x48000001], [(0, 10, 0x80123456)])
    with pytest.raises(ValueError, match="unmapped"):
        tr.translate(rel, {}, engine.DATA, engine.CODE_POINTERS, [])


def test_base_only_struct_refuses_field_addends():
    rel = fake_rel([0x3C600000], [(0, 6, 0x802B3798 + 0x32)])   # GwPlayer + field: layouts differ
    with pytest.raises(ValueError, match="layout differs"):
        tr.translate(rel, {}, engine.DATA, engine.CODE_POINTERS, [])


def test_edits_check_the_old_word():
    rel = fake_rel([0x3860003B], [])
    out = tr.translate(rel, {}, engine.DATA, engine.CODE_POINTERS, [tr.Edit(1, 0, 0x3860003B, 0x38600070, "music")])
    assert tr.word_at(out, 1, 0) == 0x38600070
    with pytest.raises(ValueError, match="expected"):
        tr.translate(rel, {}, engine.DATA, engine.CODE_POINTERS, [tr.Edit(1, 0, 0x38600001, 0, "x")])


def test_addis_and_call_sites():
    rel = fake_rel([0x3C600096, 0x3C7E0096, 0x3C600097, 0x48000001], [(12, 10, 0x8006E62C)])
    assert tr.addis_sites(rel, 0x96) == [0, 4]          # lis r3,0x96 and addis r3,r30,0x96
    assert tr.call_sites(rel, 0x8006E62C) == [12]


def test_guarded_setters_are_verified():
    assert set(engine.GUARDED) <= set(engine.VERIFIED)
    assert not set(engine.SOUND_PLAY) & set(engine.VERIFIED)
    assert all(0 < limit < 0x8000 for limit in engine.GUARDED.values())


def test_call_map_routes_guards_and_sound():
    cm = port.call_map(MP7)
    assert cm[engine.FX_PLAY] == port.FX_SHIM
    assert sorted(cm[t] for t in engine.GUARDED) == [port.GUARDS + port.GUARD_SIZE * i
                                                     for i in range(len(engine.GUARDED))]
    assert all(port.FX_SHIM <= cm[t] < port.FX_COMMON for t in engine.SOUND_PLAY)


def branch_target(address, word):
    disp = word & 0x03FFFFFC
    return address + (disp - 0x04000000 if disp & 0x02000000 else disp)


def test_guard_thunks_branch_to_mp6():
    blob = port.guard_thunks(MP7)
    assert len(blob) <= port.SHIM_CODE - port.GUARDS
    for i, target in enumerate(sorted(engine.GUARDED)):
        address = port.GUARDS + port.GUARD_SIZE * i
        words = struct.unpack_from(">8I", blob, port.GUARD_SIZE * i)
        assert words[:3] == (0x7C600734, 0x2C000000, 0x41800010)          # extsh; cmpwi 0; blt zero
        assert words[3] == 0x2C000000 | engine.GUARDED[target]           # cmpwi limit
        assert words[4] == 0x40800008                                    # bge zero
        assert branch_target(address + 0x14, words[5]) == engine.VERIFIED[target][0]
        assert words[6:] == (0x38600000, 0x4E800020)                     # zero: li r3, 0; blr


def test_fx_table_is_sorted_and_terminated():
    blob = port.fx_table(MP7)
    assert blob[-4:] == struct.pack(">Hh", 0xFFFF, 0)
    ids = [struct.unpack_from(">H", blob, i)[0] for i in range(0, len(blob) - 4, 4)]
    assert ids == sorted(ids)


def fake_dol(address, rows):
    body = bytearray(b"".join(rows) + bytes(0x40))
    header = bytearray(0x100)
    struct.pack_into(">I", header, 0, 0x100)
    struct.pack_into(">I", header, 0x48, address)
    struct.pack_into(">I", header, 0x90, len(body))
    return bytearray(header + body)


def is_end(row):
    return row == struct.pack(">Ii", 0, -1)


def test_append_rows_keeps_later_rows_and_reruns():
    dol = fake_dol(0x80300000, [struct.pack(">Ii", 0x80001000, 0), struct.pack(">Ii", 0, -1)])
    mine = [struct.pack(">Ii", 0x80002000, 0)]
    port.append_rows(dol, 0x80300000, 1, mine, 8, is_end, "test")
    once = bytes(dol)
    assert struct.unpack_from(">Ii", dol, 0x100 + 16) == (0, -1)
    port.append_rows(dol, 0x80300000, 1, mine, 8, is_end, "test")
    assert bytes(dol) == once
    port.append_rows(dol, 0x80300000, 1, mine + [struct.pack(">Ii", 0x80003000, 0)], 8, is_end, "test")
    assert struct.unpack_from(">Ii", dol, 0x100 + 24) == (0, -1)


def test_append_rows_refuses_a_used_row():
    dol = fake_dol(0x80300000, [struct.pack(">Ii", 0x80001000, 0), struct.pack(">Ii", 0x80001100, 0)])
    with pytest.raises(RuntimeError):
        port.append_rows(dol, 0x80300000, 1, [struct.pack(">Ii", 0x80002000, 0)], 8, is_end, "test")


def test_append_rows_rewrites_an_older_version_of_its_own_row():
    old_row, other = struct.pack(">Ii", 0x80002000, 7), struct.pack(">Ii", 0x80001100, 0)
    dol = fake_dol(0x80300000, [struct.pack(">Ii", 0x80001000, 0), old_row, struct.pack(">Ii", 0, -1)])
    new_row = struct.pack(">Ii", 0x80002000, 8)
    mine = lambda i, row: row[:4] == struct.pack(">I", 0x80002000 + 0x100 * i)       # noqa: E731
    port.append_rows(dol, 0x80300000, 1, [new_row], 8, is_end, "test", ours=mine)
    assert bytes(dol[0x108:0x110]) == new_row and struct.unpack_from(">Ii", dol, 0x110) == (0, -1)
    dol = fake_dol(0x80300000, [struct.pack(">Ii", 0x80001000, 0), other])
    with pytest.raises(RuntimeError):
        port.append_rows(dol, 0x80300000, 1, [new_row], 8, is_end, "test", ours=mine)


def test_games_fit_the_tables():
    keys = [g.key for g in games.GAMES]
    assert len(set(keys)) == len(keys)
    for g in games.GAMES:
        assert all(0 <= track < 0x400 for track in g.music.values())
        assert len(g.inst_records) == 3


def test_zero_halfword_is_the_steps_and_free():
    mapped = [m for m in engine.DATA if m.mp6 == port.ZERO_HALFWORD]
    assert len(mapped) == 1 and mapped[0].size <= 4
    assert port.SHIM_CODE + len(mp7_shims()[0]) <= port.ZERO_HALFWORD < port.FX_TABLE


def test_sound_hook_fits_and_returns_to_the_walk():
    code = port.sound_hook()
    assert port.SOUND_HOOK + len(code) <= port.SOUND_HOOK_END
    last = struct.unpack(">I", code[-4:])[0]
    assert last == port.encode_branch(port.SOUND_HOOK + len(code) - 4, port.SND_FOUND)


def test_sound_rows_fit_and_end():
    groups = {port.FIRST_OVERLAY + k: 115 + k for k in range(len(games.GAMES))}
    rows = port.sound_rows(groups)
    assert len(rows) % port.SND_ROW == 0 and port.SOUND_GROUPS + len(rows) <= port.SOUND_GROUPS_END
    assert struct.unpack_from(">hhh", rows, 0) == (port.FIRST_OVERLAY, 115, -1)
    assert struct.unpack_from(">h", rows, len(rows) - port.SND_ROW)[0] == -1


def test_table_entry_drops_clear_flags(monkeypatch):
    mp7_bytes = bytearray(port.ENTRY_SIZE)
    struct.pack_into(">HBBH", mp7_bytes, 0, 0x2B, 2, 0, 0x9F)
    monkeypatch.setattr(port, "source_entry", lambda src, game: bytes(mp7_bytes))
    entry = port.table_entry(MP7, games.ICE_MOVES, 0, {}, 277, [143], [0x80001000], 0x50062, (1, 2, 0, 3, 0))
    assert struct.unpack_from(">H", entry, 4)[0] == 0x1F


def test_table_entry_fills_sub_games_and_five_pages(monkeypatch):
    monkeypatch.setattr(port, "source_entry", lambda src, game: bytes(port.ENTRY_SIZE))
    entry = port.table_entry(MP7, games.ICE_MOVES, 0, {}, 277, [7, 8, 9], [0x80001000, 0x80001010, 0x80001020],
                             0x50062, (1, 2, 3, 4, 5))
    assert struct.unpack_from(">6I", entry, 0x10) == (7, 8, 9, 7, 8, 9)
    assert struct.unpack_from(">6I", entry, 0x28) == (0x80001000, 0x80001010, 0x80001020) * 2
    assert struct.unpack_from(">15I", entry, 0x40) == (1, 2, 3, 4, 5) * 3
    one = port.table_entry(MP7, games.ICE_MOVES, 0, {}, 277, [7], [0x80001000], 0x50062, (1, 2, 0, 3, 0))
    assert struct.unpack_from(">3I", one, 0x10) == (7, 0, 0)
    assert struct.unpack_from(">3I", one, 0x28) == (0x80001000, port.EMPTY_STRING, port.EMPTY_STRING)


def shim_words():
    code = port.fx_shim(MP7, port.strings([MP7])[0])
    return struct.unpack_from(f">{len(code) // 4}I", code)


def lookups():
    """{id register: word index of its lookup} from the shim entries' branches."""
    words, out = shim_words(), {}
    for i, target in enumerate(sorted(engine.SOUND_PLAY)):
        b = words[3 * i + 2]
        out[engine.SOUND_PLAY[target][1]] = (branch_target(port.FX_SHIM + 0xC * i + 8, b) - port.FX_SHIM) // 4
    return out


def test_fx_shim_entries_load_their_mp6_player():
    words = shim_words()
    starts = lookups()
    for i, target in enumerate(sorted(engine.SOUND_PLAY)):
        lis, ori, b = words[3 * i:3 * i + 3]
        mp6, reg = engine.SOUND_PLAY[target]
        assert (lis & 0xFFFF) << 16 | (ori & 0xFFFF) == mp6
        assert lis >> 16 == 0x3D80 and ori >> 16 == 0x618C        # r12
        assert port.FX_SHIM + 4 * starts[reg] >= port.FX_COMMON
    assert port.FX_SHIM + 4 * min(starts.values()) == port.FX_COMMON


def test_fx_shim_lookup_keeps_the_other_arguments():
    """Until it jumps to the MP6 player, a lookup only writes r0, r11, r12 and its id register, and compares and
    loads the id in that register."""
    words = shim_words()
    for reg, start in lookups().items():
        bctr = words.index(0x4E800420, start)
        body = words[start:bctr]
        for w in body:
            if w >> 26 in (14, 15, 24, 40, 42):                    # addi, addis, ori, lhz, lha: rD/rS field
                assert (w >> 21) & 31 in (0, 11, 12, reg)
        assert 0x7C000000 | reg << 11 in body                       # cmpw r0, reg
        assert 0xA80B0002 | reg << 21 in body                       # lha reg, 2(r11)


def test_fx_shim_logs_the_id_in_r4():
    words = shim_words()
    for reg, start in lookups().items():
        tail = words[words.index(0x4E800420, start) + 1:]
        tail = tail[:tail.index(0x4E800020)]                       # up to the blr
        fmt = port.fx_format_address([MP7], MP7, reg)
        assert 0x3C600000 | ha(fmt) in tail and 0x38630000 | lo(fmt) in tail
        assert (0x7C040378 | reg << 21 | reg << 11 in tail) == (reg != 4)   # mr r4, reg


def test_li_before():
    rel = fake_rel([0x38800002, 0x7FA3EB78, 0x48000001,            # li r4, 2; mr r3, r29; bl
                    0x7C641B78, 0x48000001,                         # mr r4, r3; bl
                    0x90810008, 0x48000001], [])                    # stw r4, 8(r1); bl (r4 not set here)
    assert port.li_before(rel, 8, 4) == 2
    assert port.li_before(rel, 16, 4) is None
    assert port.li_before(rel, 24, 4, window=1) is None


def test_data_number_sites_on_a_small_rel(monkeypatch):
    names = ["data/x.bin"] * 0x100
    monkeypatch.setattr(port, "dirs", lambda src: (names, names))
    monkeypatch.setattr(port, "source_archive", lambda src, name: (b"", list(range(40))))
    game = games.Game(key="t", rel="t", mp7_index=0, mg_type=0, mp7_dir=0x69, data_numbers=2, music={},
                      words=(), inst_records=(), instpic=0)
    rel = fake_rel([0x3C600069, 0x38630005, 0x3C7E0069], [])     # lis+addi (file 5), addis r3,r30,0x69
    assert port.data_number_sites(MP7, game, rel) == [("pair", 1, 0, 0x69, 5), ("dir", 1, 8, 0x69, None)]


def small_game(monkeypatch, data_numbers):
    names = ["data/x.bin"] * 0x100
    monkeypatch.setattr(port, "dirs", lambda src: (names, names))
    monkeypatch.setattr(port, "source_archive", lambda src, name: (b"", list(range(40))))
    return games.Game(key="t", rel="t", mp7_index=0, mg_type=0, mp7_dir=0x69, data_numbers=data_numbers, music={},
                      words=(), inst_records=(), instpic=0)


def loop_game(monkeypatch, count=4):
    game = small_game(monkeypatch, count)
    return dataclasses.replace(game, loop_sites=((0, count),))


LOOP = [0x3C9C0069, 0x38840010]         # addis r4, r28, 0x69; addi r4, r4, 0x10: files 0x10.. by r28


def test_a_loop_site_is_one_number_per_file(monkeypatch):
    game = loop_game(monkeypatch)
    assert port.data_number_sites(MP7, game, fake_rel(LOOP, [])) == [("loop", 1, 0, 0x69, 0x10 + k) for k in range(4)]


def test_a_loop_site_must_be_addis_and_addi(monkeypatch):
    game = loop_game(monkeypatch)
    with pytest.raises(RuntimeError, match="not `addis"):
        port.data_number_sites(MP7, game, fake_rel([0x3C9C0069, 0x38A40010], []))      # addi r5, r4: another register
    with pytest.raises(RuntimeError, match="past .text"):
        port.data_number_sites(MP7, dataclasses.replace(game, loop_sites=((0x40, 4),)), fake_rel(LOOP, []))


def test_loop_edits_need_consecutive_files(monkeypatch):
    game = loop_game(monkeypatch)
    numbers = {0x690010 + k: 0x960100 + k for k in range(4)}
    out = port.edits(MP7, game, fake_rel(LOOP, []), numbers, {})
    assert [(e.offset, e.new) for e in out] == [(0, 0x3C9C0096), (4, 0x38840100)]
    numbers[0x690012] = 0x960200
    with pytest.raises(RuntimeError, match="not consecutive"):
        port.edits(MP7, game, fake_rel(LOOP, []), numbers, {})


def test_a_loop_group_without_consecutive_twins_is_appended_whole():
    group = (0x9D0040, 0x9D0041, 0x9D0042)
    assert port.appended_together({0x9D0040: 0x960042, 0x9D0041: 0x960043, 0x9D0042: 0x960044}, [group]) == {}
    split = {0x9D0040: 0x960042, 0x9D0042: 0x960044}               # the middle file has no twin
    assert port.appended_together(split, [group]) == {n: group for n in group}


def test_data_number_compares_and_stored_file0(monkeypatch):
    game = small_game(monkeypatch, 2)
    rel = fake_rel([0x3C03FF97, 0x28000008, 0x40820010,             # addis r0,r3,-0x69; cmplwi r0,8; bne
                    0x3C0000BC, 0x901F0058], [])                    # lis r0,0xbc; stw r0,0x58(r31)
    assert port.data_number_sites(MP7, game, rel) == [("cmp", 1, 0, 0x69, 8), ("lis0", 1, 12, games.MP7_MARIOMOT, 0)]


def test_data_number_compare_needs_an_equality_branch(monkeypatch):
    game = small_game(monkeypatch, 1)
    rel = fake_rel([0x3C03FF97, 0x28000008, 0x41800010], [])       # ... blt: a range check
    with pytest.raises(RuntimeError, match="compared other than"):
        port.data_number_sites(MP7, game, rel)


def test_compare_edits_rewrite_both_halves(monkeypatch):
    game = small_game(monkeypatch, 1)
    rel = fake_rel([0x3C03FF97, 0x28000008, 0x40820010], [])
    out = port.edits(MP7, game, rel, {0x690008: 0x1120008}, {})
    assert [(e.offset, e.new) for e in out] == [(0, 0x3C03FEEE), (4, 0x28000008)]   # -0x112, file 8


def test_compared_file0_uses_the_standin_everywhere(monkeypatch):
    game = small_game(monkeypatch, 2)
    mot = games.MP7_MARIOMOT << 16
    words = [0x3C03FF44, 0x28000000, 0x41820010,                    # addis r0,r3,-0xbc; cmplwi r0,0; beq
             0x3C8000BC, 0x3CA00000]                                # lis r4,0xbc; lis r5,0
    numbers = {mot: games.MP6_MARIO << 16 | 230}                    # file 0 appended to <char>.bin
    standin = engine.FILE0_STANDINS[games.MP7_MARIOMOT] << 16
    out = port.edits(MP7, game, fake_rel(words, []), numbers, {})
    assert out[0].new & 0xFFFF == -(standin >> 16) & 0xFFFF and out[1].new & 0xFFFF == 0
    assert out[2].new == 0x3C800000 | standin >> 16


BGM = 0x80042E30                # MP7 HuAudBGMPlay


def bl(at, target):
    disp = (target - at) & 0x03FFFFFC
    return 0x48000001 | disp


def music_rel(caller_words):
    """A wrapper at .text 0 (calls HuAudBGMPlay at 0x14), a blr, then `caller_words` from 0x1C."""
    text = list(engine.MUSIC_WRAPPER) + [0x48000001, 0x4E800020] + caller_words
    return fake_rel(text, [(engine.MUSIC_WRAPPER_CALL, 10, BGM)])


def music_game(music, wrappers=(0,), unused=()):
    return games.Game(key="t", rel="t", mp7_index=0, mg_type=0, mp7_dir=0x69, data_numbers=0, music=music,
                      words=(), inst_records=(), instpic=0, music_wrappers=wrappers, unused_code=unused)


def test_music_wrapper_calls_need_their_track():
    rel = music_rel([0x38600043, bl(0x20, 0)])                  # li r3, 0x43; bl wrapper
    assert port.check_music_wrappers(MP7, music_game({0x1C: 0x43}), rel) == {engine.MUSIC_WRAPPER_CALL}
    with pytest.raises(RuntimeError, match="without a games.Game.music entry"):
        port.check_music_wrappers(MP7, music_game({}), rel)
    tail_call = music_rel([0x38600043, bl(0x20, 0) & ~1])         # b wrapper
    with pytest.raises(RuntimeError, match="branch"):
        port.check_music_wrappers(MP7, music_game({0x1C: 0x43}), tail_call)


def test_music_wrapper_must_be_one():
    rel = music_rel([])
    with pytest.raises(RuntimeError, match="not a music wrapper"):
        port.check_music_wrappers(MP7, music_game({}, wrappers=(4,)), rel)


def test_unused_code_must_be_unreached():
    rel = music_rel([0x38600043, bl(0x20, 0)])
    unused = port.check_unused_code(music_game({}, unused=((0x1C, 0x24),)), rel)  # only reaches outside itself
    assert unused(0x20) and not unused(0x14)
    with pytest.raises(RuntimeError, match="is reached"):
        port.check_unused_code(music_game({}, unused=((0, 0x1C),)), rel)


def test_local_branches_and_conditional_ones():
    rel = fake_rel([0x60000000, bl(4, 0), 0x4182FFF8, 0x4BFFFFF4], [])   # nop; bl 0; beq 0; b 0
    assert tr.local_branches(rel, 0) == [(4, True), (8, False), (12, False)]
    assert tr.local_branches(rel, 4, 8) == []


def test_shims_fit_and_route():
    code, where = mp7_shims()
    assert port.SHIM_CODE + len(code) <= port.FX_TABLE
    assert set(where) == set(engine.SHIMS) | set(engine.STUBS)
    assert struct.unpack_from(">2I", code, 0) == (0x38600000, 0x4E800020)          # the stub: li r3, 0; blr
    assert all(where[t] == port.SHIM_CODE for t in engine.STUBS)
    cm = port.call_map(MP7)
    assert all(cm[t] == where[t] for t in where)


def test_scorebox_color_shim_tail_calls_mp6_with_the_table():
    code, where = mp7_shims()
    start = where[0x80048F9C] - port.SHIM_CODE
    words = struct.unpack_from(">14I", code, start)
    branch = where[0x80048F9C] + 4 * 13
    assert words[13] & 1 == 0 and branch_target(branch, words[13]) == engine.MP6_SCOREBOX_COLOR_SET
    table = (words[7] & 0xFFFF) << 16
    table += (words[8] & 0xFFFF) - (0x10000 if words[8] & 0x8000 else 0)
    assert code[table - port.SHIM_CODE:][:20] == engine.MP7_SCOREBOX_COLORS
    assert words[3] == 0x2C040004 and words[5] == 0x38800004                     # n >= 4 -> 4


def test_char_model_shim_maps_mdl2b_to_mdl2():
    code, where = mp7_shims()
    start = where[0x8005B2D8]
    words = struct.unpack_from(">6I", code, start - port.SHIM_CODE)
    assert words[:5] == (0x70800007, 0x40820010, 0x70800008, 0x41820008, 0x38800004)
    assert branch_target(start + 0x14, words[5]) == engine.VERIFIED[0x8005B2D8][0]


def test_fx_table_maps_the_character_voices():
    blob = port.fx_table(MP7)
    pairs = dict(struct.unpack_from(">Hh", blob, i) for i in range(0, len(blob) - 4, 4))
    for n in range(engine.CHAR_VOICE_COUNT):
        assert pairs[engine.MP7_CHAR_VOICES + n] == engine.MP6_CHAR_VOICES + n


def test_engine_motions_are_update_char_anim_cases():
    """engine.ENGINE_MOTIONS = the mariomot.bin files charman.c UpdateCharAnim has a case for."""
    from tools.lib.paths import ROOT
    header = (ROOT / "include" / "datanum" / "mariomot.h").read_text()
    names = re.findall(r"MARIOMOT_HSF_(c000m1_\w+)", header)
    source = (ROOT / "src" / "game" / "charman.c").read_text()
    start = re.search(r"static void UpdateCharAnim\([^;{]*\)\s*\{", source).end()
    body = source[start:re.search(r"static s16 CharWinVoicePlay\([^;{]*\)\s*\{", source).start()]
    cases = set(re.findall(r"case CHAR_MOTNO\((c000m1_\w+)\)", body))
    assert engine.ENGINE_MOTIONS == {names.index(c) for c in cases}


def test_motion_tags():
    from collections import Counter
    mot, mdl = games.MP7_MARIOMOT << 16, games.MP6_MARIO << 16
    mapping = {mot | 6: mdl | 225, mot | 20: mdl | 249, mot | 3: mdl | 7, mot | 22: mdl | 231,
               mot | 1: games.MP6_MARIOMOT << 16 | 1, games.MP7_MARIO << 16 | 31: mdl | 226,
               games.MP7_MARIO << 16 | 34: mdl | 236}
    votes = {mot | 6: Counter({6: 1, 41: 1}), mot | 20: Counter({21: 1}), mot | 3: Counter({3: 11}),
             mot | 22: Counter(), mot | 1: Counter({1: 11}), games.MP7_MARIO << 16 | 31: Counter(),
             games.MP7_MARIO << 16 | 34: Counter({27: 1})}
    # 225: the win pose (a tie: the lower file); 249: MP7's 20 is MP6's dizzy 21; 7: an MP6 copy of mariomot 3;
    # 231: no MP6 match; mariomot 1 already loads from mariomot.bin; MP7 mario.bin 31 matches no MP6 motion,
    # mario.bin 34 is MP6's win pose 27 (Bubble Brawl)
    assert port.motion_tags(MP7, mapping, votes) == {225: 6, 249: 21, 7: 3, 236: 27}


def test_motion_hook_returns_and_ends_its_table():
    blob = port.motion_hook({225: 6, 7: 3}, len(games.GAMES))
    assert blob[-4:] == struct.pack(">Hh", 0xFFFF, 0)
    assert blob[-12:-4] == struct.pack(">HhHh", 7, 3, 225, 6)
    code = blob[:-12]
    words = struct.unpack(f">{len(code) // 4}I", code)
    assert words[0] == port.LI_R4_NONE
    assert branch_target(port.MOTION_HOOK + len(code) - 4, words[-1]) == port.MOTION_SITE_NEXT
    table = (words[9] & 0xFFFF) << 16
    table += (words[10] & 0xFFFF) - (0x10000 if words[10] & 0x8000 else 0)
    assert table == port.MOTION_HOOK + len(code)
    assert port.MOTION_HOOK + len(blob) <= port.MOTION_HOOK_END
    assert port.SECTION15_PORTS + 0x1000 <= port.MOTION_HOOK and port.MOTION_HOOK_END <= port.SWAP_CODE
    assert all(w >> 26 != 14 or (w >> 16) & 31 != 0 for w in words[1:])      # no addi off r0 (it reads 0)


HU3D = tr.ArrayMap("Hu3DData", 0x8021D030, 512 * 0x134, -0x7358)


def array_rel(words, relocs):
    return tr.translate(fake_rel(words, relocs), {}, (), {}, [], [HU3D])


def test_array_rewrite_turns_lis_addi_into_a_pointer_load():
    base = HU3D.source + 0x10
    out = array_rel([0x3C608022, 0x3863D040, 0x4E800020],          # lis r3, ha; addi r3, r3, lo (base + 0x10)
                    [(2, tr.R_PPC_ADDR16_HA, base), (6, tr.R_PPC_ADDR16_LO, base)])
    assert tr.section_words(out, 1)[:2] == [0x806D8CA8, 0x38630010]   # lwz r3, -0x7358(r13); addi r3, r3, 0x10
    assert {kind for _, _, _, kind, _ in tr.module0(out)} == {tr.R_DOLPHIN_NOP}


def test_array_rewrite_keeps_a_loads_field_offset():
    field = HU3D.source + 0xCC
    out = array_rel([0x3C808022, 0xC024D0FC, 0x4E800020],          # lis r4, ha; lfs f1, lo(r4)
                    [(2, tr.R_PPC_ADDR16_HA, field), (6, tr.R_PPC_ADDR16_LO, field)])
    assert tr.section_words(out, 1)[:2] == [0x808D8CA8, 0xC02400CC]


def test_array_rewrite_refuses_a_register_set_elsewhere():
    base = HU3D.source
    words = [0x3C808022, 0x7CA42B78, 0x3884D030, 0x4E800020]        # lis r4; mr r4, r5; addi r4, r4, lo
    with pytest.raises(ValueError, match="not by a lis"):
        array_rel(words, [(2, tr.R_PPC_ADDR16_HA, base), (10, tr.R_PPC_ADDR16_LO, base)])


def test_array_rewrite_refuses_a_full_pointer():
    with pytest.raises(ValueError, match="relocation kind 1"):
        array_rel([0x8021D030], [(0, tr.R_PPC_ADDR32, HU3D.source)])


PARTICLES = tr.RecordMap("Hu3DParticle data", base_field=0x48, owner_field=0x120, size=0x44, new_size=0x48,
                         moved_from=0x30)


def record_words(words):
    rel = fake_rel(words, [])
    edits, _ = tr.record_rewrite(rel, PARTICLES)
    tr.apply_edits(rel := bytearray(rel), edits)
    return tr.section_words(rel, 1), edits


def test_record_rewrite_moves_fields_and_the_stride_in_a_hook():
    words, edits = record_words([
        0x9421FFE0,             # stwu r1, -0x20(r1)
        0x83E40048,             # lwz r31, 0x48(r4)       (the hook's particle argument: the record array)
        0xC03F002C,             # lfs f1, 0x2c(r31)       (below +0x30: kept)
        0xD03F0034,             # stfs f1, 0x34(r31)
        0x981F0043,             # stb r0, 0x43(r31)
        0x3BFF0044,             # addi r31, r31, 0x44
        0x4E800020,
    ])
    assert words[2:6] == [0xC03F002C, 0xD03F0038, 0x981F0047, 0x3BFF0048] and len(edits) == 3


def test_record_rewrite_follows_an_indexed_record_from_the_model():
    words, _ = record_words([
        0x9421FFE0,
        0x80650120,             # lwz r3, 0x120(r5)       (model -> particle)
        0x80830048,             # lwz r4, 0x48(r3)
        0x1C060044,             # mulli r0, r6, 0x44
        0x7FE40214,             # add r31, r4, r0
        0xD01F003C,             # stfs f0, 0x3c(r31)
        0x4E800020,
    ])
    assert words[3] == 0x1C060048 and words[5] == 0xD01F0040


def test_record_rewrite_refuses_what_it_cannot_prove():
    with pytest.raises(ValueError, match="update-form"):
        record_words([0x9421FFE0, 0x83E40048, 0xD41F0030, 0x3BFF0044, 0x4E800020])    # stfsu through a record
    with pytest.raises(ValueError, match="isn't a record pointer"):
        record_words([0x9421FFE0, 0x83E40048, 0x3BDE0044, 0x4E800020])                # addi r30, r30, 0x44


def test_record_rewrite_takes_an_owner_the_game_kept_in_its_own_struct():
    rel = fake_rel([
        0x9421FFE0,
        0x807F0018,             # lwz r3, 0x18(r31)       (the particle data the game stored; word 1 = .text 0x4)
        0x83830048,             # lwz r28, 0x48(r3)
        0xD03C0034,             # stfs f1, 0x34(r28)
        0x3B9C0044,             # addi r28, r28, 0x44
        0x4E800020,
    ], [])
    with pytest.raises(ValueError, match="isn't a record pointer"):
        tr.record_rewrite(rel, PARTICLES)
    edits, _ = tr.record_rewrite(rel, PARTICLES, owner_loads=(4,))
    assert [e.new for e in edits] == [0xD03C0038, 0x3B9C0048]


def test_record_rewrite_leaves_the_games_own_arrays_of_the_same_stride():
    rel = fake_rel([0x9421FFE0, 0x1C800044, 0x4E800020], [])           # mulli r4, r0, 0x44 (no particle array here)
    with pytest.raises(ValueError, match="never loads the record array"):
        tr.record_rewrite(rel, PARTICLES)
    assert tr.record_rewrite(rel, PARTICLES, not_strides=(4,))[0] == []
    rel = fake_rel([0x9421FFE0, 0x83E40048, 0x1C800044, 0x3BFF0044, 0x4E800020], [])   # and next to a real walk
    edits, _ = tr.record_rewrite(rel, PARTICLES, not_strides=(8,))
    assert [e.offset for e in edits] == [12]


def test_record_rewrite_ignores_functions_without_a_record_array():
    words, edits = record_words([0x9421FFE0, 0x38630044, 0x38630044, 0x4E800020])     # addi r3, r3, 0x44 x2
    assert edits == [] and words[1] == 0x38630044


PLAYER = tr.FieldMap("Mg player", 0x3C, ((0x04, 4, 0x04), (0x2C, 0xC, 0x50), (0x84, 4, 0x90)), creators=())


def field_words(words, not_pointers=(), pointer_loads=(), arg_functions=()):
    rel = fake_rel(words, [])
    edits, listing = tr.field_rewrite(rel, PLAYER, not_pointers, pointer_loads, arg_functions)
    tr.apply_edits(rel := bytearray(rel), edits)
    return tr.section_words(rel, 1), edits, listing


def test_field_rewrite_moves_the_mapped_fields_through_the_pointer():
    words, edits, _ = field_words([
        0x9421FFE0,             # stwu r1, -0x20(r1)
        0x807F0004,             # lwz r3, 4(r31)          (the actor)
        0x8063003C,             # lwz r3, 0x3c(r3)        (its player record)
        0xD0030030,             # stfs f0, 0x30(r3)       (position y -> +0x54)
        0x80830004,             # lwz r4, 4(r3)           (model: kept)
        0x7C7E1B78,             # mr r30, r3
        0x801E0084,             # lwz r0, 0x84(r30)       (through the copy -> +0x90)
        0x4E800020,
    ])
    assert words[3] == 0xD0030054 and words[4] == 0x80830004 and words[6] == 0x801E0090 and len(edits) == 2


def test_field_rewrite_follows_a_record_loaded_from_a_table_and_a_callbacks_argument():
    words, edits, _ = field_words([
        0x9421FFE0,             # stwu r1, -0x20(r1)             (a callback: the record arrives in r3; word 0 = .text 0)
        0x80030084,             # lwz r0, 0x84(r3)               -> +0x90
        0x4E800020,
        0x9421FFE0,             # stwu r1, -0x20(r1)             (word 3)
        0x80840000,             # lwz r4, 0(r4)                  (word 4 = .text 0x10: a record out of the game's table)
        0xC0240030,             # lfs f1, 0x30(r4)               -> +0x54
        0x4E800020,
    ], pointer_loads=(0x10,), arg_functions=(0,))
    assert words[1] == 0x80030090 and words[5] == 0xC0240054 and len(edits) == 2
    _, edits, _ = field_words([0x9421FFE0, 0x80840000, 0xC0240030, 0x4E800020])        # without the options: nothing
    assert edits == []


def test_field_rewrite_stops_at_a_write_or_a_call_and_skips_listed_loads():
    words, edits, _ = field_words([
        0x9421FFE0, 0x8063003C,     # lwz r3, 0x3c(r3)
        0x48000001,                 # bl (r3 is the result now)
        0xD0030030,                 # stfs f0, 0x30(r3): not the record
        0x80A3003C,                 # lwz r5, 0x3c(r3)
        0x38A00000,                 # li r5, 0
        0xD0050030,                 # stfs f0, 0x30(r5): not the record
        0x80DF003C,                 # lwz r6, 0x3c(r31)   (listed: a field of the game's own object)
        0xD0060030,
        0x4E800020,
    ], not_pointers=(0x1C,))
    assert edits == [] and words[3] == 0xD0030030


def test_field_rewrite_refuses_unmapped_fields_and_indexed_use():
    with pytest.raises(ValueError, match=r"\+0x40 isn't mapped"):
        field_words([0x9421FFE0, 0x8063003C, 0xC0030040, 0x4E800020])               # lfs f0, 0x40(r3)
    with pytest.raises(ValueError, match="X-form"):
        field_words([0x9421FFE0, 0x8063003C, 0x7C83202E, 0x4E800020])               # lwzx r4, r3, r4
    _, _, listing = field_words([0x9421FFE0, 0x8063003C, 0x907F0010, 0x4E800020])   # stw r3, 0x10(r31)
    assert "stores the pointer" in listing[0]
