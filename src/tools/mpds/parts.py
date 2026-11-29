"""Bowser's Pinball Machine's part models (bmap_05 entries 17-35) as MP6 HSF files, for the board REL to load.

  python -m tools.mpds.parts [--passes N]   -> src/build/mpds/bmap_05_LZ/parts/<name>.hsf, one per PARTS row

Each part is converted by tools.mpds.board_hsf (scale 8, textures flip-baked and upscaled). A part's objects keep
their DS positions relative to the part's own origin, so the board code puts the part where the main board's null
anchor says (null_FL, null_PG, ...: table in docs/bowsers-pinball.md, multiply by board_hsf.SCALE).
Entries 16 (camera data), 22 and 23 (232 bytes, no names) are not converted.
"""
import sys

from tools.lib import hsf_write, mpds
from tools.mpds import board_hsf, mdlf

ARCHIVE = "data/bmap_05_LZ.bin"
# entry -> (file name, what it is); the names are the roles the REL will use
PARTS = {
    17: ("roulette_light_a", "Wheel of Wonder pedestal lights"),
    18: ("roulette_light_b", "Wheel of Wonder pedestal lights (second set)"),
    19: ("zero_flame", "Zero Flame effect"),
    21: ("plunger", "plunger and spring"),
    24: ("roulette_coin", "Wheel of Wonder coin"),
    25: ("cannon", "cannon barrel, rotating base, arrows and smoke"),
    26: ("slot_drum", "slot drum"),
    27: ("flippers", "left and right flippers with shadows"),
    28: ("cannon_green", "green-space cannon base and spring"),
    29: ("bumper", "bumper"),
    30: ("slot_machine", "slot machine body (the spinner)"),
    31: ("star_marker", "Star marker"),
    32: ("coin_box", "coin box (jackpot coins)"),
    33: ("hit_marker", "hit marker"),
    34: ("bowser_flame_a", "Bowser flame effect"),
    35: ("bowser_flame_b", "Bowser flame effect (second)"),
}


def convert_part(entries, entry, passes=2):
    """(HSF bytes, report) for one part entry; raises if the bytes don't read back."""
    name = PARTS[entry][0]
    model = mdlf.parse(dict(mpds.hbdf_chunks(entries[entry]))["MDLF"])
    blob, report = board_hsf.convert(model, name, passes)
    hsf_write.read(blob)
    return blob, report


def _model(entries, entry):
    return mdlf.parse(dict(mpds.hbdf_chunks(entries[entry]))["MDLF"])


def wheel_light(entries, passes=2):
    """The Wheel of Wonder's lit wedge (entry 18) as HSF, centred on the wheel and flat: the wedge is position 0
    (0 to 30 degrees clockwise from the top), so the board code turns it and tilts it like the wheel."""
    model = _model(entries, 18)
    root = next(o for o in model.objects if o.parent == -1)
    root.translate, root.rotate = (0.0, 0.0, 0.0), (0, 0, 0)    # the board code places and tilts it
    return board_hsf.convert(model, "wheel_light", passes)[0]


def wheel_coin(entries, passes=2):
    """The Bowser coin that marks the chosen section (entry 24), centred, standing in its x-y plane. The DS animates
    it from scale 0, so its node gets scale 1 here, and the effect quad beside it is dropped."""
    model = _model(entries, 24)
    for obj in model.objects:
        if obj.name == "m040effect":
            obj.draws = []
        elif obj.name == "bmap05m040":
            obj.translate, obj.scale = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
    return board_hsf.convert(model, "wheel_coin", passes)[0]


def slot_machine(entries, passes=2):
    """The spinner's arch and reel windows (entry 30) as HSF. Its objects hold their board positions."""
    return board_hsf.convert(_model(entries, 30), "slot_machine", passes)[0]


# The drum texture is a 16x128 strip of six coin piles. Which sixth (from the top of the stored image) shows each
# symbol: symbols 0-5 pay 10-60 coins by pile count (heap 10, then 2, 3, 4, 5 and the 8 stacks; the user's rule).
DRUM_BANDS = (5, 4, 3, 2, 1, 0)     # symbol k pays 10 * (k + 1): heap, 2, 3, 4, 5 and the 8 stacks
DRUM_ROWS = 21                      # rows of the strip a drum quad shows


