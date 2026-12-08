# Koopa's Tycoon Town (board 13)

Mario Party 8's *Koopa's Tycoon Town* as an MP6 party board. It keeps MP8's layout, its hotel economy and its events,
and uses MP6's mechanics and presentation (shops, orbs, day and night, UI).

This page is the reference: what was found in MP8, what was decided, how the port is built and what each test showed.
The plan, the phase list and the open test lists are in
[plans/koopas-tycoon-town/README.md](../../plans/koopas-tycoon-town/README.md). For a next board, read
[adding-a-board.md](adding-a-board.md) sections 5-7 first: they sum up what this port taught.

Paths are relative to `src/`. MP6 addresses are PAL (GP6P01). MP8 is the PAL disc **RM8P01**. Space ids are MP6's
1-based ids, which equal MP8's node index + 1. The closest worked examples are Pagoda Peak (shared formats) and
[bowsers-pinball.md](bowsers-pinball.md) (rules read from disassembly).

## Status (2026-12-08)

Playable from the board select to the results. "Seen" means the user ran it in Dolphin; only that counts as working.

| Part | State |
|---|---|
| Slot, board select, archives, map, seven hotels, shops, junctions, orb spaces, view board | Seen (phases 2-4) |
| Hotels: investing, owners, levels, owner signs, Stars, the CPU's choices | Built in phase 5. No report of their own test list, but every phase 6 test played on them (hotels bought, grown and raided) |
| DK and Bowser cab scenes | Seen. The last placement fixes (DK at space 15, the hotel camera) not reported |
| Bandit, crane, taxi, Lucky drives, secret streets' coins | Seen |
| Coins in the final five turns | Seen with the test switch; the start after the announcement not reported |
| Identity (music, logo, name card, welcome, results label, orb list, select art) and night look | Seen (phase 7) |
| Car sounds | Built, not reported |
| Koopa Darts | **Not ported:** waits for a recording of MP8's |

Known and left open by the user: the map trim drops instanced scenery (section 14) and a Metal Mushroom memory free
error (section 12, phase 3). Board 13's steps have not been run with `--only` from a fresh build.

Contents: Where everything is · 1 What you need · 2 How close MP8 is to MP6 · 3 The board archive · 4 Spaces · 5 Text
· 6 Code and tools · 7 Music · 8 Rules · 9 Decisions · 10 Numbers for board 13 · 11 Risks · 12 Build and test log,
phase by phase · 13 Sources · 14 Known bug: the map trim

## Where everything is

| Step (`apply_all.py`) | Script | Makes |
|---|---|---|
| `koopa_board` | `tools/patches/apply_koopa_board_patch.py` | the select description and art (`tools/koopa/board_art.py`, `logo_art.py`) |
| `koopa_archive` | `tools/patches/apply_koopa_archive_patch.py` | `data/w09.bin`, `data/w09p.bin`, message bank `0x4D`, `dll/w09dll.rel` |
| `koopa_hooks` | `tools/patches/apply_koopa_hooks_patch.py` | DOL section 22: the DK / Bowser landing hook, the Lucky space picture (`bmasu.bin` cell 11) |
| `koopa_identity` | `tools/patches/apply_koopa_identity_patch.py` | logo / name card, welcome line, results label, orb list, music (`tools/koopa/identity_art.py`, `tools/lib/board_identity.py`) |
| `koopa_car_sounds` | `tools/patches/apply_koopa_car_sounds_patch.py` | `MP6_Str.pdt` tracks 146-147 |
| (test aid) `koopa_coins` | `tools/patches/test_aids/apply_koopa_coins_patch.py` | the final five's coins from turn 1 |

| Converter (`tools/koopa/`) | What |
|---|---|
| `spaces.py` | MP8's space table for MP6: flags, Lucky, shop keepers, the secret streets appended, the coin list, the view-board area points |
| `text.py` | MP8 bank 24 as MP6 bank `0x4D`, plus the records this port adds |
| `routes.py` | the taxi's and Lucky drives' waypoints from MP8's `.data`, as `koopa_routes.h` |
| `owner_signs.py`, `bellboy_card.py`, `panel_art.py` | the owner faces on the signs, the bellboy card, the coin panel's art |
| `board_art.py`, `logo_art.py`, `identity_art.py` | the board select, banner, pause logo and results label from the user's pictures |

