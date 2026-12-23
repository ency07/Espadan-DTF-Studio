from functools import lru_cache

import numpy as np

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
