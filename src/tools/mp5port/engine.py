"""What every Mario Party 5 (GP5P01) game shares when it runs on MP6 PAL's engine: hand-checked calls, data
bases, sound and music players, flags (plans/mp5-minigames/README.md has the audit).

"Checked" below means a side-by-side of both DOLs with relocated fields masked and MP5's Hu3DData array loads
(`lis/addi 0x8021D030`) set against MP6's pointer load (`lwz -0x7358(r13)`); "same code" = no other difference.
"""
from tools.lib.minigame_port import SECTION15_PORTS
from tools.lib.minigames import NEW_BASE
from tools.lib.port_sources import MP6_SDA
from tools.mp7port import engine as mp7_engine
from tools.mp7port.engine import DataMap
from tools.mp7port.translate import ArrayMap, FieldMap, RecordMap

MP5_SDA = 0x802AEF20

# Calls the matcher rated "near" or "missing", or matched to the wrong copy, checked by hand.
VERIFIED = {
    0x80008444: (0x80008DD4, "HuDataSelHeapReadNum(data, num, heap): the matcher picked the 2-argument "
                             "HuDataSelHeapRead; same arguments and code as ReadNum, MP5 adds debug prints"),
    0x80007CD8: (0x80008638, "HuDataReadNum(data, num): the matcher picked HuDataRead (one argument); the code is the same as "
                             "MP6's ReadNum (MP6 adds a call after the read, MP5 debug prints). m433 passes num = 0x1000000"),
    0x8013D3E8: (0x800997E8, "DCStoreRange: identical code (dcbst loop, sync)"),
    0x8003C5FC: (0x8003CD84, "HuAudSndGrpSetSet(group), m433's own load of its sound group: a stub (an empty MP6 function, "
                             "`blr`). The overlay hook (bank swap) has already loaded the game's group, and MP6's would "
                             "load MP6's group of that number"),
    0x80021C20: (0x80025A08, "Hu3DModelCreate: MP6 also sets model +5 to 0xFF and +0x24 earlier"),
    0x800222F4: (0x800260F8, "Hu3DHookFuncCreate: MP6 also sets model +5 to 0xFF"),
    0x801767D4: (0x800F8654, "fmod (MSL wrapper): the matcher can't tell the 8-word math wrappers apart (masked code is "
                             "identical) and picked exp (0x800F8634) by order; the wrapper's callee is the same code as "
                             "MP6's fmod implementation (0x800F56C0). m504's angle wrap (fmod(target - heading, 360)) called "
                             "exp, overflowed and made every player position NaN (black screen). acos, asin, atan2 were "
                             "checked the same way and are right (tests/test_mp5port.py)"),
    0x8000AA48: (0x8000B4CC, "HuMemDirectMallocNum: masked code is identical to HuMemDirectTailMallocNum (0x8000B59C), "
                             "which the matcher also picks; the head variant, as m505 uses it (the two come in "
                             "this order in both DOLs)"),
    0x80021F64: (0x80025D50, "Hu3DModelLink: MP6 also copies the source's heap-block owner tag, sets model +5 to 0xFF and "
                             "+0x24 earlier; otherwise the same"),
    0x800224CC: (0x800262D4, "Hu3DModelKill: MP6 first calls Hu3DModelDieKill for a model with attr bit 0x08000000 "
                             "(never set by MP5's games, checked for m542); otherwise the same"),
    0x8002295C: (0x80026794, "Hu3DModelPosSetV: same code"),
    0x800229D0: (0x8002683C, "Hu3DModelRotSetV: same code"),
    0x8002D64C: (0x80031C14, "Hu3DTexScrollCreate: same code"),
    0x80058EAC: (0x8005FFF4, "CharModelLandDustCreate: same code"),
    0x8001F834: (0x8002339C, "Hu3DModelObjMtxGet: same code; MP6's error strings are addressed from one base"),
    0x800242E0: (0x800283F8, "Hu3DModelCameraCreate: same code"),
    0x800243C0: (0x800284CC, "Hu3DCameraMotionStart: same code"),
    0x80023298: (0x800273F0, "Hu3DModelAmbSet: same code"),
    0x80023474: (0x800275B8, "Hu3DModelHookObjReset: same code"),
    0x800281B8: (0x8002C628, "Hu3DMotionKill: same code"),
    0x8002ED9C: (0x800334F8, "Hu3DParManCreate: same code on MP6's 0x48-byte particle record"),
    0x8002F0EC: (0x80033840, "Hu3DParManKill: same code on MP6's 0x48-byte particle record"),
    0x80042248: (0x800477E4, "ScoreBoxCreate(w, h): MP6's MgScoreBoxCreate(w, h) = ScoreBoxCreate(w, h, 0, 0) builds "
                             "the same one-sprite box from mgconst.bin files 46 and 47 and returns the sprite group; "
                             "MP6 also raises a width or height under 0x30 to 0x30"),
    0x800423D0: (0x80047B4C, "MgScoreBoxTPLvlSet(group, level): MP5 sets sprite 0, MP6 the group (one sprite)"),
    0x8004243C: (0x80047BB4, "MgScoreBoxDispSet(group, show): MP5 sets or resets attribute 4 on sprite 0, MP6 on the "
                             "group (one sprite)"),
    0x80054A54: (0x8005BB48, "CharMotionDataClose: MP5 checks 13 characters, MP6 14 (ids 0-9 are the same)"),
    0x80055D2C: (0x8005CE30, "CharModelHookDustCreate: same code"),
    0x8005652C: (0x8005DA90, "CharEffectSmokeCreate(char, pos): MP6's wrapper calls CreateScale with scale 1.0, and "
                             "MP5's size constant 20.0 is MP6's scale constant 20.0"),
    0x8005A2C0: (0x80061870, "CharLoseVoicePlay(char): plays MP6's own lose voice (voice ids differ inside)"),
    0x8006AD6C: (0x80070F14, "the Mg sequence start (copies the game's 0x28-byte setup struct, makes the process): "
                             "same code, MP6 gives the process a 0x5000 stack (MP5 0x3000)"),
    0x8000CBB4: (0x8000DA98, "HuPrcChildCreate: same code, MP6's default stack is 0x1000 (MP5 0x800)"),
    0x80020D04: (0x800247C8, "Hu3DModelObjDraw: same code"),
    0x80021BCC: (0x8002591C, "Hu3DLayerHookSet(layer, hook): MP5 keeps one hook per layer, MP6 one per camera and layer; "
                             "MP6's call sets the layer's hook for all 16 cameras, which is MP5's behaviour"),
    0x80022CAC: (0x80026BF8, "Hu3DModelObjPtrGet: same code"),
    0x80023068: (0x80026FA0, "Hu3DModelShadowDispOn: same code"),
    0x8002309C: (0x80026FD0, "Hu3DModelShadowDispOff: same code"),
    0x80023158: (0x80027084, "Hu3DModelShadowMapObjSet: same code"),
    0x80023214: (0x80027370, "Hu3DModelShadowMapReset: same code"),
    0x800236A8: (0x800277D4, "Hu3DModelReflectTypeSet: same code"),
    0x80024494: (0x80028590, "Hu3DCameraMotionOff: same code"),
    0x80028AA4: (0x8002CEB4, "Hu3DMotionShapeSet: same code (float constants 0.0 and 1.0 in both)"),
    0x80028B60: (0x8002CF5C, "Hu3DMotionShapeIDGet: same code"),
    0x80028B7C: (0x8002CF74, "Hu3DMotionShapeSpeedSet: same code (stores the speed at +0x98)"),
    0x80028BA8: (0x8002CF9C, "Hu3DMotionShapeTimeSet: same code (sets attribute 0x2000000, stores the time at +0x94); "
                             "the matcher picked unrelated functions"),
    0x80028BE4: (0x8002CFE8, "Hu3DMotionShapeMaxTimeGet: same code"),
    0x80028C28: (0x8002D028, "Hu3DMotionShapeStartEndSet: same code (+0x9C, +0xA0)"),
    0x800292B8: (0x8002D67C, "Hu3DMotionShiftStartEndSet: same code (+0x8C, +0x90)"),
    0x80029374: (0x8002D734, "Hu3DMotionStartEndSet: same code"),
    0x8002E04C: (0x80032624, "Hu3DParticleTPLvlSet: same code on MP6's 0x48-byte particle record"),
    0x80043EE8: (0x80049664, "WipeColorSet(r, g, b): same clamp and stores; MP6 skips the store for one wipe type"),
    0x80056C58: (0x8005DDC4, "CharModelHitCreate: same code"),
    0x8007A310: (0x80080B88, "Mg actor system setup (object manager, actor and player records): same code, then MP6 "
                             "also starts a child process (0x80080C80) that each frame clears the CPU players' pad "
                             "sticks and buttons (all but 0x1000) and sleeps. It does not run MgActorExec: games that "
                             "call MgActorExec themselves (m563, m565, m576) still step their actors once a frame"),
    0x8006A3B0: (0x80070458, "MgScoreCreate(number, unit, arg): the same 0x5C-byte object (allocator side by side). "
                             "`unit` is an optional extra sprite after the digits (member 7): -1 none; mgconst.bin "
                             "53-54, 55, 56 pick spacing style 0, 1, 2 from the same 8/10/12 table in both. Any other "
                             "number: MP5 uses style 0, MP6 sizes it from the sprite (style 3). With -1, MP6 skips "
                             "the spacing fields (+0x20/+0x24), which only member 7 reads. MP5's inline "
                             "HuSprBankSet(group, 7, 0) is MP6's 0x80070A6C. Each game's `unit` values are listed "
                             "on its Game"),
    0x80077048: (0x8007DA30, "ColMapKill: same code; MP6's collision-map entries are 0xE8 bytes (MP5 0xD8), inside the "
                             "engine only (no game walks them: m563, m565 checked for the stride)"),
    0x80022B8C: (0x80026AE8, "Hu3DModelClusterAttrSet: same code apart from Hu3DData addressing"),
    0x80028F24: (0x8002D310, "Hu3DMotionClusterSpeedSet: same code apart from Hu3DData addressing"),
    0x8007A624: (0x80080F64, "MgPlayerCreate(no, setup, ...): same arguments. MP6 puts one more float in its own setup "
                             "struct, replaces mariomot.bin file 4 (MP6 0x9B0004) with 117 in the game's motion list, "
                             "and its player record differs (FIELDS); the actor record is the same apart from MP5's "
                             "byte +5 (MP6's halfword +6, used as the model's camera)"),
    0x8007F370: (0x80085EE4, "MgActorExec: the same steps on both sides (1234 / 1178 words, aligned 0.86); MP6 reads the "
                             "actor's +6 for MP5's +5, handles the stick and the collision copy differently and uses "
                             "MP6's player record and 0xE8-byte collision entries (FIELDS for the game's own accesses)"),
    0x80080908: (0x80087678, "MgPlayerDespawn: same code (MP6's own record is 4 bytes bigger)"),
    0x80143FC8: (0x800A1028, "PSMTXRotRad(m, axis, rad) (SDK): sin, cos, then MTXRotTrig right after it; the "
                             "matcher can't tell it from PSMTXRotAxisRad (0x800A11F8, same masked code), which "
                             "calls the axis-vector variant (0x800A1148). MP6's 0x800A1098 is MP5's 0x80144038 "
                             "(the `axis | 0x20` letter compare)"),
    0x80142EE8: (0x8009FEF0,"OSCheckActiveThreads (SDK, debug): same code apart from assertion line numbers"),
    0x80022928: (0x80026764, "Hu3DModelPosSet: same code"),
    0x80022A44: (0x800268E4, "Hu3DModelScaleSetV: same code"),
    0x80022B34: (0x80026A94, "Hu3DModelAttrGet: same code"),
    0x80022D78: (0x80026CC0, "Hu3DModelTPLvlSet: same code"),
    0x800232CC: (0x80027420, "Hu3DModelHookSet: same code"),
    0x800233C0: (0x8002750C, "Hu3DModelHookReset: same code"),
    0x80029210: (0x8002D5D8, "Hu3DMotionShiftMaxTimeGet: same code"),
    0x800293A4: (0x8002D760, "Hu3DMotionEndCheck: same code; MP5 adds a double constant (1e-4), MP6 the same as a "
                             "float"),
    0x8002DBB8: (0x80032170, "Hu3DParticleCreate: same arguments and the same HU3DPARTICLE header (model +0x120); "
                             "MP6's per-particle record is 4 bytes bigger (0x48, a word inserted at +0x30): the "
                             "games' own particle hooks are rewritten (RECORDS); MP6 adds a debug call"),
    0x8002DF00: (0x800324E4, "Hu3DParticleScaleSet: same code on MP6's 0x48-byte record"),
    0x8002DFD8: (0x800325B4, "Hu3DParticleColSet: same code on MP6's 0x48-byte record"),
    0x8002E0CC: (0x800326A0, "Hu3DParticleBlendModeSet: same code"),
    0x8002E104: (0x800326D4, "Hu3DParticleHookSet: same code"),
    0x80057588: (0x8005E64C, "CharModelVoiceFlagSet: MP5 checks 13 characters, MP6 14 (ids 0-9 are the same)"),
    0x8006907C: (0x8006F0AC, "MgTimerCreate: same arguments and fields; MP5 places the timer at fixed floats, "
                             "MP6 from a per-mode table"),
    0x80069298: (0x8006F300, "MgTimerKill: MP6 also frees a second object"),
    0x8002299C: (0x8002680C, "Hu3DModelRotSet: same code"),
    0x80022A10: (0x800268B4, "Hu3DModelScaleSet: same code"),
    0x80022A84: (0x800269EC, "Hu3DModelAttrSet: same code"),
    0x80022AE4: (0x80026A48, "Hu3DModelAttrReset: same code"),
    0x80022C14: (0x80026B68, "Hu3DModelCameraSet: same code"),
    0x80022C40: (0x80026B90, "Hu3DModelLayerSet: same code"),
    0x80022F08: (0x80026E48, "Hu3DModelShadowSet: same code"),
    0x80022FB8: (0x80026EF4, "Hu3DModelShadowReset: same code"),
    0x800230D0: (0x80027000, "Hu3DModelShadowMapSet: same code (another addressing mode)"),
    0x800245DC: (0x800286D4, "Hu3DGLightCreateV: MP6 also replaces a zero direction"),
    0x80028500: (0x8002C960, "Hu3DMotionSet: same code (the matcher sized MP5's function into the next one)"),
    0x800288B0: (0x8002CCC4, "Hu3DMotionShiftSet: same code"),
    0x80028FE8: (0x8002D3C8, "Hu3DMotionIDGet: same code"),
    0x80029014: (0x8002D3F0, "Hu3DMotionShiftIDGet: same code"),
    0x80029040: (0x8002D418, "Hu3DMotionTimeSet: same code"),
    0x80029110: (0x8002D4E4, "Hu3DMotionTimeGet: same code"),
    0x8002913C: (0x8002D50C, "Hu3DMotionShiftTimeGet: same code"),
    0x80029168: (0x8002D534, "Hu3DMotionMaxTimeGet: same code"),
    0x800294C0: (0x8002D870, "Hu3DMotionSpeedSet: same code"),
    0x80029688: (0x8002DA68, "Hu3DMotionForceSet: MP6 also handles three more attribute bits"),
    0x80035EFC: (0x8003A8C0, "omInitObjMan: MP6 also saves one more global"),
    0x8003BE94: (0x80040D68, "HuAudBGMPlay: the matcher picked HuAudSStreamPlay (same masked code); MP5's "
                             "music players are in MP6's order and spacing"),
    0x8003EE24: (0x80044488, "GameMesCreate: GwSystem.mgNo +0x34 (MP6 +0x38), table stride 0x50 (0x7C). MP5 "
                             "also picks a message style for overlays 0x0B, 0x49, 0x5A, 0x6E (Beach Volleyball, "
                             "Frightmare, Ice Hockey, story): MP6 gives them the default"),
    0x80043CD4: (0x8004944C, "WipeCreate: MP6 makes one more call"),
    0x80054650: (0x8005B744, "CharMotionCreate: MP5 checks 13 characters, MP6 14 (ids 0-9 are the same)"),
    0x80055124: (0x8005C218, "CharModelKill: MP5 13 characters, MP6 14; MP6 also clears a motion slot"),
    0x800623B0: (0x8006A5A8, "omGameSysInit: clears GwPlayer +0x2A/+0x2C/+0x30 (MP6 +0x26/+0x28/+0x2C)"),
    0x800624C4: (0x8006A6BC, "omVibrate: MP6 also checks that rumble is on"),
    0x80062560: (0x8006A7B0, "_CheckFlag: the flag base in GwCommon differs (flag ids: FLAGS)"),
    0x80156528: (0x800B3974, "GXSetChanCtrl: the same SDK code, scheduled differently"),
    0x80157F10: (0x800B5354, "GXSetTevColor: the same SDK code, scheduled differently"),
    # Batch 6 (session 7). The sprite functions: each side by side, only the array addressing differs (MP5's sprite
    # array is static, 400 x 0x64 bytes; MP6's is behind r13-0x74A0, 400 x 0x7C; no game reaches it, the field
    # offsets the functions use are the same). The one real difference, the attribute a new sprite starts with, is
    # HuSprCreate's shim (SHIMS).
    0x8000E9F8: (0x8000F6A0, "HuSprGrpMemberSet: same code (sprite array addressing)"),
    0x8000ECE0: (0x8000F9A4, "HuSprAttrSet: same code (sprite array addressing)"),
    0x8000ED8C: (0x8000FA4C, "HuSprAttrReset: same code (sprite array addressing)"),
    0x8000EECC: (0x8000FD7C, "HuSprPosSet: same code (sprite array addressing)"),
    0x8000EF88: (0x8000FE30, "HuSprScaleSet: same code (sprite array addressing)"),
    0x8000EFE8: (0x8000FE8C, "HuSprTPLvlSet: same code (sprite array addressing)"),
    0x8000F04C: (0x8000FEEC, "HuSprColorSet: same code (sprite array addressing)"),
    0x8000F0FC: (0x8000FF94, "HuSprBankSet: same code (sprite array addressing)"),
    0x8000F3B4: (0x8001023C, "HuSprGrpPosSet: same code; the group array (0x5C bytes a group) is static in both, the "
                             "members' sprites go through the sprite array"),
    0x8000F7BC: (0x80010624, "HuSprPriSet: same code (sprite array addressing)"),
    0x80028664: (0x8002CAAC, "Hu3DMotionOverlaySet(model, motion): named from its neighbours (MP5 0x80028664-0x80028774 "
                             "is MP6 0x8002CAAC-0x8002CBB4 in the same order: Set, Reset, TimeGet, MaxTimeGet, "
                             "TimeSet, SpeedSet); the same stores (+0xA, +0x74 = 0.0, +0x78 = 1.0)"),
    0x800286B8: (0x8002CAF4, "Hu3DMotionOverlayReset(model): stores -1 at +0xA, as MP6's"),
    0x800286F4: (0x8002CB28, "Hu3DMotionOverlayMaxTimeGet(model): Hu3DMotionMaxTimeGet of the overlay motion (+0xA); "
                             "its callee is the exact match 0x800292E8 -> 0x8002D6A8"),
    0x8002D8D8: (0x80031E94, "Hu3DTexScrollAllKill: same code (model +0xC4 and the texture scroll array; Hu3DData "
                             "addressing)"),
    0x80057638: (0x8005E6FC, "CharMotionUpdateSet: same code; MP5 checks 13 characters, MP6 14 (ids 0-9 are the same)"),
    0x80057110: (0x8005E1C8, "CharEffectShoeHitCreate: same code; MP6 first normalises a stack vector (PSVECNormalize "
                             "0x800A1A64), which only tidies the direction of the effect"),
    0x80059C08: (0x8006119C, "CharModelCryCreate: same code; MP6 lowers the effect for character 4 (its own tweak)"),
    0x80024788: (0x800288B8, "Hu3DLLightCreateV: same code; MP6 also replaces a zero direction (as Hu3DGLightCreateV)"),
    0x80025570: (0x800296E4, "Hu3DLLightStaticSet: same code (Hu3DData addressing)"),
    0x800256E4: (0x80029854, "Hu3DModelLightInfoSet: same code; MP6 also replaces a zero direction"),
    0x8015516C: (0x800B25E4, "GXSetCullMode (SDK): MP5 maps the mode with compares, MP6 with a bit swap (front and back "
                             "exchanged in both); replayed in Unicorn (tools.scripts.gx_replay) for all 4 modes: the "
                             "same GX state"),
    0x80158490: (0x800B5890, "GXSetFog (SDK): MP5 reads the colour byte by byte, MP6 as a word; replayed in Unicorn "
                             "(tools.scripts.gx_replay): 150 calls over 10 types, 5 ranges and 3 colours wrote the same "
                             "FIFO words and left the same GX state"),
    0x800557C8: (0x8005C8CC, "CharMotionEndCheck: it calls Hu3DMotionEndCheck (MP5 0x800293A4 -> MP6 0x8002D760); MP6's "
                             "0x8005C910 has the same masked code but calls Hu3DMotionShiftIDGet"),
    0x80003458: (0x80003590, "memset: both of MP6's copies are word for word MP5's; 0x80003590 is the one the earlier "
                             "games' RELs already call (the matcher can't tell the two apart)"),
    # Batch 7.
    0x80027FE4: (0x8002C2B0, "Hu3DZClearLayerSet(layer): sets the layer's hook to Hu3DZClear (MP5 0x80027C80 = MP6 "
                             "0x8002BF4C, near 0.98); MP5 keeps one hook per layer, MP6 one per camera and layer and "
                             "sets all 16, as Hu3DLayerHookSet (the matcher called it Hu3DProjectionTPLvlSet)"),
    0x8002C634: (0x80030B30, "Hu3DAnimCreate: same code (Hu3DData and anim array addressing)"),
    0x8002CEB8: (0x80031438, "Hu3DAnimBankSet(anim, bank): the same stores (+2 the bank, +8 the time 0.0, +4 0); MP6 "
                             "first checks the bank against the anim's bank count and logs an error (the matcher "
                             "called it Hu3DAnmNoSet; that one is MP5 0x8002CF00, an exact match)"),
    0x8002E1FC: (0x800327BC, "Hu3DParticleAnimModeSet: same code (Hu3DData addressing)"),
    0x80023F20: (0x80028040, "Hu3DModelCameraInfoSet: same code (Hu3DData addressing)"),
    0x80078714: (0x8007F024, "MgPlayerVecChase: same code on MP6's player record (+0x2C position -> +0x50, +0x20 vector "
                             "-> +0x44: engine.FIELDS)"),
    0x8007A4C4: (0x80080E08, "MgActorColAttrSet(player, bits): same code; the Mg object's attribute word is at +0x2C in "
                             "MP6 (+0x28 in MP5), inside the engine"),
    0x8007A524: (0x80080E68, "MgActorColAttrReset(player, bits): same code, the object's attribute word +0x2C (MP5 +0x28)"),
    0x80080780: (0x80087340, "MgActorPosSetRaw(player, pos): same code on MP6's player record (position +0x2C -> +0x50) "
                             "and object attribute word (+0x28 -> +0x2C)"),
    0x80080844: (0x80087404, "MgActorPosGet(player, pos): same code (position +0x2C -> +0x50, attribute word +0x28 -> "
                             "+0x2C); the matcher sized MP6's past the function"),
    0x8007A768: (0x800810FC, "MgPlayerCreateJumpAlt(no, setup, motions, ...): MgPlayerCreate with one more argument (a flag "
                             "word: bit 0 also copies 0x13 words to the actor's +0x40, the same offset in both); the same "
                             "MP6 differences as MgPlayerCreate (the motion list's mariomot.bin file 4 becomes 117, one "
                             "more float in its own setup struct, the setup's last words at player +0x3C/+0x40)"),
    0x8007A958: (0x80081340, "MgActorCreate(setup, flags): allocates the player record (MP5 0x90 bytes, MP6 0x9C), clears "
                             "it field by field and creates the actor; every field it clears or sets agrees with "
                             "engine.FIELDS (+0x74 -> +0x38, +0x78 -> +0x74, +0x7C -> +0x94, +0x80 -> +0x98, +0x84 -> "
                             "+0x90, the setup's words at +0x88/+0x8C -> +0x3C/+0x40), the object attribute word is "
                             "+0x2C in MP6 (+0x28); the game's own setup struct is read at the same offsets"),
}

