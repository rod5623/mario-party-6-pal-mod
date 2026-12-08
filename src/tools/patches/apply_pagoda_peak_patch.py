"""Board 11 (the clone board) gets Pagoda Peak's presentation from Mario Party 7: music, logo, welcome text.

The board itself is still the Snowflake Lake copy from apply_clone_board_patch.py. Content comes
from the user's MP7 PAL disc (tools.lib.mp7: src/orig/GP7P01/ if extracted, else GP7P01.iso):
  * Music: MP7_Str.pdt track 12 (MP7's board music table at 0x80294CC0 maps board 1, Pagoda Peak, to
    12; the PDT format is the same). Appended to MP6_Str.pdt as track 111, after Close Call's 110.
  * Logo: file 0x4E of each MP7 board*.bin (its pause logo table, entries 12-22 of 0x80249B88), C8
    256x240. Appended as file 189 of the matching MP6 board*.bin, after the Castaway wheel icons.
    MP6 shows the same sprite as the pause logo and as the opening name card.
  * Welcome text: MP7 bank 0x11 record 1 ("Welcome to Pagoda Peak! ..."), each language from the
    matching MP7 file, behind that MP6 file's own welcome record header. Appended to bank 0x2C as
    record 19 (message 0x2C0013).

So board 11 has its own entries where these live, instead of aliasing board 3:
  * The clone board's alias hooks on music play/fade, pause logo, name card and welcome text
    (OWN_READS) go back to the original clrlwi. The other reads keep aliasing 11 to 3.
  * Four tables move into DOL section 21 (clone_board adds it; clone.BOARD_TABLES) with one entry per row of
    tools.lib.extra_boards.BOARDS, sized for every board number up to 31, and every lis/addi pair that
    addresses them is re-pointed (REFERENCES). Rows of board numbers with no board repeat Snowflake Lake's:
      board music  0x802651F8 -> 11 rows + {11, 111, 111, 1} + terminator   (14 references)
      pause logos  0x8021A828 -> 32 entries, [11] = 0x50000 | 189           (2)
      name cards   0x8021AAF0 -> 48 entries (boardNo + 16), [27] = 0x50000 | 189   (3)
      welcome text 0x80265D20 -> 32 entries, [11] = 0x2C0013                (1)
    The first version of this step wrote the tables to section 18 at 0x802F9EC0 (11 and 12 entries); a build
    that has those is re-pointed, and its copies are left unused.

Outputs: build/GP6P01/main.dol, files/sound/MP6_Str.pdt, files/data/board*.bin, files/mess/messdata*.bin
(each read from the current output, else the original). Run after clone_board (which adds section 21), closecall
and castaway_wheel. Idempotent.
Status: confirmed in Dolphin (2026-11-24) with clone_board_menu: the opening name card, welcome text
(MP7's 0x85 ends it with a full stop in MP6's font), board music and pause logo are Pagoda Peak's. The
256x240 logo shows fine. A full game to results with this step on is not yet checked.
"""
import struct

from tools.audio import pdt
from tools.lib import extra_boards, messages, mp7, mpdata
from tools.lib.board_tables import BOARD_NO_READS, clrlwi27
from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.paths import BUILD, DATA_ORIG, DATA_OUT, DOL, MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR
from tools.lib.ppc import ha, lo
from tools.patches import apply_clone_board_patch as clone

PAGODA = extra_boards.PAGODA_PEAK
NEW_BOARD_NO = PAGODA.board_no
MP7_TRACK = 12
TRACK = PAGODA.music_track      # 111: after the 110 retail tracks and Close Call's 110
PDT_OUT = BUILD / "files" / "sound" / "MP6_Str.pdt"

MP7_LOGO = 0x4E
LOGO_FILE = PAGODA.logo_file    # 189: after the Castaway wheel icons (185-188)
DIR_BOARD = 0x50000             # data numbers in board*.bin (dir 5)
LOGO = DIR_BOARD | LOGO_FILE
BOARD_ARCHIVES = ("board", "board_fr", "board_ge", "board_it", "board_sp", "board_us")

