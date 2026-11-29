"""Read files from the user's Mario Party DS ROM (Europe, Rev 1), for board content ported into MP6.

read("data/bmap_05_LZ.bin") returns a file's bytes straight from the NitroFS in the .nds named by
tools.lib.paths.MPDS_ROM. Nothing is written and no external tool is needed. The layers, outermost first:

  NitroFS    header +0x40: FNT offset/size, FAT offset/size (u32 LE). Root directory id 0xF000.
  LZ10       first byte 0x10, u24 LE size, then flag bytes (MSB first): 0 = literal, 1 = u16 BE token with
             len = (hi >> 4) + 3 and distance = ((hi & 0xF) << 8 | lo) + 1. LZ11 (0x11) is also read.
  archive    u32 LE count, then count x (u32 offset, u32 size); offsets are relative to byte 4. Each entry is
             usually LZ10 on its own (data/bmap_NN_LZ.bin: Mario Party DS board NN).
  HBDF       Hudson chunk container: "HBDF", u32 size (bytes after these 8), then chunks of tag, u32 size, data.
             Tags seen in boards: MDLF (model, GX display lists) and ANMF (animation). Not documented anywhere.
  space table  bmap_05 entry 3 (see parse_spaces).
"""
import re
import struct

from tools.lib.paths import MPDS_ROM

GAME_CODE = b"A8TP"
ROOT_DIR = 0xF000


class Nitrofs:
    """The ROM's file system: names() maps "data/bmap_05_LZ.bin" to its size, read() returns the bytes."""

    def __init__(self, rom):
        if bytes(rom[12:16]) != GAME_CODE:
            raise SystemExit(f"not Mario Party DS Europe (game code {GAME_CODE.decode()}): {bytes(rom[12:16])!r}")
        self.rom = rom
        self.fnt, _, self.fat, _ = struct.unpack_from("<4I", rom, 0x40)
        self.extents = {}
        self._walk(ROOT_DIR, "")

    def _walk(self, dir_id, path):
        sub, first = struct.unpack_from("<IH", self.rom, self.fnt + (dir_id & 0xFFF) * 8)
        pos, file_id = self.fnt + sub, first
        while True:
            length = self.rom[pos]
            pos += 1
            if length == 0:
                return
            name = bytes(self.rom[pos:pos + (length & 0x7F)]).decode("latin1")
            pos += length & 0x7F
            if length & 0x80:
                child = struct.unpack_from("<H", self.rom, pos)[0]
                pos += 2
                self._walk(child, f"{path}{name}/")
            else:
                self.extents[path + name] = struct.unpack_from("<II", self.rom, self.fat + file_id * 8)
                file_id += 1

    def names(self):
        return {name: end - start for name, (start, end) in self.extents.items()}

    def read(self, path):
        if path not in self.extents:
            raise KeyError(f"{path} is not in the ROM")
        start, end = self.extents[path]
        return bytes(self.rom[start:end])


_rom_cache = {}


def open_rom(path=MPDS_ROM):
    if path not in _rom_cache:
        if not path.exists():
            raise SystemExit(f"Mario Party DS ROM not found: put it at {path}")
        _rom_cache[path] = Nitrofs(path.read_bytes())
    return _rom_cache[path]


def read(path, rom=MPDS_ROM):
    """Bytes of `path` ("data/...") from the Mario Party DS ROM."""
    return open_rom(rom).read(path)


def lz_decode(data):
    """Decompress an LZ10 or LZ11 blob (the type byte is data[0])."""
    kind = data[0]
    if kind not in (0x10, 0x11):
        raise ValueError(f"not LZ10/LZ11 (first byte {kind:#x})")
    size = int.from_bytes(data[1:4], "little")
    pos, out = 4, bytearray()
    while len(out) < size:
        flags = data[pos]
        pos += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if not flags & (0x80 >> bit):
                out.append(data[pos])
                pos += 1
                continue
            first = data[pos]
            if kind == 0x10:
                length = (first >> 4) + 3
                dist = ((first & 0xF) << 8 | data[pos + 1]) + 1
                pos += 2
            else:
                top = first >> 4
                if top == 0:
                    length = ((first & 0xF) << 4 | data[pos + 1] >> 4) + 0x11
                    dist = ((data[pos + 1] & 0xF) << 8 | data[pos + 2]) + 1
                    pos += 3
                elif top == 1:
                    length = ((first & 0xF) << 12 | data[pos + 1] << 4 | data[pos + 2] >> 4) + 0x111
                    dist = ((data[pos + 2] & 0xF) << 8 | data[pos + 3]) + 1
                    pos += 4
                else:
                    length = top + 1
                    dist = ((first & 0xF) << 8 | data[pos + 1]) + 1
                    pos += 2
            if dist > len(out):
                raise ValueError("LZ back-reference before the start of the data")
            for _ in range(length):
                out.append(out[-dist])
    return bytes(out)


