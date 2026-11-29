"""The Snag Bag orb (orb id 9), from Mario Party DS: steal one of a rival's orbs, at random. Sold on board 12 only.

docs/bowsers-pinball.md section 10. The event itself is in board 12's REL
(src/REL/w08Dll/snagbag.c, built by pinball_archive); its text is bank 0x4C records 29-34 (pinball_friend).

  * Orb data row 9 (0x80266BDC; EMPTY in vanilla) becomes a self orb: model = capsule.bin entry 90, the green self
    frame, name and description, price 5, grade 'C'.
  * Event row 9 (0x80268500) points at two stubs that jump through hook words, as the Cannon's does. With no hook
    the exec stub ends the orb's process.
  * mbCapUse's call of CapUse (0x801BFF84), which asks "use this orb?", goes through a third hook, so the board can
    refuse the Snag Bag when no rival holds an orb: the orb menu comes back and the bag is kept.
  * The CPU's two calls of mbCapComChanceGet (0x801C9D04 in mbCapSelectComGet, 0x801CA068 in
    mbCapSelectDeleteComGet) ask a fourth hook for orb 9, which the CPU orb table has no row for; so that table
    (full after the Cannon's row) doesn't move again. With no hook the CPU never uses it.
  * The four hook words and stubs are in DOL section 19's free area (0x802FA200-0x802FA2C0). The board REL sets the
    words at init and clears them at kill and in _epilog.
  * capsule.bin: entry 89, board 12's orb list (pinball_identity's), gets the Snag Bag's row (5 coins; weight 15 in
    all 12 columns, a little more common than the other orbs); entry 90 is the model (tools/mpds/snagbag_art.py,
    from the user's picture src/orig/pinball/snag-bag-sprite.png).

Outputs: build/GP6P01/main.dol, files/data/capsule.bin. Run after pinball_identity. Idempotent.
Status: the user confirmed it works in Dolphin (2026-11-29, after pagoda_board's first-load orb list fix; tested with
a temporary weight of 127). CPU use is not yet seen.
"""
import struct

from PIL import Image

from tools.lib import extra_boards, mpdata
from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.paths import DATA_ORIG, DATA_OUT, DOL, PINBALL_SNAG_SPRITE
from tools.lib.ppc import ha, lo
from tools.mpds import snagbag_art
from tools.patches import apply_pagoda_board_patch as pagoda_board
from tools.patches import apply_pinball_friend_patch as friend
from tools.patches import apply_pinball_identity_patch as identity
from tools.patches import apply_star_trap_orb_patch as trap

BOARD = extra_boards.BOWSERS_PINBALL
SNAG_ID = 9
PRICE = 5
GRADE = 0x43                        # 'C'
WEIGHTS = (15,) * 12                # 4 ranks x {orb spaces 1st half, 2nd half, shop}
MODEL_ENTRY = 90                    # capsule.bin, after board 12's orb list (89)
MODEL = 0x140000 | MODEL_ENTRY
FRAME = pagoda_board.CANNON_FRAME   # the self orbs' green frame

ORB_DATA_EMPTY = (0, 0, 0, 0x380022, 0xA, 0, 0, 0x5A000001, 0x802DD67D, 0)

# --- DOL ----------------------------------------------------------------------------------------------
HOOKS = pagoda_board.CODE_BASE + 0x60   # 0x802FA200: exec, kill, use, CPU chance (pinball.h)
EXEC_HOOK, KILL_HOOK, USE_HOOK, COM_HOOK = (HOOKS + 4 * i for i in range(4))
EXEC_STUB = HOOKS + 0x10
KILL_STUB = HOOKS + 0x30
USE_STUB = HOOKS + 0x50
COM_STUB = HOOKS + 0x70
STUBS_END = HOOKS + 0xC0
assert pagoda_board.CODE_BASE + 0x20 <= HOOKS and STUBS_END <= pagoda_board.ORB_BOARD_CAVE

