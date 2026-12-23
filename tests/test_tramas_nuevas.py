import unittest

import numpy as np
from PIL import Image

import presets
import texts
import web_bridge
from halftone_core import HalftoneProcessor as H

NEW = ('swell', 'crosshatch', 'rings', 'brick', 'star', 'latin')


def grey(alpha=128, level=128, size=(240, 240)):
    return Image.new('RGBA', size, (level, level, level, alpha))


def render(source, shape, angle=0, cell=24, **options):
    out = H.process_image(source, shape_name=shape, angle=angle, pattern_size=cell, antialias=False, **options)
    return np.asarray(out.getchannel('A')) > 127


class TramasNuevas(unittest.TestCase):
    def test_half_transparent_stays_about_half_covered(self):
        for shape in NEW[1:]:
            self.assertAlmostEqual(render(grey(), shape).mean(), .5, delta=.06, msg=shape)

    def test_each_one_looks_different(self):
        seen = [render(grey(), shape) for shape in NEW[1:] + ('line', 'dot', 'cross', 'square')]
        for i, a in enumerate(seen):
            for b in seen[i + 1:]:
                self.assertGreater((a != b).mean(), .08)

    def test_swell_lines_follow_the_tone_of_solid_art(self):
        ramp = np.tile(np.linspace(20, 235, 240).astype(np.uint8), (240, 1))
        art = Image.merge('RGBA', [Image.fromarray(ramp)] * 3 + [Image.new('L', (240, 240), 255)])
        ink = render(art, 'swell', angle=90)
        dark, light = ink[:, 10:50].mean(), ink[:, 190:230].mean()
        self.assertGreater(light, dark + .35)
        self.assertGreater(dark, .1)                       # the lines never disappear
        self.assertLess(light, .97)                        # nor close up completely
        on_white = render(art, 'swell', angle=90, tone_invert=True)  # light shirt: the other way round
        self.assertGreater(on_white[:, 10:50].mean(), on_white[:, 190:230].mean() + .35)

    def test_swell_leaves_see_through_pixels_to_the_screen(self):
        self.assertFalse(render(grey(alpha=0), 'swell').any())

    def test_crosshatch_is_a_grid_of_continuous_lines(self):
        ink = render(grey(alpha=110), 'crosshatch')
        self.assertTrue(ink.all(axis=0).any())
        self.assertTrue(ink.all(axis=1).any())

    def test_rings_turn_around_the_middle(self):
        ink = render(grey(), 'rings')
        self.assertLess((ink != np.rot90(ink)).mean(), .03)
        self.assertGreater((ink != np.roll(ink, 12, axis=1)).mean(), .2)

    def test_crosses_stay_upright_whatever_the_angle(self):
        art = grey(alpha=90)
        self.assertTrue((render(art, 'latin', angle=45, cell=48) == render(art, 'latin', cell=48)).all())
        ink = render(art, 'latin', cell=48)
        self.assertGreater((ink != np.flipud(ink)).mean(), .05)      # crossbar high, not in the middle
        self.assertLess((ink != np.fliplr(ink)).mean(), .05)

    def test_they_can_be_chosen_saved_and_used_in_a_zone(self):
        listed = [key for key, _ in texts.SHAPES]
        for shape in NEW:
            self.assertIn(shape, listed)
            self.assertEqual(presets.validate(dict(presets.DEFAULTS, shape_name=shape))['shape_name'], shape)
            self.assertIn(shape, web_bridge.ZONE_ANGLES)
            self.assertIn(shape, texts.ZONE_SUMMARY)
            half = Image.new('L', (240, 240), 0)
            half.paste(255, (0, 0, 120, 240))
            out = H.process_image(grey(alpha=255), pattern_size=24, zones=[(half, shape, 20, 0)])
            alpha = np.asarray(out.getchannel('A'))
            self.assertLess(alpha[:, :110].mean(), 250, shape)
            self.assertTrue((alpha[:, 130:] == 255).all(), shape)


if __name__ == '__main__':
    unittest.main()
