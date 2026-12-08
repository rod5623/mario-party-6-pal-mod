"""Board 13's hooks in main.dol: DOL section 22 in text slot 6 (the last), with the DK / Bowser landing hook.

  * Landing on a DK / Bowser space (kind 6): mbev_MasuStop's case (0x80176ACC) checks an "events off" flag, then
    reads the night bit at 0x80176AE0 (`lis r3, GwSystem@ha`) to call MP6's DK event (0x801D4D80, by day) or Bowser's
    (0x801D4E24, by night). That `lis` branches to a cave: when the hook word is set, it calls the word as
    `hook(player, masu)` and leaves the case as the DK and Bowser events do (r29 stays 1, the function's result).
    Otherwise it runs the `lis` and goes back. Board 13's REL sets the word to its own DK / Bowser event
    (src/REL/w09Dll/dkbowser.c) and clears it in _epilog, so every other board runs MP6's events.
    pinball_friend's always-Bowser cave is further on in the same case (0x80176AEC) and still runs when the word is
    zero.
  * The Lucky spaces get their own picture: MasuDraw's `cmpwi r29, 0` after the atlas cell is read (and after
    pinball_friend's cave, which sits on the instruction before) branches to a cave that makes a kind-3 space cell 11
    when its flags have a bit of the hook word at 0x803039D0, which is zero unless board 13's REL is loaded. Cell 11
    of data/bmasu.bin file 0, blank in MP6 (pinball_friend takes cell 10), is painted here: the blue space turned
    yellow with a clover, after MP8's yellow Lucky space.

Outputs: main.dol, files/data/bmasu.bin. Run after mgtable_move (the arena clamp), clone_board (section 21, which this
one follows) and pinball_friend (the atlas and the MasuDraw hook it adds to).
Idempotent.
Status: board 13's DK and Bowser landings reach the REL in Dolphin (user, 2026-11-30). DK and Bowser on other
boards and board 12's always-Bowser space have not been checked since this step was added. The Lucky picture and its
hook are not yet tested in game.
"""
import struct

from PIL import Image, ImageDraw

from tools.lib import mpdata
from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.paths import DATA_ORIG, DATA_OUT, DOL
from tools.lib.ppc import LWZ, MTCTR, ha, i_cmpwi, i_lis, i_mem, i_mr, lo
from tools.patches import apply_clone_board_patch as clone
from tools.patches import apply_pinball_friend_patch as friend

SECTION = 6                         # text slot
CODE_BASE = clone.BOARD_END         # 0x803039A0
CODE_SIZE = 0x100
CODE_END = CODE_BASE + CODE_SIZE

LANDING_HOOK = CODE_BASE            # koopa.h KOOPA_LANDING_HOOK
LANDING_CAVE = CODE_BASE + 4
LANDING_SITE = 0x80176AE0           # mbev_MasuStop, kind 6 after the flag check: lis r3, GwSystem@ha
LANDING_WORD = 0x3C608028
CASE_END = 0x80176C20               # mr r3, r29: where the DK and Bowser calls go after
BCTRL = 0x4E800421

LUCKY_HOOK = CODE_BASE + 0x30       # koopa.h KOOPA_LUCKY_HOOK
LUCKY_CAVE = LUCKY_HOOK + 4
LUCKY_SITE = friend.SITE + 4        # MasuDraw: cmpwi r29, 0
LUCKY_WORD = 0x2C1D0000
KIND_HATENA = 3
LUCKY_CELL = 11
CELL = friend.CELL


def landing_cave():
    """r31 = the player, r30 = the space (s16, sign-extended). r3, r4 and r12 are free, and so is LR (reloaded
    from the frame)."""
    words = [i_lis(12, ha(LANDING_HOOK)),
             i_mem(LWZ, 12, 12, lo(LANDING_HOOK)),
             i_cmpwi(12, 0),
             0x41820018,                                   # beq -> plain
             i_mr(3, 31),
             i_mr(4, 30),
             MTCTR(12),
             BCTRL]
    words.append(encode_branch(LANDING_CAVE + 4 * len(words), CASE_END))
    words.append(LANDING_WORD)                             # plain
    words.append(encode_branch(LANDING_CAVE + 4 * len(words), LANDING_SITE + 4))
    assert LANDING_CAVE + 4 * len(words) <= CODE_END
    return words


def lucky_cave():
    """r31 = the space (kind at +0x30, flags at +0x14), r29 = its atlas cell; r11 and r12 are free here. Ends with the
    replaced compare, whose result the code after the site reads."""
    words = [0xA19F0030,                                   # lhz r12, 0x30(r31)
             i_cmpwi(12, KIND_HATENA),
             0x4082001C,                                   # bne -> compare
             i_lis(12, ha(LUCKY_HOOK)),
             i_mem(LWZ, 12, 12, lo(LUCKY_HOOK)),
             0x817F0014,                                   # lwz r11, 0x14(r31)
             0x7D8C5839,                                   # and. r12, r12, r11
             0x41820008,                                   # beq -> compare
             0x3BA00000 | LUCKY_CELL,                      # li r29, 11
             LUCKY_WORD]                                   # compare
    words.append(encode_branch(LUCKY_CAVE + 4 * len(words), LUCKY_SITE + 4))
    assert LUCKY_CAVE + 4 * len(words) <= CODE_END
    return words


