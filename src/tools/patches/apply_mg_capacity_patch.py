"""Room for more minigames: the overlay table moves, and the game's limits on the minigame table are raised.

mgtable_move gives MgDataTbl room for MG_MAX_ENTRIES entries (tools.lib.minigames). This step makes the rest of
the game safe with that many, and gives new minigames overlay slots. It is sized for the MP7 batch (about 17
entries) and a later MP5 batch (about 15): plans/mp7-minigames/README.md, "Engine capacity".

main.dol:
  * Overlay table: the vanilla table (0x8022D404, 131 entries {char *path, 0} and a {0, -1} row) is copied to
    section 20 (OVERLAY_TABLE, OVERLAY_SLOTS rows). Its one reference, the lis/addi pair at 0x80005A10 passed to
    omMasterInit, is re-pointed. omDLLInit keeps only the pointer and indexes it by overlay number; the count
    argument (li r5,0x83) is unused, so it is left alone. Later steps add overlays from 131 by replacing the
    {0, -1} row; a re-run only rewrites rows 0-130 (and the {0, -1} row while row 131 is still free).
    The vanilla table stays in place, unused. The per-overlay sound group list (HuAudDllSndGrpSet) is
    searched by overlay number and falls back to m601's group, so it needs nothing here.
  * GWMgUnlockSet (0x8003CD28) sets bit (id - 601) of GwCommon.mgUnlock[4] with no bounds check, and callers
    pass table index + 601: from index 128 it would write past the array into the save data. The `subi r3,
    r3,0x259` at 0x8003CD34 becomes a branch to CAVE_UNLOCK, which returns without writing when the bit number
    is 128 or more. Reads (GWMgUnlockGet) already answer 1 for every id (unlock_all).
  * PauseSingleMGListGet (0x801928BC) sorts the table into 6 categories of 32 slots (0x46 bytes each: s16 no,
    unlocked, count, then {u8 index, u8 flags}[32]) in the 0x1A4 bytes at 0x802DA500, with no bounds check. The
    list moves to section 20 (tools.lib.minigames.PAUSE_LIST) with CATEGORY_SLOTS slots per category: its four
    lis/addi references (PAUSE_REFERENCES) are re-pointed, the memset size (0x801928DC) grows and the five
    `mulli ..,0x46` (PAUSE_STRIDES, every one in the DOL) become PAUSE_CATEGORY. The pause screen pages through a
    category 8 at a time up to its count, so nothing else changes. The `clrlwi r4,r31,24` at 0x801929B4 becomes a
    branch to CAVE_PAUSE, which skips the entry when its category is full.

mgmfreedll.rel (Free Play), current output else the original:
  * fn_1_344 walks at most 100 table entries (.text 0x79C `cmpwi r0,0x64`): raised to MG_ROWS, so it reaches
    the terminator.
  * Its 8 categories of 32 slots (bss_580, 0x80 bytes, {s16 index, s16 unlocked} per slot) move to the end of
    the REL's bss with CATEGORY_SLOTS slots (FREE_LIST, bss grows to FREE_BSS): all 70 lis/addi pairs re-point
    there, the 67 `slwi rX,rCat,7` before them become `slwi rX,rCat,8`, and the 3 rare-category accesses keep
    their `slwi ..,2` but their +0x380/+0x382 become +0x700/+0x702. The clear loop's `cmpwi r0,0x20` (.text 0x514)
    becomes CATEGORY_SLOTS. The menu is a two-column list scrolled by rows up to the count, so nothing else
    changes. Two module-0 calls guard the count reads: .text 0x6A8 (`lha r0,0(r3)`, a type's category) ->
    CAVE_FREE_TYPE and .text 0x5AC (`lha r0,0xE(r3)`, the rare category) -> CAVE_FREE_RARE. Each redoes the load,
    and when the category is full returns to the next-entry label .L_794 instead (the function saved LR in its
    frame). A full category leaves the game out of Free Play.
  * Instruction pictures: Free Play reads each game's picture (MgDataTbl +0x10, dir 48 instpic.bin) with
    HuDataSelHeapReadNum, which first loads the whole archive into HEAP_DVD (0x500000). With the added games'
    pictures instpic.bin outgrew the room left there (OSPanic in dvd.c, "Memory Allocation Error"). The 8 calls
    (FREE_PICTURE_READS, the plain and the language-picture read at each of the 4 places) are re-pointed at
    HuDataReadNumHeapShortForce, which takes the same arguments (number, num, heap) and reads only that file, as
    the instruction screen and the battle, bingo, practice and tournament menus already do.

Left as they are, checked by reading every function that indexes the table (plans/mp7-minigames/README.md):
the board pickers (their 0x64 loops are shuffles; their stack arrays hold 128-132 per type), Solo mode
(mdsingdll walks the first 100 entries, so newer games just don't appear there), and the Bingo, practice and
Tournament modes (their 100-101 loops count their own picked lists in lbl_8028E190).

Caves: section 20 at TABLES_CAVES. Needs mgtable_move (section 20). Run before clone_board, which re-points
overlay 0x70 in the moved table. Idempotent.
Status: confirmed in Dolphin (2026-11-26) with 32 per category: the game plays as before (boot, board minigames,
Free Play, pause list, Pagoda Peak). The move to 64 per category and the single-file picture reads are confirmed
too (2026-11-26, with 33 4P games). Before the reads were re-pointed, Free Play hit the OSPanic above with 12 MP7
pictures appended. Free Play now reads a picture from disc on every cursor move, which makes scrolling slightly
choppy (plans/mp7-minigames/README.md, session 3 plan item 5).
"""
import struct

