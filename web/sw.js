// Lets the web version be installed and opened with no internet.
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const APP = 'espadan-app', ENGINE = 'espadan-motor ' + PYODIDE;

// Our own files. A test checks that none is missing.
const SHELL = [
  './', 'index.html', 'style.css', 'manifest.webmanifest', 'manual.html',
  'manual/pantalla.webp', 'manual/fondo.webp', 'manual/recorte.webp', 'manual/estilos.webp', 'manual/bordes.webp',
  'manual/camiseta.webp', 'manual/revisa.webp', 'manual/hoja.webp', 'manual/celular.webp',
  'app.js', 'board.js', 'cut.js', 'editor.js', 'history.js', 'names.js', 'presets.js', 'project.js', 'shirt.js', 'textures.js', 'worker.js', 'zoom.js',
  'icon.png', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png',
  'fonts/instrument-sans-400.woff2', 'fonts/instrument-sans-600.woff2', 'fonts/instrument-sans-700.woff2',
  'fonts/space-grotesk-600.woff2', 'fonts/space-grotesk-700.woff2', 'fonts/space-mono-400.woff2',
  'py/color_adjust.py', 'py/contour.py', 'py/recolor.py', 'py/edges.py', 'py/wear.py', 'py/cut_clean.py', 'py/halftone_library.py',
  'py/halftone_core.py', 'py/presets.py', 'py/simple.py', 'py/vector_prep.py', 'py/sheet.py', 'py/texts.py',
  'py/previews.py', 'py/preflight.py', 'py/web_bridge.py',
];

self.oninstall = event => event.waitUntil(
  caches.open(APP).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting()));

self.onactivate = event => event.waitUntil(caches.keys()
  .then(names => Promise.all(names.filter(name => name.startsWith('espadan') && name !== APP && name !== ENGINE)
    .map(name => caches.delete(name))))
  .then(() => self.clients.claim()));

self.onfetch = event => {
  const { request } = event;
  if (request.method !== 'GET') return;
  if (request.url.startsWith(PYODIDE)) event.respondWith(keep(request));
  else if (new URL(request.url).origin === location.origin) event.respondWith(latest(request));
};

// The engine's files never change within a version: downloading them once is enough.
async function keep(request) {
  const cache = await caches.open(ENGINE);
  const saved = await cache.match(request.url, { ignoreVary: true });
  if (saved) return saved;
  const response = await fetch(request);
  if (response.ok) await cache.put(request.url, response.clone());
  return response;
}

// Our files: the newest one; the saved one with no connection, a server error or a crawling network.
async function latest(request) {
  const cache = await caches.open(APP);
  const { origin, pathname } = new URL(request.url);
  const saved = await cache.match(origin + pathname, { ignoreVary: true });
  const fresh = fetch(request).then(async response => {
    if (response.ok) await cache.put(origin + pathname, response.clone());
    return response;
  });
  if (!saved) return fresh;
  return Promise.race([
    fresh.then(response => response.status >= 500 ? saved : response),
    new Promise(done => setTimeout(done, 4000, saved)),
  ]).catch(() => saved);
}

// The page asks for this once the engine has loaded, so nothing is downloaded twice.
self.onmessage = event => {
  if (event.data !== 'guardar-motor') return;
  event.waitUntil(saveEngine().then(() => event.source.postMessage('motor-guardado')).catch(() => {}));
};

async function saveEngine() {
  const file = name => keep(new Request(PYODIDE + name));
  const { packages } = await (await file('pyodide-lock.json')).json();
  const wanted = ['numpy', 'pillow'];
  for (const name of wanted) wanted.push(...packages[name].depends.filter(other => !wanted.includes(other)));
  const answers = await Promise.all(['pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip',
    ...wanted.map(name => packages[name].file_name)].map(file));
  if (!answers.every(answer => answer.ok)) throw new Error('engine incomplete');
}
