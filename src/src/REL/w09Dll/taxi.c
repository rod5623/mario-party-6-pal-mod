/*
 * The Koopa taxi (MP8 .text 0x15774): the green taxi space and the two Lucky spaces share one drive.
 *
 * The taxi pulls up, the player hops in the back, and the camera follows them through the streets. The taxi space
 * takes them to the front of one of the five street hotels, at random, and gives 1 coin; a Lucky space takes them to
 * its secret street, one step before its first blue space, and from there they walk back past the secret hotel. A
 * crossfade at the end of the drive shows them put down there, and the taxi skids off. The player's turn ends on that
 * space.
 *
 * The drives are MP8's own waypoints (koopa_routes.h, tools/koopa/routes.py), with its pick-up and stopping points.
 * The speed, the cameras and where the car stands for the last view are this mod's, matched by eye to the user's
 * recordings (docs/koopas-tycoon-town.md, "The taxi and the Lucky drives"). MP8's tyre smoke is not shown. The taxi
 * and its driver are loaded for the ride only.
 */
#include "koopa.h"

typedef struct {
    s16 x, z;
    u16 s;                          /* distance from the drive's first point */
} ROUTE_POINT;

typedef struct {
    u16 first, count;               /* its points in routePoints */
    u16 pickup, stop;               /* the points where the player gets in, and where the ride ends */
} ROUTE;

#include "koopa_routes.h"           /* routePoints, routes: taxi 0-4 by hotel, then Lucky left and right */

#define LUCKY_DRIVE TAXI_DRIVES     /* + side */
#define ROAD_Y 2.0f
#define SEAT_Y 55.0f                /* the car's "hook02", where the player sits */
#define SEAT_BACK 95.0f
#define TAXI_COINS 1
#define DRIVE_IN 1600.0f            /* how far it comes from to the pick-up */
#define DRIVE_IN_FRAMES 60
#define HOP_FRAMES 24
#define HOP_HEIGHT 160.0f
#define TOP_SPEED 55.0f             /* units a frame: MP8's longest drives take about 12 s */
#define ACCELERATION 1.2f
#define GOOD_DRIVING_AT 4000.0f     /* units before the end: "That almost shucked me..." */
#define LEAVE_FRAMES 45
#define LEAVE_RUN 2600.0f
#define STOP_FADE_MS 200            /* the engine's sound, as the car stops */
#define AWAY_FADE_MS 500            /* and once it has driven off */
#define HEADING_BEHIND 100.0f
#define HEADING_AHEAD 250.0f
#define TURN_EASE 0.08f             /* how fast the camera comes round behind the car */
#define CHASE_ZOOM 1500.0f
#define CHASE_PITCH -10.0f
#define CHASE_LIFT 150.0f           /* the camera looks this far over the car */
#define CHASE_FRAMES 30
#define PICKUP_ZOOM 2000.0f
#define PICKUP_PITCH -30.0f
#define ARRIVE_ZOOM 1800.0f
#define ARRIVE_PITCH -25.0f         /* steeper, a building stands in the way at the top right hotel */
#define CULL_RADIUS 1000.0f
#define DEG(rad) ((rad) * 57.29578f)
#define PLAYER_MOT_HAPPY 12         /* MasuCoinExec's, on a blue space, with its voice */
#define SE_HAPPY_VOICE 0x243

/* the taxi drives' ends: each hotel's front space (flag n << 17, which space 2 also carries) */
static const s16 hotelFront[TAXI_DRIVES] = { 72, 4, 78, 42, 57 };
static char driverSeat[] = "hook01";
static s32 driverMot[] = { DIR_PLAY | PLAY_DRIVER_MOT, -1 };

typedef struct {
    MBOBJ car, driver;
    s32 player;
    const ROUTE *route;
    HuVecF pos;                     /* the car's */
    float yaw;
    BOOL aboard;
} RIDE;

/* ---- the drive ---- */

/* The point `s` along the drive; before its start and past its end, on the first and last stretch's lines */
static void PathAt(const ROUTE *route, float s, HuVecF *pos)
{
    const ROUTE_POINT *points = &routePoints[route->first];
    s32 i = 0;
    float length, t;

    while (i < route->count - 2 && points[i + 1].s <= s) {
        i++;
    }
    length = points[i + 1].s - points[i].s;
    t = length > 0.0f ? (s - points[i].s) / length : 0.0f;
    pos->x = points[i].x + t * (points[i + 1].x - points[i].x);
    pos->y = ROAD_Y;
    pos->z = points[i].z + t * (points[i + 1].z - points[i].z);
}

/* The way the car faces there, in degrees (its front is +z) */
static float HeadingAt(const ROUTE *route, float s)
{
    HuVecF from, to;

    PathAt(route, s - HEADING_BEHIND, &from);
    PathAt(route, s + HEADING_AHEAD, &to);
    return DEG(atan2(to.x - from.x, to.z - from.z));
}

static float Distance(const ROUTE *route, s32 point)
{
    return routePoints[route->first + point].s;
}

