"""Small samples of every style, rendered on a piece of the user's own art."""
import numpy as np
from PIL import Image
import edges
import wear
from halftone_core import HalftoneProcessor as H

SAMPLE_CM = 5.0
SAMPLE_DPI = 150


def busiest_square(image, side):
    """The square with the most going on, so the sample shows something."""
    scale = min(1.0, 240 / max(image.size))
    small = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))))
    pixels = np.asarray(small.convert('RGBA'), dtype=np.float32)
    value = pixels[:, :, :3].mean(axis=2) * pixels[:, :, 3] / 255
    window = max(1, min(round(side * scale), *value.shape))
    best, spot = -1.0, (0, 0)
    step = max(1, window // 3)
    for y in range(0, value.shape[0] - window + 1, step):
        for x in range(0, value.shape[1] - window + 1, step):
            tile = value[y:y + window, x:x + window]
            # Mostly drawing, with some variation: not an edge against empty background.
            score = (tile > 25).mean() ** 2 * (tile.std() + 8)
            if score > best:
                best, spot = score, (x, y)
    left = min(round(spot[0] / scale), image.width - side)
    top = min(round(spot[1] / scale), image.height - side)
    return image.crop((max(0, left), max(0, top), max(0, left) + side, max(0, top) + side))


def sample(source, args, width_cm):
    """Render a SAMPLE_CM piece exactly as it would look on a print of width_cm."""
    side = max(16, min(source.width, source.height, round(source.width * SAMPLE_CM / width_cm)))
    piece = busiest_square(source, side)
    shown_cm = width_cm * side / source.width
    args = dict(args, print_width_cm=shown_cm, output_dpi=SAMPLE_DPI, edge_only=False, choke_px=0, min_dot_px=2,
                edge_style='none')
    return H.process_image(piece, **args)


def finish_samples(source, amount, size=200, depth=100, drop=100, shape=None):
    """The whole art, small, with each edge finish: {finish: image}."""
    small = source.convert('RGBA')
    small.thumbnail((size, size * 2))
    result = {}
    for finish in edges.FINISHES:
        result[finish] = edges.apply(small, finish, amount, depth, drop, shape)
    return result


def wear_samples(source, width_cm, amount=2, size=100, seed=1, cm=8.0, pixels=200, texture=None):
    """A piece of the art, cm wide on the print, with each kind of wear: {kind: image}."""
    side = max(16, min(source.width, source.height, round(source.width * cm / width_cm)))
    piece = busiest_square(source.convert('RGBA'), side)
    shown_mm = width_cm * 10 * side / source.width
    piece = piece.resize((pixels * 2, pixels * 2), Image.Resampling.LANCZOS)
    return {kind: wear.apply(piece, kind, amount, size, seed, shown_mm).resize((pixels, pixels), Image.Resampling.LANCZOS)
            for kind in wear.KINDS if kind != 'own'} | {'own': _texture_thumb(texture, pixels)}


def _texture_thumb(path, pixels):
    """The loaded picture itself, so the button shows which one is in use."""
    picture = wear.load_texture('own', path)
    if picture is None:
        return Image.new('RGBA', (pixels, pixels), (128, 128, 128, 40))
    side = min(picture.size)
    return picture.crop((0, 0, side, side)).convert('RGBA').resize((pixels, pixels), Image.Resampling.LANCZOS)
