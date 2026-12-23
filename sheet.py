"""Gang sheet: pack designs on the film, render it and work out costs."""
from PIL import Image

DPI = 300


def trim(image):
    """Remove the empty transparent margin so it does not waste film."""
    image = image.convert('RGBA')
    box = image.getchannel('A').getbbox()
    if box is None:
        raise ValueError('The design is fully transparent.')
    return image.crop(box)


def natural_width_cm(source, art):
    """Width the file was prepared for: its pixels at its DPI (300 if missing or web-like)."""
    dpi = source.info.get('dpi', (0, 0))[0]
    return round(art.width / (dpi if dpi >= 150 else DPI) * 2.54, 2)


def pack(sizes, sheet_width_mm, gap_mm=5, max_length_mm=1000):
    """Shelf packing with 90° rotation. sizes is [(width_mm, height_mm), ...].

    Returns a list of sheets: {'length': mm, 'items': [(index, x, y, w, h, rotated)]}.
    """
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


def costs(sheets, sizes, price_per_meter, margin_percent):
    """Film cost by used length, shared between designs by area."""
    total = sum(sheet['length'] for sheet in sheets) / 1000 * price_per_meter
    area = sum(w * h for w, h in sizes)
    each = [total * (w * h) / area for w, h in sizes]
    return total, each, [value * (1 + margin_percent / 100) for value in each]


def px(mm):
    return max(1, round(mm / 25.4 * DPI))


def render(sheet, images, sheet_width_mm, mirror=False):
    canvas = Image.new('RGBA', (px(sheet_width_mm), px(sheet['length'])), (0, 0, 0, 0))
    for index, x, y, w, h, turned in sheet['items']:
        art = images[index]
        if turned:
            art = art.transpose(Image.Transpose.ROTATE_90)
        art = art.resize((px(w), px(h)), Image.Resampling.LANCZOS)
        canvas.paste(art, (round(x / 25.4 * DPI), round(y / 25.4 * DPI)))
    if mirror:
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    canvas.info['dpi'] = (DPI, DPI)
    return canvas
