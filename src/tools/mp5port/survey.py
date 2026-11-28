"""Read-only survey of MP5 games, for planning a batch (docs/porting-minigames-mp5.md, "Adding another MP5 game"):

    python -m tools.mp5port.survey            # all of GAMES below; writes build/mp5_survey.json (about 4 minutes)

GAMES is the list of the 24 games the batch ported (key, REL, MP5 table index, sound group, type): replace it with
the games to look at. Run it before writing their `Game` entries and again after changing engine.py (it drops what
the engine already handles, so what it still lists is what is left to do).

Per game: the MP5 table entry, the call match (exact count; every unchecked call with its best MP6 match, a rough
"array-only" class when the masked diff is only Hu3DData addressing or register names, and a few diff lines), the
music calls with their `li r3`, the _CheckFlag ids, the sound players reached, a scan of EVERY MP5 dir (pairs,
lone lis, addis and .rodata/.data words: many words in low dirs are coincidences, check before trusting one),
GwPlayer/GwPlayerConf field accesses, GXCopyTex calls, data addresses with no engine.DataMap, and the sound group's
size. Nothing is written but the JSON. "array-only" is a hint, not a check: verify every call by hand."""
import json
import re
import struct
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from capstone import CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN, Cs

from tools.audio import msm_groups as mg
from tools.lib import minigame_port as port
from tools.lib import mp5
from tools.lib.paths import BUILD, ORIG
from tools.lib.rel import R_PPC_REL24
from tools.mp5port import calls, engine
from tools.mp5port.source import MP5
from tools.mp7port import translate as tr
from tools.scripts.mp7_rel_coverage import Dol, match, mp6_functions, mp7_size, normalize

GAMES = [  # key, rel, MP5 index, group, type
    ("m501", "m501Dll", 0, 0x16, "4P"), ("m503", "m503Dll", 2, 0x18, "4P"), ("m504", "m504Dll", 3, 0x19, "4P"),
    ("m506", "m506Dll", 5, 0x1B, "4P"), ("m507", "m507Dll", 6, 0x1C, "4P"), ("m510", "m510Dll", 9, 0x4C, "4P"),
    ("m511", "m511Dll", 10, 0x57, "4P"), ("m514", "m514Dll", 13, 0x51, "4P"), ("m515", "m515Dll", 14, 0x1F, "4P"),
    ("m563", "m563Dll", 62, 0x41, "4P"), ("m565", "m565Dll", 64, 0x43, "4P"), ("m576", "m576Dll", 75, 0x49, "4P"),
    ("m517", "m517Dll", 16, 0x53, "1v3"), ("m519", "m519Dll", 18, 0x47, "1v3"), ("m568", "m568Dll", 67, 0x24, "1v3"),
    ("m570", "m570Dll", 69, 0x44, "1v3"), ("m574", "m574Dll", 73, 0x4F, "2v2"), ("m433", "m433Dll", 77, 0x0C, "2v2"),
    ("m580", "m580Dll", 79, 0x46, "2v2"), ("m536", "m536Dll", 35, 0x2F, "Battle"), ("m544", "m544Dll", 43, 0x34, "Duel"),
]
OUT = BUILD / "mp5_survey.json"
GWPLAYER, GWCONF = 0x80248DB0, 0x80248D88
GXCOPYTEX = 0x80155D24
ARRAY_RX = re.compile(r"lis r\d+, -0x7fde|addi r\d+, r\d+, -0x2fd0|-0x7358\(r13\)|mulli r\d+, r\d+, 0x134|"
                      r"^add r\d+, r\d+, r\d+$|^addi r\d+, r\d+, 0x[0-9a-f]+$|^lwzx |^lfsx |^stwx |^stfsx |^lhzx |"
                      r"^lhax |^lbzx |^sthx |^stbx ")
md = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
d5 = Dol(mp5.read("sys/main.dol"))
d6 = Dol((ORIG / "sys" / "main.dol").read_bytes())
dol5_bytes = mp5.read("sys/main.dol")
names6 = {}
hdr = BUILD / "include" / "p01_names.h"
if hdr.exists():
    for line in hdr.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"#define (\w+) fn_([0-9A-Fa-f]{8})", line)
        if m:
            names6.setdefault(int(m.group(2), 16), m.group(1))
starts5 = d5.call_targets()
funcs6 = mp6_functions(d6)


def text(w, a):
    m = next(md.disasm(w.to_bytes(4, "big"), a), None)
    return f"{m.mnemonic} {m.op_str}".strip() if m else f".word {w:08x}"


def classify(t, mp6):
    """'array-only' when the masked diff is only Hu3DData addressing (and frame sizes), else a short diff."""
    if mp6 is None:
        return "missing", []
    n5 = mp7_size(d5, starts5, t) // 4
    w5 = d5.words(t, n5)
    w6 = d6.words(mp6, len(funcs6[mp6][1]))
    a, b = normalize(w5), normalize(w6)
    diffs = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        left = [text(w5[k], t + 4 * k) for k in range(i1, i2)]
        right = [text(w6[k], mp6 + 4 * k) for k in range(j1, j2)]
        keep_l = [x for x in left if not ARRAY_RX.search(x) and not re.match(r"(stwu r1|stw r\d+, 0x[0-9a-f]+\(r1\)|"
                                                                              r"lwz r\d+, 0x[0-9a-f]+\(r1\)|addi r(1|11), r1)", x)]
        keep_r = [x for x in right if not ARRAY_RX.search(x) and not re.match(r"(stwu r1|stw r\d+, 0x[0-9a-f]+\(r1\)|"
                                                                               r"lwz r\d+, 0x[0-9a-f]+\(r1\)|addi r(1|11), r1)", x)]
        # register renames only
        if [re.sub(r"r\d+", "r", x) for x in keep_l] == [re.sub(r"r\d+", "r", x) for x in keep_r]:
            continue
        if keep_l or keep_r:
            diffs.append({"mp5": keep_l[:6], "mp6": keep_r[:6]})
    return ("array-only" if not diffs else "differs"), diffs[:5]


def scan_dirs(rel, names):
    counts = {}

    def cnt(d):
        if d not in counts:
            try:
                counts[d] = len(port.source_archive(MP5, names[d])[1])
            except Exception:
                counts[d] = 0
        return counts[d]
    found = defaultdict(list)
    words = tr.section_words(rel, 1)
    for i, w in enumerate(words):
        nxt = words[i + 1] if i + 1 < len(words) else 0
        if w >> 26 == 15 and (w >> 16) & 31 == 0 and 0 < (w & 0xFFFF) < 291:
            d = w & 0xFFFF
            if nxt >> 26 == 14 and (nxt & 0xFFFF) < cnt(d) and (nxt >> 16) & 31 == (w >> 21) & 31:
                found[d].append(("pair", 1, 4 * i, nxt & 0xFFFF))
            else:
                found[d].append(("lis", 1, 4 * i, None))
        elif w >> 26 == 15 and (w >> 16) & 31 != 0:
            if 0 < (w & 0xFFFF) < 291:
                found[w & 0xFFFF].append(("addis", 1, 4 * i, None))
            elif 0 < 0x10000 - (w & 0xFFFF) < 291:
                found[0x10000 - (w & 0xFFFF)].append(("addis-", 1, 4 * i, None))
    for sec in port.DATA_SECTIONS:
        if not tr.has_section(rel, sec):
            continue
        for i, w in enumerate(tr.section_words(rel, sec)):
            d, f = w >> 16, w & 0xFFFF
            if 0 < d < 291 and f < cnt(d):
                found[d].append(("word", sec, 4 * i, f))
    return {names[d]: {"dir": d, "files": cnt(d), "sites": len(s),
                       "kinds": dict(Counter(k for k, *_ in s)),
                       "first": [f"{k} s{sec} +{off:#x}" + (f" f{f}" if f is not None else "") for k, sec, off, f in s[:8]]}
            for d, s in sorted(found.items())}


