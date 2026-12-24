// Usual print widths, and where the print falls on an adult shirt.
export const PRODUCTS = [
  { name: 'Pecho', cm: 28 }, { name: 'Bolsillo', cm: 10 }, { name: 'Espalda', cm: 30 },
  { name: 'Manga', cm: 8 }, { name: 'Gorra', cm: 11 }, { name: 'Bolso', cm: 25 },
];
export const SHIRTS = { S: 46, M: 51, L: 56, XL: 61 };  // width under the arms, cm

// Everything as a fraction of the shirt's chest width; y starts under the collar.
export function place(widthCm, heightCm, chestCm) {
  const w = widthCm / chestCm, h = heightCm / chestCm;
  const pocket = widthCm <= 12;
  return { x: pocket ? 0.72 - w / 2 : (1 - w) / 2, y: 0.08, w, h, overflows: w > 1 || h > 1.2 };
}

// A plain shirt, drawn in a 200 × 220 box whose body (50 to 150) is the chest width.
export const OUTLINE = 'M72 14 Q100 34 128 14 L168 30 L192 78 L160 92 L150 74 L150 210 L50 210 L50 74 L40 92 L8 78 L32 30 Z';

export function draw(canvas, image, { color, widthCm, chestCm }) {
  const context = canvas.getContext('2d'), unit = canvas.width / 200;
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.save();
  context.scale(unit, unit);
  const shape = new Path2D(OUTLINE);
  context.fillStyle = color; context.fill(shape);
  context.strokeStyle = '#8a8a86'; context.lineWidth = 1; context.stroke(shape);
  const box = place(widthCm, widthCm * image.naturalHeight / image.naturalWidth, chestCm);
  context.clip(shape);
  context.drawImage(image, 50 + box.x * 100, 36 + box.y * 100, box.w * 100, box.h * 100);
  context.restore();
  return box;
}