# The runtime's register save/restore entry points (_savefpr_14.. _restgpr_31, 0x130 bytes) are word for word
# MP6's, at another address: every entry maps by the offset (checked over the whole block).
RUNTIME_MP5, RUNTIME_MP6, RUNTIME_SIZE = 0x8016C7AC, 0x800EDC08, 0x130
RUNTIME = {RUNTIME_MP5 + i: RUNTIME_MP6 + i for i in range(0, RUNTIME_SIZE, 4)}

# MP5 functions written as MP6 shims (mp5port.source.shims), and ones stubbed to return 0 (none).
SHIMS = {
    0x8000E2B4: "HuSprCreate(anim, pri, bank): MP6's, then attribute bit 8 cleared (MP6 starts a sprite with it "
                "set, MP5 with 0; the draw passes it on as the texture filter flag)",
}
SHIMS[0x8006C1C0] = ("MgSeqWinnerSet(a, b, c, d): GwPlayer[n].bonus +0x28 = 10 for each argument n >= 0 (unless practice), "
                     "then MP6's: Ice Hockey (a Bonus-mode game) never writes the winners' bonus itself")
SHIMS[0x8003C0A4] = ("HuAudSStreamFadeOut(handle, frames) as Bill Blasters' result hook: it is called once, right after the game "
                     "has written each player's dense rank (0 best) at GwPlayer +0x28. The shim turns the ranks into a 4P "
                     "result: rank 0 = winner (+0x28 = 10, others 0; all four tied = a draw, nobody wins), calls MP6's "
                     "MgSeqWinnerSet with the winners (the banner a 4P game must show itself), clears the bonus again in "
                     "practice, then MP6's fade-out")
