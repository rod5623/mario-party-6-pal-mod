/*
 * The cannon (MPDS nodes 22 24): the space's spring pad throws the player up, they drop into the cannon, turn it left
 * or right while a count runs down, and are shot to the left side of the table (node 9) or the right (node 45). A CPU
 * picks either, as in MPDS (docs/bowsers-pinball.md). Sequence and timings from the user's video; MPDS turns
 * it by tapping arrows, here the Control Stick does, and A fires early (the user's choice).
 */
#include "pinball.h"
#include "game/pad.h"

#define SIDES 2
#define PAD_DIP -16.0f
#define PAD_TOP 260.0f
#define DIP_FRAMES 12               /* DS frames, as are the other _FRAMES */
#define POP_FRAMES 8
#define TOSS_FRAMES 24
#define TOSS_HEIGHT 1400.0f
#define SPRING_BACK_FRAMES 40
#define CAMERA_FRAMES 36
#define UPRIGHT_FRAMES 20
#define FALL_FRAMES 30
#define FALL_HEIGHT 1200.0f
#define BOUNCE_FRAMES 8
#define TILT_FRAMES 18
#define MOUTH 132.0f                /* from the barrel's pivot to its mouth */
#define NECK 118.0f                 /* where the head joint sits, from the pivot: the mouth's dish hides what is below */
#define INSIDE_SIZE 0.65f
#define INSIDE_SINK 40.0f
#define HEAD_HEIGHT 100.0f          /* at INSIDE_SIZE, if the joint can't be read */
#define HEAD_MAX 250.0f
#define SIDE_YAW 55.0f
#define TURN_SPEED 4.0f             /* degrees a frame */
#define COUNT_FROM 5
#define COUNT_FRAMES 60
#define COUNT_HEIGHT 330.0f
#define COUNT_SIZE 1.6f
#define COM_TURNS 60                /* a CPU turns it after a second and fires a second later */
#define COM_FIRES 120
#define STICK 30
#define AIM_FRAMES 30
#define FLIGHT_FRAMES 150
#define FLIGHT_HEIGHT 900.0f
#define DIZZY_FRAMES 90
#define SMOKE_FRAMES 30
#define VIEW_ZOOM 2200.0f
#define CANNON_ZOOM 1900.0f
#define FLIGHT_ZOOM 2400.0f
#define RING_LIFT 6.0f

int sprintf(char *s, const char *format, ...);

static HuVecF padRot = { -28.0f, 0.0f, 0.0f };
static HuVecF cannonRot = { -35.0f, 0.0f, 0.0f };
static HuVecF flightRot = { -35.0f, 0.0f, 0.0f };
/* Each character's head joint (the game circles the dizzy birds round it) */
extern char *CharHeadObjNameTbl[];
s16 mbPlayerModelIDGet(s32 player);
static float headHeight;            /* the joint above the seated player's feet */

/* The pad, the space on it and the player standing on that, `height` above where they rest */
static void Raise(s32 player, s16 masu, s32 pad, const HuVecF *base, float height, BOOL riding)
{
    HuVecF pos = *base;

    pos.y += height;
    PinballPadSet(pad, height);
    mbMasuPosSetV(masu, &pos);
    if (riding) {
        mbPlayerPosSetV(player, &pos);
    }
}

