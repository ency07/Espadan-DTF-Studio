// Selection and cut-out on a byte per pixel: SEL (marked), CUT (removed), KEEP (protected).
export const SEL = 1, CUT = 2, KEEP = 4;

/** Pixels similar to the clicked one and connected to it. Returns 0/1 per pixel. */
export function wand(rgba, w, h, x, y, tolerance) {
  const seed = [0, 1, 2].map(c => {
    const near = [];
    for (let j = Math.max(0, y - 2); j <= Math.min(h - 1, y + 2); j++)
      for (let i = Math.max(0, x - 2); i <= Math.min(w - 1, x + 2); i++) near.push(rgba[(j * w + i) * 4 + c]);
    return near.sort((a, b) => a - b)[near.length >> 1];
  });
  const found = new Uint8Array(w * h);
  flood(found, w, h, y * w + x, alike(rgba, seed, tolerance));
  return found;
}

const alike = (rgba, seed, tolerance) => p => rgba[p * 4 + 3] > 0 && Math.abs(rgba[p * 4] - seed[0]) <= tolerance &&
  Math.abs(rgba[p * 4 + 1] - seed[1]) <= tolerance && Math.abs(rgba[p * 4 + 2] - seed[2]) <= tolerance;

function flood(found, w, h, start, like) {
  const stack = [start];
  while (stack.length) {
    const p = stack.pop();
    if (found[p] || !like(p)) continue;
    const row = p - p % w;
    let left = p, right = p;
    while (left > row && !found[left - 1] && like(left - 1)) left--;
    while (right < row + w - 1 && !found[right + 1] && like(right + 1)) right++;
    found.fill(1, left, right + 1);
    for (const offset of [-w, w]) {
      let open = false;
      for (let q = left + offset; q <= right + offset; q++) {
        const fits = q >= 0 && q < w * h && !found[q] && like(q);
        if (fits && !open) stack.push(q);
        open = fits;
      }
    }
  }
}

/** The plain colour around the art, as 0/1 per pixel, or null when the edge is not mostly one colour. */
export function background(rgba, w, h, tolerance) {
  const edge = [];
  for (let x = 0; x < w; x++) edge.push(x, (h - 1) * w + x);
  for (let y = 1; y < h - 1; y++) edge.push(y * w, y * w + w - 1);
  const opaque = edge.filter(p => rgba[p * 4 + 3] > 0);
  if (!opaque.length) return null;
  const seed = [0, 1, 2].map(c => opaque.map(p => rgba[p * 4 + c]).sort((a, b) => a - b)[opaque.length >> 1]);
  const like = alike(rgba, seed, tolerance);
  if (opaque.filter(like).length < edge.length * 0.6) return null;
  const found = new Uint8Array(w * h);
  for (const p of edge) flood(found, w, h, p, like);
  return found;
}

/** Inside of a freehand outline (even-odd rule), 0/1 per pixel. */
export function polygon(points, w, h) {
  const inside = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    const at = y + 0.5, hits = [];
    for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
      const [ax, ay] = points[i], [bx, by] = points[j];
      if ((ay > at) !== (by > at)) hits.push(ax + (at - ay) * (bx - ax) / (by - ay));
    }
    hits.sort((a, b) => a - b);
    for (let k = 0; k + 1 < hits.length; k += 2) {
      const from = Math.max(0, Math.ceil(hits[k] - 0.5)), to = Math.min(w, Math.ceil(hits[k + 1] - 0.5));
      if (to > from) inside.fill(1, y * w + from, y * w + to);
    }
  }
  return inside;
}

/** Paper-coloured areas shut inside dark ink (inside letters and loops): {found: 0/1 per pixel, count}.
    The paper colour is read from what is already removed. A shine inside a light part of the art is not one. */
