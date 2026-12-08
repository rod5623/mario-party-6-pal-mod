"""Mario Party 8 message records -> Mario Party 6 records, for Koopa's Tycoon Town's text (MP8 bank 24).

The two games share the text codes (0x10 space, 0x0A new line, 0xFF page break, 0x0D / 0x0F default and other
choice, 0x1E colour and 0x1F insert pairs). What changes:
  * The 4-byte header: MP8 writes 00FF 00FF everywhere; MP6 gives the window size (tools.pagoda.mp7_text.header).
  * Dropped: 0x1B (starts a line), 0x1A (ends a choice word) and 0x1C nn (the speaker and mood; the REL picks
    MP6's portrait itself).
  * 0x19 n (a number to fill in) becomes insert 0x1F n. MP8 numbers inserts and numbers in one series.
  * Button pictures (0x0E nn) become MP6's stick, A and B.
  * A new line right after a page break and an empty line before the choices go: MP6 shows them as blank lines.
  * Records 59 and 69 are emptied: they announce MP8's DK / Bowser space flip, which this board doesn't have.
  * Two MP8 typos in the English text are fixed.
For the records the board shows (board_records; `adapt`):
  * Those said with a portrait (the bellboy's, the opening's host's and the events' speakers') get MP6's portrait
    indent (messages.INDENT) on each line. The Bandit's don't: MP6 has no picture of him, so his window has none
    (the user's choice).
  * A team's name (MP8 composes "Mario and Luigi" itself) becomes two name inserts.
  * English "coin" after a number becomes "coins".
  * Four records are added after MP8's 91: the offers (1 and 2) for a price of 1, saying "coin", the Bandit's pay
    (45) for 1 coin, and his offer (42) naming both of a team.
Line breaks are MP8's: its longest lines are within what MP6's boards write.
"""
from tools.lib import messages, mp8
from tools.lib.messages import INDENT
from tools.pagoda.mp7_text import MP7_HEADER as MP8_HEADER
from tools.pagoda.mp7_text import header

BANK, RECORDS = 24, 91
DROPPED = (59, 69)          # the DK <-> Bowser flip announcements
SPEAKER, NUMBER, ICON, INSERT, COLOUR = 0x1C, 0x19, 0x0E, 0x1F, 0x1E
LINE_START, CHOICE_END = 0x1B, 0x1A
# MP8's button picture -> MP6's (None: drop it). The direction pair 15 + 6 (5 in messdata.bin) becomes the one
# stick; 8 and 9 are A and B.
ICONS = {0x0F: 0x01, 0x05: None, 0x06: None, 0x08: 0x03, 0x09: 0x04}
TYPOS = {4: (b"anway", b"anyway"), 55: (b"IThe\x10", b"The\x10")}
CHOICES = (b"\x0d", b"\x0f")
# the bellboy's records (0-29 but the button help, and 90) and the host's (71-83, 89): the REL gives them a portrait
PHASE5_PORTRAIT = (set(range(30)) - {15}) | {90} | set(range(71, 84)) | {89}
# and the events' (34-70: darts, Bandit, taxi, DK, Bowser, crane), each said by its speaker
# DK_PORTRAIT is the set as the DK / Bowser phase built it, with the Bandit's (42-47)
DK_PORTRAIT = PHASE5_PORTRAIT | (set(range(34, 71)) - set(DROPPED))
PORTRAIT = DK_PORTRAIT - set(range(42, 48))
TEAM_NAMED = (10, 17, 19, 21)       # team wordings whose insert 1 is the team's name
JOINERS = {"messdata_fra.bin": b"et", "messdata_ger.bin": b"und", "messdata_ita.bin": b"e", "messdata_spa.bin": b"y"}
ENGLISH = "messdata_eng.bin"
PLURAL = (1, 2, 26, 28, 45)         # the English records that say "coin" after a number
OFFERS = (1, 2)
BANDIT_OFFER, BANDIT_PAYS = 42, 45


def pack(body):
    """A record from a body without its end byte."""
    body += b"\0"
    out = header(body) + body
    return out + b"\0" * (-len(out) % 4)


def indent(body):
    pages = body.split(b"\xff")
    return b"\xff".join(b"\n".join(INDENT + line if line else line for line in page.split(b"\n")) for page in pages)


