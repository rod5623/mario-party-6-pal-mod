"""Look inside the Mario Party 8 extract (tools.lib.mp8). Read-only except `extract`.

  python -m tools.scripts.mp8_dump archive [w05]        files of data/<name>.bin: type, size, kind, object names
  python -m tools.scripts.mp8_dump spaces [w05] [file]  a board's space table (default: w05, file 63)
  python -m tools.scripts.mp8_dump text 24 [eng]        one message bank, one numbered record each
  python -m tools.scripts.mp8_dump extract w05 DIR      every decoded file of an archive into DIR
"""
import re
import struct
import sys
from collections import Counter
from pathlib import Path

from tools.lib import mp8, mpdata
from tools.pagoda.mp7_text import bank_records
from tools.pagoda.spaces import parse

BOARD = "w05"
SPACES_FILE = 63
_JUNK_NAMES = re.compile(r"^(cube|obj|grid|cyl|null|sphere|plane|polySurface|pCube|pCyl)\d*$")


def object_names(blob, limit=8):
    """Readable object names found in an HSF file, without the generic Maya ones."""
    names = []
    for match in re.finditer(rb"(?<=\0)[A-Za-z][A-Za-z0-9_\-.]{3,40}(?=\0)", blob):
        name = match.group().decode()
        if name not in names and not _JUNK_NAMES.match(name) and ("_" in name or re.search("[aeiou]", name)):
            names.append(name)
    return names[:limit]


def file_kind(blob):
    """"hsf", "anim" (the unknown ANIM format), "sprite" (ANIMDATA) or "bin"."""
    if blob[:4] == b"HSFV":
        return "hsf"
    if blob[:4] == b"ANIM":
        return "anim"
    if len(blob) >= 20:
        banks, patterns, bitmaps = struct.unpack_from(">hhh", blob, 0)
        pattern_offset, bitmap_offset = struct.unpack_from(">II", blob, 12)
        # ANIMDATA: the pattern table starts right after the 20-byte header
        if min(banks, patterns, bitmaps) > 0 and pattern_offset == 20 and bitmap_offset + 20 * bitmaps <= len(blob):
            return "sprite"
    return "bin"


def load_archive(name):
    return mpdata.read_archive(mp8.path(f"files/data/{name}.bin"))


def show_archive(name):
    data, offsets = load_archive(name)
    print(f"data/{name}.bin: {len(offsets)} files")
    for i in range(len(offsets)):
        start, _ = mpdata.file_bounds(data, offsets, i)
        kind_code = struct.unpack_from(">II", data, start)[1]
        blob = mpdata.read_file(data, offsets, i)
        kind = file_kind(blob)
        detail = " ".join(object_names(blob)) if kind == "hsf" else ""
        print(f"{i:4d}  type {kind_code}  {len(blob):8d}  {kind:7s} {detail}".rstrip())


def show_spaces(name, index):
    data, offsets = load_archive(name)
    spaces = parse(mpdata.read_file(data, offsets, index))
    print(f"data/{name}.bin file {index}: {len(spaces)} nodes, ids are 1-based")
    print("colours", dict(sorted(Counter(s["colour"] for s in spaces).items())))
    for space_id, s in enumerate(spaces, 1):
        x, y, z = struct.unpack_from(">3f", s["head"], 0)
        print(f"{space_id:3d}  colour {s['colour']:2d}  type {s['type']:#06x}  flags {s['flags']:#010x}  "
              f"({x:6.0f},{y:4.0f},{z:6.0f})  -> {s['links']}")


def show_text(bank, language="eng"):
    records = bank_records(mp8.read(f"files/mess/messdata_{language}.bin"), bank)
    for i, record in enumerate(records):
        print(f"{i:4d}  " + mp8.decode_text(record).replace("\n", " / "))


def extract(name, out):
    data, offsets = load_archive(name)
    out.mkdir(parents=True, exist_ok=True)
    for i in range(len(offsets)):
        blob = mpdata.read_file(data, offsets, i)
        suffix = {"hsf": "hsf", "anim": "anim", "sprite": "anm"}.get(file_kind(blob), "bin")
        (out / f"{i:03d}.{suffix}").write_bytes(blob)
    print(f"{len(offsets)} files in {out}")


def main(argv):
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    if command == "archive":
        show_archive(args[0] if args else BOARD)
    elif command == "spaces":
        show_spaces(args[0] if args else BOARD, int(args[1]) if len(args) > 1 else SPACES_FILE)
    elif command == "text" and args:
        show_text(int(args[0], 0), *args[1:2])
    elif command == "extract" and len(args) == 2:
        extract(args[0], Path(args[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
