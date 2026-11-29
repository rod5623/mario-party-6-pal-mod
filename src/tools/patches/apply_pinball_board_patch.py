"""Board 12 (Bowser's Pinball Machine, from Mario Party DS) on the board select.

This makes the board reachable; the later pinball_* steps give it its own content (docs/bowsers-pinball.md).
Its registry row
(tools/lib/extra_boards.py, board 12, overlay 0x79) and the board select's row (apply_party_pages_patch.EXTRA_BOARDS)
make the other scripts do most of the work:
  * party_pages gives page 2 slot 1 to overlay 0x79 (the DLL table entry).
  * clone_board points overlay 0x79 (storyresultdll, an unused 156-byte stub) at dll/w08dll.rel, a copy of Snowflake
    Lake's REL with li r3,12 (board number 12), adds its sound group case (0x79 plays w04's, like board 11) and reads
    board 12 as board 3 everywhere that indexes by board (alias stubs, `bltlr`).
  * pagoda_peak and pagoda_board give board 12 rows in the music, logo, name card, welcome, orb list tables that
    point at the registry's numbers; pinball_identity writes what is there.
  * board_select_files writes its three mdparty.bin files and banner bank from tools/mpds/board_art.py: a crop of the
    converted model's top-down render (python -m tools.scripts.hsf_preview, build/mpds/.../model_preview_90.png) and
    the name in plain lettering. Without that render the placeholder is a copy of Pagoda Peak's pictures.
This step adds the select description, bank 2 record 16 (empty in vanilla), and runs the mdparty.bin writer again so
the file is right even if only this step is re-run. The description is English in the five PAL language files
(German, French, Italian and Spanish too, for now); the Japanese file keeps its empty record.

The archive and REL come from pinball_archive, the Friend spaces from pinball_friend, the music, logo, welcome
line, orb list and results label from pinball_identity.

Outputs: files/mess/messdata*.bin (bank 2), files/data/mdparty.bin. Run after pagoda_board and party_pages (which rebuild
mdpartydll with the row; run `apply_all.py --from party_pages` after adding a board). Idempotent.
Status: the user checked the board select slot in Dolphin and said it looks good (2026-11-28).
"""
import struct

from tools.lib import board_select_files, extra_boards, messages
from tools.lib.messages import edit_bank
from tools.lib.paths import MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR
from tools.pagoda import label
from tools.patches import apply_party_pages_patch as pages

BOARD = extra_boards.BOWSERS_PINBALL
DESC_BANK, DESC_RECORDS = 2, 18             # as pagoda_board: names 0-8, descriptions 9-14, 15-17 empty
DESC_WIDTH = 0x15                           # MP6's description records: 00 15 00 <lines>
DESCRIPTION = "Bounce around a giant\npinball machine!"
JAPANESE = "messdata.bin"                   # keeps the vanilla empty record


def description_record(text=DESCRIPTION):
    body = messages.encode(text) + b"\0"
    lines = text.count("\n") + 1
    record = struct.pack(">HH", DESC_WIDTH, lines) + body
    return record + b"\0" * (-len(record) % 4)


def write_messages():
    record = pages.DESC_FIRST + extra_boards.index(BOARD.board_no)
    desc = description_record()
    for name in MESS_NAMES:
        if name == JAPANESE:
            continue
        out = MESS_OUTPUT_DIR / name
        data = (out if out.exists() else MESS_SOURCE_DIR / name).read_bytes()
        vanilla = messages.bank_records((MESS_SOURCE_DIR / name).read_bytes(), DESC_BANK)[record]
        if messages.bank_records(data, DESC_BANK)[record] not in (vanilla, desc):
            raise RuntimeError(f"pinball_board {name}: bank {DESC_BANK} record {record} is already in use")
        data = edit_bank(data, {record: desc}, f"pinball_board {name}", bank=DESC_BANK, bank_records=DESC_RECORDS)
        MESS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"mess/messdata*.bin: board select description as bank {DESC_BANK} record {record}")


def main():
    write_messages()
    board_select_files.write(pages, board_select_files.providers(), list(label.LABEL_FILES.values()))


if __name__ == "__main__":
    main()
