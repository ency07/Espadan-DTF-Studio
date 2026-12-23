"""Wear over the whole art: dust, faded ink, cracks, scratches and fabric showing through.

It only lowers transparency; the screening that runs afterwards turns the soft
parts into printable dots. The pattern is drawn in millimetres, so the preview
and the printed file get the same marks.
"""
import numpy as np
from PIL import Image, ImageDraw

KINDS = ('none', 'dust', 'ink', 'cracks', 'scratches', 'weave', 'own')
# Share of the area removed at each strength.
SHARE = {'dust': (.05, .11, .2), 'ink': (.08, .16, .28), 'cracks': (.05, .09, .16), 'weave': (.09, .17, .27), 'own': (.08, .16, .28)}


def load_texture(kind, path):
    """The user's picture, when the wear is made from it."""
    if kind != 'own' or not path:
        return None
    with Image.open(path) as picture:
        picture.load()
        return picture.copy()


def _noise(rng, w, h, cell):
    """Smooth noise from 0 to 1 with blobs `cell` pixels wide."""
    cell = max(1.0, cell)
    cols, rows = int(w / cell) + 3, int(h / cell) + 3
    small = Image.fromarray((rng.random((rows, cols)) * 255).astype(np.uint8))
    big = small.resize((round(cols * cell), round(rows * cell)), Image.Resampling.BICUBIC).crop((0, 0, w, h))
    return np.asarray(big, np.float32) / 255


def _cells(rng, w, h, cell):
    """Distance to the border between irregular patches: small values are cracks."""
    cols, rows = int(w / cell) + 5, int(h / cell) + 5
    jitter_x = rng.random((rows, cols)).astype(np.float32)
    jitter_y = rng.random((rows, cols)).astype(np.float32)
    bend = [(_noise(rng, w, h, cell / 3) - .5) * .5 + (_noise(rng, w, h, cell / 9) - .5) * .18 for _ in range(2)]
    x = np.arange(w, dtype=np.float32)[None, :] / cell + bend[0] + 2
    y = np.arange(h, dtype=np.float32)[:, None] / cell + bend[1] + 2
    column = np.clip(x.astype(np.int32), 1, cols - 2)
    row = np.clip(y.astype(np.int32), 1, rows - 2)
    first = np.full((h, w), 9, np.float32)
    second = first.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = column + dx, row + dy
            distance = np.hypot(cx + jitter_x[cy, cx] - x, cy + jitter_y[cy, cx] - y)
            np.minimum(second, np.maximum(first, distance), out=second)
            np.minimum(first, distance, out=first)
    return second - first


def _field(kind, rng, w, h, mm):
    """How well each spot holds the ink; the weakest ones wear off first."""
    if kind == 'dust':
        return _noise(rng, w, h, 1.3 * mm) + .5 * _noise(rng, w, h, .6 * mm) + .5 * _noise(rng, w, h, 14 * mm)
    if kind == 'ink':
        # Plenty of fine grain, so the patches break into specks instead of solid holes.
        return _noise(rng, w, h, 30 * mm) + .4 * _noise(rng, w, h, 9 * mm) + 1.1 * _noise(rng, w, h, 1.1 * mm)
    if kind == 'cracks':
        return _cells(rng, w, h, 13 * mm)
    # Basket weave: short threads that lie flat and upright by turns.
    period = max(4.0, 1.8 * mm)
    x = np.arange(w, dtype=np.float32)[None, :] / period
    y = np.arange(h, dtype=np.float32)[:, None] / period
    flat = (x.astype(np.int32) + y.astype(np.int32)) % 2 == 0
    thread = np.where(flat, np.abs(np.sin(y * 2 * np.pi)), np.abs(np.sin(x * 2 * np.pi))).astype(np.float32)
    return thread * .8 + _noise(rng, w, h, 22 * mm) + .25 * _noise(rng, w, h, 3 * mm)