/* The car where `ride` has it, with the player in the back */
static void CarPut(RIDE *ride)
{
    mbObjPosSetV(ride->car, &ride->pos);
    mbObjRotSet(ride->car, 0.0f, ride->yaw, 0.0f);
    if (ride->aboard) {
        HuVecF seat;

        seat.x = ride->pos.x - SEAT_BACK * mbSinRad(ride->yaw * DEG_TO_RAD);
        seat.y = ride->pos.y + SEAT_Y;
        seat.z = ride->pos.z - SEAT_BACK * mbCosRad(ride->yaw * DEG_TO_RAD);
        mbPlayerPosSetV(ride->player, &seat);
        mbPlayerRotYSet(ride->player, ride->yaw);
    }
}

static void Wheels(RIDE *ride, BOOL turning)
{
    mbObjMotionSpeedSet(ride->car, turning ? 1.0f : 0.0f);
}

/* ---- cameras ---- */

static void Camera(float x, float y, float z, float pitch, float yaw, float zoom, s32 frames)
{
    HuVecF pos, rot;

    pos.x = x;
    pos.y = y;
    pos.z = z;
    rot.x = pitch;
    rot.y = yaw;
    rot.z = 0.0f;
    mbCameraMovePos(&pos, &rot, NULL, zoom, -1.0f, frames);
}

static void ChaseCamera(const RIDE *ride, float yaw, s32 frames)
{
    Camera(ride->pos.x, ride->pos.y + CHASE_LIFT, ride->pos.z, CHASE_PITCH, yaw, CHASE_ZOOM, frames);
}

/* ---- the scene ---- */

static void Say(u32 record)
{
    mbWinWait(mbWinCreate(WIN_TYPE, MES(record), SPEAKER_KOOPA_TROOPA));
}

/* The taxi comes along the road and stops by the space */
static void PullUp(RIDE *ride)
{
    float stop = Distance(ride->route, ride->route->pickup);
    s32 i;

    mbObjDispSet(ride->car, TRUE);
    mbObjDispSet(ride->driver, TRUE);
    Wheels(ride, TRUE);
    KoopaCarArriveSound();
    for (i = 0; i <= DRIVE_IN_FRAMES; i++) {
        float left = 1.0f - (float)i / DRIVE_IN_FRAMES;
        float s = stop - DRIVE_IN * left * left;

        PathAt(ride->route, s, &ride->pos);
        ride->yaw = HeadingAt(ride->route, s);
        CarPut(ride);
        HuPrcVSleep();
    }
    Wheels(ride, FALSE);
}

static void HopIn(RIDE *ride, const HuVecF *from)
{
    HuVecF to, pos;
    s32 i;

    to.x = ride->pos.x - SEAT_BACK * mbSinRad(ride->yaw * DEG_TO_RAD);
    to.y = ride->pos.y + SEAT_Y;
    to.z = ride->pos.z - SEAT_BACK * mbCosRad(ride->yaw * DEG_TO_RAD);
    mbPlayerRotYSet(ride->player, DEG(atan2(to.x - from->x, to.z - from->z)));
    mbPlayerMotionShiftSet(ride->player, PLAYER_MOT_WALK, 0.0f, MOT_SHIFT, MOT_LOOP);
    for (i = 0; i <= HOP_FRAMES; i++) {
        float t = (float)i / HOP_FRAMES;

        pos.x = from->x + t * (to.x - from->x);
        pos.y = from->y + t * (to.y - from->y) + HOP_HEIGHT * mbSinRad(3.14159265f * t);
        pos.z = from->z + t * (to.z - from->z);
        mbPlayerPosSetV(ride->player, &pos);
        HuPrcVSleep();
    }
    mbPlayerMotIdleSet(ride->player);
    ride->aboard = TRUE;
    CarPut(ride);
}

/* From the pick-up to the end of the drive, the camera behind */
static void Drive(RIDE *ride)
{
    float s = Distance(ride->route, ride->route->pickup);
    float end = Distance(ride->route, ride->route->stop);
    float camera = ride->yaw + 180.0f;
    float speed = 0.0f;
    s16 win = -1;

    ChaseCamera(ride, camera, CHASE_FRAMES);
    mbCameraMoveWait();
    Say(MES_BUCKLE_UP);
    Wheels(ride, TRUE);
    KoopaCarMoveSound();
    while (s < end) {
        float turn;

        speed = speed + ACCELERATION < TOP_SPEED ? speed + ACCELERATION : TOP_SPEED;
        s = s + speed < end ? s + speed : end;
        PathAt(ride->route, s, &ride->pos);
        ride->yaw = HeadingAt(ride->route, s);
        CarPut(ride);
        turn = ride->yaw + 180.0f - camera;
        while (turn > 180.0f) {
            turn -= 360.0f;
        }
        while (turn < -180.0f) {
            turn += 360.0f;
        }
        camera += TURN_EASE * turn;
        ChaseCamera(ride, camera, -1);
        if (win < 0 && end - s < GOOD_DRIVING_AT) {
            win = mbWinCreate(WIN_TYPE, MES(MES_GOOD_DRIVING), SPEAKER_KOOPA_TROOPA);
        }
        HuPrcVSleep();
    }
    Wheels(ride, FALSE);
    KoopaCarSoundStop(STOP_FADE_MS);
    if (win >= 0) {
        mbWinWait(win);
    }
}

