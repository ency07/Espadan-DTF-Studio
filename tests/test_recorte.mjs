// node --test tests/test_recorte.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SEL, CUT, KEEP, wand, polygon, select, apply, deselect, brush, cutMask, History, background, holes } from '../web/cut.js';

// 6x4: left half white, right half black, one white pixel isolated on the right
function art() {
  const w = 6, h = 4, rgba = new Uint8Array(w * h * 4).fill(255);
  for (let y = 0; y < h; y++) for (let x = 3; x < w; x++) rgba.set([0, 0, 0, 255], (y * w + x) * 4);
  rgba.set([255, 255, 255, 255], (1 * w + 5) * 4);
  return { rgba, w, h };
}
const count = (flags, bit) => flags.reduce((n, f) => n + (f & bit ? 1 : 0), 0);

test('la varita marca solo lo parecido que está pegado', () => {
  const { rgba, w, h } = art();
  const found = wand(rgba, w, h, 0, 0, 30);
  assert.equal(found.reduce((a, b) => a + b), 12);
  assert.equal(found[1 * w + 5], 0);
});
test('la mano alzada llena lo rodeado, sumando o restando', () => {
  const flags = new Uint8Array(36);
  select(flags, polygon([[0, 0], [6, 0], [6, 6], [0, 6]], 6, 6), true);
  assert.equal(count(flags, SEL), 36);
  select(flags, polygon([[0, 0], [3, 0], [3, 6], [0, 6]], 6, 6), false);
  assert.equal(count(flags, SEL), 18);
});
test('quitar respeta lo conservado y limpia la marca', () => {
  const flags = new Uint8Array(4);
  select(flags, [1, 1, 0, 0], true);
  apply(flags, 'keep');
  select(flags, [1, 1, 1, 0], true);
  apply(flags, 'remove');
  assert.deepEqual([...flags], [KEEP, KEEP, CUT, 0]);
  select(flags, [1, 0, 0, 0], true);
  deselect(flags);
  assert.equal(count(flags, SEL), 0);
});
test('el pincel borra y recupera en círculo, incluso sobre lo conservado', () => {
  const flags = new Uint8Array(100).fill(KEEP);
  brush(flags, 10, 10, [5, 5], [5, 5], 2, true);
  assert.equal(flags[5 * 10 + 5], CUT);
  assert.equal(flags[0], KEEP);
  brush(flags, 10, 10, [5, 5], [5, 5], 2, false);
  assert.equal(count(flags, CUT), 0);
});
test('máscara de salida y deshacer', () => {
  const flags = new Uint8Array(3), history = new History(2);
  history.push(flags);
  flags[0] = CUT;
  assert.deepEqual([...cutMask(flags)], [255, 0, 0]);
  assert.equal(history.undo(flags), true);
  assert.deepEqual([...flags], [0, 0, 0]);
  assert.equal(history.undo(flags), false);
});

// 9x9 yellow sheet, a black ring in the middle with yellow inside, and one black stroke touching the edge
function sheet() {
  const w = 9, h = 9, rgba = new Uint8Array(w * h * 4);
  for (let p = 0; p < w * h; p++) rgba.set([250, 180, 0, 255], p * 4);
  for (let y = 2; y <= 6; y++) for (let x = 2; x <= 6; x++) if (x === 2 || x === 6 || y === 2 || y === 6) rgba.set([0, 0, 0, 255], (y * w + x) * 4);
  for (let y = 0; y < 2; y++) rgba.set([0, 0, 0, 255], (y * w + 4) * 4);
  return { rgba, w, h };
}
test('un clic quita el fondo de un color sin entrar en las formas', () => {
  const { rgba, w, h } = sheet();
  const found = background(rgba, w, h, 40);
  assert.equal(found[0], 1);
  assert.equal(found[w * h - 1], 1);
  assert.equal(found[4 * w + 4], 0); // same colour, enclosed by the drawing
  assert.equal(found[0 * w + 4], 0); // drawing that reaches the edge
  assert.equal(found.reduce((a, b) => a + b), 81 - 25 - 2);
});
test('sin un fondo claro de un color no se quita nada', () => {
  const w = 8, h = 8, rgba = new Uint8Array(w * h * 4);
  for (let p = 0; p < w * h; p++) rgba.set([(p * 97) % 256, (p * 57) % 256, (p * 151) % 256, 255], p * 4);
  assert.equal(background(rgba, w, h, 40), null);
});
test('si el fondo ya es transparente no hay nada que quitar', () => {
  assert.equal(background(new Uint8Array(8 * 8 * 4), 8, 8, 40), null);
});

// White paper (removed), a black ring with a white inside, and a cream square with a white shine.
function ringAndShine() {
  const w = 40, h = 20, rgba = new Uint8Array(w * h * 4).fill(255), flags = new Uint8Array(w * h);
  const paint = (x0, y0, x1, y1, color) => {
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) rgba.set([...color, 255], (y * w + x) * 4);
  };
  paint(3, 3, 17, 17, [10, 10, 10]);
  paint(7, 7, 13, 13, [255, 255, 255]);
  paint(22, 3, 38, 17, [232, 214, 168]);
  paint(28, 8, 32, 12, [255, 255, 255]);
  const found = background(rgba, w, h, 30);
  for (let p = 0; p < flags.length; p++) if (found[p]) flags[p] = CUT;
  return { rgba, w, h, flags };
}

test('los huecos son el color del fondo encerrado por tinta oscura, no un brillo del dibujo', () => {
  const { rgba, w, h, flags } = ringAndShine();
  const { found, count: many } = holes(rgba, w, h, flags);
  assert.equal(many, 1);
  assert.equal(found.reduce((a, b) => a + b), 36);
  assert.equal(found[10 * w + 10], 1);
  assert.equal(found[10 * w + 30], 0);
});

test('un hueco con orilla suavizada también cuenta', () => {
  const { rgba, w, h, flags } = ringAndShine();
  for (let x = 7; x < 13; x++) for (const y of [7, 12]) rgba.set([150, 150, 150, 255], (y * w + x) * 4);
  assert.equal(holes(rgba, w, h, flags).count, 1);
});

test('sin nada quitado no hay huecos, y lo conservado no se toca', () => {
  const { rgba, w, h, flags } = ringAndShine();
  assert.equal(holes(rgba, w, h, new Uint8Array(w * h)).count, 0);
  for (let y = 7; y < 13; y++) for (let x = 7; x < 13; x++) flags[y * w + x] = KEEP;
  assert.equal(holes(rgba, w, h, flags).count, 0);
});
