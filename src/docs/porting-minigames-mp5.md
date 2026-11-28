# The Mario Party 5 minigame batch: reference

24 Mario Party 5 (PAL, GP5P01) minigames run inside MP6 PAL (GP6P01), built by the step `mp7_minigames`
(`src/tools/patches/apply_mp7_minigames_patch.py`; the name is historical, it installs MP7's 16 games and MP5's 24)
from `src/tools/mp5port/`. All 24 were built, deployed and played in Dolphin by the user (2026-11-27 to 2026-11-28).

This is the detailed record: the numbers, the structs, what each game needed, every bug and how it was found, and the
procedure for the next game or the next source. The general method is in [porting-minigames.md](porting-minigames.md)
(read it first); the MP7 audit is in [plans/mp7-minigames/README.md](../../plans/mp7-minigames/README.md); the sound
details are in [audio.md](audio.md).

Contents: 1 Where things live · 2 The 24 games · 3 MP5 source facts · 4 What the batch added to the tooling ·
5 Sound: the bank swap · 6 Engine mappings · 7 Game conventions (results, records, settings) · 8 Notes per game ·
9 Bug catalogue · 10 Procedures · 11 Tools · 12 Capacity · 13 Unverified details

---

## 1. Where things live

| What | File |
|---|---|
| The step (docstring: every address, status line) | `src/tools/patches/apply_mp7_minigames_patch.py` (`SOURCES = [MP7, MP5]`) |
| Shared step code (any source) | `src/tools/lib/minigame_port.py` (`Source`, `run`, `region`, `data_number_sites`, `edits`, `write_sounds`, `swap_routine`, `record_shim`, ...) |
| Disc reader | `src/tools/lib/disc.py` (generic), `mp5.py`, `mp7.py`; sources in `port_sources.py`; paths in `paths.py` (`MP5_ISO`, `MP5_ORIG`) |
| MP5 games, engine maps, calls, source | `src/tools/mp5port/` (`games.py`, `engine.py`, `calls.py`, `source.py`) |
| MP5 helper tools | `mp5port/dry_run.py`, `sbs.py`, `make_calls.py`, `survey.py` (section 11) |
| Translator (relocations, records, fields, arrays) | `src/tools/mp7port/translate.py` (shared by both sources) |
| `Game` dataclass | `src/tools/mp7port/games.py` (every option is commented there) |
| MSM group copy/merge | `src/tools/audio/msm_groups.py` |
| GX replay (Unicorn) | `src/tools/scripts/gx_replay.py` |
| Capacity patch (Free Play lists, pause lists) | `src/tools/patches/apply_mg_capacity_patch.py` |
| Tests | `tests/test_minigame_port.py`, `test_mp7port.py`, `test_mp5_shims.py`, `test_record_shim.py`, `test_msm_groups.py`, `test_mg_capacity.py`, `test_disc.py` |

The MP5 disc image goes in `src/orig/` (name in `paths.py`); it is never committed.

## 2. The 24 games