from tools.lib import extra_boards
from tools.lib.dol import dol_offset, encode_branch, replace_bytes, write_cave
from tools.lib.minigames import (
    CATEGORY_SLOTS, MG_ROWS, OVERLAY_SLOTS, OVERLAY_TABLE, PAUSE_CATEGORY, PAUSE_LIST, TABLES_CAVES, table_moved,
)
from tools.lib.paths import BUILD, DOL, ROOT
from tools.lib.ppc import BLR, MFLR, MTLR, Asm, ha, i_addi, i_cmplwi, i_cmpwi, i_mem, lo
from tools.lib.rel import add_calls, check_words, import_blocks, retarget_call, text_base, walk_relocs

LHA, LWZ = 42, 32

# --- overlay table ---------------------------------------------------------------------------------
VANILLA_OVERLAYS = 0x8022D404
VANILLA_COUNT = 131
OVERLAY_ROWS = VANILLA_COUNT + 1          # the entries and the {0, -1} row after them
OVERLAY_REFERENCE = 0x80005A10            # lis r4, then addi r4,r4 at +4
assert OVERLAY_ROWS <= OVERLAY_SLOTS

# --- GWMgUnlockSet -----------------------------------------------------------------------------------
UNLOCK_SITE = 0x8003CD34                  # subi r3, r3, 0x259
UNLOCK_WORD = 0x3863FDA7
UNLOCK_BITS = 128                         # GwCommon.mgUnlock[4]

# --- PauseSingleMGListGet ----------------------------------------------------------------------------
PAUSE_SITE = 0x801929B4                   # clrlwi r4, r31, 24
PAUSE_WORD = 0x57E4063E
PAUSE_NEXT = 0x80192A80                   # .L_80192A80: addi r31, r31, 1 (next entry)
OLD_SLOTS = 32                            # vanilla, and this step's caves before the lists grew
PAUSE_OLD_LIST, PAUSE_OLD_CATEGORY = 0x802DA500, 0x46
PAUSE_REFERENCES = (0x801932C4, 0x801932DC, 0x80193410, 0x801934B8)    # lis rX; addi rY, rX (the list)
PAUSE_STRIDES = (0x801928F0, 0x801929AC, 0x80192AAC, 0x801930F0, 0x8019340C)    # mulli rD, rA, 0x46
PAUSE_MEMSET = 0x801928DC                 # li r5, 0x1A4

CAVE_UNLOCK = TABLES_CAVES
CAVE_PAUSE = TABLES_CAVES + 0x40
CAVE_FREE_TYPE = TABLES_CAVES + 0x80
CAVE_FREE_RARE = TABLES_CAVES + 0xC0
CAVES_END = TABLES_CAVES + 0x100

