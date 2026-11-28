"""Move MgDataTbl out of its fixed spot in the DOL so it can grow.

The table is copied byte-for-byte into DOL section 20 (text slot 4, tools.lib.minigames.TABLES_BASE,
room for MG_MAX_ENTRIES entries), every reference is retargeted, and OSSetArenaLo is clamped so the
heap starts after the new sections. No entries are added here. See plans/minigame-pools/README.md and
plans/mp7-minigames/README.md.

Section 15 (data slot 15 at 0x802F49A0, 0x3400 bytes, the vanilla ArenaLo) is also added here, empty:
it was the table's first home and now only holds the caves other patches put in its tail
(patching-guide.md section 4.2). Section 20 sits above sections 16-19, which later steps add at fixed
addresses; they only ever raise the arena clamp, so this one (to TABLES_END) stays.

Run it after every patch that edits the vanilla table (Dunk Bros) and after every step that runs ninja
(ninja rebuilds main.dol from asm and would drop this patch). A build made before section 20 existed
(the table in section 15) is refused: start from a fresh build (tools/README.md).
It rewrites build/GP6P01/main.dol and writes patched copies of every REL that
references the table into build/GP6P01/files/dll/.
"""
import re
import struct

from tools.lib.paths import BUILD, DOL, ROOT
from tools.lib.dol import dol_offset, encode_branch, replace_bytes
from tools.lib.ppc import ha, lo
from tools.lib.minigames import (
    CAVE_BASE, CAVE_SIZE, ENTRY_SIZE, MG_ROWS, NEW_BASE, OLD_BASE, SECTION_SLOT, TABLES_BASE, TABLES_END,
    TABLES_SIZE, TABLES_SLOT, section,
)


ARENA_FN = 0x800994B0  # OSSetArenaLo: stw r3, __OSArenaLo; blr
ARENA_CAVE = 0x80004D18  # zero padding in the init section, unused by other patches
STW_ARENA = bytes.fromhex("906D84B0")

DOL_ASM = [
    BUILD / "asm" / "auto_03_80005920_text.s",
    BUILD / "asm" / "auto_03_800EF6C8_text.s",
]
REL_SRC = ROOT / "orig" / "GP6P01" / "files" / "dll"
REL_OUT = BUILD / "files" / "dll"

REF_RE = re.compile(
    r"/\* ([0-9A-F]{8}) [0-9A-F]{8}\s+[0-9A-F ]+\*/\s+(lis|addi)\s.*lbl_8022FF44@(ha|l)\b"
)


def table_size(dol):
    base = dol_offset(dol, OLD_BASE)
    count = 0
    while struct.unpack_from(">H", dol, base + count * ENTRY_SIZE)[0] != 0xFFFF:
        count += 1
        if count > 1000:
            raise RuntimeError("MgDataTbl terminator not found")
    return count, (count + 1) * ENTRY_SIZE


def append_section(dol, slot, address, blob):
    """Append `blob` as DOL section `slot` at `address` (32-byte aligned file offset)."""
    while len(dol) % 0x20:
        dol.append(0)
    for base, value in zip((0, 0x48, 0x90), (len(dol), address, len(blob))):
        struct.pack_into(">I", dol, base + 4 * slot, value)
    dol.extend(blob)


def add_sections(dol):
    """Section 15 (empty, for caves) and section 20 (the relocated table, then zeros)."""
    caves, tables = section(dol, SECTION_SLOT), section(dol, TABLES_SLOT)
    if caves[1:] == (CAVE_BASE, CAVE_SIZE) and not any(tables):
        raise SystemExit("This build still has MgDataTbl in DOL section 15 (made before section 20 existed). "
                         "Start from a fresh build: tools/README.md, 'Starting over'.")
    if caves[1:] != (CAVE_BASE, CAVE_SIZE):
        if any(caves):
            raise RuntimeError(f"DOL section slot {SECTION_SLOT} is already in use: {[hex(v) for v in caves]}")
        append_section(dol, SECTION_SLOT, CAVE_BASE, bytes(CAVE_SIZE))
        print(f"Added DOL section 15 (data slot {SECTION_SLOT}): {CAVE_BASE:#010x}-{CAVE_BASE + CAVE_SIZE:#010x}, "
              "empty (caves)")
    if tables[1:] == (TABLES_BASE, TABLES_SIZE):
        print("DOL section 20 already present; table contents left as they are")
        return
    if any(tables):
        raise RuntimeError(f"DOL text slot {TABLES_SLOT} is already in use: {[hex(v) for v in tables]}")
    count, size = table_size(dol)
    if count + 1 > MG_ROWS:
        raise RuntimeError("Table does not fit the new section")
    table = bytes(dol[dol_offset(dol, OLD_BASE):dol_offset(dol, OLD_BASE) + size])
    append_section(dol, TABLES_SLOT, TABLES_BASE, table + bytes(TABLES_SIZE - size))
    print(f"Added DOL section 20 (text slot {TABLES_SLOT}): {TABLES_BASE:#010x}-{TABLES_END:#010x}, "
          f"{count} table entries copied to {NEW_BASE:#010x}")