Order is the order of `mp5port.games.GAMES`, which is also the entry order. Overlay = 147 + (entry - 105), data
dir = 278 + (entry - 105). The MP5 table index is also the name record in MP5 message bank 0x43. "Group" is the
MusyX group of the game's sounds in `MP5_SND.msm` (copied into `MP6_SND.msm`). All are normal-pool games; Beach
Volleyball and Ice Hockey are type 2 with the rare flag dropped (user's choice).

| Entry | Key | Game | Type | MP5 idx | Group | Notes |
|---|---|---|---|---|---|---|
| 105 | m505 | Pushy Penguins | 4P | 4 | 0x1A | pilot; its own bank 126; GXCopyTex colour key (section 9) |
| 106 | m542 | Countdown Pound | Duel | 41 | 0x33 | first swapped group; wager contract |
| 107 | m555 | Sky Survivor | Duel | 54 | 0x40 | particle hooks |
| 108 | m544 | Shy Guy Showdown | Duel | 43 | 0x34 | particle hooks |
| 109 | m570 | Fight Cards | 1v3 | 69 | 0x44 | first 1v3 (`MG_TYPE_1VS3 = 1`) |
| 110 | m507 | Night Light Fright | 4P | 6 | 0x1C | `not_numbers`, particle hooks |
| 111 | m515 | Hotel Goomba | 4P | 14 | 0x1F | per-character table differs per row |
| 112 | m504 | Chomp Romp | 4P | 3 | 0x19 | own copies of the music wrappers; fmod bug |
| 113 | m568 | Tube It or Lose It | 1v3 | 67 | 0x24 | reads GwSystem.mgNo and indexes MgDataTbl |
| 114 | m510 | Dinger Derby | 4P | 9 | 0x4C | GWRecord shim, MgScoreCreate |
| 115 | m501 | Coney Island | 4P | 0 | 0x16 | loop data-number site (`loop_sites`) |
| 116 | m519 | Mario Mechs | 1v3 | 18 | 0x47 | 3 sub-games, 5 instruction pages |
| 117 | m565 | Fish Upon a Star | 4P | 64 | 0x43 | Mg player record (FIELDS) |
| 118 | m563 | Flower Shower | 4P | 62 | 0x41 | Mg player record, 4 pages (`None` control page 2) |
| 119 | m506 | Leaf Leap | 4P | 5 | 0x1B | HuSprBankSet, GWRecord (highest wins) |
| 120 | m517 | Flatiator | 1v3 | 16 | 0x53 | GX fog/cull, lights, 8 particle owners |
| 121 | m503 | Chimp Chase | 4P | 2 | 0x18 | HuSprite API, motion overlay |
| 122 | m514 | Triple Jump | 4P | 13 | 0x51 | HuSprite API, GWRecord (highest) |
| 123 | m511 | Hydrostars | 4P | 10 | 0x57 | GWRecord (**lowest** wins), Hu3DCameraNo, biggest group (532 KB) |
| 124 | m574 | Panic Pinball | 2v2 | 73 | 0x4F | mgconst dir (fixed late, section 9) |
| 125 | m536 | Bill Blasters | **4P** (a Battle in MP5) | 35 | 0x2F | user's choice: the winner is whoever has the most points; result shim turns the game's ranks into winners (section 7) |
| 126 | m576 | Frozen Frenzy | 4P | 75 | 0x49 | full actor API, unrolled GwPlayer writes, mgconst/effect dirs |
| 127 | m580 | Ice Hockey | 2v2 | 79 | 0x46 | winners through the MgSeqWinnerSet shim |
| 128 | m433 | Beach Volleyball | 2v2 | 77 | 0x0C | stub table row (name 77, dir 0x48); score to win 7 |

Per game options (data-number counts, music offsets, GwPlayer words, record sites, skips) are in
`mp5port/games.py`, one commented `Game` each.

## 3. MP5 source facts

These fill section 10 of the general guide. All PAL.

| Fact | MP5 (GP5P01) |
|---|---|
| Disc files | `files/dll/m5xxDll.rel` (names as the disc spells them: `m505Dll`, `m433dll` in the overlay table), `data/m5xx.bin`, `movie/ys5xx_0.thp` previews |
| REL | version 3, module id 1, same sections as MP6 |
| SDA bases | r13 `0x802AEF20`, r2 `0x802B03C0` (MP6 `0x802E4E00` / `0x802E69A0`) |
| MgDataTbl | `0x801C1260`, **0x50 per entry** (MP6 0x7C): +0 overlay, +2 type, +3 flag byte, +8 name, +0xC dir, +0x10 three pictures, +0x1C three movie pointers, +0x28 pages. **Row 77 (m433) is a stub** (another game's name and dir) |
| Overlay table | `0x801BEDB0`, 8 per overlay (path pointer, ...). m433 is overlay 11, m580 is 90 |
| Data dirs | 291 dirs, 8 bytes each; own archive `m5xx.bin` (m433 = 0x48 = 72) |
| sndGrpTable | `0x801BD2C8`, **0x10 per row** {s16 overlay, s16 group, s32 auxA, s32 auxB, s8 x2}. The row's group number can differ from the MusyX id (m433: row says 0x59, its sounds are group 0x0C: find the group from the sound ids the game plays) |
| GwPlayerConf / GwPlayer | `0x80248D88` (0x28 long, same as MP6) / `0x80248DB0` = MP6 `0x80282E70` (stride 0x108 in both; fields from +0x26 are 4 higher in MP5) |
| GwSystem | `0x802491D0` = MP6 `0x80283290` (layout differs: mgNo +0x34 -> +0x38, subGameNo +0x36 -> +0x3A) |
| Names / instructions | message bank 0x43 (record = table index) / bank 0x3F (pages: instructions, controls, [controls 2], help, [help 2]; the table stores `0x3F0000 + page`) |
| Music | `MP5_Str.pdt` v1 (151 tracks), same format as MP6's; MP5's music players are in MP6's order (`0x8003BE94` = HuAudBGMPlay) |
| Sound | `MP5_SND.msm` GSND, 94 banks; MP6 shares no samples with any of the 24 groups |
| Character files | `<char>.bin` models (MP5 has 13 characters, no Toadette), `<char>mot.bin` motions, `mario.bin` etc. dirs; Toadette uses stand-ins |
| Voices | MP5 `0x8E+n` -> MP6 177+n (24 identical samples); `0x1F6+n` -> 573+n (**unverified by sample**) |
| Flags | MP6's ids (practice `0x1000F`; `0x30002` identity) |
| Registers/runtime | `_savegpr`/`_restgpr` block `0x8016C7AC` = MP6 `0x800EDC08` word for word |

The matcher counted 317 exact, 128 near and 42 missing distinct call targets over the 24 games (MP7: 406 / 67 / 17).
About 26 of the "missing" were the runtime's save/restore entry points; many "near" were the same function with a
static array where MP6 has a pointer.

## 4. What the batch added to the tooling

1. **Source abstraction.** `minigame_port.Source` describes a source game (disc reader, tables, banks, engine maps);
   `run(sources)` installs every source's games, numbered across sources (entry 89 on). Tracks, sound ids and
   data numbers are kept per source; appended `<char>.bin` files and motion tags continue across sources. MP7's build
   stayed byte-identical through the split.
2. **Per-source code regions** (`minigame_port.region()`): MP7's in section 20, MP5's in section 15's free head
   (`0x802F49A0`-`0x802F59A0` and on: sound shim, lookups, shims, zero word, sound pairs). A source without guard
   thunks (MP5) puts its shim code where the thunks would be (159 words).
3. **`translate.array_rewrite` + `ArrayMap`:** MP5's static `Hu3DData[]` (`lis/addi` pair or load/store at
   `0x8021D030`, 316 sites in 23 games) becomes a load of MP6's pointer (`lwz rX, -0x7358(r13)`), the field offset
   kept. The same applies to `Hu3DCamera` and the sprite array (no game touches the latter).
4. **`translate.record_rewrite` + `RecordMap` (particle records),** `Game.record_sites`, `record_owners`,
   `record_skip` (section 6).
5. **`translate.field_rewrite` + `FieldMap` (the Mg player record),** `Game.field_sites`, `field_loads`,
   `field_args`, `not_fields` (section 6).
6. **Shims** (`engine.SHIMS`, `mp5port.source.shims`, tests in `tests/test_mp5_shims.py`):
   - `HuSprCreate` (`0x8000E2B4`): MP6's function, then attribute bit 8 cleared (MP6 starts every sprite with it;
     it is the texture filter flag, MP5 starts with 0). The user chose to match MP5.
   - **Bill Blasters' result shim** (`HuAudSStreamFadeOut` `0x8003C0A4`, `source.result_shim`, m536 only): see section 7.
   - `MgSeqWinnerSet` (`0x8006C1C0`): for each argument n >= 0 write GwPlayer[n].bonus `+0x28 = 10` unless
     `_CheckFlag(0x1000F)`, then jump to MP6's `0x80072388`. **Only for games that list it in `Game.shim_calls`**
     (`engine.GAME_SHIMS`, `minigame_port.game_call_map`): m580. Every other game calls the exact MP6 match,
     because Battle games' `+0x28` is a rank and most games write their own bonus.
   - `GWRecordSet/Get` (`minigame_port.record_shim`), see section 7.
