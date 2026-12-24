"""The short Spanish manual: reachable from the app, complete and usable offline."""
import re
import threading
import unittest
import urllib.request

from PIL import Image

import desktop_web

WEB = desktop_web.ROOT / 'web'


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


class Manual(unittest.TestCase):
    def test_reachable_from_the_guide_and_the_readme(self):
        guide = read('index.html').split('<div id="guide"')[1].split('</div>')[0]
        self.assertIn('href="manual.html"', guide)
        self.assertIn('manual.html', (desktop_web.ROOT / 'README.md').read_text(encoding='utf-8'))

    def test_it_has_its_own_button_in_the_top_bar(self):
        bar = read('index.html').split('<div class="header-end">')[1].split('id="alert"')[0]
        self.assertRegex(bar, r'<a [^>]*href="manual.html" target="_blank"[^>]*>Manual</a>')

    def test_every_picture_exists_has_text_and_its_real_size(self):
        pictures = re.findall(r'<img ([^>]+)>', read('manual.html'))
        self.assertGreaterEqual(len(pictures), 8)
        for attributes in pictures:
            values = dict(re.findall(r'(\w+)="([^"]*)"', attributes))
            with Image.open(WEB / values['src']) as image:
                self.assertEqual((int(values['width']), int(values['height'])), image.size, values['src'])
            self.assertTrue(values['alt'], values['src'])

    def test_no_loose_pictures_and_nothing_from_outside(self):
        page = read('manual.html')
        for path in (WEB / 'manual').iterdir():
            self.assertIn(f'manual/{path.name}', page)
        self.assertNotRegex(page, r'(src|href)="https?://')

    def test_the_desktop_window_serves_it(self):
        server = desktop_web.make_server(0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f'http://127.0.0.1:{server.server_address[1]}/'
            for name, kind in (('manual.html', 'text/html'), ('manual/pantalla.webp', 'image/webp')):
                with urllib.request.urlopen(base + name) as answer:
                    self.assertTrue(answer.headers['Content-Type'].startswith(kind), name)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
