import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHistory } from '../web/history.js';

test('undo and redo walk through the states', () => {
  const h = createHistory();
  for (const n of [1, 2, 3]) h.record({ n });
  assert.deepEqual(h.undo(), { n: 2 });
  assert.deepEqual(h.undo(), { n: 1 });
  assert.equal(h.undo(), null);
  assert.deepEqual(h.redo(), { n: 2 });
});

test('the same state twice counts once', () => {
  const h = createHistory();
  h.record({ n: 1 }); h.record({ n: 1 });
  assert.equal(h.canUndo, false);
});

test('a new change drops what could be redone', () => {
  const h = createHistory();
  h.record({ n: 1 }); h.record({ n: 2 }); h.undo(); h.record({ n: 3 });
  assert.equal(h.canRedo, false);
  assert.deepEqual(h.undo(), { n: 1 });
});

test('keeps a limited number of steps', () => {
  const h = createHistory(3);
  for (let n = 0; n < 10; n++) h.record({ n });
  h.undo(); h.undo();
  assert.equal(h.canUndo, false);
});

test('clear forgets everything', () => {
  const h = createHistory();
  h.record({ n: 1 }); h.record({ n: 2 }); h.clear();
  assert.equal(h.canUndo || h.canRedo, false);
});