7. **Sound bank swap** (section 5), **motion-tag hook** moved to section 15 `+0x2000`-`+0x2800`.
8. **Data-number scan options:** `Game.loop_sites` (file in a register in a loop: `addis rD, rI, dir` + `addi`),
   `not_numbers` (packed shorts that look like numbers), `shared_dirs`, `borrowed_dirs`, `Game.subgames` (extra
   pictures/movies per sub-game), five `inst_records` (`None` for a page the game lacks).
   `dry_run` warns when a `lis dir; addi file` pair uses a dir other games share with MP6 but the game doesn't list.
9. **MP5-specific disc/character handling:** `Source.characters` / `stand_ins` (no Toadette), `char_aliases`
   (per-character motion tables: every row maps to Mario's number and MP6 picks the character's own file),
   `char_voices` (a list of blocks), `swap_sounds`.
10. **MP7 fix made on the way:** MP7's GWRecord calls reached MP6's saved records (m714, m704, m706 overwrote MP6's
    m638, m606, m608 records; m756 wrote past the array into saved play counts). Both sources now use their own RAM
    record tables.

## 5. Sound: the bank swap

MP6's `MP6_SND.msm` is at the msm library's limit (127 banks: group numbers and bank count live in signed bytes;
131 banks panicked at boot with `DVDRead(): specified area is out of the file`; patching one `extsb` did not help).
MP7's games take 16 banks, MP5's pilot (m505) takes the last free one (126). Every other MP5 game is stored in the
archive **without a bank row** and shares bank 126:

- `msm_groups.Group.swapped`: data, samples and sound entries are appended (renumbered above MP6's ids), no bank
  row. `with_groups` returns each group's 0x20-byte bank entry and refuses one bigger than the biggest bank (the
  boot-time buffers are sized from the archive's own banks: MP6's largest sample block is `0x2B4560`, the largest
  MP5 group `0x85FE0`).
- `SWAP_TABLE` (section 15 `+0x28C0`, 44 rows; 24 used): {u16 overlay, u16 bank, 0x20-byte entry}, ended by overlay
  0xFFFF. MP5 games have **no** `SOUND_GROUPS` row (that table has 21 rows, MP7 uses 16).
- `HuAudDllSndGrpSet`'s hook (`SOUND_HOOK`, section 15 `+0x3000`) looks the overlay up in `SOUND_GROUPS`; on a miss it
  calls `swap_routine` (`SWAP_CODE`, `+0x2800`), which finds the overlay in `SWAP_TABLE`, copies the entry over
  bank 126's row in the msm library's bank table (`*(0x802D3938 + 0x3EC) + 126 * 0x20`, read on every group load), sets
  `sndGroupBak` (s16 at r13-0x7258: `HuAudSndGrpSetSet` skips a reload of the same group number) to -1, and returns
  r3 = 1, r29 = 126, r31 = `SWAP_TEMPLATE` (a sndGrpTable row: +4 aux -1, +8/+0xC 0, +0x10/0x11 -1). Board overlays
  fall through to MP6's group 0x21 as before.
- Checked by emulating the routine in Unicorn on the built DOL and by unit tests. Confirmed in Dolphin with two
  MP5 games back to back and an MP7 game and a board afterwards.
- **A game that loads its own group** (m433 calls `HuAudSndGrpSetSet(0x59)` at start) must not reach MP6's function:
  MP6 would load MP6's group of that number. `0x8003C5FC` is mapped to an empty MP6 function (`0x8003CD84`, `blr`):
  the hook already loaded the game's group.
