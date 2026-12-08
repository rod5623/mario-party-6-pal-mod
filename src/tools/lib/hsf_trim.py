"""Take what an HSF V037 model does not need out of it, to save model memory: trim() and merge().

trim(blob, keep) makes every mesh object whose bounding box lies wholly outside `keep` (xmin, xmax, zmin, zmax, world
units) a null object, which only places its children, and drops the vertex, normal, st, colour and face data no
remaining mesh uses. Buffer headers stay, with a count of 0, so no index changes. The game's loader finds triangle
strip data straight after the last face buffer's records (src/game/hsfload.c FaceLoad), so face buffers are packed in
header order and the strip data follows them.

merge(blob) stores each distinct texture coordinate and vertex colour of a buffer once, drops those no face uses
and renumbers the faces, so the model draws the same.
"""
import math
import struct

from tools.lib.hsf_build import SECTIONS

OBJECT_SIZE = 0x144
NULL_OBJECT, MESH_OBJECT, REPLICA_OBJECT = 0, 2, 1
# REPLICA is wrong: the engine's field is 0x64, so instanced meshes go unprotected. Known and left for now
# (docs/koopas-tycoon-town.md section 14).
PARENT, TRANSFORM, REPLICA = 0x10, 0x1C, 0x100
BUFFER_FIELDS = 0x104                       # face, vertex, normal, colour, st: indices into those sections
DATA_POINTERS = 0x134                       # vtxtop, normtop: file offsets
FIELD = {"face": 0, "vertex": 1, "normal": 2, "color": 3, "st": 4}
FACE_SIZE = 0x30
TRIANGLE, QUAD, STRIP = 2, 3, 4             # face types
CORNERS, STRIP_LENGTH = 4, 28               # in a face record: its corners; a strip's corner count, then its first
CORNER_SIZE = 8                             # four s16: vertex, normal, colour, st
MERGED = {"color": (2, 4), "st": (3, 8)}    # section: (its place in a corner, bytes per value)
HEADER = 12                                 # name, count, data offset


def _head(blob):
    return {name: struct.unpack_from(">II", blob, 8 + 8 * k) for k, name in enumerate(SECTIONS)}


def _apply(transform, point):
    tx, ty, tz, rx, ry, rz, sx, sy, sz = transform
    x, y, z = point[0] * sx, point[1] * sy, point[2] * sz
    for axis, angle in enumerate((rx, ry, rz)):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        if axis == 0:
            y, z = c * y - s * z, s * y + c * z
        elif axis == 1:
            x, z = c * x + s * z, -s * x + c * z
        else:
            x, y = c * x - s * y, s * x + c * y
    return x + tx, y + ty, z + tz


def _field(blob, head, k, name):
    return struct.unpack_from(">i", blob, head["object"][0] + OBJECT_SIZE * k + BUFFER_FIELDS + 4 * FIELD[name])[0]


def _kind(blob, head, k):
    return struct.unpack_from(">I", blob, head["object"][0] + OBJECT_SIZE * k + 4)[0]


def world_box(blob, k):
    """(xmin, xmax, zmin, zmax) of mesh object k's vertices through its parents' transforms, or None."""
    head = _head(blob)
    vertex = _field(blob, head, k, "vertex")
    offset, count = head["vertex"]
    if not 0 <= vertex < count:
        return None
    _, points, data = struct.unpack_from(">IiI", blob, offset + HEADER * vertex)
    start = offset + HEADER * count + data
    positions = [struct.unpack_from(">3f", blob, start + 12 * j) for j in range(points)]
    while k >= 0 and positions:
        record = head["object"][0] + OBJECT_SIZE * k
        transform = struct.unpack_from(">9f", blob, record + TRANSFORM)
        positions = [_apply(transform, p) for p in positions]
        k = struct.unpack_from(">i", blob, record + PARENT)[0]
    if not positions:
        return None
    xs, _, zs = zip(*positions)
    return min(xs), max(xs), min(zs), max(zs)


def far_meshes(blob, keep):
    """The mesh objects wholly outside `keep`, but those a replica object draws again."""
    head = _head(blob)
    offset, count = head["object"]
    replicated = {struct.unpack_from(">i", blob, offset + OBJECT_SIZE * k + REPLICA)[0]
                  for k in range(count) if _kind(blob, head, k) == REPLICA_OBJECT}
    xmin, xmax, zmin, zmax = keep
    far = []
    for k in range(count):
        if _kind(blob, head, k) != MESH_OBJECT or k in replicated:
            continue
        box = world_box(blob, k)
        if box and (box[1] < xmin or box[0] > xmax or box[3] < zmin or box[2] > zmax):
            far.append(k)
    return far


def _section_end(head, start, size):
    return min((off for off, count in head.values() if count and off > start), default=size)


def _pack(blob, head, name, drop):
    """(new bytes of a buffer section, {old data offset in the file: new offset from the section's start})."""
    offset, count = head[name]
    end = _section_end(head, offset, len(blob))
    base = offset + HEADER * count
    entries = [list(struct.unpack_from(">IiI", blob, offset + HEADER * k)) for k in range(count)]
    if name == "face":
        strip_start = base + entries[-1][2] + FACE_SIZE * entries[-1][1]
        lengths = {k: FACE_SIZE * e[1] for k, e in enumerate(entries)}
        if any(base + e[2] + lengths[k] > strip_start for k, e in enumerate(entries)):
            raise ValueError("the last face buffer is not the last in the file: strip data cannot be located")
    else:
        starts = sorted({base + e[2] for e in entries}) + [end]
        lengths = {k: starts[starts.index(base + e[2]) + 1] - (base + e[2]) for k, e in enumerate(entries)}

    body, placed, moved = bytearray(), {}, {}
    for k, entry in enumerate(entries):
        old = base + entry[2]
        if k in drop:
            entry[1], entry[2] = 0, len(body)
            continue
        if old not in placed or name == "face":
            if name != "face":
                body += b"\0" * (-len(body) % 4)
            placed[old] = len(body)
            body += blob[old:old + lengths[k]]
        entry[2] = placed[old]
        moved[old] = HEADER * count + placed[old]
    if name == "face":
        body += blob[strip_start:end]
    headers = b"".join(struct.pack(">IiI", *entry) for entry in entries)
    return headers + bytes(body), moved


