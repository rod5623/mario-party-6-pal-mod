"""Compare sound ids of another Mario Party's MSM archive with MP6's by their samples:

    python -m tools.scripts.msm_match mp7 0x1FB 573 24
    python -m tools.scripts.msm_match path/to/MP5_SND.msm 0x100 573 24

For n in 0..count-1 it resolves the other archive's sound `first + n` and MP6's sound `mp6_first + n` (retail
orig/GP6P01 MP6_SND.msm) to their samples (sound table -> MusyX group -> sfx -> macro or layer -> the macros'
start-sample commands) and prints a fingerprint of each sample (its sample-directory info and first 512 bytes of
data) and SAME when both sides match. That is how MP7's character voice block was found to keep MP6's order
(engine.MP7_CHAR_VOICES). "mp7" reads MP7_SND.msm from the MP7 disc (tools.lib.mp7). Read-only.

A sound whose group isn't stored in the archive, or whose sfx has no entry, prints None. A fingerprint shared by
many ids is usually a silent placeholder sample.
"""
import argparse
import hashlib
import struct
from pathlib import Path

from tools.audio import msm_groups as mg
from tools.lib.paths import ORIG


def stored_groups(msm):
    """{MusyX group id: (group data, sample data)} of the groups the archive stores."""
    goff, soff = mg.chunks(msm)[mg.GROUP_DATA][0], mg.chunks(msm)[mg.SAMPLE_DATA][0]
    groups = {}
    for entry in mg.banks(msm):
        gid = struct.unpack_from(">H", entry, 0)[0]
        g, gsize, s, ssize = struct.unpack_from(">4I", entry, 4)
        if gsize and gid not in groups:
            groups[gid] = (msm[goff + g:goff + g + gsize], msm[soff + s:soff + s + ssize])
    return groups


def fingerprints(msm, groups, sound_id):
    """Sorted sample fingerprints of a game sound id, or None."""
    sounds = mg.sounds(msm)
    if sound_id >= len(sounds):
        return None
    gid, sfx = struct.unpack_from(">HH", sounds[sound_id], 0)
    if gid not in groups:
        return None
    data, samples = groups[gid]
    proj = mg._offsets(data)[1]
    obj = None
    for pos, typ in mg._projects(data):
        if typ == 1:
            page = proj + struct.unpack_from(">I", data, pos + 0x1C)[0]
            for i in range(struct.unpack_from(">H", data, page)[0]):
                s, o = struct.unpack_from(">HH", data, page + 4 + 10 * i)
                if s == sfx:
                    obj = o
    if obj is None:
        return None
    macros = {mid: commands for _, mid, commands in mg._macros(data)}
    layers = {lid: entries for _, lid, entries in mg._layers(data)}
    mids = [struct.unpack_from(">H", data, e)[0] for e in layers[obj & 0x7FFF]] if obj & 0x8000 else [obj]
    directory = {struct.unpack_from(">H", data, p)[0]: p for p in mg._sample_entries(data)}
    out = []
    for mid in mids:
        for c in macros.get(mid, []):
            w0 = struct.unpack_from(">I", data, c)[0]
            if w0 & 0xFF == mg.START_SAMPLE:
                p = directory[(w0 >> 8) & 0xFFFF]
                offset = struct.unpack_from(">I", data, p + 4)[0]
                out.append(hashlib.md5(data[p + 8:p + 0x1C] + samples[offset:offset + 512]).hexdigest()[:8])
    return tuple(sorted(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("other", help='"mp7" or a path to another game\'s MSM archive')
    ap.add_argument("first", type=lambda x: int(x, 0), help="its first sound id")
    ap.add_argument("mp6_first", type=lambda x: int(x, 0), help="MP6's first sound id")
    ap.add_argument("count", type=lambda x: int(x, 0))
    args = ap.parse_args(argv)
    if args.other == "mp7":
        from tools.lib import mp7
        other = mp7.read("files/sound/MP7_SND.msm")
    else:
        other = Path(args.other).read_bytes()
    mp6 = (ORIG / "files" / "sound" / "MP6_SND.msm").read_bytes()
    g_other, g_mp6 = stored_groups(other), stored_groups(mp6)
    for n in range(args.count):
        a = fingerprints(other, g_other, args.first + n)
        b = fingerprints(mp6, g_mp6, args.mp6_first + n)
        same = "SAME" if a and a == b else ""
        print(f"+{n:2}: other {args.first + n:#x} {a}  MP6 {args.mp6_first + n} ({args.mp6_first + n:#x}) {b}  {same}")


if __name__ == "__main__":
    main()