# --- Free Play (mgmfreedll) -------------------------------------------------------------------------
FREE_REL = "mgmfreedll.rel"
FREE_LIMIT = 0x79C                        # cmpwi r0, 0x64
FREE_LIMIT_WORD = 0x2C000064
FREE_TYPE_SITE, FREE_TYPE_WORD = 0x6A8, "a8030000"     # lha r0, 0(r3)
FREE_RARE_SITE, FREE_RARE_WORD = 0x5AC, "a803000e"     # lha r0, 0xE(r3)
FREE_NEXT = 0x794                         # .L_00000794: addi r31, r31, 1 (next entry)
FREE_PICTURE_READS = (0x17A8, 0x17D4, 0x334C, 0x3380, 0xB1B0, 0xB1E0, 0xBFD0, 0xBFFC)
FN_SEL_HEAP_READ_NUM = 0x80008DD4         # HuDataSelHeapReadNum(number, num, heap): loads the whole archive
FN_READ_NUM_SHORT_FORCE = 0x80009B08      # HuDataReadNumHeapShortForce(number, num, heap): reads one file
FREE_CLEAR = 0x514                        # cmpwi r0, 0x20 (the slot loop that clears the lists)
FREE_OLD_LIST, FREE_OLD_BSS = 0x580, 0x9E4
FREE_LIST = 0x9E8                         # the moved lists, at the end of the bss (8-aligned)
FREE_CATEGORY = 4 * CATEGORY_SLOTS
FREE_BSS = FREE_LIST + 8 * FREE_CATEGORY
FREE_BSS_SECTION = 6
assert FREE_CATEGORY == 1 << 8            # slwi rX, rCat, 8
REL_SRC = ROOT / "orig" / "GP6P01" / "files" / "dll"
REL_OUT = BUILD / "files" / "dll"


def b_to(source, target):
    return encode_branch(source, target)


def unlock_cave():
    """subi r3,r3,0x259; cmplwi r3,128; bge out; b back; out: the function's own epilogue (it is a leaf)."""
    a = Asm(CAVE_UNLOCK)
    a.word(UNLOCK_WORD)
    a.word(i_cmplwi(3, UNLOCK_BITS))
    a.branch("bge", "out")
    a.word(b_to(CAVE_UNLOCK + 12, UNLOCK_SITE + 4))
    a.label("out")
    a.word(i_mem(LWZ, 31, 1, 0xC))
    a.word(i_mem(LWZ, 30, 1, 0x8))
    a.word(i_addi(1, 1, 0x10))
    a.word(BLR)
    return a.assemble()


def pause_cave(slots=CATEGORY_SLOTS):
    """Skip the entry when its category (r30) already holds `slots`; else the displaced clrlwi and back.
    r0 and cr0 are free: the original code loads r0 right after and sets cr0 before its next compare."""
    a = Asm(CAVE_PAUSE)
    a.word(i_mem(LHA, 0, 30, 4))
    a.word(i_cmpwi(0, slots))
    a.branch("bge", "full")
    a.word(PAUSE_WORD)
    a.word(b_to(CAVE_PAUSE + 16, PAUSE_SITE + 4))
    a.label("full")
    a.word(b_to(CAVE_PAUSE + 20, PAUSE_NEXT))
    return a.assemble()


def free_cave(address, field, site, slots=CATEGORY_SLOTS):
    """Called from mgmfreedll at `site`: redo `lha r0,field(r3)`; when the category is full return to .L_794."""
    a = Asm(address)
    a.word(i_mem(LHA, 0, 3, field))
    a.word(i_cmpwi(0, slots))
    a.word(0x4D800020)                    # bltlr
    a.word(MFLR(0))
    a.word(i_addi(0, 0, FREE_NEXT - (site + 4)))
    a.word(MTLR(0))
    a.word(BLR)
    return a.assemble()


def overlay_table_moved(dol):
    """True once the overlay table reference points at section 20 (for clone_board's check)."""
    lis, addi = struct.unpack_from(">2I", dol, dol_offset(dol, OVERLAY_REFERENCE))
    return lis & 0xFFFF == ha(OVERLAY_TABLE) and addi & 0xFFFF == lo(OVERLAY_TABLE)


def move_overlays(dol):
    rows = bytes(dol[dol_offset(dol, VANILLA_OVERLAYS):dol_offset(dol, VANILLA_OVERLAYS) + 8 * OVERLAY_ROWS])
    entries = [struct.unpack_from(">Ii", rows, 8 * i) for i in range(OVERLAY_ROWS)]
    if any(path == 0 or zero for path, zero in entries[:-1]) or entries[-1] != (0, -1):
        raise RuntimeError(f"Unexpected overlay table at {VANILLA_OVERLAYS:#010x}")
    start = dol_offset(dol, OVERLAY_TABLE)
    head = 8 * VANILLA_COUNT
    current = bytes(dol[start:start + head])
    if current not in (bytes(head), rows[:head]):
        # clone_board re-points the extra boards' overlays (0x70, 0x79): accept their rows, keep them
        mine = bytearray(rows[:head])
        for board in extra_boards.BOARDS:
            at = 8 * board.overlay
            mine[at:at + 8] = current[at:at + 8]
        if current != bytes(mine):
            raise RuntimeError(f"Section 20 at {OVERLAY_TABLE:#010x} (overlay table) holds unexpected bytes")
    else:
        dol[start:start + head] = rows[:head]
    tail = start + head
    if bytes(dol[tail:tail + 8]) == bytes(8):
        dol[tail:tail + 8] = rows[head:]
    for at, imm_old, imm_new in ((OVERLAY_REFERENCE, ha(VANILLA_OVERLAYS), ha(OVERLAY_TABLE)),
                                 (OVERLAY_REFERENCE + 4, lo(VANILLA_OVERLAYS), lo(OVERLAY_TABLE))):
        word = struct.unpack_from(">I", dol, dol_offset(dol, at))[0] & 0xFFFF0000
        replace_bytes(dol, dol_offset(dol, at), struct.pack(">I", word | imm_old), struct.pack(">I", word | imm_new),
                      f"overlay table reference at {at:#010x}")
    print(f"main.dol: overlay table moved to {OVERLAY_TABLE:#010x} ({OVERLAY_SLOTS} slots, {VANILLA_COUNT} used)")


