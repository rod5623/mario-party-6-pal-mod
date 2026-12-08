/*
 * DK and Bowser spaces, as Mario Party 8 runs them (DK .text 0x19488, Bowser 0x1C208): they change the coins put into
 * a hotel, and never give or take Stars themselves. Stars follow the hotel's owner and size (KoopaHotelChanges).
 *
 * MP6 still chooses which one by the time of day (DK by day, Bowser by night); MP8's flip of every DK space to
 * Bowser's after DK is not used. The landing reaches KoopaDkBowser through the DOL hook word KOOPA_LANDING_HOOK
 * (apply_koopa_hooks_patch.py) in place of MP6's own DK and Bowser events.
 *
 * DK: a random street hotel that nobody owns fully (the top investor under 100), or a secret one if every street
 * hotel is full; none, and he leaves. The player's coins there go up by 20, or to 100 from over 80, and by 1 more
 * where they would end equal with the leader (0x11EB4).
 * Bowser: a random street hotel with coins in it, or a secret one if no street hotel has any; each investor there
 * loses 10 (not below 0). With no coins in any hotel he gives the player 10 coins instead.
 *
 * The scene follows the user's recordings of MP8 (docs/koopas-tycoon-town.md, "Phase 6"): the cab drives in along
 * the road behind the space and stops, DK or Bowser jumps out, a crossfade takes him to the hotel's door, the coin
 * panel shows the coins before and after, and a crossfade brings him back to the cab, which drives off with him.
 * MP8's cabs (w05.bin 18 and 19); MP6's own DK (donkey.bin) and Bowser (capsulechar1.bin), copied into w09p.bin.
 * The motions were picked by drawing their joints.
 */
#include "koopa.h"

#define DK_COINS 20
#define DK_TOP_UP_FROM 80           /* over this, DK fills the player up to INVEST_CAP */
#define BOWSER_COINS 10
#define BAILOUT_COINS 10

/* motion numbers in the tables below (from 1) */
#define DK_MOT_IDLE 1
#define DK_MOT_JUMP 2
#define DK_MOT_LAND 3
#define DK_MOT_CHEER 4
#define BOWSER_MOT_IDLE 1
#define BOWSER_MOT_TALK 2
#define BOWSER_MOT_LAUGH 3
#define BOWSER_MOT_JUMP 4           /* crouch, spring and landing in one */
#define MOT_SHIFT_FRAMES 8.0f

/* The cab: both DK / Bowser spaces sit beside a road that runs along x (MP8's crosswalk nodes 76 / 63 and 24 / 74 cross
   it). It arrives from the left, as the board camera sees it, and stops in the near lane beside the space. DK or
   Bowser gets out to the right of the space: space 15 has a building on the left that hides anyone standing there. */
#define CAB_LANE 130.0f             /* from the road's middle towards the space */
#define CAB_ALONG 240.0f            /* x from the space */
#define CAB_RUN 2600.0f             /* how far it drives in and away */
#define CAB_Y 2.0f                  /* the road */
#define CAB_YAW 90.0f               /* facing +x, if the model's front is +z */
#define CAB_ARRIVE_FRAMES 60
#define CAB_LEAVE_FRAMES 45
#define CAB_FADE_MS 500             /* the engine's sound, once the cab has driven off */
#define SEAT_Y 90.0f
#define STAND_FROM_SPACE 170.0f     /* towards the road */
#define STAND_ALONG 260.0f
#define JUMP_FRAMES 24
#define JUMP_HEIGHT 160.0f
#define HOTEL_DOOR_Z 780.0f         /* in front of a hotel (+z of its middle; its garden reaches about 700), facing it */
#define HOTEL_DOOR_X -220.0f        /* beside the bellboy's card */
#define GROUND_Y 33.0f
#define PI 3.14159265f

typedef struct {
    s16 masu;
    float roadZ;
} CAB_STOP;

static const CAB_STOP cabStops[] = { { 15, -2298.0f }, { 61, 630.0f } };
#define FALLBACK_ROAD -600.0f       /* any other DK / Bowser space: a road taken to be this far towards -z */

static s32 dkMot[] = { DIR_PLAY | (PLAY_DK_MOT + 0), DIR_PLAY | (PLAY_DK_MOT + 1), DIR_PLAY | (PLAY_DK_MOT + 2),
                       DIR_PLAY | (PLAY_DK_MOT + 3), -1 };