/* Behind a crossfade: the player on `masu`, the taxi in the road in front, where the drive ended */
static void PutDown(RIDE *ride, s16 masu)
{
    HuVecF space;
    float end = Distance(ride->route, ride->route->stop);

    mbWipeDissolveFadeOut();
    mbMasuPosGet(masu, &space);
    ride->aboard = FALSE;
    PathAt(ride->route, end, &ride->pos);
    ride->pos.x = space.x;
    ride->yaw = HeadingAt(ride->route, end) < 0.0f ? -90.0f : 90.0f;    /* the roads there run along x */
    CarPut(ride);
    mbPlayerPosSetV(ride->player, &space);
    mbPlayerRotYSet(ride->player, 0.0f);
    mbPlayerMotIdleSet(ride->player);
    Camera(space.x, space.y + 100.0f, 0.5f * (space.z + ride->pos.z), ARRIVE_PITCH, 0.0f, ARRIVE_ZOOM, -1);
    mbCameraMoveWait();
    mbWipeDissolveFadeIn();
    /* as on a blue space */
    mbPlayerWinLoseVoicePlay(ride->player, PLAYER_MOT_HAPPY, SE_HAPPY_VOICE);
    mbPlayerMotionShiftSet(ride->player, PLAYER_MOT_HAPPY, 0.0f, MOT_SHIFT, 0);
}

static void DriveOff(RIDE *ride)
{
    float from = ride->pos.x;
    float way = ride->yaw < 0.0f ? -1.0f : 1.0f;
    s32 i;

    Wheels(ride, TRUE);
    KoopaCarMoveSound();
    for (i = 0; i <= LEAVE_FRAMES; i++) {
        float t = (float)i / LEAVE_FRAMES;

        ride->pos.x = from + way * LEAVE_RUN * t * t;
        CarPut(ride);
        HuPrcVSleep();
    }
    KoopaCarSoundStop(AWAY_FADE_MS);
}

static void Ride(s32 player, const ROUTE *route, u32 offer, s16 dest, s32 coins)
{
    RIDE ride;
    HuVecF space, stop;

    ride.player = player;
    ride.route = route;
    ride.aboard = FALSE;
    ride.car = mbObjCreate(DIR_PLAY | PLAY_TAXI, NULL, 0);
    ride.driver = mbObjCreate(DIR_PLAY | PLAY_DRIVER, driverMot, 0);
    KoopaNightTint(ride.car);
    HuDataDirClose(DIR_PLAY);
    mbObjDispSet(ride.car, FALSE);
    mbObjDispSet(ride.driver, FALSE);
    mbObjCullRadiusSet(ride.car, CULL_RADIUS);
    mbObjAttrSet(ride.car, MOT_LOOP);
    mbObjHookSet(ride.car, driverSeat, ride.driver);
    mbObjMotionSet(ride.driver, 1, MOT_LOOP);
    KoopaMemReport("taxi");

    mbMoveNumDispSet(player, FALSE);
    mbPlayerMotIdleSet(player);
    mbPlayerPosGet(player, &space);
    PathAt(route, Distance(route, route->pickup), &stop);
    Camera(0.5f * (space.x + stop.x), 100.0f, 0.5f * (space.z + stop.z), PICKUP_PITCH, 0.0f, PICKUP_ZOOM,
           CHASE_FRAMES);
    mbCameraMoveWait();
    PullUp(&ride);
    Say(offer);
    HopIn(&ride, &space);
    Drive(&ride);

    PutDown(&ride, dest);
    if (coins) {
        mbCoinAddDispExec(player, coins, 1, 0);
    }
    Say(MES_TAXI_BYE);
    DriveOff(&ride);

    mbWipeDissolveFadeOut();
    mbObjHookReset(ride.car);
    mbObjKill(ride.driver);
    mbObjKill(ride.car);
    GwPlayer[player].masuId = dest;
    mbev_PlayerColMasuSet(player, dest, 1);
    mbPlayerMotIdleSet(player);
    mbCameraPlayerViewSetFast(player, 1);
    mbWipeDissolveFadeIn();
    mbMoveNumDispSet(player, TRUE);
    KoopaMemReport("taxi gone");
}

void KoopaTaxi(s32 player)
{
    s32 hotel = mbRandMod(TAXI_DRIVES);

    Ride(player, &routes[hotel], MES_TAXI_ARRIVES, hotelFront[hotel], TAXI_COINS);
}

void KoopaLucky(s32 player, s16 masu)
{
    s32 right = masu != MASU_LUCKY_LEFT;

    Ride(player, &routes[LUCKY_DRIVE + right], MES_LUCKY_ARRIVES, right ? STREET_RIGHT_START : STREET_LEFT_START, 0);
}
