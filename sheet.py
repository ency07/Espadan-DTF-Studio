"""Gang sheet: pack designs on the film, render it and work out costs."""
import functools
import random

from PIL import Image

DPI = 300


def trim(image):
    """Remove the empty transparent margin so it does not waste film."""
    image = image.convert('RGBA')
    box = image.getchannel('A').getbbox()
    if box is None:
        raise ValueError('El diseño está completamente transparente.')
    return image.crop(box)


def natural_width_cm(source, art):
    """Width the file was prepared for: its pixels at its DPI (300 if missing or web-like)."""
    dpi = source.info.get('dpi', (0, 0))[0]
    return round(art.width / (dpi if dpi >= 150 else DPI) * 2.54, 2)


def _place(sizes, order, width, length, gap, score, stands):
    """Each design takes the best free rectangle left on any sheet (MaxRects)."""
    sheets = []
    for index in order:
        w, h = sizes[index]
        turns = [(w, h, False)] + ([(h, w, True)] if w != h else [])
        stand = stands[index]
        if stand is not None:  # standing or lying, as asked, whenever that one fits the film
            turns = [t for t in turns if (t[1] >= t[0]) == stand and t[0] <= width and t[1] <= length] or turns
        spot = None
        for sheet in sheets:
            spot = min(((score(x, y, fw, fh, cw, ch), x, y, cw, ch, turned)
                        for x, y, fw, fh in sheet['free'] for cw, ch, turned in turns
                        if cw + gap <= fw + 1e-6 and ch + gap <= fh + 1e-6), default=None)
            if spot:
                break
        if not spot:
            # A gap extra on each side, so designs can reach the far edges of the film.
            sheet = {'length': 0, 'items': [], 'free': [(0, 0, width + gap, length + gap)]}
            sheets.append(sheet)
            spot = min((score(0, 0, width + gap, length + gap, cw, ch), 0, 0, cw, ch, turned)
                       for cw, ch, turned in turns if cw <= width and ch <= length)
        _, x, y, w, h, turned = spot
        sheet['items'].append((index, x, y, w, h, turned))
        sheet['length'] = max(sheet['length'], y + h)
        _take(sheet, x, y, w + gap, h + gap)
    return [{'length': s['length'], 'items': s['items']} for s in sheets]


def _take(sheet, x, y, w, h):
    """Remove a used rectangle from the free ones, keeping every largest rectangle that is left."""
    keep, pieces = [], []
    for fx, fy, fw, fh in sheet['free']:
        if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
            keep.append((fx, fy, fw, fh))
            continue
        if x > fx:
            pieces.append((fx, fy, x - fx, fh))
        if x + w < fx + fw:
            pieces.append((x + w, fy, fx + fw - x - w, fh))
        if y > fy:
            pieces.append((fx, fy, fw, y - fy))
        if y + h < fy + fh:
            pieces.append((fx, y + h, fw, fy + fh - y - h))
    for piece in sorted(set(pieces), key=lambda p: p[2] * p[3], reverse=True):
        px_, py_, pw, ph = piece
        if not any(px_ >= kx and py_ >= ky and px_ + pw <= kx + kw and py_ + ph <= ky + kh
                   for kx, ky, kw, kh in keep):
            keep.append(piece)
    sheet['free'] = keep


# Where to put a design: as high up as possible, or in the hole it fills most tightly.
_SCORES = (lambda x, y, fw, fh, w, h: (y + h, x),
           lambda x, y, fw, fh, w, h: (min(fw - w, fh - h), max(fw - w, fh - h), y, x))
_ORDERS = (lambda w, h: (w * h, max(w, h)), lambda w, h: (max(w, h), min(w, h)),
           lambda w, h: (min(w, h), max(w, h)), lambda w, h: (w + h, w * h))


def pack(sizes, sheet_width_mm, gap_mm=5, max_length_mm=1000):
    """Arrange designs on the film, turning them 90° when it helps. sizes is [(width_mm, height_mm), ...].

    Many ways are tried and the one with fewest sheets and least film wins.
    Returns a list of sheets: {'length': mm, 'items': [(index, x, y, w, h, rotated)]}.
    """
    sizes = tuple((float(w), float(h)) for w, h in sizes)
    for index, (w, h) in enumerate(sizes):
        if not any(cw <= sheet_width_mm and ch <= max_length_mm for cw, ch in ((w, h), (h, w))):
            raise ValueError(f'Un diseño de {w / 10:.1f} × {h / 10:.1f} cm no cabe en el film. Hazlo más angosto o sube el ancho del film.')
    return _search(sizes, sheet_width_mm, gap_mm, max_length_mm)