# Shims only the games that list them in Game.shim_calls call (the others keep the exact MP6 match): MgSeqWinnerSet
# would write bonus +10 for the winners of games that report differently, and the fade-out is only Bill Blasters' hook.
GAME_SHIMS = {0x8006C1C0, 0x8003C0A4}
MP6_SSTREAM_FADE_OUT = 0x80040F78
MP6_HU_SPR_CREATE = 0x8000F1A0
MP6_MG_SEQ_WINNER_SET, MP6_CHECK_FLAG = 0x80072388, 0x8006A7B0
STUBS = {}
# GWRecordSet/Get: the same code as MP6's, on GwCommon's record array (MP5 +0x3C, MP6 +0x34). MP6's array has 8
# slots, all its own games', and MP5's ids are MP5 game numbers: the calls go to minigame_port.record_shim's table
# (Source.record_shim). It starts at GW_RECORDS's values (unlisted ids 0) and is not saved.
GW_RECORD_SET, GW_RECORD_GET = 0x80037CD0, 0x80037D24
# Record id -> its value before the first play. The ids the games pass (`li r3` before each call): m506 0, m510 1
# (highest score wins: 0 is right), m511 2, m514 5, m574 9. Check each game's direction when adding it: a
# lowest-wins record (a time) starting at 0 would never be beaten. m506 (id 0: score x 3, `bgt` stores a higher
# one) and m514 (id 5: the best player score) keep the highest. m511 (id 2) keeps the LOWEST: it stores the best
# player's frame counter (+0xB4) when it is below the record, and its own "no time" ceiling is 0x4650 (18000, the
# initial minimum at .text 0x112E8), so that is the start value.
GW_RECORDS = {0: 0, 1: 0, 2: 0x4650, 5: 0, 9: 0}

