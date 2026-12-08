# Mario Party 6 (PAL) gameplay mod

A set of gameplay changes for **Mario Party 6, European version (GP6P01)**, built on top of a
decomp-toolkit split of the game. The changes are applied by Python patch scripts to the
game's `main.dol`, its REL overlays, message files and board data.

**No game files are included.** You need your own copy of the PAL disc and must dump it
yourself (see below). The US version (GP6E01) is not supported by the patches.

## What it changes

- **Bowser and DK spaces:** new Bowser Bonus and Bowser Mini-Game outcomes, 50/50 DK
  split and new DK Bonus results.
- **Bonus Stars:** three Bonus Stars drawn at random from a larger pool, including the new
  Rigged Star. The Mini-game Star counts minigames won, not coins.
- **New boards:** Pagoda Peak (from Mario Party 7), Bowser's Pinball Machine (from Mario Party DS,
  with a new Snag Bag orb) and Koopa's Tycoon Town (from Mario Party 8, with its hotels and events; Koopa Darts not
  yet), on a second board select page.
- **Orbs:** a new Star Trap orb that steals a Star.
- **Minigames:** a new 4-player minigame (Close Call, written in C), Battle and Duel copies of
  existing games, shorter 1v3 time limits, adjusted odds, excluded games, and every minigame
  unlocked.
- **Faire Square:** a Wheel of Fortune, Double or Nothing, Star Shuffle bets, Luck Wheel
  rewards, and a Whomp toll that turns back the leader.
- **Castaway Bay:** a Wheel o' Fortune, a broom ride space, the spare change guy, and a
  bridge troll.
- **E. Gadd's Garage:** a wheel, reworked Calamity Launcher, Shuffle-o-tron and Orb
  Morpher, robots, and a Miracle space.
- **Sound:** new Luigi and Waluigi voice clips and a new win sound (recorded for this mod),
  slightly quieter sound effects and music, and new music for Close Call. See
  [src/docs/audio.md](src/docs/audio.md).
- Smaller tweaks, such as Round of Miracles odds, Boo's house by day and CPU landing.

Each script in [src/tools](src/tools) starts with a docstring describing its change.
[src/tools/README.md](src/tools/README.md) explains the order the scripts run in, and
[src/README.md](src/README.md) has per-patch notes. To write your own patches, start with
[src/docs/patching-guide.md](src/docs/patching-guide.md), which covers code caves, REL hooks,
message banks, data archives and the rules that keep patches from breaking each other.

## Repository layout

| Folder | Contents |
|---|---|
| `src/` | The decomp project: `configure.py`, `config/` (symbols and splits), `src/` and `include/` (C code, including the Close Call minigame), `tools/` (patch scripts and their assets). |
| `src/orig/GP6P01/` | **You add this:** the disc extracted with Dolphin. The build reads it. Not tracked. |
| `src/orig/GP7P01.iso`, `src/orig/pagoda_screens/` | **You add these for Pagoda Peak:** your Mario Party 7 disc and a board picture (Setup, step 5). Not tracked. |
| `root/` | **You add this:** the disc extracted with GameCube Rebuilder. The patches are copied in here and an ISO is rebuilt from it. Not tracked. |
| `src/orig/Mario Party DS (Europe) (En,Fr,De,Es,It) (Rev 1).nds` | **You add this for Bowser's Pinball Machine:** your Mario Party DS ROM (Setup, step 6). Not tracked. |
| `src/orig/mp8-extracted/DATA/` | **You add this for Koopa's Tycoon Town** (the 9th board; its build steps read it): a Dolphin extract of your Mario Party 8 PAL disc (RM8P01). Not tracked. |
| `src/orig/pinball/` | **You add this for Bowser's Pinball Machine:** two pictures and a music recording (Setup, step 6). Not tracked. |
| `src/orig/koopa/` | **You add this for Koopa's Tycoon Town:** three pictures and two car sounds (Setup, step 7). Not tracked. |
| `boards/` | Design notes and reference images for the board changes. |
| `plans/` | Design and research notes: bonus stars, orbs, minigame pools, Faire Square, the board and minigame ports. |
| `backups/` | Board scripts save copies of board files here before editing them. Not tracked. |

The scripts use these relative paths, so keep the folders side by side.

## Requirements

Everything you need to download. The tools in `src/tools/bin/` aren't tracked by git, so every
clone needs them. The scripts expect the exact file names shown.

**To build and play**

