const $ = id => document.getElementById(id);
const worker = new Worker('worker.js', { type: 'module' });
const pending = new Map();
let nextId = 0, ready = false, art = null, busy = 0, version = 0, timer = 0, previewUrl = null;
const designs = [];
let finish = 'none', finishImages = {};
let spec = null, style = 'Sólido limpio', advanced = {}, effective = {}, originalUrl = null, thumbTimer = 0;
const inputs = new Map();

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
    start();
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

async function start() {
  spec = await call('spec');
  for (const element of document.querySelectorAll('[data-help]')) element.textContent = spec.help[element.dataset.help];
  $('guide').querySelector('ol').replaceChildren(...spec.guide.map(([title, text]) => {
    const item = document.createElement('li');
    item.append(Object.assign(document.createElement('b'), { textContent: title + '. ' }), text);
    return item;
  }));
  drawStyles();
  for (const [value, text] of spec.amounts) $('amount').add(new Option(text, value));
  $('amount').value = 2;
  drawFinishes();
  drawControls();
  for (const [key, label] of Object.entries(spec.recipes)) $('recipe').add(new Option(label, key));
  await sync();
  $('art').disabled = $('designs').disabled = $('load').disabled = $('mask').disabled = false;
  status('Listo. Abre un arte para empezar.');
}

function drawStyles(images = {}) {
  $('styles').replaceChildren(...Object.keys(spec.styles).map(name => {
    const button = Object.assign(document.createElement('button'), { type: 'button', title: spec.styles[name] });
    button.setAttribute('role', 'radio');
    button.setAttribute('aria-checked', String(name === style));
    const picture = images[name] ? Object.assign(document.createElement('img'), { src: images[name], alt: '' })
      : Object.assign(document.createElement('span'), { className: 'blank' });
    picture.style.background = garment();
    button.append(picture, name);
    button.onclick = () => {
      style = name; advanced = {};
      for (const other of $('styles').children) other.setAttribute('aria-checked', String(other === button));
      $('style-help').textContent = spec.styles[name];
      preview();
    };
    return button;
  }));
  $('style-help').textContent = spec.styles[style];
}

let samples = {};
function drawSamples() {
  if (!art) return;
  clearTimeout(thumbTimer);
  thumbTimer = setTimeout(() => run('Haciendo las muestras de estilo…', async () => {
    const list = await call('thumbnails', [options()]);
    Object.values(samples).forEach(url => URL.revokeObjectURL(url));
    samples = Object.fromEntries(list.map(([name, png]) => [name, URL.createObjectURL(new Blob([png], { type: 'image/png' }))]));
    drawStyles(samples);
  }), 500);
}

function drawFinishes() {
  $('finishes').replaceChildren(...spec.finishes.map(([key, label, help]) => {
    const button = Object.assign(document.createElement('button'), { type: 'button', title: help });
    button.setAttribute('role', 'radio');
    button.setAttribute('aria-checked', String(key === finish));
    const picture = finishImages[key] ? Object.assign(document.createElement('img'), { src: finishImages[key], alt: '' })
      : Object.assign(document.createElement('span'), { className: 'blank' });
    picture.style.background = garment();
    button.append(picture, label);
    button.onclick = () => { finish = key; drawFinishes(); preview(); };
    return button;
  }));
  $('finish-help').textContent = spec.finishes.find(entry => entry[0] === finish)[2];
}

let finishTimer = 0;
function drawFinishSamples() {
  if (!art) return;
  clearTimeout(finishTimer);
  finishTimer = setTimeout(() => run('Haciendo las muestras de borde…', async () => {
    const list = await call('finishes', [options()]);
    Object.values(finishImages).forEach(url => URL.revokeObjectURL(url));
    finishImages = Object.fromEntries(list.map(([key, png]) => [key, URL.createObjectURL(new Blob([png], { type: 'image/png' }))]));
    drawFinishes();
  }), 700);
}

function format(control, value) {
  return control.step < 1 ? Number(value).toFixed(2) + control.unit : Math.round(value) + control.unit;
}

function drawControls() {
  $('controls').replaceChildren(...spec.groups.map(([id, title]) => {
    const group = document.createElement('fieldset');
    group.append(Object.assign(document.createElement('legend'), { textContent: title }));
    for (const control of spec.controls.filter(c => c.group === id)) {
      const box = document.createElement('div'), label = document.createElement('label');
      let input, shown = null;
      if (control.type === 'check') {
        input = Object.assign(document.createElement('input'), { type: 'checkbox' });
        label.className = 'check';
        label.append(input, control.label);
      } else if (control.type === 'choice') {
        input = document.createElement('select');
        control.options.forEach(([value, text], index) => input.add(new Option(text, index)));
        label.append(control.label, input);
      } else {
        input = Object.assign(document.createElement('input'), { type: 'range', min: control.min, max: control.max, step: control.step });
        shown = document.createElement('b');
        label.append(control.label + ': ', shown, input);
        input.oninput = () => shown.textContent = format(control, input.value);
      }
      input.onchange = () => {
        advanced[control.key] = control.type === 'check' ? input.checked
          : control.type === 'choice' ? control.options[input.value][0] : Number(input.value);
        if (control.key === 'lpi') advanced.lpi_enabled = true;
        preview(false);
      };
      box.append(label, Object.assign(document.createElement('p'), { className: 'hint', textContent: control.help }));
      inputs.set(control.key, { control, input, shown, box });
      group.append(box);
    }
    return group;
  }));
}

