import json
import unittest

import numpy as np
from PIL import Image

import presets
import web_bridge
from halftone_core import HalftoneProcessor as H
import vector_prep

STRIPES = [(20, 20, 20), (200, 30, 30), (30, 60, 190), (240, 200, 40), (235, 235, 225), (40, 150, 70)]


def stripes(width=600, height=300):
    rng = np.random.default_rng(1)
    pixels = np.zeros((height, width, 4), np.uint8)
    for i, color in enumerate(STRIPES):
        part = np.clip(np.array(color) + rng.integers(-8, 9, (height, width // 6, 3)), 0, 255)
        pixels[:, i * width // 6:(i + 1) * width // 6, :3] = part
    pixels[:, :, 3] = 255
    pixels[:30, :, 3] = 90
    return Image.fromarray(pixels)


def colors(image):
    pixels = np.asarray(image.convert('RGBA')).reshape(-1, 4)
    return {tuple(int(v) for v in c) for c in np.unique(pixels[pixels[:, 3] > 0][:, :3], axis=0)}


def run(source=None, **options):
    return H.process_image(source or stripes(), pattern_size=12, **options)


class PocasTintas(unittest.TestCase):
    def test_leaves_at_most_that_many_flat_colors(self):
        for count in (2, 3, 6):
            self.assertLessEqual(len(colors(run(color_mode='inks', ink_count=count))), count)
        self.assertEqual(len(colors(run(color_mode='inks', ink_count=6))), 6)

    def test_what_prints_does_not_change(self):
        a = np.asarray(run().getchannel('A'))
        self.assertTrue((np.asarray(run(color_mode='inks', ink_count=3).getchannel('A')) == a).all())

    def test_one_ink_can_be_swapped_for_another(self):
        before = colors(run(color_mode='inks', ink_count=3))
        after = colors(run(color_mode='inks', ink_count=3, ink_colors=',#ff00ff,'))
        self.assertIn((255, 0, 255), after)
        self.assertEqual(len(before & after), 2)

    def test_same_inks_at_any_print_size(self):
        small = run(color_mode='inks', ink_count=4, output_dpi=150, print_width_cm=5)
        big = run(color_mode='inks', ink_count=4, output_dpi=300, print_width_cm=20)
        self.assertEqual(colors(small), colors(big))

    def test_the_removed_background_is_not_an_ink(self):
        art = Image.new('RGBA', (300, 300), (0, 0, 0, 255))
        art.paste((200, 30, 30, 255), (60, 60, 150, 240))
        art.paste((240, 200, 40, 255), (150, 60, 240, 240))
        out = run(art, color_mode='inks', ink_count=2, knockout_black=True, edge_only=True)
        self.assertEqual(len(colors(out)), 2)
        self.assertTrue(all(max(c) > 150 for c in colors(out)))


class Duotono(unittest.TestCase):
    def test_every_color_sits_between_the_two_chosen(self):
        out = colors(run(color_mode='duo', duo_dark='#000060', duo_light='#ffff60'))
        for r, g, b in out:
            self.assertLessEqual(abs(r - g), 1)      # red and green travel together here
            self.assertEqual(b, 96)                  # blue is the same in both colors

    def test_dark_goes_to_the_first_and_light_to_the_second(self):
        out = np.asarray(run(color_mode='duo', duo_dark='#102030', duo_light='#f0e0d0'))
        self.assertLess(out[100, 50, 0], 60)
        self.assertGreater(out[100, 450, 0], 200)


class EnLaPantalla(unittest.TestCase):
    def options(self, **advanced):
        return dict(fabric='No quitar ningún color', style='Sólido limpio', width_cm=10, edge_only=True,
                    choke_px=0, garment_color='#000000', **advanced)

    def setUp(self):
        import io
        buffer = io.BytesIO()
        stripes().save(buffer, 'PNG')
        web_bridge.open_art(buffer.getvalue())

    def test_lists_the_inks_dark_to_light(self):
        inks = web_bridge.ink_palette(self.options(color_mode='inks', ink_count=4))
        self.assertEqual(len(inks), 4)
        light = [.299 * int(c[1:3], 16) + .587 * int(c[3:5], 16) + .114 * int(c[5:], 16) for c in inks]
        self.assertEqual(light, sorted(light))

    def test_is_said_in_words_saved_and_kept_for_vector_magic(self):
        chosen = self.options(color_mode='duo', duo_dark='#102030', duo_light='#f0e0d0')
        self.assertIn('dos colores', ' '.join(web_bridge.values(chosen)['summary']).lower())
        saved = json.loads(web_bridge.save_preset(chosen))['settings']
        self.assertEqual((saved['color_mode'], saved['duo_dark']), ('duo', '#102030'))
        clean = vector_prep.clean(stripes(), web_bridge.config(self.options(color_mode='inks', ink_count=3)))
        self.assertLessEqual(len(colors(clean)), 3)

    def test_bad_values_are_refused(self):
        for bad in (dict(color_mode='x'), dict(ink_count=20), dict(ink_colors='rojo'), dict(duo_dark='negro')):
            with self.assertRaises(ValueError):
                presets.validate(bad)


if __name__ == '__main__':
    unittest.main()
