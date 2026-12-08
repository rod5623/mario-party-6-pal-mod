"""tools.koopa.text: MP8 message records converted to MP6 records."""
import struct

import pytest

from tools.koopa import text


def mp8_record(body):
    raw = text.MP8_HEADER + body + b"\0"
    return raw + b"\0" * (-len(raw) % 4)


def body(record):
    return record[4:].rstrip(b"\0")


def test_line_starts_and_the_speaker_are_dropped():
    out = text.convert(mp8_record(b"\x1c6\x1bHop\x10in\xc2\n\x1bBye\xff"), 49)
    assert out[:4] == struct.pack(">HH", 21, 3) and len(out) % 4 == 0
    assert body(out) == b"Hop\x10in\xc2\nBye\xff"


def test_a_number_becomes_an_insert():
    out = text.convert(mp8_record(b"\x1b\x1f\x01\x10owes\x10\x19\x02\x10coin\xff"), 32)
    assert body(out) == b"\x1f\x01\x10owes\x10\x1f\x02\x10coin\xff"
    with pytest.raises(ValueError, match="share"):
        text.convert(mp8_record(b"\x1f\x01\x19\x01"), 32)


def test_colours_keep_their_argument_even_when_it_looks_like_a_code():
    assert body(text.convert(mp8_record(b"\x1e\x1aX\x1e\x08"), 1)) == b"\x1e\x1aX\x1e\x08"


def test_button_pictures():
    out = text.convert(mp8_record(b"\x0e\x0f\x10\x0e\x06Choose\n\x0e\x08OK\n\x0e\tQuit"), 15)
    assert body(out) == b"\x0e\x01\x10Choose\n\x0e\x03OK\n\x0e\x04Quit"
    with pytest.raises(ValueError, match="unknown button"):
        text.convert(mp8_record(b"\x0e\x22"), 15)


def test_choices_lose_the_blank_line_and_the_end_codes():
    out = text.convert(mp8_record(b"Invest\xc3\n\n\x1b\x10\x10\rYes\x1a\x10\n\x1b\x10\x10\x0fNo\x1a\x10"), 3)
    assert out[:4] == struct.pack(">HH", 18, 3)
    assert body(out) == b"Invest\xc3\n\x10\x10\rYes\x10\n\x10\x10\x0fNo\x10"


def test_no_blank_line_after_a_page_break():
    assert body(text.convert(mp8_record(b"Bwaha\xff\n\x1bAgain\xff"), 68)) == b"Bwaha\xffAgain\xff"


def test_flip_announcements_are_emptied_and_typos_fixed():
    assert body(text.convert(mp8_record(b"all\x10turned\xff"), 59)) == b""
    assert body(text.convert(mp8_record(b"\x1c\x06\x1bIThe\x10Hotel\xff"), 55)) == b"The\x10Hotel\xff"


def test_another_header_is_rejected():
    with pytest.raises(ValueError, match="header"):
        text.convert(struct.pack(">HH", 21, 3) + b"x\0\0\0", 0)


def test_portrait_lines_are_indented():
    out = text.adapt(text.convert(mp8_record(b"Hi\nthere\xffBye\xff"), 0), 0, text.ENGLISH)
    assert body(out) == text.INDENT + b"Hi\n" + text.INDENT + b"there\xff" + text.INDENT + b"Bye\xff"


def test_the_help_record_is_not_indented():
    assert body(text.adapt(text.convert(mp8_record(b"Quit"), 15), 15, text.ENGLISH)) == b"Quit"


def test_a_team_name_is_two_inserts():
    record = text.convert(mp8_record(b"\x1f\x01\x10own\xff"), 17)
    assert body(text.adapt(record, 17, "messdata_ger.bin")) == text.INDENT + b"\x1f\x01\x10und\x10\x1f\x02\x10own\xff"
    with pytest.raises(ValueError, match="team name"):
        text.adapt(text.convert(mp8_record(b"own"), 17), 17, text.ENGLISH)


def test_english_coins_are_plural():
    record = text.convert(mp8_record(b"\x19\x01\x10coin\x1e\x08"), 26)
    assert body(text.adapt(record, 26, text.ENGLISH)).endswith(b"\x10coins\x1e\x08")
    assert body(text.adapt(record, 26, "messdata_fra.bin")).endswith(b"\x10coin\x1e\x08")


def test_a_price_of_one_stays_singular():
    record = text.convert(mp8_record(b"\x19\x01\x10coin\x1e\x08"), 1)
    assert body(text.adapt(record, 1, text.ENGLISH)).endswith(b"\x10coins\x1e\x08")
    assert body(text.adapt(record, 1, text.ENGLISH, one=True)).endswith(b"\x10coin\x1e\x08")


def test_the_bandits_lines_have_no_portrait_and_two_records_are_added(monkeypatch):
    records = [text.convert(mp8_record(b"x"), n) for n in range(text.RECORDS)]
    for n in text.TEAM_NAMED:
        records[n] = text.convert(mp8_record(b""), n)
    records[42] = text.convert(mp8_record(b"from"), 42)
    records[45] = text.convert(mp8_record(b"coin"), 45)
    monkeypatch.setattr(text, "converted_records", lambda name: records)
    built = text.board_records(text.ENGLISH)
    assert len(built) == text.RECORDS + 4
    assert body(built[42]) == b"from"
    assert body(built[45]).endswith(b"coins")
    assert body(built[93]).endswith(b"coin")
    assert body(built[94]) == b"fromand"
    # the bank as the DK / Bowser phase built it: 93 records, his lines indented, "coin" kept
    before = text.board_records(text.ENGLISH, text.DK_PORTRAIT, bandit=False)
    assert len(before) == text.RECORDS + 2
    assert body(before[42]) == text.INDENT + b"from"
    assert body(before[45]).endswith(b"coin")
