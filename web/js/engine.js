// The browser's copy of the world. The Python server owns the real world: it sends the block, item and recipe
// definitions when you join (loadRegistry) and the chunks around you (receiveChunk). The rest of the game reads
// blocks through getBlock and friends. setBlock changes the local copy straight away, so placing and breaking
// feel instant; net.js sends the change to the server, which runs the block rules and sends back what follows.

// ----- world constants -----
export const CHUNK = 16, HEIGHT = 128, SEA = 40, LAYER = CHUNK * CHUNK, FLAT_H = 40;
export const DAY_LENGTH = 600;            // seconds for one full day + night
export const TICK = 0.05;                 // seconds per tick (20 ticks per second)
export const REACH = 5;                   // block reach in blocks
export const MAX_ANIMALS = 60;
export const PROTOCOL_VERSION = 2;
export const TOOL_DUR = { 1: 60, 2: 130, 3: 250 };
export const FLAT4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
export const DIRS6 = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
export const DEFAULT_SETTINGS = { worldType: 'normal', weather: true, animals: true, predators: true, hunger: true, thirst: true, temperature: true, fatigue: true, spoilage: true, injuries: true, durability: true, daylight: true, fallDamage: true };
export const settings = { ...DEFAULT_SETTINGS };
export let SEED = 0;
export function setSeed(s) { SEED = s; }
export let tickCount = 0;
export function setTickCount(t) { tickCount = t; }

// ----- small maths helpers -----
export function hash(x, y, z, s) {   // a fixed random number in [0, 1) for a position
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 1274126177) ^ Math.imul(s, 1442695041);
  h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}
export const lerp = (a, b, t) => a + (b - a) * t;
export const clamp01 = v => v < 0 ? 0 : v > 1 ? 1 : v;
export const smooth = (a, b, x) => { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const cap = s => s[0].toUpperCase() + s.slice(1);
export function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
export function makeRng(seed) {
  let a = seed | 0;
  const f = () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  f.getState = () => a; f.setState = s => { a = s | 0; };
  return f;
}
export let worldRng = makeRng(1);   // this browser's own random numbers (drops, animals); the world's are on the server
export function setWorldRng(r) { worldRng = r; }
export const rand = () => worldRng();

// ----- definitions, sent by the server -----
export const BLOCKS = [];
export const B = {};
export const ITEMS = {};
export const RECIPES = [];
export const BIOMES = [];
export const OPAQUE = new Uint8Array(256), SOLID = new Uint8Array(256), CROSS = new Uint8Array(256), SKY_PASS = new Float32Array(256).fill(1), LEAFY = new Uint8Array(256);
const air = () => ({ id: 0, name: 'air', display: 'Air', tex: null, cross: false, opaque: false, solid: false, liquid: false, transparent: true, tiles: [0, 0, 0, 0, 0, 0], tint: [], hardness: 0 });
/** Replace the definitions with the server's (when you join a world). Arrays and objects are refilled in place,
 *  so every module keeps seeing the current ones. */
export function loadRegistry(reg) {
  BLOCKS.length = 0; BLOCKS.push(air());
  for (const k of Object.keys(B)) delete B[k]; B.air = 0;
  OPAQUE.fill(0); SOLID.fill(0); CROSS.fill(0); SKY_PASS.fill(1); LEAFY.fill(0);
  for (const o of reg.blocks) {
    const id = BLOCKS.length, transparent = !!(o.transparent || o.cross), liquid = !!o.liquid;
    const tint = o.tint ? (o.tintTop ? [null, null, o.tint, null, null, null] : Array(6).fill(o.tint)) : Array(6).fill(null);
    const b = { ...o, id, tiles: [], tint, tintName: o.tint, hardness: o.hardness ?? 1, tool: o.tool ?? null, tier: o.tier ?? 0, liquid, transparent,
      cross: !!o.cross, flat: !!o.flat, opaque: !transparent && !liquid, solid: o.solid ?? !(liquid || o.cross), light: o.light || 0, drops: o.drops };
    BLOCKS.push(b); B[b.name] = id;
    OPAQUE[id] = b.opaque ? 1 : 0; SOLID[id] = b.solid ? 1 : 0; CROSS[id] = b.cross ? 1 : 0;
    SKY_PASS[id] = b.opaque ? 0 : b.liquid ? 0.8 : /leaves|bush|vine/.test(b.name) ? 0.45 : b.cross ? 0.95 : 1;
    LEAFY[id] = /leaves/.test(b.name) ? 1 : 0;
  }
  for (const k of Object.keys(ITEMS)) delete ITEMS[k];
  for (const it of reg.items) {
    const o = { ...it, stack: it.stack ?? 64 };
    if (it.icon) o.icon = [it.icon.rows, it.icon.pal];            // drawn by icons.js
    if (it.food) { o.info = it.food; o.food = it.food.food || 0; }
    ITEMS[it.name] = o;
  }
  RECIPES.length = 0; RECIPES.push(...reg.recipes);
  BIOMES.length = 0; BIOMES.push(...reg.biomes);
}
/** What a block gives when broken: [[item, count], ...]. drops: [[item, min, max, chance], ...]; none = the block itself. */
export function dropsOf(b) {
  if (b.drops === undefined || b.drops === null) return b.drops === null ? [] : [[b.name, 1]];
  const out = [];
  for (const [item, lo, hi, chance] of b.drops) if (rand() < chance) { const n = lo + Math.floor(rand() * (hi - lo + 1)); if (n) out.push([item, n]); }
  return out;
}
export function matchRecipe(grid, size) {
  let minX = size, minY = size, maxX = -1, maxY = -1; const items = [];
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const s = grid[y * size + x]; if (!s) continue;
    items.push(s.item); minX = Math.min(minX, x); maxX = Math.max(maxX, x); minY = Math.min(minY, y); maxY = Math.max(maxY, y);
  }
  if (!items.length) return null;
  const w = maxX - minX + 1, h = maxY - minY + 1;
  for (const r of RECIPES) {
    if (r.shapeless) {
      if (r.shapeless.length !== items.length) continue;
      const a = [...r.shapeless].sort(), b = [...items].sort();
      if (a.every((v, i) => v === b[i])) return r;
      continue;
    }
    const ph = r.pattern.length, pw = Math.max(...r.pattern.map(row => row.length));
    if (ph !== h || pw !== w) continue;
    for (const mirror of [false, true]) {   // a pattern also works mirrored left to right
      let ok = true;
      for (let y = 0; y < h && ok; y++) for (let x = 0; x < w; x++) {
        const want = r.pattern[y][mirror ? w - 1 - x : x] ?? null, cell = grid[(minY + y) * size + minX + x];
        if (want !== (cell ? cell.item : null)) { ok = false; break; }
      }
      if (ok) return r;
    }
  }
  return null;
}

