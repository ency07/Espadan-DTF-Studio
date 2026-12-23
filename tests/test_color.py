import json
import unittest

import numpy as np
from PIL import Image

import color_adjust
import presets
import vector_prep
import web_bridge
from halftone_core import HalftoneProcessor as H


def art(values=((100, 80, 60), (160, 150, 140))):
    image = Image.new('RGBA', (200, 100), values[0] + (255,))
    image.paste(values[1] + (128,), (100, 0, 200, 100))
    return image


def rgb(image, x=20):
    return image.convert('RGBA').getpixel((x, 50))[:3]


class Color(unittest.TestCase):
    def test_neutral_changes_nothing(self):
        self.assertEqual(color_adjust.apply(art()).tobytes(), art().tobytes())

    def test_each_control_moves_the_color_and_never_the_transparency(self):
        self.assertGreater(sum(rgb(color_adjust.apply(art(), brightness=20))), sum(rgb(art())))
        more = color_adjust.apply(art(), contrast=30)
        self.assertLess(rgb(more)[2], 60)
        self.assertGreater(rgb(more, 150)[0], 160)
        gray = rgb(color_adjust.apply(art(), saturation=-50))
        self.assertLess(gray[0] - gray[2], 40)
        for changed in (more, color_adjust.apply(art(), auto=True)):
            self.assertEqual(changed.getchannel('A').tobytes(), art().getchannel('A').tobytes())

    def test_auto_stretches_a_washed_out_picture(self):
        result = color_adjust.apply(art(), auto=True)
        self.assertLess(max(rgb(result)), max(rgb(art())) - 30)
        self.assertGreater(max(rgb(result, 150)), 200)

    def test_auto_ignores_invisible_pixels_and_leaves_flat_art_alone(self):
        flat = art(((90, 90, 90), (90, 90, 90)))
        self.assertEqual(color_adjust.apply(flat, auto=True).tobytes(), flat.tobytes())

    def test_print_file_keeps_the_same_cut_with_new_colors(self):
        args = dict(shape_name='dot', pattern_size=8, knockout_black=True)
        plain = H.process_image(art(), **args)
        brighter = H.process_image(art(), color_brightness=30, **args)
        self.assertEqual(plain.getchannel('A').tobytes(), brighter.getchannel('A').tobytes())
        self.assertGreater(sum(rgb(brighter)), sum(rgb(plain)))

    def test_web_options_reach_print_vector_and_preset(self):
        options = dict(fabric='Camiseta negra', style=next(iter(web_bridge.STYLES)), width_cm=20,
                       edge_only=True, choke_px=0, color_brightness=30, color_auto=True)
        config = web_bridge.config(options)
        args = web_bridge.render_args(config)
        self.assertEqual((args['color_brightness'], args['color_auto']), (30, True))
        self.assertNotEqual(rgb(vector_prep.clean(art(), config)), rgb(art()))
        saved = json.loads(web_bridge.save_preset(options))['settings']
        self.assertEqual(saved['color_brightness'], 30)

    def test_preset_limits(self):
        with self.assertRaises(ValueError):
            presets.validate(dict(color_contrast=80))


if __name__ == '__main__':
    unittest.main()
