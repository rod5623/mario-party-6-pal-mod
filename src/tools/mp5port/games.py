"""One entry per ported MP5 minigame (tools.mp7port.games.Game fields: `mp7_index` is the MP5 MgDataTbl index
and name record, `mp7_dir` the game's own MP5 data dir). Offsets are in the MP5 REL's sections
(python -m tools.scripts.mp7_rel_dis <rel> 0x0 0x8000 --source mp5 lists them). Entries keep their order: table
entries, overlays and dirs go by position after MP7's games."""
from tools.mp7port.games import MG_TYPE_2VS2, MG_TYPE_4P, MG_TYPE_KETTOU, Game

MG_TYPE_1VS3 = 1                # MP6 table type of the 1v3 games (MP5 type 1)

# GwPlayer (0x108 per player in both): MP5's fields from +0x26 are 4 higher (omGameSysInit clears MP5 +0x2A,
# +0x2C, +0x30 where MP6 clears +0x26, +0x28, +0x2C): MP5 +0x2C is MP6 +0x28 (bonus/rank, 10 for a winner),
# +0x30 is +0x2C (score). Each access is listed in Game.words.

# MP5 data dirs that stand for "the player's own character file" (the engine swaps in the character's dir).
MP5_MARIO, MP5_MARIOMOT = 0x98, 0x9D        # data/mario.bin, data/mariomot.bin
MP6_MARIO, MP6_MARIOMOT = 0x96, 0x9B
CHARACTER_DIRS = {MP5_MARIO: MP6_MARIO, MP5_MARIOMOT: MP6_MARIOMOT}
# The other characters' motion dirs, as listed in the games' per-character tables (m542: one row of 9 numbers per
# character, every row Mario's file numbers in that character's dir): they stand for Mario's, and MP6's engine
# swaps in the character's own file. daisy, luigi, peach, yoshi, wario, waluigi, kinopio, teresa, minikoopa.
CHARACTER_ALIASES = {0x28: MP5_MARIOMOT, 0x44: MP5_MARIOMOT, 0xE4: MP5_MARIOMOT, 0x122: MP5_MARIOMOT,
                     0x11B: MP5_MARIOMOT, 0x115: MP5_MARIOMOT, 0x3E: MP5_MARIOMOT, 0xFA: MP5_MARIOMOT,
                     0xDD: MP5_MARIOMOT,
                     # and the model archives (<char>.bin file 190 in m555's per-character table): Mario's mario.bin
                     0x23: MP5_MARIO, 0x39: MP5_MARIO, 0x3F: MP5_MARIO, 0xC9: MP5_MARIO, 0xDF: MP5_MARIO,
                     0xF5: MP5_MARIO, 0x110: MP5_MARIO, 0x116: MP5_MARIO, 0x11D: MP5_MARIO}

# The pilot (plans/mp5-minigames/README.md): MP5 index 4, dir 0x50, picture 4, pages 0x14, 0x15, 0x17 (bank 0x3F).
PUSHY_PENGUINS = Game(
    key="m505", rel="m505Dll", mp7_index=4, mg_type=MG_TYPE_4P, mp7_dir=0x50,
    data_numbers=27,                # m505.bin x21 (9 in code, 12 in .rodata), mariomot.bin x6 (.data +0x3C table).
                                    # .data +0x8 lists each character's <char>mdl1.bin file 0, but nothing reaches
                                    # it (no relocation into +0x8..+0x38): left as MP5's. `lis 0x100` is 0x00FFFFFF.
    music={0xF4A0: 0x37, 0xF9AC: 0x79, 0xF9D4: 0x7B},   # the game's music; the two result jingles
    words=(
        (1, 0xF964, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner)"),
        # The penguins are pre-rendered sprites (RGB5A3 screen copies drawn with the copied alpha). In MP6 the
        # copies' black background comes out opaque (black squares around each penguin on the ice, solid black
        # squares in the water; cause not found, plans/mp5-minigames/README.md). Both sprite passes key on colour
        # instead: TEV colour in (TEXC, 0, 0, 0) = the texel as before; alpha op GX_TEV_COMP_BGR24_GT with alpha in
        # (0, 0, TEXA, 0): alpha = the texel's alpha where its colour is above black, 0 for the black background.
        # (A first try with RASA as the kept alpha made every penguin vanish: the raster alpha is 0 in these passes.)
        # Confirmed in Dolphin by the user (2026-11-27): the penguins look right on the ice and in the water.
        # Pass 1 (56x60 sprites, on the ice), GXSetTevColorIn / AlphaOp / AlphaIn at 0xD2DC-0xD324:
        (1, 0xD2E0, 0x3880000F, 0x38800008, "sprite key: TevColorIn a = TEXC"),
        (1, 0xD2EC, 0x38E00008, 0x38E0000F, "sprite key: TevColorIn d = ZERO"),
        (1, 0xD2F8, 0x38800000, 0x3880000C, "sprite key: TevAlphaOp = COMP_BGR24_GT"),
        (1, 0xD31C, 0x38C00007, 0x38C00004, "sprite key: TevAlphaIn c = TEXA"),
        (1, 0xD320, 0x38E00004, 0x38E00007, "sprite key: TevAlphaIn d = ZERO"),
        # Pass 2 (80x68 sprites, in the water), GXSetTevColorIn / AlphaOp / AlphaIn at 0xDCAC-0xDCF4:
        (1, 0xDCB0, 0x3880000F, 0x38800008, "sprite key 2: TevColorIn a = TEXC"),
        (1, 0xDCBC, 0x38E00008, 0x38E0000F, "sprite key 2: TevColorIn d = ZERO"),
        (1, 0xDCC8, 0x38800000, 0x3880000C, "sprite key 2: TevAlphaOp = COMP_BGR24_GT"),
        (1, 0xDCEC, 0x38C00007, 0x38C00004, "sprite key 2: TevAlphaIn c = TEXA"),
        (1, 0xDCF0, 0x38E00004, 0x38E00007, "sprite key 2: TevAlphaIn d = ZERO"),
    ),
    inst_records=(0x14, 0x15, 0x17),
    instpic=4,
    sound_group=0x1A,
)

