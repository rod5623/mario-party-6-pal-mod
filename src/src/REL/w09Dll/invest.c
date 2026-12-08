/*
 * Passing a hotel: the Koopa bellboy takes coins for it (MP8 .text 0xA56C and 0xD214), then the owner and the size
 * follow, with their Stars (0xED2C, 0xF900). Also the junction choice of a CPU, which heads for a hotel it would
 * pay into.
 *
 * As MP8: coins only go in (records 11-14, about pulling out, are never shown), at most 100 a player a hotel, and a
 * total equal to the owner's is refused.
 */
#include "koopa.h"
#include "game/pad.h"

#define REPEAT_DELAY 15             /* frames a direction is held before the number runs */
#define CPU_PAUSE 15
#define VIEW_ZOOM 2400.0f
#define VIEW_Y 150.0f
#define VIEW_FRAMES 30
#define TURN_TO_HOTEL 180.0f

int sprintf(char *s, const char *format, ...);

#define PANEL_BEFORE 40             /* frames an event's coin panel shows the coins before, then after */
#define PANEL_AFTER 60
#define EVENT_LOOK_Z 650.0f         /* an event's view aims this far in front of the hotel and zooms out, so that its */
#define EVENT_ZOOM 2700.0f          /* speaker stands above the message window */

static HuVecF viewRot = { -30.0f, 0.0f, 0.0f };
static BOOL showPanel;

/* The camera between a pass point and its hotel, or on the hotel alone */
static void LookFrames(const HuVecF *from, s32 hotel, float front, float zoom, s32 frames)
{
    HuVecF pos;

    pos.x = hotelPos[hotel][0];
    pos.y = VIEW_Y;
    pos.z = hotelPos[hotel][1] + front;
    if (from) {
        pos.x = 0.5f * (pos.x + from->x);
        pos.z = 0.5f * (pos.z + from->z);
    }
    mbCameraMovePos(&pos, &viewRot, NULL, zoom, -1.0f, frames);
    mbCameraMoveWait();
}

static void Look(const HuVecF *from, s32 hotel)
{
    LookFrames(from, hotel, 0.0f, VIEW_ZOOM, VIEW_FRAMES);
}

/* A window of the bellboy's; `owner` >= 0 fills in that player's name, and a team's second name after it */
static s16 Window(s32 record, s32 owner)
{
    s16 win = mbWinCreate(WIN_TYPE, MES(record), SPEAKER_KOOPA_TROOPA);

    if (owner >= 0) {
        mbWinInsertMesSet(win, mbPlayerNameMesGet(owner), 0);
        if (GwSystem.tagF) {
            mbWinInsertMesSet(win, mbPlayerNameMesGet(KoopaPartner(owner)), 1);
        }
    }
    return win;
}

static void Say(s32 record, s32 owner)
{
    mbWinWait(Window(record, owner));
}

static void SayNumber(s32 record, s32 number)
{
    static char text[8];
    s16 win = mbWinCreate(WIN_TYPE, MES(record), SPEAKER_KOOPA_TROOPA);

    sprintf(text, "%d", number);
    mbWinInsertMesSet(win, (u32)text, 0);
    mbWinWait(win);
}

/* Yes / No; a CPU answers `comYes` */
static BOOL Ask(s32 player, s32 record, s32 number, BOOL comYes)
{
    static char text[8];
    s16 win = mbWinCreateChoice(WIN_TYPE, MES(record), SPEAKER_KOOPA_TROOPA, 0);

    if (number >= 0) {
        sprintf(text, "%d", number);
        mbWinInsertMesSet(win, (u32)text, 0);
    }
    if (GwPlayer[player].comF) {
        if (comYes) {
            mbComChoiceUpSet();
        } else {
            mbComChoiceRightSet();
        }
    }
    mbWinWait(win);
    return mbWinChoiceGet(win) == 0;
}

static BOOL EqualsOwner(s32 hotel, s32 player, s32 amount)
{
    s32 owner = KoopaOwner(hotel);

    return owner >= 0 && owner != player && KoopaInvested(hotel, owner) == KoopaInvested(hotel, player) + amount;
}

