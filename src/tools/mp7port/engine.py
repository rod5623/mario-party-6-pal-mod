"""MP7 -> MP6 engine facts shared by every ported minigame. Each entry was checked by hand (side-by-side
disassembly of both DOLs); plans/mp7-minigames/README.md has the method and the evidence."""
from dataclasses import dataclass

from tools.lib.minigames import NEW_BASE

MP6_SDA, MP7_SDA = 0x802E4E00, 0x8031CF40          # r13 (_SDA_BASE_) in each DOL

# Calls that mp7_rel_coverage rates "near" or "missing", checked to be the same function:
# MP7 address -> (MP6 address, why).
VERIFIED = {
    0x80003458: (0x80003458, "memset: MP6 has a second copy at 0x80003590 (another __fill_mem) that the matcher "
                             "can't tell apart; this one calls the same __fill_mem as MP7's"),
    0x80008DD4: (0x80008DD4, "HuDataSelHeapReadNum: same code, other data addresses"),
    0x800263B0: (0x80025A08, "Hu3DModelCreate: same code (MP7 two words longer)"),
    0x80026CB4: (0x800262D4, "Hu3DModelKill"),
    0x80027048: (0x8002664C, "Hu3DModelAllKill"),
    0x80027178: (0x80026764, "Hu3DModelPosSet (guarded)"),
    0x800271C4: (0x80026794, "Hu3DModelPosSetV (guarded)"),
    0x80027258: (0x8002680C, "Hu3DModelRotSet (guarded)"),
    0x80027338: (0x800268B4, "Hu3DModelScaleSet (guarded)"),
    0x800274CC: (0x800269EC, "Hu3DModelAttrSet (guarded)"),
    0x80027544: (0x80026A48, "Hu3DModelAttrReset (guarded)"),
    0x80027680: (0x80026B68, "Hu3DModelCameraSet (guarded)"),
    0x800276C4: (0x80026B90, "Hu3DModelLayerSet (guarded)"),
    0x80027F70: (0x80027420, "Hu3DModelHookSet(model, joint name, hook model)"),
    0x80028074: (0x8002750C, "Hu3DModelHookReset"),
    0x8002EC68: (0x8002CCC4, "Hu3DMotionShiftSet"),
    0x8005F5AC: (0x8005B744, "CharMotionCreate(char, data number): MP7's character table has one more row"),
    0x8005F9D4: (0x8005BB48, "CharMotionDataClose"),
    0x800603B4: (0x8005C50C, "CharMotionSet"),
    0x80060624: (0x8005C77C, "CharModelItemHookGet(char, bits, n): table[char * 5 + n], same names"),
    0x800607A8: (0x8005C954, "CharMotionShiftSet"),
    0x8006E62C: (0x8006A7B0, "_CheckFlag (flag ids differ: FLAGS)"),
    0x80073530: (0x8006F0AC, "MgTimerCreate(pos)"),
    0x80076DBC: (0x80072388, "MgSeqWinnerSet(c0..c3): MP7 also sets four MP7-only halfwords; "
                             "all -1 is MgSeqDrawSet in both"),
    0x80085C80: (0x80080F64, "MgPlayerCreate"),
    # Kart Wheeled (m714)
    0x80023AC4: (0x8002339C, "Hu3DModelObjMtxGet: MP7 adds a check on the object"),
    0x80026700: (0x80025D50, "Hu3DModelLink: MP7 returns -1 for a model id outside 0..0x1FF (MP6 doesn't check)"),
    0x800272A4: (0x8002683C, "Hu3DModelRotSetV (guarded)"),
    0x80048CC8: (0x80047864, "MgScoreBoxCreateCharMulti(4 args): MP7 passes a 5th, 0, to its callee"),
    # Bowser trio (m763-m765)
    0x8002E6E8: (0x8002C628, "Hu3DMotionKill (guarded: MP7 returns 0 for an id outside 0..0x17F)"),
    0x8005B2D8: (0x800576F4, "CharModelCreate(char, flags): flags 1/2/4 pick mdl0-mdl2 in both, anything else "
                             "mdl3 in MP6; MP7's flag 8 picks mdl2b, which MP6 lacks (SHIMS: it becomes 4)"),
    0x800600A4: (0x8005C218, "CharModelKill: MP7 loops over 15 characters, MP6 14; -1 = all in both"),
    0x80063C84: (0x8005FE08, "CharModelStepSet: same code, character struct 0xDC (MP6 0xD8)"),
    0x80065448: (0x800615A0, "CharModelVoicePanSet: same code, other struct stride"),
    0x80065474: (0x800615CC, "CharModelVoiceVolSet: same code, other struct stride"),
    0x8006E424: (0x8006A5A8, "omGameSysInit: clears each game's own GwPlayer fields (8 players in MP7, 4 in MP6)"),
    0x80076FBC: (0x80072490, "MgSeqModeHookAdd: same code, other MgSeq work offsets"),
    # The other 4P games (m701-m711). Character functions: same code, character struct 0xDC (MP6 0xD8), and the
    # loops over characters run to 15 (MP6 14).
    0x8006064C: (0x8005C7F8, "CharMotionTimeSet"),
    0x80060698: (0x8005C844, "CharMotionTimeGet"),
    0x800606DC: (0x8005C888, "CharMotionMaxTimeGet"),
    0x80060720: (0x8005C8CC, "CharMotionEndCheck"),
    0x80060764: (0x8005C910, "CharMotionShiftIDGet"),
    0x8006082C: (0x8005C9D8, "CharMotionShiftTimeGet"),
    0x80060870: (0x8005CA1C, "CharMotionSpeedSet"),
    0x80060910: (0x8005CABC, "CharModelAttrSet"),
    0x8006095C: (0x8005CB08, "CharModelAttrReset"),
    0x80060CB8: (0x8005CE30, "CharModelHookDustCreate"),
    0x800624D4: (0x8005E64C, "CharModelVoiceFlagSet"),
    0x80062584: (0x8005E6FC, "CharMotionUpdateSet"),
    0x80063E70: (0x8005FFF4, "CharModelLandDustCreate"),
    0x8006418C: (0x80060310, "CharModelLandDustCreateStep: also plays its own (engine) sound ids"),
    0x80065018: (0x8006119C, "CharModelCryCreate(char, yOfs, ofsY): MP7 builds the effect inline"),
    0x8006659C: (0x80062720, "CharAttrGet"),
    0x8002910C: (0x8002847C, "Hu3DCameraMotionOn (guarded)"),
    0x80029174: (0x800284CC, "Hu3DCameraMotionStart (guarded: MP7 checks the id after one store; skipping it all "
                             "is safer)"),
    0x80029268: (0x80028590, "Hu3DCameraMotionOff (guarded)"),
    0x80028C78: (0x80028040, "Hu3DModelCameraInfoSet(model, cameraBit): MP7 stores upRot in every camera of the "
                             "mask, MP6 in Hu3DCamera[mask] (MP6's own bug; the ports pass masks up to 0xF)"),
    0x80024E64: (0x80024730, "Hu3DModelObjDrawInit: MP7 picks the cull mode from a display-mode variable first"),
    0x80046180: (0x80044488, "GameMesCreate: reads GwSystem.mgNo (+0x40 in MP7, +0x38 in MP6)"),
    0x80048C00: (0x800477E4, "MgScoreBoxCreate(sizeX, sizeY): MP7's ScoreBoxCreate takes a 5th arg, 1 here"),
    0x80048C7C: (0x8004781C, "MgScoreBoxCreateChar: MP7 forces sizeY 0x30 (ARG_CHECKS)"),
    0x80082BB8: (0x8007E08C, "ColMapPolyGet(start, end, mask, out, 4 optional outs): same outputs"),
    # MgScore: MP7's struct keeps the value as a float and moves the flags 4 bytes; the object comes from MP6's
    # MgScoreCreate, so MP6's accessors are the right ones.
    0x8007494C: (0x80070458, "MgScoreCreate(digits, data, mode): MP7 swaps the mgconst digits for one language"),
    0x80074EF8: (0x800708C8, "MgScoreValueSet(score, int)"),
    0x80074FB8: (0x800708E0, "MgScorePosSet"),
    0x80075038: (0x80070960, "MgScoreTPLvlSet"),
    0x80075054: (0x8007097C, "MgScoreColorSet(score, r, g, b)"),
    0x8007506C: (0x80070994, "MgScoreMaxDigitSet"),
    0x800750B4: (0x800709CC, "MgScoreDispOn"),
    0x800750C8: (0x800709E0, "MgScoreDispOff"),
    # Battle games (m749, m756)
    0x80066308: (0x8006248C, "CharEffectWarnCreate(char, ofsY): same code, character struct 0xDC (MP6 0xD8)"),
    0x800608BC: (0x8005CA68, "CharMotionStartEndSet(char, start, end): same code, other struct stride"),
    0x80074F3C: (0x800708C8, "MgScoreValueSet(score, int) that also sets MP7's 'changed' flag (+0x54 of the "
                             "score's work): MP6 has no such flag"),
    0x80075008: (0x80070930, "MgScore +0x18/+0x1C float pair setter (same fields, MP6 dirty flag +0x4C)"),
    # Ice Moves (m738)
    0x800750DC: (0x800709F4, "MgScorePriSet(score, pri): same code on MP7's fields (+4) and 9 digits (MP6 8)"),
}