def caves(slots=CATEGORY_SLOTS):
    return ((CAVE_UNLOCK, unlock_cave()), (CAVE_PAUSE, pause_cave(slots)),
            (CAVE_FREE_TYPE, free_cave(CAVE_FREE_TYPE, 0, FREE_TYPE_SITE, slots)),
            (CAVE_FREE_RARE, free_cave(CAVE_FREE_RARE, 0xE, FREE_RARE_SITE, slots)))


def write_caves(dol):
    """This step's caves; a build from before the lists grew holds the OLD_SLOTS versions, which are replaced."""
    for (address, code), (_, old) in zip(caves(), caves(OLD_SLOTS)):
        at = dol_offset(dol, address)
        if bytes(dol[at:at + len(old)]) == old:
            dol[at:at + len(old)] = bytes(len(old))
        write_cave(dol, address, code)
    assert caves()[-1][0] + len(caves()[-1][1]) <= CAVES_END


def word_at(dol, address):
    return struct.unpack_from(">I", dol, dol_offset(dol, address))[0]


def set_word(dol, address, old, new, what):
    replace_bytes(dol, dol_offset(dol, address), struct.pack(">I", old), struct.pack(">I", new),
                  f"{what} at {address:#010x}")


def move_pause_list(dol):
    """PauseSingleMGListGet's list: to PAUSE_LIST, PAUSE_CATEGORY bytes per category."""
    for at in PAUSE_REFERENCES:
        lis, addi = word_at(dol, at), word_at(dol, at + 4)
        if lis >> 26 != 15 or addi >> 26 != 14 or (addi >> 16) & 31 != (lis >> 21) & 31:
            raise RuntimeError(f"pause list reference at {at:#010x}: {lis:08x} {addi:08x}")
        set_word(dol, at, lis & 0xFFFF0000 | ha(PAUSE_OLD_LIST), lis & 0xFFFF0000 | ha(PAUSE_LIST), "pause list @ha")
        set_word(dol, at + 4, addi & 0xFFFF0000 | lo(PAUSE_OLD_LIST), addi & 0xFFFF0000 | lo(PAUSE_LIST),
                 "pause list @l")
    for at in PAUSE_STRIDES:
        w = word_at(dol, at)
        if w >> 26 != 7:
            raise RuntimeError(f"pause list stride at {at:#010x}: {w:08x}")
        set_word(dol, at, w & 0xFFFF0000 | PAUSE_OLD_CATEGORY, w & 0xFFFF0000 | PAUSE_CATEGORY, "pause list stride")
    set_word(dol, PAUSE_MEMSET, 0x38A00000 | 6 * PAUSE_OLD_CATEGORY, 0x38A00000 | 6 * PAUSE_CATEGORY,
             "pause list memset size")


def patch_dol():
    dol = bytearray(DOL.read_bytes())
    if not table_moved(dol):
        raise SystemExit("Run apply_mgtable_move_patch.py first: this step's tables and caves are in its section 20")
    move_overlays(dol)
    write_caves(dol)
    move_pause_list(dol)
    for site, word, cave, name in ((UNLOCK_SITE, UNLOCK_WORD, CAVE_UNLOCK, "GWMgUnlockSet"),
                                   (PAUSE_SITE, PAUSE_WORD, CAVE_PAUSE, "PauseSingleMGListGet")):
        replace_bytes(dol, dol_offset(dol, site), struct.pack(">I", word), struct.pack(">I", b_to(site, cave)),
                      f"{name} at {site:#010x}")
    DOL.write_bytes(dol)
    print(f"main.dol: GWMgUnlockSet ignores ids past bit {UNLOCK_BITS - 1}; the pause list holds "
          f"{CATEGORY_SLOTS} per category at {PAUSE_LIST:#010x}")


