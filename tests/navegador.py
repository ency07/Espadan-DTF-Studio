"""The web version in a real browser: computer, phone by touch, and without internet.

    pip install playwright pillow && playwright install chromium
    python tests/navegador.py

It builds web/ as Vercel does and serves it itself. The engine comes from the CDN, or from
a local copy when ESPADAN_PYODIDE names its folder. Not run by unittest: it needs a browser.
"""
import functools
import http.server
import io
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import threading

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
READY = 180_000
failures = []


def check(name, ok, detail=''):
    print('ok   ' if ok else 'FALLA', name, detail if not ok else '', flush=True)
    if not ok:
        failures.append(name)


def build(where):
    """What vercel.json's buildCommand does, into a folder of its own."""
    shutil.copytree(ROOT / 'web', where, ignore=shutil.ignore_patterns('py'))
    command = json.loads((ROOT / 'vercel.json').read_text(encoding='utf-8'))['buildCommand']
    (where / 'py').mkdir()
    for name in re.findall(r'\b\w+\.py\b', command):
        shutil.copy(ROOT / name, where / 'py' / name)
    local = os.environ.get('ESPADAN_PYODIDE')
    if local:
        shutil.copytree(local, where / 'pyodide')
        for name in ('worker.js', 'sw.js'):
            path = where / name
            path.write_text(re.sub(r"const PYODIDE = '[^']*';", "const PYODIDE = location.origin + '/pyodide/';",
                                   path.read_text(encoding='utf-8')), encoding='utf-8')


class Quiet(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm',
                      '.webmanifest': 'application/manifest+json'}

    def log_message(self, *args):
        pass


def serve(where):
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(where)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_address[1]}/'


def sample_art():
    """A blue circle on a pale card over black: something to cut out and to print."""
    image = Image.new('RGB', (900, 900), 'black')
    draw = ImageDraw.Draw(image)
    draw.rectangle((90, 130, 810, 770), fill=(236, 236, 236))
    draw.ellipse((150, 200, 390, 440), fill=(32, 96, 196))
    data = io.BytesIO()
    image.save(data, 'PNG')
    return {'name': 'muestra.png', 'mimeType': 'image/png', 'buffer': data.getvalue()}


def ready(page):
    page.wait_for_function("!document.getElementById('art').disabled", timeout=READY)


def idle(page):
    """Until the preview of what is chosen is on screen."""
    page.wait_for_timeout(1200)
    page.wait_for_function("!document.getElementById('print').disabled", timeout=READY)
    page.wait_for_timeout(1500)


def download(page):
    """Press the print button and hand back the file, answering the review if it shows."""
    with page.expect_download(timeout=READY) as expected:
        page.click('#print')
        page.wait_for_timeout(2500)
        page.wait_for_function("!document.getElementById('review').hidden || !document.getElementById('print').disabled",
                               timeout=READY)
        if page.is_visible('#review'):
            page.click('#review-go')
    return expected.value


def computer(browser, url):
    print('En computador')
    context = browser.new_context(viewport={'width': 1280, 'height': 800}, accept_downloads=True,
                                  service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url)
    ready(page)
    page.click('#guide-ok')
    page.set_input_files('#art', sample_art())
    idle(page)
    file = download(page)
    with Image.open(file.path()) as result:
        check('descarga un PNG de 28 cm a 300 DPI', abs(result.width - 3307) <= 2, f'{result.size}')
    check('sin errores', not errors, str(errors))
    context.close()


def ring_art():
    """A black ring on white paper, its inside white too: a background with a hole, smooth edges."""
    big = Image.new('RGB', (1800, 1800), (250, 250, 250))
    draw = ImageDraw.Draw(big)
    draw.ellipse((300, 300, 1500, 1500), fill='black')
    draw.ellipse((650, 650, 1150, 1150), fill=(250, 250, 250))
    data = io.BytesIO()
    big.resize((900, 900), Image.Resampling.LANCZOS).save(data, 'PNG')
    return {'name': 'aro.png', 'mimeType': 'image/png', 'buffer': data.getvalue()}


