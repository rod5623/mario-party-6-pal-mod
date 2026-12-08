"""Koopa's Tycoon Town's space table: MP8 data/w05.bin file 63, made ready for MP6's engine.

MP8 uses MP6's 46-byte space record (tools.pagoda.spaces parses and builds it), at MP6's spacing, so positions,
types, links and colour codes copy across. Converted here:
  * flags are MP8's event bits and are kept (hotel pass points 1-5, front spaces n << 17, secret hotels, crosswalks,
    one bit pattern per green space). The DOL only tests space flags against a mask its caller gives, and the other
    boards' flag hooks are off outside their own RELs;
  * colour 4 (MP8's Lucky, which MP6 would run as a Miracle space) becomes a "?" space flagged LUCKY;
  * colour 8 (spaces 2 and 22) stays: it is MP6's orb space code, and most likely MP8's free Candy spot (the user's
    choice, 2026-11-29);
  * each shop's keeper node moves away from its shop space and up, to MP6's spacing: MP8 has it 241-292 units out
    and level, MP6's boards 330-675 out and 0-136 higher, and MP6's shop model reached over the shop arrow;
  * the two secret streets (MP8's second table, file 64) are appended as spaces 100-118 (add_streets). The Lucky
    drives put a player down on 117 or 118, one step before a street's first blue space, and from there they walk back
    onto the main route.
There is no Star space: the user's rule is Stars from the hotels only, as in MP8.
"""
import math
import struct

from tools.lib import mp8, mpdata
from tools.pagoda import spaces as sp

ARCHIVE = "files/data/w05.bin"
SPACES_FILE = 63
SPACES = 99
STREETS_FILE, STREET_RECORDS = 64, 19
STREET_NODES = 17                   # records 1-17 are the two streets, 18 and 19 their entry nodes
STREET_ENDS = {9: 98, 17: 99}       # the right street's last node and the left one's: to these main-table nodes
START = 26
SHOPS = (40, 92)                    # each links last to its keeper's type-0x20 node
KIND_BLUE, KIND_RED, KIND_HAPPENING, KIND_DK_BOWSER, KIND_ORB, KIND_SHOP = 1, 2, 3, 6, 8, 9
# where coins stand in the final five turns: not on the orb and shop spaces
COIN_KINDS = (KIND_BLUE, KIND_RED, KIND_HAPPENING, KIND_DK_BOWSER)
MP8_LUCKY = 4
LUCKY = 0x80000000                  # flag of a Lucky space (no MP8 flag uses the bit); koopa.h MASU_LUCKY
COLOURS = {MP8_LUCKY: KIND_HAPPENING}
KEEPER_DISTANCE, KEEPER_RISE = 420.0, 20.0     # on the ground plane, and above the shop space

# (x, z) of the two secret hotels (MP8 w05dll data+0x3F44; board.c hotelPos), which stand far outside the spaces
SECRET_HOTELS = ((-6180.0, -3800.0), (6510.0, 2100.0))
VIEW_CELL = 800.0                   # grid cell of the view-board area: fewer triangles than 500 on this wider area


def view_positions(spaces):
    """What the view-board area must reach: every space, and the secret hotels."""
    return positions(spaces) + [(x, 0.0, z) for x, z in SECRET_HOTELS]


def keeper_head(shop_head, keeper_head):
    """The keeper's record head at least KEEPER_DISTANCE from the shop space, in the same direction."""
    sx, sy, sz = struct.unpack_from(">3f", shop_head, 0)
    kx, _, kz = struct.unpack_from(">3f", keeper_head, 0)
    distance = math.hypot(kx - sx, kz - sz)
    scale = max(1.0, KEEPER_DISTANCE / distance) if distance else 1.0
    moved = struct.pack(">3f", sx + (kx - sx) * scale, sy + KEEPER_RISE, sz + (kz - sz) * scale)
    return moved + keeper_head[12:]


