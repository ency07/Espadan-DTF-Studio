import unittest
import numpy as np
from PIL import Image, ImageDraw

from halftone_core import HalftoneProcessor as H

SHAPES = ('dot', 'line', 'square', 'cross', 'diamond', 'euclidean', 'ellipse', 'wave')


def art(draw, size=(300, 200)):
    image = Image.new('RGBA', size, (0, 0, 0, 0))
    draw(ImageDraw.Draw(image))
    return image


def alpha_of(image, **options):
    base = dict(min_dot_px=1, antialias=False, output_dpi=300)
    base.update(options)
    return np.asarray(H.process_image(image, **base).getchannel('A'))


class Recorte(unittest.TestCase):
    def test_lineas_finas_sobreviven_al_recorte(self):
        for width in (1, 2, 4, 6):
            for choke in (1, 3):
                source = art(lambda d: d.rectangle((20, 20, 20 + width - 1, 179), fill=(255, 0, 0, 255)))
                kept = (alpha_of(source, choke_px=choke) > 0).sum()
                self.assertEqual(kept, width * 160, f'línea de {width}px con recorte {choke}')

    def test_linea_fina_inclinada_sobrevive(self):
        source = art(lambda d: d.line((10, 10, 190, 150), fill=(255, 0, 0, 255), width=4))
        before = (np.asarray(source)[:, :, 3] > 0).sum()
        self.assertGreater((alpha_of(source, choke_px=1) > 0).sum(), before * .97)

    def test_figura_gruesa_se_sigue_recortando(self):
        source = art(lambda d: d.rectangle((50, 50, 149, 149), fill=(255, 0, 0, 255)))
        self.assertEqual((alpha_of(source, choke_px=2) > 0).sum(), 96 * 96)

    def test_orilla_curva_gruesa_se_recorta_toda(self):
        source = art(lambda d: d.ellipse((20, 20, 180, 180), fill=(255, 0, 0, 255)))
        solid = np.asarray(source)[:, :, 3] > 0
        inner = np.ones_like(solid)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                inner &= np.roll(solid, (dy, dx), (0, 1))
        border = solid & ~inner
        left = (alpha_of(source, choke_px=1) > 0) & border
        self.assertEqual(left.sum(), 0)


class Tonos(unittest.TestCase):
    def coverage(self, shape, gray, angle=22, antialias=False):
        source = Image.new('RGBA', (600, 600), (200, 0, 0, gray))
        out = alpha_of(source, shape_name=shape, angle=angle, lpi=35.0, antialias=antialias)
        return out.astype(float).mean() / 255

    def test_cada_forma_conserva_el_tono(self):
        for shape in SHAPES:
            for percent in (10, 25, 50, 75, 90):
                got = self.coverage(shape, round(percent * 2.55)) * 100
                self.assertAlmostEqual(got, percent, delta=3, msg=f'{shape} al {percent}%')

    def test_bordes_suaves_no_cambian_el_tono(self):
        for shape in SHAPES:
            got = self.coverage(shape, 128, antialias=True) * 100
            self.assertAlmostEqual(got, 50, delta=4, msg=shape)

    def test_transparente_y_solido_siguen_igual(self):
        for shape in SHAPES:
            self.assertEqual(self.coverage(shape, 0), 0)
            self.assertEqual(self.coverage(shape, 255), 1)

    def test_elipse_mantiene_puntos_separados_en_tonos_claros(self):
        source = Image.new('RGBA', (1200, 1200), (200, 0, 0, round(.35 * 255)))
        out = alpha_of(source, shape_name='ellipse', angle=22, lpi=35.0)
        starts, lengths, label = H._label_runs(out > 0)
        sizes = np.bincount(label, weights=lengths)
        sizes = sizes[sizes > 0]
        cell = (300 / 35) ** 2
        self.assertLess(np.median(sizes), cell)


if __name__ == '__main__':
    unittest.main()
