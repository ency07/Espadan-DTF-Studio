// node --test tests/test_zoom.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { wheelFactor, clamp, smallest, zoomAt } from '../web/zoom.js';

test('la rueda hacia arriba acerca y hacia abajo aleja lo mismo', () => {
  const up = wheelFactor({ deltaY: -100 }), down = wheelFactor({ deltaY: 100 });
  assert.ok(up > 1.15 && up < 1.35, `${up}`);
  assert.ok(Math.abs(up * down - 1) < 1e-9);
});

test('Firefox cuenta la rueda por líneas y acerca parecido', () => {
  const lines = wheelFactor({ deltaY: -3, deltaMode: 1 });
  assert.ok(Math.abs(lines - wheelFactor({ deltaY: -100 })) < 0.02, `${lines}`);
});

test('el acercamiento no se sale de sus límites', () => {
  assert.equal(clamp(9, 0.5, 4), 4);
  assert.equal(clamp(0.1, 0.5, 4), 0.5);
  assert.equal(clamp(2, 0.5, 4), 2);
});

test('lo más lejos que se aleja es ver el arte completo', () => {
  assert.equal(smallest(2000, 1000, 500, 500), 0.25);
  assert.equal(smallest(100, 100, 500, 500), 1);   // ya cabe: no se achica
});

test('el punto que está bajo el cursor no se mueve al acercar', () => {
  let side = 100, left = 0, top = 0;
  const stage = { scrollBy(x, y) { left = Math.max(0, left + x); top = Math.max(0, top + y); } };
  const picture = { getBoundingClientRect: () => ({ left: -left, top: -top, width: side, height: side }) };
  zoomAt(stage, picture, 50, 25, () => { side = 200; });
  assert.deepEqual([left, top], [50, 25]);
});
