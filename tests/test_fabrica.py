import io
import unittest
from PIL import Image

import web_bridge
from simple import FABRICS, FACTORY, STYLES
from texts import FINISHES


class FabricaTest(unittest.TestCase):
    def setUp(self):
        buffer = io.BytesIO()
        Image.linear_gradient('L').resize((120, 160)).convert('RGBA').save(buffer, 'PNG')
        web_bridge.open_art(buffer.getvalue())

    def test_reach_the_screen(self):
        self.assertEqual(web_bridge.spec()['factory'], FACTORY)
        self.assertEqual(len({p['id'] for p in FACTORY}), len(FACTORY))

    def test_two_groups(self):
        groups = [p['group'] for p in FACTORY]
        self.assertEqual(set(groups), {'Por camiseta', 'Por estilo'})
        self.assertEqual(groups, sorted(groups))  # each group stays together

    def test_every_preset_renders(self):
        for preset in FACTORY:
            with self.subTest(preset['id']):
                chosen = preset['set']
                options = dict(fabric='Camiseta negra', style='Sólido limpio', width_cm=6, edge_only=True,
                               choke_px=1, garment_color='#1f3a5f', edge_style='none', edge_amount=2, advanced={})
                options.update(chosen)
                self.assertIn(options['fabric'], FABRICS)
                self.assertIn(options['style'], STYLES)
                self.assertIn(options['edge_style'], [f[0] for f in FINISHES])
                self.assertTrue(Image.open(io.BytesIO(web_bridge.render(options, True))).size[0])
                self.assertTrue(web_bridge.render(options, False))


if __name__ == '__main__':
    unittest.main()
