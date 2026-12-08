/*
 * The Snag Bag orb (orb id 9), as in Mario Party DS: take one of a rival's orbs, at random.
 *
 * apply_pinball_snagbag_patch.py makes orb 9 a self orb and routes it here through four DOL hook words, which
 * board.c sets at init and clears at kill, so the orb only does something on this board.
 *
 * Use: the player picks a rival who holds an orb. The bag comes down over the rival, one of their orbs rises into
 * it and it flies off; then it drops in front of the player, the orb rises out of it and the player cheers. The turn
 * goes on (the player still rolls). Timings are read off the user's DS video; no sounds or sparkles yet.
 *
 * With no rival holding an orb, the orb menu refuses the bag (PinballSnagUse) and it is kept. A team mate is not a
 * rival. In a team game both rivals share their orbs, so either name takes from the same pool.
 *
 * CPUs use it when a rival holds an orb and pick the rival with the most.
 */
#include "pinball.h"

#define PRC_WORK(prc) (*(s32 **)((u8 *)(prc) + 0x12C))

#define RIVALS 3
#define USE_FRAMES 20               /* the use effect and a rumble, before the bonus coins (as MP6's self orbs) */
#define CPU_CHANCE 60               /* how much a CPU wants to use it, and to keep it (100 - this to throw away) */
#define CHANCE_USE 0                /* mbCapComChanceGet's modes */
#define CHANCE_TABLE 1
#define CHANCE_THROW 2

#define BAG_SCALE 3.0f              /* the orb model is 66 high */
#define BAG_HALF (33.0f * BAG_SCALE)
#define ABOVE_HEAD 330.0f           /* the bag's centre while it takes or gives the orb */
#define ORB_HEIGHT 120.0f           /* where the orb leaves the rival and reaches the player */
#define SKY 900.0f                  /* above the picture */
#define IN_FRONT 90.0f              /* the bag lands this far towards the camera */
#define COME_FRAMES 36              /* DS frames, as are all the timings */
#define RISE_FRAMES 50
#define LEAVE_FRAMES 40
#define DROP_FRAMES 30
#define SQUASH_FRAMES 16
#define SQUASH 0.35f
#define GIVE_FRAMES 50
#define HOLD_FRAMES 45
#define GONE_FRAMES 16
#define CHEER_FRAMES 60

static MBOBJ bag = -1;
static s32 orb = -1;

/* The rivals who hold an orb; returns how many. */
static s32 Rivals(s32 player, s32 *out)
{
    s32 i, n = 0;

    for (i = 0; i < 4; i++) {
        if (i == player || (GwSystem.tagF && GwPlayer[i].team == GwPlayer[player].team)) {
            continue;
        }
        if (mbPlayerCapsuleNumGet(i) > 0) {
            out[n++] = i;
        }
    }
    return n;
}

/* The choice a CPU makes: the rival with the most orbs, at random among equals. */
static s32 ComChoice(s32 *rivals, s32 count)
{
    s32 best[RIVALS];
    s32 i, n = 0, most = 0;

    for (i = 0; i < count; i++) {
        s32 held = mbPlayerCapsuleNumGet(rivals[i]);
        if (held > most) {
            most = held;
            n = 0;
        }
        if (held == most) {
            best[n++] = i;
        }
    }
    return best[mbRandMod(n)];
}

static s32 Choose(s32 player, s32 *rivals, s32 count)
{
    s32 i, choice;
    s16 win;

    do {    /* B closes the window without a choice: ask again */
        win = mbWinCreateChoice(WIN_TYPE, MES_SNAG_CHOOSE + count - 1, NO_SPEAKER, 0);
        for (i = 0; i < count; i++) {
            mbWinInsertMesSet(win, mbPlayerNameMesGet(rivals[i]), i);
        }
        if (GwPlayer[player].comF) {
            mbComChoiceListDownSet(ComChoice(rivals, count));
        }
        mbWinWait(win);
        choice = mbWinChoiceGet(win);
    } while (choice < 0 || choice >= count);
    return rivals[choice];
}

