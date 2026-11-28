"""Copy MusyX sound groups from one GSND/MSM archive into another (Mario Party 7's MP7_SND.msm into MP6_SND.msm).

Layout (both games): a 0x60-byte header, then chunks named by (offset, size) pairs at 0x10 + 8 * i:
  0 info (word 0's low byte = the bank count, word 1 = the sound count), 1 aux settings, 2 the bank table
  (0x20 per bank: u16 MusyX group id, u8 flag, u8 0, group data offset/size, sample data offset/size; the game's
  group number, MSM_GRP_*, is the index), 3 unused, 4 the sound table (16 per game sound id: u16 MusyX group id,
  u16 MusyX sfx id, volume, pan, ...), 5 group data, 6 sample data. Offsets in the bank table are relative to
  chunks 5 and 6.
Group data: four offsets (pool, project, sample directory, end) from the group's start, then:
  * pool: offsets (from the pool) of macros, tables, keymaps and layers; macros {u32 size, u16 id, u16 0, 8-byte
    commands (opcode = word 0's low byte; 0x10 starts the sample in word 0's middle bytes)}, ended by size
    0xFFFFFFFF; layers {u32 size, u16 0x8000 | id, u16 0, u32 count, 12-byte entries starting with a macro id},
    ended the same way (a layer plays several macros at once);
  * project: group entries {u32 next (from the project start), u16 MusyX group id, u16 type (1 = sfx), offsets of
    the macro, sample, table, keymap and layer id lists and the sfx page}: id lists are u16s, 0x8000 | first,
    last for a range, 0xFFFF at the end; the sfx page is u16 count, u16 0, then {u16 sfx, u16 object, 6 bytes}
    (the object is a macro, or 0x8000 | a layer);
  * sample directory: 0x20 per sample {u16 id, ...}, 0xFFFF at the end, then each sample's ADPCM info.
MusyX knows macros, samples and sfx by global ids, so a copied group is renumbered (renumber()) above every id
the target archive uses; the macro and sample lists keep their ranges because ids move by a constant.
"""
import struct
from dataclasses import dataclass

INFO, BANKS, SOUNDS, GROUP_DATA, SAMPLE_DATA = 0, 2, 4, 5, 6
# The msm library keeps group numbers and the bank count in signed bytes (its loaded-group slots, the base-group
# loader's range check, the scans over all banks): a group number or count above 127 breaks it (MP6 panicked at boot
# in DVDRead with 131 banks).
MAX_BANKS = 127
CHUNKS = 7
BANK_SIZE, SOUND_SIZE = 0x20, 0x10
START_SAMPLE = 0x10
# Macro opcodes seen in copied groups that name no macro, table or other id (0x0E panning, 0x15 surround panning,
# 0x17 random note, ...). Seen in MP5's groups and checked against MP6's own use (small values that don't follow a
# group's id ranges): 0x14 fade-in (time), 0x19 set note (key, detune), 0x31 set age count (always 0), 0x33 pitch
# wheel range, 0x38 (791 uses in MP6, all `00000038 00107ac0`, a fixed setting).
# Anything else stops the copy until it is checked (MusyX has opcodes that use a table).
SAFE_OPCODES = {0x00, 0x07, 0x0E, 0x0F, 0x10, 0x11, 0x14, 0x15, 0x17, 0x18, 0x19, 0x31, 0x33, 0x38, 0x59}
# Opcodes whose word 0 starts with a macro id: 0x06 goto, 0x28 trap event (both jump to a step of a macro).
MACRO_OPCODES = {0x06, 0x28}


def chunks(msm):
    return [struct.unpack_from(">II", msm, 0x10 + 8 * i) for i in range(CHUNKS)]


def chunk(msm, i):
    off, size = chunks(msm)[i]
    return msm[off:off + size]


def banks(msm):
    data = chunk(msm, BANKS)
    return [data[i:i + BANK_SIZE] for i in range(0, len(data), BANK_SIZE)]


def sounds(msm):
    data = chunk(msm, SOUNDS)
    return [data[i:i + SOUND_SIZE] for i in range(0, len(data), SOUND_SIZE)]


