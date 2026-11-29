/*
 * The pinball parts that are always on the table: the flippers, the plunger, the cannon, the two spring pads under the
 * cannon spaces, the coin box and the shell. Each model's origin is the point it turns or stretches about
 * (tools/mpds/parts.py PIECES); the positions are MPDS's (the main board's null anchors and the parts' own) times 8.
 */
#include "pinball.h"

typedef struct {
    s32 file;
    HuVecF pos;
    float yaw;
    float radius;       /* culling: how far the model reaches from its origin */
} PART;

static const PART table[PARTS] = {
    { FILE_FLIPPER_L, { -891.2f, 3.2f, -121.6f }, -10.0f, 800.0f },     /* PART_FLIPPER_L */
    { FILE_FLIPPER_R, { 891.2f, 3.2f, -121.6f }, 10.0f, 800.0f },
    { FILE_FLIPPER_PIN, { 0.0f, 0.0f, 0.0f }, 0.0f, 1500.0f },
    { FILE_PLUNGER_HEAD, { 2389.6f, 147.2f, -1440.0f }, 0.0f, 400.0f },
    { FILE_PLUNGER_SPRING, { 2394.4f, 147.2f, 138.4f }, 0.0f, 2000.0f },
    { FILE_CANNON_WHEELS, { -820.0f, 24.8f, -4620.0f }, 0.0f, 500.0f },
    { FILE_CANNON_BARREL, { -820.0f, 124.0f, -4620.0f }, 0.0f, 500.0f },
    { FILE_PAD, { -1288.0f, 80.0f, -4832.0f }, 3.5f, 300.0f },          /* PART_PAD: under space 23 */
    { FILE_PAD, { -1024.0f, 80.0f, -5080.0f }, -4.2f, 300.0f },         /* under space 25 */
    { FILE_PAD_SPRING, { -1288.0f, 80.0f, -4832.0f }, 3.5f, 600.0f },   /* PART_PAD_SPRING */
    { FILE_PAD_SPRING, { -1024.0f, 80.0f, -5080.0f }, -4.2f, 600.0f },
    { FILE_COIN_BOX, { 816.0f, 0.0f, -5392.0f }, 0.0f, 400.0f },
    { FILE_SHELL, { -2160.0f, 320.0f, -3600.0f }, 0.0f, 300.0f },
};

#define PLUNGER_REACH 1440.0f       /* the spring's length with the plunger at rest ... */
#define SPRING_LENGTH 104.0f        /* ... and its model's */
#define PAD_SPRING_HEIGHT 51.2f

static MBOBJ part[PARTS] = { -1 };
static BOOL made;

MBOBJ PinballPart(s32 id)
{
    return part[id];
}

void PinballPartPos(s32 id, HuVecF *pos)
{
    *pos = table[id].pos;
}

/* The plunger drawn back by `pull` (towards the bottom of the table) */
void PinballPlungerSet(float pull)
{
    HuVecF pos = table[PART_PLUNGER_HEAD].pos;

    pos.z += pull;
    mbObjPosSetV(part[PART_PLUNGER_HEAD], &pos);
    mbObjScaleSet(part[PART_PLUNGER_SPRING], 1.0f, 1.0f, (PLUNGER_REACH - pull) / SPRING_LENGTH);
}

/* Pad 0 or 1 raised by `height` on its spring */
void PinballPadSet(s32 pad, float height)
{
    HuVecF pos = table[PART_PAD + pad].pos;
    MBOBJ spring = part[PART_PAD_SPRING + pad];

    pos.y += height;
    mbObjPosSetV(part[PART_PAD + pad], &pos);
    mbObjDispSet(spring, height > 1.0f);
    mbObjScaleSet(spring, 1.0f, height > 1.0f ? height / PAD_SPRING_HEIGHT : 1.0f, 1.0f);
}

void PinballPartsInit(void)
{
    s32 i;

    for (i = 0; i < PARTS; i++) {
        part[i] = PinballModel(table[i].file);
        mbObjPosSet(part[i], table[i].pos.x, table[i].pos.y, table[i].pos.z);
        mbObjRotSet(part[i], 0.0f, table[i].yaw, 0.0f);
        mbObjCullRadiusSet(part[i], table[i].radius);
    }
    made = TRUE;
    mbObjRotSet(part[PART_CANNON_BARREL], CANNON_REST_PITCH, 0.0f, 0.0f);
    PinballPlungerSet(0.0f);
    PinballPadSet(0, 0.0f);
    PinballPadSet(1, 0.0f);
}

void PinballPartsKill(void)
{
    s32 i;

    if (!made) {
        return;
    }
    made = FALSE;
    for (i = 0; i < PARTS; i++) {
        mbObjKill(part[i]);
    }
}
