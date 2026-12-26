// Runs the Python engine off the main thread. Images never leave the device.
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const FILES = ['color_adjust.py', 'contour.py', 'recolor.py', 'edges.py', 'wear.py', 'cut_clean.py', 'halftone_library.py', 'halftone_core.py', 'presets.py', 'simple.py',
               'vector_prep.py', 'sheet.py', 'texts.py', 'previews.py', 'preflight.py', 'web_bridge.py'];

const ready = (async () => {
  const { loadPyodide } = await import(PYODIDE + 'pyodide.mjs');
  const py = await loadPyodide({ indexURL: PYODIDE });
  await py.loadPackage(['numpy', 'pillow']);
  for (const name of FILES) {
    const response = await fetch('py/' + name);
    if (!response.ok) throw new Error('No se pudo cargar ' + name);
    py.FS.writeFile(name, await response.text());
  }
  py.runPython(`
import sys, json
sys.path.insert(0, '.')
import web_bridge

def call(name, payload, data=None):
    args = json.loads(payload)
    if data is not None:
        args.append(data.to_py())
    return getattr(web_bridge, name)(*args)
`);
  return py;
})();

ready.then(() => postMessage({ type: 'ready' }),
           error => postMessage({ type: 'fatal', error: String(error) }));

onmessage = async ({ data: { id, name, args, bytes } }) => {
  try {
    const py = await ready;
    const call = py.globals.get('call');
    let out = call(name, JSON.stringify(args), bytes);
    call.destroy();
    if (out && out.toJs) {
      const proxy = out;
      out = proxy.toJs({ dict_converter: Object.fromEntries });
      proxy.destroy();
    }
    postMessage({ id, result: out });
  } catch (error) {
    const lines = String(error.message || error).trim().split('\n');
    postMessage({ id, error: lines[lines.length - 1].replace(/^\w+(Error|Exception):\s*/, '') });
  }
};