# The second game, a Duel (the first one on the sound bank swap, docs/porting-minigames-mp5.md section 5): MP5 index 41, overlay 0x38, dir 0x75,
# picture 0x2B, pages 0x10E, 0x10F, 0x111 (bank 0x3F), type 6 as MP6's Duels (`grpNo` 0/1, +0x28 = 10 for the winner).
COUNTDOWN_POUND = Game(
    key="m542", rel="m542Dll", mp7_index=41, mg_type=MG_TYPE_KETTOU, mp7_dir=0x75,
    data_numbers=149,               # m542.bin x32 (.data +0x0..), 13 rows x 9 character motions (.data: one row per
                                    # character, Mario's numbers in its dir; minikoopa's row repeats). The `lis 1` +
                                    # `addi 0xF` at .text 0x63B0 is the practice flag 0x1000F, not a bbattle.bin file.
    music={0x2908: 0x3E, 0x63E0: 0x79, 0x6F38: 0x7B},      # the game's music; the two result jingles
    words=(
        (1, 0x63DC, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for the winner, unless practice)"),
    ),
    inst_records=(0x10E, 0x10F, 0x111),
    instpic=0x2B,
    sound_group=0x33,
)

# A Duel: MP5 index 54, overlay 0x45, dir 0x82, picture 0x38, pages 0x14F, 0x150, 0x152.
SKY_SURVIVOR = Game(
    key="m555", rel="m555Dll", mp7_index=54, mg_type=MG_TYPE_KETTOU, mp7_dir=0x82,
    record_sites=15,                  # MP6's 0x48-byte particle records: particle hooks .text 0x247C-0x29E8: 11 fields, 4 strides
    data_numbers=80,                # m555.bin x54 (48 in code, rest .data), per-character tables in .data: file 28 of
                                    # each <char>mot.bin (minikoopa x4) and file 190 of each <char>.bin (minikoopa x4).
                                    # The `lis 1` + `addi 0xF` at .text 0x6D50 is the practice flag.
    music={0x2A24: 0x35, 0x29F4: 0x83},     # the game's music; the result jingle
    words=(
        (1, 0x6D78, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for the winner, unless practice)"),
    ),
    inst_records=(0x14F, 0x150, 0x152),
    instpic=0x38,
    sound_group=0x40,
)

# A Duel: MP5 index 43, overlay 58, dir 0x77, picture 0x2D, pages 0x118, 0x119, 0x11B.
SHY_GUY_SHOWDOWN = Game(
    key="m544", rel="m544Dll", mp7_index=43, mg_type=MG_TYPE_KETTOU, mp7_dir=0x77,
    record_sites=45,                  # MP6's 0x48-byte particle records: particle hooks .text 0x2330-0x3EF8
    data_numbers=123,               # m544.bin x32; per-character tables in .data: mario.bin files 38-40 and mariomot.bin
                                    # files 0, 26, 6, 7 for each of the 10 characters (minikoopa's rows repeat)
    not_numbers=((5, 0x400), (5, 0x40C)),      # packed shorts (0x0023002D, 0x00230064), not daisy.bin files
    music={0x3F34: 0x3B, 0x3F04: 0x83},
    words=(
        (1, 0x5044, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for the winner, unless practice)"),
    ),
    inst_records=(0x118, 0x119, 0x11B),
    instpic=0x2D,
    sound_group=0x34,
)

