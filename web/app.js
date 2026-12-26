import { createEditor } from './editor.js';
import { wheelFactor, clamp, smallest, zoomAt, PREVIEW_MAX } from './zoom.js';
import * as textures from './textures.js';
import * as project from './project.js';
import { createHistory } from './history.js';
import { fileName } from './names.js';
import { move, turn, shownLength } from './board.js';
import { PRODUCTS, SHIRTS, draw as drawShirt } from './shirt.js';
import { FABRIC_KEYS, clean, toFile, fromFile } from './presets.js';

const $ = id => document.getElementById(id);
const worker = new Worker('worker.js', { type: 'module' });
const pending = new Map();
let nextId = 0, ready = false, art = null, busy = 0, version = 0, timer = 0, previewUrl = null;
const designs = [];
let finish = 'none', finishImages = {};
let wearKind = 'none', wearSeed = 1, wearImages = {};
let textureName = '', textureNames = [];
let spec = null, style = 'Sólido limpio', advanced = {}, effective = {}, originalUrl = null, thumbTimer = 0;
const inputs = new Map();
const editor = createEditor();
let zones = [];  // the parts of the art with their own screen
let inkSwaps = [];  // colors chosen instead of the art's own inks, by position
let inkTimer = 0;
let editing = false;
const past = createHistory();
let restoring = true, artSaved = null, historyTimer = 0, stepped = '';
let active = null, initial = null, cutPercent = 0;

// Browser storage can be blocked; the app works without it.
const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
const write = (key, value) => { try { localStorage.setItem(key, value); return true; } catch { return false; } };
let mine = [];
try { mine = clean(JSON.parse(read('preajustes') || '[]')); } catch {}

function status(text, kind = '') {
  $('status').textContent = text; $('status').className = kind;
  // An error stays on screen until it is closed: later work must not hide it.
  if (kind === 'error') { $('alert').querySelector('span').textContent = text; $('alert').hidden = false; }
}
$('alert-close').onclick = () => { $('alert').hidden = true; };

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
    keepForOffline();
    return;
  }
  if (data.type === 'fatal') return status('No se pudo cargar el motor. Revisa tu internet y recarga la página. (' + data.error + ')', 'error');
  const job = pending.get(data.id);
  pending.delete(data.id);
  data.error ? job.reject(new Error(data.error)) : job.resolve(data.result);
};
// Web only: the program on the PC answers 404 for sw.js, it needs no saved copy.
function keepForOffline() {
  if (!navigator.serviceWorker) return;
  navigator.serviceWorker.onmessage = ({ data }) => { if (data === 'motor-guardado') $('offline').hidden = false; };
  navigator.serviceWorker.register('sw.js')
    .then(() => navigator.serviceWorker.ready)
    .then(registration => registration.active.postMessage('guardar-motor'))
    .catch(() => {});
}
// Chrome, Edge and Android offer to install; iPhone does it from the Share menu.
let installOffer = null;
addEventListener('beforeinstallprompt', event => { event.preventDefault(); installOffer = event; $('install').hidden = false; });
addEventListener('appinstalled', () => { $('install').hidden = true; });
$('install').onclick = () => { installOffer?.prompt(); installOffer = null; $('install').hidden = true; };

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
  $('guide').querySelector('ol').append(...['Atajo: en "Preajustes" tienes combinaciones listas en un clic.',
    'Si hay fondo o manchas que sobran, usa "Editar recorte" (paso 2).']
    .map(textContent => Object.assign(document.createElement('li'), { textContent })));
  drawStyles();
  for (const [value, text] of spec.amounts) $('amount').add(new Option(text, value));
  $('amount').value = 2;
  drawFinishes(); drawWears(); loadTextureList();
  drawControls();
  showTab('basic');
  initial = snapshot();
  let first = findPreset(read('predeterminado')), broken = '';
  if (first && !(await usable([first]))[0]) { broken = first.name; first = null; }
  if (first) apply(first.id, first.set);
  drawPresets();
  await sync();
  let recovered = false;
  try { recovered = await restoreWork(); }
  catch { status('No pude recuperar todo tu trabajo anterior. Abre tu arte de nuevo.', 'error'); }
  $('strip').disabled = false;
  $('art').disabled = $('stage-open').disabled = $('designs').disabled = $('load').disabled = $('mask').disabled = false;
  summaries();
  status(broken ? `El preajuste "${broken}" está dañado y no se cargó. Bórralo en "Mis preajustes".`
    : recovered ? 'Listo. Recuperé tu trabajo anterior.' : 'Listo. Abre un arte para empezar.', broken ? 'error' : '');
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
    if (!art) return;
    const list = await call('thumbnails', [options()]);
    if (!art) return;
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
  drawFine();
}

function drawWears() {
  $('wears').replaceChildren(...spec.wears.map(([key, label, help]) => {
    const button = Object.assign(document.createElement('button'), { type: 'button', title: help });
    button.setAttribute('role', 'radio');
    button.setAttribute('aria-checked', String(key === wearKind));
    const picture = wearImages[key] ? Object.assign(document.createElement('img'), { src: wearImages[key], alt: '' })
      : Object.assign(document.createElement('span'), { className: 'blank' });
    picture.style.background = garment();
    button.append(picture, label);
    button.onclick = () => {
      wearKind = key;
      drawWears();
      // Nothing to show yet: go straight to choosing a picture.
      if (key === 'own' && !textureName) return textureNames.length ? useTexture(textureNames[0]) : $('texture').click();
      preview();
    };
    return button;
  }));
  $('wear-help').textContent = spec.wears.find(entry => entry[0] === wearKind)[2];
  $('wear-fine').hidden = wearKind === 'none';
  $('own-box').hidden = wearKind !== 'own';
  $('wear-size-value').textContent = $('wear-size').value + '%';
}

let wearTimer = 0;
function drawWearSamples() {
  if (!art) return;
  clearTimeout(wearTimer);
  wearTimer = setTimeout(() => run('Haciendo las muestras de desgaste…', async () => {
    if (!art) return;
    const list = await call('wears', [options()]);
    if (!art) return;
    Object.values(wearImages).forEach(url => URL.revokeObjectURL(url));
    wearImages = Object.fromEntries(list.map(([key, png]) => [key, URL.createObjectURL(new Blob([png], { type: 'image/png' }))]));
    drawWears();
  }), 900);
}

// The fine edge controls only show where they do something.
function drawFine() {
  $('fine').hidden = finish === 'none';
  $('drop-box').hidden = finish !== 'splatter';
  $('shape-box').hidden = finish !== 'shape';
  for (const id of ['depth', 'drop']) $(id + '-value').textContent = $(id).value + '%';
}

let finishTimer = 0;
function drawFinishSamples() {
  if (!art) return;
  clearTimeout(finishTimer);
  finishTimer = setTimeout(() => run('Haciendo las muestras de borde…', async () => {
    if (!art) return;
    const list = await call('finishes', [options()]);
    if (!art) return;
    Object.values(finishImages).forEach(url => URL.revokeObjectURL(url));
    finishImages = Object.fromEntries(list.map(([key, png]) => [key, URL.createObjectURL(new Blob([png], { type: 'image/png' }))]));
    drawFinishes();
  }), 700);
}

function format(control, value) {
  return control.step < 1 ? Number(value).toFixed(2) + control.unit : Math.round(value) + control.unit;
}

function drawTabs() {
  const tabs = [['basic', 'Pasos básicos'], ...spec.groups];
  $('tabs').replaceChildren(...tabs.map(([id, title]) => {
    const button = Object.assign(document.createElement('button'), { type: 'button', textContent: title });
    button.setAttribute('aria-pressed', String(id === document.body.dataset.tab));
    button.onclick = () => showTab(id);
    return button;
  }));
}

function showTab(id) {
  document.body.dataset.tab = id;
  drawTabs();
  for (const group of $('controls').children) group.hidden = group.dataset.group !== id;
  $('mask-box').hidden = id !== 'trama';
}

