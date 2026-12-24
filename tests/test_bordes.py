import os
import sys
import unittest
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import edges
import presets
import vector_prep
from halftone_core import HalftoneProcessor as H


def art(w=300, h=420):
    return Image.new('RGBA', (w, h), (200, 120, 30, 255))


def alpha(image):
    return np.asarray(image)[:, :, 3]


# 'frame' keeps the border on purpose and 'shape' needs a picture: both are tested in test_bordes_nuevos.
BREAKS = [style for style in edges.FINISHES[1:] if style not in ('frame', 'shape')]


class TestBordes(unittest.TestCase):
    def test_every_finish_opens_the_corners_and_keeps_the_middle(self):
        for style in BREAKS:
            a = alpha(edges.apply(art(), style, 2))
            self.assertLess(a[:6, :6].mean(), 160, style)
            self.assertGreater(a[190:230, 130:170].mean(), 250, style)

    def test_more_amount_removes_more(self):
        for style in BREAKS:
            kept = [alpha(edges.apply(art(), style, n)).mean() for n in (1, 2, 3)]
            self.assertGreater(kept[0], kept[1], style)
            self.assertGreater(kept[1], kept[2], style)

    def test_depth_controls_how_far_the_break_goes_in(self):
        for style in BREAKS:
            kept = [alpha(edges.apply(art(), style, 2, depth=d)).mean() for d in (50, 100, 180)]
            self.assertGreater(kept[0], kept[1], style)
            self.assertGreater(kept[1], kept[2], style)

    def test_drop_size_only_changes_the_splatter(self):
        small, big = (alpha(edges.apply(art(), 'splatter', 2, drop=d)) for d in (50, 220))
        self.assertGreater(big.astype(int).sum(), small.astype(int).sum())
        same = [alpha(edges.apply(art(), 'worn', 2, drop=d)) for d in (50, 220)]
        self.assertTrue(np.array_equal(*same))

    def test_fine_settings_are_saved_and_checked(self):
        saved = presets.validate(dict(edge_depth=150, edge_drop=60))
        self.assertEqual((saved['edge_depth'], saved['edge_drop']), (150, 60))
        with self.assertRaises(ValueError):
            presets.validate(dict(edge_depth=10))

    def test_none_leaves_art_alone(self):
        source = art()
        self.assertIs(edges.apply(source, 'none', 2), source)

    def test_cut_out_is_finished_around_the_figure(self):
        source = Image.new('RGBA', (600, 600), (0, 0, 0, 0))
        source.paste(art(200, 200), (200, 200))
        a = alpha(edges.apply(source, 'worn', 2))
        self.assertEqual(int(a[:190].max()), 0)
        self.assertLess(a[200:204, 200:204].mean(), 160)

    def test_processing_prints_the_fade_as_hard_dots(self):
        result = H.process_image(art(), edge_style='vignette', edge_amount=2, pattern_size=6, antialias=False)
        a = alpha(result)
        self.assertEqual(int(a[:6, :6].max()), 0)
        self.assertEqual(set(np.unique(a).tolist()), {0, 255})

    def test_vector_output_gets_the_same_finish(self):
        self.assertEqual(int(alpha(vector_prep.clean(art(), dict(edge_style='worn', edge_amount=2)))[0, 0]), 0)

    def test_setting_is_saved_and_checked(self):
        self.assertEqual(presets.validate(dict(edge_style='brush', edge_amount=3))['edge_style'], 'brush')
        with self.assertRaises(ValueError):
            presets.validate(dict(edge_style='zigzag'))


if __name__ == '__main__':
    unittest.main()