/* MP8 .text 0xD214: what a CPU means to put in; 0 to leave */
static s32 ComAmount(s32 hotel, s32 player, s32 coins, s32 max)
{
    s32 order[4];
    s32 own = KoopaInvested(hotel, player);
    s32 total = KoopaTotal(hotel);
    s32 rank, i, amount = -1;

    KoopaRankGet(hotel, order);
    for (rank = 0; order[rank] != player; rank++) {
    }
    if (rank == 0) {
        if (KoopaInvested(hotel, order[0]) == 0) {
            amount = coins;
        } else if (total < LEVEL_3_COINS && total + coins >= LEVEL_3_COINS) {
            amount = LEVEL_3_COINS - total;
        } else if (total < LEVEL_2_COINS && total + coins >= LEVEL_2_COINS) {
            amount = LEVEL_2_COINS - total;
        }
    } else {
        for (i = 0; i < rank; i++) {
            s32 above = KoopaInvested(hotel, order[i]);

            if (above < INVEST_CAP && above - own < coins) {
                amount = coins;
                break;
            }
        }
    }
    if (amount < 0) {
        amount = mbRandMod(coins) + 1;
    }
    if (amount > max) {
        amount = max;
    }
    while (amount > 0 && EqualsOwner(hotel, player, amount)) {
        amount--;
    }
    return amount;
}

/* The wager box above the player: up and down by 1, A to pay, B to leave. Returns the coins, 0 for none. */
static s32 ChooseAmount(s32 player, s32 rep, s32 hotel)
{
    s32 pad = GwPlayer[player].padNo;
    s32 coins = mbPlayerCoinGet(player);
    s32 max = INVEST_CAP - KoopaInvested(hotel, rep);
    s32 amount = 0, held = 0, pause = 0, target = 0;
    s16 help;

    if (max > coins) {
        max = coins;
    }
    if (GwPlayer[player].comF) {
        target = ComAmount(hotel, rep, coins, max);
        if (target <= 0) {
            return 0;
        }
    }
    KoopaWagerOpen(player);
    help = mbWinCreateHelp(MES(MES_AMOUNT_HELP));
    for (;;) {
        s32 step = 0;
        BOOL confirm = FALSE;

        KoopaWagerShow(amount);
        HuPrcVSleep();
        if (GwPlayer[player].comF) {
            if (amount < target) {
                step = 1;
                held++;
                if (held > 1 && held < REPEAT_DELAY) {
                    step = 0;
                }
            } else if (++pause >= CPU_PAUSE) {
                confirm = TRUE;
            }
        } else {
            u32 down = HuPadBtnDown[pad];
            u32 hold = HuPadBtn[pad] | HuPadDStk[pad];

            if (down & PAD_BUTTON_B) {
                amount = 0;
                break;
            }
            confirm = (down & PAD_BUTTON_A) && amount > 0;
            if (hold & (PAD_BUTTON_UP | PAD_BUTTON_RIGHT)) {
                step = 1;
            } else if (hold & (PAD_BUTTON_DOWN | PAD_BUTTON_LEFT)) {
                step = -1;
            }
            if (!step) {
                held = 0;
            } else if (++held > 1 && held < REPEAT_DELAY) {
                step = 0;
            }
        }
        if (step > 0 && amount < max) {
            amount++;
            mbAudFXPlay(SE_AMOUNT);
        } else if (step < 0 && amount > 0) {
            amount--;
            mbAudFXPlay(SE_AMOUNT);
        }
        if (!confirm) {
            continue;
        }
        if (!EqualsOwner(hotel, rep, amount)) {
            break;
        }
        KoopaWagerShow(amount);
        mbWinKill(help);
        Say(MES_EQUAL_BID, -1);
        help = mbWinCreateHelp(MES(MES_AMOUNT_HELP));
    }
    mbWinKill(help);
    KoopaWagerKill();
    return amount;
}

