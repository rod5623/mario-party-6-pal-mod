"""The minigame table (MgDataTbl) and the DOL sections that apply_mgtable_move_patch.py adds for it.

Two sections:
  * Section 15 (data slot 15, CAVE_BASE): the table's first relocated home. The table now lives in
    section 20, and section 15 only holds the caves other patches put in its tail (+0x2F00 onwards,
    patching-guide.md section 4.2). Its first 0x2F00 bytes are zero and free.
  * Section 20 (text slot 4, TABLES_BASE): the "tables" section. It holds MgDataTbl (NEW_BASE, room for
    MG_MAX_ENTRIES entries plus the terminator), the overlay table (mg_capacity), the data dir table
    (pagoda_board), a string pool for new file paths, and code caves.
"""
import struct

from tools.lib.game import GW_SYSTEM
from tools.lib.ppc import LBZ, LHZ, ha, i_add, i_addi, i_cmplwi, i_lis, i_mem, i_mulli, lo

MG_TYPE_BATTLE = 3

OLD_BASE = 0x8022FF44

ENTRY_SIZE = 0x7C

# Section 15: caves only (the table moved on to section 20).
SECTION_SLOT = 15  # data slot
CAVE_BASE = 0x802F49A0  # vanilla __ArenaLo (see ldscript.lcf)
CAVE_SIZE = 0x3400
CAVE_END = CAVE_BASE + CAVE_SIZE  # 0x802F7DA0, where section 16 starts

# Section 20: after sections 16-19 (0x802F7DA0-0x802FB1A0), in free text slot 4.
TABLES_SLOT = 4  # text slot
TABLES_BASE = 0x802FB1A0
TABLES_SIZE = 0x8000
TABLES_END = TABLES_BASE + TABLES_SIZE  # 0x803031A0

# MgDataTbl at the start of section 20. Every table index is also stored in a byte somewhere
# (menus use 0xFF as an end marker), so it must stay below 255.
NEW_BASE = TABLES_BASE
TABLE_REGION = 0x5000
MG_ROWS = TABLE_REGION // ENTRY_SIZE  # 165 rows
MG_MAX_ENTRIES = MG_ROWS - 1  # indices 0-163, then the terminator
NEW_SIZE = TABLE_REGION
NEW_END = NEW_BASE + NEW_SIZE

# The rest of section 20.
OVERLAY_TABLE = TABLES_BASE + 0x5000  # {char *path, 0} per overlay (mg_capacity)
OVERLAY_SLOTS = 256
DATA_DIR_TABLE = TABLES_BASE + 0x5800  # {char *path, -1} per data dir, then {0, ..} (pagoda_board)
DATA_DIR_SLOTS = 384
STRING_POOL = TABLES_BASE + 0x6400  # file paths for new overlays, data dirs and movies
STRING_POOL_END = TABLES_BASE + 0x7000  # mp7_minigames keeps its last 0x100 bytes for its motion hook
TABLES_CAVES = TABLES_BASE + 0x7000  # code caves (mg_capacity from +0x7000, mp7_minigames +0x7100-+0x7800)
BATTLE_THUMBS = TABLES_BASE + 0x7800  # the Battle thumbnail table (battle_thumbs, mp7_minigames; 0xC x 64 rows)
CATEGORY_SLOTS = 64  # games per category in Free Play and the pause list (mg_capacity)
PAUSE_CATEGORY = 6 + 2 * CATEGORY_SLOTS  # PauseSingleMGListGet: {s16 no, unlocked, count; u8 index, flags}[...]
PAUSE_LIST = TABLES_BASE + 0x7B00  # its 6 categories (mg_capacity; the vanilla 0x1A4 at 0x802DA500 is too small)
PAUSE_LIST_END = PAUSE_LIST + 6 * PAUSE_CATEGORY
assert OVERLAY_TABLE + 8 * OVERLAY_SLOTS == DATA_DIR_TABLE
assert DATA_DIR_TABLE + 8 * DATA_DIR_SLOTS == STRING_POOL
SOUND_GROUPS = TABLES_BASE + 0x7E40  # extension rows of sndGrpTable (mp7_minigames; 0x14 each, -1 ends them)
SOUND_GROUPS_END = TABLES_END
assert BATTLE_THUMBS + 0xC * 64 <= PAUSE_LIST and PAUSE_LIST_END <= SOUND_GROUPS < TABLES_END


def section(dol, slot):
    """(file offset, address, size) of DOL section `slot` (0-6 text, 7-17 data)."""
    return tuple(struct.unpack_from(">I", dol, base + 4 * slot)[0] for base in (0, 0x48, 0x90))


def table_moved(dol):
    """True once apply_mgtable_move_patch.py has run: both of its sections are in place."""
    return (section(dol, SECTION_SLOT)[1:] == (CAVE_BASE, CAVE_SIZE)
            and section(dol, TABLES_SLOT)[1:] == (TABLES_BASE, TABLES_SIZE))


def emit_type_check(a, reg_a, reg_b, not_battle_label, mg_type=MG_TYPE_BATTLE):
    """cmplwi MgDataTbl[GwSystem.mgNo].type, mg_type; bne not_battle_label (clobbers reg_a, reg_b)."""
    a.word(i_lis(reg_a, ha(GW_SYSTEM + 0x38)))
    a.word(i_mem(LHZ, reg_a, reg_a, lo(GW_SYSTEM + 0x38)))
    a.word(i_mulli(reg_a, reg_a, ENTRY_SIZE))
    a.word(i_lis(reg_b, ha(NEW_BASE)))
    a.word(i_addi(reg_b, reg_b, lo(NEW_BASE)))
    a.word(i_add(reg_a, reg_a, reg_b))
    a.word(i_mem(LBZ, reg_a, reg_a, 2))
    a.word(i_cmplwi(reg_a, mg_type))
    a.branch("bne", not_battle_label)
