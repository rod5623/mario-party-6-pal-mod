"""The extra party boards (board numbers 11 and up) and every number a board owns across the patch scripts.

MP6 has boards 0-10. Each extra board runs from its own REL in an overlay slot, but its board number is
aliased to Snowflake Lake's (board 3) wherever the game indexes a fixed-size table (apply_clone_board_patch.py).
One row here says which REL, which overlay and which entry in each per-board table a board uses, so adding a
board is a new row plus its content, not a new copy of each script. docs/adding-a-board.md has the procedure.

The data dirs of boards 12 and 13 are allocated by their archive steps after the minigame ports', so they stay None here.
Their music tracks and logo files also follow the ports' (tracks 112-143, their Battle thumbnails in board*.bin files
190-191), so the *_identity patches need the full port batches; if a batch grows, these numbers move with it.

A number of None means "none of its own yet": the board borrows its alias board's entry (Snowflake Lake's music,
logo, welcome line, orb list and results label) until its content step gives it one. data_dir None means the
dir number isn't fixed (a copy of the alias board's REL uses that board's archives until a step installs its own).

Overlay numbers are fixed here, not allocated after the minigame ports: the board select's DLL table is built
into mdpartydll by party_pages, which runs before the ports exist. The two stub slots are 0x70 (Pagoda Peak) and
0x79 (Bowser's Pinball Machine). Later boards take empty slots (stub_path "") high in the 256-slot table: Koopa's
Tycoon Town has 0xF0. The minigame ports grow upward from 131 (tests/test_extra_boards.py checks they stay below).
Pagoda Peak's numbers never change.

apply_party_pages_patch.EXTRA_BOARDS is the board select's own table (art files per board) and must name the
same boards in the same order (tests/test_extra_boards.py).
"""
from dataclasses import dataclass, replace

FIRST_BOARD_NO = 11
MAX_BOARD_NO = 31               # GwSystem+8 holds the board number in 5 bits


@dataclass(frozen=True)
class Board:
    board_no: int
    name: str
    rel_name: str               # files/dll/<rel_name>, the board REL
    src_folder: str             # src/REL/<src_folder>: the C sources of the REL
    module: str                 # linker module name of the REL
    overlay: int | None         # slot in the overlay table (dll path); None until allocated
    data_dir: int | None        # data dir number of its archive
    music_track: int | None     # MP6_Str.pdt track of its board music
    logo_file: int | None       # board*.bin file: pause logo and opening name card
    welcome_record: int | None  # bank 0x2C record: the opening welcome line
    orb_file: int | None        # capsule.bin entry of its orb list
    label_bank: int | None      # bank of mdpresult.bin's label sprite with its name
    stub_path: str = ""         # the dll path of the unused stub overlay its slot starts as; "": an empty slot
    alias: int = 3              # board whose table entries it borrows (Snowflake Lake)
    donor_overlay: int = 0x7E   # overlay whose sound group it plays (w04dll)

    @property
    def orb_list(self):
        return None if self.orb_file is None else 0x140000 | self.orb_file


# The later boards' own archive path strings (DOL section 21, after the REL path strings): 0x20 bytes per registry
# index. Board 11's is in section 19 (pagoda_board).
DATA_PATHS = 0x80303920
DATA_PATHS_END = 0x803039A0

BOARDS = (
    Board(11, "Pagoda Peak", "w07dll.rel", "w07Dll", "w07dll", overlay=0x70, data_dir=261, music_track=111,
          logo_file=189, welcome_record=19, orb_file=87, label_bank=6, stub_path="dll/partyresultdll.rel"),
    Board(12, "Bowser's Pinball Machine", "w08dll.rel", "w08Dll", "w08dll", overlay=0x79, data_dir=None,
          music_track=144, logo_file=192, welcome_record=20, orb_file=89, label_bank=7,
          stub_path="dll/storyresultdll.rel"),
    Board(13, "Koopa's Tycoon Town", "w09dll.rel", "w09Dll", "w09dll", overlay=0xF0, data_dir=None, music_track=145,
          logo_file=193, welcome_record=21, orb_file=91, label_bank=8),
)

# The first free number of each per-board series after the rows above (grep before using; tests/test_extra_boards.py
# checks the series stay in step with BOARDS).
NEXT_LOGO_FILE = 194            # board*.bin
NEXT_WELCOME_RECORD = 22        # bank 0x2C
NEXT_LABEL_BANK = 9             # mdpresult.bin label sprites
NEXT_ORB_FILE = 92              # capsule.bin (Pagoda uses 87 and 88, Pinball 89 and 90, Tycoon Town 91)
NEXT_MOTION_FILE = 130          # <char>mot.bin (Pagoda uses 126-129)
NEXT_MESSAGE_BANK = 0x4E        # messdata*.bin (Pagoda 0x4B, Bowser's Pinball Machine 0x4C, Tycoon Town 0x4D)


def without_content(boards, kept=1):
    """`boards` as they were before the boards after the first `kept` had content of their own: what an earlier build
    wrote into the tables made from the registry (apply_clone_board_patch.write_derived)."""
    return boards[:kept] + tuple(replace(b, music_track=None, logo_file=None, welcome_record=None, orb_file=None,
                                         label_bank=None) for b in boards[kept:])


def board(board_no):
    return next(b for b in BOARDS if b.board_no == board_no)


def index(board_no):
    return [b.board_no for b in BOARDS].index(board_no)


def data_path_address(board_no):
    address = DATA_PATHS + 0x20 * index(board_no)
    assert address + 0x20 <= DATA_PATHS_END
    return address


def is_data_path(pointer):
    """Whether a data dir table row's path is a later board's (apply_pinball_archive_patch.py appends one after the
    minigame ports' rows, so a re-run of the ports must accept it as the table's end)."""
    return pointer in {data_path_address(b.board_no) for b in BOARDS[1:]}


PAGODA_PEAK = BOARDS[0]
BOWSERS_PINBALL = BOARDS[1]
KOOPAS_TYCOON_TOWN = BOARDS[2]
