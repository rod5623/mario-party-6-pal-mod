"""Board 13 (Koopa's Tycoon Town) gets its own archives (data/w09.bin, w09p.bin), message bank and C board REL.

From phase 3 of plans/koopas-tycoon-town on. Two archives
only about 2.2 MB of it was free in play (Dolphin, 2026-11-29): all of MP8's files together are about 3.1 MB.
  * w09.bin (BOARD_FILES, koopa.h FILE_*): what is read while the board is being set up.
  * w09p.bin (PLAY_FILES, koopa.h PLAY_*): what is read during play, so at most PLAY_LIMIT bytes.
tests/test_koopa.py checks both lists against koopa.h. A name in koopa.h is the first file of its group.

"w05" files are MP8's (data/w05.bin), "w04" files vanilla MP6 Snowflake Lake's (the shopkeeper), "spaces" is MP8's
table converted (tools/koopa/spaces.py) and "scroll" the view-board area (tools/mpds/scroll.py over the space
positions and the secret hotels). "bet_*" are Pinball's amount box (tools/mpds/bet_art.py) and "face_*" the owner
signs' faces from MP6's board.bin (tools/koopa/owner_signs.py), which also blanks the hotels' placeholder sign textures; "face_sprite_*" and "panel*" are the coin
panel's sprites (tools/koopa/panel_art.py). MP8's models go through tools.lib.hsf_textures (16-bit and palette textures to CMPR; the hotels did not
fit in the model heap as they were), the map also through tools.lib.hsf_trim (far-off pieces dropped) and the map,
hotels and crane (it stands all game; its shape is kept whole, the user's choice) have their large textures halved (the user's choices) and their repeated texture coordinates and colours
stored once (hsf_trim.merge, which draws the same), its sprites and motions are copied. Every file is stored zlib-compressed.
The REL also gets the drives' waypoints from MP8's w05dll (tools/koopa/routes.py, build/GP6P01/koopa/koopa_routes.h).
MP8's sprites 82-101 (Darts, which no code loads yet) are left out for room: Darts will need them back.
Left out of MP8's archive: its bellboy (36-46, tools/koopa/bellboy_card.py draws a flat one), its shop (1, MP6's shops are used), a light (10), Koopa Kid (56-57, unused in MP8), the
space table (63, converted instead) and the view-board meshes (102-103). Files 77-78, in a format MP6 can't read
(ANIM), are carried only to keep the sprite numbers in one run.

Messages: MP8 bank 24, converted (tools/koopa/text.py), becomes bank BANK in every messdata*.bin.

Data dirs: the first two free rows of the moved data dir table after the ports' and board 12's, so after
pinball_archive (303 and 304 with the full batches); the numbers are written to build/GP6P01/koopa/board_slots.h for
the REL. Both path strings are in DOL section 21, in board 13's 0x20 bytes (extra_boards.data_path_address): the
second at +0x10.

Board REL: src/REL/w09Dll/ replaces the Snowflake Lake copy clone_board writes as files/dll/w09dll.rel.

Reads the user's MP8 extract (tools.lib.paths.MP8_ORIG). Needs build/GP6P01/main.elf and the Close Call toolchain.
Outputs: main.dol, files/data/w09.bin and w09p.bin (new files: deploy them with the DOL, which panics at start-up
without them; only build_iso keeps new files), files/mess/messdata*.bin, files/dll/w09dll.rel. Run after
koopa_board, pinball_archive and pinball_friend (bank 0x4C comes before bank 0x4D). Idempotent.
Status: confirmed in Dolphin 2026-11-29 (the two archives, seven hotels, junctions, shops, orb spaces, and the board
REL's phase 4 skeleton with the wider view-board area). Phase 5 (investing, owners, levels, owner signs, the amount
box, the CPU, the opening's explanation) is not yet tested in game. With MP8's textures as they were, the 4th hotel ran
out of model memory.
The DK and Bowser cab scenes ran in Dolphin 2026-11-30 (Bowser's animations confirmed fine; the latest
placement and camera changes not yet reported).
The Bandit, the crane's scene, the taxi ride and a Lucky ride work in Dolphin (user, 2026-11-30).
The secret streets' coins work, and stay taken after a minigame and a mid-game load; turns have been taken from a
Lucky drop point (spaces 117 and 118), view board from there not checked. The space table changed with them, so a
mid-game save from before must not be loaded.
"""
import struct

