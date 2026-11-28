# Mario Party 5 minigames in MP6: status

**Done (2026-11-28): 24 of 24 games are built, deployed and played in Dolphin by the user.** The step is
`mp7_minigames` (`src/tools/patches/apply_mp7_minigames_patch.py`, tools in `src/tools/mp5port/`).

Everything worth keeping from the planning and the session notes is in the docs:

| Need | Read |
|---|---|
| The 24 games (entries, overlays, dirs, groups, what each needed), MP5 source facts, struct mappings, shims, the sound bank swap, the bug catalogue, procedures, tools, capacity, unverified details | [src/docs/porting-minigames-mp5.md](../../src/docs/porting-minigames-mp5.md) |
| The general method for porting a source game's minigames into MP6 | [src/docs/porting-minigames.md](../../src/docs/porting-minigames.md) |
| Sound groups, the msm bank limit and the swap | [src/docs/audio.md](../../src/docs/audio.md) |
| The MP7 batch (16 games) audit | [plans/mp7-minigames/README.md](../mp7-minigames/README.md) |

## User decisions

- Sound: a bank-swap hook (one shared msm bank re-pointed per overlay).
- Beach Volleyball and Ice Hockey: 2v2 in the normal pool, rare flag dropped.
- Sprites match MP5: MP6's `HuSprCreate` attribute bit 8 (texture filter) is cleared by a shim.
- Beach Volleyball's score to win is 7 (MP5's default is 15).
- Bill Blasters is a 4P game (MP5: Battle): the winner is whoever has the most points, no ranks (a result shim; to test in
  Dolphin: banner, +10 for the winner, ties, nobody scoring = draw, Free Play).
- Snow Ride (MP7) starts its record at 35:00.

## Open items (not blocking)

- Check by eye/ear: Toadette's stand-in motions, MP5 voice ids `0x1F6+n`, m506's score unit spacing.
- A full party on a board with only MP5 games in the pool (the MP7 batch's party test is also pending).
- The root cause of m505's opaque sprite copies (fixed by a colour key).
- Renaming the step `mp7_minigames` to `ported_minigames` (it installs both sources).
- Local only, never committed: `FIFO-MP5-BUG-MINIGAMES/` (Dolphin FIFO recordings and a RAM dump of the m504 bug) and
  `root-backup/` (backups of every deploy). Delete them when no longer wanted.
