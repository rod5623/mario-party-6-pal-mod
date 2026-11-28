# Porting 16 Mario Party 7 minigames into MP6 PAL (GP6P01)

## Status: tentatively done (session 4, 2026-11-27)

All 16 games play with their MP7 music and sounds, the victory voice (Bubble Brawl's included), knockout and stun
sounds, all confirmed in Dolphin by the user. **Tentatively done** until the user has played them in a real
party (board) and checked for bugs. Still open from that: Duel wagers from a board Duel space (checked in the
code only, see "Session 4"), and anything the party test turns up. Optional later: Free Play scrolling, step 3
below (knockouts with no sound, from the log), MP7's aux reverb.

**For porting minigames from another game, start with [src/docs/porting-minigames.md](../../src/docs/porting-minigames.md)**
(the method, the traps). The Mario Party 5 batch (24 games, done) is in
[src/docs/porting-minigames-mp5.md](../../src/docs/porting-minigames-mp5.md).

## Handoff (end of session 3, 2026-11-27)

**Where things stand (all user-confirmed in Dolphin):**
- **All 16 games play** (table below), with their MP7 music and **their own MP7 sound effects** (each game's MP7
  MusyX group copied into `MP6_SND.msm`; `src/docs/audio.md`, "Mario Party 7 sound groups").
- **Capacity:** Free Play and the pause list hold 64 games per category (`mg_capacity`). `MP6_SND.msm` is at 126
  of the msm library's 127 banks (`msm_groups.MAX_BANKS`): only one more sound group fits.
- **Still silent:** the winner's victory voice, character voices the games play directly (knockouts), the stun
  sound, and MP7's shared sounds outside each game's group. Session 4 built the first three with MP6's own sounds
  (see "Session 4" below; not yet tested in Dolphin).
- **Deploys:** the replaced `root/` files of each session-2 deploy are in `root-backup/deploy-20261126-bowser/`,
  `deploy-20261126-4p/` and `deploy-20261126-freeplay/`; session 3's (Camp Ukiki, the Battle games) in
  `deploy-20261126-battle/`, Ice Moves' in `deploy-20261126-icemoves/` (and its MgScore fix in
  `deploy-20261126-icemoves-fix/`); Kart Wheeled's sounds in `deploy-20261127-kartsound/`, all 16 games' sounds in
  `deploy-20261127-allsounds/` (the first bank-count attempt in `deploy-20261127-bankfix/`, the working layout in
  `deploy-20261127-bankfix2/`).

Commands run from `src/`. The user commits; never run git add, commit or push. The user asks for each deploy.

| Game | MP7 REL | MP6 type | Table entry | Overlay | Data dir | Track | Status |
|---|---|---|---|---|---|---|---|
| Apes of Wrath | m760dll | Duel (6) | 89 | 131 | 262 | 112 (MP7 0x3B) | confirmed |
| Kart Wheeled | m714dll | 4P (0) | 90 | 132 | 263 | 113 (MP7 0x49) | confirmed |
| Funstacle Course! | m763dll | Bowser (4) | 91 | 133 | 264 | 114 (MP7 0x43), jingles 115-116 | confirmed |
| Funderwall! | m764dll | Bowser (4) | 92 | 134 | 265 | 114, 115-116 (shared) | confirmed |
| Magmagical Journey! | m765dll | Bowser (4) | 93 | 135 | 266 | 114, 115-116 (shared) | confirmed |
| Catchy Tunes | m701dll | 4P (0) | 94 | 136 | 267 | 117 (MP7 0x33), jingles 115/118/119 | confirmed |
| Bubble Brawl | m702dll | 4P (0) | 95 | 137 | 268 | 120 (MP7 0x3C), jingles | confirmed |
| Track & Yield | m703dll | 4P (0) | 96 | 138 | 269 | 121 (MP7 0x34) | confirmed (one MP7-only screen effect stubbed) |
| Fun Run | m704dll | 4P (0) | 97 | 139 | 270 | 122 (MP7 0x37) | confirmed |
| Snow Ride | m706dll | 4P (0) | 98 | 140 | 271 | 123 (MP7 0x36) | confirmed |
| Ghost in the Hall | m709dll | 4P (0) | 99 | 141 | 272 | 124 (MP7 0x38), jingles | confirmed |
| Target Tag | m711dll | 4P (0) | 100 | 142 | 273 | 123 (MP7 0x36, shared), jingles | confirmed |
| Camp Ukiki | m762dll | Duel (6) | 101 | 143 | 274 | 120 (MP7 0x3C, shared) | confirmed (session 3) |
| Monty's Revenge | m749dll | Battle (3) | 102 | 144 | 275 | 112 (MP7 0x3B, shared), jingles 115/116/119 | confirmed (session 3) |
| Air Farce | m756dll | Battle (3) | 103 | 145 | 276 | 125 (MP7 0x41), jingles 115/118/119 | confirmed (session 3) |
| Ice Moves | m738dll | 2v2 (2) | 104 | 146 | 277 | 126 (MP7 0x48) | confirmed (session 3) |

**Session 3 changes that touched confirmed games (retested and confirmed):** Ghost in the Hall and Target Tag compare data numbers
against their own archive (`addis r0, rA, -dir` + `cmplwi r0, file`, 3 and 1 sites). The scan didn't see the negative
`addis`, so those compares kept MP7's dir and were always false in MP6. The step now rewrites them (site kind `cmp`).
Fun Run's REL also changed: its `_CharFXPlay` calls go to shim entry 8 now (a new player was added before it).

### Session 4 (2026-11-27): steps 1 and 2 built and confirmed in Dolphin
- **Step 1, voices:** the sound table maps MP7 `0x1FB+n` -> MP6 `573+n` for n = 0..19 (`engine.MP7_CHAR_VOICES`;
  sample-hash check: identical except +3, MP7's own take on the hurt cry; MP7's +20..23 are a silent placeholder).
  The table holds 172 of 191 pairs now.
