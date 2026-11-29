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

| Piece | Where the game finds it | Pagoda Peak (board 11) | Bowser's Pinball Machine (board 12) |
|---|---|---|---|
| Board number | `GwSystem+8`, 5 bits, set by the board REL's `mbObjectSetup(n, ...)` | 11 | 12 (up to 31 fit) |
| Registry row | `tools/lib/extra_boards.py` `BOARDS` | all the numbers on this page | its own `Board` row |
| Board REL | overlay table (section 20, `tools.lib.minigames.OVERLAY_TABLE`, 256 slots), slot = the board select's DLL table entry | slot `0x70` → `dll/w07dll.rel` | slot `0x79` (`storyresultdll`, the last unused stub) → `dll/w08dll.rel` |
| Sound group | `HuAudDllSndGrpSet` by overlay number | `clone.sound_lookup` (section 21): overlay `0x70` → `0x7E` (Snowflake Lake's group 25) | `0x79` → `0x7E` |
| Archive | data dir table (section 20, 384 slots) | dir 261, `data/w07.bin`, day and night alike | the first free row after the minigame ports' dirs (302 with the full batches), `data/w08.bin` |
| Text | one message bank | bank `0x4B` | bank `0x4C` |
| Music | board music table (section 21) | `MP6_Str.pdt` track 111 | track 144, after the ports' 112-143 |
| Pause logo and name card | `logoFileTbl`, `telopFileTbl` (section 21) | `board*.bin` file 189 | file 192 (190-191 are the ports' Battle thumbnails) |
| Welcome line | `welcomeMesTbl` (section 21) | bank `0x2C` record 19 | record 20 (`pinball_identity`) |
| Orb list | orb list table (section 19) | row `{11, 0x140057}`: `capsule.bin` entry 87 | row `{12, 0x140059}`: `capsule.bin` entry 89. The table has room for 4 boards |
| Board select | `party_pages` `EXTRA_BOARDS` | page 2 slot 0; `mdparty.bin` files 254 (empty slot), 255-257 | page 2 slot 1; files 258-260 |
| Select banner | that slot's banner files, one bank per page | slot 0's files `0x32`-`0x36`, bank 1 | slot 1's files `0x37`-`0x3B`, bank 1 |
| Select description | bank 2 record `15 + e` (e = index in `EXTRA_BOARDS`) | record 15 | record 16 (records 15-17 are empty in vanilla; a fourth extra board needs records appended) |
| Results label | bank of `mdpresult.bin` files 89-93 | bank 6, picked by `pagoda_board.label_stub` (section 21) | bank 7 |
| Character motions | `<char>mot.bin` files after 125 | 126-129 | none (the next free file is 130: `write_char_motions(first=130)`) |
| Everything else indexed by board | the `clone_board` alias (11 and up → 3) | Snowflake Lake's entry, including save records | the same alias, nothing to do |

Board 12 (Bowser's Pinball Machine, [bowsers-pinball.md](bowsers-pinball.md)) is the first board added this way:
`pinball_board`, `pinball_archive`, `pinball_friend` and `pinball_identity` give it its content. A third board's message
bank is 0x4D (`extra_boards.NEXT_MESSAGE_BANK`). A new board's `None` fields in the registry are the list of what each
later step must give it; when they are filled, add the new numbers to `extra_boards.without_content` so a build from
before them still re-runs.

## 2. What scales to more boards

The board-11 scripts were generalised for any number of extra boards (2026-11-28; Pagoda Peak's output is unchanged). A
second board is a registry row plus its own content steps.

**The registry.** `tools/lib/extra_boards.py` has one `Board` row per extra board: board number, REL file and source
folder, overlay, data dir, music track, logo file, welcome record, orb list entry, label bank. It also lists the next
free number of each series (`NEXT_*`). `tests/test_extra_boards.py` checks the rows are unique and ascending from 11,
and that `party_pages`' `EXTRA_BOARDS` names the same boards.

- **Overlay slots** are fixed in the registry, because `party_pages` builds the board select's table before the minigame
  ports exist. Both free stubs (`0x70`, `0x79`) are taken: a third board needs another slot the ports leave alone.
- **Data dirs** of later boards can't be fixed like Pagoda Peak's, because `mp7_minigames` takes 262+ and grows with
  each batch. The board's archive step takes the first free row and generates it into a header
  (`build/GP6P01/<board>/board_slots.h`).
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
  **The section is full**: the next DOL code needs text slot 6.
  The first version's copies in section 18 (tables) and 19 (label stub at `0x802FAA80`) are unused; a build that has
  them is re-pointed.
- **The orb list table** (section 19): one row per registry board with an `orb_file`; room for 16 rows in all.
- **The board select** (`tools/lib/board_select_files.py`): the one writer of `mdparty.bin`, looping over `EXTRA_BOARDS`.
  A board's art comes from a provider (`tools/pagoda/board_art.py` for Pagoda Peak); a board without one gets a copy
  of the first provider's art, so the files always exist. Every step that changes a board's art calls the writer.
- **The REL build:** `build_pagoda_rel.build(src_dir, module_name, out_dir)`; `pagoda_board.install_rel(board)`.
- **Character motions:** `write_char_motions(first, motions, count)`.
- **The board select, message banks, disc files, more text slots** as before: add an `ExtraBoard` row to
  `EXTRA_BOARDS` (keep the pictures C8, see `select_art.py`); `messages.set_bank` appends bank `0x4C`;
  `build_iso` keeps new files; text slot 6 is the only slot left, starting at `0x803039A0`. `set_bank` keeps banks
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

1. **Slot.** Board number, overlay slot, sound group and alias (`clone_board`). Start with a clone of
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

`src/REL/w08Dll/` (Bowser's Pinball Machine) is a smaller second example.

**The Star:** the engine can sell it (kind-7 space, 20 coins, MP6's presentation). Place it with
`mbMasuTypeSet(m, 7)` and `mbStarMasuNextSet(m)` and move it from the hook given to `mbStarMoveHookSet`, as E. Gadd's
Garage and `w08Dll/star.c` do. A board with its own price or presentation sells it itself, as `w07Dll/star.c` does.

Build: `python -m tools.pagoda.build_pagoda_rel` (mwcc with `p01_names.h`, then `dtk rel make`
against `build/GP6P01/main.elf`; module id 1, like every board REL). It never runs ninja, so it's
safe after `mgtable_move`. Grep `build/GP6P01/include/p01_names.h` for a function's real name before
you declare it.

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

`tools/lib/mp7.py` reads the user's Mario Party 7 disc (`src/orig/GP7P01/` or `GP7P01.iso`).
MP6 and MP7 share the archive format, the HSF models, ANM sprites, the space record, the PDT music
format and the text codes, so most data copies over with small fixes:

- **Text:** `tools/pagoda/mp7_text.py` rewrites the record header and drops MP7-only icons.
- **Code:** MP7's board RELs can't run in MP6 (Route A was ruled out; see Experiment 2 in the plan).
  Read them and rewrite them in C. `python -m tools.scripts.mp7_rel_dis w02dll 0x100c4` disassembles
  an MP7 function with each call shown as its MP6 match. `mp7_rel_coverage` lists the MP7 calls with no
  MP6 match.
- **Motion numbers differ** between the games. MP6's slot → animation table is `.rodata 0x8021A3E8`.
- **Particles:** MP7's particle records use their own layout. Rebuild effects on MP6's `Hu3DParticle`.

Another game's disc would need its own reader like `mp7.py`, and its formats checked one by one.

## 6. Testing and deploying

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