MP7_BANK, MP7_RECORD = 0x11, 1
BANK = 0x2C                     # MP6 BOARD_OPENING: records 0-5 are the boards' welcome lines
BANK_RECORDS = PAGODA.welcome_record
WELCOME = (BANK << 16) | BANK_RECORDS
HEADER_FROM = 3                 # copy the record header of MP6's Snowflake Lake welcome line

OWN_READS = ("music_play", "music_fade", "pause_logo", "opening_telop", "opening_welcome")

MUSIC_TABLE, MUSIC_ROWS = 0x802651F8, 11
PAUSE_TABLE, PAUSE_COUNT = 0x8021A828, 11
TELOP_TABLE, TELOP_COUNT = 0x8021AAF0, 27
WELCOME_TABLE, WELCOME_COUNT = 0x80265D20, 6

# Section 21, sized for every board number (the game keeps it in 5 bits); the telop table is indexed boardNo + 16.
EXTRA_SLOTS = extra_boards.MAX_BOARD_NO + 1 - extra_boards.FIRST_BOARD_NO    # 21 board numbers from 11 up
TABLES_BASE = clone.BOARD_TABLES
NEW_MUSIC = TABLES_BASE                                       # vanilla rows + one per board + terminator
NEW_PAUSE = NEW_MUSIC + 16 * (MUSIC_ROWS + EXTRA_SLOTS + 1)
NEW_TELOP = NEW_PAUSE + 4 * (PAUSE_COUNT + EXTRA_SLOTS)
NEW_WELCOME = NEW_TELOP + 4 * (TELOP_COUNT + EXTRA_SLOTS)
TABLES_END = NEW_WELCOME + 4 * (WELCOME_COUNT + 5 + EXTRA_SLOTS)    # entries 6-10 are filled too
# The first version's copies in section 18, ending at 0x802F9EA8 + ...: a re-run re-points from them
FIRST_VERSION = {MUSIC_TABLE: 0x802F9EC0, PAUSE_TABLE: 0x802F9F90, TELOP_TABLE: 0x802F9FC0,
                 WELCOME_TABLE: 0x802FA030}

# (lis address, addi address): every reference to the four tables (all adjacent lis/addi pairs)
REFERENCES = {
    MUSIC_TABLE: (NEW_MUSIC, [0x8016DC54, 0x8016DC7C, 0x8016DC98, 0x8016DCD0, 0x8016DCE8, 0x8016DD00, 0x8016DD1C,
                              0x8016F028, 0x8016F050, 0x8016F06C, 0x8016F0A4, 0x8016F0BC, 0x8016F0D4, 0x8016F0F0]),
    PAUSE_TABLE: (NEW_PAUSE, [0x80191958]),
    TELOP_TABLE: (NEW_TELOP, [0x8020326C, 0x802033E0, 0x802034F4]),
    WELCOME_TABLE: (NEW_WELCOME, [0x8018EE9C]),
}
# PauseMain's draw function (fn_80191F58) uses the vanilla table only as a base for the data after the logos (digit
# positions +0x2C, language offsets +0x4C, day/night sprites +0x64), never for a logo. An earlier version moved it
# too, which put the wrong numbers and sprites on the pause screen: it stays (or goes back) at the vanilla table.
PAUSE_DATA_BASE = 0x80191F70
assert TABLES_END <= clone.BOARD_END


def words(dol, address, count, fmt=">I"):
    start = dol_offset(dol, address)
    return list(struct.unpack_from(f">{count}{fmt[1:]}", dol, start))


