/*
 * The spinner: the arch with three reels over the path in the middle of the table. A player passing under it (MPDS
 * node 15) gets a go: the outer reels stop on a random coin pile, and the player stops the middle one. A match pays
 * 10 to 60 coins (docs/bowsers-pinball.md).
 *
 * The arch and reels sit on the front of the coin chests' lid, which is hinged at its back. A win swings it open
 * over the gold (on the board model), as on the user's video; the player cheers and it shuts again.
 *
 * The reels turn all the time, as in MPDS: a symbol every 5 DS frames (60 a second; 6/5 of ours at 50 Hz), its
 * animation 121 frames long at 4 a DS frame, 20 to a symbol. A reel stops at once, on the symbol showing.
 */
#include "pinball.h"
#include "game/pad.h"

#define REELS 3
#define SYMBOLS 6
#define SYMBOL_FRAMES 20            /* animation frames */
#define LOOP_FRAMES 121
#define COINS_PER_SYMBOL 10         /* symbol k pays (k + 1) times this */
#define BIG_WIN 4                   /* symbols from here are "Amazing!" */
#define ZOOM 1000.0f                /* the camera: fitted to a video of the DS */
#define CAMERA_FRAMES 30
#define TILT -5.0f                  /* the arch leans back */
#define STOP_DELAY 12               /* DS frames the middle reel keeps turning after A (a guess: tune in Dolphin) */
#define BEFORE_REELS 30             /* DS frames */
#define BETWEEN_REELS 60
#define AFTER_RESULT 60
#define LID_OPEN 23.0f              /* degrees, read off the video */
#define OPEN_FRAMES 80
#define SHUT_FRAMES 30

int sprintf(char *s, const char *format, ...);

/* The arch's null_SI1 to null_SI3, times 8; the middle reel is the big one */
static const HuVecF reelPos[REELS] = {
    { -224.0f, 359.8f, -2320.0f }, { 0.0f, 356.0f, -2286.6f }, { 224.0f, 359.8f, -2320.0f },
};
static const float reelScale[REELS] = { 0.6f, 0.9f, 0.6f };
static HuVecF cameraTarget = { 0.0f, 317.0f, -2320.0f };
static HuVecF cameraRot = { -28.0f, 0.0f, 0.0f };
static const HuVecF hinge = { 0.0f, 158.4f, -2700.0f };    /* the lid's origin (Sl_Lid), times 8 */
/* A roll of 0-99 below the k-th of these shows symbol k, else the last (MPDS) */
static const u8 symbolRoll[SYMBOLS - 1] = { 16, 33, 50, 66, 83 };

typedef struct {
    MBOBJ face[SYMBOLS];
    s32 time;           /* DS frames in fifths, wrapped at a whole turn */
    s32 shown;
    BOOL running;
} REEL;

static MBOBJ arch = -1;
static REEL reels[REELS];

/* Swing the arch (the lid with it) and the reels `open` degrees up about the hinge */
static void LidSet(float open)
{
    float c = PinballCos(open), s = PinballSin(open);
    Mtx m;
    s32 r, f;

    mtxRot(m, -open, 0.0f, 0.0f);
    m[1][3] = hinge.y - (c * hinge.y + s * hinge.z);
    m[2][3] = hinge.z - (c * hinge.z - s * hinge.y);
    mbObjMtxSet(arch, m);
    for (r = 0; r < REELS; r++) {
        float y = reelPos[r].y - hinge.y, z = reelPos[r].z - hinge.z;
        HuVecF pos = reelPos[r];

        pos.y = hinge.y + c * y + s * z;
        pos.z = hinge.z + c * z - s * y;
        for (f = 0; f < SYMBOLS; f++) {
            mbObjPosSetV(reels[r].face[f], &pos);
            mbObjRotSet(reels[r].face[f], TILT - open, 0.0f, 0.0f);
        }
    }
}

static void LidMove(float from, float to, s32 dsFrames)
{
    s32 frames = PinballFrames(dsFrames), i;

    for (i = 1; i <= frames; i++) {
        float t = (float)i / frames;

        LidSet(from + (to - from) * t * t * (3.0f - 2.0f * t));
        HuPrcVSleep();
    }
}

static void Show(REEL *reel)
{
    s32 symbol = reel->time * 4 / 5 % LOOP_FRAMES / SYMBOL_FRAMES % SYMBOLS;

    if (symbol != reel->shown) {
        if (reel->shown >= 0) {
            mbObjDispSet(reel->face[reel->shown], FALSE);
        }
        mbObjDispSet(reel->face[symbol], TRUE);
        reel->shown = symbol;
    }
}

static void Advance(REEL *reel)
{
    reel->time = (reel->time + PinballSixths()) % (LOOP_FRAMES * 5);
    Show(reel);
}

