// The browser's copy of the world. The Python server owns the real world: it sends the block, item and recipe
// definitions when you join (loadRegistry) and the chunks around you (receiveChunk). The rest of the game reads
// blocks through getBlock and friends. setBlock changes the local copy straight away, so placing and breaking
// feel instant; net.js sends the change to the server, which runs the block rules and sends back what follows.

// ----- world constants -----
export const CHUNK = 16;
export const HEIGHT = 128;
export const SEA = 40;
export const LAYER = CHUNK * CHUNK;
export const FLAT_H = 40;
export const DAY_LENGTH = 600; // seconds for one full day + night
export const TICK = 0.05; // seconds per tick (20 ticks per second)
export const REACH = 5; // block reach in blocks
export const MAX_ANIMALS = 44;
export const PROTOCOL_VERSION = 2;
const TOOL_DUR = { 1: 60, 2: 130, 3: 250, 4: 500 }; // uses per tier; a tool's own `dur` overrides
export const toolDur = t => t.dur ?? TOOL_DUR[t.tier];

export const DIRS6 = [
  [1, 0, 0],
  [-1, 0, 0],
  [0, 1, 0],
  [0, -1, 0],
  [0, 0, 1],
  [0, 0, -1],
];

export const DEFAULT_SETTINGS = {
  worldType: 'normal',
  weather: true,
  animals: true,
  predators: true,
  hunger: true,
  thirst: true,
  temperature: true,
  fatigue: true,
  spoilage: true,
  injuries: true,
  durability: true,
  daylight: true,
  fallDamage: true,
  torchMinutes: 0,
};

export const settings = { ...DEFAULT_SETTINGS };
export let SEED = 0;

export function setSeed(s) {
  SEED = s;
}

export let tickCount = 0;

export function setTickCount(t) {
  tickCount = t;
}

// ----- small maths helpers -----

// a fixed random number in [0, 1) for a position
export function hash(x, y, z, s) {
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 1274126177) ^ Math.imul(s, 1442695041);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

export const lerp = (a, b, t) => a + (b - a) * t;
const clamp01 = v => (v < 0 ? 0 : v > 1 ? 1 : v);

export const smooth = (a, b, x) => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};

export const cap = s => s[0].toUpperCase() + s.slice(1);