function drawControls() {
  $('controls').replaceChildren(...spec.groups.map(([id, title]) => {
    const group = document.createElement('fieldset');
    group.dataset.group = id;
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
  drawScreen();
  $('done').replaceChildren(...state.summary.map(text => Object.assign(document.createElement('li'), { textContent: text })));
  $('done-box').hidden = !art;
}

// Quick screen controls of the easy mode; they write the same settings as the expert mode.
const QUICK_SHAPES = ['dot', 'ellipse', 'line'];
function drawScreen() {
  const { angle, lpi, shape_name: shape } = effective;
  $('screen').hidden = false;
  $('screen-note').hidden = effective.halftone_entire;
  $('angle').value = angle; $('angle-value').textContent = angle + '°';
  $('lpi').value = lpi; $('lpi-value').textContent = `${Math.round(lpi)} líneas por pulgada`;
  if (!$('shape-more').options.length) {
    const all = spec.controls.find(control => control.key === 'shape_name').options;
    $('shape-more').add(new Option('Elegir…', ''));
    for (const [value, label] of all) if (![...QUICK_SHAPES, 'custom'].includes(value)) $('shape-more').add(new Option(label, value));
  }
  $('shape-more').value = QUICK_SHAPES.includes(shape) || shape === 'custom' ? '' : shape;
  for (const row of document.querySelectorAll('#screen .quick')) for (const button of row.children) {
    button.setAttribute('aria-pressed', String(String(effective[row.dataset.key]) === button.dataset.value));
  }
}

function setScreen(key, value) {
  if (!spec || value === '') return;
  advanced[key] = key === 'shape_name' ? value : Number(value);
  if (key === 'lpi') advanced.lpi_enabled = true;
  preview();
}

$('screen').onclick = event => {
  const button = event.target.closest('.quick button');
  if (button) setScreen(button.parentElement.dataset.key, button.dataset.value);
};
$('angle').oninput = () => $('angle-value').textContent = $('angle').value + '°';
$('lpi').oninput = () => $('lpi-value').textContent = `${$('lpi').value} líneas por pulgada`;
$('angle').onchange = () => setScreen('angle', $('angle').value);
$('lpi').onchange = () => setScreen('lpi', $('lpi').value);
$('shape-more').onchange = () => setScreen('shape_name', $('shape-more').value);
$('screen-reset').onclick = () => {
  for (const key of ['angle', 'lpi', 'lpi_enabled', 'shape_name']) delete advanced[key];
  preview();
};

function garment() {
  const fabric = $('fabric').value;
  return fabric === 'Camiseta negra' ? '#000' : fabric === 'Camiseta blanca' ? '#fff'
    : fabric === 'Camiseta de color' ? $('color').value
    : 'repeating-conic-gradient(#444 0 25%, #555 0 50%) 0 0 / 20px 20px';
}

function buttons() {
  $('print').disabled = $('vector').disabled = $('tiff').disabled = $('save').disabled = !art || busy > 0;
  $('edit-cut').disabled = !art || busy > 0;
  $('remove-bg').disabled = !art || busy > 0;
  $('zone-pick').disabled = !art || busy > 0;
  $('cut-done').disabled = busy > 0;
  $('sheets').disabled = !designs.length || busy > 0;
  $('to-sheet').disabled = $('batch-zip').disabled = $('batch-sheet').disabled = !art || busy > 0;
  $('sheet-clear').disabled = !designs.length || busy > 0;
  $('undo').disabled = !past.canUndo || busy > 0;
  $('redo').disabled = !past.canRedo || busy > 0;
}

function options() {
  return {
    fabric: $('fabric').value, style, advanced,
    width_cm: Math.min(60, Math.max(3, Number($('width').value) || 28)),
    edge_only: $('edge').checked, choke_px: Number($('choke').value),
    garment_color: $('color').value,
    edge_style: finish, edge_amount: Number($('amount').value) || 2,
    edge_depth: Number($('depth').value), edge_drop: Number($('drop').value),
    wear_kind: wearKind, wear_amount: Number($('wear-amount').value),
    wear_size: Number($('wear-size').value), wear_seed: wearSeed,
    wear_texture: textureName, wear_invert: $('wear-invert').checked,
    ...colorOptions(),
    contour_mm: Number($('contour_mm').value), contour_color: $('contour_color').value,
    zones: zones.map(({ shape, size }) => ({ shape, size })),
    ink_colors: inkSwaps.join(','),
    clean_rim: $('clean-rim').checked,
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
  const [text, level] = dpi >= 200 ? [`Calidad del arte a este tamaño: buena (${dpi.toFixed(0)} DPI reales).`, 'good']
    : dpi >= 150 ? [`Calidad justa (${dpi.toFixed(0)} DPI reales). Mejor un arte más grande.`, 'mid']
    : [`Arte muy pequeño (${dpi.toFixed(0)} DPI reales): saldrá borroso.`, 'bad'];
  $('quality').textContent = text; $('quality').className = level;
  $('head-info').textContent = `${art.name} · ${options().width_cm} cm · ${dpi.toFixed(0)} DPI reales`;
}

function show(url) {
  $('preview').src = url; $('preview').hidden = editing;
  $('stage').querySelector('.empty').hidden = true;
}

function preview() {
  closeReview();
  $('color-row').hidden = $('fabric').value !== 'Camiseta de color';
  $('stage').style.background = garment();
  quality();
  summaries();
  if (!spec) return;
  remember();
  const mine = ++version;
  clearTimeout(timer);
  // Up close the preview is made with the print quality: what is seen is what gets printed.
  const sharp = $('zoom').checked;
  const message = !art ? 'Aplicando…' : sharp ? 'Preparando la vista en calidad real…' : 'Preparando la vista previa…';
  timer = setTimeout(() => run(message, async () => {
    if (mine !== version) return;
    await sync();
    if (!art) return;
    const png = await call('render', [options(), sharp, $('removed').checked]);
    if (mine !== version) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(new Blob([png], { type: 'image/png' }));
    drawMockup();
    if (!$('compare').checked && $('review').hidden) show(previewUrl);
  }), 300);
}

$('art').onchange = () => {
  const file = $('art').files[0];
  $('art').value = '';
  if (file) openArt(file);
};

$('stage-open').onclick = () => $('art').click();

async function openArt(file) {
  await run('Abriendo el arte…', async () => {
    // Open first: if the file is damaged, the previous art and its cut stay as they were.
    let opened;
    try { opened = await call('open_art', [], await file.arrayBuffer()); }
    catch { throw new Error(`No se pudo abrir "${file.name}": el archivo está dañado o no es una imagen.`); }
    leaveEditor();
    editor.unload();
    $('cut-info').textContent = ''; $('holes').hidden = true;
    zones = []; drawZones();
    forgetInks();
    cutPercent = 0;
    $('alert').hidden = true;
    art = opened;
    closeness = 1;
    past.clear();
    if (!restoring) { artSaved = { name: file.name, file, zones: [] }; keepArt(); }
    art.name = file.name.replace(/\.[^.]+$/, '');
    $('file-info').textContent = `${file.name} · ${art.width} × ${art.height} px`;
    if (originalUrl) URL.revokeObjectURL(originalUrl);
    originalUrl = URL.createObjectURL(new Blob([await call('original')], { type: 'image/png' }));
  });
  if (art) { $('remove-art').hidden = false; openStep('p'); }
  preview();
  drawSamples();
  drawFinishSamples(); drawWearSamples(); drawInks();
}
for (const id of ['fabric', 'color']) $(id).onchange = () => {
  for (const key of FABRIC_KEYS) delete advanced[key];
  if (spec) { drawStyles(samples); drawFinishes(); drawWears(); }
  preview();
  drawSamples();
  drawInks();
};
$('amount').onchange = () => { preview(); drawFinishSamples(); };
for (const id of ['depth', 'drop']) {
  $(id).oninput = drawFine;
  $(id).onchange = () => { preview(); drawFinishSamples(); };
}
$('fine-reset').onclick = () => { $('depth').value = $('drop').value = 100; drawFine(); preview(); drawFinishSamples(); };
$('wear-amount').onchange = () => { preview(); drawWearSamples(); };
$('wear-size').oninput = () => { $('wear-size-value').textContent = $('wear-size').value + '%'; };
$('wear-size').onchange = () => { preview(); drawWearSamples(); };
$('wear-next').onclick = () => { wearSeed = wearSeed % 9999 + 1; preview(); drawWearSamples(); };
$('width').onchange = () => {
  const typed = Number($('width').value), used = options().width_cm;
  $('width').value = used;
  $('width-note').hidden = typed === used;
  $('width-note').textContent = `El ancho va de 3 a 60 cm: lo dejé en ${used}.`;
  preview(); drawSamples(); drawWearSamples();
};
for (const id of ['choke', 'removed']) $(id).onchange = preview;
$('edge').onchange = () => { preview(); drawInks(); };
// "Ver de cerca": Alt + wheel changes how close, dragging moves around, double click goes back.
let closeness = 1;  // 1 is the usual close-up
const quickHint = $('view-hint').textContent;
const CLOSE_HINT = 'Calidad real, como se imprime. Con el mouse: Alt + rueda acerca o aleja, arrastra para moverte y doble clic vuelve al tamaño normal.';
// The print-quality picture has twice the pixels: shown at half, it is as big as before and sharp on phones.
const usualWidth = image => image.src === previewUrl ? image.naturalWidth / 2 : image.naturalWidth;
function sizeClose() {
  const image = $('preview');
  image.style.width = $('zoom').checked ? usualWidth(image) * closeness + 'px' : '';
}
$('preview').onload = sizeClose;
$('zoom').onchange = () => {
  closeness = 1;
  $('stage').classList.toggle('zoom', $('zoom').checked);
  $('view-hint').textContent = $('zoom').checked ? CLOSE_HINT : quickHint;
  preview();
};

function lookCloser(wanted, x, y) {
  const image = $('preview'), stage = $('stage');
  if (!image.naturalWidth) return;
  const width = usualWidth(image), height = width * image.naturalHeight / image.naturalWidth;
  zoomAt(stage, image, x, y, () => {
    closeness = clamp(wanted, smallest(width, height, stage.offsetWidth, stage.offsetHeight), PREVIEW_MAX);
    sizeClose();
  });
}

let wheeledWithAlt = false;
$('stage').addEventListener('wheel', event => {
  if (!event.altKey) return;
  if (editing) editor.wheelZoom(wheelFactor(event), event.clientX, event.clientY);
  else if ($('zoom').checked && !$('preview').hidden) lookCloser(closeness * wheelFactor(event), event.clientX, event.clientY);
  else return;
  event.preventDefault();
  wheeledWithAlt = true;
}, { passive: false });
// On Windows, letting go of Alt would otherwise jump to the browser's menu.
addEventListener('keyup', event => {
  if (event.key === 'Alt' && wheeledWithAlt) { event.preventDefault(); wheeledWithAlt = false; }
});

// Dragging with the mouse moves around the picture (a finger already scrolls it).
let held = null, moved = false, movedBefore = false;
$('preview').addEventListener('pointerdown', event => {
  if (!$('zoom').checked || event.pointerType !== 'mouse' || event.button !== 0) return;
  event.preventDefault();
  held = [event.clientX, event.clientY];
  movedBefore = moved; moved = false;
  $('preview').setPointerCapture(event.pointerId);
});
$('preview').addEventListener('pointermove', event => {
  if (!held) return;
  const dx = held[0] - event.clientX, dy = held[1] - event.clientY;
  if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
  $('stage').scrollBy(dx, dy);
  held = [event.clientX, event.clientY];
});
for (const end of ['pointerup', 'pointercancel']) $('preview').addEventListener(end, () => { held = null; });
// Two quick drags are not a double click.
$('preview').ondblclick = event => {
  if ($('zoom').checked && !moved && !movedBefore) lookCloser(1, event.clientX, event.clientY);
};
$('clean-rim').onchange = () => { preview(); drawSamples(); };
$('on-shirt').onchange = $('shirt-size').onchange = () => drawMockup();
$('compare').onchange = () => { if (art && previewUrl) show($('compare').checked ? originalUrl : previewUrl); };

$('reset').onclick = () => { advanced = {}; preview(); };
$('mask').onchange = async () => {
  const file = $('mask').files[0];
  if (!file) return;
  await run('Cargando tu forma…', async () => {
    await call('set_mask', [], await file.arrayBuffer());
    keep('forma', file);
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
    finish = loaded.edge_style; $('amount').value = loaded.edge_amount;
    $('depth').value = loaded.edge_depth; $('drop').value = loaded.edge_drop; drawFinishes();
    setWear(loaded); setColors(loaded); setContour(loaded);
    for (const key of ['print_width_cm', 'edge_only', 'choke_px', 'print_size_enabled', 'garment_color', 'edge_style', 'edge_amount', 'edge_depth', 'edge_drop', 'wear_kind', 'wear_amount', 'wear_size', 'wear_seed', 'wear_invert', 'color_auto', 'contour_mm', 'contour_color', 'color_mode', 'ink_count', 'ink_colors', 'duo_dark', 'duo_light', 'edge_shape_path', ...COLORS]) delete loaded[key];
    advanced = loaded;
  });
  preview();
};

function leaveEditor() {
  editing = false;
  document.body.classList.remove('editing');
  editor.hide();
  $('cut-bar').hidden = true;
  $('view-toggles').hidden = false;
  $('preview').hidden = !$('preview').getAttribute('src');
  drawMockup();
}

const openEditor = () => run('Preparando el recorte…', async () => {
  if (!editor.loaded) editor.load(await call('editor_pixels'));
  editing = true;
  document.body.classList.add('editing');
  $('preview').hidden = true;
  $('view-toggles').hidden = true;
  $('mockup').hidden = $('mockup-note').hidden = true;
  $('stage').hidden = false;
  $('cut-bar').hidden = false;
  editor.show();
  $('stage').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
});
$('edit-cut').onclick = openEditor;
$('holes').onclick = async () => { await openEditor(); editor.markHoles(); };

$('remove-bg').onclick = async () => {
  let changed = false;
  await run('Quitando el fondo…', async () => {
    if (!editor.loaded) editor.load(await call('editor_pixels'));
    if (!editor.removeBackground()) {
      $('cut-info').textContent = 'No encontré un fondo de un solo color. Usa "Editar recorte" y la varita.';
      return;
    }
    changed = await commitCut();
    $('cut-info').textContent += ' Si borró de más: Editar recorte → Deshacer.';
    if (!$('holes').hidden) $('cut-info').textContent += ' Quedaron huecos cerrados del color del fondo (dentro de letras o figuras).';
  });
  if (changed) { preview(); drawSamples(); drawFinishSamples(); drawWearSamples(); drawInks(); }
};

// A zone with its own screen: it is marked with the same tools as the cut-out.
$('zone-pick').onclick = () => {
  document.querySelector('button[data-tool="lasso"]').click();
  $('edit-cut').click();
};
$('zone-use').onclick = async () => {
  const zone = editor.takeMarked();
  if (!zone) return;
  await run('Guardando la zona…', async () => {
    await commitCut();
    await call('add_zone', [zone.width, zone.height], zone.mask.slice().buffer);
    zones.push({ shape: 'line', size: 'medio', picture: zonePicture(zone) });
    if (artSaved) { artSaved.zones.push({ width: zone.width, height: zone.height, mask: zone.mask.slice(), picture: zones.at(-1).picture }); keepArt(); }
    past.clear();
    drawZones();
    summaries();
  });
  preview();
};

// The art in small, with the zone in pink, to tell the zones apart.
function zonePicture({ width, height, mask }) {
  const small = document.createElement('canvas'), scale = 56 / Math.max(width, height);
  small.width = Math.round(width * scale); small.height = Math.round(height * scale);
  const context = small.getContext('2d'), full = document.createElement('canvas');
  full.width = width; full.height = height;
  const pixels = full.getContext('2d').createImageData(width, height);
  for (let p = 0; p < mask.length; p++) if (mask[p]) pixels.data.set([255, 0, 160, 210], p * 4);
  full.getContext('2d').putImageData(pixels, 0, 0);
  context.drawImage($('editor'), 0, 0, small.width, small.height);
  context.drawImage(full, 0, 0, small.width, small.height);
  return small.toDataURL();
}

const ZONE_SHAPES = [['line', 'Líneas'], ['dot', 'Puntos'], ['diamond', 'Rombos'], ['square', 'Cuadros'],
  ['swell', 'Grabado'], ['crosshatch', 'Cruzadas'], ['rings', 'Círculos'], ['brick', 'Ladrillo'],
  ['star', 'Estrellas'], ['latin', 'Cruz latina'], ['grain', 'Grano'], ['solid', 'Lleno']];
const ZONE_SIZES = [['grueso', 'Grueso'], ['medio', 'Medio'], ['fino', 'Fino']];

function drawZones() {
  $('zones').replaceChildren(...zones.map((zone, index) => {
    const item = document.createElement('li'), picture = new Image();
    picture.src = zone.picture;
    picture.alt = `Zona ${index + 1}`;
    const choice = (key, list, label) => {
      const select = document.createElement('select');
      select.dataset.zone = key;
      select.setAttribute('aria-label', `${label} de la zona ${index + 1}`);
      for (const [value, text] of list) select.add(new Option(text, value));
      select.value = zone[key];
      select.onchange = () => { zone[key] = select.value; preview(); };
      return select;
    };
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = 'Quitar';
    remove.onclick = async () => {
      await run('Quitando la zona…', async () => { await call('remove_zone', [index]); zones.splice(index, 1); artSaved?.zones.splice(index, 1); keepArt(); past.clear(); drawZones(); });
      preview();
    };
    item.append(picture, choice('shape', ZONE_SHAPES, 'Trama'), choice('size', ZONE_SIZES, 'Tamaño'), remove);
    return item;
  }));
}

async function commitCut() {
  const cut = editor.loaded && editor.commit();
  leaveEditor();
  if (!cut) return false;
  if (artSaved) { artSaved.cut = { width: cut.width, height: cut.height, mask: cut.mask.slice(), percent: cut.percent }; keepArt(); }
  await call('set_cut', [cut.width, cut.height], cut.mask.buffer);
  cutPercent = cut.percent;
  $('holes').hidden = !(cut.percent && editor.countHoles());
  summaries();
  $('cut-info').textContent = cut.percent ? `Recorte aplicado: se quitó el ${cut.percent.toFixed(0)}% de la imagen.` : '';
  return true;
}

$('cut-done').onclick = async () => {
  if (!editor.canLeave()) return;
  let changed = false;
  await run('Aplicando el recorte…', async () => { changed = await commitCut(); });
  if (changed) { preview(); drawSamples(); drawFinishSamples(); drawWearSamples(); drawInks(); }
};

// Downloads always include a cut that is still open in the editor.
async function withCut(message, task) {
  await run(message, async () => { if (editing && await commitCut()) { preview(); drawSamples(); drawFinishSamples(); drawWearSamples(); drawInks(); } await task(); });
}

for (const button of document.querySelectorAll('[data-go]')) button.onclick = () => {
  document.body.dataset.tool = button.dataset.go;
  for (const other of document.querySelectorAll('[data-go]')) other.setAttribute('aria-pressed', String(other === button));
};
for (const button of document.querySelectorAll('[data-mode-go]')) button.onclick = () => {
  document.body.dataset.mode = button.dataset.modeGo;
  for (const other of document.querySelectorAll('[data-mode-go]')) other.setAttribute('aria-pressed', String(other === button));
};

function themeLabel() {
  const dark = document.documentElement.dataset.theme === 'dark';
  $('theme').innerHTML = `<span class="wide">Tema ${dark ? 'claro' : 'oscuro'}</span><span class="short">${dark ? 'Claro' : 'Oscuro'}</span>`;
}
$('theme').onclick = () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('tema', next); } catch {}
  themeLabel();
};
themeLabel();
$('help').onclick = () => {
  $('guide').hidden = !$('guide').hidden;
  $('help').setAttribute('aria-expanded', String(!$('guide').hidden));
  if ($('guide').hidden) write('guia-vista', '1');
};
function showGuide(visible) {
  $('guide').hidden = !visible;
  $('help').setAttribute('aria-expanded', String(visible));
}
$('guide-ok').onclick = () => { showGuide(false); write('guia-vista', '1'); };
showGuide(!read('guia-vista'));

// The file is checked first; with problems, the user sees them marked and decides.
let pendingDownload = null;
function closeReview() {
  if ($('review').hidden) return;
  $('review').hidden = true;
  pendingDownload = null;
  if (previewUrl && !editing) show($('compare').checked ? originalUrl : previewUrl);
}

async function reviewed(message, save) {
  closeReview();
  await withCut('Revisando antes de imprimir…', async () => {
    const { problems, png } = await call('check', [options()]);
    if (!problems.length) { status(message, 'busy'); return save(); }
    $('problems').replaceChildren(...problems.map(p => Object.assign(document.createElement('li'), { textContent: p.text })));
    const url = URL.createObjectURL(new Blob([png], { type: 'image/png' }));
    show(url);
    pendingDownload = () => run(message, save);
    $('review').hidden = false;
    $('review').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  });
}
$('review-go').onclick = () => { const go = pendingDownload; closeReview(); if (go) go(); };
$('review-close').onclick = closeReview;

$('print').onclick = () => reviewed('Generando el archivo… puede tardar.', async () => {
  download(await call('render', [options(), true]), named('imprimir', 'png'));
});
$('tiff').onclick = () => reviewed('Generando el TIFF… puede tardar.', async () => {
  download(await call('render', [options(), true, false, true]), named('imprimir', 'tif'), 'image/tiff');
});
$('strip').onclick = () => run('Armando la tira de prueba…', async () => {
  download(await call('test_strip'), 'tira_de_prueba_gedox.png');
});

$('vector').onclick = () => withCut('Preparando para Vector Magic…', async () => {
  const [png, colors] = await call('vector', [options(), $('shape').value || null]);
  download(png, named('vector_magic', 'png'));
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
    for (const [key, text, top] of [['width_cm', 'Ancho (cm)', 200], ['copies', 'Copias', 300]]) {
      const label = document.createElement('label');
      const input = Object.assign(document.createElement('input'),
        { type: 'number', min: 1, max: top, step: key === 'copies' ? 1 : 'any', value: design[key] });
      input.onchange = () => {
        const value = Math.min(top, Math.max(1, Number(input.value) || 1));
        design[key] = key === 'copies' ? Math.round(value) : value;
        input.value = design[key];
        warn(); countCopies(); keepSheet(); drawSheets();
      };
      label.append(text, input); row.append(label);
    }
    const remove = Object.assign(document.createElement('button'), { textContent: 'Quitar', type: 'button' });
    remove.onclick = () => {
      designs.splice(index, 1); forgetThumb(design.key); drawList(); buttons();
      keepSheet(); keep('diseno:' + design.key, null);
      run('Quitando…', () => call('remove_design', [design.key])).then(drawSheets);
    };
    const note = Object.assign(document.createElement('p'), { className: 'warn' });
    const warn = () => {
      note.hidden = Math.abs(design.width_cm / design.natural - 1) <= .01;
      note.textContent = `Este archivo está hecho para ${design.natural} cm. A otro ancho se deforma la trama; `
        + 'mejor prepáralo de nuevo en el ancho que necesitas.';
    };
    warn();
    row.append(remove, note);
    return row;
  }));
  countCopies();
  keepSheet();
}
function countCopies() {
  const copies = designs.reduce((sum, design) => sum + design.copies, 0);
  document.querySelector('[data-go="hoja"]').textContent = copies ? `Hoja y costos (${copies})` : 'Hoja y costos';
}

