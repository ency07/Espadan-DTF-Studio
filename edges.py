"""Edge finishes: break up the rectangle so a print does not look like a patch.

The finish only lowers transparency near the border of the art. The screening
that runs afterwards turns the soft parts into printable dots.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageOps

FINISHES = ('none', 'worn', 'vignette', 'brush', 'splatter', 'paper', 'smoke', 'round', 'frame', 'shape')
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


def _border(w, h):
    """Distance to the nearest side, as a fraction of the width."""
    y, x = np.ogrid[0:h, 0:w]
    return np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)).astype(np.float32) / w


def _paper(rng, w, h, amount, depth, drop):
    """A sheet torn by hand: a jagged cut with loose fibres along it."""
    reach = (.7, 1, 1.4)[amount - 1]
    tear = _noise(rng, w, h, 140) * .06 + _noise(rng, w, h, 30) * .035 + _noise(rng, w, h, 7) * .022
    left = _border(w, h) + (tear * reach - (.022, .042, .07)[amount - 1]) * depth
    fibres = np.clip((left / .016 + _noise(rng, w, h, 3) * 1.6 - .3) * 4, 0, 1)
    return np.where(left > 0, fibres, 0)


def _smoke(rng, w, h, amount, depth, drop):
    """The picture dissolves in curling wisps."""
    y, x = np.mgrid[0:h, 0:w]
    pull_x, pull_y = _noise(rng, w, h, 170) * 170, _noise(rng, w, h, 170) * 170  # bends the wisps
    curl_x = np.clip(x + pull_x + _noise(rng, w, h, 60) * 55, 0, w - 1).astype(np.intp)
    curl_y = np.clip(y + pull_y + _noise(rng, w, h, 60) * 55, 0, h - 1).astype(np.intp)
    wisps = (_noise(rng, w, h, 85) * 1.2 + _noise(rng, w, h, 34) * .5)[curl_y, curl_x]
    inset = (.07, .12, .19)[amount - 1]
    body = (_border(w, h) + _noise(rng, w, h, 190)[curl_y, curl_x] * .1 - inset * depth) / (.24 * depth) + .5
    fading = np.clip(body, 0, 1)
    mixed = fading + wisps * 1.7 * (fading * (1 - fading) * 2 + .03) * (body < 1.05)
    return np.clip(mixed, 0, 1) * np.clip(_border(w, h) / .012, 0, 1)


def _around(rng, width, rows, length, thick):
    """Streaks along a circle: the end of the strip meets its beginning."""
    count = width // length
    small = rng.random((rows // thick + 2, count))
    wrapped = np.concatenate([small[:, -3:], small, small[:, :3]], axis=1)
    image = Image.fromarray((wrapped * 255).astype(np.uint8))
    image = image.resize(((count + 6) * length, rows), Image.Resampling.BICUBIC)
    return np.asarray(image, np.float32)[:, 3 * length:3 * length + width] / 255 - .5


def _round(rng, w, h, amount, depth, drop):
    """One round brush stroke, dry towards the outside: the bristles follow the circle."""
    y, x = np.ogrid[0:h, 0:w]
    dx, dy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
    radius = np.hypot(dx, dy).astype(np.float32)
    turn = ((np.arctan2(dy, dx) / (2 * np.pi)) % 1 * 2047).astype(np.intp)
    wobble = _around(rng, 2048, 2, 256, 1)[0]  # a hand does not draw a perfect circle
    radius = radius + wobble[turn] * .1
    out = np.clip(radius * 340, 0, 511).astype(np.intp)
    bristles = (_around(rng, 2048, 512, 256, 7) * .9 + _around(rng, 2048, 512, 64, 3) * .55
                + _around(rng, 2048, 512, 16, 2) * .2) + .5
    limit = (1.03, .95, .85)[amount - 1] - (depth - 1) * .2
    dry = (radius - (limit - .1)) / .2  # 0 where the brush is loaded, 1 where it runs out
    mask = np.clip((bristles[out, turn] - dry) * 5 + .5, 0, 1)
    return np.where(dry <= 0, 1, np.where(dry >= 1, 0, mask))


def _frame(rng, w, h, amount, depth, drop):
    """A line all around, apart from the picture."""
    edge = _border(w, h)
    line = (.016, .026, .038)[amount - 1] * depth
    return np.where((edge >= line) & (edge < line * 1.7), 0, 1).astype(np.float32)


def _shape(shape, w, h, amount, depth):
    """The user's own silhouette, fitted to the art: its transparency, or else its dark parts."""
    picture = shape.convert('RGBA')
    ink = picture.getchannel('A')
    if ink.getextrema()[0] == 255:
        ink = ImageOps.invert(picture.convert('L'))
    box = ink.point(lambda v: 255 if v > 127 else 0).getbbox()
    mask = np.zeros((h, w), np.float32)
    if box is None:
        return mask + 1
    scale = (1.08, 1, .9)[amount - 1] * (1 - (depth - 1) * .25)
    fitted = ink.crop(box).resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.Resampling.BILINEAR)
    canvas = Image.new('L', (w, h), 0)
    canvas.paste(fitted, ((w - fitted.width) // 2, (h - fitted.height) // 2))
    return np.asarray(canvas, np.float32) / 255


def load_shape(style, path):
    """The picture for the 'shape' finish, or None when it is not needed."""
    if style != 'shape' or not path:
        return None
    with Image.open(path) as picture:
        return picture.convert('RGBA')


_MAKERS = dict(worn=_worn, vignette=_vignette, brush=_brush, splatter=_splatter,
               paper=_paper, smoke=_smoke, round=_round, frame=_frame)


def apply(image, style='none', amount=2, depth=100, drop=100, shape=None):
    """Return the art with the chosen finish. 'none' gives it back untouched.

    depth and drop are percentages: how far the finish bites in, and the size of
    the splatter drops.
    """
    if style not in FINISHES or amount not in (1, 2, 3):
        raise ValueError('Unknown edge finish.')
    if style == 'none' or (style == 'shape' and shape is None):
        return image
    result = image.convert('RGBA')
    alpha = result.getchannel('A')
    box = alpha.getbbox()  # a cut-out is finished around the figure, not the canvas
    if box is None:
        return result
    width, height = box[2] - box[0], box[3] - box[1]
    w = min(width, WORK_WIDTH)
    h = max(2, round(height * w / width))
    if style == 'shape':
        mask = _shape(shape, w, h, amount, depth / 100)
    else:
        mask = _MAKERS[style](np.random.default_rng(7), w, h, amount, depth / 100, drop / 100)
    mask = Image.fromarray(np.rint(mask * 255).astype(np.uint8)).resize((width, height), Image.Resampling.BILINEAR)
    part = np.asarray(alpha.crop(box), np.uint16) * np.asarray(mask, np.uint16) // 255
    alpha.paste(Image.fromarray(part.astype(np.uint8)), box[:2])
    result.putalpha(alpha)
    result.info.update(image.info)
    return result