static void BagCreate(const HuVecF *pos)
{
    bag = mbObjCreate(mbBoardDataNumGet(DATA_SNAG_MODEL), NULL, 0);
    mbObjScaleSet(bag, BAG_SCALE, BAG_SCALE, BAG_SCALE);
    mbObjLayerSet(bag, LAYER_OVER);
    mbObjPosSetV(bag, (HuVecF *)pos);
    PinballFaceCamera(bag, 0.0f);
}

static void BagKill(void)
{
    if (bag >= 0) {
        mbObjKill(bag);
        bag = -1;
    }
}

/* The orb that changes hands, as the orb menu draws it */
static void OrbCreate(s32 capsule, const HuVecF *pos)
{
    orb = mbCapObjCreate(capsule);
    mbObjLayerSet(orb, LAYER_OVER);
    mbObjAttrSet(orb, OBJ_ATTR_MAP);
    mbObjPosSetV(orb, (HuVecF *)pos);
}

static void OrbKill(void)
{
    if (orb >= 0) {
        mbCapObjKill(orb);
        orb = -1;
    }
}

/* Move a model from `from` to `to`; `ease` > 0 slows into the end, < 0 speeds away from the start. */
static void Move(MBOBJ obj, const HuVecF *from, const HuVecF *to, s32 ease, s32 dsFrames)
{
    s32 frames = PinballFrames(dsFrames), i;
    HuVecF pos;

    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;

        if (ease > 0) {
            t = 1.0f - (1.0f - t) * (1.0f - t);
        } else if (ease < 0) {
            t = t * t;
        }
        PinballLerp(from, to, t, &pos);
        mbObjPosSetV(obj, &pos);
        HuPrcVSleep();
    }
}

static void ViewPlayer(s32 player)
{
    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
}

/* The bag comes for the rival's orb and takes it away. */
static void Take(s32 rival, s32 slot, s32 capsule)
{
    HuVecF at, high, over, start;

    ViewPlayer(rival);
    mbPlayerPosGet(rival, &at);
    high = at;
    high.y += SKY;
    over = at;
    over.y += ABOVE_HEAD;
    BagCreate(&high);
    Move(bag, &high, &over, 1, COME_FRAMES);

    mbPlayerCapsuleRemove(rival, slot);
    start = at;
    start.y += ORB_HEIGHT;
    OrbCreate(capsule, &start);
    Move(orb, &start, &over, 0, RISE_FRAMES);
    OrbKill();
    Move(bag, &over, &high, -1, LEAVE_FRAMES);
    BagKill();

    PinballSulk(rival);
}

/* The bag drops in front of the player and hands the orb over. */
static void Give(s32 player, s32 capsule)
{
    HuVecF at, ground, high, over;
    s32 frames, i;

    ViewPlayer(player);
    mbPlayerPosGet(player, &at);
    ground = at;
    ground.y += BAG_HALF;
    ground.z += IN_FRONT;
    high = ground;
    high.y += SKY;
    BagCreate(&high);
    Move(bag, &high, &ground, -1, DROP_FRAMES);

    frames = PinballFrames(SQUASH_FRAMES);
    for (i = 1; i <= frames; i++) {
        float flat = SQUASH * PinballSin(180.0f * i / frames);
        HuVecF pos = ground;

        pos.y -= BAG_HALF * flat;
        mbObjPosSetV(bag, &pos);
        mbObjScaleSet(bag, BAG_SCALE * (1.0f + flat), BAG_SCALE * (1.0f - flat), BAG_SCALE);
        HuPrcVSleep();
    }

    over = at;
    over.y += ABOVE_HEAD;
    OrbCreate(capsule, &ground);
    Move(orb, &ground, &over, 1, GIVE_FRAMES);
    PinballSleep(HOLD_FRAMES);
    mbPlayerCapsuleAdd(player, capsule);
    OrbKill();

    frames = PinballFrames(GONE_FRAMES);
    for (i = 1; i <= frames; i++) {
        float size = BAG_SCALE * (1.0f - (float)i / frames);

        mbObjScaleSet(bag, size, size, size);
        HuPrcVSleep();
    }
    BagKill();

    PinballMotion(player, PLAYER_MOT_JOY, 0);
    PinballSleep(CHEER_FRAMES);
    PinballMotion(player, PLAYER_MOT_IDLE, MOT_LOOP);
}

