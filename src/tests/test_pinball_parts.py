"""The Pinball part table (tools.mpds.parts): converting a part writes an HSF that reads back."""
import re

from tools.lib import hsf_write
from tools.lib.paths import ROOT
from tools.mpds import event_art, mdlf, parts


def test_part_table_has_unique_names_and_skips_the_unconverted_entries():
    names = [name for name, _ in parts.PARTS.values()]
    assert len(set(names)) == len(names)
    assert not {16, 20, 22, 23} & set(parts.PARTS)       # camera data, the main board, two nameless stubs


def test_convert_part_round_trips(monkeypatch):
    obj = mdlf.Object("Spring", 2, -1, 0x23, (0.0, 0.0, 0.0), (0, 0, 0), (1.0, 1.0, 1.0),
                      [mdlf.Draw(0, vertices=[((0, 0, 0), (0, 0), (255, 255, 255), None),
                                              ((1, 0, 0), (0, 0), (255, 255, 255), None),
                                              ((0, 0, 1), (0, 0), (255, 255, 255), None)],
                                 triangles=[(0, 1, 2)])])
    model = mdlf.Model((), [mdlf.Material("m0", (255, 255, 255), (0, 0, 0), 0x32, None)], [], [obj], {})
    monkeypatch.setattr(parts.mdlf, "parse", lambda blob: model)
    monkeypatch.setattr(parts.mpds, "hbdf_chunks", lambda data: [("MDLF", b"")])
    blob, report = parts.convert_part({21: b""}, 21)
    assert [o["name"] for o in hsf_write.read(blob)["objects"]] == ["plunger", "Spring"]
    assert report["triangles"] == 1


def test_each_symbol_has_its_own_rows_of_the_drum_strip():
    rows = [parts.drum_row(symbol) for symbol in range(6)]
    assert len(set(rows)) == 6 and sorted(parts.DRUM_BANDS) == list(range(6))
    assert all(0 <= row and row + parts.DRUM_ROWS <= 128 for row in rows)
    assert rows[0] == 107               # the heap is the lowest symbol, paying 10; the DS quad shows it as stored


def triangle(name, parent, translate, material):
    corners = [(p, (0, 0), (255, 255, 255), None) for p in ((0, 0, 0), (1, 0, 0), (0, 0, 1))]
    return mdlf.Object(name, 2, parent, 0, translate, (0, 100, 0), (1.0, 1.0, 2.0),
                       [mdlf.Draw(material, vertices=corners, triangles=[(0, 1, 2)])])


def test_a_piece_keeps_its_objects_around_the_origin_object(monkeypatch):
    """The origin object and its parents lose their DS transforms; other objects and their materials go."""
    root = mdlf.Object("root", 0, -1, 0, (9.0, 0.0, 0.0), (0, 0, 0), (1.0, 1.0, 1.0), [])
    objects = [root, triangle("pivot", 0, (5.0, 6.0, 7.0), 0), triangle("other", 0, (0.0, 0.0, 0.0), 0),
               triangle("child", 1, (1.0, 0.0, 0.0), 1)]
    objects[3].rotate, objects[3].scale = (0, 0, 0), (1.0, 1.0, 1.0)
    materials = [mdlf.Material(f"m{i}", (255, 255, 255), (0, 0, 0), 0x32, None) for i in range(2)]
    monkeypatch.setattr(parts, "_model", lambda entries, entry: mdlf.Model((), materials, [], objects, {}))
    monkeypatch.setitem(parts.PIECES, "test", (1, ("child",), "pivot"))
    model = hsf_write.read(parts.piece({}, "test"))
    assert [o["name"] for o in model["objects"]] == ["test", "child"]
    assert len(model["materials"]) == 1
    xs = sorted(corner[0][0] for _, corners in model["objects"][1]["triangles"] for corner in corners)
    assert (xs[0], xs[-1]) == (0.0, 8.0)        # the child's own offset (8 times 1) is in its node, not the vertices


def test_drawn_event_art_reads_back():
    for blob in (event_art.ring(), event_art.panel(), event_art.hand(), *(event_art.row(n) for n in (1, 2, 3))):
        assert hsf_write.read(blob)["objects"]


def test_star_box_places_match_the_rel():
    source = (ROOT / "src" / "REL" / "w08Dll" / "starzone.c").read_text()
    step, hand = (float(re.search(rf"#define {name} +(-?[0-9.]+)f", source)[1]) for name in ("ROW_STEP", "HAND_X"))
    assert event_art.ROW_Y == (step, 0, -step) and hand == event_art.HAND_X


def test_the_part_table_in_the_rel_matches_its_enum():
    folder = ROOT / "src" / "REL" / "w08Dll"
    names = re.search(r"enum \{(.*?)\bPARTS\b", (folder / "pinball.h").read_text(), re.S)[1]
    names = [n.strip() for n in names.split(",") if n.strip()]
    table = re.search(r"table\[PARTS\] = \{(.*?)\n\};", (folder / "parts.c").read_text(), re.S)[1]
    files = re.findall(r"\{ FILE_(\w+),", table)
    assert len(files) == len(names)
    assert [n.removeprefix("PART_").removesuffix("_1") for n in names] == files
