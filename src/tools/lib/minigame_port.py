"""Install minigames ported from another Mario Party, running their own code (the source's REL, translated).

A port step describes each batch as a Source (its disc, game list, engine maps, tables and text banks) and calls
run(sources). apply_mp7_minigames_patch.py documents what is written, with every address; this module is its
game-agnostic part (docs/porting-minigames.md, section 3).

Games are numbered by their position across all sources, in order: game k is table entry FIRST_ENTRY + k,
overlay FIRST_OVERLAY + k, data dir FIRST_DIR + k, name record NAME_RECORDS + k, instruction pages INST_RECORDS +
3k.., instpic.bin file INSTPIC_FILES + k. Music tracks follow in order of first use, appended character files
too. Source ids that can overlap between sources (tracks, sounds) are kept per source.

Each source has its own code region (Source.code_base..code_end, laid out by region()): its sound shim and
lookups, guard thunks, shim code, a zero word and its sound table, so source ids that overlap stay apart. MP7's
is in section 20 (CODE..CODE_END), MP5's in section 15's free head.
"""
import collections
import functools
import re
import struct
from dataclasses import dataclass
from types import ModuleType, SimpleNamespace
from typing import Callable

from tools.audio import msm_groups, pdt
from tools.lib import battle_thumbnails, extra_boards, messages, mpdata
from tools.lib.dol import dol_offset, encode_branch
from tools.lib.minigames import (
    CAVE_BASE, DATA_DIR_TABLE, ENTRY_SIZE, MG_ROWS, NEW_BASE, OVERLAY_SLOTS, OVERLAY_TABLE, SOUND_GROUPS,
    SOUND_GROUPS_END, STRING_POOL, STRING_POOL_END, TABLES_CAVES, TABLES_END, table_moved,
)
from tools.lib.paths import (
    BUILD, DATA_ORIG, DATA_OUT, DOL, MESS_NAMES, MESS_OUTPUT_DIR, MESS_SOURCE_DIR, ORIG, REL_DIR, ROOT,
)
from tools.lib.ppc import (
    BLR, LHA, LHZ, LWZ, STH, STW, Asm, ha, i_add, i_addi, i_cmplwi, i_cmpw, i_cmpwi, i_extsh, i_li, i_lis, i_lwzx,
    i_mem, i_mr, i_rlwinm, i_slwi, i_x, lo,
)
from tools.lib.rel import R_DOLPHIN_NOP
from tools.mp7port import translate as tr
from tools.patches import apply_battle_thumbs_patch as battle_thumbs
from tools.patches import apply_mg_capacity_patch as capacity

MG_TYPE_BATTLE = 3
FIRST_OVERLAY = 131             # after the vanilla 131 (mg_capacity)
FIRST_DIR = 262                 # after pagoda_board's 261
FIRST_ENTRY = 89                # after closecall's 88
FIRST_TRACK = 112               # after pagoda_peak's 111
NAME_BANK, NAME_RECORDS = 5, 83         # vanilla 82 + closecall's
INST_BANK, INST_RECORDS = 65, 482       # vanilla 479 + closecall's 3
PAGES = 3                       # instruction, control and help records per game (MP6 pages 0, 1, 3)
INSTPIC_FILES = 128             # vanilla 127 + closecall's
INSTPIC_DIR = 48 << 16
CHARS = ("mario", "luigi", "peach", "yoshi", "wario", "daisy", "waluigi", "kinopio", "teresa", "minikoopa", "kinopiko")
CHAR_FILES = 220                # files in every vanilla <char>.bin (MP6 dir 0x96)
MP6_MARIO, MP6_MARIOMOT = 0x96, 0x9B
NAME_HEADER, INST_HEADER = (0x0C, 1), (0x12, 4)

# A source's code region (region()), from its base: one 3-word sound shim entry per engine.SOUND_PLAY function,
# then one lookup per id register; guard thunks (GUARD_SIZE each); the source's shim code (Source.shims); a word
# that stays 0; the sound table (u16 source id, s16 MP6 id pairs) up to the region's end.
FX_ENTRIES = 12                 # MP7 uses 9; with the two lookups the shim part holds 14
GUARD_SIZE = 0x20
GUARDS_AT, SHIM_CODE_AT, FX_TABLE_AT = 0x180, 0x380, 0x400
CODE = TABLES_CAVES + 0x100     # MP7's region in section 20 (mg_capacity's caves end at +0x100)
CODE_END = CODE + 0x700         # 191 pairs
FX_SHIM = CODE
FX_COMMON = CODE + 0xC * FX_ENTRIES
GUARDS = CODE + GUARDS_AT       # 16 thunks
SHIM_CODE = CODE + SHIM_CODE_AT
FX_TABLE = CODE + FX_TABLE_AT
ZERO_HALFWORD = FX_TABLE - 4    # (engine.DATA points MP7's Free Play length choice here)
SECTION15_PORTS = CAVE_BASE     # section 15's free head (0x2F00 bytes; the table moved to section 20)
SECTION15_PORTS_END = CAVE_BASE + 0x2F00

FN_OSREPORT = 0x8009A660
EMPTY_STRING = 0x802DD138       # "" (what vanilla entries point their unused movie slots at)
PDT_OUT = BUILD / "files" / "sound" / "MP6_Str.pdt"
MOVIE_OUT = BUILD / "files" / "movie"
MSM_ORIG = ORIG / "files" / "sound" / "MP6_SND.msm"
MSM_OUT = BUILD / "files" / "sound" / "MP6_SND.msm"
# HuAudDllSndGrpSet (0x800413B4) walks sndGrpTable (0x8022B810, full) for the overlay; at its end it takes MP6's
# m601 group (`li r29, 0x21`). That instruction branches to SOUND_HOOK, which first looks the overlay up in
# SOUND_GROUPS (same 0x14-byte rows) and, if it's there, points r31 at that row and loads its group.
SND_NOT_FOUND = 0x80041414
SND_FOUND = 0x80041424          # after the table walk: r29 = group, r31 = the row
LI_R29_MG601 = 0x3BA00021
SOUND_HOOK = CAVE_BASE + 0x3000  # section 15, free since battle_thumbs' table moved (0x78 bytes)
SOUND_HOOK_END = CAVE_BASE + 0x3078
SND_ROW = 0x14
# Bank swap (Source.swap_sounds): a swap game's group has no bank row of its own. Its row's 0x20 bytes are in SWAP_TABLE
# ({u16 overlay, u16 bank, 0x20-byte bank entry}, overlay 0xFFFF ends it). A swap game has no SOUND_GROUPS row either
# (that table has 21 rows): when the overlay isn't in SOUND_GROUPS, the hook calls SWAP_CODE, which looks it up in
# SWAP_TABLE and, if it is there, copies its entry over the shared bank's row in the msm library's bank table (read
# on every group load), sets sndGroupBak (the last group HuAudSndGrpSetSet loaded; it skips a reload of the same
# number) to -1, and points r31 at SWAP_TEMPLATE (the sndGrpTable fields SND_FOUND reads: +4 aux group -1, +8/+0xC
# 0, +0x10/+0x11 -1, as every port's row had) with r29 = the bank.
MSM_STATE = 0x802D3938          # the msm library's state; +0x3EC points to its bank table
MSM_BANK_TABLE = 0x3EC
SND_GROUP_BAK_R13 = -0x7258
SWAP_CODE = SECTION15_PORTS_END - 0x700         # section 15's free head, after the MP5 region (0x1000)
SWAP_ROW = 0x24
SWAP_TEMPLATE = SWAP_CODE + 0xA0                # one 0x14-byte sndGrpTable row
SWAP_TABLE = SWAP_CODE + 0xC0
SWAP_END = SECTION15_PORTS_END
# MP6 banks nothing loads (no sndGrpTable row, no direct load in the DOL or any vanilla REL, not in the msm's
# startup list; their few sounds are never heard): the copied groups take these numbers first, then 115 on, so the
# archive stays within msm_groups.MAX_BANKS (the msm library breaks on group numbers and counts above 127).
FREE_BANKS = (10, 11, 30, 31, 32)
# An earlier version turned this `extsb r0, r0` (the base-group loader's signed bank-count check) into a nop to
# allow 131 banks; other signed uses broke anyway. It is restored.
MSM_COUNT_EXTSB = 0x8013FA20
EXTSB_R0, NOP = 0x7C000774, 0x60000000
# CharMotionCreate (0x8005B744) records a motion's mariomot.bin number in motNoTbl, which UpdateCharAnim plays
# engine sounds by (the win voice, the dizzy birds, steps); a motion from the model archive <char>.bin gets -1
# (`li r4, -1` here, then `sthx r4`). That instruction branches to MOTION_HOOK: in a port's overlay, a model-archive
# file listed in its table (motion_tags) gets the listed number instead, and r28 (the data number, read next by
# the inlined MotionParticleInit) the same, so the motion's particle effects are made as for MP6's own motion.
MOTION_SITE = 0x8005B928
MOTION_SITE_NEXT = 0x8005B92C
LI_R4_NONE = 0x3880FFFF
OMCUROVL_R13 = -0x72CC          # omcurovl (0x802DDB34), lwz'd off r13 by CharWinVoicePlay and others
CHARA_COUNT = 14                # r30: the character whose model dir matched (CharDataDirTbl rows; 14 = none)
MOTION_HOOK = SECTION15_PORTS + 0x2000  # section 15's free head, before SWAP_CODE: the hook, then its table
MOTION_HOOK_END = SECTION15_PORTS + 0x2800
OLD_MOTION_HOOK = STRING_POOL_END - 0x100   # where it was (the string pool's last 0x100 bytes, 30 tags at most)
# Each source's GWRecord shim (record_shim, Source.record_shim): section 15, after the MP5 region, before the
# motion hook, 0x100 bytes per source.
RECORD_SHIMS, RECORD_SHIMS_END, RECORD_SHIM_SIZE = SECTION15_PORTS + 0x1E00, SECTION15_PORTS + 0x2000, 0x100
FN_CHECK_FLAG = 0x8006A7B0      # MP6 _CheckFlag
FLAG_PRACTICE = 0x1000F         # MP6's practice flag: GWRecordSet writes nothing while it is set
STWX = 151
MP6_DIR_TABLE, MP6_DIR_COUNT = 0x8021BEF0, 261
DATA_SECTIONS = (4, 5)          # .rodata, .data


