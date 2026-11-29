"""Board 12 (Bowser's Pinball Machine) gets its own archive (data/w08.bin) and C board REL.

Data dir: the first free row of the moved data dir table (section 20, pagoda_board) after the minigame ports' dirs,
so the number depends on how many games they hold (302 with the full batches). Its path string is in DOL section 21
(clone.data_path_address). A re-run finds its row again. mp7_minigames, re-run, accepts the row as the table's end
(extra_boards.is_data_path); a batch that grew would overwrite it, so run this step after it (`--from`). The number
is written to build/GP6P01/pinball/board_slots.h (DIR_BOARD) for the REL.

w08.bin, in FILES order (pinball.h FILE_* must match; tests/test_pinball_archive.py checks):
    0  spaces: MPDS bmap_05 entry 3 (tools/mpds/spaces.py)
    1  map model: MPDS bmap_05 entry 20 (tools/mpds/board_hsf.py), plus the board's light (MAP_LIGHT)
  2-4  Snowflake Lake's shopkeeper, its stand and the smoke on it (vanilla w04.bin 5, 6, 8)
    5  the view-board area (tools/mpds/scroll.py)
  6-7  the Wheel of Wonder's lit wedge and Bowser coin (tools/mpds/parts.py, MPDS entries 18 and 24)
 8-14  the spinner's arch (entry 30) and the reel's six faces (entry 26)
15-25  the wheel's wager box and its digits, drawn by tools/mpds/bet_art.py
26-42  the events' moving pieces (tools/mpds/parts.py PIECES: flippers, plunger, cannon, spring pads, coin box, shell,
       zero, fireball)
43-48  the cannon's target ring and the Star Zone's count box, drawn by tools/mpds/event_art.py
Every file is stored zlib-compressed.

Board REL: src/REL/w08Dll/*.c replaces the Snowflake Lake copy clone_board writes as files/dll/w08dll.rel. It has the
shops, the moving Star, the Friend spaces (with pinball_friend), the pinball parts, the flipper, cannon, plunger, Star
Zone and Zero Flame events animated with them, the Wheel of Wonder and the spinner (their text is pinball_friend's
too). Music, logo, welcome line, orb list and results label are pinball_identity's.

Reads the user's Mario Party DS ROM (src/orig, tools.lib.paths.MPDS_ROM). Needs build/GP6P01/main.elf and the Close
Call toolchain. Outputs: main.dol, files/data/w08.bin (new file: deploy it with the DOL, which panics at start-up
without it; only build_iso keeps new files), files/dll/w08dll.rel. Run after pinball_board and mp7_minigames.
Idempotent.
Status: confirmed by the user in Dolphin: the board, camera views, the Star including the first-Star limit (2026-11-28)
and the event animations (2026-11-29). Not reported: the Friend/Duel night swap, the map's light (dark orbs fix), the
reactions and the spinner's chest lid (docs/bowsers-pinball.md section 3).
"""
import struct

from tools.lib import extra_boards, hsf_write, mpdata, mpds
from tools.lib.dol import dol_offset
from tools.lib.minigames import DATA_DIR_SLOTS, DATA_DIR_TABLE, table_moved
from tools.lib.paths import BUILD, DATA_ORIG, DATA_OUT, DOL, REL_DIR, ROOT
from tools.mpds import bet_art, board_hsf, event_art, mdlf, parts, scroll, spaces
from tools.pagoda import build_pagoda_rel
from tools.patches import apply_clone_board_patch as clone

BOARD = extra_boards.BOWSERS_PINBALL
ARCHIVE = "w08.bin"
DATA_PATH = f"data/{ARCHIVE}".encode()
FIRST_FREE_DIR = 262                    # after pagoda_board's 261
WORK = BUILD / "pinball"
SLOTS_HEADER = WORK / "board_slots.h"
MAP_PASSES = 2                          # Scale2x passes for the board's textures (4x)
# Every MP6 board map carries one directional light for the characters, orbs and other lit models; without it they
# only get ambient light and look dark. The board itself is unlit. White, placed as DK's Jungle Adventure's (w06).
MAP_LIGHT = hsf_write.Light("inf_light1", (-2269.0, 4438.0, 2745.0))

