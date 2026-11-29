/*
 * The Star Zone (passing MPDS node 62, which only the plunger leads to): 1 to 3 Stars, with MPDS's odds by rank
 * (docs/bowsers-pinball.md). The player walks on.
 *
 * As on the user's video: two messages, then a box of x1 / x2 / x3 with a hand going up and down it. The count is
 * already rolled and nobody presses anything: the hand is show, and stops on it. The Stars then come down.
 */
#include "pinball.h"

#define CHOICES 3
#define HAND_STEPS 12               /* moves the hand makes before it may stop */
#define STEP_FRAMES 18              /* DS frames, as are the other _FRAMES */
#define PICKED_FRAMES 48
#define PICKED_SIZE 1.25f
#define BOX_HEIGHT 400.0f
#define BOX_FRONT 4.0f
#define ROW_STEP 85.0f              /* tools/mpds/event_art.py ROW_Y, HAND_X */
#define HAND_X -125.0f
/* The engine draws translucent models farthest first by distance from the camera, so a row high on the box, farther
   away than the box's middle, would be painted over by the box. A later layer than the box's draws on top. */
#define LAYER_ROWS (LAYER_OVER + 1)
#define STARS_FRAMES 36
#define MERGE_FRAMES 18
#define STAR_FROM 800.0f
#define STAR_TO 240.0f
#define STAR_SPREAD 130.0f
#define STAR_SPIN 6.0f

int sprintf(char *s, const char *format, ...);

/* The chance of 1 and of 2 Stars out of 100, by rank; the rest is 3. (MPDS's 2nd row is 50, 40, 20.) */
static const u8 odds[4][2] = { { 60, 30 }, { 50, 40 }, { 30, 40 }, { 10, 50 } };

static s32 StarRoll(s32 rank)
{
    s32 roll = mbRandMod(100);

    if (roll < odds[rank][0]) {
        return 1;
    }
    return roll < odds[rank][0] + odds[rank][1] ? 2 : 3;
}

/* A place on the box, which faces the camera: x to the right, y up its face, front out of it */
static void BoxPoint(const HuVecF *centre, float x, float y, float front, HuVecF *out)
{
    float pitch = CAMERA_PITCH(mbCameraGet());

    out->x = centre->x + x;
    out->y = centre->y + y * PinballCos(pitch) - front * PinballSin(pitch);
    out->z = centre->z + y * PinballSin(pitch) + front * PinballCos(pitch);
}

static void ShowChoice(s32 player, s32 stars)
{
    static const s32 path[4] = { 0, 1, 2, 1 };
    MBOBJ panel, hand, row[CHOICES];
    HuVecF centre, pos;
    s32 step, i, frames;

    mbPlayerPosGet(player, &centre);
    centre.y += BOX_HEIGHT;
    panel = PinballBillboard(FILE_STAR_PANEL, &centre);
    for (i = 0; i < CHOICES; i++) {
        BoxPoint(&centre, 0.0f, ROW_STEP * (1 - i), BOX_FRONT, &pos);
        row[i] = PinballBillboard(FILE_STAR_ROW + i, &pos);
        mbObjLayerSet(row[i], LAYER_ROWS);
    }
    BoxPoint(&centre, HAND_X, ROW_STEP, 2.0f * BOX_FRONT, &pos);
    hand = PinballBillboard(FILE_STAR_HAND, &pos);
    mbObjLayerSet(hand, LAYER_ROWS);
    PinballModelsDone();

    for (step = 0; ; step++) {
        s32 at = path[step % 4];

        BoxPoint(&centre, HAND_X, ROW_STEP * (1 - at), 2.0f * BOX_FRONT, &pos);
        mbObjPosSetV(hand, &pos);
        if (step >= HAND_STEPS && at == stars - 1) {
            break;
        }
        PinballSleep(STEP_FRAMES);
    }
    omVibrate(player, 8, 4, 4);
    BoxPoint(&centre, 0.0f, ROW_STEP * (2 - stars), 3.0f * BOX_FRONT, &pos);
    mbObjPosSetV(row[stars - 1], &pos);
    frames = PinballFrames(PICKED_FRAMES);
    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;
        float size = PICKED_SIZE + 0.2f * (1.0f - t) * PinballSin(720.0f * t);

        mbObjScaleSet(row[stars - 1], size, size, size);
        HuPrcVSleep();
    }
    mbObjKill(panel);
    mbObjKill(hand);
    for (i = 0; i < CHOICES; i++) {
        mbObjKill(row[i]);
    }
}

/* The Stars come down in a row and meet over the player's head */
static void Descend(s32 player, s32 stars)
{
    s32 star[CHOICES];
    s32 down = PinballFrames(STARS_FRAMES), merge = PinballFrames(MERGE_FRAMES);
    HuVecF at, pos;
    s32 frame, i;

    mbPlayerPosGet(player, &at);
    for (i = 0; i < stars; i++) {
        star[i] = mbStarObjCreate();
    }
    for (frame = 1; frame <= down + merge; frame++) {
        float fall = frame < down ? (float)frame / down : 1.0f;
        float close = frame > down ? (float)(frame - down) / merge : 0.0f;

        for (i = 0; i < stars; i++) {
            pos = at;
            pos.x += STAR_SPREAD * (i - 0.5f * (stars - 1)) * (1.0f - close);
            pos.y += STAR_FROM + (STAR_TO - STAR_FROM) * fall;
            mbStarObjPosSetV(star[i], &pos);
            mbStarObjRotSet(star[i], 0.0f, close > 0.0f ? STAR_SPIN * (frame - down) : 0.0f, 0.0f);
        }
        HuPrcVSleep();
    }
    for (i = 0; i < stars; i++) {
        mbStarObjKill(star[i]);
    }
}

void PinballStarZone(s32 player)
{
    char text[12];
    s32 stars = StarRoll(PinballRank(player));
    s16 win;

    mbMoveNumDispSet(player, FALSE);
    mbPlayerMotIdleSet(player);
    mbPlayerRotYSet(player, 0.0f);
    PinballViewPlayer(player);

    PinballSay(MES_STAR_GOOD, -1);
    PinballSay(MES_STAR_HERE, -1);
    ShowChoice(player, stars);

    sprintf(text, stars == 1 ? "%d Star" : "%d Stars", stars);
    win = mbWinCreate(WIN_TYPE, MES_STAR_REWARD, NO_SPEAKER);
    mbWinInsertMesSet(win, (u32)text, 0);
    mbWinWait(win);

    Descend(player, stars);
    PinballStarChange(player, stars);
    PinballCheer(player);

    mbMoveNumDispSet(player, TRUE);
    PinballMotion(player, PLAYER_MOT_WALK, MOT_LOOP);
}

/* The game's Star popup, then the Stars (negative takes them) */
void PinballStarChange(s32 player, s32 stars)
{
    mbStarDispPlayerCreate(player, stars);
    while (!mbStarDispCheck(player)) {
        HuPrcVSleep();
    }
    mbPlayerStarAdd(player, stars);
}
