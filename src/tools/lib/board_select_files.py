"""data/mdparty.bin for every extra board: the one writer of that file (the board select's pictures and banners).

The file is rebuilt from the original each run, so every step that changes a board's art calls write() and write()
always produces all boards' files. Layout (apply_party_pages_patch.py names the file numbers):
  * files 0-253 are the vanilla ones; the twelve vanilla half-discs and the sun / moon (0x04-0x11) are re-encoded
    as C8 (select_art's docstring: memory);
  * file 254 is the empty-slot icon, then three files per extra board in EXTRA_BOARDS order: its octagon icon
    (day, night banks), its half-disc by day and by night;
  * each board's name is added as a bank to its slot's five banner files (0x32 + 5 * slot + language), so a
    slot's banner has one bank per board that sits in it (slot = index % 6, bank = 1 + index // 6).
A board takes its pictures from an art provider, `provider(icons, disc) -> BoardArt` (Pagoda Peak's is
tools/pagoda/board_art.py). A board with no provider yet gets the first provider's art, so the files always exist.
"""
from dataclasses import dataclass
from typing import Callable

from PIL import Image

from tools.lib import mpdata
from tools.lib.paths import DATA_ORIG, DATA_OUT
from tools.pagoda import select_art

MDPARTY = "mdparty.bin"


@dataclass(frozen=True)
class BoardArt:
    icon: Image.Image                       # the octagon picture, day (select_art.icon_picture)
    day: Image.Image                        # the half-disc by day
    night: Image.Image                      # ... and by night
    banner: Callable[[str, tuple], Image.Image]     # (language file, (w, h)) -> the board's name on the banner


def providers():
    """{board number: art provider} for every board whose art can be made on this machine: Pagoda Peak's needs the
    user's render (src/orig/pagoda_screens/, required), Bowser's Pinball Machine's the converted model's preview
    (tools.mpds.board_art), Koopa's Tycoon Town's the user's pictures (tools.koopa.board_art). A board left out gets the
    placeholder."""
    from tools.koopa import board_art as koopa
    from tools.mpds import board_art as pinball
    from tools.pagoda import board_art as pagoda

    found = {11: pagoda.art}            # always: its missing render is an error, as before
    if pinball.available():
        found[12] = pinball.art
    if koopa.available():
        found[13] = koopa.art
    return found


def write(pages, providers, language_files):
    """Write DATA_OUT/mdparty.bin. `pages` is apply_party_pages_patch, `providers` {board number: provider} and
    `language_files` the five languages' names in banner order (tools.pagoda.label.LABEL_FILES values)."""
    data, offsets = mpdata.read_archive(DATA_ORIG / MDPARTY)
    if len(offsets) != pages.MDPARTY_FILES:
        raise RuntimeError(f"{MDPARTY}: {len(offsets)} files, expected {pages.MDPARTY_FILES}")
    boards = pages.EXTRA_BOARDS
    expected = list(range(pages.MDPARTY_FILES, pages.NEW_FILES))
    if [pages.EMPTY_ICON] + [n for b in boards for n in (b.icon, b.disc_day, b.disc_night)] != expected:
        raise RuntimeError("apply_party_pages_patch.py's file numbers no longer match this writer's")

    disc = select_art.DISC_FILE
    blobs = {i: mpdata.read_file(data, offsets, i) for i in (*select_art.ICON_FILES, disc, disc + 1)}
    icons = [select_art.image(blobs[i]) for i in select_art.ICON_FILES]
    disc_image = select_art.image(blobs[disc])
    arts = {b.board_no: providers[b.board_no](icons, disc_image) for b in boards if b.board_no in providers}
    if not arts:
        raise RuntimeError("no board has art: pass a provider for at least one board")
    placeholder = arts[next(b.board_no for b in boards if b.board_no in arts)]

    icon_blob = blobs[select_art.ICON_FILES[0]]
    half, full = select_art.HALF, (0, 0, select_art.HALF, select_art.HALF)
    ew, eh = select_art.EMPTY_SIZE
    empty = select_art.empty_picture(icons).resize(select_art.EMPTY_SIZE, Image.LANCZOS)
    new = [select_art.c8_sprite(icon_blob, empty, [(0, 0, ew // 2, eh), (ew // 2, 0, ew // 2, eh)])]
    for b in boards:
        art = arts.get(b.board_no, placeholder)
        new += [select_art.c8_sprite(icon_blob, art.icon, [full, (half, 0, half, half)]),
                select_art.c8_sprite(blobs[disc], art.day, [full]),
                select_art.c8_sprite(blobs[disc + 1], art.night, [full])]

    # memory: the vanilla half-discs and sun / moon as C8 too (select_art's docstring)
    for number in select_art.VANILLA_DISCS:
        blob = mpdata.read_file(data, offsets, number)
        data, offsets = mpdata.replace_file(data, offsets, number,
                                            select_art.c8_sprite(blob, select_art.image(blob), [full]))
    for index, b in enumerate(boards):
        art = arts.get(b.board_no, placeholder)
        slot, page = index % pages.SLOTS, 1 + index // pages.SLOTS
        first = select_art.BANNER_FIRST + select_art.LANGUAGES * slot
        for language, language_file in enumerate(language_files):
            number = first + language
            blob = mpdata.read_file(data, offsets, number)
            if select_art.bank_count(blob) != page:
                raise RuntimeError(f"{MDPARTY} file {number:#x}: {select_art.bank_count(blob)} banks, expected {page}")
            banner = art.banner(language_file, select_art.bitmap(blob)[:2])
            data, offsets = mpdata.replace_file(data, offsets, number, select_art.add_bank(blob, banner))
    data, offsets = mpdata.append_files(data, offsets, new)
    out = DATA_OUT / MDPARTY
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"data/{MDPARTY}: board select files {pages.MDPARTY_FILES}-{pages.NEW_FILES - 1} for {len(boards)} "
          f"extra board(s) ({len(arts)} with their own art); half-discs "
          f"{select_art.VANILLA_DISCS[0]:#x}-{select_art.VANILLA_DISCS[-1]:#x} as C8")
