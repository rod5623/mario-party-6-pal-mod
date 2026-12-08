# Adding a party board

How to add a new party board to the board select without replacing one of MP6's six. Pagoda Peak
(board 11, ported from Mario Party 7) is the worked example: every step below names the Pagoda Peak
script that did it, so read that script's docstring next to this page.

Read first: [patching-guide.md](patching-guide.md) (caves, sections, message banks, archives) and
[board-tables.md](board-tables.md) (every table and code site that hard-codes the set of boards).
The Pagoda Peak handoff, with its research record and engine facts, is
[plans/pagoda-peak/README.md](../../plans/pagoda-peak/README.md).

Paths are relative to `src/`. Addresses are PAL (GP6P01).

## 1. What a board is made of

| Piece | Where the game finds it | Pagoda Peak (board 11) | Bowser's Pinball Machine (board 12) | Koopa's Tycoon Town (board 13) |
|---|---|---|---|---|
| Board number | `GwSystem+8`, 5 bits, set by the board REL's `mbObjectSetup(n, ...)` | 11 | 12 | 13 (up to 31 fit) |
| Registry row | `tools/lib/extra_boards.py` `BOARDS` | all the numbers on this page | its own `Board` row | its own `Board` row |
| Board REL | overlay table (section 20, `tools.lib.minigames.OVERLAY_TABLE`, 256 slots), slot = the board select's DLL table entry | slot `0x70` → `dll/w07dll.rel` | slot `0x79` (`storyresultdll`, the last unused stub) → `dll/w08dll.rel` | slot `0xF0`, an empty row (no stub left; registry `stub_path=""`) → `dll/w09dll.rel` |
| Sound group | `HuAudDllSndGrpSet` by overlay number | `clone.sound_lookup` (section 21): overlay `0x70` → `0x7E` (Snowflake Lake's group 25) | `0x79` → `0x7E` | `0xF0` → `0x7E` |
| Archive | data dir table (section 20, 384 slots) | dir 261, `data/w07.bin`, day and night alike | the first free row after the minigame ports' dirs (302 with the full batches), `data/w08.bin` | two: 303 `data/w09.bin` (read at setup) and 304 `data/w09p.bin` (read in play) |
| Text | one message bank | bank `0x4B` | bank `0x4C` | bank `0x4D` |
| Music | board music table (section 21) | `MP6_Str.pdt` track 111 | track 144, after the ports' 112-143 | track 145 (and 146-147, the car sounds) |
| Pause logo and name card | `logoFileTbl`, `telopFileTbl` (section 21) | `board*.bin` file 189 | file 192 (190-191 are the ports' Battle thumbnails) | file 193 |
| Welcome line | `welcomeMesTbl` (section 21) | bank `0x2C` record 19 | record 20 (`pinball_identity`) | record 21 (`koopa_identity`) |
| Orb list | orb list table (section 19) | row `{11, 0x140057}`: `capsule.bin` entry 87 | row `{12, 0x140059}`: `capsule.bin` entry 89 | row `{13, 0x14005B}`: entry 91 |
| Board select | `party_pages` `EXTRA_BOARDS` | page 2 slot 0; `mdparty.bin` files 254 (empty slot), 255-257 | page 2 slot 1; files 258-260 | page 2 slot 2; files 261-263 |
| Select banner | that slot's banner files, one bank per page | slot 0's files `0x32`-`0x36`, bank 1 | slot 1's files `0x37`-`0x3B`, bank 1 | slot 2's files `0x3C`-`0x40`, bank 1 (320 wide) |
| Select description | bank 2 record `15 + e` (e = index in `EXTRA_BOARDS`) | record 15 | record 16 | record 17, the last empty vanilla one: a fourth extra board needs records appended |
| Results label | bank of `mdpresult.bin` files 89-93 | bank 6, picked by `pagoda_board.label_stub` (section 21) | bank 7 | bank 8 |
| Character motions | `<char>mot.bin` files after 125 | 126-129 | none (the next free file is 130: `write_char_motions(first=130)`) | none |
| DOL hooks of its own | hook words the REL sets in `BoardInit` and clears in `_epilog` | the Cannon orb, section 19 | the Friend space picture and always-Bowser space (sections 19, 21) | DK / Bowser landing and the Lucky picture, section 22 (text slot 6, the last) |
| Saved state | `GwSystem.boardWork` (32 bytes) and free flag groups | `boardWork` | `boardWork` | `boardWork` (investments) and `GwSystem.flag` group 4 (coins) |
| Everything else indexed by board | the `clone_board` alias (11 and up → 3) | Snowflake Lake's entry, including save records | the same alias, nothing to do | the same alias, nothing to do |

The parts the identity steps share are in `tools/lib/board_identity.py` and `label.with_bank`.

Board 12 (Bowser's Pinball Machine, [bowsers-pinball.md](bowsers-pinball.md)) is the first board added this way:
`pinball_board`, `pinball_archive`, `pinball_friend` and `pinball_identity` give it its content. Board 13 (Koopa's
Tycoon Town, [koopas-tycoon-town.md](koopas-tycoon-town.md)) is the third, and the first in an empty overlay row, with
two archives and DOL hooks in the last text slot: `koopa_board`, `koopa_archive`, `koopa_hooks`, `koopa_identity` and
`koopa_car_sounds`. The next free number of each series is `extra_boards.NEXT_*`. A new board's `None` fields in the
registry are the list of what each later step must give it; a build from before they were filled still re-runs
(`clone_board.write_derived`).

## 2. What scales to more boards

The board-11 scripts were generalised for any number of extra boards (2026-11-28; Pagoda Peak's output is unchanged). A
second board is a registry row plus its own content steps.

**The registry.** `tools/lib/extra_boards.py` has one `Board` row per extra board: board number, REL file and source
folder, overlay, data dir, music track, logo file, welcome record, orb list entry, label bank. It also lists the next
free number of each series (`NEXT_*`). `tests/test_extra_boards.py` checks the rows are unique and ascending from 11,
and that `party_pages`' `EXTRA_BOARDS` names the same boards.

- **Overlay slots** are fixed in the registry, because `party_pages` builds the board select's table before the minigame
  ports exist. Both free stubs (`0x70`, `0x79`) are taken: a third board needs another slot the ports leave alone.
  Board 13 (Koopa's Tycoon Town, [koopas-tycoon-town.md](koopas-tycoon-town.md)) takes an empty slot high in the
  table (`0xF0`; `stub_path` "" in the registry). A later board can do the same (Tycoon Town's, confirmed in game).
- **Data dirs** of later boards can't be fixed like Pagoda Peak's, because `mp7_minigames` takes 262+ and grows with
  each batch. The board's archive step takes the first free row and generates it into a header
  (`build/GP6P01/<board>/board_slots.h`). A board may take more than one row: Tycoon Town has a setup archive and a
  play archive (section 6, "Memory"). Each row's path string lives in section 21 (`extra_boards.DATA_PATHS`, 0x20
  bytes a board, so two 16-byte paths): the room ends after board 14's.
- **Music track and logo file** also follow the ports'. Board 12's are fixed in the registry (144, 192), so a bigger
  batch has to move them.

**Generalised:**
- **The board-number alias** (`clone_board`): `cmplwi cr7,rd,11; bltlr cr7; li rd,3`. Every board from 11 up
  borrows Snowflake Lake's entries and save records, which fits what `party_pages` writes into DLL entry `ALIAS` (3).
  A board that needs a different donor needs a lookup in the stub instead.
- **DOL section 21** (text slot 5, `0x803031A0`-`0x803039A0`, added by `clone_board`; the arena clamp follows):
  - `0x803031A0` the sound group lookup (`clone.sound_lookup`, 4 words per board with an overlay, up to 15);
  - `0x803032A0` the results label lookup (`pagoda_board.label_stub`, 4 words per board, up to 22);
  - `0x80303420` the four board tables of `pagoda_peak` (music, pause logo, name card, welcome), sized for every board
    number up to 31; unused board numbers read as Snowflake Lake's entries;
  - `0x803037F0` board 12's Friend-space hook word and draw cave (`pinball_friend`);
  - `0x80303820` the later boards' REL path strings, `0x80303920` their archive path strings.
  **The section is full.** Text slot 6 (section 22, `koopa_hooks`) is the last section slot, and board 13's hooks
  are in it, with `0x80303A00`-`0x80303A90` free (section 7).
  The first version's copies in section 18 (tables) and 19 (label stub at `0x802FAA80`) are unused; a build that has
  them is re-pointed.
- **The orb list table** (section 19): one row per registry board; room for 16 rows in all, the terminator included (one board left after board 13).
- **The board select** (`tools/lib/board_select_files.py`): the one writer of `mdparty.bin`, looping over `EXTRA_BOARDS`.
  A board's art comes from a provider (`tools/pagoda/board_art.py` for Pagoda Peak); a board without one gets a copy
  of the first provider's art, so the files always exist. Every step that changes a board's art calls the writer.
- **The REL build:** `build_pagoda_rel.build(src_dir, module_name, out_dir)`; `pagoda_board.install_rel(board)`.
- **Character motions:** `write_char_motions(first, motions, count)`.
- **The board select, message banks, disc files, more text slots** as before: add an `ExtraBoard` row to
  `EXTRA_BOARDS` (keep the pictures C8, see `select_art.py`); `messages.set_bank` appends bank `0x4C`;
  `build_iso` keeps new files. `set_bank` keeps banks
  appended after its own, so an earlier board's step can run again.

**Still fixed to Pagoda Peak:**
- **Section 19.** Don't move anything in it: the Cannon orb's hook words (`0x802FAAA0`-`0x802FAAA8`) are hard-coded
  in `src/REL/w07Dll/pagoda.h`. `0x802FA1C0`-`0x802FAA00` is the data dir table's first home and is free.
- **Pagoda Peak's content steps** (`pagoda_peak`'s music, logo and welcome text; `pagoda_board`'s archive, message bank,
  orb list file, label sprites and Cannon). A second board gets its own functions or step for these, using its
  registry numbers.
- **`DIR_BOARD` and `BOARD_NO` in `w07Dll/pagoda.h`** (see the registry paragraph above).

## 3. Steps, in order

Each step below is one patch script (or a section of one) with its own Dolphin test. Make the board
reachable and stable first, then add content.

1. **Slot.** Board number, overlay slot, sound group and alias (`clone_board`). A board with no vanilla stub left
   takes an empty overlay row (registry `stub_path=""`; keep it above the minigame ports', which
   `tests/test_extra_boards.py` checks). Start with a clone of
   an existing board's REL with only `li r3,N` changed (`.text+0xCC`, before `mbObjectSetup`). That
   proves the slot before any new code exists. Check Dolphin's log for `DLLStart <overlay>`.
2. **Board select.** An `EXTRA_BOARDS` row, the icon, half-disc pictures, banner bank and description
   (`party_pages`; the art is `tools/pagoda/select_art.py`). Test: launch, "play again" and backing out
   of the rules screen.
3. **Presentation.** Music, logo and welcome line (`pagoda_peak`). Music is appended to
   `MP6_Str.pdt` with `tools.audio.pdt`. MP7's PDT format is the same. Pagoda Peak's logo is a
   256x240 C8 sprite; MP6 shows the same sprite as the pause logo and the opening name card.
4. **Archive and text.** The data dir, the board's archive and its message bank (`pagoda_board`).
   Keep one list of the archive's files (`FILES`), a header of `FILE_*` defines that matches it, and a
   test that checks both (`tests/test_pagoda_files.py`). Store every file zlib-compressed
   (`mpdata.pack_file`).
5. **Spaces.** File 0 of the archive is the space table: 46-byte records, LZ type 1, the same in MP6
   and MP7 (`tools/pagoda/spaces.py` has what each field means and what to fix). Dump any board's table
   with `python -m tools.scripts.masu_dump w05`. Exactly one colour-0 node has type `0x8000` (the start).
   Colours 1-6 count as spaces in party mode. MP7's colour 11 doesn't exist in MP6.
6. **Board REL in C** (section 4 below): the skeleton first, then the Star, then one event per file.
7. **Orb list and results label** (`pagoda_board`).
8. **Board-only orbs** (optional; Pagoda Peak's Cannon). Orb ids with an EMPTY row in the orb data
   table (`0x80266BDC`) are free. The orb's event stubs jump through hook words that the board REL sets
   at init and clears at kill and in `_epilog`, so the orb does nothing on other boards.

Then add each new step to `STEPS` in `tools/apply_all.py`, after `mp7_minigames` (a board's numbers are allocated after the ports), with a comment
saying why it goes there. Add it to the dependency table in `tools/README.md` and test it with
`--only` from a fresh build, as AGENTS.md says.

## 4. The board REL in C

`src/REL/w07Dll/` is the template. `board.c` is the skeleton every MP6 party board REL shares:

- `_prolog` sets `GwSystem.partyF` and calls `mbObjectSetup(BOARD_NO, BoardInit, BoardKill)`.
- `BoardInit`, in this order: sound group, `mbObjDirSet(dir, dir)` (one archive for day and night),
  `mbMasuInit(spaces)`, masu layer 1 if the board has one, `mbCapThrowColCreate`, the map model,
  `mbScrollInit` (view-board area mesh), `mbLightFuncSet`, `mbev_ShopExInit`, the opening hooks and
  cameras, each event's init, `mbev_MasuHatenaSet`, a frame object that deletes itself on
  `mbExitCheck`, then `HuDataDirClose`.
- `BoardKill` unhooks children before it frees them, then kills each event and the map.
- `_epilog` clears any hook word the REL put in the DOL.

**The map model needs a light object.** The `mbLightFuncSet` hook calls `Hu3DModelLightInfoSet` on the map, which
makes global lights from the model's lights; every MP6 board map has one directional light. Without it, orbs and
other lit models only get ambient light and look dark. For a converted map, pass `hsf_write.Light` (see
`apply_pinball_archive_patch.py` `MAP_LIGHT`).

`src/REL/w08Dll/` (Bowser's Pinball Machine) is a smaller second example. `src/REL/w09Dll/` (Koopa's Tycoon Town)
is the largest: a board with no Star space, its own Star source (hotels), two archives, event scenes with 3D
characters, vehicles on waypoint routes and DOL hooks; `board.c`'s comment lists which file does what.

**A board without a Star space** works (Snowflake Lake has none either): the engine sells no Star, the opening's Star
tour skips, and CPU searches for the Star find none and carry on. Give view board's R a target
(`mbScrollStarFindFuncSet`) and the CPU a junction choice (`mbBranchComStarHookSet`); the mod's `cpu_landing` patch
still chooses first when a roll can end on one of its spaces. Stars given by the board are best given and taken as
differences (`mbPlayerStarAdd`), so Stars won elsewhere (Duels, bonus Stars) stay (`w09Dll/hotel.c`).

**The Star:** the engine can sell it (kind-7 space, 20 coins, MP6's presentation). Place it with
`mbMasuTypeSet(m, 7)` and `mbStarMasuNextSet(m)` and move it from the hook given to `mbStarMoveHookSet`, as E. Gadd's
Garage and `w08Dll/star.c` do. A board with its own price or presentation sells it itself, as `w07Dll/star.c` does.

Build: `python -m tools.pagoda.build_pagoda_rel` (mwcc with `p01_names.h`, then `dtk rel make`
against `build/GP6P01/main.elf`; module id 1, like every board REL). It never runs ninja, so it's
safe after `mgtable_move`. Grep `build/GP6P01/include/p01_names.h` for a function's real name before
you declare it.

**Day and night (read from the DOL, 2026-11-30):** a change of the time of day (`mbNextTime`, `mbChangeTime`) leaves
the board's overlay and loads it again, so `BoardInit` and the light hook run with the new `GwSystem.curTime` and a
board that looks different at night needs no polling and restores nothing. `mbInit` calls the light hook
(`mbLightSet`) after `BoardInit`, and `mbLightSet` makes the engine's own white global light after the hook returns.
Nothing in the DOL calls `mbLightReset` by name. Global fog (`Hu3DFogSet`) is never turned off before sprites are
drawn: vanilla boards start theirs thousands of units out, and a fog that starts at the camera would reach the menus.

Engine facts that cost a test round each (details in the Pagoda Peak plan, "Key facts"):

- **Close the board archive after every model made mid-game** (`HuDataDirClose`). Reading one file
  loads the whole archive into the DVD heap until it's closed, and a later event runs out of memory.
- **`mbSinRad` and `mbCosRad` take radians.** MP7's matching functions take degrees.
- **The PAL `HU3D_MODEL` layout doesn't match the decomp's `hu3d.h`.** Read models through raw
  offsets, as `pagoda.h` does. `Hu3DData` is `lbl_802DDAA8` in PAL.
- **The move-end hook** gets `(player, masuId)`. Return 0 to count the step. The move stops when
  `GwPlayer.moveNum` reaches 0.
- **The "?" hook** returns 1 when no event ran.
- **The view-board area** (`mbScrollInit`) is a model whose root object is a mesh. Its open edges bound the camera,
  and each face needs its real normal: zeros turn every camera pan black (`tools/mpds/scroll.py`).
- **A new kind of space** (a different picture): the atlas is `bmasu.bin` file 0 and the cell comes from a table by
  kind with no spare entry. `apply_pinball_friend_patch.py` shows a flag-based draw hook instead (cell 11 is still
  blank).
- **An event that moves a player outside a move** turns `mbPlayerColSnapPlayerSet` off around it.
  To run a space's event: turn phase `GwSystem+0x36` = 7, then `mbev_MasuStop(player, masu)`.
- **The board's saved state** is `GwSystem.boardWork`. Document which bits you use.
- **Extra player motions** go in each `<char>mot.bin` after file 125. Close them with
  `CharMotionDataClose`. Pagoda Peak's take files 126-129 (`pagoda_board`
  `write_char_motions`). A second board's motions go after those: `write_char_motions(first=130, ...)`.

## 5. Porting from another Mario Party

Three boards have been ported. Pick the closest one as the template before you start:

| | Pagoda Peak (MP7, GameCube) | Bowser's Pinball Machine (MPDS, DS) | Koopa's Tycoon Town (MP8, Wii) |
|---|---|---|---|
| Reference | [plans/pagoda-peak/README.md](../../plans/pagoda-peak/README.md) | [bowsers-pinball.md](bowsers-pinball.md) | [koopas-tycoon-town.md](koopas-tycoon-town.md) |
| Reader | `tools/lib/mp7.py` (ISO or extract) | `tools/lib/mpds.py` (ROM) | `tools/lib/mp8.py` (Dolphin extract only: the WBFS is encrypted) |
| Archives | MP6's container | its own table archives, LZ | MP6's container |
| Models | HSF, the same version: copied | its own format: rebuilt as HSF (`tools/lib/hsf_write.py`, `tools/mpds/board_hsf.py`) | HSF V037, the same version: copied, then shrunk (section 6) |
| Space table | MP6's 46-byte record | its own: converted (`tools/mpds/spaces.py`) | MP6's 46-byte record, MP8's flags kept (`tools/koopa/spaces.py`) |
| Text | MP6's codes, other header (`tools/pagoda/mp7_text.py`) | UTF-16LE with its own codes: the English rewritten as MP6 records | MP6's container and most codes (`tools/koopa/text.py`) |
| Music | PDT, the same format | a recording of the user's | BRSTM in the extract: converted exactly (`VGAudioCli`) |
| Board code | C, close to MP6's; `mp7_rel_dis` names each call's MP6 match | ARM overlay, read for the rules | a C++ engine with no symbols, linked into every board REL (`mp8_rel_dis --unique` separates the board's own 109 functions) |
| What cost the most | engine facts (section 4) | converting every format | memory, and the event scenes |

All three were **rewritten in C** on MP6's engine (`src/REL/w0NDll/`): no board REL of another game runs in MP6
(Pagoda Peak's Experiment 2 ruled that out). The other game's code is read for the rules, numbers, positions and
message order, and the scenes are matched by eye to the user's recordings.

**MP7.** `tools/lib/mp7.py` reads the user's disc (`src/orig/GP7P01/` or `GP7P01.iso`). Text: `mp7_text.py` rewrites
the record header and drops MP7-only icons. Code: `python -m tools.scripts.mp7_rel_dis w02dll 0x100c4` disassembles
a function with each call shown as its MP6 match; `mp7_rel_coverage` lists the MP7 calls with no match. Motion
numbers differ between the games (MP6's slot → animation table is `.rodata 0x8021A3E8`). MP7's particle records have
their own layout: rebuild effects on MP6's `Hu3DParticle`.

**MP8.** Data is close to MP6, code is far. Every other MP8 board (`data/w01.bin`-`w06.bin`, `dll/w0Ndll.rel`) has
the same container, model version, space record and engine, so `mp8.py`, `mp8_dump` and `mp8_rel_dis --rel w0Ndll`
work on them unchanged, and `tools/koopa/text.py` and `hsf_textures` / `hsf_trim` apply as they are. What is per
board: its rules (from the disassembly), its archive's file list (read the object names: `mp8_dump archive wNN`), the
`.data` tables of positions and routes, and the scenes. How the rules were traced (message ids first): Tycoon Town
doc section 6.

**Another game.** Write a read-only reader like `mp8.py` (path from `tools.lib.paths`, never from the working
directory), a `<game>_dump` script, and check each format against MP6's one by one: archive container, model
version and record sizes, texture formats `hsfdraw.c` handles, the 46-byte space record, the sprite format, the text
codes and the music. List the result as a table like the one above (Tycoon Town doc section 2 is the model) before
planning anything: it decides how much is copying and how much is converting.

## 6. Methods that worked, and the traps

From the three ports. Each one cost at least one Dolphin round to learn.

### Planning

- **Write the reference doc and the plan first** (`src/docs/<board>.md` for what is known, `plans/<board>/README.md`
  for phases, status and test lists). Keep "read from the code", "from the recordings", "the user's choice" and
  "this mod's guess" apart in both: a later session has to know which numbers it may change.
- **Phases that each end in a Dolphin test:** reader and research; slot and an experiment REL (does it load, how
  much memory); archive and text; the REL skeleton (walking, shops, no events); the board's core rule; events one
  file at a time; identity (music, logo, labels, select art, night look). Tycoon Town's plan is the worked example.
- **Ask the user to record the original game.** A capture of each event is what the scene is matched to; read it at
  one frame a second (`ffmpeg -vf fps=1`, contact sheets without `drawtext`, which crashes here). Keep recordings in
  the repository root: they are ignored, never committed.
- **Ask for the user's choices before building** where the source game and MP6 differ (Star source, DK / Bowser,
  orb spaces, which scenes to keep), and write them down with the date.

### Memory

MP6's heaps are fixed: model 11264 KB, DVD 5120 KB. Wii and DS assets are sized for other machines.

- **Add a heap log to the experiment REL** (`OSReport` lines at setup, in play and around each event, and a peak line;
  Tycoon Town's are `Tycoon Town mem`). Every memory decision on board 13 came from the user's copies of those lines.
- **Reading one file loads its whole archive into the DVD heap** until `HuDataDirClose`. Split the board's files by
  when they are read: Tycoon Town's setup archive (map, scenery) and play archive (hotels, event models), with a size
  limit the step enforces (`PLAY_LIMIT`), and one list of each archive's files checked against the REL's header by a
  test (`tests/test_koopa.py`).
- **Load an event's models for the event only,** and free them after. Keep a model standing all game only when the
  original does (the crane).
- **Share models of the same data:** `mbObjCreate(dataNum, motions, 1)` keeps one master and links each copy
  (`Hu3DModelLink`), so seven hotels cost three.
- **Shrink models before cutting content:** `tools/lib/hsf_textures.py` (16-bit and palette textures to CMPR, then
  `halve` large ones), `tools/lib/hsf_trim.py` (`trim` drops meshes wholly outside a box, `merge` stores repeated
  texture coordinates and colours once). Mind `trim`'s known bug with instanced meshes (Tycoon Town doc section 14).
- **Swap expensive characters for cards** where the original's character only stands there (the bellboy:
  `tools/koopa/bellboy_card.py`, about 150 KB saved), and copy MP6's own models into the play archive rather than
  opening a large vanilla archive mid-game (DK and Bowser: `donkey.bin`, `capsulechar1.bin`).

### Scenes, models and motions

- **Pick motions by looking at them,** never by frame counts or another game's numbering: pose the joints from each
  motion's transform tracks and draw stick figures with PIL (the first Bowser walked on the spot while talking).
- **Check camera framings before the user does:** rasterise the map and models with a depth buffer from the scene's
  camera (vertical FOV 30; eye = `target + zoom * (sin yaw cos pitch, -sin pitch, cos yaw cos pitch)`). It must draw
  face strips and instances (target at mesh object `0x64`, without the target's own transform). These scripts were
  throwaways; write them again, or keep one in `tools/scripts/` next time.
- **The other game's `.data` often holds what you'd guess by hand:** positions of buildings, characters beside spaces,
  camera angles, and vehicle routes as float arrays beside a length table (`tools/koopa/routes.py`). Look before you
  place things by eye.
- **Unlit materials ignore lights.** Most MP8 materials take their colour from vertex or material colours, so a
  night look scales those as each model is made (`w09Dll/night.c`). Check a ported model's material modes before
  planning a lighting change.
- **Include `math.h` through the board's header,** before anything else uses it: included first, `atan2` was declared
  under an old name and returned an int, with no warning (Tycoon Town's taxi faced the wrong way).
- **Sounds the vanilla banks lack** can be `MP6_Str.pdt` tracks played on the jingles' stream channel, over the music
  (`w09Dll/carsound.c`, [audio.md](audio.md)).

### Spaces and text

- **Keep the source game's space flags** when the REL needs them (hotels, crosswalks, event kinds): the DOL only tests
  flags against a mask its caller gives. A new kind of space picture is a flag-based draw hook on `bmasu.bin`'s free
  atlas cells (cells 10 and 11 are now taken: Pinball's Friend, Tycoon Town's Lucky).
- **Extra walkable spaces can be appended** to the table (Tycoon Town's secret streets, 100-118): a node with nothing
  linking to it is a drop point an event can set a player on. Changing the table makes older mid-game saves invalid:
  tell the user to start a new game.
- **Portrait lines need `messages.INDENT` (`0x20`), not spaces,** or the portrait hides each line's start.
- **Saved state:** `GwSystem.boardWork` is 32 bytes. Flag groups 4-7 of `GwSystem.flag` (`GwSystem+0x23E`, 16 bytes
  each) are used by no flag call in the DOL or the mod; group 4 is board 13's, so a later board takes 5.

## 7. What board 14 needs

What is left after board 13, read from the code (2026-12-08). Grep before using any of these.

| Piece | Board 14 | Notes |
|---|---|---|
| Overlay | another empty row high in the table | as `0xF0`; above the minigame ports (`tests/test_extra_boards.py`) |
| Data dirs | after board 13's 303-304 | path strings: board 14's slot in `DATA_PATHS` is the last |
| REL path string | section 21 `BOARD_PATHS`, room for 8 boards | |
| Message bank | `0x4E` | `NEXT_MESSAGE_BANK` |
| Music track | 148 | after the car sounds' 146-147; every one moves if a port batch grows |
| Logo file, welcome record, label bank, orb entry | 194, 22, 9, 92 | `NEXT_*` |
| Orb list table | 16 rows: 11 vanilla, boards 11-13 and the terminator use 15 | **room for board 14 only**; a fifth extra board needs the table moved (`pagoda_board` `ORB_TABLE_ROWS`) |
| Board select | page 2 slot 3, `mdparty.bin` 264-266, slot 3's banner files | **bank 2 record 18 does not exist**: description records must be appended, and `party_pages`' `DESC_FIRST + e` checked |
| DOL code | **no section slot left.** Text slot 6 has `0x80303A00`-`0x80303A90` free (36 words) | a board needing more must find room in an existing section (patching-guide section 2) or share a dispatcher with board 13's hooks |
| Saved state | `boardWork`, flag group 5 | |
| Character motions | from file 130 | |

## 8. Testing and deploying

- Run the chain with `python tools/apply_all.py --from <first board step>`, then copy the outputs into
  `root/` (the deploy table in `tools/README.md`, plus the new board's archive and REL) and run
  `python -m tools.scripts.build_iso`. The DOL panics at start-up if a data dir it lists is missing
  from the disc, so the new archive has to go in together with the DOL.
- After each new build, boot it and make a fresh Dolphin save state. A save state holds the old code
  in RAM.
- Each step's test should cover: page 1 unchanged and every vanilla board still launching itself;
  the new board from the board select; a full game through to the results; "play again"; the save
  records of the other boards unchanged.
- Only what the user has confirmed in Dolphin counts as working. Keep each script's status note
  current.