def background_removal(browser, url):
    print('Quitar el fondo sin dejar orilla')
    context = browser.new_context(viewport={'width': 1280, 'height': 800}, accept_downloads=True,
                                  service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url)
    ready(page)
    page.click('#guide-ok')
    page.set_input_files('#art', ring_art())
    idle(page)
    page.evaluate("""const fabric = document.getElementById('fabric');  // the ring is black: it has to stay
                     fabric.value = 'No quitar ningún color'; fabric.dispatchEvent(new Event('change'))""")
    idle(page)
    page.evaluate("document.getElementById('remove-bg').click()")
    idle(page)
    check('avisa que quedó un hueco', not page.evaluate("document.getElementById('holes').hidden"))
    page.evaluate("document.getElementById('holes').click()")
    page.wait_for_function("document.body.classList.contains('editing')", timeout=READY)
    page.wait_for_timeout(500)
    help_text = page.text_content('#tool-help')
    check('el hueco queda marcado para revisarlo', 'rosado' in help_text, help_text)
    page.evaluate("document.getElementById('cut-remove').click()")
    page.evaluate("document.getElementById('cut-done').click()")
    idle(page)
    page.evaluate("document.getElementById('zoom').click()")
    idle(page)
    wide = page.evaluate("document.getElementById('preview').naturalWidth")
    shown = page.evaluate("parseFloat(document.getElementById('preview').style.width)")
    check('"Ver de cerca" usa la calidad de impresión', abs(wide - 3307) <= 2 and abs(shown - wide / 2) <= 1,
          f'{wide} px, mostrada en {shown}')
    file = download(page)
    with Image.open(file.path()) as result:
        pixels = np.asarray(result.convert('RGBA')).astype(int)
    opaque = pixels[:, :, 3] > 0
    pale = int((opaque & (pixels[:, :, :3].min(axis=2) > 150)).sum())
    middle = pixels.shape[0] // 2, pixels.shape[1] // 2
    check('el aro negro sigue ahí', int(opaque.sum()) > 3_000_000, f'{int(opaque.sum())} píxeles')
    check('el hueco sale transparente', not opaque[middle])
    check('no queda blanco pegado al dibujo', pale == 0, f'{pale} píxeles claros')
    check('sin errores', not errors, str(errors))
    context.close()


def close_up(browser, url):
    print('Acercar con Alt + rueda')
    context = browser.new_context(viewport={'width': 1280, 'height': 800}, service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url)
    ready(page)
    page.click('#guide-ok')
    page.set_input_files('#art', sample_art())
    idle(page)
    page.evaluate("document.getElementById('zoom').click()")
    idle(page)
    page.locator('#stage').scroll_into_view_if_needed()
    stage = page.locator('#stage').bounding_box()
    x, y = stage['x'] + stage['width'] * 0.4, stage['y'] + stage['height'] * 0.4

    def picture():
        return page.evaluate("""() => { const b = document.getElementById('preview').getBoundingClientRect();
            const s = document.getElementById('stage');
            return {left: b.left, top: b.top, width: b.width, height: b.height,
                    scroll: [s.scrollLeft, s.scrollTop], natural: document.getElementById('preview').naturalWidth} }""")

    def under(box):
        return (x - box['left']) / box['width'], (y - box['top']) / box['height']

    def wheel(delta, times=1, alt=True):
        page.mouse.move(x, y)
        if alt:
            page.keyboard.down('Alt')
        for _ in range(times):
            page.mouse.wheel(0, delta)
            page.wait_for_timeout(60)
        if alt:
            page.keyboard.up('Alt')
        page.wait_for_timeout(300)

    before = picture()
    wheel(-100, 2)
    near = picture()
    check('Alt + rueda acerca', near['width'] > before['width'] * 1.3, f"{before['width']} -> {near['width']}")
    moved = max(abs(a - b) for a, b in zip(under(before), under(near)))
    check('acerca hacia donde está el cursor', moved < 0.01, f'{under(before)} -> {under(near)}')
    wheel(100, 1, alt=False)
    check('la rueda sola no cambia el tamaño', abs(picture()['width'] - near['width']) < 1)

    start = picture()['scroll']
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 80, y - 60, steps=5)
    page.mouse.up()
    end = picture()['scroll']
    check('arrastrar mueve la imagen', abs(end[0] - start[0] - 80) <= 2 and abs(end[1] - start[1] - 60) <= 2,
          f'{start} -> {end}')
    page.mouse.dblclick(x, y)
    page.wait_for_timeout(300)
    usual = picture()
    check('doble clic vuelve al tamaño de siempre', abs(usual['width'] - usual['natural'] / 2) <= 1,
          f"{usual['width']} de {usual['natural'] / 2}")
    wheel(300, 8)
    far = picture()
    check('alejar llega hasta ver el arte completo',
          far['width'] <= stage['width'] + 1 and far['height'] <= stage['height'] + 1
          and max(far['width'] / stage['width'], far['height'] / stage['height']) > 0.95,
          f"{far['width']}x{far['height']} en {stage['width']}x{stage['height']}")
    wheel(-300, 10)
    most = picture()
    check('acercar tiene tope de 4 veces', abs(most['width'] - most['natural'] * 2) <= 2,
          f"{most['width']} de {most['natural'] * 2}")

    page.evaluate("document.getElementById('edit-cut').click()")
    page.wait_for_function("document.body.classList.contains('editing')", timeout=READY)
    page.wait_for_timeout(800)
    page.locator('#stage').scroll_into_view_if_needed()
    stage = page.locator('#stage').bounding_box()
    x, y = stage['x'] + stage['width'] * 0.5, stage['y'] + stage['height'] * 0.5
    wheel(-100, 3)
    shown = page.text_content('#zoom-value')
    check('en la varita Alt + rueda también acerca', int(shown.rstrip('%')) > 150, shown)
    check('sin errores', not errors, str(errors))
    context.close()