- **Step 2, option (b), motion tags:** `CharMotionCreate`'s `li r4, -1` (`0x8005B928`) branches to `MOTION_HOOK`
  (string pool's last 0x100 bytes, `+0x6F00`). When `omcurovl` is a port's overlay (131-146) and the motion came
  from a character's model archive (r30 != 14), the file number is looked up in a table and `motNoTbl` gets
  the mariomot.bin number. r28 gets it too, so the inlined `MotionParticleInit` makes the motion's particle
  effects (dust, birds, smoke) when it loads, as for MP6's own motions.
- **Found while building it:** the problem was wider than the appended motions. MP7 motions that are
  byte-identical to MP6's were mapped to MP6's **`mario.bin`** copy (`min()` of the matches; dir 0x96 < 0x9B), so
  they lost their engine sounds too. That includes mariomot 17 (`c000m1_318`, the knock-off scream
  `CHARVOICE(9)`, as `mario.bin` 22). Loads are unchanged; the table tags those files with their MP6 motion number.
- **MP7 reordered its motions past file 11**, unlike session 3's note. A check of each character's file showed
  MP7 13/14/16/17/19/20/21/26/28/31 = MP6 15/16/17/18/20/21/22/30/35/38, while MP7 22 matches no MP6 motion. So a
  motion's tag is the MP6 mariomot.bin file it's identical to for the most characters (`motion_tags`; the
  win pose 6 matches MP6's 6 for one character). Corrections: MP7 20 (m749) is **dizzy** (MP6 21), not burnt;
  MP7 21 is MP6 22; MP7 22 (m763, m765) gets no tag.
- **The tags (21):** `<char>.bin` file -> motion: appended 221->1, 229->2, 225->6 (win), 228->7, 249->21 and
  230->22 (dizzy), 232->24, 234->38 (`c000m1_358`, a win voice), 237->30, 246->35; MP6 copies 7->3, 8->4, 9->5,
  12->8, 14->10, 19->15 and 22->17 (knock-off scream), 20->16, 23->18, 25->20 (burnt), 47->34. Only motions with an
  `UpdateCharAnim` case are tagged (`engine.ENGINE_MOTIONS`; a test checks it against `charman.c`).
- **Side effect to check:** walking and running (1, 2) now get MP6's footstep sounds and dust clouds, as in MP6's
  own minigames (MP7's engine did the same). To drop them, remove 1 and 2 from the tags (a filter in
  `motion_tags`).
- **Test in Dolphin (user):** the win voice on the victory pose (13 games use MP7's win pose 6: m703 m704 m706
  m709 m711 m714 m738 m756 m760 m762 m763 m764 m765). Check its timing: `winAnimLen` is tuned to MP6's
  animation, and the voice only plays on that exact frame. Also the knockout cries (m763/m764 `0x1FE`,
  m709/m749/m763 `0x204`), the dizzy birds and sound (MP7 20/21: m702 m703 m704 m709 m749 m763 m765), the
  knock-off scream and the burnt cry where a game uses MP6's copies, steps and dust. Watch the log for any `mp7 char sfx` still printed.
- Deployed (2026-11-27): only `main.dol` changed (pytest, ruff and the rerun check pass); the replaced
  `Start.dol` is in `root-backup/deploy-20261127-voices/`. ISO built.
- **User test: the win voice, knockouts and the rest are confirmed, except Bubble Brawl's win voice.** Its winner
  plays MP7 `mario.bin` 34 (appended as 236), which is MP6's mariomot 27 (`c000m1_336`, `CharWinVoicePlay` when the
  motion starts). The tags only covered MP7 mariomot.bin numbers. `motion_tags` now votes for MP7 mario.bin motions
  too, which adds 236->27 and four more: 65->50 (`376` hurt cry, m763 m765), 77->56 (`404` hit sound and effect,
  m704), 204->117 (`668` landing dust and step, m704) and 233->40 (`360`, a silent lose flag). 26 tags now.
  Deployed (old `Start.dol` in `root-backup/deploy-20261127-bubblewin/`) and ISO built. **Confirmed by the user:
  Bubble Brawl's win voice plays.**
- **Duel rewards (checked statically, session 4):** both Duels (m760, m762) find their two players by
  `GwPlayerConf` `grpNo` 0 and 1 (the Duel space's marking), and write `+0x28 = 10` for the winner's own player
  index (skipped in practice, nothing on a draw). That is the vanilla contract `fn_801BB0D0` reads to hand over the
  wager, so the winner gets what was wagered. Not yet played from a board Duel space. (Their scans run over 8
  `GwPlayerConf` rows, MP7's count; MP6 has 4, but grpNo 0 and 1 are always found in the first four.)
- Next: step 3 (knockouts that use neither, from the Dolphin log), then the optional aux settings.

### Plan for session 4: victory voice, knockout/stun sounds (MP6 sounds)
The user wants (1) the winner's victory voice on the victory screen, as MP6's own minigames have, and (2) a sound
when a character is knocked out / eliminated, and if possible when stunned. Both with **MP6's** sounds. Session 3
gathered what's needed:

**Why they're silent: MP6's engine plays these sounds itself, keyed on the character's motion file number.**
`charman.c` (decompiled: `src/game/charman.c`) `UpdateCharAnim` switches on `motNo` and plays, among others:
- `c000m1_306` (MP6 `mariomot.bin` file 6, the win pose): `CharWinVoicePlay` at frame `winAnimLen[char]` =
  `MSM_SE_CHARVOICE(4)` (voice 6 for a few overlays), once (`CHAR_ATTR_MOT_WIN`). Not on boards.
- `c000m1_322`/`323` (files 21/22, dizzy/stunned): `MSM_SE_CHAR(19)` and the circling-birds effect.
- `c000m1_321` (file 20, burnt): `MSM_SE_CHARVOICE(3)` and smoke. `c000m1_315`/`318` (files 15/17):
  `MSM_SE_CHARVOICE(9)`. Others: 301/302/307 steps and dust, 326 `CHARVOICE(8)`, 303/308 `CHAR(16/17)`, ...
`motNo` comes from `motNoTbl[]`, filled by `CharMotionCreate` (MP6 `0x8005B744`): for a motion from the character's
`<char>mot.bin` it is the file number; for one from the model archive `<char>.bin` it is `HU3D_MOTIONID_NONE`
(`li r4, -1` at `0x8005B928`, stored by `sthx r4, r31, r0` at `0x8005B938`), so no motion sound can fire.

MP7's `mariomot.bin` keeps MP6's order (same motion at the same index; files 0, 1, 2, 7, 23, 24 are byte-identical
for 9-10 of the 11 characters). `mp7_minigames` maps a character file to MP6's only when it is identical for all
11, else it appends MP7's copy to `<char>.bin` (files 220+). So these MP7 motions lost their engine sounds (session
3 scan, `MP7 mariomot file -> MP6 mario.bin file`, games using it):
- **6 (win) -> 225** (identical for 1/11): m703 m704 m706 m709 m711 m714 m738 m756 m760 m762 m763 m764 m765.
- 21 -> 230: m702 m703 m704 m709 m763 m765; 22 -> 231: m763 m765; 20 -> 249: m749. (Session 4: these are
  not MP6's 21/22/20. MP7 20 and 21 are MP6's dizzy 21 and 22, and MP7 22 matches no MP6 motion.)
- 1 -> 221, 2 -> 229, 7 -> 228, 24 -> 232 (steps, dust, voice 8), 23 -> 223, 26 -> 237, 28 -> 246, 31 -> 234.
- Only file 0 already uses MP6's own (`engine.FILE0_STANDINS`, for the lone `lis`).

**Second source: character voices the games play directly** (MP7 `CharFXPlay(char, id)`, ids Mario-relative;
the shim's r4 lookup logs them as `mp7 char sfx` and plays nothing). MP7's character voice block is in MP6's order:
MP7 Mario voices start at **0x1FB**, MP6's `MSM_SE_CHARVOICE_MARIO` at **573 (0x23D)**, and every voice with an
identical sample sits at the same offset (+0..+16 checked by sample hash). The games pass:
- **0x1FE = voice +3** (m763 twice-ish, m764): MP6 plays +3 for the burnt motion (a hurt cry).
- **0x204 = voice +9** (m709, m749, m763): MP6 plays +9 on motions 315/318 (a fall/knock-off scream).
- More may be computed at run time (check the `mp7 char sfx` log lines in Dolphin).
MP7's per-character sound block (`MSM_SE_CHAR_*`, MP6 Mario 177) also matches by samples at MP7 0x34.. (several
MP7 ids share samples); no game was seen passing those directly.

**Plan:**
1. **Voices (knockouts): sound redirect pairs MP7 0x1FB+n -> MP6 573+n** for the character voice block (24 ids;
   n where MP6 has the voice). Generated in `apply_mp7_minigames_patch` (e.g. an `engine.CHAR_VOICES` range) and
   added to `fx_table`; the shim's r4 lookup already passes them to MP6's `CharFXPlay*`, which picks the
   character's own voice. Watch the table size (191 pairs; 152 used): raise `FX_TABLE` room if needed. Also map
   the same ids for the r3 players (they're Mario's voice there too). Test: m763/m764/m709/m749 knockouts.
2. **Win voice and stun/burnt sounds from the motions. Two options; decide with the user:**
   - **(a) Stand-ins: use MP6's own file at the same index** for motions the engine attaches sounds to (extend
     `FILE0_STANDINS` to a per-file list, at least 6, 20, 21, 22; maybe 1, 2, 7, 24). Simple: the step only maps
     those numbers to `mariomot.bin` files. The characters then play MP6's animations for those motions (MP6's win
     poses instead of MP7's retouched ones; 10/11 characters differ for the win pose). Check that each game copes
     with the MP6 motion's length (most wait with `CharMotionEndCheck`).
   - **(b) Keep MP7's animations, give the engine the MP6 number: hook `CharMotionCreate`'s model-archive branch**
     (`0x8005B928`): look the appended file up in a small table (appended file -> MP6 motion index, e.g. 225 -> 6,
     230 -> 21, 231 -> 22, 249 -> 20) written by the step (which knows the appended numbers: `resolve_characters`)
     and store that index in `motNoTbl` instead of -1. The sound frames (`winAnimLen` etc.) are tuned to MP6's
     animations, so the voice may land a little early or late on MP7's.
   **Decided (user, end of session 3): option (b) for the victory voice** (keep MP7's win animations; tag the
   appended motion with MP6's motion number in `CharMotionCreate`). Check the voice timing in Dolphin; (a) stays
   the fallback if it lands badly. The stun and burnt motions can go through the same table.
3. **Knockouts that use neither a voice nor an engine motion**: play each game in Dolphin with the log on, note
   what happens when a character is eliminated (motion, `mp7 char sfx` line), and add a voice call only where
   needed (a hook in that game's REL; the step's `words` mechanism or a small shim). Do this after 1 and 2.
4. Optional: MP7's aux (reverb) for m765 and m709 (`SOUND_GROUPS` rows use MP6's default).

Session 3 scripts (scratchpad, not kept): `charmap.py` (the motion mapping table above), `msm_match.py` /
`msm_ids.py` (sample-hash matching between the two archives). `tools/audio/msm_groups.py` has the parsers.

### Session 3 log (was the plan for session 3)
Each game is added at the end of `games.GAMES`: entries, overlays, dirs, tracks and records go by position, so the
next one (after Ice Moves) is entry 105, overlay 147, data dir 278, name record 99, pages 530+, picture 144. The
survey below was made at the end of session 2 (`make_calls` over all 16 RELs; `calls.py` already has the four
games' exact matches).

1. **Done in session 3 (confirmed in Dolphin): m762 Camp Ukiki** (Duel, MP7 index 61, dir
   0x98, picture 0x3C, pages 0x12C/0x12D/0x12F). It built on the first run: 24 data numbers (13 lis+addi and 5
   addis of m762.bin, 6 character words; the all-dirs scan found no other archive). Music `li r3, 0x3C` at 0x994
   (Bubble Brawl's track, shared). GwPlayer: `mulli` 0x1454 / `sth +0x32` 0x1464 and 0x14F8 / 0x1508 (Apes of Wrath's
   pattern).
2. **Done in session 3 (confirmed in Dolphin, Battle choice screen included): the Battle games m749 Monty's Revenge and m756
   Air Farce.**
   - **Thumbnail table moved:** `battle_thumbs` now writes its 10 rows to section 20 (`BATTLE_THUMBS`, +0x7800, 64
     rows) and accepts a DOL with the old section-15 table (+0x3000, cleared and free now). `mp7_minigames` owns the
     rows after them (rebuilt whole) and raises the row count (12). Each row is (name record, thumbnail,
     thumbnail): one thumbnail serves day and night, made from MP7's instruction picture by
     `battle_thumbnails.thumbnails()` (split out of `build()`) and appended to all 6 `board*.bin` (files 190-191).
     Earlier thumbnails at the end of the archives are recognised and replaced on a re-run.
   - **Results:** MP7 Battle games write a dense rank (0 = best, ties share) to `+0x32`, the meaning of MP6's
     Battle `+0x28` (`battle_port.rank_core` writes the same), and the score to `+0x34` (`+0x2C`) in decathlon. When
     nobody scores, everyone gets rank 3. The shared end-of-game code gives winners 10 only when the table type
     isn't 3, so the Battle entries skip it.
   - **Calls:** `CharEffectWarnCreate` and `CharMotionStartEndSet` (stride case); MP7's
     `MgScoreValueSet`-plus-"changed"-flag `0x80074F3C` maps to MP6's `MgScoreValueSet`; `0x80075008` is MP6
     `0x80070930` (the +0x18/+0x1C pair); `0x80075088` (MgScore +0x40, a display option MP6 lacks, m756 passes 2) is
     a stub.
   - **Sound:** `CharFXPlayVolPan` added to `SOUND_PLAY`; `FX_ENTRIES` is 12 (9 used).
   - `HuSprAnimKill` (`0x8000FE88`) added to `CODE_POINTERS`.
   - **New site kinds in the data-number scan:** `cmp` (`addis rD, rA, -dir` + `cmplwi rD, file` + beq/bne; both
     halves rewritten; anything else raises), and a lone `lis` of file 0 that is stored (`stw`). m749 compares
     character motions (+0x58 of its player work holds the current motion) 10 times, its own archive 12 times.
   - **File-0 stand-ins:** a game that compares `mariomot.bin` file 0 gets MP6's own file 0
     (`engine.FILE0_STANDINS`) at every site of it, table words included, so the compares match (m749). A game that
     only loads it may still mix the two (Catchy Tunes does).
   - **Shared archives:** a `shared_dirs` file MP6 lacks is now borrowed (appended to the game's own archive): Air
     Farce's `mgconst.bin` file 34 (a digit set for its MgScore).
3. **Done in session 3 (confirmed in Dolphin, after the MgScore fix): m738 Ice Moves** (2v2, MP7 index 37, dir 0x80,
   picture 0x24, pages 0x16D/0x16E/0x170). 22 data numbers (m738.bin, 3 `mgconst.bin` sprites MP6 has, 4 character
   motions); music `li r3, 0x48` at 0x638 (track 126).
   - **Flags:** MP7's 0x9F carries 0x80, `MG_FLAG_RARE` in MP6 (MP7 sets it on only 3 games). `games.Game.clear_flags`
     drops it, so the entry is 0x1F and Ice Moves sits in the 2v2 category and the normal pool. Put the bit back by
     removing `clear_flags` if the user wants it rare.
   - **Teams:** read from `GwPlayerConf` (same 0xA layout, already mapped). GwSystem `+0x42` (MP6 `subGameNo` `+0x3A`)
     == 1 would play 1v1; MP6's instruction screen sets `subGameNo` to 0 for an entry without a second sub-game
     picture, so it is always 2v2. Winners get `+0x28 += 10`.
   - **Free Play:** flag 0x30004 (set by Free Play and mic mode, cleared by Minigame Mode and the mode select, read by
     the instruction screen, in both games) switches Ice Moves to its own timer with MP7's Free Play length choice
     (MP7 `0x80315EF2`, 1-3). MP6 has no such choice: `engine.DATA` points it at `ZERO_HALFWORD`, a word at the end of
     the step's shim region that stays 0 (the game's default length, the same as choice 1).
   - **Calls:** `0x800750DC` = `MgScorePriSet` (`0x800709F4`, MP7's fields +4 and 9 digits).
   - **MgScore field read:** at .text 0xD838 the game takes the digit animation straight from its MgScore object
     (`lwz r27, 0x58(r3)`) to make two extra sprites (banks 10 and 11). The object is MP6's, where the animation is
     at +0x54 and +0x58 is a process pointer: the first build gave Dolphin "Invalid read from 0x00000054, PC =
     0x8000EBD4" (HuSpr reading that pointer's bank table) when the game started; the user played on. Fixed in
     `games.ICE_MOVES.words`; a scan of all 16 games for MgScore fields read past +0x40 found no other site.
   - Optional Duel copy: not made (the user is fine without it). It would need a type-6 entry with a second sub-game
     picture (so `subGameNo` can be 1) or a hook like `apply_daft_rafts_duel_patch.py`.
4. **The sound pass (session 3): every game's own MP7 sounds are confirmed in Dolphin.**
   - **Findings:** none of the games' own sounds exist in MP6 (270 samples are byte-identical across the two
     archives, but none the 16 games use), so stand-ins would all be guesses. Neither game keeps sound effects as
     separate files: each has one MSM archive, and each MP7 minigame has its own MusyX group in it.
   - **Route taken: copy each game's MP7 group** (`games.Game.sound_group`; `src/docs/audio.md` has the details):
     `tools/audio/msm_groups.py` reads both archives, renumbers the group above MP6's ids and appends it; its
     sounds become MP6 sounds 0x92A+, the shim maps the MP7 ids to them, and a hook in `HuAudDllSndGrpSet` loads
     the group for the game's overlay instead of m601's (which the ports used before; it holds nothing they play).
   - **Kart Wheeled:** MP7 group 0x5A (12 macros, 4 samples, 89 KB) as MP6 group 115 (MusyX group 0xBB), MP7
     sounds 0x569-0x575 as MP6 0x92A-0x936. Static scan of its code: 0x573-0x575 directly, the karts' engines
     (0x56A-0x56D, 0x56F-0x572) from two per-player .rodata tables.
   - **Apes of Wrath (built, waiting for the user's test):** MP7 group 0x3F, 4 sounds (0x6B3-0x6B6; session 1
     logged 0x6B3, 0x6B5, 0x6B6 as silent). Two of them are layers (several macros at once): `msm_groups` now
     renumbers layers too (pool offset 4, records `0x8000 | id`, sfx objects with bit 0x8000). MP6's layers go to
     0x2A. Tables and keymaps still stop the step.
   - **Each game's MP7 group**, from MP7's own `sndGrpTable` (`0x8025AB50`, 0x14 per row, rows by MP7 overlay;
     overlay numbers from MP7's overlay table `0x8025C6AC` by REL name). None has an extra load group. Aux A is 2
     (a reverb) for m765 and m709, 0 for the rest; the `SOUND_GROUPS` rows use MP6's default aux for now (check
     MP6's aux numbering before copying it).

     | Game | MP7 overlay | MP7 group | MusyX group |
     |---|---|---|---|
     | Apes of Wrath m760 | 65 | 89 | 0x3F |
     | Kart Wheeled m714 | 20 | 43 | 0x5A (confirmed) |
     | Funstacle Course! m763 | 68 | 92 | 0x41 |
     | Funderwall! m764 | 69 | 93 | 0x42 |
     | Magmagical Journey! m765 | 70 | 94 | 0x47 (aux A 2) |
     | Catchy Tunes m701 | 7 | 30 | 0x0F |
     | Bubble Brawl m702 | 8 | 31 | 0x10 |
     | Track & Yield m703 | 9 | 32 | 0x11 |
     | Fun Run m704 | 10 | 33 | 0x59 |
     | Snow Ride m706 | 12 | 35 | 0x12 |
     | Ghost in the Hall m709 | 15 | 38 | 0x15 (aux A 2) |
     | Target Tag m711 | 17 | 40 | 0x17 |
     | Camp Ukiki m762 | 67 | 91 | 0x54 |
     | Monty's Revenge m749 | 54 | 78 | 0x37 |
     | Air Farce m756 | 61 | 85 | 0x3C |
     | Ice Moves m738 | 43 | 67 | 0x2D |
   - **All 16 groups are copied (confirmed in Dolphin):** 152
     MP7 sounds as MP6 0x92A+ (the shim table holds 191), groups 115-130. Every pair resolves to MP7's own
     samples (checked through layers). No group uses tables or keymaps. New macro opcodes: 0x0E, 0x15, 0x17 carry
     no ids; 0x06 (goto) and 0x28 (trap event) name a macro in word 0's top half and are renumbered
     (`msm_groups.MACRO_OPCODES`; only Target Tag uses them). Funderwall's group has the most samples (593 KB,
     MP6's largest minigame group 570 KB; board groups reach 2.8 MB through the same loader).
   - **Boot crash with all 16 (fixed, confirmed):** OSPanic `dvdfs.c:826 DVDRead(): specified
     area is out of the file` at boot, twice. 131 banks passed 127: the msm library keeps group numbers and the
     bank count in signed bytes (loaded-group slots at `0x801404E4`, the base-group check at `0x8013FA1C`). A nop on
     one `extsb` didn't help (other signed uses). Fix: the copies take MP6's five never-loaded banks first (10,
     11, 30, 31, 32; checked: no `sndGrpTable` row, no direct load in the DOL or the 128 disassembled vanilla RELs,
     not in the msm startup list) and then 115-125: 126 banks. `msm_groups.MAX_BANKS` = 127 refuses more, so
     **only one more group fits**: the MP5 batch can't each bring a new group (share groups, or replace unused MP6
     minigame groups, if that comes up). Kart Wheeled alone (116 banks) never hit it. A macro opcode not in `msm_groups.SAFE_OPCODES` stops the step until it is
     checked. The shim table holds 191 pairs: raise it (and the region) before it fills.
   - **To do later (user, session 3): the winner's victory voice doesn't play in the added minigames.** In MP6's
     own minigames the winning character's victory sound plays on the victory screen. Use the sound MP6 already
     plays there (not an MP7 one). Find where MP6 plays it (the winner sequence, `MgSeqWinnerSet` / GameMes win,
     or the minigame REL itself) and why the ports skip it.
   - **Still silent after this:** MP7 sounds outside the game's own group (MP7's common sounds, character voices
     through `CharFXPlay`): match them to MP6 by identical samples first, then by ear.
   - Old notes: fill `games.Game.fx` per game. The shim logs `mp7 sfx <id>` (HuAudFX*) and
   `mp7 char sfx <id>` (character players, Mario-relative voice ids) for every unlisted id. Character voices may map
   by offset (MP7 and MP6 voice tables); game-specific sounds need stand-ins picked by ear with the user. The table
   holds 191 pairs.
5. **Optional, low priority: Free Play scrolling is slightly choppy** (user, session 2). Cause: every cursor move
   now reads that game's picture from disc (HuDataReadNumHeapShortForce, ~27 KB plus a seek), where vanilla kept all
   of `instpic.bin` in memory. Ideas: keep a small cache of recent pictures in the REL, or read the picture
   asynchronously, or move the added pictures into their own small archive and preload only that one (about 30 KB
   per game; check HEAP_DVD's room: 0x37F380 free in Free Play with vanilla's archive gone).
6. **Later: the Mario Party 5 batch (about 15 games).** Capacity is ready (table rows to 163, overlays to 255, dirs to
   383, 64 per Free Play category). The translator is MP7-specific (`engine` holds MP7 -> MP6 maps); MP5 needs its own
   DOL maps, so plan it as a sibling of `mp7port`.

**Remaining, in the agreed order:** session 4's plan above (victory voice, knockout and stun sounds with MP6's
sounds). Then, optionally, Free Play scrolling and MP7's shared sounds; then the MP5 batch (mind the 127-bank
limit).