export function mulberry32(a) {
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function makeRng(seed) {
  let a = seed | 0;
  const f = () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  f.getState = () => a;
  f.setState = s => {
    a = s | 0;
  };
  return f;
}

const worldRng = makeRng(1); // this browser's own random numbers (drops, animals); the world's are on the server
export const rand = () => worldRng();

// ----- definitions, sent by the server -----
export const BLOCKS = [];
export const B = {};
export const ITEMS = {};
export const RECIPES = [];
export const BIOMES = [];
const MAX_BLOCKS = 4096; // block ids are 16-bit; this sizes the lookup tables
// Shapes other than a full cube: 1 slab, 2 stairs, 3 wall, 4 pane, 5 carpet (0: cube). See shapeBoxes.
export const SHAPE = new Uint8Array(MAX_BLOCKS);
export const SHAPE_CODE = { slab: 1, stairs: 2, wall: 3, pane: 4, carpet: 5, model: 6, fence: 7 };
export const SITS = new Uint8Array(MAX_BLOCKS); // whether it comes down onto a half slab (see sunk)
// furniture and fixtures: block id -> { boxes, open, door, flip, wall, gate } in block units (content.py)
export const MODEL = [];
export const STATIONS = {}; // workstation id -> { name, about } (from the server)
export const OPAQUE = new Uint8Array(MAX_BLOCKS);
export const SOLID = new Uint8Array(MAX_BLOCKS);
export const CROSS = new Uint8Array(MAX_BLOCKS);
export const SKY_PASS = new Float32Array(MAX_BLOCKS).fill(1);
export const LEAFY = new Uint8Array(MAX_BLOCKS);

const air = () => ({
  id: 0,
  name: 'air',
  display: 'Air',
  tex: null,
  cross: false,
  opaque: false,
  solid: false,
  liquid: false,
  transparent: true,
  tiles: [0, 0, 0, 0, 0, 0],
  tint: [],
  hardness: 0,
});

/** Replace the definitions with the server's (when you join a world). Arrays and objects are refilled in place,
 *  so every module keeps seeing the current ones. */
export function loadRegistry(reg) {
  BLOCKS.length = 0;
  BLOCKS.push(air());
  for (const k of Object.keys(B)) delete B[k];
  B.air = 0;
  OPAQUE.fill(0);
  SOLID.fill(0);
  CROSS.fill(0);
  SKY_PASS.fill(1);
  LEAFY.fill(0);
  SHAPE.fill(0);
  for (const k of Object.keys(STATIONS)) delete STATIONS[k];
  Object.assign(STATIONS, reg.stations || {});
  for (const o of reg.blocks) {
    const id = BLOCKS.length;
    const transparent = !!(o.transparent || o.cross);
    const liquid = !!o.liquid;
    const tint = o.tint
      ? o.tintTop
        ? [null, null, o.tint, null, null, null]
        : Array(6).fill(o.tint)
      : Array(6).fill(null);
    const b = {
      ...o,
      id,
      tiles: [],
      tint,
      tintName: o.tint,
      hardness: o.hardness ?? 1,
      tool: o.tool ?? null,
      tier: o.tier ?? 0,
      liquid,
      transparent,
      cross: !!o.cross,
      flat: !!o.flat,
      opaque: !transparent && !liquid && !o.shape,
      solid: o.solid ?? !(liquid || o.cross),
      light: o.light || 0,
      drops: o.drops,
    };
    BLOCKS.push(b);
    B[b.name] = id;
    OPAQUE[id] = b.opaque ? 1 : 0;
    SOLID[id] = b.solid ? 1 : 0;
    CROSS[id] = b.cross ? 1 : 0;
    SKY_PASS[id] = b.opaque ? 0 : b.liquid ? 0.8 : /leaves|bush|vine/.test(b.name) ? 0.45 : b.cross ? 0.95 : 1;
    LEAFY[id] = /leaves/.test(b.name) ? 1 : 0;
    SHAPE[id] = SHAPE_CODE[o.shape] || 0;
    if (SHAPE[id]) SKY_PASS[id] = SHAPE[id] === 5 || SHAPE[id] >= 6 ? 1 : SHAPE[id] === 4 ? 0.85 : 0.5;
    // slabs and stairs shade what's under them a little
    MODEL[id] = o.model
      ? {
          ...o.model,
          boxes: o.model.boxes.map(b => b.map(v => v / 16)),
          head: o.model.head?.map(b => b.map(v => v / 16)),
          open: o.model.open?.map(b => b.map(v => v / 16)),
          stages: o.model.stages?.map(s => s.map(b => b.map(v => v / 16))),
          lid: o.model.lid?.map(v => v / 16),
        }
      : null;
    SITS[id] = id && sits(b, id) ? 1 : 0;
  }
  for (const k of Object.keys(ITEMS)) delete ITEMS[k];
  addItems(reg.items);
  RECIPES.length = 0;
  RECIPES.push(...reg.recipes);
  BIOMES.length = 0;
  BIOMES.push(...reg.biomes);
}

/** Items: the ones a world comes with, and any it gets later (each chip that's designed is one). */
export function addItems(list) {
  for (const it of list) {
    // "Valve (right-click to turn it by hand)": an item goes by its name alone. What's in the brackets is only for
    // asking what a block is (nameTarget)
    const [, name, hint] = /^(.+?)(?: \((.*)\))?$/.exec(it.display ?? it.name);
    const o = { ...it, display: name, hint, stack: it.stack ?? 64 };
    if (it.icon)
      o.icon = [it.icon.rows, it.icon.pal]; // drawn by icons.js
    else if (it.iconSpec) o.icon = specIcon(it.iconSpec); // generated items: a dye bottle, a heap of powder
    if (it.food) {
      o.info = it.food;
      o.food = it.food.food || 0;
    }
    ITEMS[it.name] = o;
  }
}

// ----- shapes: each is a few boxes, in block units (0..1), used for drawing, collisions and aiming -----
// meta: slab 0 bottom, 1 top, 2 double; stairs (meta & 3) the side that is high, 0 -z, 1 +x, 2 +z, 3 -x, plus 4 if
// upside down.
const sx16 = v => v / 16;

// [x0, z0, x1, z1] of the high quarter
const STAIR_BACK = [
  [0, 0, 1, 0.5],
  [0.5, 0, 1, 1],
  [0, 0.5, 1, 1],
  [0, 0, 0.5, 1],
];

/** Walls and panes join what's beside them: a full block, or another wall or pane. */
export function connects(id, nid) {
  if (!nid) return false;
  if (OPAQUE[nid]) return true;
  const s = SHAPE[id];
  const ns = SHAPE[nid];
  return (s === 3 && ns === 3) || (s === 4 && ns === 4) || (s === 7 && (ns === 7 || !!MODEL[nid]?.gate));
}

/** A model's boxes turned to face f (0 -z, 1 +x, 2 +z, 3 -x: where its back is) and, with flip, hung from the top. */
function turned(boxes, f, flip) {
  return boxes.map(([x0, y0, z0, x1, y1, z1]) => {
    for (let k = 0; k < f; k++) [x0, z0, x1, z1] = [1 - z1, x0, 1 - z0, x1]; // a quarter turn: (x, z) -> (1 - z, x)
    return flip ? [x0, 1 - y1, z0, x1, 1 - y0, z1] : [x0, y0, z0, x1, y1, z1];
  });
}

export const lidsUp = new Set(); // 'x,y,z' of the chests that are open (boxes.js draws their lids)

export function shapeBoxes(id, meta, x, y, z, at = getBlock) {
  switch (SHAPE[id]) {
    case 1:
      return meta === 2 ? [[0, 0, 0, 1, 1, 1]] : meta === 1 ? [[0, 0.5, 0, 1, 1, 1]] : [[0, 0, 0, 1, 0.5, 1]];
    case 2: {
      const up = meta & 4;
      const [a, b, c, d] = STAIR_BACK[meta & 3];
      return up
        ? [
            [0, 0.5, 0, 1, 1, 1],
            [a, 0, b, c, 0.5, d],
          ]
        : [
            [0, 0, 0, 1, 0.5, 1],
            [a, 0.5, b, c, 1, d],
          ];
    }
    case 3:
    case 4: {
      const wall = SHAPE[id] === 3;
      const lo = wall ? sx16(5) : sx16(7);
      const hi = wall ? sx16(11) : sx16(9);
      const top = wall ? sx16(13) : 1;
      const px = connects(id, at(x + 1, y, z));
      const nx = connects(id, at(x - 1, y, z));
      const pz = connects(id, at(x, y, z + 1));
      const nz = connects(id, at(x, y, z - 1));
      const out = wall ? [[sx16(4), 0, sx16(4), sx16(12), 1, sx16(12)]] : [[lo, 0, lo, hi, 1, hi]];
      if (!wall && !px && !nx && !pz && !nz) return [[0, 0, lo, 1, 1, hi]]; // a pane on its own spans the block
      if (px) out.push([hi, 0, lo, 1, top, hi]);
      if (nx) out.push([0, 0, lo, lo, top, hi]);
      if (pz) out.push([lo, 0, hi, hi, top, 1]);
      if (nz) out.push([lo, 0, 0, hi, top, lo]);
      return out;
    }
    case 5:
      return [[0, 0, 0, 1, sx16(1), 1]];
    case 6: {
      // meta: (meta & 3) which way it faces, 4 open, 8 the top half of a door or a trapdoor hung from the top
      const m = MODEL[id];
      if (!m) return [[0, 0, 0, 1, 1, 1]];
      if (m.stages) return turned(m.stages[(meta >> 2) & 3], meta & 3);
      return turned(
        (meta & 4 || (m.lid && lidsUp.size && lidsUp.has(`${x},${y},${z}`))) && m.open
          ? m.open
          : meta & 8 && m.head
            ? m.head
            : m.boxes,
        meta & 3,
        meta & 8 && m.flip,
      );
    }
    case 7: {
      // a fence: a post, and two rails to each neighbour it joins
      const out = [[sx16(6), 0, sx16(6), sx16(10), 1, sx16(10)]];
      const a = sx16(7);
      const b = sx16(9);
      const rails = (x0, z0, x1, z1) => {
        out.push([x0, sx16(6), z0, x1, sx16(9), z1], [x0, sx16(12), z0, x1, sx16(15), z1]);
      };
      if (connects(id, at(x + 1, y, z))) rails(sx16(10), a, 1, b);
      if (connects(id, at(x - 1, y, z))) rails(0, a, sx16(6), b);
      if (connects(id, at(x, y, z + 1))) rails(a, sx16(10), b, 1);
      if (connects(id, at(x, y, z - 1))) rails(a, 0, b, sx16(6));
      return out;
    }
    default:
      return [[0, 0, 0, 1, 1, 1]];
  }
}

// Things that stand on what's below them, and so come down to the top of a half slab: machines, furniture, circuit
// parts, wires, carpets, plants. Not full blocks, what joins its neighbours (walls, fences, pipes), what hangs
// (doors, ladders) or machines with turning parts, which are drawn where they are.
function sits(b, id) {
  const m = MODEL[id];
  return (
    b.cross ||
    SHAPE[id] === 5 ||
    (SHAPE[id] === 6 && !(m.door || m.wall || m.gate || m.flip)) ||
    (['parts', 'wire', 'plate'].includes(b.form) && !b.plumb && b.mod !== 'machines')
  );
}

/** How far down the block at (x, y, z) is drawn: half a block on a half slab, or on something that's half a block down itself (a screen on a computer). */
export function sunk(x, y, z, at = getBlock, metaAt = getMeta) {
  for (let id = at(x, y, z); SITS[id] && !(BLOCKS[id].mount && (metaAt(x, y, z) >> 2) & 7);) {
    const shelf = MODEL[id]?.shelf;
    id = at(x, --y, z);
    if (shelf && SHAPE[id] !== 1) return 0;
    if (SHAPE[id] === 1) return metaAt(x, y, z) === 0 ? 0.5 : 0;
    // a block that's only half as high itself (the computer's bus)
    if (BLOCKS[id].half) return 0.5 + (SITS[id] ? sunk(x, y, z, at, metaAt) : 0);
  }
  return 0;
}

/** Trapdoors side by side, turned the same way, are one wide door: which way the next one is from a trapdoor with this meta, along its hinge. */
export const hingeAxis = meta => (meta & 1 ? [0, 0, 1] : [1, 0, 0]);

/** Whether this trapdoor's door carries on to the one before it along its hinge (1), the one after it (2) or both (3). */
export function doorJoins(id, meta, x, y, z, at = getBlock, metaAt = getMeta) {
  if (!MODEL[id]?.flip) return 0;
  const [dx, , dz] = hingeAxis(meta);
  const same = s => at(x + s * dx, y, z + s * dz) === id && metaAt(x + s * dx, y, z + s * dz) === meta;
  return (same(-1) ? 1 : 0) | (same(1) ? 2 : 0);
}

/** What a mod's part is fixed to: 0 the floor, 1-4 the wall to its north, east, south or west, 5 the ceiling. */
export const mountOf = (def, meta) => (def.mount ? (meta >> 2) & 7 : 0);

/** The boxes a model is made of: some look different when they hang on a wall. */
export const isHung = (def, meta) => {
  const m = def.hung ? mountOf(def, meta) : 0;
  return m > 0 && m < 5;
};

/** A direction of a part standing on the floor, turned to where it points when it's fixed to m; and back again. */
export const mountTurn = (m, [x, y, z]) =>
  m === 0
    ? [x, y, z]
    : m === 1
      ? [x, -z, y]
      : m === 2
        ? [-y, -z, x]
        : m === 3
          ? [-x, -z, -y]
          : m === 4
            ? [y, -z, -x]
            : [x, -y, -z];

export const mountBack = (m, v) =>
  [
    [1, 0, 0],
    [0, 1, 0],
    [0, 0, 1],
  ].map(e => {
    const r = mountTurn(m, e);
    return r[0] * v[0] + r[1] * v[1] + r[2] * v[2] + 0;
  });

/** Turn the points pushed onto pos since index from, about the middle of the block at (x, y, z), to how they sit when fixed to m. */
export function mountPoints(m, pos, from, x, y, z, end = pos.length) {
  if (m)
    for (let i = from; i < end; i += 3) {
      const p = mountTurn(m, [pos[i] - x - 0.5, pos[i + 1] - y - 0.5, pos[i + 2] - z - 0.5]);
      pos[i] = p[0] + x + 0.5;
      pos[i + 1] = p[1] + y + 0.5;
      pos[i + 2] = p[2] + z + 0.5;
    }
}

/** The box round a mod's part or wire, for aiming at it: [x0, y0, z0, x1, y1, z1] in block units. */
export function formBox(def, meta) {
  let b = [0, 0, 0, 1, 1, 1];
  if (def.form === 'wire') b = [1 / 16, 0, 1 / 16, 15 / 16, 2 / 16, 15 / 16];
  else if (def.form === 'plate') b[4] = (def.height || 3) / 16;
  else if (def.form === 'pipe') b = [4 / 16, 4 / 16, 4 / 16, 12 / 16, 12 / 16, 12 / 16];
  else if (def.form === 'parts') {
    b = [16, 16, 16, 0, 0, 0];
    for (const p of isHung(def, meta) ? def.hung : def.parts)
      for (let k = 0; k < 3; k++) {
        b[k] = Math.min(b[k], p.box[k]);
        b[k + 3] = Math.max(b[k + 3], p.box[k + 3]);
      }
    b = b.map(v => v / 16);
    if (def.facing) for (let i = 0; i < (meta & 3); i++) b = [1 - b[5], b[1], b[0], 1 - b[2], b[4], b[3]];
  }
  const m = mountOf(def, meta);
  if (!m) return b;
  const p = mountTurn(m, [b[0] - 0.5, b[1] - 0.5, b[2] - 0.5]);
  const q = mountTurn(m, [b[3] - 0.5, b[4] - 0.5, b[5] - 0.5]);
  return [0, 1, 2].map(k => Math.min(p[k], q[k]) + 0.5).concat([0, 1, 2].map(k => Math.max(p[k], q[k]) + 0.5));
}

/** The meta a shaped block gets when placed: which half of a slab, which way stairs face (away from you, so you walk up). */
export function placeMeta(id, hit, yaw) {
  const s = SHAPE[id];
  if (!s) return 0;
  const fy = hit.point.y - Math.floor(hit.point.y);
  const upper = hit.normal[1] === -1 || (hit.normal[1] === 0 && fy > 0.5);
  if (s === 1) return upper ? 1 : 0;
  if (s === 6) {
    const m = MODEL[id];
    const n = hit.normal;
    // its back against the wall you clicked
    if (m?.wall && n[1] === 0) return n[2] === 1 ? 0 : n[0] === -1 ? 1 : n[2] === -1 ? 2 : 3;
    const dx = -Math.sin(yaw);
    const dz = -Math.cos(yaw);
    // its back away from you: a chair faces you
    const f = Math.abs(dx) > Math.abs(dz) ? (dx > 0 ? 1 : 3) : dz > 0 ? 2 : 0;
    return f | ((m?.flip && upper) || m?.stands ? 8 : 0);
  }
  if (s === 2) {
    const dx = -Math.sin(yaw);
    const dz = -Math.cos(yaw); // the way you are looking
    const f = Math.abs(dx) > Math.abs(dz) ? (dx > 0 ? 1 : 3) : dz > 0 ? 2 : 0;
    return f | (upper ? 4 : 0);
  }
  return 0;
}

// Little pictures for generated items, coloured from one real colour.
const ICON_ROWS = {
  dye: [
    '',
    '',
    '......oooo',
    '......oOOo',
    '......oooo',
    '.......gg',
    '......gggg',
    '.....gwhccg',
    '....gwcccccg',
    '....ghcccccdg'.slice(0, 12),
    '....gcccccdg',
    '....gccccddg',
    '.....gccddg',
    '......gggg',
  ],
  plate: [
    '',
    '',
    '',
    '',
    '',
    '...hhhhhhhhhh',
    '..hccccccccch',
    '.hcccccccccd',
    '.hccccccccdd',
    '.ccccccccddd',
    '.dddddddddd',
  ],
  rod: [
    '',
    '',
    '............hh',
    '...........hcd',
    '..........hcd',
    '.........hcd',
    '........hcd',
    '.......hcd',
    '......hcd',
    '.....hcd',
    '....hcd',
    '...hcd',
    '..hcd',
    '..dd',
  ],
  wire: [
    '',
    '',
    '....hhhhhh',
    '...hc....ch',
    '..hc.hhhh.ch',
    '..c.hc..ch.c',
    '..c.c.hh.c.c',
    '..c.c.cd.c.c',
    '..c.d....c.d',
    '..dc.dddd.cd',
    '...dc....cd',
    '....dddddd',
  ],
  nails: [
    '',
    '',
    '..hhh....hhh',
    '..ccd....ccd',
    '...c......c',
    '...c......c',
    '...c..hhh.c',
    '...c..ccd.c',
    '...d...c..d',
    '.......c',
    '.......c',
    '.......d',
  ],
  door: [
    '',
    '....dddddddd',
    '....dhcchccd',
    '....dhcchccd',
    '....dddddddd',
    '....dhcchccd',
    '....dhcchccd',
    '....dhcchcgd',
    '....dhcchccd',
    '....dddddddd',
    '....dhcchccd',
    '....dhcchccd',
    '....dhcchccd',
    '....dhcchccd',
    '....dddddddd',
  ],
  ladder: [
    '',
    '...hd....hd',
    '...hd....hd',
    '...hcccccchd',
    '...hddddddhd',
    '...hd....hd',
    '...hcccccchd',
    '...hddddddhd',
    '...hd....hd',
    '...hcccccchd',
    '...hddddddhd',
    '...hd....hd',
    '...hcccccchd',
    '...hddddddhd',
    '...hd....hd',
  ],
  lantern: [
    '',
    '.......dd',
    '......d..d',
    '.......dd',
    '.....hhhhhh',
    '.....dyyyyd',
    '.....dyYYyd',
    '.....dyYYyd',
    '.....dyYYyd',
    '.....dyyyyd',
    '.....hhhhhh',
    '......dddd',
  ],
  bed: [
    '',
    '',
    '',
    '',
    '',
    '.OO',
    '.OOwwww',
    '.OOwwwwccccccc',
    '.OOwwwwccccccch',
    '.OOcccccccccccd',
    '.OOdddddddddddd',
    '.OOOOOOOOOOOOOO',
    '.OO.........OO',
    '.oo.........oo',
  ],
  bedroll: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '.wwww',
    '.wwwwhhhhhhhhh',
    '.wwwccccccccccd',
    '.dcccccccccccdd',
    '.kkkkkkkkkkkkkk',
  ],
  chest: [
    '',
    '',
    '',
    '..dddddddddddd',
    '..dhhhhhhhhhhd',
    '..dccccccccccd',
    '..dccccccccccd',
    '..kkkkkkggkkkk',
    '..dccccggccccd',
    '..dccccccccccd',
    '..dccccccccccd',
    '..dccccccccccd',
    '..dccccccccccd',
    '..dddddddddddd',
  ],
  grain: [
    '',
    '....h..h..h',
    '...hch.hc.hc',
    '...cdc.cd.cd',
    '....cd.cdc.d',
    '....cd..cd.c',
    '.....c..c..c',
    '.....c..c.c',
    '......c.cc',
    '......cccc',
    '......oooo',
    '......cccc',
    '.....c.cc.c',
    '....c..cc..c',
    '...c...cc...c',
  ],
  round: [
    '',
    '',
    '',
    '.......GG',
    '.....GGGGG',
    '....hcGcGcc',
    '...hhccccccd',
    '..hhcccccccdd',
    '..hccccccccdd',
    '..ccccccccddd',
    '..cccccccdddd',
    '...ccccccddd',
    '....cccdddd',
    '.....dddd',
  ],
  pod: [
    '',
    '',
    '',
    '',
    '',
    '...........GG',
    '.........hhcG',
    '.......hhcccd',
    '.....hhchcdd',
    '...hhcchcdd',
    '..hchccdd',
    '..ccdd',
    '..dd',
  ],
  cob: [
    '',
    '..........GG',
    '.........GGG',
    '........hhcG',
    '.......hchcG',
    '......hchcdG',
    '.....hchcdG',
    '....hchcdG',
    '...hchcdG',
    '..GchcdG',
    '.GGcdG',
    'GG.GG',
    'G',
  ],
  seeds: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '....h...h',
    '...cd.h.cd..h',
    '......cd...cd',
    '..h......h',
    '.cd..h..cd',
    '.....cd...h',
    '.........cd',
  ],
  sack: [
    '',
    '',
    '.....oooooo',
    '......oOOo',
    '.....OOOOOO',
    '....OOOOOOOO',
    '...OOOccccOOO',
    '...OOcchhcOOO',
    '...OOcccccOOO',
    '...OOOccccOOO',
    '...OOOOOOOOOO',
    '...OOOOOOOOOo',
    '....OOOOOOOo',
    '.....oooooo',
  ],
  loaf: [
    '',
    '',
    '',
    '',
    '',
    '',
    '....hhhhhhh',
    '..hhccccccchh',
    '.hccchccchcccd',
    '.hcchcccchcccd',
    '.ccccccccccccdd',
    '.cccccccccccddd',
    '..dddddddddddd',
  ],
  bowl: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '..hhhhhhhhhhhh',
    '.hccccccccccccd',
    '.OcccccchcccccO',
    '.OOOOOOOOOOOOOo',
    '..OOOOOOOOOOOo',
    '...OOOOOOOOOo',
    '.....ooooooo',
  ],
  pie: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '...hhhhhhhhhh',
    '..hcccchcccchh',
    '.hccchccccchccd',
    '.OccccccccccccO',
    '.OOOOOOOOOOOOOo',
    '..ooooooooooooo',
  ],
  cake: [
    '',
    '',
    '',
    '',
    '',
    '...wwwwwwwwww',
    '..wwwwwwwwwwww',
    '..cccccccccccd',
    '..wwwwwwwwwwwd',
    '..cccccccccccd',
    '..cccccccccccd',
    '..dddddddddddd',
  ],
  egg: [
    '',
    '',
    '',
    '',
    '......hhh',
    '.....hhccc',
    '....hcccccd',
    '....hcccccd',
    '...hccccccdd',
    '...hccccccdd',
    '...cccccccdd',
    '....ccccddd',
    '.....dddd',
  ],
  pail: [
    '',
    '',
    '',
    '....kkkkkk',
    '...k......k',
    '..OOOOOOOOOO',
    '..OccccccccO',
    '..kkkkkkkkkk',
    '..OOOOOOOOOO',
    '...OOOOOOOO',
    '...kkkkkkkk',
    '...OOOOOOOO',
    '....oooooo',
  ],
  dough: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '.....hhhhh',
    '...hhcccccch',
    '..hcccccccccd',
    '..cccccccccdd',
    '...dddddddd',
  ],
  sandwich: [
    '',
    '',
    '',
    '',
    '',
    '',
    '..hhhhhhhhhhh',
    '.cccccccccccccd',
    '.GGGGGGGGGGGGGG',
    '.oooooooooooooo',
    '.cccccccccccccd',
    '..dddddddddddd',
  ],
  fried_egg: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '....wwwww',
    '..wwwwwwwww',
    '.wwwwyyywwww',
    '.wwwyYyyywww',
    '..wwwyyywww',
    '...wwwwwww',
  ],
  powder: [
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '.......hhh',
    '.....hhcccch',
    '....hcccccccd',
    '...hccccccccdd',
    '..hcccccccccddd',
    '.cccccccccccdddd',
  ],
};

