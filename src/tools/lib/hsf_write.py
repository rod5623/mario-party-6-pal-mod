"""Write general static HSF V037 models: many objects, materials, textures and vertex colours.

The layout follows the loader (src/game/hsfload.c) and draw code (src/game/hsfdraw.c):
  - a header of 21 (offset, count) sections, then in-place structures whose pointers are indices;
  - buffer sections (vertex, normal, st, color, face) hold `count` headers (name, count, data offset relative to
    the end of the headers), then the data; each buffer's data starts on a 32-byte boundary, as in MP6's maps;
  - every mesh sees the whole material and attribute lists: a face's `mat & 0xFFF` picks the material, and a
    material's attribute list (symbol-table indices) picks its texture (attribute -> bitmap);
  - materials with vtxMode 5 take their colour from the RGBA8 colour buffer and are unlit (hsfdraw.c
    lightOnF = FALSE), which keeps baked vertex lighting; `pass & 0xF` != 0 marks a material translucent
    (sorted, no z-write); alpha below 1 is always cut out (GXSetAlphaCompare GEQUAL 1);
  - attribute wrapS/wrapT: 1 = repeat, anything else = clamp (there is no mirror mode);
  - no skeleton (cenv 0), so normals are s8 triples;
  - a light is an object of type 8 outside the hierarchy: position, target, type (2 = directional) and colour sit
    where a mesh keeps its links (HSF_LIGHT). Hu3DModelLightInfoSet makes global lights from them, which light
    every lit model on screen (characters, orbs), not only this one;
  - each face ends with its unit normal (3 floats). Drawing doesn't use it, but the view-board camera limit
    divides by it (ResolveScrollCol, 0x80171AD4): zeros there made the camera NaN and the screen black.
The fields that are not understood (the bodies of materials and attributes) come from the template model
tools/assets/mp6dx_soluna_orb.hsf, as in tools.lib.hsf_build. MP6's board maps carry no mapAttr collision
section (players follow the space positions), so none is written.
"""
import math
import struct
from dataclasses import dataclass, field

from tools.lib import mpdata
from tools.lib.hsf_build import SECTIONS, TEMPLATE, Strings

OBJECT_SIZE = 0x144
MATERIAL_SIZE = 0x3C
ATTRIBUTE_SIZE = 0x84
FACE_SIZE = 0x30
BITMAP_SIZE = 0x20

FMT_RGB5A3, FMT_CMPR = 5, 7
NOCULL = 0x2


@dataclass
class Texture:
    name: str
    image: object                  # PIL RGBA image; sides powers of two (repeat needs them), multiples of 8
    repeat_s: bool = True
    repeat_t: bool = True


@dataclass
class Material:
    name: str
    texture: int = None            # index into the texture list, or None
    vertex_colours: bool = True    # vtxMode 5 (unlit, colour buffer); False = vtxMode 1 (lit, material colour)
    colour: tuple = (255, 255, 255)
    translucent: bool = False      # sorted and drawn without z-write (for partial alpha)
    nocull: bool = False


@dataclass
class Mesh:
    positions: list                # (x, y, z)
    colours: list                  # (r, g, b, a)
    uvs: list                      # (s, t); t = 0 is the top row of the texture
    triangles: list                # (material, (p, c, t), (p, c, t), (p, c, t)); counter-clockwise = front


@dataclass
class Node:
    name: str
    parent: int = -1               # index into the node list; exactly one node has no parent
    translate: tuple = (0.0, 0.0, 0.0)
    rotate: tuple = (0.0, 0.0, 0.0)   # degrees
    scale: tuple = (1.0, 1.0, 1.0)
    mesh: Mesh = None
    children: list = field(default_factory=list)


@dataclass
class Light:
    """A directional light shining from `position` toward `target`."""
    name: str
    position: tuple
    target: tuple = (0.0, 0.0, 0.0)
    colour: tuple = (255, 255, 255)


LIGHT_OBJECT, LIGHT_DIRECTIONAL = 8, 2


def _align(buf, to):
    buf += b"\0" * (-len(buf) % to)


