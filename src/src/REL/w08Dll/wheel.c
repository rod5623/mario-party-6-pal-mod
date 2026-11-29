/*
 * The Wheel of Wonder (MPDS nodes 41 42), as MPDS plays it (docs/bowsers-pinball.md): wager coins, put the
 * Bowser coin on x2, x3 or x5, then stop a light running round the wheel. It stops where it is, with no slowdown.
 *
 * The light's timing is the DS's, in DS frames (60 a second): measured on video, a lap takes 26 frames, 2 for each of
 * the 12 positions clockwise from the top, and the first position gets 2 more at the end of the lap. Positions 0-1 pay
 * x5, 2-5 x3, 6-11 x2. At 50 Hz the frame count is scaled by 6/5 so the speed is the same.
 *
 * A CPU doesn't spin: as in MPDS its section, wager and luck are rolled.
 */
#include "pinball.h"
#include "game/pad.h"

#define SECTIONS 3
#define POSITIONS 12
#define LAP_FRAMES 26              /* DS frames */
#define POSITION_FRAMES 2
#define BLINK_FRAMES 120           /* DS frames; lit for BLINK_ON of every BLINK_PERIOD */
#define BLINK_PERIOD 12
#define BLINK_ON 7
#define MAX_WAGER 99
#define MAX_PAYOUT 999
#define TILT 20.0f                 /* the wheel leans back */
#define SPIN_ZOOM 1700.0f          /* MPDS's distances times 8, for its 22 degree view against our 30 */
#define CHOOSE_ZOOM 1450.0f
#define CAMERA_FRAMES 30
#define COIN_DROP 250.0f
#define COIN_DROP_FRAMES 24
#define COIN_SLIDE_FRAMES 6
#define REPEAT_DELAY 15
#define REPEAT_EVERY 4
#define FAST_AFTER 60              /* a held direction steps by 10, as MPDS */

int sprintf(char *s, const char *format, ...);

/* MPDS's coordinates times 8: the wheel's centre (the light's node), and the camera's two targets */
static HuVecF lightPos = { 1724.6f, 300.0f, -3780.0f };
static HuVecF spinTarget = { 1724.0f, 341.0f, -3608.0f };
static HuVecF chooseTarget = { 1725.7f, 56.7f, -3445.0f };
static HuVecF spinRot = { -60.0f, 0.0f, 0.0f };
static HuVecF chooseRot = { -72.0f, 0.0f, 0.0f };
static HuVecF coinPos = { 1725.7f, 96.7f, -3445.0f };   /* on x3; x2 and x5 are COIN_STEP to the left and right */
#define COIN_STEP 176.0f

static const s32 multiplier[SECTIONS] = { 2, 3, 5 };
static const u32 winMes[SECTIONS] = { MES_WHEEL_WIN2, MES_WHEEL_WIN3, MES_WHEEL_WIN5 };
/* A CPU wins when a 0-99 roll beats base[section] + handicap[comDif]. MPDS's numbers; that the strongest CPU gets
   the smallest handicap is our choice (which MPDS level is which wasn't read). */
static const u8 comBase[SECTIONS] = { 25, 15, 5 };
static const u8 comHandicap[4] = { 50, 20, 8, 2 };

static MBOBJ light = -1, coin = -1;

void PinballWheelKill(void)
{
    PinballBetKill();
    if (light >= 0) {
        mbObjKill(light);
        light = -1;
    }
    if (coin >= 0) {
        mbObjKill(coin);
        coin = -1;
    }
}

static void CameraTo(HuVecF *target, HuVecF *rot, float zoom)
{
    mbCameraMovePos(target, rot, NULL, zoom, -1.0f, CAMERA_FRAMES);
    mbCameraMoveWait();
}

/* 1 to `max` coins, starting at the most: up or right adds, down or left takes. */
static s32 ChooseWager(s32 player, s32 max)
{
    s32 pad = GwPlayer[player].padNo;
    s32 wager = max, held = 0;
    s16 win;

    PinballBetOpen(player);
    win = mbWinCreateHelp(MES_WHEEL_WAGER);
    for (;;) {
        u32 down, hold;
        s32 step = 0;

        PinballBetShow(wager);
        HuPrcVSleep();
        down = HuPadBtnDown[pad] | HuPadDStkDown[pad];
        hold = HuPadBtn[pad] | HuPadDStk[pad];
        if (down & PAD_BUTTON_A) {
            break;
        }
        if (hold & (PAD_BUTTON_UP | PAD_BUTTON_RIGHT)) {
            step = 1;
        } else if (hold & (PAD_BUTTON_DOWN | PAD_BUTTON_LEFT)) {
            step = -1;
        }
        if (!step) {
            held = 0;
            continue;
        }
        held++;
        if (held > 1 && (held <= REPEAT_DELAY || held % REPEAT_EVERY)) {
            continue;
        }
        if (held > FAST_AFTER) {
            step *= 10;
        }
        wager += step;
        if (wager < 1) {
            wager = 1;
        }
        if (wager > max) {
            wager = max;
        }
    }
    mbWinKill(win);
    PinballBetKill();
    return wager;
}

static void CoinAt(float section, float height)
{
    mbObjPosSet(coin, coinPos.x + (section - 1.0f) * COIN_STEP, coinPos.y + height, coinPos.z);
}

