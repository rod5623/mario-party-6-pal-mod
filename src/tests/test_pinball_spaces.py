"""The Pinball Machine space table conversion (tools.mpds.spaces), on a synthetic 64-node table."""
import pytest

from tools.lib.mpds import Space
from tools.mpds import spaces


def table():
    """64 nodes on a line along z: start, blue, then the types and Star spots the converter looks at."""
    nodes = []
    for i in range(spaces.SPACES):
        nodes.append(Space(i, 0, 0x11, 0, 1, -60 * i, [i + 1] if i < spaces.SPACES - 1 else [1]))
    nodes[0].type = spaces.NODE_START
    for i in spaces.STAR_SPOTS:
        nodes[i].type = spaces.NODE_STAR_SPOT
    nodes[8].type = spaces.NODE_SHOP
    nodes[35].type = spaces.NODE_SHOP
    nodes[17].type, nodes[12].type, nodes[7].type = 0x15, 0x14, 0x16
    nodes[3].type, nodes[15].type = 0x20, 0x10
    nodes[4].type = 0x12
    return nodes


def test_positions_scale_and_ids_follow_the_node_index():
    records = spaces.convert(table())
    assert records[5]["pos"] == (0.0, 8.0, -60 * 5 * 8.0)
    assert records[5]["links"] == [6]
    assert records[63]["links"] == [1]


def test_kinds_and_types():
    records = spaces.convert(table())
    assert records[0]["type"] == spaces.TYPE_START and records[0]["kind"] == 0
    assert [records[i]["kind"] for i in (1, 4, 12, 7, 17, 8)] == [1, 2, 3, 5, 8, 9]
    assert records[3]["kind"] == 0 and records[15]["kind"] == 0      # junction and path node: invisible


def test_the_miracle_and_bowser_spaces():
    records = spaces.convert(table())
    assert (records[30]["kind"], records[30]["flags"]) == (4, 0)
    assert (records[36]["kind"], records[36]["flags"]) == (6, spaces.BOWSER_ONLY)
    assert not spaces.BOWSER_ONLY & (spaces.FRIEND | spaces.STAR_MASK | spaces.STAR_SPOT | spaces.MPDS_FLAGS_KEPT)
    nodes = table()
    nodes[36].type = 0x12
    with pytest.raises(RuntimeError, match="not blue"):
        spaces.convert(nodes)


def test_star_spots_get_a_flag_and_their_number():
    nodes = table()
    nodes[25].flags = 0x1400        # the DS spot number 1 plus an event bit
    records = spaces.convert(nodes)
    assert [spaces.star_spot(r["flags"]) for r in records if spaces.star_spot(r["flags"]) is not None] == list(range(6))
    assert records[25]["flags"] & 0x0FFF == 0x400
    assert spaces.star_spot(records[1]["flags"]) is None


def test_each_shop_gets_a_dead_end_node_linked_last():
    records = spaces.convert(table())
    assert len(records) == spaces.SPACES + 2
    for shop, node in ((8, 64), (35, 65)):
        assert records[shop]["links"] == [shop + 1, node]
        assert records[node]["type"] == spaces.TYPE_SHOP_NODE and records[node]["links"] == []
        x = records[node]["pos"][0] - records[shop]["pos"][0]
        assert abs(abs(x) - spaces.SHOP_OFFSET * spaces.SCALE) < 1e-3        # beside the path, not on it


def test_build_and_parse_round_trip():
    records = spaces.convert(table())
    blob = spaces.build(records)
    assert len(blob) == 4 + sum(46 + 2 * len(r["links"]) for r in records)
    assert spaces.parse(blob) == records
    spaces.check_converted(records)


def test_a_dead_end_is_caught():
    records = spaces.convert(table())
    records[10]["links"] = []
    with pytest.raises(AssertionError):
        spaces.check_converted(records)


def test_a_table_with_the_wrong_shape_is_refused():
    with pytest.raises(RuntimeError):
        spaces.convert(table()[:-1])
    nodes = table()
    nodes[10].type = 0x11
    with pytest.raises(RuntimeError, match="Star spots"):
        spaces.convert(nodes)
