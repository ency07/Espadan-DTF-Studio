"""Plain-language controls and the advanced features of the web version."""
import io
import unittest
from PIL import Image
import presets
import texts
import web_bridge
from simple import STYLES
from tests.test_web_bridge import art_bytes, options


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        web_bridge.open_art(art_bytes())
        web_bridge._state['mask'] = None

    def test_every_control_is_a_real_setting_with_help(self):
        for control in texts.CONTROLS:
            self.assertIn(control['key'], presets.DEFAULTS)
            self.assertTrue(control['help'] and control['label'])
        self.assertEqual(set(texts.STYLE_HELP), set(STYLES))
        self.assertEqual(set(texts.RECIPES) - set(presets.BUILTINS), set())

    def test_every_shape_and_grain_renders(self):
        for shape, _ in texts.SHAPES:
            if shape != 'custom':
                web_bridge.render(dict(options(), advanced=dict(shape_name=shape, halftone_entire=True)), False)
        for dither in ('floyd-steinberg', 'bayer'):
            web_bridge.render(dict(options(), advanced=dict(dither_method=dither)), False)
        web_bridge.render(dict(options(), advanced=dict(lpi=60.0)), False)

    def test_custom_shape_needs_an_image(self):
        chosen = dict(options(), advanced=dict(shape_name='custom'))
        with self.assertRaises(ValueError):
            web_bridge.render(chosen, False)
        web_bridge.set_mask(art_bytes())
        web_bridge.render(chosen, False)

    def test_recipes_apply(self):
        for name in texts.RECIPES:
            web_bridge.render(dict(options(), advanced=web_bridge.recipe(name)), False)

    def test_saved_settings_open_on_desktop_and_web(self):
        data = web_bridge.save_preset(dict(options(), advanced=dict(shape_name='diamond', ink_reduction=25)))
        loaded = web_bridge.load_preset(data)
        self.assertEqual((loaded['shape_name'], loaded['ink_reduction']), ('diamond', 25))
        import json
        presets.validate(json.loads(data)['settings'])

    def test_removed_is_red_and_tiff_keeps_dpi(self):
        marked = Image.open(io.BytesIO(web_bridge.render(options(), False, True)))
        self.assertEqual(marked.getpixel((2, 2)), (255, 60, 60, 255))
        tiff = Image.open(io.BytesIO(web_bridge.render(options(), True, False, True)))
        self.assertEqual((tiff.format, round(tiff.info['dpi'][0])), ('TIFF', 300))

    def test_one_sample_per_style_and_a_summary(self):
        samples = web_bridge.thumbnails(options())
        self.assertEqual([name for name, _ in samples], list(STYLES))
        lines = web_bridge.values(options())['summary']
        self.assertIn('Se quita el negro solo en el fondo de afuera.', lines)


if __name__ == '__main__':
    unittest.main()