/* Give or take Stars, with the game's popup over the player */
static void Stars(s32 player, s32 stars)
{
    if (!stars) {
        return;
    }
    mbStarDispPlayerCreate(player, stars);
    while (!mbStarDispCheck(player)) {
        HuPrcVSleep();
    }
    mbPlayerStarAdd(player, stars);
}

/*
 * Change the players' coins in a hotel (`coins[player]`, signed; a team's under its first player) and let everything
 * follow once: the owner and their sign, then the size, with the Stars. An owner holds as many Stars for a hotel as
 * its level.
 */
void KoopaHotelChanges(s32 hotel, const s32 *coins)
{
    s32 oldOwner = KoopaOwner(hotel);
    s32 oldLevel = KoopaLevel(hotel);
    s32 team = GwSystem.tagF != 0;
    s32 owner, level, player;

    if (showPanel) {
        KoopaHotelLook(hotel, FALSE);       /* keeps the event's speaker in view */
    } else {
        Look(NULL, hotel);
    }
    if (showPanel) {
        KoopaPanelOpen(hotel);
        HuPrcSleep(PANEL_BEFORE);
        KoopaPanelClose();
    }
    for (player = 0; player < 4; player++) {
        if (coins[player]) {
            KoopaInvestedAdd(hotel, player, coins[player]);
        }
    }
    owner = KoopaOwner(hotel);
    level = KoopaLevel(hotel);
    if (showPanel) {
        KoopaPanelOpen(hotel);
        HuPrcSleep(PANEL_AFTER);
        KoopaPanelClose();
    }
    if (owner != oldOwner) {
        KoopaHotelOwnerUpdate(hotel);
        if (owner < 0) {
            Say(MES_NO_OWNER, -1);
        } else {
            Say((oldOwner < 0 ? MES_FIRST_OWNER : MES_NEW_OWNER) + team, owner);
        }
        if (oldOwner >= 0) {
            Stars(oldOwner, -oldLevel);
        }
        if (owner >= 0) {
            Stars(owner, oldLevel);
        }
    } else if (owner >= 0) {
        Say(MES_SAME_OWNER + team, owner);
    }
    if (level != oldLevel) {
        if (level > oldLevel) {
            SayNumber(MES_BUILD_UP, level == HOTEL_LEVELS ? LEVEL_3_COINS : LEVEL_2_COINS);
        } else {
            SayNumber(MES_DOWNSIZE, KoopaTotal(hotel));
        }
        mbWipeFadeOut();
        KoopaHotelLevelUpdate(hotel);
        mbWipeFadeIn();
        HuPrcSleep(30);
        if (owner >= 0) {
            Stars(owner, level - oldLevel);
        }
    }
}

/* The camera on a hotel, for an event that changes it; `now`: at once (behind a wipe) */
void KoopaHotelLook(s32 hotel, BOOL now)
{
    LookFrames(NULL, hotel, EVENT_LOOK_Z, EVENT_ZOOM, now ? -1 : VIEW_FRAMES);
}

/* An event's change: as KoopaHotelChanges, with the coin panel shown before and after */
void KoopaHotelChangesShown(s32 hotel, const s32 *coins)
{
    showPanel = TRUE;
    KoopaHotelChanges(hotel, coins);
    showPanel = FALSE;
}

/* One player's change (a team's first player) */
void KoopaHotelChange(s32 hotel, s32 player, s32 coins)
{
    s32 all[4] = { 0, 0, 0, 0 };

    all[player] = coins;
    KoopaHotelChanges(hotel, all);
}

static void Invest(s32 player, s32 rep, s32 hotel)
{
    s32 amount = ChooseAmount(player, rep, hotel);

    if (amount <= 0) {
        return;
    }
    mbCoinAddDispExec(player, -amount, 1, 0);
    KoopaPanelClose();
    KoopaHotelChange(hotel, rep, amount);
}