# MP7-only functions the step writes a small MP6 version of (tools.mp7port.shims).
SHIMS = {
    0x80048F9C: "MgScoreBoxColorNoSet(group, n): MgScoreBoxColorSet with colour n of MP7's 5-entry table",
    0x8005B2D8: "CharModelCreate(char, flags): flag 8 alone (MP7's mdl2b, a variant of mdl2) becomes 4 (mdl2)",
}
# GWRecordSet/Get: the same code as MP6's (exact matches), but MP7's ids are MP7 game numbers, and MP6's 8 slots are
# its own games' records: m714 (id 3), m704 (0) and m706 (1) wrote MP6's m638, m606 and m608 records, and m756 (0xB)
# wrote past the array into GwCommon.charPlayNum (saved). They go to minigame_port.record_shim's table instead.
GW_RECORD_SET, GW_RECORD_GET = 0x8003E958, 0x8003E9AC
# Start values. m704, m706, m714 keep the lowest time (`bge` skips the store). The timer counts in 1/50 s and shows
# minutes:seconds:hundredths (MgTimer display, 0x8006FBB0: value / 3000 minutes, remainder / 50 seconds, rest * 2
# hundredths). m704 and m714 start at what they read before, MP6's defaults for slots 0 and 3 (gamework.c: 60*60 =
# 72.00 s). m706 (Snow Ride) starts at 35.00 s = 1750 (the user's choice; the old 1080 was MP6's slot 1 default,
# 21.60 s). m756 keeps the highest (0 is right).
GW_RECORDS = {0: 3600, 1: 1750, 3: 3600, 0xB: 0}
MP7_SCOREBOX_COLORS = bytes.fromhex("ff0f14ff1097ffff00f60cfffce419ffffffffff")   # MP7 0x80244C70: red, blue,
                                                                                 # green, yellow, white (RGBA)