@dataclass
class Group:
    musyx_id: int
    flag: int
    data: bytes         # group data (pool, project, sample directory)
    samples: bytes      # sample data
    swapped: bool = False   # stored without a bank row: its entry is copied into a shared bank at run time


def group(msm, musyx_id):
    """The group with MusyX id `musyx_id`."""
    goff, soff = chunks(msm)[GROUP_DATA][0], chunks(msm)[SAMPLE_DATA][0]
    for entry in banks(msm):
        gid, flag = struct.unpack_from(">HB", entry, 0)
        if gid == musyx_id:
            g, gsize, s, ssize = struct.unpack_from(">4I", entry, 4)
            return Group(gid, flag, msm[goff + g:goff + g + gsize], msm[soff + s:soff + s + ssize])
    raise KeyError(f"no MusyX group {musyx_id:#x}")


def id_list(data, pos):
    """[(position, first, last)] of a project id list (single ids have first == last, position of the u16)."""
    out = []
    while True:
        v = struct.unpack_from(">H", data, pos)[0]
        if v == 0xFFFF:
            return out
        if v & 0x8000:
            out.append((pos, v & 0x7FFF, struct.unpack_from(">H", data, pos + 2)[0]))
            pos += 4
        else:
            out.append((pos, v, v))
            pos += 2


def _offsets(data):
    pool, proj, sdir, end = struct.unpack_from(">4I", data, 0)
    return pool, proj, sdir, end


def _macros(data):
    """[(position, id, [command positions])]."""
    pool, proj, _, _ = _offsets(data)
    pos = pool + struct.unpack_from(">I", data, pool)[0]
    out = []
    while pos < proj:
        size, mid = struct.unpack_from(">IH", data, pos)
        if size == 0xFFFFFFFF:
            return out
        out.append((pos, mid, list(range(pos + 8, pos + size, 8))))
        pos += size
    raise ValueError("pool without an end marker")


def _layers(data):
    """[(position, id, [entry positions])] of the pool's layers (none when the pool has no layer offset)."""
    pool = _offsets(data)[0]
    at = struct.unpack_from(">I", data, pool + 12)[0]
    out = []
    if not at:
        return out
    pos = pool + at
    while True:
        size = struct.unpack_from(">I", data, pos)[0]
        if size == 0xFFFFFFFF:
            return out
        lid, count = struct.unpack_from(">H2xI", data, pos + 4)
        out.append((pos, lid & 0x7FFF, [pos + 12 + 12 * i for i in range(count)]))
        pos += size


def _projects(data):
    """[(position, type)] of the project's group entries."""
    _, proj, sdir, _ = _offsets(data)
    out, pos = [], proj
    while pos < sdir:
        nxt, _, typ = struct.unpack_from(">IHH", data, pos)
        if nxt == 0xFFFFFFFF:
            break
        out.append((pos, typ))
        if nxt == 0:
            break
        pos = proj + nxt
    return out


def _sample_entries(data):
    _, _, sdir, end = _offsets(data)
    out, pos = [], sdir
    while pos + 0x20 <= end and struct.unpack_from(">H", data, pos)[0] != 0xFFFF:
        out.append(pos)
        pos += 0x20
    return out


def ids(data):
    """{"macro", "sample", "sfx", "layer"}: the ids a group's data uses."""
    out = {"macro": set(), "sample": set(), "sfx": set(), "layer": set()}
    for _, mid, _ in _macros(data):
        out["macro"].add(mid)
    for _, lid, _ in _layers(data):
        out["layer"].add(lid)
    for pos in _sample_entries(data):
        out["sample"].add(struct.unpack_from(">H", data, pos)[0])
    _, proj, _, _ = _offsets(data)
    for pos, typ in _projects(data):
        if typ == 1:
            page = proj + struct.unpack_from(">I", data, pos + 0x1C)[0]
            for i in range(struct.unpack_from(">H", data, page)[0]):
                out["sfx"].add(struct.unpack_from(">H", data, page + 4 + 10 * i)[0])
    return out