function specIcon(spec) {
  // a picture copied from another item with its colours changed (content.py icon_from)
  if (spec.rows) return [spec.rows, spec.pal];
  const c = [1, 3, 5].map(i => parseInt((spec.color || '#888888').slice(i, i + 2), 16));
  const k = (m, add = 0) => c.map(v => Math.max(0, Math.min(255, v * m + add)));
  return [
    ICON_ROWS[spec.pattern] || ICON_ROWS.powder,
    {
      c: k(1),
      h: k(1.15, 30),
      d: k(0.7),
      g: [190, 210, 220],
      w: [255, 255, 255],
      o: [110, 78, 48],
      O: [150, 110, 70],
      k: [62, 62, 70],
      y: [255, 196, 90],
      Y: [255, 238, 170],
      G: [84, 150, 62],
    },
  ];
}

/** What a block gives when broken: [[item, count], ...]. drops: [[item, min, max, chance], ...]; none = the block itself. */
export function dropsOf(b) {
  if (b.drops === undefined || b.drops === null) return b.drops === null ? [] : [[b.name, 1]];
  const out = [];
  for (const [item, lo, hi, chance] of b.drops)
    if (rand() < chance) {
      const n = lo + Math.floor(rand() * (hi - lo + 1));
      if (n) out.push([item, n]);
    }
  return out;
}