$('designs').onchange = () => {
  const files = [...$('designs').files];
  $('designs').value = '';
  addDesigns(files);
};

async function addDesigns(files) {
  await run('Agregando diseños…', async () => {
    const failed = [];
    for (const file of files) {
      const key = 'd' + (++nextId);
      try {
        const { width_cm } = await call('add_design', [key], await file.arrayBuffer());
        keep('diseno:' + key, file);
        designs.push({ key, name: file.name, width_cm, natural: width_cm, copies: 1 });
      } catch { failed.push(`"${file.name}"`); }
    }
    if (failed.length) throw new Error(`No se agregó ${failed.join(', ')}: está dañado o vacío.`);
  });
  drawList(); buttons(); drawSheets();
}

async function addToSheet(blob, name) {
  const key = 'd' + (++nextId), taken = designs.filter(design => design.name.startsWith(name)).length;
  const { width_cm } = await call('add_design', [key], await blob.arrayBuffer());
  keep('diseno:' + key, blob);
  designs.push({ key, name: taken ? `${name} (${taken + 1})` : name, width_cm, natural: width_cm, copies: 1 });
}

$('to-sheet').onclick = () => reviewed('Enviando a la hoja…', async () => {
  const png = await call('render', [options(), true]);
  await addToSheet(new Blob([png], { type: 'image/png' }), art.name);
  drawList(); drawSheets();
});