def trim(blob, keep):
    """`blob` without its meshes outside `keep`. A model with none comes back unchanged."""
    head = _head(blob)
    far = set(far_meshes(blob, keep))
    if not far:
        return bytes(blob)
    out = bytearray(blob)
    meshes = [k for k in range(head["object"][1]) if _kind(blob, head, k) == MESH_OBJECT]
    for k in far:
        struct.pack_into(">I", out, head["object"][0] + OBJECT_SIZE * k + 4, NULL_OBJECT)
    for name in FIELD:
        if not head[name][1]:
            continue
        used = {_field(blob, head, k, name) for k in meshes if k not in far}
        drop = {_field(blob, head, k, name) for k in far} - used
        out = _replace(out, name, drop, [k for k in meshes if k not in far])
    return bytes(out)


def _replace(blob, name, drop, meshes):
    """`blob` with section `name` packed without the buffers `drop`; later sections move up."""
    region, moved = _pack(blob, _head(blob), name, drop)
    return _splice(blob, name, region, moved, meshes)


def _splice(blob, name, region, moved, meshes):
    """`blob` with `region` as its section `name`. moved: as _pack returns it."""
    head = _head(blob)
    offset = head[name][0]
    end = _section_end(head, offset, len(blob))
    region += b"\0" * ((end - offset - len(region)) % 32)       # later sections keep their alignment
    delta = len(region) - (end - offset)
    out = bytearray(blob[:offset]) + region + blob[end:]
    for k, section in enumerate(SECTIONS):
        off, count = head[section]
        struct.pack_into(">II", out, 8 + 8 * k, off + delta if off >= end else off, count)
    object_offset = head["object"][0] + (delta if head["object"][0] >= end else 0)
    for k in meshes:
        for slot in range(2):
            at = object_offset + OBJECT_SIZE * k + DATA_POINTERS + 4 * slot
            pointer = struct.unpack_from(">I", out, at)[0]
            if pointer == 0xFFFFFFFF or pointer < offset:
                continue
            if pointer >= end:
                struct.pack_into(">I", out, at, pointer + delta)
            elif pointer in moved:
                struct.pack_into(">I", out, at, offset + moved[pointer])
            else:
                raise ValueError(f"object {k} points into {name} data at {pointer:#x}, not a buffer's start")
    return out


def _corners(blob, head, face_buffer):
    """The file offset of every corner of a face buffer, those of its strips included."""
    offset, count = head["face"]
    base = offset + HEADER * count
    entries = [struct.unpack_from(">IiI", blob, offset + HEADER * k) for k in range(count)]
    strips = base + entries[-1][2] + FACE_SIZE * entries[-1][1]
    _, faces, data = entries[face_buffer]
    for j in range(faces):
        record = base + data + FACE_SIZE * j
        kind = struct.unpack_from(">H", blob, record)[0] & 7
        for c in range({TRIANGLE: 3, QUAD: 4, STRIP: 3}.get(kind, 0)):
            yield record + CORNERS + CORNER_SIZE * c
        if kind == STRIP:
            length, first = struct.unpack_from(">II", blob, record + STRIP_LENGTH)
            for c in range(length):
                yield strips + CORNER_SIZE * (first + c)


def _merge_section(blob, name):
    head = _head(blob)
    offset, count = head[name]
    if not count:
        return blob
    slot, size = MERGED[name]
    base = offset + HEADER * count
    meshes = [k for k in range(head["object"][1]) if _kind(blob, head, k) == MESH_OBJECT]
    owner = {}                                  # file offset of a corner's index: the buffer it indexes
    for k in meshes:
        buffer, faces = _field(blob, head, k, name), _field(blob, head, k, "face")
        if buffer < 0 or faces < 0:
            continue
        for at in _corners(blob, head, faces):
            if owner.setdefault(at + 2 * slot, buffer) != buffer:
                raise ValueError(f"object {k} shares faces with a mesh that has another {name} buffer")

    out = bytearray(blob)
    headers, body = bytearray(), bytearray()
    for b in range(count):
        label, values, data = struct.unpack_from(">IiI", blob, offset + HEADER * b)
        new, start = {}, len(body)              # value: its new index
        for at in sorted(at for at, buffer in owner.items() if buffer == b):
            index = struct.unpack_from(">h", blob, at)[0]
            if index < 0:
                continue
            if index >= values:
                raise ValueError(f"{name} buffer {b} has {values} values, a face uses number {index}")
            value = bytes(blob[base + data + size * index:base + data + size * (index + 1)])
            if value not in new:
                new[value] = len(new)
                body += value
            struct.pack_into(">h", out, at, new[value])
        headers += struct.pack(">IiI", label, len(new), start)
    region = bytes(headers + body)
    if len(region) >= _section_end(head, offset, len(blob)) - offset:
        return blob
    return _splice(out, name, region, {}, meshes)


def merge(blob):
    """`blob` with each buffer's repeated texture coordinates and vertex colours stored once."""
    for name in MERGED:
        blob = _merge_section(blob, name)
    return bytes(blob)