- Sounds: each game's sounds become MP6 ids from `0x92A`; `SOUND_PLAY` (`engine.SOUND_PLAY`) names the MP5 players
  (`HuAudFXPlay` `0x8003B3E0` ... `CharFXPlayPan` `0x8003CE40`; the matcher named `0x8003CA88` CharFXPlayPos and
  `0x8003CE40` CharFXPlay, both wrong). Opcodes the copy accepts: `msm_groups.SAFE_OPCODES` (+0x14, 0x19, 0x31,
  0x33, 0x38 for MP5, all used by MP6's own groups, none carry ids).

## 6. Engine mappings

### Structs

| Struct | MP5 | MP6 | Handling |
|---|---|---|---|
| GwPlayer (stride 0x108) | fields from +0x26 are 4 higher | | `Game.words`: bonus `+0x2C` -> `+0x28`, score `+0x30` -> `+0x2C`; unrolled writes at `+n*0x108` (m576: `+0x134/0x23C/0x344` -> `+0x130/0x238/0x340`) |
| GwSystem | mgNo `+0x34`, subGameNo `+0x36`; MgDataTbl stride 0x50 | `+0x38`, `+0x3A`; 0x7C | `base_only` map; per-game `words` (m568/m501/m511/m517/m519/m536) |
| GwPlayerConf | 0x28 long, 4 rows | same | no change; Duelists = `grpNo` 0 and 1 |
| MgDataTbl entry | 0x50 | 0x7C | rebuilt by the step from the MP5 entry plus Game fields |
| Hu3D particle record | 0x44 | 0x48 (a word inserted at +0x30) | `record_rewrite` (below) |
| Mg player record (actor `+0x3C`) | 0x90 | 0x9C | `field_rewrite` + `engine.FIELDS` (below) |
| Mg actor record | 0x88 | same apart from a byte/halfword (+5 / +6, model camera) | games don't touch it |
| HuSprite array | 400 x 0x64, static (`lis -0x7fe0`, +0xE70) | 400 x 0x7C behind `r13-0x74A0` | no game walks it; the setter calls are "array addressing only" |
| Hu3DData (model, 0x134) | static array `0x8021D030` | pointer `r13-0x7358` | `array_rewrite` |
| Light, camera, Hu3DCameraMtx | same layout | `0x80244AB4 -> 0x8027EB74` lights (8 x 0x44), `0x80244A54 -> 0x8027EB14` | `engine.DATA` |

**Particle records** (`translate.record_rewrite`, `engine.RECORDS`, `Game.record_sites`). MP5 games walk
`model+0x120` (the particle data) -> `+0x48` (array pointer), `+0x30` (count) in their own particle hooks, stride
`mulli/addi 0x44`, writing fields `+0x8..+0x10`, `+0x28`, `+0x2C`, `+0x34..+0x3C`, bytes `+0x40..+0x43`. MP6 inserted
a word at +0x30: fields from +0x30 are 4 later, the stride is 0x48. The rewrite tracks owner/record/index registers
in functions that both load the array and step through it, rewrites strides and offsets, and raises on anything it
cannot prove (update-form or indexed access, an offset outside the record, an `addi ..., 0x44` on another register,
a `mulli 0x44` in a function that never loads the array). Options: `record_owners` (the particle data pointer is
loaded from a game struct, not the model: m511 8 loads, m517 8), `record_skip` (arrays of the game's own with the
same stride, and Hu3DGlobalLight whose lights are 0x44 in both: m503, m514, m511, m574, m576, m433). Edits per game:
m555 15, m544 45, m507 23, m504 23, m568 41, m501 20, m519 22, m506 20, m517 119, m503 24, m514 23, m511 94, m574 10,
m536 45, m580 24, m433 46; none in m505, m542, m570, m515, m510, m565, m563, m576 (m576 has only an array of its own). A call that gets a record
pointer in an argument register is listed for review: `DCStoreRangeNoSync(base, count * 0x44)` takes its size from
the rewritten `mulli`.

**Mg player record** (`translate.field_rewrite`, `engine.FIELDS`, `Game.field_sites`). Mapped from `MgActorExec`
compared in full (1234 vs 1178 words; `sbs` stops at 600: use `SequenceMatcher` on `normalize`), field by field from
code that does the same thing on both sides, **not** from the create function's clear order (that pairs the vectors
wrongly):

| MP5 | MP6 | What |
|---|---|---|
| +0x00, +0x04, +0x0C, +0x10 | same | flags/setup words |
| +0x20 (vec) | +0x44 | rotated displacement |
| +0x2C (pos) | +0x50 | position (same sums feed Hu3DModelPosSet) |
| +0x50 (vec) | **+0x2C** | the displacement vector m576 writes: the engine adds it to the position: found only by the full MgActorExec alignment |
| +0x5C (vec) | +0x5C | |
| +0x68, +0x6C, +0x70 | same | |
| +0x74 / +0x78 / +0x7C / +0x80 | +0x38 / +0x74 / +0x94 / +0x98 | collision attributes |
| +0x84 | +0x90 | collision attributes |
| +0x88 / +0x8C | +0x3C / +0x40 | the setup's last two words (MP5 stores them in the record) |
| +0x38 | (no engine reader) | the game never touches it |

