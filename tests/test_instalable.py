"""The web app can be installed and opened with no internet."""
import json
import re
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

import desktop_web

WEB = desktop_web.ROOT / 'web'


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


def saved_for_offline():
    block = re.search(r'const SHELL = \[(.*?)\];', read('sw.js'), re.S).group(1)
    return set(re.findall(r"'([^']+)'", block))


class Installable(unittest.TestCase):
    def test_manifest_and_its_icons(self):
        manifest = json.loads(read('manifest.webmanifest'))
        self.assertEqual(manifest['display'], 'standalone')
        self.assertEqual(manifest['start_url'], './')
        sizes = set()
        for icon in manifest['icons']:
            with Image.open(WEB / icon['src']) as image:
                self.assertEqual(icon['sizes'], f'{image.width}x{image.height}')
                sizes.add((image.width, icon.get('purpose', 'any')))
        self.assertLessEqual({(192, 'any'), (512, 'any'), (512, 'maskable')}, sizes)
        self.assertIn('href="manifest.webmanifest"', read('index.html'))

    def test_everything_the_screen_needs_is_saved_for_offline(self):
        needed = {path.relative_to(WEB).as_posix() for path in WEB.rglob('*')
                  if path.is_file() and path.relative_to(WEB).parts[0] != 'py'
                  and path.name not in ('sw.js', 'package.json') and path.suffix not in ('.txt',)}
        engine = re.search(r'const FILES = \[(.*?)\];', read('worker.js'), re.S).group(1)
        needed |= {'py/' + name for name in re.findall(r"'([^']+)'", engine)}
        self.assertEqual(needed - saved_for_offline(), set())
        self.assertEqual(saved_for_offline() - needed - {'./'}, set())

    def test_offline_copy_and_engine_use_the_same_version(self):
        version = re.compile(r"const PYODIDE = '([^']+)'")
        self.assertEqual(version.search(read('sw.js')).group(1), version.search(read('worker.js')).group(1))

    def test_nothing_else_comes_from_outside(self):
        for name in ('index.html', 'style.css'):
            self.assertNotRegex(read(name), r'(src|href)="https?://(?!espadan)|url\(["\']?https?:')

    def test_the_desktop_window_keeps_no_offline_copy(self):
        server = desktop_web.make_server(0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with self.assertRaises(urllib.error.HTTPError) as answer:
                urllib.request.urlopen(f'http://127.0.0.1:{server.server_address[1]}/sw.js')
            self.assertEqual(answer.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