from tools.koopa import bellboy_card, owner_signs, panel_art, routes, spaces, text
from tools.lib import extra_boards, hsf_textures, hsf_trim, messages, mp8, mpdata
from tools.lib.dol import dol_offset
from tools.lib.minigames import DATA_DIR_TABLE, table_moved
from tools.lib.paths import (
    BUILD, DATA_ORIG, DATA_OUT, DOL, MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR, REL_DIR, ROOT,
)
from tools.mpds import bet_art, scroll
from tools.pagoda import build_pagoda_rel
from tools.pagoda import spaces as space_table
from tools.patches import apply_clone_board_patch as clone
from tools.patches.apply_pinball_archive_patch import FIRST_FREE_DIR, add_dir

BOARD = extra_boards.KOOPAS_TYCOON_TOWN
ARCHIVE, PLAY_ARCHIVE = "w09.bin", "w09p.bin"
PATH_SIZE = 0x10                    # two path strings share board 13's 0x20 bytes
PATH_ADDRESS = extra_boards.data_path_address(BOARD.board_no)
PLAY_PATH_ADDRESS = PATH_ADDRESS + PATH_SIZE
PLAY_LIMIT = 1600 * 1024            # of the about 2.2 MB the DVD heap had free in play
BANK = 0x4D                         # after pinball_friend's 0x4C; koopa.h MES()
MAP_FILE, HOTEL_FILES = 0, range(2, 8)      # MP8's numbers
CRANE_FILE = 9
# the Bandit's motions: idle, run, the "ta-da" gesture, run with the bag, and the two peeks round a corner (one a
# side). Told apart by drawing their joints; 29 (a walk) is unused
BANDIT_MOTIONS = (28, 30, 31, 32, 33, 34)
# the taxi driver's idle; none of the eight (48-55) sits, and the car hides the legs
DRIVER_MODEL, DRIVER_MOTION = 47, 48
# Model memory (the board crashed out of it in play): the map's pieces wholly outside these x and z bounds are left
# out, and the large textures of the map and hotels are halved. The spaces span x -3800..3800, z -3300..3100.
MAP_KEEP = (-7500, 7500, -6000, 5000)
# MP6's DK: donkey.bin's third model (303 KB, the smaller of the two full ones; 0 and 1 are 666 KB) and his idle,
# jump, landing and cheer (donkeymot 0, 3, 4 and 6, the player motion order: 104, 11, 12 and 139 frames). Bowser:
# capsulechar1.bin 0 and his idle, talk, laugh and jump (1, 3, 13, 5), told apart by drawing each motion's joints:
# 2 and 6 are walks and 4 a bow, so frame counts matched to MP7's mean nothing here.
DK_MODEL, DK_MOTIONS = 3, (0, 3, 4, 6)
BOWSER_MODEL, BOWSER_MOTIONS = 0, (1, 3, 13, 5)
MP6_MODELS = {("donkey", DK_MODEL), ("capsulechar1", BOWSER_MODEL)}
WORK = BUILD / "koopa"
SLOTS_HEADER = WORK / "board_slots.h"
ROUTES_HEADER = WORK / "koopa_routes.h"
COINS_HEADER = WORK / "koopa_coin_spaces.h"


def mp8_files(first, last=None):
    return tuple(("w05", n) for n in range(first, (first if last is None else last) + 1))


