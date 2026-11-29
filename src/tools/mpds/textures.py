"""Prepare Mario Party DS textures for MP6: bake DS mirror-repeat, then upscale.

The DS draws textures with nearest filtering and has a mirrored-repeat mode; MP6 (hsfdraw.c LoadTexture) filters
bilinearly and only knows repeat or clamp. So:
  1. flip: a texture whose slot has flip S (or T) becomes twice as wide (tall): the original, then its mirror.
     UVs are divided by the new size, and plain repeat then gives exactly the DS mirrored tiling;
  2. upscale: a PNG in tools.lib.paths.MPDS_TEXTURES named "<texture name>.png" (or "<name>_flipS.png" etc.
     for the baked size) replaces the texture: drop AI- or hand-upscaled art there. Its size must be the baked
     size times a power of two. Otherwise the texture is upscaled with Scale2x (EPX) applied `passes` times,
     which keeps pixel-art edges sharp and lets bilinear filtering smooth only at the new scale. Edge pixels
     wrap around when the texture repeats, else they clamp.
"""
from PIL import Image, ImageOps

from tools.lib.paths import MPDS_TEXTURES


def bake_flip(image, flip_s, flip_t):
    if flip_s:
        wide = Image.new("RGBA", (image.width * 2, image.height))
        wide.paste(image, (0, 0))
        wide.paste(ImageOps.mirror(image), (image.width, 0))
        image = wide
    if flip_t:
        tall = Image.new("RGBA", (image.width, image.height * 2))
        tall.paste(image, (0, 0))
        tall.paste(ImageOps.flip(image), (0, image.height))
        image = tall
    return image


def scale2x(image, wrap_s=True, wrap_t=True):
    """One Scale2x (EPX) pass on an RGBA image."""
    w, h = image.size
    src = list(image.getdata()) if not hasattr(image, "get_flattened_data") else list(image.get_flattened_data())
    out = [None] * (4 * w * h)

    def at(x, y):
        x = x % w if wrap_s else min(max(x, 0), w - 1)
        y = y % h if wrap_t else min(max(y, 0), h - 1)
        return src[y * w + x]

    for y in range(h):
        for x in range(w):
            p = src[y * w + x]
            a, b, c, d = at(x, y - 1), at(x + 1, y), at(x - 1, y), at(x, y + 1)   # up, right, left, down
            e0 = a if c == a and c != d and a != b else p
            e1 = b if a == b and a != c and b != d else p
            e2 = c if d == c and d != b and c != a else p
            e3 = d if b == d and b != a and d != c else p
            row = 2 * y * 2 * w
            out[row + 2 * x], out[row + 2 * x + 1] = e0, e1
            out[row + 2 * w + 2 * x], out[row + 2 * w + 2 * x + 1] = e2, e3
    result = Image.new("RGBA", (2 * w, 2 * h))
    result.putdata(out)
    return result


def override_name(name, flip_s, flip_t):
    return name + ("_flipS" if flip_s else "") + ("_flipT" if flip_t else "") + ".png"


def prepare(name, image, flip_s, flip_t, repeat_s, repeat_t, passes=2, overrides=MPDS_TEXTURES):
    """(final RGBA image, baked width, baked height). UVs in DS texels divide by the baked size."""
    baked = bake_flip(image.convert("RGBA"), flip_s, flip_t)
    bw, bh = baked.size
    custom = overrides / override_name(name, flip_s, flip_t) if overrides else None
    plain = overrides / f"{name}.png" if overrides else None
    if custom and custom.exists():
        result = Image.open(custom).convert("RGBA")
    elif plain and plain.exists() and not (flip_s or flip_t):
        result = Image.open(plain).convert("RGBA")
    elif plain and plain.exists():
        art = Image.open(plain).convert("RGBA")
        factor = art.width // image.width
        result = bake_flip(art, flip_s, flip_t)
        bw, bh = bw, bh   # UVs still use the DS-texel baked size; the art only adds resolution
        if art.width != image.width * factor or art.height != image.height * factor:
            raise ValueError(f"{plain}: {art.size} is not {image.size} times a whole number")
    else:
        result = baked
        for _ in range(passes):
            result = scale2x(result, repeat_s or flip_s, repeat_t or flip_t)
        return result, bw, bh
    ratio_w, ratio_h = result.width / bw, result.height / bh
    if ratio_w != ratio_h or ratio_w < 1 or int(ratio_w) & (int(ratio_w) - 1) or ratio_w != int(ratio_w):
        raise ValueError(f"texture override for {name}: {result.size} is not {bw}x{bh} times a power of two")
    return result, bw, bh
