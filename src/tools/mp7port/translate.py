"""Rewrite an MP7 minigame REL for MP6: module-0 relocations and checked instruction edits.

Both games use REL version 3 with the same section layout and module id 1, so only two things change:
  * module-0 relocation addends (MP7 DOL addresses): calls through a call map, data through engine.DATA;
  * words the game spec lists (data numbers, flag ids, struct field offsets, music ids), each checked against its
    expected MP7 value.
Anything unmapped raises, so a translated REL never points into MP7's address space.
"""
import struct
from dataclasses import dataclass

from tools.lib.rel import R_DOLPHIN_NOP, R_PPC_REL24, import_blocks, walk_relocs

R_PPC_ADDR32, R_PPC_ADDR16_LO, R_PPC_ADDR16_HI, R_PPC_ADDR16_HA = 1, 4, 5, 6
DATA_KINDS = (R_PPC_ADDR32, R_PPC_ADDR16_LO, R_PPC_ADDR16_HI, R_PPC_ADDR16_HA)


@dataclass(frozen=True)
class Edit:
    section: int        # REL section (1 = .text)
    offset: int         # offset in the section
    old: int            # the MP7 word
    new: int            # the MP6 word
    why: str


def section_offset(rel, section):
    table = struct.unpack_from(">I", rel, 0x10)[0]
    offset = struct.unpack_from(">I", rel, table + 8 * section)[0] & ~1
    if not offset:
        raise ValueError(f"REL section {section} has no file data")
    return offset


def has_section(rel, section):
    """True if REL section `section` exists and has file data (bss has none)."""
    count, table = struct.unpack_from(">II", rel, 0xC)
    return section < count and struct.unpack_from(">I", rel, table + 8 * section)[0] & ~1 != 0


def section_words(rel, section):
    table = struct.unpack_from(">I", rel, 0x10)[0]
    size = struct.unpack_from(">I", rel, table + 8 * section + 4)[0]
    start = section_offset(rel, section)
    return list(struct.unpack_from(f">{size // 4}I", rel, start))


def module0(rel):
    """[(record position, section, offset, kind, addend)] of the module-0 relocations."""
    return [(pos, sec, off, kind, addend) for pos, sec, off, kind, _, addend in walk_relocs(rel, import_blocks(rel)[0])]


def call_sites(rel, target):
    """Text offsets of the calls to MP7 address `target`."""
    return [off for _, sec, off, kind, addend in module0(rel) if kind == R_PPC_REL24 and addend == target and sec == 1]


def addis_sites(rel, high):
    """Text offsets of `addis rD, rA, high`, rA = 0 (`lis`) or a register: MP7 builds a data number as
    `lis rD, dir` or as `addis rD, rFile, dir` (the dir added to a file number held in a register)."""
    return [4 * i for i, w in enumerate(section_words(rel, 1)) if w >> 26 == 15 and w & 0xFFFF == high]


def local_branches(rel, start, end=None):
    """[(text offset, is_call)] of every `b`/`bl`/`bc` in .text to a .text offset in [start, end) (end defaults to
    start + 4). Branches inside the REL are resolved at link time, so they carry no relocation."""
    end = start + 4 if end is None else end
    out = []
    for i, w in enumerate(section_words(rel, 1)):
        if w >> 26 == 18 and not w & 2:
            disp = w & 0x03FFFFFC
            disp -= 0x04000000 if disp & 0x02000000 else 0
        elif w >> 26 == 16 and not w & 2:
            disp = w & 0xFFFC
            disp -= 0x10000 if disp & 0x8000 else 0
        else:
            continue
        if start <= 4 * i + disp < end:
            out.append((4 * i, bool(w & 1)))
    return out


