import io
import json
import unittest

import numpy as np
from PIL import Image, ImageDraw

import presets
import vector_prep
import wear
import web_bridge


def solid(width=600, height=600):
    return Image.new('RGBA', (width, height), (200, 30, 30, 255))


def texture(background=255, mark=0):
    """A square with a mark in the left half, like a stain on paper."""
    image = Image.new('L', (300, 300), background)
    ImageDraw.Draw(image).rectangle((30, 100, 110, 200), fill=mark)
    return image


def alpha(image):
    return np.asarray(image.getchannel('A'), np.float32) / 255


def own(image, **kwargs):
    kwargs.setdefault('width_mm', 200)
    return wear.apply(solid(), 'own', texture=image, **kwargs)


class TexturaPropia(unittest.TestCase):
    def test_dark_marks_take_the_ink_and_the_paper_stays(self):
        result = alpha(own(texture()))
        self.assertLess(result[300, 140], .1)
        self.assertGreater(result[300, 450], .99)
        self.assertGreater(result[30, 140], .99)

    def test_white_marks_on_black_work_without_touching_anything(self):
        result = alpha(own(texture(0, 255)))
        self.assertLess(result[300, 140], .1)
        self.assertGreater(result[300, 450], .99)

    def test_invert_swaps_it(self):
        result = alpha(own(texture(), invert=True))
        self.assertGreater(result[300, 140], .99)

    def test_a_flat_image_removes_nothing(self):
        self.assertGreater(alpha(own(Image.new('L', (100, 100), 128))).min(), .99)

    def test_size_repeats_it_and_another_variation_moves_it(self):
        small = alpha(own(texture(), size=50))
        self.assertLess(small[150, 70], .1)
        self.assertNotEqual(own(texture()).tobytes(), own(texture(), seed=2).tobytes())

    def test_without_a_texture_nothing_changes(self):
        self.assertEqual(wear.apply(solid(), 'own', width_mm=200).tobytes(), solid().tobytes())

    def test_web_upload_reaches_the_print_and_vector_files(self):
        data = io.BytesIO()
        texture().save(data, 'PNG')
        web_bridge.set_texture(data.getvalue())
        options = dict(fabric='Camiseta negra', style=next(iter(web_bridge.STYLES)), width_cm=20,
                       edge_only=True, choke_px=0, wear_kind='own', wear_invert=False)
        config = web_bridge.config(options)
        args = web_bridge.render_args(config)
        self.assertTrue(args['wear_texture_path'])
        cleaned = vector_prep.clean(solid(), config)
        self.assertLess(alpha(cleaned)[300, 140], .1)
        saved = json.loads(web_bridge.save_preset(options))['settings']
        self.assertIsNone(saved['wear_texture_path'])
        self.assertNotIn('wear_texture_path', web_bridge.load_preset(web_bridge.save_preset(options)))
        web_bridge.clear_texture()
        self.assertIsNone(web_bridge.render_args(web_bridge.config(options))['wear_texture_path'])

    def test_preset_accepts_it(self):
        self.assertEqual(presets.validate(dict(wear_kind='own', wear_invert=True))['wear_kind'], 'own')


if __name__ == '__main__':
    unittest.main()
