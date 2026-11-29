/*
 * The Star of Bowser's Pinball Machine: it sits on one of Mario Party DS's six Star spots and, after each purchase,
 * moves to one of the other five at random, as in MPDS. A new game's first Star is on one of the four spots at the
 * top of the table (the user's rule). The sale itself (20 coins) is the engine's. The spot it
 * leaves is a blue space again.
 *
 * The current spot is bits 0-2 of GwSystem.boardWork[0], so it survives minigames and a mid-game save.
 */
#include "pinball.h"

#define SPOT_BITS 7
#define SPOT (GwSystem.boardWork[0] & SPOT_BITS)

static void SpotSet(s32 spot)
{
    GwSystem.boardWork[0] = (GwSystem.boardWork[0] & ~SPOT_BITS) | spot;
}

static s16 SpotMasu(s32 spot)
{
    return mbMasuFind_MAttrMatchIdGet(-1, MASU_STAR_SPOT | (spot << MASU_SPOT_SHIFT),
                                      MASU_STAR_SPOT | MASU_SPOT_MASK);
}

static void StarPlace(void)
{
    s16 masu = SpotMasu(SPOT);

    mbMasuTypeSet(masu, MASU_KIND_STAR);
    mbStarMasuNextSet(masu);
}

static void StarMove(void)
{
    mbMasuTypeSet(SpotMasu(SPOT), MASU_KIND_BLUE);
    SpotSet((SPOT + 1 + mbRandMod(STAR_SPOTS - 1)) % STAR_SPOTS);
    StarPlace();
}

/* The space table is read afresh on every board load, so the Star is placed every time. */
void PinballStarInit(void)
{
    if (mbSaveNewF) {
        SpotSet(FIRST_SPOT + mbRandMod(FIRST_SPOTS));
    }
    mbStarMoveHookSet(StarMove);
    StarPlace();
}