def field_accesses(rel, base):
    """GwPlayer / GwPlayerConf: the D-form loads/stores through the register holding the base (within 8 words)."""
    words = tr.section_words(rel, 1)
    sites = sorted({off for _, sec, off, kind, addend in tr.module0(rel) if sec == 1 and addend == base})
    out = []
    for off in sites:
        i = off // 4
        w = words[i]
        if w >> 26 != 15:
            continue
        rd = (w >> 21) & 31
        regs = {rd}
        for k in range(i + 1, min(i + 10, len(words))):
            x = words[k]
            op, rt, ra = x >> 26, (x >> 21) & 31, (x >> 16) & 31
            if op == 14 and ra in regs:                      # addi rX, rD, lo
                regs.add(rt)
                continue
            if op == 31 and (x >> 1) & 0x3FF == 266 and (ra in regs or (x >> 11) & 31 in regs):   # add
                regs.add(rt)
                continue
            if 32 <= op <= 55 and ra in regs:
                out.append(f"+{4 * k:#x} {text(x, 0)}")
    return out


def li_before(words, i, reg=3, window=8):
    for k in range(i - 1, max(i - window, 0) - 1, -1):
        w = words[k]
        if w >> 26 == 14 and (w >> 16) & 31 == 0 and (w >> 21) & 31 == reg:
            return 4 * k, w & 0xFFFF if w & 0x8000 == 0 else (w & 0xFFFF) - 0x10000
        if w >> 26 == 18:
            return None
    return None


