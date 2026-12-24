"""Several arts with the same settings, the sheet arranged by hand, and limits."""
import io
import unittest
import zipfile

from PIL import Image, ImageDraw

import web_bridge


def art(color, size=(600, 600)):
    image = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((50, 50, size[0] - 50, size[1] - 50), fill=color)
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', dpi=(300, 300))
    return buffer.getvalue()


OPTIONS = {'fabric': 'Camiseta negra', 'style': 'Sólido limpio', 'advanced': {}, 'width_cm': 5,
           'edge_only': True, 'choke_px': 0, 'garment_color': '#000000'}


class SeveralArts(unittest.TestCase):
    def test_another_art_gets_the_settings_and_the_open_one_stays(self):
        web_bridge.open_art(art('red'))
        web_bridge.add_zone(600, 600, b'\xff' * 360000)
        before = web_bridge.original()
        result = web_bridge.other_art(dict(OPTIONS, zones=[{'shape': 'dot', 'size': 'medio'}]), art('blue', (900, 600)))
        out = Image.open(io.BytesIO(result['png'])).convert('RGBA')
        self.assertEqual(out.getpixel((out.width // 2, out.height // 2))[:3], (0, 0, 255))
        self.assertEqual(result['width'], 900)
        self.assertEqual(web_bridge.original(), before)
        self.assertEqual(web_bridge.remove_zone(0), 0)  # the zone was still there

    def test_a_damaged_file_leaves_the_open_art(self):
        web_bridge.open_art(art('red'))
        before = web_bridge.original()
        with self.assertRaises(Exception):
            web_bridge.other_art(OPTIONS, b'not a picture')
        self.assertEqual(web_bridge.original(), before)

    def test_zip_holds_every_file_with_its_own_name(self):
        data = web_bridge.zip_files(['a.png', 'a.png', 'b.png'], [3, 2, 4], b'111222444'[:9])
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(archive.namelist(), ['a.png', 'a (2).png', 'b.png'])
            self.assertEqual(archive.read('a (2).png'), b'22')


class Limits(unittest.TestCase):
    def test_too_many_pieces_is_refused_in_words(self):
        web_bridge.add_design('t', art('red'))
        with self.assertRaisesRegex(ValueError, '300'):
            web_bridge.quote([dict(key='t', name='t', width_cm=2, copies=100000)], 58, 100, 5, 1, 0)

    def test_a_gigantic_picture_is_refused_before_opening_it(self):
        buffer = io.BytesIO()
        Image.new('1', (10000, 9000)).save(buffer, 'PNG')
        with self.assertRaisesRegex(ValueError, 'demasiado grande'):
            web_bridge.open_art(buffer.getvalue())


class ByHand(unittest.TestCase):
    def setUp(self):
        web_bridge.add_design('h', art('red', (600, 400)))
        self.items = [dict(key='h', name='h', width_cm=10, copies=2)]

    def quote(self, manual=None):
        return web_bridge.quote(self.items, 58, 100, 5, 10000, 0, 0, manual)

    def test_the_automatic_plan_says_where_each_piece_is(self):
        page = self.quote()['pages'][0]
        self.assertEqual(len(page['pieces']), 2)
        self.assertEqual(page['crowded'], [])
        self.assertEqual(set(page['pieces'][0]), {'key', 'x', 'y', 'w', 'h', 'turned'})

    def test_moved_pieces_change_the_film_used(self):
        manual = [[{'key': 'h', 'x': 0, 'y': 0, 'turned': False}, {'key': 'h', 'x': 0, 'y': 300, 'turned': True}]]
        result = self.quote(manual)
        page = result['pages'][0]
        self.assertEqual(page['crowded'], [])
        self.assertAlmostEqual(page['pieces'][1]['w'], page['pieces'][0]['h'])
        self.assertAlmostEqual(result['meters'], (300 + page['pieces'][1]['h']) / 1000)
        self.assertEqual(len(result['rows']), 1)

    def test_pieces_on_top_of_each_other_are_marked_and_not_exported(self):
        manual = [[{'key': 'h', 'x': 0, 'y': 0, 'turned': False}, {'key': 'h', 'x': 20, 'y': 0, 'turned': False}]]
        self.assertEqual(self.quote(manual)['pages'][0]['crowded'], [0, 1])
        with self.assertRaisesRegex(ValueError, 'montados'):
            web_bridge.sheet_png(self.items, 58, 100, 5, 0, False, manual)

    def test_the_export_follows_the_hand_arrangement(self):
        manual = [[{'key': 'h', 'x': 0, 'y': 0, 'turned': False}, {'key': 'h', 'x': 400, 'y': 200, 'turned': False}]]
        png = web_bridge.sheet_png(self.items, 58, 100, 5, 0, False, manual)
        image = Image.open(io.BytesIO(png)).convert('RGBA')
        px = lambda mm: round(mm / 25.4 * 300)
        self.assertEqual(image.getpixel((px(450), px(230)))[3], 255)
        self.assertEqual(image.getpixel((px(450), px(30)))[3], 0)

    def test_an_arrangement_for_other_copies_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'automático'):
            self.quote([[{'key': 'h', 'x': 0, 'y': 0, 'turned': False}]])

    def test_each_design_has_its_thumbnail(self):
        self.assertTrue(web_bridge.thumb('h').startswith(b'\x89PNG'))


if __name__ == '__main__':
    unittest.main()
