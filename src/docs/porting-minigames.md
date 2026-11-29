# Porting minigames from another Mario Party into MP6

This guide covers running another Mario Party's minigame code inside MP6 PAL (GP6P01). It was written after the
Mario Party 7 batch (16 games, `src/tools/mp7port/`, step `mp7_minigames`) as the starting point for the Mario
Party 5 batch, and updated after it (24 games, `src/tools/mp5port/`). It splits the work into what carries over
unchanged, what had to be rediscovered per source game, and every trap both ports hit.

**The MP5 batch has its own reference: [porting-minigames-mp5.md](porting-minigames-mp5.md)** (all 24 games with
their numbers, MP5 source facts, struct mappings, shims, the sound bank swap, a bug catalogue with how each was
found, per-game notes, procedures and the unverified details). Read this guide for the method and that one for
what a second source actually needed. Sections 3, 5 and 10 below were written before MP5 and are kept as the
MP7-era record; where MP5 changed an answer, a note says so.

Read first: [patching-guide.md](patching-guide.md) (code space, helpers), [audio.md](audio.md) (sound groups,
the msm bank limit) and [plans/mp7-minigames/README.md](../../plans/mp7-minigames/README.md) (the per-game audit,
with addresses).

## 1. The route: relink the original REL

Each MP7 minigame is its own REL (`dll/m7xxdll.rel`) linked against MP7's `main.dol`. MP6's engine contains the
same functions at other addresses, so the port **keeps MP7's code** and rewrites only:

1. **Module-0 relocations** (calls and data addresses into the DOL): re-pointed at MP6's functions and variables.
2. **Immediates the relocations don't cover**: data numbers (`dir << 16 | file`), flag ids, struct field offsets,
   music track ids, sound ids.

Rewriting the games in C was ruled out: 2+ MB of code, and MP7's minigames matched MP6's engine for 95-100% of
their calls. The same route failed for MP7's *board* (Pagoda Peak: 47% of calls matched, MP7-only board structs),
so check the call coverage of a few MP5 RELs before committing (section 4, step 1).

**Result for MP5:** MP5's games matched MP6's engine *less* well than MP7's (317 exact / 128 near / 42 missing
distinct calls against 406 / 67 / 17), mostly because of static arrays where MP6 has pointers and structs that
changed size, but every difference was a mapping, a rewrite or a small shim, and all 24 games ran. MP5's REL
version, sections and module ids are the same as MP6's (version 3, module id 1).

## 2. What the step does per game

`apply_mp7_minigames_patch.py` (docstring has every address) takes the games in `games.GAMES`, in order, and for
game k:

| Output | Where | Notes |
|---|---|---|
| Translated REL | `files/dll/<key>dll.rel` (new file) | `translate.translate()`; refuses any unmapped target |
| Overlay | moved overlay table slot `FIRST_OVERLAY + k` | path in section 20's string pool |
| Archive | `files/data/<key>.bin`, data dir `FIRST_DIR + k` | MP7 archive copied (same zlib format), borrowed files appended |
| Character motions | `<char>.bin` files 220+ (all 11 characters) | MP7 motions with no identical MP6 file |
| Music | `MP6_Str.pdt` tracks from 112 | same PDT format; `tools/audio/pdt.py` |
| Name | `mess/*` bank 5 from record 83 | from MP7 bank 3, record = MP7 table index |
| Instructions | bank 65 from record 482 (3 pages each) | from MP7 bank 0x2C |
| Picture | `instpic.bin` from file 128 | MP7 `instpic.bin` file |
| Preview | `files/movie/<key>.thp` | copied |
| Table entry | `MgDataTbl` from entry 89 | MP7's entry with MP6 numbers |
| Sounds | `MP6_SND.msm` (copied MusyX group), `SOUND_GROUPS` row | `tools/audio/msm_groups.py` |
| Battle thumbnail | `BATTLE_THUMBS` row, `board*.bin` files | Battle games only (a missing row crashes the choice screen) |

