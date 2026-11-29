/*
 * Bowser's Zero Flame (landing in the Bowser Zone, MPDS nodes 53-57): all the player's coins and Stars. Someone with
 * neither is let off (docs/bowsers-pinball.md).
 *
 * As on the user's video: a fireball flies in and knocks the player up, their Stars and coins burst out, circle and
 * fall away, a purple 0 grows and fades, and Bowser names the attack. Only the burst is for show: the coins and Stars
 * are taken with the game's own popups after it.
 */
#include "pinball.h"

#define SHOWN 3                     /* the most Stars, and coins, the burst shows */
#define FLY_FRAMES 30               /* DS frames, as are the other _FRAMES */
#define HIT_FRAMES 36
#define JUMP_HEIGHT 220.0f
#define BURST_FRAMES 36
#define CIRCLE_FRAMES 60
#define FALL_FRAMES 36
#define ZERO_GROW 72
#define ZERO_FADE 24
#define BURST_HEIGHT 420.0f
#define RADIUS 200.0f
#define CIRCLE_SPEED 5.0f           /* degrees a frame */
#define SPIN_SPEED 9.0f
#define ZERO_HEIGHT 220.0f
#define FIRE_SIZE 1.6f
#define STAR_SIZE 0.8f

static const HuVecF fireFrom = { -800.0f, 750.0f, -300.0f };    /* up and to the left, where Bowser is */

static void Fireball(s32 player)
{
    MBOBJ fire;
    HuVecF at, from, to, pos;
    s32 frames = PinballFrames(FLY_FRAMES), i;

    mbPlayerPosGet(player, &at);
    from = at;
    from.x += fireFrom.x;
    from.y += fireFrom.y;
    from.z += fireFrom.z;
    to = at;
    to.y += 80.0f;
    fire = PinballBillboard(FILE_FIREBALL, &from);
    PinballModelsDone();
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames, size = FIRE_SIZE * (0.8f + 0.4f * t);

        PinballLerp(&from, &to, t * t, &pos);
        mbObjPosSetV(fire, &pos);
        mbObjScaleSet(fire, size, size, size);
        PinballFaceCamera(fire, 14.0f * i);
        HuPrcVSleep();
    }
    mbCameraShakeSet(30, 100.0f);
    omVibrate(player, 40, 6, 4);
    PinballMotion(player, PLAYER_MOT_JUMP, 0);
    frames = PinballFrames(HIT_FRAMES);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames, size = FIRE_SIZE * (1.2f + t);

        mbObjScaleSet(fire, size, size, size);
        Hu3DModelTPLvlSet(mbObjModelIDGet(fire), 0.95f * (1.0f - t));
        pos = at;
        pos.y += JUMP_HEIGHT * PinballSin(180.0f * t);
        mbPlayerPosSetV(player, &pos);
        HuPrcVSleep();
    }
    mbObjKill(fire);
    PinballMotion(player, PLAYER_MOT_STUN, MOT_LOOP);
}

/* The Stars and coins fly up out of the player, go round and drop out of sight */
static void Burst(s32 player, s32 stars, s32 coins)
{
    s32 star[SHOWN];
    s16 coin[SHOWN];
    s32 total = stars + coins;
    s32 up = PinballFrames(BURST_FRAMES), circle = PinballFrames(CIRCLE_FRAMES), down = PinballFrames(FALL_FRAMES);
    HuVecF at, pos;
    s32 frame, i;

    mbPlayerPosGet(player, &at);
    for (i = 0; i < stars; i++) {
        star[i] = mbStarObjCreate();
    }
    for (i = 0; i < coins; i++) {
        coin[i] = mbCoinCreate();
    }
    for (frame = 1; frame <= up + circle + down; frame++) {
        float rise = frame < up ? PinballSin(90.0f * frame / up) : 1.0f;
        float fall = frame > up + circle ? (float)(frame - up - circle) / down : 0.0f;
        float spin = SPIN_SPEED * frame;

        for (i = 0; i < total; i++) {
            float angle = 360.0f * i / total + CIRCLE_SPEED * frame;

            pos.x = at.x + RADIUS * rise * PinballCos(angle);
            pos.y = at.y + 100.0f + (BURST_HEIGHT - 100.0f) * rise - BURST_HEIGHT * 1.4f * fall * fall;
            pos.z = at.z + RADIUS * rise * PinballSin(angle);
            if (i < stars) {
                float size = STAR_SIZE * (1.0f - 0.6f * fall);

                mbStarObjPosSetV(star[i], &pos);
                mbStarObjRotSet(star[i], 0.0f, spin, 0.0f);
                mbStarObjScaleSet(star[i], size, size, size);
            } else {
                mbCoinObjPosSetV(coin[i - stars], &pos);
                mbCoinObjRotSet(coin[i - stars], 0.0f, spin, 0.0f);
                mbCoinObjAlphaSet(coin[i - stars], 1.0f - fall);
            }
        }
        HuPrcVSleep();
    }
    for (i = 0; i < stars; i++) {
        mbStarObjKill(star[i]);
    }
    for (i = 0; i < coins; i++) {
        mbCoinObjKill(coin[i]);
    }
}

static void Zero(s32 player)
{
    MBOBJ zero;
    HuVecF at;
    s32 grow = PinballFrames(ZERO_GROW), fade = PinballFrames(ZERO_FADE), i;

    mbPlayerPosGet(player, &at);
    at.y += ZERO_HEIGHT;
    at.z += 50.0f;
    zero = PinballBillboard(FILE_ZERO, &at);
    PinballModelsDone();
    for (i = 1; i <= grow + fade; i++) {
        float size = 0.3f + 3.0f * (float)i / (grow + fade);
        float alpha = i > grow ? (float)(grow + fade - i) / fade : 1.0f;

        mbObjScaleSet(zero, size, size, size);
        Hu3DModelTPLvlSet(mbObjModelIDGet(zero), 0.9f * alpha);
        HuPrcVSleep();
    }
    mbObjKill(zero);
}

void PinballZeroFlame(s32 player)
{
    s32 coin = mbPlayerCoinGet(player);
    s32 star = mbPlayerStarGet(player);

    if (coin == 0 && star == 0) {
        PinballSayAs(MES_FLAME_NOTHING, SPEAKER_BOWSER);
        return;
    }
    mbPlayerRotYSet(player, 0.0f);
    PinballSayAs(MES_FLAME, SPEAKER_BOWSER);
    Fireball(player);
    Burst(player, star < SHOWN ? star : SHOWN, coin < SHOWN ? coin : SHOWN);
    if (coin > 0) {
        mbCoinAddDispExec(player, -coin, 1, 0);
    }
    if (star > 0) {
        PinballStarChange(player, -star);
    }
    Zero(player);
    PinballSulk(player);
    PinballSayAs(MES_FLAME_LAUGH, SPEAKER_BOWSER);
    PinballSayAs(MES_FLAME_NAME, SPEAKER_BOWSER);
}