@dataclass(eq=False)
class Source:
    """One batch of ported games and what the step needs to know about its game (compared by identity)."""
    name: str                   # "MP7"
    tag: str                    # "mp7": the log formats ("mp7 sfx <id>")
    read: Callable[[str], bytes]    # disc file reader ("files/...", "sys/main.dol")
    games: tuple                # Game entries (tools.mp7port.games.Game fields)
    engine: ModuleType          # VERIFIED, DATA, CODE_POINTERS, FLAGS, SOUND_PLAY, ... (tools/mp7port/engine.py)
    calls: ModuleType           # EXACT: matched calls
    shims: Callable             # shims(engine, address) -> (code, {source address: shim address}) at SHIM_CODE
    table: int                  # the source's MgDataTbl
    entry_size: int
    flag_of: Callable[[bytes], int]     # a source table entry's flag word, in MP6's meanings
    dol_sections: int
    dir_table: int              # the source's data dir table (8 per dir) and its length
    dir_count: int
    char_dirs: dict             # source dir -> MP6 dir: the player's own character files (mario.bin, mariomot.bin)
    name_bank: int              # minigame names (record = table index)
    inst_bank: int
    bank_records: Callable      # (message file bytes, bank) -> records
    msm: str                    # "files/sound/MP7_SND.msm"
    pdt: str                    # "files/sound/MP7_Str.pdt"
    char_voices: tuple          # ((source Mario id, MP6 Mario id, count), ...): character sound blocks whose ids
                                # map by a shift (MP6's CharFXPlay* turn a Mario id into the character's own)
    movie: Callable = None      # game -> disc path of its preview (default files/movie/<key>.thp)
    characters: tuple = ()      # the MP6 characters (CHARS names) the source has, if not all (MP5: no
                                # kinopiko, Toadette)
    stand_ins: dict = None      # missing character -> the source character whose motion it takes when no MP6
                                # motion matches (MP5: Toadette takes Toad's)
    code_base: int = CODE       # the source's code region (region())
    code_end: int = CODE_END
    char_aliases: dict = None   # source dir -> char_dirs dir: another character's own files (MP5's per-character
                                # tables list daisymot.bin, luigimot.bin... with Mario's file numbers): each number
                                # maps to what the canonical dir's number does, and MP6's engine picks the character
    swap_sounds: bool = False   # its sound groups share one bank, re-pointed before each game's group loads
                                # (the first game's group is the real bank; write_sounds, swap_routine)
    record_shim: int = None     # where its GWRecordSet/Get shim goes (record_shim(); RECORD_SHIMS..RECORD_SHIMS_END)

    def __post_init__(self):
        self.stand_ins = self.stand_ins or {}
        self.char_aliases = self.char_aliases or {}


def region(src):
    """The addresses of a source's code region."""
    b = src.code_base
    guards = b + GUARDS_AT
    return SimpleNamespace(fx_shim=b, fx_common=b + 0xC * FX_ENTRIES, guards=guards,
                           shim_code=b + SHIM_CODE_AT if getattr(src.engine, "GUARDED", True) else guards,
                           # (a source without guard thunks gives their room to the shims)
                           zero=b + FX_TABLE_AT - 4, fx_table=b + FX_TABLE_AT,
                           end=src.code_end)


def ports(sources):
    """[(k, source, game)] for every game, numbered across the sources in order."""
    out = []
    for src in sources:
        out += [(len(out) + i, src, g) for i, g in enumerate(src.games)]
    return out


# --- REL ------------------------------------------------------------------------------------------
def call_map(src):
    """Source -> MP6 call targets: exact matches, the hand-checked ones, the runtime entries, the source's guard
    thunks, sound shim entries and shims (its region)."""
    r = region(src)
    out = dict(src.calls.EXACT)
    out.update(getattr(src.engine, "RUNTIME", {}))         # runtime entry points mapped by an offset
    out.update({source_addr: mp6 for source_addr, (mp6, _) in src.engine.VERIFIED.items()})
    for i, target in enumerate(sorted(src.engine.GUARDED)):
        out[target] = r.guards + GUARD_SIZE * i
    for i, target in enumerate(sorted(src.engine.SOUND_PLAY)):
        out[target] = r.fx_shim + 0xC * i
    out.update({k: v for k, v in src.shims(src.engine, r.shim_code)[1].items()
                if k not in getattr(src.engine, "GAME_SHIMS", ())})
    out.update(record_shim(src)[1])     # also over an exact match: MP6's GWRecord array is its own games'
    return out


def game_call_map(src, game, cm):
    """`cm` plus the shims only this game's calls go to (Game.shim_calls, a subset of engine.GAME_SHIMS: a shim that
    would change the other games' behaviour)."""
    if not set(game.shim_calls) <= set(getattr(src.engine, "GAME_SHIMS", ())):
        raise RuntimeError(f"{game.key}: shim_calls {game.shim_calls} aren't in engine.GAME_SHIMS")
    where = src.shims(src.engine, region(src).shim_code)[1]
    return {**cm, **{a: where[a] for a in game.shim_calls}}


def check_calls(src, game, rel, cm):
    """Every music call has its `li r3, track` in game.music; no sound player is reached around the shim; every
    engine.ARG_CHECKS argument is an `li` without the bits MP6 lacks."""
    engine = src.engine
    wrapped = check_music_wrappers(src, game, rel) | check_music_indirect(src, game, rel)
    unused = check_unused_code(game, rel)
    for function in engine.MUSIC_PLAY:
        for site in tr.call_sites(rel, function):
            if site - 4 not in game.music and site not in wrapped and not unused(site):
                raise RuntimeError(f"{game.rel}: music call at .text {site:#x} without a games.Game.music entry")
    for _, _, off, kind, addend in tr.module0(rel):
        if kind == tr.R_PPC_REL24 and cm.get(addend) in engine.MP6_SOUND_PLAYERS:
            raise RuntimeError(f"{game.rel} .text {off:#x}: {addend:#010x} plays a sound but isn't in "
                               "engine.SOUND_PLAY")
    for function, (reg, mask, expected) in engine.ARG_CHECKS.items():
        for site in tr.call_sites(rel, function):
            value = li_before(rel, site, reg)
            if value is None or value & mask != expected:
                raise RuntimeError(f"{game.rel} .text {site:#x}: argument r{reg} of {function:#010x} is "
                                   f"{'not an li' if value is None else hex(value)} (needs value & {mask:#x} == "
                                   f"{expected:#x})")


def check_music_wrappers(src, game, rel):
    """The music calls inside game.music_wrappers. Each wrapper must be engine.MUSIC_WRAPPER followed by a call to
    a music player; it may only be reached by `bl`s whose `li r3, track` is in game.music (no tail call, no pointer
    to it)."""
    engine = src.engine
    music_calls = {site for function in engine.MUSIC_PLAY for site in tr.call_sites(rel, function)}
    wrapped = set()
    for start in game.music_wrappers:
        words = tuple(tr.word_at(rel, 1, start + 4 * i) for i in range(len(engine.MUSIC_WRAPPER)))
        if words != engine.MUSIC_WRAPPER or start + engine.MUSIC_WRAPPER_CALL not in music_calls:
            raise RuntimeError(f"{game.rel} .text {start:#x}: not a music wrapper")
        wrapped.add(start + engine.MUSIC_WRAPPER_CALL)
        if tr.self_pointers(rel, 1, start):
            raise RuntimeError(f"{game.rel}: music wrapper .text {start:#x} is used by address")
        for site, is_call in tr.local_branches(rel, start):
            if not is_call or site - 4 not in game.music:
                raise RuntimeError(f"{game.rel}: {'call' if is_call else 'branch'} to music wrapper .text "
                                   f"{start:#x} at {site:#x} without a games.Game.music entry")
    return wrapped


def check_music_indirect(src, game, rel):
    """The music calls of game.music_indirect: `extsh r3, rN` just before the call, and each listed `li rN, track`
    in game.music."""
    music_calls = {site for function in src.engine.MUSIC_PLAY for site in tr.call_sites(rel, function)}
    for site, lis in game.music_indirect.items():
        extsh = tr.word_at(rel, 1, site - 4)
        reg = (extsh >> 21) & 31
        if site not in music_calls or extsh & 0xFC1FFFFF != 0x7C030734:      # extsh r3, rN
            raise RuntimeError(f"{game.rel} .text {site:#x}: not a music call after extsh r3, rN")
        for offset in lis:
            w = tr.word_at(rel, 1, offset)
            if offset not in game.music or w & 0xFFFF0000 != 0x38000000 | reg << 21:
                raise RuntimeError(f"{game.rel} .text {offset:#x}: not an `li r{reg}, track` listed in music")
    return set(game.music_indirect)


def check_unused_code(game, rel):
    """A test for "inside game.unused_code", after checking that no branch from outside a range and no pointer
    reaches into it."""
    for start, end in game.unused_code:
        outside = [site for site, _ in tr.local_branches(rel, start, end) if not start <= site < end]
        if outside or tr.self_pointers(rel, 1, start, end):
            raise RuntimeError(f"{game.rel}: .text {start:#x}-{end:#x} is reached (branches {outside})")
    return lambda site: any(start <= site < end for start, end in game.unused_code)


def li_before(rel, site, reg, window=6):
    """The immediate of an `li reg, n` in the `window` words before .text `site`, or None. Conservative: any other
    instruction between them that names reg in its rD/rS or rA field (a write, or a read that could be part of
    one, such as `mr reg, rX` = `or reg, rX, rX`) gives None, so the call needs checking by hand."""
    for offset in range(site - 4, max(site - 4 * window, 0) - 4, -4):
        w = tr.word_at(rel, 1, offset)
        if w >> 26 == 14 and (w >> 21) & 31 == reg and (w >> 16) & 31 == 0:
            return w & 0xFFFF
        if w >> 26 not in (16, 18, 19) and reg in ((w >> 21) & 31, (w >> 16) & 31):
            return None
    return None


def flag_edits(src, game, rel):
    out = []
    for function in src.engine.FLAG_FUNCTIONS:
        for site in tr.call_sites(rel, function):
            lis, addi = tr.word_at(rel, 1, site - 8), tr.word_at(rel, 1, site - 4)
            flag = (lis & 0xFFFF) << 16 | (addi & 0xFFFF)
            if lis >> 16 != 0x3C60 or addi >> 16 != 0x3863 or flag not in src.engine.FLAGS:
                raise RuntimeError(f"{game.rel} .text {site:#x}: flag check not understood ({lis:08x} {addi:08x})")
            new = src.engine.FLAGS[flag]
            out += [tr.Edit(1, site - 8, lis, 0x3C600000 | new >> 16, "flag id"),
                    tr.Edit(1, site - 4, addi, 0x38630000 | (new & 0xFFFF), "flag id")]
    return out


def file0_standin(src, d, f, new):
    """A lone `lis` (and a compare that must agree with it) can't name an appended file: file 0 of an
    engine.FILE0_STANDINS dir uses the MP6 dir's own file 0 instead."""
    if f == 0 and new & 0xFFFF and d in src.engine.FILE0_STANDINS:
        return src.engine.FILE0_STANDINS[d] << 16
    return new


