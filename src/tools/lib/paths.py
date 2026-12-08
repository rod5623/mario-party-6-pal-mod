"""Paths shared by the patch scripts. ROOT is src/; the game folders sit next to it."""
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent                      # src/
REPO = ROOT.parent
BUILD = ROOT / "build" / "GP6P01"
ORIG = ROOT / "orig" / "GP6P01"
DOL = BUILD / "main.dol"
BASE_ISO = ORIG.parent / "GP6P01.iso"   # the user's clean disc image (git-ignored)
MOD_ISO = BUILD.parent / "GP6P01-mod.iso"
MP7_ISO = ORIG.parent / "GP7P01.iso"    # the user's Mario Party 7 PAL disc (git-ignored), for ported content
MP7_ORIG = ORIG.parent / "GP7P01"       # its Dolphin extract (sys/, files/), used instead of the ISO if present
MP5_ISO = ORIG.parent / "Mario Party 5 (Europe) (En,Fr,De,Es,It).iso"   # the user's Mario Party 5 PAL disc (GP5P01)
MP5_ORIG = ORIG.parent / "GP5P01"       # its Dolphin extract, used instead of the ISO if present
# the user's Dolphin extract of Mario Party 8 PAL (RM8P01); the WBFS is encrypted, so only this is read
MP8_ORIG = ORIG.parent / "mp8-extracted" / "DATA"
MPDS_ROM = ORIG.parent / "Mario Party DS (Europe) (En,Fr,De,Es,It) (Rev 1).nds"   # the user's Mario Party DS ROM (git-ignored)
PINBALL_ORIG = ORIG.parent / "pinball"   # the user's pictures and music for Bowser's Pinball Machine (git-ignored)
PINBALL_LOGO = PINBALL_ORIG / "logo.png"
PINBALL_MUSIC = PINBALL_ORIG / "bowsers-pinball-track.m4a"
PINBALL_SNAG_SPRITE = PINBALL_ORIG / "snag-bag-sprite.png"
KOOPA_ORIG = ORIG.parent / "koopa"       # the user's pictures and music for Koopa's Tycoon Town (git-ignored)
KOOPA_LOGO = KOOPA_ORIG / "logo.png"
KOOPA_RENDER = KOOPA_ORIG / "render.png"
KOOPA_CARD = KOOPA_ORIG / "card.png"
KOOPA_CAR_ARRIVE = KOOPA_ORIG / "car_arrive.mp3"     # a car pulling up
KOOPA_CAR_MOVING = KOOPA_ORIG / "car_moving.mp3"     # a car on the move
KOOPA_MUSIC = MP8_ORIG / "files" / "sound" / "stream" / "MP8_MU107.brstm"      # Tycoon Town's theme
MPDS_TEXTURES = ORIG.parent / "mpds_textures"   # optional hand/AI-upscaled MPDS textures, <texture name>.png (git-ignored)

ASM_TEXT = BUILD / "asm" / "auto_03_800EF6C8_text.s"
ASM_DATA = BUILD / "asm" / "auto_07_80259D80_data.s"
ASM_SDATA = BUILD / "asm" / "auto_09_802DCE00_sdata.s"
ASM_INIT = BUILD / "asm" / "auto_00_80003100_init.s"

MESS_SOURCE_DIR = ORIG / "files" / "mess"
MESS_OUTPUT_DIR = BUILD / "files" / "mess"
MESS_SOURCE = MESS_SOURCE_DIR / "messdata_eng.bin"
MESS_OUTPUT = MESS_OUTPUT_DIR / "messdata_eng.bin"
MESS_NAMES = (
    "messdata.bin", "messdata_eng.bin", "messdata_fra.bin",
    "messdata_ger.bin", "messdata_ita.bin", "messdata_spa.bin",
)

REL_DIR = BUILD / "files" / "dll"        # patched REL copies
REL_ORIG = ORIG / "files" / "dll"
DATA_ORIG = ORIG / "files" / "data"
DATA_OUT = BUILD / "files" / "data"

GAME_ROOT = REPO / "root"                # the user's GCR extract
GAME_DATA = GAME_ROOT / "data"           # board files are edited here directly
BACKUPS = REPO / "backups"               # board file backups
ASSETS = TOOLS / "assets"
BIN = TOOLS / "bin"