// ----- the game tells the rest of the browser about changes through these -----
export const hooks = {
  chunkDirty(_ch) {},                       // a chunk's blocks changed and it needs redrawing
  light(_x, _y, _z, _id) {},                // a light-giving block appeared or disappeared
  blockChange(_x, _y, _z, _from, _to, _meta, _cause) {},   // cause: 'player' | 'script' | 'net'
  chunkReady(_ch) {},                       // a chunk arrived from the server
  chunkReplaced(_old) {},                   // a chunk was replaced by a newer copy
  error(msg) { console.warn(msg); },
  use(_x, _y, _z) {},                      // right-click on a block whose rule runs on the server (net.js sends it)
  api: null,
};

// ----- chunks, sent by the server -----
export const chunks = new Map();            // "cx,cz" -> chunk
export const key = (cx, cz) => cx + ',' + cz;
export const getChunk = (cx, cz) => chunks.get(key(cx, cz));
export function getBlock(x, y, z) {
  if (y < 0) return B.bedrock; if (y >= HEIGHT) return 0;
  const ch = chunks.get(key(x >> 4, z >> 4));
  return ch ? ch.data[(x & 15) + (z & 15) * CHUNK + y * LAYER] : 0;
}
export function getMeta(x, y, z) {
  if (y < 0 || y >= HEIGHT) return 0;
  const ch = chunks.get(key(x >> 4, z >> 4));
  return ch ? ch.meta[(x & 15) + (z & 15) * CHUNK + y * LAYER] : 0;
}
export const blockAtPos = (x, y, z) => getBlock(Math.floor(x), Math.floor(y), Math.floor(z));
export function topAt(x, z) { const ch = getChunk(x >> 4, z >> 4); return ch ? ch.top[(x & 15) + (z & 15) * CHUNK] : 0; }
const PLAINS = { key: 'plains', name: 'Plains', animals: [], precip: 'rain' };
export function biomeAtPos(x, z) {
  const ch = getChunk(Math.floor(x) >> 4, Math.floor(z) >> 4);
  return ch ? BIOMES[ch.biome[(Math.floor(x) & 15) + (Math.floor(z) & 15) * CHUNK]] : BIOMES.find(b => b.key === 'plains') || PLAINS;
}
/** What the browser knows of a column: ground height, temperature (0..1) and biome index. Columns of chunks that
 *  haven't arrived read as sea level. */