def edits(src, game, rel, numbers, tracks):
    """translate.Edit list for one game (each word checked against its source value). numbers: resolve_numbers()
    (this source's), tracks: {source track: MP6 track} (this source's). A game that compares a number with file 0
    of a FILE0_STANDINS dir gets the stand-in at every site of it (its lone `lis`, compares and table words must
    agree); a game that only loads it may mix the two."""
    out = []
    sites = data_number_sites(src, game, rel)
    compared = {d for kind, _, _, d, f in sites if kind == "cmp" and f == 0}

    def number(d, f):
        return file0_standin(src, d, f, numbers[d << 16 | f]) if d in compared else numbers[d << 16 | f]
    loops = dict(game.loop_sites)
    for site in sites:
        kind, section, offset, d, f = site
        if kind == "loop":      # addis rD, rI, dir; addi rD, rD, file: the MP6 files must follow on in one dir
            addi = tr.word_at(rel, 1, offset + 4)
            if f != addi & 0xFFFF:
                continue        # the loop's other files: checked with the first
            new = [number(d, f + k) for k in range(loops[offset])]
            if new != list(range(new[0], new[0] + len(new))):
                raise RuntimeError(f"{game.rel} .text {offset:#x}: the loop's {len(new)} files map to "
                                   f"{[hex(n) for n in new]}, not consecutive files of one dir")
            lis = tr.word_at(rel, 1, offset)
            out += [tr.Edit(1, offset, lis, (lis & 0xFFFF0000) | new[0] >> 16, "data number loop dir"),
                    tr.Edit(1, offset + 4, addi, (addi & 0xFFFF0000) | (new[0] & 0xFFFF), "data number loop file")]
            continue
        if kind == "word":
            out.append(tr.Edit(section, offset, d << 16 | f, number(d, f), "data number"))
            continue
        lis = tr.word_at(rel, 1, offset)
        if kind == "cmp":       # addis rD, rA, -dir; cmplwi rD, file: both halves of the MP6 number
            new = file0_standin(src, d, f, numbers[d << 16 | f])
            cmp = tr.word_at(rel, 1, offset + 4)
            out += [tr.Edit(1, offset, lis, (lis & 0xFFFF0000) | (-(new >> 16) & 0xFFFF), "data number compare dir"),
                    tr.Edit(1, offset + 4, cmp, (cmp & 0xFFFF0000) | (new & 0xFFFF), "data number compare file")]
            continue
        if kind == "dir":       # the file number is in a register: only the game's own archive (same files)
            out.append(tr.Edit(1, offset, lis, (lis & 0xFFFF0000) | (numbers[d << 16] >> 16), "archive dir"))
            continue
        new = number(d, f)
        if kind == "lis0":      # no addi to change: the MP6 number must be a file 0 too
            new = file0_standin(src, d, f, new)
            if new & 0xFFFF:
                raise RuntimeError(f"{game.rel} .text {offset:#x}: lis of file 0 maps to {new:#x}, not a file 0")
            out.append(tr.Edit(1, offset, lis, (lis & 0xFFFF0000) | new >> 16, "data number dir (file 0)"))
            continue
        addi = tr.word_at(rel, 1, offset + 4)
        out += [tr.Edit(1, offset, lis, (lis & 0xFFFF0000) | new >> 16, "data number dir"),
                tr.Edit(1, offset + 4, addi, (addi & 0xFFFF0000) | (new & 0xFFFF), "data number file")]
    for offset, track in game.music.items():
        li = tr.word_at(rel, 1, offset)
        if li & 0xFC1FFFFF != 0x38000000 | track:                          # li rN, track
            raise RuntimeError(f"{game.rel} .text {offset:#x}: {li:08x} is not an li of track {track:#x}")
        out.append(tr.Edit(1, offset, li, (li & 0xFFFF0000) | tracks[track], "music track"))
    out += flag_edits(src, game, rel)
    out += record_edits(src, game, rel)
    out += field_edits(src, game, rel)
    out += [tr.Edit(section, offset, old, new, why) for section, offset, old, new, why in game.words]
    return out


def record_edits(src, game, rel):
    """translate.record_rewrite for each engine.RECORDS entry, checked against game.record_sites."""
    out, listing = [], []
    for record in getattr(src.engine, "RECORDS", ()):
        e, lines = tr.record_rewrite(rel, record, game.record_owners, game.record_skip)
        out += e
        listing += [f"{record.name}: {line}" for line in lines]
    if len(out) != game.record_sites:
        raise RuntimeError(f"{game.rel}: {len(out)} record edits, games.py expects {game.record_sites}:\n  "
                           + "\n  ".join(listing))
    return out


def field_edits(src, game, rel):
    """translate.field_rewrite for each engine.FIELDS entry, checked against game.field_sites."""
    out, listing = [], []
    for fields in getattr(src.engine, "FIELDS", ()):
        if not any(tr.call_sites(rel, creator) for creator in fields.creators):
            continue
        e, lines = tr.field_rewrite(rel, fields, game.not_fields, game.field_loads, game.field_args)
        out += e
        listing += [f"{fields.name}: {line}" for line in lines]
    if len(out) != game.field_sites:
        raise RuntimeError(f"{game.rel}: {len(out)} field edits, games.py expects {game.field_sites}:\n  "
                           + "\n  ".join(listing))
    return out


def write_rels(sources, numbers, tracks):
    REL_DIR.mkdir(parents=True, exist_ok=True)
    for src in sources:
        cm = call_map(src)
        for game in src.games:
            rel = src.read(f"files/dll/{game.rel}.rel")
            gm = game_call_map(src, game, cm)
            check_calls(src, game, rel, gm)
            out = tr.translate(rel, gm, src.engine.DATA, src.engine.CODE_POINTERS,
                               edits(src, game, rel, numbers[src], tracks[src]),
                               getattr(src.engine, "ARRAYS", ()))
            check_targets(src, game, out)
            (REL_DIR / f"{game.key}dll.rel").write_bytes(out)
            print(f"dll/{game.key}dll.rel: {len(tr.module0(rel))} engine relocations re-pointed")


@functools.cache
def mp6_function_starts():
    """MP6 functions, and the runtime's register save/restore entry points (labels inside __save_gpr etc.)."""
    starts = set()
    for line in open(ROOT / "config" / "GP6P01" / "symbols.txt", encoding="utf-8"):
        m = re.match(r"(\S+) = \.(?:init|text):0x([0-9A-F]+); // type:(\w+)", line)
        if m and (m.group(3) == "function" or re.fullmatch(r"_(?:save|rest)[fg]pr_\d+", m.group(1))):
            starts.add(int(m.group(2), 16))
    return starts


def check_targets(src, game, rel):
    """Self-check of a translated REL: every call goes to an MP6 function (config/GP6P01/symbols.txt), a guard
    thunk, a sound shim entry or a shim of its source's region, and every data relocation into an engine.DATA
    region or an MP6 code pointer."""
    r = region(src)
    own = {r.guards + GUARD_SIZE * i for i in range(len(src.engine.GUARDED))}
    own |= {r.fx_shim + 0xC * i for i in range(len(src.engine.SOUND_PLAY))}
    own |= set(src.shims(src.engine, r.shim_code)[1].values()) | set(record_shim(src)[1].values())
    pointers = set(src.engine.CODE_POINTERS.values())
    bad = []
    for _, _, off, kind, addend in tr.module0(rel):
        if kind == R_DOLPHIN_NOP:       # an array access turned into a pointer load (translate.array_rewrite)
            continue
        if kind == tr.R_PPC_REL24:
            ok = addend in mp6_function_starts() or addend in own
        else:
            ok = addend in pointers or any(m.mp6 <= addend < m.mp6 + m.size for m in src.engine.DATA)
        if not ok:
            bad.append(f".text {off:#x} -> {addend:#010x}")
    if bad:
        raise RuntimeError(f"{game.rel}: relocations to no known MP6 target: {', '.join(bad[:8])}")


# --- data numbers -------------------------------------------------------------------------------------------
def archive(blob):
    count = struct.unpack_from(">I", blob, 0)[0]
    return blob, list(struct.unpack_from(f">{count}I", blob, 4))


def dol_at(dol, address, sections=18):
    """The file offset of `address` in a DOL."""
    for i in range(sections):
        o, a, s = (struct.unpack_from(">I", dol, b + 4 * i)[0] for b in (0, 0x48, 0x90))
        if s and a <= address < a + s:
            return o + address - a
    raise ValueError(f"{address:#x} not in the DOL")


def dir_names(dol, table, count, sections=18):
    names = []
    for i in range(count):
        pointer = struct.unpack_from(">I", dol, dol_at(dol, table + 8 * i, sections))[0]
        at = dol_at(dol, pointer, sections)
        names.append(dol[at:dol.index(b"\0", at)].decode())
    return names


@functools.cache
def mp6_dirs():
    return dir_names((ORIG / "sys" / "main.dol").read_bytes(), MP6_DIR_TABLE, MP6_DIR_COUNT)


@functools.cache
def dirs(src):
    """(the source's dir names, MP6 vanilla dir names)."""
    return dir_names(src.read("sys/main.dol"), src.dir_table, src.dir_count, src.dol_sections), mp6_dirs()


@functools.cache
def source_archive(src, name):
    return archive(src.read(f"files/{name}"))


def unlisted_dir_pairs(words, candidates, listed):
    """[(.text offset, dir, file)] of `lis rD, dir` + `addi rD, rD, file` (or `ori`) pairs in `words` (a REL's .text)
    whose dir is one of `candidates` (the dirs some game of the source shares with MP6: mgconst.bin, effect.bin,
    gamemes.bin ...) but isn't in `listed` (the game's shared_dirs). `data_number_sites` only looks at the dirs a game
    names, and an unlisted dir is left alone: MP6 then loads a different file under that number (m576 and m574 read a
    model as a sprite animation: an invalid read in the data loader, and the score sprites never showed). A hit can
    be a coincidence (a float or a flag), so this only warns: dry_run prints it."""
    found = []
    for i in range(len(words) - 1):
        w, nxt = words[i], words[i + 1]
        if w >> 26 != 15 or (w >> 16) & 31 != 0:        # lis rD, hi (rA = 0)
            continue
        rd = (w >> 21) & 31
        hi = w & 0xFFFF
        if hi in candidates and hi not in listed and nxt >> 26 in (14, 24) and (nxt >> 16) & 31 == rd:
            found.append((4 * i, hi, nxt & 0xFFFF))
    return found