static s32 bowserMot[] = { DIR_PLAY | (PLAY_BOWSER_MOT + 0), DIR_PLAY | (PLAY_BOWSER_MOT + 1),
                           DIR_PLAY | (PLAY_BOWSER_MOT + 2), DIR_PLAY | (PLAY_BOWSER_MOT + 3), -1 };
static HuVecF sceneRot = { -18.0f, 0.0f, 0.0f };
#define SCENE_ZOOM 1900.0f
#define SCENE_FRAMES 30

typedef struct {
    BOOL bowser;
    MBOBJ cab, star;                /* star: DK or Bowser */
    HuVecF stop, stand, space;
    s32 idle;
} SCENE;

static void Speak(s32 record, s32 speaker, s32 player)
{
    s16 win = mbWinCreate(WIN_TYPE, MES(record), speaker);

    if (player >= 0) {
        mbWinInsertMesSet(win, mbPlayerNameMesGet(player), 0);
    }
    mbWinWait(win);
}

static void Motion(MBOBJ obj, s32 motNo, BOOL loop)
{
    mbObjMotionShiftSet(obj, motNo, 0.0f, MOT_SHIFT_FRAMES, loop ? MOT_LOOP : 0);
}

static void MotionWait(MBOBJ obj)
{
    while (!mbObjMotionEndCheck(obj)) {
        HuPrcVSleep();
    }
}

/* ---- the scene ---- */

static void CameraOnScene(SCENE *sc, s32 frames)
{
    HuVecF centre;

    centre.x = 0.5f * (sc->space.x + sc->stop.x);
    centre.y = 100.0f;
    centre.z = 0.5f * (sc->space.z + sc->stop.z);
    mbCameraMovePos(&centre, &sceneRot, NULL, SCENE_ZOOM, -1.0f, frames);
    mbCameraMoveWait();
}

static void CabAt(SCENE *sc, float dx)
{
    mbObjPosSet(sc->cab, sc->stop.x + dx, sc->stop.y, sc->stop.z);
}

/* The cab drives in and eases to a stop */
static void CabArrive(SCENE *sc)
{
    s32 i;

    mbObjDispSet(sc->cab, TRUE);
    KoopaCarArriveSound();
    for (i = 0; i <= CAB_ARRIVE_FRAMES; i++) {
        float left = 1.0f - (float)i / CAB_ARRIVE_FRAMES;

        CabAt(sc, -CAB_RUN * left * left);
        HuPrcVSleep();
    }
}

static void CabLeave(SCENE *sc)
{
    s32 i;

    KoopaCarMoveSound();
    for (i = 0; i <= CAB_LEAVE_FRAMES; i++) {
        float t = (float)i / CAB_LEAVE_FRAMES;

        CabAt(sc, CAB_RUN * t * t);
        HuPrcVSleep();
    }
    mbObjDispSet(sc->cab, FALSE);
    KoopaCarSoundStop(CAB_FADE_MS);
}

/* DK or Bowser jumps between the cab's seat and the pavement */
static void Jump(SCENE *sc, BOOL out)
{
    HuVecF seat = sc->stop, pos;
    s32 i;

    seat.y += SEAT_Y;
    mbObjDispSet(sc->star, TRUE);
    mbObjRotSet(sc->star, 0.0f, 0.0f, 0.0f);
    Motion(sc->star, sc->bowser ? BOWSER_MOT_JUMP : DK_MOT_JUMP, FALSE);
    for (i = 0; i <= JUMP_FRAMES; i++) {
        float t = (float)i / JUMP_FRAMES;
        const HuVecF *from = out ? &seat : &sc->stand;
        const HuVecF *to = out ? &sc->stand : &seat;

        pos.x = from->x + t * (to->x - from->x);
        pos.y = from->y + t * (to->y - from->y) + JUMP_HEIGHT * mbSinRad(PI * t);
        pos.z = from->z + t * (to->z - from->z);
        mbObjPosSetV(sc->star, &pos);
        HuPrcVSleep();
    }
    if (!out) {
        mbObjDispSet(sc->star, FALSE);
        return;
    }
    if (!sc->bowser) {
        Motion(sc->star, DK_MOT_LAND, FALSE);
    }
    MotionWait(sc->star);           /* the landing */
    Motion(sc->star, sc->idle, TRUE);
}