FILE0_STANDINS = {0x9D: 0x9B}           # MP5 mariomot.bin file 0 (a lone lis) -> MP6 mariomot.bin file 0
ENGINE_MOTIONS = mp7_engine.ENGINE_MOTIONS     # UpdateCharAnim's cases (MP6's engine, the same for any source)
ARG_CHECKS = {}

# MP5's model setters don't check the model id (as MP6's), so nothing needs a guard thunk.
GUARDED = {}

SOUND_PLAY = {
    0x8003B3E0: (0x80040070, 3),    # HuAudFXPlay(id): MP5's own checks, then its VolPan(id, 0x7F, 0x40), as MP6's
    0x8003B460: (0x800400B4, 3),    # HuAudFXPlayVol (exact)
    0x8003B4A8: (0x800400FC, 3),    # HuAudFXPlayPan (exact)
    0x8003B500: (0x80040154, 3),    # HuAudFXPlayVolPan (exact)
    0x8003CA88: (0x800419F4, 4),    # CharFXPlayVolPan(char, id, vol, pan): MP5's own checks, same arguments (the matcher
                                    # called it CharFXPlayPos)
    0x8003CE40: (0x80041E78, 4),    # CharFXPlayPan(char, id, pan): MP5's own checks, volume 0x7F
    0x8003CBC0: (0x80041B70, 4),    # CharFXPlay(char, id): MP5 adds the character's offset to id - 0x8E (char
                                    # sounds) or id - 0x1F6 (voices); MP6 does the same from its own tables
}
MP6_SOUND_PLAYERS = mp7_engine.MP6_SOUND_PLAYERS
# Character sound blocks (Mario ids; MP6's CharFXPlay* pick the character's own):
#   * MP5 0x8E+n = MP6 MSM_SE_CHAR 177+n: 24 identical samples (tools.scripts.msm_match <MP5_SND.msm> 0x8E 177 30).
#   * MP5 0x1F6+n = MP6 MSM_SE_CHARVOICE 573+n: UNVERIFIED. MP6's voices are new recordings (no MP5 voice sample
#     is in MP6_SND.msm), so the order is assumed to be MP6's, as MP7's turned out to be. Check by ear.
CHAR_VOICES = ((0x8E, 177, 24), (0x1F6, 573, 20))