**Next free numbers after the MP7 batch:** entry 105, overlay 147, data dir 278, name record 99, instruction
records 530+, `instpic.bin` file 144, music track 127. (After the MP5 batch: entry 129, overlay 171, data dir 302.)

**Bowser's Pinball Machine sits right after the ports:** its data dir (302), music track 144 and `board*.bin` file 192
([bowsers-pinball.md](bowsers-pinball.md) section 10). A bigger batch has to move the track and logo numbers in
`tools/lib/extra_boards.py` and be applied with `apply_all.py --from` so the board's steps run after it.

**Capacity left (as of the end of MP7; the end of the MP5 batch is in [porting-minigames-mp5.md](porting-minigames-mp5.md) section 12):**

| Resource | Used / room | Limit set by |
|---|---|---|
| MgDataTbl rows | 105 / 164 | `minigames.MG_ROWS` (indices are bytes, 0xFF ends lists: hard ceiling 254) |
| Overlays | 147 / 256 | `OVERLAY_SLOTS` |
| Data dirs | 278 / 384 | `DATA_DIR_SLOTS` |
| Free Play / pause list per category | 4P has 33 / 64 | `mg_capacity` |
| Battle thumbnail rows | 12 / 64 | `BATTLE_THUMBS` |
| String pool | 0x320 / 0xB00 | `STRING_POOL`..`MOTION_HOOK` |
| Sound shim table | 172 / 191 pairs | `FX_TABLE`..`CODE_END` (raise both before it fills) |
| Sound player entries | 9 / 12 | `FX_ENTRIES` |
| Guard thunks | 13 / 16 | `GUARDS`..`SHIM_CODE` |
| Sound group rows | 16 / 21 | `SOUND_GROUPS` |
| **MSM banks** | **126 / 127** | the msm library's signed bytes: **one more group fits** (section 6) |

The step's own regions (string pool, shim, thunks, sound table, motion hook) are rebuilt whole every run. Table
rows, motions, music and text records accept an earlier run with fewer games, so adding a game means a re-run.

## 3. Reusable parts vs source-game parts

| Piece | Game-agnostic? | For MP5 |
|---|---|---|
| `translate.py` (relocation rewrite, checked edits) | yes | reuse as is |
| `tools/scripts/mp7_rel_coverage.py` matcher (masked-code compare, anchor chain) | yes, takes two DOLs | reuse; parameterise the source DOL |
| `tools/scripts/mp7_data_map.py` (data address vote) | needs the source SDA bases | reuse with MP5's r13/r2 |
| `tools/scripts/mp7_rel_dis.py` (listing with calls named) | needs the call map | reuse |
| `tools/scripts/msm_match.py` (sound ids by sample) | yes (`other` = a path) | reuse |
| `tools/audio/msm_groups.py`, `pdt.py`, `tools/lib/mpdata.py` | yes, if MP5 uses the same formats | check the formats first |
| `make_calls.py`, `calls.py` | MP7 DOL | new `mp5port/calls.py` |
| `engine.py` (VERIFIED, DATA, FLAGS, GUARDED, SOUND_PLAY, MUSIC_PLAY, CODE_POINTERS, voices) | **all MP7 addresses** | new `mp5port/engine.py` |
| `games.py` (`Game` fields) | the dataclass is generic | new game list |
| `tools/lib/mp7.py` (disc reader, checks `GP7P01`) | MP7 only | an `mp5.py` twin (game id, ISO path in `paths.py`) |
| The step | MP7 constants (`MP7_TABLE`, dir table, banks, `FIRST_*`) | see below |

**Done (MP5 batch; the recommendation below was carried out):** the step's code is now `tools/lib/minigame_port.py`, and `apply_mp7_minigames_patch.py`
only describes MP7 as a `minigame_port.Source` (the build stayed byte-identical). Games are numbered across all
sources; tracks and sound ids are kept per source. Still single-source (they raise for two): the sound shim, its
sound table and the shim code at `SHIM_CODE`. Guard thunks already combine. The original recommendation:

