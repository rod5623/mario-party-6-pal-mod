"""tools.lib.mpds: NitroFS, LZ10/LZ11, table archives, HBDF chunks and the board space table (synthetic data)."""
import struct

import pytest

from tools.lib import mpds


def lz10_literals(data):
    """LZ10 stream made only of literals (flag byte 0 per 8 bytes)."""
    out = bytearray(b"\x10" + len(data).to_bytes(3, "little"))
    for i in range(0, len(data), 8):
        out.append(0)
        out += data[i:i + 8]
    return bytes(out)


def make_nds(files):
    """A minimal NitroFS: root directory with a `data` subdirectory holding `files` (name -> bytes)."""
    names = sorted(files)
    root_entries = bytes([0x80 | 4]) + b"data" + struct.pack("<H", 0xF001) + b"\x00"
    sub_entries = b"".join(bytes([len(n)]) + n.encode() for n in names) + b"\x00"
    fnt_dirs = 16
    fnt = struct.pack("<IHH", fnt_dirs, 0, 2) + struct.pack("<IHH", fnt_dirs + len(root_entries), 0, 0xF000)
    fnt += root_entries + sub_entries
    fat_off = 0x200 + len(fnt)
    body_off = fat_off + 8 * len(names)
    fat, body = b"", b""
    for n in names:
        fat += struct.pack("<II", body_off + len(body), body_off + len(body) + len(files[n]))
        body += files[n]
    rom = bytearray(0x200)
    rom[12:16] = b"A8TP"
    struct.pack_into("<4I", rom, 0x40, 0x200, len(fnt), fat_off, len(fat))
    return bytes(rom) + fnt + fat + body


def test_reads_files_from_nitrofs():
    rom = mpds.Nitrofs(make_nds({"a.bin": b"one", "b.bin": b"three"}))
    assert rom.names() == {"data/a.bin": 3, "data/b.bin": 5}
    assert rom.read("data/b.bin") == b"three"
    with pytest.raises(KeyError):
        rom.read("data/missing.bin")


def test_rejects_another_game():
    with pytest.raises(SystemExit, match="A8TP"):
        mpds.Nitrofs(bytes(0x200))


def test_lz10_literals_and_a_back_reference():
    assert mpds.lz_decode(lz10_literals(b"hello world")) == b"hello world"
    # "ab" as literals, then a back-reference of length 4 at distance 2 -> "ababab"
    stream = b"\x10\x06\x00\x00" + bytes([0b00100000]) + b"ab" + bytes([(4 - 3) << 4, 2 - 1])
    assert mpds.lz_decode(stream) == b"ababab"


def test_lz11_short_back_reference():
    # literals "ab", then LZ11 token: length 4 (top nibble 3), distance 2 -> "ababab"
    stream = b"\x11\x06\x00\x00" + bytes([0b00100000]) + b"ab" + bytes([0x30, 0x01])
    assert mpds.lz_decode(stream) == b"ababab"


def test_lz_rejects_a_bad_reference_and_other_types():
    with pytest.raises(ValueError):
        mpds.lz_decode(b"\x10\x04\x00\x00" + bytes([0b10000000]) + bytes([0x00, 0x05]))
    with pytest.raises(ValueError):
        mpds.lz_decode(b"\x30\x00\x00\x00")


def test_maybe_lz_leaves_plain_data():
    assert mpds.maybe_lz(b"HBDF....") == b"HBDF...."
    assert mpds.maybe_lz(lz10_literals(b"xyz")) == b"xyz"


def make_archive(entries):
    table = struct.pack("<I", len(entries))
    body, offset = b"", 8 * len(entries)
    for e in entries:
        table += struct.pack("<II", offset + len(body), len(e))
        body += e
    return table + body


def test_archive_entries_and_reading_through_the_rom(tmp_path):
    inner = [lz10_literals(b"first"), b"plain"]
    rom_path = tmp_path / "mpds.nds"
    rom_path.write_bytes(make_nds({"bmap_09_LZ.bin": make_archive(inner)}))
    assert mpds.archive_entries(make_archive(inner)) == inner
    assert mpds.read_archive("data/bmap_09_LZ.bin", rom=rom_path) == [b"first", b"plain"]


def test_hbdf_chunks():
    chunks = [("MDLF", b"\x01\x02\x03\x04"), ("ANMF", b"\x05\x06")]
    body = b"".join(t.encode() + struct.pack("<I", len(d)) + d for t, d in chunks)
    blob = b"HBDF" + struct.pack("<I", len(body)) + body
    assert mpds.hbdf_chunks(blob) == chunks
    with pytest.raises(ValueError):
        mpds.hbdf_chunks(b"NOPE" + bytes(8))


def test_ascii_names_finds_identifiers():
    assert mpds.ascii_names(b"\x00\x01Bo_Ground2PLT16\x00ab\x00Bump1\x07") == ["Bo_Ground2PLT16", "Bump1"]


def test_parse_spaces():
    record = struct.pack("<HHBBhhh4B", 0, 0x0200, 3, 0x20, -174, 1, -54, 0x0D, 0x04, 0xFF, 0xFF)
    spaces = mpds.parse_spaces(struct.pack("<I", 1) + record)
    assert len(spaces) == 1
    space = spaces[0]
    assert (space.index, space.type, space.flags) == (3, 0x20, 0x0200)
    assert (space.x, space.y, space.z) == (-174, 1, -54)
    assert space.links == [0x0D, 0x04]
    assert mpds.KINDS[space.type] == "junction"


def test_parse_text():
    strings = ["Tap!", "Bowser [c5]Zone[/c]"]
    blobs = [x.encode("utf-16-le") + b"\x00\x00" for x in strings]
    table = struct.pack("<I", 2) + struct.pack("<2I", 12, 12 + len(blobs[0])) + b"".join(blobs)
    assert mpds.parse_text(table) == strings