# (koopa.h define, its files in order): "spaces", "scroll" or (archive, file number)
BOARD_FILES = (
    ("FILE_SPACES", ("spaces",)),
    ("FILE_ROUTE", mp8_files(64)),             # MP8's second space table: the two secret streets
    ("FILE_MAP", mp8_files(0)),
    ("FILE_SHOP", (("w04", 5),)),
    ("FILE_SHOP_STAND", (("w04", 6),)),
    ("FILE_SHOP_SMOKE", (("w04", 8),)),
    ("FILE_SCROLL", ("scroll",)),
    ("FILE_CRANE", mp8_files(9)),
    ("FILE_TRAFFIC", mp8_files(11, 17)),       # cars, buses, trucks, tail light
    ("FILE_MARKERS", mp8_files(21)),
    ("FILE_CAMERA", mp8_files(22)),
    ("FILE_BGNOKO", mp8_files(23)),
    ("FILE_SCENERY", mp8_files(24, 26)),
    ("FILE_PASSENGER", mp8_files(60, 62)),     # model, 2 motions
    ("FILE_SPRITES", mp8_files(65, 81)),       # MP8 sprite n is FILE_SPRITES + n - 65
)
PLAY_FILES = (
    ("PLAY_HOTELS", mp8_files(2, 7)),          # 1, 2, 3 Stars, then the same for team games
    ("PLAY_FOUNTAIN", mp8_files(20)),
    ("PLAY_DK_CAB", mp8_files(18)),
    ("PLAY_BOWSER_CAB", mp8_files(19)),
    # MP6's own DK and Bowser for the cab scenes (dkbowser.c), so neither of their big archives is opened in play
    ("PLAY_DK", (("donkey", DK_MODEL),)),
    ("PLAY_DK_MOT", tuple(("donkeymot", n) for n in DK_MOTIONS)),
    ("PLAY_BOWSER", (("capsulechar1", BOWSER_MODEL),)),
    ("PLAY_BOWSER_MOT", tuple(("capsulechar1", n) for n in BOWSER_MOTIONS)),
    ("PLAY_BET_PANEL", ("bet_panel",)),
    ("PLAY_BET_DIGIT", tuple(f"bet_digit_{n}" for n in range(10))),
    ("PLAY_FACES", tuple(f"face_{n}" for n in range(owner_signs.CHARACTERS))),
    ("PLAY_FACE_SPRITES", tuple(f"face_sprite_{n}" for n in range(owner_signs.CHARACTERS))),
    ("PLAY_PANEL", ("panel",)),
    ("PLAY_PANEL_TEAMS", ("panel_teams",)),
    ("PLAY_PANEL_DIGITS", ("panel_digits",)),
    ("PLAY_PANEL_OWNER", ("panel_owner",)),
    ("PLAY_BELLBOY", ("bellboy_card",)),       # a flat card in place of MP8's bellboy (36-46)
    # the Bandit, loaded only for his event (bandit.c)
    ("PLAY_BANDIT", mp8_files(27)),
    ("PLAY_BANDIT_MOT", tuple(("w05", n) for n in BANDIT_MOTIONS)),
    ("PLAY_BANDIT_BAG", mp8_files(35)),
    # the taxi and its driver, loaded only for a ride (taxi.c)
    ("PLAY_TAXI", mp8_files(8)),
    ("PLAY_DRIVER", mp8_files(47)),
    ("PLAY_DRIVER_MOT", mp8_files(DRIVER_MOTION)),
)


def indices(files):
    """{define: index of its group's first file}."""
    out, position = {}, 0
    for define, sources in files:
        out[define] = position
        position += len(sources)
    return out


class Sources:
    """The contents of the files the lists name."""

    def __init__(self):
        records = spaces.mp8_spaces()
        self.built = {"spaces": space_table.build(records), "scroll": scroll.scroll_mesh(spaces.view_positions(records),
                                                                              cell=spaces.VIEW_CELL)}
        self.built["bet_panel"] = bet_art.panel()
        self.built.update({f"bet_digit_{n}": bet_art.digit(n) for n in range(10)})
        self.built.update({f"face_{n}": face for n, face in enumerate(owner_signs.faces())})
        self.built["bellboy_card"] = bellboy_card.card()
        face_sprites = owner_signs.face_sprites()
        self.built.update({f"face_sprite_{n}": sprite for n, sprite in enumerate(face_sprites)})
        self.built.update(panel_art.sprites(face_sprites[0]))
        self.archives = {"w04": mpdata.read_archive(DATA_ORIG / "w04.bin"),
                         "w05": mpdata.read_archive(mp8.path(spaces.ARCHIVE))}
        for name in ("donkey", "donkeymot", "capsulechar1"):
            self.archives[name] = mpdata.read_archive(DATA_ORIG / f"{name}.bin")

    def __call__(self, source):
        if source in self.built:
            return self.built[source]
        name, number = source
        data = bytes(mpdata.read_file(*self.archives[name], number))
        if name == "w05" and data[:4] == b"HSFV":
            if number == MAP_FILE:
                data = hsf_trim.trim(data, MAP_KEEP)
            data = hsf_textures.compress(owner_signs.blank_signs(data))
            if number in (MAP_FILE, CRANE_FILE, DRIVER_MODEL) or number in HOTEL_FILES:
                data = hsf_trim.merge(hsf_textures.halve(data))
        elif source in MP6_MODELS:
            data = hsf_textures.compress(data)
        return data


