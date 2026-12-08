# tools: how to build and patch

All commands are run from `src/` (the folder with `configure.py`).

**Prerequisites:**
- `tools/bin/` holds `dtk-windows-x86_64.exe` and `ninja.exe`, plus `VGAudioCli.exe` if you want
  the Close Call minigame.
- `build/GP6P01/` exists (run `configure.py` and ninja first).
- `../root/` holds your GCR extract of the game.

See the [top-level README](../../README.md). Writing your own patch? Read
[../docs/patching-guide.md](../docs/patching-guide.md) first.

## Quick start

```powershell
python .\tools\apply_all.py                 # apply every patch in the right order
python .\tools\apply_all.py --list          # show the order
```

Then copy the results into the game folder (see [Deploying](#deploying-to-the-game-folder)).

`apply_all.py` options:

| Option | What it does |
|---|---|
| `--list` | Print the steps in order and exit. |
| `--from NAME` | Start at step `NAME` (use this to resume after a failure). |
| `--only NAME ...` | Run just these steps, always in the table order, whatever order you type them in. |
| `--ninja` | First rebuild `build\GP6P01\main.dol` from the asm listings, then patch. The patches also edit those asm listings, so this is not a pristine DOL. |
| `--test-aids` | Also run `battle_always`, `duel_test_aid`, `closecall_always` and `koopa_coins` (testing helpers, off by default). |

A step is the script `patches/apply_<NAME>_patch.py`. If a step fails, the run stops and prints the
`--from` command to resume.

## Choosing which patches to apply

You don't have to apply everything. Pick a bundle below, or build your own set from the
dependency table, and pass it to `--only`. Start from a fresh build (see
[Starting over](#if-something-goes-wrong)): `--only` doesn't undo patches already applied.

### Bundles

Every command below was tested from a fresh build. Several bundles can be combined: list all
their steps in one `--only`.

| Bundle | Command | Also brings in |
|---|---|---|
| Bowser and DK spaces | `--only dk_split dk_bonus bowser_bonus bowser_bonus_fix bowser_minigame` | — |
| Bonus Stars (random draw, wins-based Mini-game Star) | `--only random_bonus minigame_wins` | — |
| Sound (voice clips, win sound, quieter SFX and music) | `--only music_volume sfx` | — |
| Small tweaks | `--only final_five_odds star_trap_orb dunk_bros miracle_odds minigame_odds unlock_all music_volume cpu_landing` | — (each one also works alone) |
| Minigames (Battle and Duel ports, Close Call, time limits, exclusions) | `--only mgtable_move mg_capacity whatgoesup_battle cpu_handicap battle_ports battle_thumbs daft_rafts_duel lift_leapers_duel closecall 1v3_time_limit minigame_exclusion` | — |
| Faire Square | `--only mgtable_move star_shuffle_bet whomp_rich double_or_nothing battle_thumbs wheel_of_fortune luck_wheel_rewards faire_square_dk_bowser_space` | Battle roulette thumbnails |
| Castaway Bay | `--only star_trap_orb mgtable_move battle_thumbs wheel_of_fortune luck_wheel_rewards castaway_wheel boo_day_orbs castaway_broom castaway_spare_change castaway_troll` | Star Trap orb, Faire Square Wheel of Fortune and Luck Wheel, Boo by day (all boards) |
| E. Gadd's Garage | `--only star_trap_orb mgtable_move battle_thumbs wheel_of_fortune luck_wheel_rewards castaway_wheel castaway_broom castaway_spare_change egadd_wheel egadd_calamity egadd_shuffle egadd_morpher egadd_robots egadd_miracle_space` | Star Trap orb, Faire Square wheels, Castaway wheel, broom and spare change guy |
| Rigged Star | the E. Gadd's Garage steps plus `random_bonus minigame_wins unlucky` | everything E. Gadd's Garage brings in |

The board bundles are long because of shared code. The Castaway Bay and E. Gadd's Garage
events reuse the Faire Square wheel's spin code. E. Gadd's code lives in DOL section 16, which
the Castaway spare change guy creates. The Rigged Star's code (step `unlucky`) lives in section 17, which the
Orb Morpher creates. `egadd_miracle_space` on its own needs nothing.

### Dependency table

- **Needs:** steps that must be in the same run. The script stops with an error if they're
  missing.
- **Needed in game:** steps the script doesn't check for, but without which part of the
  feature doesn't work.

Steps with nothing in either column can be applied on their own.

| Step | Needs | Needed in game | Notes |
|---|---|---|---|
| `dk_split` | — | — | DK space 50/50 Bonus/Mini-Game |
| `dk_bonus` | — | — | New DK Bonus faces. Independent of `dk_split`. |
| `bowser_bonus` | — | — | |
| `bowser_bonus_fix` | — | — | Replaces `bowser_bonus`'s outcomes. If you use both, it must run after it (the table order does this). |
| `random_bonus` | — | `minigame_wins` | Without it the Mini-game Star counts 0 wins for everyone. Copies its DOL, REL and messages into `root/` itself. |
| `minigame_wins` | — | `random_bonus` | Counts wins; only `random_bonus` uses the count. |
| `party_pages` | — | `clone_board`, `pagoda_board` | Board select pages (boards beyond six on page 2+). Rebuilds `mdpartydll` from its asm (runs ninja for that REL only), so it stays before `mgtable_move`. `clone_board` installs the REL; without `pagoda_board`'s `mdparty.bin` files the board select can't load its pictures. |
| `bowser_minigame` | — | — | Appends to the Bowser bank. Re-run it after re-running `bowser_bonus`/`bowser_bonus_fix`. |
| `final_five_odds`, `star_trap_orb`, `dunk_bros`, `miracle_odds`, `minigame_odds`, `unlock_all`, `music_volume`, `cpu_landing` | — | — | Independent tweaks |
| `sfx` | — | — | Rebuilds `sound/MP6_SND.msm` from the retail file: new voice clips in banks 000C/000E, other banks −2 dB. Takes about 2 minutes. See [../docs/audio.md](../docs/audio.md). |
| `mgtable_move` | — | — | Moves the minigame table into DOL section 20 (room for 164 entries) and adds section 15 for caves. Required by most later steps. A build from before section 20 existed is refused: start over. |
| `mg_capacity` | `mgtable_move` | — | Moves the overlay table into section 20 (256 slots) and makes the game safe with more than 100 table entries: `GWMgUnlockSet` bounds, the pause list (moved to section 20) and Free Play (lists moved to the end of its bss) hold 64 per category and skip extras, Free Play walks the whole table. Writes `files/dll/mgmfreedll.rel`. |
| `star_shuffle_bet` | `mgtable_move` | — | |
| `whomp_rich` | `mgtable_move` | — | |
| `double_or_nothing` | — | `star_shuffle_bet` | Its question is a message that `star_shuffle_bet` adds. Without it the space shows the wrong text. |
| `whatgoesup_battle` | `mgtable_move` | — | Table entry 82 |
| `cpu_handicap` | `mgtable_move` | — | |
| `battle_ports` | `whatgoesup_battle` | — | Entries 83–85. Entries must be added in order. |
| `battle_thumbs` | `mgtable_move` | `battle_ports` | Thumbnails for the added Battle games (table in section 20, `BATTLE_THUMBS`) |
| `daft_rafts_duel` | `battle_ports` | — | Entry 86 |
| `lift_leapers_duel` | `daft_rafts_duel` | — | Entry 87 |
| `closecall` | `lift_leapers_duel` | — | Entry 88. Needs `tools/bin/VGAudioCli.exe` for its music. |
| `1v3_time_limit` | — | — | |
| `minigame_exclusion` | `mgtable_move` | — | Excludes the games in `excluded_minigames.txt`. Run with the ports so they can be excluded too. |
| `wheel_of_fortune` | `mgtable_move`, `battle_thumbs` | — | Its icon goes after the thumbnails in `board*.bin` |
| `luck_wheel_rewards` | `wheel_of_fortune` | — | |
| `faire_square_dk_bowser_space` | — | — | Board file only |
| `castaway_wheel` | `luck_wheel_rewards`, `star_trap_orb` | — | Its model goes after the Star Trap orb's in `capsule.bin` |
| `boo_day_orbs` | `luck_wheel_rewards` | — | Uses the Luck Wheel's orb routine. Applies to every board with a Boo house. |
| `castaway_broom` | `castaway_wheel` | — | `boo_day_orbs` is optional |
| `castaway_spare_change` | `castaway_broom` | — | Adds DOL section 16 |
| `castaway_troll` | `castaway_spare_change` | — | |
| `egadd_wheel` | `castaway_spare_change` | — | Reuses the Castaway wheel's code. `castaway_troll` is optional. |
| `egadd_calamity` | `egadd_wheel` | — | |
| `egadd_shuffle` | `egadd_wheel` | — | |
| `egadd_morpher` | `egadd_wheel` | `egadd_calamity`, `egadd_shuffle` | Reuses message records those two make unreachable. Without them some vanilla messages show the Morpher's text. Adds DOL section 17. |
| `egadd_robots` | `egadd_morpher` | — | |
| `egadd_miracle_space` | — | — | Board file only |
| `unlucky` | `egadd_morpher` | `random_bonus` | `random_bonus` resets the counter and awards the Rigged Star. Without it the counter does nothing. |
| `pagoda_peak` | `clone_board`, `closecall`, `castaway_wheel` | `party_pages`, `pagoda_board` | Track 111 follows Close Call's 110; logo file 189 follows the Castaway wheel icons. Reads MP7 from `src/orig/GP7P01/` or `GP7P01.iso` (needs `gclib`). |
| `pagoda_board` | `pagoda_peak`, `party_pages` | — | Section 19 must follow section 18. The data dir table goes to section 20 (384 slots; later steps append from dir 262). Copy `files/data/w07.bin` to `root/data/` with the DOL: the game panics at start-up if a listed data dir is missing. Reads MP7 like `pagoda_peak`. Builds the C board REL (`src/REL/w07Dll/`, `tools/pagoda/build_pagoda_rel.py`; needs `build/GP6P01/main.elf` and the Close Call toolchain, no ninja) over `clone_board`'s `w07dll.rel`, and appends MP7's four motions to the 11 `<char>mot.bin` (files 126-129). Adds message bank 0x4B after the vanilla 75. Its orb list is `capsule.bin` entry 87, after `castaway_wheel`'s 86. Hooks `mdpresultdll` after `clone_board` wrote it. Writes `mdparty.bin` through `tools/lib/board_select_files.py`, for all extra boards (page 2 of the board select: Pagoda Peak's icon, half-disc, banner bank, the empty-slot icon) from a board render the user puts in `src/orig/pagoda_screens/` (see `tools/pagoda/select_art.py`), and bank 2 record 15 (its description). |
| `pinball_board` | `pagoda_board` | — | Board 12 (Bowser's Pinball Machine) on page 2 slot 1: the select description (bank 2 record 16) and `mdparty.bin` for all boards. Its overlay (`0x79`), sound group, REL copy and table rows come from the registry row (`tools/lib/extra_boards.py`) through `clone_board`, `pagoda_peak` and `pagoda_board`; `party_pages`' `EXTRA_BOARDS` row makes it reachable, so run `apply_all.py --from party_pages` after adding a board. Art from the converted model's preview (`build/mpds/bmap_05_LZ/entry_20/model_preview_90.png`; without it, Pagoda Peak's pictures). Run the other `pinball_*` steps too: without them the slot is unfinished (see `pinball_identity`). |
| `clone_board` | `egadd_morpher`, `mg_capacity` | — | Section 18 must follow section 17. Also adds section 21 (text slot 5, `0x803031A0`; the boards' sound group lookup, results label lookup and board tables, written by this step, `pagoda_board` and `pagoda_peak`; `mgtable_move`'s section 20 must exist). Board numbers and per-board numbers come from `tools/lib/extra_boards.py`. Re-points overlay 0x70 in `mg_capacity`'s moved overlay table. Hooks `random_bonus`'s `mdpresultdll` and `party_pages`'s `mdpartydll` when they exist, else the originals. Board select page 2 (`party_pages`) reaches it; `pagoda_board` replaces its REL. |
| `mp7_minigames` | `mg_capacity`, `closecall`, `pagoda_board`, `battle_thumbs` | — | Mario Party 7 minigames running their own code, translated by `tools/mp7port` (one entry per game in `games.py`). Reads MP7 like `pagoda_peak`. Writes new files `files/dll/m7xxdll.rel`, `files/data/m7xx.bin`, `files/movie/m7xx.thp` (copy them with the rest; `build_iso` keeps new files) and rewrites the 11 `<char>.bin` (MP7 motions as files 220+), `instpic.bin`, `MP6_Str.pdt` (tracks 112+) and banks 5 and 65. Battle games also get a row in `battle_thumbs`' table and a thumbnail appended to the 6 `board*.bin`. Games with a `sound_group` get MP7's sound group copied into `MP6_SND.msm` (rebuilt from `sfx`'s output each run, which `sfx` must precede) and loaded for their overlay. **Also installs the Mario Party 5 games** (`tools/mp5port`, after MP7's: entry 105+, overlay 147+, dir 278+, track 127+), so it reads the MP5 PAL disc too (`src/orig/Mario Party 5 (Europe) (En,Fr,De,Es,It).iso` or a `src/orig/GP5P01/` extract). New files `m5xxdll.rel`, `m5xx.bin`, `m5xx.thp`. MP5's tools (`dry_run`, `sbs`, `make_calls`, `survey`) are in `tools/mp5port/`; the batch reference is `docs/porting-minigames-mp5.md`. |
| `pinball_archive` | `pinball_board`, `mp7_minigames` | — | Board 12's own archive and C board REL. Its data dir is the first free one after the minigame ports' (302 with the full batches), so it runs after them; `mp7_minigames` re-run accepts the row as the table's end, but a batch that grew would overwrite it (use `--from`). New file `files/data/w08.bin`: copy it to `root/data/` with the DOL (the game panics at start-up without it). Builds `src/REL/w08Dll/` over `clone_board`'s `w08dll.rel` (needs `build/GP6P01/main.elf` and the Close Call toolchain, no ninja). Reads the MPDS ROM (`tools.lib.paths.MPDS_ROM`). |
| `pinball_friend` | `pinball_archive` | — | Board 12's special spaces: hooks that keep its flagged DK/Bowser space Bowser by day (section 19, so after `pagoda_board`), and its Friend spaces: an amber two-figure picture in `bmasu.bin` (copy `files/data/bmasu.bin` to `root/data/`), a draw hook in DOL section 21, and message bank 0x4C. The event and the Friend/Duel day-night swap are in `pinball_archive`'s REL. |
| `pinball_identity` | `pagoda_peak`, `pagoda_board`, `mp7_minigames` | — | Board 12's logo, name card, welcome line, results label, orb list and music. The table rows that point at them are written by `pagoda_peak` and `pagoda_board` from the registry, so without this step board 12 points at entries that don't exist. Needs the full port batches (track 144 and `board*.bin` file 192 follow theirs). Reads `src/orig/pinball/` (`logo.png`, `bowsers-pinball-track.m4a`) and needs ffmpeg on the PATH and `VGAudioCli.exe`. Copy `files/data/capsule.bin`, `board*.bin`, `mdpresult.bin`, `files/mess/messdata*.bin` and `files/sound/MP6_Str.pdt` with the DOL. |
| `pinball_snagbag` | `pinball_identity`, `pinball_friend` | - | The Snag Bag orb. Its event is in `pinball_archive`'s REL and its text in `pinball_friend`'s bank. Reads `src/orig/pinball/snag-bag-sprite.png`. Copy the DOL, `files/data/capsule.bin`, `files/dll/w08dll.rel` and `files/mess/messdata*.bin`. |
| `koopa_board` | `pagoda_board`, `party_pages` | `koopa_archive` | Board 13 (Koopa's Tycoon Town) on page 2 slot 2: the select description (bank 2 record 17) and `mdparty.bin` for all boards, with art from the user's render and MP8 logo (`src/orig/koopa/`, `tools/koopa/`). Its overlay (`0xF0`, an empty slot), sound group, REL copy and table rows come from the registry row through `clone_board`, `pagoda_peak` and `pagoda_board`. |
| `koopa_archive` | `koopa_board`, `pinball_archive`, `pinball_friend` | - | Board 13's archives `files/data/w09.bin` (read at board setup) and `w09p.bin` (read in play), MP8 models with textures compressed to CMPR by `lib/hsf_textures.py` (copy both to `root/data/` with the DOL, which panics at start-up without them), MP8's board text as message bank 0x4D (after `pinball_friend`'s 0x4C) and the C board REL (`src/REL/w09Dll/`, with the taxi drives' waypoints from MP8's `w05dll`) over `clone_board`'s `w09dll.rel`. Data dirs after board 12's. `w09p.bin` also carries MP6's DK (`donkey.bin`, `donkeymot.bin`) and Bowser (`capsulechar1.bin`) for the cab scenes. Reads the MP8 extract; needs `build/GP6P01/main.elf` and the Close Call toolchain (no ninja). |
| `koopa_hooks` | `clone_board`, `mgtable_move`, `pinball_friend` | — | Board 13's DOL hooks: adds section 22 in text slot 6 (the last, `0x803039A0`-`0x80303AA0`) and raises the arena clamp; the DK / Bowser landing goes to the hook word `koopa_archive`'s REL sets (`dkbowser.c`), so board 13 runs MP8's DK and Bowser in place of MP6's. Also the Lucky spaces' picture (`bmasu.bin` cell 11, over `pinball_friend`'s file, with a draw hook on the word the same REL sets). Copy the DOL and `files/data/bmasu.bin`. |
| `koopa_identity` | `koopa_board`, `pagoda_peak`, `pagoda_board`, `mp7_minigames`, `pinball_identity` | `pinball_snagbag` (capsule entry 90) | Board 13's pause logo / name card, welcome line, results label, orb list and music. Needs the user's pictures in `src/orig/koopa/`, the MP8 extract (its theme) and `VGAudioCli.exe`. |
| `koopa_car_sounds` | `koopa_identity` | — | The two car sounds of board 13 (a car pulling up, a car on the move) as `MP6_Str.pdt` tracks 146 and 147, which `koopa_archive`'s REL plays. Needs the user's recordings in `src/orig/koopa/`, `ffmpeg` and `VGAudioCli.exe`. |
| `orb_path_guard` | `pinball_friend` | — | All boards: a depth limit for the CPU's orb-throw path searches, which loop forever when the spaces within 5 steps hold a loop (board 12's spaces 2-11). Caves in section 19 after `pinball_friend`'s. Copy the DOL. |

"Needs" is transitive. For example, `closecall` needs `lift_leapers_duel`, which needs
`daft_rafts_duel`, and so on back to `mgtable_move`. Add the whole chain.

## Order and why

`--only` and the full run both use the order of `STEPS` in `apply_all.py`:

| Group | Steps | Why here |
|---|---|---|
| A. Message-bank owners | `dk_split`, `dk_bonus`, `bowser_bonus`, `bowser_bonus_fix`, `random_bonus`, `minigame_wins`, `party_pages` | Each writes only its own message bank, so they don't overwrite each other. `random_bonus`, `minigame_wins` and `party_pages` (which writes no messages: it rebuilds `mdpartydll`) run ninja, so they must come before any patch that edits only the binary DOL. |
| B. Chained message patches | `bowser_minigame`, `final_five_odds`, `star_trap_orb` | They build on the current message files. `bowser_minigame` appends to the Bowser bank, so it comes after `bowser_bonus` and `bowser_bonus_fix`. |
| C. Independent tweaks | `dunk_bros`, `miracle_odds`, `minigame_odds`, `unlock_all`, `music_volume`, `sfx`, `cpu_landing` | No ordering between them. `dunk_bros` edits the minigame table, so it comes before `mgtable_move`. `sfx` writes only `sound/MP6_SND.msm`. |
| D. Table move | `mgtable_move` | Relocates the minigame table. It edits only the binary DOL, so **nothing may rebuild the DOL with ninja after it**. |
| E. Needs the moved table | `star_shuffle_bet`, `whomp_rich`, `double_or_nothing`, `whatgoesup_battle`, `cpu_handicap`, `battle_ports`, `battle_thumbs`, `daft_rafts_duel`, `lift_leapers_duel`, `closecall`, `1v3_time_limit`, `minigame_exclusion`, `wheel_of_fortune`, `luck_wheel_rewards` | Their caves or table entries live in the relocated table's section. Inside the group, the order follows the dependency table above. |
| F. Board files | the rows below | Edit `root/data` directly as well as `build/`. Backups of board files go to `backups/`. |

Group F, step by step:

| Step | Board | What it touches |
|---|---|---|
| `faire_square_dk_bowser_space` | Faire Square | `root/data/w03*.bin` space kinds only |
| `castaway_wheel` | Castaway Bay | DOL caves after the Luck Wheel's; hooks `w05Dll.rel`; message bank 0x33 records 51–58; `capsule.bin` model; `board*.bin` icons; flag on space 20 in `root/data/w05*.bin` |
| `boo_day_orbs` | all Boo houses | DOL caves `0x80231100`–`0x80231860`, hook `0x801B1734`, bank 0x3B records 18–24. No board file. |
| `castaway_broom` | Castaway Bay | DOL caves `0x80231860`–`0x802326F0`; hooks `w05Dll.rel` .text 0x21BC and 0x1D18; space 26 and files 46–47 in `root/data/w05*.bin` |
| `castaway_spare_change` | Castaway Bay | Adds DOL section 16 (`0x802F7DA0`–`0x802F8DA0`) and raises the arena clamp; re-points `w05Dll.rel` .text 0x2300 (calls the wheel's cave first) and 0x1C2C; bank 0x33 records 60–68; new space 100 and card file 48 |
| `castaway_troll` | Castaway Bay | Section 16 after the spare change guy; chains the broom landing and spare change init caves; space 39, file 49; bank 0x33 records 69–72 |
| `egadd_wheel` | E. Gadd's Garage | Section 16 `0x802F87C0`–`0x802F8D70`; reuses the Castaway wheel's spin and random-orb caves; hooks `w02Dll.rel` .text 0x3A0C and 0x1B44; bank 0x30 records 27–33; flag on space 7 |
| `egadd_calamity` | E. Gadd's Garage | Calamity Launcher prices and CPU choice in `w02Dll.rel`; 12-byte cave at `0x802F8D70`; rewords bank 0x30 record 20 |
| `egadd_shuffle` | E. Gadd's Garage | Shuffle-o-tron works with 0 orbs and gives n+1 orbs below 3 (`w02Dll.rel` .text 0xB168, 0xB2AC); leaf at `0x802F8D80` |
| `egadd_morpher` | E. Gadd's Garage | Adds DOL section 17 (`0x802F8DA0`–`0x802F9DA0`) and raises the arena clamp; Orb Morpher payout (.text 0xB4F4); rewrites bank 0x30 records 8, 9, 10, 22 |
| `egadd_robots` | E. Gadd's Garage | Two robot cards (file 58) and the spare change event on new nodes 114/115; re-points the wheel's hooks to caves in section 17 (`0x802F8FA0`–`0x802F94A0`); bank 0x30 records 34–42 |
| `egadd_miracle_space` | E. Gadd's Garage | Space 27 becomes a Miracle space in `root/data/w02*.bin` |
| `unlucky` | all | Rigged Star counter in section 17 (`0x802F9A00`); hooks the coin and Star setters and the pass-over orb handler call |
| `clone_board` | new board 11 (copy of Snowflake Lake) | Adds DOL section 18 in text slot 2 (`0x802F9DA0`–`0x802FA1A0`) and section 21 in text slot 5 (`0x803031A0`–`0x803039A0`) and raises the arena clamp; hooks 9 DOL board-number reads (boards 11 and up read as 3), overlay slot 0x70 and the sound-group lookup (section 21); writes `files/dll/w07dll.rel`, `mdpartydll.rel`, `mdpresultdll.rel` (see `docs/board-tables.md`) |
| `pagoda_peak` | board 11 | MP7 Pagoda Peak's music (`MP6_Str.pdt` track 111), logo (`board*.bin` file 189: pause logo and name card) and welcome text (bank 0x2C record 19); moves the board music, pause logo, name card and welcome tables into section 21 (`0x80303420`–`0x803037F0`, sized for board numbers up to 31, one entry per registry board) and re-points their 20 references |
| `pagoda_board` | board 11 | Adds DOL section 19 in text slot 3 (`0x802FA1A0`–`0x802FB1A0`) and raises the arena clamp; moves the data dir table there (`0x802FA1C0`–`0x802FA9F8`) with dir 261 = `data/w07.bin` and re-points its 3 references; re-points 7 base-register reads of it in `data.c`; writes `files/data/w07.bin` (Pagoda Peak's 47 files: spaces, layer 1, map, Snowflake Lake's shopkeeper, the event models, the Cannon orb's cannon) and message bank 0x4B (MP7 Pagoda Peak's 57 records); board 11's own orb list (`capsule.bin` entry 87, Snowflake Lake's without the Snack orb; orb list table moved to section 19, its alias removed) and results label (bank 6 of `mdpresult.bin` files 89–93, a lookup in section 21 called from `mdpresultdll`'s `HuSprBankSet` call, one case per registry board); the Cannon orb as orb id 8 (orb data and event rows, `capsule.bin` entry 88, bank 0x4B records 57–58, exec/kill stubs through hook words the board REL sets); CPU orb table moved to section 19 with the Cannon's row (MP7's) and its switch case through a third hook; the C board REL built from `src/REL/w07Dll/` as `files/dll/w07dll.rel`; MP7's fanning and chest motions as files 126–129 of the 11 `<char>mot.bin` |
| `pinball_board` | board 12 | Select description (bank 2 record 16, English) and `mdparty.bin` (files 258-260: icon, half-discs; banner bank on slot 1's files `0x37`-`0x3B`) |
| `pinball_archive` | board 12 | `files/data/w08.bin` (converted MPDS spaces and board model, Snowflake Lake's shopkeeper, the view-board mesh, the Wheel of Wonder's light and coin, the spinner's arch and reel faces, the wager box and digits, the pinball parts and the events' pieces and drawn art), its data dir (path string in section 21 at `0x80303940`, a row in the moved data dir table) and the C board REL `files/dll/w08dll.rel` (shops, the Star moving among six spots, Friend spaces by day and Duel by night, and the flipper, cannon, plunger, Star Zone, Zero Flame, Wheel of Wonder and spinner events) |
| `pinball_friend` | board 12 | `bmasu.bin` file 0 cell 10 (the Friend space picture), `MasuDraw` hook at `0x80175360` with its word and cave at `0x803037F0`-`0x80303820` (section 21), the always-Bowser hooks at `0x80175380` and `0x80176AEC` with their word and caves at `0x802FA300`-`0x802FA380` (section 19), message bank 0x4C (partner choice, payout and the events' text, English in all files) |
| `pinball_identity` | board 12 | `board*.bin` file 192 (logo), bank 0x2C record 20, bank 7 of `mdpresult.bin` files 89-93, `capsule.bin` entry 89 (orb list), `MP6_Str.pdt` track 144 |
| `pinball_snagbag` | board 12 | Orb 9's data and event rows; hook words and stubs at `0x802FA200`-`0x802FA2C0` (section 19); calls at `0x801BFF84`, `0x801C9D04`, `0x801CA068`; `capsule.bin` entry 89 (board 12's orb list) and 90 (the bag model) |
| `koopa_board` | board 13 | Select description (bank 2 record 17, English) and `mdparty.bin` files 261-263 (art from `src/orig/koopa/`; a 320-wide banner bank on slot 2's files `0x3C`-`0x40`) |
| `koopa_archive` | board 13 | `files/data/w09.bin` (converted MP8 spaces, the map and what else is read at setup) and `w09p.bin` (hotels and what else is read in play), their data dirs (path strings in section 21 at `0x80303960` and `0x80303970`), message bank 0x4D (MP8 bank 24) and the C board REL `files/dll/w09dll.rel` (shops, investing in the hotels and their owners, levels and Stars, no Star space, a heap report) |
| `koopa_hooks` | board 13 | Section 22 (text slot 6, `0x803039A0`-`0x80303AA0`): the landing hook word at `0x803039A0` and its cave; `mbev_MasuStop`'s DK / Bowser case at `0x80176AE0`; the Lucky hook word at `0x803039D0` and its cave, on `MasuDraw`'s `0x80175364`; `bmasu.bin` atlas cell 11; `test_aids/koopa_coins`'s word at `0x80303A90`. The rest of the section is free |
| `koopa_identity` | board 13 (confirmed in Dolphin 2026-11-30) | `board*.bin` file 193 (logo), bank 0x2C record 21, bank 8 of `mdpresult.bin` files 89-93, `capsule.bin` entry 91 (orb list), `MP6_Str.pdt` track 145 |
| `koopa_car_sounds` | board 13 | `MP6_Str.pdt` tracks 146 and 147 |
| `orb_path_guard` | all | Entry hooks of `CapSelectMasuComListGet` (`0x801C7120`) and `CapSelectMasuComListGetRev` (`0x801C7474`) with depth caves at `0x802FA380`-`0x802FA3C0` (section 19); `CapSelectMasuCom`'s target-not-found branch at `0x801C6084` |

Each script's docstring has the full details.

If you add a script, follow the checklist in
[../docs/patching-guide.md](../docs/patching-guide.md#10-adding-a-new-patch). Put it in the
right group of `STEPS` in `apply_all.py`, add a row to the dependency table above, and check it
doesn't overwrite another patch's output.

## Running one patch on its own

You can run a single script (`python -m tools.patches.apply_dk_bonus_patch`), and it is safe to
repeat. Know these first:

- **Run it after the steps it needs** (see the dependency table).
- **Don't re-run an early step alone after later ones have run.** Several patches rebuild a
  shared file and drop what later steps appended. For example, `wheel_of_fortune` resets
  `board*.bin` to its own icon and deletes the Castaway wheel's icons. Use
  `apply_all.py --from <step>` instead.
- **Message banks:** re-running `bowser_bonus` or `bowser_bonus_fix` resets the Bowser bank,
  which removes `bowser_minigame`'s text. Re-run `bowser_minigame` afterwards.
- **Never run ninja after `mgtable_move`.** Ninja rebuilds `main.dol` from the asm and drops
  every binary-only patch. If you must rebuild, start over.
- **`random_bonus`, `minigame_wins` and `party_pages` run ninja.** Don't run them alone after group D or later.
  Run `apply_all.py` (or your `--only` set) from the start.
- **Asm-split RELs:** edits to `mdpresultdll`, `resultDll` and `mdpartydll` listings aren't picked up by plain
  ninja. `lib/rebuild_mdpresult.py` assembles them, fetching binutils on first use.

## Deploying to the game folder

`apply_all.py` writes to `build\GP6P01\`. The board steps also write `root\data`, and
`random_bonus` copies its own files into `root`. Copy the rest yourself (paths from the
repository root):

| From | To |
|---|---|
| `src\build\GP6P01\main.dol` | `root\&&systemdata\Start.dol` |
| `src\build\GP6P01\files\dll\*.rel` | `root\dll\` |
| `src\build\GP6P01\files\data\*.bin` | `root\data\` (including the new `w07.bin`, `w08.bin`, `w09.bin`, `w09p.bin`: the DOL panics without them) |
| `src\build\GP6P01\files\mess\messdata*.bin` | `root\mess\` |
| `src\build\GP6P01\files\movie\*` | `root\movie\` (replaces existing files only, e.g. `dummy`) |
| `src\build\GP6P01\files\sound\MP6_Str.pdt` | `root\sound\` (music, with Close Call's track) |
| `src\build\GP6P01\files\sound\MP6_SND.msm` | `root\sound\` (sound effects, from `sfx`) |

Copy only files that exist: a subset run produces fewer files. Always copy the DOL and all
RELs together, because the patched overlays need the relocated table in the new DOL. Back up
`root` first (for example to a `root-backup` folder next to it).

Then build the ISO from `src/`: `python -m tools.scripts.build_iso` (writes
`src\build\GP6P01-mod.iso`). None of the game behaviour is verified by the scripts; test in Dolphin.

## What is in this folder

`tools` is a Python package. Everything is run from `src/`, either through `apply_all.py` or as
a module: `python -m tools.<folder>.<module>`. Imports are absolute (`from tools.lib.dol import
dol_offset`), so a script can't be run by its file path.

| Folder | Contents |
|---|---|
| `apply_all.py` | Runs the patches in order (see above). |
| `patches/` | One `apply_<step>_patch.py` per step. `patches/test_aids/` holds `battle_always`, `duel_test_aid`, `closecall_always` and `koopa_coins`, which only run with `--test-aids`. |
| `lib/` | Shared code the patches build on. See the table below. |
| `audio/` | Sound tools: `musyxextract.py` (by Nisto, included with credit), `patch_msm_bank.py` and `scale_msm_volume.py` (used by `sfx`), `msm_dump.py` (dump sound banks to DSP/WAV: `python -m tools.audio.msm_dump --bank 000C --wav`), `pdt.py` (append music to `MP6_Str.pdt`), `thp.py` (write THP movies). |
| `mpds/` | Converters and drawn art for Bowser's Pinball Machine, from Mario Party DS (`docs/bowsers-pinball.md`). |
| `koopa/` | Converters and drawn art for Koopa's Tycoon Town, from Mario Party 8 (`docs/koopas-tycoon-town.md`; reader `lib/mp8.py`). |
| `closecall/` | Builds the Close Call REL from C without ninja: `build_closecall_rel.py`, `closecall_assets.py`, and `p01_names.py`, which ports US symbol names onto P01 addresses (`build/GP6P01/include/p01_names.h`) and lists the P01 data directory numbers (`P01_DATA_*`). The US `DATA_*` values are wrong for Europe. |
| `scripts/` | Stand-alone helpers: `masu_dump.py` (dump a board's space table: `python -m tools.scripts.masu_dump w03`), `make_castaway_wheel_icons.py`, `board_tables_dump.py` (print the board-set tables and check them against vanilla), `build_iso.py` (rebuilds the ISO from `root/` with gclib, replacing GCR, and keeps new files: `python -m tools.scripts.build_iso`, base `src/orig/GP6P01.iso`, output `src/build/GP6P01-mod.iso`), `mp7_rel_coverage.py` (matches an MP7 REL's main.dol calls to MP6 functions: `python -m tools.scripts.mp7_rel_coverage w02dll`) and `mp7_rel_dis.py` (disassembles an MP7 REL function with those calls named: `python -m tools.scripts.mp7_rel_dis w02dll 0x100c4`; `--high 0x14` finds message ids) and `mp7_data_map.py` (suggests the MP6 address of an MP7 data address from the engine code that uses it: `python -m tools.scripts.mp7_data_map 0x802adaf0`), `mpds_dump.py` and `mpds_model.py` (look inside the Mario Party DS ROM and preview its models), `hsf_preview.py` (render an HSF file), `msm_match.py` (compares another game's sound ids with MP6's by sample), `mp8_dump.py` and `mp8_rel_dis.py` (look inside the Mario Party 8 extract and disassemble its board RELs; see `docs/koopas-tycoon-town.md`) and `gx_replay.py` (runs a GX SDK function from the MP5 DOL and from MP6's in Unicorn and compares the FIFO writes and GX state: `python -m tools.scripts.gx_replay`; needs `pip install unicorn`). |
| `assets/` | Art, models, music and the replacement sound clips (`assets/sfx/<bank>/*.dsp`) used by the patches. See `assets/NOTICE.md`. |
| `bin/` | Put `ninja.exe`, `dtk-windows-x86_64.exe` and `VGAudioCli.exe` here, plus `vgmstream/` for audio work. Not tracked. |
| `excluded_minigames.txt` | The list read by `minigame_exclusion`. |
| `project.py`, `download_tool.py`, `ninja_syntax.py`, `decompctx.py`, `transform_dep.py`, `upload_progress.py` | Decomp project build tooling from the upstream template. Used by `configure.py`, not by the patches. |

`lib/` modules:

| Module | What it has |
|---|---|
| `paths.py` | Every shared path: `ROOT` (= `src/`), `BUILD`, `DOL`, `ORIG`, the message, REL and data folders, `GAME_DATA` (`root/data`), `BACKUPS`, `ASSETS`, `BIN`. |
| `dol.py` | `dol_offset`, `encode_branch`, `replace_bytes`, `write_cave`, and the asm-listing edits (`patch_asm_instruction`, `patch_asm_word`, `patch_word_table`). |
| `ppc.py` | The `Asm` assembler, the `i_*` instruction encoders and opcodes, `prologue`/`epilogue`. |
| `rel.py` | REL relocations: `walk_relocs`, `import_blocks`, `add_calls`, `retarget_call`, `check_words`, `text_base`. |
| `messages.py` | Message files: `encode`, `record`, `write_bank` (own a bank), `edit_bank` / `append_records` (append to a shared bank). |
| `game.py` | Game function and global addresses shared by several patches (`FN_*`, `GW_PLAYER`, `GW_SYSTEM`). |
| `minigames.py` | MgDataTbl layout (`OLD_BASE`, `NEW_BASE`, `ENTRY_SIZE`, `SECTION_SLOT`) and `emit_type_check`. |
| `boards.py` | Board space tables: `lz_decode`, `load_spaces`, `replace_file0`, `flag_offset`, `kind_offset`. |
| `mp7.py` | `read(path)`: a file from the user's Mario Party 7 disc (`src/orig/GP7P01/` if extracted, else `GP7P01.iso` via `gclib`). |
| `board_tables.py` | Where the game hard-codes its board set (`TABLES`, `SITES`, `read_table`, `read_site`); see `docs/board-tables.md`. |
| `extra_boards.py` | The registry of boards 11 and up and the numbers each owns. |
| `board_select_files.py` | The one writer of the board select's `mdparty.bin`, for all extra boards. |
| `mpds.py` | The Mario Party DS ROM: files, LZ, table archives, space tables. |
| `hsf_write.py` | Writes static HSF models. |
| `hsf_textures.py`, `hsf_trim.py` | Shrink MP8 models for the model heap: textures to CMPR and halved; far-off meshes of a map dropped, repeated texture coordinates and colours merged. |
| `mpdata.py` | `data/*.bin` archives and sprites (ANM/CMPR). |
| `battle_port.py` | The recipe for porting 4P minigames into the Battle pool. |
| `battle_thumbnails.py`, `hsf_build.py` | Battle roulette thumbnails; small HSF models. |
| `rebuild_mdpresult.py` | Reassembles and relinks an asm-split REL (`mdpresultdll`, `resultDll`); fetches binutils on first use. |

Patches still import from each other where one builds on another's work (cave addresses,
appended message records, section layouts). For example, `castaway_troll` imports
`apply_castaway_spare_change_patch` for its section 16 layout. Those imports are the real
dependencies listed in the dependency table.

## Tests

```powershell
python -m pytest              # from src/: unit and consistency tests, a few seconds
ruff check ..                 # lint; ruff.toml is at the repository root
```

Install the tools once with `pip install -r requirements-dev.txt` (repository root). GitHub
Actions runs both on every push (`.github/workflows/tests.yml`).

The tests need no game files. They live in `src/tests/`:

- **Unit tests** for `lib/` (`ppc`, `dol`, `rel`, `messages`, `mpdata`, `boards`, `minigames`)
  and `audio/` (`musyxextract`, `pdt`, `scale_msm_volume`). The inputs are tiny synthetic DOLs,
  RELs, message files, archives and board tables made by `tests/builders.py`.
- **Consistency checks** (`test_consistency.py`): every step in `STEPS` has a script and every
  script is a step; every module imports without reading files; patch scripts have a docstring
  and `main()`; the dependency table above lists each step once, with its Needs earlier in
  `STEPS`; each bundle includes all its Needs; the layout rules in `AGENTS.md`; referenced assets
  exist.

Known problems are marked `xfail` with the reason, so they show as `x` until fixed.

There are no tests that run the patches against real game files yet. For those, still follow
"Verifying a change" in `AGENTS.md`.

## If something goes wrong

- **A step fails:** read the error. If it says `Run apply_X_patch.py first`, add that step (see
  the dependency table). Otherwise fix the problem and run `python .\tools\apply_all.py --from <step>`.
- **A message you added is missing in game:** a later or repeated script may have reset its
  bank. Re-run the owning script, then the ones that chain after it.
- **Patches seem lost after a rebuild:** ninja rebuilt `main.dol` from the asm. Start over.
- **Starting over (fresh build):** ninja can't give back an unpatched DOL, because the patches
  edit the asm listings in `build\GP6P01\asm` too. Delete `src\build\GP6P01`, then run
  `configure.py` and ninja again. Restore `root` from your backup.
