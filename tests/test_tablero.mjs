import { test } from 'node:test';
import assert from 'node:assert/strict';
import { move, turn, shownLength } from '../web/board.js';

const film = { width: 580, length: 1000, gap: 5 };
const pieces = [{ x: 0, y: 0, w: 100, h: 80 }, { x: 300, y: 0, w: 100, h: 80 }];

test('a piece cannot leave the film', () => {
  assert.deepEqual(move(pieces, 1, 900, -40, film), { x: 480, y: 0 });
});

test('a piece close to another snaps to the exact gap', () => {
  assert.deepEqual(move(pieces, 1, 107, 2, film), { x: 105, y: 0 });
});

test('far from everything it stays where it was left', () => {
  assert.deepEqual(move(pieces, 1, 250, 200, film), { x: 250, y: 200 });
});

test('turning swaps the sides and keeps it on the film', () => {
  assert.deepEqual(turn({ x: 500, y: 0, w: 80, h: 300, turned: false }, film),
    { x: 280, y: 0, w: 300, h: 80, turned: true });
});

test('a piece that does not fit turned is left alone', () => {
  assert.equal(turn({ x: 0, y: 0, w: 100, h: 700, turned: false }, film), null);
});

test('there is always free film below to drag into', () => {
  assert.equal(shownLength(pieces, film), 230);
  assert.equal(shownLength([{ x: 0, y: 950, w: 10, h: 50 }], film), 1000);
});
