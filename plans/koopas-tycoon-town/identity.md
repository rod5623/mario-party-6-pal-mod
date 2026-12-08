# Koopa's Tycoon Town, phase 7: the board's identity (planned 2026-11-30)

**Status (2026-11-30):** steps 1-7 are built, copied to `root/` and confirmed by the user in Dolphin (all of the test list
below). Step 8 (night look) is done, confirmed in Dolphin (board doc, "The night look"): phase 7 is complete.
Changes from the plan below, by the user's pictures: the pause logo / name card is MP8's board card, the select art
is a render of the board with MP8's logo lettering as the banner, and the theme is `MP8_MU107.brstm`.

The plan below is kept as written, as an example of an identity phase for a later board. Before it, board 13 borrowed Snowflake Lake's music, pause logo, name card, welcome line, results label and orb list, its
board select art was a placeholder, and it looked the same by day and night.

Read first: [adding-a-board.md](../../src/docs/adding-a-board.md) (section 1's table),
[apply_pinball_identity_patch.py](../../src/tools/patches/apply_pinball_identity_patch.py) (the same job, done for
board 12), [extra_boards.py](../../src/tools/lib/extra_boards.py), and board doc section 10.

## The user's choices (2026-11-30)

| Piece | Choice |
|---|---|
| Music | The user finds Tycoon Town's theme online and sends it |
| Logo / name card | The user screenshots MP8's logo (as they did for Pinball) |
| Night | Darker blue-tinted lighting and a night sky. No lit windows |
| Orbs | As Pagoda Peak: Snowflake Lake's list without the Snack orb. No board-only orb. Orb spaces stay 2 and 22 |
| Tag Battle | The user never plays it: don't ask them to test it |

## Needed from the user (received: `src/orig/koopa/`)

Both go in `src/orig/koopa/` (new; `orig/` is untracked), with paths added to `tools/lib/paths.py`.

- `logo.png`: MP8's Tycoon Town logo. The plainer the background the easier the cut-out (transparent is best).
- The theme, in any audio format.

Neither blocks the other pieces: build the select art, text, label, orb list and night look first if they are missing.

## Steps

One new patch, `apply_koopa_identity_patch.py` (step `koopa_identity`), except the select art and the night look.

### 1. Registry numbers

| Field | Value |
|---|---|
| `music_track` | 145 |
| `logo_file` | 193 |
| `welcome_record` | 21 |
| `orb_file` | 91 |
| `label_bank` | 8 |

Check each against the `NEXT_*` values and grep before using; then move the `NEXT_*` values on. `pagoda_peak` and
`pagoda_board` write the table rows from the registry.

**Two traps, to handle before the first run:**
- The current build has Pinball's content and none for Tycoon Town. `clone_board.write_derived` accepts only prefixes
  of the registry and `without_content` (which strips **every** board after the first). Check that the current tables
  are still accepted; if not, add that state, with a test.
- `pinball_identity.write_labels` raises unless the label sprite has `bank` or `bank + 1` banks. With bank 8 appended,
  a re-run from that step sees 9. Make it accept later banks.

### 2. Logo and name card

The 256x240 C8 sprite as file 193 of each `board*.bin`, as `pinball_identity.patch_logos`. `tools/mpds/identity_art.py`
shows the cut-out used for Pinball; the new picture needs its own.

### 3. Welcome line

"Welcome to Koopa's Tycoon Town!", bank `0x2C` record 21, as `pinball_identity.welcome_record` (an apostrophe is
encoded as a backslash).

### 4. Results label

Bank 8 of `mdpresult.bin` files 89-93 (`tools/pagoda/label.py`, drawn as `identity_art.results_label`).

### 5. Orb list

`capsule.bin` entry 91: `pinball_identity.orb_list` without its mushroom scaling (Snowflake Lake's entry minus
`pagoda_board.REMOVED_ORBS`). Share the code; don't copy it. Entry 90 is Pinball's Snag Bag's.

### 6. Music

`MP6_Str.pdt` track 145.

1. Match the user's file against `orig/mp8-extracted/DATA/files/sound/MP8_MU*.brstm` (decode both with ffmpeg and
   cross-correlate). Which track is the theme has **not** been read from MP8.
2. If one matches, encode from the BRSTM (`VGAudioCli`, then `tools.audio.pdt`) with its own loop points.
3. If none does, use the user's file and find a loop by autocorrelation, as `pinball_identity` did.

Set the volume to match the other boards' (see `MUSIC_VOLUME` there).

### 7. Board select art

Replace the placeholder in [board_art.py](../../src/tools/koopa/board_art.py) (`koopa_board` writes it).

- **Source:** MP8 `data/mdparty8.bin` file 109, a 420x768 RGB5A3 sprite of twelve 210x128 cards. Tycoon Town is the
  left card of the third row (about x 0, y 256): Koopa Troopa, the town and the name. Seen 2026-11-30.
- Make the icon, the day and night half discs (night: tinted) and the banner. The name sits over the right of the
  card, so crop around it, or letter the name as now.
- The description (bank 2 record 17) is done.
- The board select once ran out of memory with extra pictures: keep them C8.
- MP8's `ANIM` sprites (`board_en.bin`, `mdparty8.bin`) have no decoder here. They are not needed with this plan.

### 8. Night look (`src/REL/w09Dll/`)

- `GwSystem.curTime` is 1 at night. Pinball polls it from its frame object (`w08Dll/friend.c` `PinballFriendTime`).
- `board.c` `LightSet` is where the map's light and the blue sky are set. It already overrides the engine's black.
- **Not researched:** how to tint the map model's directional light, whether the engine calls the light hooks again
  when the time changes, and what its day/night transition resets (`mbev_NextTimeSet`).
- Check that characters, hotels, owner signs, coins and the coin panel stay readable.
- Match MP8 only loosely: no recording of its night has been looked at.

## Order and verification

- `STEPS`: after `pinball_snagbag` (both append to `capsule.bin`) and with the other Koopa steps, with a comment, a row
  in `tools/README.md` and its Needs (`koopa_board`, `pagoda_peak`, `pagoda_board`, `pinball_identity`,
  `mp7_minigames`).
- The registry change alters tables made by earlier steps: run `apply_all.py --from clone_board`.
- pytest (extend `tests/test_extra_boards.py`), ruff, a second run changing nothing, and a diff of the build
  (Pagoda Peak's and Pinball's content must not change).
- Board 13's steps have **never** been run from a fresh build with `--only`. Do it in this phase.
- Update `adding-a-board.md`'s table with a Tycoon Town column and the board doc's section 10.

## To test in Dolphin

- Board select page 2: icon, both half discs, banner.
- The opening: name card, welcome line, music; the music loops cleanly over a long game.
- Pause: the logo.
- Shops and orb spaces: no Snack orb.
- Results screen: the board's name.
- Night falls and day returns: lighting and sky change both ways, also after a minigame and a mid-game load at night.
- The other boards' music, logos and results labels unchanged (check Pagoda Peak and Pinball).

## Left over after this phase

- Koopa Darts (needs an MP8 recording; prize byte reserved).
- The map trim dropping instanced scenery (doc section 14).
- The Metal Mushroom memory error and jitter (doc section 12).
- View board while standing on a Lucky drop point (the user will check).