static const CAB_STOP *StopFor(s16 masu)
{
    u32 i;

    for (i = 0; i < sizeof(cabStops) / sizeof(cabStops[0]); i++) {
        if (cabStops[i].masu == masu) {
            return &cabStops[i];
        }
    }
    return NULL;
}

/* The models, hidden, and where everything stands */
static void SceneLoad(SCENE *sc, s16 masu, BOOL bowser)
{
    const CAB_STOP *stop = StopFor(masu);
    float roadZ, towards;

    sc->bowser = bowser;
    sc->idle = bowser ? BOWSER_MOT_IDLE : DK_MOT_IDLE;
    sc->cab = mbObjCreate(DIR_PLAY | (bowser ? PLAY_BOWSER_CAB : PLAY_DK_CAB), NULL, 0);
    sc->star = bowser ? mbObjCreate(DIR_PLAY | PLAY_BOWSER, bowserMot, 0) : mbObjCreate(DIR_PLAY | PLAY_DK, dkMot, 0);
    HuDataDirClose(DIR_PLAY);
    KoopaNightTint(sc->cab);
    mbObjDispSet(sc->cab, FALSE);
    mbObjDispSet(sc->star, FALSE);
    mbObjRotSet(sc->cab, 0.0f, CAB_YAW, 0.0f);
    mbMasuPosGet(masu, &sc->space);
    roadZ = stop ? stop->roadZ : sc->space.z + FALLBACK_ROAD;
    towards = roadZ < sc->space.z ? -1.0f : 1.0f;      /* from the space to the road */
    sc->stop.x = sc->space.x + CAB_ALONG;
    sc->stop.y = CAB_Y;
    sc->stop.z = roadZ - towards * CAB_LANE;
    sc->stand.x = sc->space.x + STAND_ALONG;
    sc->stand.y = sc->space.y;
    sc->stand.z = sc->space.z + towards * STAND_FROM_SPACE;
    KoopaMemReport("cab scene");
}

static void SceneKill(SCENE *sc)
{
    mbObjKill(sc->star);
    mbObjKill(sc->cab);
    KoopaMemReport("cab scene gone");
}

/* The cab drives in and DK / Bowser gets out */
static void SceneOpen(SCENE *sc, s32 player)
{
    mbMoveNumDispSet(player, FALSE);
    CameraOnScene(sc, SCENE_FRAMES);
    CabArrive(sc);
    Jump(sc, TRUE);
}

/* Crossfade to the hotel's door */
static void SceneToHotel(SCENE *sc, s32 hotel)
{
    mbWipeDissolveFadeOut();
    mbObjPosSet(sc->star, hotelPos[hotel][0] + HOTEL_DOOR_X, GROUND_Y, hotelPos[hotel][1] + HOTEL_DOOR_Z);
    mbObjRotSet(sc->star, 0.0f, 180.0f, 0.0f);
    KoopaHotelLook(hotel, TRUE);
    mbWipeDissolveFadeIn();
}

/* Crossfade back to the cab */
static void SceneBack(SCENE *sc)
{
    mbWipeDissolveFadeOut();
    mbObjPosSetV(sc->star, &sc->stand);
    mbObjRotSet(sc->star, 0.0f, 0.0f, 0.0f);
    Motion(sc->star, sc->idle, TRUE);
    CameraOnScene(sc, -1);
    mbWipeDissolveFadeIn();
}

/* DK / Bowser gets back in, the cab drives off and the camera returns to the player */
static void SceneClose(SCENE *sc, s32 player)
{
    Jump(sc, FALSE);
    CabLeave(sc);
    SceneKill(sc);
    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
    mbMoveNumDispSet(player, TRUE);
}

/* ---- the rules ---- */

static s32 Top(s32 hotel)
{
    s32 order[4];

    KoopaRankGet(hotel, order);
    return KoopaInvested(hotel, order[0]);
}

