// The cut-out editor: draws the art on a canvas and turns pointer input into flags (see cut.js).
import { SEL, CUT, KEEP, wand, polygon, select, apply, deselect, brush, cutMask, History, background, holes } from './cut.js';
import { clamp, zoomAt } from './zoom.js';

const $ = id => document.getElementById(id);
const HELP = {
  wand: 'Toca un color: marca en rosado lo parecido que está pegado. Luego Quitar o Conservar.',
  lasso: 'Rodea una zona con el dedo o el mouse: queda marcada completa, sin importar el color.',
  erase: 'Pinta para borrar directamente.',
  restore: 'Pinta para recuperar lo que se quitó.',
  move: 'Arrastra para moverte por la imagen ampliada.',
};

export function createEditor() {
  const canvas = $('editor'), context = canvas.getContext('2d');
  const history = new History(20);
  let art = null, width = 0, height = 0, flags = null, image = null;
  let tool = 'wand', add = true, zoom = 1, drag = null, frame = 0, dirty = false, warned = false;

  const minus = document.querySelector('[data-add="0"]');
  const marked = () => flags.some(f => f & SEL);
  function setAdd(value) {
    add = value;
    for (const button of document.querySelectorAll('[data-add]')) button.setAttribute('aria-pressed', String((button.dataset.add === '1') === value));
  }

  function paint() {
    frame = 0;
    const out = image.data, showCut = $('show-cut').checked;
    for (let p = 0, i = 0; p < flags.length; p++, i += 4) {
      const f = flags[p];
      let r = art[i], g = art[i + 1], b = art[i + 2], a = art[i + 3];
      if (f & CUT) {
        if (showCut) { r = 255; g = 60; b = 60; a = a >> 1; } else a = 0;
      }
      if (f & SEL) { r = (r + 3 * 255) >> 2; g = g >> 2; b = (b + 3 * 200) >> 2; a = 255; }
      else if (f & KEEP) { r = (3 * r + 40) >> 2; g = (3 * g + 140) >> 2; b = (3 * b + 255) >> 2; }
      out[i] = r; out[i + 1] = g; out[i + 2] = b; out[i + 3] = a;
    }
    context.putImageData(image, 0, 0);
    // Unmarking only makes sense with something marked; otherwise the wand would seem broken.
    minus.disabled = !marked();
    if (minus.disabled && !add) setAdd(true);
    if (drag?.points) {
      context.beginPath();
      drag.points.forEach(([x, y], n) => (n ? context.lineTo(x, y) : context.moveTo(x, y)));
      context.lineWidth = Math.max(2, width / canvas.clientWidth * 2);
      context.strokeStyle = '#1e90ff';
      context.stroke();
    }
  }
  const redraw = () => { frame ||= requestAnimationFrame(paint); };

  function fit() {
    const stage = $('stage');
    const scale = Math.min(stage.clientWidth / width, stage.clientHeight / height) * zoom;
    canvas.style.width = width * scale + 'px';
    canvas.style.height = height * scale + 'px';
    $('zoom-value').textContent = Math.round(zoom * 100) + '%';
  }

  const point = event => {
    const box = canvas.getBoundingClientRect();
    return [(event.clientX - box.left) * width / box.width, (event.clientY - box.top) * height / box.height];
  };
  const radius = () => Number($('size').value) * width / 800;
  const remember = () => { history.push(flags); dirty = true; warned = false; };

  canvas.addEventListener('pointerdown', event => {
    if (event.button > 0) return;
    const [x, y] = point(event);
    if (tool === 'move') {
      if (event.pointerType === 'mouse') drag = { pan: [event.clientX, event.clientY] };
    } else if (tool === 'wand') {
      const px = Math.min(width - 1, Math.max(0, Math.floor(x))), py = Math.min(height - 1, Math.max(0, Math.floor(y)));
      remember();
      select(flags, wand(art, width, height, px, py, Number($('tolerance').value)), add);
      redraw();
      return;
    } else if (tool === 'lasso') {
      drag = { points: [[x, y]] };
    } else {
      remember();
      drag = { last: [x, y] };
      brush(flags, width, height, [x, y], [x, y], radius(), tool === 'erase');
      redraw();
    }
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener('pointermove', event => {
    if (!drag) return;
    if (drag.pan) {
      $('stage').scrollBy(drag.pan[0] - event.clientX, drag.pan[1] - event.clientY);
      drag.pan = [event.clientX, event.clientY];
      return;
    }
    const at = point(event);
    if (drag.points) drag.points.push(at);
    else { brush(flags, width, height, drag.last, at, radius(), tool === 'erase'); drag.last = at; }
    redraw();
  });
  const finish = () => {
    if (drag?.points && drag.points.length > 2) {
      remember();
      select(flags, polygon(drag.points, width, height), add);
    }
    drag = null;
    if (flags) redraw();
  };
  canvas.addEventListener('pointerup', finish);
  canvas.addEventListener('pointercancel', () => { drag = null; if (flags) redraw(); });

  function choose(name) {
    tool = name;
    for (const button of document.querySelectorAll('[data-tool]')) {
      if (button.tagName === 'BUTTON') button.setAttribute('aria-pressed', String(button.dataset.tool === name));
    }
    $('tool-help').textContent = HELP[name];
    $('combine').hidden = !(name === 'wand' || name === 'lasso');
    $('tolerance-box').hidden = name !== 'wand';
    $('size-box').hidden = !(name === 'erase' || name === 'restore');
    canvas.classList.toggle('moving', name === 'move');
  }

  // Paper colour shut inside the drawing: only marked, because it may be an eye or a shine of the design.
  function markHoles() {
    const { found, count } = holes(art, width, height, flags);
    if (!count) { $('tool-help').textContent = 'No encontré huecos encerrados del color del fondo.'; return; }
    remember(); deselect(flags); select(flags, found, true); choose('wand'); setAdd(false); redraw();
    $('tool-help').textContent = 'Los huecos quedaron en rosado. Toca (− Desmarcar) lo que sea del dibujo, como ojos, dientes, brillos, letras o sombras, y luego "Quitar lo marcado".';
  }
  $('cut-holes').onclick = markHoles;
  for (const button of document.querySelectorAll('button[data-tool]')) button.onclick = () => choose(button.dataset.tool);
  for (const button of document.querySelectorAll('[data-add]')) button.onclick = () => setAdd(button.dataset.add === '1');
  const act = change => () => { remember(); change(); redraw(); };
  const onMarked = mode => () => {
    if (!marked()) { $('tool-help').textContent = 'No hay nada marcado. Toca primero la zona: se pone rosada.'; return; }
    remember(); apply(flags, mode); $('tool-help').textContent = HELP[tool]; redraw();
  };
  $('cut-remove').onclick = onMarked('remove');
  $('cut-keep').onclick = onMarked('keep');
  $('cut-deselect').onclick = act(() => deselect(flags));
  $('cut-reset').onclick = act(() => flags.fill(0));
  $('cut-undo').onclick = () => { if (history.undo(flags)) { dirty = true; redraw(); } };
  const closer = factor => { zoom = clamp(zoom * factor, 1, 8); fit(); };
  $('zoom-in').onclick = () => closer(1.5);
  $('zoom-out').onclick = () => closer(1 / 1.5);
  $('show-cut').onchange = redraw;
  addEventListener('resize', () => { if (!canvas.hidden) fit(); });
  choose('wand');

  return {
    get loaded() { return Boolean(art); },
    markHoles,
    /** Alt + wheel: closer or farther, without moving what is under the mouse. */
    wheelZoom(factor, x, y) { zoomAt($('stage'), canvas, x, y, () => closer(factor)); },
    countHoles: () => holes(art, width, height, flags).count,
    /** pixels: {width, height, data} of the untouched art. */
    load(pixels) {
      ({ width, height } = pixels);
      art = pixels.data;
      flags = new Uint8Array(width * height);
      canvas.width = width; canvas.height = height;
      image = context.createImageData(width, height);
      history.clear(); zoom = 1; dirty = false;
    },
    unload() { art = flags = image = null; },
    /** Brings back a cut saved before, over the same art. */
    restore(mask) {
      for (let i = 0; i < flags.length; i++) flags[i] = mask[i] ? CUT : 0;
      history.clear(); dirty = false;
    },
    show() { canvas.hidden = false; fit(); paint(); },
    hide() { canvas.hidden = true; },
    /** Removes the plain colour around the art. False when the art has none. */
    removeBackground() {
      const found = background(art, width, height, Number($('tolerance').value));
      if (!found) return false;
      remember();
      deselect(flags);
      select(flags, found, true);
      apply(flags, 'remove');
      redraw();
      return true;
    },
    /** The marked part as a mask, unmarking it. Null when nothing is marked. */
    takeMarked() {
      if (!marked()) { $('tool-help').textContent = 'No hay nada marcado. Toca primero la zona: se pone rosada.'; return null; }
      const mask = flags.map(f => (f & SEL ? 255 : 0));
      deselect(flags);
      redraw();
      return { width, height, mask };
    },
    /** False, once, when there is a marked zone that was neither removed nor kept. */
    canLeave() {
      if (!flags || warned || !marked()) return true;
      warned = true;
      $('tool-help').textContent = 'Tienes una zona marcada sin quitar. Toca "Quitar lo marcado", o "Terminar recorte" otra vez para dejarla.';
      return false;
    },
    /** The mask to apply, or null when nothing changed since the last call. */
    commit() {
      if (!dirty) return null;
      dirty = false;
      deselect(flags);
      return { width, height, mask: cutMask(flags), percent: flags.reduce((n, f) => n + (f & CUT ? 1 : 0), 0) / flags.length * 100 };
    },
  };
}
