"""Entry points for the browser version. Same engine as the desktop app, no Qt."""
import contour
import cut_clean
import edges
import recolor
import io
import json
import os
import tempfile
import warnings
import zipfile
import numpy as np
from PIL import Image, ImageChops, ImageOps
import preflight
import presets
import previews
import sheet
import texts
import vector_prep
from halftone_core import HalftoneProcessor as H
from simple import FABRICS, FACTORY, STYLES

PREVIEW_DPI = 150
EDITOR_SIDE = 2000  # the cut-out tools work on a copy no larger than this
MASK_PATH = os.path.join(tempfile.gettempdir(), 'mi_forma.png')
TEXTURE_PATH = os.path.join(tempfile.gettempdir(), 'mi_textura.png')
SHAPE_PATH = os.path.join(tempfile.gettempdir(), 'mi_borde.png')
_state = {'source': None, 'designs': {}, 'mask': None, 'texture': None, 'zones': [], 'shape': None,
          'cut_color': None}

# The screen of each marked zone: angle per shape, lines per inch per size.
ZONE_ANGLES = {'solid': 0, 'dot': 22, 'line': 45, 'square': 45, 'diamond': 45,
               'swell': 45, 'crosshatch': 45, 'rings': 0, 'brick': 0, 'star': 0, 'latin': 0, 'grain': 0}
ZONE_SIZES = {'grueso': 15, 'medio': 25, 'fino': 35}
ZONE_LIMIT = 6
# Above these the screen (above all on a phone) freezes or runs out of memory.
PIXEL_LIMIT = 80_000_000
PIECE_LIMIT = 300


