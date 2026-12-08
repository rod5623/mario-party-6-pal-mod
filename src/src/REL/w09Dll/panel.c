/*
 * The panel of everyone's coins in a hotel, at the left of the screen: a row a player (a team game: a row a team,
 * both faces), most coins first, the owner's row lit. Art: tools/koopa/panel_art.py, whose layout numbers these are;
 * the faces are the status bar's sprites.
 */
#include "koopa.h"
#include "game/esprite.h"

#define PANEL_X 100.0f              /* the panel's middle, between the status bars and above the message window */
#define PANEL_Y 216.0f
#define WIDTH 168.0f
#define ROW 48.0f
#define PAD 8.0f
#define DIGIT_W 14.0f
#define DIGITS_RIGHT 154.0f         /* the ones digit's middle, from the left edge */
#define PRIO_BACK 120               /* lower numbers draw on top */
#define PRIO_OWNER 110
#define PRIO_FRONT 100
#define PARTS 24                    /* background, owner row, and at most 4 rows of a face and 3 digits */

static s16 parts[PARTS];
static s32 partNum;

static s16 Part(s32 file, s16 prio, s16 bank, float x, float y)
{
    s16 id = espEntry(DIR_PLAY | file, prio, bank);

    if (id >= 0 && partNum < PARTS) {
        parts[partNum++] = id;
        espPosSet(id, x, y);
    }
    return id;
}

static void Face(s32 player, float x, float y, float size)
{
    s16 id = Part(PLAY_FACE_SPRITES + GwPlayerConf[player].charNo, PRIO_FRONT, 0, x, y);

    if (id >= 0) {
        espScaleSet(id, size, size);
    }
}

/* Right-aligned, 0 to 999 */
static void Number(s32 value, float right, float y)
{
    s32 place = 0;

    do {
        Part(PLAY_PANEL_DIGITS, PRIO_FRONT, value % 10, right - DIGIT_W * place++, y);
        value /= 10;
    } while (value);
}

void KoopaPanelOpen(s32 hotel)
{
    s32 team = GwSystem.tagF != 0;
    s32 rows = team ? 2 : 4;
    float left = PANEL_X - 0.5f * WIDTH;
    float top = PANEL_Y - 0.5f * (2.0f * PAD + ROW * rows);
    s32 order[4];
    s32 i, row = 0;

    partNum = 0;
    KoopaRankGet(hotel, order);
    Part(team ? PLAY_PANEL_TEAMS : PLAY_PANEL, PRIO_BACK, 0, PANEL_X, PANEL_Y);
    if (KoopaOwner(hotel) >= 0) {
        Part(PLAY_PANEL_OWNER, PRIO_OWNER, 0, PANEL_X, top + PAD + 0.5f * ROW);
    }
    for (i = 0; i < 4; i++) {
        s32 player = order[i];
        float y = top + PAD + ROW * row + 0.5f * ROW;

        if (team && player != KoopaTeamRep(player)) {
            continue;
        }
        if (team) {
            Face(player, left + 26.0f, y, 0.68f);
            Face(KoopaPartner(player), left + 62.0f, y, 0.68f);
        } else {
            Face(player, left + 32.0f, y, 0.78f);
        }
        Number(KoopaInvested(hotel, player), left + DIGITS_RIGHT, y);
        row++;
    }
    HuDataDirClose(DIR_PLAY);
}

void KoopaPanelClose(void)
{
    while (partNum > 0) {
        espKill(parts[--partNum]);
    }
}