MUSIC_PLAY = {
    0x8003BC30,                 # HuAudSStreamChanPlay(track, channel)
    0x8003BDA8,                 # HuAudSStreamPlay
    0x8003BE94,                 # HuAudBGMPlay
    0x8003BF80,                 # HuAudJinglePlay
}
MUSIC_WRAPPER = mp7_engine.MUSIC_WRAPPER       # not seen in an MP5 game yet
MUSIC_WRAPPER_CALL = mp7_engine.MUSIC_WRAPPER_CALL

# Record arrays the games walk themselves whose layout differs in MP6 (translate.record_rewrite; each game's count
# is checked against Game.record_sites). Hu3D particle records (HU3DPARTICLE +0x48, the owner at HU3DMODEL +0x120):
# MP5 0x44 bytes, MP6 0x48 with a word inserted at +0x30 (Hu3DParticleCreate's stores side by side: +0x30..+0x3C
# -> +0x34..+0x40, the colour bytes +0x40..+0x43 -> +0x44..+0x47; the header is the same). Without this the hooks
# wrote size and colour into the wrong fields and misaligned every record after the first: huge translucent
# particles washed out the screen (Dolphin, m544/m568/m507/m555; black screen in m504).
RECORDS = (
    RecordMap("Hu3DParticle data", base_field=0x48, owner_field=0x120, size=0x44, new_size=0x48, moved_from=0x30),
)