`MgPlayerCreate` and `MgPlayerCreateJumpAlt` return the actor (record at `+0x3C`); `MgActorCreate` returns the record
itself (its +4 is the model). A pointer reaches the game by `lwz rD, 0x3C(actor)` (tracked), from a table the game
keeps (`Game.field_loads`: m576's two tables of four at .bss +0x2CC/+0x2DC, 19 sites) or in r3 of a callback
(`Game.field_args`: m576 `0xFA0`). To find what the rewrite misses: list every D-form access at a mapped offset
that is not in the edit list, then every table load followed by a mapped offset. MP6's actor setup starts a
process that clears CPU players' pad input each frame; it does **not** run `MgActorExec` twice (the plan feared it).
MP6 also swaps mariomot file 4 for 117 in the motion list and inserts a float in the collision setup struct.

### Data maps (`engine.DATA`, MP5 -> MP6)

GwPlayerConf, GwPlayer (`base_only`), MgDataTbl (`base_only`), Hu3DCamera `0x80243830 -> 0x8027D530` (16 x 0x58),
Hu3DGlobalLight `0x80244AB4 -> 0x8027EB74`, Hu3DCameraMtx `0x80244A54 -> 0x8027EB14`, Hu3DCameraNo `0x802A76DA ->
0x802DDA86`, CRot/Center/CRotM/CenterM/CZoomM, CZoom `0x802A77AC -> 0x802DDB6C`, MSL `__float_nan/__float_huge`,
`__files` (`0x801F0918 -> 0x80262B68`), GwSystem (`base_only`), esp tables x2, HuPad sdata, heap table, printfunc
sdata, GlobalCounter (`r13-0x7A54 -> r13-0x75A4` = `0x802DD85C`, main's per-frame add, 18 sites in both),
omSysExitReq, omUPauseFlag (`0x802A7764 -> 0x802DDB14`), and two Bonus-setting words (section 7). `mp7_data_map` found
most (vote on matching functions' addresses); never use `--span` on small-data addresses.

### Calls

`engine.VERIFIED` holds 144 hand-checked pairs, each with a note. The families:

- **Matcher naming is by position and often wrong.** MP5 `0x80027FE4` is Hu3DZClearLayerSet (not
  ProjectionTPLvlSet); `0x8002CEB8` is Hu3DAnimBankSet (not AnmNoSet, an exact match two functions later);
  `0x80008444` is HuDataSelHeapReadNum (not HuDataSelHeapRead); `0x80007CD8` is HuDataReadNum (not HuDataRead);
  `0x8003CA88`/`0x8003CE40` are sound players. Name an unmatched call from its callee and its neighbours (both DOLs
  link the engine in the same order), then `sbs` the pair and read what it stores.
- **Identical-code duplicates:** `0x80003458` (memset: pinned to `0x80003590` so confirmed games do not change),
  `0x800557C8` = CharMotionEndCheck `0x8005C8CC` (callee `Hu3DMotionEndCheck`; `0x8005C910` is CharMotionShiftIDGet),
  `0x80143FC8` = PSMTXRotRad `0x800A1028` (by its callee), `0x8000AA48` = HuMemDirectMallocNum `0x8000B4CC`,
  `0x801767D4` = fmod `0x800F8654` (MSL wrappers, section 9).
- **MP6 differs by a call or a default:** Hu3DModelCreate/HookFuncCreate (also set model +5 to 0xFF), Hu3DModelKill (MP6
  adds a DieKill for attr bit 0x08000000), MgTimerCreate/Kill (MP6 places the timer from a table), MgScoreCreate,
  CharModelVoiceFlagSet (13 vs 14 characters), the Hu3D*Light calls (MP6 replaces a zero direction), GX.
- **GX by emulation:** `gx_replay` runs the function from both DOLs in Unicorn and compares the FIFO writes and GX
  state: GXSetTevColor (1,728 parameter sets), GXSetChanCtrl, GXSetCullMode (4 modes), GXSetFog (150 calls) are
  identical. Do this for any SDK call rated near or missing instead of reading it.
- **HuSprite API (HuSprCreate, GrpMemberSet, PosSet, GrpPosSet, AttrSet/Reset, TPLvlSet, ScaleSet, ColorSet,
  BankSet, PriSet):** same code apart from the array addressing; the one real difference is HuSprCreate's attr
  default (shim). `HuSprBankSet(group, 7, ..)` inside MP5's MgScoreCreate is handled with it.
- **Mg actor API:** MgPlayerCreate, MgPlayerCreateJumpAlt, MgActorCreate, MgActorExec, ColMapKill, VecChase,
  ColAttrSet/Reset, PosSetRaw, PosGet: all in VERIFIED, with every field they clear or set agreeing with `FIELDS`.
- **Motion overlay calls** (MP5 `0x80028664`... = MP6 `0x8002CAAC`...; Set, Reset, TimeGet, MaxTimeGet, TimeSet,
  SpeedSet) were named from their neighbours.
- **ScoreBox trio:** MP5 `ScoreBoxCreate(w, h)` = MP6 `MgScoreBoxCreate`, TPLvlSet and DispSet likewise (both build the
  same one-sprite box from mgconst.bin files 46 and 47).
- **Stubbed / mapped to an empty function:** `HuAudSndGrpSetSet` (m433, section 5).

### MgScoreCreate

The caller passes a score sprite's data number (mgconst.bin `0xC30035/37/39`); the function compares it with
`0xA3....` values to choose a style 0-2 (anything else is style 3, sized from the sprite, in MP6; MP5 uses style 0).
The second argument is the optional "unit" sprite; -1 is the same in both. mgconst 54, 55, 56 have MP6 twins (style kept);
mgconst 53 has no twin and is borrowed (style 3 in MP6): the spacing of its digits is one of the unchecked details
(m506 passes 53 and 54; m510 passes -1 three times; m503/m514 pass -1).

### Shared archives

- `mgconst.bin` (dir 0xC3 in MP5, 0xA3 in MP6): files 32-35, 49, 50, 54, 63, 69, 70 have MP6 twins; 48 and 53 do
  not (borrowed). Used by m503, m506, m507, m510, m514, m563, m576, m574, m433, m580, m536.
- `effect.bin` (0x32): files 1 and 2 have twins (m576 file 1, m570 and m433 file 2).
- `gamemes.bin` (0x34): files 20-30 have **no** twins (m433, m580, Bonus-mode text): borrowed.
- `w03.bin` (0x100): files 0, 1, 4 have no twins; `w03s.bin`, `m553.bin` and `m525.bin` are not in MP6. (The survey's
  "borrows" for m576 and m580 were wrong: a `lis 0x100; addi 4` is the model attribute `0x1000004`, a lone `lis 0x80`
  is a constant. m565 borrows m525.bin; check its 51 words.)
- Character dirs: `mario.bin` (MP5 dir 152 = MP6 0x96), `mariomot.bin` (157 = 0x9B); a file maps to MP6 only if it is
  byte-identical for all 11 characters at the same MP6 index, otherwise it is appended to every `<char>.bin`
  (files 220+). Files with no MP6 twin use Toad's copy for Toadette (mariomot 4, 29, 42, 65, 66, 83-85, 114, 115,
  mario.bin 38-40, 92, 95; `dry_run` prints them as "kinopiko: ...").

### False data numbers (do not map)

`lis 1; addi 0xF` = flag `0x1000F`; `lis 3; addi 2` = flag `0x30002`; `lis 0x40` = model attribute `0x400000`;
`lis 0x80` alone; `lis 0x100; addi 4` = attribute `0x1000004`; many `.rodata`/`.data` words in the low dirs (1-0x20)
are coincidences (m504 has 795 "bbattle" words, m515 920): the scan only looks at the game's own, character,
alias, shared and borrowed dirs, but **print and read every per-character table row** and mark packed shorts
(`0x0023002D`, `0x00440030`) as `not_numbers` (m544, m507, m576).

## 7. Game conventions

### Results (what each type writes)

| Type | MP5 writes | Port |
|---|---|---|
| 4P, 1v3, 2v2 | bonus `+0x2C = 10` per winner, score `+0x30` | `Game.words` `+0x2C -> +0x28`, `+0x30 -> +0x2C` |
| Battle (m536 as MP5 had it) | `+0x2C` = dense rank (0 best, ties share); the 10-for-a-winner branch is only taken when the table type is not Battle | **not used any more**: m536 is a 4P game here, see below |
| Duel (m542, m544, m555) | `+0x2C = 10` for the winner | same; duelists found by `GwPlayerConf` grpNo 0/1 |
| m580 (Ice Hockey) | **nothing**: only calls `MgSeqWinnerSet(a, b, c, d)` with the winners' numbers (-1 none) | the MgSeqWinnerSet shim (m580 only) |
| m433 | the game adds 10 itself at `.text 0x1F24` (read) / `0x1F64` (write) with the practice flag checked | `Game.words` |

**Bill Blasters as a 4P game** (user's request: no ranks, the winner is whoever wins). Its table type is 4P, so the engine
expects what a 4P game writes: `+0x28 = 10` per winner, 0 for the rest, and a banner from `MgSeqWinnerSet` that the game itself
must call (the Battle flow showed ranks; m536 never calls MgSeqWinnerSet). The game's own code is left alone except:
- `.text 0xB05C` (`bne` over the rank store in practice) is a nop, so the ranks are always stored; `0xB074` stays
  `+0x2C -> +0x28` (the dense rank, 0 best, ties share, written for all four players by the function at `0xADEC`);
- `HuAudSStreamFadeOut` (`0x8003C0A4`, called once at `.text 0x6538`, right after the ranking function at `0x6524` and
  before the game's jingle) is routed to `source.result_shim` for m536 only (`Game.shim_calls`, `engine.GAME_SHIMS`). The shim reads
  the four ranks: rank 0 = winner (+0x28 = 10), the rest 0; **all four at rank 0 (nobody scored) = a draw** (nobody is paid, all
  -1); calls MP6's `MgSeqWinnerSet(w0..w3)` (-1 for a slot that didn't win); clears the four bonuses again when the practice
  flag is set; restores r3/r4 and tail-calls MP6's fade-out. Emulated in Unicorn for ranks [1,0,0,2], [0,1,2,3], [0,0,0,0],
  [2,1,0,0] and practice (all as expected); unit tests in `tests/test_mp5_shims.py`.
- The game's own 10-for-winners loop (`.text 0x21D4`, only taken when the table type isn't Battle) walks a winners list that
  nothing fills, so it is harmless.
- The game has no more Battle thumbnail row (the `board*.bin` files changed back).
**Check in Dolphin:** the banner and the winner's +10 in a party, a tie for first (several winners), nobody scoring (draw), and
Free Play (banner shown, no coins).

Practice mode (flag `0x1000F`) writes nothing; games check it themselves. Count every GwPlayer write in a game by
hand: the dry run does not check them.

### Records (GWRecord)

`GWRecordSet/Get` (`0x80037CD0/0x80037D24`) take a minigame number as the id, which collides with MP6's own 8 slots.
Each source has a RAM table (`minigame_port.record_shim`: MP7 section 15 `+0x1E00`, MP5 `+0x1F00`, 0x100 bytes
each; not saved, nothing written in practice; records last until power-off). Start values per id
(`engine.GW_RECORDS = {0: 0, 1: 0, 2: 0x4650, 5: 0, 9: 0}`) matter for **lowest-wins** records: id 0 (m506) and
id 5 (m514) keep the highest (start 0), id 1 (m510) the highest, id 9 (m574) the highest, **id 2 (m511) keeps the
LOWEST** (the best player's frame counter; its own ceiling is 0x4650 = 18000 frames, so that is the start). Timers
count 1/50 s and display minutes:seconds:hundredths: a start value is seconds x 50. MP7's: `{0: 3600, 1: 1750, 3: 3600,
0xB: 0}`; Snow Ride (m706) starts at 35:00 (1750) by the user's choice.

### Bonus-mode settings (Ice Hockey, Beach Volleyball)

Both read variables set by MP5's Bonus-mode menu (message banks 0x16-0x18): fixed at defaults by pointing the reads at
a zero word in the code region (`engine.DATA`, `SECTION15_PORTS + 0x400 - 4`):
- Ice Hockey `0x802A7952` (halfword): 1 -> 3000 frames, 3 -> 15000, anything else 9000. Zero gives 9000 (3 minutes).
- Beach Volleyball `0x802A795C` (halfword -> mode, 0..2, out of range -> 0) and `0x802A7952`'s low byte (points to win,
  valid 1..99, otherwise `li r0, 0xF` at `.text 0x470` = 15) and high byte (valid 1..10, otherwise 10). **The user chose 7
  points to win:** `Game.words` rewrites that default (`0x3800000F -> 0x38000007`).

MP5's `GameMesCreate` gives overlays 11 and 90 their own message style; MP6's gives the default.

## 8. Notes per game

Only what is not in `games.py` comments or the tables above.

- **m505 Pushy Penguins** (the pilot): the penguins are sprites pre-rendered with `GXCopyTex` into RGB5A3 textures
  (hook `.text 0xB694`; two passes `0xD28C` 56x60 for the ice, `0xDC5C` 80x68 for the water; the shadow masks are I8
  26x22). Under MP6 the copied background came out opaque (black squares). Fixed by a colour key in the two passes
  (`games.PUSHY_PENGUINS.words`: take alpha from the texel where its colour is above black); the root cause (why MP6
  keeps the copy's alpha opaque) was never found. No other game calls `GXCopyTex` (checked `0x80155D24`).
- **m542 Countdown Pound:** `CZoom` map; per-character motion tables (13 rows of 9 numbers, one dir per character)
  go through `char_aliases`. The `lis 1; addi 0xF` at `0x63B0` is the practice flag.
- **m555 Sky Survivor:** the yellow flash in the victory screen was a particle hook (records).
- **m504 Chomp Romp:** four split-screen cameras, four shadow-map passes; its own copies of the four music wrappers
  (`music_wrappers` `0x6F4/0x76C/0x794`, `unused_code` for the two-argument one).
- **m568, m501, m511, m517, m519:** read `GwSystem.mgNo` and index MgDataTbl by `mulli 0x50` (`games.MGNO_STRIDE`
  words: `+0x34 -> +0x38`, `0x50 -> 0x7C`).
- **m501 Coney Island:** `.text 0xB720`: `addis r4, r28, 0x9D` + `addi r4, r4, 0x40` in a loop (r28 = 0..3):
  mariomot.bin files 0x40-0x43. `Game.loop_sites`; the MP6 files must be consecutive, so when their twins are not
  `resolve_characters` appends the whole run as a block (`mario.bin` 0x10F-0x112). Jingle in a register
  (`music_indirect`).
- **m519 Mario Mechs:** three sub-games (pictures `0x13`, `0x12`, `0x14`, movies), five pages, 535 KB group.
  `GwSystem.subGameNo +0x36 -> +0x3A`; MP5 picks `GlobalCounter % 3` when it is -1 (MP6's flow sets -1 in the same
  function). Sub-game pictures and second pages are numbered after every game, so adding a game moves them
  (`append_rows(..., ours=)` rewrites the step's own rows).
- **m565 / m563:** Mg player record. Flower Shower has four pages (second help page, no second controls page).
- **m506 Leaf Leap:** units sprites 53/54 (see MgScoreCreate); `HuSprBankSet`; `TexScrollAllKill`; 12 flag sites.
- **m517 Flatiator:** the most GX (fog, culling, a local light) and 8 particle owners.
- **m503 Chimp Chase:** music 0x51 at seven sites; overlay motion calls; Hu3DGlobalLight attribute bit.
- **m514 Triple Jump:** no result jingle; two matcher conflicts.
- **m511 Hydrostars:** biggest sound group; Hu3DCameraNo; lowest-wins record.
- **m574 Panic Pinball (2v2):** teams from GwPlayerConf; Hu3DGlobalLight[n] at `0x21C` skipped.
- **m536 Bill Blasters:** was ported as a Battle (a `BATTLE_THUMBS` row is needed for type 3: a missing row crashes the choice
  screen) and later changed to 4P (section 7); jingle in a register at `0x658C` (`music_indirect`).
- **m576 Frozen Frenzy:** full actor API (8 calls), the `+0x50` vector the game writes, 19 table loads and a callback
  with the record in r3, six unrolled GwPlayer writes (`0x46AC`-`0x4840`), `record_skip=(0xC270,)`, `not_numbers`.
- **m580 Ice Hockey:** see section 7; 66 data numbers (m580.bin x58, mario.bin x5 files 213-217, mariomot.bin x3 142-144 with no
  twin and appended, mgconst x4, gamemes x11).
- **m433 Beach Volleyball:** stub table row; its particle hook init loop at `.text 0xF240` is `addi r30, r31, 0x48` (the
  address of the array **pointer**, not the array): in MP5 it writes floats past the header; made `lwz r30, 0x48(r31)`
  with the 0x48 stride (`Game.words`) and skipped by the record scan (46 edits). `HuDataReadNum`, `DCStoreRange`,
  `HuAudSndGrpSetSet` mapped by hand; Hu3DGlobalLight at `0x274` skipped.

## 9. Bug catalogue

What the user saw, the cause, the fix, and how it was found. Every one was confirmed fixed in Dolphin.

| Symptom | Game(s) | Cause | Fix | How found |
|---|---|---|---|---|
| Black rectangles around the penguins | m505 | sprite pre-render copies keep an opaque background under MP6 | colour key in both passes | GXCopyTex hook analysis; three tries (alpha RASA both passes: every penguin vanished; pass 1 only: ice penguins vanished; **TEXA in both** worked) |
| White/beige/green screen washes and flashes, yellow victory flash | m544, m568, m507, m555 | particle records 0x44 vs 0x48 in the games' own hooks | `record_rewrite` | FIFO recording: depth-test-on, depth-write-off textured quads; the hook's `mulli 0x44` |
| Black screen after the intro, music keeps playing | m504 | `fmod` mapped to `exp`: heading NaN, every position and camera NaN | `engine.VERIFIED` pin; `make_calls` now checks every MSL wrapper by its callee | RAM dump (Dolphin: View > Memory > Dump MRAM, `AppData\Roaming\Dolphin Emulator\Dump\mem1.raw`): player structs NaN; the wrapper's callee was MP6's fmod word for word |
| Solo winner vanishes in the celebration | m570 | the same fmod mapping | same | same |
| Green flashes when the Chain Chomp moves | m507 | particle records + fmod | both fixes | |
| Invalid read in the data loader at `0x80009114`, gem counts always 0 | m576 | `lis 0x32; addi 1` (effect.bin) and `lis 0xC3; addi 0x31` (mgconst.bin 49) not remapped: MP6 read `kinopiko.bin` and a model file as sprite animations | `shared_dirs=(0x32, 0xC3)`; same gap fixed in m574 (mgconst 48, 69); `dry_run` warns now (`port.unlisted_dir_pairs`) | the log's `data num 320001` / `c30031` (MP6 dirs 0x32 = kinopiko.bin, 0xC3 = minikoopaRmdl3.bin) |
| NaN positions in general | | a wrong math or getter mapping upstream | | check MSL wrappers and the families of tiny identical functions |
| T-posing Mario, invalid read in `MDObjCall` (MP7) | | an `addis rD, rA, dir` data number missed | scan all instruction shapes | |
| Free Play full load overflow, OSPanic `dvd.c:63` (MP7) | | 12 appended pictures in `instpic.bin` | `mg_capacity` one-file reads | |

Debug tools that worked: FIFO recordings (draw-call level), Dolphin RAM dumps (state), the log (`OSREPORT` lines
include `data num` of every `HuDataReadNum` call, `mp5 sfx <id>` for unmapped sounds), `gx_replay`, `sbs`.

## 10. Procedures

### Adding another MP5 minigame

1. Add its MP5 facts: table index, overlay, dir (read the overlay table, **not** the table row if it is a stub), the
   pictures/pages, the MusyX group (from the sound ids it plays), type. A `Game` with `data_numbers=0` goes at the
   end of `GAMES` (the entry number follows its position).
2. `python -m tools.mp5port.survey` (edit `GAMES` in it first; writes `build/GP6P01/mp5_survey.json`) for the call
   list, music calls, a scan of every MP5 dir, unmapped data and the sound group.
3. `python -m tools.mp5port.make_calls <every game's REL, existing ones included> <new>`: **always pass every game**
   or their exact matches drop out of `calls.py`. It stops on a matcher conflict (pin in `VERIFIED`) and on an MSL
   wrapper mismatch.
4. Check each near/missing call with `sbs`, add it to `engine.VERIFIED` with a note (or `SOUND_PLAY`).
5. `python -m tools.mp5port.dry_run <key>` and fix what it names, in this order: data-number count (print the list,
   decide false positives), `shared_dirs`/`borrowed_dirs`, music (`li` offsets), unmapped data (`engine.DATA`),
   flags (`engine.FLAGS`), GwPlayer words, particle records (`record_sites`, owners, skips), Mg player fields.
6. Run the step **twice** (compare hashes), `python -m pytest`, `ruff check ..`.
7. Diff `build/GP6P01` against the snapshot from before: only the step's own files should differ (the known exception
   is `w03Dll.rel`).
8. Deploy only when the user asks: back up what is replaced in `root-backup/deploy-<date>-<what>/` (with a
   NEW_FILES list), copy, `python -m tools.scripts.build_iso`, ask for a fresh Dolphin save state (the DOL changes
   with every game). Record the result in the step docstring.

### Per-game checklist (every time)

Print every per-character table row; list every GwPlayer write; check music in every shape (`li`, wrapper, register);
check `shared_dirs` against the `lis dir; addi file` pairs of 0x32/0x34/0xC3; look at strides `0x44`, `0x48`, `0x64`
in the REL; count `GwSystem`/MgDataTbl reads; check the game's result convention (section 7); compare the winner path
with `MgSeqWinnerSet`; check whether the game loads its own sound group.

### A new source game (Mario Party 4, 6 ... into MP6)

Follow the general guide, sections 3 and 10. In this batch the following were new relative to MP7 and will recur:
a source `MgDataTbl` with another stride; a different sndGrpTable row size; a static `Hu3DData`; per-source code
regions; a particle/actor record that differs; GX/SDK calls to verify by emulation; sources with fewer characters
(stand-ins); games that bypass the engine's results (shim); Bonus-mode settings (point at defaults); the 127-bank
limit (swap); dirs MP6 shares under the same name (check by content and list them explicitly).

## 11. Tools

All read-only, run from `src/`:

| Command | Does |
|---|---|
| `python -m tools.mp5port.dry_run [key ...]` | translate and run the step's checks without writing; warnings for unlisted shared dirs |
| `python -m tools.mp5port.sbs <mp5> <mp6> [--all]` / `--list 5\|6 <addr> <count>` | masked side-by-side of two DOL functions (max 600 words) |
| `python -m tools.mp5port.make_calls <rel> ...` | regenerate `calls.py` (all games every time) |
| `python -m tools.mp5port.survey` | survey of games for planning |
| `python -m tools.scripts.mp7_rel_coverage <rel> --source mp5` | exact/near/missing calls |
| `python -m tools.scripts.mp7_rel_dis <rel> <start> <end> --source mp5` | REL disassembly with calls named |
| `python -m tools.scripts.mp7_data_map <addr> --source mp5` | suggest the MP6 address of MP5 data |
| `python -m tools.scripts.msm_match <mp7 or an msm path> <first id> <MP6 first id> <count>` | compare sound blocks by sample (voice blocks: MP5's `0x8E` against 177, `0x1F6` against 573) |
| `python -m tools.scripts.gx_replay` | replay the GX SDK functions it lists from both DOLs in Unicorn and print how many calls differ (`pip install unicorn`, tested 2.1.4); add a function to it to check another |

Pitfalls: Windows heredocs mangle backslashes (write edit scripts with a file tool); `sbs` compares at most 600
words; `make_calls` needs all games; a script named `dis.py` shadows Python's `dis`.

## 12. Capacity at the end of the batch

| Resource | Used / room |
|---|---|
| MgDataTbl rows | entry 128 / 164 (`minigames.MG_ROWS`; hard ceiling 254) |
| Overlays | 170 / 256 |
| Data dirs | 301 / 384 |
| Battle thumbnail rows | `BATTLE_THUMBS` has 64 rows; the batch added one (Bill Blasters) |
| Swap table rows | 24 / 44 |
| MSM banks | 127 / 127 (full; swapped groups have no bank row) |
| Sound pairs (MP5 table) | well under the 767 available |
| `<char>.bin` appends | files 220+ (limit: 16-bit file numbers; the archive had 269 files at the time of the check) |
| Message banks | no record limit (count + 32-bit offsets); whole file is read into HEAP_HEAP at boot: 15 games added 3-5 KB per language |
| MP5 code region | section 15 `+0x0` to `+0x2000` (may grow; the motion hook sits at `+0x2000`, SWAP_CODE at `+0x2800`) |

## 13. Unverified details

The user played every game and reported them good. Not checked beyond that (no sample-level or side-by-side check):

- Toadette's stand-in motions in each game (list in section 6).
- MP5 voice block `0x1F6+n -> 573+n` (MP6's voices are new recordings; knockout voices by ear).
- m506's score unit sprite 53 spacing (style 3 in MP6 vs 0 in MP5).
- The MP5 particle init loop in m433 (changed to what it evidently meant; MP5's behaviour wrote past a header).
- The default 10 of Beach Volleyball's third Bonus setting (the high byte of `0x802A7952`).
- A full party on a board with only MP5 games in the pool (the MP7 batch's party test is also still open).
- The root cause of m505's opaque sprite copy.
