/*
 * The flippers (the green spaces at the bottom of the table, MPDS nodes 11 12 51 52): the flipper swings and knocks
 * the player up the table onto the coin box, they bounce down to node 33 and the box showers them with 10 coins
 * (docs/bowsers-pinball.md). Sequence and timings from the user's video.
 */
#include "pinball.h"

#define FLIPPER_COINS 10
/* The left flipper's turn in degrees (the right one's is the negative): resting tip down, swung tip up the table */
#define REST -10.0f
#define SWUNG 30.0f
#define SWING_FRAMES 8              /* DS frames, as are the other _FRAMES */
#define FLIGHT_FRAMES 126
#define FLIGHT_HEIGHT 900.0f
#define BOX_TOP 184.0f
#define SQUASH_FRAMES 24
#define BOUNCE_FRAMES 36
#define BOUNCE_HEIGHT 250.0f
#define DIZZY_FRAMES 60
#define COIN_EVERY 12
#define COIN_FALL 30
#define COIN_FROM 900.0f
#define COIN_TO 120.0f
#define COIN_SPIN 12.0f
#define FLIGHT_ZOOM 2200.0f
#define BOX_ZOOM 2000.0f
#define RING_GROWTH 1.2f

static HuVecF flightRot = { -35.0f, 0.0f, 0.0f };
static HuVecF boxRot = { -28.0f, 0.0f, 0.0f };

static void Swing(MBOBJ flipper, float side, float from, float to)
{
    s32 frames = PinballFrames(SWING_FRAMES), i;

    for (i = 1; i <= frames; i++) {
        mbObjRotSet(flipper, 0.0f, side * (from + (to - from) * i / frames), 0.0f);
        HuPrcVSleep();
    }
}

/* The box squashes under the player and springs back, with a ring spreading off its top */
static void Land(s32 player, const HuVecF *top)
{
    MBOBJ box = PinballPart(PART_COIN_BOX);
    MBOBJ ring = PinballModel(FILE_COIN_RING);
    s32 frames = PinballFrames(SQUASH_FRAMES), i;
    HuVecF pos = *top;

    PinballModelsDone();
    mbObjLayerSet(ring, LAYER_OVER);
    mbObjPosSetV(ring, &pos);
    mbCameraShakeSet(10, 60.0f);
    omVibrate(player, 12, 4, 4);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;
        float squash = 0.35f * (1.0f - t) * PinballSin(540.0f * t);
        float size = 0.6f + RING_GROWTH * t;

        mbObjScaleSet(box, 1.0f + squash, 1.0f - squash, 1.0f + squash);
        pos = *top;
        pos.y -= BOX_TOP * squash;
        mbPlayerPosSetV(player, &pos);
        mbObjScaleSet(ring, size, 1.0f, size);
        Hu3DModelTPLvlSet(mbObjModelIDGet(ring), 0.95f * (1.0f - t));
        HuPrcVSleep();
    }
    mbObjScaleSet(box, 1.0f, 1.0f, 1.0f);
    mbObjKill(ring);
}

/* One coin after another out of the sky onto the player; each goes as it reaches them, with the game's sparkle */
static void Shower(const HuVecF *at)
{
    s16 coin[FLIPPER_COINS];
    s32 every = PinballFrames(COIN_EVERY), fall = PinballFrames(COIN_FALL);
    s32 length = every * (FLIPPER_COINS - 1) + fall + 1, frame, i;
    HuVecF pos = *at;

    for (i = 0; i < FLIPPER_COINS; i++) {
        coin[i] = mbCoinCreate();
        mbCoinObjDispSet(coin[i], FALSE);
    }
    for (frame = 0; frame <= length; frame++) {
        for (i = 0; i < FLIPPER_COINS; i++) {
            s32 age = frame - i * every;

            if (age < 0 || coin[i] < 0) {
                continue;
            }
            if (age > fall) {
                mbCoinObjKill(coin[i]);
                coin[i] = -1;
                continue;
            }
            pos.y = at->y + COIN_FROM + (COIN_TO - COIN_FROM) * age / fall;
            mbCoinObjDispSet(coin[i], TRUE);
            mbCoinObjPosSetV(coin[i], &pos);
            mbCoinObjRotSet(coin[i], 0.0f, COIN_SPIN * frame, 0.0f);
        }
        HuPrcVSleep();
    }
}

void PinballFlipper(s32 player, s16 masu)
{
    BOOL left = masu < MASU_FLIPPER_RIGHT;
    MBOBJ flipper = PinballPart(left ? PART_FLIPPER_L : PART_FLIPPER_R);
    float side = left ? 1.0f : -1.0f;       /* the right flipper turns the other way */
    HuVecF from, top, to;

    mbPlayerColSnapPlayerSet(player, 0);
    mbPlayerPosGet(player, &from);
    PinballPartPos(PART_COIN_BOX, &top);
    top.y += BOX_TOP;
    mbMasuPosGet(MASU_FLIPPER_LAND, &to);

    PinballMotion(player, PLAYER_MOT_JUMP, 0);
    omVibrate(player, 15, 4, 4);
    mbCameraShakeSet(8, 60.0f);
    Swing(flipper, side, REST, SWUNG);
    mbPlayerVoicePlay(player, VOICE_HIT);
    PinballFollow(player, &flightRot, FLIGHT_ZOOM);
    PinballArc(player, &from, &top, FLIGHT_HEIGHT, FLIGHT_FRAMES);
    PinballUnfollow();
    mbObjRotSet(flipper, 0.0f, side * REST, 0.0f);

    PinballLook(&to, &boxRot, BOX_ZOOM, 24);
    Land(player, &top);
    PinballArrive(player, MASU_FLIPPER_LAND);
    PinballArc(player, &top, &to, BOUNCE_HEIGHT, BOUNCE_FRAMES);
    mbPlayerRotYSet(player, 0.0f);
    PinballMotion(player, PLAYER_MOT_STUN, MOT_LOOP);
    mbCameraShakeSet(12, 60.0f);
    PinballSleep(DIZZY_FRAMES);

    Shower(&to);
    mbCoinAddDispExec(player, FLIPPER_COINS, 1, 0);
    mbPlayerMotIdleSet(player);
    mbPlayerColSnapPlayerSet(player, 1);
    PinballViewPlayer(player);
}