MP6_SCOREBOX_COLOR_SET = 0x80047B08     # MgScoreBoxColorSet(group, r, g, b)
# A lone `lis rD, dir` (file 0) can't point at an appended file: for these MP7 dirs it uses the MP6 dir's own
# file 0 instead. MP7 dir -> MP6 dir.
FILE0_STANDINS = {
    0xBC: 0x9B,     # mariomot.bin file 0, the idle motion: byte-identical for some characters, retouched in MP7
}                   # for others (Peach's is 59% the same bytes)
# mariomot.bin files (MP6 numbering) that MP6's engine gives sounds or effects by motion number (the cases of
# charman.c UpdateCharAnim: 1/2 steps and dust, 6 the win voice, 17 a knock-off scream, 20 burnt, 21/22 dizzy
# birds, ...). A game's motion of one of these that loads from <char>.bin (an appended MP7 motion, or an MP6
# model-archive copy) is tagged with the number in CharMotionCreate (apply_mp7_minigames_patch MOTION_HOOK).
ENGINE_MOTIONS = frozenset({
    1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 15, 16, 17, 18, 20, 21, 22, 24, 25, 27, 29, 30, 34, 35, 36, 37, 38, 39, 40,
    41, 42, 43, 46, 50, 52, 53, 56, 58, 64, 68, 69, 96, 97, 105, 106, 109, 111, 117, 118,
})

