import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileName } from '../web/names.js';
import { place, PRODUCTS, SHIRTS } from '../web/shirt.js';

test('the file name says design, width and shirt', () => {
  assert.equal(fileName('koi', 28, 'Camiseta negra', 'imprimir', 'png'), 'koi_28cm_negra_imprimir.png');
  assert.equal(fileName('koi', 10.5, 'Camiseta de color', 'vector_magic', 'png'), 'koi_10,5cm_color_vector_magic.png');
  assert.equal(fileName('koi', 28, 'No quitar ningún color', 'imprimir', 'tif'), 'koi_28cm_imprimir.tif');
});

test('every product size fits the allowed widths', () => {
  assert.ok(PRODUCTS.length >= 5);
  for (const { cm } of PRODUCTS) assert.ok(cm >= 3 && cm <= 60);
});

test('the print keeps its real size on the shirt', () => {
  const chest = SHIRTS.M;
  const box = place(chest / 2, chest / 2, chest);
  assert.equal(box.w, 0.5);
  assert.equal(box.h, 0.5);
  assert.equal(box.x, 0.25); // centred
});

test('a small print goes to the left side of the chest', () => {
  const box = place(10, 10, SHIRTS.M);
  assert.ok(box.x > 0.5);
});

test('a print wider than the shirt is flagged', () => {
  assert.equal(place(60, 30, SHIRTS.S).overflows, true);
  assert.equal(place(20, 30, SHIRTS.S).overflows, false);
});
