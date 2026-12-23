import io
import json
import unittest

import numpy as np
from PIL import Image, ImageDraw

import contour
import presets
import texts
import vector_prep
import web_bridge
from halftone_core import HalftoneProcessor as H


def disc():
    """A red disc with a hole, on a transparent square."""
    image = Image.new('RGBA', (300, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 50, 249, 249), fill=(200, 30, 30, 255))
    draw.ellipse((120, 120, 179, 179), fill=(0, 0, 0, 0))
    return image


class Contorno(unittest.TestCase):
    def test_no_width_changes_nothing(self):
        self.assertEqual(contour.apply(disc(), 0, '#ffffff', 10).tobytes(), disc().tobytes())

    def test_ring_goes_outside_only_and_grows_the_canvas(self):
        result = contour.apply(disc(), 3, '#ffffff', 10)  # 3 mm at 10 px per mm = 30 px
        self.assertEqual(result.size, (360, 360))
        self.assertEqual(result.getpixel((180, 80 - 15)), (255, 255, 255, 255))
        self.assertEqual(result.getpixel((180, 80 - 45))[3], 0)
        self.assertEqual(result.getpixel((180, 180))[3], 0)  # the hole stays a hole
        self.assertEqual(result.getpixel((180, 110)), (200, 30, 30, 255))

    def test_corners_are_round(self):
        square = Image.new('RGBA', (100, 100), (0, 0, 0, 255))
        result = contour.apply(square, 2, '#ffffff', 10)
        self.assertEqual(result.getpixel((2, 2))[3], 0)
        self.assertEqual(result.getpixel((70, 2))[3], 255)

    def test_loose_specks_get_no_ring(self):
        image = disc()
        image.putpixel((10, 10), (200, 30, 30, 255))
        self.assertEqual(contour.apply(image, 3, '#ffffff', 10).getpixel((25, 40))[3], 0)

    def test_print_file_keeps_the_chosen_width(self):
        args = dict(shape_name='dot', pattern_size=6, output_dpi=300, print_width_cm=5)
        plain = H.process_image(disc(), **args)
        ringed = H.process_image(disc(), contour_mm=3, contour_color='#000000', **args)
        self.assertEqual(ringed.width, plain.width)
        self.assertTrue((np.asarray(ringed)[:, :, :3][np.asarray(ringed)[:, :, 3] == 255] == 0).all(axis=1).any())

    def test_web_options_reach_preview_vector_and_preset(self):
        data = io.BytesIO()
        disc().save(data, 'PNG')
        web_bridge.open_art(data.getvalue())
        options = dict(fabric='Camiseta negra', style=next(iter(web_bridge.STYLES)), width_cm=10,
                       edge_only=True, choke_px=0, contour_mm=3, contour_color='#00ff00')
        config = web_bridge.config(options)
        self.assertEqual(web_bridge.render_args(config)['contour_mm'], 3)
        preview = Image.open(io.BytesIO(web_bridge.render(options, False, show_removed=True))).convert('RGBA')
        self.assertIn((0, 255, 0, 255), [c for _, c in preview.getcolors(100000)])
        self.assertGreater(vector_prep.clean(disc(), config).width, 300)
        self.assertEqual(vector_prep.thick(disc(), config).size, vector_prep.clean(disc(), config).size)
        saved = json.loads(web_bridge.save_preset(options))['settings']
        self.assertEqual((saved['contour_mm'], saved['contour_color']), (3, '#00ff00'))

    def test_the_summary_mentions_it(self):
        config = web_bridge.config(dict(fabric='Camiseta negra', style=next(iter(web_bridge.STYLES)),
                                        width_cm=10, edge_only=True, choke_px=0, contour_mm=3, color_auto=True))
        lines = ' '.join(texts.summary(config))
        self.assertIn('Contorno de 3 mm', lines)
        self.assertIn('color', lines.lower())

    def test_preset_limits(self):
        for bad in (dict(contour_mm=20), dict(contour_color='rojo')):
            with self.assertRaises(ValueError):
                presets.validate(bad)


if __name__ == '__main__':
    unittest.main()