def new_tables(dol, registry=None):
    """The four moved tables, built from the vanilla ones in `dol`, as one blob at TABLES_BASE."""
    music = [words(dol, MUSIC_TABLE + 16 * i, 4, ">i") for i in range(MUSIC_ROWS + 1)]
    if [row[0] for row in music] != list(range(MUSIC_ROWS)) + [-1]:
        raise RuntimeError(f"Unexpected board music table: {music}")
    boards = {b.board_no: b for b in (extra_boards.BOARDS if registry is None else registry)}
    alias_row = music[clone.ALIAS]
    music = (music[:-1] + [[b.board_no, b.music_track, b.music_track, 1] if b.music_track is not None
                           else [b.board_no, *alias_row[1:]] for b in boards.values()] + [music[-1]])
    blob = b"".join(struct.pack(">4i", *row) for row in music)
    blob += bytes(NEW_PAUSE - NEW_MUSIC - len(blob))

    first, alias = extra_boards.FIRST_BOARD_NO, clone.ALIAS
    pause = words(dol, PAUSE_TABLE, PAUSE_COUNT)
    telop = words(dol, TELOP_TABLE, TELOP_COUNT)
    welcome = words(dol, WELCOME_TABLE, WELCOME_COUNT)
    welcome += [welcome[0]] * (first - WELCOME_COUNT)
    for number in range(first, extra_boards.MAX_BOARD_NO + 1):
        board = boards.get(number)
        logo = board is not None and board.logo_file is not None     # a board with no logo yet borrows the alias's
        pause.append(DIR_BOARD | board.logo_file if logo else pause[alias])
        telop.append(DIR_BOARD | board.logo_file if logo else telop[16 + alias])
        own = board is not None and board.welcome_record is not None
        welcome.append((BANK << 16) | board.welcome_record if own else welcome[alias])
    for table in (pause, telop, welcome):
        blob += struct.pack(f">{len(table)}I", *table)
    assert len(blob) == TABLES_END - TABLES_BASE
    return blob


def repoint(dol, lis_address, old, new):
    """Point the lis/addi pair at lis_address at table `new`, from the vanilla table `old` or the first version's
    copy of it."""
    olds = (old, FIRST_VERSION[old])
    for address, part in ((lis_address, ha), (lis_address + 4, lo)):
        at = dol_offset(dol, address)
        word = struct.unpack_from(">I", dol, at)[0]
        if (word & 0xFFFF) == part(new):
            continue
        if (word & 0xFFFF) not in {part(o) for o in olds}:
            raise RuntimeError(f"reference at {address:#010x}: {word:#010x} is none of the expected tables")
        struct.pack_into(">I", dol, at, (word & 0xFFFF0000) | part(new))


def restore_pause_data_base(dol):
    """Point the lis/addi pair at PAUSE_DATA_BASE at the vanilla pause table, whichever copy it was moved to."""
    for address, part in ((PAUSE_DATA_BASE, ha), (PAUSE_DATA_BASE + 4, lo)):
        at = dol_offset(dol, address)
        word = struct.unpack_from(">I", dol, at)[0]
        known = {part(t) for t in (PAUSE_TABLE, NEW_PAUSE, FIRST_VERSION[PAUSE_TABLE])}
        if (word & 0xFFFF) not in known:
            raise RuntimeError(f"reference at {address:#010x}: {word:#010x} is none of the expected tables")
        struct.pack_into(">I", dol, at, (word & 0xFFFF0000) | part(PAUSE_TABLE))


def patch_dol():
    dol = bytearray(DOL.read_bytes())
    if struct.unpack_from(">I", dol, 0x48 + 4 * clone.BOARD_SECTION)[0] != clone.BOARD_BASE:
        raise SystemExit("DOL section 21 is missing: run apply_clone_board_patch.py first")

    # Built from the vanilla tables, which stay where they were (only the references move).
    clone.write_derived(dol, TABLES_BASE, TABLES_END - TABLES_BASE, lambda boards: new_tables(dol, boards),
                        "The moved board tables")

    for old, (new, sites) in REFERENCES.items():
        for site in sites:
            repoint(dol, site, old, new)
    restore_pause_data_base(dol)

    for read in (r for r in BOARD_NO_READS if r.name in OWN_READS):
        bl = encode_branch(read.where, clone.stub_address(read.rd, read.rs), link=True)
        replace_bytes(dol, dol_offset(dol, read.where), struct.pack(">I", bl),
                      struct.pack(">I", clrlwi27(read.rd, read.rs)), f"{read.name} (clone board hook)")
    DOL.write_bytes(dol)
    print(f"main.dol: boards {NEW_BOARD_NO}+ have their own music, logo and welcome entries "
          f"({TABLES_BASE:#010x}-{TABLES_END:#010x})")