| What | Version | Where it goes | Get it from |
|---|---|---|---|
| Windows | 10 or 11 | — | The scripts call `.exe` tools |
| Your own Mario Party 6 **PAL** disc (GP6P01) | Retail | — | Dump it with a homebrew dumping tool on a Wii (e.g. CleanRip) or GameCube |
| Python | 3.11 or newer | on `PATH` | [python.org](https://www.python.org/downloads/) |
| Python packages (Pillow, requests, gclib) | see `requirements.txt` | — | `pip install -r requirements.txt` |
| decomp-toolkit | **v1.8.4** | `src/tools/bin/dtk-windows-x86_64.exe` | [GitHub release](https://github.com/encounter/decomp-toolkit/releases/tag/v1.8.4) |
| Ninja | **1.13.2** | `src/tools/bin/ninja.exe` | [GitHub release](https://github.com/ninja-build/ninja/releases/tag/v1.13.2) (`ninja-win.zip`) |
| VGAudio CLI | latest | `src/tools/bin/VGAudioCli.exe` | [GitHub releases](https://github.com/Thealexbarney/VGAudio/releases). Encodes music; the `closecall` and `pinball_identity` steps need it. |
| ffmpeg | any recent | on `PATH` | [ffmpeg.org](https://ffmpeg.org/download.html). Decodes the music of Bowser's Pinball Machine (`pinball_identity`) and the car sounds of Koopa's Tycoon Town (`koopa_car_sounds`). |
| Dolphin | any recent | anywhere | [dolphin-emu.org](https://dolphin-emu.org/). Extracts the disc and plays the result. |
| GameCube Rebuilder (GCR) | 1.1 | anywhere | romhacking.net. Exports `root/` (the ISO is rebuilt with `build_iso`). Needs .NET Framework 4.5.2 or newer (included in Windows 10 and 11). |

**Downloaded automatically.** The first `ninja` run fetches these into `src/build/`, so it needs
internet access:
- the Metrowerks GameCube compilers (`compilers` 20240706)
- sjiswrap 1.1.1
- binutils 2.42-1, which is fetched the first time a patch step needs the assembler

**For audio work (optional)**

| What | Where it goes | Use |
|---|---|---|
| [vgmstream](https://github.com/vgmstream/vgmstream/releases) CLI (Windows zip) | the whole zip in `src/tools/bin/vgmstream/` | Listen to the game's sounds: `tools/audio/msm_dump.py --wav` converts banks to WAV |
| An audio editor, e.g. [Audacity](https://www.audacityteam.org/) | anywhere | Record and edit replacement clips |
| VGAudio CLI (above) | `src/tools/bin/VGAudioCli.exe` | Encode new clips to DSP |

**For decompilation work (optional):** [objdiff](https://github.com/encounter/objdiff) to
compare decompiled functions with the original. `configure.py` writes its `objdiff.json`.

## Setup

1. **Dump your disc** to an ISO using a GameCube or Wii homebrew dumping tool, such as
   CleanRip.
2. **Extract it for the build.** In Dolphin, right-click the game, then choose
   *Properties > Filesystem*, right-click the disc and choose *Extract Entire Disc*. Extract
   into `src/orig/GP6P01/`, so that you get `src/orig/GP6P01/sys/main.dol` and
   `src/orig/GP6P01/files/...`.
3. **Extract it for playing.** Open the ISO in GameCube Rebuilder and export its root into
   `root/`, so that you get `root/&&systemdata/Start.dol`, `root/data/`, `root/dll/` and so on.
   Keep a copy of this clean `root/` somewhere else. You'll need it to undo the patches.
4. **Copy the ISO itself** to `src/orig/GP6P01.iso`. `build_iso` uses it as the base disc.
5. **For Pagoda Peak** (the new 7th party board, ported from Mario Party 7), the steps
   `pagoda_peak` and `pagoda_board` also need:
   - your own **Mario Party 7 PAL disc** (GP7P01), as `src/orig/GP7P01.iso` or a Dolphin extract
     in `src/orig/GP7P01/`;
   - a picture of the whole board for its board select art, saved as
     `src/orig/pagoda_screens/Pagoda_Peak_-_Mario_Party_7.png`. For example, use the Super Mario
     Wiki's 1575x2000 board image. See `src/tools/pagoda/select_art.py`.

   Without them the full run stops at `pagoda_peak`. To build without Pagoda Peak, leave out
   `clone_board`, `pagoda_peak` and `pagoda_board`, and also `party_pages`, because the board
   select can't load its page-2 pictures without `pagoda_board`.
6. **For Bowser's Pinball Machine** (the 8th party board, ported from Mario Party DS, still being tested), the steps
   `pinball_archive` to `pinball_snagbag` also need:
   - your own **Mario Party DS (Europe) ROM** in `src/orig/`, under the file name in the table above;
   - in `src/orig/pinball/`: `logo.png` (the DS board's name screen), `bowsers-pinball-track.m4a` (its music) and
     `snag-bag-sprite.png` (the Snag Bag item);
   - ffmpeg and VGAudio CLI (see Requirements).

   Without them the full run stops at the first `pinball_*` step that is missing something. The steps before it are
   applied, but the board's slot on page 2 of the board select is unfinished, so don't pick it. More in
   [src/docs/bowsers-pinball.md](src/docs/bowsers-pinball.md).
7. **For Koopa's Tycoon Town** (the 9th party board, ported from Mario Party 8), the steps `koopa_board` to
   `koopa_car_sounds` also need:
   - a Dolphin extract of your own **Mario Party 8 (Europe) disc** (RM8P01) in `src/orig/mp8-extracted/DATA/`
     (right-click the game > Properties > Filesystem > Extract Entire Disc). The WBFS image itself can't be read;
   - in `src/orig/koopa/`: `render.png` (a picture of the board, for the board select), `logo.png` (MP8's logo for
     the board), `card.png` (MP8's board card, for the pause logo and name card), `car_arrive.mp3` and
     `car_moving.mp3` (a car pulling up and a car on the move);
   - ffmpeg, VGAudio CLI and scipy (see Requirements and `requirements.txt`).

   Without them the full run stops at the first `koopa_*` step that is missing something. More in
   [src/docs/koopas-tycoon-town.md](src/docs/koopas-tycoon-town.md).

## Build and patch

From `src/`:

```powershell
python .\configure.py --version GP6P01 --dtk .\tools\bin\dtk-windows-x86_64.exe
.\tools\bin\ninja.exe
python .\tools\apply_all.py
```

`configure.py` and `ninja` split the game and build `src/build/GP6P01/`. The first build takes
a few minutes. At the end, ninja checks the output against the original hashes. **Expect it to
report `131 files OK` and `build/GP6P01/main.dol: FAILED`.** The rebuilt DOL is a known 32
bytes short (see [src/README.md](src/README.md)). Everything is still built, so carry on.

`apply_all.py` then applies every patch in the right order. Use `--list` to see the steps and
`--from NAME` to resume after a failure.

To apply only some of the changes, such as just the Bowser and DK spaces or just one board,
use `--only` with one of the tested bundles in
[src/tools/README.md](src/tools/README.md#choosing-which-patches-to-apply). That page also
lists which steps need which.

Then copy the outputs into `root/`. The table in
[src/tools/README.md](src/tools/README.md#deploying-to-the-game-folder) lists every file. In short:

| From `src/build/GP6P01/` | To `root/` |
|---|---|
| `main.dol` | `&&systemdata/Start.dol` |
| `files/dll/*.rel` | `dll/` |
| `files/data/*.bin` | `data/` |
| `files/mess/messdata*.bin` | `mess/` |
| `files/movie/*` | `movie/` |
| `files/sound/MP6_SND.msm`, `files/sound/MP6_Str.pdt` | `sound/` (sound effects, music) |

The board patches (Faire Square, Castaway Bay, E. Gadd's Garage) edit `root/data` directly.

## Play

Rebuild an ISO from `root/` and open it in Dolphin. Play in English: some patches change only
the English message file. From `src/`:

```powershell
python -m tools.scripts.build_iso
```

This reads your clean disc image from `src/orig/GP6P01.iso` (copy your dump there; it is not
tracked) and writes `src/build/GP6P01-mod.iso`. Every file in `root/` that differs from the disc
is replaced and every file the disc lacks is added, so keep stray files out of `root/`: the
script lists the new ones it adds. Use `--base` and `--out` for other paths.

GameCube Rebuilder can still rebuild `root/`, but it keeps only files that exist on the original
disc, so anything a patch adds as a new file would be lost.

## Status

This is a work in progress. Many patches are built but not yet tested in game, and the status
notes in [src/README.md](src/README.md) say which. The rebuilt unmodified DOL is not yet
byte-identical to the original. All 131 RELs match.

## Credits

- Built on the [Mario Party 6 decompilation](https://github.com/mariopartyrd/marioparty6)
  project template and [decomp-toolkit](https://github.com/encounter/decomp-toolkit).
- The Soluna orb model is from [MP6DX](https://github.com/furtabs/MP6DX) (MIT). See
  [src/tools/assets/NOTICE.md](src/tools/assets/NOTICE.md).
- The Luigi and Waluigi voice clips and the win sound were recorded by the mod's authors and
  friends.
- `src/tools/audio/musyxextract.py`, the MusyX sample extractor and packer, is by Nisto (pack mode
  with contributions from bobjrsenior), included with credit and locally modified.
- Audio tools used: [VGAudio](https://github.com/Thealexbarney/VGAudio) and
  [vgmstream](https://github.com/vgmstream/vgmstream).
