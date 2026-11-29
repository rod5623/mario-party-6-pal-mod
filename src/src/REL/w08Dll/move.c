/*
 * What the events share: messages, reactions, a player's rank, DS-frame timing, models that face the camera, and moving a player
 * through the air or along the table.
 *
 * Event timings are in DS frames (60 a second), as measured on the user's videos; PinballFrames turns them into ours.
 */
#include "pinball.h"

#define SEGMENTS 24                 /* the most legs a path has */
#define PATH_TURN 15                /* frames the camera takes to reach the player */

void PinballSayAs(u32 mes, s32 speaker)
{
    mbWinWait(mbWinCreate(WIN_TYPE, mes, speaker));
}

void PinballSay(u32 mes, s32 player)
{
    s16 win = mbWinCreate(WIN_TYPE, mes, NO_SPEAKER);

    if (player >= 0) {
        mbWinInsertMesSet(win, mbPlayerNameMesGet(player), 0);
    }
    mbWinWait(win);
}

/* The number of players with more Stars, or as many and more coins: 0 for the leader (MPDS's ranking). */
s32 PinballRank(s32 player)
{
    s32 star = mbPlayerStarGet(player);
    s32 coin = mbPlayerCoinGet(player);
    s32 i, rank = 0;

    for (i = 0; i < 4; i++) {
        s32 other = mbPlayerStarGet(i);
        if (i != player && (other > star || (other == star && mbPlayerCoinGet(i) > coin))) {
            rank++;
        }
    }
    return rank;
}

/* DS frames per 5 of ours */
s32 PinballSixths(void)
{
    return VIGetTvFormat() == VI_PAL ? 6 : 5;
}

s32 PinballFrames(s32 dsFrames)
{
    s32 frames = dsFrames * 5 / PinballSixths();

    return frames > 0 ? frames : 1;
}

void PinballSleep(s32 dsFrames)
{
    HuPrcSleep(PinballFrames(dsFrames));
}

void PinballLerp(const HuVecF *from, const HuVecF *to, float t, HuVecF *out)
{
    out->x = from->x + t * (to->x - from->x);
    out->y = from->y + t * (to->y - from->y);
    out->z = from->z + t * (to->z - from->z);
}

/* Turn a model's face (+z) to the board camera */
void PinballFaceCamera(MBOBJ obj, float roll)
{
    void *camera = mbCameraGet();

    mbObjRotSet(obj, CAMERA_PITCH(camera), CAMERA_YAW(camera), roll);
}

/* One of w08.bin's models. Call PinballModelsDone after the last one: reading a file keeps the whole archive loaded. */
MBOBJ PinballModel(s32 file)
{
    return mbObjCreate(PinballBoardDir() | file, NULL, 0);
}

void PinballModelsDone(void)
{
    HuDataDirClose(PinballBoardDir());
}

MBOBJ PinballBillboard(s32 file, HuVecF *pos)
{
    MBOBJ obj = PinballModel(file);

    mbObjPosSetV(obj, pos);
    PinballFaceCamera(obj, 0.0f);
    mbObjLayerSet(obj, LAYER_OVER);
    return obj;
}

void PinballMotion(s32 player, s32 motNo, u32 attr)
{
    mbPlayerMotionShiftSet(player, motNo, 0.0f, MOT_SHIFT, attr);
}

/* A reaction as the board's own: face the camera, play the motion with its voice line, then stand again */
static void React(s32 player, s32 motNo, s32 voice)
{
    mbPlayerRotYSet(player, 0.0f);
    PinballMotion(player, motNo, 0);
    mbPlayerWinLoseVoicePlay(player, motNo, voice);
    mbPlayerMotionEndWait(player);
    PinballMotion(player, PLAYER_MOT_IDLE, MOT_LOOP);
}

void PinballCheer(s32 player)
{
    React(player, PLAYER_MOT_JOY, VOICE_JOY);
}

void PinballSulk(s32 player)
{
    React(player, PLAYER_MOT_SULK, VOICE_SULK);
}

