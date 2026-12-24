"""Prepare a design for Vector Magic: no background, no fine screen, smooth edges.

Colors are deliberately not reduced for the clean output: Vector Magic uses the
blended edge pixels to place outlines, and lets you pick the palette there.
"""
import numpy as np
from PIL import Image
import color_adjust
import recolor
import contour
import edges
import wear
from halftone_core import HalftoneProcessor as H

THICK_SHAPES = ('line', 'wave', 'dot')


def _background_colors(settings):
    if settings.get('knockout_black'):
        yield (0, 0, 0), settings.get('black_tolerance', 30)
    if settings.get('knockout_white'):
        yield (255, 255, 255), settings.get('white_tolerance', 30)
    color = settings.get('garment_color')
    if settings.get('knockout_garment') and color:
        value = color.lstrip('#')
        yield tuple(int(value[i:i + 2], 16) for i in (0, 2, 4)), settings.get('garment_tolerance', 30)


def clean(image, settings):
    """Original colors and resolution, background removed."""
    art = image
    style = settings.get('edge_style', 'none')
    image = edges.apply(image, style, settings.get('edge_amount', 2), settings.get('edge_depth', 100),
                        settings.get('edge_drop', 100), edges.load_shape(style, settings.get('edge_shape_path')))
    width_mm = (settings['print_width_cm'] * 10 if settings.get('print_size_enabled')
                else image.width / settings.get('output_dpi', 300) * 25.4)
    image = wear.apply(image, settings.get('wear_kind', 'none'), settings.get('wear_amount', 2),
                       settings.get('wear_size', 100), settings.get('wear_seed', 1), width_mm,
                       wear.load_texture(settings.get('wear_kind'), settings.get('wear_texture_path')),
                       settings.get('wear_invert', False))
    source = np.asarray(image.convert('RGBA')).copy()
    for color, tolerance in _background_colors(settings):
        limit = max(1.0, tolerance * 2.55)
        distance = np.abs(source[:, :, :3].astype(np.int16) - color).max(axis=2)
        match = np.clip((limit - distance) / (limit * .4), 0, 1)
        if settings.get('edge_only'):
            match = match * H.connected_to_border((distance < limit) | (source[:, :, 3] == 0))
        source[:, :, 3] = np.rint(source[:, :, 3] * (1 - match)).astype(np.uint8)
    H._remove_small_components(source[:, :, 3], 9)
    painted = Image.fromarray(source)
    if settings.get('color_mode') == 'inks':
        gone = list(_background_colors(settings))
        painted = recolor.inks(painted, recolor.palette(art, settings.get('ink_count', 4), gone,
                               settings.get('edge_only'), H.connected_to_border), settings.get('ink_colors', ''))
    elif settings.get('color_mode') == 'duo':
        painted = recolor.duo(painted, settings.get('duo_dark', '#1b1b3a'), settings.get('duo_light', '#f2e6c9'),
                              color_adjust._levels(art))
    result = color_adjust.apply(painted, settings.get('color_brightness', 0), settings.get('color_contrast', 0),
                       settings.get('color_saturation', 0), settings.get('color_auto', False), art)
    return contour.apply(result, settings.get('contour_mm', 0), settings.get('contour_color', '#ffffff'),
                         result.width / width_mm)


def thick(image, settings, shape='line', cells_across=110, angle=45):
    """Coarse dots or lines, sized relative to the artwork so they trace well."""
    if shape not in THICK_SHAPES:
        raise ValueError('Unknown thick pattern.')
    base = clean(image, dict(settings, contour_mm=0))
    cell = max(8.0, base.width / cells_across)
    screened = H.process_image(base, shape_name=shape, pattern_size=cell, angle=angle,
                           halftone_entire=True, tone_floor=35, antialias=True,
                           tone_invert=bool(settings.get('knockout_white')), min_dot_px=3)
    width_mm = (settings['print_width_cm'] * 10 if settings.get('print_size_enabled')
                else base.width / settings.get('output_dpi', 300) * 25.4)
    return contour.apply(screened, settings.get('contour_mm', 0), settings.get('contour_color', '#ffffff'),
                         base.width / width_mm, cell)


def palette(image, count=6):
    """Main colors as (hex, percent), to type into Vector Magic's custom colors."""
    pixels = np.asarray(image.convert('RGBA')).reshape(-1, 4)
    solid = pixels[pixels[:, 3] >= 250][:, :3]
    if len(solid) == 0:
        return []
    step = max(1, len(solid) // 200_000)
    sample = Image.fromarray(solid[::step][None, :, :].copy(), 'RGB')
    quantized = sample.quantize(colors=count, method=Image.Quantize.MEDIANCUT)
    table = quantized.getpalette()
    total = quantized.width
    result = []
    for used, index in sorted(quantized.getcolors(), reverse=True):
        r, g, b = table[index * 3:index * 3 + 3]
        result.append((f'#{r:02X}{g:02X}{b:02X}', round(used * 100 / total)))
    return [entry for entry in result if entry[1] >= 1]
