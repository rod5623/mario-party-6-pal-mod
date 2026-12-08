"""Board 13 (Koopa's Tycoon Town) gets its own pause logo, welcome line, results label, orb list and music.

Only the content: the table rows that point at it are written by pagoda_peak (music, pause logo, name card,
welcome line) and pagoda_board (orb list, results label lookup) from the board's numbers in
tools/lib/extra_boards.py.

  * Pause logo / name card: the user's MP8 board card (src/orig/koopa/card.png, tools/koopa/identity_art.py), a
    256x240 C8 sprite as file 193 of each board*.bin. MP6 shows the one sprite in both places.
  * Welcome line: "Welcome to Koopa's Tycoon Town!" as bank 0x2C record 21, in every language file (English).
  * Results label: bank 8 of mdpresult.bin's label sprites (files 89-93), the lettering of MP8's logo
    (src/orig/koopa/logo.png) on two lines.
  * Orb list: capsule.bin entry 91, Snowflake Lake's without the Snack orb (as Pagoda Peak). Star Trap is not
    appended on this board (apply_star_trap_orb_patch.STAR_TRAP_EXCLUDED_BOARDS).
  * Music: MP8's own theme of the board, MP8_MU107.brstm in the user's MP8 extract (matched against the user's
    recording of it), as MP6_Str.pdt track 145. VGAudioCli takes its ADPCM channels and loop points as they are.

Needs VGAudioCli.exe in tools/bin/ (as closecall).

Outputs: build/GP6P01/files/data/board*.bin, mdpresult.bin, capsule.bin, files/mess/messdata*.bin,
files/sound/MP6_Str.pdt; work files in build/GP6P01/koopa/. Run after pagoda_peak, pagoda_board, mp7_minigames
and pinball_identity (whose numbers come just before these). Idempotent.
Status: the user confirmed it in Dolphin (2026-11-30): pause card, opening, orb list, results label and music.
"""
import subprocess

from PIL import Image

from tools.audio import pdt
from tools.koopa import identity_art
from tools.lib import board_identity, extra_boards, mpdata
from tools.lib.paths import (BUILD, DATA_ORIG, DATA_OUT, KOOPA_CARD, KOOPA_LOGO, KOOPA_MUSIC, MESS_NAMES,
                             MESS_OUTPUT_DIR, MESS_SOURCE_DIR)
from tools.pagoda import label, select_art
from tools.patches import apply_closecall_patch as closecall
from tools.patches import apply_pagoda_board_patch as pagoda_board
from tools.patches import apply_pagoda_peak_patch as pagoda_peak
from tools.patches import apply_star_trap_orb_patch as trap

BOARD = extra_boards.KOOPAS_TYCOON_TOWN
WELCOME_LINES = ("Welcome to", "Koopa's Tycoon Town")
PDT_OUT = BUILD / "files" / "sound" / "MP6_Str.pdt"
WORK = BUILD / "koopa"
MUSIC_VOLUME = 114          # board 12's: the two sources are equally loud (mean -14.5 and -14.6 dB)


def picture(path):
    if not path.exists():
        raise SystemExit(f"{path} is missing: see apply_koopa_identity_patch.py")
    return Image.open(path)


def patch_logos():
    number = BOARD.logo_file
    card = identity_art.logo(picture(KOOPA_CARD))
    for name in pagoda_peak.BOARD_ARCHIVES:
        out = DATA_OUT / f"{name}.bin"
        data, offsets = mpdata.read_archive(out if out.exists() else DATA_ORIG / f"{name}.bin")
        template = mpdata.read_file(data, offsets, extra_boards.PAGODA_PEAK.logo_file)
        sprite = select_art.c8_sprite(template, card, [(0, 0, *card.size)])
        data = board_identity.with_logo(data, offsets, number, sprite, str(out))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"data/board*.bin: {BOARD.name}'s logo as file {number}")


def patch_welcome():
    bank, index = pagoda_peak.BANK, BOARD.welcome_record
    for name in MESS_NAMES:
        out = MESS_OUTPUT_DIR / name
        source = MESS_SOURCE_DIR / name
        data = (out if out.exists() else source).read_bytes()
        header = pagoda_peak.bank_record(source.read_bytes(), bank, pagoda_peak.HEADER_FROM)[:4]
        record = board_identity.welcome_record(header, WELCOME_LINES)
        data = board_identity.with_welcome(data, bank, index, record, f"koopa_identity {name}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"mess/messdata*.bin: {BOARD.name}'s welcome line as message {(bank << 16) | index:#x}")


def write_labels():
    out = DATA_OUT / pagoda_board.MDPRESULT
    if not out.exists():
        raise SystemExit(f"{out} is missing: run apply_pagoda_board_patch.py first")
    logo = picture(KOOPA_LOGO)

    def make(labels):
        return identity_art.results_label(label.blank_pill(labels[label.PILL_BANK]), logo)

    data, offsets = mpdata.read_archive(out)
    for number in label.LABEL_FILES:
        sprite = label.with_bank(mpdata.read_file(data, offsets, number), BOARD.label_bank, make)
        data, offsets = mpdata.replace_file(data, offsets, number, sprite)
    out.write_bytes(data)
    print(f"data/{out.name}: {BOARD.name}'s results label as bank {BOARD.label_bank}")


def write_orb_list():
    out = DATA_OUT / pagoda_board.CAPSULE
    if not out.exists():
        raise SystemExit(f"{out} is missing: run apply_pagoda_board_patch.py first")
    number = BOARD.orb_file
    vanilla, offsets = mpdata.read_archive(DATA_ORIG / pagoda_board.CAPSULE)
    source = mpdata.read_file(vanilla, offsets, pagoda_board.ORB_SOURCE)
    ours = trap.compress_entry(pagoda_board.without_removed_orbs(source))
    entries = board_identity.set_entry(trap.capsule_entries(out.read_bytes()), number, ours,
                                       pagoda_board.is_orb_list_entry, str(out))
    out.write_bytes(trap.pack_capsule(entries))
    print(f"data/{out.name}: {BOARD.name}'s orb list as entry {number} ({BOARD.orb_list:#x})")


def encode_music():
    if not KOOPA_MUSIC.exists():
        raise SystemExit(f"{KOOPA_MUSIC} is missing: it comes from the Mario Party 8 extract")
    WORK.mkdir(parents=True, exist_ok=True)
    blobs = []
    for channel in (0, 1):
        dsp = WORK / f"music_{channel}.dsp"
        subprocess.run([str(closecall.vgaudio()), "-c", f"-i:{channel}", str(KOOPA_MUSIC), "-o", str(dsp)],
                       check=True, stdout=subprocess.DEVNULL)
        blobs.append(dsp.read_bytes())
    return pdt.track_from_dsp(*blobs, volume=MUSIC_VOLUME)


def patch_music():
    number = BOARD.music_track
    if board_identity.add_track(PDT_OUT, number, encode_music(), "Tycoon Town's theme"):
        print(f"sound/MP6_Str.pdt: track {number} = {BOARD.name}'s music")
    else:
        print(f"sound/MP6_Str.pdt: track {number} already holds {BOARD.name}'s music")


def main():
    patch_logos()
    patch_welcome()
    write_labels()
    write_orb_list()
    patch_music()


if __name__ == "__main__":
    main()
