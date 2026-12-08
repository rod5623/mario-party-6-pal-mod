# Koopa's Tycoon Town (board 13): plan

**Status (2026-12-08): playable.** Phases 1-4, 6 (events) and 7 (identity, night look) have been seen working in
Dolphin; phase 5 (the hotels) has no report of its own test list, but every phase 6 test played on it. The status
table by part is at the top of [src/docs/koopas-tycoon-town.md](../../src/docs/koopas-tycoon-town.md). Keep that doc
as the reference and this page as the plan, the test lists and the log of the user's reports.

## Next

1. **Koopa Darts** (green space 93), once the user has a recording of MP8's. Where to start: doc, "Koopa Darts: where
   to start" (code, text, prize byte, and the 128 KB of sprites that need room in `w09p.bin`).
2. **Run board 13's steps with `--only` from a fresh build** (`AGENTS.md`): `koopa_board koopa_archive koopa_hooks
   koopa_identity koopa_car_sounds` and their Needs (`tools/README.md`). Never done.
3. Single checks not reported yet: DK at space 15 and the hotel camera after the last fix, DK's all-full line,
   Bowser's no-coins bailout, other boards' DK / Bowser since `koopa_hooks`, the car sounds, the final five's coins
   appearing after the announcement, view board from a Lucky drop point.
4. Left for later by the user: the map trim dropping instanced scenery (doc section 14), the Metal Mushroom memory
   free error and jitter (doc section 12, phase 3).

## Summary

MP8 shares MP6's archive container, HSF version, space record, sprite format and message container. Most data copies
over as Pagoda Peak's did. MP8's board code is a C++ engine without symbols, so the board's rules are read from the
disassembly of the 109 functions that only `w05dll.rel` has, and rewritten in C, as Pinball's were.

## Phases

Each phase ends with a Dolphin test by the user. Only what the user confirms counts as working.

### Phase 1: Reader and research tools (done 2026-11-29)
- `tools/lib/paths.py` `MP8_ORIG`, `tools/lib/mp8.py`, `tools/scripts/mp8_dump.py`, `tools/scripts/mp8_rel_dis.py`,
  `tests/test_mp8.py`.
- Rules, function map and data layout: doc sections 6 and 8. Read from the disassembly, not checked in the game.
- Left over (read when the phase that needs it starts; list in doc section 8): pulling out, the secret hotels and Lucky
  route, the taxi, dart odds, colour 8, files 5-7 and 64, the music track.

### Phase 2: Slot and Experiment 1 (compatibility and memory): done 2026-11-29
Built: registry row 13, overlay `0xF0`, board select page 2 slot 2, `koopa_board`, `koopa_archive` and the experiment
REL. Three Dolphin test rounds (doc section 12).

- **Confirmed by the user:** board select, loading, the map, characters, frame rate, view board, seven hotels (after
  sharing and texture compression), hotel placement without flicker (MP8's positions) and the shop arrows (keepers
  moved).
- **Not checked yet, so include in the next test:** walking through the junctions, buying at both shops, and the
  `Tycoon Town mem [peak]` lines after turns with orbs and DK/Bowser. Also whether the bottom-right shop clips the
  hotel beside it and whether view board reaches the secret hotels (neither was reported either way).
- **Not done:** board 13's steps have not been run from a fresh build (`AGENTS.md` asks for that).

**Memory budget for the later phases:** with all seven hotels in, the model heap (11264 KB) was at 10260 KB, 1003 KB
free. The taxi, crane, vehicles, characters, effects and events have to fit in that. Remaining fallbacks: halve large
textures, drop ambient traffic, reduce or split the map.

### Phase 3: Archive and text (done 2026-11-29)
`data/w09.bin` (read at setup) and `data/w09p.bin` (read in play), MP8's space flags with a Lucky flag, orb spaces 2
and 22, bank 24 as bank `0x4D` (`tools/koopa/text.py`), and temporary text samples on green and Lucky spaces (the real
investing is at the hotel pass points, phase 5). The `b` hotels are the team-game versions.

Carried over:
- The Metal Mushroom's memory free error and jitter (doc section 12; the user: later). Compare with Snowflake Lake.
- Board 13's steps have still not been run from a fresh build.

### Phase 4: Board REL skeleton (done 2026-11-29)
`board.c` and `hotel.c` without the experiment: no Star space, the hotels standing at their starting levels, MP6 shops,
MP8's map light, view board's R going to the nearest hotel (doc, "Phase 4"). The user: "everything seems fine".

Not reported either way, so include in the next test: a Tag Battle (team hotel versions) and the `Tycoon Town mem` log
lines after turns with orbs and DK/Bowser.

Left to phase 5: the opening's explanation of the board (MP8 records 71-83 and 88-89 for duels), which describes hotel
investing.

### Phase 5: Hotels (the core): built 2026-11-29; its list not reported item by item, played on in every phase 6 test
Built: investing at the five pass points, owner and level with model swaps and owner signs, Stars, the CPU's choices and
junction routes, and the opening's explanation (doc, "Phase 5"). Coins only go in: MP8 never shows its pulling-out text.
Not ported: looking at a hotel (records 30-33).

**First test (user, 2026-11-29):** text hidden behind the portrait, "dummy" lettering and a small face on the signs, an
unreadable coin list, and a crash from running out of model memory. All changed since; none of the changes seen yet. The
user kept MP8's rule that the hotel's total sets its size, and chose softer textures and trimming far scenery.

**To test in Dolphin** (deploy, `build_iso`):
- the map's edges, following players and in view board: no gaps;
- how the halved textures look on the map and hotels;
- no wrong colours or smeared textures on the map and hotels (repeated data merged);
- orbs and the pause menu with all three hotel sizes standing (the crash);
- the new coin panel, the filled signs, "1 coin";
- the opening's explanation (answer Yes);
- passing each hotel: window widths, the coin panel, the amount box up to 100 (3 digits), A and B;
- first owner, takeover, the same owner again, the refused equal total (message about the same amount);
- growth to 2 and 3 Stars: Stars move, models swap, the fountain, faces on the signs from near and far;
- no coins, and a fully owned hotel (100 coins);
- CPUs investing and choosing ways at junctions;
- the investments and signs after a minigame and after a mid-game save;
- a Tag Battle (team text, two faces);
- the `Tycoon Town mem` lines in Dolphin's log after several level changes.

### Phase 6: Events (2026-11-30; all but Darts seen in Dolphin)
What MP8 shows for each event (from the user's recordings): doc, "Phase 6: the events as MP8 shows them".
The user's choices (2026-11-30):

- **Order:** DK and Bowser cabs, the Bandit, the crane, then the taxi and both Lucky routes together, since they share
  one drive routine. **Koopa Darts waits** for a recording, and its prize byte stays reserved.
- **DK and Bowser as MP8:** the cab drives in beside the space, the character gets out, and a crossfade moves to the
  hotel. MP6's own DK and Bowser models play them, with MP8's cabs. This **replaces MP6's DK and Bowser events** so
  that they change investments and never give or take Stars directly (2026-11-29). Until then MP6's own still can.
- **The Bandit** is 3D with MP8's motions, loaded only for his event.
- **The crane:** a trimmed, cheaper version of MP8's crane stands on the map all game, and its event sways the hook
  and drops a coin.
- **The taxi and Lucky** drive through the streets with a chase camera, using the taxi and its Koopa driver, loaded
  only for the ride. Lucky ends at a secret hotel, with the cell-11 space picture (DOL text slot 6).
- **Dropped:** ambient traffic and crosswalks (files 11-17), the propeller character (58-59) and `mnHcco` (60-62).
  None of them appears in the recordings.
- **Memory:** one event's models at a time, freed when it ends. The event files move into `w09p.bin` with the hotels'
  texture treatment. Each event is measured with the `Tycoon Town mem` lines.
- **Groundwork (built 2026-11-30, not tested in game):** `pinball_friend`'s hooks only choose between DK and Bowser,
  so the new step `koopa_hooks` adds DOL section 22 (text slot 6, the last) with a landing hook that the REL sets.
  `dkbowser.c` already runs MP8's DK and Bowser rules and text, with the camera on the hotel but no cabs or 3D
  characters, so MP6's DK and Bowser no longer give or take Stars on this board. File 64 turned out to be the two
  secret streets, not a vehicle route. The taxi's route is computed in MP8's code, so its drive will need hand-placed
  road waypoints or more reading. Details: doc, "Groundwork".
  **To test:** landing on space 15 or 61 by day (DK: +20 to a hotel, its owner, size and Stars following; "all
  full" when every hotel has a 100-coin owner) and by night (Bowser: -10 from each investor; 10 coins when no hotel
  has coins), the portrait lines' indent, and that Bowser's Pinball's always-Bowser space and the other boards'
  DK/Bowser still work.
  Not done: the `--only` run from a fresh build.
- **Cab scene first test (user, 2026-11-30, Bowser):** it ran; Bowser's animations and both placements were wrong,
  fixed since and awaiting a retest (also DK, and anything at space 15). Memory is fine (doc).
- **Second cab test (user, 2026-11-30):** Bowser fine at space 61; space 15 placement and the hotel framing fixed since,
  awaiting a retest.
- **Documented, not fixed (user, 2026-11-30):** the map trim drops instanced meshes (doc section 14).
- **The Bandit and the crane (built 2026-11-30, not tested in game):** doc, "The Bandit and the crane". The user chose
  the crane's full shape and no Bandit portrait.
  **To test:**
  - the crane standing and swaying on the map, and nothing missing or smeared on it;
  - landing on 96 and on 47: camera, swing, the coin dropping, 10 or 20 coins;
  - landing on 90 and on 28: the peek, his lines, the run at the hotel, door opening, the bag, the panel, owner line,
    Stars and downsizing, "9 coins" / "1 coin", and the "nothing happened" case;
  - hotels: doors shut and signs still all game;
  - a Tag Battle (team line);
  - the `Tycoon Town mem` lines: [board set up], [bandit], [bandit gone], [cab scene] and [peak], ideally with all three
    hotel sizes standing, plus an orb use and a pause.
- **DK and Bowser cab scenes (built 2026-11-30):** the cab drives in, DK or Bowser (MP6's models)
  jumps out, dissolves to the hotel and back, the coin panel shows before and after, and the cab drives off. Doc,
  "The DK and Bowser cab scenes", has the guesses to check (cab facing, motions, placement, scale).
  **To test:** both spaces by day and by night, an all-full DK and a no-coins Bowser, and the `Tycoon Town mem [cab
  scene]` lines with 3-Star hotels standing.

- **The taxi and Lucky drives (built 2026-11-30, not tested in game):** doc, "The taxi and the Lucky drives". MP8's own
  waypoints. The secret streets are now walkable spaces 100-116. Deploy `files/data/bmasu.bin` too.
  **First test (user, 2026-11-30, a Lucky ride, `our-lucky-space-v1.mp4`):** car facing wrong, camera spinning, the
  sulk on landing. All three changed, awaiting a retest. Model heap: 8802 KB during the ride, 8537 after.
  **To test:**
  - the Lucky spaces' yellow picture, also on view board, and Bowser's Pinball's Friend spaces unchanged;
  - green space 70: the taxi pulling up, the hop in, the chase camera (turns, speed, nothing in the way), the put-down
    at each of the five hotels, "+1", the drive-off, and the next turn walking on from there;
  - spaces 20 and 21: the same to the left and right secret streets, no coin; walking out of each street, investing at
    the secret hotel on the way (and a CPU doing both), and the shops and junctions after;
  - R on view board and orb throws from a secret street;
  - a save or minigame while standing on a secret street;
  - the `Tycoon Town mem` lines [taxi], [taxi gone] and [peak].

- **Open (user, 2026-11-30):** the Bandit said "nothing happened" although a rival had 2 Stars. A log line was added;
  check `Tycoon Town coins` after a minigame and at the next Bandit landing. A blue background stands in for the sky
  (not tested).

- **Retest (user, 2026-11-30, `our-lucky-space-v2.mp4`):** the Lucky ride "looks great now". The Bandit stays MP8's
  rule (the user's choice: "nothing happened" was 1 coin behind the leader).
- **The secret streets' coins (built 2026-11-30):** doc, "The secret streets' coins". Also the
  Lucky rides now set the player down beside the first blue space. Copy `files/data/w09.bin` and
  `files/dll/w09dll.rel`, and **start a new game** (the space table changed).
  **To test:**
  - three coins turning over each of the eleven blue spaces on both streets: size, height, nothing smeared;
  - a Lucky ride to each side: the player beside the first blue space, its coins still there;
  - standing on that entry node: the next roll (the first blue space is step 1), view board, orbs, a minigame and a
    save, and a second player dropped on the same node;
  - running past: no pause, sparkle, "+3", the counter, and the dice count carrying on;
  - a roll ending on a space with coins: +3, then the blue space's own coins;
  - taken coins still gone after a minigame and after a mid-game save; all back in a new game;
  - a Tag Battle (the team gets them);
  - the frame rate on view board, and the `Tycoon Town mem` lines [board set up] and [peak].
- **Test (user, 2026-11-30):** the Bandit, a Lucky ride and the taxi ride: "everything seems to work well", with
  memory logs (doc, "The secret streets' coins"). The coins' single checks above and the crane were not reported.
- **Later report (user, 2026-11-30):** the crane's scene was seen and performed well (no memory log). Taken coins stay
  gone after a minigame and after a mid-game load. Turns have been taken from a Lucky drop point; view board from
  there is not checked yet. The user never plays Tag Battle, so don't ask for that test.
- **Next:** Darts, which waits for a recording.

### Phase 7: Identity (done, confirmed in Dolphin 2026-11-30, with the night look)
The plan, the user's choices and the test list: [identity.md](identity.md).

New steps go into `STEPS` after `pinball_snagbag` (they need the ports' and Pinball's numbers), with a row in
`tools/README.md` and an `--only` test from a fresh build.

## Open questions (for the user)

None. The orb list and orb spaces were settled 2026-11-30 ([identity.md](identity.md)).

## Unknowns (to resolve from the code)

- The rules still unread (doc section 8, last list), Darts' above all.
- Files 77-78, 102-103, and character 60-62 (none needed so far).
- The `ANIM` sprite format.
- MP8's coin code for the secret streets (`.text 0x1F464`, [secret-street-coins.md](secret-street-coins.md)).

Resolved: the green spaces' flags (doc section 4), file 64 (the secret streets), the music track (`MP8_MU107`).

## Coins in the final five turns (built 2026-11-30)

Doc, "Coins in the final five turns". **To test** with the test switch (coins from turn 1):

- three coins on every blue, red, green, Lucky and DK / Bowser space; none on orb or shop spaces;
- frame rate, above all on view board and the wide shots;
- passing and landing: +3, then the space's own effect; DK / Bowser and the green events still run;
- taken coins still gone after a minigame and a mid-game save; all back in a new game.

**Without the switch:** the coins appear after the final five's announcement, and the secret streets refill.
