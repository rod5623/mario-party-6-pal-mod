"""Board 12's special spaces and text: the Friend space's picture and draw hook, the always-Bowser space's hooks,
and the board events' text.

The event and the day/night swap are in the board REL (src/REL/w08Dll/friend.c, built by pinball_archive). By day a
Friend space is a "?" space (kind 3) with MASU_FRIEND in its flags (tools/mpds/spaces.py).

  * data/bmasu.bin file 0 is the party space atlas, a 256x192 RGB5A3 sheet of 4x3 cells; cells 10 and 11 are blank.
    Cell 10 becomes the Friend space: the blue space (cell 0) with its blue turned amber, and
    MPDS's two-figure icon drawn on it (friend_icon). Single-player uses file 1.
  * MasuDraw (0x8017512C) takes a space's cell from a table by kind. Its `lha r29,0(r3)` at 0x80175360 branches to
    a cave that turns a kind-3 space into cell 10 when its flags have a bit of the hook word. The word is zero unless
    board 12's REL sets it (and clears it in _epilog), so every other board draws as before. Word and cave fill the
    48 bytes of DOL section 21 between pagoda_peak's tables and clone_board's path strings.
  * Always-Bowser space: kind 6 is DK by day and Bowser by night, chosen by the night bit (GwSystem+0x10 bit 0x40)
    in two places, MasuDraw (0x80175380, the atlas cell) and mbev_MasuStop (0x80176AEC, which event). Each `extrwi`
    there branches to a cave that reads it as night for a space whose flags have a bit of a second hook word
    (spaces.BOWSER_ONLY), set by board 12's REL and cleared in its _epilog. Word and caves are in DOL section 19's
    free area (0x802FA300-0x802FA380).
  * Message bank 0x4C (after pagoda_board's 0x4B): 0 the partner choice, 1 the payout, 2-9 the board events' text,
    10-18 the Wheel of Wonder's, 19-23 the spinner's, 24-28 the events' presentation, 29-34 the Snag Bag orb's
    (pinball.h MES_*; the events are in pinball_archive's REL). English in all languages.

Outputs: main.dol, files/data/bmasu.bin (new to the build: deploy it with the rest), files/mess/messdata*.bin.
Run after pinball_archive. Idempotent. Section 19 is pagoda_board's.
Status: confirmed by the user in Dolphin (2026-11-28): the Friend space works and its picture looks good. The user
also confirmed the event animations (2026-11-29); the event text was not reported record by record. The always-Bowser space is not yet tested in the game.
"""
import struct

from tools.lib import messages, mpdata
from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.paths import DATA_ORIG, DATA_OUT, DOL, MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR
from tools.patches import apply_clone_board_patch as clone
from tools.patches import apply_pagoda_board_patch as pagoda_board
from tools.patches import apply_pagoda_peak_patch as peak

# --- DOL ----------------------------------------------------------------------------------------------
HOOK_WORD = 0x803037F0              # pinball.h PINBALL_FRIEND_HOOK
CAVE = HOOK_WORD + 4
CAVE_END = clone.BOARD_PATHS
assert peak.TABLES_END <= HOOK_WORD
SITE = 0x80175360                   # MasuDraw: lha r29, 0(r3), the party atlas cell of this kind
LHA_R29 = 0xABA30000
KIND_HATENA = 3
FRIEND_CELL = 10
LATER_CELLS = (11,)                 # koopa_hooks' Lucky space


def cave_words():
    """r31 = the space (kind at +0x30, flags at +0x14), r29 = its atlas cell. r11 and r12 are free here."""
    words = [LHA_R29,
             0xA19F0030,                                   # lhz r12, 0x30(r31)
             0x2C0C0000 | KIND_HATENA,                     # cmpwi r12, 3
             0x4082001C,                                   # bne -> back
             0x3D800000 | ((HOOK_WORD + 0x8000) >> 16),    # lis r12, HOOK_WORD@ha
             0x818C0000 | (HOOK_WORD & 0xFFFF),            # lwz r12, HOOK_WORD@l(r12)
             0x817F0014,                                   # lwz r11, 0x14(r31)
             0x7D8C5839,                                   # and. r12, r12, r11
             0x41820008,                                   # beq -> back
             0x3BA00000 | FRIEND_CELL]                     # li r29, 10
    words.append(encode_branch(CAVE + 4 * len(words), SITE + 4))
    assert CAVE + 4 * len(words) <= CAVE_END
    return words


