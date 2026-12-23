"""Regresiones de la auditoría: hoja de film, formas de trama y preajustes dañados."""
import io
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import web_bridge
from halftone_library import PatternLibrary


def png(width, height, dpi=None):
    image = Image.new('RGBA', (width + 200, height + 200), (0, 0, 0, 0))
    image.paste((200, 30, 30, 255), (100, 100, 100 + width, 100 + height))
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', **({'dpi': (dpi, dpi)} if dpi else {}))
    return buffer.getvalue()


class HojaTest(unittest.TestCase):
    def test_propone_el_ancho_real_del_archivo(self):
        info = web_bridge.add_design('a', png(1968, 500, 300))
        self.assertAlmostEqual(info['width_cm'], 16.662, places=2)

    def test_sin_dpi_util_se_asume_300(self):
        for dpi in (None, 72):
            self.assertAlmostEqual(web_bridge.add_design('a', png(1181, 300, dpi))['width_cm'], 10, places=1)

    def test_con_ese_ancho_entra_pixel_por_pixel(self):
        info = web_bridge.add_design('a', png(1968, 500, 300))
        items = [dict(key='a', name='a', width_cm=info['width_cm'], copies=1)]
        out = Image.open(io.BytesIO(web_bridge.sheet_png(items, 58, 100, 5, 0, False)))
        box = out.getchannel('A').getbbox()
        self.assertEqual((box[2] - box[0], box[3] - box[1]), (1968, 500))

    def test_el_programa_de_pc_propone_lo_mismo(self):
        from PyQt6.QtWidgets import QApplication
        import sheet_ui
        app = QApplication.instance() or QApplication([])  # se guarda para que no se cierre
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.png')
            with open(path, 'wb') as out:
                out.write(png(1968, 500, 300))
            dialog = sheet_ui.SheetDialog()
            dialog.add_path(path)
            images, sizes, _, _ = dialog.plan()
        self.assertEqual(round(sizes[0][0] / 25.4 * 300), 1968)

    def test_el_programa_de_pc_avisa_si_cambias_el_ancho(self):
        from PyQt6.QtWidgets import QApplication
        import sheet_ui
        app = QApplication.instance() or QApplication([])  # se guarda para que no se cierre
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.png')
            with open(path, 'wb') as out:
                out.write(png(1968, 500, 300))
            dialog = sheet_ui.SheetDialog()
            dialog.add_path(path)
        width = dialog.table.cellWidget(0, 1)
        width.setValue(28)
        self.assertIn('16.66', dialog.summary.text())
        width.setValue(16.66)
        self.assertEqual(dialog.summary.text(), '')


class FormasTest(unittest.TestCase):
    def test_todas_las_formas_respetan_el_tamano_pedido(self):
        """La frecuencia principal de cada forma es de un ciclo por celda."""
        cycles, n = 32, 1024
        axis = np.arange(n) * (2 * np.pi * cycles / n)
        x, y = np.meshgrid(axis, axis)
        window = np.outer(np.hanning(n), np.hanning(n))
        for shape in ('dot', 'line', 'square', 'cross', 'diamond', 'euclidean', 'ellipse', 'wave'):
            with self.subTest(shape):
                values = getattr(PatternLibrary, shape)(x, y)
                power = np.abs(np.fft.rfft2((values - values.mean()) * window))
                row, col = np.unravel_index(np.argmax(power), power.shape)
                row = row if row <= n // 2 else row - n
                self.assertAlmostEqual(np.hypot(row, col) / cycles, 1, delta=.06)


class PreajusteDanadoTest(unittest.TestCase):
    def test_dice_cuales_sirven(self):
        sets = [{'lpi': 35.0}, {'raro': 1}, {'lpi': 'x'}, {}, {'angle': 22.5}, None,
                {'garment_color': 'zzz', 'knockout_garment': True}]
        self.assertEqual(web_bridge.usable(sets), [True, False, False, True, False, True, False])


if __name__ == '__main__':
    unittest.main()