def write_archives():
    read = Sources()
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    for name, files in ((ARCHIVE, BOARD_FILES), (PLAY_ARCHIVE, PLAY_FILES)):
        payloads = [read(source) for _, sources in files for source in sources]
        data, _ = mpdata.append_files(struct.pack(">I", 0), [], payloads)
        if name == PLAY_ARCHIVE and len(data) > PLAY_LIMIT:
            raise RuntimeError(f"{name} is {len(data)} bytes, over the {PLAY_LIMIT} the DVD heap has room for in play")
        (DATA_OUT / name).write_bytes(data)
        print(f"data/{name}: {len(payloads)} files, {len(data)} bytes")


def write_messages():
    for name in MESS_NAMES:
        out = MESS_OUTPUT_DIR / name
        source = out if out.exists() else MESS_SOURCE_DIR / name
        data = messages.set_bank(source.read_bytes(), BANK, text.board_records(name), f"koopa_archive {name}",
                                 known=[text.converted_records(name),
                                        text.board_records(name, text.PHASE5_PORTRAIT, bandit=False),
                                        text.board_records(name, text.DK_PORTRAIT, bandit=False)])
        MESS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"mess/messdata*.bin: MP8 bank {text.BANK} ({text.RECORDS} records and the 4 added) as bank {BANK:#x}")


def path_words(archive):
    return struct.unpack(">4I", f"data/{archive}".encode().ljust(PATH_SIZE, b"\0"))


def patch_dol():
    """Returns the board's two dir numbers."""
    dol = bytearray(DOL.read_bytes())
    if not table_moved(dol):
        raise SystemExit("Run apply_mgtable_move_patch.py and apply_pagoda_board_patch.py first")
    if struct.unpack_from(">I", dol, dol_offset(dol, DATA_DIR_TABLE + 8 * (FIRST_FREE_DIR - 1)))[0] == 0:
        raise SystemExit("Run apply_pagoda_board_patch.py first: data dir 261 (w07.bin) comes before w09.bin")
    pinball = extra_boards.data_path_address(extra_boards.BOWSERS_PINBALL.board_no)
    if pinball not in {struct.unpack_from(">I", dol, dol_offset(dol, DATA_DIR_TABLE + 8 * n))[0]
                       for n in range(FIRST_FREE_DIR, FIRST_FREE_DIR + 100)}:
        raise SystemExit("Run apply_pinball_archive_patch.py first: board 12's data dir comes before board 13's")
    numbers = []
    for address, archive in ((PATH_ADDRESS, ARCHIVE), (PLAY_PATH_ADDRESS, PLAY_ARCHIVE)):
        clone.write_in_section(dol, address, path_words(archive), f"Path of {archive}")
        numbers.append(add_dir(dol, address))
        print(f"main.dol: data dir {numbers[-1]} = data/{archive}")
    DOL.write_bytes(dol)
    return numbers


def slots_header(number, play_number):
    return (f"/* Generated by apply_koopa_archive_patch.py: do not edit */\n"
            f"#define DIR_BOARD 0x{number << 16:08X} /* data dir {number}, {ARCHIVE} */\n"
            f"#define DIR_PLAY 0x{play_number << 16:08X} /* data dir {play_number}, {PLAY_ARCHIVE} */\n")


def install_rel(numbers):
    WORK.mkdir(parents=True, exist_ok=True)
    SLOTS_HEADER.write_text(slots_header(*numbers), encoding="ascii")
    ROUTES_HEADER.write_text(routes.header(*routes.drives()), encoding="ascii")
    coin_ids = spaces.coin_spaces(spaces.mp8_spaces())
    COINS_HEADER.write_text(spaces.coin_header(coin_ids), encoding="ascii")
    built = build_pagoda_rel.build(src_dir=ROOT / "src" / "REL" / BOARD.src_folder, module_name=BOARD.module,
                                   out_dir=WORK, includes=(WORK,))
    out = REL_DIR / BOARD.rel_name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(built.read_bytes())
    print(f"Board {BOARD.board_no}: {BOARD.name} REL installed as {out} ({out.stat().st_size} bytes)")


def main():
    if not DOL.exists():
        raise SystemExit(f"{DOL} is missing: build the DOL first")
    write_archives()
    write_messages()
    install_rel(patch_dol())


if __name__ == "__main__":
    main()