def _load(data):
    data = bytes(data)
    try:
        with warnings.catch_warnings():  # the size is judged right here
            warnings.simplefilter('ignore', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as header:  # only reads the size
                huge = header.width * header.height > PIXEL_LIMIT
    except Image.DecompressionBombError:
        huge = True
    if huge:
        raise ValueError(f'La imagen es demasiado grande (más de {PIXEL_LIMIT // 1_000_000} megapíxeles). '
                         'Redúcela antes de abrirla.')
    return H.load_image(io.BytesIO(data))


def _png(image, dpi=None):
    buffer = io.BytesIO()
    options = {'dpi': (dpi, dpi)} if dpi else {}
    if image.info.get('icc_profile'):
        options['icc_profile'] = image.info['icc_profile']
    image.save(buffer, 'PNG', compress_level=3, **options)
    return buffer.getvalue()


def open_art(data):
    _state['zones'], _state['cut_color'] = [], None
    _state['source'] = _state['original'] = _load(data)
    return {'width': _state['source'].width, 'height': _state['source'].height}


def editor_pixels():
    """Raw RGBA of the untouched art, sized for the cut-out tools."""
    image = _state['original'].copy()
    image.thumbnail((EDITOR_SIDE, EDITOR_SIDE), Image.Resampling.LANCZOS)
    return {'width': image.width, 'height': image.height, 'data': image.tobytes()}


def add_zone(width, height, data):
    """Another part of the art (255 in the mask) with its own screen. Returns how many there are."""
    zone = Image.frombytes('L', (width, height), bytes(data))
    if zone.getbbox():
        if len(_state['zones']) >= ZONE_LIMIT:
            raise ValueError(f'Ya hay {ZONE_LIMIT} zonas. Quita una para marcar otra.')
        _state['zones'].append(zone)
    return len(_state['zones'])


def remove_zone(number):
    del _state['zones'][int(number)]
    return len(_state['zones'])


def zone_choices(options):
    """(shape, size) chosen for each marked zone, in order."""
    chosen = options.get('zones') or []
    result = []
    for index in range(len(_state['zones'])):
        pick = chosen[index] if index < len(chosen) else {}
        shape, size = pick.get('shape') or 'line', pick.get('size') or 'medio'
        if shape not in ZONE_ANGLES or size not in ZONE_SIZES:
            raise ValueError('Esa trama de zona no existe.')
        result.append((shape, size))
    return result


def zone_args(options):
    if not _state['zones']:
        return {}
    return {'zones': [(mask, shape, ZONE_SIZES[size], ZONE_ANGLES[shape])
                      for mask, (shape, size) in zip(_state['zones'], zone_choices(options))]}


def set_cut(width, height, data):
    """Make transparent what the user removed (255 in the mask). Always starts from the untouched art."""
    original = _state['original']
    removed = Image.frombytes('L', (width, height), bytes(data))
    if not removed.getbbox():
        _state['source'], _state['cut_color'] = original, None
        return False
    if removed.size != original.size:
        removed = removed.resize(original.size, Image.Resampling.BILINEAR)
    result = original.copy()
    result.putalpha(ImageChops.multiply(original.getchannel('A'), ImageOps.invert(removed)))
    _state['source'], _state['cut_color'] = result, _background_color(original, removed)
    return True


def _background_color(original, removed):
    """The color of what was removed when it was a plain background, or None."""
    pixels = np.asarray(original).reshape(-1, 4)[np.asarray(removed).ravel() >= 128]
    pixels = pixels[::max(1, len(pixels) // 200_000)]
    pixels = pixels[pixels[:, 3] > 0, :3].astype(np.int16)
    if not len(pixels):
        return None
    color = np.median(pixels, axis=0).astype(np.int16)
    alike = np.abs(pixels - color).max(axis=1) <= 40
    return tuple(int(c) for c in color) if alike.mean() >= .7 else None


def _cut_args(options):
    """Asks the engine to leave no color of the removed background around the drawing."""
    if _state['cut_color'] is None or not options.get('clean_rim', True):
        return {}
    return {'cut_color': _state['cut_color']}


def config(options):
    """The "step by step" choices, plus whatever was changed in the advanced panel."""
    values = dict(presets.DEFAULTS, **FABRICS[options['fabric']])
    values.update(STYLES[options['style']])
    values.update(print_size_enabled=True, print_width_cm=float(options['width_cm']),
                  edge_only=bool(options['edge_only']), choke_px=int(options['choke_px']),
                  garment_color=options.get('garment_color'),
                  edge_style=options.get('edge_style', 'none'), edge_amount=int(options.get('edge_amount', 2)),
                  edge_depth=int(options.get('edge_depth', 100)), edge_drop=int(options.get('edge_drop', 100)),
                  wear_kind=options.get('wear_kind', 'none'), wear_amount=int(options.get('wear_amount', 2)),
                  wear_size=int(options.get('wear_size', 100)), wear_seed=int(options.get('wear_seed', 1)),
                  wear_invert=bool(options.get('wear_invert', False)),
                  color_brightness=int(options.get('color_brightness', 0)),
                  color_contrast=int(options.get('color_contrast', 0)),
                  color_saturation=int(options.get('color_saturation', 0)),
                  color_auto=bool(options.get('color_auto', False)),
                  contour_mm=int(options.get('contour_mm', 0)),
                  contour_color=str(options.get('contour_color', '#ffffff')),
                  color_mode=options.get('color_mode', 'normal'), ink_count=int(options.get('ink_count', 4)),
                  ink_colors=str(options.get('ink_colors', '')),
                  duo_dark=str(options.get('duo_dark', '#1b1b3a')), duo_light=str(options.get('duo_light', '#f2e6c9')))
    # The width on screen always wins: a saved preset must not change it unseen.
    values.update({key: value for key, value in (options.get('advanced') or {}).items()
                   if key not in ('print_width_cm', 'print_size_enabled')})
    values['custom_mask_path'] = _state['mask']
    values['wear_texture_path'] = _state['texture']
    values['edge_shape_path'] = _state['shape']
    return presets.validate(values)


def spec():
    """Everything the screen needs to draw itself."""
    return {'controls': texts.CONTROLS, 'groups': texts.GROUPS, 'styles': texts.STYLE_HELP,
            'recipes': texts.RECIPES, 'factory': FACTORY, 'guide': texts.GUIDE,
            'finishes': [list(entry) for entry in texts.FINISHES], 'amounts': [list(entry) for entry in texts.AMOUNTS],
            'wears': [list(entry) for entry in texts.WEARS],
            'help': {'fabric': texts.FABRIC_HELP, 'edge': texts.EDGE_HELP,
                     'width': texts.WIDTH_HELP, 'choke': texts.CHOKE_HELP, 'finish': texts.FINISH_HELP}}


def values(options):
    """Current value of every setting and the plain-words summary."""
    c = config(options)
    summary = texts.summary(c)
    summary += [f'Zona {number}: {texts.ZONE_SUMMARY[shape]}.' for number, (shape, _) in enumerate(zone_choices(options), 1)]
    return {'values': c, 'summary': summary, 'mask': _state['mask'] is not None}


def recipe(name):
    """The settings a ready-made recipe changes."""
    return dict(presets.BUILTINS[name])


def set_mask(data):
    """Custom pattern shape: black prints, white leaves a gap."""
    _load(data).save(MASK_PATH, 'PNG')
    _state['mask'] = MASK_PATH
    return True


def set_texture(data):
    """The user's own picture to wear the art with."""
    picture = _load(data)
    picture.thumbnail((2400, 2400))
    picture.save(TEXTURE_PATH, 'PNG')
    _state['texture'] = TEXTURE_PATH
    return True


def clear_texture():
    _state['texture'] = None
    return True


def set_edge_shape(data):
    """The user's own silhouette for the edge."""
    picture = _load(data)
    picture.thumbnail((2000, 2000))
    picture.save(SHAPE_PATH, 'PNG')
    _state['shape'] = SHAPE_PATH
    return True


def clear_edge_shape():
    _state['shape'] = None
    return True


def ink_palette(options):
    """The inks the art is reduced to, dark to light, before any swap."""
    c = config(options)
    gone = list(vector_prep._background_colors(c))
    colors = recolor.palette(_state['source'], c['ink_count'], gone, c['edge_only'], H.connected_to_border)
    return ['#%02x%02x%02x' % color for color in colors]


def usable(sets):
    """For each preset's advanced settings, whether the engine accepts them."""
    result = []
    for advanced in sets:
        try:
            presets.validate(advanced or {})
            result.append(True)
        except (ValueError, TypeError):
            result.append(False)
    return result


def save_preset(options):
    """Same file format as the desktop program."""
    c = config(options)
    c['custom_mask_path'] = c['wear_texture_path'] = c['edge_shape_path'] = None
    document = dict(format='espadan-dtf-preset', version=1, settings=c)
    return json.dumps(document, ensure_ascii=False, indent=2).encode('utf-8')


def load_preset(data):
    document = json.loads(bytes(data).decode('utf-8'))
    if not isinstance(document, dict) or document.get('format') != 'espadan-dtf-preset' or document.get('version') != 1:
        raise ValueError('Ese archivo no es una configuración de Gedox DTF Studio.')
    settings = presets.validate(document.get('settings'))
    settings.pop('custom_mask_path')
    settings.pop('wear_texture_path')
    settings.pop('edge_shape_path')
    settings.pop('background')
    return settings


def thumbnails(options):
    """One sample per style, cut from the user's art."""
    result = []
    for name in STYLES:
        chosen = dict(options, style=name, advanced={})
        args = render_args(config(chosen))
        args['custom_mask_path'] = None
        piece = previews.sample(_state['source'], dict(args, **_cut_args(options)), float(options['width_cm']))
        result.append([name, _png(piece)])
    return result


def finishes(options):
    """The open art, small, with each edge finish."""
    shown = previews.finish_samples(_state['source'], int(options.get('edge_amount', 2)),
                                    depth=int(options.get('edge_depth', 100)), drop=int(options.get('edge_drop', 100)),
                                    shape=edges.load_shape('shape', _state['shape']))
    return [[name, _png(image)] for name, image in shown.items()]


def wears(options):
    """A piece of the open art with each kind of wear."""
    shown = previews.wear_samples(_state['source'], float(options['width_cm']), int(options.get('wear_amount', 2)),
                                  int(options.get('wear_size', 100)), int(options.get('wear_seed', 1)),
                                  texture=_state['texture'])
    return [[name, _png(image)] for name, image in shown.items()]


def render_args(c):
    """Translate a config into process_image arguments (mirrors main.py settings())."""
    direct = ('pattern_size', 'angle', 'shape_name', 'alpha_halftone', 'knockout_black', 'black_tolerance',
              'knockout_white', 'white_tolerance', 'knockout_garment', 'garment_color', 'garment_tolerance',
              'custom_mask_path', 'edge_only', 'choke_px', 'tone_floor', 'tone_invert', 'antialias',
              'min_dot_px', 'halftone_entire', 'dither_method', 'ink_reduction', 'reduction_target',
              'preserve_glow', 'protect_highlights', 'protect_details', 'glow_strength',
              'highlight_strength', 'detail_strength', 'clean_haze', 'haze_threshold', 'shadow_boost',
              'edge_style', 'edge_amount', 'edge_depth', 'edge_drop', 'edge_shape_path',
              'color_mode', 'ink_count', 'ink_colors', 'duo_dark', 'duo_light',
              'wear_kind', 'wear_amount', 'wear_size', 'wear_seed',
              'wear_texture_path', 'wear_invert',
              'color_brightness', 'color_contrast', 'color_saturation', 'color_auto',
              'contour_mm', 'contour_color')
    args = {key: c[key] for key in direct}
    args['detail_radius'] = max(1, min(15, round(c['detail_width_mm'] / 25.4 * c['output_dpi'] / 2)))
    args['tone_reduction'] = ((c['shadow_reduction'], c['midtone_reduction'], c['light_reduction'])
                              if c['tone_enabled'] else None)
    args['output_dpi'] = c['output_dpi']
    args['print_width_cm'] = c['print_width_cm']
    args['lpi'] = c['lpi'] if c['lpi_enabled'] else None
    return args


def render(options, final, show_removed=False, tiff=False):
    """Full resolution when final; a faster, approximate version otherwise."""
    args = render_args(config(options))
    if args['shape_name'] == 'custom' and not args['custom_mask_path'] and not args['dither_method']:
        raise ValueError('Sube tu forma en Ajustes avanzados, o elige otra forma.')
    if args['lpi'] and args['lpi'] > args['output_dpi'] / 3:
        raise ValueError('La trama es demasiado fina para esa calidad. Baja la finura o sube los DPI.')
    if not final:
        dpi = max(PREVIEW_DPI, int(np.ceil((args['lpi'] or 0) * 3)))
        dpi = min(dpi, args['output_dpi'])
        args['pattern_size'] *= dpi / args['output_dpi']
        args['output_dpi'] = dpi
        args['choke_px'] = min(args['choke_px'], 1)
        args['min_dot_px'] = min(args['min_dot_px'], 2)
    result = H.process_image(_state['source'], **args, **_cut_args(options), **zone_args(options))
    if show_removed:
        pad = contour.margin(args['contour_mm'], args['output_dpi'] / 25.4)
        inside = (result.width - 2 * pad, result.height - 2 * pad)
        before = Image.new('L', result.size)
        before.paste(_state['original'].getchannel('A').resize(inside, Image.Resampling.LANCZOS), (pad, pad))
        before = np.asarray(before)
        pixels = np.asarray(result).copy()
        removed = (before > 0) & (pixels[:, :, 3].astype(np.int16) + 10 < before)
        pixels[removed] = (255, 60, 60, 255)
        result = Image.fromarray(pixels)
    if tiff:
        buffer = io.BytesIO()
        result.save(buffer, 'TIFF', compression='tiff_lzw', dpi=(args['output_dpi'],) * 2)
        return buffer.getvalue()
    return _png(result, args['output_dpi'])


def check(options):
    """Problems of the art at its printed size, plus a picture with them marked."""
    problems, marked = preflight.check(_state['source'], dict(render_args(config(options)), **_cut_args(options),
                                                          **zone_args(options)))
    return {'problems': problems, 'png': _png(marked) if problems else None}


def other_art(options, data):
    """Another art with the same settings. The open art and its marks stay as they were."""
    image = _load(data)
    kept = {key: _state.get(key) for key in ('source', 'original', 'zones', 'cut_color')}
    _state.update(source=image, original=image, zones=[], cut_color=None)
    try:
        options = dict(options, zones=[], ink_colors='')  # marks and swapped inks belong to one art
        problems = check(options)['problems']
        return {'png': render(options, True), 'width': image.width, 'problems': [p['text'] for p in problems]}
    finally:
        _state.update(kept)


def zip_files(names, sizes, data):
    """One ZIP with several files; data is all of them one after another."""
    data = bytes(data)
    buffer, used, start = io.BytesIO(), {}, 0
    with zipfile.ZipFile(buffer, 'w') as archive:  # stored as they are: PNGs are already compressed
        for name, size in zip(names, sizes):
            stem, extension = os.path.splitext(name)
            used[name] = used.get(name, 0) + 1
            archive.writestr(f'{stem} ({used[name]}){extension}' if used[name] > 1 else name,
                             data[start:start + size])
            start += size
    return buffer.getvalue()


def test_strip():
    return _png(preflight.test_strip(), 300)


def original():
    """The art as it came, sized for the screen, to compare."""
    image = _state['original'].copy()
    image.thumbnail((1600, 1600))
    return _png(image)


def vector(options, shape):
    """Returns (png bytes, palette) for Vector Magic. shape is None for the clean version."""
    settings = config(options)
    source = _state['source']
    if _cut_args(options):
        source = cut_clean.apply(source, _state['cut_color'])
    clean = vector_prep.clean(source, settings)
    result = clean if shape is None else vector_prep.thick(source, settings, shape)
    return _png(result), [list(entry) for entry in vector_prep.palette(clean)]


THUMB_SIDE = 700  # enough to look at the sheet on screen
STALE = 'El acomodo a mano ya no coincide con los diseños. Vuelve al acomodo automático.'


def add_design(key, data):
    """Keep the design compressed: a dozen full-size ones would not fit in a phone's memory."""
    source = _load(data)
    art = sheet.trim(source)
    thumb = art.copy()
    thumb.thumbnail((THUMB_SIDE, THUMB_SIDE))
    _state['designs'][key] = {'png': _png(art), 'size': art.size, 'thumb': thumb}
    return {'width': art.width, 'height': art.height, 'width_cm': sheet.natural_width_cm(source, art)}


def remove_design(key):
    _state['designs'].pop(key, None)
    return True


def thumb(key):
    return _png(_state['designs'][key]['thumb'])


def _by_hand(keys, sizes, manual, film, length):
    """The sheets as the user arranged them: manual is one list of {key, x, y, turned} per sheet, in mm."""
    waiting = {}
    for index, key in enumerate(keys):
        waiting.setdefault(key, []).append(index)
    sheets = []
    for page in manual:
        placed = []
        for piece in page:
            if not waiting.get(piece['key']):
                raise ValueError(STALE)
            index = waiting[piece['key']].pop(0)
            w, h = sizes[index]
            turned = bool(piece['turned'])
            if turned:
                w, h = h, w
            if w > film + 1e-6 or h > length + 1e-6:
                raise ValueError(f'Un diseño de {w / 10:.1f} × {h / 10:.1f} cm no cabe así en la hoja.')
            x, y = min(max(0.0, float(piece['x'])), film - w), min(max(0.0, float(piece['y'])), length - h)
            placed.append((index, x, y, w, h, turned))
        if placed:
            sheets.append({'length': max(y + h for _, _, y, _, h, _ in placed), 'items': placed})
    if any(waiting.values()):
        raise ValueError(STALE)
    return sheets


def _crowded(placed):
    """Which of the placed designs sit on top of another one."""
    bad = set()
    for i, (_, x, y, w, h, _) in enumerate(placed):
        for j, (_, a, b, c, d, _) in enumerate(placed[:i]):
            if x < a + c - .01 and a < x + w - .01 and y < b + d - .01 and b < y + h - .01:
                bad.update((i, j))
    return sorted(bad)


def _plan(items, film_cm, length_cm, gap_mm, manual=None):
    total = sum(int(item['copies']) for item in items)
    if total > PIECE_LIMIT:
        raise ValueError(f'Son {total} estampas y el máximo por pedido es {PIECE_LIMIT}. '
                         'Baja las copias o haz dos pedidos.')
    keys, sizes = [], []
    for item in items:
        width, height = _state['designs'][item['key']]['size']
        wide = float(item['width_cm']) * 10
        for _ in range(int(item['copies'])):
            keys.append(item['key'])
            sizes.append((wide, wide * height / width))
    if not sizes:
        raise ValueError('Agrega al menos un diseño.')
    sheets = (_by_hand(keys, sizes, manual, film_cm * 10, length_cm * 10) if manual
              else sheet.pack(sizes, film_cm * 10, gap_mm, length_cm * 10))
    return keys, sizes, sheets


def quote(items, film_cm, length_cm, gap_mm, price, margin, extra=0, manual=None):
    keys, sizes, sheets = _plan(items, film_cm, length_cm, gap_mm, manual)
    total, each, sale = sheet.costs(sheets, sizes, price, margin, extra)
    rows, index = [], 0
    for item in items:
        if int(item['copies']) > 0:
            rows.append({'name': item['name'], 'width_cm': float(item['width_cm']),
                         'cost': each[index], 'unit': each[index] + extra, 'sale': sale[index]})
            index += int(item['copies'])
    pages = [{'length_cm': page['length'] / 10,
              'used': min(100, 100 * sum(w * h for _, _, _, w, h, _ in page['items']) / (film_cm * 10 * page['length'])),
             'pieces': [{'key': keys[index], 'x': x, 'y': y, 'w': w, 'h': h, 'turned': turned}
                        for index, x, y, w, h, turned in page['items']],
             'crowded': _crowded(page['items'])}
             for page in sheets]
    return {'sheets': len(sheets), 'meters': sum(s['length'] for s in sheets) / 1000,
            'total': total, 'order': total + extra * len(sizes), 'rows': rows, 'pages': pages}


class _Pictures:
    """The image for each placed copy, opened only while it is needed."""

    def __init__(self, keys):
        self.keys, self.last = keys, (None, None)

    def __getitem__(self, index):
        key = self.keys[index]
        if key != self.last[0]:
            self.last = (key, Image.open(io.BytesIO(_state['designs'][key]['png'])).convert('RGBA'))
        return self.last[1]


def sheet_png(items, film_cm, length_cm, gap_mm, number, mirror, manual=None):
    keys, _, sheets = _plan(items, film_cm, length_cm, gap_mm, manual)
    if _crowded(sheets[number]['items']):
        raise ValueError(f'Hay diseños montados en la hoja {number + 1}. Sepáralos antes de descargar.')
    return _png(sheet.render(sheets[number], _Pictures(keys), film_cm * 10, mirror), sheet.DPI)