// --- Several arts with the same settings ---
const BATCH_LIMIT = 20;
async function batch(input, toSheet) {
  const files = [...input.files];
  input.value = '';
  if (!files.length) return;
  const note = $('batch-note');
  note.hidden = true;
  if (files.length > BATCH_LIMIT) return status(`Son ${files.length} archivos: elige máximo ${BATCH_LIMIT} por tanda.`, 'error');
  await run('Preparando varios artes…', async () => {
    const settings = options(), done = [], review = [], failed = [];
    let ready = 0;
    for (const [number, file] of files.entries()) {
      status(`Preparando ${number + 1} de ${files.length}: ${file.name}`, 'busy');
      const name = file.name.replace(/\.[^.]+$/, '');
      try {
        const { png, problems } = await call('other_art', [settings], await file.arrayBuffer());
        const blob = new Blob([png], { type: 'image/png' });
        if (problems.length) review.push(`Revisa "${file.name}": ${problems.join(' ')}`);
        if (toSheet) await addToSheet(blob, name);
        else done.push({ name: fileName(name, settings.width_cm, settings.fabric, 'imprimir', 'png'), blob });
        ready++;
      } catch (error) { failed.push(`No salió "${file.name}": ${error.message}`); }
    }
    if (done.length) {
      const data = await new Blob(done.map(item => item.blob)).arrayBuffer();
      download(await call('zip_files', [done.map(item => item.name), done.map(item => item.blob.size)], data),
        'gedox_varios.zip', 'application/zip');
    }
    if (toSheet && ready) { drawList(); drawSheets(); }
    const first = !ready ? 'No salió ningún arte.'
      : `${ready} de ${files.length} artes listos ${toSheet ? 'en la hoja (pestaña "Hoja y costos")' : 'en el ZIP'}.`;
    note.replaceChildren(...[first, ...failed, ...review]
      .map(textContent => Object.assign(document.createElement('span'), { textContent })));
    note.hidden = false;
  });
}
$('batch-zip').onchange = () => batch($('batch-zip'), false);
$('batch-sheet').onchange = () => batch($('batch-sheet'), true);

