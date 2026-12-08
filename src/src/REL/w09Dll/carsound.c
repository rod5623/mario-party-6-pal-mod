/*
 * The cars' sounds (DK's and Bowser's cabs, the taxi and the Lucky drives): one clip for a car pulling up, one for a
 * car on the move. Both are MP6_Str.pdt tracks (apply_koopa_car_sounds_patch.py), played on the jingles' stream
 * channel so the board's music carries on under them. The moving track loops until KoopaCarSoundStop.
 */
#include "koopa.h"

#define CAR_CHANNEL 2               /* HuAudJinglePlay's */
#define STOP_FRAMES 60              /* the longest to wait for the channel to come free */

/* HuAudSStreamChanPlay on a busy channel only starts the track later, from a process of its own: a looping one could
   then start after its car has stopped. So the channel is emptied first. */
static void Play(s16 track)
{
    s32 i;

    if (HuAudSStreamStatGet(CAR_CHANNEL) != MSM_STREAM_DONE) {
        HuAudSStreamStop(CAR_CHANNEL);
        for (i = 0; i < STOP_FRAMES && HuAudSStreamStatGet(CAR_CHANNEL) != MSM_STREAM_DONE; i++) {
            HuPrcVSleep();
        }
    }
    HuAudSStreamChanPlay(track, CAR_CHANNEL);
}

void KoopaCarArriveSound(void)
{
    Play(STREAM_CAR_ARRIVE);
}

void KoopaCarMoveSound(void)
{
    Play(STREAM_CAR_MOVE);
}

void KoopaCarSoundStop(s32 fadeMs)
{
    HuAudSStreamFadeOut(CAR_CHANNEL, fadeMs);
}