/** Does the item `have` fill a recipe slot asking for `want`? Exactly, or through a tag (any planks for planks). */
export const fits = (want, have) => want === have || (!!have && !!ITEMS[have]?.tags?.includes(want));

export function matchRecipe(grid, size) {
  let minX = size;
  let minY = size;
  let maxX = -1;
  let maxY = -1;
  const items = [];
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const s = grid[y * size + x];
      if (!s) continue;
      items.push(s.item);
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minY = Math.min(minY, y);
      maxY = Math.max(maxY, y);
    }
  if (!items.length) return null;
  const w = maxX - minX + 1;
  const h = maxY - minY + 1;
  for (const strict of [true, false]) {
    // a recipe naming the exact items wins over one matching through tags
    const ok2 = strict ? (a, b) => a === b : fits;
    for (const r of RECIPES) {
      if (r.station) continue; // made at a workstation
      if (r.shapeless) {
        if (r.shapeless.length !== items.length) continue;
        const left = [...items];
        if (
          [...r.shapeless]
            .sort((a, b) => (a === 'planks' || a === 'log') - (b === 'planks' || b === 'log'))
            .every(want => {
              const k = left.findIndex(hv => ok2(want, hv));
              if (k < 0) return false;
              left.splice(k, 1);
              return true;
            })
        )
          return r;
        continue;
      }
      const ph = r.pattern.length;
      const pw = Math.max(...r.pattern.map(row => row.length));
      if (ph !== h || pw !== w) continue;
      for (const mirror of [false, true]) {
        // a pattern also works mirrored left to right
        let ok = true;
        for (let y = 0; y < h && ok; y++)
          for (let x = 0; x < w; x++) {
            const want = r.pattern[y][mirror ? w - 1 - x : x] ?? null;
            const cell = grid[(minY + y) * size + minX + x];
            if (want === null ? cell : !ok2(want, cell ? cell.item : null)) {
              ok = false;
              break;
            }
          }
        if (ok) return r;
      }
    }
  }
  return null;
}