# MP7-only features with no MP6 counterpart: their calls go to a stub that returns 0.
STUBS = {
    0x8002D1CC: "a full-screen effect on/off (allocates 256x256 and 320x240 buffers; m703)",
    0x8002D2E4: "that effect's strength (float)",
    0x8002D2EC: "that effect's second buffer on/off",
    0x80075088: "MgScore +0x40 (a display option MP6's MgScore lacks; m756 passes 2)",
}

# Arguments that must hold a value MP6 treats the same: MP7 function -> (register, mask, value): the `li` shortly
# before each call must give value & mask == expected.
ARG_CHECKS = {
    0x80048C7C: (4, 0xFFFF, 0x30),  # MgScoreBoxCreateChar: MP7 always uses height 0x30, MP6 the argument
    0x80048CC8: (4, 0xFFFF, 0x30),  # MgScoreBoxCreateCharMulti: the same
}

# MP7 functions that return at once for an id out of range (MP7 checks it, MP6 doesn't): MP7 address -> the id
# limit. Calls to them go through a guard thunk (apply_mp7_minigames_patch.py) that returns 0 for an id outside
# 0..limit-1, else branches to the MP6 function (engine.VERIFIED). The setters return nothing, so the 0 is unused.
MODEL_IDS, MOTION_IDS = 0x200, 0x180
GUARDED = {
    0x80027178: MODEL_IDS,      # Hu3DModelPosSet
    0x800271C4: MODEL_IDS,      # Hu3DModelPosSetV
    0x80027258: MODEL_IDS,      # Hu3DModelRotSet
    0x800272A4: MODEL_IDS,      # Hu3DModelRotSetV
    0x80027338: MODEL_IDS,      # Hu3DModelScaleSet
    0x800274CC: MODEL_IDS,      # Hu3DModelAttrSet
    0x80027544: MODEL_IDS,      # Hu3DModelAttrReset
    0x80027680: MODEL_IDS,      # Hu3DModelCameraSet
    0x800276C4: MODEL_IDS,      # Hu3DModelLayerSet
    0x8002E6E8: MOTION_IDS,     # Hu3DMotionKill (returns 0 in MP7)
    0x8002910C: MODEL_IDS,      # Hu3DCameraMotionOn
    0x80029174: MODEL_IDS,      # Hu3DCameraMotionStart
    0x80029268: MODEL_IDS,      # Hu3DCameraMotionOff
}

