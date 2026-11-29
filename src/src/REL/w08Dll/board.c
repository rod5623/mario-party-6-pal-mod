/*
 * Bowser's Pinball Machine (board 12): Mario Party DS's board as an MP6 party board.
 *
 * It replaces the Snowflake Lake copy clone_board writes as dll/w08dll.rel (overlay 0x79) and follows the skeleton
 * of src/REL/w07Dll/board.c. It reads its own archive, w08.bin (apply_pinball_archive_patch.py), for day and night
 * alike; the files are listed in pinball.h (FILE_*).
 * What the engine does for every board works: walking, blue/red/Duel/orb spaces, the shops, the Star (star.c) and
 * minigames. friend.c: the six Friend spaces by day (Duel by night). parts.c: the pinball parts, which the events
 * animate. The events, one file each: flipper.c, cannon.c,
 * plunger.c, starzone.c, flame.c, wheel.c, spinner.c (rules: docs/bowsers-pinball.md). Not here yet: the night tint
 * and event sounds.
 *
 * Built by apply_pinball_archive_patch.py (tools/pagoda/build_pagoda_rel.build). p01_names.h maps the names to
 * Europe (GP6P01) addresses.
 */
#include "pinball.h"

static MBOBJ mapObj = -1;

/* The opening and map cameras look at the middle of the spaces (x -2424..1992, z -5192..8) */
static HuVecF openingRot = { -35.0f, 0.0f, 0.0f };
static HuVecF openingCenter = { -200.0f, 0.0f, -2600.0f };
#define OPENING_ZOOM 11000.0f
static HuVecF mapRot = { -60.0f, 0.0f, 0.0f };
static HuVecF mapCenter = { -200.0f, 0.0f, -2600.0f };
#define MAP_ZOOM 13000.0f
static char smokeJoint[] = "smoke_f1";

s32 PinballBoardDir(void)
{
    return DIR_BOARD;
}

static void LightSet(void)
{
    Hu3DModelLightInfoSet(mbObjModelIDGet(mapObj), 1);
}

static void LightReset(void)
{
}

/* w04Dll fn_1_1014: the stand under each shopkeeper, and the smoke on it. */
static void ShopSetup(MBOBJ shop)
{
    HuVecF pos, rot;
    MBOBJ stand = mbObjCreate(PinballBoardDir() | FILE_SHOP_STAND, 0, 1);
    MBOBJ smoke;

    mbObjPosGet(shop, &pos);
    mbObjRotGet(shop, &rot);
    mbObjPosSetV(stand, &pos);
    mbObjRotSetV(stand, &rot);
    smoke = mbObjCreate(PinballBoardDir() | FILE_SHOP_SMOKE, 0, 1);
    mbObjAttrSet(smoke, OBJ_ATTR_SMOKE);
    mbObjHookSet(shop, smokeJoint, smoke);
    mbObjLayerSet(shop, 3);
    mbObjCullRadiusSet(shop, 400.0f);
}

/* mbev_MasuHatenaSet: returns 1 when no event ran. The green spaces are told apart by number, as MPDS does. */
static s32 Hatena(s32 player, s16 masu)
{
    if (mbMasuMAttrGet(masu) & MASU_FRIEND) {
        PinballFriend(player);
        return 0;
    }
    switch (masu) {
    case 12: case 13: case 52: case 53:
        PinballFlipper(player, masu);
        break;
    case 42: case 43:
        PinballWheel(player);
        break;
    case 23: case 25:
        PinballCannon(player, masu);
        break;
    case 47: case 48: case 49:
        PinballPlunger(player, masu);
        break;
    case 54: case 55: case 56: case 57: case 58:
        PinballZeroFlame(player);
        break;
    default:
        return 1;
    }
    return 0;
}

/* mbev_MasuMoveEndSet: as a player steps onto each space; 0 lets the walk go on */
static s32 Passing(s32 player, s16 masu)
{
    if (masu == MASU_STAR_ZONE) {
        PinballStarZone(player);
    } else if (masu == MASU_SPINNER) {
        PinballSpinner(player);
    }
    return 0;
}

static void BoardFrame(OMOBJ *obj)
{
    if (mbExitCheck()) {
        omDelObjEx(HuPrcCurrentGet(), obj);
        return;
    }
    PinballFriendTime(FALSE);
    PinballSpinnerFrame();
}

static void BoardInit(void)
{
    HuAudSndGrpSetSet(SOUND_GROUP);
    mbObjDirSet(DIR_BOARD, DIR_BOARD);  /* one archive: the day/night swap changes nothing */
    mbMasuInit(PinballBoardDir() | FILE_SPACES);
    mbCapThrowColCreate(-1);
    mapObj = mbObjCreate(PinballBoardDir() | FILE_MAP, 0, 0);
    mbObjAttrSet(mapObj, OBJ_ATTR_MAP);
    mbObjPosSet(mapObj, 0.0f, 0.0f, 0.0f);
    mbScrollInit(PinballBoardDir() | FILE_SCROLL);
    mbLightFuncSet(LightSet, LightReset);
    mbev_ShopExInit(PinballBoardDir() | FILE_SHOP, ShopSetup);
    mbOpeningInstHookSet(NULL);
    mbOpeningStarInstHookSet(NULL);
    mbOpeningViewSet(&openingRot, &openingCenter, OPENING_ZOOM);
    mbMapCameraSet(&mapRot, &mapCenter, MAP_ZOOM);   /* after mbScrollInit, which resets these */
    PinballStarInit();
    PinballFriendInit();
    PINBALL_BOWSER_HOOK = MASU_BOWSER_ONLY;
    PinballSpinnerInit();
    PinballPartsInit();
    PinballSnagInit();
    mbev_MasuHatenaSet(Hatena);
    mbev_MasuMoveEndSet(Passing);
    omAddObjEx(mbObjMan, 0x200C, 0, 0, -1, BoardFrame);
    HuDataDirClose(PinballBoardDir());
}

static void BoardKill(void)
{
    PinballWheelKill();
    PinballSpinnerKill();
    PinballPartsKill();
    PinballSnagKill();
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
    PinballFriendClose();   /* never leave other boards' spaces being repainted */
    PINBALL_BOWSER_HOOK = 0;
    PinballSnagClose();     /* nor the Snag Bag's hooks pointing into this REL */
}

void _unresolved(void)
{
}
