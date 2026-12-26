"""After the background is taken away, none of its color may stay stuck to the drawing."""
import io
import os
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import web_bridge
from halftone_core import HalftoneProcessor as H

ROOT = Path(__file__).resolve().parents[1]
SIDE = 400
WHITE, BLACK, YELLOW, NAVY = (250, 247, 245), (6, 6, 8), (250, 178, 10), (31, 58, 95)
INK, CREAM = (12, 10, 14), (232, 214, 168)


def drawing(paper, paint):
    """Drawn large and reduced, so the edges carry the soft rim of a real file."""
    big = Image.new('RGB', (SIDE * 4, SIDE * 4), paper)
    paint(ImageDraw.Draw(big))
    return big.resize((SIDE, SIDE), Image.Resampling.LANCZOS)


def shapes(ink):
    def paint(draw):
        draw.ellipse((400, 300, 1200, 1100), fill=ink)
        draw.line((200, 1400, 1400, 1400), fill=ink, width=20)
    return paint


def open_and_cut(picture, paper, tolerance=40, inside=None):
    """Open the art and remove the paper the way the one-click button does.

    inside: (left, right) columns of the drawing that the wand would not reach from outside.
    """
    buffer = io.BytesIO()
    picture.save(buffer, 'PNG')
    web_bridge.open_art(buffer.getvalue())
    pixels = np.asarray(picture).astype(int)
    mask = (np.abs(pixels - paper).max(axis=2) <= tolerance).astype(np.uint8) * 255
    if inside:
        mask[100:300, inside[0]:inside[1]] = 0
    web_bridge.set_cut(picture.width, picture.height, mask.tobytes())


def printed(**changes):
    options = dict(fabric='No quitar ningún color', style='Sólido limpio', width_cm=10, edge_only=True,
                   choke_px=0, garment_color='#1f3a5f')
    options.update(changes)
    result = web_bridge.render(options, True)
    return np.asarray(Image.open(io.BytesIO(result)).convert('RGBA')).astype(int)


def paper_left(image, paper, near=100):
    """Printed pixels that still look like the paper."""
    opaque = image[:, :, 3] > 0
    return int((opaque & (np.abs(image[:, :, :3] - paper).max(axis=2) < near)).sum())


def islands(image, smaller_than):
    starts, lengths, label = H._label_runs(image[:, :, 3] > 0)
    area = np.bincount(label, weights=lengths, minlength=len(label))
    return int(((area > 0) & (area < smaller_than)).sum())