CAP_USE = 0x801C0040                # CapUse(player, orb): the confirm window; returns 0 to reopen the menu
CAP_USE_SITE = 0x801BFF84           # mbCapUse: bl CapUse
CAP_COM_CHANCE = 0x801C938C         # mbCapComChanceGet(orb, player, mode)
CAP_COM_SITES = (0x801C9D04, 0x801CA068)
COM_FLAG_SITE = 0x801C93B8          # mbCapComChanceGet's `stw r0, lbl_802DE850` (r13 relative), reused

CMPWI_R12_0, MTCTR_R12, BCTR, BLR = 0x2C0C0000, 0x7D8903A6, 0x4E800420, 0x4E800020


def load_hook(hook):
    """lis r12, hook@ha; lwz r12, hook@l(r12); cmpwi r12, 0."""
    return [0x3D800000 | ha(hook), (32 << 26) | (12 << 21) | (12 << 16) | lo(hook), CMPWI_R12_0]


def jump_or(base, words, hook, fallback):
    """`words` (at `base`), then: jump through `hook`, or branch to `fallback` when it is NULL."""
    words = words + load_hook(hook) + [0x4182000C, MTCTR_R12, BCTR]      # beq +12
    words.append(encode_branch(base + 4 * len(words), fallback))
    return words


def exec_stub():
    return jump_or(EXEC_STUB, [], EXEC_HOOK, pagoda_board.HU_PRC_END)


def kill_stub():
    return load_hook(KILL_HOOK) + [0x4D820020, MTCTR_R12, BCTR]          # beqlr


def use_stub():
    """r3 player, r4 orb are passed through to the hook or to CapUse."""
    return jump_or(USE_STUB, [], USE_HOOK, CAP_USE)


def com_stub(flag_store):
    """r3 orb, r4 player, r5 mode. Any orb but ours goes to mbCapComChanceGet. For ours: clear the flag that
    function clears first, then ask the hook, or answer -1 (never)."""
    head = [0x2C030000 | SNAG_ID,           # cmpwi r3, 9
            0,                              # bne vanilla (filled in below)
            0x38000000,                     # li r0, 0
            flag_store]
    words = head + load_hook(COM_HOOK) + [0x4182000C, MTCTR_R12, BCTR, 0x3860FFFF, BLR]     # li r3, -1
    vanilla = len(words)
    words[1] = 0x40820000 | 4 * (vanilla - 1)
    words.append(encode_branch(COM_STUB + 4 * vanilla, CAP_COM_CHANCE))
    return words


def orb_rows():
    """The orb data and event rows."""
    mes = friend.BANK << 16
    data = (MODEL, FRAME, mes | friend.SNAG_DESC, mes | friend.SNAG_NAME, 0, 0, PRICE, GRADE << 24,
            ORB_DATA_EMPTY[8], 0x01000000)
    event = (EXEC_STUB, KILL_STUB, 0, 2, 0, 0xFFFFFFFF, 0)
    return data, event


def write_words(dol, address, words, what):
    pagoda_board.write_new(dol, address, struct.pack(f">{len(words)}I", *words), what)


