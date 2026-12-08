/*
 * The box showing the coins being put into a hotel: Pinball's wager box (src/REL/w08Dll/bet.c, art by
 * tools/mpds/bet_art.py) with room for 100. A white box with a coin and the number, above the player's head and
 * facing the camera. Each place has a model of every digit, shown or hidden as the number changes; the places share the
 * digits' data (separate copies cost about 350 KB more of the model heap).
 */
#include "koopa.h"

#define DIGITS 10
#define PLACES 3                    /* hundreds, tens, ones */
#define BOX_HEIGHT 340.0f           /* the box's middle above the player's feet */
#define BOX_FRONT 3.0f              /* the digits stand just in front of the box */
#define TENS_X 43.0f                /* bet_art.py TENS_X, ONES_X */
#define ONES_X 88.0f
#define SMALL 0.75f                 /* three digits are drawn smaller and closer */
#define SMALL_X 31.0f
#define SMALL_STEP 35.0f

static MBOBJ panel = -1;
static MBOBJ digit[PLACES][DIGITS];
static HuVecF centre;

static MBOBJ Billboard(s32 file, HuVecF *pos)
{
    void *camera = mbCameraGet();
    MBOBJ obj = mbObjCreate(DIR_PLAY | file, 0, 1);   /* 1: shared data */

    mbObjPosSetV(obj, pos);
    mbObjRotSet(obj, CAMERA_PITCH(camera), CAMERA_YAW(camera), 0.0f);
    mbObjLayerSet(obj, LAYER_OVER);
    return obj;
}

static void DigitPlace(s32 place, s32 n, float x, float size)
{
    float pitch = CAMERA_PITCH(mbCameraGet());
    HuVecF pos;

    pos.x = centre.x + x;
    pos.y = centre.y - BOX_FRONT * mbSinRad(pitch * DEG_TO_RAD);
    pos.z = centre.z + BOX_FRONT * mbCosRad(pitch * DEG_TO_RAD);
    mbObjPosSetV(digit[place][n], &pos);
    mbObjScaleSet(digit[place][n], size, size, 1.0f);
}

void KoopaWagerOpen(s32 player)
{
    s32 place, n;

    mbPlayerPosGet(player, &centre);
    centre.y += BOX_HEIGHT;
    panel = Billboard(PLAY_BET_PANEL, &centre);
    for (place = 0; place < PLACES; place++) {
        for (n = 0; n < DIGITS; n++) {
            digit[place][n] = Billboard(PLAY_BET_DIGIT + n, &centre);
            mbObjDispSet(digit[place][n], FALSE);
        }
    }
    HuDataDirClose(DIR_PLAY);
}

/* 0 to 999; a single digit stands in the ones place */
void KoopaWagerShow(s32 value)
{
    s32 value10 = value / 10 % 10;
    s32 place, n;

    for (place = 0; place < PLACES; place++) {
        for (n = 0; n < DIGITS; n++) {
            BOOL shown = place == 0 ? value >= 100 && n == value / 100 % 10
                         : place == 1 ? value >= 10 && n == value10
                                      : n == value % 10;

            mbObjDispSet(digit[place][n], shown);
            if (!shown) {
                continue;
            }
            if (value >= 100) {
                DigitPlace(place, n, SMALL_X + SMALL_STEP * place, SMALL);
            } else {
                DigitPlace(place, n, place == 1 ? TENS_X : ONES_X, 1.0f);
            }
        }
    }
}

void KoopaWagerKill(void)
{
    s32 place, n;

    if (panel < 0) {
        return;
    }
    mbObjKill(panel);
    panel = -1;
    for (place = 0; place < PLACES; place++) {
        for (n = 0; n < DIGITS; n++) {
            mbObjKill(digit[place][n]);
        }
    }
}
