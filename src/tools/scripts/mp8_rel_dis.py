"""Disassemble a Mario Party 8 REL (default w05dll, Koopa's Tycoon Town) with its references resolved.

    python -m tools.scripts.mp8_rel_dis 0xa968              the function containing .text 0xA968
    python -m tools.scripts.mp8_rel_dis 0xa900 0xaa00       a .text range
    python -m tools.scripts.mp8_rel_dis --unique            functions no other MP8 board REL has
    python -m tools.scripts.mp8_rel_dis --messages          bank 24 message ids, where they are built, and text
    python -m tools.scripts.mp8_rel_dis --xref 0xa900       bl callers and data pointers to a .text offset
    ... --rel w01dll                                       another board's REL

Relocations are shown as `rodata+0x40 "string"`, `data+0x1234`, `bss+0x10`, `text+0x5000` or `DOL 0x800xxxxx`
(MP8 has no symbols). A float load from rodata also shows the value. A `lis` that starts a message id shows
the record's text.

Notes:
  * Functions are found from stack frames, so a leaf function without a frame belongs to the one before it.
  * Words are disassembled one at a time (capstone stops at Wii paired-single words); those print as .word.
Needs capstone (requirements.txt) for listings. Read-only.
"""
import argparse
import struct
import sys

from tools.lib import mp8
from tools.lib.rel import R_PPC_REL24, import_blocks, walk_relocs
from tools.pagoda.mp7_text import bank_records
from tools.scripts.mp7_rel_dis import function_bounds, high_low_refs, text_words

BOARD_REL = "w05dll"
OTHER_BOARDS = ("w01dll", "w02dll", "w03dll", "w04dll", "w05dll", "w06dll", "w10dll")
BOARD_BANK = 24                 # message ids are bank << 16 | record
SECTION_NAMES = {1: "text", 2: "ctors", 3: "dtors", 4: "rodata", 5: "data", 6: "bss"}
R_PPC_ADDR32 = 1
OP_BRANCH, OP_LFS, OP_LFD = 18, 48, 50


def sections(rel):
    """{section number: (file offset, size)} for sections that have a size."""
    count, table = struct.unpack_from(">II", rel, 0x0C)
    out = {}
    for i in range(count):
        offset, size = struct.unpack_from(">II", rel, table + 8 * i)
        if size:
            out[i] = (offset & ~1, size)
    return out


def read_string(blob, position, minimum=3):
    """The NUL-terminated printable string at `position`, or None."""
    end = blob.find(b"\0", position)
    if end < position + minimum or end - position > 200:
        return None
    text = blob[position:end]
    if any(not 0x20 <= c < 0x7F for c in text):
        return None
    return text.decode()


def bl_target(word, offset):
    """The .text offset a `bl` at `offset` goes to (None for other words)."""
    if word >> 26 != OP_BRANCH or not word & 1 or word & 2:
        return None
    delta = word & 0x03FFFFFC
    if delta & 0x02000000:
        delta -= 0x04000000
    return offset + delta


