"""Battle roulette thumbnails for the added Battle games.

The Battle choice screen (fn_801F3C4C) matches each choice's name message
(MgDataTbl entry +8) against a 6-row table at 0x8021AA58 (stride 0xC: name
message, night thumbnail, day thumbnail). That row also supplies the game's
title text. A game with no row reads past the table and crashes
("Invalid read ... PC = 0x80009114" in the data loader).

This copies the table to section 20 (tools.lib.minigames.BATTLE_THUMBS, room for
64 rows), adds rows for the Battle copies of m604, m615, m614 and m603, retargets
the four lis/addi references and the row-count compare (6 -> 10). Thumbnails of
the new games are made from their instruction pictures (battle_thumbnails).
apply_mp7_minigames_patch.py appends rows for the MP7 Battle games after these
and raises the compare again. Earlier versions put the table in section 15's
cave tail (CAVE_BASE + 0x3000, 10 rows); a DOL patched that way is moved too, and
that copy is cleared.
Run after apply_mgtable_move_patch.py.
"""
import struct

from tools.lib.paths import DOL
from tools.lib.dol import dol_offset, replace_bytes
from tools.lib.minigames import BATTLE_THUMBS, CAVE_BASE, table_moved
from tools.lib import battle_thumbnails as bt
from tools.lib import mpdata
from tools.lib.ppc import ha
from tools.lib.paths import DATA_ORIG, DATA_OUT

OLD_TABLE = 0x8021AA58
ROW_SIZE = 0xC
OLD_ROWS = 6
TABLE = BATTLE_THUMBS
EARLIER_TABLE = CAVE_BASE + 0x3000  # where earlier versions of this patch put it
MAX_ROWS = 64
MG_NAME = 0x50000  # message dir 5 (MG_NAME) | index

# (title message index, game) in the order of battle_thumbnails.GAME_ORDER
NEW_ROWS = [
    (3, "m604"),   # What Goes Up
    (14, "m615"),  # Note to Self
    (13, "m614"),  # Cannonball Fun
    (2, "m603"),   # Freeze Frame
]
BOARD_DIR = 5  # data directory number of board.bin
ROWS = OLD_ROWS + len(NEW_ROWS)

# lis/addi pairs that load lbl_8021AA58, and the row-count compare (cmpwi r27, rows)
REFERENCES = [0x801F3CB8, 0x801F3D18, 0x801F3D4C, 0x801F3E58]
COMPARE = 0x801F3CF0
CMPWI_R27 = 0x2C1B0000


def write_archives():
    DATA_OUT.mkdir(parents=True, exist_ok=True)  # bt.build writes its preview image here
    payloads = bt.build(DATA_ORIG, DATA_ORIG / "instpic.bin", DATA_OUT)
    for name in bt.BOARD_FILES:
        data, offsets = mpdata.read_archive(DATA_ORIG / f"{name}.bin")
        if len(offsets) != bt.FIRST_NEW_FILE:
            raise RuntimeError(f"{name}.bin has {len(offsets)} files, expected {bt.FIRST_NEW_FILE}")
        patched, _ = mpdata.append_files(data, offsets, payloads)
        (DATA_OUT / f"{name}.bin").write_bytes(patched)
    print(f"Wrote {len(bt.BOARD_FILES)} board archives with {len(payloads)} new thumbnails to {DATA_OUT}")


def rows_count(dol):
    """The row count the Battle choice screen's compare holds now (6 vanilla, ROWS after this, more after
    apply_mp7_minigames_patch.py)."""
    word = struct.unpack_from(">I", dol, dol_offset(dol, COMPARE))[0]
    if word & 0xFFFF0000 != CMPWI_R27:
        raise RuntimeError(f"Battle thumbnail row compare at {COMPARE:#x} is {word:08x}")
    return word & 0xFFFF


def main():
    dol = bytearray(DOL.read_bytes())
    if not table_moved(dol):
        raise SystemExit("Run apply_mgtable_move_patch.py first: the table goes in section 20")
    old = dol_offset(dol, OLD_TABLE)
    rows = [bytes(dol[old + ROW_SIZE * i:old + ROW_SIZE * (i + 1)]) for i in range(OLD_ROWS)]
    if struct.unpack(">I", rows[0][:4])[0] != 0x5002D:
        raise SystemExit("Unexpected Battle thumbnail table")
    assert [g for _, g in NEW_ROWS] == bt.GAME_ORDER
    for number, (title, _) in enumerate(NEW_ROWS):
        day = (BOARD_DIR << 16) | (bt.FIRST_NEW_FILE + 2 * number)
        night = day + 1
        rows.append(struct.pack(">3I", MG_NAME | title, day, night))
    table = b"".join(rows)

    new = dol_offset(dol, TABLE)
    current = bytes(dol[new:new + len(table)])
    if current not in (bytes(len(table)), table):
        raise RuntimeError(f"{TABLE:#x}: the Battle thumbnail rows hold something else")
    dol[new:new + len(table)] = table
    earlier = dol_offset(dol, EARLIER_TABLE)
    if bytes(dol[earlier:earlier + len(table)]) == table:
        dol[earlier:earlier + len(table)] = bytes(len(table))

    for address in REFERENCES:
        position = dol_offset(dol, address)
        lis_now, addi_now = struct.unpack_from(">HxxH", dol, position + 2)
        if (lis_now, addi_now) == (ha(EARLIER_TABLE), EARLIER_TABLE & 0xFFFF):
            struct.pack_into(">H", dol, position + 2, ha(OLD_TABLE))
            struct.pack_into(">H", dol, position + 6, OLD_TABLE & 0xFFFF)
        replace_bytes(dol, position + 2, struct.pack(">H", ha(OLD_TABLE)), struct.pack(">H", ha(TABLE)),
                      f"lis at {address:08X}")
        replace_bytes(dol, position + 6, struct.pack(">H", OLD_TABLE & 0xFFFF), struct.pack(">H", TABLE & 0xFFFF),
                      f"addi at {address + 4:08X}")
    if not OLD_ROWS <= rows_count(dol) <= MAX_ROWS:
        raise RuntimeError(f"Battle thumbnail row count is {rows_count(dol)}")
    # mp7_minigames raises it again for its rows (which follow ours and stay in place)
    struct.pack_into(">I", dol, dol_offset(dol, COMPARE), CMPWI_R27 | ROWS)
    DOL.write_bytes(dol)
    write_archives()
    print(f"Battle thumbnail table moved to {TABLE:#010x} with {ROWS} rows")


if __name__ == "__main__":
    main()
