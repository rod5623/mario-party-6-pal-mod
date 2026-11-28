"""One entry per ported MP7 minigame. Offsets are in the MP7 REL's sections (python -m tools.scripts.mp7_rel_dis
<rel> 0x0 0x8000 lists them); apply_mp7_minigames_patch.py turns them into translate.Edit lists, checking every
word. plans/mp7-minigames/README.md has the audit behind each entry.

Data numbers (dir << 16 | file) are found by the step, not listed here: every `addis rD, rA, dir` in .text and
every dir << 16 | file word in .rodata/.data, for the game's own dir, the character dirs and `shared_dirs`. The
total is checked against `data_numbers`, so a site the scan finds or misses changes the build loudly."""
from dataclasses import dataclass, field

MG_TYPE_4P, MG_TYPE_2VS2, MG_TYPE_BATTLE, MG_TYPE_KOOPA, MG_TYPE_KETTOU = 0, 2, 3, 4, 6
MG_FLAG_RARE = 0x80

# MP7 data dirs that stand for "the player's own character file" (the engine swaps in the character's dir).
MP7_MARIO, MP7_MARIOMOT = 0xB6, 0xBC        # data/mario.bin, data/mariomot.bin
MP6_MARIO, MP6_MARIOMOT = 0x96, 0x9B
CHARACTER_DIRS = {MP7_MARIO: MP6_MARIO, MP7_MARIOMOT: MP6_MARIOMOT}


@dataclass(frozen=True)
class Game:
    key: str                    # MP7 file name stem, e.g. "m760": dll/<key>dll.rel, data/<key>.bin, movie/<key>.thp
    rel: str                    # MP7 REL file name without .rel
    mp7_index: int              # MP7 MgDataTbl index (its name is MP7 bank 3 record mp7_index)
    mg_type: int                # MP6 table type
    mp7_dir: int                # the game's own archive in MP7
    data_numbers: int           # how many data number sites the scan must find (checked)
    music: dict                 # .text offset of `li r3, track` before a music call (or a call to one of
                                # music_wrappers, or an `li rN` of music_indirect) -> MP7 MP7_Str.pdt track
    words: tuple                # (section, offset, MP7 word, MP6 word, why): struct field fixes
    inst_records: tuple         # MP7 bank 0x2C records: instructions, controls, help (MP6 pages 0, 1, 3), or five:
                                # instructions, controls, controls 2, help, help 2 (MP6 pages 0-4; None for a
                                # page the game lacks)
    instpic: int                # MP7 instpic.bin file
    shared_dirs: tuple = ()     # other MP7 dirs it reads that MP6 has under the same name (files matched by
                                # content; a file MP6 lacks is borrowed, as below)
    borrowed_dirs: tuple = ()   # MP7 dirs MP6 doesn't have (e.g. karon.bin): each file the game uses is appended
                                # to its own archive (after MP7's files) and the number pointed there
    music_wrappers: tuple = ()  # .text offsets of the game's own functions that pass r3 to a music player
                                # (engine.MUSIC_WRAPPER): calls to them need their `li r3, track` in music
    unused_code: tuple = ()     # (start, end) .text ranges nothing reaches (checked): their music calls are allowed
    music_indirect: dict = field(default_factory=dict)  # music call site -> the `li rN, track` offsets (in music)
                                # that reach its `extsh r3, rN` (a track picked on two branches)
    record_sites: int = 0       # edits translate.record_rewrite makes for engine.RECORDS (checked: the listing is
                                # printed on a mismatch)
    record_owners: tuple = ()   # .text offsets of `lwz rD, field(rA)` loads of a pointer to the particle data (HU3DPARTICLE)
                                # the game kept in a struct of its own (translate.record_rewrite's owner_loads)
    record_skip: tuple = ()     # .text offsets of `mulli`/`addi` with the particle record's size that step through an array of the
                                # game's own (translate.record_rewrite's not_strides)
    shim_calls: tuple = ()      # source functions whose calls go to a shim only this game uses (engine.GAME_SHIMS)
    field_sites: int = 0        # edits translate.field_rewrite makes for engine.FIELDS (checked; listing on a mismatch)
    field_loads: tuple = ()     # .text offsets of `lwz` loads that give a pointer to the FieldMap's struct although they aren't
                                # a `pointer_field` load (a record the game keeps in a table of its own)
    field_args: tuple = ()      # .text offsets of functions (callbacks) that get that pointer in r3
    not_fields: tuple = ()      # .text offsets of `lwz rD, pointer_field(rA)` loads that aren't the FieldMap's struct
    not_numbers: tuple = ()     # (section, offset) of `.rodata`/`.data` words that look like data numbers (dir << 16 |
                                # file) but aren't, e.g. two packed shorts: the scan skips them
    subgames: tuple = ()        # (instpic.bin file, disc movie path) of sub-games 1 and 2 (the entry's other
                                # pictures and movies, picked by GwSystem.subGameNo), after `instpic` (sub-game 0)
    loop_sites: tuple = ()      # (.text offset, count) of `addis rD, rI, dir` + `addi rD, rD, file` with rI = 0..count-1
                                # (a loop over files file..file+count-1): each file is a data number; the MP6
                                # numbers must be consecutive in one dir (checked)
    clear_flags: int = 0        # MP7 table flag bits to drop (MP6 reads them differently)
    sound_group: int = None     # MP7 MusyX group of the game's own sounds: copied into MP6_SND.msm and loaded for
                                # its overlay; its MP7 sound ids map to the copies (apply_mp7_minigames_patch)
    fx: dict = field(default_factory=dict)  # MP7 sound id -> MP6 sound id (-1 silent); unlisted ids are silent
                                            # and logged ("mp7 sfx <id>") so stand-ins can be picked in Dolphin


