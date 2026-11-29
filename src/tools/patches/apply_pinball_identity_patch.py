"""Board 12 (Bowser's Pinball Machine) gets its own logo, welcome line, results label, orb list and music.

Only the content: the table rows that point at it are written by pagoda_peak (music, pause logo, name card,
welcome line) and pagoda_board (orb list, results label lookup) from the board's numbers in
tools/lib/extra_boards.py.

  * Logo / name card: tools/mpds/identity_art.py from the user's picture of the DS name screen
    (src/orig/pinball/logo.png), a 256x240 C8 sprite shaped like Pagoda Peak's, as file 192 of each board*.bin
    (after the ported Battle games' thumbnails, so mp7_minigames must have run).
  * Welcome line: "Welcome to Bowser's Pinball Machine!" as bank 0x2C record 20, behind Snowflake Lake's record
    header, in every language file (English).
  * Results label: bank 7 of mdpresult.bin's label sprites (files 89-93), after Pagoda Peak's.
  * Orb list: capsule.bin entry 89, Snowflake Lake's (entry 0x4D) without the Snack orb, with the four mushroom
    orbs' weights scaled by MUSHROOM_PERCENT (a little rarer from orb spaces and shops: together from about 48% of
    picks to 42%, with Mushroom now more common than Super). Star Trap is appended at
    run time (star_trap_orb's hook), as on every board.
  * Music: the user's recording (src/orig/pinball/bowsers-pinball-track.m4a) as MP6_Str.pdt track 144, after the
    ported games' 112-143. It plays from the start to LOOP_END, then repeats from LOOP_START: the recording repeats
    every 1311472 samples (41 s), found by autocorrelation, and the two points are where one repeat matches the
    next most closely. The rest of the recording (a second repeat and a fade-out) is cut.

Needs ffmpeg on the PATH (it decodes the .m4a) and VGAudioCli.exe in tools/bin/ (as closecall).

Outputs: build/GP6P01/files/data/board*.bin, mdpresult.bin, capsule.bin, files/mess/messdata*.bin,
files/sound/MP6_Str.pdt; work files in build/GP6P01/pinball/. Run after pagoda_peak, pagoda_board and
mp7_minigames. Idempotent.
Status: tried by the user in Dolphin (2026-11-29): "seems good"; the points were not reported one by one.
"""
import shutil
import struct
import subprocess
import wave

from PIL import Image

from tools.audio import pdt
from tools.lib import extra_boards, messages, mpdata
from tools.lib.paths import (BUILD, DATA_ORIG, DATA_OUT, MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR, PINBALL_LOGO,
                             PINBALL_MUSIC)
from tools.mpds import identity_art
from tools.pagoda import label, select_art
from tools.patches import apply_closecall_patch as closecall
from tools.patches import apply_pagoda_board_patch as pagoda_board
from tools.patches import apply_pagoda_peak_patch as pagoda_peak
from tools.patches import apply_star_trap_orb_patch as trap

BOARD = extra_boards.BOWSERS_PINBALL
WELCOME_LINES = ("Welcome to", "Bowser's Pinball Machine")
ORB_LIST_REMOVED = pagoda_board.REMOVED_ORBS        # Snack, as on Pagoda Peak
# percent of Snowflake Lake's weights, by orb id: Mushroom, Super, Sluggish, Metal
MUSHROOM_PERCENT = {0x00: 90, 0x01: 70, 0x02: 80, 0x03: 65}
WEIGHTS_AT = 4                                      # a row: orb id, 3 prices, 12 weights

PDT_OUT = BUILD / "files" / "sound" / "MP6_Str.pdt"
WORK = BUILD / "pinball"
RATE = 32000
LOOP_START, LOOP_END = 176432, 1487904      # samples: 5.51 s and 46.50 s into the recording
MUSIC_VOLUME = 114                          # as loud as Pagoda Peak's track (volume 107 on a louder recording)


# --- logo -------------------------------------------------------------------------------------------------
def logo_sprite(template):
    """The 256x240 C8 sprite; `template` is a one-picture logo sprite (Pagoda Peak's)."""
    if not PINBALL_LOGO.exists():
        raise SystemExit(f"{PINBALL_LOGO} is missing: a picture of the DS board's name screen")
    picture = identity_art.logo(Image.open(PINBALL_LOGO))
    return select_art.c8_sprite(template, picture, [(0, 0, *picture.size)])


