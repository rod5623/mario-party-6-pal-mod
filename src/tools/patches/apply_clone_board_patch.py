"""Clone board: board number 11 runs from a new dll/w07dll.rel as a copy of Snowflake Lake (w04, board 3).

This proves a 7th party board slot before any new content goes in (docs/board-tables.md). Board 11
borrows board 3's entry in every table indexed by board number, so no table moves:
  * Every board-number read in tools.lib.board_tables.BOARD_NO_READS is `lbz r0,8(GwSystem)` then
    `clrlwi rd,rs,27`. The clrlwi becomes `bl` to a stub in the new section:
        clrlwi rd,rs,27; cmplwi cr7,rd,11; bnelr cr7; li rd,3; blr
    one stub per (rd, rs) pair. None of the hooked functions use cr7, and all save LR.
    Hooked: board music, orb list, pause logo, the opening name card and welcome text, the two
    boardNo == 3 capsule events, CapColMdlIdGet (DOL); mdpartydll's reads (the board DLL table and the
    cursor reset after a game); mdpresultdll fn_1_56C, so the 6-entry result tables and the record
    writers see 3 and the save arrays stay in range (board 11's records count under Snowflake Lake).
  * Boards after the second have no stub to take: their slot is an empty row high in the table (0xF0).
  * Overlay slot 0x70 (partyresultdll, a 156-byte stub nothing loads) is re-pointed to "dll/w07dll.rel", in the
    overlay table that apply_mg_capacity_patch.py moved to section 20.
  * HuAudDllSndGrpSet: `mr r28,r3` (0x800413D4) becomes `bl` to a lookup (sound_lookup) that maps overlay 0x70 to 0x7E
    (w04dll), so the clone gets w04's sound group. Its first version was one stub in section 18 (still there, unused).
  * w07dll.rel = w04Dll.rel (current output, else the original) with .text+0xCC `li r3,3` -> `li r3,11`,
    the board number passed to mbObjectSetup. It keeps w04's data dirs (233/234) and message bank.
  * Left alone: the charman win voice range 0x7B-0x82 excludes 0x70, so the win voice plays on the board.

The board select reaches overlay 0x70 through page 2 (apply_party_pages_patch.py EXTRA_BOARDS). Until
2026-11-25 the test aid clone_board_menu pointed Snowflake Lake's icon at it instead.

Boards 11 and up (tools.lib.extra_boards): the alias stub is `cmplwi cr7,rd,11; bltlr cr7; li rd,3`, so every
extra board borrows board 3's entries (the first version, `bnelr`, only aliased 11; its bytes are still accepted).
The sound group hook is a lookup with one case per registry board that has an overlay, in section 21.

Code: DOL section 18 in free text slot 2 (all data slots are used) at 0x802F9DA0, right after
section 17 (apply_egadd_morpher_patch.py), and section 21 in text slot 5 at 0x803031A0 (BOARD_BASE, after
section 20): the sound lookup here, the results label lookup (pagoda_board) and the board tables (pagoda_peak).
The OSSetArenaLo clamp is raised to the end of each.
Outputs: build/GP6P01/main.dol; files/dll/w07dll.rel, mdpartydll.rel (from party_pages's
build/GP6P01/mdpartydll/mdpartydll.rel, else the original; installing it is this step's) and mdpresultdll.rel
(from random_bonus's build/GP6P01/mdpresultdll/mdpresultdll.rel).
Run after unlucky (needs section 17) and mg_capacity (the moved overlay table). Idempotent.
Status: confirmed in Dolphin (2026-11-24) with clone_board_menu: the log shows DLLStart 112 and sound
group 25; opening, music, orb shop, pause, a full game, results, return to board select and saving all work,
and the other boards' records are unchanged.
"""
import struct

from tools.lib import extra_boards
from tools.lib.board_tables import BOARD_NO_READS, clrlwi27, dol_string
from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.minigames import TABLES_END
from tools.lib.paths import BUILD, DOL, REL_DIR, REL_ORIG
from tools.lib.ppc import BLR, i_li, i_rlwinm
from tools.lib.rel import add_calls, check_words, import_blocks, text_base, walk_relocs
from tools.patches import apply_egadd_morpher_patch as morpher
from tools.patches import apply_mgtable_move_patch as mg
from tools.patches import apply_mg_capacity_patch as capacity

