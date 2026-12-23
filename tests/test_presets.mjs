import test from 'node:test';
import assert from 'node:assert/strict';
import { clean, toFile, fromFile } from '../web/presets.js';

const good = { name: ' Mi negro ', set: { fabric: 'Camiseta negra', choke_px: 1, advanced: { lpi: 35 } } };

test('keeps valid values and drops the rest', () => {
  const [only] = clean([{ name: 'x', set: { fabric: 'Otra', choke_px: 9, edge_only: true, evil: 1 } }]);
  assert.deepEqual(only.set, { edge_only: true });
});
test('ignores junk and repeated names keep the last one', () => {
  const list = clean([null, { name: '' , set: {} }, good, { name: 'Mi negro', set: { choke_px: 2 } }]);
  assert.deepEqual(list, [{ name: 'Mi negro', set: { choke_px: 2 } }]);
});
test('a file written by the app reads back', () => {
  assert.deepEqual(fromFile(toFile(clean([good]))), clean([good]));
});
test('a foreign file is rejected with a plain message', () => {
  assert.throws(() => fromFile('{"a":1}'), /no trae preajustes/);
  assert.throws(() => fromFile('no es json'), /no trae preajustes/);
});
test('a preset with a JavaScript reserved key does not break the list', () => {
  const list = clean(JSON.parse('[{"name":"x","set":{"__proto__":1,"toString":2,"edge_only":true}}]'));
  assert.deepEqual(list, [{ name: 'x', set: { edge_only: true } }]);
});

test('keeps the wear over the whole art', () => {
  const set = { wear_kind: 'cracks', wear_amount: 3, wear_size: 150, wear_seed: 4 };
  assert.deepEqual(clean([{ name: 'a', set }])[0].set, set);
  assert.deepEqual(clean([{ name: 'b', set: { wear_kind: 'lava', wear_size: 9, edge_only: true } }])[0].set, { edge_only: true });
});

test('keeps which texture of yours a preset uses', () => {
  const set = { wear_kind: 'own', wear_texture: 'papel viejo.jpg', wear_invert: true };
  assert.deepEqual(clean([{ name: 'a', set }])[0].set, set);
});

test('keeps the color adjustments of a preset', () => {
  const set = { color_auto: true, color_brightness: -10, color_contrast: 20, color_saturation: 30 };
  assert.deepEqual(clean([{ name: 'a', set }])[0].set, set);
});

test('keeps the outline of a preset', () => {
  const set = { contour_mm: 3, contour_color: '#ffffff' };
  assert.deepEqual(clean([{ name: 'a', set }])[0].set, set);
});
