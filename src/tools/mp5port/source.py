"""Mario Party 5 PAL (GP5P01) as a tools.lib.minigame_port.Source.

MP5's MgDataTbl (0x801C1260) has 0x50-byte entries: +0 overlay, +2 type, +3 flags (the same bits as MP6's low
byte: packs, 4P, team order, coin, 0x80 rare), +8 name (bank 0x43, record = index), +0xC dir, +0x10 three
pictures, +0x1C three movies, +0x28 pages (bank 0x3F). Previews are movie/ys<nnn>_0.thp (Mario Mechs' three:
ys519_1, _0, _2, read from the entry)."""
import struct

from tools.lib import messages, minigame_port, mp5
from tools.lib.dol import encode_branch
from tools.lib.ppc import (
    LWZ, STH, STW, Asm, MFLR, MTLR, ha, i_addi, i_cmpwi, i_li, i_lis, i_lwzx, i_mem, i_mr, i_mulli, i_slwi, i_x, lo,
)
from tools.mp5port import engine, games

try:
    from tools.mp5port import calls
except ImportError:                 # before the first make_calls run
    calls = None

TABLE, ENTRY_SIZE, MOVIES = 0x801C1260, 0x50, 0x1C
HU_SPR_CREATE = 0x8000E2B4         # MP5's HuSprCreate (engine.SHIMS)
MG_SEQ_WINNER_SET = 0x8006C1C0     # MP5's MgSeqWinnerSet
SSTREAM_FADE_OUT = 0x8003C0A4      # MP5's HuAudSStreamFadeOut (Bill Blasters' result hook, engine.SHIMS)
MP6_GW_PLAYER = 0x80282E70


def movie(game, n=0):
    """The disc path of the game's sub-game n preview, from its MP5 table entry."""
    dol = mp5.read("sys/main.dol")
    entry = minigame_port.dol_at(dol, TABLE + ENTRY_SIZE * game.mp7_index)
    at = minigame_port.dol_at(dol, struct.unpack_from(">I", dol, entry + MOVIES + 4 * n)[0])
    return "files/" + dol[at:dol.index(b"\0", at)].decode()