FIRST_BOARD = extra_boards.BOARDS[0]    # the clone board: board 11, which pagoda_board gives its own REL
NEW_BOARD_NO = FIRST_BOARD.board_no
ALIAS = FIRST_BOARD.alias       # Snowflake Lake
OVERLAY_SLOT = FIRST_BOARD.overlay          # 0x70, partyresultdll
ALIAS_OVERLAY = FIRST_BOARD.donor_overlay   # 0x7E, w04dll
OVERLAY_TABLE = capacity.OVERLAY_TABLE    # the moved table in section 20, {char *path, 0} per overlay
ORIGINAL_PATH = FIRST_BOARD.stub_path
REL_SOURCE = "w04Dll.rel"
REL_NAME = FIRST_BOARD.rel_name
PATH = f"dll/{REL_NAME}".encode()
BOARD_NO_SITE = 0xCC            # .text: li r3,boardNo before bl mbObjectSetup
MDPRESULT_BUILT = BUILD / "mdpresultdll" / "mdpresultdll.rel"
MDPARTY_BUILT = BUILD / "mdpartydll" / "mdpartydll.rel"     # apply_party_pages_patch.py's rebuild

SOUND_SITE = 0x800413D4         # HuAudDllSndGrpSet: mr r28, r3
SOUND_WORD = 0x7C7C1B78

SECTION = 2                     # text slot
CODE_BASE = morpher.CODE_END    # 0x802F9DA0
CODE_SIZE = 0x400
CODE_END = CODE_BASE + CODE_SIZE
PATH_ADDR = CODE_BASE           # 0x20 bytes
SOUND_STUB = CODE_BASE + 0x20   # 6 words
STUBS = CODE_BASE + 0x40        # 5 words each
STUB_SIZE = 0x14

BNELR_CR7 = 0x4C9E0020
BLTLR_CR7 = 0x4D9C0020
BNE_CR7_NEXT = 0x409E000C       # bne cr7, +12: skip the 2-word case body

# DOL section 21 (text slot 5), the boards' own code and tables, from TABLES_END (section 20's end). clone_board
# adds it and writes the sound group lookup; pagoda_board writes the results label lookup; pagoda_peak the tables.
BOARD_SECTION = 5
BOARD_BASE = TABLES_END                     # 0x803031A0
BOARD_SIZE = 0x800
BOARD_END = BOARD_BASE + BOARD_SIZE
SOUND_LOOKUP = BOARD_BASE                   # 0x100 bytes: up to 15 boards
LABEL_LOOKUP = BOARD_BASE + 0x100           # 0x180 bytes: up to 22 boards
BOARD_TABLES = BOARD_BASE + 0x280           # pagoda_peak's four tables
BOARD_PATHS = BOARD_BASE + 0x680            # dll paths of the later boards' RELs, 0x20 bytes per registry index
assert BOARD_PATHS + 0x20 * len(extra_boards.BOARDS) <= extra_boards.DATA_PATHS, "too many extra boards for the path strings"
assert extra_boards.DATA_PATHS_END <= BOARD_END


def cmplwi_cr7(ra, imm):
    return (10 << 26) | (7 << 23) | (ra << 16) | imm


def stub_pairs():
    return sorted({(r.rd, r.rs) for r in BOARD_NO_READS})


def stub_address(rd, rs):
    return STUBS + STUB_SIZE * stub_pairs().index((rd, rs))


def alias_stub(rd, rs, final=True):
    """Boards below 11 return as they are, every extra board (11 and up) reads as ALIAS. `final=False` is the first
    version, which only aliased board 11 (bnelr): an earlier build's bytes, still accepted."""
    return [clrlwi27(rd, rs), cmplwi_cr7(rd, extra_boards.FIRST_BOARD_NO), BLTLR_CR7 if final else BNELR_CR7,
            i_li(rd, ALIAS), BLR]


def sound_stub():
    """The first version of the sound group hook (board 11 only). Unreferenced since sound_lookup, left in place."""
    return [SOUND_WORD, i_rlwinm(0, 3, 0, 16, 31), cmplwi_cr7(0, OVERLAY_SLOT), BNELR_CR7,
            i_li(28, ALIAS_OVERLAY), BLR]


def sound_lookup(boards=None):
    """HuAudDllSndGrpSet's `mr r28,r3`, then one case per extra board with an overlay: that overlay plays its
    donor's sound group. Only r0 and cr7 are used, like the first version."""
    words = [SOUND_WORD, i_rlwinm(0, 3, 0, 16, 31)]
    for b in extra_boards.BOARDS if boards is None else boards:
        if b.overlay is not None:
            words += [cmplwi_cr7(0, b.overlay), BNE_CR7_NEXT, i_li(28, b.donor_overlay), BLR]
    words.append(BLR)
    assert 4 * len(words) <= LABEL_LOOKUP - SOUND_LOOKUP, "too many extra boards for the sound group lookup"
    return words


