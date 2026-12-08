# Bowser's Pinball Machine (board 12)

Mario Party DS's *Bowser's Pinball Machine* as an MP6 party board. It keeps MPDS's layout, rules and gimmicks and uses
MP6's mechanics and presentation: Star purchase, shops, orbs, day and night, UI. Unlike Pagoda Peak (MP7 shares HSF and
archive formats with MP6), MPDS shares **nothing**: models, textures, spaces, text and music all have their own readers
and converters.

Paths are relative to `src/`. Addresses are PAL (GP6P01). "Node" is MPDS's 0-based space index; **MP6 space id = node
+ 1**. How extra boards work in general: [adding-a-board.md](adding-a-board.md). Status and open work:
[plans/bowsers-pinball/README.md](../../plans/bowsers-pinball/README.md).

Contents: 1 What you need · 2 Steps and files · 3 Status · 4 Decisions · 5 Rules · 6 Presentation · 7 MPDS formats ·
8 Conversion pipeline · 9 Engine facts · 10 Identity, music, orbs and the Snag Bag · 11 Working on it

## 1. What you need

None of these are in the repository.

| What | Where | Used by |
|---|---|---|
| Mario Party DS (Europe) (Rev 1) ROM, game code `A8TP` | `orig/` (`paths.MPDS_ROM`) | `pinball_archive`, the `mpds_*` scripts |
| A picture of the DS board's name screen | `orig/pinball/logo.png` | `pinball_identity` |
| A recording of the board's music | `orig/pinball/bowsers-pinball-track.m4a` | `pinball_identity` |
| A picture of the Snag Bag (50x60, on pale blue) | `orig/pinball/snag-bag-sprite.png` | `pinball_snagbag` |
| ffmpeg on the PATH, `tools/bin/VGAudioCli.exe` | | `pinball_identity` |
| `build/GP6P01/main.elf` and the Close Call toolchain | | the board REL (no ninja) |
| The full MP7 and MP5 minigame batches | | the data dir, track and logo numbers follow theirs |

Optional:

- **Select art.** `tools/mpds/board_art.py` crops a top-down render of the converted board. Make it with
  `python -m tools.mpds.board_hsf` and then
  `python -m tools.scripts.hsf_preview build/mpds/bmap_05_LZ/entry_20/model.hsf`. Without it the board select shows a
  copy of Pagoda Peak's pictures. Change `BOARD_BOX` or `lettering()` there if the crop or banner looks wrong.
- **Textures.** Put `<texture name>.png` in `orig/mpds_textures/` (`paths.MPDS_TEXTURES`) to replace the automatic
  upscale, at the DS size times a power of two. A mirrored texture can also take `<name>_flipS.png` / `_flipT.png` at
  the baked size.

## 2. Steps and files

