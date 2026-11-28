"""Write tools/mp5port/calls.py: the exact MP5 -> MP6 call matches of the given MP5 RELs.

    python -m tools.mp5port.make_calls m505Dll [m542dll ...]

The MP5 twin of tools.mp7port.make_calls (shared write_calls): every other target must be in engine.VERIFIED,
engine.SOUND_PLAY, engine.RUNTIME or the shims."""
import sys

from tools.lib import mp5
from tools.lib.paths import ROOT
from tools.mp7port.make_calls import write_calls

OUT = ROOT / "tools" / "mp5port" / "calls.py"


def main(names):
    from tools.mp5port import engine
    try:
        from tools.mp5port import calls
    except ImportError:             # the first run
        class calls:                # noqa: N801
            EXACT = {}
    write_calls(mp5.read, calls, engine, OUT, "MP5", names)


if __name__ == "__main__":
    main(sys.argv[1:] or ["m505Dll"])