def retarget_dol_references(dol):
    refs = []
    for path in DOL_ASM:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            match = REF_RE.search(line)
            if match:
                refs.append((int(match.group(1), 16), match.group(2), match.group(3)))
    if not refs:
        raise RuntimeError("No lbl_8022FF44 references found in the asm listings")

    for address, mnemonic, part in refs:
        if (mnemonic, part) not in (("lis", "ha"), ("addi", "l")):
            raise RuntimeError(f"Unexpected reference form at {address:08X}: {mnemonic} @{part}")
        position = dol_offset(dol, address) + 2
        old = ha(OLD_BASE) if part == "ha" else lo(OLD_BASE)
        new = ha(NEW_BASE) if part == "ha" else lo(NEW_BASE)
        replace_bytes(dol, position, struct.pack(">H", old), struct.pack(">H", new), f"table reference at {address:08X}")
    print(f"Retargeted {len(refs)} DOL instruction operands")


def patch_arena_clamp(dol):
    """OSSetArenaLo(x) -> store max(x, TABLES_END)."""
    cave = [
        0x3C000000 | (TABLES_END >> 16),  # lis r0, hi
        0x60000000 | (TABLES_END & 0xFFFF),  # ori r0, r0, lo
        0x7C030040,  # cmplw r3, r0
        0x40800008,  # bge +8
        0x7C030378,  # mr r3, r0
        struct.unpack(">I", STW_ARENA)[0],  # stw r3, __OSArenaLo
        0x4E800020,  # blr
    ]
    cave_bytes = b"".join(struct.pack(">I", word) for word in cave)
    cave_position = dol_offset(dol, ARENA_CAVE)
    current = bytes(dol[cave_position:cave_position + len(cave_bytes)])
    hi, low = struct.unpack_from(">2I", current)
    raised = current[8:] == cave_bytes[8:] and hi >> 16 == 0x3C00 and low >> 16 == 0x6000 \
        and ((hi & 0xFFFF) << 16 | (low & 0xFFFF)) > TABLES_END  # a later, higher section
    if raised:
        print("OSSetArenaLo clamp already raised past this section; left as it is")
    elif current not in (b"\0" * len(cave_bytes), cave_bytes):
        raise RuntimeError("Arena clamp code cave is not free")
    else:
        dol[cave_position:cave_position + len(cave_bytes)] = cave_bytes
    branch = struct.pack(">I", encode_branch(ARENA_FN, ARENA_CAVE))
    replace_bytes(dol, dol_offset(dol, ARENA_FN), STW_ARENA, branch, "OSSetArenaLo")
    if not raised:
        print(f"OSSetArenaLo now clamps ArenaLo to >= {TABLES_END:#010x}")


def patch_rel(data):
    """Retarget module-0 relocations whose addend lies in the old table.

    Returns the number of patched relocations.
    """
    rel_offset, imp_offset, imp_size = struct.unpack_from(">3I", data, 0x24)
    old_end = OLD_BASE + 83 * ENTRY_SIZE
    patched = 0
    for index in range(imp_size // 8):
        module_id, reloc_offset = struct.unpack_from(">II", data, imp_offset + 8 * index)
        if module_id != 0:
            continue
        position = reloc_offset
        while True:
            _, kind, _, addend = struct.unpack_from(">HBBI", data, position)
            if kind == 203:  # R_DOLPHIN_END
                break
            if kind not in (201, 202, 204) and OLD_BASE <= addend < old_end:
                struct.pack_into(">I", data, position + 4, NEW_BASE + (addend - OLD_BASE))
                patched += 1
            position += 8
    return patched


def patch_rels():
    REL_OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for source in sorted(REL_SRC.glob("*.rel")):
        built = REL_OUT / source.name
        data = bytearray((built if built.exists() else source).read_bytes())
        count = patch_rel(data)
        if count:
            built.write_bytes(data)
            total += count
            print(f"  {source.name}: {count} relocations")
    print(f"Patched {total} REL relocations; copy {REL_OUT} over the extracted files\\dll")


def main():
    dol = bytearray(DOL.read_bytes())
    add_sections(dol)
    retarget_dol_references(dol)
    patch_arena_clamp(dol)
    DOL.write_bytes(dol)
    patch_rels()
    print(f"Built DOL: {DOL}")


if __name__ == "__main__":
    main()
