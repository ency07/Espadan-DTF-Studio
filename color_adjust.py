"""Brightness, contrast and color strength of the ink. Transparency is never touched."""
import numpy as np
from PIL import Image, ImageEnhance


def _levels(image):
    """Darkest and lightest visible tones, or None when there is nothing to stretch."""
    small = image.convert('RGBA')
    small.thumbnail((600, 600), Image.Resampling.NEAREST)
    pixels = np.asarray(small)
    visible = pixels[pixels[:, :, 3] > 127][:, :3]
    if len(visible) == 0:
        return None
    light = visible @ np.array([.299, .587, .114])
    low, high = np.percentile(light, (.5, 99.5))
    # A flat color stays as the user chose it.
    return None if high - low < 24 else (float(low), float(high))


def apply(image, brightness=0, contrast=0, saturation=0, auto=False, source=None):
    """Return the picture with new colors. brightness, contrast, saturation: -50 to 50.

    With auto, the tones of `source` (the art before screening) are stretched to use the whole range.
    """
    levels = _levels(source or image) if auto else None
    if not (brightness or contrast or saturation or levels):
        return image
    tones = np.arange(256, dtype=np.float32)
    if levels:
        tones = (tones - levels[0]) * 255 / (levels[1] - levels[0])
    tones = (tones - 128) * (1 + contrast / 100) + 128 + brightness * 2.55 * .6
    table = np.clip(np.rint(tones), 0, 255).astype(np.uint8).tolist()
    result = image.convert('RGBA')
    alpha = result.getchannel('A')
    rgb = result.convert('RGB').point(table * 3)
    if saturation:
        rgb = ImageEnhance.Color(rgb).enhance(1 + saturation / 100)
    rgb.putalpha(alpha)
    rgb.info.update(image.info)
    return rgb
