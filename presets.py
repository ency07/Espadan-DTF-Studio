"""Portable, validated settings; presets never contain the source design."""
from halftone_library import SHAPES
import json
import math
import re
from pathlib import Path

DEFAULTS = dict(ink_reduction=0, reduction_target='all', knockout_black=False,
                knockout_white=False, black_tolerance=30, white_tolerance=30,
                knockout_garment=False, garment_color=None, garment_tolerance=30,
                clean_haze=False, haze_threshold=20, shadow_boost=0, min_dot_px=2,
                halftone_entire=False, dither_method=None, edge_only=False, choke_px=0, tone_floor=0, tone_invert=False,
                preserve_glow=False, protect_highlights=False, protect_details=False,
                glow_strength=75, highlight_strength=70, detail_strength=85,
                detail_width_mm=.35, tone_enabled=False, shadow_reduction=50,
                midtone_reduction=30, light_reduction=15, pattern_size=30, angle=22,
                shape_name='dot', alpha_halftone=True, antialias=True,
                print_size_enabled=False, print_width_cm=30., output_dpi=300,
                lpi_enabled=False, lpi=30., edge_style='none', edge_amount=2, edge_depth=100, edge_drop=100, wear_kind='none', wear_amount=2, wear_size=100, wear_seed=1, wear_texture_path=None, wear_invert=False, color_brightness=0, color_contrast=0, color_saturation=0, color_auto=False, contour_mm=0, contour_color='#ffffff', background='transparent', custom_mask_path=None, edge_shape_path=None,
                color_mode='normal', ink_count=4, ink_colors='', duo_dark='#1b1b3a', duo_light='#f2e6c9')

BUILTINS = {
    'Clean start': {},
    'Black fabric · breathable': dict(ink_reduction=25, knockout_black=True,
                                     protect_details=True, background='#000000'),
    'White fabric · breathable': dict(ink_reduction=25, knockout_white=True,
                                     protect_details=True, background='#ffffff'),
    'Glow & neon': dict(ink_reduction=25, preserve_glow=True, protect_highlights=True,
                        protect_details=True, tone_enabled=True, background='#000000'),
    'Fine text & linework': dict(ink_reduction=20, protect_details=True, detail_strength=95),
    'Colored garment · knockout': dict(knockout_garment=True, garment_color='#1f3a5f',
                                       garment_tolerance=35),
    'Haze cleanup': dict(clean_haze=True, haze_threshold=30, protect_details=True),
    'Soft shadows': dict(shadow_boost=60, protect_details=True),
    'Full halftone texture': dict(halftone_entire=True, ink_reduction=30,
                                  protect_details=True),
    'Noisy detail cleanup': dict(min_dot_px=3, clean_haze=True, haze_threshold=25,
                                 protect_details=True),
    'Euclidean dots': dict(shape_name='euclidean', pattern_size=28, angle=22,
                           ink_reduction=25, protect_details=True),
    'Ellipse dots': dict(shape_name='ellipse', pattern_size=28, angle=22,
                         ink_reduction=25, protect_details=True),
}
RANGES = dict(ink_reduction=(0, 100), black_tolerance=(0, 100), white_tolerance=(0, 100),
              garment_tolerance=(0, 100), haze_threshold=(0, 100), shadow_boost=(0, 100),
              min_dot_px=(1, 15), choke_px=(0, 3), tone_floor=(0, 100),
              glow_strength=(0, 100), highlight_strength=(0, 100), detail_strength=(0, 100),
              detail_width_mm=(.1, 2), shadow_reduction=(0, 100), midtone_reduction=(0, 100),
              light_reduction=(0, 100), pattern_size=(5, 100), angle=(0, 90),
              print_width_cm=(.1, 200), output_dpi=(72, 1200), lpi=(5, 120), edge_amount=(1, 3),
              edge_depth=(40, 200), edge_drop=(40, 250), wear_amount=(1, 3), wear_size=(50, 300), wear_seed=(1, 9999),
              color_brightness=(-50, 50), color_contrast=(-50, 50), color_saturation=(-50, 50), contour_mm=(0, 8), ink_count=(2, 8))
CHOICES = dict(reduction_target=('all', 'black', 'white', 'both'),
               shape_name=SHAPES + ('custom',),
               dither_method=(None, 'floyd-steinberg', 'bayer'),
               edge_style=('none', 'worn', 'vignette', 'brush', 'splatter', 'paper', 'smoke', 'round', 'frame', 'shape'),
               color_mode=('normal', 'inks', 'duo'),
               wear_kind=('none', 'dust', 'ink', 'cracks', 'scratches', 'weave', 'own'),
               background=('#000000', '#ffffff', 'transparent'))


def validate(config):
    if not isinstance(config, dict) or set(config) - set(DEFAULTS):
        raise ValueError('Preset contains unknown settings.')
    result = dict(DEFAULTS, **config)
    for key, value in result.items():
        if key in RANGES:
            low, high = RANGES[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'Invalid preset value: {key}')
            if isinstance(DEFAULTS[key], int) and not isinstance(DEFAULTS[key], bool) and value != int(value):
                raise ValueError(f'{key} must be a whole number.')
            if isinstance(DEFAULTS[key], int) and not isinstance(DEFAULTS[key], bool):
                result[key] = int(value)
        elif key in CHOICES:
            if value not in CHOICES[key]:
                raise ValueError(f'Invalid preset choice: {key}')
        elif isinstance(DEFAULTS[key], bool):
            if not isinstance(value, bool):
                raise ValueError(f'{key} must be true or false.')
        elif key in ('custom_mask_path', 'wear_texture_path', 'edge_shape_path') and value is not None and not isinstance(value, str):
            raise ValueError('Invalid custom mask path.')
        elif key == 'contour_color' and not (isinstance(value, str) and re.fullmatch('#[0-9a-fA-F]{6}', value)):
            raise ValueError('Invalid outline color.')
        elif key in ('duo_dark', 'duo_light') and not (isinstance(value, str) and re.fullmatch('#[0-9a-fA-F]{6}', value)):
            raise ValueError('Invalid duotone color.')
        elif key == 'ink_colors' and not (isinstance(value, str) and
                                          re.fullmatch('((#[0-9a-fA-F]{6})?,){0,7}(#[0-9a-fA-F]{6})?', value)):
            raise ValueError('Invalid ink colors.')
        elif key == 'garment_color' and value is not None and not (isinstance(value, str) and re.fullmatch('#[0-9a-fA-F]{6}', value)):
            raise ValueError('Invalid garment color.')
    return result


def load(path):
    if Path(path).stat().st_size > 1_000_000:
        raise ValueError('Preset file is too large.')
    document = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(document, dict) or document.get('format') != 'espadan-dtf-preset' or document.get('version') != 1:
        raise ValueError('This is not a supported Gedox DTF Studio preset.')
    return validate(document.get('settings'))


def save(path, config):
    document = dict(format='espadan-dtf-preset', version=1, settings=validate(config))
    Path(path).write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding='utf-8')