const sheetArgs = () => [designs, Number($('film').value), Number($('length').value), Number($('gap').value)];
const money = value => '$' + Math.round(value).toLocaleString('es-CO');

// The arrangement made by hand holds only for the same designs, sizes and film.
let manual = null, manualFor = '';
const layout = () => JSON.stringify([$('film').value, $('length').value, $('gap').value,
  ...designs.map(design => [design.key, design.width_cm, design.copies])]);

async function quote() {
  const dropped = Boolean(manual) && manualFor !== layout();
  if (dropped) { manual = null; picked = null; keepSheet(); }
  const result = await call('quote', [...sheetArgs(), Number($('price').value), Number($('margin').value), extraCost(), manual]);
  const extra = extraCost();
  const lines = [`${result.sheets} hoja(s) · ${result.meters.toFixed(2)} m de film · film ${money(result.total)}`
      + (extra ? ` · pedido completo ${money(result.order)}` : ''),
    ...result.rows.map(r => `${r.name} (${r.width_cm} cm): film ${money(r.cost)} c/u`
      + (extra ? ` · te cuesta ${money(r.unit)}` : '') + ` · precio sugerido ${money(r.sale)} · ganas ${money(r.sale - r.unit)}`),
    extra ? 'El precio sugerido suma film, camiseta, estampado y empaque, más tu margen.'
      : 'El precio sugerido solo suma el film y tu margen. Pon abajo lo que cuestan la camiseta y el estampado.'];
  if (dropped) lines.unshift('Cambiaste diseños o medidas: volví al acomodo automático.');
  if (result.pages.some(page => page.crowded.length)) lines.unshift('Hay estampas montadas (en rojo): sepáralas antes de descargar.');
  $('summary').replaceChildren(...lines.map(text => Object.assign(document.createElement('p'), { textContent: text })));
  return result;
}

const SHEET_FIELDS = ['film', 'length', 'gap', 'price', 'margin', 'mirror', 'cost-shirt', 'cost-print', 'cost-other'];
const extraCost = () => ['cost-shirt', 'cost-print', 'cost-other'].reduce((sum, id) => sum + Math.max(0, Number($(id).value) || 0), 0);

// --- The film on screen: each design can be dragged and turned. ---
let sheetTimer = 0, sheetVersion = 0, plan = null, planFor = '', picked = null, dragging = false;
const thumbs = new Map();
const filmSize = () => ({ width: Number($('film').value) * 10, length: Number($('length').value) * 10, gap: Number($('gap').value) });

function forgetThumb(key) {
  URL.revokeObjectURL(thumbs.get(key));
  thumbs.delete(key);
}

function drawSheets() {
  const mine = ++sheetVersion;
  clearTimeout(sheetTimer);
  if (!designs.length) { manual = picked = plan = null; showBoards(); $('summary').replaceChildren(); return; }
  sheetTimer = setTimeout(async () => {
    try {
      const asked = layout();
      const result = await quote();
      for (const { key } of designs) {
        if (thumbs.has(key)) continue;
        thumbs.set(key, URL.createObjectURL(new Blob([await call('thumb', [key])], { type: 'image/png' })));
      }
      if (mine !== sheetVersion) return;
      if (dragging) return drawSheets();  // the board is in the user's hand: apply it after the drop
      plan = result;
      planFor = asked;
      showBoards();
    } catch (error) {
      if (mine !== sheetVersion) return;
      plan = null;
      showBoards();
      $('summary').replaceChildren(Object.assign(document.createElement('p'), { className: 'warn', textContent: error.message }));
    }
  }, 350);
}

function showBoards() {
  if (dragging) return;  // the drop draws again
  const focused = document.activeElement?.classList.contains('piece');
  $('arrange').hidden = !plan;
  $('pages').replaceChildren(...(plan ? plan.pages.map(board) : []));
  $('turn').disabled = !picked || !plan?.pages[picked.page]?.pieces[picked.index];
  $('auto').disabled = !manual;
  if (focused) $('pages').querySelector('.piece.picked')?.focus({ preventScroll: true });
}

function position(element, piece, film, shown) {
  Object.assign(element.style, { left: 100 * piece.x / film.width + '%', top: 100 * piece.y / shown + '%',
    width: 100 * piece.w / film.width + '%', height: 100 * piece.h / shown + '%' });
}

function board(page, number) {
  const film = filmSize(), shown = shownLength(page.pieces, film), mirrored = $('mirror').checked;
  const area = Object.assign(document.createElement('div'), { className: mirrored ? 'board mirrored' : 'board' });
  area.style.aspectRatio = `${film.width} / ${shown}`;
  const end = Object.assign(document.createElement('i'), { className: 'cut-line' });
  end.style.top = 100 * page.length_cm * 10 / shown + '%';
  area.append(end, ...page.pieces.map((piece, index) => {
    const design = designs.find(entry => entry.key === piece.key);
    const element = Object.assign(document.createElement('button'), { type: 'button', className: 'piece' });
    element.classList.toggle('picked', picked?.page === number && picked.index === index);
    element.classList.toggle('crowded', page.crowded.includes(index));
    element.setAttribute('aria-label', `${design?.name}, hoja ${number + 1}. Arrastra o usa las flechas para mover, R para girar.`);
    element.dataset.at = `${number}-${index}`;
    const picture = Object.assign(document.createElement('img'), { src: thumbs.get(piece.key), alt: '', draggable: false });
    if (piece.turned) Object.assign(picture.style, { width: 100 * piece.h / piece.w + '%',
      height: 100 * piece.w / piece.h + '%', transform: 'translate(-50%, -50%) rotate(-90deg)' });
    element.append(picture);
    position(element, piece, film, shown);

    element.onpointerdown = down => {
      down.preventDefault();
      element.setPointerCapture(down.pointerId);
      element.focus({ preventScroll: true });
      pick(number, index);
      const scale = area.clientWidth / film.width, side = mirrored ? -1 : 1, from = { x: piece.x, y: piece.y };
      let moved = false;
      dragging = true;
      element.onpointermove = event => {
        const dx = event.clientX - down.clientX, dy = event.clientY - down.clientY;
        if (!moved && Math.hypot(dx, dy) < 4) return;
        moved = true;
        Object.assign(piece, move(page.pieces, index, from.x + side * dx / scale, from.y + dy / scale, film));
        position(element, piece, film, shown);
      };
      element.onpointerup = element.onpointercancel = () => {
        element.onpointermove = element.onpointerup = element.onpointercancel = null;
        dragging = false;
        moved ? arrange() : showBoards();
      };
    };
    element.onfocus = () => pick(number, index);
    element.onkeydown = event => {
      const step = event.shiftKey ? 10 : 1;
      const way = { ArrowLeft: [mirrored ? step : -step, 0], ArrowRight: [mirrored ? -step : step, 0],
        ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key];
      if (event.key.toLowerCase() === 'r' && !event.ctrlKey && !event.metaKey) return turnPicked();
      if (!way) return;
      event.preventDefault();
      Object.assign(piece, move(page.pieces, index, piece.x + way[0], piece.y + way[1], film, 0));
      arrange();
    };
    return element;
  }));
  const figure = document.createElement('figure');
  figure.append(area, Object.assign(document.createElement('figcaption'), { textContent:
    `Hoja ${number + 1}: ${$('film').value} × ${page.length_cm.toFixed(1)} cm · ${Math.round(page.used)}% aprovechado` }));
  return figure;
}

function pick(page, index) {
  picked = { page, index };
  for (const element of $('pages').querySelectorAll('.piece'))
    element.classList.toggle('picked', element.dataset.at === `${page}-${index}`);
  $('turn').disabled = false;
}

// What is on screen becomes the arrangement to print.
function arrange() {
  if (planFor !== layout()) return drawSheets();  // the board predates the last change
  manual = plan.pages.map(page => page.pieces.map(({ key, x, y, turned }) => ({ key, x, y, turned })));
  manualFor = layout();
  keepSheet();
  showBoards();
  drawSheets();
}

function turnPicked() {
  const pieces = plan?.pages[picked?.page]?.pieces, piece = pieces?.[picked.index];
  if (!piece) return;
  const turned = turn(piece, filmSize());
  if (!turned) return status('Así no cabe en el film: hazlo más angosto o sube el largo de la hoja.', 'error');
  pieces[picked.index] = turned;
  arrange();
}
$('turn').onclick = turnPicked;
$('auto').onclick = () => { manual = picked = null; keepSheet(); drawSheets(); };

for (const id of SHEET_FIELDS) $(id).onchange = () => {
  const input = $(id);
  if (input.type === 'number' && input.value !== '') {
    if (input.max && Number(input.value) > Number(input.max)) input.value = input.max;
    if (input.min && Number(input.value) < Number(input.min)) input.value = input.min;
  }
  keepSheet(); drawSheets();
};