def main():
    names = port.dirs(MP5)[0]
    msm = MP5.read(MP5.msm)
    maxi = max(struct.unpack_from(">4I", e, 4)[3] for e in mg.banks((ORIG / "files" / "sound" / "MP6_SND.msm").read_bytes()))
    report = {}
    handled = (set(engine.VERIFIED) | set(engine.SOUND_PLAY) | set(engine.SHIMS) | set(engine.STUBS)
               | set(getattr(engine, "RUNTIME", ()))
               | {getattr(engine, "GW_RECORD_SET", None), getattr(engine, "GW_RECORD_GET", None)} - {None})
    all_unmapped = Counter()
    for key, rel_name, index, group, gtype in GAMES:
        rel = MP5.read(f"files/dll/{rel_name}.rel")
        words = tr.section_words(rel, 1)
        e = dol5_bytes[port.dol_at(dol5_bytes, MP5.table + 0x50 * index, 18):][:0x50]
        ovl, mtype, flag = struct.unpack_from(">HBB", e, 0)
        name, dirw = struct.unpack_from(">II", e, 8)
        pics = struct.unpack_from(">3I", e, 0x10)
        movies = struct.unpack_from(">3I", e, 0x1C)
        pages = struct.unpack_from(">5I", e, 0x28)
        targets = sorted({a for _, sec, off, k, a in tr.module0(rel) if k == R_PPC_REL24})
        result, _, _ = match(d6, d5, targets)
        exact = [t for t, (k, _, _) in result.items() if k == "exact"]
        conflicts = [f"{t:#x}: matched {m:#x}, calls.py {calls.EXACT[t]:#x}" for t, (k, m, _) in result.items()
                     if k == "exact" and t in calls.EXACT and calls.EXACT[t] != m and t not in engine.VERIFIED]
        unchecked = []
        for t, (k, m, s) in sorted(result.items()):
            if k == "exact" or t in handled:
                continue
            cls, diffs = classify(t, m)
            unchecked.append({"mp5": f"{t:#010x}", "kind": k, "score": round(s, 2), "mp6": m and f"{m:#010x}",
                              "name": names6.get(m, "?") if m else None, "class": cls, "diffs": diffs,
                              "sites": len(tr.call_sites(rel, t))})
        music = []
        for f in sorted(engine.MUSIC_PLAY):
            for site in tr.call_sites(rel, f):
                lb = li_before(words, site // 4)
                music.append({"player": f"{f:#x}", "call": f"{site:#x}",
                              "li": lb and f"{lb[0]:#x}", "track": lb and f"{lb[1]:#x}"})
        sound_calls = Counter(f"{a:#x}" for _, sec, off, k, a in tr.module0(rel) if k == R_PPC_REL24 and a in engine.SOUND_PLAY)
        mp6_players_direct = [f"{a:#x}" for a in targets if result[a][1] in engine.MP6_SOUND_PLAYERS and a not in engine.SOUND_PLAY]
        flags = []
        for site in tr.call_sites(rel, engine.FLAG_FUNCTIONS[0]):
            i = site // 4
            hi = lo_ = None
            for k in range(i - 1, max(i - 6, 0), -1):
                w = words[k]
                if w >> 26 == 15 and (w >> 16) & 31 == 0 and (w >> 21) & 31 == 3 and hi is None:
                    hi = w & 0xFFFF
                if w >> 26 == 14 and (w >> 21) & 31 == 3 and lo_ is None:
                    lo_ = w & 0xFFFF
            flags.append(f"{site:#x}: " + (f"{(hi or 0) << 16 | (lo_ or 0):#x}" if lo_ is not None else "?"))
        unmapped = Counter()
        base_only_inside = Counter()
        for _, sec, off, k, a in tr.module0(rel):
            if k == R_PPC_REL24:
                continue
            if any(arr.source <= a < arr.source + arr.size for arr in engine.ARRAYS):
                continue
            try:
                tr.map_data(a, engine.DATA, engine.CODE_POINTERS)
            except ValueError as ex:
                (base_only_inside if "inside" in str(ex) else unmapped)[f"{a:#010x}"] += 1
        all_unmapped.update(unmapped)
        try:
            g = mg.group(msm, group)
            grp = {"group_kb": len(g.data) // 1024, "samples_kb": len(g.samples) // 1024,
                   "fits": len(g.samples) <= maxi,
                   "sounds": sum(1 for s in mg.sounds(msm) if struct.unpack_from(">H", s, 0)[0] == group)}
            try:
                mg.renumber(g.data, 0x200, {"macro": 0, "sample": 0, "sfx": 0, "layer": 0})
                grp["renumber"] = "ok"
            except ValueError as ex:
                grp["renumber"] = str(ex)
        except KeyError as ex:
            grp = {"error": str(ex)}
        report[key] = {
            "rel": rel_name, "type": gtype, "mp5_index": index, "entry": {
                "overlay": ovl, "type": mtype, "flag": f"{flag:#x}", "name": f"{name:#x}", "dir": f"{dirw >> 16:#x}",
                "pictures": [f"{p:#x}" for p in pics], "movies": [f"{m:#x}" for m in movies],
                "pages": [f"{p:#x}" for p in pages]},
            "rel_size": len(rel), "text_size": 4 * len(words),
            "calls": {"targets": len(targets), "exact": len(exact), "unchecked": unchecked, "conflicts": conflicts},
            "music": music, "sound_calls": dict(sound_calls), "mp6_players_direct": mp6_players_direct,
            "flags": flags, "dirs": scan_dirs(rel, names),
            "gwplayer": field_accesses(rel, GWPLAYER), "gwconf": field_accesses(rel, GWCONF),
            "gxcopytex": len(tr.call_sites(rel, GXCOPYTEX)),
            "unmapped_data": dict(unmapped), "base_only_inside": dict(base_only_inside), "sound_group": grp,
        }
        u = report[key]["calls"]["unchecked"]
        print(f"{key} {gtype:6} calls {len(exact)}/{len(targets)} unchecked {len(u)} "
              f"(array-only {sum(1 for x in u if x['class'] == 'array-only')}) unmapped {len(unmapped)} "
              f"music {len(music)} flags {len(flags)} gx {report[key]['gxcopytex']}", flush=True)
    report["_all_unmapped"] = dict(all_unmapped.most_common())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
