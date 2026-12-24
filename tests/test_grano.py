import unittest

import numpy as np
from PIL import Image

import presets
import texts
import web_bridge
from halftone_core import HalftoneProcessor as H


def grey(alpha, size=(600, 600)):
    return Image.new('RGBA', size, (128, 128, 128, alpha))


def render(alpha, size=(600, 600), cell=12, angle=0):
    out = H.process_image(grey(alpha, size), shape_name='grain', angle=angle, pattern_size=cell, antialias=False)
    return np.asarray(out.getchannel('A')) > 127


class GranoNatural(unittest.TestCase):
    def test_coverage_follows_the_tone(self):
        for alpha in (50, 128, 200):
            self.assertAlmostEqual(render(alpha).mean(), alpha / 255, delta=.05)

    def test_it_never_repeats(self):
        ink = render(128)
        for shift in range(4, 120):
            self.assertLess((ink[:, shift:] == ink[:, :-shift]).mean(), .7)
            self.assertLess((ink[shift:] == ink[:-shift]).mean(), .7)

    def test_it_is_even_without_blotches(self):
        ink = render(128)
        blocks = ink.reshape(20, 30, 20, 30).mean(axis=(1, 3))
        self.assertLess(blocks.std(), .05)

    def test_same_file_every_time_and_angle_does_not_matter(self):
        self.assertTrue((render(128) == render(128, angle=45)).all())

    def test_bigger_cells_give_bigger_grains(self):
        changes = lambda ink: (ink[:, 1:] != ink[:, :-1]).mean()
        self.assertGreater(changes(render(128, cell=9)), changes(render(128, cell=24)) * 1.7)

    def test_tall_art_longer_than_one_strip(self):
        ink = render(128, size=(200, 700))
        self.assertAlmostEqual(ink[520:].mean(), .5, delta=.05)

    def test_it_can_be_chosen_saved_and_used_in_a_zone(self):
        self.assertIn('grain', [key for key, _ in texts.SHAPES])
        self.assertEqual(presets.validate(dict(presets.DEFAULTS, shape_name='grain'))['shape_name'], 'grain')
        self.assertIn('grain', web_bridge.ZONE_ANGLES)
        self.assertIn('grain', texts.ZONE_SUMMARY)
        half = Image.new('L', (600, 600), 0)
        half.paste(255, (0, 0, 300, 600))
        out = np.asarray(H.process_image(grey(255), zones=[(half, 'grain', 25, 0)]).getchannel('A'))
        self.assertLess(out[:, :290].mean(), 250)
        self.assertTrue((out[:, 310:] == 255).all())


if __name__ == '__main__':
    unittest.main()
