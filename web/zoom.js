// Zoom with Alt + wheel: how much each turn zooms, and keeping what is under the mouse in its place.
export const PREVIEW_MAX = 4;

// One notch of a mouse wheel (about 100 px) zooms a bit over 20%. Firefox counts lines (1) and pages (2).
export function wheelFactor({ deltaX = 0, deltaY = 0, deltaMode = 0 }) {
  return Math.exp(-(deltaY || deltaX) * [1, 33, 800][deltaMode] * 0.002);
}

export const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

// The farthest one can go: the whole picture in sight. width and height are those of the usual size.
export const smallest = (width, height, boxWidth, boxHeight) => Math.min(1, boxWidth / width, boxHeight / height);

// Calls resize, then scrolls so that the point of the picture that was under (x, y) is still there.
export function zoomAt(stage, picture, x, y, resize) {
  const before = picture.getBoundingClientRect();
  const across = (x - before.left) / before.width, down = (y - before.top) / before.height;
  resize();
  const after = picture.getBoundingClientRect();
  stage.scrollBy(after.left + across * after.width - x, after.top + down * after.height - y);
}
