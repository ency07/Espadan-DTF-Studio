"""Checks before printing, and the printed test strip. Shared by the desktop and web screens."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from halftone_core import HalftoneProcessor as H

CHECK_DPI = 254  # 10 pixels per millimetre
MARK_SIDE = 1600

PROBLEMS = (
    ('lineas', (255, 0, 200), 'Líneas de menos de 0,5 mm (marcadas en rosado): pueden despegarse o no salir.'),
    ('huecos', (0, 220, 255), 'Huecos de menos de 0,5 mm (en celeste): la tinta puede taparlos.'),
    ('puntos', (255, 220, 0), 'Puntos sueltos muy pequeños (en amarillo): pueden caerse al planchar.'),
)


def _big_enough(mask, smallest):
    """Keep only the connected parts of mask with at least `smallest` pixels."""
    starts, lengths, label = H._label_runs(mask)
    if len(starts) == 0:
        return mask, 0
    area = np.bincount(label, weights=lengths, minlength=len(label))
    keep = area[label] >= smallest
    return H._select_pixels(mask.shape, starts, lengths, keep), len(np.unique(label[keep]))


def check(image, args):
    """(problems, marked picture) for the artwork at its printed size. `args` are process_image arguments."""
    width = args.get('print_width_cm')
    if not width:
        dpi = args.get('output_dpi') or image.info.get('dpi', (300, 300))[0]
        width = image.width / dpi * 2.54
    plain = dict(args, output_dpi=CHECK_DPI, print_width_cm=width, lpi=None, pattern_size=30,
                 shape_name='dot', custom_mask_path=None, halftone_entire=False, dither_method=None,
                 ink_reduction=0, tone_reduction=None, alpha_halftone=False, choke_px=0, min_dot_px=1,
                 clean_haze=False, preserve_glow=False, protect_details=False, edge_style='none', wear_kind='none', contour_mm=0,
                 zone_mask=None)
    result = H.process_image(image, **plain)
    shape = np.asarray(result.getchannel('A')) >= 128
    grow = lambda mask, radius: H._shrink(mask, radius, grow=True)

    # Specks: whole pieces too small to hold.
    starts, lengths, label = H._label_runs(shape)
    specks = np.zeros_like(shape)
    if len(starts):
        area = np.bincount(label, weights=lengths, minlength=len(label))
        specks = H._select_pixels(shape.shape, starts, lengths, area[label] < 40)
    # Thin strokes vanish when opened by a 0.5 mm window; narrow gaps fill when closed by it.
    body = shape & ~specks
    opened = grow(H._shrink(body, 2), 2)
    thin = body & ~grow(opened, 1)
    closed = H._shrink(grow(shape, 2), 2)
    gaps = closed & ~shape

    masks = {'lineas': _big_enough(thin, 20), 'huecos': _big_enough(gaps, 20), 'puntos': _big_enough(specks, 4)}
    marked = np.asarray(image.convert('RGBA').resize(result.size, Image.Resampling.LANCZOS)).copy()
    problems = []
    for kind, color, text in PROBLEMS:
        mask, count = masks[kind]
        if count and (kind != 'puntos' or count >= 3):
            problems.append({'kind': kind, 'count': count, 'text': text})
            marked[grow(mask, 3)] = (*color, 255)
    picture = Image.fromarray(marked)
    picture.thumbnail((MARK_SIDE, MARK_SIDE), Image.Resampling.LANCZOS)
    return problems, picture


def test_strip(color=(235, 120, 30)):
    """A small sheet to print once: screens, lines, gaps, lettering and edge trim at real size."""
    px = lambda mm: max(1, round(mm / 25.4 * 300))
    ink = (*color, 255)
    sheet = Image.new('RGBA', (px(280), px(200)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(sheet)

    def text(x, y, words, size_mm=3.2):
        draw.text((px(x), px(y)), words, fill=ink, font=ImageFont.load_default(size=px(size_mm)))

    text(2, 1, 'Espadan - tira de prueba (imprimir al 100 %, sin reescalar)', 5)

    def wedge(x, y, name, shape, lpi):
        text(x, y, name)
        for i, percent in enumerate((10, 25, 50, 75, 90)):
            patch = Image.new('RGBA', (px(18), px(18)), (*color, round(percent * 2.55)))
            patch = H.process_image(patch, shape_name=shape, angle=22, lpi=lpi, output_dpi=300,
                                    antialias=False, min_dot_px=1)
            sheet.alpha_composite(patch, (px(x + i * 21), px(y + 5)))
            text(x + i * 21 + 5, y + 24, f'{percent}%', 2.6)

    for x, y, name, shape, lpi in (
            (2, 10, 'A  Puntos 25 (gruesa)', 'dot', 25), (142, 10, 'B  Puntos 35 (normal)', 'dot', 35),
            (2, 40, 'C  Puntos 45 (fina)', 'dot', 45), (142, 40, 'D  Elipse 35', 'ellipse', 35),
            (2, 70, 'E  Rayas 25', 'line', 25), (142, 70, 'F  Euclidiana 35', 'euclidean', 35)):
        wedge(x, y, name, shape, lpi)

    widths = (0.2, 0.3, 0.5, 0.8, 1.0)
    text(2, 102, 'Rayas (mm)')
    text(142, 102, 'Huecos (mm)')
    for i, mm in enumerate(widths):
        x = 2 + i * 26
        draw.rectangle((px(x + 8), px(108), px(x + 8) + px(mm) - 1, px(128)), fill=ink)
        text(x + 6, 129, f'{mm:g}', 2.6)
        x += 140
        left = px(x + 2)
        draw.rectangle((left, px(108), left + px(7) - 1, px(128)), fill=ink)
        draw.rectangle((left + px(7) + px(mm), px(108), left + px(14) + px(mm) - 1, px(128)), fill=ink)
        text(x + 6, 129, f'{mm:g}', 2.6)

    text(2, 136, 'Letra (puntos)')
    y = 141
    for points in (6, 8, 10, 12, 14):
        size = points * 25.4 / 72
        text(2, y, f'{points} pt  Gedox 123 - las letras chicas deben leerse', size)
        y += size * 1.4 + 1

    text(142, 136, 'Recorte de orilla: 0, 1, 2 y 3')
    for i in range(4):
        disc = Image.new('RGBA', (px(24), px(24)), (0, 0, 0, 0))
        ImageDraw.Draw(disc).ellipse((px(2), px(2), px(22), px(22)), fill=ink)
        disc = H.process_image(disc, choke_px=i, output_dpi=300, antialias=False, min_dot_px=1)
        sheet.alpha_composite(disc, (px(142 + i * 30), px(143)))
        text(142 + i * 30 + 10, 169, str(i))

    sheet = sheet.crop((0, 0, sheet.width, px(176)))
    sheet.info['dpi'] = (300, 300)
    return sheet
