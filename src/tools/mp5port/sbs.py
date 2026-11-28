"""Side-by-side of an MP5 main.dol function and an MP6 one, for checking a near/missing call by hand:

    python -m tools.mp5port.sbs 0x8002dbb8 0x80032170          # only the differing blocks of the masked code
    python -m tools.mp5port.sbs 0x8002dbb8 0x80032170 --all    # every instruction, both sides
    python -m tools.mp5port.sbs --list 5 0x8003ca88 0x40       # 0x40 instructions of the MP5 DOL (6: MP6's)

The code is compared with tools.scripts.mp7_rel_coverage.normalize (branch offsets, lis/low-half pairs and r2/r13
offsets masked), so relocated addresses don't show as differences. A function ends at a `blr` followed by a new
stack frame (or zero). MP5's Hu3DData accesses (`lis -0x7fde` / `addi -0x2fd0` / `mulli 0x134`) against MP6's
pointer load (`lwz -0x7358(r13)`) are the usual "same code apart from the array". Read-only.
"""
import argparse
import difflib

from capstone import CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN, Cs

from tools.lib import mp5
from tools.lib.paths import ORIG
from tools.scripts.mp7_rel_coverage import Dol, normalize

MD = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
BLR, STWU_R1 = 0x4E800020, 0x9421


def dis(dol, address, count):
    out = []
    for i in range(count):
        w = dol.word(address + 4 * i) or 0
        m = next(MD.disasm(w.to_bytes(4, "big"), address + 4 * i), None)
        out.append((w, f"{m.mnemonic} {m.op_str}" if m else f".word {w:08x}"))
    return out


def length(dol, address, limit=600):
    for n in range(1, limit):
        if dol.word(address + 4 * (n - 1)) == BLR:
            nxt = dol.word(address + 4 * n)
            if nxt in (None, 0) or nxt >> 16 == STWU_R1 or (dol.word(address + 4 * n + 4) or 0) >> 16 == STWU_R1:
                return n
    return limit


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("addresses", nargs="+", help="MP5 address, MP6 address (or with --list: 5|6, address, count)")
    ap.add_argument("--all", action="store_true", help="print both functions in full")
    ap.add_argument("--list", action="store_true", help="disassemble one DOL: 5|6 address count")
    args = ap.parse_args(argv)
    dols = {"5": Dol(mp5.read("sys/main.dol")), "6": Dol((ORIG / "sys" / "main.dol").read_bytes())}
    if args.list:
        which, address, count = args.addresses[0], int(args.addresses[1], 16), int(args.addresses[2], 16)
        for i, (_, t) in enumerate(dis(dols[which], address, count)):
            print(f"{address + 4 * i:#010x}  {t}")
        return
    a5, a6 = (int(a, 16) for a in args.addresses[:2])
    w5 = dis(dols["5"], a5, length(dols["5"], a5))
    w6 = dis(dols["6"], a6, length(dols["6"], a6))
    print(f"MP5 {a5:#010x}: {len(w5)} words; MP6 {a6:#010x}: {len(w6)} words")
    if args.all:
        for i in range(max(len(w5), len(w6))):
            left = w5[i][1] if i < len(w5) else ""
            right = w6[i][1] if i < len(w6) else ""
            print(f"  +{4 * i:#05x}  {left:<34} {right}")
        return
    sm = difflib.SequenceMatcher(None, normalize([w for w, _ in w5]), normalize([w for w, _ in w6]), autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        print(f"--- {tag}")
        for k in range(i1, i2):
            print(f"  5 +{4 * k:#x}: {w5[k][1]}")
        for k in range(j1, j2):
            print(f"  6 +{4 * k:#x}: {w6[k][1]}")
    print(f"similarity {sm.ratio():.3f}")


if __name__ == "__main__":
    main()