def data_number_sites(src, game, rel):
    """[(kind, section, offset, dir, file)] for every data number of the game's own dir, the character dirs and
    game.shared_dirs: "pair" = `lis rD, dir` + `addi rD, rD, file`; "dir" = `addis rD, rA, dir` with the file in a
    register (or no addi after it; the game's own dir only); "lis0" = `lis rD, dir` alone (file 0) for the other
    dirs, when the next instruction doesn't name rD or stores it; "cmp" = `addis rD, rA, -dir` + `cmplwi rD, file`
    + beq/bne (rA == that number); "loop" = one site per file of a game.loop_sites `addis rD, rI, dir` +
    `addi rD, rD, file` (rI counts up from 0); "word" = a dir << 16 | file word in .rodata/.data. Checked against
    game.data_numbers."""
    names = dirs(src)[0]
    own_dir = game.mp7_dir
    wanted = {own_dir, *src.char_dirs, *src.char_aliases, *game.shared_dirs, *game.borrowed_dirs}
    counts = {d: len(source_archive(src, names[d])[1]) for d in wanted}
    sites = []
    text = tr.section_words(rel, 1)
    loops = dict(game.loop_sites)
    for i, w in enumerate(text):
        d = w & 0xFFFF
        rd, ra = (w >> 21) & 31, (w >> 16) & 31
        after = text[i + 1] if i + 1 < len(text) else 0
        if 4 * i in loops:
            f, count = after & 0xFFFF, loops.pop(4 * i)
            if w >> 26 != 15 or ra in (0, rd) or d not in wanted or after >> 26 != 14 \
                    or (after >> 21) & 31 != rd or (after >> 16) & 31 != rd or f + count > counts[d]:
                raise RuntimeError(f"{game.rel} .text {4 * i:#x}: not `addis rD, rI, dir` + `addi rD, rD, file`")
            sites += [("loop", 1, 4 * i, d, f + k) for k in range(count)]
            continue
        if w >> 26 == 15 and ra != 0 and 0x10000 - d in wanted:
            d = 0x10000 - d
            branch = text[i + 2] if i + 2 < len(text) else 0
            if after >> 21 != 10 << 5 or (after >> 16) & 31 != rd or (after & 0xFFFF) >= counts[d] \
                    or branch >> 26 != 16 or (branch >> 16) & 31 != 2 or (branch >> 21) & 31 not in (4, 12):
                raise RuntimeError(f"{game.rel} .text {4 * i:#x}: {names[d]} number compared other than "
                                   "by addis -dir, cmplwi file, beq/bne")
            sites.append(("cmp", 1, 4 * i, d, after & 0xFFFF))
            continue
        if w >> 26 != 15 or d not in wanted:
            continue
        if ra == 0 and after >> 26 == 14 and (after >> 21) & 31 == rd and (after >> 16) & 31 == rd \
                and (after & 0xFFFF) < counts[d]:
            sites.append(("pair", 1, 4 * i, d, after & 0xFFFF))
        elif d == own_dir:
            sites.append(("dir", 1, 4 * i, d, None))
        elif ra == 0 and (after >> 26 in (16, 18) or rd not in ((after >> 21) & 31, (after >> 16) & 31,
                                                                (after >> 11) & 31)
                          or after >> 26 == 36 and (after >> 21) & 31 == rd and (after >> 16) & 31 != rd):
            sites.append(("lis0", 1, 4 * i, d, 0))      # `lis rD, dir` alone (or stored): file 0, used as it is
        else:
            raise RuntimeError(f"{game.rel} .text {4 * i:#x}: {names[d]} number not built as lis + addi")
    if loops:
        raise RuntimeError(f"{game.rel}: games.Game.loop_sites past .text: {sorted(loops)}")
    for section in (s for s in DATA_SECTIONS if tr.has_section(rel, s)):
        for i, w in enumerate(tr.section_words(rel, section)):
            if w >> 16 in wanted and (w & 0xFFFF) < counts[w >> 16] and (section, 4 * i) not in game.not_numbers:
                sites.append(("word", section, 4 * i, w >> 16, w & 0xFFFF))
    if len(sites) != game.data_numbers:
        listing = "\n  ".join(f"{k} section {s} +{o:#x}: {names[d]} file {f}" for k, s, o, d, f in sites)
        raise RuntimeError(f"{game.rel}: {len(sites)} data numbers, games.py expects {game.data_numbers}:\n  {listing}")
    return sites


def resolve_numbers(sources):
    """({source: {source data number: MP6 data number}}, {char: payloads to append to <char>.bin}, {game key:
    payloads to append to its own archive}, the motion tags (motion_tags)). The game's own archive keeps its file
    numbers. A character file maps to the MP6 file that is byte-identical for all 11 characters, else it's
    appended to every <char>.bin (after the earlier sources' files). A shared archive's file maps to the identical
    file in MP6's archive of the same name; one MP6 lacks is borrowed. A borrowed dir's file is appended to the
    game's own archive (after the source's files), once: a later game of the source that borrows the same file
    uses the first game's copy (numbers map per source; the engine reads another dir's file from the disc). Another character's number (Source.char_aliases) takes the
    mapping of the same file in the canonical dir."""
    mapping, borrowed, tags = {}, {}, {}
    extra = {char: [] for char in CHARS}
    first = {src: k for k, src, _ in reversed(ports(sources))}     # each source's first game index
    for src in sources:
        names, mp6_names = dirs(src)
        wanted, own, aliases, borrowed_by, groups = [], {}, {}, {}, []
        for i, game in enumerate(src.games):
            dir_no = FIRST_DIR + first[src] + i
            rel = src.read(f"files/dll/{game.rel}.rel")
            own_files = len(source_archive(src, f"data/{game.key}.bin")[1])
            borrowed[game.key] = []
            loops = collections.defaultdict(list)
            for kind, _, offset, d, f in data_number_sites(src, game, rel):
                number = d << 16 | (f or 0)
                if kind == "loop":
                    loops[offset].append(src.char_aliases.get(d, d) << 16 | f)
                if d == game.mp7_dir:
                    own[number] = dir_no << 16 | (f or 0)
                elif d in game.borrowed_dirs or d in game.shared_dirs and mp6_twin(src, names[d], f) is None:
                    if kind == "dir":
                        raise RuntimeError(f"{game.rel}: a {names[d]} number with the file in a register")
                    if number in borrowed_by and borrowed_by[number] != game.key:
                        continue            # an earlier game's archive has it: its number serves this game too
                    borrowed_by[number] = game.key
                    payload = mpdata.read_file(*source_archive(src, names[d]), f)
                    if payload not in borrowed[game.key]:
                        borrowed[game.key].append(payload)
                    new = dir_no << 16 | (own_files + borrowed[game.key].index(payload))
                    if own.get(number, new) != new:
                        raise RuntimeError(f"{names[d]} file {f} is borrowed by two games")
                    own[number] = new
                elif d in src.char_aliases:
                    canonical = src.char_aliases[d] << 16 | (f or 0)
                    aliases[number] = canonical
                    if canonical not in wanted:
                        wanted.append(canonical)
                elif d << 16 | f not in wanted:
                    wanted.append(d << 16 | f)
            groups += [tuple(g) for g in loops.values() if g[0] >> 16 in src.char_dirs]
        characters = [n for n in wanted if n >> 16 in src.char_dirs]
        chars, appended, src_tags = resolve_characters(src, characters, CHAR_FILES + len(extra[CHARS[0]]), groups)
        own.update(chars)
        for char in CHARS:
            extra[char] += appended[char]
        for f, motion in src_tags.items():
            if tags.get(f, motion) != motion:
                raise RuntimeError(f"<char>.bin file {f} stands for two motions")
            tags[f] = motion
        for number in wanted:
            if number in own:
                continue
            name = names[number >> 16]
            twin = mp6_twin(src, name, number & 0xFFFF)
            if twin is None:
                raise RuntimeError(f"{name} file {number & 0xFFFF} has no identical file in MP6's {name}")
            own[number] = mp6_names.index(name) << 16 | twin
        own.update({number: own[canonical] for number, canonical in aliases.items()})
        mapping[src] = own
    return mapping, extra, borrowed, tags


@functools.cache
def mp6_twin(src, name, f):
    """The first file of MP6's archive `name` (e.g. "data/mgconst.bin") identical to the source's file f, or None."""
    payload = mpdata.read_file(*source_archive(src, name), f)
    data, offsets = mpdata.read_archive(DATA_ORIG / name.removeprefix("data/"))
    return next((i for i in range(len(offsets)) if mpdata.read_file(data, offsets, i) == payload), None)


def resolve_characters(src, numbers, first_file, groups=()):
    """({source number: MP6 number}, {char: payloads appended from first_file}, motion tags) for the source's
    character files. A character the source doesn't have (MP5 has no Toadette) takes no part in the match; for an
    appended motion it gets its own MP6 mariomot.bin file of the motion the vote picked. Each of `groups` (a loop
    site's files, in order) must map to consecutive files of one dir: when the twins don't, the whole group is
    appended together (its twins duplicated)."""
    names = dirs(src)[0]
    common, payloads = {n: None for n in numbers}, {c: {} for c in CHARS}
    votes = {n: collections.Counter() for n in numbers}     # MP6 mariomot.bin file -> characters it's identical for
    for char in src.characters or CHARS:
        positions = {}
        for suf, mp6_dir in ((".bin", MP6_MARIO), ("mot.bin", MP6_MARIOMOT)):
            data, offsets = mpdata.read_archive(DATA_ORIG / f"{char}{suf}")
            for i in range(len(offsets)):
                positions.setdefault(mpdata.read_file(data, offsets, i), set()).add((mp6_dir, i))
        for number in numbers:
            suffix = names[number >> 16].removeprefix("data/mario")      # ".bin" or "mot.bin"
            payload = mpdata.read_file(*source_archive(src, f"data/{char}{suffix}"), number & 0xFFFF)
            payloads[char][number] = payload
            here = positions.get(payload, set())
            common[number] = here if common[number] is None else common[number] & here
            votes[number].update(f for d, f in here if d == MP6_MARIOMOT)
    twin = {}
    for n in numbers:
        if common[n]:
            d, f = min(common[n])
            twin[n] = d << 16 | f
    together = appended_together(twin, groups)
    mapping, appended = {}, []
    for number in numbers:
        if number in mapping:
            continue
        if number in together:
            for n in together[number]:
                mapping[n] = MP6_MARIO << 16 | (first_file + len(appended))
                appended.append(n)
        elif number in twin:
            mapping[number] = twin[number]
        else:
            mapping[number] = MP6_MARIO << 16 | (first_file + len(appended))
            appended.append(number)
    for char in (c for c in CHARS if c not in (src.characters or CHARS)):
        data, offsets = mpdata.read_archive(DATA_ORIG / f"{char}mot.bin")
        for number in appended:
            if votes[number]:
                motion = min(votes[number], key=lambda f: (-votes[number][f], f))
                payloads[char][number] = mpdata.read_file(data, offsets, motion)
            elif char in src.stand_ins:     # no MP6 motion is this one: the closest character's source copy
                payloads[char][number] = payloads[src.stand_ins[char]][number]
                print(f"{char}: {src.name} {names[number >> 16]} file {number & 0xFFFF} has no MP6 twin, uses "
                      f"{src.stand_ins[char]}'s (check in Dolphin)")
            else:
                raise RuntimeError(f"{src.name} {names[number >> 16]} file {number & 0xFFFF}: no MP6 motion "
                                   f"matches it, so {char} (not in {src.name}) has no stand-in")
    extra = {char: [payloads[char][n] for n in appended] for char in CHARS}
    return mapping, extra, motion_tags(src, mapping, votes)


