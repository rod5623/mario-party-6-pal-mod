"""tools.lib.mp8 and the mp8_rel_dis helpers (no game files or capstone)."""
import struct

import pytest

from tests.builders import make_rel
from tools.lib import mp8
from tools.scripts.mp8_rel_dis import Rel, bl_target, read_string

STWU = 0x9421FFF0
BLR = 0x4E800020


def make_extract(tmp_path, game_id=b"RM8P01"):
    extract = tmp_path / "DATA"
    (extract / "sys").mkdir(parents=True)
    (extract / "files").mkdir()
    (extract / "sys" / "boot.bin").write_bytes(game_id + bytes(26))
    (extract / "files" / "a.bin").write_bytes(b"hello")
    return extract


def test_reads_the_extract(tmp_path):
    assert mp8.read("files/a.bin", extract=make_extract(tmp_path)) == b"hello"


def test_missing_extract_says_where(tmp_path):
    with pytest.raises(SystemExit, match="RM8P01"):
        mp8.read("files/a.bin", extract=tmp_path / "none")


def test_rejects_another_game(tmp_path):
    with pytest.raises(SystemExit, match="expected"):
        mp8.read("files/a.bin", extract=make_extract(tmp_path, b"GP7P01"))


def test_missing_file(tmp_path):
    with pytest.raises(SystemExit, match="missing"):
        mp8.read("files/b.bin", extract=make_extract(tmp_path))


def test_decode_text():
    record = b"\x00\xff\x00\xff\x1bHi\x82\x10\x1e\x05you\x1e\x08\xc2\n\x1bCan\\t\x10stop\x85\xff\x99\x00\x00"
    assert mp8.decode_text(record) == "Hi, {color 5}you{color 8}!\nCan't stop...{page}{99}"


def test_mask_word_ignores_link_positions():
    assert mp8.mask_word(0x48001235) == mp8.mask_word(0x48000009)     # bl to somewhere else
    assert mp8.mask_word(0x3C600018) == mp8.mask_word(0x3C600001)     # lis r3
    assert mp8.mask_word(0x38630018) != mp8.mask_word(0x38840018)     # another register stays different
    assert mp8.mask_word(0x7C0802A6) == 0x7C0802A6


def test_unique_functions():
    shared = [STWU, 0x48000011, BLR]
    only_here = [STWU, 0x38600001, 0x7C0802A6, BLR]
    other = [STWU, 0x48000021, BLR]                                   # `shared` linked elsewhere
    words = shared + only_here
    assert mp8.functions(words) == [(0, 3), (3, 7)]
    assert mp8.unique_functions(words, [other]) == [(3, 7)]


def test_bl_target():
    assert bl_target(0x48000011, 0x100) == 0x110
    assert bl_target(0x4BFFFFF1, 0x100) == 0xF0
    assert bl_target(0x48000010, 0x100) is None                       # b, not bl
    assert bl_target(BLR, 0x100) is None


def test_read_string():
    blob = b"\0abcd\0\x01\x02\0"
    assert read_string(blob, 1) == "abcd"
    assert read_string(blob, 6) is None
    assert read_string(blob, 4) is None                               # too short


def test_rel_callers_and_dol_refs():
    text = struct.pack(">4I", STWU, 0x4BFFFFFD, BLR, 0x60000000)      # bl back to 0
    rel = Rel(bytes(make_rel(text, relocs=[(0x0C, 10, 0, 0x80001234)])))
    assert rel.callers(0) == [4]
    assert rel.dol[0x0C] == (10, 0x80001234)
