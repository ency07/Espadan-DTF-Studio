"""Film sheet: tighter packing, a look before downloading, and the light copy of each design."""
import io
import random
import unittest

from PIL import Image

import sheet
import web_bridge


def check(case, sheets, sizes, width, length, gap):
    placed = []
    for page in sheets:
        boxes = []
        for index, x, y, w, h, turned in page['items']:
            placed.append(index)
            expected = sizes[index][::-1] if turned else sizes[index]
            case.assertAlmostEqual(w, expected[0])
            case.assertAlmostEqual(h, expected[1])
            case.assertGreaterEqual(min(x, y), 0)
            case.assertLessEqual(x + w, width + 1e-6)
            case.assertLessEqual(y + h, page['length'] + 1e-6)
            for bx, by, bw, bh in boxes:
                apart = (x + w + gap <= bx + 1e-6 or bx + bw + gap <= x + 1e-6 or
                         y + h + gap <= by + 1e-6 or by + bh + gap <= y + 1e-6)
                case.assertTrue(apart, (x, y, w, h, bx, by, bw, bh))
            boxes.append((x, y, w, h))
        case.assertLessEqual(page['length'], length + 1e-6)
    case.assertEqual(sorted(placed), list(range(len(sizes))))


class Packing(unittest.TestCase):
    def test_fills_the_gap_beside_a_tall_design(self):
        sizes = [(300, 500), (270, 240), (270, 240)]
        sheets = sheet.pack(sizes, 580, 5, 1000)
        check(self, sheets, sizes, 580, 1000, 5)
        self.assertEqual(len(sheets), 1)
        self.assertLessEqual(sheets[0]['length'], 500)

    def test_never_overlaps_nor_leaves_the_film(self):
        rng = random.Random(1)
        for _ in range(25):
            sizes = [(rng.uniform(40, 320), rng.uniform(40, 420)) for _ in range(rng.randint(1, 30))]
            check(self, sheet.pack(sizes, 580, 5, 1000), sizes, 580, 1000, 5)

    def test_uses_clearly_less_film_than_rows(self):
        rng = random.Random(2)
        new = old = 0
        for _ in range(20):
            sizes = [(rng.uniform(60, 300), rng.uniform(60, 400)) for _ in range(14)]
            new += sum(page['length'] for page in sheet.pack(sizes, 580, 5, 1000))
            old += sum(page['length'] for page in sheet._rows(sizes, 580, 5, 1000))
        self.assertLess(new, old * .93)

    def test_hundreds_of_copies_stay_quick(self):
        sizes = [(90, 70)] * 300
        check(self, sheet.pack(sizes, 580, 5, 1000), sizes, 580, 1000, 5)

    def test_design_wider_than_the_film_is_reported(self):
        with self.assertRaises(ValueError):
            sheet.pack([(700, 1200)], 580, 5, 1000)


def art_bytes(size=(600, 900)):
    buffer = io.BytesIO()
    Image.new('RGBA', size, (200, 30, 30, 255)).save(buffer, 'PNG', dpi=(300, 300))
    return buffer.getvalue()


class Screen(unittest.TestCase):
    def setUp(self):
        web_bridge.add_design('a', art_bytes())
        self.items = [{'key': 'a', 'name': 'a', 'width_cm': 10, 'copies': 6}]

    def test_quote_tells_how_full_each_sheet_is(self):
        pages = web_bridge.quote(self.items, 58, 100, 5, 10000, 50)['pages']
        self.assertEqual(len(pages), 1)
        self.assertGreater(pages[0]['used'], 40)
        self.assertLessEqual(pages[0]['used'], 100)
        self.assertGreater(pages[0]['length_cm'], 0)

    def test_preview_is_small_and_has_the_shape_of_the_sheet(self):
        page = web_bridge.quote(self.items, 58, 100, 5, 0, 0)['pages'][0]
        picture = Image.open(io.BytesIO(web_bridge.sheet_preview(self.items, 58, 100, 5, 0, False)))
        self.assertLessEqual(picture.width, 800)
        self.assertAlmostEqual(picture.height / picture.width, page['length_cm'] / 58, delta=.02)
        self.assertEqual(picture.getpixel((10, 10))[3], 255)

    def test_full_sheet_still_at_300_dpi(self):
        full = Image.open(io.BytesIO(web_bridge.sheet_png(self.items, 58, 100, 5, 0, False)))
        self.assertEqual(full.width, 6850)
        self.assertEqual(full.getpixel((10, 10)), (200, 30, 30, 255))

    def test_designs_are_kept_compressed_and_can_be_dropped(self):
        self.assertIsInstance(web_bridge._state['designs']['a']['png'], bytes)
        web_bridge.remove_design('a')
        self.assertNotIn('a', web_bridge._state['designs'])


if __name__ == '__main__':
    unittest.main()