def patch_music():
    source = pdt.read_track(mp7.read("files/sound/MP7_Str.pdt"), MP7_TRACK)
    if not PDT_OUT.exists():
        raise SystemExit(f"{PDT_OUT} is missing: run apply_closecall_patch.py first")
    current = PDT_OUT.read_bytes()
    count = struct.unpack_from(">H", current, 2)[0]
    if count >= TRACK + 1:  # later tracks are apply_mp7_minigames_patch.py's
        existing = pdt.read_track(current, TRACK)
        if (existing.left, existing.right, existing.nibbles) != (source.left, source.right, source.nibbles):
            raise RuntimeError(f"{PDT_OUT}: track {TRACK} is not MP7 track {MP7_TRACK}")
        print(f"sound/MP6_Str.pdt: track {TRACK} already holds MP7 track {MP7_TRACK}")
        return
    if count != TRACK:
        raise SystemExit(f"{PDT_OUT}: {count} tracks, expected {TRACK} (run apply_closecall_patch.py first)")
    first = pdt.append_tracks(PDT_OUT, PDT_OUT, [source])
    print(f"sound/MP6_Str.pdt: track {first} = MP7 track {MP7_TRACK} "
          f"({source.nibbles * 7 / 8 / source.rate:.0f} s, loops)")


def patch_logos():
    for name in BOARD_ARCHIVES:
        out = DATA_OUT / f"{name}.bin"
        source = out if out.exists() else DATA_ORIG / f"{name}.bin"
        data, offsets = mpdata.read_archive(source)
        if len(offsets) < LOGO_FILE:
            raise SystemExit(f"{source}: {len(offsets)} files, expected {LOGO_FILE} "
                             "(run apply_castaway_wheel_patch.py first)")
        mp7_data = mp7.read(f"files/data/{name}.bin")
        mp7_archive = (mp7_data, list(struct.unpack_from(f">{struct.unpack_from('>I', mp7_data)[0]}I", mp7_data, 4)))
        logo = mpdata.read_file(*mp7_archive, MP7_LOGO)
        if len(offsets) == LOGO_FILE:
            patched, _ = mpdata.append_files(data, offsets, [logo])
        else:                           # an earlier build: replace its logo, keep the files after it
            patched, _ = mpdata.replace_file(data, offsets, LOGO_FILE, logo)
        DATA_OUT.mkdir(parents=True, exist_ok=True)
        out.write_bytes(patched)
    print(f"data/board*.bin: Pagoda Peak logo (MP7 file {MP7_LOGO:#x}) as file {LOGO_FILE} of {len(BOARD_ARCHIVES)} archives")


def bank_record(data, bank, index):
    _, start, end = messages._bounds(data, bank)
    count = struct.unpack_from(">I", data, start)[0]
    offsets = struct.unpack_from(f">{count}I", data, start + 4)
    stop = start + 4 + offsets[index + 1] if index + 1 < count else end
    return bytes(data[start + 4 + offsets[index]:stop])


def patch_welcome():
    for name in MESS_NAMES:
        out = MESS_OUTPUT_DIR / name
        data = out.read_bytes() if out.exists() else (MESS_SOURCE_DIR / name).read_bytes()
        header = bank_record((MESS_SOURCE_DIR / name).read_bytes(), BANK, HEADER_FROM)[:4]
        body = bank_record(mp7.read(f"files/mess/{name}"), MP7_BANK, MP7_RECORD)[4:]
        record = header + body + b"\0" * (-(len(header) + len(body)) % 4)
        records = messages.bank_records(data, BANK)
        if len(records) > BANK_RECORDS + 1 and records[BANK_RECORDS] == record:
            patched = data              # later boards' lines follow it
        else:
            patched = messages.append_records(data, {BANK: (BANK_RECORDS, [record])}, f"pagoda_peak {name}")
        MESS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out.write_bytes(patched)
    print(f"mess/messdata*.bin: Pagoda Peak welcome text as message {WELCOME:#x}")


def main():
    patch_dol()
    patch_music()
    patch_logos()
    patch_welcome()


if __name__ == "__main__":
    main()
