"""Suggest the MP6 PAL address of an MP7 (or MP5) data address:
python -m tools.scripts.mp7_data_map 0x802adaf0 [...] [--source mp7|mp5]

For each MP7 address, finds the MP7 main.dol code that builds it: `lis rX, hi` + an `addi`/D-form low half (any
offset from the address, 0..--span bytes), or an r13/r2 offset (small data). Each site's function is matched to
MP6 with tools.scripts.mp7_rel_coverage's matcher (exact matches only, so the instructions line up word for word),
and the same instruction in the MP6 function gives the MP6 address. Prints every site and a vote:

    0x802adaf0: MP6 0x8027d0c0 (12 of 12 sites, in Hu3DCameraCreate, Hu3DCameraPerspectiveSet, ...)

Sites in functions without an exact MP6 match are counted as unmatched. A vote isn't proof: check the struct
layout too (field offsets and stride in the shared functions) before adding an engine.DataMap. Read-only.
"""
import argparse
import struct
import sys
from bisect import bisect_right
from collections import Counter, defaultdict

from tools.lib import port_sources
from tools.lib.paths import ORIG
from tools.lib.port_sources import MP6_SDA, MP6_SDA2
from tools.scripts.mp7_rel_coverage import Dol, match, mp6_functions

D_FORM = {14, *range(32, 56)}                    # addi, loads and stores


def text_words(dol):
    for base, blob in dol.sections:
        for i in range(0, len(blob), 4):
            yield base + i, struct.unpack_from(">I", blob, i)[0]


def simm(w):
    return (w & 0xFFFF) - 0x10000 if w & 0x8000 else w & 0xFFFF


def sites(dol, target, span, sda, sda2):
    """[(address, kind)] of the instructions that build target .. target + span: the low-half instruction of a
    lis pair, or an r13/r2 D-form."""
    out = []
    high = {}                                    # register -> (value, address of lis)
    for address, w in text_words(dol):
        op, rd, ra = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        if op == 15 and ra == 0:
            high[rd] = (w & 0xFFFF) << 16
            continue
        if op in D_FORM:
            if ra in (13, 2):
                value = (sda if ra == 13 else sda2) + simm(w)
                if target <= value < target + span:
                    out.append((address, f"r{ra}"))
            elif ra in high:
                value = (high[ra] + simm(w)) & 0xFFFFFFFF
                if target <= value < target + span:
                    out.append((address, "lis"))
        if op in (14, 15, 21, 24, 31) and rd in high:
            del high[rd]
        if op == 18 or (op == 19 and (w >> 1) & 0x3FF == 16):  # a branch or blr ends what we know
            high.clear()
    return out


def decode(dol, address, kind, sda, sda2):
    """The address the instruction at `address` builds (the same way as in the MP7 function)."""
    w = dol.word(address)
    if kind != "lis":
        return (sda if kind == "r13" else sda2) + simm(w)
    ra = (w >> 16) & 31
    for back in range(1, 64):
        prev = dol.word(address - 4 * back)
        if prev is None:
            break
        if prev >> 26 == 15 and (prev >> 21) & 31 == ra and (prev >> 16) & 31 == 0:
            return (((prev & 0xFFFF) << 16) + simm(w)) & 0xFFFFFFFF
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("addresses", nargs="+", help="data addresses in the source DOL")
    parser.add_argument("--span", type=lambda x: int(x, 0), default=1, help="also count sites up to this many bytes "
                        "past the address (a field access into a struct)")
    parser.add_argument("--source", default="mp7", choices=sorted(port_sources.SOURCES), help="the source disc")
    args = parser.parse_args(argv)
    src = port_sources.source(args.source)
    dol6 = Dol((ORIG / "sys" / "main.dol").read_bytes())
    dol7 = Dol(src.read("sys/main.dol"))
    starts = dol7.call_targets()
    names = {a: n for a, (n, _) in mp6_functions(dol6).items()}
    for text in args.addresses:
        target = int(text, 0)
        found = sites(dol7, target, args.span, src.sda, src.sda2)
        by_function = defaultdict(list)
        for address, kind in found:
            i = bisect_right(starts, address) - 1
            if i >= 0:
                by_function[starts[i]].append((address, kind))
        result, _, _ = match(dol6, dol7, sorted(by_function))
        votes, unmatched, where = Counter(), 0, defaultdict(set)
        for function, items in sorted(by_function.items()):
            kind_, mp6_function, _ = result[function]
            for address, kind in items:
                mp7_value = decode(dol7, address, kind, src.sda, src.sda2)
                if kind_ != "exact" or mp7_value is None:
                    unmatched += 1
                    print(f"  MP7 {address:#010x} in {function:#010x}: {kind_}, not used")
                    continue
                mp6_value = decode(dol6, mp6_function + address - function, kind, MP6_SDA, MP6_SDA2)
                if mp6_value is None:
                    unmatched += 1
                    continue
                base = mp6_value - (mp7_value - target)
                votes[base] += 1
                where[base].add(names.get(mp6_function, hex(mp6_function)))
                print(f"  MP7 {address:#010x} ({kind}, {mp7_value:#010x}) in {function:#010x} -> MP6 "
                      f"{mp6_function + address - function:#010x} ({mp6_value:#010x})")
        print(f"{target:#010x}: " + ("; ".join(
            f"MP6 {base:#010x} ({n} of {len(found)} sites, in {', '.join(sorted(where[base])[:6])})"
            for base, n in votes.most_common()) or f"no matched site ({len(found)} sites, {unmatched} unmatched)"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