def _scratches(rng, w, h, amount, mm, area_cm2, scale):
    mask = Image.new('L', (w, h), 255)
    draw = ImageDraw.Draw(mask)
    lean = rng.uniform(0, np.pi)
    for _ in range(max(1, round(area_cm2 * (.2, .45, .85)[amount - 1] / scale))):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        angle = lean + rng.uniform(-.5, .5)
        length = rng.uniform(6, 45) * mm
        width = max(1, round(rng.uniform(.35, .9) * mm))
        middle = (x + np.cos(angle) * length / 2 + rng.normal(0, mm),
                  y + np.sin(angle) * length / 2 + rng.normal(0, mm))
        end = (x + np.cos(angle) * length, y + np.sin(angle) * length)
        draw.line([(x, y), middle, end], fill=0, width=width, joint='curve')
    return mask


def _own(texture, w, h, size, seed, invert):
    """The user's picture as a wear field. Its marks, dark or light, take the ink away."""
    if texture.mode in ('RGBA', 'LA', 'P'):
        texture = texture.convert('RGBA')
        paper = Image.new('RGBA', texture.size, 'white')
        paper.alpha_composite(texture)
        texture = paper
    tile_w = max(8, round(w * size / 100))
    tile_h = max(8, round(tile_w * texture.height / texture.width))
    gray = np.asarray(texture.convert('L').resize((tile_w, tile_h), Image.Resampling.LANCZOS), np.float32) / 255
    # A mostly black picture carries its marks in white.
    if (np.median(gray) < .5) != bool(invert):
        gray = 1 - gray
    low, high = np.percentile(gray, (.5, 99.5))
    if high - low > .08:
        gray = np.clip((gray - low) / (high - low), 0, 1)
    # Mirrored copies join without seams.
    block = np.block([[gray, gray[:, ::-1]], [gray[::-1], gray[::-1, ::-1]]])
    rng = np.random.default_rng(int(seed))
    top, left = (0, 0) if seed == 1 else (int(rng.integers(block.shape[0])), int(rng.integers(block.shape[1])))
    rows = (np.arange(h) + top) % block.shape[0]
    cols = (np.arange(w) + left) % block.shape[1]
    return block[rows[:, None], cols[None, :]].astype(np.float32)


def apply(image, kind='none', amount=2, size=100, seed=1, width_mm=280, texture=None, invert=False):
    """Return `image` worn down. `width_mm` is how wide it will be printed."""
    if kind not in KINDS:
        raise ValueError('Unknown wear.')
    if kind == 'none' or (kind == 'own' and texture is None):
        return image
    image = image.convert('RGBA')
    wide = max(1, round(width_mm))
    tall = max(1, round(width_mm * image.height / image.width / 2) * 2)
    pixels_per_mm = min(6.0, 1800 / wide, 4000 / tall)
    w, h = max(8, round(wide * pixels_per_mm)), max(8, round(tall * pixels_per_mm))
    scale = size / 100
    mm = pixels_per_mm * scale
    rng = np.random.default_rng([KINDS.index(kind), int(seed)])
    if kind == 'scratches':
        mask = _scratches(rng, w, h, amount, mm, wide * tall / 100, scale)
    else:
        field = _own(texture, w, h, size, seed, invert) if kind == 'own' else _field(kind, rng, w, h, mm)
        limit = np.quantile(field[::3, ::3], SHARE[kind][amount - 1])
        if kind == 'own':
            # Never eat the background of the picture, only what stands out from it.
            limit = min(limit, np.median(field[::3, ::3]) - .08)
        soft = max(float(field.std()) * .12, 1e-3)
        mask = Image.fromarray((np.clip((field - limit) / soft + .5, 0, 1) * 255).astype(np.uint8))
    mask = np.asarray(mask.resize(image.size, Image.Resampling.BILINEAR), np.uint16)
    result = np.asarray(image).copy()
    result[:, :, 3] = (result[:, :, 3] * mask + 127) // 255
    out = Image.fromarray(result)
    out.info = dict(image.info)
    return out