def record_shim(src):
    """(code at src.record_shim, {source GWRecordSet: shim, source GWRecordGet: shim}), or (b"", {}) for a source
    without one. The ports' record ids are their own games' numbers, and MP6's GwCommon.record has 8 slots, all MP6's
    own games' (gamework_enum.h), so GWRecordSet(id, value) and GWRecordGet(id) use a table after the code instead:
    engine.GW_RECORDS {id: value before the first play}, unlisted ids below the largest start at 0. It lives in RAM
    only (records last until power-off). Set writes nothing in practice (flag FLAG_PRACTICE, as MP6's own GWRecordSet)
    or for an id past the table; Get of such an id returns 0."""
    engine = src.engine
    if src.record_shim is None:
        return b"", {}
    count = max(engine.GW_RECORDS) + 1
    a = Asm(src.record_shim)
    a.label("set")                                  # r3 id, r4 value
    a.word(0x9421FFF0)                              # stwu r1, -0x10(r1)
    a.word(0x7C0802A6)                              # mflr r0
    a.word(i_mem(STW, 0, 1, 0x14))
    a.word(i_mem(STW, 3, 1, 8))
    a.word(i_mem(STW, 4, 1, 0xC))
    a.word(i_lis(3, FLAG_PRACTICE >> 16))
    a.word(i_addi(3, 3, FLAG_PRACTICE & 0xFFFF))
    a.call(FN_CHECK_FLAG)
    a.word(i_cmpwi(3, 0))
    a.branch("bne", "set_out")
    a.word(i_mem(LWZ, 3, 1, 8))
    a.word(i_mem(LWZ, 4, 1, 0xC))
    a.word(i_cmplwi(3, count))
    a.branch("bge", "set_out")
    a.word(i_slwi(3, 3, 2))
    a.label("set_table")
    a.word(i_lis(5, 0))                             # the table, patched below once the code's size is known
    a.word(i_addi(5, 5, 0))
    a.word(i_x(STWX, 4, 5, 3))                      # stwx r4, r5, r3
    a.label("set_out")
    a.word(i_mem(LWZ, 0, 1, 0x14))
    a.word(0x7C0803A6)                              # mtlr r0
    a.word(i_addi(1, 1, 0x10))
    a.word(BLR)
    a.label("get")                                  # r3 id -> r3 value
    a.word(i_cmplwi(3, count))
    a.branch("bge", "get_zero")
    a.word(i_slwi(0, 3, 2))
    a.label("get_table")
    a.word(i_lis(4, 0))
    a.word(i_addi(4, 4, 0))
    a.word(i_lwzx(3, 4, 0))
    a.word(BLR)
    a.label("get_zero")
    a.word(i_li(3, 0))
    a.word(BLR)
    code = bytearray(a.assemble())
    table = src.record_shim + len(code)
    for label in ("set_table", "get_table"):
        at = a.labels[label] - src.record_shim
        struct.pack_into(">H", code, at + 2, ha(table))
        struct.pack_into(">H", code, at + 6, lo(table))
    code += b"".join(struct.pack(">I", engine.GW_RECORDS.get(i, 0)) for i in range(count))
    return bytes(code), {engine.GW_RECORD_SET: a.labels["set"], engine.GW_RECORD_GET: a.labels["get"]}


def appended_together(twin, groups):
    """{number: its group} for the groups (a loop site's files, in order) whose MP6 twins ({number: MP6 number}, a
    missing number has none) aren't consecutive files of one dir: those are appended as a block."""
    together = {}
    for group in groups:
        first = twin.get(group[0])
        if first is None or [twin.get(n) for n in group] != list(range(first, first + len(group))):
            together.update({n: group for n in group})
    return together


def motion_tags(src, mapping, votes):
    """{MP6 <char>.bin file: mariomot.bin file} for the source's character motions (from mariomot.bin or mario.bin)
    that load from MP6's model archive (appended source motions and MP6's model-archive copies) and stand for an
    engine.ENGINE_MOTIONS motion: the MP6 mariomot.bin file identical to it for the most characters (votes:
    {source number: Counter}; the lowest on a tie). MP7 reordered its motions past file 11 (its 20 is MP6's 21), so
    the index alone doesn't tell, and keeps some in mario.bin (Bubble Brawl's win pose, mario.bin 34, is MP6's 27)."""
    tags = {}
    for number, new in mapping.items():
        if number >> 16 not in src.char_dirs or new >> 16 != MP6_MARIO or not votes[number]:
            continue
        motion = min(votes[number], key=lambda f: (-votes[number][f], f))
        if motion in src.engine.ENGINE_MOTIONS:
            if tags.get(new & 0xFFFF, motion) != motion:
                raise RuntimeError(f"<char>.bin file {new & 0xFFFF} stands for two motions")
            tags[new & 0xFFFF] = motion
    return tags


def write_motions(extra):
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    for char in CHARS:
        data, offsets = mpdata.read_archive(DATA_ORIG / f"{char}.bin")
        if len(offsets) != CHAR_FILES:
            raise RuntimeError(f"orig {char}.bin has {len(offsets)} files, expected {CHAR_FILES}")
        out, _ = mpdata.append_files(data, offsets, extra[char])
        (DATA_OUT / f"{char}.bin").write_bytes(out)
    print(f"<char>.bin: {len(extra[CHARS[0]])} ported motions as files {CHAR_FILES}+ in all {len(CHARS)}")


# --- archives, music, movies, text ------------------------------------------------------------------------
def movie_path(src, game):
    return src.movie(game) if src.movie else f"files/movie/{game.key}.thp"


def pictures(src, games):
    data, offsets = archive(src.read("files/data/instpic.bin"))
    return [mpdata.read_file(data, offsets, g.instpic) for g in games]


def main_pages(game):
    """The game's instruction, control and help records (MP6 pages 0, 1, 3)."""
    if len(game.inst_records) not in (PAGES, 5):
        raise RuntimeError(f"{game.key}: {len(game.inst_records)} instruction records, expected {PAGES} or 5")
    r = game.inst_records
    return r if len(r) == PAGES else (r[0], r[1], r[3])


def extras(sources):
    """[(k, source, game, sub-game pictures [(instpic file, payload)], movies [(sub-game n, MP6 path, disc path)],
    second pages [(MP6 page, record, source record)])] for the games with sub-games or five pages. These come after
    every game's own picture and pages (instpic.bin files INSTPIC_FILES + game count.., bank INST_BANK records after
    the 3 per game), so a game's own numbers stay k-based."""
    games = ports(sources)
    picture, page, out = INSTPIC_FILES + len(games), INST_RECORDS + PAGES * len(games), []
    for k, src, game in games:
        pics, movies, pages = [], [], []
        if game.subgames:
            data, offsets = archive(src.read("files/data/instpic.bin"))
            for n, (pic, movie) in enumerate(game.subgames, 1):
                pics.append((picture, mpdata.read_file(data, offsets, pic)))
                movies.append((n, f"movie/{game.key}_{n}.thp", movie))
                picture += 1
        if len(game.inst_records) == 5:       # controls 2 and help 2 (None: no such page)
            pages = [(at, game.inst_records[at]) for at in (2, 4) if game.inst_records[at] is not None]
        if pics or pages:
            out.append((k, src, game, pics, movies, [(at, page + i, rec) for i, (at, rec) in enumerate(pages)]))
            page += len(pages)
    return out


def write_archives_and_movies(sources, borrowed):
    """Each game's source archive (with its borrowed files appended), its preview, and the instruction pictures."""
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    MOVIE_OUT.mkdir(parents=True, exist_ok=True)
    for _, src, game in ports(sources):
        data, offsets = source_archive(src, f"data/{game.key}.bin")
        if borrowed[game.key]:
            data, _ = mpdata.append_files(data, offsets, borrowed[game.key])
        (DATA_OUT / f"{game.key}.bin").write_bytes(data)
        (MOVIE_OUT / f"{game.key}.thp").write_bytes(src.read(movie_path(src, game)))
    for _, src, _, _, movies, _ in extras(sources):
        for _, path, disc in movies:
            (MOVIE_OUT.parent / path).write_bytes(src.read(f"files/{disc}"))
    current = DATA_OUT / "instpic.bin"
    if not current.exists():
        raise SystemExit("Run apply_closecall_patch.py first: instpic.bin needs its picture before these")
    data, offsets = mpdata.read_archive(current)
    if len(offsets) < INSTPIC_FILES:
        raise SystemExit(f"instpic.bin has {len(offsets)} files, expected {INSTPIC_FILES}+ (closecall)")
    data, offsets = mpdata.keep_files(data, offsets, INSTPIC_FILES)
    own_pictures = [p for src in sources for p in pictures(src, src.games)]
    out, _ = mpdata.append_files(data, offsets, own_pictures + [p for e in extras(sources) for _, p in e[3]])
    current.write_bytes(out)
    print(f"data/<key>.bin, movie/<key>.thp, instpic.bin files {INSTPIC_FILES}+ for {len(ports(sources))} games")


def battle_games(sources):
    return [(k, src, g) for k, src, g in ports(sources) if g.mg_type == MG_TYPE_BATTLE]


def followed_run(read, count, ours, search=32):
    """Where the files `ours` sit, in order, with at least one other file after them, looking back `search` files
    from the end of `count` files (read(i) returns file i); None when they don't, or when they end the archive."""
    if not ours:
        return None
    last = count - len(ours) - 1
    for start in range(last, max(-1, last - search), -1):
        if all(read(start + i) == ours[i] for i in range(len(ours))):
            return start
    return None


def write_battle_thumbnails(sources):
    """Append a thumbnail for each Battle game to all 6 board*.bin (battle_thumbs' output and the steps after it).
    Thumbnails already at the end (a re-run, perhaps with fewer games) are replaced; all of them followed by later
    steps' files are left where they are. Returns the first one's file number."""
    shots = [pictures(src, [g])[0] for _, src, g in battle_games(sources)]
    ours = battle_thumbnails.thumbnails(DATA_ORIG, shots)[0]
    first = None
    for name in battle_thumbnails.BOARD_FILES:
        path = DATA_OUT / f"{name}.bin"
        if not path.exists():
            raise SystemExit(f"{path} is missing: run apply_battle_thumbs_patch.py first")
        data, offsets = mpdata.read_archive(path)
        count = len(offsets)
        placed = followed_run(lambda i: mpdata.read_file(data, offsets, i), count, ours)
        if placed is not None:
            count = placed
        else:
            # the longest run of our earlier thumbnails at the end (a prefix of ours)
            for n in range(min(count, len(ours)), 0, -1):
                if all(mpdata.read_file(data, offsets, count - n + i) == ours[i] for i in range(n)):
                    count -= n
                    break
        if count < battle_thumbnails.FIRST_NEW_FILE + 2 * len(battle_thumbnails.GAME_ORDER):
            raise RuntimeError(f"{name}.bin has {count} files before the ported thumbnails: run battle_thumbs first")
        if first not in (None, count):
            raise RuntimeError(f"board archives differ in length ({name}.bin: {count}, others {first})")
        first = count
        if placed is None:
            data, offsets = mpdata.keep_files(data, offsets, count)
            out, _ = mpdata.append_files(data, offsets, ours)
            path.write_bytes(out)
    print(f"board*.bin: {len(ours)} ported Battle thumbnails as files {first}+")
    return first


