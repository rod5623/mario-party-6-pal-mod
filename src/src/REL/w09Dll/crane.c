/*
 * The construction crane (MP8 .text 0x18BC4): it stands in the building site all game, and landing on a green space
 * beside it (96 or 47) gets 10 or 20 coins that it "dug up".
 *
 * MP8's model (w05.bin 9) is built where it stands and carries its own animation: an idle sway (320-678, played at
 * 0.2), and for each of the two spaces a swing of the hook, then the coin dropping. The frame ranges, the camera and
 * the coin amounts are MP8's. The model is the one thing this event keeps in memory all game.
 */
#include "koopa.h"

#define IDLE_START 320
#define IDLE_END 678
#define IDLE_SPEED 0.2f
#define VIEW_UP 250.0f              /* the camera aims this far over the player */
#define VIEW_ZOOM 1200.0f
#define COINS_SMALL 10
#define COINS_BIG 20
#define JOY_SHIFT 8.0f

typedef struct {
    s32 swingStart, swingEnd;       /* the crane turns to the space, its hook swaying */
    s32 dropStart, dropEnd;         /* the coin falls */
    HuVecF rot;                     /* the camera */
} CRANE_SIDE;

static const CRANE_SIDE sides[2] = {
    { 120, 260, 261, 298, { 10.0f, -15.0f, 0.0f } },    /* space 96 */
    { 0, 60, 61, 90, { 10.0f, 70.0f, 0.0f } },          /* space 47 */
};

static MBOBJ crane = -1;

static void Idle(void)
{
    mbObjMotionStartEndSet(crane, IDLE_START, IDLE_END);
    mbObjMotionTimeSet(crane, IDLE_START);
    mbObjAttrSet(crane, HU3D_MOTATTR_LOOP);
    mbObjMotionSpeedSet(crane, IDLE_SPEED);
}

/* Stand still at the start of a part */
static void Cue(s32 start, s32 end)
{
    mbObjAttrReset(crane, HU3D_MOTATTR_LOOP);
    mbObjMotionStartEndSet(crane, start, end);
    mbObjMotionTimeSet(crane, start);
    mbObjMotionSpeedSet(crane, 0.0f);
}

static void PlayToEnd(void)
{
    mbObjMotionSpeedSet(crane, 1.0f);
    HuPrcVSleep();
    while (!mbObjMotionEndCheck(crane)) {
        HuPrcVSleep();
    }
    mbObjMotionSpeedSet(crane, 0.0f);
}

void KoopaCraneInit(void)
{
    crane = mbObjCreate(DIR_BOARD | FILE_CRANE, NULL, 0);
    KoopaNightTint(crane);
    mbObjPosSet(crane, 0.0f, 0.0f, 0.0f);
    Idle();
}

void KoopaCraneKill(void)
{
    if (crane >= 0) {
        mbObjKill(crane);
        crane = -1;
    }
}

void KoopaCrane(s32 player, s32 side)
{
    const CRANE_SIDE *s = &sides[side];
    s32 coins = mbRandMod(2) ? COINS_BIG : COINS_SMALL;
    HuVecF centre, rot = s->rot;

    mbMoveNumDispSet(player, FALSE);
    mbWipeDissolveFadeOut();
    mbPlayerRotYSet(player, 0.0f);
    mbPlayerMotIdleSet(player);
    Cue(s->swingStart, s->swingEnd);
    mbPlayerPosGet(player, &centre);
    centre.y += VIEW_UP;
    mbCameraMovePos(&centre, &rot, NULL, VIEW_ZOOM, -1.0f, -1);
    mbCameraMoveWait();
    mbWipeDissolveFadeIn();

    PlayToEnd();
    mbWinWait(mbWinCreate(WIN_TYPE, MES(MES_CRANE), SPEAKER_KOOPA_TROOPA));
    Cue(s->dropStart, s->dropEnd);
    PlayToEnd();
    mbCoinAddDispExec(player, coins, 1, 0);
    mbPlayerMotionShiftSet(player, PLAYER_MOT_JOY, 0.0f, JOY_SHIFT, 0);
    mbPlayerMotionEndWait(player);
    HuPrcSleep(10);

    mbWipeDissolveFadeOut();
    Idle();
    mbPlayerMotIdleSet(player);
    mbCameraPlayerViewSetFast(player, 1);
    mbWipeDissolveFadeIn();
    mbMoveNumDispSet(player, TRUE);
}