def patch_free_play():
    out = REL_OUT / FREE_REL
    data = bytearray((out if out.exists() else REL_SRC / FREE_REL).read_bytes())
    limit = text_base(data) + FREE_LIMIT
    replace_bytes(data, limit, struct.pack(">I", FREE_LIMIT_WORD), struct.pack(">I", i_cmpwi(0, MG_ROWS)),
                  f"{FREE_REL} table walk limit")
    check_words(data, FREE_TYPE_SITE, FREE_TYPE_WORD, "48000001")
    check_words(data, FREE_RARE_SITE, FREE_RARE_WORD, "48000001")
    added = add_calls(data, [(FREE_TYPE_SITE, CAVE_FREE_TYPE), (FREE_RARE_SITE, CAVE_FREE_RARE)])
    grow_free_lists(data)
    for site in FREE_PICTURE_READS:
        retarget_call(data, site, FN_SEL_HEAP_READ_NUM, FN_READ_NUM_SHORT_FORCE)
    REL_OUT.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"{FREE_REL}: walks {MG_ROWS} entries, {CATEGORY_SLOTS} per category ({added} calls added)")


def slwi(ra, rs, n):
    return 0x54000000 | rs << 21 | ra << 16 | n << 11 | (31 - n) << 1


def text_word(rel, offset):
    return struct.unpack_from(">I", rel, text_base(rel) + offset)[0]


def set_text_word(rel, offset, old, new, what):
    replace_bytes(rel, text_base(rel) + offset, struct.pack(">I", old), struct.pack(">I", new),
                  f"{FREE_REL} {what} at .text {offset:#x}")


def grow_free_lists(rel, expected=(67, 3)):
    """bss_580 -> FREE_LIST with CATEGORY_SLOTS per category (see the docstring). expected: the (category
    stride, rare-category) sites of the vanilla REL."""
    module = struct.unpack_from(">I", rel, 0)[0]
    table = struct.unpack_from(">I", rel, 0x10)[0]
    for at, what in ((0x20, "bss size"), (table + 8 * FREE_BSS_SECTION + 4, "bss section size")):
        replace_bytes(rel, at, struct.pack(">I", FREE_OLD_BSS), struct.pack(">I", FREE_BSS), f"{FREE_REL} {what}")
    strides = rare = 0
    for pos, section, offset, kind, target, addend in walk_relocs(rel, import_blocks(rel)[module]):
        if target != FREE_BSS_SECTION or addend not in (FREE_OLD_LIST, FREE_LIST):
            continue
        if section != 1 or kind not in (4, 6):      # R_PPC_ADDR16_LO, R_PPC_ADDR16_HA
            raise RuntimeError(f"{FREE_REL}: unexpected relocation to the lists at section {section} +{offset:#x}")
        struct.pack_into(">I", rel, pos + 4, FREE_LIST)
        if kind != 4:
            continue
        addi = offset - 2                            # the relocated halfword is the addi's low half
        before = text_word(rel, addi - 8)            # slwi rX, rIndex, n; lis; addi; add
        ra, rs = (before >> 16) & 31, (before >> 21) & 31
        if before in (slwi(ra, rs, 7), slwi(ra, rs, 8)):
            set_text_word(rel, addi - 8, slwi(ra, rs, 7), slwi(ra, rs, 8), "category stride")
            strides += 1
        elif before == slwi(ra, rs, 2):              # the rare category: slot index * 4, category 7 by offset
            access = text_word(rel, addi + 8)
            disp = access & 0xFFFF
            if access >> 26 not in (40, 42, 44) or disp not in (0x380, 0x382, 0x700, 0x702):
                raise RuntimeError(f"{FREE_REL}: rare-category access at .text {addi + 8:#x}: {access:08x}")
            old = 7 * 0x80 + (disp & 2)
            set_text_word(rel, addi + 8, access & 0xFFFF0000 | old, access & 0xFFFF0000 | 7 * FREE_CATEGORY + (disp & 2),
                          "rare-category offset")
            rare += 1
        else:
            raise RuntimeError(f"{FREE_REL}: list address at .text {addi:#x} not after slwi ..,7 ({before:08x})")
    if (strides, rare) != expected:
        raise RuntimeError(f"{FREE_REL}: {strides} category strides and {rare} rare accesses, expected "
                           f"{expected[0]} and {expected[1]}")
    set_text_word(rel, FREE_CLEAR, i_cmpwi(0, OLD_SLOTS), i_cmpwi(0, CATEGORY_SLOTS), "list clear loop")


def main():
    patch_dol()
    patch_free_play()


if __name__ == "__main__":
    main()