# --- the always-Bowser space ------------------------------------------------------------------------------
BOWSER_HOOK = pagoda_board.CODE_BASE + 0x160    # 0x802FA300 (pinball.h PINBALL_BOWSER_HOOK)
DRAW_CAVE = BOWSER_HOOK + 4
STOP_CAVE = BOWSER_HOOK + 0x30
BOWSER_CAVE_END = BOWSER_HOOK + 0x80
assert pagoda_board.ORB_BOARD_CAVE + 4 * len(pagoda_board.orb_board_cave()) <= BOWSER_HOOK
assert BOWSER_CAVE_END <= pagoda_board.NEW_ORB_TABLE
DRAW_SITE = 0x80175380              # MasuDraw: the night bit, which picks a kind-6 space's cell
STOP_SITE = 0x80176AEC              # mbev_MasuStop's kind-6 case: the night bit, which picks DK or Bowser
NIGHT_BIT = 0x5400D7FE              # extrwi r0, r0, 1, 25 (r0 = GwSystem+0x10)
MASU_MATTR_GET = 0x80176FCC         # mbMasuMAttrGet(masu): the space's flags
GW_SYSTEM_TIME = 0x802832A0         # GwSystem+0x10


def load_word(register, address):
    """lis register, address@ha; lwz register, address@l(register)."""
    return [0x3C000000 | register << 21 | (address + 0x8000) >> 16,
            0x80000000 | register << 21 | register << 16 | (address & 0xFFFF)]


def draw_cave_words():
    """r0 = GwSystem+0x10, r31 = the space (flags at +0x14); r11 and r12 are free. Leaves r0 = night."""
    words = [NIGHT_BIT,
             *load_word(12, BOWSER_HOOK),
             0x817F0014,                                   # lwz r11, 0x14(r31)
             0x7D8C5839,                                   # and. r12, r12, r11
             0x41820008,                                   # beq -> back
             0x38000001]                                   # li r0, 1
    words.append(encode_branch(DRAW_CAVE + 4 * len(words), DRAW_SITE + 4))
    assert DRAW_CAVE + 4 * len(words) <= STOP_CAVE
    return words


def stop_cave_words():
    """r0 = GwSystem+0x10, r30 = the space's number. r3-r5 and r12 are free here, and so is LR (the function reloads it
    from its frame). Leaves r0 = night."""
    words = [*load_word(12, BOWSER_HOOK),
             0x2C0C0000,                                   # cmpwi r12, 0
             0x4182002C,                                   # beq -> plain (r0 still holds the byte)
             0x7FC3F378]                                   # mr r3, r30
    words.append(encode_branch(STOP_CAVE + 4 * len(words), MASU_MATTR_GET, link=True))
    words += [*load_word(12, BOWSER_HOOK),
              0x7D8C1839,                                  # and. r12, r12, r3
              0x4182000C,                                  # beq -> reload
              0x38000001]                                  # li r0, 1
    words.append(encode_branch(STOP_CAVE + 4 * len(words), STOP_SITE + 4))
    words += [0x3C600000 | (GW_SYSTEM_TIME + 0x8000) >> 16,         # reload: lis r3, GwSystem+0x10@ha
              0x88030000 | (GW_SYSTEM_TIME & 0xFFFF),               # lbz r0, GwSystem+0x10@l(r3)
              NIGHT_BIT]                                            # plain
    words.append(encode_branch(STOP_CAVE + 4 * len(words), STOP_SITE + 4))
    assert STOP_CAVE + 4 * len(words) <= BOWSER_CAVE_END
    return words


def patch_bowser(dol):
    if struct.unpack_from(">I", dol, 0x48 + 4 * pagoda_board.SECTION)[0] != pagoda_board.CODE_BASE:
        raise SystemExit("DOL section 19 is missing: run apply_pagoda_board_patch.py first")
    start = dol_offset(dol, BOWSER_HOOK)
    if bytes(dol[start:start + 4]) != bytes(4):
        raise RuntimeError(f"Section 19 at {BOWSER_HOOK:#010x} (Bowser hook word) is not zero")
    for site, cave, words, what in ((DRAW_SITE, DRAW_CAVE, draw_cave_words(), "Bowser space draw"),
                                    (STOP_SITE, STOP_CAVE, stop_cave_words(), "Bowser space landing")):
        clone.write_in_section(dol, cave, words, f"{what} cave")
        replace_bytes(dol, dol_offset(dol, site), struct.pack(">I", NIGHT_BIT),
                      struct.pack(">I", encode_branch(site, cave)), f"{what} night read")


