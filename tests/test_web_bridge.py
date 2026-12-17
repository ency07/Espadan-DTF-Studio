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