def battle_rows(sources, dol, first_thumbnail):
    """battle_thumbs' table: rows after its own for the Battle games, and the row count."""
    bt = battle_thumbs
    rows = b""
    for n, (k, _, _) in enumerate(battle_games(sources)):
        thumbnail = bt.BOARD_DIR << 16 | (first_thumbnail + n)
        rows += struct.pack(">3I", (NAME_BANK << 16) | (NAME_RECORDS + k), thumbnail, thumbnail)
    if bt.rows_count(dol) < bt.ROWS:
        raise SystemExit("Run apply_battle_thumbs_patch.py first: its table comes before these rows")
    own(dol, bt.TABLE + bt.ROW_SIZE * bt.ROWS, bt.TABLE + bt.ROW_SIZE * bt.MAX_ROWS, rows, "Battle thumbnail rows")
    struct.pack_into(">I", dol, dol_offset(dol, bt.COMPARE), bt.CMPWI_R27 | (bt.ROWS + len(battle_games(sources))))


def write_sounds(sources):
    """Copy each game's source sound group (games.Game.sound_group) into MP6_SND.msm, renumbered above MP6's ids,
    with its source sound table entries as MP6 sounds from 0x92A. Rebuilt from the sfx step's output (or the
    original) each run: an earlier run's additions are cut off first. A source with swap_sounds keeps only its first
    group as a bank; the others are stored without one and share its number. Returns ({source: {source id: MP6 id}},
    {overlay: MP6 group number} for SOUND_GROUPS, {overlay: (shared bank number, bank entry)} for the swap sources'
    games, which get no SOUND_GROUPS row)."""
    if not MSM_ORIG.exists():
        raise SystemExit(f"{MSM_ORIG} is missing")
    retail = MSM_ORIG.read_bytes()
    current = MSM_OUT.read_bytes() if MSM_OUT.exists() else retail
    base = msm_groups.without_additions(current, retail)
    top = msm_groups.max_ids(retail)
    nxt = {kind: top[kind] + 1 for kind in ("macro", "sample", "sfx", "layer")}
    copies, new_sounds, owners, overlays, group_src, shared = [], [], [], [], [], {}
    for src in sources:
        src_msm = src.read(src.msm)
        src_sounds = msm_groups.sounds(src_msm)
        for k, owner, game in ports(sources):
            if owner is not src or game.sound_group is None:
                continue
            g = msm_groups.group(src_msm, game.sound_group)
            used = msm_groups.ids(g.data)
            shift = {kind: nxt[kind] - min(used[kind]) if used[kind] else 0 for kind in nxt}
            for kind in nxt:
                if used[kind]:
                    nxt[kind] += max(used[kind]) - min(used[kind]) + 1
            gid = top["group"] + 1 + len(copies)
            swapped = src.swap_sounds and src in shared     # the source's first group is its real bank
            copies.append(msm_groups.Group(gid, g.flag, msm_groups.renumber(g.data, gid, shift), g.samples, swapped))
            shared.setdefault(src, len(copies) - 1)
            overlays.append(FIRST_OVERLAY + k)
            group_src.append(src)
            for src_id, entry in enumerate(src_sounds):
                group_id, sfx = struct.unpack_from(">HH", entry, 0)
                if group_id == game.sound_group:
                    if sfx not in used["sfx"]:
                        raise RuntimeError(f"{src.name} sound {src_id:#x}: sfx {sfx:#x} isn't in group {group_id:#x}")
                    new_sounds.append(struct.pack(">HH", gid, sfx + shift["sfx"]) + entry[4:])
                    owners.append((src, src_id))
    out, numbers, first_sound, entries = msm_groups.with_groups(base, copies, new_sounds, FREE_BANKS)
    MSM_OUT.parent.mkdir(parents=True, exist_ok=True)
    MSM_OUT.write_bytes(out)
    fx = {src: {} for src in sources}
    for n, (src, src_id) in enumerate(owners):
        if fx[src].get(src_id, first_sound + n) != first_sound + n:
            raise RuntimeError(f"{src.name} sound {src_id:#x} is in two copied groups")
        fx[src][src_id] = first_sound + n
    groups, swaps = {}, {}
    for i, (ovl, src) in enumerate(zip(overlays, group_src)):
        if src.swap_sounds:                             # found through SWAP_TABLE, no SOUND_GROUPS row
            swaps[ovl] = (numbers[shared[src]], entries[i])
        else:
            groups[ovl] = numbers[i]
    print(f"sound/MP6_SND.msm: {len(copies)} ported sound groups as groups {numbers}, {len(new_sounds)} sounds as "
          f"{first_sound:#x}+")
    return fx, groups, swaps


def sound_hook():
    """Code at SOUND_HOOK: look the overlay (r28) up in SOUND_GROUPS; found: r31 = the row, r29 = its group. Not
    found: the swap routine (a swap game: r31 = SWAP_TEMPLATE, r29 = the shared bank, r3 = 1), else r29 = MP6's m601
    group, as before (r31 stays at sndGrpTable's end). All continue at SND_FOUND."""
    a = Asm(SOUND_HOOK)
    a.word(i_lis(12, ha(SOUND_GROUPS)))
    a.word(i_addi(12, 12, lo(SOUND_GROUPS)))
    a.label("loop")
    a.word(i_mem(LHA, 0, 12, 0))
    a.word(i_cmpwi(0, -1))
    a.branch("beq", "none")
    a.word(i_rlwinm(11, 28, 0, 16, 31))                 # clrlwi r11, r28, 16 (the overlay is a u16)
    a.word(i_cmpw(0, 11))
    a.branch("beq", "found")
    a.word(i_addi(12, 12, SND_ROW))
    a.branch("b", "loop")
    a.label("found")
    a.word(i_mr(31, 12))
    a.word(i_mem(LHA, 29, 12, 2))
    a.jump(SND_FOUND)
    a.label("none")
    a.call(SWAP_CODE)                                   # LR is free: HuAudDllSndGrpSet saved it on entry
    a.word(i_cmpwi(3, 0))
    a.branch("bne", "swapped")
    a.word(LI_R29_MG601)
    a.label("swapped")
    a.jump(SND_FOUND)
    return a.assemble()


def swap_routine():
    """Code at SWAP_CODE, called from the sound hook with the overlay in r28: find its row in SWAP_TABLE; if there is
    one, copy its bank entry over the shared bank's row, set sndGroupBak to -1 so the group reloads even when the
    last game used the same bank number, and return r3 = 1, r29 = the bank, r31 = SWAP_TEMPLATE. No row (an MP7
    game, a board): r3 = 0 and nothing else changes. Uses r3-r9 (free there: only r28-r31 are live) and no stack."""
    a = Asm(SWAP_CODE)
    a.word(i_li(3, 0))
    a.word(i_lis(4, ha(SWAP_TABLE)))
    a.word(i_addi(4, 4, lo(SWAP_TABLE)))
    a.word(i_rlwinm(5, 28, 0, 16, 31))                  # clrlwi r5, r28, 16
    a.label("loop")
    a.word(i_mem(LHZ, 6, 4, 0))
    a.word(i_cmplwi(6, 0xFFFF))
    a.branch("beq", "done")
    a.word(i_cmpw(6, 5))
    a.branch("beq", "found")
    a.word(i_addi(4, 4, SWAP_ROW))
    a.branch("b", "loop")
    a.label("found")
    a.word(i_mem(LHZ, 6, 4, 2))                         # the shared bank's number
    a.word(i_mr(5, 6))
    a.word(i_lis(7, ha(MSM_STATE + MSM_BANK_TABLE)))
    a.word(i_mem(LWZ, 7, 7, lo(MSM_STATE + MSM_BANK_TABLE)))
    a.word(i_slwi(6, 6, 5))                             # * 0x20
    a.word(i_add(7, 7, 6))                              # its row
    a.word(i_addi(4, 4, 4))
    a.word(i_addi(8, 4, 0x20))                          # the end of the entry
    a.label("copy")
    a.word(i_mem(LWZ, 9, 4, 0))
    a.word(i_mem(STW, 9, 7, 0))
    a.word(i_addi(4, 4, 4))
    a.word(i_addi(7, 7, 4))
    a.word(i_cmpw(4, 8))
    a.branch("bne", "copy")
    a.word(i_li(9, -1))
    a.word(i_mem(STH, 9, 13, SND_GROUP_BAK_R13))
    a.word(i_mr(29, 5))                                 # the bank
    a.word(i_lis(31, ha(SWAP_TEMPLATE)))
    a.word(i_addi(31, 31, lo(SWAP_TEMPLATE)))
    a.word(i_li(3, 1))
    a.label("done")
    a.word(BLR)
    code = a.assemble()
    assert SWAP_CODE + len(code) <= SWAP_TEMPLATE
    return code


def swap_template():
    """The sndGrpTable row every swap game shares (its +0 and +2 aren't read: r29 holds the bank)."""
    return struct.pack(">hhhxxiibbxx", -1, -1, -1, 0, 0, -1, -1)


def swap_table(entries):
    """The rows of SWAP_TABLE: {overlay: (bank, 0x20-byte entry)} sorted by overlay, then the terminator."""
    return b"".join(struct.pack(">HH", ovl, bank) + entry for ovl, (bank, entry) in sorted(entries.items())) \
        + b"\xff\xff"


def motion_hook(tags, game_count):
    """Code at MOTION_HOOK and its table ({u16 <char>.bin file, s16 mariomot.bin number}, 0xFFFF ends it), for
    the overlays FIRST_OVERLAY.. + game_count. Uses r0, r11 and r12 (free here) besides r4 and r28."""
    a = Asm(MOTION_HOOK)
    a.word(LI_R4_NONE)                                  # li r4, -1 (the replaced instruction)
    a.word(i_extsh(0, 30))
    a.word(i_cmpwi(0, CHARA_COUNT))
    a.branch("beq", "done")                             # not a character's model archive
    a.word(i_mem(LWZ, 12, 13, OMCUROVL_R13))
    a.word(i_addi(12, 12, -FIRST_OVERLAY))
    a.word(i_cmplwi(12, game_count))
    a.branch("bge", "done")                             # not a port's overlay
    a.word(i_rlwinm(0, 28, 0, 16, 31))                  # clrlwi r0, r28, 16: the file
    a.label("base")
    a.word(0)                                           # lis r11, table@ha (filled in below)
    a.word(0)                                           # addi r11, r11, table@l
    a.label("loop")
    a.word(i_mem(LHZ, 12, 11, 0))
    a.word(i_cmplwi(12, 0xFFFF))
    a.branch("beq", "done")
    a.word(i_addi(11, 11, 4))
    a.word(0x7C0C0040)                                  # cmplw r12, r0
    a.branch("bne", "loop")
    a.word(i_mem(LHA, 4, 11, -2))
    a.word(i_mr(28, 4))
    a.label("done")
    a.jump(MOTION_SITE_NEXT)
    code = bytearray(a.assemble())
    where = MOTION_HOOK + len(code)
    at = a.labels["base"] - MOTION_HOOK
    struct.pack_into(">II", code, at, i_lis(11, ha(where)), i_addi(11, 11, lo(where)))
    rows = b"".join(struct.pack(">Hh", f, m) for f, m in sorted(tags.items()))
    return bytes(code) + rows + struct.pack(">Hh", 0xFFFF, 0)


