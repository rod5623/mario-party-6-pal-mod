"""Mario Party 7 minigames, running their own MP7 code: python -m tools.patches.apply_mp7_minigames_patch

For each game in tools.mp7port.games.GAMES (k = 0, 1, ...), from the user's MP7 disc (tools.lib.mp7):
  * REL: MP7 dll/<rel>.rel translated by tools.mp7port (module-0 relocations re-pointed at MP6's engine, and the
    edits below), written as build/GP6P01/files/dll/<key>dll.rel (a new file).
  * Overlay FIRST_OVERLAY + k in mg_capacity's moved overlay table, path in section 20's string pool.
  * Archive: MP7 data/<key>.bin copied unchanged (zlib entries, as MP6's) as data/<key>.bin, data dir FIRST_DIR + k
    in pagoda_board's moved dir table.
  * Data numbers (data_number_sites): `lis rD, dir` + `addi rD, rD, file`, `addis rD, rA, dir` (the file in a
    register) and dir << 16 | file words in .rodata/.data, for the game's own dir, the character dirs and
    games.Game.shared_dirs, counted against games.Game.data_numbers. The own archive keeps its file numbers. A
    character file (MP7 mario.bin / mariomot.bin) maps to the MP6 file that is byte-identical for all 11
    characters, else MP7's version is appended to every MP6 <char>.bin (files CHAR_FILES on; this step owns them,
    rebuilt from the original each run). A shared archive's file (e.g. mgconst.bin) maps to the identical file
    in MP6's archive of the same name.
  * Music: each MP7 MP7_Str.pdt track a game plays (`li r3, track` before HuAudBGMPlay / HuAudSStreamPlay,
    engine.MUSIC_PLAY; every such call must be listed in games.Game.music) is appended to MP6_Str.pdt from
    FIRST_TRACK (after pagoda_peak's 111); the `li` is rewritten.
  * Text: the name (MP7 bank 3) appended to bank 5 after closecall's record, the instruction, control and help
    pages (MP7 bank 0x2C) to bank 65 after closecall's, each language from MP7's file of the same name.
  * Instruction picture: MP7 instpic.bin's file appended to instpic.bin after closecall's.
  * Preview: MP7 movie/<key>.thp copied as movie/<key>.thp (day and night).
  * MgDataTbl entry FIRST_ENTRY + k: MP7's entry with MP6 numbers (overlay, type, MP7's flags, no record, name,
    dir, picture, movie, pages); the terminator moves after it.
  * Sounds (write_sounds): a game with games.Game.sound_group gets that MP7 MusyX group copied into MP6_SND.msm
    (tools.audio.msm_groups, renumbered above MP6's ids) as a new group, its MP7 sound table entries as new MP6
    sound ids, the sound shim pairs MP7 id -> new id, and a SOUND_GROUPS row so HuAudDllSndGrpSet loads the group
    for its overlay (SOUND_HOOK, at the table walk's "not found"). A source with swap_sounds (MP5) gives only its
    first game a bank; the others' groups share it, re-pointed by the hook's swap routine, and its games have no
    SOUND_GROUPS row (the swap routine also supplies their sndGrpTable fields; docs/audio.md).
  * Battle games (MG_TYPE_BATTLE): a row in battle_thumbs' table (section 20, BATTLE_THUMBS) after its rows, and
    the Battle choice screen's row count raised. The thumbnail is made from MP7's instruction picture
    (battle_thumbnails.thumbnails) and appended to all 6 board*.bin (the same file for day and night). The
    choice screen crashes on a Battle game without a row.
  * Section 20 code (CODE, after mg_capacity's caves):
      - the sound shim: one entry per engine.SOUND_PLAY player (HuAudFXPlay, HuAudFXPlayVolPan with the id in r3;
        CharFXPlay with the id in r4): MP7 calls to it go to its entry, which looks the MP7 id up in FX_TABLE
        ({u16 MP7, s16 MP6}, 0xFFFF-terminated, every game's games.Game.fx) using only r0/r11/r12 and the id's
        register: a listed id jumps to the MP6 player with the MP6 id (-1: nothing); any other logs
        "mp7 sfx <id>" or "mp7 char sfx <id>" (OSReport) and plays nothing. It returns 0 for nothing, as
        HuAudFXPlay does. A game reaching any other MP6 sound player is refused (engine.MP6_SOUND_PLAYERS).
      - one guard thunk per engine.GUARDED function: return 0 when the id in r3 is outside 0..limit-1 (MP7's
        check), else branch to the MP6 function.
      - the sound table also maps MP7's character voices to MP6's (engine.MP7_CHAR_VOICES, 20 Mario ids; the
        knockout cries the games play through CharFXPlay).
  * Motion tags (MOTION_HOOK, section 15 +0x2000-+0x2800; it was the string pool's last 0x100 bytes; CharMotionCreate's `li r4, -1` at MOTION_SITE
    branches there): MP6's engine plays the win voice, the dizzy birds, steps and other sounds and effects by a
    motion's mariomot.bin number, and a motion from <char>.bin gets none. In a port's overlay, each <char>.bin
    file standing for an engine.ENGINE_MOTIONS motion (an appended MP7 motion: MP7's number; a copy of an MP6
    motion: that motion's number; motion_tags) gets that number, so those sounds play on MP7's animations.
The sound group is the default (m601's): the ports only play MP6 sounds through the shim. Every game is a new
table entry with its own overlay; nothing vanilla changes except the files above.

Needs: mg_capacity (moved overlay table), pagoda_board (dir table with dir 261, track 111 via pagoda_peak),
closecall (table entry 88, banks 5/65 and instpic records), battle_thumbs (its table in section 20 and the
board*.bin thumbnails), sfx (MP6_SND.msm, rebuilt from its output). Runs last. Idempotent.
The string pool, the shim, the thunks and the sound table are this step's alone and rebuilt whole each run; the
table rows, the motions, the music and the text records accept an earlier run with fewer games.
Each translated REL is checked before it's written: every call goes to an MP6 function (symbols.txt), a thunk or
a shim entry, and every data relocation into an engine.DATA region (check_targets).
Status: confirmed in Dolphin (2026-11-26) for Apes of Wrath (Duel, entry 89) and Kart Wheeled (4P, entry 90):
instruction screen, preview, MP7 music, play and the return to the menu. The Bowser trio (entries 91-93: m763,
m764, m765) and the other 4P games (entries 94-100: m701, m702, m703, m704, m706, m709, m711) are confirmed too
(2026-11-26). Camp Ukiki (Duel, entry 101: m762) and the Battle games Monty's Revenge and Air Farce (entries
102-103: m749, m756, with their Battle choice screen rows) are confirmed too, as are Ghost in the Hall and Target
Tag after the `cmp` sites (session 3). Ice Moves (2v2, entry 104: m738) is confirmed too: all 16 play. Kart Wheeled's MP7 sounds (sound_group,
session 3) are confirmed too, as are the other 15 games' sound groups. The character voices and the motion
tags (session 4: victory voice, knockout and stun sounds, Bubble Brawl's win pose included) are confirmed too
(2026-11-27). Tentatively done: a test in a real party (board play, Duel wagers) is still to come.
Sound effects are silent until games.Game.fx lists
stand-ins (deferred to one pass for all games; Apes of Wrath logged 0x6B3, 0x6B5, 0x6B6, 0x376).

The code is in tools.lib.minigame_port, shared with later batches (docs/porting-minigames.md, section 3): this file
describes MP7 as a minigame_port.Source (its table, dir table, text banks, sound and music archives, voice block
and its own shim code, tools.mp7port.shims) and runs the step for it and for the Mario Party 5 games
(tools.mp5port.source.MP5, numbered after MP7's; plans/mp5-minigames/README.md). The MP5 disc is read too.
MP5 status: m505, m542, m555, m544, m570, m507, m515, m504, m568 confirmed in Dolphin (entries 105-113); m510, m501,
m519 (entries 114-116, session 5) built, deployed, not yet tested in Dolphin; m565, m563 (entries 117-118,
session 6) confirmed in Dolphin; m506, m517, m503, m514, m511 (entries 119-123) and m574, m536 (124-125), session
7, m576 (126), m580 (127) and m433 (128) built, deployed and confirmed by the user (2026-11-28). Bill Blasters (m536) is
a 4P game, not a Battle as in MP5 (user's request): a result shim makes rank 0 the winner (source.result_shim); this
change is built and deployed, not yet tested. GWRecordSet/Get of both sources go to
minigame_port.record_shim (2026-11-28; MP7's wrote MP6's records and saved play counts before): confirmed in Dolphin
for Fun Run, Kart Wheeled and Air Farce; Snow Ride's start record is 35:00 (engine.GW_RECORDS), to check.
"""
import struct

