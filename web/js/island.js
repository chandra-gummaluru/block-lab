// The tutorial's island: a little place that's part of the game, made here in the browser and gone when you leave it. The server never hears of it.
// You walk along it from one end (z = 0) to the other (z = -60): a meadow, a gate, a step up, a cliff that's two blocks high, a tree and a crafting
// table, and a ridge of rock across the way. What there is to do at each is in tutorial.js.
import { B, BIOMES, CHUNK, HEIGHT, LAYER, SEA } from './engine.js';

export const START = [0.5, 44, 0.5], WIDE = 5.2;
export const GATE = [-1, 0, 1].map(x => [x, 44, -11]), STEP = -27, CLIFF = -36, RIDGE = [-50, -51];
export const SPOTS = {
  gate: [0, 43, -8], run: [0, 43, -24], dirt: [2, 45, -31], put: [0, 45, -35], tree: [3, 47, -42], table: [-3, 47, -42],
  rock: RIDGE.flatMap(z => [[0, 48, z], [0, 47, z]]), end: [0, 46, -55],
};
const TREES = [[-9, -2, 6], [9, -7, 5], [-10, -17, 5], [9, -21, 7], [-9, -30, 6], [10, -33, 5], [-10, -41, 6], [9, -47, 6], [-9, -57, 5], [8, -60, 6], [3, -63, 5], [-3, 8, 5]];
const ISLES = [[0, -31, 15, 44], [70, -38, 13, 10], [-62, -70, 16, 12], [46, 44, 9, 12]];      // x, z and how far it goes each way: this one, and a few to look at

