/*
 * The Bandit (MP8 .text 0x12F70), on the green spaces by his two alleys (90 and 28): for the player who lands there
 * he takes a rival's coins out of a hotel and hands them over.
 *
 * MP8's rules: in each street hotel where someone else has coins in, the victim is its top investor (the second when
 * the player is top) and the take is their coins, less the next one's, less 1: they stay just ahead. The largest take
 * of the five wins (at random among equals), at most 30. The coins leave the hotel and go to the player's own; owner,
 * size and Stars follow. With nothing to take, "It turns out nothing happened..." and no Bandit.
 *
 * The scene follows MP8's code and the user's recording (docs/koopas-tycoon-town.md, "Phase 6"): he peeks round the
 * wall beside the space, runs out and speaks; a crossfade to the hotel, where he runs in at the door; a fade, and he
 * comes out with his bag and runs off; the coin panel; a crossfade back, and he pays up. The positions beside the
 * spaces and the camera there are MP8's; the path at the hotel is placed by this mod. His model, six motions and bag
 * are loaded for the event only.
 */
#include "koopa.h"

#define MOST_COINS 30
/* motion numbers in the table below (from 1) */
#define MOT_IDLE 1
#define MOT_RUN 2
#define MOT_GESTURE 3               /* arms in, then up: "ta-da" */
#define MOT_CARRY 4                 /* running with the bag over his shoulder */
#define MOT_PEEK_1 5                /* space 28's */
#define MOT_PEEK_0 6                /* space 90's */
#define MOT_FRAMES 8.0f
#define SPACE_ZOOM 1200.0f
#define OUT_FRAMES 30
#define TURN_FRAMES 9
#define GROUND_Y 33.0f
/* at a hotel, from its middle: he runs along the pavement in front, then up to the door (+z, about 290) */
#define PAVEMENT_Z 720.0f
#define DOOR_Z 300.0f
#define INSIDE_Z 160.0f
#define RUN_FROM_X 800.0f
#define RUN_IN_FRAMES 60
#define DOOR_FRAMES 45
#define DOOR_OPEN_START 180         /* the hotels' own animation */
#define DOOR_OPEN_END 238

typedef struct {
    float hide[3], out[3], stand[3];    /* behind the wall, clear of it, beside the space */
    float yaw;                          /* from `hide` to `out` */
    float camera[3], cameraYaw;
    s32 peek;
} BANDIT_SIDE;

/* w05dll rodata 0x4C8-0x558 */
static const BANDIT_SIDE sides[2] = {
    { { -2200.0f, 30.0f, -900.0f }, { -1975.0f, 30.0f, -900.0f }, { -1975.0f, 30.0f, -510.0f }, 90.0f,
      { -1987.0f, 132.0f, -363.0f }, 20.0f, MOT_PEEK_0 },
    { { -180.0f, 30.0f, -4050.0f }, { -405.0f, 30.0f, -4050.0f }, { -405.0f, 30.0f, -3510.0f }, -90.0f,
      { -405.0f, 132.0f, -3157.0f }, -20.0f, MOT_PEEK_1 },
};

static s32 banditMot[] = { DIR_PLAY | (PLAY_BANDIT_MOT + 0), DIR_PLAY | (PLAY_BANDIT_MOT + 1),
                           DIR_PLAY | (PLAY_BANDIT_MOT + 2), DIR_PLAY | (PLAY_BANDIT_MOT + 3),
                           DIR_PLAY | (PLAY_BANDIT_MOT + 4), DIR_PLAY | (PLAY_BANDIT_MOT + 5), -1 };
static char handJoint[] = "itemhook_R";

int sprintf(char *s, const char *format, ...);

/* ---- the rules ---- */

/* The best take for `rep`: the coins (0: none), with the hotel and the victim */
static s32 Target(s32 rep, s32 *hotelOut, s32 *victimOut)
{
    s32 hotels[STREET_HOTELS], victims[STREET_HOTELS];
    s32 best = 0, count = 0;
    s32 hotel, pick;

    for (hotel = 0; hotel < STREET_HOTELS; hotel++) {
        s32 order[4];
        s32 victim, next, coins;

        if (KoopaTotal(hotel) - KoopaInvested(hotel, rep) <= 0) {
            continue;
        }
        KoopaRankGet(hotel, order);
        victim = order[0] == rep ? order[1] : order[0];
        next = order[0] == rep ? order[2] : order[1];
        coins = KoopaInvested(hotel, victim) - KoopaInvested(hotel, next) - 1;
        if (coins <= 0 || coins < best) {
            continue;
        }
        if (coins > best) {
            best = coins;
            count = 0;
        }
        hotels[count] = hotel;
        victims[count] = victim;
        count++;
    }
    if (!count) {
        return 0;
    }
    pick = mbRandMod(count);
    *hotelOut = hotels[pick];
    *victimOut = victims[pick];
    return best > MOST_COINS ? MOST_COINS : best;
}

