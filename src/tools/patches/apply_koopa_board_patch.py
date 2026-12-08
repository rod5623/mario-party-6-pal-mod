"""Board 13 (Koopa's Tycoon Town, from Mario Party 8) on the board select, page 2 slot 2.

Its registry row (tools/lib/extra_boards.py: board 13, overlay 0xF0) and the board select's row
(apply_party_pages_patch.EXTRA_BOARDS) make the other scripts do most of the work, as for board 12:
  * party_pages gives page 2 slot 2 to overlay 0xF0;
  * clone_board writes dll/w09dll.rel (a Snowflake Lake clone) into the empty overlay slot 0xF0, adds its sound
    group case and aliases board 13 to board 3;
  * pagoda_peak and pagoda_board give board 13 rows that borrow Snowflake Lake's music, logo, welcome line, orb
    list and results label until board 13 has its own.
This step adds the select description (bank 2 record 17, the last empty vanilla one) and writes mdparty.bin again
with the art of tools/koopa/board_art.py. The description is English in the five PAL language files;
the Japanese file keeps its empty record.

Outputs: files/mess/messdata*.bin (bank 2), files/data/mdparty.bin. Run after pagoda_board and party_pages (which
rebuild mdpartydll with the row; run those after adding a board). The art is the user's (src/orig/koopa/);
without it the board gets the first board's.
Idempotent.
Status: the board select worked in Dolphin 2026-11-29 (user), with placeholder art. The art from the user's
pictures and its wider banner were confirmed in Dolphin (2026-11-30).
"""
from tools.lib import board_select_files, extra_boards, messages
from tools.lib.messages import edit_bank
from tools.lib.paths import MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR
from tools.pagoda import label
from tools.patches import apply_party_pages_patch as pages
from tools.patches.apply_pinball_board_patch import DESC_BANK, DESC_RECORDS, JAPANESE, description_record

BOARD = extra_boards.KOOPAS_TYCOON_TOWN
DESCRIPTION = "Invest in hotels to\nearn their Stars!"


def write_messages():
    record = pages.DESC_FIRST + extra_boards.index(BOARD.board_no)
    desc = description_record(DESCRIPTION)
    for name in MESS_NAMES:
        if name == JAPANESE:
            continue
        out = MESS_OUTPUT_DIR / name
        data = (out if out.exists() else MESS_SOURCE_DIR / name).read_bytes()
        vanilla = messages.bank_records((MESS_SOURCE_DIR / name).read_bytes(), DESC_BANK)[record]
        if messages.bank_records(data, DESC_BANK)[record] not in (vanilla, desc):
            raise RuntimeError(f"koopa_board {name}: bank {DESC_BANK} record {record} is already in use")
        data = edit_bank(data, {record: desc}, f"koopa_board {name}", bank=DESC_BANK, bank_records=DESC_RECORDS)
        MESS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"mess/messdata*.bin: board select description as bank {DESC_BANK} record {record}")


def main():
    write_messages()
    board_select_files.write(pages, board_select_files.providers(), list(label.LABEL_FILES.values()))


if __name__ == "__main__":
    main()