def patch_logos():
    number = BOARD.logo_file
    for name in pagoda_peak.BOARD_ARCHIVES:
        out = DATA_OUT / f"{name}.bin"
        data, offsets = mpdata.read_archive(out if out.exists() else DATA_ORIG / f"{name}.bin")
        if len(offsets) < number:
            raise SystemExit(f"{out}: {len(offsets)} files, expected {number} (run apply_mp7_minigames_patch.py first)")
        sprite = logo_sprite(mpdata.read_file(data, offsets, extra_boards.PAGODA_PEAK.logo_file))
        if len(offsets) == number:
            data, _ = mpdata.append_files(data, offsets, [sprite])
        else:
            bitmap = mpdata.parse_anm(mpdata.read_file(data, offsets, number))["bmps"][0]
            if (bitmap["w"], bitmap["h"]) != identity_art.SIZE:
                raise RuntimeError(f"{out}: file {number} is not this step's logo")
            data, _ = mpdata.replace_file(data, offsets, number, sprite)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"data/board*.bin: {BOARD.name}'s logo as file {number}")


# --- welcome line -----------------------------------------------------------------------------------------
def welcome_record(header):
    """The welcome line behind a vanilla record's 4-byte header: the name on its own line, in the name's colour."""
    first, name = WELCOME_LINES
    body = (messages.INDENT + messages.encode(first + "\n") + messages.INDENT + b"\x1e\x05"
            + messages.encode(name.replace("'", "\\")) + b"\x1e\x08" + messages.encode("!") + b"\xff\0")
    record = header + body
    return record + b"\0" * (-len(record) % 4)


def patch_welcome():
    bank, index = pagoda_peak.BANK, BOARD.welcome_record
    for name in MESS_NAMES:
        out = MESS_OUTPUT_DIR / name
        source = MESS_SOURCE_DIR / name
        data = (out if out.exists() else source).read_bytes()
        record = welcome_record(pagoda_peak.bank_record(source.read_bytes(), bank, pagoda_peak.HEADER_FROM)[:4])
        records = messages.bank_records(data, bank)
        if len(records) == index:
            data = messages.append_records(data, {bank: (index, [record])}, f"pinball_identity {name}")
        elif len(records) < index or records[index] != record:
            raise RuntimeError(f"{name}: bank {bank:#x} record {index} is not this step's "
                               "(run apply_pagoda_peak_patch.py first)")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"mess/messdata*.bin: {BOARD.name}'s welcome line as message {(bank << 16) | index:#x}")


# --- results label ----------------------------------------------------------------------------------------
def label_sprite(current):
    """`current` (vanilla's labels and Pagoda Peak's, perhaps ours already) with the board's label as its bank."""
    sprite = label.read_sprite(current)
    label.check_layout(sprite)
    bank = BOARD.label_bank
    if len(sprite["banks"]) not in (bank, bank + 1):
        raise RuntimeError(f"label sprite has {len(sprite['banks'])} banks, expected {bank} "
                           "(run apply_pagoda_board_patch.py first)")
    labels = label.labels(sprite)[:bank]
    labels.append(identity_art.results_label(label.blank_pill(labels[label.PILL_BANK])))
    return label.build_sprite(sprite, labels)


def write_labels():
    out = DATA_OUT / pagoda_board.MDPRESULT
    if not out.exists():
        raise SystemExit(f"{out} is missing: run apply_pagoda_board_patch.py first")
    data, offsets = mpdata.read_archive(out)
    for number in label.LABEL_FILES:
        data, offsets = mpdata.replace_file(data, offsets, number,
                                            label_sprite(mpdata.read_file(data, offsets, number)))
    out.write_bytes(data)
    print(f"data/{out.name}: {BOARD.name}'s results label as bank {BOARD.label_bank}")


