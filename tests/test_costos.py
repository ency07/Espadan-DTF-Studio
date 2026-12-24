"""Full cost of each shirt: film plus what the user pays besides."""
import io
import unittest

from PIL import Image

import sheet
import web_bridge


class Costs(unittest.TestCase):
    def test_extras_are_added_before_the_margin(self):
        sheets = [{'length': 500, 'items': []}]
        total, each, sale = sheet.costs(sheets, [(100, 100), (100, 100)], 10000, 50, extra=20000)
        self.assertEqual(total, 5000)
        self.assertEqual(each, [2500, 2500])
        self.assertEqual(sale, [(2500 + 20000) * 1.5] * 2)

    def test_quote_gives_film_unit_cost_and_order_total(self):
        buffer = io.BytesIO()
        Image.new('RGBA', (600, 600), 'red').save(buffer, 'PNG', dpi=(300, 300))
        web_bridge.add_design('c', buffer.getvalue())
        items = [dict(key='c', name='c', width_cm=20, copies=3)]
        result = web_bridge.quote(items, 58, 100, 5, 10000, 100, 15000)
        row = result['rows'][0]
        self.assertAlmostEqual(row['unit'], row['cost'] + 15000)
        self.assertAlmostEqual(row['sale'], row['unit'] * 2)
        self.assertAlmostEqual(result['order'], result['total'] + 3 * 15000)


if __name__ == '__main__':
    unittest.main()