def patch_dol():
    dol = bytearray(DOL.read_bytes())
    if struct.unpack_from(">I", dol, 0x48 + 4 * clone.BOARD_SECTION)[0] != clone.BOARD_BASE:
        raise SystemExit("DOL section 21 is missing: run apply_clone_board_patch.py first")
    if bytes(dol[dol_offset(dol, HOOK_WORD):dol_offset(dol, HOOK_WORD) + 4]) != bytes(4):
        raise RuntimeError(f"Section 21 at {HOOK_WORD:#010x} (Friend hook word) is not zero")
    words = cave_words()
    clone.write_in_section(dol, CAVE, words, "Friend space draw cave")
    replace_bytes(dol, dol_offset(dol, SITE), struct.pack(">I", LHA_R29),
                  struct.pack(">I", encode_branch(SITE, CAVE)), "MasuDraw atlas cell read")
    patch_bowser(dol)
    DOL.write_bytes(dol)
    print(f"main.dol: MasuDraw {SITE:#010x} draws flagged \"?\" spaces as atlas cell {FRIEND_CELL}; "
          f"flagged DK/Bowser spaces are Bowser by day too")


# --- space picture --------------------------------------------------------------------------------------
ATLAS = "bmasu.bin"
ATLAS_FILE = 0
DATA_OFFSET = 128                   # of the RGB5A3 data in the ANM
WIDTH, HEIGHT, CELL = 256, 192, 64
TILE_BYTES = 32                     # a 4x4 RGB5A3 tile


def amber(pixel):
    """Blue-dominant pixels (the blue space's face) turn amber, keeping their shading; the gold rim and dark outline
    stay."""
    r, g, b, a = pixel
    if b > r and b > g:
        return b, (2 * b + g) // 3, r // 2, a
    return r, g, b, a


# The icon, after MPDS's Friend space: two figures reaching to each other, white outlines. Coordinates are in cell
# pixels; the right figure mirrors the left one about x = 32.
ICON_SCALE = 4                      # drawn this much larger, then scaled down for smooth edges
OUTLINE = 2.2
HEAD = (23.0, 22.5, 6.5)            # centre x, y, radius
BODY = [(17.0, 33.0), (20.0, 30.5), (27.0, 30.5), (30.0, 33.5), (31.0, 45.0), (16.0, 45.0), (15.5, 37.0)]
ARM = [(21.0, 36.0), (26.0, 40.0), (32.0, 40.0)]
ARM_WIDTH = 2.0
ICON_FILL = (214, 112, 0, 255)
ICON_LINE = (255, 255, 255, 255)


def friend_icon():
    """The icon alone, a transparent CELL x CELL image."""
    from PIL import Image, ImageDraw, ImageFilter

    size, k = CELL * ICON_SCALE, ICON_SCALE
    shape = Image.new("L", (size, size))
    arms = Image.new("L", (size, size))
    draw, arm_draw = ImageDraw.Draw(shape), ImageDraw.Draw(arms)
    for mirror in (False, True):
        def at(x, y):
            return ((CELL - x if mirror else x) * k, y * k)

        (cx, cy), radius = at(HEAD[0], HEAD[1]), HEAD[2] * k
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=255)
        draw.polygon([at(x, y) for x, y in BODY], fill=255)
        arm_draw.line([at(x, y) for x, y in ARM], fill=255, width=round(ARM_WIDTH * k), joint="curve")
    grown = shape.filter(ImageFilter.MaxFilter(2 * round(OUTLINE * k / 2) + 1))
    icon = Image.new("RGBA", (size, size))
    for colour, mask in ((ICON_LINE, grown), (ICON_FILL, shape), (ICON_LINE, arms)):
        icon.paste(colour, mask=mask)
    return icon.resize((CELL, CELL), Image.LANCZOS)


def friend_cell(blue):
    """The Friend space from the blue space's cell."""
    from PIL import Image

    face = Image.new("RGBA", (CELL, CELL))
    face.putdata([amber(blue.getpixel((x, y))) for y in range(CELL) for x in range(CELL)])
    alpha = face.getchannel("A")
    face.alpha_composite(friend_icon())
    face.putalpha(alpha)
    return face


