// The user's own presets: checking what comes from storage or from a file.
export const FABRIC_KEYS = ['knockout_black', 'black_tolerance', 'knockout_white', 'white_tolerance',
  'knockout_garment', 'garment_color', 'garment_tolerance', 'tone_invert', 'background'];

const FABRICS = ['Camiseta negra', 'Camiseta blanca', 'Camiseta de color', 'No quitar ningún color'];
const RULES = {
  fabric: v => FABRICS.includes(v),
  style: v => typeof v === 'string' && v.length < 60,
  color: v => /^#[0-9a-f]{6}$/i.test(v),
  edge_only: v => typeof v === 'boolean',
  choke_px: v => [0, 1, 2, 3].includes(v),
  edge_style: v => ['none', 'worn', 'vignette', 'brush', 'splatter'].includes(v),
  edge_amount: v => [1, 2, 3].includes(v),
  edge_depth: v => Number.isInteger(v) && v >= 40 && v <= 200,
  edge_drop: v => Number.isInteger(v) && v >= 40 && v <= 250,
  wear_kind: v => ['none', 'dust', 'ink', 'cracks', 'scratches', 'weave', 'own'].includes(v),
  wear_texture: v => typeof v === 'string' && v.length <= 80,
  wear_invert: v => typeof v === 'boolean',
  contour_mm: v => Number.isInteger(v) && v >= 0 && v <= 8,
  contour_color: v => /^#[0-9a-fA-F]{6}$/.test(v),
  color_auto: v => typeof v === 'boolean',
  color_brightness: v => Number.isInteger(v) && Math.abs(v) <= 50,
  color_contrast: v => Number.isInteger(v) && Math.abs(v) <= 50,
  color_saturation: v => Number.isInteger(v) && Math.abs(v) <= 50,
  wear_amount: v => [1, 2, 3].includes(v),
  wear_size: v => Number.isInteger(v) && v >= 50 && v <= 300,
  wear_seed: v => Number.isInteger(v) && v >= 1 && v <= 9999,
  advanced: v => v !== null && typeof v === 'object' && !Array.isArray(v),
};

// Keeps only well-formed presets, one per name (the last one wins).
export function clean(list) {
  if (!Array.isArray(list)) return [];
  const byName = new Map();
  for (const item of list) {
    const name = typeof item?.name === 'string' ? item.name.trim().slice(0, 40) : '';
    if (!name || !item.set || typeof item.set !== 'object') continue;
    const set = Object.fromEntries(Object.entries(item.set).filter(([key, value]) => Object.hasOwn(RULES, key) && RULES[key](value)));
    if (Object.keys(set).length) byName.set(name, { name, set });
  }
  return [...byName.values()].slice(0, 100);
}

export const toFile = list => JSON.stringify({ format: 'espadan-mis-preajustes', version: 1, presets: list }, null, 2);

export function fromFile(text) {
  let data;
  try { data = JSON.parse(text); } catch { data = null; }
  const list = data?.format === 'espadan-mis-preajustes' ? clean(data.presets) : [];
  if (!list.length) throw new Error('Ese archivo no trae preajustes de Gedox DTF Studio.');
  return list;
}
