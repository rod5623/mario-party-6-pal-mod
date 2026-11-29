"""Look inside the Mario Party DS ROM (tools.lib.paths.MPDS_ROM). Read-only except `extract`.

  python -m tools.scripts.mpds_dump files [prefix]               list NitroFS files with sizes
  python -m tools.scripts.mpds_dump archive data/bmap_05_LZ.bin  list a table archive's entries
  python -m tools.scripts.mpds_dump spaces [bmap_05_LZ]          a board's space table (default bmap_05_LZ)
  python -m tools.scripts.mpds_dump models [bmap_05_LZ]          each HBDF entry's chunks and texture names
  python -m tools.scripts.mpds_dump text data/UK/mpd_045_bmap_05_LZ.bin   a text bank, one numbered line per string
  python -m tools.scripts.mpds_dump extract data/x.bin DIR       write an LZ file, or an archive's entries, to DIR
"""
import sys
from pathlib import Path

from tools.lib import mpds

BOARD = "bmap_05_LZ"


def archive_path(name):
    return name if "/" in name else f"data/{name}.bin"


def main(argv):
    command = argv[0] if argv else ""
    args = argv[1:]
    if command == "files":
        for name, size in sorted(mpds.open_rom().names().items()):
            if name.startswith(args[0] if args else ""):
                print(f"{size:9d}  {name}")
    elif command == "archive":
        for i, entry in enumerate(mpds.read_archive(args[0])):
            print(f"{i:3d}  {len(entry):7d}  {entry[:4]!r}")
    elif command == "spaces":
        entries = mpds.read_archive(archive_path(args[0] if args else BOARD))
        for space in mpds.parse_spaces(entries[3]):
            print(f"{space.index:3d}  {mpds.KINDS.get(space.type, hex(space.type)):18s} flags={space.flags:#06x} "
                  f"pos=({space.x:5d},{space.y:4d},{space.z:5d})  links={space.links}")
    elif command == "models":
        for i, entry in enumerate(mpds.read_archive(archive_path(args[0] if args else BOARD))):
            if entry[:4] != b"HBDF":
                continue
            chunks = mpds.hbdf_chunks(entry)
            print(f"entry {i}: " + ", ".join(f"{tag} {len(body)}" for tag, body in chunks))
            for tag, body in chunks:
                if tag == "MDLF":
                    print("    " + " ".join(dict.fromkeys(mpds.ascii_names(body))))
    elif command == "text":
        for i, line in enumerate(mpds.parse_text(mpds.maybe_lz(mpds.read(args[0])))):
            print(f"{i:3d}  {line!r}")
    elif command == "extract" and len(args) == 2:
        out = Path(args[1])
        out.mkdir(parents=True, exist_ok=True)
        stem = Path(args[0]).stem
        raw = mpds.read(args[0])
        entries = mpds.read_archive(args[0]) if len(raw) > 8 and raw[:1] not in (b"\x10", b"\x11") else None
        if entries is None:
            (out / stem).write_bytes(mpds.maybe_lz(raw))
        else:
            for i, entry in enumerate(entries):
                (out / f"{stem}_{i:02d}.bin").write_bytes(entry)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
