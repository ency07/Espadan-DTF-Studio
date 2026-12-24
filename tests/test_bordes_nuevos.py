import io
import unittest

import numpy as np
from PIL import Image, ImageDraw

import edges
import presets
import texts
import web_bridge
from halftone_core import HalftoneProcessor as H

NEW = ('paper', 'smoke', 'round', 'frame', 'shape')


def art(width=800, height=1000):
    return Image.new('RGBA', (width, height), (120, 90, 60, 255))


def alpha(image):
    return np.asarray(image.getchannel('A'))


def disc():
    picture = Image.new('RGB', (400, 400), 'white')
    ImageDraw.Draw(picture).ellipse((10, 10, 390, 390), fill='black')
    return picture


def finish(style, **options):
    return alpha(edges.apply(art(), style, shape=disc() if style == 'shape' else None, **options))


class BordesNuevos(unittest.TestCase):
    def test_each_cuts_the_corners_and_keeps_the_middle(self):
        for style in NEW:
            a = finish(style)
            self.assertGreater((a[350:650, 250:550] > 200).mean(), .98, style)
            if style != 'frame':
                self.assertLess(a[:25, :25].mean(), 90, style)

    def test_they_differ_from_each_other_and_from_the_old_ones(self):
        seen = [finish(style) > 127 for style in NEW + ('worn', 'vignette', 'brush', 'splatter')]
        for i, a in enumerate(seen):
            for b in seen[i + 1:]:
                self.assertGreater((a != b).mean(), .02)

    def test_the_frame_is_a_line_apart_from_the_picture(self):
        row = finish('frame')[500] > 127
        runs = 1 + int((row[1:] != row[:-1]).sum())
        self.assertEqual(runs, 5)               # line, gap, picture, gap, line
        self.assertTrue(row[0] and row[-1])

    def test_more_amount_bites_more(self):
        for style in ('paper', 'smoke', 'round'):
            self.assertLess(finish(style, amount=3).mean(), finish(style, amount=1).mean(), style)

    def test_own_shape_uses_transparency_when_there_is_one(self):
        picture = Image.new('RGBA', (400, 400), (0, 0, 0, 0))
        ImageDraw.Draw(picture).ellipse((10, 10, 390, 390), fill=(255, 255, 255, 255))
        a = alpha(edges.apply(art(), 'shape', shape=picture))
        self.assertGreater(a[500, 400], 200)
        self.assertLess(a[5, 5], 20)

    def test_without_a_shape_nothing_is_cut(self):
        self.assertTrue((alpha(edges.apply(art(), 'shape')) == 255).all())

    def test_listed_saved_and_applied_from_the_screen(self):
        listed = [key for key, *_ in texts.FINISHES]
        for style in NEW:
            self.assertIn(style, listed)
            self.assertEqual(presets.validate(dict(edge_style=style))['edge_style'], style)
        data = io.BytesIO()
        disc().save(data, 'PNG')
        web_bridge.set_edge_shape(data.getvalue())
        source = io.BytesIO()
        art(300, 300).save(source, 'PNG')
        web_bridge.open_art(source.getvalue())
        options = dict(fabric='No quitar ningún color', style='Sólido limpio', width_cm=5, edge_only=True,
                       choke_px=0, garment_color='#000000', edge_style='shape')
        out = Image.open(io.BytesIO(web_bridge.render(options, True)))
        self.assertEqual(out.getpixel((2, 2))[3], 0)
        self.assertNotIn('edge_shape_path', web_bridge.load_preset(web_bridge.save_preset(options)))
        web_bridge.clear_edge_shape()
        self.assertEqual(Image.open(io.BytesIO(web_bridge.render(options, True))).getpixel((2, 2))[3], 255)


if __name__ == '__main__':
    unittest.main()