class RimTests(unittest.TestCase):
    def check(self, paper, ink):
        open_and_cut(drawing(paper, shapes(ink)), paper)
        image = printed()
        self.assertEqual(paper_left(image, paper), 0, 'queda color del fondo pegado al dibujo')
        self.assertEqual(islands(image, 60), 0, 'quedan punticos sueltos')
        self.assertTrue(set(np.unique(image[:, :, 3])) <= {0, 255}, 'la orilla debe ser firme')
        circle = image[:, :, 3][200:850, 250:950]  # the disc is about 590 px across at 10 cm
        self.assertAlmostEqual(int((circle > 0).sum()), np.pi * 295 ** 2, delta=np.pi * 295 ** 2 * .03)
        self.assertGreater(int((image[:, :, 3][980:1090] > 0).sum()), 4000, 'se perdió la línea fina')

    def test_white_paper(self):
        self.check(WHITE, INK)

    def test_black_paper(self):
        self.check(BLACK, CREAM)

    def test_yellow_paper(self):
        self.check(YELLOW, INK)

    def test_navy_paper(self):
        self.check(NAVY, WHITE)

    def test_the_preview_is_clean_too(self):
        open_and_cut(drawing(WHITE, shapes(INK)), WHITE)
        result = web_bridge.render(dict(fabric='No quitar ningún color', style='Sólido limpio', width_cm=10,
                                        edge_only=True, choke_px=0, garment_color='#1f3a5f'), False)
        image = np.asarray(Image.open(io.BytesIO(result)).convert('RGBA')).astype(int)
        self.assertEqual(paper_left(image, WHITE), 0)

    def test_a_pale_shape_of_the_design_is_not_eaten(self):
        def paint(draw):
            draw.rectangle((400, 400, 1200, 1200), fill=(240, 225, 170))
        open_and_cut(drawing(WHITE, paint), WHITE)
        solid = (printed()[:, :, 3] > 0).sum()
        self.assertAlmostEqual(int(solid), 590 ** 2, delta=590 ** 2 * .03)

    def test_the_shading_of_a_drawing_on_black_keeps_its_tone(self):
        def paint(draw):
            draw.rectangle((400, 400, 1200, 1200), fill=(225, 205, 165))
            draw.rectangle((400, 400, 416, 1200), fill=(150, 135, 105))  # engraved shading on its side
        open_and_cut(drawing(BLACK, paint), BLACK)
        image = printed()
        shading = image[400:800, 299:304]
        kept = shading[:, :, 3] > 0
        self.assertGreater(kept.mean(), .9, 'se comió la sombra')
        self.assertLess(int(np.median(shading[:, :, 0][kept])), 175, 'la sombra se volvió clara')

    def test_a_dim_border_of_a_drawing_on_black_is_only_shaved(self):
        def paint(draw):
            draw.rectangle((400, 400, 1200, 1200), fill=(225, 205, 165))
            draw.rectangle((400, 400, 408, 1200), fill=(70, 55, 40))     # a dim border, 2 px in the file...
            draw.rectangle((408, 400, 412, 1200), fill=BLACK)            # ...with a black line behind it
        open_and_cut(drawing(BLACK, paint), BLACK, inside=(101, 300))
        image = printed()                                                # the border starts at column 295
        self.assertGreater((image[400:800, 299:301, 3] > 0).mean(), .9, 'se comió el borde oscuro del dibujo')
        self.assertGreater((image[400:800, 302:303, 3] > 0).mean(), .9, 'se comió el negro del dibujo')

    def test_pale_specks_of_the_paper_go_and_dark_dots_stay(self):
        def paint(draw):
            shapes(INK)(draw)
            for x in range(200, 1500, 130):
                draw.ellipse((x, 120, x + 8, 128), fill=(150, 150, 150))   # grain of the paper
                draw.ellipse((x, 200, x + 28, 228), fill=INK)              # splatter of the design
        open_and_cut(drawing(WHITE, paint), WHITE)
        image = printed()
        self.assertEqual(int((image[60:100, :, 3] > 0).sum()), 0)
        self.assertGreater(int((image[130:180, :, 3] > 0).sum()), 1500)

    def test_small_pale_lettering_survives(self):
        def paint(draw):
            shapes(INK)(draw)
            for x in range(300, 1300, 90):
                draw.rectangle((x, 120, x + 40, 190), fill=(185, 185, 185))
        open_and_cut(drawing(WHITE, paint), WHITE)
        self.assertGreater(int((printed()[80:150, :, 3] > 0).sum()), 8000)

    def test_it_can_be_turned_off(self):
        open_and_cut(drawing(WHITE, shapes(INK)), WHITE)
        self.assertGreater(paper_left(printed(clean_rim=False), WHITE), 100)

    def test_removing_something_that_is_not_a_background_changes_nothing(self):
        picture = drawing(WHITE, shapes(INK))
        noise = np.random.default_rng(1).integers(0, 256, (SIDE, SIDE, 3), dtype=np.uint8)
        picture.paste(Image.fromarray(noise[:100, :100]), (0, 0))
        buffer = io.BytesIO()
        picture.save(buffer, 'PNG')
        web_bridge.open_art(buffer.getvalue())
        mask = np.zeros((SIDE, SIDE), np.uint8)
        mask[:100, :100] = 255
        web_bridge.set_cut(SIDE, SIDE, mask.tobytes())
        self.assertIsNone(web_bridge._state['cut_color'])

    def test_opening_another_art_forgets_the_cut(self):
        open_and_cut(drawing(WHITE, shapes(INK)), WHITE)
        self.assertIsNotNone(web_bridge._state['cut_color'])
        buffer = io.BytesIO()
        drawing(BLACK, shapes(CREAM)).save(buffer, 'PNG')
        web_bridge.open_art(buffer.getvalue())
        self.assertIsNone(web_bridge._state['cut_color'])


class CloseUpTests(unittest.TestCase):
    """The close view uses the print quality, so it can also mark in red what is left out."""

    def test_the_print_quality_view_marks_what_is_removed(self):
        open_and_cut(drawing(WHITE, shapes(INK)), WHITE)
        options = dict(fabric='No quitar ningún color', style='Sólido limpio', width_cm=10, edge_only=True,
                       choke_px=0, garment_color='#1f3a5f')
        image = np.asarray(Image.open(io.BytesIO(web_bridge.render(options, True, True))).convert('RGBA'))
        self.assertEqual(tuple(image[10, 10]), (255, 60, 60, 255))
        self.assertEqual(image.shape[1], 1181)


class PackagingTests(unittest.TestCase):
    def test_the_web_loads_the_new_file(self):
        self.assertIn("'cut_clean.py'", (ROOT / 'web/worker.js').read_text(encoding='utf-8'))
        self.assertIn(' cut_clean.py ', (ROOT / 'vercel.json').read_text())
        self.assertIn("'py/cut_clean.py'", (ROOT / 'web/sw.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
