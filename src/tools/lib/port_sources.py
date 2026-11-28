"""The other Mario Party discs content is ported from, by short name ("mp7", "mp5"), for the analysis scripts'
--source option: each has a file reader and its DOL's small-data bases (r13 _SDA_BASE_, r2 _SDA2_BASE_, as set
by __init_registers)."""
from dataclasses import dataclass
from typing import Callable

from tools.lib import mp5, mp7

MP6_SDA, MP6_SDA2 = 0x802E4E00, 0x802E69A0


@dataclass(frozen=True)
class Source:
    name: str
    read: Callable[[str], bytes]
    sda: int
    sda2: int


SOURCES = {
    "mp7": Source("MP7", mp7.read, 0x8031CF40, 0x8031EB80),
    "mp5": Source("MP5", mp5.read, 0x802AEF20, 0x802B03C0),
}


def source(name):
    try:
        return SOURCES[name]
    except KeyError:
        raise SystemExit(f"unknown source {name!r} (one of {', '.join(SOURCES)})") from None
