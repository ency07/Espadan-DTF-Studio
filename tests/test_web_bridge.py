"""The web version must produce the same settings and pixels as the desktop app."""
import io
import os
import unittest
from PIL import Image, ImageDraw

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import web_bridge
from simple import FABRICS, STYLES


def art_bytes():
    image = Image.new('RGBA', (400, 500), (0, 0, 0, 255))
    draw = ImageDraw.Draw(image)
    draw.ellipse((60, 80, 340, 380), fill=(212, 86, 8, 255))
    draw.rectangle((150, 200, 250, 260), fill=(0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, 'PNG')
    return buffer.getvalue()


def options(**changes):
    return dict(fabric='Camiseta negra', style='Sólido limpio', width_cm=10, edge_only=True,
                choke_px=1, garment_color='#1f3a5f', **changes)


class WebBridgeTests(unittest.TestCase):
    def setUp(self):
        web_bridge.open_art(art_bytes())

    def test_same_arguments_as_desktop(self):
        from main import HalftoneApp
        controller = HalftoneApp()
        controller.timer.timeout.disconnect()
        controller.source_image = web_bridge._state['source']
        controller.garment_knockout_color = '#1f3a5f'
        for fabric in FABRICS:
            for style in STYLES:
                controller.ui.combo_fabric.setCurrentText(fabric)
                controller.ui.combo_style.setCurrentText(style)
                controller.ui.spin_width.setValue(10)
                controller.ui.chk_edge_only.setChecked(True)
                controller.ui.spin_choke.setValue(1)
                controller.apply_simple()
                desktop = controller.settings()
                chosen = dict(options(), fabric=fabric, style=style)
                web = web_bridge.render_args(web_bridge.config(chosen))
                self.assertEqual(web, desktop, (fabric, style))

    def test_final_is_300_dpi_and_preview_is_smaller(self):
        final = Image.open(io.BytesIO(web_bridge.render(options(), True)))
        preview = Image.open(io.BytesIO(web_bridge.render(options(), False)))
        self.assertEqual(final.width, 1181)
        self.assertEqual(round(final.info['dpi'][0]), 300)
        self.assertEqual(preview.width, 591)
        self.assertEqual(final.getpixel((2, 2))[3], 0)

    def test_every_choice_renders_a_preview(self):
        for fabric in FABRICS:
            for style in STYLES:
                web_bridge.render(dict(options(), fabric=fabric, style=style), False)

    def test_vector_and_sheet(self):
        png, colors = web_bridge.vector(options(), None)
        self.assertTrue(colors)
        web_bridge.add_design('a', png)
        items = [dict(key='a', name='arte', width_cm=10, copies=3)]
        result = web_bridge.quote(items, 58, 100, 5, 10000, 50)
        self.assertEqual(result['sheets'], 1)
        self.assertEqual(len(result['rows']), 1)
        sheet = Image.open(io.BytesIO(web_bridge.sheet_png(items, 58, 100, 5, 0, False)))
        self.assertEqual(sheet.width, 6850)


if __name__ == '__main__':
    unittest.main()


class RecorteTest(unittest.TestCase):
    def setUp(self):
        import io
        from PIL import Image
        buffer = io.BytesIO()
        Image.new('RGBA', (40, 20), (200, 30, 30, 255)).save(buffer, 'PNG')
        web_bridge.open_art(buffer.getvalue())

    def alpha(self, x):
        return web_bridge._state['source'].getpixel((x, 10))[3]

    def test_el_recorte_quita_y_se_puede_devolver(self):
        pixels = web_bridge.editor_pixels()
        self.assertEqual((pixels['width'], pixels['height'], len(pixels['data'])), (40, 20, 40 * 20 * 4))
        mask = bytearray(40 * 20)
        for y in range(20):
            mask[y * 40:y * 40 + 20] = b'\xff' * 20
        web_bridge.set_cut(40, 20, bytes(mask))
        self.assertEqual((self.alpha(5), self.alpha(35)), (0, 255))
        web_bridge.set_cut(40, 20, bytes(40 * 20))
        self.assertEqual(self.alpha(5), 255)

    def test_arte_grande_se_edita_reducido(self):
        import io
        from PIL import Image
        buffer = io.BytesIO()
        Image.new('RGBA', (4000, 1000), (1, 2, 3, 255)).save(buffer, 'PNG')
        web_bridge.open_art(buffer.getvalue())
        pixels = web_bridge.editor_pixels()
        self.assertEqual((pixels['width'], pixels['height']), (2000, 500))
        web_bridge.set_cut(2000, 500, b'\xff' * (2000 * 500))
        self.assertEqual(web_bridge._state['source'].size, (4000, 1000))
        self.assertEqual(web_bridge._state['source'].getextrema()[3], (0, 0))
