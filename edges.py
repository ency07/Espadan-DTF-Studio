"""Edge finishes: break up the rectangle so a print does not look like a patch.

The finish only lowers transparency near the border of the art. The screening
that runs afterwards turns the soft parts into printable dots.
"""
import numpy as np
from PIL import Image, ImageDraw

FINISHES = ('none', 'worn', 'vignette', 'brush', 'splatter')
WORK_WIDTH = 1200  # the mask is drawn at this width, so preview and export match


def _noise(rng, w, h, cell):
    small = rng.random((h // cell + 2, w // cell + 2))
    image = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BICUBIC)
    return np.asarray(image, np.float32) / 255 - .5


def _worn(rng, w, h, amount, depth, drop):
    y, x = np.ogrid[0:h, 0:w]
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)).astype(np.float32) / w
    rough = _noise(rng, w, h, 110) * .16 + _noise(rng, w, h, 36) * .09 + _noise(rng, w, h, 8) * .05
    inset = (.025, .055, .095)[amount - 1]
    return np.clip((edge + (rough * (.6, 1, 1.4)[amount - 1] - inset) * depth) / .045, 0, 1)


def _vignette(rng, w, h, amount, depth, drop):
    y, x = np.ogrid[0:h, 0:w]
    radius = np.hypot((x - w / 2) / (w * .56), (y - h / 2) / (h * .54)).astype(np.float32)
    limit = (1.2, 1.08, .94)[amount - 1] - (depth - 1) * .2
    return np.clip((limit - radius + _noise(rng, w, h, 50) * .1) / .3, 0, 1)


def _streaks(rng, w, h, length, thick):
    """Noise stretched sideways, like the trail of bristles."""
    small = rng.random((h // thick + 2, w // length + 2))
    image = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BICUBIC)
    return np.asarray(image, np.float32) / 255 - .5


def _brush(rng, w, h, amount, depth, drop):
    """A dry brush dragged sideways: streaked sides, soft waves above and below."""
    y, x = np.ogrid[0:h, 0:w]
    sides = np.minimum(x, w - 1 - x).astype(np.float32) / w
    ends = np.minimum(y, h - 1 - y).astype(np.float32) / w
    strokes = _streaks(rng, w, h, 260, 55) * .13 + _streaks(rng, w, h, 110, 12) * .11 + _streaks(rng, w, h, 45, 4) * .09
    inset = (.03, .065, .11)[amount - 1]
    reach = (.6, 1, 1.35)[amount - 1]
    side = sides + (strokes * reach - inset) * depth
    end = ends + ((_noise(rng, w, h, 130) * .08 + _streaks(rng, w, h, 70, 5) * .06) * reach - inset * .7) * depth
    return np.clip(np.minimum(side, end) / .025 + .5, 0, 1)


def _splatter(rng, w, h, amount, depth, drop):
    """A torn border surrounded by drops."""
    core = _worn(rng, w, h, amount, depth, drop)
    mask = Image.fromarray((core * 255).astype(np.uint8))
    draw = ImageDraw.Draw(mask)
    reach = w * (.05, .09, .15)[amount - 1] * depth
    for _ in range((500, 900, 1400)[amount - 1]):
        along = rng.uniform(0, 2 * (w + h))
        deep = rng.uniform(.1, 1) * reach
        if along < w:
            cx, cy = along, deep
        elif along < w + h:
            cx, cy = w - deep, along - w
        elif along < 2 * w + h:
            cx, cy = along - w - h, h - deep
        else:
            cx, cy = deep, along - 2 * w - h
        r = (w * .002 + w * .012 * rng.random() ** 4) * drop
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    return np.asarray(mask, np.float32) / 255


_MAKERS = dict(worn=_worn, vignette=_vignette, brush=_brush, splatter=_splatter)


def apply(image, style='none', amount=2, depth=100, drop=100):
    """Return the art with the chosen finish. 'none' gives it back untouched.

    depth and drop are percentages: how far the finish bites in, and the size of
    the splatter drops.
    """
    if style not in FINISHES or amount not in (1, 2, 3):
        raise ValueError('Unknown edge finish.')
    if style == 'none':
        return image
    result = image.convert('RGBA')
    alpha = result.getchannel('A')
    box = alpha.getbbox()  # a cut-out is finished around the figure, not the canvas
    if box is None:
        return result
    width, height = box[2] - box[0], box[3] - box[1]
    w = min(width, WORK_WIDTH)
    h = max(2, round(height * w / width))
    mask = _MAKERS[style](np.random.default_rng(7), w, h, amount, depth / 100, drop / 100)
    mask = Image.fromarray(np.rint(mask * 255).astype(np.uint8)).resize((width, height), Image.Resampling.BILINEAR)
    part = np.asarray(alpha.crop(box), np.uint16) * np.asarray(mask, np.uint16) // 255
    alpha.paste(Image.fromarray(part.astype(np.uint8)), box[:2])
    result.putalpha(alpha)
    result.info.update(image.info)
    return result
