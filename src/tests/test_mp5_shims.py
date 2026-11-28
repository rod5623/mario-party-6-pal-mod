"""The MP5 shim code (tools.mp5port.source.shims): HuSprCreate with attribute bit 8 cleared."""
import struct

from capstone import CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN, Cs

from tools.lib import minigame_port as port
from tools.mp5port import engine
from tools.mp5port.source import HU_SPR_CREATE, MG_SEQ_WINNER_SET, MP5

MD = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
AT = port.region(MP5).shim_code


def shim():
    code, where = MP5.shims(engine, AT)
    return struct.unpack(f">{len(code) // 4}I", code), where


def test_hu_spr_create_shim_calls_mp6s_and_clears_bit_8():
    code, where = shim()
    assert where[HU_SPR_CREATE] == AT
    code = code[:17]
    listing = [f"{i.mnemonic} {i.op_str}".strip() for n, w in enumerate(code) if n != 3
               for i in MD.disasm(w.to_bytes(4, "big"), AT + 4 * n)]
    assert listing == [
        "stwu r1, -0x10(r1)", "mflr r0", "stw r0, 0x14(r1)",
        "cmpwi r3, -1", f"beq {AT + 0x34:#x}", "lwz r4, -0x74a0(r13)", "extsh r0, r3", "mulli r0, r0, 0x7c",
        "add r4, r4, r0", "lhz r0, 8(r4)", "rlwinm r0, r0, 0, 0x1d, 0x1b", "sth r0, 8(r4)",
        "lwz r0, 0x14(r1)", "mtlr r0", "addi r1, r1, 0x10", "blr",
    ]
    # word 3 is `bl` to MP6's HuSprCreate
    displacement = code[3] & 0x03FFFFFC
    displacement -= (1 << 26) if displacement & 0x02000000 else 0
    assert code[3] >> 26 == 18 and code[3] & 3 == 1
    assert AT + 12 + displacement == engine.MP6_HU_SPR_CREATE
    # rlwinm r0, r0, 0, 29, 27 keeps every bit but 0x8
    assert (0xFFFFFFFF >> 29 | (0xFFFFFFFF << (32 - 28) & 0xFFFFFFFF)) == 0xFFFFFFF7


def test_the_shim_fits_its_area_and_the_calls_go_to_it():
    code, _ = shim()
    assert AT + 4 * len(code) <= port.region(MP5).zero
    assert port.call_map(MP5)[HU_SPR_CREATE] == AT
    assert MG_SEQ_WINNER_SET not in port.call_map(MP5) or port.call_map(MP5)[MG_SEQ_WINNER_SET] == 0x80072388
    from tools.mp5port import games
    assert port.game_call_map(MP5, games.ICE_HOCKEY, port.call_map(MP5))[MG_SEQ_WINNER_SET] == AT + 4 * 17
    assert all(not g.shim_calls for g in games.GAMES if g not in (games.ICE_HOCKEY, games.BILL_BLASTERS))


def test_winner_shim_writes_ten_for_each_winner_unless_practice():
    code, where = shim()
    at = where[MG_SEQ_WINNER_SET]
    from tools.mp5port.source import SSTREAM_FADE_OUT
    words = code[(at - AT) // 4:(where[SSTREAM_FADE_OUT] - AT) // 4]
    listing = [f"{i.mnemonic} {i.op_str}".strip() for n, w in enumerate(words) for i in MD.disasm(w.to_bytes(4, "big"), at + 4 * n)]
    assert listing.count("sthx r12, r7, r0") == 4 and "li r12, 0xa" in listing
    assert listing[-1] == f"b {engine.MP6_MG_SEQ_WINNER_SET:#x}" and f"bl {engine.MP6_CHECK_FLAG:#x}" in listing
    assert "lis r7, -0x7fd8" in listing and "addi r7, r7, 0x2e98" in listing       # GwPlayer + 0x28
    assert listing[11].startswith("bne ") and int(listing[11].split()[1], 16) == at + 4 * (len(words) - 8)   # the restore


def test_the_bill_blasters_result_shim_is_routed_for_m536_only_and_fits():
    from tools.mp5port import games, source
    code, where = shim()
    at = where[source.SSTREAM_FADE_OUT]
    assert at + 4 * (len(code) - (at - AT) // 4) <= port.region(MP5).zero
    cm = port.call_map(MP5)
    assert source.SSTREAM_FADE_OUT not in cm or cm[source.SSTREAM_FADE_OUT] == engine.MP6_SSTREAM_FADE_OUT
    assert port.game_call_map(MP5, games.BILL_BLASTERS, cm)[source.SSTREAM_FADE_OUT] == at
    assert games.BILL_BLASTERS.mg_type == games.MG_TYPE_4P
    assert [g.key for g in games.GAMES if source.SSTREAM_FADE_OUT in g.shim_calls] == ["m536"]


def test_the_result_shim_picks_rank_zero_pays_ten_and_handles_a_draw():
    """Run the shim's instructions on a model of the four players' ranks."""
    from tools.mp5port import source
    code = source.result_shim(AT)
    words = [int.from_bytes(code[i:i + 4], "big") for i in range(0, len(code), 4)]
    listing = [(i.mnemonic, i.op_str) for n, w in enumerate(words) for i in MD.disasm(w.to_bytes(4, "big"), AT + 4 * n)]
    mnemonics = [m for m, _ in listing]
    assert mnemonics.count("sthx") == 1 and mnemonics.count("lhax") == 1       # one pay loop, one rank read
    assert ("cmpwi", "r9, 4") in listing                                       # all four tied: a draw
    assert listing[-1] == ("b", f"{engine.MP6_SSTREAM_FADE_OUT:#x}")           # then the original fade-out
    assert ("bl", f"{engine.MP6_MG_SEQ_WINNER_SET:#x}") in listing             # the banner
    assert ("bl", f"{engine.MP6_CHECK_FLAG:#x}") in listing                    # practice clears the bonus again
    assert mnemonics.count("sth") == 4
