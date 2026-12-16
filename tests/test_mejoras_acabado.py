import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PIL import Image
from halftone_core import HalftoneProcessor as H
import presets


def arte():
    """Fondo negro, cuadro dorado y un hueco negro interno."""
    a = np.zeros((100, 100, 4), np.uint8); a[:, :, 3] = 255
    a[20:80, 20:80, :3] = (200, 150, 40)
    a[40:60, 40:60, :3] = 0
    return Image.fromarray(a)


def alpha(**kw):
    return np.asarray(H.process_image(arte(), **kw))[:, :, 3]


class Acabado(unittest.TestCase):
    def test_solo_fondo_conserva_negro_interno(self):
        a = alpha(knockout_black=True, edge_only=True)
        self.assertEqual(a[5, 5], 0)
        self.assertEqual(a[50, 50], 255)

    def test_todo_el_negro_sigue_igual(self):
        a = alpha(knockout_black=True)
        self.assertEqual(a[50, 50], 0)

    def test_recorte_quita_exactamente_n_px(self):
        a = alpha(knockout_black=True, edge_only=True, choke_px=2)
        cols = np.nonzero(a[30])[0]
        self.assertEqual((cols[0], cols[-1]), (22, 77))

    def test_recorte_no_vuelve_transparente_el_interior(self):
        a = alpha(knockout_black=True, choke_px=1)
        self.assertEqual(a[30, 30], 255)

    def test_piso_de_tono_deja_puntos_en_sombras(self):
        a = np.full((200, 200, 4), (40, 40, 40, 255), np.uint8)
        img = Image.fromarray(a)
        kw = dict(halftone_entire=True, shape_name='line', pattern_size=20, angle=0, antialias=False)
        low = np.asarray(H.process_image(img, **kw))[:, :, 3].mean()
        high = np.asarray(H.process_image(img, tone_floor=40, **kw))[:, :, 3].mean()
        self.assertGreater(high, low)

    def test_linea_ondulada_y_ajustes_validos(self):
        out = H.process_image(arte(), shape_name='wave', halftone_entire=True)
        self.assertEqual(out.size, (100, 100))
        presets.validate(dict(shape_name='wave', edge_only=True, choke_px=1, tone_floor=30))


class Formas(unittest.TestCase):
    def test_ninguna_forma_borra_un_tono_claro(self):
        a = np.full((300, 300, 4), (220, 220, 220, 255), np.uint8)
        for shape in ('dot', 'line', 'square', 'cross', 'diamond', 'euclidean', 'ellipse', 'wave'):
            out = np.asarray(H.process_image(Image.fromarray(a), shape_name=shape, pattern_size=12,
                                             halftone_entire=True, antialias=False))
            covered = (out[:, :, 3] > 0).mean()
            self.assertGreater(covered, .6, shape)