// ----- the game tells the rest of the browser about changes through these -----
export const hooks = {
  chunkDirty(_ch) {}, // a chunk's blocks changed and it needs redrawing
  conduit(_x, _y, _z) {}, // a conduit or a cover plate changed
  light(_x, _y, _z, _id) {}, // a light-giving block appeared or disappeared
  blockChange(_x, _y, _z, _from, _to, _meta, _cause) {}, // cause: 'player' | 'script' | 'net'
  chunkReady(_ch) {}, // a chunk arrived from the server
  chunkReplaced(_old) {}, // a chunk was replaced by a newer copy
  error(msg) {
    console.warn(msg);
  },
  // is the player allowed to do this now? The tutorial says no to all but what it's showing (tutorial.js)
  may(_what, _on) {
    return true;
  },
  use(_x, _y, _z) {}, // right-click on a block whose rule runs on the server (net.js sends it)
  api: null,
};

// ----- chunks, sent by the server -----
export const chunks = new Map(); // "cx,cz" -> chunk
export const key = (cx, cz) => cx + ',' + cz;
export const getChunk = (cx, cz) => chunks.get(key(cx, cz));

export function getBlock(x, y, z) {
  if (y < 0) return B.bedrock;
  if (y >= HEIGHT) return 0;
  const ch = chunks.get(key(x >> 4, z >> 4));
  return ch ? ch.data[(x & 15) + (z & 15) * CHUNK + y * LAYER] : 0;
}