def drum_row(symbol):
    return round(DRUM_BANDS[symbol] * 128 / 6)


def drum(entries, symbol, passes=2):
    """One face of a reel (entry 26) showing `symbol`, centred: the DS steps the quad's texture rows instead."""
    model = _model(entries, 26)
    for obj in model.objects:
        for draw in obj.draws:
            low = min(uv[1] for _, uv, _, _ in draw.vertices)
            draw.vertices = [(p, (uv[0], uv[1] - low + drum_row(symbol)), rgb, n)
                             for p, uv, rgb, n in draw.vertices]
    return board_hsf.convert(model, f"drum_{symbol}", passes)[0]


# The moving pieces of the events: name -> (entry, the objects drawn, the object whose origin becomes the model's, or
# None for the first drawn one). The board REL places and turns each piece about that origin.
PIECES = {
    "flipper_l": (27, ("FripperL",), None),
    "flipper_r": (27, ("FripperR",), None),
    "flipper_pin": (27, ("Fripper_Pin",), None),
    "plunger_head": (21, ("Blancjar_hand",), None),
    "plunger_spring": (21, ("Blancjar_spring",), None),
    "cannon_barrel": (25, ("Cannon_Barrel",), "Cannon_Rotate"),
    "cannon_wheels": (25, ("bmap05m050",), None),
    "cannon_arrows_off": (25, ("CN_ArrowLightOff",), None),
    "cannon_arrows_on": (25, ("CN_ArrowLightOn",), None),
    "cannon_smoke": (25, ("Kemuri01", "Kemuri02", "Kemuri03"), "kemuriEf"),
    "pad": (28, ("Ashiba", "Happenmass_under"), "CannonHappenmass"),
    "pad_spring": (28, ("Happen_spring",), None),
    "coin_box": (32, ("Fl_Coinbako",), None),
    "coin_ring": (32, ("Fl_Ef1",), None),
    "shell": (29, ("bmap05m100Bumper",), None),
    "zero": (19, ("zero00",), None),
    "fireball": (34, ("fire", "pPlane15", "main1"), "ef111"),
}


def piece(entries, name, passes=2):
    """One PIECES model as HSF. Other objects lose their geometry; the origin object and its parents lose their DS
    transforms (the REL applies its own); materials nothing draws are dropped."""
    entry, keep, origin = PIECES[name]
    model = _model(entries, entry)
    names = [o.name for o in model.objects]
    missing = [n for n in (*keep, origin or keep[0]) if n not in names]
    if missing:
        raise ValueError(f"entry {entry} has no object {missing}")
    index = names.index(origin or keep[0])
    while index != -1:
        obj = model.objects[index]
        obj.translate, obj.rotate, obj.scale = (0.0, 0.0, 0.0), (0, 0, 0), (1.0, 1.0, 1.0)
        index = obj.parent
    for obj in model.objects:
        if obj.name not in keep:
            obj.draws = []
    used = sorted({d.material for o in model.objects for d in o.draws})
    for obj in model.objects:
        for draw in obj.draws:
            draw.material = used.index(draw.material)
    model.materials = [model.materials[i] for i in used]
    blob = board_hsf.convert(model, name, passes)[0]
    hsf_write.read(blob)
    return blob


def main(argv):
    passes = int(argv[argv.index("--passes") + 1]) if "--passes" in argv else 2
    entries = mpds.read_archive(ARCHIVE)
    folder = board_hsf.OUT / "bmap_05_LZ" / "parts"
    folder.mkdir(parents=True, exist_ok=True)
    total = 0
    for entry, (name, what) in PARTS.items():
        blob, report = convert_part(entries, entry, passes)
        (folder / f"{name}.hsf").write_bytes(blob)
        total += len(blob)
        print(f"{entry:2d} {name:16s} {len(blob):7d} bytes  {report['triangles']:4d} triangles  {what}")
    print(f"{len(PARTS)} parts, {total} bytes in {folder}")


if __name__ == "__main__":
    main(sys.argv[1:])