/* Down a little, then up on the spring; the player flies off the top of it and it wobbles to rest */
static void Toss(s32 player, s16 masu, s32 pad)
{
    HuVecF base, from, pos;
    s32 frames, i;

    mbMasuPosGet(masu, &base);
    frames = PinballFrames(DIP_FRAMES);
    for (i = 1; i <= frames; i++) {
        Raise(player, masu, pad, &base, PAD_DIP * i / frames, TRUE);
        HuPrcVSleep();
    }
    frames = PinballFrames(POP_FRAMES);
    for (i = 1; i <= frames; i++) {
        Raise(player, masu, pad, &base, PAD_DIP + (PAD_TOP - PAD_DIP) * i / frames, TRUE);
        HuPrcVSleep();
    }
    mbCameraShakeSet(10, 60.0f);
    omVibrate(player, 15, 4, 4);
    PinballMotion(player, PLAYER_MOT_JUMP, 0);
    from = base;
    from.y += PAD_TOP;
    frames = PinballFrames(TOSS_FRAMES);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;

        pos = from;
        pos.y += TOSS_HEIGHT * t;
        mbPlayerPosSetV(player, &pos);
        Raise(player, masu, pad, &base, PAD_TOP, FALSE);
        HuPrcVSleep();
    }
    mbPlayerDispSet(player, FALSE);
    frames = PinballFrames(SPRING_BACK_FRAMES);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;
        float wobble = PAD_TOP * (1.0f - t) * PinballCos(900.0f * t);

        Raise(player, masu, pad, &base, wobble > 0.0f ? wobble : 0.0f, FALSE);
        HuPrcVSleep();
    }
    Raise(player, masu, pad, &base, 0.0f, FALSE);
}

static void BarrelSet(float pitch, float yaw)
{
    mbObjRotSet(PinballPart(PART_CANNON_BARREL), pitch, yaw, 0.0f);
    mbObjRotSet(PinballPart(PART_CANNON_WHEELS), 0.0f, yaw, 0.0f);
}

/* A point on the barrel's axis, `along` from its pivot towards the mouth */
static void Axis(float pitch, float yaw, float along, HuVecF *pos)
{
    PinballPartPos(PART_CANNON_BARREL, pos);
    pos->x += along * PinballSin(pitch) * PinballSin(yaw);
    pos->y += along * PinballCos(pitch);
    pos->z += along * PinballSin(pitch) * PinballCos(yaw);
}

static void HeadMeasure(s32 player)
{
    HuVecF head, feet;

    mbPlayerPosGet(player, &feet);
    head = feet;
    Hu3DModelObjPosGet(mbPlayerModelIDGet(player), CharHeadObjNameTbl[GwPlayer[player].charNo], &head);
    headHeight = head.y - feet.y;
    if (headHeight <= 0.0f || headHeight > HEAD_MAX) {
        headHeight = HEAD_HEIGHT;
    }
}

/* Standing inside the barrel, upright, with only the head out of the mouth */
static void Seat(s32 player, float pitch, float yaw)
{
    HuVecF pos;

    Axis(pitch, yaw, NECK, &pos);
    pos.y -= headHeight;
    mbPlayerPosSetV(player, &pos);
    mbPlayerRotYSet(player, yaw);
}

static void Tilt(float from, float to, s32 dsFrames, s32 seated)
{
    s32 frames = PinballFrames(dsFrames), i;

    for (i = 1; i <= frames; i++) {
        float pitch = from + (to - from) * i / frames;

        BarrelSet(pitch, 0.0f);
        if (seated >= 0) {
            Seat(seated, pitch, 0.0f);
        }
        HuPrcVSleep();
    }
}

/* The player drops in from above, and the barrel squashes and stretches as it takes them */
static void ClimbIn(s32 player)
{
    static const float wide[5] = { 1.0f, 1.3f, 0.8f, 1.12f, 1.0f };
    static const float tall[5] = { 1.0f, 0.6f, 1.45f, 0.85f, 1.0f };
    MBOBJ barrel = PinballPart(PART_CANNON_BARREL);
    HuVecF mouth, pos;
    s32 frames, i, k;

    Tilt(CANNON_REST_PITCH, 0.0f, UPRIGHT_FRAMES, -1);
    Axis(0.0f, 0.0f, MOUTH, &mouth);
    PinballMotion(player, PLAYER_MOT_JUMP, 0);
    mbPlayerRotYSet(player, 0.0f);
    mbPlayerDispSet(player, TRUE);
    frames = PinballFrames(FALL_FRAMES);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames, size = 1.0f - (1.0f - INSIDE_SIZE) * t * t;

        pos = mouth;
        pos.y += FALL_HEIGHT * (1.0f - t * t) - INSIDE_SINK * t;
        mbPlayerPosSetV(player, &pos);
        mbPlayerScaleSet(player, size, size, size);
        HuPrcVSleep();
    }
    mbPlayerDispSet(player, FALSE);
    PinballMotion(player, PLAYER_MOT_IDLE, MOT_LOOP);     /* out of the jump while nobody can see */
    omVibrate(player, 12, 4, 4);
    frames = PinballFrames(BOUNCE_FRAMES);
    for (k = 1; k < 5; k++) {
        for (i = 1; i <= frames; i++) {
            float t = (float)i / frames;
            float w = wide[k - 1] + (wide[k] - wide[k - 1]) * t;

            mbObjScaleSet(barrel, w, tall[k - 1] + (tall[k] - tall[k - 1]) * t, w);
            HuPrcVSleep();
        }
    }
    HeadMeasure(player);
    Seat(player, 0.0f, 0.0f);
    mbPlayerDispSet(player, TRUE);
    Tilt(0.0f, CANNON_REST_PITCH, TILT_FRAMES, player);
}