/* A random hotel that `fits`: the street hotels first, the secret ones only when no street hotel does. -1: none */
static s32 Pick(BOOL (*fits)(s32 hotel))
{
    s32 found[HOTEL_LOTS];
    s32 count = 0;
    s32 hotel;

    for (hotel = 0; hotel < STREET_HOTELS; hotel++) {
        if (fits(hotel)) {
            found[count++] = hotel;
        }
    }
    for (hotel = STREET_HOTELS; count == 0 && hotel < HOTEL_LOTS; hotel++) {
        if (fits(hotel)) {
            found[count++] = hotel;
        }
    }
    return count ? found[mbRandMod(count)] : -1;
}

static BOOL NotFull(s32 hotel)
{
    return Top(hotel) < INVEST_CAP;
}

static BOOL HasCoins(s32 hotel)
{
    return KoopaTotal(hotel) > 0;
}

static void Donkey(s32 player, s16 masu)
{
    SCENE sc;
    s32 rep = KoopaTeamRep(player);
    s32 coins[4] = { 0, 0, 0, 0 };
    s32 hotel, own;

    SceneLoad(&sc, masu, FALSE);
    SceneOpen(&sc, player);
    Motion(sc.star, DK_MOT_CHEER, FALSE);
    Speak(MES_DK_ARRIVES, SPEAKER_DK, player);
    Motion(sc.star, DK_MOT_IDLE, TRUE);
    hotel = Pick(NotFull);
    if (hotel < 0) {
        Speak(MES_DK_ALL_FULL, SPEAKER_DK, -1);
        SceneClose(&sc, player);
        return;
    }
    own = KoopaInvested(hotel, rep);
    coins[rep] = own > DK_TOP_UP_FROM ? INVEST_CAP - own : DK_COINS;
    if (own + coins[rep] == Top(hotel) && own + coins[rep] < INVEST_CAP) {
        coins[rep]++;               /* ahead of the leader rather than level with them */
    }
    SceneToHotel(&sc, hotel);
    Motion(sc.star, DK_MOT_CHEER, FALSE);
    Speak(MES_DK_INVESTED, SPEAKER_KOOPA_TROOPA, -1);
    Motion(sc.star, DK_MOT_IDLE, TRUE);
    KoopaHotelChangesShown(hotel, coins);
    SceneBack(&sc);
    Speak(MES_DK_THANKS, mbGuideSpeakerNoGet(), -1);
    SceneClose(&sc, player);
}

static void Bowser(s32 player, s16 masu)
{
    SCENE sc;
    s32 coins[4];
    s32 hotel, i;

    SceneLoad(&sc, masu, TRUE);
    SceneOpen(&sc, player);
    Motion(sc.star, BOWSER_MOT_TALK, TRUE);
    Speak(MES_BOWSER_ARRIVES, SPEAKER_BOWSER, -1);
    hotel = Pick(HasCoins);
    if (hotel < 0) {
        Speak(MES_BOWSER_NOTHING, SPEAKER_BOWSER, -1);
        Speak(MES_BOWSER_BAILOUT, SPEAKER_BOWSER, -1);
        mbCoinAddDispExec(player, BAILOUT_COINS, 1, 0);
        Speak(MES_BOWSER_ADVICE, SPEAKER_BOWSER, -1);
        Motion(sc.star, BOWSER_MOT_IDLE, TRUE);
        SceneClose(&sc, player);
        return;
    }
    for (i = 0; i < 4; i++) {
        s32 own = KoopaInvested(hotel, i);

        coins[i] = own < BOWSER_COINS ? -own : -BOWSER_COINS;
    }
    Motion(sc.star, BOWSER_MOT_IDLE, TRUE);
    SceneToHotel(&sc, hotel);
    Motion(sc.star, BOWSER_MOT_TALK, TRUE);
    Speak(MES_BOWSER_RAID, SPEAKER_BOWSER, -1);
    Motion(sc.star, BOWSER_MOT_LAUGH, FALSE);
    KoopaHotelChangesShown(hotel, coins);
    SceneBack(&sc);
    Motion(sc.star, BOWSER_MOT_LAUGH, FALSE);
    Speak(MES_BOWSER_LEAVES, SPEAKER_BOWSER, -1);
    Motion(sc.star, BOWSER_MOT_IDLE, TRUE);
    SceneClose(&sc, player);
}

/* KOOPA_LANDING_HOOK: a player has landed on a DK / Bowser space */
void KoopaDkBowser(s32 player, s16 masu)
{
    if (GwSystem.curTime) {
        Bowser(player, masu);
    } else {
        Donkey(player, masu);
    }
}