async function sync() {
  const state = await call('values', [options()]);
  effective = state.values;
  for (const [key, { control, input, shown, box }] of inputs) {
    const value = effective[key];
    if (control.type === 'check') input.checked = value;
    else if (control.type === 'choice') input.value = control.options.findIndex(option => option[0] === value);
    else { input.value = value; shown.textContent = format(control, value); }
    const off = Boolean(control.needs && !effective[control.needs]);
    input.disabled = off;
    box.classList.toggle('off', off);
  }
  $('done').replaceChildren(...state.summary.map(text => Object.assign(document.createElement('li'), { textContent: text })));
  $('done-box').hidden = !art;
}

function garment() {
  const fabric = $('fabric').value;
  return fabric === 'Camiseta negra' ? '#000' : fabric === 'Camiseta blanca' ? '#fff'
    : fabric === 'Camiseta de color' ? $('color').value
    : 'repeating-conic-gradient(#444 0 25%, #555 0 50%) 0 0 / 20px 20px';
}

function buttons() {
  $('print').disabled = $('vector').disabled = $('tiff').disabled = $('save').disabled = !art || busy > 0;
  $('quote').disabled = $('sheets').disabled = !designs.length || busy > 0;
}

function options() {
  return {
    fabric: $('fabric').value, style, advanced,
    width_cm: Math.min(60, Math.max(3, Number($('width').value) || 28)),
    edge_only: $('edge').checked, choke_px: Number($('choke').value),
    garment_color: $('color').value,
    edge_style: finish, edge_amount: Number($('amount').value) || 2,
  };
}

function download(bytes, name, type = 'image/png') {
  const url = URL.createObjectURL(new Blob([bytes], { type }));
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

function show(url) {
  $('preview').src = url; $('preview').hidden = false;
  $('stage').querySelector('p')?.remove();
}

function preview() {
  $('color-row').hidden = $('fabric').value !== 'Camiseta de color';
  $('stage').style.background = garment();
  quality();
  if (!spec) return;
  const mine = ++version;
  clearTimeout(timer);
  timer = setTimeout(() => run(art ? 'Preparando la vista previa…' : 'Aplicando…', async () => {
    if (mine !== version) return;
    await sync();
    if (!art) return;
    const png = await call('render', [options(), false, $('removed').checked]);
    if (mine !== version) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(new Blob([png], { type: 'image/png' }));
    if (!$('compare').checked) show(previewUrl);
  }), 300);
}

$('art').onchange = async () => {
  const file = $('art').files[0];
  if (!file) return;
  await run('Abriendo el arte…', async () => {
    art = await call('open_art', [], await file.arrayBuffer());
    art.name = file.name.replace(/\.[^.]+$/, '');
    $('file-info').textContent = `${file.name} · ${art.width} × ${art.height} px`;
    if (originalUrl) URL.revokeObjectURL(originalUrl);
    originalUrl = URL.createObjectURL(new Blob([await call('original')], { type: 'image/png' }));
  });
  preview();
  drawSamples();
  drawFinishSamples();
};
for (const id of ['fabric', 'color']) $(id).onchange = () => {
  advanced = {};
  if (spec) { drawStyles(samples); drawFinishes(); }
  preview();
  drawSamples();
};
$('amount').onchange = () => { preview(); drawFinishSamples(); };
$('width').onchange = () => { preview(); drawSamples(); };
for (const id of ['edge', 'choke', 'removed']) $(id).onchange = preview;
$('zoom').onchange = () => $('stage').classList.toggle('zoom', $('zoom').checked);
$('compare').onchange = () => { if (art && previewUrl) show($('compare').checked ? originalUrl : previewUrl); };

$('reset').onclick = () => { advanced = {}; $('recipe').value = ''; preview(); };
$('recipe').onchange = () => {
  const name = $('recipe').value;
  if (!name) return;
  run('Aplicando la receta…', async () => { advanced = await call('recipe', [name]); }).then(preview);
};
$('mask').onchange = async () => {
  const file = $('mask').files[0];
  if (!file) return;
  await run('Cargando tu forma…', async () => {
    await call('set_mask', [], await file.arrayBuffer());
    advanced.shape_name = 'custom';
  });
  preview();
};
$('save').onclick = () => run('Guardando…', async () => {
  download(await call('save_preset', [options()]), 'mi_configuracion_dtf.json', 'application/json');
});
$('load').onchange = async () => {
  const file = $('load').files[0];
  $('load').value = '';
  if (!file) return;
  await run('Cargando la configuración…', async () => {
    const loaded = await call('load_preset', [], await file.arrayBuffer());
    $('width').value = loaded.print_width_cm; $('edge').checked = loaded.edge_only; $('choke').value = loaded.choke_px;
    if (loaded.garment_color) $('color').value = loaded.garment_color;
    finish = loaded.edge_style; $('amount').value = loaded.edge_amount; drawFinishes();
    for (const key of ['print_width_cm', 'edge_only', 'choke_px', 'print_size_enabled', 'garment_color', 'edge_style', 'edge_amount']) delete loaded[key];
    advanced = loaded;
  });
  preview();
};

$('print').onclick = () => run('Generando el archivo… puede tardar.', async () => {
  download(await call('render', [options(), true]), art.name + '_imprimir.png');
});
$('tiff').onclick = () => run('Generando el TIFF… puede tardar.', async () => {
  download(await call('render', [options(), true, false, true]), art.name + '_imprimir.tif', 'image/tiff');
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
