/*
 * The plunger (MPDS nodes 46 47 48) shoots the player into the Star Zone or the Bowser Zone, the Star Zone being
 * likelier the further behind they are: 10 / 20 / 25 / 30% for 1st to 4th (MPDS's table; docs/bowsers-pinball.md).
 *
 * As on the user's videos: the space opens and they drop through, slide down the lane onto the plunger, Bowser sends
 * them off (whichever way it will go), the plunger throws them up the lane, round the top rail and down the left side,
 * and at the arrow they carry on into the Bowser Zone or veer into the Star Zone.
 */
#include "pinball.h"

#define FLASHES 3
#define FLASH_FRAMES 5              /* DS frames, as are the other _FRAMES */
#define DROP_FRAMES 24
#define DROP_DEPTH 300.0f
#define SPACE_BACK_FRAMES 30
#define PAN_FRAMES 54
#define SLIDE_FRAMES 36
#define SEATED_FRAMES 30
#define PULL 600.0f
#define PULL_FRAMES 36
#define HOLD_FRAMES 18
#define SNAP_FRAMES 4
#define OVERSHOOT -60.0f
#define RIDE_FRAMES 156
#define DIZZY_FRAMES 60
#define LANE_ZOOM 3000.0f
#define RIDE_ZOOM 2800.0f

/* A 0-99 roll reaching this sends a player of that rank to the Star Zone */
static const u8 starRoll[4] = { 90, 80, 75, 70 };

static HuVecF laneRot = { -60.0f, 0.0f, 0.0f };
static HuVecF rideRot = { -55.0f, 0.0f, 0.0f };
static HuVecF laneTarget = { 2392.0f, 0.0f, -1900.0f };
static HuVecF laneTop = { 2392.0f, 16.0f, -3600.0f };
static const HuVecF seat = { 2392.0f, 230.0f, -1520.0f };      /* on the plunger's head */

/* The ride, read off the board model (MPDS's coordinates times 8): up the lane, round the top rail, down the left */
static const HuVecF ride[] = {
    { 2392.0f, 224.0f, -1520.0f }, { 2392.0f, 20.0f, -2400.0f }, { 2392.0f, 20.0f, -4480.0f },
    { 2384.0f, 240.0f, -4840.0f }, { 2336.0f, 432.0f, -5200.0f }, { 1760.0f, 432.0f, -5696.0f },
    { 760.0f, 432.0f, -5920.0f }, { 0.0f, 432.0f, -5960.0f }, { -480.0f, 432.0f, -5920.0f },
    { -1040.0f, 432.0f, -5744.0f }, { -1480.0f, 304.0f, -5456.0f }, { -1720.0f, 216.0f, -5320.0f },
    { -1936.0f, 240.0f, -5120.0f }, { -1968.0f, 264.0f, -4800.0f }, { -1968.0f, 344.0f, -4000.0f },
    { -1968.0f, 352.0f, -3360.0f },
};
/* From the fork to each zone; the space itself ends the path */
static const HuVecF toBowser[] = { { -1960.0f, 344.0f, -2720.0f } };
static const HuVecF toStar[] = {
    { -1720.0f, 352.0f, -3216.0f }, { -1400.0f, 112.0f, -3184.0f }, { -1200.0f, 24.0f, -3120.0f },
};

#define RIDE_POINTS (sizeof(ride) / sizeof(ride[0]))
#define BRANCH_MAX 3

/* The space blinks, goes, and the player falls through where it was */
static void TrapDoor(s32 player, s16 masu)
{
    HuVecF at, pos;
    s32 frames = PinballFrames(DROP_FRAMES), i;

    mbMasuPosGet(masu, &at);
    for (i = 0; i < FLASHES; i++) {
        mbMasuTypeSet(masu, MASU_KIND_NONE);
        PinballSleep(FLASH_FRAMES);
        mbMasuTypeSet(masu, MASU_KIND_HATENA);
        PinballSleep(FLASH_FRAMES);
    }
    mbMasuTypeSet(masu, MASU_KIND_NONE);
    PinballMotion(player, PLAYER_MOT_JUMP, 0);
    omVibrate(player, 10, 4, 4);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;

        pos = at;
        pos.y -= DROP_DEPTH * t * t;
        mbPlayerPosSetV(player, &pos);
        HuPrcVSleep();
    }
    mbPlayerDispSet(player, FALSE);
    PinballSleep(SPACE_BACK_FRAMES);
    mbMasuTypeSet(masu, MASU_KIND_HATENA);
}

