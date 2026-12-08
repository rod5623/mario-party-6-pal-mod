/*
 * Koopa's Tycoon Town (board 13): Mario Party 8's board as an MP6 party board.
 *
 * It replaces the Snowflake Lake copy clone_board writes as dll/w09dll.rel (overlay 0xF0) and follows the skeleton
 * of src/REL/w08Dll/board.c. It reads its own archives (apply_koopa_archive_patch.py; the files are listed in
 * koopa.h). hotel.c: the hotels' coins, owners, sizes and models. invest.c: passing one, and CPUs' ways at
 * junctions. panel.c: the coin panel. wager.c: the amount box. intro.c: the opening's explanation. dkbowser.c: the
 * DK and Bowser spaces, in place of MP6's events. bandit.c and crane.c: those green spaces. taxi.c: the taxi's
 * space and the Lucky spaces. coins.c: the coins over spaces. night.c: the night look.
 *
 * Walking, the shops and the engine's own spaces (blue, red, orb) work. There is no Star space: Stars
 * come from the hotels, and the engine never sells one without a Star space. Its Star tour in the opening skips by
 * itself. R on the view-board screen goes to the nearest hotel. Not here yet: Darts.
 *
 * The heaps are logged with OSReport ("Tycoon Town mem" lines in Dolphin's log) once the board is set up, about 10 s
 * into play, and each time the model heap reaches a new high: the hotels and events share what the map leaves.
 *
 * Built by apply_koopa_archive_patch.py (tools/pagoda/build_pagoda_rel.build). p01_names.h maps the names to
 * Europe (GP6P01) addresses.
 */
#include "koopa.h"

#define SETTLED_FRAME 600       /* about 10 s in: players, UI and effects are loaded by then */
#define PEAK_CHECK_FRAMES 15
#define PEAK_STEP (64 * 1024)   /* how much higher the model heap must get to be logged again */
#define SKY_RED 120             /* by eye, from the recordings of MP8 */
#define SKY_GREEN 180
#define SKY_BLUE 240
#define NIGHT_SKY_RED 14
#define NIGHT_SKY_GREEN 22
#define NIGHT_SKY_BLUE 60

static MBOBJ mapObj = -1;
static s32 frameNum;
static s32 modelPeak;

/* MP8's spaces span x -3800..3800, z -3300..3100 */
static HuVecF openingRot = { -35.0f, 0.0f, 0.0f };
static HuVecF openingCenter = { 0.0f, 0.0f, -100.0f };
#define OPENING_ZOOM 11000.0f
static HuVecF mapRot = { -60.0f, 0.0f, 0.0f };
static HuVecF mapCenter = { 0.0f, 0.0f, -100.0f };
#define MAP_ZOOM 13000.0f
static char smokeJoint[] = "smoke_f1";

void KoopaMemReport(const char *when)
{
    static const char *const names[] = { "heap", "sound", "model", "dvd", "space" };
    s32 i;

    for (i = HEAP_HEAP; i < HEAP_MAX; i++) {
        OSReport("Tycoon Town mem [%s] %s: used %d of %d KB, largest free %d KB\n", when, names[i],
                 HuMemUsedMallocSizeGet(i) / 1024, HuMemHeapSizeGet(i) / 1024,
                 HuMemMaxMemorySizeGet(HuMemHeapPtrGet(i)) / 1024);
    }
}

static void PeakReport(void)
{
    s32 used = HuMemUsedMallocSizeGet(HEAP_MODEL);

    if (used >= modelPeak + PEAK_STEP) {
        modelPeak = used;
        OSReport("Tycoon Town mem [peak] model: used %d KB, largest free %d KB\n", used / 1024,
                 HuMemMaxMemorySizeGet(HuMemHeapPtrGet(HEAP_MODEL)) / 1024);
    }
}

/* The map model carries MP8's directional light. The engine has just set the background black, and sets it black
   again after LightReset: the taxi's low camera sees over the buildings, so a plain sky goes there. Called on every
   board load, which a change of the time of day is one of. */
static void LightSet(void)
{
    Hu3DModelLightInfoSet(mbObjModelIDGet(mapObj), 1);
    if (GwSystem.curTime) {
        Hu3DBGColorSet(NIGHT_SKY_RED, NIGHT_SKY_GREEN, NIGHT_SKY_BLUE);
        KoopaNightAmbient();
    } else {
        Hu3DBGColorSet(SKY_RED, SKY_GREEN, SKY_BLUE);
    }
}

static void LightReset(void)
{
}

/* w04Dll fn_1_1014: the stand under each shopkeeper, and the smoke on it. */
static void ShopSetup(MBOBJ shop)
{
    HuVecF pos, rot;
    MBOBJ stand = mbObjCreate(DIR_BOARD | FILE_SHOP_STAND, 0, 1);
    MBOBJ smoke;

    mbObjPosGet(shop, &pos);
    mbObjRotGet(shop, &rot);
    mbObjPosSetV(stand, &pos);
    mbObjRotSetV(stand, &rot);
    smoke = mbObjCreate(DIR_BOARD | FILE_SHOP_SMOKE, 0, 1);
    mbObjAttrSet(smoke, OBJ_ATTR_SMOKE);
    mbObjHookSet(shop, smokeJoint, smoke);
    mbObjLayerSet(shop, 3);
    mbObjCullRadiusSet(shop, 400.0f);
    KoopaNightTint(shop);
    KoopaNightTint(stand);
}