**Recommendation for the MP5 step:** don't copy the 1100-line step. Before adding MP5:

- Move the game-agnostic step code into `tools/lib/minigame_port.py`. That covers the shim and hook writers
  (`fx_shim`, `guard_thunks`, `motion_hook`, `sound_hook`), `append_rows`, `own`, data-number scanning,
  character resolution with motion tags, and archive, music, text and thumbnail writing.
- Give it a "source" object (the DOL reader, table address, dir table, banks, engine maps).
- Have both batches share one set of DOL regions (one sound table, one motion-tag table, one string pool), each
  batch contributing rows. Two steps that each "own" a region rebuilt whole would erase each other.

The simpler alternative is a second step after `mp7_minigames` that starts its numbering after MP7's (entry 105,
overlay 147, ...). It must then use **separate** regions for everything it rebuilds whole, and it can't add pairs
to MP7's sound table or tags to its motion table. That rules out sharing the `CharMotionCreate` hook (one branch
site): both batches' tags must live in one table.

## 4. Adding a game: the procedure (as done 16 times for MP7)

1. **Coverage.** `python -m tools.scripts.mp7_rel_coverage <rel>` lists exact / near / missing engine calls.
   Do this for every candidate before writing anything. MP7's 16: 406 distinct exact, 67 near, 17 missing in
   total. Every "missing" one turned out to be an MP6 function the matcher missed (e.g. `MgSeqWinnerSet`,
   `CharModelItemHookGet`), found by its data.
2. **The source table entry.** MP7 `MgDataTbl` at `0x8025F28C`, 0x7C per entry (MP6's layout): name (message
   record = table index), dir (+0x0C high half), picture (+0x10 low half), pages (+0x40). REL names come from
   the overlay table (MP7 `0x8025C6AC`, 8 bytes per overlay). The overlay number is not "mNNN - 700": MP7 has a
   gap at m718.
3. **A `Game` entry** at the end of `GAMES` (numbers go by position), `data_numbers=0` at first.
4. **Calls:** `make_calls` writes the exact matches. Each near/missing one is checked by hand with a side-by-side
   disassembly of both DOLs and goes into `engine.VERIFIED` with a note. Watch for:
   - **Guards:** MP7 setters ignore model ids outside 0..0x1FF, MP6's don't (`engine.GUARDED`, a thunk returns 0).
   - **Argument differences:** `engine.ARG_CHECKS` (an `li` before each call must hold a value MP6 reads alike) or
     a shim when the value is computed (`CharModelCreate`: MP7 flag 8, `mdl2b`, becomes 4).
   - **Source-only features:** a small shim (`engine.SHIMS`) or a stub that returns 0 (`engine.STUBS`). Every stub
     needs a note in the status table.
   - **Duplicates:** MP6 has two identical `memset`s; the matcher can't tell them apart, so `VERIFIED` wins.