def _normal_s8(n):
    length = math.sqrt(sum(c * c for c in n)) or 1.0
    return tuple(max(-127, min(127, round(127 * c / length))) for c in n)


def vertex_normals(mesh):
    """Per-position normals (area-weighted face normals), as s8 triples."""
    acc = [[0.0, 0.0, 0.0] for _ in mesh.positions]
    for _, *corners in mesh.triangles:
        a, b, c = (mesh.positions[k[0]] for k in corners)
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        for k in corners:
            for i in range(3):
                acc[k[0]][i] += n[i]
    return [_normal_s8(n) if any(n) else (0, 127, 0) for n in acc]


def face_normal(a, b, c):
    """The unit normal of a counter-clockwise triangle; (0, 1, 0) for a degenerate one."""
    u = [b[k] - a[k] for k in range(3)]
    v = [c[k] - a[k] for k in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = math.sqrt(sum(x * x for x in n))
    return tuple(x / length for x in n) if length else (0.0, 1.0, 0.0)


def bitmap_data(image):
    """(format, pixSize, data) for an RGBA image: CMPR when alpha is only 0/255, else RGB5A3."""
    alphas = set(image.getchannel("A").tobytes())
    if alphas <= {0, 255}:
        return FMT_CMPR, 4, mpdata.encode_cmpr(image)
    return FMT_RGB5A3, 16, mpdata.encode_rgb5a3(image)


class _File:
    def __init__(self):
        self.out = bytearray(0xB0)
        self.out[0:8] = b"HSFV037\0"
        self.sections = {}

    def section(self, name, count, blob):
        _align(self.out, 4)
        self.sections[name] = (len(self.out), count)
        self.out += blob

    def buffers(self, name, entries, stride_align=32):
        """entries: (name offset, count, data bytes). Headers first, then each data block 32-byte aligned."""
        _align(self.out, 4)
        start = len(self.out)
        self.sections[name] = (start, len(entries))
        data_start = start + 12 * len(entries)
        blob, offsets = bytearray(), []
        for _, _, data in entries:
            pad = -(data_start + len(blob)) % stride_align
            blob += b"\0" * pad
            offsets.append(len(blob))
            blob += data
        for (label, count, _), offset in zip(entries, offsets):
            self.out += struct.pack(">IiI", label, count, offset)
        self.out += blob


def write(nodes, materials, textures, name="model", lights=()):
    """Build an HSF V037 file. nodes[k].children is filled from the parent links."""
    template = TEMPLATE.read_bytes()
    t_off = {n: struct.unpack_from(">II", template, 8 + 8 * i)[0] for i, n in enumerate(SECTIONS)}
    roots = [i for i, n in enumerate(nodes) if n.parent < 0]
    if len(roots) != 1:
        raise ValueError(f"need exactly one root node, found {len(roots)}")
    for node in nodes:
        node.children = []
    for i, node in enumerate(nodes):
        if node.parent >= 0:
            nodes[node.parent].children.append(i)

    strings = Strings()
    symbols = []
    f = _File()
    f.section("scene", 1, template[t_off["scene"]:t_off["scene"] + 0x10])

    # colour buffers come first in the loader's order but any section order works; keep the header order
    meshes = [(i, n) for i, n in enumerate(nodes) if n.mesh]
    mesh_index = {i: k for k, (i, _) in enumerate(meshes)}
    f.buffers("color", [(strings.add(f"{n.name}_col"), len(n.mesh.colours),
                         b"".join(struct.pack(">4B", *c) for c in n.mesh.colours)) for _, n in meshes])

    attr_of = {}
    mat_blob = bytearray()
    for k, m in enumerate(materials):
        body = bytearray(template[t_off["material"]:t_off["material"] + MATERIAL_SIZE])
        struct.pack_into(">I", body, 0, strings.add(m.name))
        struct.pack_into(">H", body, 8, 1 if m.translucent else 0)                 # pass
        body[0x0A] = 5 if m.vertex_colours else 1                                  # vtxMode
        body[0x0B:0x0E] = b"\xff\xff\xff"                                          # litColor
        body[0x0E:0x11] = bytes(m.colour)                                          # color
        body[0x11:0x14] = b"\xff\xff\xff"                                          # shadowColor
        struct.pack_into(">f", body, 0x1C, 0.0)                                    # invAlpha
        struct.pack_into(">I", body, 0x30, NOCULL if m.nocull else 0)
        if m.texture is None:
            struct.pack_into(">II", body, 0x34, 0, 0)
        else:
            attr_of[k] = len(attr_of)
            struct.pack_into(">II", body, 0x34, 1, len(symbols))
            symbols.append(attr_of[k])
        mat_blob += body
    f.section("material", len(materials), mat_blob)

    attr_blob = bytearray()
    for k, attr in sorted(attr_of.items(), key=lambda kv: kv[1]):
        texture = textures[materials[k].texture]
        body = bytearray(template[t_off["attribute"]:t_off["attribute"] + ATTRIBUTE_SIZE])
        struct.pack_into(">I", body, 0, 0xFFFFFFFF)
        struct.pack_into(">II", body, 0x64, int(texture.repeat_s), int(texture.repeat_t))
        struct.pack_into(">I", body, 0x7C, 0)                                       # no mipmap
        struct.pack_into(">i", body, 0x80, materials[k].texture)
        attr_blob += body
    if attr_blob:
        f.section("attribute", len(attr_of), attr_blob)

    f.buffers("vertex", [(strings.add(f"{n.name}_vtx"), len(n.mesh.positions),
                          b"".join(struct.pack(">3f", *p) for p in n.mesh.positions)) for _, n in meshes])
    f.buffers("normal", [(strings.add(f"{n.name}_nrm"), len(n.mesh.positions),
                          b"".join(struct.pack(">3b", *v) for v in vertex_normals(n.mesh))) for _, n in meshes])
    f.buffers("st", [(strings.add(f"{n.name}_st"), len(n.mesh.uvs),
                      b"".join(struct.pack(">2f", *uv) for uv in n.mesh.uvs)) for _, n in meshes])
    face_entries = []
    for _, n in meshes:
        blob = bytearray()
        for material, *corners in n.mesh.triangles:
            blob += struct.pack(">hh", 2, material)
            for p, c, t in corners:
                blob += struct.pack(">4h", p, p, c, t)
            normal = face_normal(*(n.mesh.positions[p] for p, _, _ in corners))
            blob += struct.pack(">4h", 0, 0, 0, 0) + struct.pack(">3f", *normal)
        face_entries.append((strings.add(f"{n.name}_face"), len(n.mesh.triangles), bytes(blob)))
    f.buffers("face", face_entries, stride_align=4)

    obj_blob = bytearray()
    for i, node in enumerate(nodes):
        o = bytearray(OBJECT_SIZE)
        kind = 2 if node.mesh else 0
        struct.pack_into(">IIII", o, 0, strings.add(node.name), kind, 0, 0)
        struct.pack_into(">iII", o, 16, node.parent, len(node.children), len(symbols))
        symbols += node.children
        transform = (*node.translate, *node.rotate, *node.scale)
        struct.pack_into(">9f", o, 28, *transform)
        struct.pack_into(">9f", o, 64, *transform)
        struct.pack_into(">i", o, 256, -1)
        struct.pack_into(">i", o, 272, -1)
        struct.pack_into(">i", o, 296, -1)
        struct.pack_into(">i", o, 312, -1)
        if node.mesh:
            k = mesh_index[i]
            pts = node.mesh.positions or [(0.0, 0.0, 0.0)]
            lo = [min(p[a] for p in pts) for a in range(3)]
            hi = [max(p[a] for p in pts) for a in range(3)]
            struct.pack_into(">6f", o, 100, *lo, *hi)
            struct.pack_into(">5i", o, 260, k, k, k, k, k)          # face, vertex, normal, colour, st
            struct.pack_into(">ii", o, 280, 0, 0 if attr_of else -1)   # material list, attribute list
        obj_blob += o
    for light in lights:
        o = bytearray(OBJECT_SIZE)
        struct.pack_into(">II", o, 0, strings.add(light.name), LIGHT_OBJECT)
        struct.pack_into(">6f4B", o, 16, *light.position, *light.target, LIGHT_DIRECTIONAL, *light.colour)
        obj_blob += o
    f.section("object", len(nodes) + len(lights), obj_blob)

    bitmaps = [bitmap_data(t.image.convert("RGBA")) for t in textures]
    _align(f.out, 4)
    head_start = len(f.out)
    data_base = head_start + BITMAP_SIZE * len(textures)
    blob, offsets = bytearray(), []
    for _, _, data in bitmaps:
        blob += b"\0" * (-(data_base + len(blob)) % 32)
        offsets.append(len(blob))
        blob += data
    headers = bytearray()
    for t, (fmt, pix, _), offset in zip(textures, bitmaps, offsets):
        w, h = t.image.size
        headers += struct.pack(">IIBBhhhIiII", strings.add(t.name), 1, fmt, pix, w, h, 0, 0, -1, 0, offset)
    f.sections["bitmap"] = (head_start, len(textures))
    f.out += headers + blob

    f.section("symbol", len(symbols), struct.pack(f">{len(symbols)}I", *symbols))
    _align(f.out, 4)
    f.sections["string"] = (len(f.out), len(strings.data))
    f.out += strings.data
    _align(f.out, 32)
    end = len(f.out)
    for k, section in enumerate(SECTIONS):
        offset, count = f.sections.get(section, (end, 0))
        struct.pack_into(">II", f.out, 8 + 8 * k, offset, count)
    return bytes(f.out)


# ---------------------------------------------------------------- reading back (checks and previews)

def read(blob):
    """Decode a file written by write() (and the same subset of other HSF files): sections, objects with their
    triangles resolved to (material, [(xyz, rgba or None, st)] * 3), materials and bitmaps. Raises on any index or
    offset that the game's loader would follow out of range."""
    head = {n: struct.unpack_from(">II", blob, 8 + 8 * k) for k, n in enumerate(SECTIONS)}
    size = len(blob)
    for n, (offset, _) in head.items():
        if not 0 <= offset <= size:
            raise ValueError(f"section {n} offset {offset:#x} outside the file")
    s_off, s_len = head["string"]

    def string(ofs):
        if ofs >= s_len:
            raise ValueError(f"string offset {ofs:#x} outside the string table")
        return blob[s_off + ofs:blob.index(b"\0", s_off + ofs)].decode("latin1")

    sym_off, sym_n = head["symbol"]
    symbols = struct.unpack_from(f">{sym_n}I", blob, sym_off) if sym_n else ()

    def buffers(section, stride, fmt):
        offset, count = head[section]
        base = offset + 12 * count
        out = []
        for k in range(count):
            label, n, data = struct.unpack_from(">IiI", blob, offset + 12 * k)
            string(label)
            start = base + data
            if start + n * stride > size:
                raise ValueError(f"{section} buffer {k} runs past the end of the file")
            out.append([struct.unpack_from(fmt, blob, start + stride * j) for j in range(n)] if fmt else start)
        return out

    vertex = buffers("vertex", 12, ">3f")
    normal = buffers("normal", 3, ">3b")
    st = buffers("st", 8, ">2f")
    colour = buffers("color", 4, ">4B")
    face_offset, face_count = head["face"]
    face_starts = buffers("face", FACE_SIZE, None)
    face_counts = [struct.unpack_from(">i", blob, face_offset + 12 * k + 4)[0] for k in range(face_count)]

    m_off, m_n = head["material"]
    a_off, a_n = head["attribute"]
    b_off, b_n = head["bitmap"]
    materials = []
    for k in range(m_n):
        mo = m_off + MATERIAL_SIZE * k
        vtx_mode = blob[mo + 0x0A]
        attr_num, attr_sym = struct.unpack_from(">II", blob, mo + 0x34)
        bitmap = None
        if attr_num:
            attr = symbols[attr_sym]
            if attr >= a_n:
                raise ValueError(f"material {k}: attribute {attr} out of range")
            bitmap = struct.unpack_from(">i", blob, a_off + ATTRIBUTE_SIZE * attr + 0x80)[0]
            wrap = struct.unpack_from(">II", blob, a_off + ATTRIBUTE_SIZE * attr + 0x64)
            if not 0 <= bitmap < b_n:
                raise ValueError(f"material {k}: bitmap {bitmap} out of range")
        else:
            wrap = (0, 0)
        materials.append({"name": string(struct.unpack_from(">I", blob, mo)[0]), "vtx_mode": vtx_mode,
                          "pass": struct.unpack_from(">H", blob, mo + 8)[0], "bitmap": bitmap, "wrap": wrap})
    bitmaps = []
    data_base = b_off + BITMAP_SIZE * b_n
    for k in range(b_n):
        bo = b_off + BITMAP_SIZE * k
        label, _, fmt, pix, w, h = struct.unpack_from(">IIBBhh", blob, bo)
        data = struct.unpack_from(">I", blob, bo + 0x1C)[0]
        start = data_base + data
        length = w * h * (2 if fmt == FMT_RGB5A3 else 1) // (2 if fmt == FMT_CMPR else 1)
        if start % 32 or start + length > size:
            raise ValueError(f"bitmap {k}: data misaligned or past the end")
        bitmaps.append({"name": string(label), "format": fmt, "size": (w, h), "data": blob[start:start + length]})

    o_off, o_n = head["object"]
    objects, root_count = [], 0
    for k in range(o_n):
        oo = o_off + OBJECT_SIZE * k
        label, kind, _, flags = struct.unpack_from(">IIII", blob, oo)
        if kind == LIGHT_OBJECT:
            values = struct.unpack_from(">6f4B", blob, oo + 16)
            objects.append({"name": string(label), "kind": kind, "parent": -1, "children": [],
                            "transform": (0.0,) * 9, "triangles": [],
                            "light": {"position": values[:3], "target": values[3:6], "type": values[6],
                                      "colour": values[7:]}})
            continue
        parent, n_child, child_sym = struct.unpack_from(">iII", blob, oo + 16)
        root_count += parent == -1
        children = [symbols[child_sym + j] for j in range(n_child)]
        if any(c >= o_n for c in children):
            raise ValueError(f"object {k}: child index out of range")
        transform = struct.unpack_from(">9f", blob, oo + 28)
        obj = {"name": string(label), "kind": kind, "parent": parent, "children": children,
               "transform": transform, "triangles": []}
        if kind == 2:
            fi, vi, ni, ci, si = struct.unpack_from(">5i", blob, oo + 260)
            verts, sts = vertex[vi], st[si]
            cols = colour[ci] if ci >= 0 else None
            if not (0 <= fi < face_count and 0 <= ni < len(normal)):
                raise ValueError(f"object {k}: buffer index out of range")
            for j in range(face_counts[fi]):
                fo = face_starts[fi] + FACE_SIZE * j
                ftype, mat = struct.unpack_from(">hh", blob, fo)
                if ftype != 2 or (mat & 0xFFF) >= m_n:
                    raise ValueError(f"object {k} face {j}: type {ftype} / material {mat}")
                corners = []
                for c in range(3):
                    p, nrm, col, t = struct.unpack_from(">4h", blob, fo + 4 + 8 * c)
                    if not (0 <= p < len(verts) and 0 <= nrm < len(normal[ni]) and 0 <= t < len(sts)):
                        raise ValueError(f"object {k} face {j}: index out of range")
                    if cols is not None and not 0 <= col < len(cols):
                        raise ValueError(f"object {k} face {j}: colour index out of range")
                    corners.append((verts[p], cols[col] if cols is not None and col >= 0 else None, sts[t]))
                obj["triangles"].append((mat & 0xFFF, corners))
        objects.append(obj)
    if root_count < 1:
        raise ValueError("no root object")
    return {"head": head, "objects": objects, "materials": materials, "bitmaps": bitmaps}