/* The orb's process, started once the orb has left the player's inventory: the player at +0 and the orb at +8 of its
   work. It starts as MP6's self orbs do (the use effect, the orb-use bonus coins). */
static void SnagExec(void)
{
    s32 *work = PRC_WORK(HuPrcCurrentGet());
    s32 player = work[0];
    s32 rivals[RIVALS];
    s32 count, rival, slot, capsule;

    mbev_CapWait(work);
    mbCapEffUseCreate(player, work[2]);
    omVibrate(player, USE_FRAMES, 4, 4);
    HuPrcSleep(USE_FRAMES);
    mbev_CapRandomBonusCoin(player, work[2], 1);
    while (mbCapEffUseModeGet(player) >= 0) {
        HuPrcVSleep();
    }
    count = Rivals(player, rivals);
    if (count > 0) {
        rival = Choose(player, rivals, count);
        slot = mbRandMod(mbPlayerCapsuleNumGet(rival));
        capsule = mbPlayerCapsuleGet(rival, slot);
        OSReport("Pinball: Snag Bag, player %d takes orb %d from player %d\n", player, capsule, rival);
        Take(rival, slot, capsule);
        Give(player, capsule);
        ViewPlayer(player);
    }
    HuPrcEnd();
}

static void SnagStop(void)
{
    OrbKill();
    BagKill();
}

/* Instead of CapUse, the "use this orb?" window (the DOL's mbCapUse). Returning 0 reopens the orb menu, after the
   same clean-up of the chosen orb's model that mbCapUse does for its own refused entry. */
static s32 SnagUse(s32 player, s32 capsule)
{
    s32 rivals[RIVALS];
    s32 chosen, mode;

    if ((capsule & 0xFF) != CAP_SNAG_BAG || Rivals(player, rivals) > 0) {
        return CapUse(player, capsule);
    }
    PinballSayAs(MES_SNAG_NOBODY, NO_SPEAKER);
    while (!mbCapSelectShrinkCheck(player)) {
        HuPrcVSleep();
    }
    mbCapSelectResultGet(player, &chosen, &mode);
    mbCapSelectResultReset(player);
    if (chosen != -1) {
        mbCapObjKill(chosen);
    }
    return 0;
}

/* Instead of the CPU orb table, which has no row for this orb (the DOL's two mbCapComChanceGet calls).
   "Can't use" must be -1, not 0: apply_cpu_landing_patch.py raises a use chance of 0 to 1, and the CPU would then
   pick the bag, have the use refused (SnagUse) and pick it again forever. */
static s32 SnagComChance(s32 capsule, s32 player, s32 mode)
{
    s32 rivals[RIVALS];

    switch (mode) {
    case CHANCE_USE:
        return Rivals(player, rivals) > 0 ? CPU_CHANCE : -1;
    case CHANCE_TABLE:
        return CPU_CHANCE;
    case CHANCE_THROW:
        return 100 - CPU_CHANCE;
    }
    return 0;
}

void PinballSnagInit(void)
{
    bag = -1;
    orb = -1;
    PINBALL_SNAG_EXEC_HOOK = SnagExec;
    PINBALL_SNAG_KILL_HOOK = SnagStop;
    PINBALL_SNAG_USE_HOOK = SnagUse;
    PINBALL_SNAG_COM_HOOK = SnagComChance;
}

void PinballSnagKill(void)
{
    SnagStop();
}

void PinballSnagClose(void)
{
    PINBALL_SNAG_EXEC_HOOK = NULL;
    PINBALL_SNAG_KILL_HOOK = NULL;
    PINBALL_SNAG_USE_HOOK = NULL;
    PINBALL_SNAG_COM_HOOK = NULL;
}
