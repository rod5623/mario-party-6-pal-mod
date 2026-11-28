"""tools.audio.msm_groups on a small hand-built GSND archive (no game files needed)."""
import struct

import pytest

from tools.audio import msm_groups as mg
from tools.lib.ppc import Asm


def group_data(group_id, macro, sample, sfx, opcode=mg.START_SAMPLE):
    """Group data with one macro (starting one sample), one sample and one sfx."""
    pool = struct.pack(">4I", 0x10, 0, 0, 0)
    pool += struct.pack(">IHH", 0x18, macro, 0) + struct.pack(">II", sample << 8 | opcode, 0) + bytes(8)
    pool += struct.pack(">I", 0xFFFFFFFF) + bytes(12)
    # one sfx group entry (0x20 bytes), its id lists and sfx page, then the end marker at 0x48
    proj = struct.pack(">IHH6I", 0x48, group_id, 1, 0x20, 0x26, 0x2A, 0x2C, 0x2E, 0x32)
    proj += struct.pack(">3H", 0x8000 | macro, macro, 0xFFFF)          # 0x20: macro range
    proj += struct.pack(">2H", sample, 0xFFFF)                         # 0x26: sample ids
    proj += struct.pack(">4H", 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)         # 0x2A tables, 0x2C keymaps, 0x2E layers (room
                                                                        # for one id)
    proj += struct.pack(">HH", 1, 0) + struct.pack(">HH6x", sfx, macro)  # 0x32: sfx page
    proj = proj.ljust(0x48, b"\0") + struct.pack(">I", 0xFFFFFFFF)
    sdir = struct.pack(">HH7I", sample, 0, 0, 0, 0x3C007D00, 14, 0, 0, 0) + struct.pack(">H", 0xFFFF) + bytes(14)
    header_size = 0x20
    pool_at, proj_at = header_size, header_size + len(pool)
    sdir_at = proj_at + len(proj)
    end = sdir_at + len(sdir)
    return struct.pack(">4I", pool_at, proj_at, sdir_at, end) + bytes(16) + pool + proj + sdir


def archive(groups, sounds):
    """A GSND archive with the chunk order of MP6_SND.msm."""
    info = struct.pack(">II", 0x20002000 | len(groups), len(sounds)).ljust(0x40, b"\0")
    aux = bytes(0x20)
    bank_table, group_chunk, sample_chunk = b"", b"", b""
    for gid, data, samples in groups:
        bank_table += struct.pack(">HBB4I", gid, 1, 0, len(group_chunk), len(data), len(sample_chunk),
                                  len(samples)).ljust(0x20, b"\0")
        group_chunk += data + bytes(-len(data) % 0x20)
        sample_chunk += samples + bytes(-len(samples) % 0x20)
    sound_table = b"".join(struct.pack(">HHBB", g, s, 0x7F, 0x40).ljust(16, b"\0") for g, s in sounds)
    sound_table += bytes(-len(sound_table) % 0x20)
    parts = [info, aux, bank_table, b"", sound_table, group_chunk, sample_chunk]
    header = bytearray(b"GSND" + struct.pack(">I", 2) + bytes(0x58))
    body, at = b"", 0x60
    for i, part in enumerate(parts):
        struct.pack_into(">II", header, 0x10 + 8 * i, at if part else 0, len(part))
        body += part
        at += len(part)
    out = bytes(header) + body
    return out[:8] + struct.pack(">I", len(out)) + out[12:]


SAMPLES = bytes(range(32))
BASE = archive([(0x0B, group_data(0x0B, 0x415, 0x27B, 0x6CA), SAMPLES)], [(0x0B, 0x6CA), (0x0B, 0x6CA)])


def test_reads_groups_and_ids():
    g = mg.group(BASE, 0x0B)
    assert g.samples == SAMPLES
    assert mg.ids(g.data) == {"macro": {0x415}, "sample": {0x27B}, "sfx": {0x6CA}, "layer": set()}
    assert mg.max_ids(BASE) == {"group": 0x0B, "macro": 0x415, "sample": 0x27B, "sfx": 0x6CA, "layer": 0}