5. **Run the step.** It fails loudly until the game is complete. Each failure names the next thing to map:
   - **Data addresses:** start with `python -m tools.scripts.mp7_data_map <address>` (finds the source code
     building the address, matches the function, votes on the MP6 address). Then check size and layout. A
     struct whose layout differs is `base_only=True` and its field accesses are fixed in `Game.words`.
   - **Data numbers:** the scan finds `lis`+`addi`, `addis rD, rA, dir`, a lone `lis` (file 0), compares
     (`addis rD, rA, -dir` + `cmplwi` + beq/bne) and `.rodata`/`.data` words. Check the listing, then set
     `data_numbers`. **Scan every source dir first:** an unlisted dir is left unchanged and silently loads the
     wrong MP6 file.
   - **Flags:** any id passed to `_CheckFlag` that isn't in `engine.FLAGS` raises. Map by counting calls in both
     DOLs (MP7 inserted one flag in group 1: its 0x1000C-0x10010 are MP6's minus one).
   - **Music:** every music call needs its `li r3, track` in `Game.music`, or a wrapper in `music_wrappers` and
     unused code in `unused_code`. A track chosen on two branches goes in `music_indirect`.
   - **Sound players:** any MP6 player not reached through `engine.SOUND_PLAY` raises.
6. **Struct fields read directly:** `GwPlayer` (MP7 stride 0x110, MP6 0x108; `+0x32`->`+0x28`, `+0x34`->`+0x2C`),
   `GwSystem` (`mgNo` `+0x40`->`+0x38`), `MgScore` (MP7 has a word inserted at `+0x40`: fields from `+0x44` are 4
   lower in MP6). Find them with `grep "MP7 data 0x802b3798"` in the listing and list each in `Game.words`.
7. **Checks:** run the step twice (no change), `python -m pytest`, `ruff check ..`, then
   `apply_all.py --from <step>` and diff `build/GP6P01`.
8. **Deploy** (only on the user's request): copy every differing build file into `root/` (table in
   `tools/README.md`), back up what it replaces in `root-backup/deploy-<date>-<what>/`, run
   `python -m tools.scripts.build_iso`, and tell the user to make a fresh save state.

### MSL math wrappers look identical to the matcher
`sin`, `cos`, `acos`, `asin`, `atan2`, `exp`, `fmod`, `log`, `pow`... are 8-word wrappers around the real routine,
so the masked code is identical and the matcher picks one by order. MP5's order differs from MP6's: `fmod` was mapped
to `exp`. An angle wrap `fmod(target - heading, 360)` then went through `exp`, overflowed, and every position became
NaN: Chomp Romp's black screen, with the same mapping also in Night Light Fright and Fight Cards.

**How it was found:** a RAM dump (Dolphin: View ▸ Memory ▸ Dump MRAM, file in `AppData\Roaming\Dolphin
Emulator\Dump\`) showed the NaN fields, the code that wrote them (the heading update) was the `fmod` call, and the
wrapper's callee was word for word MP6's `fmod` implementation.

**The check:** `make_calls` compares each matched MSL wrapper with the implementation behind it (following wrapper
chains) and stops on a mismatch (`tools.mp7port.make_calls.wrapper_mismatches`). Pin the right one in
`engine.VERIFIED` (with the reason). Other families of tiny identical functions have the same ordering risk
(`esp*` setters, `PSMTXRot*`, `CharMotion*Get`, the `HuAudSStream*` and `Hu3DModelAttr*` pairs, `Mg*Get` getters): for
those, compare what the code reads or calls, not just the masked words. A NaN in a game's positions or matrices is
the first thing to suspect: it is usually a wrong math or getter mapping upstream.

### Records the game walks itself
An engine struct array can change size between games even when every engine function that uses it is "the same
code". MP6's Hu3D particle record is 0x48 bytes where MP5's is 0x44 (a word inserted at +0x30), and MP5 games walk
the records in their own particle hooks. Mapping the calls is not enough: the REL's strides and field offsets
must move too (`translate.record_rewrite`, `engine.RECORDS`, `Game.record_sites`). Symptom when missed: huge
translucent particles washing out the screen. When a side-by-side shows a different `mulli`/`addi` stride inside
an engine function, grep the RELs for the source stride.

Not every record differs only by an inserted word. MP6's Mg player record (the actor's +0x3C) is reorganised
(MP5 0x90 bytes, MP6 0x9C). `translate.field_rewrite` moves the game's own accesses through a pointer loaded from
that field (`engine.FIELDS`, a `FieldMap`; `Game.field_sites`, `Game.not_fields`). Map each field from code that
does the same thing on both sides (the position fed to Hu3DModelPosSet, a flag word tested with the same mask), not
from an init function's store order: that paired the vectors wrongly here. Leave unchecked fields out so a game
that uses one fails the build.

### Engine state the game owns: records, sub-games
- **GWRecord ids are game numbers.** MP6's `GwCommon.record` has 8 slots, all its own games'. A port's
  `GWRecordSet/Get` must not reach it: `minigame_port.record_shim` (`Source.record_shim`, `engine.GW_RECORD_SET/GET`,
  `engine.GW_RECORDS`) gives each source a RAM table of its own (not saved, nothing written in practice). MP7's
  calls reached MP6's slots before 2026-11-28 (m704, m706, m714 overwrote MP6's m606, m608, m638 records, m756 wrote
  past the array into saved play counts). Check each game's direction (does a lower or higher value win?) and
  choose its start value: a lowest-wins time starting at 0 would never be beaten. Timer values are 1/50 s
  (seconds x 50); the display is minutes:seconds:hundredths.
- **Sub-games:** MP6's entry has `instPic[2][3]`, `movie[2][3]` and five pages per type (inst, control, control 2,
  help, help 2). `Game.subgames` and five `inst_records` fill them; the extras are numbered after every game's own.
  The game reads `GwSystem.subGameNo` (MP5 +0x36, MP6 +0x3A) and picks one itself when it is -1.

## 5. Results: what each game type must write

The board and the result screens read `GwPlayer` (`0x80282E70`, stride 0x108) after the game:

| Type | Writes | Read by |
|---|---|---|
| 4P, 1v3, 2v2, Bowser (0, 1, 2, 4) | `+0x28 = 10` per winner, nothing for a loser; `+0x2C` score in decathlon | board coin award `fn_8020CDD4` (pays if `+0x26 + +0x28 > 0`) |
| Battle (3) | `+0x28` = dense rank (0 best, ties share; everyone 3 if nobody scored) | `resultDll` pot split; no winner bonus for type 3 |
| Duel (6) | `+0x28 = 10` for the winner | `fn_801BB0D0`: the duelist with `+0x28 > 0` while the other has 0 gets the wager; both or neither = draw |

- MP7 games write the same meanings at their own offsets (`+0x32`/`+0x34`): only the field fix was needed.
- **Duelists are marked by `GwPlayerConf` `grpNo` 0 and 1** (`0x80282E48`, stride 0xA, `+6`), everyone else 2.
  MP7's Duels find their players that way. A Duel port that takes players 0 and 1 instead would break on a board.
- Practice (flag `0x1000F` in MP6) writes nothing; games check it themselves.
- MP7 scans 8 `GwPlayerConf` rows (MP7 has 8; MP6 has 4, followed by `GwPlayer`). That's harmless while the rows
  looked for are in the first four, but check any loop that reads all 8 for MP5.
- The win/draw banner is `MgSeqWinnerSet` (MP6 `fn_80072388`, 4 player slots, all -1 = draw).

## 6. Sound

### The game's own effects
Neither game keeps effects as separate files: each has one MSM archive, and every minigame has its own MusyX
group in it. The MP7 step copies each game's group (`Game.sound_group`; found in MP7's `sndGrpTable`
`0x8025AB50`, 0x14 per row, by overlay) into `MP6_SND.msm`, renumbered above MP6's ids. Its sounds become MP6
ids 0x92A+, the shim maps them, and a hook in `HuAudDllSndGrpSet` loads the group for the overlay. Details in
[audio.md](audio.md).

**The 127-bank limit was the main obstacle for MP5, solved by the bank swap** (MP5's groups are stored without
a bank row and share bank 126, re-pointed per overlay: [porting-minigames-mp5.md](porting-minigames-mp5.md) section 5 and
[audio.md](audio.md)). The options considered before it were: The msm library keeps group numbers and the bank count
in signed bytes. 131 banks panicked at boot (`DVDRead(): specified area is out of the file`), and patching one
`extsb` didn't help. MP6 is at 126 after reusing its five never-loaded banks (10, 11, 30, 31, 32). Options for
about 15 MP5 games:

- **Merge** several MP5 games' groups into one copied group: one bank, many games. `msm_groups` renumbers per
  group, so this needs a merge of group data (several projects in one group) plus one `SOUND_GROUPS` row per
  overlay pointing at the shared bank. This is the most promising option.
- **Replace** MP6 minigame groups of games the mod removes from the pools (check `sndGrpTable` and every REL
  for direct loads first).
- **Stand-ins:** map MP5 ids to MP6 sounds by ear (`Game.fx`). Unlisted ids log `mp7 sfx <id>`.
- First check `msm_match` for **identical samples**: 270 samples were byte-identical between MP7 and MP6, but none
  that the 16 games used. MP5 shares more history with MP6, so its overlap may be larger.

Macro opcodes not in `msm_groups.SAFE_OPCODES` stop the copy until they're checked. Tables and keymaps aren't
supported yet.

### Character voices
Games call `CharFXPlay(char, id)` with a **Mario** id, and the engine moves it to the character's block. MP7's
voice block keeps MP6's order (MP7 `0x1FB+n` = MP6 `573+n`, `MSM_SE_CHARVOICE(n)`), checked with
`python -m tools.scripts.msm_match mp7 0x1FB 573 24`: identical samples except +3. For MP5, find its Mario voice
block (the ids its `CharFXPlay` calls pass) and run `msm_match` against 573. MP6's per-character block
(`MSM_SE_CHAR_*`, Mario 177) works the same way.

### Sounds the engine plays by motion
MP6's `charman.c` `UpdateCharAnim` plays the win voice (mariomot 6), dizzy birds (21/22), the knock-off scream
(15/17), the burnt cry (20), steps and dust (1/2) and more. They're keyed on the motion number
`CharMotionCreate` stores, which is -1 for any motion loaded from the model archive `<char>.bin`. Ported motions
live there (appended, or MP6's model-archive copies), so these sounds vanished. The fix is the motion-tag hook:
`0x8005B928` (`li r4, -1`) branches to `MOTION_HOOK`. In a port's overlay, a listed `<char>.bin` file gets its
mariomot number, and its particle effects load as for MP6's own motion.

- **Tags come from content, not indices.** For each source motion (from both `mariomot.bin` and `mario.bin`), the
  tag is the MP6 `mariomot.bin` file it's byte-identical to for the most characters (`motion_tags`). MP7
  reordered its motions after file 11 (its 20 is MP6's 21), and keeps some motions in `mario.bin` (Bubble
  Brawl's win pose, `mario.bin` 34 = MP6 mariomot 27, `c000m1_336`).
- Only motions with an `UpdateCharAnim` case are tagged (`engine.ENGINE_MOTIONS`; a test reads `charman.c`).
- For MP5: its motions must be added to the same tag table. The hook checks `omcurovl` against one overlay
  range (131 to 131 + the game count), so widen that range to cover MP5's overlays too.
- The win voice fires on frame `winAnimLen[char]` for pose 6 (timing tuned to MP6's animation). MP7's retouched
  poses were confirmed fine by ear.

## 7. Character data

- Character dirs: MP7 `mario.bin` 0xB6 / `mariomot.bin` 0xBC = MP6 0x96 / 0x9B (renumbered by name; the engine
  swaps in the character's own dir).
- A source file maps to an MP6 file only if it is **byte-identical for all 11 characters** at the same MP6
  index. Otherwise the source copy is appended to every `<char>.bin` (files 220+, owned by the step, rebuilt from
  the original each run). Content matching beats index guessing: `mgconst.bin` files and many motions were
  identical in MP6 at other indices.
- A lone `lis rD, dir` means file 0. It can't point at an appended file, so `engine.FILE0_STANDINS` uses MP6's own
  file 0 (the idle motion) at every site of that number (compares included).
- MP7's model flag 8 (`mdl2b`) doesn't exist in MP6: loaded as `mdl2` (shim). Check MP5's model flags.
- Archives MP6 has under the same name (`mgconst.bin`, `effect.bin`): `shared_dirs`, matched by content. A
  file MP6 lacks, or a whole archive MP6 doesn't have (`karon.bin`), is borrowed: appended to the game's own
  archive. A file two games of a source borrow is appended once, to the first game's archive; the other's number
  points there.
- A file number in a register inside a loop (`addis rD, rI, dir` + `addi rD, rD, file`, rI counting up): declare
  it in `Game.loop_sites`. The MP6 files must be consecutive; when their twins aren't, the step appends the whole
  run as a block.

## 8. Memory and menus

- **Whole-archive loads:** `HuDataSelHeapReadNum` / `HuDataReadNum` load the entire archive into HEAP_DVD.
  Appending 12 pictures to `instpic.bin` made Free Play's full load overflow (OSPanic `dvd.c:63`), so
  `mg_capacity` turned those reads into one-file reads. Free Play now reads each picture from disc, which makes
  scrolling slightly choppy (open item).
- New Battle games need a `BATTLE_THUMBS` row (made from the instruction picture).
- A 2v2 game in Free Play always plays 2v2 (`subGameNo` 0; MP6 sets it from the second sub-game picture).
- Table flags: MP7's `0x80` is `MG_FLAG_RARE` in MP6 (`Game.clear_flags` drops it). Check MP5's flag meanings
  against MP6's before copying the word.

## 9. Lessons (all sessions)

- **The step's guards find most mistakes.** Unmapped relocations, data-number counts, sound players outside the
  shim, argument checks and relocation self-checks all raise. Read the message first.
- **Numbers hide in several instruction shapes:** `lis`+`addi`, `addis rD, rA, dir` (a missed one gave a T-posing
  Mario and an invalid read in `MDObjCall`), negative `addis` compares, lone `lis`, data words.
- **Check matcher "exact" results when copies exist** (masked branch targets make identical functions equal).
- **Field reads off engine objects:** Ice Moves read the MgScore digit animation at MP7's `+0x58`, which is a
  process pointer in MP6 (`Invalid read from 0x00000054`). Scan every game for such reads.
- **Signed-byte limits in libraries** (the msm banks). Test boot after growing any library-owned table.
- **Engine behaviour keyed on numbers** (motion numbers, overlay ranges such as `winVoiceTbl` and the
  board-overlay checks in `UpdateCharAnim`): a new number can silently lose behaviour. Grep the decomp for
  `switch` on the number before appending.
- **The matcher names by position, and its "missing" guesses are often a neighbour.** For an unmatched call, name it from
  its callee and from the function order (both DOLs link the engine in the same order): MP5's `0x80027FE4` was called
  Hu3DProjectionTPLvlSet and is Hu3DZClearLayerSet (it stores the Hu3DZClear hook, matched near 0.98, into the layer
  hook table); `0x8002CEB8` is Hu3DAnimBankSet, not AnmNoSet (that one is an exact match two functions later); the
  motion-overlay calls fell out of the order the same way. `tools.mp5port.sbs` of the wrong pair shows different
  stores: look at what they store before trusting a score.
- **`sbs` compares at most 600 words.** For a longer function (MgActorExec is 1234 / 1178) align the full words with
  `SequenceMatcher` on `normalize` yourself; the first 600 words missed the position update that settled two fields.
- **SDK calls rated "missing" or "near" (GX): replay them.** `tools/scripts/gx_replay.py` runs the function from both
  DOLs in Unicorn and compares the FIFO writes and the GX state (GXSetCullMode, GXSetFog: identical).
- **A source default that MP6 sets differently is a shim, not an edit:** MP6's `HuSprCreate` starts a sprite with
  attribute bit 8 (the texture filter), MP5's with 0; the source function `0x8000E2B4` is `engine.SHIMS`
  (`mp5port.source.shims`): MP6's function, then the bit cleared.
- **Particle data the game keeps in its own struct, and 0x44-byte arrays that aren't particles:**
  `Game.record_owners` (the `lwz` that loads the particle data from the game's struct) and `Game.record_skip` (a
  `mulli 0x44` through the game's own array or Hu3DGlobalLight, whose lights are 0x44 in both). List the candidates
  with the records' own scan before adding: a stride in a function that loads no particle array raises.
- **Records the game gets some other way than `+0x3C`:** `MgActorCreate` returns the record itself, which the game
  keeps in tables, and collision callbacks receive it in r3. `Game.field_loads` / `Game.field_args` start the field
  rewrite there. To find what the rewrite misses, list every access at a mapped offset that isn't in its edit list,
  then every table load followed by a mapped offset.
- **A record field the game owns can still be one the engine reads:** m576 writes MP5's `+0x50` vector; the engine adds
  it to the position, so its MP6 slot is `+0x2C`, found only by aligning the whole MgActorExec. Don't pick a free
  slot, find the reader.
- **A dir the game doesn't list is silently left alone.** `data_number_sites` only rewrites numbers of the game's own,
  character, alias, shared and borrowed dirs. m576 (effect.bin file 1, mgconst.bin 49) and m574 (mgconst.bin 48, 69)
  built their numbers with `lis dir; addi file`, were not listed in `shared_dirs`, and so loaded unrelated MP6 files
  (an invalid read in the data loader, score sprites that never showed). `dry_run` now warns about such pairs
  (`minigame_port.unlisted_dir_pairs`); when a log line `data num <dir><file>` names a dir that is not the game's
  own, look up what that dir is in *MP6* (`minigame_port.mp6_dirs()`).
- **Source code can be wrong in a way that only worked by luck.** m433's particle init loop took the address of the
  array pointer instead of the array and wrote past the header; MP5's heap layout hid it. When a rewrite cannot
  explain a stride, read what the loop is for before copying its behaviour.
- **Heredocs mangle backslashes:** write edit scripts and Python with the Write tool.
- **Only the user's Dolphin tests count.** Record each result in the plan's status table and in the step's
  status note.

## 10. Checklist of source-game facts to find

Each has its MP7 value and where to look (the MP5 values are in [porting-minigames-mp5.md](porting-minigames-mp5.md) section 3):

| Fact | MP7 (GP7P01) | Where to look |
|---|---|---|
| Disc id, files | `GP7P01`, `files/dll/m7xxdll.rel`, `data/m7xx.bin`, `movie/m7xx.thp` | disc listing |
| REL version, module id, sections | 3, 1, same as MP6 | REL header |
| SDA bases r13 / r2 | `0x8031CF40` / `0x8031EB80` (MP6 `0x802E4E00` / `0x802E69A0`) | `__init_registers` |
| MgDataTbl, stride, count | `0x8025F28C`, 0x7C, 92 | the instruction screen's reads |
| Overlay table | `0x8025C6AC`, 8 per overlay | `omOvlCall` |
| Data dir table | `0x8024B188`, 282 dirs | `HuDataReadNum` |
| `sndGrpTable` | `0x8025AB50`, 0x14 per row | `HuAudDllSndGrpSet` |
| GwPlayerConf / GwPlayer / GwSystem | `0x802B3748` (8 x 0xA) / `0x802B3798` (8 x 0x110) / `0x802B4018` (0x2C8) | `mp7_data_map`, shared accessors |
| Result fields | `+0x32` bonus/rank, `+0x34` score | winner code in the games |
| Flag ids | group 1 shifted by one | counting `_CheckFlag` calls |
| Name / instruction banks | bank 3 (record = index) / bank 0x2C (+0x40 records) | message files |
| Music | `MP7_Str.pdt` (same format), `HuAudBGMPlay(id)` = track id | `pdt.py` |
| Sound archive | `MP7_SND.msm` (same format) | `msm_groups` |
| Character voice block | Mario `0x1FB` (MP6 573) | `msm_match` |
| Character dirs | `mario.bin` 0xB6, `mariomot.bin` 0xBC | dir table names |
| Motion order | MP6's up to file 11, then shifted | per-character content vote |
| Model flags | 8 = `mdl2b` (MP6 has none) | `CharModelCreate` |
| Table flags | 0x80 = rare in MP6 | table entries |