/* Draw the plunger back with the player on it, and let go */
static void Launch(s32 player)
{
    s32 frames = PinballFrames(PULL_FRAMES), i;
    HuVecF pos;

    for (i = 1; i <= frames; i++) {
        float pull = PULL * PinballSin(90.0f * i / frames);

        PinballPlungerSet(pull);
        pos = seat;
        pos.z += pull;
        mbPlayerPosSetV(player, &pos);
        HuPrcVSleep();
    }
    PinballSleep(HOLD_FRAMES);
    frames = PinballFrames(SNAP_FRAMES);
    for (i = 1; i <= frames; i++) {
        float pull = PULL + (OVERSHOOT - PULL) * i / frames;

        PinballPlungerSet(pull);
        pos = seat;
        pos.z += pull;
        mbPlayerPosSetV(player, &pos);
        HuPrcVSleep();
    }
    mbCameraShakeSet(12, 100.0f);
    omVibrate(player, 20, 6, 4);
}

/* The player stays dazed, as they sat on the plunger */
static void Ride(s32 player, s16 masu, const HuVecF *branch, s32 count)
{
    HuVecF points[RIDE_POINTS + BRANCH_MAX + 1];
    s32 i, n = 0;

    for (i = 0; i < RIDE_POINTS; i++) {
        points[n++] = ride[i];
    }
    for (i = 0; i < count; i++) {
        points[n++] = branch[i];
    }
    mbMasuPosGet(masu, &points[n++]);
    PinballFollow(player, &rideRot, RIDE_ZOOM);
    PinballPlungerSet(0.0f);
    PinballPath(player, points, n, RIDE_FRAMES);
    PinballUnfollow();
}

void PinballPlunger(s32 player, s16 masu)
{
    BOOL lucky = mbRandMod(100) >= starRoll[PinballRank(player)];
    s16 goal = lucky ? MASU_PLUNGE_STAR : MASU_PLUNGE_BOWSER;
    HuVecF end = seat;

    mbPlayerColSnapPlayerSet(player, 0);
    TrapDoor(player, masu);

    PinballLook(&laneTarget, &laneRot, LANE_ZOOM, PAN_FRAMES);
    mbPlayerRotYSet(player, 0.0f);
    mbPlayerPosSetV(player, &laneTop);
    mbPlayerDispSet(player, TRUE);
    PinballArc(player, &laneTop, &end, 60.0f, SLIDE_FRAMES);
    omVibrate(player, 10, 4, 4);
    PinballMotion(player, PLAYER_MOT_STUN, MOT_LOOP);
    PinballSleep(SEATED_FRAMES);
    PinballSayAs(MES_PLUNGER, SPEAKER_BOWSER);

    Launch(player);
    if (lucky) {
        Ride(player, goal, toStar, sizeof(toStar) / sizeof(toStar[0]));
    } else {
        Ride(player, goal, toBowser, sizeof(toBowser) / sizeof(toBowser[0]));
    }
    PinballArrive(player, goal);
    mbPlayerRotYSet(player, 0.0f);
    PinballMotion(player, PLAYER_MOT_STUN, MOT_LOOP);
    mbCameraShakeSet(15, 100.0f);
    omVibrate(player, 15, 4, 4);
    PinballSleep(DIZZY_FRAMES);
    PinballViewPlayer(player);
    PinballSay(lucky ? MES_STAR_ZONE : MES_BOWSER_ZONE, -1);
    mbPlayerMotIdleSet(player);
    mbPlayerColSnapPlayerSet(player, 1);
}