class Rel:
    def __init__(self, data):
        self.data = data
        self.base, self.words = text_words(data)
        self.sections = sections(data)
        own_id = struct.unpack_from(">I", data, 0)[0]
        self.refs, self.dol, self.pointers = {}, {}, {}
        for module, block in import_blocks(data).items():
            for _, section, offset, kind, target_section, addend in walk_relocs(data, block):
                if section == 1:
                    at = offset & ~3
                    if module == 0:
                        self.dol[at] = (kind, addend)
                    elif module == own_id:
                        self.refs[at] = (target_section, addend)
                elif module == own_id and kind == R_PPC_ADDR32 and target_section == 1:
                    self.pointers.setdefault(addend, []).append((section, offset))

    def describe_ref(self, section, addend, word):
        label = f"{SECTION_NAMES.get(section, section)}+{addend:#x}"
        if section not in self.sections or section not in (4, 5):
            return label
        position = self.sections[section][0] + addend
        if word >> 26 == OP_LFS:
            return f"{label} = {struct.unpack_from('>f', self.data, position)[0]:g}"
        if word >> 26 == OP_LFD:
            return f"{label} = {struct.unpack_from('>d', self.data, position)[0]:g}"
        text = read_string(self.data, position)
        return f'{label} "{text}"' if text else label

    def callers(self, target):
        return [4 * i for i, w in enumerate(self.words) if bl_target(w, 4 * i) == target]

    def listing(self, first, end, messages=None):
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
        notes = {}
        if messages:
            for value, indices in high_low_refs(self.words, BOARD_BANK, window=8).items():
                record = value & 0xFFFF
                if value >> 16 == BOARD_BANK and record < len(messages):
                    for i in indices:
                        notes[i] = f"msg {record}: " + messages[record].replace("\n", " / ")[:80]
        lines = []
        for index in range(first, end):
            offset = 4 * index
            word = self.words[index]
            decoded = list(md.disasm(struct.pack(">I", word), offset))
            text = f"{decoded[0].mnemonic} {decoded[0].op_str}" if decoded else f".word {word:#010x}"
            if offset in self.dol:
                kind, addend = self.dol[offset]
                text = f"bl DOL {addend:#010x}" if kind == R_PPC_REL24 else f"{text}    ; DOL {addend:#010x}"
            elif offset in self.refs:
                text += f"    ; {self.describe_ref(*self.refs[offset], word)}"
            if index in notes:
                text += f"    ; {notes[index]}"
            lines.append(f"  {offset:05x}  {text}")
        return "\n".join(lines)


def load(name):
    return Rel(mp8.read(f"files/dll/{name}.rel"))


def board_messages():
    records = bank_records(mp8.read("files/mess/messdata_eng.bin"), BOARD_BANK)
    return [mp8.decode_text(r) for r in records]


def show_unique(rel, name):
    others = [load(other).words for other in OTHER_BOARDS if other != name]
    found = mp8.unique_functions(rel.words, others)
    print(f"{name}: {len(found)} of {len(mp8.functions(rel.words))} functions are in no other board REL, "
          f"{4 * sum(b - a for a, b in found):#x} bytes")
    for a, b in found:
        print(f"  {4 * a:#07x}  {4 * (b - a):#x}")


def show_messages(rel):
    messages = board_messages()
    refs = high_low_refs(rel.words, BOARD_BANK, window=8)
    for value in sorted(refs):
        record = value & 0xFFFF
        if value >> 16 != BOARD_BANK or record >= len(messages):
            continue
        sites = " ".join(f"{4 * i:#x} (fn {4 * function_bounds(rel.words, i)[0]:#x})" for i in refs[value])
        print(f"{record:3d}  {sites}\n     " + messages[record].replace("\n", " / "))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("offsets", nargs="*", help=".text offset (its function) or a start and end offset")
    parser.add_argument("--rel", default=BOARD_REL, help="REL name without .rel (default w05dll)")
    parser.add_argument("--unique", action="store_true", help="functions no other board REL has")
    parser.add_argument("--messages", action="store_true", help="where bank 24 message ids are built")
    parser.add_argument("--xref", help="callers of and pointers to a .text offset")
    args = parser.parse_args(argv)
    rel = load(args.rel)
    if args.unique:
        show_unique(rel, args.rel)
    elif args.messages:
        show_messages(rel)
    elif args.xref:
        target = int(args.xref, 0)
        for site in rel.callers(target):
            print(f"bl at {site:#x} (fn {4 * function_bounds(rel.words, site // 4)[0]:#x})")
        for section, offset in rel.pointers.get(target, []):
            print(f"pointer at {SECTION_NAMES.get(section, section)}+{offset:#x}")
    elif len(args.offsets) in (1, 2):
        if len(args.offsets) == 1:
            first, end = function_bounds(rel.words, int(args.offsets[0], 0) // 4)
        else:
            first, end = int(args.offsets[0], 0) // 4, int(args.offsets[1], 0) // 4
        print(f"{args.rel} .text {4 * first:#x}-{4 * end:#x}")
        print(rel.listing(first, end, board_messages() if args.rel == BOARD_REL else None))
    else:
        parser.error("give a .text offset, a range, --unique, --messages or --xref")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