/* The Bowser coin drops onto x2; left and right move it, A leaves it. */
static s32 ChooseSection(s32 player)
{
    s32 pad = GwPlayer[player].padNo;
    s32 section = 0, i;
    s16 win;
    Mtx flat;

    coin = mbObjCreate(PinballBoardDir() | FILE_WHEEL_COIN, NULL, 1);
    HuDataDirClose(PinballBoardDir());
    mtxRot(flat, -90.0f, 0.0f, 0.0f);   /* lying face up */
    mbObjMtxSet(coin, flat);
    for (i = 1; i <= COIN_DROP_FRAMES; i++) {
        float t = (float)i / COIN_DROP_FRAMES;
        CoinAt(0.0f, COIN_DROP * (1.0f - t * t));
        HuPrcVSleep();
    }
    win = mbWinCreateHelp(MES_WHEEL_SECTION);
    for (;;) {
        u32 down;
        s32 next = section;

        HuPrcVSleep();
        down = HuPadBtnDown[pad] | HuPadDStkDown[pad];
        if (down & PAD_BUTTON_A) {
            break;
        }
        if ((down & PAD_BUTTON_LEFT) && section > 0) {
            next = section - 1;
        } else if ((down & PAD_BUTTON_RIGHT) && section < SECTIONS - 1) {
            next = section + 1;
        }
        if (next != section) {
            for (i = 1; i <= COIN_SLIDE_FRAMES; i++) {
                CoinAt(section + (next - section) * (float)i / COIN_SLIDE_FRAMES, 0.0f);
                HuPrcVSleep();
            }
            section = next;
        }
    }
    mbWinKill(win);
    return section;
}

/* The wedge is position 0; turn it clockwise to `position`, then lean it with the wheel. */
static void LightAt(s32 position)
{
    Mtx lean, turn, m;

    mtxRot(lean, TILT, 0.0f, 0.0f);
    mtxRot(turn, 0.0f, -360.0f / POSITIONS * position, 0.0f);
    PSMTXConcat(lean, turn, m);
    mbObjMtxSet(light, m);
}

/* Runs the light until A and returns where it stopped: what was on screen when A was read. */
static s32 Spin(s32 player)
{
    s32 pad = GwPlayer[player].padNo;
    s32 sixths = VIGetTvFormat() == VI_PAL ? 6 : 5;   /* DS frames per 5 of ours */
    s32 frame, position = 0, i;
    s16 win;

    light = mbObjCreate(PinballBoardDir() | FILE_WHEEL_LIGHT, NULL, 1);
    HuDataDirClose(PinballBoardDir());
    mbObjPosSetV(light, &lightPos);
    mbObjLayerSet(light, 3);
    LightAt(0);
    win = mbWinCreateHelp(MES_WHEEL_HIT);
    for (frame = 1;; frame++) {
        HuPrcVSleep();
        if (HuPadBtnDown[pad] & PAD_BUTTON_A) {
            break;
        }
        position = frame * sixths / 5 % LAP_FRAMES / POSITION_FRAMES % POSITIONS;
        LightAt(position);
    }
    mbWinKill(win);
    omVibrate(player, 10, 4, 4);
    for (i = 0; i * sixths / 5 < BLINK_FRAMES; i++) {
        mbObjDispSet(light, i * sixths / 5 % BLINK_PERIOD < BLINK_ON);
        HuPrcVSleep();
    }
    mbObjDispSet(light, TRUE);
    return position;
}

static s32 Section(s32 position)
{
    if (position < 2) {
        return 2;
    }
    return position < 6 ? 1 : 0;
}

static s32 Payout(s32 wager, s32 section)
{
    s32 payout = wager * multiplier[section];

    return payout > MAX_PAYOUT ? MAX_PAYOUT : payout;
}

static void Coins(s32 player, s32 coins)
{
    mbCoinAddDispExec(player, coins, 1, 0);
}

/* "<payout> coins!", then the coins */
static void Win(s32 player, s32 wager, s32 section)
{
    char text[8];
    s16 win = mbWinCreate(WIN_TYPE, winMes[section], NO_SPEAKER);

    sprintf(text, "%d", Payout(wager, section));
    mbWinInsertMesSet(win, (u32)text, 0);
    mbWinWait(win);
    Coins(player, Payout(wager, section));
    PinballCheer(player);
}

static void ComPlay(s32 player, s32 coins)
{
    s32 section = mbRandMod(SECTIONS);
    s32 wager = coins / (mbRandMod(8) + 1);

    if (wager == 0) {
        wager = coins;
    }
    Coins(player, -wager);
    if (mbRandMod(100) > comBase[section] + comHandicap[GwPlayer[player].comDif & 3]) {
        Win(player, wager, section);
    } else {
        PinballSulk(player);
    }
}

void PinballWheel(s32 player)
{
    s32 coins = mbPlayerCoinGet(player);
    s32 wager, section, position;

    PinballSay(MES_WHEEL_INTRO, -1);
    if (coins == 0) {
        PinballSay(MES_WHEEL_NO_COINS, -1);
        return;
    }
    if (coins > MAX_WAGER) {
        coins = MAX_WAGER;
    }
    if (GwPlayer[player].comF) {
        ComPlay(player, coins);
        return;
    }
    wager = ChooseWager(player, coins);
    Coins(player, -wager);

    CameraTo(&chooseTarget, &chooseRot, CHOOSE_ZOOM);
    section = ChooseSection(player);
    CameraTo(&spinTarget, &spinRot, SPIN_ZOOM);
    PinballSay(MES_WHEEL_SPIN, -1);
    position = Spin(player);

    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
    PinballWheelKill();
    if (Section(position) == section) {
        Win(player, wager, section);
    } else {                                /* MPDS says nothing on a miss */
        PinballSulk(player);
    }
}