/* A blue space's reaction to coins: up with a cheer-like line, or the sulk for losing them */
void PinballCoinReact(s32 player, s32 gain)
{
    if (gain) {
        React(player, PLAYER_MOT_GAIN, VOICE_GAIN);
    } else {
        PinballSulk(player);
    }
}

static void Heading(s32 player, const HuVecF *from, const HuVecF *to)
{
    float dx = to->x - from->x, dz = to->z - from->z;

    if (dx * dx + dz * dz > 1.0f) {
        mbPlayerRotYSet(player, atan2(dx, dz) * RAD_TO_DEG);
    }
}

/* From `from` to `to` along an arc `height` above the straight line */
void PinballArc(s32 player, const HuVecF *from, const HuVecF *to, float height, s32 dsFrames)
{
    s32 frames = PinballFrames(dsFrames), i;
    HuVecF pos;

    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;

        PinballLerp(from, to, t, &pos);
        pos.y += height * PinballSin(180.0f * t);
        mbPlayerPosSetV(player, &pos);
        HuPrcVSleep();
    }
}

static float Distance(const HuVecF *a, const HuVecF *b)
{
    float x = b->x - a->x, y = b->y - a->y, z = b->z - a->z;

    return sqrtf(x * x + y * y + z * z);
}

static float Spline(float a, float b, float c, float d, float t)
{
    return 0.5f * (2.0f * b + (c - a) * t + (2.0f * a - 5.0f * b + 4.0f * c - d) * t * t
                   + (3.0f * b - a - 3.0f * c + d) * t * t * t);
}

/* Along a smooth curve through `points` (Catmull-Rom), at an even speed, facing the way they go */
void PinballPath(s32 player, const HuVecF *points, s32 count, s32 dsFrames)
{
    float length[SEGMENTS], total = 0.0f, done = 0.0f;
    s32 frames = PinballFrames(dsFrames), i, k = 0;
    HuVecF pos, prev = points[0];

    for (i = 0; i < count - 1; i++) {
        length[i] = Distance(&points[i], &points[i + 1]);
        total += length[i];
    }
    for (i = 1; i <= frames; i++) {
        float at = total * i / frames, t;
        const HuVecF *a, *b, *c, *d;

        while (k < count - 2 && at > done + length[k]) {
            done += length[k++];
        }
        t = length[k] > 0.0f ? (at - done) / length[k] : 1.0f;
        if (t > 1.0f) {
            t = 1.0f;
        }
        a = &points[k > 0 ? k - 1 : 0];
        b = &points[k];
        c = &points[k + 1];
        d = &points[k + 2 < count ? k + 2 : count - 1];
        pos.x = Spline(a->x, b->x, c->x, d->x, t);
        pos.y = Spline(a->y, b->y, c->y, d->y, t);
        pos.z = Spline(a->z, b->z, c->z, d->z, t);
        mbPlayerPosSetV(player, &pos);
        Heading(player, &prev, &pos);
        prev = pos;
        HuPrcVSleep();
    }
}

/* The camera goes to the player and stays with them until PinballUnfollow */
void PinballFollow(s32 player, HuVecF *rot, float zoom)
{
    mbCameraMoveObj(mbPlayerObjIDGet(player), rot, NULL, zoom, -1.0f, PATH_TURN);
}

void PinballUnfollow(void)
{
    mbCameraFocusObjSet(-1);
}

void PinballLook(const HuVecF *target, HuVecF *rot, float zoom, s32 dsFrames)
{
    HuVecF pos = *target;

    mbCameraMovePos(&pos, rot, NULL, zoom, -1.0f, PinballFrames(dsFrames));
    mbCameraMoveWait();
}

void PinballViewPlayer(s32 player)
{
    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
}

/* The player is on `masu` from now on (the same bookkeeping as the debug warp orb) */
void PinballArrive(s32 player, s16 masu)
{
    GwPlayer[player].masuIdPrev = GwPlayer[player].masuId;
    GwPlayer[player].masuId = masu;
    mbev_PlayerColMasuSet(player, masu, 1);
}
