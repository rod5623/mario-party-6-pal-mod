/*
 * The seven hotels of Koopa's Tycoon Town: what is invested in them, who owns them, how big they are, and their
 * models. MP8's rules (docs/koopas-tycoon-town.md section 8).
 *
 * The five street hotels stand in the order of their pass points' flags 1-5, then the two secret ones, all at MP8's
 * positions (w05dll data+0x3F44, no rotation). A team game uses MP8's team versions, which carry a second owner sign.
 * Models of one level share their data.
 *
 * Saved state, GwSystem.boardWork (32 bytes, kept through minigames and a mid-game save), laid out as MP8's:
 *   bytes 0-27   coins invested: byte hotel * 4 + player. In a team game a team's coins are all under its first player
 *   byte 28      Koopa Darts' prize (for phase 6; 10 at the start)
 *   bytes 29-31  free (coins.c saves what it needs in GwSystem.flag)
 * Level, owner and Stars follow from the coins. Stars are not stored: each change gives or takes the difference
 * (KoopaHotelChange), so Stars won or lost elsewhere stay as they are.
 */
#include "koopa.h"

/* MP8 stands its hotels at height 30; 3 more keeps their lowest pieces clear of the pavement (up to 32) */
#define HOTEL_Y 33.0f
#define WORK ((u8 *)GwSystem.boardWork)
#define INVESTED(hotel, player) WORK[(hotel) * 4 + (player)]
#define WORK_DARTS 28
#define DARTS_PRIZE 10
#define FACE_LIFT 1.5f              /* the face stands just in front of the sign's own quad */
#define BIG_SIGN 1.1f               /* the 3-Star sign is 66 x 72, the others 60 x 64 */
/* MP8's bellboy markers (the hotel models' nokonoko, nokonoko1, nokonoko2), from the hotel's own origin. Not read
   from the model at run time: Hu3DModelObjPosGet reads the animation pose, and only one hotel got its card that way */
#define BELLBOY_Y 51.0f
#define BELLBOY_LIFT 95.0f          /* half of bellboy_card.py SIZE: the card stands on the ground */
#define BELLBOY_TILT -30.0f         /* leans back to face the board camera */

const float hotelPos[HOTEL_LOTS][2] = {
    { 0.0f, -850.0f }, { -2040.0f, 2100.0f }, { -2380.0f, -3800.0f }, { 2380.0f, -4130.0f },
    { 2040.0f, 2100.0f }, { -6180.0f, -3800.0f }, { 6510.0f, 2100.0f },
};

/* MP8's own markers in the hotel models, by level: the owner's face and the second team member's */
static char signJoint[HOTEL_LEVELS][2][12] = {
    { "h01kanban", "h01bkanban" }, { "h02kanban", "h02bkanban" }, { "h03kanban", "h03bkanban" },
};
static const float bellboyZ[HOTEL_LEVELS] = { 530.0f, 520.0f, 480.0f };
static char fountainJoint[] = "h03hunsui";

typedef struct {
    MBOBJ model, face[2], fountain, bellboy;
    s32 level;
} HOTEL;

static HOTEL hotels[HOTEL_LOTS];

/* The player a team's coins and Stars are kept under: its first. Outside team games, the player. */
s32 KoopaTeamRep(s32 player)
{
    s32 i;

    for (i = 0; i < 4; i++) {
        if (mbPlayerTeamGet(i) == mbPlayerTeamGet(player)) {
            return i;
        }
    }
    return player;
}

/* The other member of a team, or -1 outside team games */
s32 KoopaPartner(s32 player)
{
    s32 i;

    for (i = 0; i < 4; i++) {
        if (i != player && mbPlayerTeamGet(i) == mbPlayerTeamGet(player)) {
            return i;
        }
    }
    return -1;
}

s32 KoopaInvested(s32 hotel, s32 player)
{
    return INVESTED(hotel, player);
}