def phone(playwright, browser, url):
    print('En celular (con el dedo)')
    device = dict(playwright.devices['iPhone 13'])
    device.pop('default_browser_type', None)
    context = browser.new_context(**{**device, 'device_scale_factor': 1}, accept_downloads=True,
                                  service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    touch = context.new_cdp_session(page)

    def finger(x, y, to=None):
        touch.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
        for step in range(1, 11) if to else ():
            point = {'x': x + (to[0] - x) * step / 10, 'y': y + (to[1] - y) * step / 10}
            touch.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [point]})
            page.wait_for_timeout(80)  # a person takes about a second to drag something
        touch.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    def box(selector):
        return page.eval_on_selector(selector, 'e => { const r = e.getBoundingClientRect(); '
                                     'return {x: r.x, y: r.y, w: r.width, h: r.height}; }')

    page.goto(url)
    ready(page)
    page.tap('#guide-ok')
    page.evaluate('scrollTo(0, 0)')
    width, height = page.evaluate('[innerWidth, innerHeight]')
    opens = page.is_visible('#stage-open') and box('#stage-open')['y'] < height - 90
    check('"Abrir arte" a la vista al entrar', opens)
    cut = [name for name, right in page.eval_on_selector_all(
        'header button, .header-end > a', 'e => e.filter(x => x.offsetParent).map(x => [x.textContent, x.getBoundingClientRect().right])')
        if right > width]
    check('todos los botones de arriba caben', not cut, f'se salen: {cut}')
    if opens:
        with page.expect_file_chooser() as chooser:
            page.tap('#stage-open')
        chooser.value.set_files(sample_art())
    else:
        page.set_input_files('#art', sample_art())
    idle(page)
    check('botones de descarga en uno o dos renglones', box('#print')['h'] <= 56, f"miden {box('#print')['h']:.0f} px")

    page.tap('[data-step="4"] .step-toggle')
    page.wait_for_timeout(1500)
    head = box('[data-step="4"] .step-toggle')
    under = box('#stage')['y'] + box('#stage')['h']
    check('el paso que tocas no queda tapado', 0 <= head['y'] < height - 90 and (head['y'] >= under - 2 or under < 0),
          f"paso en {head['y']:.0f}, vista previa hasta {under:.0f}")
    page.eval_on_selector('#styles', "e => e.scrollIntoView({block: 'end'})")
    page.wait_for_timeout(600)
    stage = box('#stage')
    seen = min(stage['y'] + stage['h'], height) - max(stage['y'], 0)
    check('la vista previa sigue a la vista al elegir estilo', seen >= 180, f'{seen:.0f} px visibles')

    # Cut with the finger: the wand on the circle, remove, finish.
    page.evaluate("scrollTo(0, 0); document.getElementById('edit-cut').click()")
    idle(page)
    page.eval_on_selector('#stage', 'e => e.scrollIntoView()')
    page.wait_for_timeout(600)
    canvas = box('#editor')
    finger(canvas['x'] + canvas['w'] * .3, canvas['y'] + canvas['h'] * .35)
    page.wait_for_timeout(800)
    page.evaluate("document.getElementById('cut-remove').click()")
    page.wait_for_timeout(800)
    page.evaluate("document.getElementById('cut-done').click()")
    idle(page)
    check('recortar tocando con el dedo', 'se quit' in page.inner_text('#cut-info'), page.inner_text('#cut-info'))

    # The film sheet: two copies, drag one, also right after changing a number.
    page.evaluate("document.getElementById('to-sheet').click()")
    page.wait_for_timeout(3000)
    if page.is_visible('#review'):
        page.evaluate("document.getElementById('review-go').click()")
    page.wait_for_timeout(3000)
    page.evaluate("document.querySelector('[data-go=\"hoja\"]').click()")
    page.wait_for_selector('.board .piece img', timeout=READY)
    page.eval_on_selector('#list li label:nth-of-type(2) input',
                          "e => { e.value = 2; e.dispatchEvent(new Event('change')); }")
    page.wait_for_function("document.querySelectorAll('.piece img').length === 2", timeout=READY)
    page.wait_for_timeout(1000)

    def drag_second(down):
        page.eval_on_selector('.board', 'e => e.scrollIntoView()')
        page.wait_for_timeout(300)
        piece = box('.piece:nth-of-type(2)')
        x, y = piece['x'] + piece['w'] / 2, piece['y'] + piece['h'] / 2
        finger(x, y, (x, y + down))
        page.wait_for_timeout(2500)
        return page.eval_on_selector('.piece:nth-of-type(2)', 'e => parseFloat(e.style.top)')

    top = drag_second(60)
    check('arrastrar una estampa con el dedo', top > 5, f'quedó al {top:.0f}%')
    page.tap('#auto')
    page.wait_for_timeout(2000)
    page.eval_on_selector('#price', "e => { e.value = 20000; e.dispatchEvent(new Event('change')); }")
    top = drag_second(60)
    check('arrastrar justo después de cambiar un número', top > 5, f'quedó al {top:.0f}%')
    check('nada se sale a lo ancho', page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 0)
    check('sin errores', not errors, str(errors))
    context.close()