def lucky_icon():
    """A four-leaf clover with a white outline, over a cell."""
    scale = 4
    icon = Image.new("RGBA", (CELL * scale, CELL * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)
    middle = CELL * scale // 2
    for grow, colour in ((2 * scale, (255, 255, 255, 255)), (0, (240, 120, 20, 255))):
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            x, y = middle + dx * CELL * scale // 9, middle + dy * CELL * scale // 9
            radius = CELL * scale // 8 + grow
            draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=colour)
    return icon.resize((CELL, CELL), Image.LANCZOS)


def yellow(pixel):
    """The blue space's blue turned yellow, its greys kept."""
    r, g, b, a = pixel
    if b <= max(r, g) + 24:
        return pixel
    return (min(255, b + 30), min(255, b), r // 2, a)


def lucky_cell(blue):
    face = blue.copy()
    face.putdata([yellow(blue.getpixel((x, y))) for y in range(CELL) for x in range(CELL)])
    alpha = face.getchannel("A")
    face.alpha_composite(lucky_icon())
    face.putalpha(alpha)
    return face


def cell_data(atlas):
    """Cell LUCKY_CELL's bytes in an atlas file."""
    starts, length = friend.cell_bytes(LUCKY_CELL)
    return b"".join(atlas[friend.DATA_OFFSET + s:friend.DATA_OFFSET + s + length] for s in starts)


def with_cell(atlas, new):
    """The atlas file with cell LUCKY_CELL's bytes replaced."""
    out = bytearray(atlas)
    starts, length = friend.cell_bytes(LUCKY_CELL)
    for row, start in enumerate(starts):
        out[friend.DATA_OFFSET + start:friend.DATA_OFFSET + start + length] = new[row * length:(row + 1) * length]
    return bytes(out)


def write_atlas():
    """Paint cell 11 into the atlas pinball_friend wrote."""
    out = DATA_OUT / friend.ATLAS
    if not out.exists():
        raise SystemExit(f"{out} is missing: run apply_pinball_friend_patch.py first")
    vanilla = bytes(mpdata.read_file(*mpdata.read_archive(DATA_ORIG / friend.ATLAS), friend.ATLAS_FILE))
    data, offsets = mpdata.read_archive(out)
    current = bytes(mpdata.read_file(data, offsets, friend.ATLAS_FILE))
    size = friend.WIDTH * friend.HEIGHT * 2
    sheet = mpdata.decode_rgb5a3(vanilla[friend.DATA_OFFSET:friend.DATA_OFFSET + size], friend.WIDTH, friend.HEIGHT)
    painted = with_cell(current, mpdata.encode_rgb5a3(lucky_cell(sheet.crop((0, 0, CELL, CELL)))))
    if current not in (painted, with_cell(current, cell_data(vanilla))):
        raise RuntimeError(f"{out}: atlas cell {LUCKY_CELL} is neither blank nor this step's")
    data, _ = mpdata.replace_file(data, offsets, friend.ATLAS_FILE, painted)
    out.write_bytes(data)
    print(f"data/{friend.ATLAS}: Lucky space picture in atlas cell {LUCKY_CELL}")


def patch_dol(dol):
    clone.add_text_section(dol, SECTION, CODE_BASE, CODE_SIZE)
    for hook in (LANDING_HOOK, LUCKY_HOOK):
        start = dol_offset(dol, hook)
        if bytes(dol[start:start + 4]) != bytes(4):
            raise RuntimeError(f"Section 22 at {hook:#010x} (a hook word) is not zero")
    clone.write_in_section(dol, LUCKY_CAVE, lucky_cave(), "Lucky space picture cave")
    replace_bytes(dol, dol_offset(dol, LUCKY_SITE), struct.pack(">I", LUCKY_WORD),
                  struct.pack(">I", encode_branch(LUCKY_SITE, LUCKY_CAVE)), "MasuDraw atlas cell compare")
    clone.write_in_section(dol, LANDING_CAVE, landing_cave(), "DK / Bowser landing cave")
    replace_bytes(dol, dol_offset(dol, LANDING_SITE), struct.pack(">I", LANDING_WORD),
                  struct.pack(">I", encode_branch(LANDING_SITE, LANDING_CAVE)), "mbev_MasuStop DK / Bowser case")


def main():
    if not DOL.exists():
        raise SystemExit(f"{DOL} is missing: build the DOL first")
    dol = bytearray(DOL.read_bytes())
    if struct.unpack_from(">I", dol, 0x48 + 4 * clone.BOARD_SECTION)[0] != clone.BOARD_BASE:
        raise SystemExit("DOL section 21 is missing: run apply_clone_board_patch.py first")
    patch_dol(dol)
    write_atlas()
    DOL.write_bytes(dol)
    print(f"main.dol: DK / Bowser landings go through the hook word at {LANDING_HOOK:#010x} when it is set")


if __name__ == "__main__":
    main()