# (pinball.h define, source): an int is that file of vanilla w04.bin
FILES = (
    ("FILE_SPACES", "spaces"),
    ("FILE_MAP", "map"),
    ("FILE_SHOP", 5),
    ("FILE_SHOP_STAND", 6),
    ("FILE_SHOP_SMOKE", 8),
    ("FILE_SCROLL", "scroll"),
    ("FILE_WHEEL_LIGHT", "wheel_light"),
    ("FILE_WHEEL_COIN", "wheel_coin"),
    ("FILE_SLOT", "slot"),
    # the reel's six faces, FILE_DRUM + symbol
    ("FILE_DRUM", "drum_0"), ("FILE_DRUM_1", "drum_1"), ("FILE_DRUM_2", "drum_2"), ("FILE_DRUM_3", "drum_3"),
    ("FILE_DRUM_4", "drum_4"), ("FILE_DRUM_5", "drum_5"),
    # the wheel's wager box and its digits, FILE_BET_DIGIT + digit
    ("FILE_BET_PANEL", "bet_panel"), ("FILE_BET_DIGIT", "bet_digit_0"),
    ("FILE_BET_DIGIT_1", "bet_digit_1"),
    ("FILE_BET_DIGIT_2", "bet_digit_2"),
    ("FILE_BET_DIGIT_3", "bet_digit_3"),
    ("FILE_BET_DIGIT_4", "bet_digit_4"),
    ("FILE_BET_DIGIT_5", "bet_digit_5"),
    ("FILE_BET_DIGIT_6", "bet_digit_6"),
    ("FILE_BET_DIGIT_7", "bet_digit_7"),
    ("FILE_BET_DIGIT_8", "bet_digit_8"),
    ("FILE_BET_DIGIT_9", "bet_digit_9"),
    # the events' moving pieces (tools/mpds/parts.py PIECES)
    ("FILE_FLIPPER_L", "flipper_l"), ("FILE_FLIPPER_R", "flipper_r"), ("FILE_FLIPPER_PIN", "flipper_pin"),
    ("FILE_PLUNGER_HEAD", "plunger_head"), ("FILE_PLUNGER_SPRING", "plunger_spring"),
    ("FILE_CANNON_BARREL", "cannon_barrel"), ("FILE_CANNON_WHEELS", "cannon_wheels"),
    ("FILE_CANNON_ARROWS_OFF", "cannon_arrows_off"), ("FILE_CANNON_ARROWS_ON", "cannon_arrows_on"),
    ("FILE_CANNON_SMOKE", "cannon_smoke"), ("FILE_PAD", "pad"), ("FILE_PAD_SPRING", "pad_spring"),
    ("FILE_COIN_BOX", "coin_box"), ("FILE_COIN_RING", "coin_ring"), ("FILE_SHELL", "shell"),
    ("FILE_ZERO", "zero"), ("FILE_FIREBALL", "fireball"),
    # drawn by tools/mpds/event_art.py
    ("FILE_TARGET", "target"), ("FILE_STAR_PANEL", "star_panel"), ("FILE_STAR_ROW", "star_row_1"),
    ("FILE_STAR_ROW_2", "star_row_2"), ("FILE_STAR_ROW_3", "star_row_3"), ("FILE_STAR_HAND", "star_hand"),
)