def shims(engine, address):
    """MP5's shim code (engine.SHIMS), at `address`:
      * HuSprCreate: MP6's, then sprite attribute bit 8 cleared. MP6 starts every sprite with bit 8 set (MP5 with 0); the
        sprite draw passes that bit on as the texture filter flag, so without this every MP5 sprite is drawn filtered.
        Sprite i is the i-th 0x7C-byte entry of the array behind r13-0x74A0.
      * MgSeqWinnerSet(a, b, c, d) (Ice Hockey, which never writes the winners' bonus itself): unless the practice flag
        (0x1000F) is set, GwPlayer[n].bonus (+0x28) = 10 for every argument n >= 0 (-1 = none), then MP6's function.
      * HuAudSStreamFadeOut (Bill Blasters, a 4P game here though a Battle in MP5): see result_shim."""
    if set(engine.SHIMS) != {HU_SPR_CREATE, MG_SEQ_WINNER_SET, SSTREAM_FADE_OUT}:
        raise RuntimeError("engine.SHIMS lists a function shims() doesn't write")
    if engine.STUBS:
        raise RuntimeError("engine.STUBS lists functions mp5port.source.shims() doesn't write")
    spr = [
        0x9421FFF0,                         # stwu r1, -0x10(r1)
        0x7C0802A6,                         # mflr r0
        0x90010014,                         # stw r0, 0x14(r1)
        0,                                  # bl HuSprCreate (below)
        0x2C03FFFF,                         # cmpwi r3, -1          (no free sprite)
        0x41820020,                         # beq done
        0x808D8B60,                         # lwz r4, -0x74A0(r13)  (the sprite array)
        0x7C600734,                         # extsh r0, r3
        0x1C00007C,                         # mulli r0, r0, 0x7C
        0x7C840214,                         # add r4, r4, r0
        0xA0040008,                         # lhz r0, 8(r4)        (attr)
        0x54000776,                         # rlwinm r0, r0, 0, 29, 27   (clear bit 8)
        0xB0040008,                         # sth r0, 8(r4)
        0x80010014,                         # done: lwz r0, 0x14(r1)
        0x7C0803A6,                         # mtlr r0
        0x38210010,                         # addi r1, r1, 0x10
        0x4E800020,                         # blr
    ]
    spr[3] = encode_branch(address + 12, engine.MP6_HU_SPR_CREATE, link=True)
    win_at = address + 4 * len(spr)
    win = [
        0x9421FFE0,                         # stwu r1, -0x20(r1)
        0x7C0802A6,                         # mflr r0
        0x90010024,                         # stw r0, 0x24(r1)
        0x90610008,                         # stw r3, 8(r1)
        0x9081000C,                         # stw r4, 0xc(r1)
        0x90A10010,                         # stw r5, 0x10(r1)
        0x90C10014,                         # stw r6, 0x14(r1)
        0x3C600001,                         # lis r3, 1
        0x3863000F,                         # addi r3, r3, 0xF      (the practice flag 0x1000F)
        0,                                  # bl _CheckFlag
        0x2C030000,                         # cmpwi r3, 0
        0,                                  # bne done (patched below)
        0x3CE00000 | ha(MP6_GW_PLAYER + 0x28),      # lis r7, GwPlayer+0x28@ha
        0x38E70000 | lo(MP6_GW_PLAYER + 0x28),      # addi r7, r7, GwPlayer+0x28@l
        0x3980000A,                         # li r12, 10
    ]
    for n in range(4):                      # for each argument: if n >= 0, GwPlayer[n].bonus = 10
        win += [
            0xA801000A + 4 * n,             # lha r0, 0xA+4n(r1)    (the low half of the saved word)
            0x2C000000,                     # cmpwi r0, 0
            0x4180000C,                     # blt next
            0x1C000108,                     # mulli r0, r0, 0x108
            0x7D87032E,                     # sthx r12, r7, r0
        ]
    win_done = win_at + 4 * len(win)
    win[11] = 0x40820000 | ((win_done - (win_at + 4 * 11)) & 0xFFFC)       # bne done
    win += [
        0x80610008,                         # done: lwz r3, 8(r1)
        0x8081000C,                         # lwz r4, 0xc(r1)
        0x80A10010,                         # lwz r5, 0x10(r1)
        0x80C10014,                         # lwz r6, 0x14(r1)
        0x80010024,                         # lwz r0, 0x24(r1)
        0x7C0803A6,                         # mtlr r0
        0x38210020,                         # addi r1, r1, 0x20
        0,                                  # b MgSeqWinnerSet
    ]
    win[9] = encode_branch(win_at + 4 * 9, engine.MP6_CHECK_FLAG, link=True)
    win[-1] = encode_branch(win_at + 4 * (len(win) - 1), engine.MP6_MG_SEQ_WINNER_SET)
    words = spr + win
    result_at = address + 4 * len(words)
    words += [w for (w,) in struct.iter_unpack(">I", result_shim(result_at))]
    return struct.pack(f">{len(words)}I", *words), {HU_SPR_CREATE: address, MG_SEQ_WINNER_SET: win_at,
                                                    SSTREAM_FADE_OUT: result_at}