def max_ids(msm):
    """{"group", "macro", "sample", "sfx", "layer"}: the highest id of each kind in the archive."""
    out = {"group": 0, "macro": 0, "sample": 0, "sfx": 0, "layer": 0}
    goff = chunks(msm)[GROUP_DATA][0]
    for entry in banks(msm):
        gid = struct.unpack_from(">H", entry, 0)[0]
        g, gsize = struct.unpack_from(">II", entry, 4)
        out["group"] = max(out["group"], gid)
        if gsize:
            for kind, values in ids(msm[goff + g:goff + g + gsize]).items():
                out[kind] = max([out[kind], *values])
    return out


def renumber(data, group_id, shift):
    """A copy of group data with its MusyX group id set and every macro, sample, sfx and layer id moved by
    shift[kind] (references included). Raises on a macro opcode not in SAFE_OPCODES and on a group with tables or
    keymaps (they would need renumbering too)."""
    out = bytearray(data)

    def move(pos, kind):
        struct.pack_into(">H", out, pos, struct.unpack_from(">H", out, pos)[0] + shift[kind])
    for pos, _, commands in _macros(data):
        move(pos + 4, "macro")
        for c in commands:
            w0 = struct.unpack_from(">I", data, c)[0]
            if w0 & 0xFF in MACRO_OPCODES:
                move(c, "macro")
            elif w0 & 0xFF not in SAFE_OPCODES:
                raise ValueError(f"macro opcode {w0 & 0xFF:#x} at group data {c:#x} isn't checked")
            elif w0 & 0xFF == START_SAMPLE:
                move(c + 1, "sample")
    pool, proj, _, _ = _offsets(data)
    if any(struct.unpack_from(">2I", data, pool + 4)):
        raise ValueError("the group has tables or keymaps")
    for pos, _, entries in _layers(data):
        struct.pack_into(">H", out, pos + 4, 0x8000 | (struct.unpack_from(">H", data, pos + 4)[0] & 0x7FFF)
                         + shift["layer"])
        for e in entries:
            move(e, "macro")
    for pos, typ in _projects(data):
        struct.pack_into(">H", out, pos + 4, group_id)
        macros, samples, tables, keymaps, layers, page = struct.unpack_from(">6I", data, pos + 8)
        for at in (tables, keymaps):
            if id_list(data, proj + at):
                raise ValueError("the project lists tables or keymaps")
        for at, kind in ((macros, "macro"), (samples, "sample"), (layers, "layer")):
            for p, first, last in id_list(data, proj + at):
                if first == last and not struct.unpack_from(">H", data, p)[0] & 0x8000:
                    move(p, kind)
                else:
                    struct.pack_into(">HH", out, p, 0x8000 | (first + shift[kind]), last + shift[kind])
        if typ == 1:
            page = proj + page
            for i in range(struct.unpack_from(">H", data, page)[0]):
                move(page + 4 + 10 * i, "sfx")
                obj = struct.unpack_from(">H", data, page + 6 + 10 * i)[0]
                move(page + 6 + 10 * i, "layer" if obj & 0x8000 else "macro")
    for pos in _sample_entries(data):
        move(pos, "sample")
    return bytes(out)


def _pad(data, align=0x20):
    return data + bytes(-len(data) % align)