def convert(spaces):
    """MP6's records from MP8's (parsed by tools.pagoda.spaces.parse), checked."""
    check_source(spaces)
    out = []
    for s in spaces:
        flags = s["flags"] | (LUCKY if s["colour"] == MP8_LUCKY else 0)
        s = dict(s, links=list(s["links"]), flags=flags, colour=COLOURS.get(s["colour"], s["colour"]))
        out.append(s)
    check_converted(out)
    for shop in SHOPS:
        keeper = out[out[shop - 1]["links"][-1] - 1]
        keeper["head"] = keeper_head(out[shop - 1]["head"], keeper["head"])
    return out


def check_source(spaces):
    """Raise unless the table is the Tycoon Town layout this module was written against."""
    problems = []
    if len(spaces) != SPACES:
        problems.append(f"{len(spaces)} spaces, expected {SPACES}")
    else:
        starts = [i for i, s in enumerate(spaces, 1) if s["type"] & sp.TYPE_START]
        if starts != [START]:
            problems.append(f"start spaces {starts}, expected [{START}]")
        used = [i for i, s in enumerate(spaces, 1) if s["flags"] & LUCKY]
        if used:
            problems.append(f"spaces {used} already use the Lucky flag")
    if problems:
        raise RuntimeError("MP8 w05.bin file 63: " + "; ".join(problems))


def check_converted(spaces):
    """What the engine needs: every space reachable from the start has a way on, and each shop's last link is its
    keeper's off-path node."""
    by_id = dict(enumerate(spaces, 1))

    def walkable(i):
        return not by_id[i]["type"] & (sp.TYPE_SIDE | sp.TYPE_SHOP)
    seen, todo = set(), [START]
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        onward = [link for link in by_id[i]["links"] if walkable(link)]
        if not onward:
            raise RuntimeError(f"space {i} is a dead end")
        todo += onward
    for shop in SHOPS:
        s = by_id[shop]
        if s["colour"] != KIND_SHOP or not by_id[s["links"][-1]]["type"] & sp.TYPE_SHOP:
            raise RuntimeError(f"space {shop} is not a shop linking last to a keeper node")


def positions(spaces):
    return [struct.unpack_from(">3f", s["head"], 0) for s in spaces]


def add_streets(spaces, streets):
    """The converted table with the secret streets of MP8's second table appended, so record n is space SPACES + n.
    Each street's last node, which has no link there, leads to its node of the main table, and so back to the walking
    route. Records 18 and 19 are the entry nodes MP8's Lucky code looks up (colour 0): nothing links to them, and each
    leads to its street's first blue space."""
    if len(streets) != STREET_RECORDS:
        raise RuntimeError(f"MP8 w05.bin file {STREETS_FILE}: {len(streets)} records, expected {STREET_RECORDS}")
    ends = [n for n, s in enumerate(streets[:STREET_NODES], 1) if not s["links"]]
    if ends != sorted(STREET_ENDS):
        raise RuntimeError(f"MP8 w05.bin file {STREETS_FILE}: dead ends {ends}, expected {sorted(STREET_ENDS)}")
    out = list(spaces)
    for n, s in enumerate(streets, 1):
        links = [STREET_ENDS[n]] if n in STREET_ENDS else [SPACES + link for link in s["links"]]
        out.append(dict(s, links=links))
    return out


def mp8_spaces():
    """The converted table's records, from the user's MP8 extract."""
    data, offsets = mpdata.read_archive(mp8.path(ARCHIVE))
    main, streets = (sp.parse(mpdata.read_file(data, offsets, n)) for n in (SPACES_FILE, STREETS_FILE))
    return add_streets(convert(main), streets)


def coin_spaces(records):
    """Ids of the spaces that get coins (coins.c). Those after SPACES are the secret streets' blue spaces, which
    have theirs from the start."""
    return [i for i, s in enumerate(records, 1) if s["colour"] in COIN_KINDS]


def coin_header(ids):
    return ("/* Generated by apply_koopa_archive_patch.py: do not edit */\n"
            f"#define COIN_SPACES {len(ids)}\n"
            f"#define MAIN_SPACES {SPACES}\n"
            "static const s16 coinSpace[COIN_SPACES] = {\n    " + ", ".join(map(str, ids)) + "\n};\n")
