"""Entry points for the browser version. Same engine as the desktop app, no Qt."""
import io
from PIL import Image, ImageOps
import presets
import sheet
import vector_prep
from halftone_core import HalftoneProcessor as H
from simple import FABRICS, STYLES

PREVIEW_DPI = 150
_state = {'source': None, 'designs': {}}


def _load(data):
    with Image.open(io.BytesIO(bytes(data))) as source:
        info = source.info.copy()
        image = ImageOps.exif_transpose(source).convert('RGBA')
    image.info.update(info)
    return image


def _png(image, dpi=None):
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', compress_level=3, **({'dpi': (dpi, dpi)} if dpi else {}))
    return buffer.getvalue()


def open_art(data):
    _state['source'] = _load(data)
    return {'width': _state['source'].width, 'height': _state['source'].height}


def config(options):
    """The same settings the desktop "step by step" panel applies."""
    values = dict(presets.DEFAULTS, **FABRICS[options['fabric']])
    values.update(STYLES[options['style']])
    values.update(print_size_enabled=True, print_width_cm=float(options['width_cm']),
                  edge_only=bool(options['edge_only']), choke_px=int(options['choke_px']),
                  garment_color=options.get('garment_color'))
    return presets.validate(values)


def render_args(c):
    """Translate a config into process_image arguments (mirrors main.py settings())."""
    direct = ('pattern_size', 'angle', 'shape_name', 'alpha_halftone', 'knockout_black', 'black_tolerance',
              'knockout_white', 'white_tolerance', 'knockout_garment', 'garment_color', 'garment_tolerance',
              'custom_mask_path', 'edge_only', 'choke_px', 'tone_floor', 'tone_invert', 'antialias',
              'min_dot_px', 'halftone_entire', 'dither_method', 'ink_reduction', 'reduction_target',
              'preserve_glow', 'protect_highlights', 'protect_details', 'glow_strength',
              'highlight_strength', 'detail_strength', 'clean_haze', 'haze_threshold', 'shadow_boost')
    args = {key: c[key] for key in direct}
    args['detail_radius'] = max(1, min(15, round(c['detail_width_mm'] / 25.4 * c['output_dpi'] / 2)))
    args['tone_reduction'] = ((c['shadow_reduction'], c['midtone_reduction'], c['light_reduction'])
                              if c['tone_enabled'] else None)
    args['output_dpi'] = c['output_dpi']
    args['print_width_cm'] = c['print_width_cm']
    args['lpi'] = c['lpi'] if c['lpi_enabled'] else None
    return args


def render(options, final):
    """Full 300 DPI when final; a faster, approximate 150 DPI otherwise."""
    args = render_args(config(options))
    if not final:
        args['output_dpi'] = PREVIEW_DPI
        args['choke_px'] = min(args['choke_px'], 1) if args['choke_px'] else 0
        args['min_dot_px'] = 2
    result = H.process_image(_state['source'], **args)
    return _png(result, args['output_dpi'])


def vector(options, shape):
    """Returns (png bytes, palette) for Vector Magic. shape is None for the clean version."""
    settings = config(options)
    clean = vector_prep.clean(_state['source'], settings)
    result = clean if shape is None else vector_prep.thick(_state['source'], settings, shape)
    return _png(result), [list(entry) for entry in vector_prep.palette(clean)]


def add_design(key, data):
    art = sheet.trim(_load(data))
    _state['designs'][key] = art
    return {'width': art.width, 'height': art.height}


def _plan(items, film_cm, length_cm, gap_mm):
    images, sizes = [], []
    for item in items:
        art = _state['designs'][item['key']]
        width = float(item['width_cm']) * 10
        for _ in range(int(item['copies'])):
            images.append(art)
            sizes.append((width, width * art.height / art.width))
    if not sizes:
        raise ValueError('Agrega al menos un diseño.')
    return images, sizes, sheet.pack(sizes, film_cm * 10, gap_mm, length_cm * 10)


def quote(items, film_cm, length_cm, gap_mm, price, margin):
    _, sizes, sheets = _plan(items, film_cm, length_cm, gap_mm)
    total, each, sale = sheet.costs(sheets, sizes, price, margin)
    rows, index = [], 0
    for item in items:
        if int(item['copies']) > 0:
            rows.append({'name': item['name'], 'width_cm': float(item['width_cm']),
                         'cost': each[index], 'sale': sale[index]})
            index += int(item['copies'])
    return {'sheets': len(sheets), 'meters': sum(s['length'] for s in sheets) / 1000,
            'total': total, 'rows': rows}


def sheet_png(items, film_cm, length_cm, gap_mm, number, mirror):
    images, _, sheets = _plan(items, film_cm, length_cm, gap_mm)
    return _png(sheet.render(sheets[number], images, film_cm * 10, mirror), sheet.DPI)
