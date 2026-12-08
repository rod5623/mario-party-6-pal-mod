"""Keep the CPU's orb-throw path search from running away on boards with short loops.

When a CPU throws an orb onto a space, CapSelectMasuCom (0x801C5BE8) marks the spaces within 5 steps either way,
picks a target among them, and asks CapSelectMasuComListGet (0x801C70FC), then CapSelectMasuComListGetRev
(0x801C7450), for the path from the player to the target. Both are depth-first searches that follow any link to a
marked space and write each step into a 256-entry buffer, with no visited set and no depth limit. MP6's own boards
never mark a whole loop, but when the marked window holds a loop the target isn't on, the search goes round it
forever: it writes past the buffer (HuMem "memory free error" from 0x801C6154 / 0x801C6164, "memory chain broken")
and then overflows the process stack ("stack overlap error"). Bowser's Pinball Machine (board 12) does this from its
spaces 2-11, the short loop left of the start, and a CPU holding a trap orb there crashed the game.

  * Both searches start with `mr r29, r7` (r7 = the path index). That word branches to a cave that returns through
    the function's own epilogue once the index reaches DEPTH_LIMIT, so the search gives up on that branch. Callers
    read only the found flag (lbl_802DE844), never the return value. A path within 5 steps either way is far
    shorter than the limit, so no real path is cut.
  * When neither search finds the target, CapSelectMasuCom still appends the target after the 256 entries
    (0x801C6088, writing past the buffer) unless the found flag is set. Its `bne` at 0x801C6084 becomes `b`, so a
    target not in the path always takes the game's own give-up path (0x801C60B0: the CPU throws nothing).

Every board gets this; on MP6's own boards the limit is never reached and the target is always found.
Caves: DOL section 19 (pagoda_board), after pinball_friend's always-Bowser caves.

Outputs: main.dol. Run after pagoda_board and pinball_friend. Idempotent.
Status: built after the user's crash report (2026-11-29, a CPU using an orb on board 12); not yet tested in
Dolphin.
"""
import struct

from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.paths import DOL
from tools.patches import apply_clone_board_patch as clone
from tools.patches import apply_pagoda_board_patch as pagoda_board
from tools.patches import apply_pinball_friend_patch as friend

DEPTH_LIMIT = 64                    # path entries; each call writes at most 4 more, the buffer holds 256
MR_R29_R7 = 0x7CFD3B78
CMPWI_R7 = 0x2C070000
BGE_8 = 0x40800008

CAVES = friend.BOWSER_CAVE_END      # 0x802FA380
CAVE_SIZE = 0x20
# (search, its `mr r29, r7`, its epilogue)
SEARCHES = (
    ("CapSelectMasuComListGet", 0x801C7120, 0x801C7438),
    ("CapSelectMasuComListGetRev", 0x801C7474, 0x801C7778),
)
CAVES_END = CAVES + CAVE_SIZE * len(SEARCHES)
assert CAVES_END <= pagoda_board.NEW_ORB_TABLE

NOT_FOUND_SITE = 0x801C6084         # CapSelectMasuCom: bne to the give-up path when the target isn't in the path...
NOT_FOUND_BNE = 0x4082002C
NOT_FOUND_B = 0x4800002C            # ... now always


def cave_words(cave, site, epilogue):
    words = [MR_R29_R7, CMPWI_R7 | DEPTH_LIMIT, BGE_8]
    words.append(encode_branch(cave + 4 * len(words), site + 4))
    words.append(encode_branch(cave + 4 * len(words), epilogue))
    assert 4 * len(words) <= CAVE_SIZE
    return words


def patch_dol():
    dol = bytearray(DOL.read_bytes())
    if struct.unpack_from(">I", dol, 0x48 + 4 * pagoda_board.SECTION)[0] != pagoda_board.CODE_BASE:
        raise SystemExit("DOL section 19 is missing: run apply_pagoda_board_patch.py first")
    for index, (name, site, epilogue) in enumerate(SEARCHES):
        cave = CAVES + CAVE_SIZE * index
        clone.write_in_section(dol, cave, cave_words(cave, site, epilogue), f"{name} depth cave")
        replace_bytes(dol, dol_offset(dol, site), struct.pack(">I", MR_R29_R7),
                      struct.pack(">I", encode_branch(site, cave)), f"{name} entry")
    replace_bytes(dol, dol_offset(dol, NOT_FOUND_SITE), struct.pack(">I", NOT_FOUND_BNE),
                  struct.pack(">I", NOT_FOUND_B), "CapSelectMasuCom target-not-found branch")
    DOL.write_bytes(dol)
    print(f"main.dol: orb path searches stop at {DEPTH_LIMIT} steps (caves {CAVES:#010x}-{CAVES_END:#010x})")


def main():
    if not DOL.exists():
        raise SystemExit(f"{DOL} is missing: build the DOL first")
    patch_dol()


if __name__ == "__main__":
    main()