def cell_bytes(cell):
    """The offsets of each tile row of `cell` in the atlas data, and the bytes of one row."""
    tiles_per_row, tiles = WIDTH // 4, CELL // 4
    left, top = (cell % 4) * tiles, (cell // 4) * tiles
    return [((top + y) * tiles_per_row + left) * TILE_BYTES for y in range(tiles)], tiles * TILE_BYTES


def friend_atlas(original):
    """The vanilla atlas file with cell FRIEND_CELL painted."""
    data = original[DATA_OFFSET:DATA_OFFSET + WIDTH * HEIGHT * 2]
    sheet = mpdata.decode_rgb5a3(data, WIDTH, HEIGHT)
    blue = sheet.crop((0, 0, CELL, CELL))
    if sheet.crop((128, 128, 192, 192)).getchannel("A").getextrema() != (0, 0):
        raise RuntimeError(f"{ATLAS}: atlas cell {FRIEND_CELL} is not blank")
    encoded = mpdata.encode_rgb5a3(friend_cell(blue))
    out = bytearray(original)
    starts, length = cell_bytes(FRIEND_CELL)
    for row, start in enumerate(starts):
        out[DATA_OFFSET + start:DATA_OFFSET + start + length] = encoded[row * length:(row + 1) * length]
    return bytes(out)


def write_atlas():
    vanilla, vanilla_offsets = mpdata.read_archive(DATA_ORIG / ATLAS)
    original = bytes(mpdata.read_file(vanilla, vanilla_offsets, ATLAS_FILE))
    patched = friend_atlas(original)
    out = DATA_OUT / ATLAS
    data, offsets = mpdata.read_archive(out if out.exists() else DATA_ORIG / ATLAS)
    current = bytearray(mpdata.read_file(data, offsets, ATLAS_FILE))
    for cell in LATER_CELLS:                    # painted over this step's file by later steps, and again on a rerun
        starts, length = cell_bytes(cell)
        for start in starts:
            at = DATA_OFFSET + start
            current[at:at + length] = original[at:at + length]
    if bytes(current) not in (original, patched):
        raise RuntimeError(f"{out}: file {ATLAS_FILE} is neither vanilla nor this step's")
    data, _ = mpdata.replace_file(data, offsets, ATLAS_FILE, patched)
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"data/{ATLAS}: Friend space picture in atlas cell {FRIEND_CELL}")


# --- messages ---------------------------------------------------------------------------------------------
BANK = 0x4C                         # after pagoda_board's 0x4B
CHOICES = b"\x1e\x05" + b"\n".join(b"\x0f\x1f" + bytes([slot]) for slot in (1, 2, 3)) + b"\x1e\x08"


def friend_records():
    """0: the partner choice (the three names are inserts 0-2); 1: the payout (player, partner)."""
    ask = messages.encode("A Friend space! Choose a friend\nto share your luck with!\n\n") + CHOICES
    pay = (messages.encode("<N>") + messages.encode(" and ") + b"\x1f\x02"
           + messages.encode(" get\n5 coins each!"))
    return [messages.record("00120006", ask, b"\0"), messages.record("00150002", pay, b"\xff\0")]


def line(text):
    """A message of one or two lines. Periods and apostrophes have their own codes, so the text uses neither."""
    return messages.record(f"0015{text.count(chr(10)) + 1:04x}", messages.encode(text), b"\xff\0")


BOWSER_SAYS = (4, 7, 8, 27, 28)    # the records the REL shows with Bowser's portrait (SPEAKER_BOWSER)


def spoken(text):
    """A line said with a portrait: each line indented past it, as MP6 writes its own."""
    body = (b"\n" + messages.INDENT).join(messages.encode(part) for part in text.split("\n"))
    return messages.record("00150003", messages.INDENT + body, b"\xff\0")


def event_records():
    """2-9, the board events' text, in the order of pinball.h MES_FLIPPER to MES_STAR_REWARD. 2 is no longer shown
    (the DS flipper says nothing); it keeps its place so the records after it keep their numbers."""
    return [
        line("The flippers send you flying!\nA bumper pays 10 coins!"),
        line("Turn the cannon the way\nyou want to fly!"),
        spoken("Time for you to plunge\ninto the Bowser Zone!"),
        line("What a lucky break!\nYou landed in the Star Zone!"),
        line("Oh, no! You are in\nthe Bowser Zone!"),
        spoken("Bwahaha! Get a load of this!"),
        spoken("You have nothing, so you\ncannot challenge Bowser!"),
        line("Have <N>!"),
    ]


A_BUTTON, ARROWS = b"\x0e\x03", b"\x0e\x01"      # button pictures


def help_line(body):
    """A help window (it stays up while the player acts)."""
    return messages.record("00150002", body, b"\0")


