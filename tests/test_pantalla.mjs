import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const html = readFileSync(new URL('../web/index.html', import.meta.url), 'utf8');

test('no hay dos controles con el mismo nombre interno', () => {
  const ids = [...html.matchAll(/\sid="([^"]+)"/g)].map(match => match[1]);
  assert.deepEqual(ids.filter((id, index) => ids.indexOf(id) !== index), []);
});

test('el aviso de calidad no está dentro de un paso que se cierra', () => {
  for (const [step] of html.matchAll(/<article class="card step"[\s\S]*?<\/article>/g))
    assert.ok(!step.includes('id="quality"'));
});