$('sheet-clear').onclick = () => {
  if (!confirm('¿Quitar todos los diseños de la hoja?')) return;
  const gone = designs.splice(0);
  gone.forEach(design => forgetThumb(design.key));
  drawList(); buttons(); drawSheets();
  for (const design of gone) keep('diseno:' + design.key, null);
  run('Vaciando la hoja…', async () => { for (const design of gone) await call('remove_design', [design.key]); });
};

$('sheets').onclick = () => run('Armando las hojas a 300 DPI… puede tardar.', async () => {
  const { sheets, pages } = await quote();
  const bad = pages.findIndex(page => page.crowded.length);
  if (bad >= 0) throw new Error(`Hay estampas montadas en la hoja ${bad + 1} (en rojo). Sepáralas antes de descargar.`);
  for (let i = 0; i < sheets; i++) {
    download(await call('sheet_png', [...sheetArgs(), i, $('mirror').checked, manual]), `hoja_${i + 1}.png`);
  }
});

// --- Collapsible steps: opening one closes the others, except the pinned ones. ---
const steps = new Map();
let pinned = new Set();
try { pinned = new Set(JSON.parse(read('fijados') || '[]')); } catch {}

for (const card of document.querySelectorAll('.step')) {
  const id = card.dataset.step, title = card.querySelector('h2');
  const body = Object.assign(document.createElement('div'), { className: 'step-body', id: 'step-' + id });
  body.append(...[...card.childNodes].filter(node => node !== title));
  const toggle = Object.assign(document.createElement('button'), { type: 'button', className: 'step-toggle' });
  const summary = Object.assign(document.createElement('span'), { className: 'step-value' });
  toggle.setAttribute('aria-controls', body.id);
  toggle.append(...title.childNodes, summary);
  title.append(toggle);
  const pin = Object.assign(document.createElement('button'), { type: 'button', className: 'pin' });
  pin.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3h8l-1 6 3 4H6l3-4zM12 13v8"/></svg>';
  const head = Object.assign(document.createElement('div'), { className: 'step-head' });
  head.append(title, pin);
  card.append(head, body);
  steps.set(id, { card, body, toggle, summary, pin });
  toggle.onclick = () => {
    if (!body.hidden) return setOpen(id, false);
    openStep(id);
    showStep(card);
  };
  pin.onclick = () => {
    pinned.has(id) ? pinned.delete(id) : pinned.add(id);
    write('fijados', JSON.stringify([...pinned]));
    drawPin(id);
    if (pinned.has(id)) setOpen(id, true);
  };
  drawPin(id);
  setOpen(id, id === '1' || pinned.has(id));
}

function drawPin(id) {
  const { pin } = steps.get(id), on = pinned.has(id);
  pin.setAttribute('aria-pressed', String(on));
  pin.title = on ? 'Fijado abierto: toca para soltarlo' : 'Fijar abierto';
  pin.setAttribute('aria-label', pin.title);
}

function setOpen(id, open) {
  const step = steps.get(id);
  step.body.hidden = !open;
  step.card.classList.toggle('open', open);
  step.toggle.setAttribute('aria-expanded', String(open));
}

function openStep(id) {
  for (const other of steps.keys()) if (other !== id && !pinned.has(other)) setOpen(other, false);
  setOpen(id, true);
}

// On a phone the preview stays on top: bring the step that was opened to just below it.
function showStep(card) {
  if (!matchMedia('(max-width: 940px)').matches) return;
  const under = $('preview').hidden || $('stage').hidden ? 0 : $('stage').getBoundingClientRect().height;
  const { top } = card.getBoundingClientRect();
  if (top < under || top > innerHeight * .6) card.scrollIntoView({ block: 'start' });
}

function summaries() {
  if (!steps.size) return;
  const text = (id, value) => steps.get(id).summary.textContent = value;
  const modified = active && JSON.stringify(snapshot()) !== active.snapshot;
  const preset = active && findPreset(active.id);
  text('1', art ? art.name : 'Sin arte');
  text('p', preset ? preset.name + (modified ? ' (modificado)' : '') : 'Ninguno');
  text('2', cutPercent ? `Quitado ${cutPercent.toFixed(0)}%` : 'Sin recorte');
  $('clean-box').hidden = !cutPercent;
  text('3', $('fabric').value);
  text('4', style);
  text('5', [spec?.finishes.find(entry => entry[0] === finish)[1],
             wearKind !== 'none' && spec?.wears.find(entry => entry[0] === wearKind)[1]].filter(Boolean).join(' + '));
  text('6', options().width_cm + ' cm');
}

// --- Presets ---
function snapshot() {
  return {
    fabric: $('fabric').value, color: $('color').value, style, edge_only: $('edge').checked,
    choke_px: Number($('choke').value), edge_style: finish, edge_amount: Number($('amount').value) || 2,
    edge_depth: Number($('depth').value), edge_drop: Number($('drop').value),
    wear_kind: wearKind, wear_amount: Number($('wear-amount').value),
    wear_size: Number($('wear-size').value), wear_seed: wearSeed,
    wear_texture: textureName, wear_invert: $('wear-invert').checked,
    ...colorOptions(),
    contour_mm: Number($('contour_mm').value), contour_color: $('contour_color').value,
    advanced: { ...advanced },
  };
}

const COLORS = ['color_brightness', 'color_contrast', 'color_saturation'];
const colorOptions = () => Object.fromEntries([['color_auto', $('color_auto').checked],
  ['color_mode', $('color_mode').value], ['ink_count', Number($('ink_count').value)],
  ['duo_dark', $('duo_dark').value], ['duo_light', $('duo_light').value],
  ...COLORS.map(key => [key, Number($(key).value)])]);
const showColors = () => COLORS.forEach(key => {
  const value = Number($(key).value);
  $(key + '-value').textContent = value > 0 ? '+' + value : String(value);
});
// A preset without color changes means the original colors.
function setColors(set) {
  $('color_auto').checked = !!set.color_auto;
  for (const key of COLORS) $(key).value = set[key] ?? 0;
  showColors();
  $('color_mode').value = set.color_mode ?? 'normal';
  $('ink_count').value = set.ink_count ?? 4;
  $('duo_dark').value = set.duo_dark ?? '#1b1b3a';
  $('duo_light').value = set.duo_light ?? '#f2e6c9';
  forgetInks();
  showMode();
  drawInks();
}

// --- Few inks and two colors ---
function showMode() {
  $('inks-box').hidden = $('color_mode').value !== 'inks';
  $('duo-box').hidden = $('color_mode').value !== 'duo';
}
// A swapped color belongs to one art and one number of inks.
function forgetInks() {
  inkSwaps = [];
  $('ink-list').replaceChildren();
}
function drawInks() {
  clearTimeout(inkTimer);
  if (!art || $('color_mode').value !== 'inks') return;
  inkTimer = setTimeout(() => run('Leyendo los colores del arte…', async () => {
    if (!art) return;
    const list = await call('ink_palette', [options()]);
    $('ink-list').replaceChildren(...list.map((own, index) => {
      const input = Object.assign(document.createElement('input'),
        { type: 'color', value: inkSwaps[index] || own, title: 'Tinta ' + (index + 1) });
      input.setAttribute('aria-label', 'Tinta ' + (index + 1));
      input.onchange = () => {
        inkSwaps = Array.from({ length: list.length }, (_, i) => inkSwaps[i] || '');
        inkSwaps[index] = input.value;
        preview();
      };
      return input;
    }));
  }), 400);
}
$('color_mode').onchange = () => { showMode(); drawInks(); preview(); };
$('ink_count').onchange = () => { forgetInks(); drawInks(); preview(); };
$('ink-reset').onclick = () => { forgetInks(); drawInks(); preview(); };
for (const id of ['duo_dark', 'duo_light']) $(id).onchange = () => preview();

$('edge-shape').onchange = async () => {
  const file = $('edge-shape').files[0];
  $('edge-shape').value = '';
  if (!file) return;
  await run('Cargando tu forma…', async () => {
    await call('set_edge_shape', [], await file.arrayBuffer());
    keep('borde', { name: file.name, file });
    $('shape-name').textContent = `Usando "${file.name}". Queda guardada con tu trabajo.`;
  });
  preview(); drawFinishSamples();
};
for (const key of COLORS) { $(key).oninput = showColors; $(key).onchange = () => preview(); }
$('color_auto').onchange = () => preview();
$('color-reset').onclick = () => { setColors({}); preview(); };

const showContour = () => {
  const mm = Number($('contour_mm').value);
  $('contour-value').textContent = mm ? mm + ' mm' : 'Sin contorno';
};
// A preset without an outline means no outline.
function setContour(set) {
  $('contour_mm').value = set.contour_mm ?? 0;
  $('contour_color').value = set.contour_color ?? '#ffffff';
  showContour();
}
$('contour_mm').oninput = showContour;
$('contour_mm').onchange = () => preview();
$('contour_color').onchange = () => preview();