def wheel_records():
    """10-18, the Wheel of Wonder, in the order of pinball.h MES_WHEEL_INTRO to MES_WHEEL_WIN5."""
    def choose(question, change):
        return help_line(messages.encode(f"{question}\n") + ARROWS + messages.encode(f" {change}  ") + A_BUTTON
                         + messages.encode(" OK"))

    return [
        line("Welcome to the Wheel of Wonder!"),
        line("Sorry, you need coins\nto spin the wheel!"),
        help_line(A_BUTTON + messages.encode(" OK")),   # under the wager box (bet.c)
        choose("Which section?", "Choose"),
        line("OK, spin that wheel!"),
        help_line(A_BUTTON + messages.encode(" Hit")),
        line("Hey! <N> coins!"),
        line("Wow! <N> coins!"),
        line("Incredible! <N> coins!"),
    ]


def spinner_records():
    """19-23, the spinner, in the order of pinball.h MES_SPINNER_INTRO to MES_SPINNER_AMAZING."""
    return [
        line("Stop the spinner!\nSee if you are a winner!"),
        help_line(A_BUTTON + messages.encode(" Stop")),
        line("Too bad!\nBetter luck next time!"),
        line("Great!\nYou got <N> coins!"),
        line("Amazing!\nYou got <N> coins!"),
    ]


def presentation_records():
    """24-28, added with the events' animations, in the order of pinball.h MES_CANNON_HELP to MES_FLAME_NAME."""
    return [
        help_line(ARROWS + messages.encode(" Turn  ") + A_BUTTON + messages.encode(" Fire")),
        line("You made it to the Star Zone!\nGood job!"),
        line("Here is a reward for\ncoming so far!"),
        spoken("Bwahaha!"),
        spoken("That is my most dreaded attack,\nthe Zero Flame!"),
    ]


# The Snag Bag orb (apply_pinball_snagbag_patch.py, snagbag.c)
SNAG_NAME, SNAG_DESC, SNAG_NOBODY, SNAG_CHOOSE = 29, 30, 31, 32     # SNAG_CHOOSE + n - 1 offers n rivals


def snag_records():
    """29-34: the orb's name and description, the refusal when no rival holds an orb, and the rival choice with one,
    two and three names (inserts 0 on)."""
    name = messages.encode("Snag Bag")
    description = (b"\x1e\x05" + messages.encode("Snag Bag Orb") + b"\x1e\x08" + messages.encode(" ") + b"\x1e\x06"
                   + messages.encode("]Use on yourself^") + b"\x1e\x08\n" + messages.encode("Steal an Orb from a rival!"))

    def choose(count):
        names = b"\n".join(b"\x0f\x1f" + bytes([slot]) for slot in range(1, count + 1))
        return messages.record(f"0012{count + 2:04x}",
                               messages.encode("Snag an Orb from whom?\n\n") + b"\x1e\x05" + names + b"\x1e\x08", b"\0")

    return [messages.record("00070001", name, b"\0"),                 # as every MP6 orb name
            messages.record("00150003", description, b"\0"),
            line("Your rivals have no Orbs,\nso you cannot use\nthe Snag Bag now!"),
            choose(1), choose(2), choose(3)]


def event_text():
    """0-28, the bank before the Snag Bag's records."""
    return friend_records() + event_records() + wheel_records() + spinner_records() + presentation_records()


def records():
    return event_text() + snag_records()


def previous_records():
    """The bank as it was before Bowser's lines were indented past his portrait, so a re-run can replace it."""
    old = event_text()
    for index in BOWSER_SAYS:
        text = old[index][4:].split(b"\xff")[0]
        text = text.replace(messages.INDENT, b"")
        lines = len(text.split(b"\n"))
        old[index] = messages.record(f"0015{lines:04x}", text, b"\xff\0")
    return old


def write_messages():
    for name in MESS_NAMES:
        out = MESS_OUTPUT_DIR / name
        source = out if out.exists() else MESS_SOURCE_DIR / name
        data = messages.set_bank(source.read_bytes(), BANK, records(), f"pinball_friend {name}",
                                 known=[previous_records(), event_text()])
        MESS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"mess/messdata*.bin: board 12's text as bank {BANK:#x}")


def main():
    if not DOL.exists():
        raise SystemExit(f"{DOL} is missing: build the DOL first")
    patch_dol()
    write_atlas()
    write_messages()


if __name__ == "__main__":
    main()
