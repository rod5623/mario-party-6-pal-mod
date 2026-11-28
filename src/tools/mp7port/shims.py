"""MP7's shim code (minigame_port.Source.shims): small MP6 versions of MP7-only functions (engine.SHIMS) and the
stub for engine.STUBS, written at `address` (minigame_port.SHIM_CODE)."""
import struct

from tools.lib.dol import encode_branch
from tools.lib.ppc import ha, lo

CHAR_MODEL_CREATE, SCOREBOX_COLOR_NO_SET = 0x8005B2D8, 0x80048F9C


def shims(engine, address):
    """(code at `address`, {MP7 address: shim address}): one stub (`li r3, 0; blr`) for every engine.STUBS
    function; CharModelCreate with MP7's flag 8 alone turned into 4; then MgScoreBoxColorNoSet(group, n) =
    MgScoreBoxColorSet(group, colour n), n clamped as MP7 does (outside 0..3 is 4), with MP7's colour table after
    the code."""
    where = {target: address for target in engine.STUBS}
    words = [0x38600000, 0x4E800020]                    # li r3, 0; blr
    if set(engine.SHIMS) != {SCOREBOX_COLOR_NO_SET, CHAR_MODEL_CREATE}:
        raise RuntimeError("engine.SHIMS lists a function shims() doesn't write")
    where[CHAR_MODEL_CREATE] = address + 4 * len(words)
    words += [
        0x70800007,                                     # andi. r0, r4, 7   (1, 2 or 4: MP7 checks them first)
        0x40820010,                                     # bne go
        0x70800008,                                     # andi. r0, r4, 8
        0x41820008,                                     # beq go
        0x38800004,                                     # li r4, 4          (mdl2b -> mdl2)
    ]
    words.append(encode_branch(address + 4 * len(words), engine.VERIFIED[CHAR_MODEL_CREATE][0]))  # go: b CharModelCreate
    color_no = address + 4 * len(words)
    where[SCOREBOX_COLOR_NO_SET] = color_no
    table = color_no + 4 * 14
    words += [
        0x7C840734,                                     # extsh r4, r4
        0x2C040000,                                     # cmpwi r4, 0
        0x41800010,                                     # blt clamp
        0x2C040004,                                     # cmpwi r4, 4
        0x41800008,                                     # blt ok
        0x38800004,                                     # clamp: li r4, 4
        0x5480103A,                                     # ok: slwi r0, r4, 2
        0x3D600000 | ha(table),                         # lis r11, table@ha
        0x396B0000 | lo(table),                         # addi r11, r11, table@l
        0x7D6B0214,                                     # add r11, r11, r0
        0x888B0000,                                     # lbz r4, 0(r11)
        0x88AB0001,                                     # lbz r5, 1(r11)
        0x88CB0002,                                     # lbz r6, 2(r11)
    ]
    words.append(encode_branch(address + 4 * len(words), engine.MP6_SCOREBOX_COLOR_SET))  # b MgScoreBoxColorSet
    assert address + 4 * len(words) == table
    return struct.pack(f">{len(words)}I", *words) + engine.MP7_SCOREBOX_COLORS, where
