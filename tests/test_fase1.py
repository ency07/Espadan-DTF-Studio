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


class Revision(unittest.TestCase):
    ARGS = dict(output_dpi=300, print_width_cm=10.0, knockout_black=False, edge_only=False)

    def kinds(self, draw, **extra):
        import preflight
        source = art(draw, (1181, 591))  # 10 x 5 cm a 300 DPI
        issues, marked = preflight.check(source, dict(self.ARGS, **extra))
        self.assertLessEqual(max(marked.size), 1600)
        return {issue['kind'] for issue in issues}

    def test_figura_solida_sale_limpia(self):
        self.assertEqual(self.kinds(lambda d: d.ellipse((100, 50, 500, 450), fill=(255, 0, 0, 255))), set())

    def test_avisa_linea_de_menos_de_medio_mm(self):
        self.assertIn('lineas', self.kinds(lambda d: d.rectangle((100, 100, 102, 500), fill=(255, 0, 0, 255))))

    def test_linea_de_un_mm_no_avisa(self):
        self.assertEqual(self.kinds(lambda d: d.rectangle((100, 100, 111, 500), fill=(255, 0, 0, 255))), set())

    def test_avisa_huecos_que_se_tapan(self):
        def draw(d):
            d.rectangle((100, 100, 300, 500), fill=(255, 0, 0, 255))
            d.rectangle((304, 100, 500, 500), fill=(255, 0, 0, 255))
        self.assertIn('huecos', self.kinds(draw))

    def test_avisa_puntos_sueltos(self):
        def draw(d):
            for x in range(100, 900, 100):
                d.rectangle((x, 200, x + 5, 205), fill=(255, 0, 0, 255))
        self.assertIn('puntos', self.kinds(draw))


class ColorAlAbrir(unittest.TestCase):
    def reopen(self, image, fmt, **save):
        import io
        buffer = io.BytesIO()
        image.save(buffer, fmt, **save)
        buffer.seek(0)
        return H.load_image(buffer)

    def test_gris_de_16_bits_no_sale_casi_blanco(self):
        source = Image.fromarray(np.full((20, 20), 16384, dtype=np.uint16))
        self.assertAlmostEqual(self.reopen(source, 'PNG').getpixel((5, 5))[0], 64, delta=1)

    def test_cmyk_no_conserva_un_perfil_que_ya_no_le_sirve(self):
        source = Image.new('CMYK', (20, 20), (0, 255, 255, 0))
        opened = self.reopen(source, 'TIFF', icc_profile=b'perfil roto')
        self.assertEqual(opened.getpixel((5, 5)), (255, 0, 0, 255))
        self.assertNotIn('icc_profile', opened.info)


class TiraDePrueba(unittest.TestCase):
    def test_tiene_medidas_reales_y_contenido(self):
        import preflight
        strip = preflight.test_strip()
        self.assertEqual(round(strip.info['dpi'][0]), 300)
        self.assertAlmostEqual(strip.width / 300 * 2.54, 28, delta=.1)
        self.assertLess(strip.height / 300 * 2.54, 25)
        self.assertGreater((np.asarray(strip)[:, :, 3] > 0).mean(), .05)


class AnchoALaVista(unittest.TestCase):
    def test_un_ajuste_guardado_no_cambia_el_ancho_a_escondidas(self):
        import web_bridge
        options = dict(fabric='Camiseta negra', style='Sólido limpio', width_cm=28, edge_only=True, choke_px=1,
                       advanced=dict(print_width_cm=10, print_size_enabled=False))
        config = web_bridge.config(options)
        self.assertEqual(config['print_width_cm'], 28)
        self.assertTrue(config['print_size_enabled'])


class ProgramaPC(unittest.TestCase):
    def test_una_receta_no_cambia_el_ancho(self):
        import main
        app = main.HalftoneApp()
        app.ui.chk_print_size.setChecked(True)
        app.ui.spin_width.setValue(17)
        app.ui.combo_preset.setCurrentIndex(app.ui.combo_preset.findData('Soft shadows'))
        self.assertEqual(app.ui.spin_width.value(), 17)
        self.assertTrue(app.ui.chk_print_size.isChecked())
        app.shutdown()
