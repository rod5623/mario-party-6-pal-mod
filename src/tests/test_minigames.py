"""tools.lib.minigames: the relocated MgDataTbl and emit_type_check."""
import struct

from tools.lib import minigames
from tools.lib.game import GW_SYSTEM
from tools.lib.minigames import ENTRY_SIZE, NEW_BASE, NEW_END, NEW_SIZE, SECTION_SLOT, emit_type_check
from tools.lib.ppc import Asm, ha, lo


def assembled():
    a = Asm(0x80300000)
    emit_type_check(a, 3, 4, "not_battle")
    a.word(0x60000000)
    a.label("not_battle")
    return list(struct.unpack(">10I", a.assemble()))


def test_type_check_words():
    words = assembled()
    lis, addi = words[3], words[4]
    assert lis >> 26 == 15 and (lis >> 21) & 31 == 4 and lis & 0xFFFF == ha(NEW_BASE)
    assert addi >> 26 == 14 and (addi >> 16) & 31 == 4 and addi & 0xFFFF == lo(NEW_BASE)
    assert words[0] & 0xFFFF == ha(GW_SYSTEM + 0x38)
    assert words[2] & 0xFFFF == ENTRY_SIZE                  # mulli by the entry size
    assert words[6] >> 26 == 34 and words[6] & 0xFFFF == 2  # lbz type at +2
    assert words[7] >> 26 == 10 and words[7] & 0xFFFF == minigames.MG_TYPE_BATTLE


def test_type_check_ends_in_bne_to_label():
    bne = assembled()[8]
    assert bne >> 26 == 16 and (bne >> 21) & 31 == 4 and (bne >> 16) & 31 == 2
    assert bne & 0xFFFC == 8                                # skips the nop to the label


def test_table_constants():
    assert NEW_END == NEW_BASE + NEW_SIZE
    assert SECTION_SLOT == 15


def test_sections_follow_each_other():
    """Section 15 ends where section 16 starts (0x802F7DA0); section 20 starts where section 19 ends."""
    assert minigames.CAVE_END == 0x802F7DA0
    assert minigames.TABLES_BASE == 0x802FB1A0
    assert minigames.TABLES_END == minigames.TABLES_BASE + minigames.TABLES_SIZE


def test_table_capacity():
    """Room for the MP7 and MP5 batches (about 48 entries after the 89 in use), and every index fits a byte."""
    assert minigames.MG_ROWS * ENTRY_SIZE <= minigames.TABLE_REGION
    assert minigames.MG_MAX_ENTRIES >= 89 + 48
    assert minigames.MG_MAX_ENTRIES < 0xFF


def test_section_20_regions_do_not_overlap():
    regions = [(NEW_BASE, NEW_END), (minigames.OVERLAY_TABLE, minigames.OVERLAY_TABLE + 8 * minigames.OVERLAY_SLOTS),
               (minigames.DATA_DIR_TABLE, minigames.DATA_DIR_TABLE + 8 * minigames.DATA_DIR_SLOTS),
               (minigames.STRING_POOL, minigames.STRING_POOL_END),
               (minigames.TABLES_CAVES, minigames.TABLES_END)]
    for (_, end), (start, _) in zip(regions, regions[1:]):
        assert end <= start
    assert regions[-1][1] <= minigames.TABLES_END


def test_table_moved_needs_both_sections():
    dol = bytearray(0x100)
    struct.pack_into(">2I", dol, 0x48 + 4 * SECTION_SLOT, minigames.CAVE_BASE, 0)
    struct.pack_into(">I", dol, 0x90 + 4 * SECTION_SLOT, minigames.CAVE_SIZE)
    assert not minigames.table_moved(dol)       # a build from before section 20
    struct.pack_into(">I", dol, 0x48 + 4 * minigames.TABLES_SLOT, minigames.TABLES_BASE)
    struct.pack_into(">I", dol, 0x90 + 4 * minigames.TABLES_SLOT, minigames.TABLES_SIZE)
    assert minigames.table_moved(dol)