# Structs the games reach through a pointer field whose fields MP6 reordered (translate.field_rewrite; each game's
# count is checked against Game.field_sites). The Mg player record (the actor's +0x3C; MP5 0x90 bytes, MP6 0x9C:
# the pool stride in the player create function, MP5 0x80079090 / MP6 0x8007F9A0). Each field listed has direct
# evidence in MgActorExec (MP5 0x8007F370 / MP6 0x80085EE4), the same code on both sides:
#   * +0x2C position -> +0x50: the same sums feed Hu3DModelPosSet (MP5 0x80080344.., MP6 0x80086EBC);
#   * +0x84 collision attributes -> +0x90: stored from the collision entry right after the position set, tested with
#     `andi. 0x407F` (MP5 0x8008017C / MP6 0x80086CE4);
#   * +0x78 (h), +0x7C, +0x80 (h) -> +0x74, +0x94, +0x98: copied from the same collision-entry fields (+0x1C, +0x20,
#     +0x24); +0x74 -> +0x38: cleared next to them;
#   * +0x20 vector -> +0x44: aligned stores; +0x0, +0x4 (model), +0x68 (rotation), +0x6C, +0x70: unchanged;
#   * +0x50 vector -> +0x2C and +0x5C -> +0x5C: MgActorExec rotates the +0x20 (MP6 +0x44) vector, adds the +0x5C and the
#     +0x50 (MP6 +0x2C) vectors and adds the sum to the position (the full function, 1234 / 1178 words, aligned:
#     MP5 .text +0xEC4..+0xEF0 against MP6's, `addi r4, r30, 0x5c` in both, `0x50` against `0x2c`);
#   * +0xC and +0x10: the setup struct's words 8 and 0xC, which MgPlayerCreate/JumpAlt copy there and MgActorCreate
#     clears, at the same offsets on both sides (read by m576 at .text 0x7B8); unchanged.
# Not listed (raise until checked): the other vectors. The create function's clear order is NOT a guide: it pairs
# MP5 +0x44 with MP6 +0x20, but MgActorExec copies collision-entry +0xC..+0x14 to MP5 +0x44 and MP6 +0x84.
FIELDS = (
    FieldMap("Mg player", 0x3C, (
        (0x00, 1, 0x00), (0x04, 4, 0x04), (0x0C, 4, 0x0C), (0x10, 4, 0x10),
        (0x20, 0xC, 0x44),
        (0x2C, 0xC, 0x50),          # position (the games set it when they place a player)
        (0x50, 0xC, 0x2C),          # the per-frame displacement vector (MgActorExec adds it to the position)
        (0x5C, 0xC, 0x5C),          # the other one MgActorExec adds (same offset)
        (0x68, 4, 0x68), (0x6C, 4, 0x6C), (0x70, 4, 0x70), (0x74, 4, 0x38),
        (0x78, 2, 0x74), (0x7C, 4, 0x94), (0x80, 2, 0x98), (0x84, 4, 0x90),
    ), creators=(0x8007A624, 0x8007A768, 0x8007A958)),     # MgPlayerCreate, MgPlayerCreateJumpAlt, MgActorCreate
)

