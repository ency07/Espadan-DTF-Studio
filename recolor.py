"""Repaint the ink with a few flat colors, or with two. Transparency is never touched."""
import numpy as np
from PIL import Image

SAMPLE_SIDE = 500
_WEIGHTS = np.array([.299, .587, .114])


def from_hex(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def palette(source, count, removed=(), edge_only=False, connected=None):
    """The main colors of the art, dark to light, as (r, g, b).

    removed lists (color, tolerance 0-100) that will be knocked out: they are not inks. The
    answer depends only on the art, so preview and export get the same inks.
    """
    small = source.convert('RGBA')
    small.thumbnail((SAMPLE_SIDE, SAMPLE_SIDE), Image.Resampling.NEAREST)
    pixels = np.asarray(small)
    keep = pixels[:, :, 3] > 127
    for color, tolerance in removed:
        near = np.abs(pixels[:, :, :3].astype(np.int16) - color).max(axis=2) < tolerance * 2.55
        if edge_only:  # only what reaches the border goes away
            near &= connected(near | (pixels[:, :, 3] == 0))
        keep &= ~near
    sample = pixels[keep][:, :3].astype(np.float32)
    if not len(sample):
        return []
    # Candidates: the colors the art really uses, with how much of each there is.
    keys, index, weight = np.unique(sample.astype(np.uint8) >> 3, axis=0, return_inverse=True, return_counts=True)
    found = np.stack([np.bincount(index.ravel(), sample[:, c], len(keys)) for c in range(3)], axis=1) / weight[:, None]
    # Start with the commonest, then each time the one the chosen inks serve worst.
    chosen = [found[np.argmax(weight)]]
    far = ((found - chosen[0]) ** 2).sum(axis=1)
    while len(chosen) < min(count, len(found)):
        chosen.append(found[np.argmax(far * np.sqrt(weight))])
        far = np.minimum(far, ((found - chosen[-1]) ** 2).sum(axis=1))
    centers = np.array(chosen)
    for _ in range(10):  # settle each ink in the middle of the colors it stands for
        nearest = ((found[:, None] - centers[None]) ** 2).sum(axis=2).argmin(axis=1)
        for i in range(len(centers)):
            mine = nearest == i
            if mine.any():
                centers[i] = np.average(found[mine], axis=0, weights=weight[mine])
    ordered = centers[np.argsort(centers @ _WEIGHTS)]
    return [tuple(int(round(float(v))) for v in color) for color in ordered]


def inks(image, colors, replacements=''):
    """Every pixel takes the nearest ink; an ink can be printed as another color."""
    if not colors:
        return image
    swaps = replacements.split(',') if replacements else []
    printed = [from_hex(swaps[i]) if i < len(swaps) and swaps[i] else color for i, color in enumerate(colors)]
    pad = 256 - len(colors)  # repeats of the last ink, so any of those indexes means the same
    lookup = Image.new('P', (1, 1))
    lookup.putpalette([v for color in list(colors) + [colors[-1]] * pad for v in color])
    result = image.convert('RGBA')
    alpha = result.getchannel('A')
    indexed = result.convert('RGB').quantize(palette=lookup, dither=Image.Dither.NONE)
    indexed.putpalette([v for color in printed + [printed[-1]] * pad for v in color])
    flat = indexed.convert('RGB')
    flat.putalpha(alpha)
    flat.info.update(image.info)
    return flat


def duo(image, dark, light, levels=None):
    """Shadows take one color, lights the other, the tones between are mixed.

    levels is (darkest, lightest) of the art, to use the whole run between both colors.
    """
    result = image.convert('RGBA')
    alpha = result.getchannel('A')
    tone = result.convert('L')
    low, high = levels or (0, 255)
    share = np.clip((np.arange(256) - low) / max(1, high - low), 0, 1)
    channels = [tone.point(np.rint(a + (b - a) * share).astype(int).tolist())
                for a, b in zip(from_hex(dark), from_hex(light))]
    mixed = Image.merge('RGBA', channels + [alpha])
    mixed.info.update(image.info)
    return mixed