/* What the bellboy says and offers */
static void Offer(s32 player, s32 hotel)
{
    s32 rep = KoopaTeamRep(player);
    s32 team = GwSystem.tagF != 0;
    s32 coins = mbPlayerCoinGet(player);
    s32 own = KoopaInvested(hotel, rep);
    s32 owner = KoopaOwner(hotel);
    s32 top = owner >= 0 ? KoopaInvested(hotel, owner) : 0;
    s32 order[4];
    s32 rank, above;
    BOOL yes;

    if (top >= INVEST_CAP) {
        Say(MES_FULLY_OWNED + team, owner);
        return;
    }
    if (coins <= 0) {
        Say(owner == rep ? MES_OWN_NO_COINS + team : MES_NO_COINS, -1);
        return;
    }
    {
        s16 win = mbWinCreate(WIN_TYPE, MES(MES_WELCOME), SPEAKER_KOOPA_TROOPA);

        mbWinInsertMesSet(win, mbPlayerNameMesGet(player), 0);
        mbWinWait(win);
    }
    KoopaPanelOpen(hotel);
    if (owner == rep) {
        yes = Ask(player, MES_OWN_MORE + team, -1, own < INVEST_CAP);
    } else {
        KoopaRankGet(hotel, order);
        for (rank = 0; order[rank] != rep; rank++) {
        }
        above = rank > 0 ? KoopaInvested(hotel, order[rank - 1]) : 0;
        /* a CPU with one coin that could only tie says no */
        yes = Ask(player, (top - own + 1 == 1 ? MES_OFFER_ONE : MES_OFFER) + team, top - own + 1,
                  !(coins == 1 && above - own == 1));
    }
    if (yes) {
        Invest(player, rep, hotel);
    }
    KoopaPanelClose();      /* nothing left to close after Invest has */
}

void KoopaHotelPass(s32 player, s32 hotel)
{
    HuVecF pos;

    mbMoveNumDispSet(player, FALSE);
    mbPlayerMotIdleSet(player);
    mbPlayerRotYSet(player, TURN_TO_HOTEL);
    mbPlayerPosGet(player, &pos);
    Look(&pos, hotel);
    Offer(player, hotel);
    mbCameraPlayerViewSet(player, 1);
    mbCameraMoveWait();
    mbMoveNumDispSet(player, TRUE);
    mbPlayerMotionShiftSet(player, PLAYER_MOT_WALK, 0.0f, MOT_SHIFT, MOT_LOOP);
}

/* Would this CPU pay into the hotel when it passes? */
static BOOL ComWants(s32 hotel, s32 player)
{
    s32 rep = KoopaTeamRep(player);
    s32 coins = mbPlayerCoinGet(player);
    s32 own = KoopaInvested(hotel, rep);
    s32 owner = KoopaOwner(hotel);
    s32 top = owner >= 0 ? KoopaInvested(hotel, owner) : 0;

    if (coins <= 0 || top >= INVEST_CAP) {
        return FALSE;
    }
    if (owner == rep) {
        return KoopaLevel(hotel) < HOTEL_LEVELS;
    }
    return top - own < coins;
}

/*
 * mbBranchComStarHookSet: a CPU's way at a junction, the branch with the fewest steps to a hotel it would pay into
 * (the engine's choice looks for the Star, and this board has none; the mod's cpu_landing still goes first when a
 * roll can end on one of its spaces). With no such hotel, any way.
 */
s32 KoopaComBranch(s32 player, s32 count, s16 *links, s32 mode)
{
    s32 best = -1, bestSteps = 0x7FFF;
    s32 hotel, i;

    for (hotel = 0; hotel < STREET_HOTELS; hotel++) {
        s16 point;

        if (!ComWants(hotel, player)) {
            continue;
        }
        point = mbMasuFind_MAttrMatchIdGet(-1, hotel + 1, MASU_HOTEL_MASK);
        for (i = 0; i < count; i++) {
            s32 steps = links[i] == point ? 0 : mbMasuFind_IdStepGet(links[i], point);

            if (steps >= 0 && steps < bestSteps) {
                bestSteps = steps;
                best = i;
            }
        }
    }
    return best >= 0 ? best : mbRandMod(count);
}