/* ---- the scene ---- */

static void Motion(MBOBJ obj, s32 motNo, BOOL loop)
{
    mbObjMotionShiftSet(obj, motNo, 0.0f, MOT_FRAMES, loop ? MOT_LOOP : 0);
}

static void Place(MBOBJ obj, float x, float y, float z, float yaw)
{
    mbObjPosSet(obj, x, y, z);
    mbObjRotSet(obj, 0.0f, yaw, 0.0f);
}

/* Move in a straight line, facing `yaw` */
static void Run(MBOBJ obj, const float *from, const float *to, float yaw, s32 frames)
{
    s32 i;

    for (i = 0; i <= frames; i++) {
        float t = (float)i / frames;

        Place(obj, from[0] + t * (to[0] - from[0]), from[1] + t * (to[1] - from[1]), from[2] + t * (to[2] - from[2]),
              yaw);
        HuPrcVSleep();
    }
}

static void Turn(MBOBJ obj, float from, float to)
{
    s32 i;

    for (i = 0; i <= TURN_FRAMES; i++) {
        mbObjRotSet(obj, 0.0f, from + (to - from) * i / TURN_FRAMES, 0.0f);
        HuPrcVSleep();
    }
}

static void CameraOnAlley(const BANDIT_SIDE *s)
{
    HuVecF pos, rot;

    pos.x = s->camera[0];
    pos.y = s->camera[1];
    pos.z = s->camera[2];
    rot.x = -10.0f;
    rot.y = s->cameraYaw;
    rot.z = 0.0f;
    mbCameraMovePos(&pos, &rot, NULL, SPACE_ZOOM, -1.0f, -1);
    mbCameraMoveWait();
}

/* He peeks round the wall, comes out and walks up beside the space */
static void ComeOut(MBOBJ bandit, const BANDIT_SIDE *s)
{
    Place(bandit, s->hide[0], s->hide[1], s->hide[2], s->yaw);
    mbObjMotionSet(bandit, s->peek, 0);
    mbObjDispSet(bandit, TRUE);
    HuPrcSleep(15);
    mbObjMotionSpeedSet(bandit, 0.0f);
    HuPrcSleep(30);
    mbObjMotionSpeedSet(bandit, 1.0f);
    HuPrcSleep(15);
    Motion(bandit, MOT_RUN, TRUE);
    Run(bandit, s->hide, s->out, s->yaw, OUT_FRAMES);
    Turn(bandit, s->yaw, 0.0f);
    Run(bandit, s->out, s->stand, 0.0f, OUT_FRAMES);
    Motion(bandit, MOT_IDLE, TRUE);
}

static void Door(s32 hotel, BOOL open)
{
    MBOBJ model = KoopaHotelObj(hotel);

    mbObjMotionStartEndSet(model, 0, DOOR_OPEN_END);
    mbObjMotionTimeSet(model, open ? DOOR_OPEN_START : 0);
    mbObjMotionSpeedSet(model, open ? 1.0f : 0.0f);
}

/* At the hotel: in at the door, a fade, out again with the bag and away */
static void Rob(MBOBJ bandit, MBOBJ bag, s32 hotel)
{
    float x = hotelPos[hotel][0], z = hotelPos[hotel][1];
    float from[3], front[3], door[3], inside[3], away[3];

    from[0] = x + RUN_FROM_X;
    front[0] = door[0] = inside[0] = x;
    away[0] = x - RUN_FROM_X;
    from[1] = front[1] = door[1] = inside[1] = away[1] = GROUND_Y;
    from[2] = front[2] = away[2] = z + PAVEMENT_Z;
    door[2] = z + DOOR_Z;
    inside[2] = z + INSIDE_Z;

    mbWipeDissolveFadeOut();
    Place(bandit, from[0], from[1], from[2], -90.0f);
    Motion(bandit, MOT_RUN, TRUE);
    KoopaHotelBellboyShow(hotel, FALSE);    /* his card stands in the doorway's way */
    KoopaHotelLook(hotel, TRUE);
    mbWipeDissolveFadeIn();

    Run(bandit, from, front, -90.0f, RUN_IN_FRAMES);
    Turn(bandit, -90.0f, -180.0f);
    Door(hotel, TRUE);
    Run(bandit, front, door, 180.0f, DOOR_FRAMES);
    Run(bandit, door, inside, 180.0f, TURN_FRAMES);
    mbObjDispSet(bandit, FALSE);
    HuPrcSleep(15);

    mbWipeFadeOut();
    Door(hotel, FALSE);
    Motion(bandit, MOT_CARRY, TRUE);
    mbObjHookSet(bandit, handJoint, bag);
    Place(bandit, inside[0], inside[1], inside[2], 0.0f);
    HuPrcSleep(30);
    mbWipeFadeIn();

    Door(hotel, TRUE);
    mbObjDispSet(bandit, TRUE);
    mbObjDispSet(bag, TRUE);
    Run(bandit, inside, front, 0.0f, DOOR_FRAMES);
    Door(hotel, FALSE);
    Turn(bandit, 0.0f, -90.0f);
    Run(bandit, front, away, -90.0f, RUN_IN_FRAMES);
    mbObjDispSet(bandit, FALSE);
    mbObjDispSet(bag, FALSE);
    mbObjHookReset(bandit);
    KoopaHotelBellboyShow(hotel, TRUE);
}