function setControls(set) {
  if (set.fabric) $('fabric').value = set.fabric;
  if (set.color) $('color').value = set.color;
  if (set.style && spec.styles[set.style]) style = set.style;
  if ('edge_only' in set) $('edge').checked = set.edge_only;
  if ('choke_px' in set) $('choke').value = set.choke_px;
  if (set.edge_style) finish = set.edge_style;
  if (set.edge_amount) $('amount').value = set.edge_amount;
  // Presets saved before these controls existed mean the normal size.
  if (set.edge_style) { $('depth').value = set.edge_depth ?? 100; $('drop').value = set.edge_drop ?? 100; }
  // A preset without wear means no wear.
  if (set.edge_style) { setWear(set); setColors(set); setContour(set); }
  if (set.advanced) advanced = { ...set.advanced };
  drawStyles(samples);
  drawFinishes();
}

function drawTextures() {
  const list = $('texture-list');
  list.replaceChildren(...textureNames.map(name => new Option(name, name)));
  if (!textureNames.length) list.append(new Option('Aún no hay ninguna', ''));
  list.value = textureName;
  $('texture-save').disabled = $('texture-remove').disabled = !textureName;
}

// Hands a saved picture to the engine.
async function useTexture(name) {
  const found = name && await textures.get(name);
  await run('Cargando tu textura…', async () => {
    if (found) await call('set_texture', [], await found.blob.arrayBuffer());
    else await call('clear_texture');
    textureName = found ? name : '';
  });
  drawTextures();
  $('texture-warn').hidden = !name || !!found;
  $('texture-warn').textContent = `Este preajuste usa la textura "${name}", que no está en este equipo. Súbela para verlo.`;
  preview();
  drawWearSamples();
}

async function loadTextureList() {
  textureNames = await textures.names().catch(() => []);
  drawTextures();
}

$('texture').onchange = async () => {
  const file = $('texture').files[0];
  $('texture').value = '';
  if (!file) return;
  const name = file.name.slice(0, 80);
  // Check the engine can read it before keeping it.
  let readable = false;
  await run('Abriendo tu textura…', async () => {
    await call('set_texture', [], await file.arrayBuffer());
    readable = true;
  });
  if (!readable) return;
  try {
    await textures.save(name, file);
    await loadTextureList();
  } catch {
    status('La textura se usa ahora, pero este navegador no dejó guardarla.', true);
    if (!textureNames.includes(name)) textureNames.push(name);
  }
  textureName = name;
  wearKind = 'own';
  $('texture-warn').hidden = true;
  drawTextures(); drawWears(); preview(); drawWearSamples();
};
$('texture-list').onchange = () => useTexture($('texture-list').value);
$('wear-invert').onchange = preview;
$('texture-save').onclick = async () => {
  const found = await textures.get(textureName);
  if (found) download(await found.blob.arrayBuffer(), textureName, found.blob.type || 'image/png');
};
$('texture-remove').onclick = async () => {
  if (!confirm(`¿Borrar la textura "${textureName}" de este equipo?`)) return;
  await textures.remove(textureName);
  await loadTextureList();
  await useTexture(textureNames[0] || '');
};

function setWear(set) {
  wearKind = set.wear_kind ?? 'none';
  $('wear-invert').checked = !!set.wear_invert;
  if (set.wear_texture && set.wear_texture !== textureName) useTexture(set.wear_texture);
  $('wear-amount').value = set.wear_amount ?? 2;
  $('wear-size').value = set.wear_size ?? 100;
  wearSeed = set.wear_seed ?? 1;
  drawWears();
}

function findPreset(id) {
  if (!id || !spec) return null;
  const [kind, key] = [id.slice(0, id.indexOf(':')), id.slice(id.indexOf(':') + 1)];
  const found = kind === 'fabrica' ? spec.factory.find(p => p.id === key) : mine.find(p => p.name === key);
  return found ? { id, name: found.name, set: found.set } : null;
}

const usable = list => call('usable', [list.map(preset => preset.set.advanced ?? null)]);

function apply(id, set) {
  setControls(set);
  active = { id, snapshot: JSON.stringify(snapshot()) };
}

function refresh() {
  drawPresets();
  preview();
  drawSamples();
  drawFinishSamples(); drawWearSamples();
}

$('factory').onclick = $('mine').onclick = async event => {
  const button = event.target.closest('button[data-id]');
  if (!button || !spec) return;
  const id = button.dataset.id;
  if (button.dataset.act === 'star') {
    write('predeterminado', read('predeterminado') === id ? '' : id);
    return drawPresets();
  }
  if (button.dataset.act === 'delete') {
    const name = findPreset(id).name;
    if (!confirm(`¿Borrar el preajuste "${name}"?`)) return;
    mine = mine.filter(p => p.name !== name);
    write('preajustes', JSON.stringify(mine));
    if (active?.id === id) active = null;
    drawPresets();
    return summaries();
  }
  const before = snapshot();
  await run('Aplicando el preajuste…', async () => {
    setControls(findPreset(id).set);
    try { await call('values', [options()]); }
    catch (error) { setControls(before); throw new Error('Ese preajuste tiene un valor que no sirve.'); }
    active = { id, snapshot: JSON.stringify(snapshot()) };
  });
  refresh();
};

function presetRow(id, name, help, removable) {
  const row = document.createElement('div');
  row.className = 'preset';
  const make = (act, label, text) => {
    const button = Object.assign(document.createElement('button'), { type: 'button', title: label });
    Object.assign(button.dataset, { id, act });
    button.setAttribute('aria-label', label);
    button.textContent = text;
    return button;
  };
  const main = make('apply', 'Aplicar ' + name, name);
  main.className = 'apply';
  main.setAttribute('aria-pressed', String(active?.id === id));
  if (help) main.append(Object.assign(document.createElement('small'), { textContent: help }));
  const chosen = read('predeterminado') === id;
  const star = make('star', chosen ? 'Ya no cargar al abrir' : 'Cargar al abrir: ' + name, chosen ? '★' : '☆');
  star.setAttribute('aria-pressed', String(chosen));
  row.append(main, star);
  if (removable) row.append(make('delete', 'Borrar ' + name, '✕'));
  return row;
}

function drawPresets() {
  $('factory').replaceChildren(...spec.factory.flatMap((p, i) => {
    const row = presetRow('fabrica:' + p.id, p.name, p.help, false);
    return p.group === spec.factory[i - 1]?.group ? [row]
      : [Object.assign(document.createElement('h3'), { textContent: p.group }), row];
  }));
  $('mine').replaceChildren(...mine.map(p => presetRow('mio:' + p.name, p.name, '', true)));
  if (!mine.length) $('mine').append(Object.assign(document.createElement('p'),
    { className: 'hint', textContent: 'Todavía no has guardado ninguno.' }));
  summaries();
}

function saveMine(list, message) {
  mine = clean(list);
  if (!write('preajustes', JSON.stringify(mine))) status('Este navegador no deja guardar. Usa Exportar.', 'error');
  else status(message);
}

$('preset-save').onclick = () => {
  const name = $('preset-name').value.trim();
  if (!spec) return;
  if (!name) { $('preset-name').focus(); return status('Ponle un nombre al preajuste.', 'error'); }
  if (mine.some(p => p.name === name) && !confirm(`Ya existe "${name}". ¿Reemplazarlo?`)) return;
  const set = snapshot();
  delete set.advanced.custom_mask_path;
  saveMine([...mine, { name, set }], `Guardado "${name}".`);
  active = { id: 'mio:' + name, snapshot: JSON.stringify(snapshot()) };
  $('preset-name').value = '';
  drawPresets();
};
$('preset-export').onclick = () => {
  if (!mine.length) return status('Primero guarda al menos un preajuste.', 'error');
  download(toFile(mine), 'mis_preajustes_gedox.json', 'application/json');
};
$('preset-import').onchange = async () => {
  const file = $('preset-import').files[0];
  $('preset-import').value = '';
  if (!file || !spec) return;
  try {
    const all = fromFile(await file.text());
    const ok = await usable(all);
    const list = all.filter((_, i) => ok[i]), bad = all.filter((_, i) => !ok[i]).map(p => `"${p.name}"`);
    if (!list.length) throw new Error('Los preajustes de ese archivo están dañados. No se importó ninguno.');
    saveMine([...mine, ...list], `Se importaron ${list.length} preajuste(s).`
      + (bad.length ? ` No se importó ${bad.join(', ')}: está dañado.` : ''));
    drawPresets();
  } catch (error) { status(error.message, 'error'); }
};