/* mbev_MasuHatenaSet: the "?" spaces, green and Lucky. 0 when an event ran, 1 when none did: Darts is still to
   come. */
static s32 Hatena(s32 player, s16 masu)
{
    u32 flags = mbMasuMAttrGet(masu);

    if (flags & MASU_LUCKY) {
        KoopaLucky(player, masu);
        return 0;
    }
    if (flags & (MASU_BANDIT_0 | MASU_BANDIT_1)) {
        KoopaBandit(player, flags & MASU_BANDIT_1 ? 1 : 0);
        return 0;
    }
    if (flags & (MASU_CRANE_0 | MASU_CRANE_1)) {
        KoopaCrane(player, flags & MASU_CRANE_1 ? 1 : 0);
        return 0;
    }
    if (flags & MASU_TAXI) {
        KoopaTaxi(player);
        return 0;
    }
    return 1;
}

/* mbScrollStarFindFuncSet: R on the view-board screen goes to the hotel point the fewest steps ahead (MP8's "nearby
   hotel"; the engine's own finder looks for a Star space, and this board has none) */
static s16 NearestHotel(s32 player)
{
    return mbMasuFind_MAttrIdGet(GwPlayer[player].masuId, MASU_HOTEL_MASK);
}

/* mbev_MasuMoveEndSet: the spaces' coins, and the hotels' pass points (flags 1-5). 0 lets the walk go on. */
static s32 Passing(s32 player, s16 masu)
{
    s32 point = mbMasuMAttrGet(masu) & MASU_HOTEL_MASK;

    KoopaCoinsPass(player, masu);
    if (point) {
        KoopaHotelPass(player, point - 1);
    }
    return 0;
}

static void BoardFrame(OMOBJ *obj)
{
    if (mbExitCheck()) {
        omDelObjEx(HuPrcCurrentGet(), obj);
        return;
    }
    if (++frameNum == 1) {
        KoopaNightLights();
    }
    if (frameNum == SETTLED_FRAME) {
        KoopaMemReport("in play");
    }
    KoopaCoinsFrame();
    if (frameNum % PEAK_CHECK_FRAMES == 0) {
        PeakReport();
    }
}

static void BoardInit(void)
{
    frameNum = 0;
    modelPeak = 0;
    HuAudSndGrpSetSet(SOUND_GROUP);
    mbObjDirSet(DIR_BOARD, DIR_BOARD);  /* one archive: the day/night swap changes nothing */
    mbMasuInit(DIR_BOARD | FILE_SPACES);
    mbCapThrowColCreate(-1);
    mapObj = mbObjCreate(DIR_BOARD | FILE_MAP, 0, 0);
    mbObjAttrSet(mapObj, OBJ_ATTR_MAP);
    mbObjPosSet(mapObj, 0.0f, 0.0f, 0.0f);
    KoopaNightTint(mapObj);
    mbScrollInit(DIR_BOARD | FILE_SCROLL);
    mbScrollStarFindFuncSet(NearestHotel);          /* after mbScrollInit, which resets it */
    mbLightFuncSet(LightSet, LightReset);
    mbev_ShopExInit(DIR_BOARD | FILE_SHOP, ShopSetup);
    mbOpeningInstHookSet(KoopaOpeningInst);
    mbOpeningStarInstHookSet(NULL);     /* the engine's Star tour, which has no Star to show */
    mbOpeningViewSet(&openingRot, &openingCenter, OPENING_ZOOM);
    mbMapCameraSet(&mapRot, &mapCenter, MAP_ZOOM);   /* after mbScrollInit, which resets these */
    mbev_MasuHatenaSet(Hatena);
    mbev_MasuMoveEndSet(Passing);
    mbBranchComStarHookSet(KoopaComBranch);
    KOOPA_LANDING_HOOK = KoopaDkBowser;
    KOOPA_LUCKY_HOOK = MASU_LUCKY;
    omAddObjEx(mbObjMan, 0x200C, 0, 0, -1, BoardFrame);
    KoopaCraneInit();
    HuDataDirClose(DIR_BOARD);          /* before the hotels: two open archives would nearly fill the DVD heap */
    KoopaHotelsInit();
    KoopaCoinsInit();
    KoopaMemReport("board set up");
}

static void BoardKill(void)
{
    KoopaWagerKill();
    KoopaPanelClose();
    KoopaHotelsKill();
    KoopaCraneKill();
    if (mapObj >= 0) {
        mbObjHookReset(mapObj);
        mbObjKill(mapObj);
        mapObj = -1;
    }
}

int _prolog(void)
{
    GwSystem.partyF = 1;
    mbObjectSetup(BOARD_NO, BoardInit, BoardKill);
    return 0;
}

void _epilog(void)
{
    KOOPA_LANDING_HOOK = NULL;     /* other boards run MP6's DK and Bowser */
    KOOPA_LUCKY_HOOK = 0;
}

void _unresolved(void)
{
}
