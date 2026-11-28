"""tools.lib.minigame_port.record_shim: the ports' GWRecordSet/Get on a table of their own (no game files needed)."""
import struct

import pytest

from tools.lib import minigame_port as port
from tools.mp5port.source import MP5
from tools.patches.apply_mp7_minigames_patch import MP7

STACK = 0x80001000


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def run(src, entry, regs, memory, practice=False):
    """Run the shim from `entry` until it returns: the instructions it uses, with `bl _CheckFlag` answering
    `practice` (and checking that it asks for the practice flag). `memory` holds written words; reads of the code's
    own words (the table) fall back to the code."""
    code = port.record_shim(src)[0]
    base = src.record_shim
    regs = {**{n: 0 for n in range(32)}, 1: STACK, **regs}
    lr, pc, lt, eq = 0xDEAD0000, entry, False, False

    def load(at):
        if at in memory:
            return memory[at]
        return struct.unpack_from(">I", code, at - base)[0] if base <= at < base + len(code) else 0

    while pc != 0xDEAD0000:
        w = struct.unpack_from(">I", code, pc - base)[0]
        op, rd, ra, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        nxt = pc + 4
        if w == 0x4E800020:                             # blr
            nxt = lr
        elif w == 0x7C0802A6:                           # mflr r0
            regs[0] = lr
        elif w == 0x7C0803A6:                           # mtlr r0
            lr = regs[0]
        elif op == 18:                                  # bl _CheckFlag
            target = pc + ((w & 0x03FFFFFC) ^ 0x02000000) - 0x02000000
            assert target == port.FN_CHECK_FLAG and regs[3] == port.FLAG_PRACTICE
            regs[3] = int(practice)
        elif op == 37:                                  # stwu
            memory[regs[ra] + signed(imm)] = regs[rd]
            regs[ra] += signed(imm)
        elif op == 36:                                  # stw
            memory[regs[ra] + signed(imm)] = regs[rd]
        elif op == 32:                                  # lwz
            regs[rd] = load(regs[ra] + signed(imm))
        elif op == 10:                                  # cmplwi
            lt, eq = regs[ra] < imm, regs[ra] == imm
        elif op == 11:                                  # cmpwi
            lt, eq = signed(regs[ra] & 0xFFFF) < signed(imm), regs[ra] == imm
        elif op == 16:                                  # bge / bne
            bo, bi = rd, ra
            taken = (not lt) if (bo, bi) == (4, 0) else (not eq) if (bo, bi) == (4, 2) else None
            assert taken is not None, f"{w:08x}"
            if taken:
                nxt = pc + signed(imm & 0xFFFC)
        elif op == 21:                                  # slwi
            regs[ra] = (regs[rd] << ((w >> 11) & 31)) & 0xFFFFFFFF
        elif op == 15:                                  # lis
            regs[rd] = (signed(imm) << 16) & 0xFFFFFFFF
        elif op == 14:                                  # addi / li
            regs[rd] = ((regs[ra] if ra else 0) + signed(imm)) & 0xFFFFFFFF
        elif op == 31 and (w >> 1) & 0x3FF in (151, 23):
            at = regs[ra] + regs[(w >> 11) & 31]
            if (w >> 1) & 0x3FF == 151:                 # stwx
                memory[at] = regs[rd]
            else:                                       # lwzx
                regs[rd] = load(at)
        else:
            raise AssertionError(f"unexpected instruction {w:08x}")
        pc = nxt
    assert regs[1] == STACK
    return regs


def table_writes(memory):
    return {a: v for a, v in memory.items() if not STACK - 0x20 <= a < STACK + 0x20}


@pytest.mark.parametrize("src", [MP7, MP5], ids=["MP7", "MP5"])
def test_set_then_get_per_id(src):
    _, where = port.record_shim(src)
    put, get = where[src.engine.GW_RECORD_SET], where[src.engine.GW_RECORD_GET]
    ids = sorted(src.engine.GW_RECORDS)
    memory = {}
    for i in ids:
        assert run(src, get, {3: i}, memory)[3] == src.engine.GW_RECORDS[i]       # the start value
    for n, i in enumerate(ids):
        run(src, put, {3: i, 4: 100 + n}, memory)
    assert [run(src, get, {3: i}, memory)[3] for i in ids] == [100 + n for n in range(len(ids))]
    assert len(table_writes(memory)) == len(ids)


@pytest.mark.parametrize("src", [MP7, MP5], ids=["MP7", "MP5"])
def test_practice_and_ids_past_the_table_write_nothing(src):
    _, where = port.record_shim(src)
    put, get = where[src.engine.GW_RECORD_SET], where[src.engine.GW_RECORD_GET]
    memory = {}
    run(src, put, {3: min(src.engine.GW_RECORDS), 4: 5}, memory, practice=True)
    run(src, put, {3: 200, 4: 5}, memory)
    assert table_writes(memory) == {}
    assert run(src, get, {3: 200}, memory)[3] == 0


def test_shims_fit_their_slots_and_the_calls_go_to_them():
    slots = []
    for src in (MP7, MP5):
        code, where = port.record_shim(src)
        assert port.RECORD_SHIMS <= src.record_shim and src.record_shim + port.RECORD_SHIM_SIZE <= port.RECORD_SHIMS_END
        assert len(code) <= port.RECORD_SHIM_SIZE
        cm = port.call_map(src)
        assert all(cm[t] == where[t] for t in where)
        slots.append(src.record_shim)
    assert len(set(slots)) == 2
    assert port.region(MP5).end <= port.RECORD_SHIMS