@functools.lru_cache(maxsize=8)  # the screen asks for the same job to quote it, show it and export it
def _search(sizes, width, gap, length):
    count = len(sizes)

    def cost(sheets):
        # Fewer sheets, then less film; between equals, the last sheet as short as possible.
        return len(sheets), round(sum(s['length'] for s in sheets), 3), round(sheets[-1]['length'], 3)

    best = _rows(sizes, width, gap, length)
    best_cost, best_try = cost(best), None

    def attempt(order, score, stands):
        nonlocal best, best_cost, best_try
        candidate = _place(sizes, order, width, length, gap, score, stands)
        if cost(candidate) <= best_cost:
            better = cost(candidate) < best_cost
            if better or best_try is None:
                best, best_cost, best_try = candidate, cost(candidate), (order, score, stands)

    big = count > 60  # a big job: a few tries are enough and the screen does not freeze
    for key in _ORDERS[:2] if big else _ORDERS:
        order = sorted(range(count), key=lambda i: key(*sizes[i]), reverse=True)
        for score in _SCORES[:1] if big else _SCORES:
            for stand in (None, True, False):
                attempt(order, score, [stand] * count)
    # Then small changes to the best one: swap two designs, stand one up or lay it down.
    rng = random.Random(7)  # the same job always comes out the same
    start = best_try or (list(range(count)), _SCORES[0], [None] * count)
    for _ in range(0 if count < 2 else min(600, 9000 // count)):
        order, score, stands = best_try or start
        order, stands = list(order), list(stands)
        for _ in range(rng.randint(1, 3)):
            if rng.random() < .5:
                i, j = rng.randrange(count), rng.randrange(count)
                order[i], order[j] = order[j], order[i]
            else:
                stands[rng.randrange(count)] = rng.choice((None, True, False))
        attempt(order, rng.choice(_SCORES), stands)
    return best


def _rows(sizes, sheet_width_mm, gap_mm, max_length_mm):
    """Designs side by side in rows. Simple, and for some jobs still the shortest."""
    pending = []
    for index, (w, h) in enumerate(sizes):
        options = [(cw, ch, turned) for cw, ch, turned in ((w, h, False), (h, w, True))
                   if cw <= sheet_width_mm and ch <= max_length_mm]
        if not options:
            raise ValueError(f'Design {index + 1} ({w / 10:.1f} × {h / 10:.1f} cm) does not fit on the film.')
        # Prefer the flattest orientation.
        pending.append((index, sorted(options, key=lambda option: option[1])))
    pending.sort(key=lambda entry: entry[1][0][1], reverse=True)
    sheets = []
    for index, options in pending:
        spot = None
        for sheet in sheets:
            for shelf in sheet['shelves']:
                for w, h, turned in options:
                    if h <= shelf['height'] and shelf['used'] + gap_mm + w <= sheet_width_mm:
                        spot = (sheet, shelf, shelf['used'] + gap_mm, w, h, turned)
                        break
                if spot:
                    break
            if spot:
                break
            y = sheet['length'] + gap_mm
            for w, h, turned in options:
                if y + h <= max_length_mm:
                    shelf = {'y': y, 'height': h, 'used': 0}
                    sheet['shelves'].append(shelf)
                    sheet['length'] = y + h
                    spot = (sheet, shelf, 0, w, h, turned)
                    break
            if spot:
                break
        if spot is None:
            w, h, turned = options[0]
            shelf = {'y': 0, 'height': h, 'used': 0}
            sheet = {'length': h, 'items': [], 'shelves': [shelf]}
            sheets.append(sheet)
            spot = (sheet, shelf, 0, w, h, turned)
        sheet, shelf, x, w, h, turned = spot
        shelf['used'] = x + w
        sheet['items'].append((index, x, shelf['y'], w, h, turned))
    return [{'length': s['length'], 'items': s['items']} for s in sheets]


def costs(sheets, sizes, price_per_meter, margin_percent, extra=0):
    """Film cost by used length, shared between designs by area.

    extra is what each piece costs besides film (shirt, pressing, bag); the margin covers it too.
    """
    total = sum(sheet['length'] for sheet in sheets) / 1000 * price_per_meter
    area = sum(w * h for w, h in sizes)
    each = [total * (w * h) / area for w, h in sizes]
    return total, each, [(value + extra) * (1 + margin_percent / 100) for value in each]


def px(mm):
    return max(1, round(mm / 25.4 * DPI))


def render(sheet, images, sheet_width_mm, mirror=False, dpi=DPI):
    def dots(mm):
        return max(1, round(mm / 25.4 * dpi))

    canvas = Image.new('RGBA', (dots(sheet_width_mm), dots(sheet['length'])), (0, 0, 0, 0))
    for index, x, y, w, h, turned in sheet['items']:
        art = images[index]
        if turned:
            art = art.transpose(Image.Transpose.ROTATE_90)
        art = art.resize((dots(w), dots(h)), Image.Resampling.LANCZOS)
        canvas.paste(art, (round(x / 25.4 * dpi), round(y / 25.4 * dpi)))
    if mirror:
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    canvas.info['dpi'] = (dpi, dpi)
    return canvas