def test_renumber_moves_ids_and_references():
    data = mg.group(BASE, 0x0B).data
    new = mg.renumber(data, 0xC0, {"macro": 0x100, "sample": 0x10, "sfx": 0x200})
    assert mg.ids(new) == {"macro": {0x515}, "sample": {0x28B}, "sfx": {0x8CA}, "layer": set()}
    _, proj, _, _ = struct.unpack_from(">4I", new, 0)
    assert struct.unpack_from(">H", new, proj + 4)[0] == 0xC0
    assert struct.unpack_from(">HH", new, proj + 0x20) == (0x8000 | 0x515, 0x515)    # the macro range moved
    assert struct.unpack_from(">H", new, proj + 0x26)[0] == 0x28B
    assert struct.unpack_from(">HH", new, proj + 0x36) == (0x8CA, 0x515)             # sfx -> macro
    macro_command = struct.unpack_from(">I", new, 0x20 + 0x10 + 8)[0]
    assert (macro_command >> 8) & 0xFFFF == 0x28B                                     # start sample


def layered(data):
    """`data` (from group_data) with a layer 0x89 that plays its macro, and its sfx pointing at that layer."""
    out = bytearray(data)
    pool, proj, sdir, end = struct.unpack_from(">4I", out, 0)
    macro = struct.unpack_from(">H", out, pool + 0x10 + 4)[0]
    layer = struct.pack(">IHHI", 0x18, 0x8089, 0, 1) + struct.pack(">HBBbBhBBH", macro, 0, 0x7F, 0, 0x7F, 0, 0, 0x40, 0)
    layer += struct.pack(">I", 0xFFFFFFFF)
    grow = len(layer)
    out[proj:proj] = layer                                  # the layers go after the macros, before the project
    struct.pack_into(">I", out, pool + 12, proj - pool)
    struct.pack_into(">3I", out, 4, proj + grow, sdir + grow, end + grow)
    proj += grow
    entry_layers = struct.unpack_from(">I", out, proj + 0x18)[0]
    struct.pack_into(">H", out, proj + entry_layers, 0x89)      # the project's layer list (was empty)
    struct.pack_into(">H", out, proj + 0x38, 0x8089)            # the sfx's object: the layer
    return bytes(out)


def test_renumber_moves_layers():
    data = layered(group_data(0x0B, 0x415, 0x27B, 0x6CA))
    assert mg.ids(data)["layer"] == {0x89}
    new = mg.renumber(data, 0xC0, {"macro": 0x100, "sample": 0x10, "sfx": 0x200, "layer": 0x7})
    assert mg.ids(new)["layer"] == {0x90}
    (pos, lid, entries), = mg._layers(new)
    assert struct.unpack_from(">H", new, pos + 4)[0] == 0x8090          # the record keeps its flag
    assert struct.unpack_from(">H", new, entries[0])[0] == 0x515          # its macro moved
    _, proj, _, _ = struct.unpack_from(">4I", new, 0)
    assert struct.unpack_from(">H", new, proj + 0x38)[0] == 0x8090        # sfx -> layer
    assert struct.unpack_from(">H", new, proj + 0x2E)[0] == 0x90          # the project's layer list


def test_renumber_refuses_unchecked_opcodes():
    data = group_data(0x0B, 0x415, 0x27B, 0x6CA, opcode=0x0C)                         # set ADSR (uses a table)
    with pytest.raises(ValueError, match="opcode"):
        mg.renumber(data, 0xC0, {"macro": 1, "sample": 1, "sfx": 1, "layer": 1})


def test_renumber_moves_goto_targets():
    data = bytearray(group_data(0x0B, 0x415, 0x27B, 0x6CA))
    struct.pack_into(">I", data, 0x20 + 0x10 + 8, 0x0415 << 16 | 0x06)                 # goto macro 0x415
    new = mg.renumber(bytes(data), 0xC0, {"macro": 0x100, "sample": 0x10, "sfx": 0x200, "layer": 0})
    assert struct.unpack_from(">H", new, 0x20 + 0x10 + 8)[0] == 0x515


