"""Testing aid: Koopa's Tycoon Town has the final five turns' coins on every space from turn 1.

Sets a word in DOL section 22 that the board's REL reads (src/REL/w09Dll/coins.c, koopa.h KOOPA_COINS_TEST).

    python -m tools.patches.test_aids.apply_koopa_coins_patch        # on
    python -m tools.patches.test_aids.apply_koopa_coins_patch --off  # off

Run after apply_koopa_hooks_patch.py, which adds the section. Edits build/GP6P01/main.dol only.
"""
import struct
import sys

from tools.lib.dol import dol_offset
from tools.lib.paths import DOL
from tools.patches import apply_koopa_hooks_patch as hooks

WORD = 0x80303A90                       # past apply_koopa_hooks_patch's hook words and caves


def main():
    off = "--off" in sys.argv[1:]
    dol = bytearray(DOL.read_bytes())
    if struct.unpack_from(">I", dol, 0x48 + 4 * hooks.SECTION)[0] != hooks.CODE_BASE:
        raise SystemExit("DOL section 22 is missing: run apply_koopa_hooks_patch.py first")
    at = dol_offset(dol, WORD)
    if bytes(dol[at:at + 4]) not in (bytes(4), struct.pack(">I", 1)):
        raise SystemExit(f"{WORD:#010x} holds unexpected bytes")
    struct.pack_into(">I", dol, at, 0 if off else 1)
    DOL.write_bytes(dol)
    print(f"Koopa's Tycoon Town coins from turn 1: {'off' if off else 'on'}")


if __name__ == "__main__":
    main()