def section_code(final=True):
    """The used part of section 18: path string, the old sound stub, one alias stub per register pair."""
    code = bytearray(PATH.ljust(SOUND_STUB - PATH_ADDR, b"\0"))
    code += struct.pack(">6I", *sound_stub()).ljust(STUBS - SOUND_STUB, b"\0")
    for rd, rs in stub_pairs():
        code += struct.pack(">5I", *alias_stub(rd, rs, final))
    assert len(code) <= CODE_SIZE
    return bytes(code)


def add_text_section(dol, section, base, size):
    """Text section `section` at `base` (zero-filled); the arena clamp moves up to its end."""
    end = base + size
    positions = (4 * section, 0x48 + 4 * section, 0x90 + 4 * section)
    current = tuple(struct.unpack_from(">I", dol, p)[0] for p in positions)
    if current[1:] != (base, size):
        if any(current):
            raise RuntimeError(f"DOL section slot {section} is already in use: {[hex(v) for v in current]}")
        while len(dol) % 0x20:
            dol.append(0)
        for position, value in zip(positions, (len(dol), base, size)):
            struct.pack_into(">I", dol, position, value)
        dol.extend(b"\0" * size)
        print(f"Added DOL text slot {section}: {base:#010x}-{end:#010x}")
    at = dol_offset(dol, mg.ARENA_CAVE)
    hi, low = struct.unpack_from(">2I", dol, at)
    if hi >> 16 != 0x3C00 or low >> 16 != 0x6000:
        raise RuntimeError("OSSetArenaLo clamp not found: run apply_mgtable_move_patch.py first")
    if ((hi & 0xFFFF) << 16 | (low & 0xFFFF)) < end:
        struct.pack_into(">2I", dol, at, 0x3C000000 | (end >> 16), 0x60000000 | (end & 0xFFFF))
        print(f"OSSetArenaLo now clamps ArenaLo to >= {end:#010x}")


def add_section(dol):
    if struct.unpack_from(">I", dol, 0x48 + 4 * morpher.SECTION)[0] != morpher.CODE_BASE:
        raise SystemExit("DOL section 17 is missing: run apply_egadd_morpher_patch.py first")
    add_text_section(dol, SECTION, CODE_BASE, CODE_SIZE)


def write_derived(dol, address, size, build, what):
    """Write what `build(boards)` makes for the whole registry into the `size` bytes at `address`, which this step owns.
    It may hold zeros, or what an earlier run made when the registry had fewer boards (a prefix of BOARDS) or the later
    boards had no content of their own yet: adding a board or its content changes these tables, and anything else
    there is not ours."""
    start = dol_offset(dol, address)
    current = bytes(dol[start:start + size])
    prefixes = [extra_boards.BOARDS[:k] for k in range(len(extra_boards.BOARDS) + 1)]
    earlier = {bytes(size)} | {build(extra_boards.without_content(prefix, kept)).ljust(size, b"\0")
                               for prefix in prefixes for kept in range(1, max(len(prefix), 1) + 1)}
    blob = build(extra_boards.BOARDS)
    if len(blob) > size:
        raise RuntimeError(f"{what}: {len(blob)} bytes don't fit the {size} reserved at {address:#010x}")
    if current not in earlier:
        raise RuntimeError(f"{what} at {address:#010x} holds unexpected bytes")
    dol[start:start + size] = blob.ljust(size, b"\0")


def write_in_section(dol, address, words, what):
    """Write `words` at `address` in a zero-filled section; a re-run may find the same words."""
    blob = struct.pack(f">{len(words)}I", *words)
    start = dol_offset(dol, address)
    if bytes(dol[start:start + len(blob)]) not in (bytes(len(blob)), blob):
        raise RuntimeError(f"{what} at {address:#010x} holds unexpected bytes")
    dol[start:start + len(blob)] = blob