from tools.lib import minigame_port as port
from tools.lib import mp7
from tools.mp7port import calls, engine, games
from tools.mp7port.shims import shims
from tools.pagoda.mp7_text import bank_records

MP7 = port.Source(
    name="MP7", tag="mp7", read=mp7.read, games=games.GAMES, engine=engine, calls=calls, shims=shims,
    table=0x8025F28C, entry_size=0x7C, flag_of=lambda entry: struct.unpack_from(">H", entry, 4)[0],
    dol_sections=18, dir_table=0x8024B188, dir_count=282, char_dirs=games.CHARACTER_DIRS,
    name_bank=3, inst_bank=0x2C, bank_records=bank_records,
    msm="files/sound/MP7_SND.msm", pdt="files/sound/MP7_Str.pdt",
    char_voices=((engine.MP7_CHAR_VOICES, engine.MP6_CHAR_VOICES, engine.CHAR_VOICE_COUNT),),
    record_shim=port.RECORD_SHIMS,
)
# MP7's games keep their numbers; MP5's (tools.mp5port) follow them. Imported here, below MP7, because
# tools.mp5port.dry_run imports MP7 from this module.
from tools.mp5port.source import MP5  # noqa: E402

SOURCES = [MP7, MP5]


def main():
    port.run(SOURCES)


if __name__ == "__main__":
    main()