def self_pointers(rel, section, start, end=None):
    """Positions (section, offset) of the REL's own relocations (other than calls) that point into its
    `section` [start, end) (end defaults to start + 1)."""
    end = start + 1 if end is None else end
    blocks = import_blocks(rel)
    module = struct.unpack_from(">I", rel, 0)[0]
    if module not in blocks:
        return []
    return [(sec, off) for _, sec, off, kind, target, addend in walk_relocs(rel, blocks[module])
            if target == section and start <= addend < end and kind != R_PPC_REL24]


def word_at(rel, section, offset):
    return struct.unpack_from(">I", rel, section_offset(rel, section) + offset)[0]


def map_data(addend, data_maps, code_pointers):
    if addend in code_pointers:
        return code_pointers[addend]
    for m in data_maps:
        if m.mp7 <= addend < m.mp7 + m.size:
            if m.base_only and addend != m.mp7:
                raise ValueError(f"{addend:#010x} is inside {m.name} (+{addend - m.mp7:#x}); its layout differs, "
                                 "so only its base can be relocated")
            return m.mp6 + (addend - m.mp7)
    raise ValueError(f"no MP6 data for MP7 address {addend:#010x}")


@dataclass(frozen=True)
class ArrayMap:
    """A source static array that MP6 allocates and keeps a pointer to (MP5's Hu3DData[]): accesses are rewritten
    to load the pointer (array_rewrite)."""
    name: str
    source: int         # the array's address in the source DOL
    size: int
    cell: int           # r13 offset of MP6's pointer to it


# op 31 (X-form) instructions that write their rA field rather than rD (logical ops, shifts, sign extension).
_X_WRITES_RA = {26, 28, 60, 124, 284, 316, 412, 444, 476, 536, 792, 824, 922, 954}
_X_WRITES_NOTHING = {0, 32, 4, 86, 150, 151, 183, 215, 247, 407, 439, 470, 535, 567, 599, 631, 663, 695, 727,
                     759, 918, 982, 983, 1014}      # compares, traps, stores, cache ops


def written_register(w):
    """The GPR an instruction writes (one per instruction is enough here), or None."""
    op, rd, ra = w >> 26, (w >> 21) & 31, (w >> 16) & 31
    if op in (7, 8, 12, 13, 14, 15) or 32 <= op <= 35 or 40 <= op <= 43 or op == 46:
        return rd                       # mulli, subfic, addic(.), addi, addis, integer loads, lmw (first)
    if op in (20, 21, 23, 24, 25, 26, 27, 28, 29):
        return ra                       # rotates, ori/oris, xori/xoris, andi./andis.
    if op == 31:
        xo = (w >> 1) & 0x3FF
        if xo in _X_WRITES_NOTHING:
            return None
        return ra if xo in _X_WRITES_RA else rd
    return None


def _function_start(words, i):
    """Index of the first word of the function holding word i (after the previous blr)."""
    while i > 0 and words[i - 1] != 0x4E800020:
        i -= 1
    return i