# Sound effect players: MP7's ids mean other sounds in MP6, so their calls go to a sound shim entry
# (apply_mp7_minigames_patch.py) that maps the id and then jumps to the MP6 function.
# MP7 -> (MP6, the register holding the id): r3 for HuAudFX*, r4 for the character players (char, id), whose ids
# are Mario's voice ids (the engine moves them to the character's).
SOUND_PLAY = {
    0x80042138: (0x80040070, 3),    # HuAudFXPlay
    0x800421C4: (0x800400FC, 3),    # HuAudFXPlayPan(id, pan)
    0x8004221C: (0x80040154, 3),    # HuAudFXPlayVolPan
    0x800422F8: (0x80040230, 3),    # HuAudFXPlayDelayPan(id, pan, delay)
    0x80042334: (0x8004026C, 3),    # HuAudFXPlayDelayVolPan(id, vol, pan, delay)
    0x80043ACC: (0x80041B70, 4),    # CharFXPlay(char, id): MP7 calls its CharFXPlayVolPan(char, id, 0x7F, 0x40)
    0x80043B40: (0x80041E78, 4),    # CharFXPlayPan(char, id, pan)
    0x80043B7C: (0x800419F4, 4),    # CharFXPlayVolPan(char, id, vol, pan) (identical code)
    0x8005D5B0: (0x80059854, 4),    # _CharFXPlay(char, id, voiceFlag)
}
# Character voices: MP7's voice block keeps MP6's order (MP7 Mario 0x1FB+n = MP6 MSM_SE_CHARVOICE_MARIO 573+n, the
# same samples for n = 0..19 except +3, a hurt cry recorded anew; +20..23 are silent placeholders in MP7). The
# sound table maps these Mario ids; MP6's CharFXPlay* turn them into the character's own voice.
MP7_CHAR_VOICES, MP6_CHAR_VOICES, CHAR_VOICE_COUNT = 0x1FB, 573, 20
FX_PLAY = 0x80042138
# Every MP6 function that plays a sound by id: a game reaching one of these other than through SOUND_PLAY is an
# error (add it to SOUND_PLAY first). HuAudFX* (id in r3), then CharFX* and PlayerFX* (id in r4).
MP6_SOUND_PLAYERS = {0x80040070, 0x800400B4, 0x800400FC, 0x80040154, 0x800401BC, 0x800401F4, 0x80040230,
                     0x8004026C, 0x800406AC,
                     0x800418FC, 0x8004194C, 0x800419F4, 0x80041B70, 0x80041CF0, 0x80041E78, 0x80042000,
                     0x800421A8, 0x80042344, 0x800424E8, 0x8004268C, 0x80059854}
# Music: the id (`li r3, track` just before the call) is a MP6_Str.pdt track in both games. Every call must have
# its site listed in games.Game.music, or be inside one of games.Game.music_wrappers. MP7 addresses.
MUSIC_PLAY = {
    0x80042E30,                 # HuAudBGMPlay (channel 0)
    0x80042D44,                 # HuAudSStreamPlay (channel 0)
    0x80042F1C,                 # HuAudJinglePlay (channel 2)
    0x80042B54,                 # HuAudSStreamChanPlay(track, channel)
}
# A music wrapper: the game's own function that passes its first argument straight to a music player.
MUSIC_WRAPPER = (
    0x9421FFF0,                 # stwu r1, -0x10(r1)
    0x7C0802A6,                 # mflr r0
    0x90010014,                 # stw r0, 0x14(r1)
    0xB0610008,                 # sth r3, 8(r1)
    0xA8610008,                 # lha r3, 8(r1)
)                               # then bl <MUSIC_PLAY>
MUSIC_WRAPPER_CALL = 4 * len(MUSIC_WRAPPER)


@dataclass(frozen=True)
class DataMap:
    name: str
    mp7: int
    size: int
    mp6: int
    base_only: bool = False     # the layouts differ: only the base address may be relocated (games.py fixes the
                                # field accesses), any other addend is an error