Shared tools made for this port, usable by any board: `tools/lib/mp8.py` (reader), `tools/lib/hsf_textures.py`
(CMPR, halving), `tools/lib/hsf_trim.py` (trim, merge), `tools/lib/board_identity.py` (identity steps),
`tools/scripts/mp8_dump.py` and `mp8_rel_dis.py` (section 6), and `apply_orb_path_guard_patch.py` (all boards: a
depth limit for the CPU's orb path search, found on board 12).

The board REL (`src/REL/w09Dll/`; each file's top comment says what it reads from MP8 and what is this mod's):

| File | What |
|---|---|
| `koopa.h` | engine functions, archive file numbers (`FILE_*`, `PLAY_*`), messages (`MES(n)`), DOL hook words |
| `board.c` | init and kill, the light and sky, the "?" dispatcher (`Hatena`) by space flag, the pass hook, the heap log |
| `hotel.c` | coins invested, owner, level, Stars, models, signs, the saved bytes |
| `invest.c`, `wager.c`, `panel.c` | passing a hotel and the CPU's choice; the amount box; the coin panel |
| `intro.c` | the opening's explanation |
| `dkbowser.c` | DK and Bowser with their cab scenes |
| `bandit.c`, `crane.c`, `taxi.c` | the green spaces' events, and the Lucky drives |
| `coins.c` | coins over spaces: the secret streets and the final five turns |
| `night.c`, `carsound.c` | the night look; the car sounds |

Tests: `tests/test_koopa*.py`, `test_mp8.py`, `test_hsf_textures.py`, `test_hsf_trim.py`, `test_board_identity.py`.

## 1. What you need

None of these are in the repository.

| What | Where |
|---|---|
| A Dolphin extract of Mario Party 8 (Europe), game id `RM8P01` (right-click the game > Properties > Filesystem > Extract Entire Disc) | `orig/mp8-extracted/DATA/` (`files/`, `sys/main.dol`) |
| The WBFS image | `orig/Mario Party 8 (Europe) (En,Fr,De,Es,It).wbfs`. It is encrypted, so no tool reads it; the extract is what counts |
| `tools/bin/VGAudioCli.exe` | for the music (BRSTM in) |

## 2. How close MP8 is to MP6

**Close on data, far on code.** Everything below was checked against the extract with the repository's own readers.

| Area | MP8 | Reuse |
|---|---|---|
| Archives `data/*.bin` | MP6's container: u32 count, offsets, each file LZ (1) or zlib (7) | `tools.lib.mpdata.read_archive` / `read_file` unchanged |
| Models | **HSFV037**, MP6's version, with the same 21-section header. Characters have skeletons and motions | Expected to load as is, as MP7's did for Pagoda Peak (to test in game) |
| Texture formats used | I8, RGB565, RGB5A3, CMPR, CI-RGB565, CI-RGB5A3 (HSF codes 1, 4, 5, 7, 9, 10) | All handled by `hsfdraw.c` |
| Space table | **The same 46-byte record** as MP6 and MP7 | `tools/pagoda/spaces.py` `parse()` reads it unchanged |
| Sprites | MP6 ANIMDATA (`mpdata.parse_anm` reads them), except files with an `ANIM` magic (unknown format) | Most copy as is |
| Messages `mess/messdata_eng.bin` | MP6's container (u32 bank count, offsets), 47 banks | A converter like `tools/pagoda/mp7_text.py` |
| Board code `dll/w05dll.rel` | REL v3, module id 1, imports module 0 and 1. **C++** board engine linked into each board REL | Read it and rewrite in C |
| Music `sound/stream/*.brstm` | BRSTM (DSP ADPCM) | `VGAudioCli` converts it; then `tools.audio.pdt` |

The Wii has 88 MB of RAM against the GameCube's 24 MB, and MP8's assets are sized for it (section 11).

## 3. The board archive: `data/w05.bin`

`w05.bin` is Tycoon Town (its REL prints `world-05 setup`). `w05d.bin` is the Duel / Star Battle Arena version (66
spaces) and is not used. 104 files; the content is read from object names, so the second column is a best reading.

| Files | Content | Notes |
|---|---|---|
| 0 | Board map | 3.2 MB decoded, 88 textures (mostly 64x64). Includes the background Koopas `bgnoko1`-`15` |
| 1 | Shop | `s3_shop_*`, `shop_tent` |
| 2, 3, 4 | Hotels `h01`, `h02`, `h03` | 0.63-0.71 MB each. `hotel_*`, the sign `hNNkanban`, the owner frame `motinusi_waku`, a bellboy `nokonoko` |
| 5, 6, 7 | Hotels `h01b`, `h02b`, `h03b` | The team-game versions: a second sign and two more `damie` parts, loaded **instead of** files 2-4 (below) |
| 8 | The Koopa taxi | `ntaxi`, `taxi04`, smoke `kemuri1/2`, hooks |
| 9 | Construction crane | `crane_arm`, `crane_coin`, `crane_rot` |
| 10 | A light only | `inf_light2` |
| 11-14 | Cars `s3_car_a/b`, buses `s3_bus_a3/b2` | Animated |
| 15, 16 | Trucks | Animated |
| 17 | Tail-light effect | |
| 18 | DK's cab | `taxi_d`, `dkmark` |
| 19 | Bowser's cab | `taxi_k` |
| 20 | Fountain water | `h3*hunsui`: the 3-Star hotel's fountain |
| 21 | Markers | `hotelnoko`, `luckyl`, `luckyr`, crosswalk ends `oudanoku`, `oudantemae` |
| 22 | Camera | `cam_int1` |
| 23 | Background Koopa positions | `bgnoko*` |
| 24-26 | Scenery pieces | `bmerge2`, `bmerge3`, `bank_lamp` |
| 27 + 28-34 | Bandit (`borodo`) + 7 motions | |
| 35 | Bandit's bag | `z_bukuro` |
| 36 + 37-46 | Koopa bellboy (`noko_*`) + 10 motions | |
| 47 + 48-55 | A second Koopa (`nokonoko`) + 8 motions | Probably the taxi driver |
| 56, 57 | Koopa Kid (`minikuppa`) + 1 motion | The Super Mario Wiki says it is the unused Bowser-cab driver |
| 58, 59 | A character with a propeller (`poropera`, `kokamekku`) + 1 motion | Loaded with Bowser's cab (`0x1BFB8` loads files 19 and 58), so probably its driver |
| 60-62 | A character `mnHcco` + 2 motions | Unknown |
| 63 | **Space table** (99 nodes) | Section 4 |
| 64 | A second space table (19 nodes, colours 0 and 1) | **The two secret streets** (phase 6 groundwork): rows of blue spaces at x ±6500 past the secret hotels, back to main spaces 98 and 99. Not a vehicle route |
| 65-76, 79-101 | Sprites (ANIMDATA) | UI, numbers, signs. 83-97 are listed in a table (probably the character faces on the dart wheel); Koopa Darts loads 98 |
| 77, 78 | `ANIM` files (other format) | Unknown. MP6 can't read them |
| 102, 103 | Small models (`bmerge5`) | Possibly the view-board area mesh |

Inspect with `python -m tools.scripts.mp8_dump archive`; `extract w05 DIR` writes the decoded files. The code names
these files `0x013F00nn` (directory `0x13F` is `w05.bin`).

### Which code loads which file

Data numbers built in the board's own code, and the tables of data numbers in its `.rodata` / `.data`.

| Loader | Files |
|---|---|
| Setup `0xC54` | 1, 8, 9, 20, 21, 23-27, 35, 36, 47, 60, 63-67, 102, 103 |
| `0x6554` | 22 (camera) |
| Intro `0x6760` | 2, 5 |
| `0xB6CC` | 77, 78 (the `ANIM` files) |
| Taxi side `0x15450` | 17, 36 |
| Darts `0x17C44` | 98 |
| DK side `0x19238` | 18 (DK's cab), 36 |
| Bowser side `0x1BFB8` | 19 (Bowser's cab), 58 |
| DK `0x19488`, Bowser `0x1C208` | 21 (markers) |
| `0x1EFC8` | 36 |
| Tables | sprites 68-72, 74-76, 79-81; Bandit motions 28-34; bellboy motions 37-41; 43-46 and 48-55 (motions); vehicles 11-16 with 42, 61, 62; sprites 83-101 |

Files 3, 4, 6 and 7 are named by no constant: their numbers are computed. A hotel's model is file `level + 1`, or
`level + 4` when bit 6 of byte 8 of MP8's `GwSystem` is set (`0x40AB8`; level 1-3; `0xF900` at `0xFDD4`, setup at
`0x1970`). So the `b` models replace the plain ones and never stand beside them. The bit is read as the team-game flag:
the same check makes `0x9F5C` look up a second player, and MP8's text has separate team wording. Not checked in the game.

### Sizes

| Files | Decoded | Recompressed with zlib |
|---|---|---|
| Whole archive (104 files) | 11.9 MB | 4.17 MB (5.40 MB on disc, mostly LZ) |
| Map (0) | 3.21 MB | 1.12 MB |
| Hotels 2-4 | 2.01 MB | 0.76 MB |
| Hotels `b` 5-7 | 2.05 MB | 0.77 MB |
| Vehicles 11-17 | 0.81 MB | 0.32 MB |
| Characters 27-62 | 1.11 MB | 0.36 MB |
| Sprites 65-101 | 1.05 MB | 0.30 MB |

### Our two archives (`koopa_archive`)

A whole archive sits in the DVD heap while it is open, and about 2.2 MB of it was free in play (section 12). So there
are two, split by when MP8 needs a file. The lists are `BOARD_FILES` and `PLAY_FILES` in
`tools/patches/apply_koopa_archive_patch.py`; `src/REL/w09Dll/koopa.h` names the first file of each group. Sizes
as built on 2026-11-30.

| Archive | Read | Contents (MP8 file numbers) | Size |
|---|---|---|---|
| `data/w09.bin` (dir 303) | while the board is set up | converted spaces, second space table (64), map (0), Snowflake Lake's shop, view-board mesh, crane (9), traffic (11-17), markers, camera, background points, scenery (21-26), passenger (60-62), sprites 65-81 | 41 files, 1.12 MB |
| `data/w09p.bin` (dir 304) | during play | hotels (2-7), fountain (20), DK's and Bowser's cabs (18, 19) and characters, phase 5's own files, the Bandit and bag (27-35), the taxi (8) and its driver (47, 48) | 72 files, 1.48 MB of the 1600 KB limit |

Left out: sprites 82-101 (Darts, which will need them back), MP8's shop (1), a light (10), Koopa Kid (56-57), the original space table (63) and the view-board meshes
(102-103). The step refuses a play archive over 1600 KB (`PLAY_LIMIT`).

### Model structure

| Model | Objects | Meshes | Faces | Materials | Textures |
|---|---|---|---|---|---|
| MP8 map (0) | 505 | 293 | 17,207 | 490 | 88 |
| MP8 3-Star hotel (4) | 42 | 38 | 3,382 | 62 | 31 |
| MP6 `w05.bin` largest | 443 | 349 | 8,022 | 348 | 132 |
| MP6 `w03.bin` largest | 419 | 396 | 12,182 | 490 | 61 |

The record sizes match MP6's (material 0x3C, attribute 0x84, object 0x144). MP6 draws opaque meshes at once and queues
only translucent ones, in a 512-entry list (`hsfdraw.c` `DRAW_OBJ_MAX`), so the object count alone is no limit.

## 4. Spaces (file 63)

99 records, parsed with `tools.pagoda.spaces.parse`. Colours are MP6's codes; MP8's 4 and 8 have no MP6 meaning yet.

| Colour | Count | Spaces |
|---|---|---|
| 1 blue | 43 | |
| 2 red | 12 | 8 14 19 27 32 37 41 49 66 83 84 91 |
| 3 green | 6 | 28 47 70 90 93 96 (each with its own flag, see below) |
| 4 (MP8 Lucky) | 2 | 20 (left aisle), 21 (top row, between two hotels) |
| 6 DK / Bowser | 2 | 15, 61 |
| 8 (probably free Candy) | 2 | 2 (bottom street), 22 (top street). Kept: MP6's orb space code; see below |
| 9 shop | 2 | 40, 92; keeper nodes 87, 86 (type `0x20`) |
| 0 (not a space) | 30 | path nodes, junctions, hotel and crosswalk points |

- **Same scale as MP6:** neighbouring spaces are about 397 units apart (MP6's 360-415), x -3795 to 3795,
  z -3277 to 3114, so positions are used unchanged.
- **Start:** 26 (type `0x8000`), at the raised start area with 55 and 97.
- **Junctions:** 35, 40, 65, 81, 92 (two links each).
- **Hotels (5):** colour-0 nodes with flags 1-5 are the bellboy points that a passing player triggers.

| Hotel flag | Pass node | Position | Front space (flag `n << 17`) |
|---|---|---|---|
| 1 | 38 | centre | 72 |
| 2 | 6 | bottom left | 4 |
| 3 | 13 | top left | 78 |
| 4 | 33 | top right | 42 |
| 5 | 56 | bottom right | 57 |

  The front spaces are probably the taxi's destinations ("I'm headed straight to a Hotel").
- **Where the hotels stand** (`w05dll` `data+0x3F44`, seven xyz triples, used by `0xC54`, `0x6760` and `0xF900`;
  creation passes 0 for the rotations): hotels 1-5 at (0, 30, -850), (-2040, 30, 2100), (-2380, 30, -3800),
  (2380, 30, -4130), (2040, 30, 2100); the secret ones at (-6180, 30, -3800) and (6510, 30, 2100). Each hotel model is built at its own origin (door at +z, z = 290), and
  the marker model (file 21) has no lot markers: `hotelnoko` (2660, 50, 175), `luckyl` (5810, -450, -8530), `luckyr`
  (90, -500, 8550), `start` (0, 33, 2110), `oudanoku` (5035, -30, -375), `oudantemae` (935, -30, 325), `naka`, `oku`,
  `temae`.
- **Secret hotels (2):** node 99 (flag `0x1000000`, top left, linked to 41) and node 98 (flag `0x2000000`, bottom
  right, linked to 51). They are off the walking route; the Lucky spaces lead there.
- **Crosswalks (6):** each is a path space plus two street-level nodes (y = 2), sharing one flag: `0x4000` (10, 77,
  62), `0x6000` (15, 76, 63), `0xA000` (48, 75, 64), `0xC000` (20, 79, 68), `0x10000` (35, 73, 34), `0x12000` (82,
  74, 24). They are walked through like ordinary nodes; the flag is probably for stopping traffic.
- **Green spaces and their flags:** 28 `0x1000`, 47 `0x80`, 70 `0x100`, 90 `0x820`, 93 `0x10`, 96 `0x40`.
  - **Read from MP8's dispatcher** (`.text 0x99B0`, 2026-11-30): crane 96 (`0x40`) and 47 (`0x80`), the two sides of
    the building site; Bandit 90 (`0x800`) and 28 (`0x1000`); Darts 93 (`0x10`); taxi 70 (`0x100`). Kind 4 (Lucky)
    runs the taxi's drive.
- **Counts versus the wiki:** red 12, green 6, DK/Bowser 2 and Lucky 2 match. The wiki's 54 blue does not (43 + 2
  colour 8 = 45).

### The converted table (`tools/koopa/spaces.py`)

- **Flags are MP8's**, so the REL can tell hotel points, front spaces, crosswalks and green spaces apart. The DOL only
  tests space flags against a mask its caller gives, and the other boards' flag hooks are off outside their own RELs.
- **Lucky** (colour 4, which MP6 would run as a Miracle space) is a "?" space (kind 3) flagged `0x80000000`
  (`MASU_LUCKY`).
- **Colour 8** (spaces 2 and 22) stays an orb space (the user's choice). MP6 and MP7 use the same colour codes, where
  8 is the orb space, so it is most likely MP8's free Candy spot (bank 26: "You'll also get Candy by finding it
  around the board"; bank 19: "a Candy power-up when you pass through here"). Read from the data and text, not from
  MP8's code.
- The shop keepers are moved (section 12). There is no Star space (section 12, "Phase 4").

## 5. Text

English is `mess/messdata_eng.bin`. **Bank 24 is the board** (91 records). Bank 14 is the how-to pages, and bank 19
has the "Nearby hotel" guide. Records have MP7's header (`00 FF 00 FF`) and mostly MP6's codes (`0x10` space, `\` apostrophe, `=` hyphen);
`0x1B` starts each line and `0x1C nn` opens a record. `mp8.decode_text` reads them. Bank 26 is the general how-to,
including what each space does.

**Bank 24 is MP6 bank `0x4D`** in every `messdata*.bin` (record numbers unchanged; `koopa.h` `MES(n)`), converted by
`tools/koopa/text.py` from MP8's file of the same name: MP6's window header, `0x19` numbers as inserts, MP6's button
pictures, MP8's line breaks. Records 59 and 69 (the DK / Bowser flip) are empty and two English typos are fixed. The
`0x1C` byte that names the speaker and mood is dropped: the phase that shows a record picks the MP6 portrait, and adds
the 4-space indent portrait lines need. Some records are empty in some languages in MP8 itself (11 in French and
German, for one).

What bank 24 covers, in order:
- 0-33: investing, pulling coins out, owner changes, growing and downsizing, 100-coin full ownership, and equal bids;
- 34-41: Koopa Darts;
- 42-47: the Bandit;
- 48-52: the taxi;
- 53-60: DK;
- 61-69: Bowser;
- 70: "I just dug this sucker up" (probably the crane);
- 71-83: the rules intro;
- 84-90: Star Battle Arena lines, and the equal-bid rule.

## 6. Code and tools: `dll/w05dll.rel`

- `.text` 0x1B45B0 bytes, then `.ctors`, `.dtors`, `.rodata` (0x4F64), `.data` (0xE898), `.bss` 0xBD4.
  `w05dll.bin` next to it is a zlib copy of the same REL.
- **Each MP8 board REL links the whole board engine** (C++: `CBoard`, `CBoardCore`, `CMasuMan`, `CCamera`,
  `game_object.cpp`, `board_status.cpp`...). That is why all of them are 2.1-2.3 MB. MP6's and MP7's C `mb*` names do
  not apply, and there are no symbols.
- **The board's own code:** hashing every function (branch offsets and 16-bit immediates masked) against the other six
  board RELs leaves **109 functions (0x20844 bytes) unique to w05**, nearly all at `.text` 0xA0-0x1FB10, with a few
  small ones at 0x20300, 0x23160, 0x24008, 0x24164, 0x246C4 and 0x41264. Offsets in this doc are `.text` offsets.
- Bank 24 message ids are built as `lis 0x18` + `addi record`; data numbers as `lis 0x13F` + `addi file`.

```powershell
python -m tools.scripts.mp8_dump archive          # also: spaces, text 24, extract w05 DIR
python -m tools.scripts.mp8_rel_dis 0xb0c8        # the function there, references named
python -m tools.scripts.mp8_rel_dis --messages    # which function shows which line
python -m tools.scripts.mp8_rel_dis --unique      # the board's own functions
python -m tools.scripts.mp8_rel_dis --xref 0xe124 # callers and pointers
```

capstone prints some Wii paired-single words as unrelated instructions (`xs...`) or `.word`; ignore them.

### Function map

| `.text` | What |
|---|---|
| `0xC54` | Board setup (`world-05 setup`): loads the archive's files |
| `0x6760`, `0x73C0` | Rules intro; "where's the nearest hotel" |
| `0x9255C` | Number of players (engine) |
| `0x33EDC` | `random(n)`: 0 to n-1 |
| `0xA3A0` | Picks a random hotel and finds its node |
| `0xA460` | Clears investments, darts prize = 10. `0xA4BC` / `0xA4C8` set / get the prize |
| `0xA4D0`, `0xA4E4` | One player's investment in a hotel; the hotel's total |
| `0xAFA0` | Ranks the players in a hotel (ties: lower player number first) |
| `0xB0C8` | Hotel level |
| `0xD214` | Investing: the window, the CPU's choice, the equal-bid refusal (message 90) |
| `0xE124` | **The only writer of investments:** adds a signed amount |
| `0xF900` | Hotel grows or shrinks (messages 26, 28) |
| `0x11EB4`, `0x126D0`, `0x12A5C` | Event changes (virtual functions); the first two nudge by 1 to avoid ties |
| `0x12188` | Looking at a hotel (messages 30-33) |
| `0x12F70` | Bandit |
| `0x15774` | Taxi |
| `0x17C44` | Koopa Darts |
| `0x18BC4` | Crane |
| `0x99B0` | Which event a space runs, by kind and flag (section 4) |
| `0x19488` | DK |
| `0x1C208` | Bowser |

The hotel object holds a pointer at `+0x27C` to the investments: **one byte per player per hotel**,
`bytes[hotel * 4 + player]`, 7 hotels, then the darts prize byte at `+0x1C`. Hotel indices 0-4 are the street hotels
(space flag minus 1), 5 and 6 the secret ones.

## 7. Music

`sound/stream/MP8_MU*.brstm` and `MP8_JN*.brstm`. The theme is **`MP8_MU107.brstm`**, found by cross-correlating the
user's recording against every track (0.999); 32 kHz, loops from 3.14 s to 61.91 s. `VGAudioCli` reads BRSTM, so the
track converts exactly and its ADPCM goes into `MP6_Str.pdt` as it is (`koopa_identity`). This is the method for any
board whose game stores BRSTM or another format VGAudio reads.

## 8. Rules

### Read from the code

Read from the disassembly, not compared with the running game. `N(x)` is `random(x)`, 0 to x-1.

| Rule | Detail | Function |
|---|---|---|
| Levels | By the hotel's **total** investment, all players: under 20 = 1 Star, 20 or more = 2, 50 or more = 3. The secret hotels are always 3 | `0xB0C8` |
| Owner | The player ranked first in that hotel | `0xAFA0` |
| Cap | 100 coins per player per hotel; nobody else can invest once the owner has 100 | `0xD214`, `0xA56C` |
| Coins only go in | The input starts at 0 and never goes below it, and records 11-14 (pulling out), 79-80, 3-5 and 22 are referenced nowhere, so they are taken to be cut | `0xD214` |
| Stars | An owner has as many Stars for a hotel as its level (read from bank 24's wording, not from the code) | records 73, 78, 81 |
| Equal bid | A new total equal to the owner's is refused (message 90) | `0xD214` |
| Amount | Chosen in steps of 1 (a held button repeats), limited by the coins held and the cap | `0xD214` |
| CPU, nobody in yet | Puts in all its coins (up to 100) | `0xD214` |
| CPU, already owner | Tops the total up to 50, else to 20, if it can afford it; else `N(coins) + 1` | `0xD214` |
| CPU, not owner | If its coins exceed the lead of a player ranked above it, puts them all in (cap respected) | `0xD214` |
| Event changes | Where an event would leave two players equal, the amount is moved by 1 | `0x11EB4`, `0x126D0` |
| DK | A random street hotel whose **top investor** has under 100; a secret one only when no street hotel qualifies; none, and record 54. Adds **20** to the player, or `100 - own` when they already have over 80, through `0x11EB4` (below) | `0x19488` |
| Bowser | A random street hotel with coins in it; a secret one only when no street hotel has any. **-10 from each investor** (not below 0) | `0x1C208`, `0x12A5C` |
| Bowser bailout | When **no hotel has any coins** (the code counts hotels, though record 62 speaks to the player), the player gets **10 coins** (records 62-64) | `0x1C208` |
| One player's event change | Caps the player at 100; a gain that would leave them equal with the leader gets 1 more, a loss that would leave them equal with the second-placed player (above 0) 1 more taken | `0x11EB4` |
| Bandit | **Street hotels only.** In each where another player has coins, the victim is the top investor (the second when the player is top) and the steal is `their amount - next player's - 1`; the largest wins (at random among equals), **at most 30**. The coins go to the player; with none to take, record 47 | `0x12F70` |
| Darts | Prize starts at **10**, +10 on a miss up to **60**, back to 10 after a win | `0x17C44`, `0xA460` |
| Crane | `N(2)`: **10 or 20** coins | `0x18BC4` (table `data+0x46E0`) |
| DK / Bowser flip | After DK, DK spaces become Bowser spaces, and back after Bowser. **Not used here** (section 9) | bank 26 |
| Blue / Red | +3 / -3 coins in MP8. MP6's own values apply here | bank 26 |
| Lucky | "Sends you down a secret path" | bank 26 |

### Not yet read from the code

- Looking at a hotel (`0x12188`, records 30-33): reached only through a vtable (`data+0x48BC`), so when it runs is not
  known. Not ported.
- Which of the Bandit's two opening lines (42, 43) MP8 picks; the port says 42, the one in the recording.
- The secret hotels' first price (wiki: 1 coin).
- The taxi's GwSystem bit and flag that limit it to three hotels (section "The taxi and the Lucky drives").
- Darts odds, the CPU's throw, and whether CPU level changes any of the above.
- Whether DK ever gives 30 (the wiki says "20 or 30"; only 20 was found).
- Duel and team variants (the code branches on them).

## 9. Decisions (the user's, 2026-11-29)

| Topic | Decision |
|---|---|
| Stars | **Hotels only, as MP8:** no Star space. Investing, ownership, levels, takeovers and the secret hotels as MP8's code has them |
| Other Stars | **Loose Stars on top:** a player's total is hotel Stars plus Stars won or lost through MP6 effects (Duels, bonus Stars). A Star taken is simply taken, even from a player whose Stars all come from hotels; the hotel keeps its owner and level, and losing it later never takes the total below 0 |
| DK and Bowser | **As MP8 (phase 6):** they change coins invested, not Stars directly. The user expects Duels on the last five turns to be the only way Stars are lost (not checked) |
| Night | A night look (tint, lit windows if the model allows) and MP6's DK by day / Bowser by night on spaces 15 and 61. **MP8's DK-to-Bowser flip (section 8) is not used** (user, 2026-11-29). Bank 24 records 59 and 69, which announce the flip, are dropped or reworded |
| Lucky spaces | MP8's routes to the secret hotels, with their own picture in the free `bmasu.bin` atlas cell 11 (a flag-based draw hook like `pinball_friend`'s) |
| Orb spaces | Spaces 2 and 22, MP8's colour 8 (user, 2026-11-29); more blue spaces may be picked later. Orbs also from the two MP6 shops |
| Rules | As MP8's code says: amounts, odds, CPU logic |
| Event scenes (2026-11-30) | As MP8 shows them (section "Phase 6"). DK and Bowser: the cab drives in, then a crossfade to the hotel, played by MP6's DK and Bowser with MP8's cabs. Bandit: 3D. Crane: a trimmed model standing all game. The taxi and Lucky drive the streets. No ambient traffic. Darts waits for a recording |

## 10. Numbers for board 13

From `tools/lib/extra_boards.py`, `apply_party_pages_patch.py` and `apply_clone_board_patch.py` (2026-11-29):

| Piece | Board 13 |
|---|---|
| REL | `dll/w09dll.rel` from `src/REL/w09Dll/` |
| Overlay | `0xF0`, an empty slot: no vanilla stub was left. `clone_board.point_overlay` fills an empty row for a board with no `stub_path`; the minigame ports use 131-170 and a test keeps them below |
| Board select | Page 2 slot 2; `mdparty.bin` files 261-263; banner files `0x3C`-`0x40`; description bank 2 record 17 (the last empty one) |
| Message bank | `0x4D` (done, `koopa_archive`) |
| Logo / name card | `board*.bin` file 193 |
| Welcome line | bank `0x2C` record 21 |
| Results label | bank 8 |
| Orb list | `capsule.bin` 91 (the table has room for one more board) |
| Music | `MP6_Str.pdt` track 145 |
| Data dirs | 303 (`w09.bin`) and 304 (`w09p.bin`), the first free rows after Pinball's; path strings at `0x80303960` and `0x80303970` |
| Character motions | From file 130 if any |
| DOL code | Section 21 is full. Section 22 (text slot 6, `0x803039A0`, `koopa_hooks`): the DK / Bowser landing hook at `+0x0`, the Lucky picture's hook word and cave at `+0x30`, the coins test word at `+0xF0`; `+0x60`-`+0xF0` free. No section slot is left |
| Saved state | `GwSystem.boardWork`, 32 bytes. MP8's own layout fits: 28 bytes of investments plus the darts prize byte (29), leaving 3. The port: investments 0-27, darts 28, 29-31 free. The coins taken are in `GwSystem.flag` group 4 (section 12, "Coins in the final five turns") |

The registry row, the board select row, the two archives, the message bank and the REL exist. The board loaded and played in phase 2.

Phase 7 (built 2026-11-30; the user confirmed the whole test list in Dolphin the same day) gave it its own identity:
- **Music:** MP8's theme is `sound/stream/MP8_MU107.brstm` (the user's recording matches it, correlation 0.999);
  32 kHz, loops from 3.14 s to 61.91 s. Its ADPCM channels go into the PDT as they are.
- **Pause logo and opening name card:** the user's MP8 board card (one sprite for both).
- **Board select:** the user's render of the board (icon and half-discs, night tinted), and MP8's logo lettering on
  one line as a 320-wide banner bank (`select_art.add_bank` takes a wider second bank).
- **Welcome line, results label, orb list** (`koopa_identity`).
The user's pictures are in `src/orig/koopa/`: `render.png`, `card.png`, `logo.png`. The select picture's night half is a
tint of the render; the board's own night look is below.

### The night look (done: the user confirmed it in Dolphin, 2026-11-30)

`src/REL/w09Dll/night.c`; by day nothing changes. Most of MP8's materials are unlit (map: 343 vertex colour, 90
material colour, 57 lit), so lights alone would leave the town in daylight. At night:
- unlit scenery has its vertex colours and material colours scaled in memory as each model is made
  (0.45, 0.52, 0.82): map, crane, hotels and their fountain and bellboy card, shop and stand, taxi, DK/Bowser cab;
- lit materials and the characters follow the ambient colour and the two board lights (0.55, 0.62, 0.92);
- the sky is navy (14, 22, 60). No stars, no lit windows.
Not tinted: owner faces on the signs, the coin panel and amount box, the street coins and the spaces (all to stay
readable). A new piece of scenery needs a `KoopaNightTint` call. The user kept this strength.

## 11. Risks (as planned on 2026-11-29, with what happened)

Kept because the next port from a bigger machine meets the same ones. Outcomes in **bold**.

1. **Memory.** The map is 3.2 MB decoded (MP6's are 0.4-2 MB), each hotel 0.6-0.7 MB, and up to 7 hotels can stand at
   once. The MP6 heaps are fixed (`src/game/malloc.c`, US sizes; the experiment logs the PAL ones): model 11 MB, DVD
   5 MB, general 2.1 MB. **A whole archive is read into the DVD heap** while it is open. All of `w05.bin` recompressed
   with zlib is 4.17 MB, so a single archive would nearly fill it: keep only the files used, or split them over several
   data dirs (the experiment's archive is 1.9 MB). If models don't fit in the model heap: re-encode through
   `tools/lib/hsf_write.py` with fewer vertices, split the map, or load hotels as needed. **Measured (section 12):**
   as they were, only three hotels fit; textures are now compressed and hotels of a level share one model.
   **Outcome: the main cost of the port. Two archives, CMPR and halved textures, a trimmed and merged map, shared
   models, event models loaded per event; in play the model heap sits near 8.5 MB of 11 MB.**
2. **HSF details.** Same version and record sizes, but MP8 may set material or attribute flags that MP6 draws
   differently, and the map has twice the faces of MP6's largest checked (section 3). **Outcome: MP8's models drew
   as they are; only the night look needed to know their material modes.**
3. **C++ engine code.** Without symbols and with vtables, tracing is slower than MPDS's overlay was. **Outcome:
   message ids and data numbers (section 6) led to every event; one function reached only through a vtable (looking
   at a hotel) was left unported.**
4. **CPU routes.** MP6's CPUs head for the Star; with no Star, a junction hook must point them at hotels.
   **Outcome: `mbBranchComStarHookSet` (section 12, phase 5).**
5. **The overlay slot.** This is the first extra board in an empty slot rather than a vanilla stub, above the vanilla
   overlay count. The decompiled DLL loader keeps no table of that size (`omDLLinfoTbl` is by loaded module) and the
   minigame ports run above the count, but no board has yet ([board-tables.md](board-tables.md), open question).
   **Outcome: works (phase 2).**
6. **Board select memory.** The menu once ran out of memory with extra pictures; this is a third board's set.
   **Outcome: fine with C8 pictures and a wider banner (phase 7).**

## 12. Build and test log, phase by phase

What was built in each phase, what each Dolphin test showed and what changed after it. Later entries supersede earlier
ones; the status table at the top is the summary.

### Phase 2: the experiment

`koopa_archive` builds `data/w09.bin` (converted spaces, MP8's map and 1/2/3-Star hotels, Snowflake Lake's shopkeeper,
a view-board mesh) and `src/REL/w09Dll/board.c`. In the experiment:

- MP8's Lucky and colour-8 spaces are blue, every space flag is cleared, and space 54 is a fixed Star space.
- The green spaces do nothing.
- **Z** on any controller adds one hotel (7 in all) at MP8's positions (section 4).
- Dolphin's log gets `Tycoon Town mem [when] heap: used N of M KB, largest free K KB` for the five heaps: before the
  board, after the map, after setup, about 10 s into play, and after each hotel. `Tycoon Town mem [peak] model` is
  printed whenever the model heap gets 64 KB higher than before.
- Hotels are lost when the board reloads after a minigame (nothing is saved yet).

#### First test (user, 2026-11-29, MP8's models as they were)

- Fine: board select, the board loading (so an empty overlay slot works, risk 5), the map, characters, frame rate,
  scrolling and view board. Not tested: junctions, shops. Not looked at: how the hotels draw.
- Model heap (11264 KB): 451 before the board, 4786 after setup (the 3.2 MB map costs about 4 MB with its display
  lists), 8891 in play. Hotels 1-3 took it to 11062 (197 KB free). Hotel 4, a second copy of the 1-Star model, failed
  to allocate 631,584 bytes (the decoded file), and the null model gave Dolphin's invalid access warning.
- DVD heap (5120 KB): 2745 used in play, 2257 free. A hotel load reads the whole 1.9 MB archive and takes about 1 s.

#### Phase 2b: fitting the hotels

- **Shared copies:** `mbObjCreate(dataNum, motions, 1)` keeps a hidden master per data number and links every
  instance to it (`Hu3DModelLink`: shared vertices, textures and display lists). Read from `0x801687F4`.
- **Compressed textures:** `tools/lib/hsf_textures.py` turns 16-bit and palette textures into CMPR (partial alpha is
  kept as it is). Decoded sizes: map 3136 to 2608 KB, hotels 616/696/645 to 435/529/512 KB.
- A first copy of a level is skipped, with a log line, when the largest free model block is under 900 KB.

#### Second test (user, 2026-11-29)

- Memory, five hotels: no failure. The 2nd and 3rd levels cost 725 and 694 KB, shared copies 26 and 34 KB, and the
  model heap was at 10203 KB with 1060 KB free. Hotels 6 and 7 are not in the log sent.
- Hotel floors flickered where they meet the pavement (z-fighting): the models have faces at y 30, the map at 30 and
  32. The experiment then placed hotels at y 3.

#### Third test (user, 2026-11-29)

- All seven hotels loaded: model heap 10260 KB used, 1003 KB free.
- A hotel stood out on the road (the positions were guesses), and the shop arrow flickered where it met the shop.
- Changed for the fourth test: hotels at MP8's x and z with y 33, and the shop keepers moved out to 420 units and
  up 20 (`tools/koopa/spaces.py`).

#### Fourth test (user, 2026-11-29)

- Hotels look good and the shop arrows are fine.
- Still not checked: junctions, buying at the shops, the model heap peak during orbs and DK/Bowser.

Verified without the game: the DOL's overlay row `0xF0` and data dir 303, and for 2b that `apply_all.py --from
koopa_archive` changes only `w09.bin` and `w09dll.rel` and a second run nothing. Board 13's steps have only been run
on an already built tree, **not from a fresh build**.

### Phase 3: archive and text

The same experiment REL, on the new layout:
- The board comes from `w09.bin`; each **Z** hotel is read from `w09p.bin`.
- Landing on a green space shows record 34, then the choice of record 1 with a number inserted and the button help of
  record 15. The answer does nothing.
- Landing on a Lucky space (20, 21) shows record 47.

Verified without the game: the DOL's dirs 303 and 304, bank `0x4D` and the converted flags read back from the built
files, `apply_all.py --from koopa_archive` changing only this step's files and a second run nothing.

#### Phase 3 test (user, 2026-11-29, before spaces 2 and 22 became orb spaces)

- Fine: the board loading, Z hotels from `w09p.bin`, both text samples (fit, number, button pictures), the Lucky
  message, the junctions, buying at both shops, and the bottom-right shop beside its hotel.
- Heaps after 3 hotels: model 10067 of 11264 KB (1196 KB free), DVD 2018 of 5120 KB (2984 KB free).
- **Secret hotels not seen.** The view-board area was the space positions plus 600 (x to about 4400), and the secret
  hotels stand at x -6180 and 6510. Changed afterwards (checked with phase 4): the area now reaches them
  (`spaces.view_positions`). MP8's map has scenery to about 12000 each way and is loaded whole, so this costs nothing.
  In the experiment they are only there after the 6th and 7th Z.
- **Open:** in one run, after an orb was used: `HuMem>memory free error. 80623160( call 8003af64)`. The caller is
  `omDelObjEx` (`0x8003AEA4`) freeing an object's `data` pointer, which was not a heap block. The orb was the **Metal
  Mushroom**, and the screen jittered a bit. Whose object, and whether other boards do the same, are not known. The
  engine skips such a free and carries on. The user: leave it for now.

### Phase 4: the board skeleton

`src/REL/w09Dll/board.c` and `hotel.c` replace the experiment: no Z hotels, text samples or Star space. The seven
hotels stand from the start, street hotels at 1 Star and secret ones at 3, with MP8's team versions in a team game
(`GwSystem.tagF`). The board archive is closed before the play archive is read for them.

An unowned hotel is a 1-Star building in MP8 too (`0xB0C8` gives only 1 to 3, and setup calls it with nothing
invested), but it counts for nobody: players start on no Stars (confirmed with the user as the wanted behaviour).

**Test (user, 2026-11-29):** "everything seems fine". A Tag Battle and the `Tycoon Town mem` lines were not reported.

What the engine does on a board with no Star space (read from the PAL DOL):

- A Star is only sold from a Star space (`mbev_MasuMove` / `mbev_MasuStop` call `mbev_StarMasu`), so none is.
  `mbev_CapHanachan`, a board event and not an orb, would call it on the player's own space: never call it here.
- The opening's Star tour (`mbStarMapViewProcExec`) skips when there are no Star spaces.
- View board's R asks `mbScrollStarFindFuncSet`'s function: here the nearest hotel pass point
  (`mbMasuFind_MAttrIdGet(from, 0x7)`).
- CPU searches for the nearest Star (junctions, orb use, the shop) find none and carry on. Snowflake Lake has no Star
  space either.

**CPU routes (for phase 5):** `mbBranchComStarHookSet(func)` gives a board its own junction choice,
`func(player, count, links, mode)` returning an index. But the mod's `cpu_landing` hooks the start of
`BranchComChoiceGet` (`0x801EF484`) and may choose before the board's hook is asked.

### Phase 5: the hotels

`src/REL/w09Dll/`: `hotel.c` (coins, owner, level, models, signs), `invest.c` (passing a hotel, the CPU), `wager.c`
(Pinball's amount box with a third digit), `intro.c` (the opening's explanation).

- **Passing** (`mbev_MasuMoveEndSet`, space flags 1-5): the bellboy offers as MP8 does. A panel of screen sprites (`panel.c`, `tools/koopa/panel_art.py`) shows everyone's coins there,
  owner first. Up/down choose the coins, A pays, B leaves.
- **Bellboy** (user's choice, 2026-11-29): a flat card, MP6's Koopa Troopa portrait behind a drawn desk
  (`tools/koopa/bellboy_card.py`), standing at every hotel's `nokonoko` marker all the time, the two secret ones too (user, 2026-11-30) (the offsets are in `hotel.c`: read at board setup with
  `Hu3DModelObjPosGet` only one hotel showed him, probably because the models' pose is not calculated yet). MP8's 3D bellboy
  (files 36-46) is left out.
- **State** is `GwSystem.boardWork`: byte `hotel * 4 + player` = coins invested (a team's under its first player),
  byte 28 = the darts prize (set to 10, unused until phase 6), 29-30 the street coins taken (`coins.c`), 31 free. Level, owner and Stars follow from it.
- **Stars** are given and taken as differences (`KoopaHotelChange`, `mbPlayerStarAdd`), so nothing else is stored.
  Phase 6's events should change coins through `KoopaHotelChange`, with a signed amount.
- **Models:** a level change fades out, kills the old models first and loads the new ones; level 3 has MP8's fountain.
  The owner's face hooks onto `hNNkanban` (`hNNbkanban` for the partner). `mbObjHookSet` zeroes the child's position,
  so the face is lifted after hooking.
- **CPU:** MP8's choices (section 8). At junctions `mbBranchComStarHookSet` takes the branch with the fewest steps to a
  hotel the CPU would pay into. That choice is this mod's, not read from MP8, and the mod's `cpu_landing` patch still
  chooses first when a roll can end on one of its spaces.
- **Text** (`tools/koopa/text.py`): portrait indents, team names as two inserts, "coins" in English, and records 91
  and 92 (the offers for 1 coin) added to bank `0x4D`. The portrait indent is `messages.INDENT` (`0x20`), not spaces
  (`0x10`): with spaces the portrait hid the start of each line (user, in Dolphin).
- **Signs:** the hotels' placeholder textures ("dummy 1" to "dummy 4") are blanked, and the face is a filled disc 150
  units across, sized from a screenshot to fill the sign's circle.
- **Archive:** `w09p.bin` gains the amount box, its digits and 13 faces drawn from `board.bin`, the coin panel's sprites
  and the bellboy's card (73 files).
- **Memory (second test):** the first phase 5 build ran out of model memory in play (peak 10989 of 11264 KB, 146 KB the
  largest free block, then an allocation of 173 KB failed; an orb use or the pause menu). Since then: the 3D bellboy is
  replaced by a card, the map loses its pieces wholly outside x -7500..7500, z -6000..5000
  (`tools/lib/hsf_trim.py`), and the map's and hotels' textures of 128 pixels and more are halved
  (`hsf_textures.halve`). The user chose both. Then the map's and hotels' repeated texture coordinates and vertex
  colours were merged (`hsf_trim.merge`, same picture: every face corner reads the same values): the map file 1730 to
  1384 KB, a hotel level 85-127 KB smaller. What is left to shrink is mostly the face records (527 KB of the map,
  48 bytes each, read at every draw). How much all this frees, and whether gaps show at the edges, is not yet
  seen in game.
- **Memory (turn 4, one hotel at 2 Stars, user's log 2026-11-30):** model heap 8294 KB in play, peak 9037 of 11264,
  the peak just after the amount box opened. Its 30 digit models were separate copies; since then they share data.
- **The MP8 differences:** the speaker is MP6's Koopa Troopa portrait and the host is MP6's guide; MP8's animated
  ranking window is the panel.

Verified without the game: `apply_all.py --from koopa_archive` changes only `w09p.bin`, `w09dll.rel` and the message
files, a second run changes nothing, and the tests and lint pass. Phase 5's own test list
([the plan](../../plans/koopas-tycoon-town/README.md)) has not been reported item by item; the phase 6 tests played on
it. Guesses made when it was built, to check there: window and line widths, the new panel, the camera framing, the bellboy's motion (file 37
is taken to be idle), the faces on the signs (also after the camera has been far from the middle of the board), the
amount box with 3 digits, and the model heap with level changes and the bellboy loaded.

### Phase 6: the events as MP8 shows them

Storyboards from the user's recordings of MP8 (2026-11-30, the `.mp4` files in the repository root, not tracked; read
from frames at one per second). `taxi.mp4` and `taxi-other-version.mp4` are the two **Lucky** spaces; the taxi is
`actually-taxi.mp4`. No darts recording yet. These describe what MP8 shows; the rules are in section 8.

| Event | What happens on screen | Models seen |
|---|---|---|
| DK (space 15) | DK's yellow cab drives in along the road beside the space and stops; DK gets out, beats his chest, the guide says record 53. **Crossfade** to a hotel front, where DK stands on a yellow arrow beside the bellboy. The bellboy says DK has invested; the coin panel adds 20 (one count-up). Owner change and growth play as for investing (sign, "now owned by", the new model). Crossfade back: the cab is parked beside the space, "You got 2 Stars!", Star +2 | DK (3D, animated), DK's cab |
| Bowser (space 61) | Same shape: the purple cab drives in, Bowser gets out and speaks (record 61). Crossfade to the raided hotel; the panel takes 10 from each investor, one by one. "The owner is still ...", the hotel shrinks a level (crossfade between models), Star -1 for its owner. Back at the space Bowser speaks again, gets in and **drives off** | Bowser (3D), Bowser's cab. **He drives it himself: no propeller driver** |
| Bandit (green) | He peeks out from behind a wall beside the space, steps out, speaks (record 42 and on). Crossfade to the hotel: he runs in, a short fade to black, he runs out. The panel takes the stolen coins from the victim. "The owner is still ...". Back at the space: coins pop out over the player, "+9", then his goodbye line | Bandit (3D, several motions). The bag was not seen |
| Crane (green 93 / 96) | Camera low at the crane, which already stands on the map (it is in the background of the DK and Bowser scenes). Record 70 from a Koopa portrait, the crane's hook sways, a coin falls on the player, "+10" | The crane (scenery), a coin |
| Taxi (green 70) | The blue taxi pulls up with its Koopa driver, "Hop in! I'm headed straight to a Hotel!", "Buckle up!". **It really drives**: a chase camera behind the taxi along the streets, turns, crosswalks and smoke. It pulls up at a hotel's front space, the player gets out dizzy and is given a coin ("+1"), and the taxi skids off | Taxi, driver Koopa (sitting), smoke |
| Lucky (20 / 21) | The same taxi and driver, with different lines ("a place in town where the streets are paved with gold"). It drives through the streets to a **street lined with large gold coins** and drops the player on a space there, beside a 3-Star hotel (the secret hotel). Two recordings, one from each Lucky space | Taxi, driver Koopa, gold coins on the path (map or separate model: to check) |

What follows for the port:
- **Only the taxi and Lucky drive along streets.** The DK and Bowser cabs only drive in and out beside the space, and
  the move to the hotel is a crossfade. One drive routine serves the taxi and both Lucky routes.
- **DK and Bowser themselves are 3D** and aren't in `w05.bin`. MP6's own DK and Bowser models can play them.
- Files 58-59 (the propeller character) and 60-62 (`mnHcco`) appear in none of the scenes, so they're left out
  unless the code says otherwise.
- The crane stands on the map all game in MP8.

#### Groundwork (2026-11-30)

- **DK and Bowser go to the REL.** `mbev_MasuStop`'s kind-6 case calls MP6's DK event (`0x801D4D80`, event 0x2C) or
  Bowser's (`0x801D4E24`, 0x2B), with no board hook. `koopa_hooks` adds DOL section 22 (text slot 6) with a hook word
  and a cave at `0x80176AE0` (after the case's "events off" check), which calls the word when it is set. The REL sets
  it to `KoopaDkBowser` in `BoardInit` and clears it in `_epilog`. `pinball_friend`'s cave later in the same case
  still runs on board 12.
- **`dkbowser.c`** has MP8's rules and records (section 8) without the scene: DK speaks, the camera goes to the
  chosen hotel, the bellboy says record 57, the coins change (`KoopaHotelChange`), the camera returns, and the guide
  thanks DK. Bowser does the same with all investors at once (`KoopaHotelChanges`, which settles the owner and size
  once, as MP8 shows), or gives the bailout. The event records (34-70) now get the portrait indent.
- **File 64 is the secret streets,** not a drive: nodes 18 and 19 (flags `0x200`, `0x400`, the two at the far ends)
  start them. Their hotel points are nodes 12 (flag 6, hotel 5) and 2 (flag 7, hotel 6), and they end at street
  level beside main spaces 99 and 98, which lead to 41 and 51. The Lucky code looks up flags `0x200` and `0x400`
  (`data+0x44F8`). The secret streets stay inside the trimmed map (x up to 7500).
- **The drives are in the REL's data** (found 2026-11-30; this doc first said the taxi had none): see "The taxi and
  the Lucky drives".

#### The DK and Bowser cab scenes (2026-11-30; the last fixes not reported)

`dkbowser.c` plays the recordings' shape around the rules above:
1. The camera pulls back over the space. The cab drives in from the left along the road behind it and eases to a
   stop in the near lane, and DK or Bowser jumps out. DK cheers while saying record 53; Bowser talks through 61.
2. A dissolve (`mbWipeDissolveFadeOut` / `In`, MP8's crossfade) moves him to the hotel's door with the camera on the
   hotel. There the bellboy says 57 (DK) or Bowser says 67, the coin panel shows the coins before and after
   (`KoopaHotelChangesShown`), and the owner, size and Stars follow as for investing.
3. A dissolve brings him back beside the cab. The guide thanks DK (60), or Bowser laughs through 68, and he jumps
   back in and the cab drives off. With no hotel to pick (DK: all full; Bowser: no coins anywhere) he says his
   lines by the cab and leaves.

- **Models:** MP8's cabs (w05 18 and 19, 151 KB each with compressed textures). MP6's DK is `donkey.bin` 3 (291 KB;
  0 and 1 are 666 KB). Bowser is `capsulechar1.bin` 0 (332 KB), the model MP6's own DK/Bowser orb events use. All
  are copied into `w09p.bin`, because opening `donkey.bin` (2.2 MB) or `capsulechar1.bin` would take DVD heap the
  play archive needs. The propeller character (58-59) is gone. `w09p.bin` is 1534 KB of its 1600 KB limit.
- **Motions:** told apart by drawing each motion's joints as a stick figure (2026-11-30). DK is `donkeymot` 0 idle,
  3 jump, 4 landing, 6 cheer. Bowser is `capsulechar1` 1 idle, 3 talk (bends and gestures), 13 laugh (head back), 5
  jump (crouch, spring, landing). **Matching frame counts to MP7's does not work:** 2 and 6 are walks and 4 a bow, so
  the first build had Bowser walking on the spot while talking (user, in Dolphin). Which of 3 and 13 reads best as
  talk and laugh is judged from the joints, not yet seen in game.
- **Where:** the road runs along x behind both spaces (space 15 at z -2298, space 61 at z 630). DK or Bowser gets
  out 260 right of the space and 170 towards the road, the cab 240 right of it and 130 in from the road's middle. The
  right, because space 15 has a building on the left that hid half of them (second test). At a hotel they stand 780 in
  front of its middle and 220 to the left (the gardens reach about 700), and an event's camera aims 650 in front of
  the hotel at zoom 2700 (investing's is 2400 on the hotel), so they stand above the message window.
- **Second test (user, 2026-11-30):** Bowser's animations at space 61 are fine. DK at space 15 was half hidden, and both
  were behind the message window at the hotels. Both changed since, checked with a scratch render of the map from the
  scene camera (it reproduced the user's frames), not yet seen in game. That render needs strips and instances: an
  instance's target is the object field at `0x64`, and the target's own transform is not applied (`objReplica`).
- **Found on the way:** the map trim drops instanced scenery (section 14).
- **Memory (user's log, first test):** model heap 8907 of 11264 KB with the Bowser scene loaded (largest free block
  2348 KB) and 7784 KB after it, so a scene costs about 1.1 MB there, about twice the files' decoded size. DVD heap
  unchanged. The memory is released.
- **First test (user, 2026-11-30, Bowser):** the scene ran and the cab's facing was right. Bowser walked on the spot
  while talking, was half hidden by the building at the space and hidden by the trees at the hotel. All three
  changed since; not yet seen. DK not reported.

#### The Bandit and the crane (2026-11-30, seen in Dolphin)

`bandit.c` and `crane.c`, run by `board.c` `Hatena` from the space flags (section 4). Rules in section 8.

- **Crane:** w05 9 stands in the building site all game, in `w09.bin`. Its shape is kept whole (the user's choice);
  textures compressed and halved and repeated data merged: 311 to 188 KB decoded. Its model-heap cost is estimated at
  0.2-0.3 MB, **not measured**. The model is built in world coordinates and carries its animation: idle 320-678 at
  speed 0.2 (MP8 says 680), and per space a swing then the drop (96: 120-260, 261-298; 47: 0-60, 61-90). Camera as
  MP8's: 250 over the player, pitch +10 (looking up), yaw -15 or 70, zoom 1200. Record 70 from the Koopa portrait, 10
  or 20 coins.
- **Bandit:** w05 27, 35 (bag) and motions 28, 30-34 are in `w09p.bin` and loaded for the event only (about 150 KB
  decoded; 29, a walk, is left out). MP8's motion numbers are 1-based over 28-34: 1 idle, 3 run, 4 gesture, 5 run with
  the bag, 6 / 7 the peeks (28's / 90's), as the drawn joints show. Positions beside the spaces and that camera are
  MP8's (rodata `0x4C8`-`0x558`). No portrait on his lines (the user's choice). Bank `0x4D` gains record 93 (45 for 1
  coin) and 94 (42 naming a team).
- **The hotel part is placed by this mod,** not read from MP8: he runs along the pavement 720 in front of the hotel,
  turns in at the door (300), and after a black fade comes out with the bag and runs off. The camera is the events'
  usual one, not MP8's. The bellboy's card is hidden meanwhile, since it stands in the doorway.
- **Hotel doors:** each hotel model carries MP8's animation (sign spin 0-118, door 180-238). Hotels are now held at
  frame 0 without looping (`hotel.c` `HotelStill`); the Bandit plays 180-238. What the engine played before this was
  not looked at. MP8's sign spin on a new owner is not used.
- **Checked without the game:** renders of the map from each scene's camera (the space 90 and crane 47 views match the
  recordings), the build, a second run changing nothing, tests and lint.

#### The taxi and the Lucky drives (2026-11-30, seen in Dolphin)

`taxi.c`, run by `board.c` `Hatena`: the green space with flag `0x100` (70) and the Lucky spaces.

**Read from MP8** (`.text 0x15774`, `tools/koopa/routes.py`):
- w05dll `.data` has the waypoints of every drive (xyz floats; a pointer table beside a length table): **five taxi
  drives** (`0x4490`, 73-141 points), one to each street hotel in the hotels' order, all from beside space 70, and **two
  Lucky drives** (`0x44C8`): from space 20 to the left secret street, from space 21 to the right one.
- Pick-up points: taxi 1 (`0x44B8`), Lucky 10 and 9 (`0x44D8`). Lucky drives stop at points 107 and 113 (`0x44E0`); the
  rest is MP8's drive-off. The chase camera is zoom 1500, pitch -10, 150 over the car.
- A Lucky ride looks up its entry node (flags `0x200` / `0x400`, route records 18 and 19). MP8 leaves the player
  **on** it, beside the first blue space (the user's screenshot), and so does the port.
- The taxi picks one of the five hotels at random. With a GwSystem bit clear or a flag set it picks only 0, 1 and 4;
  that is taken to be a non-party mode and is not ported.

**From the recordings:** the taxi gives 1 coin on arrival and a Lucky ride none (not looked for in the code). Record 48
or 49 at the pick-up, 50 before setting off, 51 near the end, 52 after the crossfade.

**This mod's:**
- The secret streets are in the space table as spaces 100-118 (`tools/koopa/spaces.py` `add_streets`). The Lucky ride
  sets the player's space to the entry node, 117 (left) or 118 (right), colour 0 with nothing linking to it; the next
  step is the first blue space (109 or 100). The streets lead to spaces 99 and 98 and on to the main route.
  Passing nodes 111 and 101 offers the secret hotels like any other (always 3 Stars).
- Speed (55 units a frame, 12 s for the longest), pick-up and arrival cameras, the camera easing round bends.
- No tyre smoke (MP8's `kemuri` hooks), and the car stands still while the player hops in. In place of MP8's dizzy
  landing the player cheers as on a blue space (user, 2026-11-30).
- The driver is w05 47 with its idle (48). None of its eight motions sits; the car hides the legs.
- Lucky spaces draw `bmasu.bin` cell 11, a yellow space with a clover (`koopa_hooks`).

**Memory:** the car and driver are loaded for the ride only, 174 KB decoded between them (taxi textures compressed, the
driver's also halved). Model heap in the user's log (a Lucky ride): 8802 of 11264 KB during, 8537 after, so a ride
costs 265 KB; largest free block 2457 KB during.

**Car sounds (built 2026-11-30, not tested in game):** `carsound.c`, with the user's two recordings as `MP6_Str.pdt`
tracks 146 and 147 (`apply_koopa_car_sounds_patch.py`, `docs/audio.md`). The user's choices:
- Pulling up (DK's and Bowser's cabs, the taxi, a Lucky taxi): the arrival clip from the moment the car appears, left
  to ring out after it has stopped.
- Driving (the ride through the streets, and every drive-off): the engine clip, looped, faded out as the car stops or
  once it has gone. The taxi parked after the crossfade is silent.
- About as loud as other effects (track volumes 120 and 100).

**First test (user, 2026-11-30, a Lucky ride):** the car faced the wrong way and the camera spun. `taxi.c` included
`math.h` before `koopa.h`, so `atan2` was declared under its old name and its result was read as an int. `koopa.h`
now includes it. The compiler gives no warning for this.

**Checked without the game:** scratch renders of the three pick-up and seven arrival cameras (the top right hotel's
view was blocked at pitch -15, so arrivals use -25) and chase views, tests, lint, a second run changing nothing. Past
the secret streets' ends the view is bare ground and sky; the untrimmed map has one more building by the left one.

**Retest (user, 2026-11-30):** a Lucky ride looks right, sky included. MP8 also has coins on the secret streets' blue
spaces ("The secret streets' coins").

#### The secret streets' coins (2026-11-30, seen in Dolphin)

`coins.c`. **From MP8** (recordings and the user): three coins over each of the eleven blue spaces (100, 102-106, 109,
110, 112-114), taken by the first player to run by, gone for the rest of the game. MP8's coin code has **not** been
read (`w05dll` `.text 0x1F464`, keyed on the secret hotel flags, may be related).

**The user's choices (2026-11-30):** collecting does not stop the walk, and a roll that ends on a space with coins
gets them and then the blue space's own coins.

- **Hook:** `board.c` `Passing`, as the player steps onto each space.
- **Engine calls (read from the DOL):** `mbCoinAddDispExec(player, 3, FALSE, TRUE)` adds at once without waiting; with
  `fast` FALSE it adds a coin at a time with sleeps, and with `disp` TRUE it waits for the "+n". The "+3" is
  `mbCoinDispMasuCreate`, which does not wait. `mbCoinObjKill` makes the sparkle and its sound.
- **Coin objects:** the engine loads their models before the board's init (`mbCoinInit`), so they cost no model of
  their own, and frees every coin after the board's kill function (`mbCoinClose`). The model is about 100 units
  across; drawn at 0.7.
- **This mod's:** the cluster's offsets, size and spin, by eye from the recordings. MP8's twinkles are not shown.
- **Saved:** `GwSystem.boardWork` bytes 29-30, a bit a space, cleared on a new game.

**Checked without the game:** the build (only `w09.bin` and `w09dll.rel` change), a second run changing nothing,
tests, lint, and scratch renders of both arrival cameras from the new drop points (they frame the player's node, the
first blue space beside it and the car, as the recordings do, with no gap at the map's edge).

**Test (user, 2026-11-30):** after the Bandit, a Lucky ride and a taxi ride, "everything seems to work well". The
single checks in [the plan](../../plans/koopas-tycoon-town/README.md) were not reported one by one.
**Later:** taken coins stay gone after a minigame and after a mid-game load; turns have been taken from a Lucky drop
point (view board from there not checked); the crane's scene performed well (no memory log).

**Memory (user's logs, 2026-11-30), model heap of 11264 KB:**

| Event | Loaded | After | Cost | Largest free while loaded |
|---|---|---|---|---|
| Bandit | 8710 KB | 8551 KB | 159 KB | 2549 KB |
| Lucky ride | 8816 KB | 8551 KB | 265 KB | 2443 KB |
| Taxi ride | 8855 KB | 8591 KB | 264 KB | 2362 KB |

The highest peak in these logs was 9501 KB (largest free 1654 KB), just after a taxi ride; what raised it is not known.

#### The sky and the coin log (2026-11-30)

- **Sky:** the engine clears to black, which the taxi's low camera showed above the buildings. `board.c` `LightSet`
  sets a plain blue background (the engine sets black before calling it and again after `LightReset`). No clouds, and
  by night a navy one ("The night look").
- **Coin log:** `Tycoon Town coins [new game / board loaded / bandit]` lines list each hotel with coins, and the
  Bandit logs his take. Added after the user's Bandit landing said "nothing happened" with a rival holding 2 Stars
  (`our-bandit-nothing-happened.mp4`). Whether that was the rule or lost investments is **not known**.

#### Coins in the final five turns (built 2026-11-30; start after the announcement not yet tested)

`coins.c`, which now holds the secret streets' coins too. **The user's rule, not MP8's:** when the final five turns
start, three coins stand on every blue, red, green "?", Lucky and DK / Bowser space (not on orb or shop spaces),
taken as the streets' coins are and gone once taken. The streets' taken coins come back; untaken ones stay at three.
76 spaces, 228 coins (65 on the main route, 11 on the streets).

- **List:** generated from the space table (`tools/koopa/spaces.py` `coin_spaces`, `koopa_coin_spaces.h`).
- **Start:** `turnMax - turnNo < 5` and save flag 3, which the game sets after the final five's announcement
  (PAL: the code that calls `0x80200D3C`; `flag.h`'s names are US). Polled each frame.
- **Saved:** group 4 of `GwSystem.flag` (`GwSystem` + `0x23E`, 16 bytes a group): bytes 0-14 a bit a space id, byte
  15 set once the streets were refilled. Flag groups 4-7 are used by no flag call found in the disassembly (immediate
  ids are all in groups 0-3) or in this repository. This replaces `boardWork` bytes 29-30, now free.
- **Cost:** no new model. The engine keeps coins in blocks of 64 (`0x1144` bytes each, general heap), about 18 KB
  for 228. Every shown coin is drawn every frame, with no culling (`0x8017ABE8`). **No slowdown noticed in Dolphin
  with the test switch on** (user; not measured, not tried on a console). If it
  drops, the planned fix is to hide the coins far from the camera (`mbCoinObjDispSet`).
- **Test switch:** `python -m tools.patches.test_aids.apply_koopa_coins_patch` (`--off`) puts the coins out from
  turn 1.

#### Phase 6: what is left

- **DK and Bowser:** the last fixes (both get out to the right of the space; the hotel camera aims further forward)
  are not reported from the game. Not seen either: DK's all-full line, Bowser's no-coins bailout, and other boards'
  DK / Bowser since `koopa_hooks`.
- **Memory (user's log, before the crane):** model heap 8970 of 11264 KB with a cab scene loaded, 8343 after it, peak
  9113 (largest free block 2097 KB). DVD heap 2018 of 5120 KB. With the crane, and all three hotel sizes standing
  during a cab scene, about 1 MB should be left: a projection, not a log.
- The methods this phase used (motions drawn as stick figures, scene renders from the camera, reading recordings
  with ffmpeg) are in [adding-a-board.md](adding-a-board.md) section 6.

#### Koopa Darts: where to start

Not ported; it waits for the user's recording of MP8's Darts (so the scene can be matched, as for every other event).
What is known already:
- **Space:** green 93, flag `0x10`. `board.c` `Hatena` returns 1 ("no event ran") for it now; add the call there.
- **MP8's code:** `.text 0x17C44` (loads sprite 98); prize get / set `0xA4C8` / `0xA4BC`, reset by `0xA460`. Rule:
  the prize starts at 10, +10 on a miss up to 60, back to 10 after a win (section 8). Odds and the CPU's throw are not
  read yet.
- **Text:** bank `0x4D` records 34-41, already converted.
- **Saved state:** `boardWork` byte 28 is the prize, set to 10 on a new game (`hotel.c`).
- **Art:** MP8 sprites 82-101 (83-97 a table of what are probably the faces on the board, 98 Darts' own) were taken out
  of `w09p.bin` for room: 128 KB, and the play archive has 81 KB left (1555272 of 1638400 bytes). Make room first
  (halve or re-encode the sprites, or move files between the two archives).

### Phase 7: identity and the night look

Built and seen in Dolphin on 2026-11-30: section 10 and [identity.md](../../plans/koopas-tycoon-town/identity.md).

## 13. Sources

- The user's disc extract: everything stated as read from files or code.
- [Super Mario Wiki: Koopa's Tycoon Town](https://www.mariowiki.com/Koopa%27s_Tycoon_Town): play rules and hotel
  counts, used where section 8 says "wiki". It gives no start position, amounts for buying, or music track.
- [Super Mario Wiki: Gallery](https://www.mariowiki.com/Gallery:Mario_Party_8): pictures of the board, logo and spaces.
- No Mario Party 8 decompilation was found. [furrz/MP8RE](https://github.com/furrz/MP8RE) converts its message files.

## 14. Known bug: the map trim drops instanced scenery

Found 2026-11-30, **left unfixed by the user's choice**.

- **Cause:** `tools/lib/hsf_trim.py` reads an instance's (replica object's) target at object offset `0x100`
  (`REPLICA`). The engine's field is at `0x64` (`HSF_MESH.replica`; `hsfload.c`, `hsfdraw.c` `objReplica`). At `0x100`
  every value read is -1, so `far_meshes` protects no instanced mesh.
- **Effect:** of the 67 map meshes trimmed, 21 are drawn by instances inside the kept area: 22 instance draws are
  missing in game. Counted from the files; which pieces a player sees missing has not been reported.
- **Fix, when wanted:** read the target at `0x64`, and keep a mesh when its own box or any instance's placed box meets
  `MAP_KEEP` (a target may be a null with the mesh below it). Keeping those 21 grows the map file by 88 KB
  (1384 to 1472 KB); the model heap's growth is not measured. Update `tests/test_hsf_trim.py`, which should build its
  instance with the real field.