def array_rewrite(rel, arrays):
    """(edits, relocation record positions to clear) turning MP5-style static-array accesses into MP6 pointer loads.
    Each `lis rX, array@ha` (an ADDR16_HA relocation) becomes `lwz rX, cell(r13)`; each low half that uses rX (an
    ADDR16_LO relocation on an addi or a load/store) keeps only its offset into the array. Checked: every low half's
    base register was last written (searching back to the function's start) by one of these `lis` for the same
    array, every `lis` has a low half, the offset fits in 16 bits, and no other relocation kind names the array."""
    if not arrays:
        return [], []
    words = section_words(rel, 1)
    his, los = {}, []
    edits, cleared = [], []
    for pos, sec, off, kind, addend in module0(rel):
        m = next((a for a in arrays if a.source <= addend < a.source + a.size), None)
        if m is None:
            continue
        if sec != 1 or kind not in (R_PPC_ADDR16_HA, R_PPC_ADDR16_LO):
            raise ValueError(f"{m.name} {addend:#010x} named by relocation kind {kind} at section {sec} +{off:#x}")
        at = off & ~3
        w = words[at // 4]
        if kind == R_PPC_ADDR16_HA:
            rd = (w >> 21) & 31
            if w >> 26 != 15 or (w >> 16) & 31 != 0 or rd == 0:
                raise ValueError(f"{m.name}: .text {at:#x} ({w:08x}) is not lis rX (X != 0)")
            his[at] = (m, rd)
            edits.append(Edit(1, at, w, 32 << 26 | rd << 21 | 13 << 16 | (m.cell & 0xFFFF), f"{m.name} pointer"))
        else:
            los.append((at, w, m, addend))
        cleared.append(pos)
    used = set()
    for at, w, m, addend in los:
        op, ra = w >> 26, (w >> 16) & 31
        if not (op == 14 or 32 <= op <= 55):
            raise ValueError(f"{m.name}: .text {at:#x} ({w:08x}) low half is not an addi, load or store")
        start = _function_start(words, at // 4)
        for i in range(at // 4 - 1, start - 1, -1):
            if written_register(words[i]) == ra:
                break
        else:
            raise ValueError(f"{m.name}: .text {at:#x}: r{ra} not set in this function")
        source = his.get(4 * i)
        if source is None or source[0] is not m:
            raise ValueError(f"{m.name}: .text {at:#x}: r{ra} last set at {4 * i:#x} ({words[i]:08x}), "
                             f"not by a lis of {m.name}")
        k = addend - m.source
        if k >= 0x8000:
            raise ValueError(f"{m.name}: .text {at:#x}: offset {k:#x} doesn't fit a 16-bit displacement")
        used.add(4 * i)
        edits.append(Edit(1, at, w, (w & 0xFFFF0000) | k, f"{m.name} +{k:#x}"))
    unused = sorted(set(his) - used)
    if unused:
        raise ValueError(f"lis of an array with no low half at .text {', '.join(hex(a) for a in unused)}")
    return edits, cleared


@dataclass(frozen=True)
class RecordMap:
    """A source record array whose stride and layout differ in MP6 (MP5's Hu3D particle records: 0x44 bytes, MP6
    inserted a word at +0x30, so 0x48). The game walks the records itself (particle hooks): see record_rewrite."""
    name: str
    base_field: int     # offset of the array pointer in its owner struct (HU3DPARTICLE +0x48)
    owner_field: int    # offset of the owner pointer in the model (HU3DMODEL +0x120)
    size: int           # source stride
    new_size: int       # MP6 stride
    moved_from: int     # fields at or above this offset (and below size) move by new_size - size


# D-form loads/stores whose base register is updated (lwzu ... stfdu) and lmw/stmw: not allowed on a record pointer.
_UPDATE_FORMS = {33, 35, 37, 39, 41, 43, 45, 46, 47, 49, 51, 53, 55}
_X_ADD, _X_CMP, _X_CMPL, _X_OR = 266, 0, 32, 444
_ARG_REGS = range(3, 11)


def _record_functions(words):
    """(start, end) word ranges of the functions (split at each `stwu r1, -n(r1)` prologue)."""
    starts = [0] + [i for i, w in enumerate(words) if w >> 16 == 0x9421 and i > 0]
    return list(zip(starts, starts[1:] + [len(words)]))


def record_rewrite(rel, record, owner_loads=(), not_strides=()):
    """(edits, listing) for the game code that walks `record` arrays itself.

    Only functions that both load the array pointer (`lwz rD, base_field(rOwner)`) and step through it (`mulli rD,
    rA, size` or `addi rR, rR, size`) are looked at, in one pass from the function's start, tracking:
      * owner registers: loaded from `owner_field` of something (a model), or an argument register (r3-r10) not
        yet written in the function (hooks get the owner as an argument), kept through `mr`;
      * record registers: `lwz rD, base_field(owner)`, `add rD, record, index` (index from the `mulli`), and `mr`;
      * index registers: `mulli rD, rA, size`.
    Edits: each `mulli ..., size` and each `addi rR, rR, size` on a record register gets new_size; each load/store
    off a record register at moved_from..size-1 moves by the difference. Raises on what it can't prove: an update-
    form or indexed access through a record register, an offset outside 0..size-1, an `addi ..., size` on another
    register, or a stride with no record pointer in the function. Calls are allowed (DCStoreRangeNoSync(base,
    count * size) is common; its size comes from the rewritten mulli) and listed for review.
    `owner_loads`: the .text offsets of `lwz rD, field(rA)` that load an owner pointer the game kept in a struct of
    its own (the particle data returned by Hu3DParticleCreate): checked to be word loads, and then like the model's.
    `not_strides`: the .text offsets of `mulli`/`addi` with the record's size that step through some other array of the
    game's (the same stride by chance): left alone."""
    words = section_words(rel, 1)
    shift = record.new_size - record.size
    edits, listing = [], []
    for start, end in _record_functions(words):
        body = words[start:end]
        has_base = any(w >> 26 == 32 and w & 0xFFFF == record.base_field for w in body)
        has_stride = any(((w >> 26 == 7 and w & 0xFFFF == record.size) or
                          (w >> 26 == 14 and w & 0xFFFF == record.size and (w >> 21) & 31 == (w >> 16) & 31))
                         and 4 * (start + n) not in not_strides for n, w in enumerate(body))
        if not has_stride:
            continue
        if not has_base:
            if any(w >> 26 == 7 and w & 0xFFFF == record.size and 4 * (start + n) not in not_strides
                   for n, w in enumerate(body)):
                raise ValueError(f"{record.name}: .text {4 * start:#x}: `mulli {record.size:#x}` in a function that "
                                 "never loads the record array")
            continue                            # an `addi r, r, size` on something else (no record array here)
        owner, rec, idx = set(_ARG_REGS), set(), set()
        for i in range(start, end):
            w = words[i]
            at = 4 * i
            op, rd, ra, rb = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
            imm = w & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            xo = (w >> 1) & 0x3FF
            is_mr = (op == 24 and imm == 0) or (op == 31 and xo == _X_OR and rd == rb)    # mr ra, rs
            # uses
            if 32 <= op <= 55 and ra in rec:
                if op in _UPDATE_FORMS:
                    raise ValueError(f"{record.name}: .text {at:#x} ({w:08x}): update-form access through a record")
                if not 0 <= simm < record.size:
                    raise ValueError(f"{record.name}: .text {at:#x} ({w:08x}): record offset {simm:#x} out of range")
                if simm >= record.moved_from:
                    edits.append(Edit(1, at, w, (w & 0xFFFF0000) | (simm + shift), f"{record.name} +{simm:#x}"))
                    listing.append(f".text {at:#x}: field +{simm:#x} -> +{simm + shift:#x}")
            elif op == 31 and not is_mr and (ra in rec or rb in rec or (xo == _X_OR and rd in rec))                     and xo not in (_X_ADD, _X_CMP, _X_CMPL):
                raise ValueError(f"{record.name}: .text {at:#x} ({w:08x}): record pointer used by an X-form op")
            if op == 18 and w & 1 and rec & set(_ARG_REGS):
                listing.append(f".text {at:#x}: call with a record pointer in r{min(rec & set(_ARG_REGS))} (review)")
            # defs
            target = written_register(w)
            new_rec = new_idx = new_owner = False
            if at in not_strides:
                pass
            elif op == 7 and imm == record.size:
                new_idx = True
                edits.append(Edit(1, at, w, (w & 0xFFFF0000) | record.new_size, f"{record.name} stride (index)"))
                listing.append(f".text {at:#x}: mulli {record.size:#x} -> {record.new_size:#x}")
            elif op == 14 and imm == record.size and rd == ra:
                if ra not in rec:
                    raise ValueError(f"{record.name}: .text {at:#x}: `addi r{ra}, r{ra}, {record.size:#x}` on a "
                                     "register that isn't a record pointer")
                new_rec = True
                edits.append(Edit(1, at, w, (w & 0xFFFF0000) | record.new_size, f"{record.name} stride"))
                listing.append(f".text {at:#x}: addi {record.size:#x} -> {record.new_size:#x}")
            elif op == 32 and simm == record.base_field and ra in owner:
                new_rec = True
            elif op == 32 and (simm == record.owner_field or at in owner_loads):
                new_owner = True
            elif op == 31 and xo == _X_ADD and ((ra in idx and rb in rec) or (rb in idx and ra in rec)):
                new_rec = True
            elif is_mr:
                new_rec, new_owner = rd in rec, rd in owner
                target = ra
            for regs in (owner, rec, idx):
                if target is not None:
                    regs.discard(target)
            if target is not None:
                if new_rec:
                    rec.add(target)
                if new_idx:
                    idx.add(target)
                if new_owner:
                    owner.add(target)
    return edits, listing


@dataclass(frozen=True)
class FieldMap:
    """A source struct reached through a pointer field (MP5's Mg player record: the actor's +0x3C) whose fields MP6
    reordered: see field_rewrite. `fields` lists (source offset, size, MP6 offset) for every field known to map;
    an access anywhere else raises (unknown fields must be checked before a game may use them)."""
    name: str
    pointer_field: int      # `lwz rD, pointer_field(rA)` loads a pointer to the struct
    fields: tuple           # ((source offset, size, MP6 offset), ...)
    creators: tuple         # source functions that make the struct: only games that call one are rewritten (other
                            # structs have a field at pointer_field too)

    def new_offset(self, offset, width):
        for start, size, new in self.fields:
            if start <= offset and offset + width <= start + size:
                return new + offset - start
        return None


_ACCESS_WIDTH = {32: 4, 34: 1, 36: 4, 38: 1, 40: 2, 42: 2, 44: 2, 48: 4, 50: 8, 52: 4, 54: 8}
_VOLATILE = {0, *range(3, 13)}


def field_rewrite(rel, fields, not_pointers=(), pointer_loads=(), arg_functions=()):
    """(edits, listing) moving the game's own accesses to `fields`' struct.

    In one pass per function (split at `stwu r1, -n(r1)`), a register holds a struct pointer after `lwz rD,
    pointer_field(rA)` (rA not r1, r2 or r13, and the load's .text offset not in `not_pointers`: loads of that
    field from other structs), and keeps it through `mr`; any other write and a call (for r0, r3-r12) end it. Each
    D-form load/store through such a register moves to the MP6 offset. Raises on what it can't map: an access outside
    `fields`, an update-form access, or an X-form use (other than mr) of the pointer. A call with the pointer in an
    argument register, and a store of the pointer, are listed for review (MP6's own functions take MP6's layout,
    which is right; a pointer stored and loaded back later isn't tracked).
    `pointer_loads`: .text offsets of loads that also give a struct pointer (a record the game keeps in a table of
    its own: the result of a create call); `arg_functions`: .text offsets of functions (callbacks) that get the
    struct pointer in r3."""
    words = section_words(rel, 1)
    edits, listing = [], []
    skip = set(not_pointers)
    extra, entries = set(pointer_loads), set(arg_functions)
    for start, end in _record_functions(words):
        ptr = set()
        for i in range(start, end):
            w = words[i]
            at = 4 * i
            op, rd, ra, rb = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
            imm = w & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            xo = (w >> 1) & 0x3FF
            is_mr = (op == 24 and imm == 0 and rd != ra) or (op == 31 and xo == _X_OR and rd == rb)
            if at in entries:
                ptr = {3}
            if 32 <= op <= 55 and ra in ptr:
                if op in _UPDATE_FORMS or op not in _ACCESS_WIDTH:
                    raise ValueError(f"{fields.name}: .text {at:#x} ({w:08x}): unsupported access through the pointer")
                new = fields.new_offset(simm, _ACCESS_WIDTH[op])
                if new is None:
                    raise ValueError(f"{fields.name}: .text {at:#x} ({w:08x}): field +{simm:#x} isn't mapped")
                if new != simm:
                    edits.append(Edit(1, at, w, (w & 0xFFFF0000) | new, f"{fields.name} +{simm:#x}"))
                    listing.append(f".text {at:#x}: field +{simm:#x} -> +{new:#x}")
            elif op == 31 and not is_mr and xo not in (_X_CMP, _X_CMPL) \
                    and ({rd, rb} if xo in _X_WRITES_RA else {ra, rb}) & ptr:     # sources: rS/rB or rA/rB
                raise ValueError(f"{fields.name}: .text {at:#x} ({w:08x}): struct pointer used by an X-form op")
            if op == 18 and w & 1 and ptr & set(_ARG_REGS):
                listing.append(f".text {at:#x}: call with the pointer in r{min(ptr & set(_ARG_REGS))} (review)")
            target = written_register(w)
            is_ptr = (op == 32 and simm == fields.pointer_field and ra not in (1, 2, 13) and at not in skip)                 or (op == 32 and at in extra)
            copied = is_mr and rd in ptr            # mr: rS is the source in both forms
            if op in (36, 37) and rd in ptr:
                listing.append(f".text {at:#x}: stores the pointer (review: loads of it back aren't tracked)")
            if op == 18 and w & 1:
                ptr -= _VOLATILE
            if target is not None:
                ptr.discard(target)
                if is_ptr or copied:
                    ptr.add(target)
    return edits, listing


def relocate(rel, call_map, data_maps, code_pointers):
    """Re-point every module-0 relocation in place. Returns {kind: count}."""
    counts = {}
    missing = []
    for pos, _, off, kind, addend in module0(rel):
        if kind == R_DOLPHIN_NOP:
            continue
        if kind == R_PPC_REL24:
            new = call_map.get(addend)
            if new is None:
                missing.append(f"call {addend:#010x} at .text {off:#x}")
                continue
        elif kind in DATA_KINDS:
            try:
                new = map_data(addend, data_maps, code_pointers)
            except ValueError as e:
                missing.append(f"{e} (at {off:#x})")
                continue
        else:
            raise ValueError(f"unexpected module-0 relocation kind {kind} at {off:#x}")
        struct.pack_into(">I", rel, pos + 4, new)
        counts[kind] = counts.get(kind, 0) + 1
    if missing:
        raise ValueError("unmapped MP7 targets:\n  " + "\n  ".join(missing))
    return counts


def apply_edits(rel, edits):
    for e in edits:
        at = section_offset(rel, e.section) + e.offset
        current = struct.unpack_from(">I", rel, at)[0]
        if current != e.old:
            raise ValueError(f"section {e.section} +{e.offset:#x} ({e.why}): expected {e.old:08x}, found {current:08x}")
        struct.pack_into(">I", rel, at, e.new)


def translate(mp7_rel, call_map, data_maps, code_pointers, edits, arrays=()):
    """The MP6 REL (bytes) for a source REL. Edits are applied before the relocations are re-pointed; then the
    accesses to `arrays` (ArrayMap) are rewritten and their relocation records turned into R_DOLPHIN_NOP (the
    loader only advances past them)."""
    rel = bytearray(mp7_rel)
    apply_edits(rel, edits)
    array_edits, cleared = array_rewrite(rel, arrays)
    apply_edits(rel, array_edits)
    for pos in cleared:
        rel[pos + 2] = R_DOLPHIN_NOP
    relocate(rel, call_map, data_maps, code_pointers)
    return bytes(rel)