def offline(playwright, browser, url, server):
    print('Sin internet')
    device = dict(playwright.devices['Pixel 7'])
    device.pop('default_browser_type', None)
    context = browser.new_context(**device, accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url)
    ready(page)
    page.wait_for_selector('#offline', state='visible', timeout=READY)
    server.shutdown()
    server.server_close()
    context.set_offline(True)
    page.reload()
    ready(page)
    if page.is_visible('#guide-ok'):
        page.click('#guide-ok')
    page.set_input_files('#art', sample_art())
    idle(page)
    check('abre, prepara y descarga sin internet', download(page).suggested_filename.endswith('.png'))
    page.goto(url + 'manual.html')
    missing = page.evaluate('''() => Promise.all([...document.images].map(image => {
        image.loading = 'eager';
        return image.decode().then(() => null, () => image.getAttribute('src'));
    })).then(list => list.filter(Boolean))''')
    check('el manual y sus fotos abren sin internet', page.title().startswith('Manual') and not missing, str(missing))
    check('el manual cabe en el celular',
          page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
    shots = os.environ.get('ESPADAN_FOTOS')
    if shots:
        page.screenshot(path=f'{shots}/manual_celular.png', full_page=True, scale='css')
        page.set_viewport_size({'width': 1280, 'height': 800})
        page.screenshot(path=f'{shots}/manual_pc.png', full_page=True)
    check('sin errores', not errors, str(errors))
    context.close()


def main():
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        site = pathlib.Path(folder) / 'sitio'
        build(site)
        server, url = serve(site)
        browser = playwright.chromium.launch()
        for part in (functools.partial(computer, browser, url), functools.partial(background_removal, browser, url),
                     functools.partial(close_up, browser, url),
                     functools.partial(phone, playwright, browser, url),
                     functools.partial(offline, playwright, browser, url, server)):
            try:
                part()
            except Exception as error:  # one broken part must not hide the others
                check('la prueba terminó', False, str(error).split('\n')[0])
        browser.close()
    print(f'{len(failures)} fallas' if failures else 'Todo bien')
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