def result_shim(address):
    """Bill Blasters' result as a 4P game's (code at `address`, entered from its call of HuAudSStreamFadeOut right after
    the game stored each player's dense rank, 0 best, in GwPlayer +0x28; r3/r4 are the fade-out's arguments).
    Winners = the players with rank 0. All four at rank 0 (nobody scored) is a draw. Then: +0x28 = 10 for each winner
    and 0 for the others, MP6's MgSeqWinnerSet(winners, -1 for the unused slots) for the banner, the bonuses cleared again
    when the practice flag is set, and a tail call to MP6's fade-out. Winners are kept at sp+0x10..0x1C."""
    gw = MP6_GW_PLAYER + 0x28
    a = Asm(address)
    for w in (0x9421FFD0, MFLR(0), i_mem(STW, 0, 1, 0x34), i_mem(STW, 3, 1, 8), i_mem(STW, 4, 1, 0xC),
              i_lis(7, ha(gw)), i_addi(7, 7, lo(gw)), i_li(8, 0), i_li(9, 0)):
        a.word(w)                           # stwu r1, -0x30(r1); save LR and the fade-out's r3, r4; r7 = &bonus[0]; n, count
    a.label("pick")
    for w in (i_mulli(0, 8, 0x108), i_x(343, 10, 7, 0), i_li(11, -1), i_cmpwi(10, 0)):
        a.word(w)                           # lhax r10, r7, r0 (the rank); r11 = -1
    a.branch("bne", "keep")
    a.word(i_mr(11, 8))                     # rank 0: r11 = n
    a.word(i_addi(9, 9, 1))
    a.label("keep")
    for w in (i_slwi(0, 8, 2), i_addi(12, 1, 0x10), i_x(151, 11, 12, 0), i_addi(8, 8, 1), i_cmpwi(8, 4)):
        a.word(w)                           # stwx r11, r12, r0 (winners[n])
    a.branch("blt", "pick")
    a.word(i_cmpwi(9, 4))
    a.branch("bne", "pay")
    a.word(i_li(11, -1))                    # all tied: a draw
    for n in range(4):
        a.word(i_mem(STW, 11, 1, 0x10 + 4 * n))
    a.label("pay")
    a.word(i_li(8, 0))
    a.label("pay_loop")
    for w in (i_slwi(0, 8, 2), i_addi(12, 1, 0x10), i_lwzx(10, 12, 0), i_li(11, 0), i_cmpwi(10, 0)):
        a.word(w)
    a.branch("blt", "pay_store")
    a.word(i_li(11, 10))
    a.label("pay_store")
    for w in (i_mulli(0, 8, 0x108), i_x(407, 11, 7, 0), i_addi(8, 8, 1), i_cmpwi(8, 4)):
        a.word(w)                           # sthx r11, r7, r0
    a.branch("blt", "pay_loop")
    for n in range(4):
        a.word(i_mem(LWZ, 3 + n, 1, 0x10 + 4 * n))
    a.call(engine.MP6_MG_SEQ_WINNER_SET)
    a.word(i_lis(3, 1))
    a.word(i_addi(3, 3, 0xF))               # the practice flag 0x1000F
    a.call(engine.MP6_CHECK_FLAG)
    a.word(i_cmpwi(3, 0))
    a.branch("beq", "done")
    a.word(i_lis(7, ha(gw)))
    a.word(i_addi(7, 7, lo(gw)))
    a.word(i_li(0, 0))
    for n in range(4):
        a.word(i_mem(STH, 0, 7, 0x108 * n))  # nothing is paid in practice
    a.label("done")
    for w in (i_mem(LWZ, 3, 1, 8), i_mem(LWZ, 4, 1, 0xC), i_mem(LWZ, 0, 1, 0x34), MTLR(0), i_addi(1, 1, 0x30)):
        a.word(w)
    a.jump(engine.MP6_SSTREAM_FADE_OUT)
    return a.assemble()


MP5 = minigame_port.Source(
    name="MP5", tag="mp5", read=mp5.read, games=games.GAMES, engine=engine, calls=calls, shims=shims,
    table=TABLE, entry_size=ENTRY_SIZE, flag_of=lambda entry: entry[3],
    dol_sections=18, dir_table=0x801ADA20, dir_count=291, char_dirs=games.CHARACTER_DIRS, char_aliases=games.CHARACTER_ALIASES,
    name_bank=0x43, inst_bank=0x3F, bank_records=messages.bank_records,
    msm="files/sound/MP5_SND.msm", pdt="files/sound/MP5_Str.pdt",
    char_voices=engine.CHAR_VOICES,
    movie=movie,
    characters=tuple(c for c in minigame_port.CHARS if c != "kinopiko"),     # MP5 has no Toadette
    stand_ins={"kinopiko": "kinopio"},  # a motion MP6 lacks (m505: mariomot 29, c000m1_332): Toad's for Toadette
    code_base=minigame_port.SECTION15_PORTS,            # its sound shim, table and shims: section 15's
    code_end=minigame_port.SECTION15_PORTS + 0x1000,    # free head (768 sound pairs)
    swap_sounds=True,                   # 23 more groups than the msm library has banks: one bank, swapped per game
    record_shim=minigame_port.RECORD_SHIMS + minigame_port.RECORD_SHIM_SIZE,
)
