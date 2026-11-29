"""Bowser's Pinball Machine's space table (bmap_05 entry 3) as an MP6 space (masu) table, file 0 of a board archive.

The DS table (tools.lib.mpds.parse_spaces) is in the same frame as the converted model (board_hsf.SCALE = 8), so
positions are multiplied by SCALE and nothing else. The MP6 record is 46 bytes plus 2 per link (see
tools/scripts/masu_dump.py): 3 x f32 position, 3 x f32 (rotation, zero), 3 x f32 scale (one), u16 type (+36),
u32 flags (+38), u16 kind (+42), u16 link count, links as u16. MPDS node indices are 0-based and so are the file's
links, so a node's MP6 id is its index + 1 and the links copy across unchanged.

Node type -> MP6 (type, kind):
  blue 0x11 -> kind 1          Star spot 0x17 -> kind 1 plus the STAR_SPOT flag and its spot number
  red 0x12 -> kind 2           green 0x14 -> kind 3 (the "?" event space)
  Friend/Duel 0x16 -> kind 5 (Duel; the board REL makes it Friend by day)
  hex 0x15 -> kind 8 (orb)     shop 0x19 -> kind 9, plus an off-path type-0x20 node linked last (see below)
  start 0x18 -> type 0x8000, kind 0
  junction 0x20 and path 0x10 -> kind 0 (invisible, no step; the DS doesn't count them either: 52 spaces)

Two of the DS's blue spaces are changed (CHANGED, the user's choice): node 30 is a Miracle space (kind 4), and node 36
a DK/Bowser space (kind 6) flagged BOWSER_ONLY, which is Bowser by day too (apply_pinball_friend_patch.py's hooks).

Flags: the Friend/Duel spaces get FRIEND. MPDS's own bits 0x0040-0x0800 are kept as they are (event groups, still undecoded; docs/bowsers-pinball.md),
and its Star-spot number (bits 12-14, which doesn't cover spot 0) is replaced by STAR_SPOT | spot << STAR_SHIFT.

Shops: MP6 puts a shop's keeper on a dead-end type-0x20 node that the shop space links to last (Pagoda Peak's
spaces 16/80 and 70/88 are the same pair; mbev_ShopExInit). MPDS has no such node, so one is added per shop,
SHOP_OFFSET units from the shop space, on whichever side of the path has more room.

Walking only: nothing links to path nodes 61 and 63 or to the Bowser Zone ramp 53-57 (the plunger and cannon put
players there); the board REL has to do that.
"""
import math
import struct

from tools.lib import mpds
from tools.mpds import board_hsf

SCALE = board_hsf.SCALE
TYPE_START, TYPE_SHOP_NODE = 0x8000, 0x20
KIND_BLUE, KIND_RED, KIND_HAPPENING, KIND_DUEL, KIND_ORB, KIND_SHOP = 1, 2, 3, 5, 8, 9
KINDS = {0x11: KIND_BLUE, 0x17: KIND_BLUE, 0x12: KIND_RED, 0x14: KIND_HAPPENING, 0x16: KIND_DUEL,
         0x15: KIND_ORB, 0x19: KIND_SHOP}        # every other node type is invisible (kind 0)
NODE_START, NODE_SHOP, NODE_STAR_SPOT = 0x18, 0x19, 0x17
SPACES = 64
START = 0                                        # MPDS index (MP6 id 1)
STAR_SPOTS = (10, 25, 28, 31, 38, 50)            # spot number = position in this tuple
STAR_SPOT, STAR_SHIFT, STAR_MASK = 0x10000, 20, 0x700000
NODE_FRIEND, FRIEND = 0x16, 0x1000000           # the REL makes these Friend by day, Duel by night
BOWSER_ONLY = 0x2000000                         # a DK/Bowser space that is Bowser day and night
KIND_MIRACLE, KIND_DK_BOWSER = 4, 6
CHANGED = {30: (KIND_MIRACLE, 0), 36: (KIND_DK_BOWSER, BOWSER_ONLY)}     # MPDS node -> (kind, flag)
NODE_BLUE = 0x11
MPDS_FLAGS_KEPT = 0x0FFF                         # 0x1000-0x7000 held the DS spot number
SHOP_OFFSET = 40                                 # DS units from the shop space to the keeper's node


def star_spot(flags):
    """The Star-spot number (0-5) in an MP6 space's flags, or None when the space isn't a spot."""
    return (flags & STAR_MASK) >> STAR_SHIFT if flags & STAR_SPOT else None


