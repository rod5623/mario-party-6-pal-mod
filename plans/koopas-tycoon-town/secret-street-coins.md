# Coins on the secret streets (board 13): built 2026-11-30, confirmed in Dolphin

Built as `src/REL/w09Dll/coins.c`, with the Lucky drop point moved beside the first blue space. What was built, the
engine calls and the saved bytes: [the board doc](../../src/docs/koopas-tycoon-town.md), "The secret streets' coins".
The test list: [README.md](README.md).

## What the user wants

- Each blue space on the two secret streets starts with 3 coins over it.
- The first player who runs by gets them, 3 coins a space, and they disappear as that player passes.
- Once taken they stay gone for the rest of the game.
- The taxi puts the player **beside** the first blue space, not on it. Their next roll goes past it.
- Collecting does not stop the walk. A roll that ends on a space with coins gets both them and the blue space's coins.
- CPUs need nothing: only a Lucky ride leads there.

## Not read or not done

- MP8's coin code (`w05dll` `.text 0x1F464`, keyed on the secret hotel flags, may be a refill or a payment).
- MP8's twinkles over the coins.
