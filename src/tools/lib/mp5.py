"""Read files from the user's Mario Party 5 PAL disc (GP5P01), for content ported into MP6.

read("files/dll/m505Dll.rel") or read("sys/main.dol") returns the file's bytes. The Dolphin extract in
src/orig/GP5P01/ (sys/, files/) is used when the file is there; otherwise the file is read out of the MP5 ISO in
src/orig/ with gclib (requirements.txt). Nothing is written. See tools.lib.disc.

MP5's file names mix cases (m505Dll.rel, m502dll.rel): pass the name as the disc spells it.
"""
from tools.lib.disc import Disc
from tools.lib.paths import MP5_ISO, MP5_ORIG

GAME_ID = b"GP5P01"
DISC = Disc(GAME_ID, "Mario Party 5 PAL", MP5_ISO, MP5_ORIG)


def read(path, extract=MP5_ORIG, iso=MP5_ISO):
    """Bytes of `path` ("files/..." or "sys/...") from the MP5 extract, else the MP5 ISO."""
    return DISC.read(path, extract, iso)
