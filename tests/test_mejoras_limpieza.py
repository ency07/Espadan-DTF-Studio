import sys, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PIL import Image
from halftone_core import HalftoneProcessor as H


class Limpieza(unittest.TestCase):
    def test_no_borra_trazo_que_cruza_franjas(self):
        a = np.zeros((600, 100, 4), np.uint8)
        a[254:294, 40:50] = 255
        out = np.asarray(H.process_image(Image.fromarray(a), min_dot_px=5))
        self.assertEqual(int((out[:, :, 3] > 0).sum()), 400)

    def test_rapida_en_imagen_grande(self):
        a = np.full((2400, 2400, 4), (200, 150, 40, 255), np.uint8)
        start = time.time()
        H.process_image(Image.fromarray(a), min_dot_px=2)
        self.assertLess(time.time() - start, 4)
