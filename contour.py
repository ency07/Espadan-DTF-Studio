"""A solid outline around the design, so it stands out from the shirt."""
import numpy as np
from PIL import Image

from_hex = lambda value: tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
SPECK_MM = 2  # loose drops smaller than this get no outline of their own


def margin(mm, px_per_mm):
    """Pixels the outline adds on each side."""
    return max(1, round(mm * px_per_mm)) if mm > 0 else 0


def _grow(mask, radius):
    """Round dilation of a boolean image."""
    h, w = mask.shape
    total = np.zeros((h, w + 1), np.int32)
    np.cumsum(mask, axis=1, out=total[:, 1:])
    out = np.zeros_like(mask)
    x = np.arange(w)
    for dy in range(-radius, radius + 1):
        reach = int((radius * radius - dy * dy) ** .5 + .5)
        row = total[:, np.minimum(x + reach + 1, w)] > total[:, np.maximum(x - reach, 0)]
        if dy >= 0:
            out[dy:] |= row[:h - dy]
        else:
            out[:h + dy] |= row[-dy:]
    return out


def apply(image, mm, color, px_per_mm, cell_px=0):
    """Return the art on a bigger canvas with the outline around it.

    cell_px is the screen size: gaps between dots up to that size count as part of the design.
    """
    pad = margin(mm, px_per_mm)
    if not pad:
        return image
    art = image.convert('RGBA')
    size = (art.width + 2 * pad, art.height + 2 * pad)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    canvas.paste(art, (pad, pad))
    # The shape is worked out small: the outline is wide, so this stays smooth and fast.
    scale = min(1.0, 14 / pad, 1400 / max(size))
    small_size = (max(1, round(size[0] * scale)), max(1, round(size[1] * scale)))
    alpha = canvas.getchannel('A')
    shape = np.asarray(alpha.resize(small_size, Image.Resampling.BOX)) > 40
    close = max(1, round(max(cell_px, px_per_mm) * scale))
    shape = ~_grow(~_grow(shape, close), close)
    from halftone_core import HalftoneProcessor as H  # here to avoid a circular import
    solid = (shape * 255).astype(np.uint8)
    H._remove_small_components(solid, max(2, round((SPECK_MM * px_per_mm * scale) ** 2)))
    shape = solid > 0
    # Holes inside the design are not outlined.
    filled = ~H.connected_to_border(~shape)
    radius = max(1, round(pad * scale))
    ring = _grow(filled, radius)
    full = Image.fromarray((ring * 255).astype(np.uint8)).resize(size, Image.Resampling.BICUBIC)
    inner = Image.fromarray((filled * 255).astype(np.uint8)).resize(size, Image.Resampling.BICUBIC)
    ring = np.asarray(full) > 127
    # Only outside the design, reaching a hair under its edge so no gap shows.
    core = ~_grow(~(np.asarray(inner) > 127), 2)
    under = np.zeros((size[1], size[0], 4), np.uint8)
    under[ring & ~core] = from_hex(color) + (255,)
    result = Image.fromarray(under)
    result.alpha_composite(canvas)
    result.info.update(image.info)
    return result
