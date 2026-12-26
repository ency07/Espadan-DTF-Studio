"""Desktop window that shows the web screen and runs the engine installed on this computer."""
import inspect
import json
import struct
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import web_bridge

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
PORT = 47831  # fixed, so saved presets and theme are still there next time
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml',
         '.json': 'application/json', '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.webp': 'image/webp', '.webmanifest': 'application/manifest+json'}
_engine = threading.Lock()  # the engine keeps the open art: one call at a time


def _entry_points():
    return {name: function for name, function in inspect.getmembers(web_bridge, inspect.isfunction)
            if function.__module__ == web_bridge.__name__ and not name.startswith('_')}


def _pack(value, blobs):
    """Replace every bytes value by its place in the trailing block."""
    if isinstance(value, (bytes, bytearray)):
        start = sum(len(blob) for blob in blobs)
        blobs.append(bytes(value))
        return {'$bytes': [start, len(value)]}
    if isinstance(value, dict):
        return {key: _pack(item, blobs) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_pack(item, blobs) for item in value]
    return value


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, body, kind):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _refuse(self, status, message='No'):
        self._send(status, json.dumps({'error': message}).encode('utf-8'), 'application/json')

    def _ours(self):
        port = self.server.server_address[1]
        return self.headers.get('Host') in (f'127.0.0.1:{port}', f'localhost:{port}')

    def do_GET(self):
        if not self._ours():
            return self._refuse(403)
        name = unquote(urlsplit(self.path).path).lstrip('/') or 'index.html'
        if name == 'sw.js':  # the offline copy is for the web: here everything is already on the PC
            return self._refuse(404)
        # The screen asks for worker.js: here it gets the one that talks to this program.
        path = ROOT / 'desktop_worker.js' if name == 'worker.js' else (WEB / name).resolve()
        if (name != 'worker.js' and WEB not in path.parents) or not path.is_file():
            return self._refuse(404)
        self._send(200, path.read_bytes(), TYPES.get(path.suffix, 'application/octet-stream'))

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        # The extra header cannot be sent by another web page without permission we never give.
        if not self._ours() or self.headers.get('X-Espadan') != '1' or self.path != '/api':
            return self._refuse(403)
        size = struct.unpack('>I', body[:4])[0]
        request = json.loads(body[4:4 + size])
        function = _entry_points().get(request['name'])
        if function is None:
            return self._refuse(404)
        args = request['args']
        if request['data']:
            args.append(body[4 + size:])
        blobs = []
        try:
            with _engine:
                result = function(*args)
            head = json.dumps({'result': _pack(result, blobs)}).encode('utf-8')
        except Exception as error:
            return self._refuse(400, str(error) or type(error).__name__)
        self._send(200, struct.pack('>I', len(head)) + head + b''.join(blobs), 'application/octet-stream')


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # on Windows reuse would let two programs share the port


def make_server(port=PORT):
    try:
        return Server(('127.0.0.1', port), Handler)
    except OSError:
        return Server(('127.0.0.1', 0), Handler)


def profile_folder(home):
    """Where the window keeps presets and theme. Moves over what the old name saved."""
    new, old = home / '.gedox-ventana', home / '.espadan-ventana'
    if old.is_dir() and not new.exists():
        try:
            old.rename(new)
        except OSError:  # open in another window: keep using it
            return old
    return new


def main():
    import webview
    if sys.platform == 'win32':  # own taskbar button and icon, not Python's
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Gedox.DTFStudio')
    server = make_server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    webview.settings['ALLOW_DOWNLOADS'] = True  # each download asks where to save
    webview.create_window('Gedox DTF Studio', f'http://127.0.0.1:{server.server_address[1]}/',
                          width=1280, height=860, min_size=(900, 640))
    # Keep theme and saved presets between sessions.
    webview.start(private_mode=False, storage_path=str(profile_folder(Path.home())),
                  icon=str(ROOT / 'gedox.ico'))
    server.shutdown()


def tell(message):
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, 'Gedox DTF Studio', 0x10)


def run(start, notify, log):
    """Opened from the icon there is no console, so a failure is shown on screen and kept in a file."""
    try:
        start()
    except Exception as error:
        log.write_text(traceback.format_exc(), encoding='utf-8')
        notify(f'No se pudo abrir la ventana:\n{error}\n\nEl detalle quedó en {log}')


if __name__ == '__main__':
    log = ROOT / 'gedox-error.log'
    if sys.stderr is None:  # pythonw: nowhere to write
        sys.stdout = sys.stderr = open(ROOT / 'gedox-ventana.log', 'w', encoding='utf-8')
    run(main, tell, log)