export function columnInfo(x, z) {
  const ch = getChunk(x >> 4, z >> 4), col = (x & 15) + (z & 15) * CHUNK;
  if (!ch) return { h: SEA, t: 0.5, biome: 7 };
  return { h: ch.top[col], t: ch.temp[col] / 255, biome: ch.biome[col] };
}

/** A chunk from the server: 'C', cx, cz (int32), then zlib of ids, meta, biomes, colours and temperatures. */
export async function receiveChunk(buf) {
  const v = new DataView(buf), cx = v.getInt32(1, true), cz = v.getInt32(5, true);
  const body = new Uint8Array(await new Response(new Blob([buf.slice(9)]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
  const n = LAYER * HEIGHT;
  const ch = { cx, cz, data: body.slice(0, n), meta: body.slice(n, 2 * n), biome: body.slice(2 * n, 2 * n + LAYER),
    tint: new Float32Array(LAYER * 9), temp: body.slice(2 * n + LAYER + LAYER * 9, 2 * n + LAYER * 11), top: new Uint8Array(LAYER),
    generated: true, dirty: true, mesh: null, water: null, maxY: 0 };
  const tint = body.subarray(2 * n + LAYER, 2 * n + LAYER + LAYER * 9);
  for (let i = 0; i < tint.length; i++) ch.tint[i] = Math.pow(tint[i] / 255, 2.2);   // colours arrive as sRGB; drawing uses linear
  for (let col = 0; col < LAYER; col++) {
    let y = HEIGHT - 1; while (y > 0 && !ch.data[col + y * LAYER]) y--;
    ch.top[col] = y; if (y > ch.maxY) ch.maxY = y;
  }
  return ch;
}
/** Put a received chunk in place (replacing any older copy) and tell the renderer. */
export function addChunk(ch) {
  const old = chunks.get(key(ch.cx, ch.cz));
  if (old && old !== ch) hooks.chunkReplaced(old);   // a second copy (asked for again): the old one's drawing goes
  chunks.set(key(ch.cx, ch.cz), ch);
  for (let i = 0; i < ch.data.length; i++) {   // lights in the new chunk
    const id = ch.data[i]; if (id && BLOCKS[id].light) { const col = i % LAYER; hooks.light(ch.cx * CHUNK + (col & 15), (i / LAYER) | 0, ch.cz * CHUNK + (col >> 4), id); }
  }
  // A new chunk is drawn once all its neighbours are here, so neighbours already drawn never depend on it, unless it
  // replaces an older copy. Then they are redrawn too, in the renderer's own time (not all in this frame).
  if (old) for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) { const n = getChunk(ch.cx + dx, ch.cz + dz); if (n) n.dirty = true; }
  hooks.chunkReady(ch);
}

// ----- changing blocks -----
export let currentCause = 'script';
export function setCause(c) { currentCause = c; }   // who is changing blocks right now: 'player' | 'script' | 'net'
export function setBlock(x, y, z, id, meta = 0) {
  if (!(y >= 0 && y < HEIGHT) || !Number.isFinite(x) || !Number.isFinite(z) || BLOCKS[id] === undefined) return false;
  const cx = x >> 4, cz = z >> 4, ch = getChunk(cx, cz);
  if (!ch) return false;
  const lx = x & 15, lz = z & 15, col = lx + lz * CHUNK, i = col + y * LAYER;
  const old = ch.data[i];
  if (old === id && ch.meta[i] === meta) return true;
  ch.data[i] = id; ch.meta[i] = meta; if (y > ch.maxY) ch.maxY = y;
  if (id && y > ch.top[col]) ch.top[col] = y;
  else if (!id && y === ch.top[col]) { let t = y; while (t > 0 && !ch.data[col + t * LAYER]) t--; ch.top[col] = t; }
  for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
    if (dx && lx !== (dx < 0 ? 0 : 15)) continue;
    if (dz && lz !== (dz < 0 ? 0 : 15)) continue;
    const n = getChunk(cx + dx, cz + dz); if (n) { n.dirty = true; hooks.chunkDirty(n); }
  }
  if (BLOCKS[old].light || BLOCKS[id].light) hooks.light(x, y, z, id);
  hooks.blockChange(x, y, z, old, id, meta, currentCause);
  return true;
}
