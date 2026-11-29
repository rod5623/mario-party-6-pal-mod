/*
 * The six Friend/Duel spaces of Bowser's Pinball Machine: Friend by day, Duel by night.
 *
 * MP6 has no Friend space kind. By day they are "?" spaces underneath (so the move ends like on any event space and
 * the board's "?" hook runs PinballFriend) that apply_pinball_friend_patch.py's hook draws with the Friend picture: it reads
 * PINBALL_FRIEND_HOOK, a DOL word holding the space flag to look for, zero on every other board. By night they are
 * the engine's Duel spaces.
 *
 * Friend: the player picks one of the other three, and both get FRIEND_COINS coins. Each gets the blue space's
 * coins reaction (the motion and voice line of landing on a blue space and gaining coins).
 */
#include "pinball.h"

static s32 appliedNight;

/* Called at board load and every frame: the space table is read afresh on every load, and the time changes while the
   board is loaded. */
void PinballFriendTime(BOOL force)
{
    s32 night = GwSystem.curTime;
    s32 masu;

    if (!force && night == appliedNight) {
        return;
    }
    appliedNight = night;
    for (masu = 1; masu <= mbMasuNumGet(); masu++) {
        if (mbMasuMAttrGet(masu) & MASU_FRIEND) {
            mbMasuTypeSet(masu, night ? MASU_KIND_DUEL : MASU_KIND_HATENA);
        }
    }
}

void PinballFriendInit(void)
{
    PINBALL_FRIEND_HOOK = MASU_FRIEND;
    PinballFriendTime(TRUE);
}

void PinballFriendClose(void)
{
    PINBALL_FRIEND_HOOK = 0;
}

/* A CPU picks whoever is furthest behind: fewest Stars, then fewest coins. */
static s32 ComChoice(s32 *others)
{
    s32 best = 0;
    s32 i;

    for (i = 1; i < FRIEND_OTHERS; i++) {
        s32 star = mbPlayerStarGet(others[i]);
        s32 bestStar = mbPlayerStarGet(others[best]);
        if (star < bestStar || (star == bestStar && mbPlayerCoinGet(others[i]) < mbPlayerCoinGet(others[best]))) {
            best = i;
        }
    }
    return best;
}

void PinballFriend(s32 player)
{
    s32 others[FRIEND_OTHERS];
    s32 i, n, choice, partner;
    s16 win;

    for (i = 0, n = 0; i < 4; i++) {
        if (i != player) {
            others[n++] = i;
        }
    }
    do {    /* B closes the window without a choice: ask again */
        win = mbWinCreateChoice(WIN_TYPE, MES_FRIEND_CHOOSE, NO_SPEAKER, 0);
        for (i = 0; i < FRIEND_OTHERS; i++) {
            mbWinInsertMesSet(win, mbPlayerNameMesGet(others[i]), i);
        }
        if (GwPlayer[player].comF) {
            mbComChoiceListDownSet(ComChoice(others));
        }
        mbWinWait(win);
        choice = mbWinChoiceGet(win);
    } while (choice < 0 || choice >= FRIEND_OTHERS);
    partner = others[choice];

    win = mbWinCreate(WIN_TYPE, MES_FRIEND_COINS, NO_SPEAKER);
    mbWinInsertMesSet(win, mbPlayerNameMesGet(player), 0);
    mbWinInsertMesSet(win, mbPlayerNameMesGet(partner), 1);
    mbWinWait(win);

    mbCoinAddDispExec(player, FRIEND_COINS, 1, 0);
    PinballCoinReact(player, 1);
    mbCameraPlayerViewSet(partner, 1);
    mbCameraMoveWait();
    mbCoinAddDispExec(partner, FRIEND_COINS, 1, 0);
    PinballCoinReact(partner, 1);
    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
}