def board_files():
    """The decompressed contents of every file of w08.bin, in order."""
    entries = mpds.read_archive("data/bmap_05_LZ.bin")
    table, records = spaces.pinball_spaces()
    model = mdlf.parse(dict(mpds.hbdf_chunks(entries[20]))["MDLF"])
    built = {"spaces": table, "map": board_hsf.convert(model, "pinball", MAP_PASSES, lights=(MAP_LIGHT,))[0],
             "scroll": scroll.scroll_mesh([r["pos"] for r in records]),
             "wheel_light": parts.wheel_light(entries), "wheel_coin": parts.wheel_coin(entries),
             "slot": parts.slot_machine(entries), **{f"drum_{s}": parts.drum(entries, s) for s in range(6)},
             "bet_panel": bet_art.panel(), **{f"bet_digit_{n}": bet_art.digit(n) for n in range(10)},
             **{name: parts.piece(entries, name) for name in parts.PIECES},
             "target": event_art.ring(), "star_panel": event_art.panel(), "star_hand": event_art.hand(),
             **{f"star_row_{n}": event_art.row(n) for n in (1, 2, 3)}}
    shop, offsets = mpdata.read_archive(DATA_ORIG / "w04.bin")
    return [built[source] if source in built else bytes(mpdata.read_file(shop, offsets, source))
            for _, source in FILES]


def write_archive():
    data, _ = mpdata.append_files(struct.pack(">I", 0), [], board_files())
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    (DATA_OUT / ARCHIVE).write_bytes(data)
    print(f"data/{ARCHIVE}: {len(FILES)} files, {len(data)} bytes")


def add_dir(dol, path_address, first=FIRST_FREE_DIR):
    """The dir number of the row {path_address, -1}: the one already there, else a new row where the table ends (the
    terminator moves down one)."""
    for number in range(first, DATA_DIR_SLOTS - 1):
        row = dol_offset(dol, DATA_DIR_TABLE + 8 * number)
        pointer = struct.unpack_from(">I", dol, row)[0]
        if pointer == path_address:
            return number
        if pointer == 0:
            terminator = bytes(dol[row:row + 8])
            if bytes(dol[row + 8:row + 16]) not in (bytes(8), terminator):
                raise RuntimeError(f"data dir table: row {number + 1} is not free")
            dol[row + 8:row + 16] = terminator
            struct.pack_into(">Ii", dol, row, path_address, -1)
            return number
    raise RuntimeError("the data dir table is full")


def patch_dol():
    """Returns the board's dir number."""
    dol = bytearray(DOL.read_bytes())
    if not table_moved(dol):
        raise SystemExit("Run apply_mgtable_move_patch.py and apply_pagoda_board_patch.py first")
    if struct.unpack_from(">I", dol, 0x48 + 4 * clone.BOARD_SECTION)[0] != clone.BOARD_BASE:
        raise SystemExit("DOL section 21 is missing: run apply_clone_board_patch.py first")
    if struct.unpack_from(">I", dol, dol_offset(dol, DATA_DIR_TABLE + 8 * (FIRST_FREE_DIR - 1)))[0] == 0:
        raise SystemExit("Run apply_pagoda_board_patch.py first: data dir 261 (w07.bin) comes before w08.bin")
    address = extra_boards.data_path_address(BOARD.board_no)
    clone.write_in_section(dol, address, struct.unpack(">8I", DATA_PATH.ljust(0x20, b"\0")), f"Path of {ARCHIVE}")
    number = add_dir(dol, address)
    DOL.write_bytes(dol)
    print(f"main.dol: data dir {number} = {DATA_PATH.decode()}")
    return number


def slots_header(number):
    return (f"/* Generated by apply_pinball_archive_patch.py: do not edit */\n"
            f"#define DIR_BOARD 0x{number << 16:08X} /* data dir {number}, {ARCHIVE} */\n")


def install_rel(number):
    WORK.mkdir(parents=True, exist_ok=True)
    SLOTS_HEADER.write_text(slots_header(number), encoding="ascii")
    built = build_pagoda_rel.build(src_dir=ROOT / "src" / "REL" / BOARD.src_folder, module_name=BOARD.module,
                                   out_dir=WORK, includes=(WORK,))
    out = REL_DIR / BOARD.rel_name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(built.read_bytes())
    print(f"Board {BOARD.board_no}: {BOARD.name} REL installed as {out} ({out.stat().st_size} bytes)")


def main():
    if not DOL.exists():
        raise SystemExit(f"{DOL} is missing: build the DOL first")
    write_archive()
    install_rel(patch_dol())


if __name__ == "__main__":
    main()
