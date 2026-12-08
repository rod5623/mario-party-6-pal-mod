"""The faces on a hotel's owner sign: one flat model a character, from the status bar's face sprites.

MP8's hotel models mark the sign with a flat 60 x 64 piece (hNNkanban, and hNNbkanban for a team's second player);
the board REL hooks the owner's face there (src/REL/w09Dll/hotel.c). MP8 draws over those pieces too: their own
textures are white with "dummy 1" to "dummy 4" written on them, so blank_signs makes them plain white.
"""
import struct

from PIL import Image, ImageDraw

from tools.lib import hsf_textures, mpdata
from tools.lib.hsf_build import SECTIONS
from tools.lib.paths import DATA_ORIG
from tools.mpds import bet_art

ARCHIVE = "board.bin"
FIRST_FACE = 0x36           # the status bar's table: file 0x36 + character
CHARACTERS = 13
SIZE = 150.0                # board units: fills the sign's circle (measured on screen; the marker is only 60)
CELL = 64                   # pixels of a face's texture
DISC = (118, 112, 150, 255)  # behind the face's octagon, to the circle's edge
ANM_RGB5A3 = 1
DUMMY = b"damie"            # the placeholder textures' names start with this


def blank_signs(blob):
    """A hotel model with its placeholder textures plain: every pixel takes the first one's palette index (the
    corner, which is background). A model without them comes back unchanged."""
    head = {name: struct.unpack_from(">II", blob, 8 + 8 * k) for k, name in enumerate(SECTIONS)}
    strings = head["string"][0]
    table, count = head["bitmap"]
    base = table + hsf_textures.BITMAP.size * count
    out = bytearray(blob)
    for k in range(count):
        record = hsf_textures.BITMAP.unpack_from(blob, table + hsf_textures.BITMAP.size * k)
        name, fmt, bits, width, height, start = (record[i] for i in (0, 2, 3, 4, 5, 10))
        if not blob.startswith(DUMMY, strings + name):
            continue
        if fmt not in (hsf_textures.CI_RGB565, hsf_textures.CI_RGB5A3) or bits != 4:
            raise ValueError(f"placeholder texture {k}: format {fmt}, {bits} bits, expected 4-bit palette")
        first = blob[base + start] >> 4
        out[base + start:base + start + width * height // 2] = bytes((first * 0x11,)) * (width * height // 2)
    return bytes(out)


def face_image(blob):
    """The one bitmap of a face sprite."""
    anm = mpdata.parse_anm(blob)
    bitmap = anm["bmps"][0]
    if len(anm["bmps"]) != 1 or bitmap["fmt"] != ANM_RGB5A3:
        raise ValueError(f"not a face sprite: {len(anm['bmps'])} bitmaps, format {bitmap['fmt']}")
    start = bitmap["data_o"]
    return mpdata.decode_rgb5a3(blob[start:start + bitmap["size"]], bitmap["w"], bitmap["h"])


def disc_image(face):
    """The face on a filled circle the size of the texture."""
    big = CELL * 4
    image = Image.new("RGBA", (big, big), DISC)
    image.alpha_composite(face.convert("RGBA").resize((big, big), Image.LANCZOS))
    circle = Image.new("L", (big, big), 0)
    ImageDraw.Draw(circle).ellipse([0, 0, big - 1, big - 1], fill=255)
    image.putalpha(circle)
    return image.resize((CELL, CELL), Image.LANCZOS)


def face_sprites():
    """The status bar's face sprite of each character, as it is."""
    data, offsets = mpdata.read_archive(DATA_ORIG / ARCHIVE)
    return [bytes(mpdata.read_file(data, offsets, FIRST_FACE + n)) for n in range(CHARACTERS)]


def faces():
    """HSF bytes for each character, in character order."""
    return [bet_art.quad(f"owner_face_{n}", disc_image(face_image(blob)), SIZE, SIZE)
            for n, blob in enumerate(face_sprites())]
