// node --test tests/test_recorte.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SEL, CUT, KEEP, wand, polygon, select, apply, deselect, brush, cutMask, History, background } from '../web/cut.js';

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