# GwPlayer fields (MP7 stride 0x110 -> MP6 0x108): +0x32 -> +0x28 (minigame bonus, 10 for a winner),
# +0x34 -> +0x2C (minigame score, written in decathlon).
APES_OF_WRATH = Game(
    key="m760",
    rel="m760dll",
    mp7_index=59,
    mg_type=MG_TYPE_KETTOU,
    mp7_dir=0x96,
    data_numbers=24,            # 12 `lis rX, 0x96`, 4 `addis r3, r30/r31, 0x96`, 8 character motions in .data
    music={0x16DC: 0x3B},
    words=(
        (1, 0x2050, 0x1C180110, 0x1C180108, "mulli r0,r24,sizeof(GwPlayer)"),
        (1, 0x2060, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x122, 0x123, 0x125),
    instpic=0x3A,
    sound_group=0x3F,           # MP7 sndGrpTable (0x8025AB50): overlay 65 -> group 89 = MusyX 0x3F
)

KART_WHEELED = Game(
    key="m714",
    rel="m714dll",
    mp7_index=13,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x69,
    data_numbers=39,            # 14 lis+addi and an 18-entry .rodata table (m714.bin), 2 mgconst.bin sprites, 5 motions
    music={0x2D8: 0x49},
    words=(
        (1, 0x2088, 0x1CB80110, 0x1CB80108, "mulli r5,r24,sizeof(GwPlayer)"),
        (1, 0x2098, 0xB0850032, 0xB0850028, "sth r4,GwPlayer.mgCoinBonus(r5)"),
        (1, 0x23DC, 0x1CDF0110, 0x1CDF0108, "mulli r6,r31,sizeof(GwPlayer)"),
        (1, 0x23EC, 0x90E30034, 0x90E3002C, "stw r7,GwPlayer.mgScore(r3)"),
    ),
    inst_records=(0x3C, 0x3D, 0x3F),
    instpic=0x0D,
    shared_dirs=(0xC6,),        # data/mgconst.bin
    sound_group=0x5A,           # MP7 sounds 0x569-0x575: the karts' engines (a table per player) and three others
)

# The Bowser trio (MP7 type 4, MP6 MG_TYPE_KOOPA). Like MP6's own m671-m673, a survivor gets GwPlayer +0x28 = 10
# and a loser 0. Each REL has the same audio wrappers (SStreamPlay, BGMPlay, JinglePlay; the SStreamChanPlay one is
# never called): BGM 0x43 and the jingles 0x68 / 0x69.
FUNSTACLE_COURSE = Game(
    key="m763",
    rel="m763dll",
    mp7_index=62,
    mg_type=MG_TYPE_KOOPA,
    mp7_dir=0x99,
    data_numbers=63,            # 29 lis+addi/lis (m763.bin), 22 .data words (m763.bin), 12 character motions
    music={0x280: 0x43, 0x10A28: 0x68, 0x10BE8: 0x69},
    words=(
        (1, 0x114E4, 0x1C800110, 0x1C800108, "mulli r4,r0,sizeof(GwPlayer)"),
        (1, 0x114F4, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
        (1, 0x11524, 0x1CC50110, 0x1CC50108, "mulli r6,r5,sizeof(GwPlayer)"),
        (1, 0x11534, 0xB0850032, 0xB0850028, "sth r4,GwPlayer.mgCoinBonus(r5)"),
    ),
    inst_records=(0x131, 0x132, 0x134),
    instpic=0x3D,
    music_wrappers=(0x724, 0x79C, 0x7C4),
    unused_code=((0x7EC, 0x81C),),
    sound_group=0x41,
)

FUNDERWALL = Game(
    key="m764",
    rel="m764dll",
    mp7_index=63,
    mg_type=MG_TYPE_KOOPA,
    mp7_dir=0x9A,
    data_numbers=27,            # 12 lis+addi/lis (m764.bin), 7 .data words (m764.bin), 8 character motions
    music={0x298: 0x43, 0xCAA4: 0x68, 0xCC98: 0x69},
    words=(
        (1, 0xD5F8, 0x1C630110, 0x1C630108, "mulli r3,r3,sizeof(GwPlayer)"),
        (1, 0xD608, 0xB0030032, 0xB0030028, "sth r0,GwPlayer.mgCoinBonus(r3)"),
        (1, 0xD634, 0x1CA30110, 0x1CA30108, "mulli r5,r3,sizeof(GwPlayer)"),
        (1, 0xD644, 0xB0C30032, 0xB0C30028, "sth r6,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x136, 0x137, 0x139),
    instpic=0x3E,
    music_wrappers=(0x714, 0x78C, 0x7B4),
    unused_code=((0x7DC, 0x80C),),
    sound_group=0x42,
)

MAGMAGICAL_JOURNEY = Game(
    key="m765",
    rel="m765dll",
    mp7_index=64,
    mg_type=MG_TYPE_KOOPA,
    mp7_dir=0x9B,
    data_numbers=52,            # 33 lis+addi/lis (m765.bin), 7 .data words (m765.bin), 12 character motions
    music={0x280: 0x43, 0xC76C: 0x68, 0xC904: 0x69},
    words=(
        (1, 0xD280, 0x1CA30110, 0x1CA30108, "mulli r5,r3,sizeof(GwPlayer)"),
        (1, 0xD290, 0xB0040032, 0xB0040028, "sth r0,GwPlayer.mgCoinBonus(r4)"),
        (1, 0xD2C0, 0x1C800110, 0x1C800108, "mulli r4,r0,sizeof(GwPlayer)"),
        (1, 0xD2D0, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x13B, 0x13C, 0x13E),
    instpic=0x3F,
    music_wrappers=(0x714, 0x78C, 0x7B4),
    unused_code=((0x7DC, 0x80C),),
    sound_group=0x47,
)

# The other 4P games. A winner gets GwPlayer +0x28 = 10 as before; m703, m704, m706 and m711 also write the
# decathlon score (+0x2C). Jingles: 0x67 (end), 0x68 / 0x6A (picked on two branches in m702 and m711).
CATCHY_TUNES = Game(
    key="m701",
    rel="m701dll",
    mp7_index=0,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x5C,
    data_numbers=51,            # 20 lis+addi/lis (m701.bin), 23 .data words (m701.bin), 8 character motions
    music={0x79F0: 0x33, 0x7B24: 0x68, 0x7B30: 0x6A, 0x1EE4C: 0x67},
    words=(
        (1, 0x1e610, 0xA0030040, 0xA0030038, "lhz r0,GwSystem.mgNo(r3)"),
        (1, 0x1E678, 0x1C9C0110, 0x1C9C0108, "mulli r4,r28,sizeof(GwPlayer)"),
        (1, 0x1E688, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x00, 0x01, 0x03),
    instpic=0x00,
    sound_group=0x0F,
)

BUBBLE_BRAWL = Game(
    key="m702",
    rel="m702dll",
    mp7_index=1,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x5D,
    data_numbers=22,            # 4 lis+addi/lis (m702.bin), 18 character motions and models
    music={0x2F28: 0x3C, 0x304C: 0x68, 0x3054: 0x6A, 0x1C6B8: 0x67},
    music_indirect={0x305C: (0x304C, 0x3054)},
    words=(
        (1, 0x1be7c, 0xA0030040, 0xA0030038, "lhz r0,GwSystem.mgNo(r3)"),
        (1, 0x1BEE4, 0x1C9C0110, 0x1C9C0108, "mulli r4,r28,sizeof(GwPlayer)"),
        (1, 0x1BEF4, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x05, 0x06, 0x08),
    instpic=0x01,
    sound_group=0x10,
)

TRACK_AND_YIELD = Game(
    key="m703",
    rel="m703dll",
    mp7_index=2,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x5E,
    data_numbers=34,            # 18 lis+addi/lis (m703.bin), 1 karon.bin (borrowed), 15 character motions
    music={0x6E70: 0x34},
    words=(
        (1, 0x077A0, 0x1C7F0110, 0x1C7F0108, "mulli r3,r31,sizeof(GwPlayer)"),
        (1, 0x077B0, 0x93030034, 0x9303002C, "stw r24,GwPlayer.mgScore(r3)"),
        (1, 0x07C50, 0x1C970110, 0x1C970108, "mulli r4,r23,sizeof(GwPlayer)"),
        (1, 0x07C60, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x0A, 0x0B, 0x0D),
    instpic=0x02,
    borrowed_dirs=(0x40,),      # data/karon.bin (Dry Bones), which MP6 doesn't have
    sound_group=0x11,
)

FUN_RUN = Game(
    key="m704",
    rel="m704dll",
    mp7_index=3,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x5F,
    data_numbers=61,            # 36 m704.bin (3 code, 33 .rodata), 2 effect.bin, 23 character motions
    music={0x15E0: 0x37},
    words=(
        (1, 0x016C0, 0x1C9D0110, 0x1C9D0108, "mulli r4,r29,sizeof(GwPlayer)"),
        (1, 0x016D0, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
        (1, 0x017AC, 0x1C9B0110, 0x1C9B0108, "mulli r4,r27,sizeof(GwPlayer)"),
        (1, 0x017BC, 0x92830034, 0x9283002C, "stw r20,GwPlayer.mgScore(r3)"),
    ),
    inst_records=(0x0F, 0x10, 0x12),
    instpic=0x03,
    shared_dirs=(0x37,),        # data/effect.bin
    sound_group=0x59,
)

SNOW_RIDE = Game(
    key="m706",
    rel="m706dll",
    mp7_index=5,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x61,
    data_numbers=40,            # 31 m706.bin (4 code, 27 .data), 9 character motions
    music={0x798: 0x36},
    words=(
        (1, 0x00CF8, 0x1C9F0110, 0x1C9F0108, "mulli r4,r31,sizeof(GwPlayer)"),
        (1, 0x00D08, 0x93C30034, 0x93C3002C, "stw r30,GwPlayer.mgScore(r3)"),
        (1, 0x010EC, 0x1C9F0110, 0x1C9F0108, "mulli r4,r31,sizeof(GwPlayer)"),
        (1, 0x010FC, 0xABA30032, 0xABA30028, "lha r29,GwPlayer.mgCoinBonus(r3)"),
        (1, 0x0111C, 0x1C9F0110, 0x1C9F0108, "mulli r4,r31,sizeof(GwPlayer)"),
        (1, 0x0112C, 0xB3C30032, 0xB3C30028, "sth r30,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x19, 0x1A, 0x1C),
    instpic=0x05,
    sound_group=0x12,
)

GHOST_IN_THE_HALL = Game(
    key="m709",
    rel="m709dll",
    mp7_index=8,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x64,
    data_numbers=85,            # 41 m709.bin (29 code, 3 compares, 9 .data), 44 character motions and models
    music={0x7B68: 0x38, 0x7D6C: 0x68, 0x7D78: 0x6A, 0x2C7C0: 0x67},
    words=(
        (1, 0x2bf84, 0xA0030040, 0xA0030038, "lhz r0,GwSystem.mgNo(r3)"),
        (1, 0x2BFEC, 0x1C9C0110, 0x1C9C0108, "mulli r4,r28,sizeof(GwPlayer)"),
        (1, 0x2BFFC, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x23, 0x24, 0x26),
    instpic=0x08,
    sound_group=0x15,
)

TARGET_TAG = Game(
    key="m711",
    rel="m711dll",
    mp7_index=10,
    mg_type=MG_TYPE_4P,
    mp7_dir=0x66,
    data_numbers=35,            # 28 m711.bin (25 code, 1 compare, 2 .data), 1 mgconst.bin, 6 character motions
    music={0x2E8: 0x36, 0x494: 0x6A, 0x49C: 0x68, 0x1F53C: 0x67},
    music_indirect={0x4A4: (0x494, 0x49C)},
    words=(
        (1, 0x1ed00, 0xA0030040, 0xA0030038, "lhz r0,GwSystem.mgNo(r3)"),
        (1, 0x07710, 0x1C950110, 0x1C950108, "mulli r4,r21,sizeof(GwPlayer)"),
        (1, 0x07720, 0x92830034, 0x9283002C, "stw r20,GwPlayer.mgScore(r3)"),
        (1, 0x1ED68, 0x1C9C0110, 0x1C9C0108, "mulli r4,r28,sizeof(GwPlayer)"),
        (1, 0x1ED78, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x2D, 0x2E, 0x30),
    instpic=0x0A,
    shared_dirs=(0xC6,),        # data/mgconst.bin
    sound_group=0x17,
)

# Duel, like Apes of Wrath: the winner gets GwPlayer +0x28 = 10.
CAMP_UKIKI = Game(
    key="m762",
    rel="m762dll",
    mp7_index=61,
    mg_type=MG_TYPE_KETTOU,
    mp7_dir=0x98,
    data_numbers=24,            # 13 lis+addi, 5 addis (m762.bin), 6 character motions and models in .data
    music={0x994: 0x3C},        # Bubble Brawl's track (shared)
    words=(
        (1, 0x1454, 0x1C9A0110, 0x1C9A0108, "mulli r4,r26,sizeof(GwPlayer)"),
        (1, 0x1464, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
        (1, 0x14F8, 0x1C990110, 0x1C990108, "mulli r4,r25,sizeof(GwPlayer)"),
        (1, 0x1508, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0x12C, 0x12D, 0x12F),
    instpic=0x3C,
    sound_group=0x54,
)

# Battle (MP7 type 3 = MP6 MG_TYPE_BATTLE). Each game writes a dense rank (0 = best, ties share; everyone 3 when
# nobody scored) to MP7 +0x32, which is MP6's Battle rank field +0x28 (battle_port.rank_core writes the same), and
# the score to +0x34 (+0x2C) in decathlon. The shared end-of-game code gives winners +0x28 = 10 only when the
# table type isn't 3. Each needs a Battle thumbnail row (apply_mp7_minigames_patch.write_battle_thumbnails).
MONTYS_REVENGE = Game(
    key="m749",
    rel="m749dll",
    mp7_index=48,
    mg_type=MG_TYPE_BATTLE,
    mp7_dir=0x8B,
    data_numbers=104,           # m749.bin (lis+addi, addis, 12 compares, 7 .rodata words) and character motions
                                # and models (10 compares, 9 lone `lis` of mariomot.bin file 0, .rodata words)
    music={0x54D8: 0x3B, 0x5714: 0x68, 0x571C: 0x69, 0x20FA0: 0x67},     # 0x3B: Apes of Wrath's track
    music_indirect={0x5724: (0x5714, 0x571C)},
    words=(
        (1, 0x05954, 0x1C9B0110, 0x1C9B0108, "mulli r4,r27,sizeof(GwPlayer)"),
        (1, 0x05964, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.rank(r3) (everyone last: nobody scored)"),
        (1, 0x059E0, 0x1C940110, 0x1C940108, "mulli r4,r20,sizeof(GwPlayer)"),
        (1, 0x059F0, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.rank(r3)"),
        (1, 0x05AB4, 0x1C9B0110, 0x1C9B0108, "mulli r4,r27,sizeof(GwPlayer)"),
        (1, 0x05AC4, 0x93430034, 0x9343002C, "stw r26,GwPlayer.mgScore(r3)"),
        (1, 0x20764, 0xA0030040, 0xA0030038, "lhz r0,GwSystem.mgNo(r3)"),
        (1, 0x207CC, 0x1C9C0110, 0x1C9C0108, "mulli r4,r28,sizeof(GwPlayer)"),
        (1, 0x207DC, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0xE1, 0xE2, 0xE4),
    instpic=0x2F,
    sound_group=0x37,
)

AIR_FARCE = Game(
    key="m756",
    rel="m756dll",
    mp7_index=55,
    mg_type=MG_TYPE_BATTLE,
    mp7_dir=0x92,
    data_numbers=53,            # 20 code, 21 .rodata words (m756.bin), 5 mgconst.bin, 7 character motions
    music={0x57C: 0x41, 0x738: 0x6A, 0x740: 0x68, 0x1EB38: 0x67},
    music_indirect={0x748: (0x738, 0x740)},
    words=(
        (1, 0x08BD0, 0x1C930110, 0x1C930108, "mulli r4,r19,sizeof(GwPlayer)"),
        (1, 0x08BE0, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.rank(r3) (a four-way tie: everyone last)"),
        (1, 0x08CA0, 0x1C920110, 0x1C920108, "mulli r4,r18,sizeof(GwPlayer)"),
        (1, 0x08CB0, 0x92230034, 0x9223002C, "stw r17,GwPlayer.mgScore(r3)"),
        (1, 0x08D40, 0x1C800110, 0x1C800108, "mulli r4,r0,sizeof(GwPlayer)"),
        (1, 0x08D50, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.rank(r3)"),
        (1, 0x1E2FC, 0xA0030040, 0xA0030038, "lhz r0,GwSystem.mgNo(r3)"),
        (1, 0x1E364, 0x1C9C0110, 0x1C9C0108, "mulli r4,r28,sizeof(GwPlayer)"),
        (1, 0x1E374, 0xB0A30032, 0xB0A30028, "sth r5,GwPlayer.mgCoinBonus(r3)"),
    ),
    inst_records=(0xEB, 0xEC, 0xEE),
    instpic=0x36,
    shared_dirs=(0xC6,),        # data/mgconst.bin (file 34, a digit set MP6 lacks, is borrowed)
    sound_group=0x3C,
)

# 2v2 (MP7 type 2 = MP6 type 2). Teams come from GwPlayerConf (same layout in both). Winners get +0x28 += 10.
# GwSystem +0x42 (MP6 subGameNo +0x3A) == 1 plays 1v1: MP6's instruction screen sets it to 0 for an entry with no
# second sub-game picture, so this is always 2v2. In Free Play (flag 0x30004) it runs its own timer with MP7's
# length choice, which MP6 doesn't have (engine.DATA: a zero halfword, the default length).
ICE_MOVES = Game(
    key="m738",
    rel="m738dll",
    mp7_index=37,
    mg_type=MG_TYPE_2VS2,
    mp7_dir=0x80,
    data_numbers=22,            # 15 m738.bin (3 lis+addi, 1 addis, 11 .data), 3 mgconst.bin, 4 character motions
    music={0x638: 0x48},
    words=(
        (1, 0x000BC, 0xABC30042, 0xABC3003A, "lha r30,GwSystem.subGameNo(r3)"),
        (1, 0x00AF4, 0x1C9F0110, 0x1C9F0108, "mulli r4,r31,sizeof(GwPlayer)"),
        (1, 0x00B04, 0xABA30032, 0xABA30028, "lha r29,GwPlayer.mgCoinBonus(r3)"),
        (1, 0x00B24, 0x1C9F0110, 0x1C9F0108, "mulli r4,r31,sizeof(GwPlayer)"),
        (1, 0x00B34, 0xB3C30032, 0xB3C30028, "sth r30,GwPlayer.mgCoinBonus(r3)"),
        # MgScore objects are MP6's (MgScoreCreate): the digit animation is +0x54 in MP6, +0x58 in MP7 (MP6's +0x58
        # is a process pointer: read as an animation it faulted at 0x54 in HuSpr, Dolphin "Invalid read")
        (1, 0x0D838, 0x83630058, 0x83630054, "lwz r27,MgScore.anim(r3)"),
    ),
    inst_records=(0x16D, 0x16E, 0x170),
    instpic=0x24,
    shared_dirs=(0xC6,),        # data/mgconst.bin
    clear_flags=MG_FLAG_RARE,   # MP7's 0x9F: 0x80 would put it in MP6's rare category
    sound_group=0x2D,
)

GAMES = (APES_OF_WRATH, KART_WHEELED, FUNSTACLE_COURSE, FUNDERWALL, MAGMAGICAL_JOURNEY,
         CATCHY_TUNES, BUBBLE_BRAWL, TRACK_AND_YIELD, FUN_RUN, SNOW_RIDE, GHOST_IN_THE_HALL, TARGET_TAG,
         CAMP_UKIKI, MONTYS_REVENGE, AIR_FARCE, ICE_MOVES)