def patch_dol():
    dol = bytearray(DOL.read_bytes())
    if struct.unpack_from(">I", dol, 0x48 + 4 * pagoda_board.SECTION)[0] != pagoda_board.CODE_BASE:
        raise SystemExit("DOL section 19 is missing: run apply_pagoda_board_patch.py first")
    if bytes(dol[dol_offset(dol, HOOKS):dol_offset(dol, HOOKS) + 16]) != bytes(16):
        raise RuntimeError(f"Section 19 at {HOOKS:#010x} (Snag Bag hooks) is not zero")
    flag_store = struct.unpack_from(">I", dol, dol_offset(dol, COM_FLAG_SITE))[0]
    if flag_store & 0xFFFF0000 != 0x900D0000:            # stw r0, d(r13)
        raise RuntimeError(f"{COM_FLAG_SITE:#010x}: {flag_store:#010x} is not mbCapComChanceGet's flag store")
    stubs = ((EXEC_STUB, KILL_STUB, exec_stub(), "exec"), (KILL_STUB, USE_STUB, kill_stub(), "kill"),
             (USE_STUB, COM_STUB, use_stub(), "use"), (COM_STUB, STUBS_END, com_stub(flag_store), "CPU"))
    for address, end, words, name in stubs:
        assert address + 4 * len(words) <= end
        write_words(dol, address, words, f"Snag Bag {name} stub")
    for site, target, stub in ((CAP_USE_SITE, CAP_USE, USE_STUB),
                               *((s, CAP_COM_CHANCE, COM_STUB) for s in CAP_COM_SITES)):
        replace_bytes(dol, dol_offset(dol, site), struct.pack(">I", encode_branch(site, target, link=True)),
                      struct.pack(">I", encode_branch(site, stub, link=True)), f"call at {site:#010x}")
    data, event = orb_rows()
    for table, size, empty, row in ((pagoda_board.ORB_DATA, pagoda_board.ORB_DATA_WORDS, ORB_DATA_EMPTY, data),
                                    (pagoda_board.ORB_EVENTS, pagoda_board.ORB_EVENT_WORDS,
                                     pagoda_board.ORB_EVENT_EMPTY, event)):
        replace_bytes(dol, dol_offset(dol, table + 4 * size * SNAG_ID), struct.pack(f">{size}I", *empty),
                      struct.pack(f">{size}I", *row), f"orb {SNAG_ID} row of {table:#010x}")
    DOL.write_bytes(dol)
    print(f"main.dol: orb {SNAG_ID} is the Snag Bag; hooks at {HOOKS:#010x}")


# --- capsule.bin --------------------------------------------------------------------------------------
def snag_row():
    return bytes([SNAG_ID]) + bytes([PRICE] * 3) + bytes(WEIGHTS)


def orb_list(source):
    """Board 12's orb list from Snowflake Lake's `source`: pinball_identity's, with the Snag Bag's row in id
    order."""
    size = pagoda_board.ORB_ROW
    base = identity.orb_list(source)
    rows = [base[i:i + size] for i in range(0, len(base), size)]
    if any(row[0] == SNAG_ID for row in rows):
        raise RuntimeError("Snowflake Lake's orb list already has orb 9")
    return b"".join(sorted(rows[:-1] + [snag_row()], key=lambda row: row[0]) + rows[-1:])


def entry_payload(entry):
    return mpdata.read_file(trap.pack_capsule([entry]), [8], 0)


def write_capsule():
    out = DATA_OUT / pagoda_board.CAPSULE
    if not out.exists():
        raise SystemExit(f"{out} is missing: run apply_pinball_identity_patch.py first")
    if not PINBALL_SNAG_SPRITE.exists():
        raise SystemExit(f"{PINBALL_SNAG_SPRITE} is missing: the Snag Bag's picture")
    entries = trap.capsule_entries(out.read_bytes())
    list_entry = BOARD.orb_file
    if len(entries) <= list_entry:
        raise SystemExit(f"{out}: {len(entries)} entries (run apply_pinball_identity_patch.py first)")
    vanilla, offsets = mpdata.read_archive(DATA_ORIG / pagoda_board.CAPSULE)
    source = mpdata.read_file(vanilla, offsets, pagoda_board.ORB_SOURCE)
    ours = orb_list(source)
    if entry_payload(entries[list_entry]) not in (ours, identity.orb_list(source)):
        raise RuntimeError(f"{out}: entry {list_entry} is not board {BOARD.board_no}'s orb list")
    if len(entries) > MODEL_ENTRY and not entry_payload(entries[MODEL_ENTRY]).startswith(b"HSFV037"):
        raise RuntimeError(f"{out}: entry {MODEL_ENTRY} is not a model")
    model = snagbag_art.model(Image.open(PINBALL_SNAG_SPRITE))
    entries[list_entry] = trap.compress_entry(ours)
    entries[MODEL_ENTRY:MODEL_ENTRY + 1] = [trap.compress_entry(model)]
    out.write_bytes(trap.pack_capsule(entries))
    print(f"data/{out.name}: the Snag Bag in {BOARD.name}'s orb list; its model as entry {MODEL_ENTRY}")


def main():
    if not DOL.exists():
        raise SystemExit(f"{DOL} is missing: build the DOL first")
    patch_dol()
    write_capsule()


if __name__ == "__main__":
    main()
