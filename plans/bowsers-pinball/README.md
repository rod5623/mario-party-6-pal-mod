# Bowser's Pinball Machine (board 12): status

**Playable (2026-11-29):** its own scenery, spaces, shops, Star, Friend spaces, events, logo, music, orb list and the
Snag Bag orb. The user confirmed the board, the event animations and the Snag Bag in Dolphin.

Everything else (setup, steps, rules, formats, engine facts, what is confirmed and what is not) is in
[src/docs/bowsers-pinball.md](../../src/docs/bowsers-pinball.md).

## Open items

- **Check in Dolphin:** the list in section 3 of the doc (night Friend/Duel swap, CPU partner and Snag Bag use,
  reactions and the chest lid, dark orbs, a full game, frame rate and memory) and its event checklist.
- **Check in Dolphin:** the CPU orb-throw crash fix (step `orb_path_guard`, 2026-11-29). A CPU throwing a trap orb from
  spaces 2-11 (the loop left of the start) looped the engine's path search forever: "memory free error", "stack
  overlap error", then an invalid read. Confirm a CPU throws its orbs there without a crash.
- **Later (the user's order):** event sounds, then the night tint.
- **Maybe:** extra orb spaces (the user picks them), a better select banner than plain lettering.
- **Unknown:** the space flag bits `0x0040`-`0x0800`; translucent and additive DS materials.
