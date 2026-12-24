from functools import lru_cache

import numpy as np
from PIL import Image


@lru_cache(maxsize=2)
def grain_field(width, height, size):
    """A 0-255 screen of scattered grains about `size` pixels wide: no grid, no repeats.

    Noise with its slow variations taken out spreads evenly instead of clumping. The seed is
    fixed, so the same art always gives the same file.
    """
    cols, rows = max(1, round(width / size)), max(1, round(height / size))
    noise = np.random.RandomState(7).rand(rows, cols).astype(np.float32)
    around = sum(np.roll(noise, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
    detail = (noise - around).ravel()
    order = np.argsort(detail, kind='stable')
    levels = np.empty(detail.size, dtype=np.uint8)
    levels[order] = np.arange(detail.size, dtype=np.int64) * 256 // detail.size
    field = np.asarray(Image.fromarray(levels.reshape(rows, cols)).resize((width, height), Image.Resampling.BICUBIC))
    # Enlarging squeezes the levels toward the middle; spread them evenly again.
    count = np.bincount(field.ravel(), minlength=256)
    table = np.rint((np.cumsum(count) - count / 2) / field.size * 255).astype(np.uint8)
    return table[field]

def _cell(value):
    """Where a point falls inside its cell, from -1 to 1."""
    return (value / (2 * np.pi)) % 1 * 2 - 1


class PatternLibrary:
    @staticmethod
    def dot(x, y):
        
        return (np.sin(x) + np.cos(y)) / 2.0

    @staticmethod
    def line(x, y):
        
        return np.sin(x)

    @staticmethod
    def wave(x, y):
        # Engraving-style lines that undulate along their length.
        return np.sin(x + 1.2 * np.sin(y / 4.0))

    @staticmethod
    def square(x, y):
        
        return np.sin(x / np.sqrt(2)) * np.cos(y / np.sqrt(2))

    @staticmethod
    def cross(x, y):
       
        return np.maximum(np.sin(x), np.cos(y))

    @staticmethod
    def diamond(x, y):
        
        return np.abs(np.sin(x / 2)) + np.abs(np.cos(y / 2)) - 1.0

    @staticmethod
    def euclidean(x, y):
        
        return np.sqrt(np.sin(x / 2) ** 2 + np.cos(y / 2) ** 2) * np.sqrt(2) - 1

    @staticmethod
    def ellipse(x, y):
        
        return np.sqrt(np.sin(x / 2) ** 2 + (np.cos(y / 2) * 0.85) ** 2) * 2 / np.sqrt(1 + 0.85 ** 2) - 1

    @staticmethod
    def swell(x, y):
        # Engraving lines; the engine makes their width follow the tone of the art.
        return np.sin(x)

    @staticmethod
    def crosshatch(x, y):
        return np.minimum(np.sin(x), np.sin(y))

    @staticmethod
    def rings(x, y):
        # Circles around the origin, which the engine puts in the middle of the art.
        return np.sin(np.hypot(x, y))

    @staticmethod
    def brick(x, y):
        # Bricks twice as wide as tall, every other row shifted by half.
        row = np.floor(y / (2 * np.pi))
        u = (x / (4 * np.pi) + .5 * (row % 2)) % 1 - .5
        v = (y / (2 * np.pi)) % 1 - .5
        return np.maximum(np.abs(u), np.abs(v))

    @staticmethod
    def star(x, y):
        # Five-pointed star in each cell, one point up.
        u, v = _cell(x), _cell(y)
        return np.hypot(u, v) / (1 + .45 * np.cos(5 * np.arctan2(u, -v)))

    @staticmethod
    def latin(x, y):
        # Latin cross in each cell. Both bars grow from the crossing, set above the middle.
        u, v = _cell(x), _cell(y) + .3
        upright = np.maximum.reduce([np.abs(u) / .22, -v / .65, v / 1.25])
        bar = np.maximum(np.abs(u) / .65, np.abs(v) / .22)
        return np.minimum(upright, bar)

    @staticmethod
    def screen(name, x, y):
        """The shape as a 0-1 screen where a tone of N% covers N% of the area."""
        raw = getattr(PatternLibrary, name)(x, y)
        return np.interp(raw, _quantiles(name), _LEVELS)


_LEVELS = np.linspace(0.0, 1.0, 1025)


@lru_cache(maxsize=None)
def _quantiles(name):
    # Evenly spread sample points over many periods; same result on every machine.
    index = np.arange(1, 2 ** 18 + 1, dtype=np.float64)
    x = (index * 0.7548776662466927) % 1 * 1000 * np.pi
    y = (index * 0.5698402909980532) % 1 * 1000 * np.pi
    return np.quantile(getattr(PatternLibrary, name)(x, y), _LEVELS)


# Every shape the engine knows, and those that are never turned.
SHAPES = ('dot', 'line', 'square', 'cross', 'diamond', 'euclidean', 'ellipse', 'wave',
          'swell', 'crosshatch', 'rings', 'brick', 'star', 'latin', 'grain')
UPRIGHT = ('latin', 'star', 'rings', 'grain')
