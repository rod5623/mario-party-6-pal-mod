"""apply_mg_capacity_patch: the guard caves, run in tests/builders' tiny PPC interpreter where it helps."""
import struct

import pytest

from tools.lib.dol import encode_branch
from tools.lib.minigames import OVERLAY_SLOTS, OVERLAY_TABLE, TABLES_CAVES
from tools.lib.ppc import ha, lo
from tools.patches import apply_mg_capacity_patch as cap


def words(blob):
    return list(struct.unpack(f">{len(blob) // 4}I", blob))


def branch_target(source, word):
    disp = word & 0x03FFFFFC
    if disp & 0x02000000:
        disp -= 0x04000000
    return source + disp


def test_caves_fit_their_slots():
    for address, code, size in ((cap.CAVE_UNLOCK, cap.unlock_cave(), 0x40), (cap.CAVE_PAUSE, cap.pause_cave(), 0x40),
                                (cap.CAVE_FREE_TYPE, cap.free_cave(cap.CAVE_FREE_TYPE, 0, cap.FREE_TYPE_SITE), 0x40),
                                (cap.CAVE_FREE_RARE, cap.free_cave(cap.CAVE_FREE_RARE, 0xE, cap.FREE_RARE_SITE), 0x40)):
        assert TABLES_CAVES <= address and len(code) <= size


def test_unlock_cave_returns_to_the_setter_or_leaves_it():
    w = words(cap.unlock_cave())
    assert w[0] == cap.UNLOCK_WORD                               # the displaced subi
    assert w[1] == 0x28030000 | cap.UNLOCK_BITS                  # cmplwi r3, 128
    assert branch_target(cap.CAVE_UNLOCK + 12, w[3]) == cap.UNLOCK_SITE + 4
    assert w[-4:] == [0x83E1000C, 0x83C10008, 0x38210010, 0x4E800020]   # the setter's own epilogue


def test_pause_cave_skips_full_categories():
    w = words(cap.pause_cave())
    assert w[0] == 0xA81E0004 and w[1] == 0x2C000000 | cap.CATEGORY_SLOTS    # lha r0,4(r30); cmpwi r0,slots
    assert w[3] == cap.PAUSE_WORD
    assert branch_target(cap.CAVE_PAUSE + 16, w[4]) == cap.PAUSE_SITE + 4
    assert branch_target(cap.CAVE_PAUSE + 20, w[5]) == cap.PAUSE_NEXT


def test_free_caves_return_to_the_next_entry():
    for field, site in ((0, cap.FREE_TYPE_SITE), (0xE, cap.FREE_RARE_SITE)):
        w = words(cap.free_cave(cap.CAVE_FREE_TYPE, field, site))
        assert w[0] == 0xA8030000 | field and w[1] == 0x2C000000 | cap.CATEGORY_SLOTS
        assert w[2] == 0x4D800020                                # bltlr
        assert (site + 4) + (w[4] & 0xFFFF) == cap.FREE_NEXT      # addi r0, r0, skip


def fake_dol():
    """Text slot 0 covering the overlay reference and the vanilla table; text slot 4 for section 20."""
    base = 0x80005A00
    low = bytearray(cap.VANILLA_OVERLAYS + 8 * cap.OVERLAY_ROWS - base)
    struct.pack_into(">2I", low, cap.OVERLAY_REFERENCE - base, 0x3C800000 | ha(cap.VANILLA_OVERLAYS),
                     0x38840000 | lo(cap.VANILLA_OVERLAYS))
    for i in range(cap.VANILLA_COUNT):
        struct.pack_into(">Ii", low, cap.VANILLA_OVERLAYS - base + 8 * i, 0x80220000 + 0x10 * i, 0)
    struct.pack_into(">Ii", low, cap.VANILLA_OVERLAYS - base + 8 * cap.VANILLA_COUNT, 0, -1)
    high = bytearray(8 * OVERLAY_SLOTS)
    header = bytearray(0x100)
    for slot, address, data, offset in ((0, base, low, 0x100), (4, OVERLAY_TABLE, high, 0x100 + len(low))):
        struct.pack_into(">I", header, 4 * slot, offset)
        struct.pack_into(">I", header, 0x48 + 4 * slot, address)
        struct.pack_into(">I", header, 0x90 + 4 * slot, len(data))
    return header + low + high