s32 KoopaTotal(s32 hotel)
{
    return INVESTED(hotel, 0) + INVESTED(hotel, 1) + INVESTED(hotel, 2) + INVESTED(hotel, 3);
}

/* MP8 .text 0xB0C8: by what everyone has put in; the secret hotels are always at 3 */
s32 KoopaLevel(s32 hotel)
{
    s32 total = KoopaTotal(hotel);

    if (hotel >= STREET_HOTELS || total >= LEVEL_3_COINS) {
        return HOTEL_LEVELS;
    }
    return total >= LEVEL_2_COINS ? 2 : 1;
}

/* MP8 .text 0xAFA0: the four players by their coins here, most first, the lower player number first on a tie */
void KoopaRankGet(s32 hotel, s32 *order)
{
    s32 i, j, rank;

    for (i = 0; i < 4; i++) {
        rank = 0;
        for (j = 0; j < 4; j++) {
            if (j != i && (INVESTED(hotel, j) > INVESTED(hotel, i) || (INVESTED(hotel, j) == INVESTED(hotel, i) && j < i))) {
                rank++;
            }
        }
        order[rank] = i;
    }
}

/* -1 while nobody has put anything in */
s32 KoopaOwner(s32 hotel)
{
    s32 order[4];

    KoopaRankGet(hotel, order);
    return INVESTED(hotel, order[0]) > 0 ? order[0] : -1;
}

/* The owner's face on the sign, with the partner's on the second sign in a team game */
static void FacesShow(s32 i)
{
    HOTEL *hotel = &hotels[i];
    s32 team = GwSystem.tagF != 0;
    s32 owner = KoopaOwner(i);
    float size = hotel->level == HOTEL_LEVELS ? BIG_SIGN : 1.0f;
    s32 n;

    for (n = 0; n <= team && owner >= 0; n++) {
        s32 player = n == 0 ? owner : KoopaPartner(owner);

        hotel->face[n] = mbObjCreate(DIR_PLAY | (PLAY_FACES + GwPlayerConf[player].charNo), 0, 1);
        mbObjHookSet(hotel->model, signJoint[hotel->level - 1][n], hotel->face[n]);
        mbObjPosSet(hotel->face[n], 0.0f, 0.0f, FACE_LIFT);     /* after the hook, which zeroes it */
        mbObjScaleSet(hotel->face[n], size, size, 1.0f);
    }
}

/* Takes every hook off the hotel, so the fountain goes back on after */
static void FacesClear(s32 i)
{
    HOTEL *hotel = &hotels[i];
    s32 n;

    mbObjHookReset(hotel->model);
    for (n = 0; n < 2; n++) {
        if (hotel->face[n] >= 0) {
            mbObjKill(hotel->face[n]);
            hotel->face[n] = -1;
        }
    }
    if (hotel->fountain >= 0) {
        mbObjHookSet(hotel->model, fountainJoint, hotel->fountain);
    }
}

/* The models carry MP8's animation (the owner sign's spin, then the door opening at 180-238): held at its start,
   with the door shut, until something plays a part of it */
static void HotelStill(MBOBJ model)
{
    mbObjAttrReset(model, HU3D_MOTATTR_LOOP);
    mbObjMotionTimeSet(model, 0.0f);
    mbObjMotionSpeedSet(model, 0.0f);
}

MBOBJ KoopaHotelObj(s32 i)
{
    return hotels[i].model;
}

void KoopaHotelBellboyShow(s32 i, BOOL show)
{
    mbObjDispSet(hotels[i].bellboy, show);
}

