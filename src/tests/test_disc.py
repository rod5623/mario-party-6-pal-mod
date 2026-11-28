"""tools.lib.disc and tools.lib.port_sources (no game files)."""
import pytest

from tools.lib import port_sources
from tools.lib.disc import Disc


def test_reads_the_extract_first(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "a.bin").write_bytes(b"abc")
    disc = Disc(b"GXXP01", "Test", tmp_path / "missing.iso", tmp_path)
    assert disc.read("files/a.bin") == b"abc"


def test_missing_disc_names_both_places(tmp_path):
    disc = Disc(b"GXXP01", "Test", tmp_path / "missing.iso", tmp_path)
    with pytest.raises(SystemExit, match="GXXP01"):
        disc.read("files/none.bin")


def test_sources():
    assert port_sources.source("mp5").sda == 0x802AEF20
    assert port_sources.source("mp7").sda2 == 0x8031EB80
    with pytest.raises(SystemExit):
        port_sources.source("mp4")
