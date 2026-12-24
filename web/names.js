// File names that say what is inside, so orders do not get mixed up.
const SHIRT = { 'Camiseta negra': 'negra', 'Camiseta blanca': 'blanca', 'Camiseta de color': 'color' };

export const fileName = (name, widthCm, fabric, kind, extension) =>
  [name, String(widthCm).replace('.', ',') + 'cm', SHIRT[fabric], kind].filter(Boolean).join('_') + '.' + extension;
