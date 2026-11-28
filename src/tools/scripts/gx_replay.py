"""Replay a GX SDK function from a source game's DOL and from MP6's in Unicorn, and compare what each writes.

    python -m tools.scripts.gx_replay            # GXSetCullMode (all 4 modes) and GXSetFog (150 cases), MP5 vs MP6

Both DOLs are loaded whole into emulated memory, the GX state pointer (`__GXData`, an r2-relative variable) is
pointed at a scratch page, and the function runs until it returns. The writes to the GX FIFO (0xCC008000) and the
scratch page afterwards must be identical: that is the check for SDK calls the matcher rates "missing" or "near"
(the SDK code is the same but compiled differently, so the masked code differs). Needs `pip install unicorn`.
Used for the MP5 batch 6 (engine.VERIFIED notes)."""
import struct

from unicorn import UC_ARCH_PPC, UC_HOOK_MEM_WRITE, UC_MODE_BIG_ENDIAN, UC_MODE_PPC32, Uc
from unicorn.ppc_const import UC_PPC_REG_1, UC_PPC_REG_2, UC_PPC_REG_3, UC_PPC_REG_13, UC_PPC_REG_FPR1, UC_PPC_REG_LR, UC_PPC_REG_MSR

from tools.lib import mp5
from tools.lib.paths import ORIG

_DOLS = {}
SDA = {"5": (0x802AEF20, 0x802B03C0), "6": (0x802E4E00, 0x802E69A0)}      # r13, r2
GX_STATE, COLOR, STACK, RETURN = 0x80700000, 0x80710000, 0x80780000, 0x80790000
# function address, the r2 offset of the pointer to __GXData (read from the function's first load)
CULL = {"5": (0x8015516C, -0x5DD8), "6": (0x800B25E4, -0x7160)}
FOG = {"5": (0x80158490, -0x5DD8), "6": (0x800B5890, -0x7160)}


def dols():
    if not _DOLS:
        _DOLS.update({"5": mp5.read("sys/main.dol"), "6": (ORIG / "sys" / "main.dol").read_bytes()})
    return _DOLS


def machine(which):
    uc = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
    uc.mem_map(0x80000000, 0x01800000)
    uc.mem_map(0xCC000000, 0x10000)
    dol = dols()[which]
    for i in range(18):
        o, a, s = (struct.unpack_from(">I", dol, b + 4 * i)[0] for b in (0, 0x48, 0x90))
        if s:
            uc.mem_write(a, dol[o:o + s])
    uc.mem_write(RETURN, struct.pack(">I", 0x4E800020))                 # blr
    uc.reg_write(UC_PPC_REG_MSR, 0x2000)                                # floating point on
    uc.reg_write(UC_PPC_REG_13, SDA[which][0])
    uc.reg_write(UC_PPC_REG_2, SDA[which][1])
    return uc


def run(which, function, args=(), floats=(), color=None):
    """(FIFO writes, the scratch page) after calling `function` = (address, r2 offset of the __GXData pointer)."""
    address, pointer = function
    uc = machine(which)
    uc.mem_write(SDA[which][1] + pointer, struct.pack(">I", GX_STATE))
    if color is not None:
        uc.mem_write(COLOR, bytes(color))
    for i, a in enumerate(args):
        uc.reg_write(UC_PPC_REG_3 + i, a & 0xFFFFFFFF)
    for i, f in enumerate(floats):
        uc.reg_write(UC_PPC_REG_FPR1 + i, struct.unpack(">Q", struct.pack(">d", f))[0])
    uc.reg_write(UC_PPC_REG_1, STACK)
    uc.reg_write(UC_PPC_REG_LR, RETURN)
    fifo = []
    uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, a, address, size, value, d:
                fifo.append((address, size, value & ((1 << 8 * size) - 1))) if address >= 0xCC000000 else None)
    uc.emu_start(address, RETURN, count=50000)
    return fifo, bytes(uc.mem_read(GX_STATE, 0x800))


def main():
    bad = n = 0
    for mode in range(4):
        n += 1
        bad += run("5", CULL["5"], (mode,)) != run("6", CULL["6"], (mode,))
    for kind in (0, 2, 4, 5, 6, 7, 0xA, 0xB, 0xC, 0xD):
        for rng in ((0.0, 100.0, 10.0, 1000.0), (50.0, 500.0, 1.0, 2000.0), (10.0, 10.0, 1.0, 100.0),
                    (0.0, 300.0, 5.0, 5.0), (-5.0, 20.0, 0.1, 10000.0)):
            for color in ((0, 0, 0, 255), (255, 128, 64, 255), (12, 34, 56, 78)):
                n += 1
                bad += (run("5", FOG["5"], (kind, COLOR), rng, color) != run("6", FOG["6"], (kind, COLOR), rng, color))
    print(f"{n} calls compared, {bad} differ")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
