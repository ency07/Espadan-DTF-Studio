import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

import preflight
import presets
import vector_prep
import wear
import web_bridge
from halftone_core import HalftoneProcessor as H

ROOT = Path(__file__).resolve().parents[1]
KINDS = [k for k in wear.KINDS if k not in ('none', 'own')]


def solid(width=800, height=900):
    return Image.new('RGBA', (width, height), (200, 30, 30, 255))


def alpha(image):
    return np.asarray(image.getchannel('A'), np.float32) / 255


def removed(image):
    return 1 - alpha(image).mean()


class Desgaste(unittest.TestCase):
    def test_none_leaves_the_art_alone(self):
        art = solid()
        self.assertEqual(wear.apply(art, 'none', width_mm=200).tobytes(), art.tobytes())

    def test_every_kind_only_takes_ink_away_and_more_strength_takes_more(self):
        for kind in KINDS:
            results = [wear.apply(solid(), kind, amount, width_mm=200) for amount in (1, 2, 3)]
            amounts = [removed(r) for r in results]
            self.assertTrue(.005 < amounts[0] < amounts[1] < amounts[2] < .45, (kind, amounts))
            self.assertEqual(results[2].convert('RGB').tobytes(), solid().convert('RGB').tobytes(), kind)

    def test_same_variation_repeats_and_another_one_differs(self):
        for kind in KINDS:
            one = wear.apply(solid(), kind, seed=1, width_mm=200)
            self.assertEqual(one.tobytes(), wear.apply(solid(), kind, seed=1, width_mm=200).tobytes(), kind)
            self.assertNotEqual(one.tobytes(), wear.apply(solid(), kind, seed=2, width_mm=200).tobytes(), kind)

    def test_preview_shows_the_same_marks_as_the_print(self):
        for kind in KINDS:
            big = wear.apply(solid(3307, 3000), kind, 3, width_mm=279.99)
            small = wear.apply(solid(1102, 1000), kind, 3, width_mm=279.91)
            shrunk = big.getchannel('A').resize((1102, 1000), Image.Resampling.BOX)
            match = np.corrcoef(np.asarray(shrunk, np.float32).ravel(), alpha(small).ravel())[0, 1]
            self.assertGreater(match, .85, kind)

    def test_the_print_engine_and_vector_export_apply_it(self):
        art = solid()
        for result in (H.process_image(art, wear_kind='ink', wear_amount=3, output_dpi=100),
                       vector_prep.clean(art, dict(wear_kind='ink', wear_amount=3, print_width_cm=20,
                                                   print_size_enabled=True, output_dpi=300))):
            self.assertGreater(removed(result), .1)

    def test_the_size_check_judges_the_art_without_wear(self):
        plain = preflight.check(solid(), dict(output_dpi=100))[0]
        self.assertEqual(preflight.check(solid(), dict(output_dpi=100, wear_kind='dust', wear_amount=3))[0], plain)

    def test_web_choices_reach_the_engine_and_are_saved(self):
        options = dict(fabric='Camiseta negra', style=next(iter(web_bridge.STYLES)), width_cm=20,
                       edge_only=True, choke_px=0, wear_kind='cracks', wear_amount=3, wear_size=150, wear_seed=7)
        args = web_bridge.render_args(web_bridge.config(options))
        self.assertEqual([args[k] for k in ('wear_kind', 'wear_amount', 'wear_size', 'wear_seed')], ['cracks', 3, 150, 7])
        saved = json.loads(web_bridge.save_preset(options))['settings']
        self.assertEqual(saved['wear_seed'], 7)
        with self.assertRaises(ValueError):
            presets.validate(dict(wear_kind='lava'))

    def test_samples_for_the_buttons(self):
        web_bridge._state['source'] = solid()
        names = [name for name, png in web_bridge.wears(dict(width_cm=20))]
        self.assertEqual(names, list(wear.KINDS))
        self.assertEqual([k for k, _, _ in web_bridge.spec()['wears']], list(wear.KINDS))

    def test_the_web_ships_the_new_file(self):
        self.assertIn("'wear.py'", (ROOT / 'web/worker.js').read_text(encoding='utf-8'))
        self.assertIn(' wear.py ', (ROOT / 'vercel.json').read_text())


if __name__ == '__main__':
    unittest.main()