/* The side (0 left, 1 right) the player turns the cannon to before the count runs out or they press A */
static s32 Aim(s32 player)
{
    MBOBJ arrows = PinballModel(FILE_CANNON_ARROWS_ON);
    MBOBJ digit[COUNT_FROM + 1];
    HuVecF pos;
    BOOL com = GwPlayer[player].comF;
    s32 pad = GwPlayer[player].padNo;
    s32 choice = -1, comChoice = mbRandMod(SIDES);
    s32 total = PinballFrames(COUNT_FRAMES * (COUNT_FROM + 1)), second = PinballFrames(COUNT_FRAMES);
    s32 frame, n;
    float yaw = 0.0f;
    s16 win;

    PinballPartPos(PART_CANNON_WHEELS, &pos);
    mbObjPosSetV(arrows, &pos);
    for (n = 0; n <= COUNT_FROM; n++) {
        HuVecF above;

        PinballPartPos(PART_CANNON_BARREL, &above);
        above.y += COUNT_HEIGHT;
        digit[n] = PinballBillboard(FILE_BET_DIGIT + n, &above);
        mbObjScaleSet(digit[n], COUNT_SIZE, COUNT_SIZE, COUNT_SIZE);
        mbObjDispSet(digit[n], FALSE);
    }
    PinballModelsDone();

    PinballSay(MES_CANNON, -1);
    win = mbWinCreateHelp(MES_CANNON_HELP);
    for (frame = 0; frame < total; frame++) {
        float goal;

        for (n = 0; n <= COUNT_FROM; n++) {
            mbObjDispSet(digit[n], n == COUNT_FROM - frame / second);
        }
        HuPrcVSleep();
        if (com) {
            if (frame >= PinballFrames(COM_TURNS)) {
                choice = comChoice;
            }
            if (frame >= PinballFrames(COM_FIRES)) {
                break;
            }
        } else {
            if (HuPadStkX[pad] < -STICK || (HuPadDStk[pad] & PAD_BUTTON_LEFT)) {
                choice = 0;
            } else if (HuPadStkX[pad] > STICK || (HuPadDStk[pad] & PAD_BUTTON_RIGHT)) {
                choice = 1;
            }
            if (choice >= 0 && (HuPadBtnDown[pad] & PAD_BUTTON_A)) {
                break;
            }
        }
        goal = choice < 0 ? 0.0f : choice == 0 ? -SIDE_YAW : SIDE_YAW;
        if (yaw < goal) {
            yaw = yaw + TURN_SPEED < goal ? yaw + TURN_SPEED : goal;
        } else if (yaw > goal) {
            yaw = yaw - TURN_SPEED > goal ? yaw - TURN_SPEED : goal;
        }
        BarrelSet(CANNON_REST_PITCH, yaw);
        Seat(player, CANNON_REST_PITCH, yaw);
    }
    mbWinKill(win);
    for (n = 0; n <= COUNT_FROM; n++) {
        mbObjKill(digit[n]);
    }
    mbObjKill(arrows);
    if (choice < 0) {
        choice = comChoice;     /* never turned: either side */
    }
    /* finish the turn */
    for (frame = 1; frame <= PinballFrames(AIM_FRAMES); frame++) {
        float goal = choice == 0 ? -SIDE_YAW : SIDE_YAW;

        yaw += (goal - yaw) * 0.25f;
        BarrelSet(CANNON_REST_PITCH, yaw);
        Seat(player, CANNON_REST_PITCH, yaw);
        HuPrcVSleep();
    }
    return choice;
}