export function holes(rgba, w, h, flags) {
  const found = new Uint8Array(w * h);
  const sample = [[], [], []];
  for (let p = 0, seen = 0; p < flags.length; p++) {
    if (flags[p] & CUT && rgba[p * 4 + 3] > 0 && seen++ % 7 === 0) for (let c = 0; c < 3; c++) sample[c].push(rgba[p * 4 + c]);
  }
  if (!sample[0].length) return { found, count: 0 };
  const paper = sample.map(values => values.sort((a, b) => a - b)[values.length >> 1]);
  const far = p => Math.max(...paper.map((value, c) => Math.abs(rgba[p * 4 + c] - value)));
  const like = p => !(flags[p] & (CUT | KEEP)) && rgba[p * 4 + 3] > 0 && far(p) <= 32;
  const part = new Int32Array(w * h);  // which area each pixel belongs to, 0 for none
  const least = Math.max(4, Math.round(w * h / 40000));  // tiny bits are texture of the art, not holes
  let count = 0;
  for (let start = 0, label = 0; start < w * h; start++) {
    if (part[start] || !like(start)) continue;
    const area = [start];
    part[start] = ++label;
    for (let i = 0; i < area.length; i++) {
      const p = area[i], x = p % w;
      for (const q of [x > 0 ? p - 1 : -1, x < w - 1 ? p + 1 : -1, p - w, p + w]) {
        if (q >= 0 && q < w * h && !part[q] && like(q)) { part[q] = label; area.push(q); }
      }
    }
    if (area.length < least) continue;
    // Around it: walk a few pixels out of every border pixel and see whether dark ink closes it.
    let edges = 0, dark = 0, open = false;
    for (const p of area) {
      const x = p % w, y = (p - x) / w;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nx = x + dx, ny = y + dy;
        if (nx >= 0 && nx < w && ny >= 0 && ny < h) {
          if (part[ny * w + nx] === label) continue;
          if (flags[ny * w + nx] & CUT) open = true;
        }
        edges++;
        for (let step = 1; step <= 6; step++) {
          const ax = x + dx * step, ay = y + dy * step;
          if (ax < 0 || ax >= w || ay < 0 || ay >= h) break;
          if (rgba[(ay * w + ax) * 4 + 3] > 0 && far(ay * w + ax) > 120) { dark++; break; }
        }
      }
    }
    if (open || dark < edges * 0.7) continue;
    for (const p of area) found[p] = 1;
    count++;
  }
  return { found, count };
}

export function select(flags, found, add) {
  for (let p = 0; p < flags.length; p++) if (found[p]) flags[p] = add ? flags[p] | SEL : flags[p] & ~SEL;
}

/** 'remove' cuts what is marked (unless protected); 'keep' protects it and brings it back. */
export function apply(flags, action) {
  for (let p = 0; p < flags.length; p++) {
    if (!(flags[p] & SEL)) continue;
    if (action === 'keep') flags[p] = KEEP;
    else flags[p] = flags[p] & KEEP ? KEEP : CUT;
  }
}

export function deselect(flags) { for (let p = 0; p < flags.length; p++) flags[p] &= ~SEL; }

/** Paint a stroke from one point to the next. Erasing also removes protection. */
export function brush(flags, w, h, from, to, radius, erase) {
  const steps = Math.max(1, Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1]) / Math.max(1, radius / 3)));
  for (let s = 0; s <= steps; s++) {
    const cx = from[0] + (to[0] - from[0]) * s / steps, cy = from[1] + (to[1] - from[1]) * s / steps;
    for (let y = Math.max(0, Math.floor(cy - radius)); y <= Math.min(h - 1, Math.ceil(cy + radius)); y++)
      for (let x = Math.max(0, Math.floor(cx - radius)); x <= Math.min(w - 1, Math.ceil(cx + radius)); x++)
        if ((x - cx) ** 2 + (y - cy) ** 2 <= radius * radius) {
          const p = y * w + x;
          flags[p] = erase ? CUT : flags[p] & ~CUT;
        }
  }
}

export const cutMask = flags => flags.map(f => (f & CUT ? 255 : 0));

export class History {
  constructor(limit = 20) { this.limit = limit; this.steps = []; }
  push(flags) { this.steps.push(flags.slice()); if (this.steps.length > this.limit) this.steps.shift(); }
  undo(flags) {
    const last = this.steps.pop();
    if (last) flags.set(last);
    return Boolean(last);
  }
  clear() { this.steps = []; }
}
