"""Board 13's car sounds: DK's and Bowser's cabs, the taxi and the Lucky drives (src/REL/w09Dll/carsound.c plays
them).

The user's two recordings (src/orig/koopa/) become MP6_Str.pdt tracks, because the sound-effect archive has almost no
bank left and a second stream plays over the music:
  * track 146, a car pulling up (car_arrive.mp3), played once;
  * track 147, a car on the move (car_moving.mp3), looped. The 2 s clip is joined end to start with a short crossfade
    and repeated to LOOP_SECONDS, so the stream's own loop comes round rarely.
Both are mono sound on both channels.

Needs ffmpeg on the PATH (it decodes the .mp3 files) and VGAudioCli.exe in tools/bin/ (as closecall).

Outputs: build/GP6P01/files/sound/MP6_Str.pdt; work files in build/GP6P01/koopa/. Run after koopa_identity (whose
track is the one before these). Idempotent.
Status: not yet tested in Dolphin.
"""
import array
import math
import shutil
import subprocess
import wave

from tools.audio import pdt
from tools.lib import board_identity
from tools.lib.paths import BUILD, KOOPA_CAR_ARRIVE, KOOPA_CAR_MOVING
from tools.patches import apply_closecall_patch as closecall

ARRIVE_TRACK, MOVE_TRACK = 146, 147     # koopa.h STREAM_CAR_ARRIVE, STREAM_CAR_MOVE
ARRIVE_VOLUME, MOVE_VOLUME = 120, 100   # of 127, over the board's music at 114
RATE = 32000                            # every track of the archive
LOOP_SECONDS = 16                       # longer than the longest drive
CROSSFADE = RATE * 80 // 1000
SILENCE = 1000                          # samples quieter than this at either end are the file's padding
PDT_OUT = BUILD / "files" / "sound" / "MP6_Str.pdt"
WORK = BUILD / "koopa"


def trim(samples):
    """`samples` without the near-silent start and end that MP3 coding adds."""
    loud = [i for i, s in enumerate(samples) if abs(s) >= SILENCE]
    if not loud:
        raise ValueError("the recording is silent")
    return samples[loud[0]:loud[-1] + 1]


def seamless(samples, overlap):
    """A loop of `samples`: its last `overlap` samples are crossfaded into its first, at equal power."""
    if len(samples) < 2 * overlap:
        raise ValueError("the recording is too short to loop")
    out = array.array("h", samples[:-overlap])
    tail = samples[-overlap:]
    for i in range(overlap):
        angle = 0.5 * math.pi * i / overlap
        mixed = samples[i] * math.sin(angle) + tail[i] * math.cos(angle)
        out[i] = max(-32768, min(32767, round(mixed)))
    return out


def repeated(loop, length):
    """`loop` often enough to reach `length` samples."""
    return loop * -(-length // len(loop))


def decode(path):
    """The recording as mono 16-bit samples at RATE."""
    if not path.exists():
        raise SystemExit(f"{path} is missing: the recording of the car sound")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg is not on the PATH (it decodes the car sounds)")
    raw = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(RATE),
                          "-f", "s16le", "-"], check=True, capture_output=True).stdout
    return array.array("h", raw)


def encode(samples, name, volume, loops):
    WORK.mkdir(parents=True, exist_ok=True)
    source, dsp = WORK / f"{name}.wav", WORK / f"{name}.dsp"
    with wave.open(str(source), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.tobytes())
    loop = ["-l", f"0-{len(samples)}"] if loops else []
    subprocess.run([str(closecall.vgaudio()), "-c", str(source), "-o", str(dsp), *loop],
                   check=True, stdout=subprocess.DEVNULL)
    blob = dsp.read_bytes()
    return pdt.track_from_dsp(blob, blob, volume=volume)


def add(number, track, what):
    if board_identity.add_track(PDT_OUT, number, track, what):
        print(f"sound/MP6_Str.pdt: track {number} = {what}")
    else:
        print(f"sound/MP6_Str.pdt: track {number} already holds {what}")


def main():
    arrive = trim(decode(KOOPA_CAR_ARRIVE))
    moving = repeated(seamless(trim(decode(KOOPA_CAR_MOVING)), CROSSFADE), LOOP_SECONDS * RATE)
    add(ARRIVE_TRACK, encode(arrive, "car_arrive", ARRIVE_VOLUME, False), "the car pulling up")
    add(MOVE_TRACK, encode(moving, "car_moving", MOVE_VOLUME, True), "the car on the move")


if __name__ == "__main__":
    main()