def _shop_node(space, nodes):
    """Where the keeper stands: SHOP_OFFSET from the shop space, on the open side of the path through it."""
    # the path's direction at the space: from the nodes before it to the nodes after it
    before = [n for n in nodes if space.index in n.links]
    after = [nodes[i] for i in space.links]
    dx = sum(n.x for n in after) / len(after) - sum(n.x for n in before) / len(before)
    dz = sum(n.z for n in after) / len(after) - sum(n.z for n in before) / len(before)
    length = math.hypot(dx, dz) or 1.0
    normal = (-dz / length, dx / length)
    best = None
    for side in (1, -1):
        x = space.x + side * normal[0] * SHOP_OFFSET
        z = space.z + side * normal[1] * SHOP_OFFSET
        room = min(math.hypot(n.x - x, n.z - z) for n in nodes if n is not space)
        if best is None or room > best[0]:
            best = (room, x, z)
    return best[1], space.y, best[2]


def convert(nodes):
    """The MP6 records for the MPDS nodes (mpds.parse_spaces), as dicts: pos, type, flags, kind, links (0-based).
    Shop nodes are appended after the 64 DS nodes, so ids 1-64 are MPDS node index + 1."""
    check_mpds(nodes)
    out = []
    for n in nodes:
        flags = n.flags & MPDS_FLAGS_KEPT
        if n.type == NODE_STAR_SPOT:
            flags |= STAR_SPOT | STAR_SPOTS.index(n.index) << STAR_SHIFT
        if n.type == NODE_FRIEND:
            flags |= FRIEND
        kind, extra = CHANGED.get(n.index, (KINDS.get(n.type, 0), 0))
        out.append({"pos": (n.x * SCALE, n.y * SCALE, n.z * SCALE),
                    "type": TYPE_START if n.type == NODE_START else 0,
                    "flags": flags | extra, "kind": kind, "links": list(n.links)})
    for n in nodes:
        if n.type == NODE_SHOP:
            x, y, z = _shop_node(n, nodes)
            out[n.index]["links"].append(len(out))
            out.append({"pos": (x * SCALE, y * SCALE, z * SCALE), "type": TYPE_SHOP_NODE, "flags": 0,
                        "kind": 0, "links": []})
    return out


def check_mpds(nodes):
    """Raise unless the table is the Pinball Machine layout this module was written against."""
    problems = []
    if len(nodes) != SPACES:
        problems.append(f"{len(nodes)} nodes, expected {SPACES}")
    else:
        starts = [n.index for n in nodes if n.type == NODE_START]
        if starts != [START]:
            problems.append(f"start nodes {starts}, expected [{START}]")
        spots = tuple(n.index for n in nodes if n.type == NODE_STAR_SPOT)
        if spots != STAR_SPOTS:
            problems.append(f"Star spots {spots}, expected {STAR_SPOTS}")
        changed = [i for i in CHANGED if nodes[i].type != NODE_BLUE]
        if changed:
            problems.append(f"nodes {changed} are not blue spaces")
        if [n.index for n in nodes] != list(range(SPACES)):
            problems.append("node indices are not 0..63 in order")
        if any(link >= SPACES for n in nodes for link in n.links):
            problems.append("a link leaves the table")
    if problems:
        raise RuntimeError("bmap_05 entry 3: " + "; ".join(problems))


def build(records):
    """The MP6 space table bytes (the format in the docstring)."""
    out = bytearray(struct.pack(">I", len(records)))
    for r in records:
        out += struct.pack(">9f", *r["pos"], 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)
        out += struct.pack(">HIHH", r["type"], r["flags"], r["kind"], len(r["links"]))
        out += struct.pack(f">{len(r['links'])}H", *r["links"])
    return bytes(out)


def parse(blob):
    """Read an MP6 table back: the same dicts as convert (rotation and scale are not kept)."""
    count = struct.unpack_from(">I", blob, 0)[0]
    pos, out = 4, []
    for _ in range(count):
        position = struct.unpack_from(">3f", blob, pos)
        kind_type, flags, kind, n = struct.unpack_from(">HIHH", blob, pos + 36)
        out.append({"pos": position, "type": kind_type, "flags": flags, "kind": kind,
                    "links": list(struct.unpack_from(f">{n}H", blob, pos + 46))})
        pos += 46 + 2 * n
    if pos != len(blob):
        raise ValueError(f"space table is {len(blob)} bytes, records end at {pos}")
    return out


def check_converted(records):
    """What the engine needs: one start, and every walkable space reachable from it with a way on."""
    starts = [i for i, r in enumerate(records) if r["type"] & TYPE_START]
    assert starts == [START], starts
    seen, todo = set(), [START]
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        onward = [link for link in records[i]["links"] if not records[link]["type"] & TYPE_SHOP_NODE]
        assert onward, f"space {i + 1} is a dead end"
        todo += onward
    # the main loop must be reachable as a whole; only the zone and the cannon/plunger landings are not
    return seen


def pinball_spaces():
    """The converted table (bytes) and its records, from the user's MPDS ROM."""
    entries = mpds.read_archive("data/bmap_05_LZ.bin")
    records = convert(mpds.parse_spaces(entries[3]))
    check_converted(records)
    return build(records), records