const rand = (x, z, s = 0) => { let h = Math.imul(x, 374761393) ^ Math.imul(z, 668265263) ^ Math.imul(s + 1, 1274126177); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
/** Smooth noise, 0 to 1, with bumps about n blocks across. */
function bumps(x, z, n, s) {
  const a = Math.floor(x / n), b = Math.floor(z / n), f = t => t * t * (3 - 2 * t), u = f(x / n - a), v = f(z / n - b), r = (i, j) => rand(a + i, b + j, s);
  return (r(0, 0) * (1 - u) + r(1, 0) * u) * (1 - v) + (r(0, 1) * (1 - u) + r(1, 1) * u) * v;
}
const level = z => (z > STEP ? 43 : z > CLIFF ? 44 : 46);
/** The top block of the ground at a column. */
function ground(x, z) {
  let best = SEA - 10;
  ISLES.forEach(([cx, cz, a, b], i) => {
    const dx = Math.abs(x - cx) / a, dz = Math.abs(z - cz) / b, r = i ? Math.hypot(dx, dz) : Math.cbrt(dx ** 3 + dz ** 3), inland = (1 - r + (bumps(x, z, 6, 3) - 0.5) * 0.16) * a;
    const beside = Math.abs(x) > 6, up = i ? SEA + 1.4 + bumps(x, z, 7, 1) * 4 : level(beside ? z + Math.round((bumps(x, z, 4, 2) - 0.5) * 5) : z) + (beside ? Math.round(bumps(x, z, 5, 1) * 2 - 0.4) : 0);
    best = Math.max(best, Math.min(up, Math.floor(SEA - 1 + inland * (inland > 0 ? i ? 0.8 : 1.5 : 0.9))));
  });
  return best;
}
const inYard = (x, z) => Math.abs(x) <= 6 && z <= 3 && z >= -60;

function build(cx, cz) {
  const data = new Uint16Array(LAYER * HEIGHT), meta = new Uint8Array(LAYER * HEIGHT), x0 = cx * CHUNK, z0 = cz * CHUNK;
  const set = (x, y, z, name, m = 0, over = true) => { if (x >> 4 !== cx || z >> 4 !== cz) return; const i = (x & 15) + (z & 15) * CHUNK + y * LAYER; if (over || !data[i]) { data[i] = B[name] ?? 0; meta[i] = m; } };
  for (let z = z0; z < z0 + CHUNK; z++) for (let x = x0; x < x0 + CHUNK; x++) {
    const h = ground(x, z), yard = inYard(x, z), path = yard && Math.abs(x + (bumps(x, z, 5, 7) - 0.5) * 2) < 1.6 && rand(x, z, 5) < 0.8;
    set(x, 0, z, 'bedrock'); for (let y = 1; y < h; y++) set(x, y, z, h <= SEA + 1 ? 'sand' : y < h - 2 ? 'stone' : 'dirt');
    set(x, h, z, h <= SEA + 1 ? 'sand' : path ? 'gravel' : 'grass'); for (let y = h + 1; y <= SEA; y++) set(x, y, z, 'water');
    if (h <= SEA + 1) continue;
    const r = rand(x, z, 9), wild = bumps(x, z, 7, 11);      // plants, more of them where it's wild
    if (!path && (!yard || Math.abs(x) > 2 && r > 0.2) && wild > 0.35) { const p = r < 0.16 ? 'tall_grass' : r < 0.19 ? 'fern' : r < 0.21 ? 'daisy' : r < 0.23 ? 'flower_yellow' : r < 0.245 ? 'lupine' : r < 0.26 && !yard ? 'shrub' : null; if (p) set(x, h + 1, z, p); }
    else if (yard && !path && Math.abs(x) > 3 && r < 0.1) set(x, h + 1, z, r < 0.07 ? 'tall_grass' : 'clover');
  }
  // the fence on both sides and at the start, and the gate
  for (let z = 3; z >= -60; z--) for (const x of [-6, 6]) if (!RIDGE.includes(z)) set(x, level(z) + 1, z, 'oak_fence');
  for (let x = -5; x <= 5; x++) { set(x, 44, 3, 'oak_fence'); set(x, 47, -60, 'oak_fence'); set(x, 44, -11, Math.abs(x) > 1 ? 'oak_fence' : 'oak_fence_gate'); }
  // the rock across the way
  for (let x = -13; x <= 13; x++) for (const z of RIDGE) { const h = ground(x, z); if (h > SEA + 1) for (let y = h - 1; y <= h + 3 + Math.round(bumps(x, z, 3, 4) * 2); y++) set(x, y, z, 'stone'); }
  // a little heap of earth: the block to dig up is on top
  for (const [x, z] of [[2, -31], [3, -31], [2, -32], [3, -32], [4, -32]]) { set(x, 44, z, 'dirt'); set(x, 45, z, 'dirt'); }
  const tree = (x, z, tall) => {
    const y = ground(x, z) + 1; if (y <= SEA + 2) return;
    for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) for (let k = tall - 2; k <= tall + 1; k++) if (Math.abs(a) + Math.abs(b) < (k > tall - 1 ? 3 : 4) - (rand(x + a, z + b, k) < 0.25)) set(x + a, y + k, z + b, 'leaves', 0, false);
    for (let k = 0; k < tall; k++) set(x, y + k, z, 'log');
  };
  for (const t of TREES) tree(...t); tree(SPOTS.tree[0], SPOTS.tree[2], 5);
  for (const [x, z] of [[70, -38], [66, -41], [-62, -72], [-57, -68], [46, 42]]) tree(x, z, 5);
  set(...SPOTS.table, 'crafting_table'); set(-3, 47, -56, 'oak_bench', 1); set(3, 47, -56, 'oak_bench', 3);
  for (const z of [-12, -30, -45, -54]) set(z % 4 ? -5 : 5, level(z) + 1, z, 'shrub');
  return finish(cx, cz, data, meta);
}
let sea = null, tint = null, biome = null, temp = null;
/** What a chunk needs besides its blocks, as receiveChunk in engine.js makes it. */
function finish(cx, cz, data, meta) {
  if (!tint) {
    const c = [0.27, 0.68, 0.36, 0.22, 0.6, 0.31, 0.2, 0.52, 0.85].map(v => v ** 2.2); tint = new Float32Array(LAYER * 9); for (let i = 0; i < tint.length; i++) tint[i] = c[i % 9];
    biome = new Uint8Array(LAYER).fill(Math.max(0, BIOMES.findIndex(b => b.key === 'plains'))); temp = new Uint8Array(LAYER).fill(140);
  }
  const top = new Uint8Array(LAYER); let maxY = 0;
  for (let c = 0; c < LAYER; c++) { let y = HEIGHT - 1; while (y > 0 && !data[c + y * LAYER]) y--; top[c] = y; maxY = Math.max(maxY, y); }
  return { cx, cz, data, meta, biome, tint, temp, top, generated: true, dirty: true, mesh: null, water: null, maxY };
}
/** The chunk at (cx, cz). Out at sea they're all the same one. */
export function islandChunk(cx, cz) {
  const x = cx * CHUNK, z = cz * CHUNK, near = ISLES.some(([ix, iz, a, b]) => x < ix + a + 10 && x + CHUNK > ix - a - 10 && z < iz + b + 10 && z + CHUNK > iz - b - 10);
  if (near) return build(cx, cz);
  if (!sea || sea.data[SEA * LAYER] !== B.water) sea = build(1000, 1000);      // (another world can number its blocks differently)
  return { ...sea, cx, cz };
}