def adapt(record, number, name, one=False, portrait=PORTRAIT, team=False):
    """A converted record of `name` as the board shows it. `one`: its number is 1. `portrait`: the records indented
    past a portrait. `team`: insert 1 is a team's name (as in TEAM_NAMED)."""
    body = record[4:].rstrip(b"\0")
    if team or number in TEAM_NAMED:
        joiner = JOINERS.get(name, b"and")
        second = b"\x1f\x01\x10" + joiner + b"\x10\x1f\x02"
        if body.count(b"\x1f\x01") != 1:
            raise ValueError(f"{name} record {number}: expected one team name insert")
        body = body.replace(b"\x1f\x01", second)
    if name == ENGLISH and number in PLURAL and not one:
        body = body.replace(b"\x10coin\x1e", b"\x10coins\x1e")
    if number in portrait:
        body = indent(body)
    return pack(body)


def body_codes(body):
    """MP8's body with its codes made MP6's."""
    out, i, numbers, inserts = bytearray(), 0, set(), set()
    while i < len(body):
        code = body[i]
        if code in (SPEAKER, NUMBER, ICON, INSERT, COLOUR):
            argument = body[i + 1]
            i += 2
            if code == SPEAKER:
                continue
            if code == ICON:
                if argument not in ICONS:
                    raise ValueError(f"unknown button picture {argument}")
                if ICONS[argument] is not None:
                    out += bytes((ICON, ICONS[argument]))
                continue
            if code == NUMBER:
                numbers.add(argument)
                code = INSERT
            elif code == INSERT:
                inserts.add(argument)
            out += bytes((code, argument))
            continue
        i += 1
        if code not in (LINE_START, CHOICE_END):
            out.append(code)
    if numbers & inserts:
        raise ValueError(f"a number and a name share insert {sorted(numbers & inserts)}")
    return bytes(out)


def drop_blank_lines(body):
    body = body.replace(b"\xff\n", b"\xff")
    for choice in CHOICES:
        at = body.find(choice)
        if at >= 0:
            start = len(body[:at].rstrip(b" \x10\n"))
            body = body[:start] + b"\n" + body[start:].lstrip(b"\n")
            break
    return body


def convert(record, number):
    """The MP6 record (header, body, padded to 4 bytes) for MP8's record `number` of bank 24."""
    if record[:4] != MP8_HEADER:
        raise ValueError(f"record {number}: not an MP8 record header: {record[:4].hex()}")
    body = b""
    if number not in DROPPED:
        body = drop_blank_lines(body_codes(record[4:].rstrip(b"\0")))
        if number in TYPOS:
            body = body.replace(*TYPOS[number])
    body += b"\0"
    out = header(body) + body
    return out + b"\0" * (-len(out) % 4)


def converted_records(name):
    """Bank 24 of MP8's `name` (messdata*.bin) as MP6 records, from the user's MP8 extract. This was the board's bank
    until phase 5, so a build that has it can be rebuilt."""
    records = messages.bank_records(mp8.read(f"files/mess/{name}"), BANK)
    if len(records) != RECORDS:
        raise RuntimeError(f"MP8 {name}: bank {BANK} has {len(records)} records, expected {RECORDS}")
    return [convert(record, number) for number, record in enumerate(records)]


def board_records(name, portrait=PORTRAIT, bandit=True):
    """The board's bank: the converted records, adapted, the offers for 1 coin and the Bandit's two added records.
    `bandit=False` with `portrait=PHASE5_PORTRAIT` or DK_PORTRAIT gives the bank as those phases built it, so a build
    that has it can be rebuilt."""
    records = converted_records(name)
    # before the Bandit, his pay kept MP8's "coin"
    out = [adapt(record, number, name, one=not bandit and number == BANDIT_PAYS, portrait=portrait)
           for number, record in enumerate(records)]
    out += [adapt(records[number], number, name, one=True, portrait=portrait) for number in OFFERS]
    if bandit:
        out += [adapt(records[BANDIT_PAYS], BANDIT_PAYS, name, one=True, portrait=portrait),
                adapt(records[BANDIT_OFFER], BANDIT_OFFER, name, portrait=portrait, team=True)]
    return out