def with_groups(msm, groups, new_sounds, reuse=()):
    """A copy of `msm` with `groups` ([Group], already renumbered) added: their data and samples appended to the
    group and sample data, their bank entries written over the banks in `reuse` (ones nothing loads) and then
    appended to the bank table. A swapped group (Group.swapped) gets no bank row: its data is stored, and the
    caller copies its entry over a real bank's row before the group loads. `new_sounds` (16-byte entries) are
    appended to the sound table. Returns (archive, [bank number of each group, None for a swapped one], first new
    sound id, [each group's 0x20-byte bank entry]). Padding entries (group 0xFFFF, which msmSePlay refuses) keep
    the sound table a multiple of 0x20 bytes; the info chunk's bank and sound counts follow. Raises past MAX_BANKS,
    and when a swapped group needs more sample or group data than the largest bank (the msm library sizes its load
    buffers from the bank table at boot)."""
    parts = [bytes(c) for c in (chunk(msm, i) for i in range(CHUNKS))]
    first_sound = len(sounds(msm))
    group_data, sample_data = bytearray(parts[GROUP_DATA]), bytearray(parts[SAMPLE_DATA])
    bank_table = bytearray(parts[BANKS])
    numbers, entries = [], []
    reused = list(reuse)
    for g in groups:
        group_data = bytearray(_pad(bytes(group_data)))
        sample_data = bytearray(_pad(bytes(sample_data)))
        entry = struct.pack(">HBB4I", g.musyx_id, g.flag, 0, len(group_data), len(g.data), len(sample_data),
                            len(g.samples)).ljust(BANK_SIZE, b"\0")
        entries.append(entry)
        if g.swapped:
            numbers.append(None)
        elif reused:
            numbers.append(reused.pop(0))
            bank_table[BANK_SIZE * numbers[-1]:BANK_SIZE * (numbers[-1] + 1)] = entry
        else:
            numbers.append(len(bank_table) // BANK_SIZE)
            bank_table += entry
        group_data += g.data
        sample_data += g.samples
    rows = [struct.unpack_from(">4I", bank_table, i) for i in range(4, len(bank_table), BANK_SIZE)]
    for g in groups:
        if g.swapped and (len(g.data) > max(r[1] for r in rows) or len(g.samples) > max(r[3] for r in rows)):
            raise ValueError(f"swapped group {g.musyx_id:#x} is larger than the biggest bank")
    sound_table = bytearray(parts[SOUNDS]) + b"".join(new_sounds)
    while len(sound_table) % 0x20:
        sound_table += b"\xff\xff" + bytes(SOUND_SIZE - 2)
    info = bytearray(parts[INFO])
    if len(bank_table) // BANK_SIZE > MAX_BANKS:
        raise ValueError(f"{len(bank_table) // BANK_SIZE} banks: the msm library handles {MAX_BANKS}")
    info[3] = len(bank_table) // BANK_SIZE
    struct.pack_into(">I", info, 4, len(sound_table) // SOUND_SIZE)
    parts[INFO], parts[BANKS], parts[SOUNDS] = bytes(info), bytes(bank_table), bytes(sound_table)
    parts[GROUP_DATA], parts[SAMPLE_DATA] = bytes(group_data), bytes(sample_data)

    order = sorted(range(CHUNKS), key=lambda i: chunks(msm)[i][0] if chunks(msm)[i][1] else 1 << 40)
    header = bytearray(msm[:0x60])
    body = bytearray()
    for i in order:
        if not chunks(msm)[i][1]:
            struct.pack_into(">II", header, 0x10 + 8 * i, 0, 0)
            continue
        start = 0x60 + len(body)
        struct.pack_into(">II", header, 0x10 + 8 * i, start, len(parts[i]))
        body += _pad(parts[i])
    out = header + body
    struct.pack_into(">I", out, 8, len(out))
    return bytes(out), numbers, first_sound, entries


def without_additions(msm, reference):
    """`msm` cut back to `reference`'s bank, sound, group data and sample data sizes (what with_groups appended
    is dropped), with the reference's bank table (reused banks restored) and info counts. The kept parts must have
    the reference's sizes chunk by chunk."""
    ref = chunks(reference)
    parts = []
    for i in range(CHUNKS):
        data = chunk(msm, i)
        if len(data) < ref[i][1]:
            raise ValueError(f"chunk {i} is smaller than the reference's")
        parts.append(data[:ref[i][1]])
    parts[BANKS] = chunk(reference, BANKS)
    info = bytearray(parts[INFO])
    info[3] = ref[BANKS][1] // BANK_SIZE
    struct.pack_into(">I", info, 4, ref[SOUNDS][1] // SOUND_SIZE)
    parts[INFO] = bytes(info)
    out = bytearray(msm[:0x60])
    for i in range(CHUNKS):
        struct.pack_into(">II", out, 0x10 + 8 * i, *ref[i])
    for i in sorted(range(CHUNKS), key=lambda i: ref[i][0]):
        if ref[i][1]:
            out[len(out):] = bytes(ref[i][0] - len(out))
            out += parts[i]
    struct.pack_into(">I", out, 8, len(out))
    return bytes(out)