# 1v3: MP5 index 69, overlay 81, dir 0x8E, picture 0x44, pages 0xA5, 0xA6, 0xA8.
FIGHT_CARDS = Game(
    key="m570", rel="m570Dll", mp7_index=69, mg_type=MG_TYPE_1VS3, mp7_dir=0x8E,
    data_numbers=46,                # m570.bin x35, effect.bin file 2, mariomot.bin x5 and mario.bin x5 (.data +0x350)
    music={0x558: 0x25},
    words=(
        (1, 0x113C, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0xA5, 0xA6, 0xA8),
    instpic=0x44,
    shared_dirs=(0x32,),            # effect.bin file 2
    sound_group=0x44,
)

# 4P: MP5 index 6, overlay 21, dir 0x52, picture 6, pages 0x1E, 0x1F, 0x21.
NIGHT_LIGHT_FRIGHT = Game(
    key="m507", rel="m507Dll", mp7_index=6, mg_type=MG_TYPE_4P, mp7_dir=0x52,
    record_sites=23,                  # MP6's 0x48-byte particle records: particle hooks .text 0x7B88-0x8774: 15 fields, 8 strides
    data_numbers=33,                # m507.bin x23, mgconst.bin x5 (files 48 x4, 53), mario.bin file 45 and mariomot.bin
                                    # x4 (.data +0x198)
    not_numbers=((5, 0x240), (5, 0x250)),       # packed shorts (0x00440030), not luigimot.bin files
    music={0x3470: 0x39, 0x3DDC: 0x7B, 0x3EE4: 0x79},
    words=(
        (1, 0x3C24, 0x92A30030, 0x92A3002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0x4008, 0xAB43002C, 0xAB430028, "GwPlayer bonus +0x2C -> +0x28"),
        (1, 0x4040, 0xB383002C, 0xB3830028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x1E, 0x1F, 0x21),
    instpic=6,
    shared_dirs=(0xC3,),            # mgconst.bin file 48 (no MP6 twin: borrowed)
    sound_group=0x1C,
)

# 4P: MP5 index 14, overlay 29, dir 0x5A, picture 0x0E, pages 0x46, 0x47, 0x49.
HOTEL_GOOMBA = Game(
    key="m515", rel="m515Dll", mp7_index=14, mg_type=MG_TYPE_4P, mp7_dir=0x5A,
    data_numbers=175,               # m515.bin x63; .data +0x118: 14 rows x 8 motions, one per character (Wario's 6th is
                                    # file 49, the others' 7; minikoopa's row repeats 5 times)
    music={0x8E4: 0x37},
    words=(
        (1, 0x1C28, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x46, 0x47, 0x49),
    instpic=0x0E,
    sound_group=0x1F,
)

# 4P: MP5 index 3, overlay 18, dir 0x4F, picture 3, pages 0xF, 0x10, 0x12. The game has its own copies of the music
# player wrappers (SStreamPlay 0x6F4, BGM 0x76C, jingle 0x794) and a two-argument one (0x7BC) nothing calls.
CHOMP_ROMP = Game(
    key="m504", rel="m504Dll", mp7_index=3, mg_type=MG_TYPE_4P, mp7_dir=0x4F,
    record_sites=23,                  # MP6's 0x48-byte particle records: particle hooks .text 0xD560-0xE14C: 15 fields, 8 strides
    data_numbers=236,               # m504.bin x80; .data +0x204: 13 rows x 12 (mot x7, <char>.bin x2, mot x3), one per character
    music={0xE218: 0x4D, 0x11DC: 0x7B, 0x12490: 0x79},
    music_wrappers=(0x6F4, 0x76C, 0x794),
    unused_code=((0x7BC, 0x7EC),),
    words=(
        (1, 0x4EC, 0x93830030, 0x9383002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0x50C, 0x90A30030, 0x90A3002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0x570, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0xF, 0x10, 0x12),
    instpic=3,
    sound_group=0x19,
)

MGNO_STRIDE = (
    "GwSystem.mgNo +0x34 -> +0x38 (the running game's table index)",
    "MgDataTbl entry stride 0x50 -> 0x7C",
)

# 1v3: MP5 index 67, overlay 79, dir 0x8C, picture 0x42, pages 0x9B, 0x9C, 0x9E.
TUBE_IT_OR_LOSE_IT = Game(
    key="m568", rel="m568Dll", mp7_index=67, mg_type=MG_TYPE_1VS3, mp7_dir=0x8C,
    record_sites=41,                  # MP6's 0x48-byte particle records: particle hooks .text 0xBD28-0xCB5C
    data_numbers=42,                # m568.bin x34, mariomot.bin x8 (7 `lis`+`addi`, one lone `lis` = file 0)
    music={0x8DE0: 0x35, 0x31E0: 0x86, 0x9618: 0x79},
    words=(
        (1, 0x271C, 0xA0030034, 0xA0030038, MGNO_STRIDE[0]),
        (1, 0x2720, 0x1C800050, 0x1C80007C, MGNO_STRIDE[1]),
        (1, 0x27EC, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x9B, 0x9C, 0x9E),
    instpic=0x42,
    sound_group=0x24,
)

# 4P: MP5 index 9, overlay 24, dir 0x55, picture 9, pages 0x2D, 0x2E, 0x30. Its own music wrappers (SStreamPlay
# 0x6BC, BGM 0x734, jingle 0x75C) and a two-argument one (0x784) nothing calls. Three MgScoreCreate calls, all
# with unit -1 (no unit sprite: the same in both, engine.VERIFIED). GWRecord id 1 (highest score wins).
DINGER_DERBY = Game(
    key="m510", rel="m510Dll", mp7_index=9, mg_type=MG_TYPE_4P, mp7_dir=0x55,
    data_numbers=148,               # m510.bin x52 (51 pairs, the dir); mgconst.bin x5; .data +0x140: 13 rows x 7 motions,
                                    # one per character (minikoopa's row repeats 3 times, as Mario's)
    not_numbers=((5, 0x354), (5, 0x364)),      # packed shorts (0x00280000, 0x0028001E), not daisymot.bin files
    music={0x97CC: 0x4E, 0xAD64: 0x86, 0xAFA4: 0x79, 0xAFD8: 0x7B},
    music_wrappers=(0x6BC, 0x734, 0x75C),
    unused_code=((0x784, 0x7B4),),
    words=(
        (1, 0x50C, 0x93630030, 0x9363002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0xAEC0, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x2D, 0x2E, 0x30),
    instpic=9,
    shared_dirs=(0xC3,),            # mgconst.bin files 49, 69, 70 (twins) and 48 (borrowed)
    sound_group=0x4C,
)

# 4P: MP5 index 0, overlay 15, dir 0x4C, picture 0, pages 0, 1, 3. Loads mariomot.bin files 0x40-0x43 in a loop (r28 =
# 0..3). One jingle with the track in a register (r23: 0x7B or 0x79). Calls the Mg actor setup but never MgActorExec.
CONEY_ISLAND = Game(
    key="m501", rel="m501Dll", mp7_index=0, mg_type=MG_TYPE_4P, mp7_dir=0x4C,
    data_numbers=17,                # m501.bin x9 (8 pairs, the dir); mariomot.bin x8 (4 in the loop, 7, 33, 48 twice)
    loop_sites=((0xB720, 4),),      # files 64 and 67 have twins (mario.bin 66, 67), 65 and 66 don't: all four appended
    record_sites=20,                # MP6's 0x48-byte particle records: two particle hooks, .text 0xA95C-0xADA8
    music={0x6A78: 0x35, 0x30CC: 0x86, 0x6C8C: 0x7B, 0x6C94: 0x79},
    music_indirect={0x6C9C: (0x6C8C, 0x6C94)},
    words=(
        (1, 0x2608, 0xA0030034, 0xA0030038, MGNO_STRIDE[0]),
        (1, 0x260C, 0x1C800050, 0x1C80007C, MGNO_STRIDE[1]),
        (1, 0x26D8, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x0, 0x1, 0x3),
    instpic=0,
    sound_group=0x16,
)

# 1v3: MP5 index 18, overlay 33, dir 0x5E, pictures 0x13, 0x12, 0x14 (three sub-games: GwSystem.subGameNo, or
# GlobalCounter % 3 when it is -1), pages 0x7D-0x81 (all five: the team's controls and a second help page).
MARIO_MECHS = Game(
    key="m519", rel="m519Dll", mp7_index=18, mg_type=MG_TYPE_1VS3, mp7_dir=0x5E,
    data_numbers=242,               # m519.bin x164 (file lists in .rodata, one pair); .rodata +0xC60: 13 rows x 6 motions,
                                    # one per character (minikoopa's row repeats 4 times)
    not_numbers=((4, 0x4C8), (4, 0x9F4), (4, 0xB28), (4, 0xE08)),  # packed shorts among floats, not daisy files
    record_sites=22,                # MP6's 0x48-byte particle records: three particle hooks, .text 0xCE5C-0xD090
    music={0x1470: 0x3E},
    words=(
        (1, 0x19C, 0xABC30036, 0xABC3003A, "GwSystem.subGameNo +0x36 -> +0x3A"),
        (1, 0x1EC, 0xABA30036, 0xABA3003A, "GwSystem.subGameNo +0x36 -> +0x3A"),
        (1, 0x185C, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
        (1, 0x18B0, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
        (1, 0x1904, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
        (1, 0x19A8, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x7D, 0x7E, 0x7F, 0x80, 0x81),
    instpic=0x13,
    subgames=((0x12, "movie/ys519_0.thp"), (0x14, "movie/ys519_2.thp")),
    sound_group=0x47,
)

# 4P: MP5 index 64, overlay 76, dir 0x89, picture 0x3F, pages 0x5F, 0x60, 0x62. Uses the Mg actor library: one
# player per character (MgPlayerCreate, actor at +4 of its object); the player record's fields are rewritten
# (engine.FIELDS). Its own music wrappers, as m504's.
FISH_UPON_A_STAR = Game(
    key="m565", rel="m565Dll", mp7_index=64, mg_type=MG_TYPE_4P, mp7_dir=0x89,
    data_numbers=220,               # m565.bin x129 (26 pairs, the dir, 102 .data words); .data +0x9B8: 13 rows x 7
                                    # motions, one per character (Mario's row repeats 3 times). The 51 0x00640000 words
                                    # (a short 100 before m565.bin numbers) and 0x003C0000 at .data +0x4 aren't
                                    # m525.bin / kinopiomdl2.bin files: those dirs aren't listed
    field_sites=13,                 # the player position (+0x2C -> +0x50) when it places players: .text 0x2800-0x2A10,
                                    # 0x7E10
    music={0x51C: 0x37, 0xFBCC: 0x79, 0xFC44: 0x7B},
    music_wrappers=(0xD50, 0xDC8, 0xDF0),
    unused_code=((0xE18, 0xE48),),
    words=(
        (1, 0xFB70, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x5F, 0x60, 0x62),
    instpic=0x3F,
    sound_group=0x43,
)

# 4P: MP5 index 62, overlay 74, dir 0x87, picture 0x3D, pages 0x55, 0x56, 0x58, 0x59 (a second help page, no second
# controls page). Uses the Mg actor library (a table of actors, MgPlayerCreate); player record fields: engine.FIELDS.
FLOWER_SHOWER = Game(
    key="m563", rel="m563Dll", mp7_index=62, mg_type=MG_TYPE_4P, mp7_dir=0x87,
    data_numbers=53,                # m563.bin x34; mgconst.bin x14 (files 32-45 in .data +0x0, the score sprite 49);
                                    # the player motion list at .data +0x34 (mariomot 0, 49, 1, 2 and mario.bin 115)
    field_sites=8,                  # player position (+0x2C -> +0x50) .text 0x1D84-0x1DE4, 0x2810-0x2858; collision
                                    # attributes (+0x84 -> +0x90) 0x22DC, 0x24EC
    music={0x2E80: 0x35},
    words=(
        (1, 0x30E0, 0x93630030, 0x9363002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0x370C, 0xAAA3002C, 0xAAA30028, "GwPlayer bonus +0x2C -> +0x28 (read)"),
        (1, 0x3744, 0xB323002C, 0xB3230028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    shared_dirs=(0xC3,),            # mgconst.bin (twins, or borrowed)
    inst_records=(0x55, 0x56, None, 0x58, 0x59),
    instpic=0x3D,
    not_fields=(0x26D8, 0x26E4, 0x4628, 0x4648),   # +0x3C of the game's own object (a counter, a value), not an actor
    sound_group=0x41,
)

# Batch 6 (docs/porting-minigames-mp5.md, section 8).
# 4P: MP5 index 5, overlay 20, dir 0x51, picture 5, pages 0x19, 0x1A, 0x1C (no second controls or help page).
LEAF_LEAP = Game(
    key="m506", rel="m506Dll", mp7_index=5, mg_type=MG_TYPE_4P, mp7_dir=0x51,
    record_sites=20,                # MP6's 0x48-byte particle records: particle hooks .text 0x8BC8-0x9264, and the loop at 0xBF9C
    data_numbers=127,               # m506.bin x31 (3 pairs, 28 .data words +0x0..), mgconst.bin x4 (files 50, 54, 63 have
                                    # twins, 53 is borrowed), mariomot.bin x1 pair; .data +0x380: 13 rows x 7 motions, one
                                    # per character (Peach's 6th is file 49, the others' 7; minikoopa's row repeats 4 times)
    not_numbers=((4, 0x284), (5, 0x4EC), (5, 0x4F4)),   # packed shorts (0x00280038, 0x00280034, 0x0028000F), not daisymot files
    shared_dirs=(0xC3,),            # mgconst.bin: the score unit sprites 54 (twin) and 53 (borrowed)
    music={0x2778: 0x3C, 0x81DC: 0x86, 0x832C: 0x7B, 0x83AC: 0x79, 0x83C4: 0x79},    # the game's music; the result jingles
    words=(
        (1, 0x770C, 0x93430030, 0x9343002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0x8410, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0x19, 0x1A, None, 0x1C, None),
    instpic=5,
    sound_group=0x1B,
)

# 1v3: MP5 index 16, overlay 31, dir 0x5C, picture 0x10, pages 0x73-0x76 (a second controls page).
FLATIATOR = Game(
    key="m517", rel="m517Dll", mp7_index=16, mg_type=MG_TYPE_1VS3, mp7_dir=0x5C,
    record_sites=119,               # MP6's 0x48-byte particle records: many particle hooks, whose particle data the game keeps in
    record_owners=(0x1E8, 0x5E4, 0xF3C, 0x1024C, 0x10C70, 0x13BB8, 0x1A884, 0x1B378),   # its own struct (+0x18)
    data_numbers=69,                # m517.bin x54 (20 pairs, one lone `lis`, 33 words in .rodata and .data), mariomot.bin
                                    # x12 (11 pairs and a lone `lis` = file 0, .text 0x1626C-0x16358) and mario.bin x3
    music={0xB188: 0x53, 0x4680: 0x86, 0xB3A4: 0x79},       # the game's music; the jingles
    words=(
        (1, 0x3BBC, 0xA0030034, 0xA0030038, MGNO_STRIDE[0]),
        (1, 0x3BC0, 0x1C800050, 0x1C80007C, MGNO_STRIDE[1]),
        (1, 0x3C8C, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
        (1, 0x186D8, 0xA803002C, 0xA8030028, "GwPlayer bonus +0x2C -> +0x28 (read)"),
        (1, 0x1871C, 0xB2E3002C, 0xB2E30028, "GwPlayer bonus +0x2C -> +0x28 (the winner's +10)"),
    ),
    inst_records=(0x73, 0x74, 0x75, 0x76, None),
    instpic=0x10,
    sound_group=0x53,
)

# 4P: MP5 index 2, overlay 17, dir 0x4E, picture 2, pages 0xA, 0xB, 0xD, 0xE (a second help page).
CHIMP_CHASE = Game(
    key="m503", rel="m503Dll", mp7_index=2, mg_type=MG_TYPE_4P, mp7_dir=0x4E,
    record_sites=24,                # MP6's 0x48-byte particle records: particle hooks
    record_skip=(0x140,),           # an array of the game's own, 0x44 bytes an entry (.text 0x140)
    data_numbers=64,                # m503.bin x40 (incl. the dir at .text 0xA854), mariomot.bin x8 (.data +0xA8, a motion list
                                    # for the player), mgconst.bin x16 (.data +0x660: files 32-45, the same list as m514's
                                    # and m563's; and the score sprite 49)
    shared_dirs=(0xC3,),            # mgconst.bin (twins, or borrowed)
    music={0x500: 0x51, 0x7A8: 0x51, 0xB0C: 0x51, 0xEC8: 0x51, 0x1180: 0x51, 0x14CC: 0x51, 0x1800: 0x51,
           0x31B0: 0x7B, 0x31EC: 0x79},     # the game's music (one call per round), the result jingles
    words=(
        (1, 0x3220, 0xAB63002C, 0xAB630028, "GwPlayer bonus +0x2C -> +0x28 (read)"),
        (1, 0x3250, 0xB383002C, 0xB3830028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
    ),
    inst_records=(0xA, 0xB, None, 0xD, 0xE),
    instpic=2,
    sound_group=0x18,
)

# 4P: MP5 index 13, overlay 28, dir 0x59, picture 0xD, pages 0x41, 0x42, 0x44.
TRIPLE_JUMP = Game(
    key="m514", rel="m514Dll", mp7_index=13, mg_type=MG_TYPE_4P, mp7_dir=0x59,
    record_sites=23,                # MP6's 0x48-byte particle records: particle hooks
    record_skip=(0x270, 0x7B64, 0x7BDC, 0x7C6C),    # arrays of the game's own, 0x44 bytes an entry (3 entries; one is kept in
                                                    # the slot of a hook model, +0x120)
    data_numbers=60,                # m514.bin x32, mariomot.bin x7 and mario.bin x1 (.data +0xB8: a motion list), mgconst.bin
                                    # x20 (.data +0x500: files 32-45 as in m503; MgScoreCreate's file 48 x4 (borrowed), 50, 54)
    shared_dirs=(0xC3,),            # mgconst.bin (twins, or borrowed)
    music={0x55C: 0x34, 0x84C: 0x86},       # the game's music; the result jingle (the game has no other)
    words=(
        (1, 0x8FC, 0xABA3002C, 0xABA30028, "GwPlayer bonus +0x2C -> +0x28 (read)"),
        (1, 0x92C, 0xB3C3002C, 0xB3C30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
        (1, 0x98C8, 0x93A30030, 0x93A3002C, "GwPlayer score +0x30 -> +0x2C"),
    ),
    inst_records=(0x41, 0x42, None, 0x44, None),
    instpic=0xD,
    sound_group=0x51,
)

# 4P: MP5 index 10, overlay 25, dir 0x56, picture 0xA, pages 0x32, 0x33, 0x35.
HYDROSTARS = Game(
    key="m511", rel="m511Dll", mp7_index=10, mg_type=MG_TYPE_4P, mp7_dir=0x56,
    record_sites=94,                # MP6's 0x48-byte particle records: particle hooks, whose particle data the game keeps in its own
    record_owners=(0x8818, 0x8CD4, 0x91E8, 0x950C, 0x17170, 0x1773C, 0x18674, 0x189DC),     # struct (+4 or +0x14)
    record_skip=(0x9A1C, 0x9C00, 0xA0E0, 0xA1B0, 0xA2BC, 0xA3B0, 0xA3CC, 0xA4EC, 0xA508, 0xAB70, 0xAB98, 0xAE74, 0xAE90,
                 0xB708, 0xB714, 0xB8D0, 0xB8DC, 0xBA84, 0xBA90, 0xBC78, 0xBC84),   # the game's own 0x44-byte entries
    data_numbers=60,                # m511.bin x59 (28 pairs, 31 .data words), mario.bin x1 (file 190, .text 0x10008)
    music={0x81A0: 0x35, 0x3660: 0x86, 0x82D0: 0x7B, 0x82D8: 0x79},     # the game's music; the result jingle (in a
    music_indirect={0x82E0: (0x82D0, 0x82D8)},                          # register: 0x7B or 0x79)
    words=(
        (1, 0x2B9C, 0xA0030034, 0xA0030038, MGNO_STRIDE[0]),
        (1, 0x2BA0, 0x1C800050, 0x1C80007C, MGNO_STRIDE[1]),
        (1, 0x2C6C, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner, unless practice)"),
        (1, 0x11170, 0x93640030, 0x9364002C, "GwPlayer score +0x30 -> +0x2C"),
        (1, 0x11194, 0x90C40030, 0x90C4002C, "GwPlayer score +0x30 -> +0x2C (cleared)"),
    ),
    inst_records=(0x32, 0x33, None, 0x35, None),
    instpic=0xA,
    sound_group=0x57,
)

# Batch 7 (docs/porting-minigames-mp5.md, section 8).
# 4P: MP5 index 75, overlay 87, dir 0x94, picture 0x4A, pages 0x69, 0x6A, 0x6B, 0x6C (a second controls page).
FROZEN_FRENZY = Game(
    key="m576", rel="m576Dll", mp7_index=75, mg_type=MG_TYPE_4P, mp7_dir=0x94,
    record_skip=(0xC270,),          # an array of the game's own, 0x44 bytes an entry (no particles in this game)
    field_loads=(0x744, 0xAB0, 0x1250, 0x1710, 0x1B18, 0x1F20, 0x2328, 0x26C4, 0x2CA4, 0x3D48, 0x3F00, 0x4344, 0x49C4,
                 0x49F8, 0x4A4C, 0x4AA8, 0x5720, 0x6150, 0x6188),  # records MgActorCreate returned, kept in the game's
                                # two tables (.bss +0x2CC and +0x2DC, four each); the players' (+0x3C) are found by the rewrite
    field_args=(0xFA0,),            # a collision callback: the record arrives in r3 (reads +0x84, +0x78, +0x80)
    shared_dirs=(0x32, 0xC3),       # effect.bin file 1 (.text 0x53D0) and mgconst.bin file 49 (.text 0xEB48), both built by
                                    # `lis; addi` so the survey missed them (unmapped they read kinopiko.bin and a model: a crash
                                    # in the data read, and the gem counts stayed 0)
    field_sites=89,                 # the player record's fields (engine.FIELDS): positions, the displacement vector (+0x50), the
                                    # collision attributes (+0x84, +0x78, +0x80); the six stored pointers (.text 0x19EC..0x2F80) are
                                    # temporaries of the big process function at 0x1550
    data_numbers=39,                # effect.bin x1, mgconst.bin x1, m576.bin x35 (19 pairs, the dir at .text 0x3398, 15 .data words +0x558), mariomot.bin x2
                                    # (.text 0x6304, 0x6334). Not data numbers: w03.bin (`lis 0x100; addi 4` = the model
                                    # attribute 0x1000004) and w03s.bin (0x01010000: byte flags), which the survey listed
    not_numbers=((5, 0x1B4),),      # packed shorts (0x00280000), not a daisymot.bin file
    music={0x53EC: 0x35},           # the game's music (no result jingle: the game ends on its own)
    words=(
        (1, 0x46AC, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for a winner)"),
        (1, 0x46E8, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (0 for a loser, unless practice)"),
        (1, 0x47D4, 0xB003002C, 0xB0030028, "GwPlayer 0 bonus +0x2C -> +0x28 (cleared, unless practice)"),
        (1, 0x47F8, 0xB0030134, 0xB0030130, "GwPlayer 1 bonus +0x134 -> +0x130 (cleared, unless practice)"),
        (1, 0x481C, 0xB003023C, 0xB0030238, "GwPlayer 2 bonus +0x23C -> +0x238 (cleared, unless practice)"),
        (1, 0x4840, 0xB0030344, 0xB0030340, "GwPlayer 3 bonus +0x344 -> +0x340 (cleared, unless practice)"),
    ),
    inst_records=(0x69, 0x6A, 0x6B, 0x6C, None),
    instpic=0x4A,
    sound_group=0x49,
)

# 2v2: MP5 index 73, overlay 85, dir 0x92, picture 0x48, pages 0xE1, 0xE2, 0xE4, 0xE5.
PANIC_PINBALL = Game(
    key="m574", rel="m574Dll", mp7_index=73, mg_type=MG_TYPE_2VS2, mp7_dir=0x92,
    record_sites=10,                # MP6's 0x48-byte particle records: particle hooks
    record_skip=(0x21C,),           # Hu3DGlobalLight[n] (0x44 bytes each in both), not a particle record
    shared_dirs=(0xC3,),            # mgconst.bin files 48 and 69 (.text 0x74C8, 0x7570; built by `lis; addi`, missed by the survey)
    data_numbers=47,                # m574.bin x40 (12 pairs, the dir at .text 0x20EC, 27 .data words), mariomot.bin x5 (.data +0xB0,
                                    # one motion list), mgconst.bin x2
    music={0x418: 0x54, 0x7D0: 0x86},       # the game's music; the result jingle
    words=(
        (1, 0x884, 0xABA3002C, 0xABA30028, "GwPlayer bonus +0x2C -> +0x28 (read)"),
        (1, 0x8B4, 0xB3C3002C, 0xB3C30028, "GwPlayer bonus +0x2C -> +0x28 (10 for the winners, unless practice)"),
    ),
    inst_records=(0xE1, 0xE2, None, 0xE4, 0xE5),
    instpic=0x48,
    sound_group=0x4F,
)

# A Battle in MP5 (index 35, overlay 50, dir 0x6F, picture 0x25, pages 0xF0, 0xF1, 0xF3), a 4P game here (user's choice: the
# winner is whoever has the most points, no ranks). The game still writes its dense ranks (0 best) at +0x28; the shim on its
# one HuAudSStreamFadeOut call (right after the ranking, engine.SHIMS) turns them into winners (+10), a draw if all four tie, and
# MgSeqWinnerSet's banner, which a 4P game has to show itself.
BILL_BLASTERS = Game(
    key="m536", rel="m536Dll", mp7_index=35, mg_type=MG_TYPE_4P, mp7_dir=0x6F,
    shim_calls=(0x8003C0A4,),       # HuAudSStreamFadeOut: the result shim (source.result_shim)
    record_sites=45,                # MP6's 0x48-byte particle records: particle hooks
    data_numbers=36,                # m536.bin x21 (the dir at .text 0x8D5C), mario.bin x1 and mariomot.bin x5 (.text 0xA7C4..), mgconst.bin
                                    # x15 (.data: files 32-45, as m503's list)
    shared_dirs=(0xC3,),            # mgconst.bin (twins, or borrowed)
    music={0x6444: 0x54, 0x2BC8: 0x86, 0x657C: 0x7B, 0x6584: 0x79},    # the game's music; the result jingles (one call,
    music_indirect={0x658C: (0x657C, 0x6584)},                        # the track in a register)
    words=(
        (1, 0x2104, 0xA0030034, 0xA0030038, MGNO_STRIDE[0]),
        (1, 0x2108, 0x1C800050, 0x1C80007C, MGNO_STRIDE[1]),
        (1, 0x21D4, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (10 for the players of a winners list that "
                                            "nothing fills, taken now the table type isn't Battle)"),
        (1, 0xB05C, 0x4082001C, 0x60000000, "the dense rank is stored in practice too (`bne` over the store -> nop): the "
                                            "result shim needs it to pick the winners, and clears it again in practice"),
        (1, 0xB074, 0xB0A3002C, 0xB0A30028, "GwPlayer bonus +0x2C -> +0x28 (the dense rank, 0 best: the result shim turns "
                                            "it into +10 for the winners and 0 for the rest)"),
    ),
    inst_records=(0xF0, 0xF1, None, 0xF3, None),
    instpic=0x25,
    sound_group=0x2F,
)

# Batch 8. 2v2 Bonus-mode game: MP5 index 79, overlay 90, dir 0x97, picture 0x4E, pages 0x17D, 0x17E, 0x180. Rare flag
# (0x80) dropped, as decided for Beach Volleyball and Ice Hockey.
ICE_HOCKEY = Game(
    key="m580", rel="m580Dll", mp7_index=79, mg_type=MG_TYPE_2VS2, mp7_dir=0x97, clear_flags=0x80,
    shim_calls=(0x8006C1C0,),       # MgSeqWinnerSet writes the winners' bonus (the game never does)
    record_sites=24,                # MP6's 0x48-byte particle records: particle hooks .text 0xD9D4-0xED08
    data_numbers=81,                # m580.bin x58 (the dir at .text 0x8414), mario.bin x5 and mariomot.bin x3 (.data +0x90), mgconst.bin
                                    # x4 (files 48 x3, 49), gamemes.bin x11 (.data +0x7F8: files 20-29 and 82, a table)
    shared_dirs=(0x34, 0xC3),       # gamemes.bin (files 20-30 have no MP6 twins: borrowed), mgconst.bin (49 twin, 48 borrowed)
    music={0x474: 0x54},            # the game's music (no result jingle)
    words=(),
    inst_records=(0x17D, 0x17E, None, 0x180, None),
    instpic=0x4E,
    sound_group=0x46,
)

# Batch 8: 2v2 Bonus-mode game: MP5 index 77, overlay 11 (its table row is a stub), dir 0x48, picture 0x4C, pages 0x178, 0x179,
# 0x17B. Rare flag (0x80) dropped, as decided for Beach Volleyball and Ice Hockey.
BEACH_VOLLEYBALL = Game(
    key="m433", rel="m433Dll", mp7_index=77, mg_type=MG_TYPE_2VS2, mp7_dir=0x48, clear_flags=0x80,
    record_sites=46,                # particle hooks (the data above): MP6's 0x48-byte records
    record_skip=(0x274, 0xF260),    # Hu3DGlobalLight[n] (0x44 bytes each in both); the hook's first-call loop (below)
    data_numbers=90,                # m433.bin x75 (the dir at .text 0xC868, a compare at 0x5DB8, 26 pairs, 24 .data words), effect.bin
                                    # x1 (file 2), mgconst.bin x4 (file 49 x3, a dir close), gamemes.bin x11 (.data +0x7B0: files 20-29, 82)
    shared_dirs=(0x32, 0x34, 0xC3), # effect.bin file 2, gamemes.bin (files 20-29 have no MP6 twins: borrowed), mgconst.bin
    music={0x1460: 0x35, 0x1E64: 0x79},     # the game's music; the result jingle
    words=(
        (1, 0xF240, 0x3BDF0048, 0x83DF0048, "particle hook init loop: `addi r30, r31, 0x48` (the address of the array pointer: MP5 "
                                            "writes into the heap after the header) -> `lwz r30, 0x48(r31)` (the first record)"),
        (1, 0xF260, 0x3BDE0044, 0x3BDE0048, "the same loop's stride, 0x44 -> MP6's 0x48 record"),
        (1, 0x470, 0x3800000F, 0x38000007, "Bonus points to win: the default for an unset value, 15 -> 7 (the user's choice)"),
        (1, 0x1F24, 0xAA63002C, 0xAA630028, "GwPlayer bonus +0x2C -> +0x28 (read)"),
        (1, 0x1F64, 0xB2C3002C, 0xB2C30028, "GwPlayer bonus +0x2C -> +0x28 (+10 for each winner, unless practice)"),
    ),
    inst_records=(0x178, 0x179, None, 0x17B, None),
    instpic=0x4C,
    sound_group=0x0C,
)

GAMES = (PUSHY_PENGUINS, COUNTDOWN_POUND, SKY_SURVIVOR, SHY_GUY_SHOWDOWN, FIGHT_CARDS, NIGHT_LIGHT_FRIGHT, HOTEL_GOOMBA, CHOMP_ROMP,
         TUBE_IT_OR_LOSE_IT, DINGER_DERBY, CONEY_ISLAND,
         MARIO_MECHS, FISH_UPON_A_STAR, FLOWER_SHOWER,
         LEAF_LEAP, FLATIATOR, CHIMP_CHASE, TRIPLE_JUMP, HYDROSTARS,
         PANIC_PINBALL, BILL_BLASTERS, FROZEN_FRENZY, ICE_HOCKEY, BEACH_VOLLEYBALL)