# --- orb list ---------------------------------------------------------------------------------------------
def rarer_mushroom(row):
    """An orb list row, with its 12 weights scaled when it is a mushroom orb's (0 stays 0)."""
    percent = MUSHROOM_PERCENT.get(row[0])
    if percent is None:
        return row
    return row[:WEIGHTS_AT] + bytes((w * percent + 50) // 100 for w in row[WEIGHTS_AT:])


def orb_list(source):
    """`source` (an orb list file) without the rows of ORB_LIST_REMOVED and with rarer mushrooms."""
    size = pagoda_board.ORB_ROW
    rows = [source[i:i + size] for i in range(0, len(source), size)]
    kept = [row for row in rows if row[0] not in ORB_LIST_REMOVED]
    if len(kept) != len(rows) - len(ORB_LIST_REMOVED) or not pagoda_board.is_orb_list(source):
        raise RuntimeError("Snowflake Lake's orb list isn't the one this patch was written against")
    return b"".join(map(rarer_mushroom, kept))


def write_orb_list():
    out = DATA_OUT / pagoda_board.CAPSULE
    if not out.exists():
        raise SystemExit(f"{out} is missing: run apply_pagoda_board_patch.py first")
    entries = trap.capsule_entries(out.read_bytes())
    number = BOARD.orb_file
    if len(entries) < number:
        raise SystemExit(f"{out}: {len(entries)} entries, expected {number} (run apply_pagoda_board_patch.py first)")
    vanilla, offsets = mpdata.read_archive(DATA_ORIG / pagoda_board.CAPSULE)
    ours = trap.compress_entry(orb_list(mpdata.read_file(vanilla, offsets, pagoda_board.ORB_SOURCE)))
    if len(entries) > number:
        current = mpdata.read_file(trap.pack_capsule([entries[number]]), [8], 0)
        if not pagoda_board.is_orb_list(current):
            raise RuntimeError(f"{out}: entry {number} is not an orb list")
    entries[number:number + 1] = [ours]
    out.write_bytes(trap.pack_capsule(entries))
    print(f"data/{out.name}: {BOARD.name}'s orb list as entry {number} ({BOARD.orb_list:#x})")


# --- music ------------------------------------------------------------------------------------------------
def decode_music():
    """The recording up to LOOP_END as a 32 kHz stereo 16-bit WAV."""
    if not PINBALL_MUSIC.exists():
        raise SystemExit(f"{PINBALL_MUSIC} is missing: the recording of the board's music")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg is not on the PATH (it decodes the board's music)")
    WORK.mkdir(parents=True, exist_ok=True)
    decoded = subprocess.run([ffmpeg, "-v", "error", "-i", str(PINBALL_MUSIC), "-vn", "-ac", "2", "-ar", str(RATE),
                              "-f", "s16le", "-"], check=True, capture_output=True).stdout
    if len(decoded) < 4 * LOOP_END:
        raise RuntimeError(f"{PINBALL_MUSIC.name} is shorter than the loop ({len(decoded) // 4} samples)")
    path = WORK / "music.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(decoded[:4 * LOOP_END])
    return path


def encode_music():
    source = decode_music()
    blobs = []
    for channel in (0, 1):
        dsp = WORK / f"music_{channel}.dsp"
        subprocess.run([str(closecall.vgaudio()), "-c", f"-i:{channel}", str(source), "-o", str(dsp),
                        "-l", f"{LOOP_START}-{LOOP_END}"], check=True, stdout=subprocess.DEVNULL)
        blobs.append(dsp.read_bytes())
    return pdt.track_from_dsp(*blobs, volume=MUSIC_VOLUME)


def patch_music():
    number = BOARD.music_track
    if not PDT_OUT.exists():
        raise SystemExit(f"{PDT_OUT} is missing: run apply_mp7_minigames_patch.py first")
    count = struct.unpack_from(">H", PDT_OUT.read_bytes(), 2)[0]
    if count < number:
        raise SystemExit(f"{PDT_OUT}: {count} tracks, expected {number} (run apply_mp7_minigames_patch.py first)")
    track = encode_music()
    if count > number:
        current = pdt.read_track(PDT_OUT.read_bytes(), number)
        if (current.left, current.right, current.volume) != (track.left, track.right, track.volume):
            raise RuntimeError(f"{PDT_OUT}: track {number} is not this recording: run apply_all.py --from closecall")
        print(f"sound/MP6_Str.pdt: track {number} already holds {BOARD.name}'s music")
        return
    pdt.append_tracks(PDT_OUT, PDT_OUT, [track])
    print(f"sound/MP6_Str.pdt: track {number} = {BOARD.name}'s music "
          f"(loops from {LOOP_START / RATE:.2f} s to {LOOP_END / RATE:.2f} s)")


def main():
    patch_logos()
    patch_welcome()
    write_labels()
    write_orb_list()
    patch_music()


if __name__ == "__main__":
    main()