def sound_rows(groups):
    rows = b"".join(struct.pack(">hhhxxiibbxx", ovl, grp, -1, 0, 0, -1, -1) for ovl, grp in sorted(groups.items()))
    return rows + struct.pack(">hhhxxiibbxx", -1, -1, -1, 0, 0, 0, 0)


def resolve_tracks(sources):
    """({source: {source track: MP6 track}}, [(source, source track)] in MP6 order): each distinct track once,
    from FIRST_TRACK, in order of first use."""
    order, tracks = [], {src: {} for src in sources}
    for _, src, game in ports(sources):
        for t in game.music.values():
            if t not in tracks[src]:
                tracks[src][t] = FIRST_TRACK + len(order)
                order.append((src, t))
    return tracks, order


def write_music(order):
    """Append the source tracks from FIRST_TRACK. Tracks already there must be the start of the list (an earlier
    run, perhaps with fewer games); the rest is appended. PDT files can't be cut, so anything else needs a rebuild
    from closecall (which writes MP6_Str.pdt from the original)."""
    if not PDT_OUT.exists():
        raise SystemExit(f"{PDT_OUT} is missing: run apply_closecall_patch.py and apply_pagoda_peak_patch.py first")
    archives = {}
    ours = []
    for src, t in order:
        if src not in archives:
            archives[src] = src.read(src.pdt)
        ours.append(pdt.read_track(archives[src], t))
    count = pdt.read_header(PDT_OUT)[1]
    if count < FIRST_TRACK:
        raise SystemExit(f"{PDT_OUT}: {count} tracks, expected {FIRST_TRACK}+ (run apply_pagoda_peak_patch.py first)")
    current = PDT_OUT.read_bytes()

    def same(x, y):
        return (x.left, x.right, x.nibbles) == (y.left, y.right, y.nibbles)
    present = min(count - FIRST_TRACK, len(ours))     # later steps append their tracks after these
    if not all(same(pdt.read_track(current, FIRST_TRACK + i), ours[i]) for i in range(present)):
        raise RuntimeError(f"{PDT_OUT}: tracks {FIRST_TRACK}+ are not this step's: run apply_all.py --from closecall")
    if present == len(ours):
        print(f"sound/MP6_Str.pdt: tracks {FIRST_TRACK}-{FIRST_TRACK + len(ours) - 1} already hold the ported tracks")
        return
    pdt.append_tracks(PDT_OUT, PDT_OUT, ours[present:])
    print(f"sound/MP6_Str.pdt: tracks {[f'{s.tag} {t:#x}' for s, t in order]} as {FIRST_TRACK}+ "
          f"({len(ours) - present} added)")


def source_record(src, data, bank, index, header):
    body = src.bank_records(data, bank)[index][4:].rstrip(b"\0") + b"\0"
    rec = struct.pack(">HH", *header) + body
    return rec + b"\0" * (-len(rec) % 4)


def write_messages(sources):
    games = ports(sources)
    second = [(e[0], e[1], rec) for e in extras(sources) for _, _, rec in e[5]]   # controls 2, help 2: after them
    for name in MESS_NAMES:
        texts = {src: src.read(f"files/mess/{name}") for src in sources}
        names = [source_record(src, texts[src], src.name_bank, g.mp7_index, NAME_HEADER) for _, src, g in games]
        pages = [source_record(src, texts[src], src.inst_bank, r, INST_HEADER)
                 for _, src, g in games for r in main_pages(g)]
        more = [(k, source_record(src, texts[src], src.inst_bank, r, INST_HEADER)) for k, src, r in second]
        pages += [rec for _, rec in more]
        out = MESS_OUTPUT_DIR / name
        data = (out if out.exists() else MESS_SOURCE_DIR / name).read_bytes()
        # an earlier run with fewer games left the first games' records (and their second pages): accept and rebuild
        data = messages.edit_bank(data, {}, name, NAME_BANK, NAME_RECORDS, append=names,
                                  known_tails=[names[:i] for i in range(1, len(names))])
        data = messages.edit_bank(data, {}, name, INST_BANK, INST_RECORDS, append=pages,
                                  known_tails=[pages[:PAGES * i] + [rec for k, rec in more if k < i]
                                               for i in range(1, len(games))])
        MESS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    print(f"messages: bank {NAME_BANK} records {NAME_RECORDS}+, bank {INST_BANK} records {INST_RECORDS}+")


# --- DOL ----------------------------------------------------------------------------------------------
def fx_shim(src, where):
    """One entry per engine.SOUND_PLAY function (`lis r12; ori r12` = its MP6 function, `b` to the lookup for its
    id register), then one lookup per id register (r3, r4) in the source's sound table. A lookup only writes r0,
    r11, r12 and the id register before it jumps, so the other arguments (character in r3, volume and pan in r4,
    r5) reach the MP6 function. where: strings()' addresses (the log formats)."""
    r = region(src)
    players = [src.engine.SOUND_PLAY[t] for t in sorted(src.engine.SOUND_PLAY)]
    if len(players) > FX_ENTRIES:
        raise RuntimeError("more sound players than shim entries")
    registers = sorted({reg for _, reg in players})
    a = Asm(r.fx_shim)
    for target, reg in players:
        a.word(0x3D800000 | target >> 16)           # lis r12, target@h
        a.word(0x618C0000 | (target & 0xFFFF))      # ori r12, r12, target@l
        a.branch("b", f"lookup{reg}")
    for _ in range(FX_ENTRIES - len(players)):
        a.word(0)
        a.word(0)
        a.word(0)
    for reg in registers:
        fx_lookup(a, reg, where[("fx", src.tag, reg)], r.fx_table)
    code = a.assemble()
    assert r.fx_shim + len(code) <= r.guards
    return code


def fx_lookup(a, reg, fmt, table):
    """The lookup for an id in `reg` (r3 or r4) in the sound table at `table`; an unknown id is logged with the
    format at `fmt`."""
    a.label(f"lookup{reg}")
    a.word(0x3D600000 | ha(table))              # lis r11, table@ha
    a.word(0x396B0000 | lo(table))              # addi r11, r11, table@l
    a.label(f"loop{reg}")
    a.word(0xA00B0000)                          # lhz r0, 0(r11)
    a.word(0x2800FFFF)                          # cmplwi r0, 0xFFFF
    a.branch("beq", f"unknown{reg}")
    a.word(0x7C000000 | reg << 11)              # cmpw r0, reg
    a.branch("beq", f"found{reg}")
    a.word(0x396B0004)                          # addi r11, r11, 4
    a.branch("b", f"loop{reg}")
    a.label(f"found{reg}")
    a.word(0xA80B0002 | reg << 21)              # lha reg, 2(r11)
    a.word(0x2C00FFFF | reg << 16)              # cmpwi reg, -1
    a.branch("beq", f"silent{reg}")
    a.word(0x7D8903A6)                          # mtctr r12
    a.word(0x4E800420)                          # bctr
    a.label(f"unknown{reg}")
    a.word(0x7C0802A6)                          # mflr r0
    a.word(0x9421FFF0)                          # stwu r1, -0x10(r1)
    a.word(0x90010014)                          # stw r0, 0x14(r1)
    if reg != 4:
        a.word(0x7C040378 | reg << 21 | reg << 11)  # mr r4, reg (or r4, reg, reg)
    a.word(0x3C600000 | ha(fmt))                # lis r3, fmt@ha
    a.word(0x38630000 | lo(fmt))                # addi r3, r3, fmt@l
    a.word(0x4CC63182)                          # crclr cr1eq
    a.call(FN_OSREPORT)
    a.word(0x80010014)                          # lwz r0, 0x14(r1)
    a.word(0x7C0803A6)                          # mtlr r0
    a.word(0x38210010)                          # addi r1, r1, 0x10
    a.label(f"silent{reg}")
    a.word(0x38600000)                          # li r3, 0
    a.word(0x4E800020)                          # blr


def guard_words(address, limit, target):
    """Return 0 for an id (r3, as a halfword) outside 0..limit-1, else branch to the MP6 function."""
    return (
        0x7C600734,                             # extsh r0, r3
        0x2C000000,                             # cmpwi r0, 0
        0x41800010,                             # blt zero
        0x2C000000 | limit,                     # cmpwi r0, limit
        0x40800008,                             # bge zero
        encode_branch(address + 0x14, target),  # b target
        0x38600000,                             # zero: li r3, 0
        0x4E800020,                             # blr
    )


def guard_thunks(src):
    r = region(src)
    out = b""
    for i, target in enumerate(sorted(src.engine.GUARDED)):
        address = r.guards + GUARD_SIZE * i
        out += struct.pack(">8I", *guard_words(address, src.engine.GUARDED[target], src.engine.VERIFIED[target][0]))
    if len(out) > r.shim_code - r.guards:
        raise RuntimeError("too many guard thunks")
    return out


def fx_table(src, copied=None):
    """The sound table: the copied groups' sounds ({source id: MP6 id}, write_sounds), the character voices
    (Source.char_voices) and every game's games.Game.fx."""
    pairs = dict(copied or {})
    for first, mp6_first, count in src.char_voices:
        for n in range(count):
            pairs[first + n] = mp6_first + n
    for game in src.games:
        for src_id, mp6_id in game.fx.items():
            if pairs.get(src_id, mp6_id) != mp6_id:
                raise RuntimeError(f"{src.name} sound {src_id:#x} has two MP6 stand-ins")
            pairs[src_id] = mp6_id
    return b"".join(struct.pack(">Hh", k, v) for k, v in sorted(pairs.items())) + struct.pack(">Hh", 0xFFFF, 0)


def fx_formats(src):
    return {3: f"{src.tag} sfx %x\n", 4: f"{src.tag} char sfx %x\n"}    # by id register


def strings(sources):
    """{key: address} for the path strings, and the pool bytes. The first source's r3 log format comes first and
    each game's paths keep their place as games are added (the overlay and dir rows point at them); the other
    formats follow the paths (only the shim, rebuilt each run, uses them)."""
    blob, where = bytearray(), {}

    def add(key, text):
        where[key] = STRING_POOL + len(blob)
        blob.extend(text.encode() + b"\0")
        blob.extend(b"\0" * (-len(blob) % 4))
    add(("fx", sources[0].tag, 3), fx_formats(sources[0])[3])
    for _, _, game in ports(sources):
        add(("dll", game.key), f"dll/{game.key}dll.rel")
        add(("data", game.key), f"data/{game.key}.bin")
        add(("movie", game.key), f"movie/{game.key}.thp")
    for _, _, game, _, movies, _ in extras(sources):     # after every game's own paths: those keep their place
        for n, path, _ in movies:
            add(("movie", game.key, n), path)
    for src in sources:
        for reg, text in fx_formats(src).items():
            if ("fx", src.tag, reg) not in where:
                add(("fx", src.tag, reg), text)
    return where, bytes(blob)