### How to add a game (the recipe, used for 16 games)
1. **Read the MP7 table entry and the disassembly:**
   - `python -m tools.scripts.mp7_rel_dis <rel> 0x0 0x10000 > file` gives a listing where every engine call is
     named by its MP6 match.
   - The MP7 table entry is at `0x8025F28C + 0x7C * index`. `apply_mp7_minigames_patch.mp7_entry()` reads it:
     name (bank 3), pages (bank 0x2C records at +0x40), picture (`instpic.bin` file, low half of +0x10), and the
     dir (+0x0C, high half).
   - The MP7 index is also the minigame-name record. REL file names come from MP7's overlay table
     (`0x8025C6AC`, 8 bytes per overlay). The overlay number isn't the mNNN number minus 700 (there's a gap
     at m718). The 16 games' entries:

     | Game | REL | Index | Dir | Picture | Pages (instructions, controls, help) |
     |---|---|---|---|---|---|
     | Catchy Tunes | m701 | 0 | 0x5C | 0x00 | 0x00, 0x01, 0x03 |
     | Bubble Brawl | m702 | 1 | 0x5D | 0x01 | 0x05, 0x06, 0x08 |
     | Track & Yield | m703 | 2 | 0x5E | 0x02 | 0x0A, 0x0B, 0x0D |
     | Fun Run | m704 | 3 | 0x5F | 0x03 | 0x0F, 0x10, 0x12 |
     | Snow Ride | m706 | 5 | 0x61 | 0x05 | 0x19, 0x1A, 0x1C |
     | Ghost in the Hall | m709 | 8 | 0x64 | 0x08 | 0x23, 0x24, 0x26 |
     | Target Tag | m711 | 10 | 0x66 | 0x0A | 0x2D, 0x2E, 0x30 |
     | Kart Wheeled | m714 | 13 | 0x69 | 0x0D | 0x3C, 0x3D, 0x3F |
     | Ice Moves (2v2, flags 0x9F) | m738 | 37 | 0x80 | 0x24 | 0x16D, 0x16E, 0x170 |
     | Monty's Revenge | m749 | 48 | 0x8B | 0x2F | 0xE1, 0xE2, 0xE4 |
     | Air Farce | m756 | 55 | 0x92 | 0x36 | 0xEB, 0xEC, 0xEE |
     | Apes of Wrath | m760 | 59 | 0x96 | 0x3A | 0x122, 0x123, 0x125 |
     | Camp Ukiki | m762 | 61 | 0x98 | 0x3C | 0x12C, 0x12D, 0x12F |
     | Funstacle Course! | m763 | 62 | 0x99 | 0x3D | 0x131, 0x132, 0x134 |
     | Funderwall! | m764 | 63 | 0x9A | 0x3E | 0x136, 0x137, 0x139 |
     | Magmagical Journey! | m765 | 64 | 0x9B | 0x3F | 0x13B, 0x13C, 0x13E |
