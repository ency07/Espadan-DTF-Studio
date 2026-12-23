import io
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import web_bridge
from halftone_core import HalftoneProcessor as H


def grey(size=120):
    return Image.new('RGBA', (size, size), (110, 110, 110, 255))


def left_half(size=120):
    zone = Image.new('L', (size, size), 0)
    zone.paste(255, (0, 0, size // 2, size))
    return zone


def alpha(image):
    return np.asarray(image)[:, :, 3]


def options(**extra):
    return dict(fabric='No quitar ningún color', style=next(iter(web_bridge.STYLES)), width_cm=5,
                edge_only=False, choke_px=0, **extra)


class Zona(unittest.TestCase):
    base = dict(pattern_size=12, output_dpi=300, halftone_entire=True, tone_floor=30)

    def test_only_the_zone_changes(self):
        plain = alpha(H.process_image(grey(), **self.base))
        zoned = alpha(H.process_image(grey(), zones=[(left_half(), 'line', 20, 45)], **self.base))
        self.assertTrue((plain[:, 60:] == zoned[:, 60:]).all())
        self.assertFalse((plain[:, :60] == zoned[:, :60]).all())

    def test_solid_zone_keeps_full_ink(self):
        zoned = alpha(H.process_image(grey(), zones=[(left_half(), 'solid', 25, 0)], **self.base))
        self.assertTrue((zoned[:, :60] == 255).all())
        self.assertLess(zoned[:, 60:].mean(), 250)

    def test_screened_zone_on_a_solid_design(self):
        zoned = alpha(H.process_image(grey(), zones=[(left_half(), 'dot', 20, 22)],
                                      pattern_size=12, output_dpi=300))
        self.assertLess(zoned[:, :60].mean(), 230)
        self.assertTrue((zoned[:, 60:] == 255).all())

    def test_zone_follows_the_print_size(self):
        result = H.process_image(grey(), zones=[(left_half(), 'solid', 25, 0)], print_width_cm=5, **self.base)
        half = result.width // 2
        self.assertTrue((alpha(result)[:, :half - 3] == 255).all())

    def test_several_zones_and_the_last_one_wins(self):
        top = Image.new('L', (120, 120), 0)
        top.paste(255, (0, 0, 120, 60))
        result = alpha(H.process_image(grey(), zones=[(left_half(), 'line', 20, 45), (top, 'solid', 25, 0)], **self.base))
        self.assertTrue((result[:60] == 255).all())                 # the later zone, also where they overlap
        self.assertLess(result[60:, :60].mean(), 250)
        only_first = alpha(H.process_image(grey(), zones=[(left_half(), 'line', 20, 45)], **self.base))
        self.assertTrue((result[60:] == only_first[60:]).all())


class ZonaEnLaPantalla(unittest.TestCase):
    def setUp(self):
        data = io.BytesIO()
        grey().save(data, 'PNG')
        self.art = data.getvalue()
        web_bridge.open_art(self.art)

    def png(self, **extra):
        return alpha(Image.open(io.BytesIO(web_bridge.render(options(**extra), True))).convert('RGBA'))

    def mark(self):
        web_bridge.add_zone(120, 120, left_half().tobytes())

    def test_marked_zone_reaches_the_download(self):
        plain = self.png()
        self.mark()
        zoned = self.png(zones=[{'shape': 'line', 'size': 'grueso'}])
        self.assertFalse((plain == zoned).all())
        lines = ' '.join(web_bridge.values(options())['summary'])
        self.assertIn('zona', lines.lower())

    def test_removing_the_zone_and_opening_other_art_forget_it(self):
        plain = self.png()
        self.mark()
        web_bridge.remove_zone(0)
        self.assertTrue((self.png() == plain).all())
        self.mark()
        web_bridge.open_art(self.art)
        self.assertTrue((self.png() == plain).all())

    def test_each_zone_has_its_own_screen_and_can_be_removed_alone(self):
        right = Image.new('L', (120, 120), 0)
        right.paste(255, (60, 0, 120, 120))
        plain = self.png()
        self.assertEqual(web_bridge.add_zone(120, 120, left_half().tobytes()), 1)
        self.assertEqual(web_bridge.add_zone(120, 120, right.tobytes()), 2)
        both = self.png(zones=[{'shape': 'line', 'size': 'medio'}, {'shape': 'solid', 'size': 'medio'}])
        half = both.shape[1] // 2
        self.assertTrue((both[:, half + 3:] == 255).all())
        self.assertFalse((both[:, :half - 3] == plain[:, :half - 3]).all())
        lines = ' '.join(web_bridge.values(options(zones=[{'shape': 'line'}, {'shape': 'solid'}]))['summary'])
        self.assertIn('Zona 1', lines)
        self.assertIn('Zona 2', lines)
        web_bridge.remove_zone(0)
        self.assertEqual(web_bridge.add_zone(120, 120, left_half().tobytes()), 2)

    def test_there_is_a_limit_of_zones(self):
        for _ in range(web_bridge.ZONE_LIMIT):
            web_bridge.add_zone(120, 120, left_half().tobytes())
        with self.assertRaises(ValueError):
            web_bridge.add_zone(120, 120, left_half().tobytes())


if __name__ == '__main__':
    unittest.main()