/* Out of the mouth in a long arc to `masu`, a ring marking it, with a puff of smoke left behind */
static void Fire(s32 player, s16 masu, float yaw)
{
    MBOBJ ring = PinballModel(FILE_TARGET);
    MBOBJ smoke;
    HuVecF mouth, to, mark, pos;
    s32 frames = PinballFrames(FLIGHT_FRAMES), smoked = PinballFrames(SMOKE_FRAMES), i;

    Axis(CANNON_REST_PITCH, yaw, MOUTH, &mouth);
    smoke = PinballBillboard(FILE_CANNON_SMOKE, &mouth);
    PinballModelsDone();
    mbMasuPosGet(masu, &to);
    mark = to;
    mark.y += RING_LIFT;
    mbObjPosSetV(ring, &mark);
    mbObjRotSet(ring, -90.0f, 0.0f, 0.0f);
    mbObjLayerSet(ring, LAYER_OVER);

    mbCameraShakeSet(15, 100.0f);
    omVibrate(player, 20, 6, 4);
    mbPlayerScaleSet(player, 1.0f, 1.0f, 1.0f);
    PinballMotion(player, PLAYER_MOT_JUMP, 0);
    mbPlayerRotYSet(player, atan2(to.x - mouth.x, to.z - mouth.z) * RAD_TO_DEG);
    PinballFollow(player, &flightRot, FLIGHT_ZOOM);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;

        PinballLerp(&mouth, &to, t, &pos);
        pos.y += FLIGHT_HEIGHT * PinballSin(180.0f * t);
        mbPlayerPosSetV(player, &pos);
        if (i <= smoked) {
            float s = (float)i / smoked, size = 2.0f + 4.0f * s;

            mbObjScaleSet(smoke, size, size, size);
            Hu3DModelTPLvlSet(mbObjModelIDGet(smoke), 0.95f * (1.0f - s));
            BarrelSet(CANNON_REST_PITCH - 12.0f * (1.0f - s), yaw);    /* the recoil */
        }
        mbObjRotSet(ring, -90.0f, 3.0f * i, 0.0f);
        HuPrcVSleep();
    }
    PinballUnfollow();
    mbObjKill(smoke);
    BarrelSet(CANNON_REST_PITCH, 0.0f);

    PinballArrive(player, masu);
    mbPlayerRotYSet(player, 0.0f);
    PinballMotion(player, PLAYER_MOT_STUN, MOT_LOOP);
    mbCameraShakeSet(15, 100.0f);
    omVibrate(player, 15, 4, 4);
    for (i = 1; i <= PinballFrames(DIZZY_FRAMES); i++) {
        mbObjRotSet(ring, -90.0f, 3.0f * (frames + i), 0.0f);
        HuPrcVSleep();
    }
    mbObjKill(ring);
}

void PinballCannon(s32 player, s16 masu)
{
    s32 pad = masu == MASU_CANNON_PAD ? 0 : 1;
    HuVecF at, cannon;
    s32 choice;

    mbPlayerColSnapPlayerSet(player, 0);
    mbMasuPosGet(masu, &at);
    PinballLook(&at, &padRot, VIEW_ZOOM, CAMERA_FRAMES);
    Toss(player, masu, pad);

    PinballPartPos(PART_CANNON_BARREL, &cannon);
    PinballLook(&cannon, &cannonRot, CANNON_ZOOM, CAMERA_FRAMES);
    ClimbIn(player);
    choice = Aim(player);
    Fire(player, choice == 0 ? MASU_CANNON_LEFT : MASU_CANNON_RIGHT, choice == 0 ? -SIDE_YAW : SIDE_YAW);

    mbPlayerMotIdleSet(player);
    mbPlayerColSnapPlayerSet(player, 1);
    PinballViewPlayer(player);
}
