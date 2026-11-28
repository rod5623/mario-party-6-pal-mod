"""Read files from another Mario Party disc the user owns, for content ported into MP6.

Disc(game_id, title, iso, extract).read("files/sound/MP7_Str.pdt") or .read("sys/main.dol") returns the file's
bytes. The Dolphin extract (sys/, files/) is used when the file is there; otherwise the file is read out of the ISO
with gclib (requirements.txt), after checking the disc's game id. Nothing is written. tools.lib.mp7 and
tools.lib.mp5 are the two discs used so far.
"""
from functools import lru_cache


@lru_cache(maxsize=2)
def _gcm(iso_path, game_id, title, extract):
    try:
        from gclib.gcm import GCM
    except ImportError:
        raise SystemExit(f"gclib is missing (pip install -r requirements.txt), or extract the {title} disc to "
                         f"{extract}")
    disc = GCM(str(iso_path))
    disc.read_entire_disc()
    found = disc.read_file_raw_data("sys/boot.bin")[:6]
    if found != game_id:
        raise SystemExit(f"{iso_path} is {found!r}, expected {game_id!r} ({title})")
    return disc


class Disc:
    def __init__(self, game_id, title, iso, extract):
        self.game_id, self.title, self.iso, self.extract = game_id, title, iso, extract

    def read(self, path, extract=None, iso=None):
        """Bytes of `path` ("files/..." or "sys/...") from the extract, else the ISO."""
        extract, iso = extract or self.extract, iso or self.iso
        local = extract / path
        if local.is_file():
            return local.read_bytes()
        if not iso.is_file():
            raise SystemExit(f"{self.title} not found: put your {self.game_id.decode()} disc image at {iso} or "
                             f"extract it to {extract}")
        return _gcm(iso, self.game_id, self.title, extract).read_file_raw_data(path)