def maybe_lz(data):
    """Decompress `data` if it is valid LZ10/LZ11, else return it unchanged."""
    if data[:1] in (b"\x10", b"\x11") and len(data) >= 4:
        try:
            return lz_decode(data)
        except (ValueError, IndexError):
            pass
    return data


def archive_entries(data):
    """Split a table archive into its raw (still compressed) entries."""
    count = struct.unpack_from("<I", data, 0)[0]
    entries = []
    for i in range(count):
        offset, size = struct.unpack_from("<II", data, 4 + 8 * i)
        entries.append(data[4 + offset:4 + offset + size])
    return entries


def read_archive(path, rom=MPDS_ROM):
    """The decompressed entries of a data/*.bin archive, e.g. read_archive("data/bmap_05_LZ.bin")."""
    return [maybe_lz(entry) for entry in archive_entries(read(path, rom))]


def hbdf_chunks(data):
    """The (tag, bytes) chunks inside an HBDF container (tags are ASCII, e.g. "MDLF", "ANMF")."""
    if data[:4] != b"HBDF":
        raise ValueError("not an HBDF container")
    end = 8 + struct.unpack_from("<I", data, 4)[0]
    pos, chunks = 8, []
    while pos + 8 <= end:
        tag = data[pos:pos + 4].decode("ascii")
        size = struct.unpack_from("<I", data, pos + 4)[0]
        chunks.append((tag, data[pos + 8:pos + 8 + size]))
        pos += 8 + size
    return chunks


def ascii_names(data, minimum=5):
    """Identifier-like strings in a blob (texture and material names), in file order."""
    return [m.group().decode() for m in re.finditer(rb"[A-Za-z_][A-Za-z0-9_.]{%d,}" % (minimum - 1), data)]


# bmap_05 node types, confirmed against the top-screen map (docs/bowsers-pinball.md).
KINDS = {0x10: "path", 0x11: "blue", 0x12: "red", 0x14: "green", 0x15: "hex", 0x16: "friend/duel",
         0x17: "blue (star spot)", 0x18: "start", 0x19: "shop", 0x20: "junction"}


class Space:
    """One space-table record. `type` is the raw MPDS node type (see KINDS)."""

    def __init__(self, index, flags, kind, x, y, z, links):
        self.index, self.flags, self.type = index, flags, kind
        self.x, self.y, self.z, self.links = x, y, z, links

    def __repr__(self):
        return (f"Space({self.index}, type={self.type:#x}, flags={self.flags:#06x}, "
                f"pos=({self.x},{self.y},{self.z}), links={self.links})")


def parse_spaces(table):
    """Decode a board's space table: u32 count, then 16-byte records
    (u16 0, u16 flags, u8 index, u8 type, s16 x, s16 y, s16 z, 4 x u8 links, 0xFF = none)."""
    count = struct.unpack_from("<I", table, 0)[0]
    spaces = []
    for i in range(count):
        base = 4 + 16 * i
        _, flags, index, kind, x, y, z = struct.unpack_from("<HHBBhhh", table, base)
        spaces.append(Space(index, flags, kind, x, y, z, [b for b in table[base + 12:base + 16] if b != 0xFF]))
    return spaces


def parse_text(table):
    """Decode a data/<LANG>/mpd_*.bin text bank: u32 count, count x u32 offsets, then UTF-16LE strings.
    Codes in brackets are inline commands: [c3]..[/c] colour, [w] wait for A, [f] face, [1] a number, [coin]/[star] icons."""
    count = struct.unpack_from("<I", table, 0)[0]
    offsets = [struct.unpack_from("<I", table, 4 + 4 * i)[0] for i in range(count)] + [len(table)]
    return [table[offsets[i]:offsets[i + 1]].decode("utf-16-le", errors="replace").rstrip("\0") for i in range(count)]