export function getMeta(x, y, z) {
  if (y < 0 || y >= HEIGHT) return 0;
  const ch = chunks.get(key(x >> 4, z >> 4));
  return ch ? ch.meta[(x & 15) + (z & 15) * CHUNK + y * LAYER] : 0;
}

export const blockAtPos = (x, y, z) => getBlock(Math.floor(x), Math.floor(y), Math.floor(z));

export function topAt(x, z) {
  const ch = getChunk(x >> 4, z >> 4);
  return ch ? ch.top[(x & 15) + (z & 15) * CHUNK] : 0;
}

const PLAINS = { key: 'plains', name: 'Plains', animals: [], precip: 'rain' };

export function biomeAtPos(x, z) {
  const ch = getChunk(Math.floor(x) >> 4, Math.floor(z) >> 4);
  return ch
    ? BIOMES[ch.biome[(Math.floor(x) & 15) + (Math.floor(z) & 15) * CHUNK]]
    : BIOMES.find(b => b.key === 'plains') || PLAINS;
}

/** What the browser knows of a column: ground height, temperature (0..1) and biome index. Columns of chunks that
 *  haven't arrived read as sea level. */
export function columnInfo(x, z) {
  const ch = getChunk(x >> 4, z >> 4);
  const col = (x & 15) + (z & 15) * CHUNK;
  if (!ch) return { h: SEA, t: 0.5, biome: 7 };
  return { h: ch.top[col], t: ch.temp[col] / 255, biome: ch.biome[col] };
}

