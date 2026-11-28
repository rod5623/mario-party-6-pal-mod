"""Translate the MP5 games and run the step's checks without writing anything:

    python -m tools.mp5port.dry_run [m505 ...]

Numbers are worked out with MP7's games first (tools.patches.apply_mp7_minigames_patch.MP7), as the step will
when MP5 joins it. Each failure names the next thing to map (docs/porting-minigames.md, section 4, step 5)."""
import sys

from tools.lib import minigame_port as port
from tools.mp5port.source import MP5
from tools.mp7port import translate as tr
from tools.patches.apply_mp7_minigames_patch import MP7


def main(keys):
    sources = [MP7, MP5]
    numbers, _, _, _ = port.resolve_numbers(sources)
    tracks, _ = port.resolve_tracks(sources)
    cm = port.call_map(MP5)
    for game in MP5.games:
        if keys and game.key not in keys:
            continue
        rel = MP5.read(f"files/dll/{game.rel}.rel")
        gm = port.game_call_map(MP5, game, cm)
        port.check_calls(MP5, game, rel, gm)
        out = tr.translate(rel, gm, MP5.engine.DATA, MP5.engine.CODE_POINTERS,
                           port.edits(MP5, game, rel, numbers[MP5], tracks[MP5]), MP5.engine.ARRAYS)
        port.check_targets(MP5, game, out)
        shared = {d for g in MP5.games for d in (*g.shared_dirs, *g.borrowed_dirs)}
        for at, d, f in port.unlisted_dir_pairs(tr.section_words(rel, 1), shared, game.shared_dirs):
            print(f"  WARNING {game.key} .text {at:#x}: `lis {d:#x}; addi {f:#x}` is a data number of a dir other games "
                  "share with MP6 but this game's shared_dirs doesn't list: add it, or it isn't a data number")
        print(f"{game.key}: translates ({len(tr.module0(rel))} engine relocations)")


if __name__ == "__main__":
    main(sys.argv[1:])
