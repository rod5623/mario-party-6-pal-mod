"""Read files from the user's Mario Party 7 PAL disc (GP7P01), for content ported into MP6.

read("files/sound/MP7_Str.pdt") or read("sys/main.dol") returns the file's bytes. The Dolphin extract
in src/orig/GP7P01/ (sys/, files/) is used when the file is there; otherwise the file is read out of
src/orig/GP7P01.iso with gclib (requirements.txt). Nothing is written. See tools.lib.disc.
"""
from tools.lib.disc import Disc
from tools.lib.paths import MP7_ISO, MP7_ORIG

GAME_ID = b"GP7P01"
DISC = Disc(GAME_ID, "Mario Party 7 PAL", MP7_ISO, MP7_ORIG)


def read(path, extract=MP7_ORIG, iso=MP7_ISO):
    """Bytes of `path` ("files/..." or "sys/...") from the MP7 extract, else the MP7 ISO."""
    return DISC.read(path, extract, iso)