| Step (`apply_all.py`) | Gives board 12 |
|---|---|
| `clone_board`, `party_pages`, `pagoda_peak`, `pagoda_board` | Board number 12, overlay `0x79`, sound group, alias to Snowflake Lake, board select page 2 slot 1, table rows (from the registry, `tools/lib/extra_boards.py`) |
| `pinball_board` | Select description (bank 2 record 16) and `mdparty.bin` art |
| `pinball_archive` | `data/w08.bin` (data dir 302 with the full minigame batches) and the REL `dll/w08dll.rel` |
| `pinball_friend` | Friend space picture (`bmasu.bin`), its draw hook (DOL), message bank `0x4C` (all the board's event text, English) |
| `pinball_identity` | Logo and name card, welcome line, results label, orb list, music |
| `pinball_snagbag` | The Snag Bag orb: orb 9's rows and hooks (DOL), its orb list row and model (`capsule.bin`) |

Each script's docstring has the addresses and file numbers; `tools/README.md` has the dependency table. The archive's
file list is in `apply_pinball_archive_patch.py` and must match `pinball.h` `FILE_*` (a test checks).

The REL, `src/REL/w08Dll/`:

| File | What |
|---|---|
| `board.c` | Skeleton, cameras, shops, the "?" hook, a frame object |
| `star.c` | The Star moving among six spots |
| `friend.c` | Friend spaces by day, Duel by night |
| `parts.c` | The parts always on the table: flippers, plunger, cannon, spring pads, coin box, shell |
| `flipper.c`, `cannon.c`, `plunger.c`, `starzone.c`, `flame.c` | The events with those parts (section 5) |
| `wheel.c`, `bet.c` | The Wheel of Wonder and its wager box |
| `spinner.c` | The arch with three turning reels (always on the board) |
| `snagbag.c` | The Snag Bag orb's use |
| `move.c` | Shared: messages, reactions, DS-frame timing, arcs, curves, camera following, camera-facing models |
| `pinball.h` | Game declarations, `FILE_*`, `MES_*`, hook addresses |

Python: `tools/lib/mpds.py` (ROM reader), `tools/lib/hsf_write.py` (HSF writer), `tools/mpds/` (converters and drawn
art).

## 3. Status (2026-11-29)

"Confirmed" means the user saw it working in Dolphin.

| Feature | State |
|---|---|
| Converted board, spaces, board select slot, opening / view-map / next-Star cameras | confirmed |
| Walking, shops, the Star (including the first Star in the top zone) | confirmed |
| Friend space and its picture | confirmed |
| Event animations | confirmed ("happy with all the animations"); the wheel, spinner and wager box were not named separately and the checklist below was not gone through |
| Logo, name card, welcome line, results label, orb list, music | the user says they "seem good"; not reported one by one |
| Snag Bag | confirmed working (tested with a temporary weight of 127; normal odds are 15). CPU use not seen |
| Reactions and the spinner's chest lid | built, not checked |
| Dark orbs (map light) | fixed, not confirmed |
| Friend / Duel swap at night and back, a CPU choosing a partner, team colours after ending on a Friend space | not reported |
| Other boards' "?" spaces still green and their orbs unchanged | not reported |
| A full game to the results, frame rate, memory | not reported |
| The Miracle space and the always-Bowser space | built, not checked |
| Event sounds, night tint | not built (left for later by the user) |

### Checklist for the events (each with a human and a CPU)

- Parts: visible from near and far (culling), flippers resting on the right side of level.
- Flipper, both sides: swing direction, flight, landing on the box, coin shower.
- Cannon, both spaces and both sides: pad and space rising together and settling; the player in the barrel's mouth;
  stick, count and A; smoke and ring; the barrel back at rest.
- Plunger, both outcomes: the space going and coming back; the slide onto the head; Bowser's portrait; the ride
  following the rail (heights read off the model) and the fork.
- Star Zone: the box (size, facing, hand), the Stars coming down, walking on with the right move count.
- Zero Flame: fireball, burst, the "0" fading, with both Stars and coins and with only one of them.
- Wheel of Wonder: wager and section controls; camera distances (`wheel.c` `SPIN_ZOOM`, `CHOOSE_ZOOM`; the DS field of
  view was not read for them); the light on the wheel's segments and its speed; the coin on the x2 / x3 / x5 boxes; the
  help windows' button pictures; whether the player's model is in the way.
- Wager box: size and height above each character (`bet.c` `BET_HEIGHT`, `bet_art.py` `UNIT`), facing the camera.
- Spinner: arch and reels not culled away from elsewhere; camera; reel speed; `STOP_DELAY`; payouts; walking on after.
- Translucent parts (smoke, rings, fireball, "0").
- All timings and cameras are fitted from video, so expect a tuning round.

## 4. Decisions (the user's)

| Topic | Decision |
|---|---|
| Friend / Duel | The six Friend/Duel spaces are **Friend by day, Duel by night**. Duel is MP6's space kind 5. Friend is new: the lander gets 5 coins and picks a player who also gets 5. CPUs pick the player with the fewest Stars, then coins (our choice) |
| Star | MP6 Star space (kind 7) and purchase, 20 coins, moving among MPDS's six Star spots (MPDS picks at random). A new game's first Star is only on the four top spots |
| Shops | MP6 shops where MPDS's are, with Snowflake Lake's shopkeeper, day and night alike |
| Orb spaces | MPDS's two Hex spaces (nodes 17, 43) become MP6 orb spaces. Extra ones may be added on plain blue spaces, never a Star spot; the user picks them |
| Look | DS geometry as is, textures upscaled, MP6 lighting. Night: same model with a tint (optional glowing bumpers) |
| Zero Flame | As in MPDS: all coins and Stars. The only escape is not landing there (items used before moving) |
| Star Zone, plunger | MPDS's odds, favouring lower ranks |
| Wheel of Wonder, spinner | As close to the DS as possible: the timing, speed and look match, drawn with MP6 textures and UI |
| Cannon | Turned by the player during a countdown (Control Stick, A fires early; DS: tap the arrows); only the head shows |
| Changed spaces | Node 30 (id 31, blue on the DS) is a Miracle space; node 36 (id 37, blue on the DS) is a Bowser space, day and night |
| Spinner payouts | Heap 10, then by pile count: 2 piles 20, 3 piles 30, 4 40, 5 50, 8 stacks 60 (the last three assumed) |
| Pinball parts | Separate static models animated in code; MPDS's `ANMF` animations are not converted |
| Orb list | Pagoda Peak's without the Cannon, plus MPDS's Snag Bag |
| Snag Bag | 5 coins; a bit more common than other orbs; the user picks a rival and one of that rival's orbs is taken at random; a rival with no orbs can't be chosen |
| Select banner, welcome line | Plain lettering banner stays; "Welcome to Bowser's Pinball Machine!" |

## 5. Rules, read from MPDS overlay 79

From the disassembly, not from a wiki or from play; not compared with the running DS game.

| Nodes | Space ids | Hook | Event | Overlay 79 function |
|---|---|---|---|---|
| 11 12 51 52 (green) | 12 13 52 53 | land | Flipper | `0218671c` |
| 22 24 (green) | 23 25 | land | Cannon | `021858cc` |
| 41 42 (green) | 42 43 | land | Wheel of Wonder | `021844ec` |
| 46 47 48 (green) | 47 48 49 | land | Plunger | `0218725c` |
| 53-57 (green) | 54-58 | land | Zero Flame | `02187e98` |
| 15 (path) | 16 | pass | Spinner | `02186258` |
| 62 (path) | 63 | pass | Star Zone reward | `02188e30` |

That is all 16 green spaces, and all 23 of the board's strings are used by these functions.

**Flipper.** The flipper knocks the player into the bumper, which pays **10 coins**; the player lands on node 33.

**Cannon.** The player picks node 9 (left side) or node 45 (right side); both cannon spaces offer both. A CPU picks
50 / 50.

**Plunger.** Roll 0-99: **Star Zone** (node 61) if the roll reaches the threshold for the player's rank, else **Bowser
Zone** (node 63). The turn ends there.

| Rank | 1st | 2nd | 3rd | 4th |
|---|---|---|---|---|
| Threshold | 90 | 80 | 75 | 70 |
| Star Zone chance | 10% | 20% | 25% | 30% |

**Star Zone.** 1, 2 or 3 Stars by rank, then the player walks on (62 leads to 58). 2nd's row is stored summing to 110,
so its 3-Star chance comes out as 10%.

| Rank | 1 Star | 2 Stars | 3 Stars |
|---|---|---|---|
| 1st | 60% | 30% | 10% |
| 2nd | 50% | 40% | 10% |
| 3rd | 30% | 40% | 30% |
| 4th | 10% | 50% | 40% |

**Zero Flame.** A player with no coins and no Stars is skipped. Otherwise all coins and all Stars are lost. No dodge,
roll or choice.

**Spinner.** Free. A random symbol 0-5 (about equal odds) shows on the two outer reels and the player stops the middle
one. A match pays 10 x (symbol + 1) coins. The middle reel starts at a random frame and runs 4 animation frames per
game frame, 20 per symbol (a full turn is 30 game frames). A CPU waits `(roll % 5) * 5` frames, so its result is
effectively random.

**Wheel of Wonder.**

- With no coins: a message and nothing else. Otherwise wager 1 to min(coins, 99), taken at once, then pick **x2, x3 or
  x5**.
- A light runs round the wheel until the player presses. **It stops on that frame: no slowdown.**
- 12 positions clockwise from the top: 0-1 are x5, 2-5 x3, 6-11 x2.
- A hit pays wager x multiplier (at most 999); a miss pays nothing. The stop position blinks for 120 frames (7 of
  every 12 on).
- A CPU doesn't spin: it picks a section at random, wagers `coins / n` (n random 1-8; all of them if that is 0), and
  wins if a 0-99 roll is greater than `base + level`, with base 25 / 15 / 5 for x2 / x3 / x5 and level 2 / 8 / 20 / 50
  for CPU level 0-3. So level 0 has the best odds; we give the best odds to the strongest CPU (which in-game difficulty
  the DS calls level 0 was not checked).

**Friend space reward** was not found in overlay 79 (probably a shared overlay); the user set it (section 4).

## 6. Presentation (from the user's DS videos)

The frame-by-frame sequences are in each C file's header. Frame counts are DS frames (60 a second) estimated from
video; `PinballFrames` scales them.

- **Parts** (`bmap_05` entries): flippers 27, plunger 21, cannon 25, the spring pads under the cannon spaces 28 (at
  `null_CB1` / `null_CB3`), the coin box 32, the shell 29, the "0" 19, the fireball 34. Entry 33 is a yellow hit burst,
  not the video's red landing ring (unused; the ring is drawn).
- **Flipper:** no message. The player lands on the coin box, bounces to node 33 and the coins fall on them.
- **Plunger:** Bowser's line comes before either zone.
- **Star Zone:** two messages, a box of x1 / x2 / x3 with a hand going up and down (no input), then the count.
- **Zero Flame:** a message, the fireball, Stars and coins burst out and fall, the "0", two more messages.
- **Wheel:** measured on video, **a lap is 26 DS frames, not 24**: 2 per position, with position 0 lit about twice as
  long (so the light's animation has 13 frames, which is why the code subtracts 12). The blink repeats every 0.2 s.
  Flow: wager shown above the player (starting at the most), the loss above them, camera down to the wheel, the Bowser
  coin dropping onto the section, camera up over the whole wheel, the light, the blink, back to the player. A miss gets
  no message. The lit wedge is entry 18, a model of position 0 at (215.6, 37.5, -472.5) tilted 20 degrees; the coin is
  entry 24. Section boxes are at x 215.7 -22 / 0 / +22, y 12.1, z -430.7.
- **Spinner:** the reels turn all the time; the left stops, then the right, then a message, then the player stops the
  middle one. The reel runs heap, 2 piles, 3 diagonal, 4, 5 (an X), 8 (two tall stacks). The arch is entry 30 at its own
  position; a reel is a quad (entry 26) whose texture rows are stepped, at the arch's `null_SI1`-`null_SI3` (x -28 / 0 /
  28), scaled 0.6 / 0.9 / 0.6, leaning 5 degrees.
- **Spinner camera:** pitch 28, DS field of view about 22 degrees. For MP6's 30 degrees: target (0, 317, -2320), zoom
  1000. In general DS camera distances need x0.73 (the wheel's are corrected).
- **Spinner win:** the lid with the arch and reels swings 23 degrees up about its back edge over gold chests (80 DS
  frames), then the coins, the cheer and the message; it shuts before the camera leaves. The video's single falling coin
  with sparkles is not done.
- **Spinner stop delay:** after A the middle reel keeps turning for `STOP_DELAY` (12 DS frames) so it can't be timed to
  the frame. Our choice, not MPDS's (the user found it too easy); the value is a guess to tune. CPUs don't use it.
- **Reactions** (`PinballCheer` / `PinballSulk`, `move.c`, MP6's own motions and voices):

| Moment | Reaction |
|---|---|
| Spinner win, wheel win, Star Zone reward | cheer: motion 7, voice `0x23D` |
| Snag Bag victim, after the Zero Flame, wheel loss (CPUs too) | sulk: motion 13, voice `0x249` |
| Flipper hit | voice `0x246` only |
| Plunger ride | stays in the dizzy sit (motion 6) |

## 7. MPDS formats

### ROM and archives

- NitroFS: the FNT/FAT offsets and sizes are the four u32 at header `0x40`; the root directory id is `0xF000`. Game
  data is under `data/`, language files under `data/UK/` (also FR, GE, IT, SP).
- `_LZ.bin` files are LZ10 (first byte `0x10`, u24 size), decoded the BIOS way: flag byte MSB first,
  `len = (hi >> 4) + 3`, `dist = ((hi & 0xF) << 8 | lo) + 1`.
- Table archives: u32 count, then count x (u32 offset, u32 size), offsets relative to byte 4, each entry LZ10 on its own.
- Boards are `data/bmap_00_LZ.bin` to `bmap_05_LZ.bin`; **Pinball is `bmap_05`** (36 entries). `bmap_sys_LZ.bin` is
  shared board data.
- Text banks are UTF-16LE with codes such as `[c3]..[/c]`, `[w]`, `[coin]`. Board events: `data/UK/mpd_045_bmap_05_LZ.bin`
  (23 strings); items: `mpd_070_bmap_item_LZ.bin`. Message numbers in the code are `0xB0000 | index`.

### `bmap_05` entries

| Entry | Content |
|---|---|
| 0-2 | The top screen's 2D map (not used) |
| 3 | Space table |
| 4-15 | `ANMF` animations (not converted) |
| 16 | Camera data |
| 17, 18 | Wheel of Wonder pedestal lights |
| 19 | The Zero Flame's "0" |
| **20** | **Main board** |
| 21 | Plunger |
| 22, 23 | Tiny, unnamed |
| 24 | Wheel of Wonder coin |
| 25 | Cannon |
| 26 | Spinner reel drum |
| 27 | Flippers |
| 28 | Cannon space base and spring |
| 29 | Shell bumper |
| 30 | Spinner body and lid |
| 31 | Star marker |
| 32 | Coin box |
| 33 | Hit marker |
| 34, 35 | Bowser flame effects |

### Space table (entry 3)

A u32 count (64), then 16-byte records: `+0` u16 0, `+2` u16 flags, `+4` u8 index, `+5` u8 type, `+6/+8/+10` s16 x, y
(height), z, `+12` u8[4] links (`0xFF` none). Print it with `python -m tools.scripts.mpds_dump spaces`.

| Type | Nodes | Meaning |
|---|---|---|
| `0x11` (19) | 1 2 5 6 9 13 14 18 19 20 26 30 32 33 36 39 40 45 58 | Blue |
| `0x17` (6) | 10 25 28 31 38 50 | Blue that can hold the Star (spots 0-5; spots 1-4 are the top of the board) |
| `0x12` (5) | 4 27 29 37 59 | Red |
| `0x14` (16) | 11 12 22 24 41 42 46 47 48 51 52 53 54 55 56 57 | Green (event) |
| `0x16` (6) | 7 16 21 34 44 49 | Friend/Duel |
| `0x18` | 0 | Start |
| `0x20` | 3 23 60 | Junctions (flag `0x0200`) |
| `0x19` | 8 35 | Shops |
| `0x15` | 17 43 | Hex spaces |
| `0x10` | 15 61 62 63 | Path nodes |

- 52 real spaces (25 blue, 5 red, 16 green, 6 Friend/Duel), matching the Super Mario Wiki.
- Flag bits 12-14 hold the Star-spot number (not for spot 0). Bits `0x0040`-`0x0800` appear on some event, Friend and
  Star nodes; their meaning is unknown and no event needs them (dispatch is by node number).
- Nodes 53-57 are the Bowser Zone ramp, entered from path node 63. Nodes 12 and 52 both link to 1 (the two sides by the
  flippers). Nothing links to 61 or 63 by walking.
- Map orientation: the start is at the bottom, -z is up the screen, -x is left.

### MDLF models

The layout is in the docstring of `tools/mpds/mdlf.py`. Model units equal space-table units; rotation 65536 = 360
degrees; the GX display lists have no matrix commands. The main board has 43 objects, 2,324 triangles and 33 textures
in every DS format but direct colour.

Event anchors are null objects in the main board (board units; multiply by `board_hsf.SCALE`):

| Null | Position (x, y, z) | Use |
|---|---|---|
| `null_FL`, `null_FR` | (∓110, 10.4, -15.8) | flippers |
| `null_PG` | (288.7, 18.4, -8.3) | plunger |
| `null_RT` | (210, 0, -473.2) | Wheel of Wonder |
| `null_CN` | (-102.5, 3.1, -577.5) | cannon |
| `null_CB1`, `null_CB3` | (-161, 10, -604), (-128, 10, -635), rotated | cannon spring pads |
| `null_BP` | (-260, 40, -450) | bumper |
| `null_S1` | (248, 20, -255) | spinner |
| `null_COIN1`, `null_COIN2` | (∓68, 27, -274) | coin effects |

## 8. Conversion pipeline

- `tools/mpds/mdlf.py` parses MDLF and decodes GX vertex data and every DS texture format.
- `tools/mpds/textures.py`: GX has no mirror mode, so a mirrored DS texture is baked into a doubled one with halved UVs
  (exact). Upscaling is Scale2x twice (4x), which keeps pixel edges before MP6's bilinear filter.
- `tools/lib/hsf_write.py` writes static HSF V037 (rules in its docstring, from `hsfload.c` / `hsfdraw.c`), and
  `read()` decodes it again. Rebuilding gives identical bytes. **MP6's board maps carry no collision data.**
- `tools/mpds/board_hsf.py`: **scale x8** (MP6 spaces are about 360-415 units apart, MPDS's 48). Each DS object is one
  mesh with its pivot as the node's translation, so code can turn a part about its origin. Culling is off because the DS
  polygon attribute is not decoded. The board is unlit (baked vertex colours); the model carries one directional light
  (`apply_pinball_archive_patch.py` `MAP_LIGHT`) for orbs and other lit models.
- Size: about 1.2 MB, 1 MB of it textures (MP6's own maps are 0.4-2 MB). `--passes 1` cuts texture data to about a
  quarter if memory gets tight.
- `tools/mpds/parts.py` converts the part models (`PIECES`: each model's origin is the point it turns about).
  `bet_art.py` and `event_art.py` draw the wager box, target ring and Star box.
- `tools/mpds/spaces.py` converts the space table (mapping in its docstring): positions x8, ids = node + 1, one extra
  keeper node per shop (ids 65, 66). `CHANGED` there holds our changes to the DS's space types.
- Not handled: translucent and additive DS materials, texture-slot UV transforms (identity on the board), `ANMF`.

## 9. Engine facts

General board facts are in [adding-a-board.md](adding-a-board.md) section 4.

- **The engine sells the Star** on a kind-7 space. The board places it (`mbMasuTypeSet(m, 7)`, `mbStarMasuNextSet(m)`)
  and registers `mbStarMoveHookSet(func)`, run after a purchase.
- `mbSaveNewF` is non-zero only while a new game starts. `GwSystem.boardWork` (32 bytes) persists; this board uses bits
  0-2 of word 0 for the Star spot.
- `GwSystem.curTime` is 1 at night. The Friend spaces are swapped from a frame object (`friend.c` `PinballFriendTime`),
  not `mbev_NextTimeSet`.
- **The space table is read afresh on every board load**, so a change of a space's kind is redone in `BoardInit`.
- Space kinds (u16 at record +42): 1 blue, 2 red, 3 "?", 4 Miracle, 5 Duel, 6 DK/Bowser, 7 Star, 8 orb, 9 shop. MP6 has
  no Friend kind. The landing switch (`mbev_MasuStop`) handles 0-7; kind 3 calls the `mbev_MasuHatenaSet` hook (0 when
  an event ran, 1 when none did). The turn's team colour comes from a table by kind (`0x8021A680`).
- Kind 6 is DK or Bowser by the night bit alone, read in `MasuDraw` and `mbev_MasuStop`. `pinball_friend` hooks both so a
  space flagged `0x2000000` is Bowser by day too.
- A space's picture comes from `masuPatTbl` (`0x802653B8`, by kind, no spare entry) into the 4x3 atlas, `bmasu.bin`
  file 0. This board uses cell 10; cell 11 is still blank. A daytime Friend space is a "?" space underneath; whether it
  counts towards the "?" bonus star was not checked.
- The view-board mesh needs real face normals (`ResolveScrollCol` divides by them; zeros black out every camera pan).
- A choice window's options are inserted names (bank `0x4C` record 0; Boo's `0x3B:7`). `mbComChoiceListDownSet(n)` makes
  a CPU pick option n. `mbCoinAddDispExec` waits until the coins are counted.
- The first board load of a new game once read Snowflake Lake's orb list (the number is stored after the list is read);
  `pagoda_board` fixes this for all extra boards (its docstring).
- **DOL section 21 is full.** The next DOL code needs text slot 6 (`0x803039A0`, the last one).

## 10. Identity, music, orbs and the Snag Bag

**Numbers** (registry, `extra_boards.py`): logo file 192 in each `board*.bin`, welcome record 20 of bank `0x2C`, label
bank 7 of `mdpresult.bin` files 89-93, `capsule.bin` entry 89 (orb list) and 90 (Snag Bag model), `MP6_Str.pdt` track
144. **The track and logo numbers follow the minigame ports**, so adding games to a batch moves them.

- **Logo / name card:** a 256x240 C8 sprite cut from the DS name screen (`tools/mpds/identity_art.py`).
- **Music:** plays from the start to the loop end, then repeats from the loop start. The recording repeats every
  1311472 samples at 32 kHz (found by autocorrelation); the rest is cut. See [audio.md](audio.md).
- **Orb list:** Snowflake Lake's (`capsule.bin` entry `0x4D`) without Snack: Mushroom, Super, Sluggish and Metal
  Mushroom, Warp Pipe, Spiny, Piranha Plant, Podoboo, Tweester, Paratroopa, plus the Snag Bag. Star Trap is appended at
  run time, as on every board. The mushroom orbs' weights are scaled down (the user's choice): Mushroom 90%,
  Super 70%, Sluggish 80%, Metal 65%; together about 48% of picks down to 42%.

### The Snag Bag (orb id 9)

MPDS's item: "steal one item from a rival". On the DS the user picks a rival, the bag comes down over them, an item
rises into it and it flies off; then it drops in front of the user, the item rises out, and the turn goes on.

- Orb 9 was empty in vanilla. Price 5; weight 15 in all 12 columns (about 13-15% per pick, against about 9% for an
  average orb).
- Rivals are chosen from a window of names; those without orbs aren't offered, and a team mate is not a rival (assumed).
  With no rival holding an orb, the use is refused and the bag kept (a hook on `mbCapUse`'s call of `CapUse`).
- CPUs use it only when a rival holds an orb and pick the one with the most. The CPU orb table is full, so the two
  `mbCapComChanceGet` calls are hooked for orb 9 instead. "Can't use" is **-1, not 0**: `cpu_landing` raises a use
  chance of 0 to 1, so a 0 made the CPU pick the bag, be refused and pick it again forever (fixed 2026-11-29, not yet
  confirmed in game). Any new orb that can be refused needs the same.
- Four hook words in DOL section 19 are set by this board's REL and cleared on exit, so the orb does nothing elsewhere.
- The text says "Orb", not the DS's "item". No sounds or sparkles; the rival's reaction is a jump and a sulk.
- Timings, bag size and heights were read off video by eye.

## 11. Working on it

### Inspect and preview (read-only unless noted)

| Command | Does |
|---|---|
| `python -m tools.scripts.mpds_dump files`, `archive <path>`, `spaces`, `models`, `text <path>`, `extract <path> <dir>` | Look inside the ROM (`extract` writes) |
| `python -m tools.scripts.mpds_model info\|render\|obj [archive] [entry]` | Objects and materials; a top-down preview with the spaces; OBJ + MTL + PNG for Blender |
| `python -m tools.mpds.board_hsf [archive] [entry] [--passes N]` | Convert a model to HSF under `build/mpds/` |
| `python -m tools.mpds.parts [--passes N]` | Convert the part models |
| `python -m tools.scripts.hsf_preview <model.hsf> [--tilt DEG] [--width PX]` | Render an HSF read back from its bytes |

### Rebuild and deploy

A REL change needs only `python -m tools.patches.apply_pinball_archive_patch`, then `files/dll/w08dll.rel`. A change to
the archive, atlas or text also needs `main.dol`, `files/data/w08.bin`, `bmasu.bin` and `files/mess/messdata*.bin`;
text goes through `apply_pinball_friend_patch`. Copy per the table in `tools/README.md`, run
`python -m tools.scripts.build_iso`, and test in a freshly started Dolphin (save states keep old code and data).

- More event text: add records to `apply_pinball_friend_patch.records()` and pass the old list as
  `set_bank(..., known=[old])`.
- A patch rejects output from an earlier version of itself. After changing what a step writes into the DOL or an atlas,
  restore those bytes (or delete your own output file) before re-running it.

### Reading MPDS's code

[ds-decomp](https://github.com/AetiasHax/ds-decomp) (`dsd`, v0.12.1, in `tools/bin/`). From `src/orig/`:

```powershell
..\tools\bin\dsd-windows-x86_64.exe rom extract -r "<rom>.nds" -o MPDS_extract
..\tools\bin\dsd-windows-x86_64.exe init -r MPDS_extract/config.yaml -o MPDS_decomp -b MPDS_decomp/build
..\tools\bin\dsd-windows-x86_64.exe dis -c MPDS_decomp/arm9/config.yaml -a MPDS_asm --overlay 79
..\tools\bin\dsd-windows-x86_64.exe dis -c MPDS_decomp/arm9/config.yaml -a MPDS_asm_main --main
```

All output is git-ignored. **Overlay 79 is the board's code** (base `0x021838A0`). There are no symbols, so searching
for words is useless: trace from the message numbers to the functions that load them. The board init is
`func_ov079_021a17bc`; it installs a landing dispatcher (`021a1c08`) and a passing one (`021a1cf8`), both switching on
the node. Main ARM9 helpers: `02020f90(n)` random, `02048ed0(p)` rank, `0204b9b0(p)` is CPU, `0204ba04(p)` CPU level,
`0204c36c` / `0204c314` get / set coins, `0204c418` / `0204c3cc` get / set Stars, `0204c3a8` add coins, `0204c2d8` put
on a node, `0201e604` sleep.

To read a vanilla MP6 board REL, disassemble `orig/GP6P01/files/dll/w0xDll.rel` with capstone and name calls from its
relocations (`tools.lib.rel.walk_relocs`); the DOL is in `build/GP6P01/asm/` with names from
`build/GP6P01/include/p01_names.h`.

Other sources: the Super Mario Wiki's board page, `gamemasterplc/mpdsarchivetool` (archive and LZ formats), GBATEK (GX
commands and texture formats).
