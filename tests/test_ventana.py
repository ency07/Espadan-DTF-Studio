"""The desktop window: the web screen served locally, talking to the installed engine."""
import http.client
import io
import json
import struct
import tempfile
import threading
import unittest
from pathlib import Path

from PIL import Image

import desktop_web


def art():
    buffer = io.BytesIO()
    Image.new('RGBA', (120, 90), (200, 40, 40, 255)).save(buffer, 'PNG')
    return buffer.getvalue()


class Ventana(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = desktop_web.make_server(0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None, headers=None):
        link = http.client.HTTPConnection('127.0.0.1', self.port, timeout=30)
        link.request(method, path, body, headers or {})
        response = link.getresponse()
        data = response.read()
        link.close()
        return response.status, response.headers, data

    def call(self, name, args=(), data=None, headers=None):
        head = json.dumps({'name': name, 'args': list(args), 'data': data is not None}).encode()
        body = struct.pack('>I', len(head)) + head + (data or b'')
        status, _, reply = self.request('POST', '/api', body, {'X-Espadan': '1'} if headers is None else headers)
        if status != 200:
            return status, json.loads(reply) if reply[:1] == b'{' else reply
        size = struct.unpack('>I', reply[:4])[0]
        return status, (json.loads(reply[4:4 + size]), reply[4 + size:])

    def test_shows_the_web_screen(self):
        status, _, page = self.request('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'app.js', page)
        status, headers, _ = self.request('GET', '/app.js')
        self.assertEqual(status, 200)
        self.assertIn('javascript', headers['Content-Type'])

    def test_worker_uses_the_installed_engine(self):
        _, _, worker = self.request('GET', '/worker.js')
        self.assertIn(b"'/api'", worker)
        self.assertNotIn(b'pyodide', worker.lower())

    def test_opens_art_and_returns_pictures(self):
        status, (opened, _) = self.call('open_art', data=art())
        self.assertEqual((status, opened['result']), (200, {'width': 120, 'height': 90}))
        status, (reply, blobs) = self.call('original')
        start, length = reply['result']['$bytes']
        self.assertEqual(Image.open(io.BytesIO(blobs[start:start + length])).size, (120, 90))

    def test_nested_bytes_survive(self):
        self.call('open_art', data=art())
        _, (reply, blobs) = self.call('editor_pixels')
        start, length = reply['result']['data']['$bytes']
        self.assertEqual(length, 120 * 90 * 4)

    def test_errors_arrive_in_plain_words(self):
        status, reply = self.call('load_preset', data=b'{}')
        self.assertEqual(status, 400)
        self.assertEqual(reply['error'], 'Ese archivo no es una configuración de Espadan.')

    def test_other_pages_cannot_use_the_engine(self):
        self.assertEqual(self.call('spec', headers={})[0], 403)
        self.assertEqual(self.call('spec', headers={'X-Espadan': '1', 'Host': 'mala.example'})[0], 403)

    def test_only_screen_files_and_engine_entry_points(self):
        self.assertEqual(self.request('GET', '/../main.py')[0], 404)
        self.assertEqual(self.request('GET', '/%2e%2e/main.py')[0], 404)
        self.assertEqual(self.call('_load', data=art())[0], 404)
        self.assertEqual(self.call('json')[0], 404)


if __name__ == '__main__':
    unittest.main()


class SinVentanaNegra(unittest.TestCase):
    """Opened from the desktop icon there is no console: a failure must still be seen."""

    def test_failure_is_shown_and_logged(self):
        def broken():
            raise RuntimeError('no abre')
        shown = []
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'error.log'
            desktop_web.run(broken, shown.append, log)
            self.assertIn('no abre', log.read_text(encoding='utf-8'))
        self.assertEqual(len(shown), 1)
        self.assertIn('no abre', shown[0])

    def test_downloaders_learn_about_the_web_version(self):
        for name in ('README.md', 'instalar.ps1'):
            text = (desktop_web.ROOT / name).read_text(encoding='utf-8')
            self.assertIn('https://espadan-dtf-studio.vercel.app', text, name)

    def test_installer_covers_a_new_computer(self):
        script = (desktop_web.ROOT / 'instalar.ps1').read_text(encoding='ascii')
        for name in ('desktop_web.py', 'espadan.ico', 'pythonw.exe', 'requirements.txt', 'Python.Python.3.12'):
            self.assertIn(name, script)
        self.assertEqual(Image.open(desktop_web.ROOT / 'espadan.ico').format, 'ICO')
        self.assertIn('pywebview', (desktop_web.ROOT / 'requirements.txt').read_text())


class AccesosEIcono(unittest.TestCase):
    """Both ways of opening the program show the same window, with the same icon."""

    def read(self, name):
        return (desktop_web.ROOT / name).read_text(encoding='utf-8')

    def test_run_launcher_opens_the_new_window(self):
        bat = self.read('Ejecutar Espadan.bat')
        self.assertIn('desktop_web.py', bat)
        self.assertIn('Instalar Espadan.bat', bat)
        self.assertNotIn('main.py', bat)

    def test_icon_has_every_windows_size(self):
        with Image.open(desktop_web.ROOT / 'espadan.ico') as icon:
            self.assertGreaterEqual(icon.info['sizes'], {(n, n) for n in (16, 24, 32, 48, 64, 128, 256)})

    def test_window_uses_the_icon(self):
        self.assertIn("icon=str(ROOT / 'espadan.ico')", self.read('desktop_web.py'))

    def test_web_uses_the_same_icon(self):
        page = self.read('web/index.html')
        self.assertIn('href="icon.png"', page)
        with Image.open(desktop_web.ROOT / 'web' / 'icon.png') as png, Image.open(desktop_web.ROOT / 'espadan.ico') as ico:
            self.assertEqual(png.convert('RGBA').getpixel((60, 128)), ico.convert('RGBA').getpixel((60, 128)))

    def test_readme_does_not_offer_the_old_program(self):
        text = self.read('README.md')
        self.assertNotIn('imanshirani/Espadan-DTF-Studio/releases', text)
        self.assertNotIn('python.exe main.py', text)
