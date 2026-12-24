// Arranging a film sheet by hand. Positions and sizes in millimetres.

const SNAP = 8;      // how close an edge must be to jump into place
const ROOM = 150;    // free film shown below the last design, to drag into

const inside = (value, size, limit) => Math.min(Math.max(0, value), limit - size);

function snap(value, targets, reach) {
  const near = targets.filter(target => Math.abs(target - value) <= reach);
  return near.length ? near.reduce((a, b) => Math.abs(a - value) <= Math.abs(b - value) ? a : b) : value;
}

// Where piece `index` lands when dropped at (x, y): on the film, next to or level with its neighbours.
export function move(pieces, index, x, y, film, reach = SNAP) {
  const piece = pieces[index], others = pieces.filter((_, i) => i !== index);
  const fit = (value, size, limit, at, long) => inside(snap(value, [0, limit - size,
    ...others.flatMap(o => [o[at] + o[long] + film.gap, o[at] - film.gap - size, o[at], o[at] + o[long] - size]),
  ].filter(target => target >= 0 && target <= limit - size), reach), size, limit);
  return { x: fit(x, piece.w, film.width, 'x', 'w'), y: fit(y, piece.h, film.length, 'y', 'h') };
}

// The piece turned a quarter, or null if the film cannot take it that way.
export function turn(piece, film) {
  const { w, h } = piece;
  if (h > film.width || w > film.length) return null;
  return { ...piece, w: h, h: w, turned: !piece.turned,
    x: inside(piece.x, h, film.width), y: inside(piece.y, w, film.length) };
}

export const shownLength = (pieces, film) =>
  Math.min(film.length, Math.max(0, ...pieces.map(piece => piece.y + piece.h)) + ROOM);