def test_with_groups_appends_and_without_additions_restores():
    extra = mg.Group(0xC0, 1, mg.renumber(mg.group(BASE, 0x0B).data, 0xC0, {"macro": 1, "sample": 1, "sfx": 1}),
                     b"\x11" * 40)
    sound = struct.pack(">HH", 0xC0, 0x6CB).ljust(16, b"\0")
    out, numbers, first_sound, _ = mg.with_groups(BASE, [extra], [sound])
    assert (numbers, first_sound) == ([1], 2)
    assert len(mg.banks(out)) == 2 and out[0x63] == 2
    table = mg.sounds(out)
    assert table[2] == sound and table[3][:2] == b"\xff\xff"                         # padded to 0x20 bytes
    assert struct.unpack_from(">I", out, 0x64)[0] == len(table) == 4
    assert mg.group(out, 0xC0).samples == b"\x11" * 40 and mg.group(out, 0x0B).samples == SAMPLES
    assert struct.unpack_from(">I", out, 8)[0] == len(out)
    assert mg.without_additions(out, BASE) == BASE
    assert mg.with_groups(BASE, [], [])[0] == BASE


def test_asm_jump_is_an_absolute_branch():
    a = Asm(0x80001000)
    a.word(0x60000000)
    a.jump(0x80000F00)
    assert struct.unpack(">2I", a.assemble())[1] == 0x48000000 | ((0x80000F00 - 0x80001004) & 0x03FFFFFC)


def test_with_groups_reuses_banks_and_restores_them():
    extra = mg.Group(0xC0, 1, mg.renumber(mg.group(BASE, 0x0B).data, 0xC0, {"macro": 1, "sample": 1, "sfx": 1,
                                                                            "layer": 0}), b"\x22" * 32)
    out, numbers, _, _ = mg.with_groups(BASE, [extra, extra], [], reuse=(0,))
    assert numbers == [0, 1] and len(mg.banks(out)) == 2
    assert struct.unpack_from(">H", mg.banks(out)[0], 0)[0] == 0xC0                    # bank 0 now the copy
    assert mg.without_additions(out, BASE) == BASE                                     # and back


def test_with_groups_refuses_too_many_banks():
    extra = mg.Group(0xC0, 1, mg.group(BASE, 0x0B).data, b"")
    with pytest.raises(ValueError, match="banks"):
        mg.with_groups(BASE, [extra] * mg.MAX_BANKS, [])


def test_swapped_groups_are_stored_without_a_bank_row():
    data = mg.renumber(mg.group(BASE, 0x0B).data, 0xC0, {"macro": 1, "sample": 1, "sfx": 1, "layer": 0})
    real = mg.Group(0xC0, 1, data, b"" * 32)
    swapped = mg.Group(0xC1, 1, data, b"\x33" * 16, swapped=True)
    sound = struct.pack(">HH", 0xC1, 0x6CB).ljust(16, b"\0")
    out, numbers, _, entries = mg.with_groups(BASE, [real, swapped], [sound])
    assert numbers == [1, None] and len(mg.banks(out)) == 2 and out[0x63] == 2
    entry = entries[1]
    assert len(entry) == mg.BANK_SIZE and struct.unpack_from(">HB", entry, 0) == (0xC1, 1)
    g_off, g_size, s_off, s_size = struct.unpack_from(">4I", entry, 4)
    goff, soff = mg.chunks(out)[mg.GROUP_DATA][0], mg.chunks(out)[mg.SAMPLE_DATA][0]
    assert out[goff + g_off:goff + g_off + g_size] == data
    assert out[soff + s_off:soff + s_off + s_size] == b"\x33" * 16
    assert entries[0] == mg.banks(out)[1]                                              # a real group's row is its entry
    assert mg.without_additions(out, BASE) == BASE


def test_a_swapped_group_must_fit_the_biggest_bank():
    data = mg.group(BASE, 0x0B).data
    big = mg.Group(0xC1, 1, data, bytes(len(SAMPLES) + 1), swapped=True)
    with pytest.raises(ValueError, match="biggest"):
        mg.with_groups(BASE, [big], [])
