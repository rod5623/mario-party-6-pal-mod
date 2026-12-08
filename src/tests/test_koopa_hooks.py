"""Board 13's DOL hooks (apply_koopa_hooks_patch): the section's place, the landing cave and koopa.h's hook word."""
import re
import struct

from tools.koopa import text
from tools.lib.dol import encode_branch
from tools.lib.paths import ROOT
from tools.patches import apply_clone_board_patch as clone
from tools.patches import apply_koopa_hooks_patch as hooks
from tools.patches import apply_pinball_friend_patch as friend

HEADER = (ROOT / "src" / "REL" / "w09Dll" / "koopa.h").read_text(encoding="utf-8")


def test_the_section_follows_section_21_in_the_last_text_slot():
    assert hooks.CODE_BASE == clone.BOARD_END == 0x803039A0
    assert hooks.SECTION == 6


def test_header_hook_word_matches_the_patch():
    found = re.search(r"#define KOOPA_LANDING_HOOK \(\*\(void \*\*\)(0x[0-9A-F]+)\)", HEADER)
    assert int(found[1], 0) == hooks.LANDING_HOOK


def test_the_cave_calls_the_hook_or_runs_the_original_instruction():
    words = hooks.landing_cave()
    cave = hooks.LANDING_CAVE
    beq = words.index(0x41820018)
    plain = beq + 0x18 // 4
    assert words[plain] == hooks.LANDING_WORD
    assert words[plain + 1] == encode_branch(cave + 4 * (plain + 1), hooks.LANDING_SITE + 4)
    assert words[plain - 1] == encode_branch(cave + 4 * (plain - 1), hooks.CASE_END)
    assert hooks.BCTRL in words[:plain]
    assert cave + 4 * len(words) <= hooks.CODE_END


def test_the_lucky_cave_draws_cell_11_and_ends_with_the_replaced_compare():
    found = re.search(r"#define KOOPA_LUCKY_HOOK \(\*\(u32 \*\)(0x[0-9A-F]+)\)", HEADER)
    assert int(found[1], 0) == hooks.LUCKY_HOOK
    words = hooks.lucky_cave()
    compare = len(words) - 2
    assert words[compare] == hooks.LUCKY_WORD
    assert words[compare + 1] == encode_branch(hooks.LUCKY_CAVE + 4 * (compare + 1), hooks.LUCKY_SITE + 4)
    assert 2 + words[2] % 0x10000 // 4 == compare and 7 + words[7] % 0x10000 // 4 == compare
    assert hooks.LUCKY_SITE == friend.SITE + 4 and hooks.LUCKY_CELL in friend.LATER_CELLS
    assert hooks.LANDING_CAVE + 4 * len(hooks.landing_cave()) <= hooks.LUCKY_HOOK


def test_painting_the_lucky_cell_leaves_the_rest_of_the_atlas():
    atlas = bytes(friend.DATA_OFFSET + friend.WIDTH * friend.HEIGHT * 2)
    size = len(hooks.cell_data(atlas))
    painted = hooks.with_cell(atlas, bytes([128]) * size)
    assert hooks.cell_data(painted) == bytes([128]) * size == bytes(c for c in painted if c)
    assert hooks.with_cell(painted, hooks.cell_data(atlas)) == atlas


def test_the_site_is_before_pinball_friends_in_the_same_case():
    assert hooks.LANDING_SITE < friend.STOP_SITE < hooks.CASE_END


def test_the_patch_adds_the_section_and_is_idempotent():
    dol = bytearray(0x100)
    # a text section 1 that holds the sites, and the arena clamp of mgtable_move
    text_start, text_base = 0x100, 0x80175000
    dol += bytearray(0x2000)
    struct.pack_into(">I", dol, 4, text_start)
    struct.pack_into(">I", dol, 0x48 + 4, text_base)
    struct.pack_into(">I", dol, 0x90 + 4, 0x2000)
    struct.pack_into(">I", dol, text_start + hooks.LANDING_SITE - text_base, hooks.LANDING_WORD)
    struct.pack_into(">I", dol, text_start + hooks.LUCKY_SITE - text_base, hooks.LUCKY_WORD)
    clamp, clamp_at = clone.mg.ARENA_CAVE, len(dol)
    struct.pack_into(">I", dol, 8, clamp_at)
    struct.pack_into(">I", dol, 0x48 + 8, clamp)
    struct.pack_into(">I", dol, 0x90 + 8, 0x20)
    dol += struct.pack(">2I", 0x3C008030, 0x600031A0) + bytes(0x18)
    hooks.patch_dol(dol)
    once = bytes(dol)
    hooks.patch_dol(dol)
    assert bytes(dol) == once
    assert struct.unpack_from(">I", dol, 0x48 + 4 * hooks.SECTION)[0] == hooks.CODE_BASE
    site = text_start + hooks.LANDING_SITE - text_base
    assert struct.unpack_from(">I", dol, site)[0] == encode_branch(hooks.LANDING_SITE, hooks.LANDING_CAVE)
    hi, low = struct.unpack_from(">2I", dol, clamp_at)
    assert ((hi & 0xFFFF) << 16 | (low & 0xFFFF)) == hooks.CODE_END


def test_the_dk_and_bowser_lines_are_indented_for_their_portraits():
    for record in (53, 54, 57, 60, 61, 62, 63, 64, 67, 68):
        assert record in text.PORTRAIT
    assert not set(text.DROPPED) & text.PORTRAIT
    assert text.PHASE5_PORTRAIT < text.PORTRAIT