void PinballSpinnerInit(void)
{
    s32 r, s;

    arch = mbObjCreate(PinballBoardDir() | FILE_SLOT, NULL, 0);
    mbObjCullRadiusSet(arch, 5000.0f);     /* its geometry is far from its origin */
    for (r = 0; r < REELS; r++) {
        REEL *reel = &reels[r];

        for (s = 0; s < SYMBOLS; s++) {
            HuVecF pos = reelPos[r];

            /* 1: the three reels share each face's model */
            reel->face[s] = mbObjCreate(PinballBoardDir() | (FILE_DRUM + s), NULL, 1);
            mbObjPosSetV(reel->face[s], &pos);
            mbObjRotSet(reel->face[s], TILT, 0.0f, 0.0f);
            mbObjScaleSet(reel->face[s], reelScale[r], reelScale[r], reelScale[r]);
            mbObjDispSet(reel->face[s], FALSE);
        }
        reel->time = mbRandMod(LOOP_FRAMES * 5);
        reel->shown = -1;
        reel->running = TRUE;
        Show(reel);
    }
}

/* Every frame (board.c) */
void PinballSpinnerFrame(void)
{
    s32 r;

    if (arch < 0) {
        return;
    }
    for (r = 0; r < REELS; r++) {
        if (reels[r].running) {
            Advance(&reels[r]);
        }
    }
}

void PinballSpinnerKill(void)
{
    s32 r, s;

    if (arch < 0) {
        return;
    }
    mbObjKill(arch);
    arch = -1;
    for (r = 0; r < REELS; r++) {
        for (s = 0; s < SYMBOLS; s++) {
            mbObjKill(reels[r].face[s]);
        }
    }
}

static s32 RollSymbol(s32 roll)
{
    s32 symbol;

    for (symbol = 0; symbol < SYMBOLS - 1; symbol++) {
        if (roll < symbolRoll[symbol]) {
            break;
        }
    }
    return symbol;
}

/* An outer reel runs on until `symbol` comes round */
static void StopOn(REEL *reel, s32 symbol)
{
    while (reel->shown != symbol) {
        HuPrcVSleep();
    }
    reel->running = FALSE;
}

/* The player stops the middle reel; what is on screen when A is read is the result. */
static void PlayerStop(s32 player, REEL *reel)
{
    s32 pad = GwPlayer[player].padNo;
    s32 frames = STOP_DELAY * 5 / PinballSixths(), i;
    s16 win;

    PinballSay(MES_SPINNER_INTRO, -1);
    win = mbWinCreateHelp(MES_SPINNER_STOP);
    reel->running = FALSE;      /* this loop turns it, so it advances only after A is read */
    for (;;) {
        HuPrcVSleep();
        if (HuPadBtnDown[pad] & PAD_BUTTON_A) {
            break;
        }
        Advance(reel);
    }
    mbWinKill(win);
    /* the reel keeps turning for a moment after A, so the stop can't be timed to the frame */
    for (i = 0; i < frames; i++) {
        Advance(reel);
        HuPrcVSleep();
    }
}

void PinballSpinner(s32 player)
{
    char text[8];
    s32 roll = mbRandMod(100);
    s32 symbol = RollSymbol(roll);
    BOOL com = GwPlayer[player].comF;
    s32 r;

    mbMoveNumDispSet(player, FALSE);
    mbPlayerMotIdleSet(player);
    mbCameraMovePos(&cameraTarget, &cameraRot, NULL, ZOOM, -1.0f, CAMERA_FRAMES);
    mbCameraMoveWait();

    PinballSleep(BEFORE_REELS);
    StopOn(&reels[0], symbol);
    PinballSleep(BETWEEN_REELS);
    StopOn(&reels[2], symbol);
    PinballSleep(BETWEEN_REELS);

    if (com) {
        PinballSleep(roll % 5 * 5);      /* MPDS's CPU: no skill */
        reels[1].running = FALSE;
    } else {
        PlayerStop(player, &reels[1]);
    }
    omVibrate(player, 10, 4, 4);
    PinballSleep(AFTER_RESULT);

    if (reels[1].shown == symbol) {
        s32 coins = (symbol + 1) * COINS_PER_SYMBOL;

        LidMove(0.0f, LID_OPEN, OPEN_FRAMES);
        mbCoinAddDispExec(player, coins, 1, 0);
        PinballCheer(player);
        if (!com) {
            s16 win = mbWinCreate(WIN_TYPE, symbol < BIG_WIN ? MES_SPINNER_GREAT : MES_SPINNER_AMAZING, NO_SPEAKER);

            sprintf(text, "%d", coins);
            mbWinInsertMesSet(win, (u32)text, 0);
            mbWinWait(win);
        }
        LidMove(LID_OPEN, 0.0f, SHUT_FRAMES);
    } else if (!com) {
        PinballSay(MES_SPINNER_MISS, -1);
    }
    PinballSleep(AFTER_RESULT);

    for (r = 0; r < REELS; r++) {
        reels[r].running = TRUE;
    }
    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
    mbMoveNumDispSet(player, TRUE);
    mbPlayerMotionShiftSet(player, PLAYER_MOT_WALK, 0.0f, MOT_SHIFT, MOT_LOOP);
}
