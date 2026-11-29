"""apply_pinball_snagbag_patch: the stubs, the orb list, the model and the REL header's numbers."""
import re

from PIL import Image, ImageDraw

from tools.lib import extra_boards, hsf_write
from tools.lib.paths import ROOT
from tools.mpds import snagbag_art
from tools.patches import apply_pinball_friend_patch as friend
from tools.patches import apply_pinball_snagbag_patch as snag

HEADER = (ROOT / "src" / "REL" / "w08Dll" / "pinball.h").read_text(encoding="utf-8")


def define(name):
    return int(re.search(rf"#define {name} (0x[0-9A-Fa-f]+|\d+)\b", HEADER).group(1), 0)


def branch_target(address, word):
    offset = word & 0x03FFFFFC
    return address + (offset - 0x04000000 if offset & 0x02000000 else offset)


def row(orb):
    return bytes([orb]) + bytes(15)


def test_orb_list_adds_the_snag_bag_in_id_order():
    out = snag.orb_list(row(0x00) + row(0x0A) + row(0x1E) + row(0xFF))
    assert [out[i] for i in range(0, len(out), 16)] == [0x00, 0x09, 0x0A, 0xFF]
    assert out[16:32] == bytes([9, 5, 5, 5]) + bytes([15]) * 12


def test_stubs_end_where_they_should():
    exec_stub, use_stub = snag.exec_stub(), snag.use_stub()
    assert branch_target(snag.EXEC_STUB + 4 * 6, exec_stub[6]) == 0x8000E144       # HuPrcEnd
    assert branch_target(snag.USE_STUB + 4 * 6, use_stub[6]) == snag.CAP_USE
    assert snag.EXEC_STUB + 4 * len(exec_stub) <= snag.KILL_STUB
    assert snag.USE_STUB + 4 * len(use_stub) <= snag.COM_STUB


def test_cpu_stub_sends_other_orbs_to_the_engine():
    words = snag.com_stub(0x900D1234)
    assert words[0] == 0x2C030009
    taken = 4 + (words[1] & 0xFFFC)                  # the bne at +4
    assert taken == 4 * (len(words) - 1)
    assert branch_target(snag.COM_STUB + taken, words[-1]) == snag.CAP_COM_CHANCE
    assert words[-2] == 0x4E800020                   # ours returns before the engine's branch
    assert snag.COM_STUB + 4 * len(words) <= snag.STUBS_END


def test_header_matches_the_patch():
    for name, address in (("EXEC", snag.EXEC_HOOK), ("KILL", snag.KILL_HOOK), ("USE", snag.USE_HOOK),
                          ("COM", snag.COM_HOOK)):
        assert re.search(rf"PINBALL_SNAG_{name}_HOOK \(.*0x{address:08X}\)", HEADER)
    assert define("CAP_SNAG_BAG") == snag.SNAG_ID
    assert define("DATA_SNAG_MODEL") == snag.MODEL
    assert define("MES_SNAG_NOBODY") == (friend.BANK << 16) | friend.SNAG_NOBODY
    assert define("MES_SNAG_CHOOSE") == (friend.BANK << 16) | friend.SNAG_CHOOSE
    assert snag.MODEL_ENTRY < extra_boards.NEXT_ORB_FILE


def test_text_records_are_where_the_numbers_say():
    records = friend.records()
    assert records[friend.SNAG_NAME][4:].startswith(b"Snag\x10Bag\0")
    for count in (1, 2, 3):
        choose = records[friend.SNAG_CHOOSE + count - 1]
        assert choose.count(b"\x0f\x1f") == count
        assert choose[:4] == bytes((0, 0x12, 0, count + 2))


def test_model_is_a_two_sided_bag():
    sprite = Image.new("RGB", (50, 60), (204, 229, 255))
    ImageDraw.Draw(sprite).ellipse((5, 5, 44, 55), fill=(80, 200, 150))
    model = hsf_write.read(snagbag_art.model(sprite))
    assert model["objects"][0]["name"] == "center"
    points = [p for obj in model["objects"] for _, corners in obj["triangles"] for p, _, _ in corners]
    assert max(p[2] for p in points) > 5 > -5 > min(p[2] for p in points)
    assert max(p[1] for p in points) <= snagbag_art.HEIGHT / 2
