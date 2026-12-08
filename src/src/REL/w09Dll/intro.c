/*
 * The opening's explanation of the board ("Would you like to hear about this board?" -> Yes): MP8's records and
 * their order (.text 0x6760 and 0x73C0), told by MP6's guide. Records 73 / 74 are the solo and team wording;
 * 79 and 80, about pulling coins out, are never shown by MP8 either.
 */
#include "koopa.h"

#define WIDE_ZOOM 6000.0f
#define NEAR_ZOOM 2400.0f
#define MOVE_FRAMES 45

static HuVecF introRot = { -35.0f, 0.0f, 0.0f };

static void HostSay(s32 record)
{
    mbWinWait(mbWinCreate(WIN_TYPE, MES(record), mbGuideSpeakerNoGet()));
}

/* The centre hotel, the one by the start */
static void Look(float zoom)
{
    HuVecF pos;

    pos.x = hotelPos[0][0];
    pos.y = 150.0f;
    pos.z = hotelPos[0][1];
    mbCameraMovePos(&pos, &introRot, NULL, zoom, -1.0f, MOVE_FRAMES);
    mbCameraMoveWait();
}

void KoopaOpeningInst(void)
{
    static const u8 records[] = { 72, 73, 75, 76, 77, 78, 81 };
    s32 i;

    mbCameraStackPush();
    Look(WIDE_ZOOM);
    HostSay(71);
    Look(NEAR_ZOOM);
    for (i = 0; i < sizeof(records); i++) {
        HostSay(records[i] == 73 && GwSystem.tagF ? 74 : records[i]);
    }
    HostSay(82);
    HostSay(83);
    mbCameraStackPop(-1);
    mbCameraMoveWait();
}
