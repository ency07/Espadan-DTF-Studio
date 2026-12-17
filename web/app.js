const $ = id => document.getElementById(id);
const worker = new Worker('worker.js', { type: 'module' });
const pending = new Map();
let nextId = 0, ready = false, art = null, busy = 0, version = 0, timer = 0, previewUrl = null;
const designs = [];

function status(text, kind = '') { $('status').textContent = text; $('status').className = kind; }

function call(name, args = [], bytes) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, name, args, bytes }, bytes ? [bytes] : []);
  });
}

worker.onmessage = ({ data }) => {
  if (data.type === 'ready') {
    ready = true;
    $('art').disabled = $('designs').disabled = false;
    status('Listo. Abre un arte para empezar.');
    return;
  }
  if (data.type === 'fatal') return status('No se pudo cargar el motor. Revisa tu internet y recarga la página. (' + data.error + ')', 'error');
  const job = pending.get(data.id);
  pending.delete(data.id);
  data.error ? job.reject(new Error(data.error)) : job.resolve(data.result);
};
worker.onerror = () => status('No se pudo cargar el motor. Revisa tu internet y recarga la página.', 'error');

async function run(message, task) {
  busy++; buttons(); status(message, 'busy');
  try { await task(); if (busy === 1) status('Listo.'); }
  catch (error) { status(error.message, 'error'); }
  finally { busy--; buttons(); }
}

function buttons() {
  $('print').disabled = $('vector').disabled = !art || busy > 0;
  $('quote').disabled = $('sheets').disabled = !designs.length || busy > 0;
}

function options() {
  return {
    fabric: $('fabric').value, style: $('style').value,
    width_cm: Math.min(60, Math.max(3, Number($('width').value) || 28)),
    edge_only: $('edge').checked, choke_px: Number($('choke').value),
    garment_color: $('color').value,
  };
}

function download(bytes, name) {
  const url = URL.createObjectURL(new Blob([bytes], { type: 'image/png' }));
  const link = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

function quality() {
  if (!art) return;
  const dpi = art.width / (options().width_cm / 2.54);
  const [text, color] = dpi >= 200 ? [`Calidad del arte a este tamaño: buena (${dpi.toFixed(0)} DPI reales).`, '#00ca8b']
    : dpi >= 150 ? [`Calidad justa (${dpi.toFixed(0)} DPI reales). Mejor un arte más grande.`, '#ffb84d']
    : [`Arte muy pequeño (${dpi.toFixed(0)} DPI reales): saldrá borroso.`, '#ff6b6b'];
  $('quality').textContent = text; $('quality').style.color = color;
}

function preview() {
  const fabric = $('fabric').value;
  $('color-row').hidden = fabric !== 'Camiseta de color';
  $('stage').style.background = fabric === 'Camiseta negra' ? '#000' : fabric === 'Camiseta blanca' ? '#fff'
    : fabric === 'Camiseta de color' ? $('color').value
    : 'repeating-conic-gradient(#444 0 25%, #555 0 50%) 0 0 / 20px 20px';
  quality();
  if (!art) return;
  const mine = ++version;
  clearTimeout(timer);
  timer = setTimeout(() => run('Preparando la vista previa…', async () => {
    if (mine !== version) return;
    const png = await call('render', [options(), false]);
    if (mine !== version) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(new Blob([png], { type: 'image/png' }));
    $('preview').src = previewUrl; $('preview').hidden = false;
    $('stage').querySelector('p')?.remove();
  }), 300);
}

$('art').onchange = async () => {
  const file = $('art').files[0];
  if (!file) return;
  await run('Abriendo el arte…', async () => {
    art = await call('open_art', [], await file.arrayBuffer());
    art.name = file.name.replace(/\.[^.]+$/, '');
    $('file-info').textContent = `${file.name} · ${art.width} × ${art.height} px`;
  });
  preview();
};
for (const id of ['fabric', 'style', 'width', 'edge', 'choke', 'color']) $(id).onchange = preview;
$('zoom').onchange = () => $('stage').classList.toggle('zoom', $('zoom').checked);

$('print').onclick = () => run('Generando el archivo a 300 DPI… puede tardar.', async () => {
  download(await call('render', [options(), true]), art.name + '_imprimir.png');
});

$('vector').onclick = () => run('Preparando para Vector Magic…', async () => {
  const [png, colors] = await call('vector', [options(), $('shape').value || null]);
  download(png, art.name + '_vector_magic.png');
  const box = $('palette');
  box.replaceChildren(Object.assign(document.createElement('p'), { className: 'hint',
    textContent: 'En Vector Magic no agrandes la imagen. Si te pide colores, elige "custom colors" y usa estos:' }));
  for (const [hex, percent] of colors) {
    const item = document.createElement('span'), dot = document.createElement('i');
    item.className = 'swatch'; dot.style.background = hex;
    item.append(dot, `${hex} (${percent}%)`);
    box.append(item);
  }
});

function drawList() {
  $('list').replaceChildren(...designs.map((design, index) => {
    const row = document.createElement('li');
    row.append(Object.assign(document.createElement('span'), { textContent: design.name }));
    for (const [key, text] of [['width_cm', 'Ancho (cm)'], ['copies', 'Copias']]) {
      const label = document.createElement('label');
      const input = Object.assign(document.createElement('input'), { type: 'number', min: 1, value: design[key] });
      input.onchange = () => { design[key] = Math.max(1, Number(input.value) || 1); input.value = design[key]; };
      label.append(text, input); row.append(label);
    }
    const remove = Object.assign(document.createElement('button'), { textContent: 'Quitar', type: 'button' });
    remove.onclick = () => { designs.splice(index, 1); drawList(); buttons(); };
    row.append(remove);
    return row;
  }));
}

$('designs').onchange = async () => {
  const files = [...$('designs').files];
  $('designs').value = '';
  await run('Agregando diseños…', async () => {
    for (const file of files) {
      const key = 'd' + (++nextId);
      await call('add_design', [key], await file.arrayBuffer());
      designs.push({ key, name: file.name, width_cm: 28, copies: 1 });
    }
  });
  drawList(); buttons();
};

const sheetArgs = () => [designs, Number($('film').value), Number($('length').value), Number($('gap').value)];
const money = value => '$' + Math.round(value).toLocaleString('es-CO');

async function quote() {
  const result = await call('quote', [...sheetArgs(), Number($('price').value), Number($('margin').value)]);
  const lines = [`${result.sheets} hoja(s) · ${result.meters.toFixed(2)} m de film · costo ${money(result.total)}`,
    ...result.rows.map(r => `${r.name} (${r.width_cm} cm): film ${money(r.cost)} c/u · precio sugerido ${money(r.sale)}`),
    'El precio sugerido solo suma el film y tu margen: no incluye camiseta ni estampado.'];
  $('summary').replaceChildren(...lines.map(text => Object.assign(document.createElement('p'), { textContent: text })));
  return result;
}

$('quote').onclick = () => run('Calculando…', quote);
$('sheets').onclick = () => run('Armando las hojas a 300 DPI… puede tardar.', async () => {
  const { sheets } = await quote();
  for (let i = 0; i < sheets; i++) {
    download(await call('sheet_png', [...sheetArgs(), i, $('mirror').checked]), `hoja_${i + 1}.png`);
  }
});