def test_overlay_move_is_idempotent_and_keeps_later_rows():
    dol = bytearray(fake_dol())
    assert not cap.overlay_table_moved(dol)
    cap.move_overlays(dol)
    assert cap.overlay_table_moved(dol)
    start = 0x100 + (cap.VANILLA_OVERLAYS + 8 * cap.OVERLAY_ROWS - 0x80005A00)
    assert struct.unpack_from(">Ii", dol, start + 8 * cap.VANILLA_COUNT) == (0, -1)
    # clone_board's slot 0x70 and a later step's overlay 131 survive a re-run
    struct.pack_into(">I", dol, start + 8 * 0x70, 0x802F9E00)
    struct.pack_into(">Ii", dol, start + 8 * cap.VANILLA_COUNT, 0x80306400, 0)
    before = bytes(dol)
    cap.move_overlays(dol)
    assert bytes(dol) == before


def test_branches_reach_section_20():
    for site in (cap.UNLOCK_SITE, cap.PAUSE_SITE):
        assert branch_target(site, encode_branch(site, TABLES_CAVES)) == TABLES_CAVES


def test_lists_hold_more_than_vanilla():
    assert cap.CATEGORY_SLOTS > cap.OLD_SLOTS
    assert cap.FREE_LIST >= cap.FREE_OLD_BSS and cap.FREE_LIST % 8 == 0
    assert cap.PAUSE_CATEGORY == 6 + 2 * cap.CATEGORY_SLOTS


def test_caves_accept_their_old_versions():
    assert [a for a, _ in cap.caves()] == [a for a, _ in cap.caves(cap.OLD_SLOTS)]
    assert all(len(new) == len(old) for (_, new), (_, old) in zip(cap.caves(), cap.caves(cap.OLD_SLOTS)))


def text_rel(words, relocs):
    """A REL: module 1, .text (section 1) = words, bss (section 6) of FREE_OLD_BSS, one module-1 import block
    with relocs [(text offset, kind, addend into bss)]."""
    text = struct.pack(f">{len(words)}I", *words)
    table, text_at = 0x40, 0x100
    imports = text_at + len(text)
    records = struct.pack(">HBBI", 0, 202, 1, 0)
    previous = 0
    for offset, kind, addend in relocs:
        records += struct.pack(">HBBI", offset - previous, kind, cap.FREE_BSS_SECTION, addend)
        previous = offset
    records += struct.pack(">HBBI", 0, 203, 0, 0)
    rel = bytearray(imports + 8 + len(records))
    struct.pack_into(">I", rel, 0, 1)
    struct.pack_into(">II", rel, 0xC, 7, table)
    struct.pack_into(">I", rel, 0x20, cap.FREE_OLD_BSS)
    struct.pack_into(">III", rel, 0x24, imports + 8, imports, 8)
    struct.pack_into(">II", rel, table + 8, text_at | 1, len(text))
    struct.pack_into(">II", rel, table + 8 * cap.FREE_BSS_SECTION, 0, cap.FREE_OLD_BSS)
    rel[text_at:text_at + len(text)] = text
    struct.pack_into(">II", rel, imports, 1, imports + 8)
    rel[imports + 8:] = records
    return rel


def test_grow_free_lists_on_a_small_rel():
    stride = [cap.slwi(4, 0, 7), 0x3C600000, 0x38030000, 0x7C602214]      # slwi r4,r0,7; lis; addi; add
    rare = [cap.slwi(4, 0, 2), 0x3C600000, 0x38030000, 0x7C602214, 0xB3E30380]   # ...; sth r31, 0x380(r3)
    words = stride + rare + [0] * (cap.FREE_CLEAR // 4 - 9) + [cap.i_cmpwi(0, cap.OLD_SLOTS)]
    rel = text_rel(words, [(6, 6, 0x580), (10, 4, 0x580), (22, 6, 0x580), (26, 4, 0x580)])
    with pytest.raises(RuntimeError, match="expected 67 and 3"):
        cap.grow_free_lists(bytearray(rel))
    cap.grow_free_lists(rel, expected=(1, 1))
    once = bytes(rel)
    assert cap.text_word(rel, 0) == cap.slwi(4, 0, 8)
    assert cap.text_word(rel, 32) == 0xB3E30700
    assert cap.text_word(rel, cap.FREE_CLEAR) == cap.i_cmpwi(0, cap.CATEGORY_SLOTS)
    assert struct.unpack_from(">I", rel, 0x20)[0] == cap.FREE_BSS
    cap.grow_free_lists(rel, expected=(1, 1))
    assert bytes(rel) == once


def test_free_play_reads_pictures_one_file_at_a_time():
    assert len(set(cap.FREE_PICTURE_READS)) == 8
    assert cap.FN_READ_NUM_SHORT_FORCE != cap.FN_SEL_HEAP_READ_NUM
