"""Adding an extra board's own content to the shared files, for the *_identity patches: the logo sprite in
board*.bin, the welcome line, an entry of capsule.bin and a music track.

Each function appends at the board's number from tools/lib/extra_boards.py, or accepts what is already there when it
is this board's own, and leaves anything after it (later boards') alone.
"""
import struct

from tools.audio import pdt
from tools.lib import messages, mpdata

LOGO_SIZE = (256, 240)                  # the pause logo / name card sprite


def with_logo(data, offsets, number, sprite, what):
    """The archive with the logo `sprite` as file `number`."""
    if len(offsets) < number:
        raise SystemExit(f"{what}: {len(offsets)} files, expected {number} (run apply_mp7_minigames_patch.py first)")
    if len(offsets) == number:
        data, _ = mpdata.append_files(data, offsets, [sprite])
        return data
    bitmap = mpdata.parse_anm(mpdata.read_file(data, offsets, number))["bmps"][0]
    if (bitmap["w"], bitmap["h"]) != LOGO_SIZE:
        raise RuntimeError(f"{what}: file {number} is not this step's logo")
    data, _ = mpdata.replace_file(data, offsets, number, sprite)
    return data


def welcome_record(header, lines):
    """The welcome line behind a vanilla record's 4-byte header: "Welcome to" and, on its own line in the name's
    colour, the board's name. `lines` is those two."""
    first, name = lines
    body = (messages.INDENT + messages.encode(first + "\n") + messages.INDENT + b"\x1e\x05"
            + messages.encode(name.replace("'", "\\")) + b"\x1e\x08" + messages.encode("!") + b"\xff\0")
    record = header + body
    return record + b"\0" * (-len(record) % 4)


def with_welcome(data, bank, index, record, what):
    """The message file with `record` as record `index` of `bank`."""
    records = messages.bank_records(data, bank)
    if len(records) == index:
        return messages.append_records(data, {bank: (index, [record])}, what)
    if len(records) < index or records[index] != record:
        raise RuntimeError(f"{what}: bank {bank:#x} record {index} is not this step's")
    return data


def set_entry(entries, number, ours, accept, what):
    """`entries` with `ours` as entry `number`. `accept(entry)` says whether one already there is this board's."""
    if len(entries) < number:
        raise SystemExit(f"{what}: {len(entries)} entries, expected {number} (run the earlier steps first)")
    if len(entries) > number and not accept(entries[number]):
        raise RuntimeError(f"{what}: entry {number} is not an orb list")
    return entries[:number] + [ours] + entries[number + 1:]


def add_track(path, number, track, what):
    """Append `track` to the PDT at `path` as track `number`; True if it was added, False if already there."""
    if not path.exists():
        raise SystemExit(f"{path} is missing: run apply_mp7_minigames_patch.py first")
    count = struct.unpack_from(">H", path.read_bytes(), 2)[0]
    if count < number:
        raise SystemExit(f"{path}: {count} tracks, expected {number} (run apply_mp7_minigames_patch.py first)")
    if count == number:
        pdt.append_tracks(path, path, [track])
        return True
    current = pdt.read_track(path.read_bytes(), number)
    if (current.left, current.right, current.volume) != (track.left, track.right, track.volume):
        raise RuntimeError(f"{path}: track {number} is not {what}: run apply_all.py --from closecall")
    return False
