import os, sys, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PIL import Image
import presets, sheet, simple, vector_prep


class Salidas(unittest.TestCase):
    def test_vector_limpio_quita_fondo_sin_trama(self):
        a = np.zeros((100, 100, 4), np.uint8); a[:, :, 3] = 255
        a[20:80, 20:80, :3] = (200, 150, 40)
        out = np.asarray(vector_prep.clean(Image.fromarray(a), dict(knockout_black=True, edge_only=True)))
        self.assertEqual(out.shape, a.shape)
        self.assertEqual(out[5, 5, 3], 0)
        self.assertTrue((out[20:80, 20:80, 3] == 255).all())
        self.assertEqual(vector_prep.palette(Image.fromarray(out))[0][0], '#C89628')

    def test_hoja_sin_solapes_y_dentro_del_ancho(self):
        sizes = [(280, 340)] * 4 + [(90, 90)] * 12 + [(50, 50)] * 6
        sheets = sheet.pack(sizes, 580, 5, 1000)
        placed = [i for s in sheets for i, *_ in s['items']]
        self.assertEqual(sorted(placed), list(range(len(sizes))))
        for s in sheets:
            self.assertLessEqual(s['length'], 1000)
            boxes = [(x, y, x + w, y + h) for _, x, y, w, h, _ in s['items']]
            for n, a in enumerate(boxes):
                self.assertLessEqual(a[2], 580)
                for b in boxes[n + 1:]:
                    self.assertTrue(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])

    def test_costos(self):
        total, each, sale = sheet.costs([{'length': 1000}], [(1, 1), (1, 1)], 10000, 50)
        self.assertEqual((total, sum(each), sum(sale)), (10000, 10000, 15000))

    def test_render_mide_lo_que_debe(self):
        sheets = sheet.pack([(100, 100)], 580)
        art = Image.new('RGBA', (50, 50), (255, 0, 0, 255))
        out = sheet.render(sheets[0], [art], 580)
        self.assertEqual(out.size, (6850, 1181))

    def test_opciones_simples_son_validas(self):
        for fabric in simple.FABRICS.values():
            for style in simple.STYLES.values():
                presets.validate(dict(fabric, **style))

    def test_dialogo_de_hoja_calcula(self):
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from sheet_ui import SheetDialog
        path = Path(tempfile.mkdtemp()) / 'a.png'
        Image.new('RGBA', (100, 100), (255, 0, 0, 255)).save(path)
        dialog = SheetDialog(); dialog.add_path(path, 28, 4)
        self.assertIsNotNone(dialog.calculate())
        self.assertIn('$5.650', dialog.summary.text())


class Aplicacion(unittest.TestCase):
    def test_abrir_arte_aplica_los_pasos_y_renderiza(self):
        from PyQt6.QtWidgets import QApplication, QFileDialog
        from PyQt6.QtCore import QCoreApplication
        import time, main
        path = Path(tempfile.mkdtemp()) / 'a.png'
        a = np.zeros((600, 600, 4), np.uint8); a[:, :, 3] = 255
        a[100:500, 100:500, :3] = (200, 150, 40)
        Image.fromarray(a).save(path)
        app = main.HalftoneApp()
        original = QFileDialog.getOpenFileName
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(path), ''))
        try:
            app.load_image()
            end = time.time() + 30
            while app.processed_image is None and time.time() < end:
                QCoreApplication.processEvents(); time.sleep(.02)
        finally:
            QFileDialog.getOpenFileName = original
        self.assertIsNotNone(app.processed_image)
        self.assertEqual(app.processed_image.width, round(28 / 2.54 * 300))
        self.assertEqual(np.asarray(app.processed_image)[10, 10, 3], 0)
        app.shutdown(); app.ui.close()
