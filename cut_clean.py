"""Leaves no color of a removed background stuck to the drawing.

Taking a background away leaves behind the pixels that were a mix of paper and ink. On a shirt of
another color they print as a dotted line around every stroke. Only what hangs on to the removed
area is touched: the cleanup grows from it and stops at the first solid ink.
"""
import numpy as np
from PIL import Image, ImageFilter

REACH = 2.5        # pixels of the original file that a mixed rim can be wide
NEAR = 48          # this close to the paper color (0-255) is leftover paper
HALF = .55         # a pixel with less ink than this in its mix is paper, not drawing
FULL = .92         # from here on it is ink as it is
OFF_LINE = 30      # farther than this from the paper-to-ink line it is a color of its own
PALE = 130         # loose specks closer to the paper than this are its grain
DARK = 90          # a paper darker than this: its mixes are also the shading of the drawing
DIRECTIONS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1))
CHUNK = 200_000    # edge pixels looked at together, so memory stays flat on big prints


def _grown(mask, corners=True):
    """One pixel bigger: on the four sides, and on the diagonals too if asked."""
    out = mask.copy()
    out[1:] |= mask[:-1]
    out[:-1] |= mask[1:]
    across = out if corners else mask
    out[:, 1:] |= across[:, :-1].copy()
    out[:, :-1] |= across[:, 1:].copy()
    return out


def _spread(gone, through, steps):
    """Takes `gone` up to `steps` pixels into `through`, rounding the corners instead of squaring them."""
    for step in range(steps):
        gone = gone | (_grown(gone, step % 2 == 1) & through)
    return gone


def _strongest_nearby(rgb, opaque, paper, size):
    """Per block of size pixels, how far from the paper color the strongest ink around it is."""
    h, w = opaque.shape
    blocks = np.zeros(((h + size - 1) // size, (w + size - 1) // size), dtype=np.float32)
    for row in range(len(blocks)):
        band = rgb[row * size:(row + 1) * size].astype(np.float32) - paper
        far = np.sqrt((band ** 2).sum(axis=2)) * opaque[row * size:(row + 1) * size]
        far = np.pad(far.max(axis=0), (0, blocks.shape[1] * size - w))
        blocks[row] = far.reshape(-1, size).max(axis=1)
    around = np.pad(blocks, 2, mode='edge')
    return np.max([around[y:y + len(blocks), x:x + blocks.shape[1]] for y in range(5) for x in range(5)], axis=0)


def _ink_nearby(rgb, opaque, paper, spots, distances):
    """For each spot, how much ink its mix holds and the color of the ink it was mixed with.

    It looks around for a stronger ink whose line to the paper color passes through the spot.
    """
    h, w = opaque.shape
    ys, xs = np.divmod(spots, w)
    color = rgb[ys, xs].astype(np.float32) - paper
    share = np.ones(len(spots), dtype=np.float32)    # 1: nothing stronger to be mixed with
    ink = rgb[ys, xs].copy()
    for dy, dx in DIRECTIONS:
        for distance in distances:
            y = np.clip(ys + dy * distance, 0, h - 1)
            x = np.clip(xs + dx * distance, 0, w - 1)
            other = rgb[y, x].astype(np.float32) - paper
            length = (other ** 2).sum(axis=1)
            part = (color * other).sum(axis=1) / np.maximum(length, 1)
            off = np.sqrt(((color - part[:, None] * other) ** 2).sum(axis=1))
            mixed = opaque[y, x] & (length > 60 ** 2) & (off < OFF_LINE) & (part > 0) & (part < FULL)
            stronger = mixed & (part < share)
            share = np.where(stronger, part, share)
            ink[stronger] = rgb[y[stronger], x[stronger]]
    return share, ink


def apply(image, color, scale=1.0):
    """image: RGBA with the background already transparent. color: what that background was.

    scale: how many pixels of this image there are for each pixel of the original file.
    """
    from halftone_core import HalftoneProcessor as H
    pixels = np.array(image.convert('RGBA'))
    rgb, alpha = pixels[:, :, :3], pixels[:, :, 3]
    paper = np.asarray(color, dtype=np.float32)
    reach = max(2, min(16, round(REACH * scale)))
    opaque = alpha >= 128
    removed = ~opaque
    if not removed.any() or not opaque.any():
        return image

    # What hangs on to the removed area: the only place the cleanup may touch.
    zone = removed.copy()
    for _ in range(reach):
        zone = _grown(zone)
    zone &= opaque

    far = np.zeros(opaque.shape, dtype=np.uint8)
    for start in range(0, len(far), 256):
        far[start:start + 256] = np.abs(rgb[start:start + 256].astype(np.int16)
                                        - np.asarray(color, dtype=np.int16)).max(axis=2)

    # Look closer only where there can be a mix: not leftover paper, not already the strongest ink around.
    distances = sorted({max(1, round(reach * part)) for part in (.34, .8, 1.5)})
    block = max(1, distances[-1] // 2)
    strongest = _strongest_nearby(rgb, opaque, paper, block)
    spots = np.flatnonzero(zone & (far > NEAR))
    ys, xs = np.divmod(spots, opaque.shape[1])
    own = np.sqrt(((rgb[ys, xs].astype(np.float32) - paper) ** 2).sum(axis=1))
    spots = spots[own < FULL * strongest[ys // block, xs // block]]
    del ys, xs, own
    share = np.empty(len(spots), dtype=np.float32)
    ink = np.empty((len(spots), 3), dtype=np.uint8)
    for start in range(0, len(spots), CHUNK):
        part = slice(start, start + CHUNK)
        share[part], ink[part] = _ink_nearby(rgb, opaque, paper, spots[part], distances)

    leftover = (far <= NEAR) & zone
    mostly_paper = np.zeros(opaque.shape, dtype=bool)
    mostly_paper.ravel()[spots[share < HALF]] = True
    dark = np.dot(paper, (.299, .587, .114)) < DARK

    # Grow from the removed area through paper-like pixels; solid ink stops it.
    # On dark paper a dim pixel is as likely to be the shading of the drawing as leftover, so only
    # a sliver goes: about one pixel of the original file.
    steps = max(2, round(scale)) if dark else reach
    gone = _spread(removed, leftover | mostly_paper, steps)
    kept = ~gone

    # On light paper the mixed pixels that stay take the color of their ink. On dark paper they
    # keep theirs: they are dim, not dirty, and brightening them would outline the drawing.
    if not dark:
        mixed = (share >= HALF) & (share < FULL) & kept.ravel()[spots]
        rgb.reshape(-1, 3)[spots[mixed]] = ink[mixed]

    # A firm edge, without the loose teeth of an enlarged file.
    soft = Image.fromarray(np.where(kept, 255, 0).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(min(1.5, scale / 3)))
    kept &= np.asarray(soft) >= 128

    # Grain of the paper: tiny, pale, loose.
    starts, lengths, label = H._label_runs(kept)
    if len(starts):
        area = np.bincount(label, weights=lengths, minlength=len(label))
        sums = np.concatenate(([0], np.cumsum(far.ravel(), dtype=np.int64)))
        total = np.bincount(label, weights=sums[starts + lengths] - sums[starts], minlength=len(label))
        limit = max(12.0, (4 * scale) ** 2)
        grain = (area[label] < limit) & (total[label] / np.maximum(area[label], 1) < PALE)
        if grain.any():
            kept[H._select_pixels(kept.shape, starts, lengths, grain)] = False

    pixels[:, :, 3] = np.where(kept, 255, 0).astype(np.uint8)
    pixels[~kept] = 0
    result = Image.fromarray(pixels)
    result.info.update(image.info)
    return result