// --- Start over ---
$('restore-all').onclick = async () => {
  if (!spec) return;
  let first = findPreset(read('predeterminado'));
  if (first && !(await usable([first]))[0]) first = null;
  advanced = {};
  setControls(initial);
  if (first) apply(first.id, first.set); else active = null;
  refresh();
};
$('remove-art').onclick = () => {
  if (cutPercent && !confirm('Se perderá el recorte que hiciste. ¿Quitar el arte?')) return;
  closeReview();
  leaveEditor();
  editor.unload();
  version++;
  clearTimeout(timer); clearTimeout(thumbTimer); clearTimeout(finishTimer); clearTimeout(wearTimer);
  art = null; cutPercent = 0;
  $('mockup').hidden = $('mockup-note').hidden = true;
  $('stage').hidden = false;
  artSaved = null; keep('arte', null); past.clear();
  for (const url of [previewUrl, originalUrl, ...Object.values(samples), ...Object.values(finishImages), ...Object.values(wearImages)]) if (url) URL.revokeObjectURL(url);
  previewUrl = originalUrl = null; samples = {}; finishImages = {}; wearImages = {};
  $('preview').removeAttribute('src'); $('preview').hidden = true;
  $('stage').querySelector('.empty').hidden = false;
  $('art').value = '';
  $('file-info').textContent = 'PNG o JPG. La imagen no sale de tu equipo.';
  $('quality').textContent = ''; $('quality').className = '';
  $('cut-info').textContent = ''; $('holes').hidden = true; $('head-info').textContent = 'Sin arte';
  $('compare').checked = false; $('done-box').hidden = true; $('remove-art').hidden = true;
  forgetInks();
  drawStyles(); drawFinishes(); buttons(); openStep('1'); summaries();
  status('Arte quitado. Abre otro cuando quieras.');
};

// --- Keeping the work between sessions ---
let saveFailed = false;
function keep(name, value) {
  return (value === null ? project.drop(name) : project.put(name, value)).catch(() => {
    if (!saveFailed) status('No se pudo guardar tu trabajo en este equipo: al cerrar se perderá.', 'error');
    saveFailed = true;
  });
}
const keepArt = () => { if (artSaved && !restoring) keep('arte', artSaved); };
function keepSheet() {
  if (restoring) return;
  const fields = Object.fromEntries(SHEET_FIELDS.map(id => [id, $(id).type === 'checkbox' ? $(id).checked : $(id).value]));
  keep('hoja', { designs: designs.map(design => ({ ...design })), fields, nextId,
    hand: manual && { pages: manual, for: manualFor } });
}

// The choices for this art: what undo steps through, and what is there next time.
const choices = () => ({ set: snapshot(), width: $('width').value, inks: [...inkSwaps],
  zones: zones.map(({ shape, size }) => ({ shape, size })) });
function remember() {
  if (restoring || !spec) return;
  clearTimeout(historyTimer);
  historyTimer = setTimeout(() => {
    const now = choices();
    // Stepping back must not count as a new change, or there would be nothing to redo.
    if (art && JSON.stringify(now) !== stepped) { stepped = ''; past.record(now); }
    keep('ajustes', now);
    buttons();
  }, 250);
}
function choose(state) {
  setControls(state.set);
  $('width').value = state.width;
  inkSwaps = [...state.inks];
  state.zones.forEach((zone, i) => { if (zones[i]) Object.assign(zones[i], zone); });
  drawZones();
  $('color-row').hidden = $('fabric').value !== 'Camiseta de color';
  drawInks();
}
function step(state) {
  if (!state) return;
  clearTimeout(historyTimer);
  choose(state);
  stepped = JSON.stringify(choices());
  keep('ajustes', state);
  preview(); drawSamples(); drawFinishSamples(); drawWearSamples(); buttons(); summaries();
}
$('undo').onclick = () => step(past.undo());
$('redo').onclick = () => step(past.redo());
addEventListener('keydown', event => {
  if (!(event.ctrlKey || event.metaKey) || editing || event.target.matches('input[type=text], input[type=number], textarea')) return;
  const key = event.key.toLowerCase();
  if (key === 'z' && !event.shiftKey) { event.preventDefault(); if (!$('undo').disabled) $('undo').click(); }
  else if (key === 'y' || (key === 'z' && event.shiftKey)) { event.preventDefault(); if (!$('redo').disabled) $('redo').click(); }
});

async function restoreWork() {
  const [saved, set, sheetSaved, shape, edge] = await Promise.all(
    ['arte', 'ajustes', 'hoja', 'forma', 'borde'].map(name => project.get(name))).catch(() => []);
  try {
    if (shape) await call('set_mask', [], await shape.arrayBuffer());
    if (edge) { await call('set_edge_shape', [], await edge.file.arrayBuffer()); $('shape-name').textContent = `Usando "${edge.name}".`; }
    if (sheetSaved) {
      for (const [id, value] of Object.entries(sheetSaved.fields)) $(id)[$(id).type === 'checkbox' ? 'checked' : 'value'] = value;
      nextId = Math.max(nextId, sheetSaved.nextId);
      for (const design of sheetSaved.designs) {
        const blob = await project.get('diseno:' + design.key);
        if (!blob) continue;
        await call('add_design', [design.key], await blob.arrayBuffer());
        designs.push(design);
      }
      if (sheetSaved.hand) { manual = sheetSaved.hand.pages; manualFor = sheetSaved.hand.for; }
      drawList(); drawSheets();
    }
    if (saved) {
      await openArt(saved.file);
      if (art) {
        artSaved = saved;
        if (saved.cut) {
          editor.load(await call('editor_pixels'));
          editor.restore(saved.cut.mask);
          await call('set_cut', [saved.cut.width, saved.cut.height], saved.cut.mask.slice().buffer);
          cutPercent = saved.cut.percent;
          $('holes').hidden = !editor.countHoles();
          $('cut-info').textContent = `Recorte recuperado: se quitó el ${cutPercent.toFixed(0)}% de la imagen.`;
        }
        for (const zone of saved.zones) {
          await call('add_zone', [zone.width, zone.height], zone.mask.slice().buffer);
          zones.push({ shape: 'line', size: 'medio', picture: zone.picture });
        }
      }
    }
    // Without a saved art the default preset rules, not the last choices.
    if (art && set) { try { choose(set); } catch { /* a saved choice that no longer exists */ } }
  } finally { restoring = false; }
  if (art) { preview(); drawSamples(); drawFinishSamples(); drawWearSamples(); summaries(); }
  return Boolean(art || designs.length);
}

// --- On a shirt, sizes per product, and dropping files ---
const named = (kind, extension) => fileName(art.name, options().width_cm, $('fabric').value, kind, extension);

let mockupTurn = 0;
function drawMockup() {
  const on = $('on-shirt').checked && !!art && !!previewUrl && !editing;
  $('mockup').hidden = $('mockup-note').hidden = !on;
  $('stage').hidden = on;
  $('shirt-size-box').hidden = !$('on-shirt').checked;
  if (!on) return;
  const image = new Image(), turn = ++mockupTurn;
  image.onload = () => {
    if (turn !== mockupTurn) return;
    const size = $('shirt-size').value, width = options().width_cm;
    const color = garment().startsWith('#') || garment().startsWith('rgb') ? garment() : '#d9d9d6';
    const box = drawShirt($('mockup'), image, { color, widthCm: width, chestCm: SHIRTS[size] });
    $('mockup-note').textContent = box.overflows ? `Con ${width} cm de ancho, el diseño se sale de una talla ${size}.`
      : `Talla ${size} (${SHIRTS[size]} cm de pecho), estampado de ${width} cm de ancho. Es una guía, no una foto.`;
  };
  image.src = previewUrl;
}

$('products').replaceChildren(...PRODUCTS.map(({ name, cm }) => {
  const button = Object.assign(document.createElement('button'), { type: 'button', textContent: `${name} ${cm}` , title: `${cm} cm de ancho` });
  button.onclick = () => { $('width').value = cm; $('width').dispatchEvent(new Event('change')); };
  return button;
}));

// Dropping a picture anywhere opens it; on the sheet tab it is added to the sheet.
const dragsFiles = event => event.dataTransfer?.types.includes('Files');
addEventListener('dragover', event => { if (dragsFiles(event)) event.preventDefault(); });
addEventListener('drop', event => {
  if (!dragsFiles(event)) return;
  event.preventDefault();
  const files = [...event.dataTransfer.files].filter(file => file.type.startsWith('image/'));
  const onSheet = document.querySelector('[data-go="hoja"]').matches('[aria-pressed="true"], [aria-selected="true"], [aria-current]');
  if ($('art').disabled || busy) return status('Espera a que termine y suelta el archivo otra vez.');
  if (!files.length) return status('Ese archivo no es una imagen. Suelta un PNG o JPG.', 'error');
  if (onSheet) return addDesigns(files);
  if (cutPercent && !confirm('Se perderá el recorte del arte abierto. ¿Abrir el nuevo?')) return;
  openArt(files[0]);
});
