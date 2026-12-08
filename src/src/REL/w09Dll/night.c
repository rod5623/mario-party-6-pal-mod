/*
 * The night look: a darker, blue-tinted town under a night sky. No lit windows.
 *
 * The engine reloads the board when day turns to night and back, so every model is fresh then and nothing has to
 * be restored: day does nothing.
 *
 * Most of MP8's materials are unlit (their colour is the vertex colour buffer, vtxMode 5, or the material colour,
 * vtxMode 0), which no light reaches. Their colours are scaled in memory as each model is made (KoopaNightTint).
 * Lit materials, and with them the characters, follow the ambient colour and the two board lights
 * (KoopaNightAmbient, KoopaNightLights). A flat fog would have reached the menus too: nothing turns fog off before
 * the sprites are drawn.
 */
#include "koopa.h"

#define UNLIT_RED 0.45f         /* what is left of the unlit scenery's colours */
#define UNLIT_GREEN 0.52f
#define UNLIT_BLUE 0.82f
#define LIT_RED 0.55f           /* a little more for lit things, which the characters are among */
#define LIT_GREEN 0.62f
#define LIT_BLUE 0.92f
#define BOARD_LIGHTS 2          /* the map's, made in LightSet, and the engine's own, made right after it */
#define TINTED 'n'              /* in the model's magic: its colours are scaled (copies of it carry the mark) */

#define MODEL_SIZE 0x134        /* PAL HU3D_MODEL, which doesn't match hu3d.h (as w07Dll/pagoda.h) */
#define MODEL_HSF 0xC4
extern u8 *lbl_802DDAA8;        /* Hu3DData */

static void Scale(u8 *rgb)
{
    rgb[0] = rgb[0] * UNLIT_RED;
    rgb[1] = rgb[1] * UNLIT_GREEN;
    rgb[2] = rgb[2] * UNLIT_BLUE;
}

/* Call on each piece of scenery right after it is made. Nothing by day. */
void KoopaNightTint(MBOBJ obj)
{
    HSF_DATA *hsf;
    s32 i, j;

    if (!GwSystem.curTime) {
        return;
    }
    hsf = *(HSF_DATA **)(lbl_802DDAA8 + mbObjModelIDGet(obj) * MODEL_SIZE + MODEL_HSF);
    if (hsf->magic[7] == TINTED) {
        return;
    }
    hsf->magic[7] = TINTED;
    for (i = 0; i < hsf->materialNum; i++) {
        if (hsf->material[i].vtxMode == 0) {
            Scale(hsf->material[i].color);
        }
    }
    for (i = 0; i < hsf->colorNum; i++) {
        GXColor *colour = hsf->color[i].data;

        for (j = 0; j < hsf->color[i].count; j++) {
            Scale(&colour[j].r);        /* not the alpha */
        }
        DCStoreRange(colour, hsf->color[i].count * sizeof(GXColor));
    }
    GXInvalidateVtxCache();
}

void KoopaNightAmbient(void)
{
    Hu3DAmbColorSet(LIT_RED, LIT_GREEN, LIT_BLUE);
}

/* Once the board is set up: the engine makes its light after LightSet has returned */
void KoopaNightLights(void)
{
    s32 i;

    if (!GwSystem.curTime) {
        return;
    }
    for (i = 0; i < BOARD_LIGHTS; i++) {
        Hu3DGLightColorSet(i, 255 * LIT_RED, 255 * LIT_GREEN, 255 * LIT_BLUE, 255);
    }
}
