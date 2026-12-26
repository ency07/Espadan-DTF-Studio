import io

import numpy as np
import color_adjust
import cut_clean
import recolor
import contour
import edges
import wear
from PIL import Image, ImageOps, ImageFilter
from halftone_library import PatternLibrary, SHAPES, UPRIGHT, grain_field


def shape_screen(name, x, y, width, height, angle, cell):
    """The 0-1 screen of a shape over a strip of the art."""
    if name == 'grain':
        top = int(y[0, 0])
        field = grain_field(width, height, max(1.5, cell / 3))[top:top + y.shape[0]]
        return np.clip(field.astype(np.float32) / 255, .002, .998)
    if name == 'rings':
        x, y = x - (width - 1) / 2, y - (height - 1) / 2
    theta = np.radians(0 if name in UPRIGHT else angle)
    cosine, sine = np.cos(theta), np.sin(theta)
    scale = 2 * np.pi / cell
    screen = PatternLibrary.screen(name, (x * cosine - y * sine) * scale, (x * sine + y * cosine) * scale)
    return np.clip(screen, .002, .998)


class HalftoneProcessor:
    @staticmethod
    def smoothstep(low, high, values):
        t = np.clip((values - low) / (high - low), 0, 1)
        return t * t * (3 - 2 * t)

    @staticmethod
    def _label_runs(mask):
        """4-connected labelling over horizontal runs; fast without extra packages.

        Returns (run_start, run_length, label) with one entry per run of True pixels,
        where start is an index into the flattened image.
        """
        h, w = mask.shape
        padded = np.zeros((h, w + 2), dtype=np.int8)
        padded[:, 1:-1] = mask
        edges = np.diff(padded, axis=1)
        rows, first = np.nonzero(edges == 1)
        _, end = np.nonzero(edges == -1)
        starts = rows.astype(np.int64) * w + first
        lengths = end - first
        label = np.arange(len(starts))
        if len(starts) == 0:
            return starts, lengths, label
        ids = np.full(h * w, -1, dtype=np.int64)
        ids[mask.ravel()] = np.repeat(label, lengths)
        ids = ids.reshape(h, w)
        both = mask[:-1] & mask[1:]
        a, b = ids[:-1][both], ids[1:][both]
        if len(a):
            keep = np.ones(len(a), dtype=bool)
            keep[1:] = (a[1:] != a[:-1]) | (b[1:] != b[:-1])
            a, b = a[keep], b[keep]
        while len(a):
            low = np.minimum(label[a], label[b])
            np.minimum.at(label, label[a], low)
            np.minimum.at(label, label[b], low)
            while True:
                jumped = label[label]
                if np.array_equal(jumped, label):
                    break
                label = jumped
            pending = label[a] != label[b]
            a, b = a[pending], b[pending]
        return starts, lengths, label

    @staticmethod
    def _select_pixels(shape, starts, lengths, chosen):
        """Boolean image with the pixels of the chosen runs."""
        marks = np.zeros(shape[0] * shape[1] + 1, dtype=np.int8)
        np.add.at(marks, starts[chosen], 1)
        np.add.at(marks, starts[chosen] + lengths[chosen], -1)
        return np.cumsum(marks[:-1], dtype=np.int8).reshape(shape) > 0

    @staticmethod
    def _remove_small_components(arr, min_area):
        """Zero connected components (4-connectivity) whose area < min_area."""
        starts, lengths, label = HalftoneProcessor._label_runs(arr > 0)
        if len(starts) == 0:
            return arr
        area = np.bincount(label, weights=lengths, minlength=len(label))
        small = area[label] < min_area
        if small.any():
            arr[HalftoneProcessor._select_pixels(arr.shape, starts, lengths, small)] = 0
        return arr

    @staticmethod
    def connected_to_border(mask):
        """Keep only the parts of mask that touch the edge of the image."""
        h, w = mask.shape
        starts, lengths, label = HalftoneProcessor._label_runs(mask)
        if len(starts) == 0:
            return mask.copy()
        row, col = starts // w, starts % w
        touches = (row == 0) | (row == h - 1) | (col == 0) | (col + lengths == w)
        outer = np.zeros(len(label), dtype=bool)
        outer[label[touches]] = True
        return HalftoneProcessor._select_pixels(mask.shape, starts, lengths, outer[label])

    @staticmethod
    def _shrink(mask, radius, grow=False):
        """Square erosion (or dilation) of a boolean image. The image border does not erode."""
        out = ~mask if grow else mask.copy()
        for axis in (0, 1):
            source = np.moveaxis(out.copy(), axis, 0)
            target = np.moveaxis(out, axis, 0)
            for step in range(1, radius + 1):
                target[step:] &= source[:-step]
                target[:-step] &= source[step:]
        return ~out if grow else out

    @staticmethod
    def trim_edge(shape, pixels, protect):
        """Shrink the silhouette by some pixels, leaving strokes up to 2 * protect wide untouched."""
        core = HalftoneProcessor._shrink(shape, protect)
        thick = HalftoneProcessor._shrink(core, protect + 3, grow=True)
        return HalftoneProcessor._shrink(shape, pixels) | (shape & ~thick)

    @staticmethod
    def detail_mask(image, radius):
        """Local top/bottom hats detect strokes narrower than the filter window.

        Alpha opening also catches opaque dark strokes on transparent backgrounds.
        This is contrast/geometry detection, not text recognition.
        """
        pixels = np.asarray(image, dtype=np.float32)
        alpha = pixels[:, :, 3] / 255
        light = (pixels[:, :, 0] * .299 + pixels[:, :, 1] * .587 + pixels[:, :, 2] * .114)
        light = np.rint(light * alpha + 127 * (1 - alpha)).astype(np.uint8)
        gray = Image.fromarray(light)
        size = 2 * radius + 1
        opened = gray.filter(ImageFilter.MinFilter(size)).filter(ImageFilter.MaxFilter(size))
        closed = gray.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))
        contrast = np.maximum(light.astype(np.float32) - np.asarray(opened, dtype=np.float32),
                              np.asarray(closed, dtype=np.float32) - light)
        alpha_image = image.getchannel('A')
        alpha_open = alpha_image.filter(ImageFilter.MinFilter(size)).filter(ImageFilter.MaxFilter(size))
        contrast = np.maximum(contrast, pixels[:, :, 3] - np.asarray(alpha_open, dtype=np.float32))
        return HalftoneProcessor.smoothstep(12, 60, contrast) * (alpha > 0)

    @staticmethod
    def _floyd_steinberg(tone):
        """1-bit Floyd-Steinberg dithering over a 2D tone array (0-1)."""
        levels = np.rint(np.clip(tone, 0.0, 1.0) * 255).astype(np.uint8)
        bits = Image.fromarray(levels).convert('1', dither=Image.Dither.FLOYDSTEINBERG)
        return np.asarray(bits, dtype=np.float32)

    @staticmethod
    def _bayer_matrix(order):
        if order == 2:
            return np.array([[0, 2], [3, 1]], dtype=np.float32)
        m = HalftoneProcessor._bayer_matrix(order // 2)
        return np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]]).astype(np.float32)

    @staticmethod
    def _bayer(tone, order=4):
        """Ordered Bayer dithering over a 2D tone array (0-1)."""
        m = HalftoneProcessor._bayer_matrix(order)
        t = (m + 0.5) / float(order * order)
        h, w = tone.shape
        th = np.tile(t, (h // order + 1, w // order + 1))[:h, :w]
        return (tone > th).astype(np.float32)

    @staticmethod
    def load_image(path):
        with Image.open(path) as source:
            info = source.info.copy()
            image = ImageOps.exif_transpose(source)
            image.load()
        mode = image.mode
        if mode.startswith('I') or mode == 'F':
            # 16-bit grays: a plain conversion would clip almost everything to white.
            values = np.asarray(image, dtype=np.float64)
            if values.max() > 255:
                values = values / 257
            image = Image.fromarray(np.clip(np.rint(values), 0, 255).astype(np.uint8))
        elif mode == 'CMYK' and info.get('icc_profile'):
            try:
                from PIL import ImageCms
                image = ImageCms.profileToProfile(
                    image, ImageCms.ImageCmsProfile(io.BytesIO(info['icc_profile'])),
                    ImageCms.createProfile('sRGB'), outputMode='RGB')
            except Exception:
                pass  # Unreadable profile or no colour library: plain conversion below.
        image = image.convert('RGBA')
        if mode not in ('RGB', 'RGBA', 'P'):
            info.pop('icc_profile', None)  # It described the old colour space.
        image.info.clear()
        image.info.update(info)
        return image

    @staticmethod
    def process_image(image_path, pattern_size=30, angle=45, shape_name='dot',
                      alpha_halftone=True, knockout_black=False, black_tolerance=30,
                      custom_mask_path=None, antialias=True, knockout_white=False,
                      white_tolerance=30, knockout_garment=False, garment_color=None,
                      garment_tolerance=30, clean_haze=False, haze_threshold=20, shadow_boost=0, min_dot_px=1,
                      halftone_entire=False, dither_method=None,
                      edge_only=False, choke_px=0, tone_floor=0, tone_invert=False,
                      ink_reduction=0, reduction_target='all',
                      preserve_glow=False, protect_highlights=False, protect_details=False,
                      glow_strength=75, highlight_strength=70, detail_strength=85,
                      detail_radius=2, tone_reduction=None, output_dpi=None,
                      print_width_cm=None, lpi=None, cancelled=None,
                      edge_style='none', edge_amount=2, edge_depth=100, edge_drop=100,
                      wear_kind='none', wear_amount=2, wear_size=100, wear_seed=1,
                      wear_texture_path=None, wear_invert=False,
                      color_brightness=0, color_contrast=0, color_saturation=0, color_auto=False,
                      contour_mm=0, contour_color='#ffffff',
                      zones=None, edge_shape_path=None, color_mode='normal', ink_count=4, ink_colors='',
                      duo_dark='#1b1b3a', duo_light='#f2e6c9', cut_color=None):
        """Create transparent print gaps; pattern size is in source pixels.

        Knockout fades colors near the garment color. Reduction lowers alpha
        before screening. Strips bound intermediate memory for large designs.
        """
        if not 0 <= ink_reduction <= 100:
            raise ValueError('Ink reduction must be between 0 and 100.')
        for value in (glow_strength, highlight_strength, detail_strength):
            if not np.isfinite(value) or not 0 <= value <= 100:
                raise ValueError('Protection strength must be between 0 and 100.')
        if tone_reduction is not None and (len(tone_reduction) != 3 or
                any(not np.isfinite(v) or not 0 <= v <= 100 for v in tone_reduction)):
            raise ValueError('Shadow, midtone and highlight reduction must be between 0 and 100.')
        if not isinstance(detail_radius, int) or not 1 <= detail_radius <= 15:
            raise ValueError('Detail radius must be between 1 and 15 pixels.')
        if output_dpi is not None and (not np.isfinite(output_dpi) or not 72 <= output_dpi <= 1200):
            raise ValueError('Output DPI must be between 72 and 1200.')
        if reduction_target not in ('all', 'black', 'white', 'both'):
            raise ValueError('Unknown reduction target.')
        if shape_name not in SHAPES + ('custom',):
            raise ValueError('Unknown pattern shape.')
        if shape_name == 'custom' and not custom_mask_path:
            raise ValueError('Load a custom mask before selecting custom shape.')
        if knockout_garment:
            if garment_tolerance is None or not np.isfinite(garment_tolerance) or not 0 <= garment_tolerance <= 100:
                raise ValueError('Garment tolerance must be between 0 and 100.')
            if garment_color is None:
                raise ValueError('Set a garment color before enabling garment knockout.')
        if clean_haze:
            if haze_threshold is None or not np.isfinite(haze_threshold) or not 0 <= haze_threshold <= 100:
                raise ValueError('Haze threshold must be between 0 and 100.')
        if shadow_boost is not None and (not np.isfinite(shadow_boost) or not 0 <= shadow_boost <= 100):
            raise ValueError('Shadow boost must be between 0 and 100.')
        if not isinstance(min_dot_px, (int, np.integer)) or isinstance(min_dot_px, bool) or not 1 <= min_dot_px <= 15:
            raise ValueError('Minimum dot size must be a whole number between 1 and 15.')
        if not isinstance(halftone_entire, bool):
            raise ValueError('halftone_entire must be true or false.')
        if dither_method is not None and dither_method not in ('floyd-steinberg', 'bayer'):
            raise ValueError('Unknown dithering method.')
        if choke_px not in (0, 1, 2, 3):
            raise ValueError('Edge trim must be 0 to 3 pixels.')
        if not np.isfinite(tone_floor) or not 0 <= tone_floor <= 100:
            raise ValueError('Tone floor must be between 0 and 100.')
        image = (image_path.copy() if isinstance(image_path, Image.Image)
                 else HalftoneProcessor.load_image(image_path))
        if cancelled is not None and cancelled():
            raise InterruptedError('Render cancelled.')
        info = image.info.copy()
        source_width = image.width
        if print_width_cm is not None:
            if output_dpi is None or not np.isfinite(print_width_cm) or print_width_cm <= 0:
                raise ValueError('Set a positive print width and output DPI.')
            width = max(1, round(print_width_cm / 2.54 * output_dpi))
            # The outline takes its room from the chosen width, not on top of it.
            width = max(1, width - 2 * contour.margin(contour_mm, output_dpi / 25.4))
            height = max(1, round(image.height * width / image.width))
            if width * height > 60_000_000:
                raise ValueError('Output exceeds 60 million pixels. Reduce print size or DPI.')
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        if cut_color is not None:  # the color of a background that was removed
            image = cut_clean.apply(image, cut_color, image.width / source_width)
        dpi = output_dpi or info.get('dpi', (300, 300))[0]
        if lpi is not None:
            if not np.isfinite(lpi) or not 1 <= lpi <= dpi / 3:
                raise ValueError('LPI must allow at least 3 pixels per cell (LPI ≤ DPI / 3).')
            pattern_size = dpi / lpi
        if output_dpi is not None:
            info['dpi'] = (output_dpi, output_dpi)
        # Inks and tones are read from the art as it came, so every size prints the same colors.
        inks = levels = None
        if color_mode == 'inks':
            gone = [(color, tolerance) for on, color, tolerance in (
                (knockout_black, (0, 0, 0), black_tolerance), (knockout_white, (255, 255, 255), white_tolerance),
                (knockout_garment and garment_color, recolor.from_hex(garment_color) if garment_color else None,
                 garment_tolerance)) if on]
            original = image_path if isinstance(image_path, Image.Image) else image
            inks = recolor.palette(original, ink_count, gone, edge_only, HalftoneProcessor.connected_to_border)
        elif color_mode == 'duo':
            levels = color_adjust._levels(image)
        details = HalftoneProcessor.detail_mask(image, detail_radius) if protect_details else None
        garment_rgb = None
        if garment_color is not None:
            if isinstance(garment_color, str):
                hc = garment_color.strip().lstrip('#')
                if len(hc) == 3:
                    hc = ''.join(c * 2 for c in hc)
                garment_rgb = (int(hc[0:2], 16), int(hc[2:4], 16), int(hc[4:6], 16))
            else:
                garment_rgb = tuple(int(c) for c in garment_color)
        art = image
        image = edges.apply(image, edge_style, edge_amount, edge_depth, edge_drop,
                            edges.load_shape(edge_style, edge_shape_path))
        image = wear.apply(image, wear_kind, wear_amount, wear_size, wear_seed, image.width / dpi * 25.4,
                           wear.load_texture(wear_kind, wear_texture_path), wear_invert)
        source = np.asarray(image.convert('RGBA'))
        h, w = source.shape[:2]
        output = np.empty_like(source)
        mask = None
        if shape_name == 'custom':
            custom = HalftoneProcessor.load_image(custom_mask_path)
            luminance = np.asarray(custom.convert('L'), dtype=np.float32) / 255
            mask_alpha = np.asarray(custom.getchannel('A'), dtype=np.float32) / 255
            mask = 1 - (1 - luminance) * mask_alpha
        cell_size = max(3, float(pattern_size))
        theta = np.radians(angle)
        cosine, sine = np.cos(theta), np.sin(theta)
        x = np.arange(w, dtype=np.float32)[None, :]
        # Edge-only removal: a matching pixel counts only if it reaches the border.
        outer_black = outer_white = outer_garment = None
        if edge_only:
            rgb8 = source[:, :, :3]
            if knockout_black:
                outer_black = HalftoneProcessor.connected_to_border(
                    (rgb8.max(axis=2) < black_tolerance * 2.55) | (source[:, :, 3] == 0))
            if knockout_white:
                outer_white = HalftoneProcessor.connected_to_border(
                    (rgb8.min(axis=2) > 255 - white_tolerance * 2.55) | (source[:, :, 3] == 0))
            if knockout_garment and garment_rgb is not None:
                near = np.empty((h, w), dtype=bool)
                limit = (garment_tolerance * 2.55) ** 2 * 3
                for start in range(0, h, 256):
                    diff = rgb8[start:start + 256].astype(np.float32) - np.asarray(garment_rgb, np.float32)
                    near[start:start + 256] = (diff ** 2).sum(axis=2) < limit
                outer_garment = HalftoneProcessor.connected_to_border(near | (source[:, :, 3] == 0))
        shape_left = np.zeros((h, w), dtype=np.uint8) if choke_px else None
        # Parts of the art with their own screen: (mask, shape, lines per inch, angle). A later one wins.
        labels = None
        if zones:
            labels = np.zeros((h, w), dtype=np.uint8)
            for number, (part, *_) in enumerate(zones, 1):
                labels[np.asarray(part.convert('L').resize((w, h), Image.Resampling.BILINEAR)) >= 128] = number
        # Engraving lines take their width from a softened copy of the art's tone.
        smooth = None
        if shape_name == 'swell' or any(zone[1] == 'swell' for zone in zones or ()):
            smooth = np.asarray(image.convert('L').filter(ImageFilter.GaussianBlur(cell_size / 4)))
        for start in range(0, h, 256):
            if cancelled is not None and cancelled():
                raise InterruptedError('Render cancelled.')
            stop = min(h, start + 256)
            pixels = source[start:stop]
            rgb = pixels[:, :, :3].astype(np.float32)
            alpha = pixels[:, :, 3].astype(np.float32) / 255
            original_alpha = alpha.copy()
            light = (rgb[:, :, 0] * .299 + rgb[:, :, 1] * .587 + rgb[:, :, 2] * .114) / 255
            here = None if labels is None else labels[start:stop]
            solid = None
            if here is not None:
                solid = np.isin(here, [n for n, zone in enumerate(zones, 1) if zone[1] == 'solid'])
            if halftone_entire or here is not None:
                opaque = original_alpha >= 0.999
                value = 1 - light if tone_invert else light

                def lift(floor):
                    return np.where(value > .06, floor + (1 - floor) * value, value)

                if halftone_entire:
                    alpha = np.where(opaque, lift(tone_floor / 100), alpha)
                if here is not None:
                    alpha = np.where(solid & opaque, original_alpha, alpha)
                    alpha = np.where((here > 0) & ~solid & opaque, lift(.35), alpha)
            if smooth is not None:
                value = smooth[start:stop].astype(np.float32) / 255
                value = .3 + .65 * (1 - value if tone_invert else value)
                lined = np.zeros(alpha.shape, dtype=bool)
                if shape_name == 'swell':
                    lined |= True if here is None else here == 0
                for number, zone in enumerate(zones or (), 1):
                    if zone[1] == 'swell':
                        lined |= here == number
                alpha = np.where(lined & (original_alpha >= .999), value, alpha)
            highlight = HalftoneProcessor.smoothstep(.65, .95, light)
            chroma = (rgb.max(axis=2) - rgb.min(axis=2)) / 255
            # Colored dark halos and existing soft-alpha edges are likely glow regions.
            colored_halo = np.clip(chroma * 3, 0, 1) * (1 - HalftoneProcessor.smoothstep(.45, .9, light))
            soft_edge = (1 - HalftoneProcessor.smoothstep(.85, 1, original_alpha)) * (original_alpha > 0)
            glow = np.maximum(colored_halo, soft_edge) if preserve_glow else np.zeros_like(alpha)
            glow *= glow_strength / 100
            # Channel distance protects saturated colors from black/white knockout.
            black_distance = rgb.max(axis=2)
            white_distance = 255 - rgb.min(axis=2)
            black_match = 1 - np.clip(black_distance / max(1, black_tolerance * 2.55), 0, 1)
            white_match = 1 - np.clip(white_distance / max(1, white_tolerance * 2.55), 0, 1)
            black_match *= 1 - glow
            white_match *= 1 - glow
            garment_match = np.zeros_like(alpha)
            if knockout_garment and garment_rgb is not None:
                diff = rgb - np.asarray(garment_rgb, dtype=np.float32)
                dist = np.sqrt((diff ** 2).sum(axis=2))
                scale = max(1.0, garment_tolerance * 2.55 * np.sqrt(3.0))
                garment_match = 1 - np.clip(dist / scale, 0, 1)
                garment_match *= 1 - glow
            if outer_black is not None:
                black_match = black_match * outer_black[start:stop]
            if outer_white is not None:
                white_match = white_match * outer_white[start:stop]
            if outer_garment is not None:
                garment_match = garment_match * outer_garment[start:stop]
            if knockout_black:
                alpha *= 1 - black_match
            if knockout_white:
                alpha *= 1 - white_match
            if knockout_garment and garment_rgb is not None:
                alpha *= 1 - garment_match
            if shape_left is not None:
                kept = original_alpha > 0
                for enabled, match in ((knockout_black, black_match), (knockout_white, white_match),
                                       (knockout_garment, garment_match)):
                    if enabled:
                        kept &= match < .5
                shape_left[start:stop] = kept * 255
            weights = {'all': 1, 'black': black_match, 'white': white_match,
                       'both': np.maximum(black_match, white_match)}
            protection = np.maximum(glow, highlight * highlight_strength / 100 if protect_highlights else 0)
            if details is not None:
                protection = np.maximum(protection, details[start:stop] * detail_strength / 100)
            reduction = ink_reduction / 100
            if tone_reduction is not None:
                shadow_weight = 1 - HalftoneProcessor.smoothstep(.15, .5, light)
                light_weight = HalftoneProcessor.smoothstep(.5, .85, light)
                mid_weight = 1 - shadow_weight - light_weight
                reduction = (shadow_weight * tone_reduction[0] + mid_weight * tone_reduction[1] +
                             light_weight * tone_reduction[2]) / 100
            removed = reduction * weights[reduction_target] * (1 - protection)
            if solid is not None:
                removed = np.where(solid, 0, removed)
            alpha *= 1 - removed
            y = np.arange(start, stop, dtype=np.float32)[:, None]
            xr, yr = x * cosine - y * sine, x * sine + y * cosine
            if mask is not None:
                mh, mw = mask.shape
                ix = np.clip((xr % cell_size / cell_size * mw).astype(int), 0, mw - 1)
                iy = np.clip((yr % cell_size / cell_size * mh).astype(int), 0, mh - 1)
                screen = mask[iy, ix] * 0.9 + 0.05
            else:
                screen = shape_screen(shape_name, x, y, w, h, angle, cell_size)
            for number, (_, shape, lines, turn) in enumerate(zones or (), 1):
                if shape == 'solid':
                    continue
                other = shape_screen(shape, x, y, w, h, turn, max(3.0, dpi / lines))
                screen = np.where(here == number, other, screen)

            def threshold(tone):
                value = (np.clip((tone - screen) * 12 + 0.5, 0, 1)
                         if antialias else (tone > screen).astype(np.float32))
                value = np.where(tone <= 0, 0, np.where(tone >= 1, 1, value))
                return np.rint(value * 255).astype(np.uint8)

            tone = alpha if alpha_halftone else (
                (rgb[:, :, 0] * .299 + rgb[:, :, 1] * .587 + rgb[:, :, 2] * .114) / 255)
            if dither_method == 'floyd-steinberg':
                rendered_alpha = (HalftoneProcessor._floyd_steinberg(tone) * 255).astype(np.uint8)
            elif dither_method == 'bayer':
                rendered_alpha = (HalftoneProcessor._bayer(tone) * 255).astype(np.uint8)
            elif alpha_halftone:
                rendered_alpha = threshold(alpha)
            else:
                rendered_alpha = (threshold(alpha) if ink_reduction or tone_reduction is not None else
                                  np.rint(alpha * 255).astype(np.uint8))
                if here is not None:
                    rendered_alpha = np.where((here > 0) & ~solid, threshold(alpha), rendered_alpha)
            if alpha_halftone:
                output[start:stop, :, :3] = pixels[:, :, :3]
            else:
                output[start:stop, :, :3] = threshold(tone)[:, :, None]
            if preserve_glow and antialias:
                # Keep existing soft halo transitions rather than breaking them into islands.
                blend = glow * soft_edge
                # Screening must not turn a faint halo pixel into a bright opaque speck.
                rendered_alpha = np.minimum(rendered_alpha, original_alpha * 255)
                rendered_alpha = rendered_alpha * (1 - blend) + alpha * 255 * blend
            if details is not None and antialias:
                blend = details[start:stop] * detail_strength / 100
                rendered_alpha = rendered_alpha * (1 - blend) + alpha * 255 * blend
            output[start:stop, :, 3] = np.rint(rendered_alpha).astype(np.uint8)
            if shadow_boost and shadow_boost > 0:
                strip_rgb = output[start:stop, :, :3].astype(np.float32)
                boost_mask = (light < 0.3) & (alpha > 0)
                factor = 1.0 + (shadow_boost / 100.0) * (1.0 - light)
                strip_rgb = strip_rgb * np.where(boost_mask[:, :, None], factor[:, :, None], 1.0)
                output[start:stop, :, :3] = np.clip(strip_rgb, 0, 255).astype(np.uint8)
        if shape_left is not None:
            # Trim the silhouette only: dots inside the design keep their size.
            # Strokes under about 1 mm would vanish, so they are left as they are.
            protect = max(choke_px + 1, round(6 * dpi / 300))
            trimmed = HalftoneProcessor.trim_edge(shape_left > 0, choke_px, protect)
            output[:, :, 3][~trimmed] = 0
        if min_dot_px and min_dot_px >= 2:
            HalftoneProcessor._remove_small_components(output[:, :, 3], min_dot_px * min_dot_px)
        result = Image.fromarray(output)
        if clean_haze:
            alpha_arr = np.asarray(result.getchannel('A'), dtype=np.float32)
            alpha_threshold = haze_threshold / 100.0 * 255.0
            # Remove stray semi-transparent pixels (white haze).
            alpha_arr[alpha_arr < alpha_threshold] = 0
            result.putalpha(Image.fromarray(alpha_arr.astype(np.uint8), mode='L'))
        # Colors change last: what prints and what is left out stays the same.
        if color_mode == 'inks':
            result = recolor.inks(result, inks, ink_colors)
        elif color_mode == 'duo':
            result = recolor.duo(result, duo_dark, duo_light, levels)
        result = color_adjust.apply(result, color_brightness, color_contrast, color_saturation, color_auto, art)
        result = contour.apply(result, contour_mm, contour_color, dpi / 25.4, cell_size)
        for key in ('dpi', 'icc_profile'):
            if key in info:
                result.info[key] = info[key]
        return result

    @staticmethod
    def save_image(image, path):
        options = {key: image.info[key] for key in ('dpi', 'icc_profile') if key in image.info}
        ext = str(path).lower()
        fmt = 'TIFF' if ext.endswith(('.tif', '.tiff')) else 'PNG'
        image.save(path, format=fmt, **options)

    @staticmethod
    def validate_result(image, source_image=None, min_dot_px=1):
        """Return a list of QA issues (empty list means OK)."""
        issues = []
        if image is None:
            issues.append('No image produced.')
            return issues
        if image.mode != 'RGBA':
            issues.append(f'Unexpected mode: {image.mode} (expected RGBA).')
        w, h = image.size
        if w <= 0 or h <= 0:
            issues.append('Invalid dimensions.')
        if w * h > 60_000_000:
            issues.append('Output exceeds 60 million pixels.')
        alpha = np.asarray(image.getchannel('A')) if image.mode == 'RGBA' else None
        if alpha is not None:
            if alpha.size == 0:
                issues.append('Empty alpha channel.')
            elif alpha.max() == 0:
                issues.append('Output is fully transparent.')
            else:
                mean_a = float(alpha.mean())
                if mean_a < 1 and alpha.max() > 0:
                    issues.append('Almost all pixels are transparent (check knockout settings).')
                # Too many semi-transparent pixels (haze risk).
                partial_ratio = float(((alpha > 0) & (alpha < 255)).mean())
                if partial_ratio > 0.9:
                    issues.append(f'Too many semi-transparent pixels ({partial_ratio:.0%}); consider haze cleanup or lower alpha.')
        # Compare with source for excessive removal.
        if source_image is not None and source_image.mode == 'RGBA' and alpha is not None:
            src_a = np.asarray(source_image.getchannel('A'), dtype=np.float32)
            res_a = np.asarray(image.getchannel('A'), dtype=np.float32)
            src_mean = float(src_a.mean())
            res_mean = float(res_a.mean())
            if src_mean > 0 and res_mean < 0.15 * src_mean:
                issues.append('Coverage reduced by more than 85%; check knockout settings.')
        dpi = image.info.get('dpi')
        if dpi is not None:
            try:
                if not (72 <= float(dpi[0]) <= 1200):
                    issues.append(f'DPI out of range: {dpi[0]}.')
            except (TypeError, ValueError, IndexError):
                issues.append('Invalid DPI metadata.')
        return issues