2. **Add a `games.Game` entry.** Start with `data_numbers=0` and add it to `GAMES` at the end. Entries keep
   their order, because table entries, overlays, dirs, tracks and records are assigned by position.
3. **Calls:** run `python -m tools.mp7port.make_calls m760dll m714dll <new>` and list every REL done so far. It
   writes `calls.py` and lists the "near"/"missing" calls not yet in `engine.VERIFIED`. Check each by hand with a
   side-by-side disassembly of both DOLs:
   - A setter with MP7's model-id guard (`extsh r0,r3; cmpwi r0,-1; ble ...`) goes in `engine.GUARDED` too.
   - A "missing" call so far always turned out to be an MP6 function the matcher missed, found by its data (e.g.
     `CharModelItemHookGet`, `MgSeqWinnerSet`).
4. **Run the step:** `python -m tools.patches.apply_mp7_minigames_patch`. It fails loudly until the game is
   complete:
   - **Unmapped data address:** work out what it is and add an `engine.DataMap` (or `CODE_POINTERS` for a function
     passed by address). Methods that worked:
     - r13 offsets: MP7 r13 `0x8031CF40`, MP6 r13 `0x802E4E00`.
     - Low engine functions sit at the same address in both DOLs, so compare the instruction that uses the
       variable (`HuPadRead` gave the pad blocks).
     - For bss arrays, compare the base register in the shared function.
     - For initialised data, search MP6 for the same bytes.
     - **Start with `python -m tools.scripts.mp7_data_map <address> [...]`.** It finds the MP7 engine code that
       builds the address (lis pairs, r13/r2), matches each function to MP6, and votes on the MP6 address
       (`--span n` also counts field accesses up to n bytes past it). Then check the size and layout in the
       decomp or `symbols.txt`.
     - A struct whose layout differs must be `base_only` and have its field accesses fixed in `games.Game.words`.
   - **Data numbers:** the step lists every site it found. Check the list (own archive, character motions,
     `shared_dirs` such as `mgconst.bin`), then set `data_numbers`. A shared archive file needs a byte-identical
     file in MP6's archive of the same name (raise otherwise: appending to it isn't written yet).
   - **Flags:** any id passed to `_CheckFlag` that isn't in `engine.FLAGS` raises. Check it by counting the calls
     in both DOLs (MP7 inserted a flag in group 1: MP7 0x1000C-0x10010 are MP6's ids minus one).
   - **Music:** every `HuAudBGMPlay`/`HuAudSStreamPlay`/`HuAudJinglePlay`/`HuAudSStreamChanPlay` call needs its
     `li r3, track` offset in `games.Game.music`. If the game calls them through its own wrapper (the Bowser
     games do), list the wrapper in `music_wrappers` and put the `li` before each call to it in `music`. A wrapper
     that nothing calls goes in `unused_code`. Both are checked.
   - **Sound players:** a call to an MP6 sound player that isn't in `engine.SOUND_PLAY` raises. Add the MP7 player
     there with the register that holds the id: r3 for `HuAudFX*`, r4 for the `CharFX*`/`PlayerFX*` players.
     Each register has its own shim lookup.
   - **Guards:** an MP7 function that checks its id where MP6's doesn't goes in `engine.GUARDED` with its id
     limit. The thunk returns 0 for an id out of range.
   - **Computed tracks:** `li rN, 0x68` / `li rN, 0x6A` on two branches, then `extsh r3, rN`: list both `li`s in
     `music` and the call in `music_indirect`.
   - **MP7-only functions:** a small MP6 version in `engine.SHIMS` (written by the step's `shims()`), or a stub
     (`engine.STUBS`, returns 0) for a feature MP6 can't do. Both need a note in the status table.
   - **Arguments MP6 reads differently:** `engine.ARG_CHECKS` = (register, mask, value) for an `li` before each
     call. If the value is computed, use a shim instead (`CharModelCreate` maps MP7's flag 8 to 4).
   - **Archives MP6 doesn't have** (e.g. `karon.bin`): `borrowed_dirs`. Each used file is appended to the game's
     own archive. An archive MP6 has under the same name goes in `shared_dirs` (a file of it MP6 lacks is borrowed
     the same way). **Before writing a game, scan it for `lis`+`addi` pairs of every MP7 dir**: a dir that isn't
     listed is left unchanged and silently loads the wrong MP6 file.
   - **`lis rD, dir` alone** (file 0, kind `lis0`, also when it's stored) can only map to a file 0;
     `engine.FILE0_STANDINS` gives MP6's own file 0 for `mariomot.bin` (the idle motion).
   - **Compares** (kind `cmp`: `addis rD, rA, -dir` + `cmplwi rD, file` + beq/bne) get both halves rewritten. A
     game that compares a stand-in file 0 uses the stand-in at all its sites of that number.
5. **MgScore fields read directly** (from the object `MgScoreCreate` returned): MP7's struct is MP6's with a word
   inserted at +0x40, so a field at +0x44 or more is 4 lower in MP6 (the digit animation: MP7 +0x58, MP6 +0x54).
   Follow where the game stores the object and list each such access in `games.Game.words`.
6. **`GwPlayer` accesses** (MP7 stride 0x110, MP6 0x108; `grep "MP7 data 0x802b3798"` in the listing): each
   `mulli ...,0x110` becomes `0x108`, and the fields change. So far: MP7 `+0x32` is MP6 `+0x28` (bonus/rank,
   10 for a winner) and MP7 `+0x34` is MP6 `+0x2C` (score). List them in `games.Game.words`; each old word is
   checked.
7. **Checks:** run the step twice (no change). The step checks every relocation target itself
   (`check_targets`). Run `python -m pytest` and `ruff check ..`.
   Update the table above and the step's status.
8. **Deploy** (the user asks for it each time): copy into `root/` every build output that differs, using the
   table in `src/tools/README.md`. That includes the new `dll/<key>dll.rel`, `data/<key>.bin` and
   `movie/<key>.thp`. Back up the replaced files first, run `python -m tools.scripts.build_iso`, and tell the
   user to make a fresh Dolphin save state.

### Known issues and things to check for the next types
- **Battle games crash the Battle choice screen without a thumbnail row.** The table is in section 20 now
  (`BATTLE_THUMBS`, 64 rows): `battle_thumbs`' 10, then a row per MP7 Battle game, written by `mp7_minigames`.
- **Free Play and the pause list hold 64 per category now** (`mg_capacity`; was 32). Free Play's lists moved to
  the end of `mgmfreedll`'s bss (stride 0x100), the pause list to section 20 (`PAUSE_LIST`, stride 0x86). Both
  menus are driven by the count: Free Play is a two-column list that scrolls by rows, the pause screen pages 8 at
  a time. Confirmed in Dolphin (session 2).
- **Instruction pictures and memory:** Free Play loaded all of `instpic.bin` (HuDataSelHeapReadNum) into
  HEAP_DVD, and with 12 MP7 pictures appended it no longer fit (OSPanic dvd.c:63, "Memory Allocation Error",
  session 2). `mg_capacity` now points Free Play's 8 picture reads at HuDataReadNumHeapShortForce (one file, as
  the instruction screen and the other Minigame Mode menus already do). No other module loads the whole archive.
- **Stubbed:** MP7's full-screen effect (`0x8002D1CC`, `0x8002D2E4`, `0x8002D2EC`), used by Track & Yield only.
- **Residual risks:** `Hu3DModelCameraInfoSet` stores a camera's `upRot` in `Hu3DCamera[mask]` (MP6's own bug;
  the ports pass masks up to 0xF, so it stays in the array). `mdl2b` models load as `mdl2`. MP7's
  `mariomot.bin` file 0 loads as MP6's file 0 where it's a lone `lis`.
- **Ice Moves:** MP7's flag word is `0x9F`; the rare bit is dropped (`clear_flags`). It is always 2v2 (`subGameNo`
  0) and has no length choice in Free Play.
- **Free Play holds 64 games per category** (`mg_capacity`); extras are skipped. The 4P category has 33 now.
- **Not mapped yet** (seen in other games' coverage, `python -m tools.scripts.mp7_rel_coverage <rel>`):
  - `GwSystem` at MP7 `0x802B4018` (7 games). Check its layout before mapping it.
  - All of the earlier list is mapped now (`engine.DATA`): `__files`, GwSystem (`base_only`; `mgNo` +0x40 ->
    +0x38), GwCommon's first 8 bytes, `Hu3DShadowBuf`, the lights, `CRot`..`CZoomM`, `__float_nan`/`huge`,
    `omSysExitReq`, `CZoom`. Code pointers `0x8003FBE8` (`omOutViewMulti`) and `0x8005F938` (`CharMotionKill`).
  - `0x8000FE88` (`HuSprAnimKill`) is mapped too (session 3, m749).
- **Residual risk:** MP7's `Hu3DModelLink` returns -1 for a bad model id, and MP6's doesn't check.
- **The sound pass, for later:**
  - The shim logs `mp7 sfx <id>` for every unlisted id.
  - MP6's ids have no names in the decomp, so stand-ins are picked by ear with the user.
  - Real MP7 sounds would need MP7's sound tables decoded (not attempted).
  - Apes of Wrath logged `0x6B3`, `0x6B5`, `0x6B6` and `0x376`.

### Lessons from session 3
- **The msm library uses signed bytes for group numbers and the bank count:** 131 banks crashed at boot in
  DVDRead. Patching one `extsb` didn't help; staying at 127 did (reusing banks nothing loads).
- **MP6's engine plays many character sounds by motion number** (win voice, stun, burnt, steps): a motion the
  step appends (files 220+ in `<char>.bin`) has no number, so those sounds vanish. Map or tag motions with
  engine sounds rather than appending blindly.
- **MP7 and MP6 share the character voice order** (MP7 0x1FB+n = MP6 573+n): sample-hash matching across the two
  MSM archives settles such questions quickly.
- **Heredocs still mangle backslashes** (`\x22` became `"` in a test): use the Write or Edit tool.
- **A data number can hide behind a negative immediate:** MP7 tests "is this number dir:file?" with
  `addis r0, rA, -dir` + `cmplwi r0, file`. The scan only looked for `+dir`, so two confirmed games kept MP7's dir
  in such compares. The scan now finds them and raises on any other shape.
- **The step's checks paid off again:** the count mismatch showed the compares, a too-strict consistency check
  showed that a mixed stand-in is harmless where a game only loads the number.

### Lessons from session 2
- **Check the matcher's "exact" calls when copies exist:** it masks branch targets, so two identical-looking
  functions (MP6's two memsets) match equally. `make_calls` now lets `engine.VERIFIED` win.
- **Scan every MP7 dir, not just the expected ones**, before writing a game: an unlisted dir is left as it is and
  loads the wrong MP6 file without an error (that's how `effect.bin`, `mgconst.bin` and `karon.bin` were found).
- **Whole-archive loads:** any `HuDataSelHeapReadNum`/`HuDataReadNum` loads the entire archive into HEAP_DVD.
  Appending to a big shared archive (`instpic.bin`) can push a menu over its memory; prefer one-file reads.
- **The step's own guards catch most mistakes** (sound players outside the shim, argument checks, relocation
  targets, data-number counts): when a run fails, read the message first.
- **Heredocs still mangle backslashes in Python strings:** write edit scripts with the Write tool.

### Lessons from session 1
- **Write edit scripts with the Write tool, not bash heredocs.** The heredocs here swallowed backslashes
  (`b"\\0"`), and once wrote a real NUL byte into a source file.
- **MP7 builds data numbers as `lis`+`addi` and also as `addis rD, rFile, dir`.** Missing the second form loaded
  MP6's `mario.bin` (a T-posing Mario, an invalid read in `MDObjCall`). The automatic scan and its expected
  count now guard against this.
- **The step's own regions** (string pool, shim, thunks, sound table) are rebuilt whole. Its table rows, motions,
  music and text records accept an earlier run with fewer games, so adding a game is just a re-run.
- **Content matching beats index guessing.** Character motions and `mgconst.bin` files were byte-identical in
  MP6 at other indices.

## History
- Session 3 (2026-11-26/27): Camp Ukiki, the Battle games (thumbnail table moved to section 20), Ice Moves; the
  data-number `cmp` fix for Ghost in the Hall and Target Tag; every game's own MP7 sounds (`msm_groups`, sound
  group hook, 126 banks). All confirmed. Plan for session 4: victory voice and knockout/stun sounds.

Session 2 (2026-11-26): the Bowser trio (entries 91-93) and the seven other 4P games (entries 94-100), all
confirmed in Dolphin; Free Play and the pause list raised to 64 per category; Free Play's picture reads made
single-file. New: music wrappers,
an r4 sound shim lookup (`CharFXPlay`), guards with id limits, `ARG_CHECKS`, a relocation self-check in the step,
and `tools.scripts.mp7_data_map`.

Session 1 (2026-11-26): research done, strategy agreed with the user (relink MP7 RELs; MP7 music via PDT; MP6 stand-in SFX; pilot Apes of Wrath m760). Phase 0 (capacity) confirmed in Dolphin by the user (2026-11-26). Phases 1-2 (translator, Apes of Wrath) confirmed in Dolphin (2026-11-26). Coverage reports: `python -m tools.scripts.mp7_rel_coverage <rel name>` (e.g. m760dll), disassembly: `python -m tools.scripts.mp7_rel_dis m760dll 0x0 0x8000`.

### Context
The user wants these MP7 minigames playable in this MP6 mod: 4P Catchy Tunes, Bubble Brawl, Track & Yield,
Fun Run, Snow Ride, Ghost in the Hall, Target Tag, Kart Wheeled; Battle Air Farce, Monty's Revenge; Duel Apes of
Wrath, Camp Ukiki; Bowser Funstacle Course!, Funderwall!, Magmagical Journey!; rare Ice Moves (2v2, Duel if possible).
This session's job was to find the easiest route and what can and can't carry over. The precedents are Close Call
(a new minigame written in C) and Pagoda Peak (an MP7 board rewritten in C, because "Route A", running MP7 code with
its calls remapped, failed for the board: only 47% of its engine calls matched, and it reads MP7-only board structs).

## Findings (from read-only runs this session)
**Identification** (MP7 `MgDataTbl` is at `0x8025F28C`, with the same 0x7C stride as MP6's; overlay table `0x8025C6AC`):

| Game | MP7 REL / data | MP7 type | Engine calls: exact / near / missing | Data addresses |
|---|---|---|---|---|
| Catchy Tunes | m701 | 4P | 190 / 39 / 2 | 14 |
| Bubble Brawl | m702 | 4P | 191 / 39 / 2 | 24 |
| Track & Yield | m703 | 4P | 94 / 25 / 6 | 12 |
| Fun Run | m704 | 4P | 126 / 31 / 2 | 11 |
| Snow Ride | m706 (3.4 MB data) | 4P | 133 / 32 / 4 | 14 |
| Ghost in the Hall | m709 | 4P | 195 / 45 / 2 | 15 |
| Target Tag | m711 | 4P | 188 / 35 / 8 | 13 |
| Kart Wheeled | m714 | 4P | 101 / 18 / 1 | 5 |
| Ice Moves | m738 | **2v2** | 113 / 31 / 7 | 16 |
| Monty's Revenge | m749 | Battle | 183 / 43 / 2 | 25 |
| Air Farce | m756 | Battle | 195 / 37 / 11 | 13 |
| Apes of Wrath | m760 | Duel | 84 / 22 / 2 | 4 |
| Camp Ukiki | m762 | Duel | 79 / 21 / 1 | 6 |
| Funstacle Course! | m763 | Bowser (4) | 108 / 21 / 0 | 8 |
| Funderwall! | m764 | Bowser (4) | 107 / 26 / 0 | 15 |
| Magmagical Journey! | m765 | Bowser (4) | 106 / 23 / 0 | 10 |

- **Minigames, unlike the board, call MP6's engine almost 1:1.** Across all 16 there are 406 distinct exact
  matches, **67 near** (only 20 below 0.85 similarity) and **17 missing** (mostly one cluster at MP7
  `0x80074EF8`-`0x800750B4`, plus `0x80076DBC`, `0x80048F9C`, `0x80028C78`, `0x80060624`). So one audit of
  about 84 functions covers every game.
- **Shared structs line up.** MP7 `0x80315C70` is the `Hu3DData` pointer. Its model struct is 0x134 bytes with
  position at +0xCC, the same as MP6 (`Hu3DModelPosSet` `fn_80026764`). `0x802B3748` is the player config with
  MP6's 0xA layout (fields +0 to +8), but 8 entries. `0x802B3798` is the player array: stride 0x110 against MP6's
  0x108, with field offsets shifted, and only 66 access sites in all 16 games. Those sites need their offsets
  rewritten.
- RELs are version 3 in both games. MP6 uses the same type numbers (0 4P, 2 2v2, 3 Battle, 4 Bowser/`MG_TYPE_KOOPA`
  with 3 vanilla games, 6 Duel), so each game lands in a pool that already exists.
- MP7 builds data ids as `lis rX, dir` immediates (Apes of Wrath's archive is dir `0x96`), so archive, message,
  sound and motion ids are instruction immediates, not relocations.
- MP7's disc has everything else per game: `data/m7xx.bin`, `movie/m7xx.thp` (Free Play preview),
  `instpic.bin`, names in bank 3 (record = table index) and instruction text.

## Recommended route: relink MP7's own RELs ("Route A for minigames")
Don't rewrite 2+ MB of minigame code in C. Write one **translator** that turns an MP7 minigame REL into an MP6
REL, plus per-game tables for what it can't infer.

### What carries over directly
- Game code (the REL's own text, data and internal relocations), models, textures and motions (HSF loads in MP6,
  as Pagoda Peak's `w02.bin` files proved), THP previews, instruction pictures and text, and music (`pdt.py` /
  `MP7_Str.pdt`, as for Pagoda Peak track 111).

### What needs translating or shimming
1. **Engine calls:** a verified MP7→MP6 function map (exact, plus the near ones checked by hand), and a small
   C shim library for the 17 missing ones (for example MP7's 4-argument winner banner to MP6 `fn_80072388`).
2. **Data bases:** a remap table (player config, Hu3DData pointer cell, pad arrays `0x80315A5C`-`0x80315A90`,
   cameras/sprites `0x80292668` and `0x802ADAF0`, MgDataTbl → `0x802F49A0`, GwSystem `0x802B4018`). Each struct's
   layout gets checked by comparing the matched accessor functions in both DOLs.
3. **GwPlayer field offsets** at the 66 sites: rewrite the immediates. This is also where results are reported
   (`+0x28` rank/winner, `+0x2C` score), so it covers Battle ranks and Duel winners.
4. **Immediates:** archive dir (MP7 `m7xx.bin` → a new MP6 data dir), message ids → MP6 banks, SFX ids, stream ids,
   character motion indices (append MP7 motions to `<char>mot.bin` as `pagoda_board` did, then remap).

### Music: feasible, with a precedent (user wants MP7's minigame tracks)
- MP7 minigames start their music themselves with `HuAudBGMPlay(id)`. That function and the whole audio and MgSeq
  API are exact matches (Apes of Wrath: `li r3,0x3B` then `bl HuAudBGMPlay` at .text 0x16DC).
- In MP6, `HuAudBGMPlay(id)` is `HuAudSStreamChanPlay(id, 0)` (`src/game/audio.c:475`), so **the BGM id is the
  `MP6_Str.pdt` track index**. Both games use the same PDT format: Pagoda Peak's track 111 is MP7 track 12,
  copied unchanged with `tools/audio/pdt.py` `read_track` / `append_tracks`.
- Per game: collect every constant passed to `HuAudBGMPlay` / `HuAudSStreamPlay` / `HuAudJinglePlay`. Append
  each distinct MP7 track once (dedupe across games, after Pagoda's 111), and rewrite the `li` immediates to the
  new indices. The translator reports any call whose id isn't a nearby constant, for a manual fix. The `pdt`
  append must chain with `pagoda_peak`'s track (update its known tails).

### What can't port directly (yet)
- **Sound effects** (user: MP6's player sounds are fine): MP7's per-minigame sound groups aren't in
  `MP6_SND.msm`. Map each MP7 `HuAudFXPlay` id to an MP6 id: character voices and generic sounds to their MP6
  equivalents, game-specific sounds to the closest MP6 stand-in or silence, in a per-game table. Real MP7 effects
  stay out of scope.
- **Ice Moves as a Duel:** it's a 2v2 game. The native 2v2 entry comes first. A Duel copy is a second table
  entry (type 6) on the same translated REL. Free Play lists entries by type, so it would show under Minigame
  Mode's 1v1 option as well as on board Duel spaces. It needs a 2-player restriction and result patch, like
  `apply_daft_rafts_duel_patch.py`. It's optional: the user is fine leaving it out if it's too hard.
- Character voice ids, and any MP7-only engine features hiding in the "near" set.

## Engine capacity (shared work, do first)
**Size it for more than MP7.** The user plans to add Mario Party 5 minigames later, a few fewer than the MP7 batch
(about 15). Target: 17 MP7 entries (16 games plus the Ice Moves Duel copy), about 15 MP5, and spare room. That's
**about 48 new table entries** and **about 40 new overlays and data dirs**. Build the capacity step once, with
the sizes as constants, so a later batch only needs new rows.

### Phase 0 result (2026-11-26): confirmed in Dolphin (the game plays as before)
Space and every limit found (details: `tools/lib/minigames.py`, `apply_mgtable_move_patch.py`,
`apply_mg_capacity_patch.py`, patching-guide.md sections 4.2 and 8):
- **Section 20** (text slot 4, `0x802FB1A0`-`0x803031A0`), added by `mgtable_move`:
  - MgDataTbl: 165 rows, so indices 0-163. 89 are used; the table's first home in section 15 now only
    holds caves.
  - The overlay table: 256 slots, 131 used, moved by the new step `mg_capacity`.
  - The data dir table: 384 slots, 262 used, moved by `pagoda_board`.
  - A string pool for new paths, and code caves.
- **Limits raised or guarded:**
  - The `instDll` index limit is raised to 164 (`battle_ports`).
  - `GWMgUnlockSet` ignores indices 128 and up. Ids are table index + 601, so there's no id ceiling: unlock reads
    always say yes (`unlock_all`), and `GwSingleMgFlag` already checks its bounds.
  - Free Play walks the whole table (vanilla stops at index 100).
- **32 games per category** in Free Play and the pause list was the limit then (both skip extras). Raised to 64
  in session 2: see "Known issues".
- **Checked and fine:**
  - The board pickers: their `0x64` loops are shuffles, and the stack arrays hold 128-132 per type.
  - Solo mode only looks at the first 100 entries.
  - Bingo, practice and Tournament use their own picked lists.
  - Every menu keeps indices in bytes with `0xFF` as the end marker, so the hard ceiling is 254.
- **Needed per game later:**
  - Battle games need a row in `battle_thumbs`' table (10 rows at section 15 +0x3000, full). A Battle game
    without one crashes the Battle choice screen, so Air Farce and Monty's Revenge need the table moved into
    section 20.
  - New overlays get m601's sound group unless they add a `HuAudDllSndGrpSet` mapping (as `clone_board` does).
    That's the hook for choosing which MP6 sound group a port borrows its stand-in sounds from.

### Phase 1-2 result (2026-11-26): translator built; Apes of Wrath confirmed in Dolphin
Code: `src/tools/mp7port/` and the step `mp7_minigames` (`apply_mp7_minigames_patch.py`, docstring has every
address). Apes of Wrath is table entry 89 (Duel), overlay 131 (`dll/m760dll.rel`), data dir 262
(`data/m760.bin`), music track 112 (MP7 track 0x3B), name bank 5 record 83, pages bank 65 records 482-484,
picture `instpic.bin` 128 and preview `movie/m760.thp`.

What the m760 audit found (it applies to every game):
- **REL format is identical:** version 3, module id 1, the same sections. So the port re-points 341 module-0
  relocations (319 calls, 22 data) and edits 25 words.
- **Calls:** 84 exact (`calls.py`, generated by `make_calls.py`) and 24 checked by hand (`engine.VERIFIED`).
  - Both "missing" ones exist in MP6. `0x80060624` is `CharModelItemHookGet`. `0x80076DBC` is `MgSeqWinnerSet`:
    MP7 also writes four extra halfwords, and all -1 means a draw in both games.
  - The internal changes don't affect callers. For example, MP7's character table has a 15th row.
- **MP7's model setters ignore model ids outside 0..0x1FF; MP6's don't.** The 8 setters m760 uses
  (`engine.GUARDED`) go through guard thunks that add the check.
- **Data bases:**
  - `GwPlayerConf` keeps the same layout.
  - `&Hu3DData` is r13-0x72D0 in MP7 and r13-0x7358 in MP6, and the model struct is the same 0x134 bytes.
  - `GwPlayer` has a different stride (0x110 against 0x108). m760 writes it once, for the winner: MP7 +0x32 = 10
    is MP6 +0x28 = 10.
  - `omOutView` is passed by address.
- **Flag ids:** MP7 inserted a flag in group 1, so MP7 0x10010 is MP6 0x1000F (practice) and MP7 0x1000F is
  MP6 0x1000E. This comes from counting the calls to `_CheckFlag` in both DOLs. The translator refuses any flag id
  it doesn't know.
- **Data dirs are renumbered by name:** MP7 `mario.bin` 0xB6 is MP6 0x96, and MP7 `mariomot.bin` 0xBC is MP6 0x9B.
  The game's own archive goes to a new dir.
- **Character motions:** an MP7 motion maps to an MP6 file only if it's byte-identical for all 11 characters.
  2 of m760's 8 are; the other 6 are MP7's own and get appended to every `<char>.bin` (files 220+). MP7's motions
  play on MP6's models, as Pagoda Peak's did.
- **Sound effects:** every `HuAudFXPlay` call goes through a shim with an MP7 -> MP6 id table (`games.Game.fx`,
  empty for now). Unlisted ids play nothing and log `mp7 sfx <id>` in Dolphin's log, which shows which stand-ins
  to pick.
- **Music:** `HuAudBGMPlay(id)` plays `MP6_Str.pdt` track id, so the MP7 track is appended and the `li` rewritten.

First test: 4 model loads used `addis r3, r30, dir` (missed by a `lis`-only scan) and loaded MP6's mario.bin
(a T-posing Mario, an invalid read in MDObjCall); the translator now matches every `addis` with the dir. Second
test: everything works. Sound ids logged: 0x6B6 (start and end), 0x6B3 (x2, early), 0x376 (twice), 0x6B5.

To test in Dolphin (user): Free Play's 1v1 list shows Apes of Wrath. Check the instruction screen (name, text,
picture, preview), then play: the MP7 music, both duelists, the winner. Then try it from a board Duel space (coins
and the result). Note any `mp7 sfx` lines in the log.

### Kart Wheeled (m714, 4P pilot), 2026-11-26: confirmed in Dolphin
Table entry 90, overlay 132, data dir 263, track 113 (MP7 0x49, played with `HuAudSStreamPlay`), name record 84,
pages 485-487, picture 129. What it added to the translator:
- **Calls:** 4 new hand checks. `Hu3DModelRotSetV` is another guarded setter. `Hu3DModelLink` returns -1 for a
  bad id in MP7 only (residual risk if a game relies on it). `MgScoreBoxCreateCharMulti` takes the same 4 args.
- **Data:** the pad state. `HuPadRead` is the same code at the same address in both DOLs, so MP7's r13 block
  `0x80315A5C` is MP6's `0x802DD8BC` and its bss block `0x8029A480` is MP6's `0x80269EC0` (`HuPadStkXf`).
- **Flag `0x30002`** (decathlon) is the same in both games.
- **Data numbers are found automatically now:** `lis`+`addi`, `addis` with the file in a register, and words in
  `.rodata`/`.data`. Each game declares the expected count (39 here: an 18-entry `.rodata` table of `m714.bin`
  numbers, 14 code pairs, 2 `mgconst.bin` sprites, 5 motions).
- **Shared archives** (`mgconst.bin`): files are matched by content. MP7 files 14 and 15 are MP6 files 31 and 30.
- **Sound shim:** one entry per player (`HuAudFXPlay`, `HuAudFXPlayVolPan`). The volume and pan arguments are
  kept, and any other sound player is refused.
- **GwPlayer:** besides the winner's `+0x32`, it writes the decathlon score to MP7 `+0x34`, which is MP6 `+0x2C`.

### Bowser trio (m763, m764, m765), session 2 (2026-11-26): confirmed in Dolphin
Table entries 91-93 (MG_TYPE_KOOPA), overlays 133-135, data dirs 264-266, name records 85-87, pages 488-496,
pictures 130-132. What they added:
- **Results:** MP6's own Bowser games (m671-m673, entries 70-72, the same flags 0x1F as MP7's) write
  `GwPlayer +0x28 = 10` for a survivor, and MP7's write `+0x32 = 10` (0 for a loser), so it's the usual field
  fix (4 words per game).
- **Music:** each REL calls the players through its own wrappers (`games.Game.music_wrappers`). BGM is MP7
  track 0x43; `HuAudJinglePlay` (channel 2) plays 0x68 and 0x69 (likely win and lose). All three share them:
  MP6 tracks 114, 115 and 116. The `HuAudSStreamChanPlay` wrapper is never called (`unused_code`).
- **Calls:** 8 hand checks (`CharModelCreate`, `CharModelKill`, `CharModelStepSet`, two voice setters,
  `omGameSysInit`, `MgSeqModeHookAdd`, `Hu3DMotionKill`). Two needed new mechanisms:
  - `Hu3DMotionKill`: MP7 returns 0 for an id outside 0..0x17F, so it's guarded. Guards now take a limit per
    function and return 0.
  - `CharFXPlay(char, id)` (MP7 `0x80043ACC`, MP6 `0x80041B70`): the id is in r4 and is a Mario voice id. It goes
    through a second shim lookup that logs `mp7 char sfx <id>`.
  - `CharModelCreate`: MP7's flag 8 loads `mdl2b`, which MP6 doesn't have. `engine.ARG_CHECKS` makes sure each
    call's flags are an `li` without it (m764 passes 2).
- **Data:** `Hu3DCamera` (MP7 `0x802ADAF0` = MP6 `0x8027D530`, 16 x 0x58 in both) and `fontcolor` (MP7
  r13-0x7458 = MP6 r13-0x74B8), found with the new `tools.scripts.mp7_data_map`.
- **Data numbers:** 63, 27 and 52 sites. MP7 motions appended to every `<char>.bin` for all five games: 14 now.

### The other 4P games (m701-m711), session 2 (2026-11-26): confirmed in Dolphin
Table entries 94-100, overlays 136-142, data dirs 267-273. Music: each game's BGM plus the jingles 0x67, 0x68 and
0x6A (MP6 tracks 117-124; 0x36 is shared by Snow Ride and Target Tag). What they added:
- **Calls:** about 40 hand checks (`engine.VERIFIED`, "The other 4P games"). They're mostly character functions
  (stride 0xDC vs 0xD8) and the MgScore accessors: MP7 keeps the score as a float, but the object comes from
  MP6's `MgScoreCreate`, so MP6's accessors are right. The camera motion functions are guarded. `memset` is
  pinned: MP6 has two copies the matcher can't tell apart, and `make_calls` now leaves hand-checked targets alone.
- **Sound players:** `HuAudFXPlayPan`, `HuAudFXPlayDelayPan`, `HuAudFXPlayDelayVolPan` (r3), `CharFXPlayPan` and
  `_CharFXPlay` (r4). The shim's 8 entries are now full.
- **Shims:** `MgScoreBoxColorNoSet(group, n)` (MP7-only: colour n of a 5-entry table) and `CharModelCreate`
  (flag 8 -> 4). **Stub:** the screen effect.
- **Data numbers:** `effect.bin` (Fun Run) and `mgconst.bin` (Target Tag) are shared. `karon.bin` (Track &
  Yield's Dry Bones) is borrowed into `m703.bin`. 28 MP7 motions are in every `<char>.bin` now.

## Phases
0. **Capacity step:** done and confirmed in Dolphin (2026-11-26), see "Phase 0 result" above.
1. **Translator tool** `tools/mp7port/` (new): parse the MP7 REL with `tools/lib/rel.py` (`walk_relocs`,
   `import_blocks`), apply the function and data maps, rewrite immediates from a per-game table, link the shims,
   and write `files/dll/<slot>.rel`. Reuse `tools/scripts/mp7_rel_coverage.py`'s matcher as a library (move it to
   `tools/lib/`), `tools/lib/mp7.py`, `tools/lib/mpdata.py` (`append_files`), `tools/lib/messages.py`,
   `pdt.py` and `thp.py`.
2. **Pilot: Apes of Wrath (m760)** (user's choice), the smallest REL with only 4 data addresses and 2 missing
   functions (`0x80060624`, 5 calls; `0x80076DBC`, the winner banner, 2 calls), as a Duel entry with its own MP7
   music track (`0x3B`). Goal: it loads, plays its MP7 music and reports a winner. Then **Kart Wheeled (m714)** as
   the 4P pilot.
   - Start with the audit: every near or missing function m760 calls, plus the 4 data bases. Write them up in
     `plans/mp7-minigames/README.md`, the new handoff doc.
3. **Per-game step** `apply_mp7_minigames_patch.py`: for each game in a table, add an MgDataTbl entry (type from
   MP7), overlay slot, data dir + `m7xx.bin`, name and instruction records, instpic, THP and the translated REL.
   Add it to `STEPS` after `mgtable_move` (it never runs ninja), with a row in `tools/README.md`.
4. Roll out by risk: the Bowser trio (0 missing) → the remaining 4P → Battle → Ice Moves 2v2 → Ice Moves Duel.
5. Polish: refine the SFX stand-in tables per game. Music comes with each game in phase 3.

## Verification
- `python -m pytest` and `ruff check ..`; unit tests for the translator (relocation rewrite, immediate patching,
  idempotence).
- Run each step twice and compare hashes. Run `apply_all.py --from <step>` and diff `build/GP6P01`.
- Translator self-check: after translation, every module-0 relocation targets a known MP6 symbol or shim, and no
  MP7 address range is left.
- In Dolphin (the user tests): first boot with capacity only; then the pilot in Free Play, then from a board Duel
  space; check the result screen and coins. Only user-confirmed results count, recorded in a
  `plans/mp7-minigames/README.md` status table.
