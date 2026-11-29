"""Build the Pagoda Peak board REL (board 11) from C, outside ninja: python -m tools.pagoda.build_pagoda_rel

Sources: src/REL/w07Dll/*.c. Same toolchain and flags as Close Call (tools/closecall/build_closecall_rel.py):
p01_names.h, mwcceppc GC/1.3.2, mwldeppc GC/2.6, then `dtk rel make` against build/GP6P01/main.elf.
Board RELs are all module 1, like the w07dll.rel it replaces (only one board REL is loaded at a time).

Writes build/GP6P01/pagoda/<module>.rel only (build() takes the source folder, module name and output folder of any
extra board; the defaults are Pagoda Peak's, w07Dll / w07dll). The step pagoda_board installs it as files/dll/w07dll.rel.
Never runs ninja, so it is safe after mgtable_move. If main.elf is missing, run apply_all.py --ninja once.
"""
import shutil
import struct
import subprocess
import sys

from tools.closecall.build_closecall_rel import CC, CFLAGS, DTK, LCF, LD, LDFLAGS, MAIN_ELF
from tools.lib.paths import BUILD, ROOT

SRC_DIR = ROOT / "src" / "REL" / "w07Dll"
WORK = BUILD / "pagoda"
MODULE_NAME = "w07dll"
MODULE_ID = 1


def run(args):
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True)


def build(src_dir=SRC_DIR, module_name=MODULE_NAME, out_dir=WORK, includes=()):
    """`includes`: folders of generated headers, under src/."""
    if not MAIN_ELF.exists():
        raise SystemExit(f"{MAIN_ELF} is missing: run ninja once (python tools/apply_all.py --ninja)")
    run([sys.executable, "-m", "tools.closecall.p01_names"])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_rel = out_dir / f"{module_name}.rel"
    objs = []
    extra = [arg for folder in includes for arg in ("-i", folder.relative_to(ROOT))]
    for src in sorted(src_dir.glob("*.c")):
        obj = out_dir / (src.stem + ".o")
        run([CC, *CFLAGS, "-i", src_dir.relative_to(ROOT), *extra, "-c", src.relative_to(ROOT), "-o", obj.relative_to(ROOT)])
        objs.append(obj)
    if not objs:
        raise SystemExit(f"no sources in {src_dir}")
    lcf = out_dir / "ldscript.lcf"
    lcf.write_text(LCF, encoding="ascii")
    plf = out_dir / f"{module_name}.plf"
    run([LD, *LDFLAGS, "-r1", "-lcf", lcf, "-m", "_prolog", "-o", plf, *objs])
    made = ROOT / f"{module_name}.rel"          # dtk writes next to the working directory
    for stale in (made, out_rel):
        if stale.exists():
            stale.unlink()
    run([DTK, "rel", "make", "-n", "main", "-n", module_name, MAIN_ELF, plf])
    produced = next((p for p in (made, out_rel) if p.exists()), None)
    if produced is None:
        raise SystemExit("dtk did not write the REL")
    data = produced.read_bytes()
    module_id = struct.unpack_from(">I", data, 0)[0]
    if module_id != MODULE_ID:
        raise SystemExit(f"{produced}: module id {module_id}, expected {MODULE_ID}")
    if produced != out_rel:
        shutil.move(produced, out_rel)
    print(f"{out_rel} ({len(data)} bytes, module {module_id})")
    return out_rel


if __name__ == "__main__":
    build()