def patch_dol():
    dol = bytearray(DOL.read_bytes())
    add_section(dol)

    add_text_section(dol, BOARD_SECTION, BOARD_BASE, BOARD_SIZE)
    write_derived(dol, SOUND_LOOKUP, LABEL_LOOKUP - SOUND_LOOKUP,
                  lambda boards: struct.pack(f">{len(sound_lookup(boards))}I", *sound_lookup(boards)),
                  "Sound group lookup")

    code = section_code()
    start = dol_offset(dol, CODE_BASE)
    if bytes(dol[start:start + len(code)]) not in (b"\0" * len(code), code, section_code(final=False)):
        raise RuntimeError(f"Section {SECTION} at {CODE_BASE:#010x} holds unexpected bytes")
    dol[start:start + len(code)] = code

    for read in (r for r in BOARD_NO_READS if r.file == "main.dol"):
        bl = encode_branch(read.where, stub_address(read.rd, read.rs), link=True)
        patch_word(dol, read.where, clrlwi27(read.rd, read.rs), bl, read.name)
    first_hook = encode_branch(SOUND_SITE, SOUND_STUB, link=True)       # an earlier build's
    current = struct.unpack_from(">I", dol, dol_offset(dol, SOUND_SITE))[0]
    patch_word(dol, SOUND_SITE, first_hook if current == first_hook else SOUND_WORD,
               encode_branch(SOUND_SITE, SOUND_LOOKUP, link=True), "sound group")

    if not capacity.overlay_table_moved(dol):
        raise SystemExit("Run apply_mg_capacity_patch.py first: overlay 0x70 is set in the moved overlay table")
    for board in extra_boards.BOARDS:
        point_overlay(dol, board)
    DOL.write_bytes(dol)
    print(f"main.dol: boards {NEW_BOARD_NO}+ alias board {ALIAS}; overlay {OVERLAY_SLOT:#x} -> {PATH.decode()}")


def path_address(board):
    """Where the board's REL path string lives: board 11's in section 18, the others' in section 21."""
    return PATH_ADDR if board is FIRST_BOARD else BOARD_PATHS + 0x20 * extra_boards.index(board.board_no)


def point_overlay(dol, board):
    """The board's overlay slot in the moved overlay table (an unused stub's path, or an empty row when the board has
    no stub_path) now loads dll/<its REL>."""
    path = f"dll/{board.rel_name}".encode()
    at = path_address(board)
    assert len(path) < 0x20
    if board is not FIRST_BOARD:        # board 11's string is part of section_code()
        write_in_section(dol, at, struct.unpack(">8I", path.ljust(0x20, b"\0")), f"Path of {board.rel_name}")
    entry = dol_offset(dol, OVERLAY_TABLE + 8 * board.overlay)
    pointer = struct.unpack_from(">I", dol, entry)[0]
    if pointer != at:
        if not board.stub_path:
            if bytes(dol[entry:entry + 8]) != bytes(8):
                raise RuntimeError(f"Overlay {board.overlay:#x} is in use")
        elif dol_string(dol, pointer) != board.stub_path:
            raise RuntimeError(f"Overlay {board.overlay:#x} is {dol_string(dol, pointer)!r}, not {board.stub_path!r}")
        struct.pack_into(">I", dol, entry, at)


def patch_word(dol, address, original, patched, name):
    replace_bytes(dol, dol_offset(dol, address), struct.pack(">I", original), struct.pack(">I", patched), name)


def write_clone_rel(board=FIRST_BOARD):
    """files/dll/<board's REL> = Snowflake Lake's REL with the board's number. A board's own REL step replaces it."""
    source = REL_DIR / REL_SOURCE if (REL_DIR / REL_SOURCE).exists() else REL_ORIG / REL_SOURCE
    rel = bytearray(source.read_bytes())
    for block in import_blocks(rel).values():
        if any(section == 1 and cursor == BOARD_NO_SITE for _, section, cursor, *_ in walk_relocs(rel, block)):
            raise RuntimeError(f"{REL_SOURCE} has a relocation at .text {BOARD_NO_SITE:#x}")
    check_words(rel, BOARD_NO_SITE, f"{0x38600000 | ALIAS:08X}")
    struct.pack_into(">I", rel, text_base(rel) + BOARD_NO_SITE, 0x38600000 | board.board_no)
    REL_DIR.mkdir(parents=True, exist_ok=True)
    (REL_DIR / board.rel_name).write_bytes(rel)
    print(f"{board.rel_name}: {source.name} with li r3,{board.board_no}")


def hook_rel(name, source):
    rel = bytearray(source.read_bytes())
    sites = []
    for read in (r for r in BOARD_NO_READS if r.file == name):
        check_words(rel, read.where, f"{clrlwi27(read.rd, read.rs):08X}", "48000001")
        sites.append((read.where, stub_address(read.rd, read.rs)))
    added = add_calls(rel, sites)
    REL_DIR.mkdir(parents=True, exist_ok=True)
    (REL_DIR / name).write_bytes(rel)
    print(f"{name}: {len(sites)} board-number reads hooked ({added} new) from {source}")


def main():
    patch_dol()
    for board in extra_boards.BOARDS:
        write_clone_rel(board)
    hook_rel("mdpartydll.rel", MDPARTY_BUILT if MDPARTY_BUILT.exists() else REL_ORIG / "mdpartydll.rel")
    hook_rel("mdpresultdll.rel", MDPRESULT_BUILT if MDPRESULT_BUILT.exists() else REL_ORIG / "mdpresultdll.rel")


if __name__ == "__main__":
    main()
