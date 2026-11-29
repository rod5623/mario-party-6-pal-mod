/*
 * The Wheel of Wonder's wager box, as MPDS shows it: a white box with a coin and the number, orange arrows above and
 * below, standing above the player's head and facing the camera. The models are drawn by tools/mpds/bet_art.py; each
 * digit is its own model, made twice (tens and ones) and shown or hidden as the number changes.
 */
#include "pinball.h"

#define DIGITS 10
#define PLACES 2
#define BET_HEIGHT 340.0f          /* the box's middle above the player's feet: the lower arrow clears their head */
#define BET_TENS_X 43.0f           /* bet_art.py TENS_X, ONES_X */
#define BET_ONES_X 88.0f
#define BET_FRONT 3.0f             /* the digits stand just in front of the box */

static MBOBJ panel = -1;
static MBOBJ digit[PLACES][DIGITS];

void PinballBetOpen(s32 player)
{
    HuVecF centre, pos;
    float pitch = CAMERA_PITCH(mbCameraGet());
    float forwardY = -PinballSin(pitch), forwardZ = PinballCos(pitch);     /* out of the box's face */
    s32 place, n;

    mbPlayerPosGet(player, &centre);
    centre.y += BET_HEIGHT;
    panel = PinballBillboard(FILE_BET_PANEL, &centre);
    for (place = 0; place < PLACES; place++) {
        pos.x = centre.x + (place == 0 ? BET_TENS_X : BET_ONES_X);
        pos.y = centre.y + BET_FRONT * forwardY;
        pos.z = centre.z + BET_FRONT * forwardZ;
        for (n = 0; n < DIGITS; n++) {
            digit[place][n] = PinballBillboard(FILE_BET_DIGIT + n, &pos);
            mbObjDispSet(digit[place][n], FALSE);
        }
    }
    PinballModelsDone();
}

/* 0 to 99; a single digit stands in the ones place */
void PinballBetShow(s32 value)
{
    s32 n;

    for (n = 0; n < DIGITS; n++) {
        mbObjDispSet(digit[0][n], value >= 10 && n == value / 10);
        mbObjDispSet(digit[1][n], n == value % 10);
    }
}

void PinballBetKill(void)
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
