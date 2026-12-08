"""Read the user's Mario Party 8 PAL extract (RM8P01), for content ported into MP6. Read-only.

path("files/data/w05.bin") returns that file under the Dolphin extract (tools.lib.paths.MP8_ORIG); read()
returns its bytes. There is no disc-image fallback: the WBFS is encrypted, so extract the disc in Dolphin
(right-click the game > Properties > Filesystem > Extract Entire Disc).

Also here: MP8's message text codes, and the function hashes that separate a board REL's own code from the
engine every MP8 board REL links in (src/docs/koopas-tycoon-town.md, "Code").
"""
import hashlib
import struct

from tools.lib.paths import MP8_ORIG

GAME_ID = b"RM8P01"

_PRIMARY_B, _PRIMARY_BC = 18, 16
# opcodes whose 16-bit immediate depends on where things were linked (lis, addi, ori, oris, loads, stores)
_IMMEDIATE_OPS = (14, 15, 24, 25, 32, 34, 36, 38, 40, 44, 48, 52)
STWU_R1 = 0x9421

_CHARS = {0x10: " ", 0x82: ",", 0x85: "...", 0xC2: "!", 0xC3: "?", 0x5C: "'", 0x3D: "-"}
_CHARS_WITH_ARG = {0x0E: "icon", 0x19: "num", 0x1C: "1c", 0x1E: "color", 0x1F: "insert"}
_TOKENS = {0x0A: "\n", 0x0D: "{choice-d}", 0x0F: "{choice}", 0xFF: "{page}", 0x1B: "", 0x1A: ""}


def path(name, extract=MP8_ORIG):
    """The Path of `name` ("files/..." or "sys/...") in the extract, after checking it is RM8P01."""
    boot = extract / "sys" / "boot.bin"
    if not boot.is_file():
        raise SystemExit(f"Mario Party 8 not found: extract your RM8P01 disc (Dolphin: Properties > Filesystem > "
                         f"Extract Entire Disc) to {extract}")
    found = boot.read_bytes()[:6]
    if found != GAME_ID:
        raise SystemExit(f"{extract} is {found!r}, expected {GAME_ID!r} (Mario Party 8 PAL)")
    target = extract / name
    if not target.is_file():
        raise SystemExit(f"{target} is missing from the Mario Party 8 extract")
    return target


def read(name, extract=MP8_ORIG):
    return path(name, extract).read_bytes()


def decode_text(record):
    """A message record (4-byte header, body, padding) as readable text.

    Line starts (0x1B) are dropped; codes with no known meaning print as {xx}. 0x0E, 0x19, 0x1C, 0x1E and
    0x1F take one argument byte and print as {color 5}, {insert 1} and so on."""
    body = record[4:].rstrip(b"\0")
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c in _CHARS_WITH_ARG and i + 1 < len(body):
            out.append(f"{{{_CHARS_WITH_ARG[c]} {body[i + 1]}}}")
            i += 2
            continue
        if c in _CHARS:
            out.append(_CHARS[c])
        elif c in _TOKENS:
            out.append(_TOKENS[c])
        elif 0x20 <= c < 0x7F:
            out.append(chr(c))
        else:
            out.append(f"{{{c:02x}}}")
        i += 1
    return "".join(out)


def mask_word(word):
    """A PowerPC word with branch offsets and linked immediates cleared, so that the same function
    linked at another place compares equal."""
    op = word >> 26
    if op == _PRIMARY_B:
        return word & 0xFC000003
    if op == _PRIMARY_BC:
        return word & 0xFFFF0003
    if op in _IMMEDIATE_OPS:
        return word & 0xFFFF0000
    return word


def functions(words):
    """[(first, end)] word indices, split at each stack-frame prologue (stwu r1). A leaf function without a
    frame is merged into the function before it."""
    starts = [i for i, w in enumerate(words) if w >> 16 == STWU_R1]
    return list(zip(starts, starts[1:] + [len(words)]))


def function_hash(words, first, end):
    masked = [mask_word(w) for w in words[first:end]]
    return hashlib.md5(struct.pack(f">{len(masked)}I", *masked)).hexdigest()


def unique_functions(words, others):
    """[(first, end)] of functions in `words` whose masked hash appears in none of the word lists `others`."""
    shared = {function_hash(other, a, b) for other in others for a, b in functions(other)}
    return [(a, b) for a, b in functions(words) if function_hash(words, a, b) not in shared]