DATA = (
    DataMap("GwPlayerConf", 0x802B3748, 8 * 0xA, 0x80282E48),        # same 0xA layout; MP7 has 8 entries
    DataMap("GwPlayer", 0x802B3798, 8 * 0x110, 0x80282E70, base_only=True),   # stride 0x110 (MP6 0x108)
    DataMap("&Hu3DData", MP7_SDA - 0x72D0, 4, MP6_SDA - 0x7358),      # the model array pointer (same 0x134 layout)
    DataMap("MgDataTbl", 0x8025F28C, 0x7C * 92, NEW_BASE, base_only=True),  # same layout; other indices
    # pad state: HuPadRead is the same code at the same address in both DOLs, with the same offsets
    DataMap("HuPad sdata (DStkDown..Btn)", 0x80315A5C, 0x38, 0x802DD8BC),   # MP7 r13-0x74E4 = MP6 r13-0x7544
    DataMap("HuPad bss (StkXf, StkYf, ...)", 0x8029A480, 0x90, 0x80269EC0),  # HuPadRead's r30 base in both
    # Bowser trio (tools.scripts.mp7_data_map: every site in an exactly matched function agrees)
    DataMap("Hu3DCamera", 0x802ADAF0, 16 * 0x58, 0x8027D530),       # HU3D_CAMERA[16], 0x58 each in both
    DataMap("fontcolor", MP7_SDA - 0x7458, 4, MP6_SDA - 0x74B8),      # printfunc.c, read by print8
    # 4P games (m701-m711); found with tools.scripts.mp7_data_map, checked in symbols.txt / the decomp
    DataMap("__files", 0x80292668, 4 * 0x50, 0x80262B68),            # stdio FILE[4]: games fprintf to +0xA0 (stderr)
    DataMap("GwSystem", 0x802B4018, 0x2C8, 0x80283290, base_only=True),   # MP7 0x2C8, MP6 0x2C0; mgNo +0x40 -> +0x38
    DataMap("GwCommon (+0..+7)", 0x802B42E0, 8, 0x80283550),        # byte 6's flags read by GameMesCreate in both
    DataMap("Hu3DShadowBuf", 0x802AE704, 16 * 0x9C, 0x8027E144),     # HU3D_SHADOW[16]
    DataMap("Hu3DGlobalLight", 0x802AF474, 8 * 0x44, 0x8027EB74),    # 0x44 per light in both
    DataMap("Hu3DLocalLight", 0x802AF694, 48 * 0x44, 0x8027ED94),
    DataMap("CRot, Center, CRotM, CenterM, CZoomM", 0x802B5AE0, 0x1D8, 0x80284160),   # the same order and sizes
    DataMap("__float_nan, __float_huge", 0x803155F0, 8, 0x802DD460),
    DataMap("omSysExitReq", 0x80315CDA, 2, 0x802DDB12),
    DataMap("CZoom", 0x80315D34, 4, 0x802DDB6C),
    # MP7's Free Play length choice (1-3, written by mgfreedll/mgdecadll); MP6's Free Play has none, so a halfword
    # that stays 0 (the game's default, the same as choice 1). apply_mp7_minigames_patch keeps it zero.
    DataMap("MP7 Free Play length choice", 0x80315EF2, 2, 0x8030269C),
)

# Data relocations that point at MP7 code (callbacks passed by address): MP7 -> MP6.
CODE_POINTERS = {
    0x8003F640: 0x8003D578,     # omOutView
    0x8003FBE8: 0x8003DB20,     # omOutViewMulti (identical code)
    0x8005F938: 0x8005BAAC,     # CharMotionKill (only the character struct stride differs)
    0x8000FE88: 0x8000F914,     # HuSprAnimKill (identical code)
}

# Flag ids passed to _CheckFlag. MP7 added a flag in group 1, so MP7 0x1000C-0x10010 are MP6's ids minus one
# (counted over both DOLs: MP6 checks 0x1000E 72 times and 0x1000F 29 times, MP7 0x1000F 69 and 0x10010 22).
FLAG_FUNCTIONS = (0x8006E62C,)  # MP7 _CheckFlag
FLAGS = {
    0x10010: 0x1000F,           # FLAG_MG_PRACTICE
    0x1000F: 0x1000E,           # FLAG_BOARD_TUTORIAL
    0x30002: 0x30002,           # FLAG_INST_DECA: group 3 isn't shifted (both DOLs check 0x30002 twice)
    0x30004: 0x30004,           # set by Free Play and mic mode, cleared by Minigame Mode and the mode select, read by
                                # the instruction screen: the same modules in both games
}