/** A chunk from the server: 'C', cx, cz (int32), then zlib of ids (16-bit), meta, biomes, colours and temperatures. */
export async function receiveChunk(buf) {
  const v = new DataView(buf);
  const cx = v.getInt32(1, true);
  const cz = v.getInt32(5, true);
  const body = new Uint8Array(
    await new Response(new Blob([buf.slice(9)]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer(),
  );
  const n = LAYER * HEIGHT;
  const ch = {
    cx,
    cz,
    data: new Uint16Array(body.buffer.slice(body.byteOffset, body.byteOffset + 2 * n)),
    meta: body.slice(2 * n, 3 * n),
    biome: body.slice(3 * n, 3 * n + LAYER),
    tint: new Float32Array(LAYER * 9),
    temp: body.slice(3 * n + LAYER + LAYER * 9, 3 * n + LAYER * 11),
    top: new Uint8Array(LAYER),
    generated: true,
    dirty: true,
    mesh: null,
    water: null,
    maxY: 0,
  };
  const tint = body.subarray(3 * n + LAYER, 3 * n + LAYER + LAYER * 9);
  // colours arrive as sRGB; drawing uses linear
  for (let i = 0; i < tint.length; i++) ch.tint[i] = Math.pow(tint[i] / 255, 2.2);
  for (let col = 0; col < LAYER; col++) {
    let y = HEIGHT - 1;
    while (y > 0 && !ch.data[col + y * LAYER]) y--;
    ch.top[col] = y;
    if (y > ch.maxY) ch.maxY = y;
  }
  return ch;
}

/** Put a received chunk in place (replacing any older copy) and tell the renderer. */
export function addChunk(ch) {
  const old = chunks.get(key(ch.cx, ch.cz));
  if (old && old !== ch) hooks.chunkReplaced(old); // a second copy (asked for again): the old one's drawing goes
  chunks.set(key(ch.cx, ch.cz), ch);
  for (let i = 0; i < ch.data.length; i++) {
    // lights in the new chunk
    const id = ch.data[i];
    if (id && (BLOCKS[id].light || BLOCKS[id].map)) {
      const col = i % LAYER;
      hooks.light(ch.cx * CHUNK + (col & 15), (i / LAYER) | 0, ch.cz * CHUNK + (col >> 4), id);
    }
  }
  // A new chunk is drawn once all its neighbours are here, so neighbours already drawn never depend on it, unless it
  // replaces an older copy. Then they are redrawn too, in the renderer's own time (not all in this frame).
  if (old)
    for (let dz = -1; dz <= 1; dz++)
      for (let dx = -1; dx <= 1; dx++) {
        const n = getChunk(ch.cx + dx, ch.cz + dz);
        if (n) n.dirty = true;
      }
  hooks.chunkReady(ch);
}

// ----- conduits (a wire through a solid block) and cover plates (a plug point with a name, on a side of one). The
// block itself stays what it is -----

// 'x,y,z' -> { x, y, z, o: the sides a wire comes out of, a bit for each of DIRS6, p: { side: [name, turn] }, w:
// power cable }
export const conduits = new Map();
export const conduitsIn = new Map(); // chunk key -> the ones in it
export const cell = (x, y, z) => `${x},${y},${z}`;

/** Whether a wire can go through this kind of block (as World.takes_conduit). */
export const takesConduit = id => {
  const b = BLOCKS[id];
  return (
    !!id &&
    !!OPAQUE[id] &&
    !!SOLID[id] &&
    !b.usable &&
    !b.station &&
    !b.container &&
    b.name !== 'crafting_table' &&
    b.name !== 'bedrock'
  );
};

/** Is there a wire coming out of this side of the block? */
export const opens = (x, y, z, side) => {
  const c = conduits.size && conduits.get(cell(x, y, z));
  return !!c && !!((c.o >> side) & 1);
};

function redraw(x, y, z) {
  const lx = x & 15;
  const lz = z & 15;
  for (const [dx, dz] of [
    [0, 0],
    [lx === 0 ? -1 : lx === 15 ? 1 : 0, 0],
    [0, lz === 0 ? -1 : lz === 15 ? 1 : 0],
  ]) {
    const n = getChunk((x >> 4) + dx, (z >> 4) + dz);
    if (n && !n.dirty) {
      n.dirty = true;
      hooks.chunkDirty(n);
    }
  }
}

export function setConduit([x, y, z], v) {
  const k = cell(x, y, z);
  const ck = key(x >> 4, z >> 4);
  const old = conduits.get(k);
  const there = conduitsIn.get(ck) || conduitsIn.set(ck, new Set()).get(ck);
  if (old) {
    conduits.delete(k);
    there.delete(old);
  }
  if (v && (v[0] || v[1])) {
    const c = { x, y, z, o: v[0], p: v[1] || {}, w: !!v[2], lit: old?.lit || false };
    conduits.set(k, c);
    there.add(c);
  }
  redraw(x, y, z);
  hooks.conduit(x, y, z);
}

export function setConduits(all, lit) {
  conduits.clear();
  conduitsIn.clear();
  for (const [k, v] of Object.entries(all || {})) setConduit(k.split(',').map(Number), v);
  lightConduits(lit || [], []);
}

export function lightConduits(on, off) {
  for (const [list, v] of [
    [on, true],
    [off, false],
  ])
    for (const at of list) {
      const c = conduits.get(cell(...at));
      if (c && c.lit !== v) {
        c.lit = v;
        redraw(...at);
      }
    }
}

/** What a player does to one side of a block, as World.fit: the new [open sides, plates]. */
export function fitted(c, side, op, turn = 0) {
  let o = c?.o || 0;
  const p = { ...(c?.p || {}) };
  if (op === 'open') o = o ? o ^ (1 << side) : (1 << side) | (1 << (side ^ 1));
  else if (op === 'plate') p[side] ??= ['', turn];
  else if (p[side]) delete p[side];
  else if ((o >> side) & 1) o ^= 1 << side;
  else o = 0;
  return [o, ...(Object.keys(p).length || c?.w ? [p] : []), ...(c?.w ? [1] : [])];
}

/** Which way a plate's own right and top point, and out from the block. turn: for the ones on a floor or a ceiling, the way the player looked (0 north, 1 east...). */
export function plateAxes(side, turn = 0) {
  const n = DIRS6[side];
  const [a, b] = [
    [0, -1],
    [1, 0],
    [0, 1],
    [-1, 0],
  ][turn & 3];
  const u = n[1] ? [a * n[1], 0, b * n[1]] : [0, 1, 0];
  return { n, u, r: [u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0]] };
}

// ----- changing blocks -----
export let currentCause = 'script';

// who is changing blocks right now: 'player' | 'script' | 'net'
export function setCause(c) {
  currentCause = c;
}

export function setBlock(x, y, z, id, meta = 0) {
  if (!(y >= 0 && y < HEIGHT) || !Number.isFinite(x) || !Number.isFinite(z) || BLOCKS[id] === undefined) return false;
  const cx = x >> 4;
  const cz = z >> 4;
  const ch = getChunk(cx, cz);
  if (!ch) return false;
  const lx = x & 15;
  const lz = z & 15;
  const col = lx + lz * CHUNK;
  const i = col + y * LAYER;
  const old = ch.data[i];
  if (old === id && ch.meta[i] === meta) return true;
  ch.data[i] = id;
  ch.meta[i] = meta;
  if (y > ch.maxY) ch.maxY = y;
  if (id && y > ch.top[col]) ch.top[col] = y;
  else if (!id && y === ch.top[col]) {
    let t = y;
    while (t > 0 && !ch.data[col + t * LAYER]) t--;
    ch.top[col] = t;
  }
  for (let dz = -1; dz <= 1; dz++)
    for (let dx = -1; dx <= 1; dx++) {
      if (dx && lx !== (dx < 0 ? 0 : 15)) continue;
      if (dz && lz !== (dz < 0 ? 0 : 15)) continue;
      const n = getChunk(cx + dx, cz + dz);
      if (n) {
        n.dirty = true;
        hooks.chunkDirty(n);
      }
    }
  if (BLOCKS[old].light || BLOCKS[id].light || BLOCKS[old].map || BLOCKS[id].map) hooks.light(x, y, z, id);
  if (old !== id && conduits.size && conduits.has(cell(x, y, z)) && !takesConduit(id)) setConduit([x, y, z], null);
  hooks.blockChange(x, y, z, old, id, meta, currentCause);
  return true;
}