static void Offer(s32 victim)
{
    s32 team = GwSystem.tagF != 0;
    s16 win = mbWinCreate(WIN_TYPE, MES(team ? MES_BANDIT_OFFER_TEAM : MES_BANDIT_OFFER), HUWIN_SPEAKER_NULL);

    mbWinInsertMesSet(win, mbPlayerNameMesGet(victim), 0);
    if (team) {
        mbWinInsertMesSet(win, mbPlayerNameMesGet(KoopaPartner(victim)), 1);
    }
    mbWinWait(win);
}

static void Pay(s32 coins)
{
    static char text[8];
    s16 win = mbWinCreate(WIN_TYPE, MES(coins == 1 ? MES_BANDIT_PAYS_ONE : MES_BANDIT_PAYS), HUWIN_SPEAKER_NULL);

    sprintf(text, "%d", coins);
    mbWinInsertMesSet(win, (u32)text, 1);
    mbWinWait(win);
}

void KoopaBandit(s32 player, s32 side)
{
    const BANDIT_SIDE *s = &sides[side];
    s32 changes[4] = { 0, 0, 0, 0 };
    s32 hotel, victim, coins;
    MBOBJ bandit, bag;

    coins = Target(KoopaTeamRep(player), &hotel, &victim);
    KoopaCoinsReport("bandit");
    OSReport("Tycoon Town bandit: player %d takes %d\n", player + 1, coins);
    if (!coins) {
        mbPlayerMotionShiftSet(player, PLAYER_MOT_SULK, 0.0f, MOT_FRAMES, 0);
        mbWinWait(mbWinCreate(WIN_TYPE, MES(MES_BANDIT_NOTHING), HUWIN_SPEAKER_NULL));
        mbPlayerMotIdleSet(player);
        return;
    }

    bandit = mbObjCreate(DIR_PLAY | PLAY_BANDIT, banditMot, 0);
    bag = mbObjCreate(DIR_PLAY | PLAY_BANDIT_BAG, NULL, 0);
    HuDataDirClose(DIR_PLAY);
    mbObjDispSet(bandit, FALSE);
    mbObjDispSet(bag, FALSE);
    KoopaMemReport("bandit");

    mbMoveNumDispSet(player, FALSE);
    mbWipeDissolveFadeOut();
    mbPlayerRotYSet(player, 180.0f);
    mbPlayerMotIdleSet(player);
    CameraOnAlley(s);
    mbWipeDissolveFadeIn();
    ComeOut(bandit, s);
    Offer(victim);
    Motion(bandit, MOT_GESTURE, FALSE);
    HuPrcSleep(20);

    Rob(bandit, bag, hotel);
    changes[victim] = -coins;
    KoopaHotelChangesShown(hotel, changes);

    mbWipeDissolveFadeOut();
    Place(bandit, s->stand[0], s->stand[1], s->stand[2], 0.0f);
    Motion(bandit, MOT_IDLE, TRUE);
    mbObjDispSet(bandit, TRUE);
    CameraOnAlley(s);
    mbWipeDissolveFadeIn();
    Motion(bandit, MOT_GESTURE, FALSE);
    Pay(coins);
    mbCoinAddDispExec(player, coins, 1, 0);
    mbPlayerMotionShiftSet(player, PLAYER_MOT_JOY, 0.0f, MOT_FRAMES, 0);
    mbPlayerMotionEndWait(player);
    mbPlayerMotIdleSet(player);
    Motion(bandit, MOT_IDLE, TRUE);
    mbWinWait(mbWinCreate(WIN_TYPE, MES(MES_BANDIT_BYE), HUWIN_SPEAKER_NULL));

    mbWipeDissolveFadeOut();
    mbObjKill(bandit);
    mbObjKill(bag);
    mbCameraPlayerViewSetFast(player, 1);
    mbWipeDissolveFadeIn();
    mbMoveNumDispSet(player, TRUE);
    KoopaMemReport("bandit gone");
}