def fx_format_address(sources, src, reg):
    """The OSReport format for an unknown id of `src` in `reg`."""
    return strings(sources)[0][("fx", src.tag, reg)]


def own(dol, start, end, blob, what):
    """Rewrite [start, end): this step is the only user of the region, so it is rebuilt whole every run (it grows
    as games are added)."""
    if len(blob) > end - start:
        raise RuntimeError(f"{what} needs {len(blob):#x} bytes, has {end - start:#x}")
    at = dol_offset(dol, start)
    dol[at:at + end - start] = blob.ljust(end - start, b"\0")


def append_rows(dol, table, first, rows, row_size, is_terminator, what, ours=None):
    """Rows `first`... = `rows`, then the terminator. Rows already holding ours are kept (a re-run, or fewer
    games last time), and so is an older version of one when `ours(i, row)` recognises it as this step's; the first
    other row must be the terminator, and the rows after it must be free."""
    start = dol_offset(dol, table + row_size * first)

    def row(i):
        return bytes(dol[start + row_size * i:start + row_size * (i + 1)])
    done = 0
    while done < len(rows) and (row(done) == rows[done] or ours and ours(done, row(done))):
        done += 1
    terminator = row(done)
    if not is_terminator(terminator):
        raise RuntimeError(f"{what} row {first + done} is used by something else")
    if any(row(i) != bytes(row_size) for i in range(done + 1, len(rows) + 1)):
        raise RuntimeError(f"{what}: rows {first + done + 1}-{first + len(rows)} are not free")
    for i in range(len(rows)):
        dol[start + row_size * i:start + row_size * (i + 1)] = rows[i]
    dol[start + row_size * len(rows):start + row_size * (len(rows) + 1)] = terminator


def ends_dirs(row):
    """Whether a data dir row ends the ports' rows: the table's terminator, or a later board's archive."""
    pointer = struct.unpack(">I", row[:4])[0]
    return pointer == 0 or extra_boards.is_data_path(pointer)


def source_entry(src, game):
    """The source's MgDataTbl entry for the game (its bytes)."""
    dol = src.read("sys/main.dol")
    at = dol_at(dol, src.table + src.entry_size * game.mp7_index, src.dol_sections)
    return dol[at:at + src.entry_size]


def table_entry(src, game, k, where, dir_no, pictures, movies, name_mes, pages):
    """One MgDataTbl entry: `pictures` (instpic data numbers) and `movies` (path addresses) per sub-game, the same
    by day and night; `pages` the 5 instruction records, the same for day, night and decathlon."""
    flag = src.flag_of(source_entry(src, game)) & ~game.clear_flags
    entry = bytearray(ENTRY_SIZE)
    struct.pack_into(">HBBHbB", entry, 0, FIRST_OVERLAY + k, game.mg_type, 0, flag, -1, 0)
    struct.pack_into(">II", entry, 8, name_mes, dir_no << 16)
    pics = list(pictures) + [0] * (3 - len(pictures))
    struct.pack_into(">6I", entry, 0x10, *pics, *pics)
    movies = list(movies) + [EMPTY_STRING] * (3 - len(movies))
    struct.pack_into(">6I", entry, 0x28, *movies, *movies)
    struct.pack_into(">15I", entry, 0x40, *(list(pages) * 3))
    return bytes(entry)


def patch_dol(sources, first_thumbnail, sounds, tags):
    games = ports(sources)
    dol = bytearray(DOL.read_bytes())
    if not table_moved(dol) or not capacity.overlay_table_moved(dol):
        raise SystemExit("Run apply_mgtable_move_patch.py and apply_mg_capacity_patch.py first")
    row261 = struct.unpack_from(">Ii", dol, dol_offset(dol, DATA_DIR_TABLE + 8 * (FIRST_DIR - 1)))
    if row261[1] != -1 or row261[0] == 0:
        raise SystemExit("Run apply_pagoda_board_patch.py first: data dir 261 (w07.bin) comes before these")
    if struct.unpack_from(">H", dol, dol_offset(dol, NEW_BASE + ENTRY_SIZE * (FIRST_ENTRY - 1)))[0] in (0, 0xFFFF):
        raise SystemExit("Run apply_closecall_patch.py first: table entry 88 comes before these")
    if FIRST_ENTRY + len(games) + 1 > MG_ROWS or FIRST_OVERLAY + len(games) + 1 > OVERLAY_SLOTS:
        raise RuntimeError("the table or the overlay table is full")

    where, pool = strings(sources)
    own(dol, STRING_POOL, STRING_POOL_END, pool, "string pool")
    own(dol, MOTION_HOOK, MOTION_HOOK_END, motion_hook(tags, len(games)), "motion hook")
    at = dol_offset(dol, MOTION_SITE)
    word = struct.unpack_from(">I", dol, at)[0]
    if word not in (LI_R4_NONE, encode_branch(MOTION_SITE, MOTION_HOOK), encode_branch(MOTION_SITE, OLD_MOTION_HOOK)):
        raise RuntimeError(f"{MOTION_SITE:#x} is {word:08x}, not li r4, -1")
    struct.pack_into(">I", dol, at, encode_branch(MOTION_SITE, MOTION_HOOK))
    for src in sources:
        r = region(src)
        if not (r.fx_table < r.end and (CODE <= r.fx_shim and r.end <= TABLES_END
                                        or SECTION15_PORTS <= r.fx_shim and r.end <= SECTION15_PORTS_END)):
            raise RuntimeError(f"{src.name}'s code region {r.fx_shim:#x}-{r.end:#x} isn't in a ports area")
        own(dol, r.fx_shim, r.guards, fx_shim(src, where), f"{src.name} sound shim")
        own(dol, r.guards, r.shim_code, guard_thunks(src), f"{src.name} guard thunks")
        own(dol, r.shim_code, r.zero, src.shims(src.engine, r.shim_code)[0], f"{src.name} shims")
        own(dol, r.zero, r.fx_table, b"", f"{src.name} zero word")
        own(dol, r.fx_table, r.end, fx_table(src, sounds[0][src]), f"{src.name} sound table")
    spans = sorted((region(s).fx_shim, region(s).end) for s in sources)
    if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise RuntimeError(f"sources' code regions overlap: {spans}")
    if any(region(s).end > RECORD_SHIMS for s in sources if SECTION15_PORTS <= s.code_base < SECTION15_PORTS_END):
        raise RuntimeError("a source's code region runs into the record shims")
    slots = [s.record_shim for s in sources if s.record_shim is not None]
    if len(set(slots)) != len(slots) or any(not RECORD_SHIMS <= at <= RECORD_SHIMS_END - RECORD_SHIM_SIZE
                                            or (at - RECORD_SHIMS) % RECORD_SHIM_SIZE for at in slots):
        raise RuntimeError(f"record shim slots {[hex(at) for at in slots]} overlap or are outside the record area")
    own(dol, RECORD_SHIMS, RECORD_SHIMS_END, b"", "record shims")
    for s in sources:
        if s.record_shim is not None:
            own(dol, s.record_shim, s.record_shim + RECORD_SHIM_SIZE, record_shim(s)[0], f"{s.name} record shim")
    own(dol, SWAP_CODE, SWAP_TEMPLATE, swap_routine(), "bank swap routine")
    own(dol, SWAP_TEMPLATE, SWAP_TABLE, swap_template(), "bank swap template row")
    own(dol, SWAP_TABLE, SWAP_END, swap_table(sounds[2]), "bank swap table")
    own(dol, SOUND_HOOK, SOUND_HOOK_END, sound_hook(), "sound group hook")
    own(dol, SOUND_GROUPS, SOUND_GROUPS_END, sound_rows(sounds[1]), "sound group rows")
    at = dol_offset(dol, SND_NOT_FOUND)
    word = struct.unpack_from(">I", dol, at)[0]
    if word not in (LI_R29_MG601, encode_branch(SND_NOT_FOUND, SOUND_HOOK)):
        raise RuntimeError(f"{SND_NOT_FOUND:#x} is {word:08x}, not li r29, 0x21")
    struct.pack_into(">I", dol, at, encode_branch(SND_NOT_FOUND, SOUND_HOOK))
    at = dol_offset(dol, MSM_COUNT_EXTSB)
    if struct.unpack_from(">I", dol, at)[0] not in (EXTSB_R0, NOP):
        raise RuntimeError(f"{MSM_COUNT_EXTSB:#x} isn't extsb r0, r0")
    struct.pack_into(">I", dol, at, EXTSB_R0)
    assert CODE_END <= TABLES_END

    overlays = [struct.pack(">Ii", where[("dll", g.key)], 0) for _, _, g in games]
    append_rows(dol, OVERLAY_TABLE, FIRST_OVERLAY, overlays, 8, lambda r: r == struct.pack(">Ii", 0, -1),
                "overlay table")
    dir_rows = [struct.pack(">Ii", where[("data", g.key)], -1) for _, _, g in games]
    append_rows(dol, DATA_DIR_TABLE, FIRST_DIR, dir_rows, 8, ends_dirs, "data dir table")
    entries = []
    more = {e[0]: e for e in extras(sources)}
    for k, owner, game in games:
        inst, control, help_ = ((INST_BANK << 16) | (INST_RECORDS + PAGES * k + i) for i in range(PAGES))
        pages = [inst, control, 0, help_, 0]
        pics, movies = [INSTPIC_DIR | (INSTPIC_FILES + k)], [where[("movie", game.key)]]
        if k in more:
            _, _, _, sub_pics, sub_movies, second = more[k]
            pics += [INSTPIC_DIR | f for f, _ in sub_pics]
            movies += [where[("movie", game.key, n)] for n, _, _ in sub_movies]
            for at, record, _ in second:
                pages[at] = (INST_BANK << 16) | record
        entries.append(table_entry(owner, game, k, where, FIRST_DIR + k, pics, movies,
                                   (NAME_BANK << 16) | (NAME_RECORDS + k), pages))
    # A game's row changes when later games move its sub-game pictures and second pages (extras()): a row whose
    # overlay is this step's for that index is ours.
    append_rows(dol, NEW_BASE, FIRST_ENTRY, entries, ENTRY_SIZE,
                lambda r: struct.unpack(">H", r[:2])[0] == 0xFFFF, "MgDataTbl",
                ours=lambda i, r: struct.unpack(">H", r[:2])[0] == FIRST_OVERLAY + i)
    battle_rows(sources, dol, first_thumbnail)
    DOL.write_bytes(dol)
    for k, _, game in games:
        print(f"main.dol: {game.key} = table entry {FIRST_ENTRY + k}, overlay {FIRST_OVERLAY + k}, "
              f"data dir {FIRST_DIR + k}")


def run(sources):
    numbers, extra, borrowed, tags = resolve_numbers(sources)
    tracks, order = resolve_tracks(sources)
    patch_dol(sources, write_battle_thumbnails(sources), write_sounds(sources), tags)
    write_motions(extra)
    write_archives_and_movies(sources, borrowed)
    write_music(order)
    write_messages(sources)
    write_rels(sources, numbers, tracks)