/* The models of one hotel as its coins have it. The caller closes DIR_PLAY. */
static void HotelShow(s32 i)
{
    HOTEL *hotel = &hotels[i];
    s32 team = GwSystem.tagF ? HOTEL_LEVELS : 0;
    HuVecF pos;

    hotel->level = KoopaLevel(i);
    hotel->model = mbObjCreate(DIR_PLAY | (PLAY_HOTELS + team + hotel->level - 1), 0, 1);   /* 1: shared data */
    KoopaNightTint(hotel->model);
    mbObjPosSet(hotel->model, hotelPos[i][0], HOTEL_Y, hotelPos[i][1]);
    HotelStill(hotel->model);
    hotel->face[0] = hotel->face[1] = -1;
    hotel->fountain = -1;
    if (hotel->level == HOTEL_LEVELS) {
        hotel->fountain = mbObjCreate(DIR_PLAY | PLAY_FOUNTAIN, 0, 1);
        KoopaNightTint(hotel->fountain);
        mbObjHookSet(hotel->model, fountainJoint, hotel->fountain);
    }
    pos.x = hotelPos[i][0];
    pos.y = HOTEL_Y + BELLBOY_Y + BELLBOY_LIFT;
    pos.z = hotelPos[i][1] + bellboyZ[hotel->level - 1];
    hotel->bellboy = mbObjCreate(DIR_PLAY | PLAY_BELLBOY, 0, 1);
    KoopaNightTint(hotel->bellboy);
    mbObjPosSetV(hotel->bellboy, &pos);
    mbObjRotSet(hotel->bellboy, BELLBOY_TILT, 0.0f, 0.0f);
    mbObjLayerSet(hotel->bellboy, LAYER_OVER);
    FacesShow(i);
}

static void HotelClear(s32 i)
{
    HOTEL *hotel = &hotels[i];

    if (hotel->model < 0) {
        return;
    }
    FacesClear(i);
    if (hotel->fountain >= 0) {
        mbObjHookReset(hotel->model);
        mbObjKill(hotel->fountain);
        hotel->fountain = -1;
    }
    if (hotel->bellboy >= 0) {
        mbObjKill(hotel->bellboy);
        hotel->bellboy = -1;
    }
    mbObjKill(hotel->model);     /* the last copy of a level frees its shared data */
    hotel->model = -1;
}

/* A new owner: only the faces change */
void KoopaHotelOwnerUpdate(s32 i)
{
    FacesClear(i);
    FacesShow(i);
    HuDataDirClose(DIR_PLAY);
}

/* A new level: the old models go first, for the memory */
void KoopaHotelLevelUpdate(s32 i)
{
    HotelClear(i);
    HotelShow(i);
    HuDataDirClose(DIR_PLAY);
}

/* Every hotel with coins in it, to Dolphin's log: what the events' rules work from */
void KoopaCoinsReport(const char *when)
{
    s32 i;

    for (i = 0; i < HOTEL_LOTS; i++) {
        if (KoopaTotal(i)) {
            OSReport("Tycoon Town coins [%s] hotel %d: players 1-4 have %d %d %d %d\n", when, i + 1, INVESTED(i, 0),
                     INVESTED(i, 1), INVESTED(i, 2), INVESTED(i, 3));
        }
    }
}

/* Call with the board's own archive closed: this opens the play archive and closes it again. */
void KoopaHotelsInit(void)
{
    s32 i;

    if (mbSaveNewF) {
        for (i = 0; i < HOTEL_LOTS * 4; i++) {
            WORK[i] = 0;
        }
        WORK[WORK_DARTS] = DARTS_PRIZE;
    }
    for (i = 0; i < HOTEL_LOTS; i++) {
        hotels[i].model = -1;
        HotelShow(i);
    }
    KoopaCoinsReport(mbSaveNewF ? "new game" : "board loaded");
    HuDataDirClose(DIR_PLAY);
}

void KoopaHotelsKill(void)
{
    s32 i;

    for (i = 0; i < HOTEL_LOTS; i++) {
        HotelClear(i);
    }
}

void KoopaInvestedAdd(s32 hotel, s32 player, s32 coins)
{
    s32 value = INVESTED(hotel, player) + coins;

    INVESTED(hotel, player) = value < 0 ? 0 : (value > INVEST_CAP ? INVEST_CAP : value);
}
