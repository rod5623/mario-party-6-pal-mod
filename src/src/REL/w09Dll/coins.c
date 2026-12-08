/*
 * The coins that stand over spaces, for the first player to step onto one, passing it or stopping there: three a
 * space, taken without breaking stride, then gone. A roll that ends there then does what the space does.
 *
 * The blue spaces of the two secret streets have theirs from the start, as in MP8. The Lucky drives set a player
 * down one step before a street's first blue space, so the whole street is ahead of them. When the final five turns
 * start, every blue, red, "?" (green and Lucky) and DK / Bowser space of the board gets them, and the streets' taken
 * ones come back. The list is generated from the space table (tools/koopa/spaces.py coin_spaces).
 *
 * Saved in group 4 of GwSystem.flag, which no flag of the game is in: bytes 0-14 are a bit a space id, set once its
 * coins are taken, and byte 15 is set once they have come back for the final five turns.
 *
 * The coins are the engine's own coin objects. It frees them after the board's kill function, so this board never
 * does: mbCoinObjKill sparkles and sounds, which is for a pick-up.
 */
#include "koopa.h"
#include "koopa_coin_spaces.h"

#define SPACE_COINS 3
#define SAVED ((u8 *)GwSystem.flag[4])
#define TAKEN_BYTES 15                    /* space ids up to 119 */
#define REFILLED SAVED[TAKEN_BYTES]
#define NO_COIN -1
#define COIN_SCALE 0.7f                   /* the model is about 100 across */
#define COIN_SPIN 3.0f                    /* degrees a frame */
#define COIN_PHASE 60.0f                  /* between the coins of a cluster, so they don't turn as one */
#define POPUP_Y 250.0f                    /* over the player, as on a blue space */

/* from the space: matched by eye to MP8's cluster */
static const float coinOffset[SPACE_COINS][3] = {
    { -38.0f, 60.0f, 5.0f }, { 36.0f, 70.0f, -25.0f }, { 4.0f, 98.0f, 20.0f },
};

static s16 coins[COIN_SPACES][SPACE_COINS];
static BOOL allSpaces;
static float spin;

static BOOL Taken(s16 masu)
{
    return (SAVED[masu / 8] & 1 << masu % 8) != 0;
}

static BOOL FinalFive(void)
{
    if (KOOPA_COINS_TEST) {
        return TRUE;
    }
    /* the flag: after the final five's announcement, not before it */
    return GwSystem.turnMax - GwSystem.turnNo < 5 && _CheckFlag(FLAG_LAST5_SHOWN);
}

static void SpinSet(void)
{
    s32 i, n;

    for (i = 0; i < COIN_SPACES; i++) {
        if (coins[i][0] == NO_COIN) {
            continue;
        }
        for (n = 0; n < SPACE_COINS; n++) {
            mbCoinObjRotSet(coins[i][n], 0.0f, spin + n * COIN_PHASE, 0.0f);
        }
    }
}

/* Coins on every space that should have them and doesn't yet */
static void CoinsShow(void)
{
    HuVecF space, pos;
    s32 i, n;

    for (i = 0; i < COIN_SPACES; i++) {
        if (coins[i][0] != NO_COIN || Taken(coinSpace[i]) || (!allSpaces && coinSpace[i] <= MAIN_SPACES)) {
            continue;
        }
        mbMasuPosGet(coinSpace[i], &space);
        for (n = 0; n < SPACE_COINS; n++) {
            pos.x = space.x + coinOffset[n][0];
            pos.y = space.y + coinOffset[n][1];
            pos.z = space.z + coinOffset[n][2];
            coins[i][n] = mbCoinCreate();
            mbCoinObjPosSetV(coins[i][n], &pos);
            mbCoinObjScaleSet(coins[i][n], COIN_SCALE, COIN_SCALE, COIN_SCALE);
        }
    }
    SpinSet();
}

static void FinalFiveCheck(void)
{
    s32 i;

    if (allSpaces || !FinalFive()) {
        return;
    }
    if (!REFILLED) {
        for (i = 0; i < TAKEN_BYTES; i++) {
            SAVED[i] = 0;
        }
        REFILLED = TRUE;
    }
    allSpaces = TRUE;
    CoinsShow();
    KoopaMemReport("final five coins");
}

void KoopaCoinsInit(void)
{
    s32 i, n;

    if (mbSaveNewF) {
        for (i = 0; i <= TAKEN_BYTES; i++) {
            SAVED[i] = 0;
        }
    }
    for (i = 0; i < COIN_SPACES; i++) {
        for (n = 0; n < SPACE_COINS; n++) {
            coins[i][n] = NO_COIN;
        }
    }
    allSpaces = FALSE;
    spin = 0.0f;
    CoinsShow();
    FinalFiveCheck();
}

void KoopaCoinsFrame(void)
{
    spin += COIN_SPIN;
    if (spin >= 360.0f) {
        spin -= 360.0f;
    }
    FinalFiveCheck();
    SpinSet();
}

void KoopaCoinsPass(s32 player, s16 masu)
{
    HuVecF pos;
    s32 i, n;

    for (i = 0; i < COIN_SPACES; i++) {
        if (coinSpace[i] != masu || coins[i][0] == NO_COIN) {
            continue;
        }
        SAVED[masu / 8] |= 1 << masu % 8;
        for (n = 0; n < SPACE_COINS; n++) {
            mbCoinObjKill(coins[i][n]);
            coins[i][n] = NO_COIN;
        }
        mbCoinAddDispExec(player, SPACE_COINS, FALSE, TRUE);
        mbPlayerPosGet(player, &pos);
        pos.y += POPUP_Y;
        mbCoinDispMasuCreate(&pos, SPACE_COINS, FALSE);
        return;
    }
}