# Static arrays MP6 allocates and points to: accesses become pointer loads (translate.array_rewrite).
ARRAYS = (
    ArrayMap("Hu3DData", 0x8021D030, 512 * 0x134, -0x7358),     # HU3D_MODEL[512], 0x134 each in both
)

DATA = (
    DataMap("GwPlayerConf", 0x80248D88, 4 * 0xA, 0x80282E48),        # same 0xA layout, 4 rows
    DataMap("GwPlayer", 0x80248DB0, 4 * 0x108, 0x80282E70, base_only=True),   # stride 0x108 in both; fields
                                                                    # from +0x26 are 4 higher in MP5 (omGameSysInit)
    DataMap("MgDataTbl", 0x801C1260, 0x50 * 81, NEW_BASE, base_only=True),   # 0x50 entries (MP6 0x7C)
    DataMap("Hu3DCamera", 0x80243830, 16 * 0x58, 0x8027D530),       # 16 of 50 sites, all in exact functions
    DataMap("Hu3DGlobalLight", 0x80244AB4, 8 * 0x44, 0x8027EB74),   # 0x44 per light in both (the matched functions
                                                                    # Hu3DGLightKill etc. use the same stride); the games
                                                                    # set an attribute bit (+0) on a light (m503, m514)
    DataMap("Hu3DCameraMtx", 0x80244A54, 0x30, 0x8027EB14),         # a 3x4 matrix just below the lights in both (0x60 before
                                                                    # Hu3DGlobalLight); m433 copies it with MTXCopy
    DataMap("Bonus settings (Beach Volleyball)", 0x802A795C, 2, SECTION15_PORTS + 0x400 - 4),    # the same zero word: m433
                                                                    # reads 0x802A795C (a mode, 0 = default) and 0x802A7952's bytes
                                                                    # (points to win, 0 -> 15; and 0 -> 10): defaults
    DataMap("Bonus game length (Ice Hockey)", 0x802A7952, 2, SECTION15_PORTS + 0x400 - 4),   # the source's zero word:
                                                                    # 0 takes m580's default (switch at .text 0x108FC), 9000 frames
    DataMap("Hu3DCameraNo", 0x802A76DA, 2, 0x802DDA86),             # halfword: the camera the model hooks draw for, an index
                                                                    # into Hu3DCamera (m511: `lha` + `mulli 0x58`); 2 of 2 sites
                                                                    # in matched functions
    DataMap("CRot, Center, CRotM, CenterM, CZoomM", 0x8024A258, 0x1D8, 0x80284160),  # the same offsets in both
    DataMap("__float_nan, __float_huge (MSL math)", 0x802A7488, 8, 0x802DD460),   # same 8 bytes; 10 of 15 sites matched
    DataMap("__files (MSL stdio: stderr is +0xA0, for the assert text)", 0x801F0918, 0x140, 0x80262B68),   # 4 of 4 sites
    # GwSystem follows GwPlayer in both. The layout differs: mgNo is +0x34 (MP6 +0x38); each field access is in
    # Game.words, and so is MgDataTbl's entry stride (`mulli 0x50`, MP6 0x7C) beside it.
    DataMap("GwSystem", 0x802491D0, 0x40, 0x80283290, base_only=True),
    DataMap("CZoom", MP5_SDA - 0x7774, 4, MP6_SDA - 0x7294),        # float next to CRot's setup (omCameraViewInit: 3 of
                                                                    # 6 sites matched, the rest unused)
    DataMap("esp tables (espInit)", 0x8024AD98, 0x640, 0x80284C98),  # identical code and strides, 19 of 19 sites
    DataMap("esp tables 2 (espInit)", 0x8024B3D8, 0x12C0, 0x802852D8),   # 4 of 4 sites
    # HuPadRead's copy loop pairs MP5 r13-0x79E0.. with MP6 r13-0x7524.. (and the stick halfwords): the same block
    DataMap("HuPad sdata (DStkDown..Btn)", MP5_SDA - 0x7A00, 0x38, MP6_SDA - 0x7544),
    DataMap("heap table (InitMem)", MP5_SDA - 0x7980, 8, MP6_SDA - 0x74C8),      # 24 of 26 matched sites
    DataMap("printfunc sdata (pfInit, print8)", MP5_SDA - 0x7970, 8, MP6_SDA - 0x74B8),   # 3 of 3
    # main() adds 1 each frame in both (MP5 0x80005A6C, MP6 0x80005B0C); 18 sites each, at the same places (main,
    # hsfmotion, hsfanim). MP6's -0x759C(r13), also counted in main, is another counter (3 sites).
    DataMap("GlobalCounter", MP5_SDA - 0x7A54, 4, MP6_SDA - 0x75A4),
    DataMap("omSysExitReq", MP5_SDA - 0x77BE, 2, MP6_SDA - 0x72EE),  # 15 of 15 matched sites
    DataMap("omUPauseFlag", MP5_SDA - 0x77BC, 2, MP6_SDA - 0x72EC),  # the next halfword after omSysExitReq in both (the
                                                                    # offset between the two SDAs is the same), added to
                                                                    # omPauseChk()'s result by m515
)

# Data relocations that point at MP5 code (callbacks passed by address): MP5 -> MP6.
CODE_POINTERS = {
    0x80038F24: 0x8003DB20,     # omOutViewMulti (exact)
    0x800389B4: 0x8003D578,     # omOutView (0.98, as MP7's)
}

FLAG_FUNCTIONS = (0x80062560,)  # MP5 _CheckFlag
# MP5 flag id -> MP6 flag id. Counted over both DOLs (_CheckFlag call sites): group 1's low ids keep MP6's
# numbers (0x1000E 105/72, 0x1000F 27/29), unlike MP7's shift.
FLAGS = {
    0x1000F: 0x1000F,           # practice: the games skip the winner's +10 when it is set (as MP6's)
    0x30002: 0x30002,           # tested by the minigame info screen code in both DOLs (MP5 0x80040374 and 0x8006BCA4,
                                # MP6 0x80045B24 and 0x80071E6C: the same two functions); games test it too
}
