// BlockLab's own pixel style: a limited palette and its own block designs (clover grass, a straight turf
// band on grass sides, layered-rock stone, pebbled dirt, rippled sand, knotted logs, scaled leaves).
// Each tile is drawn pixel by pixel, then copied into the atlas with a 2-pixel padded border so
// mipmapped textures don't bleed into their neighbours.
// Tiles marked "neutral" are drawn in greys and coloured per biome at mesh time.
import * as THREE from 'three';
import { mulberry32 } from './engine.js';

// 1536 texture slots in the atlas; generated materials and mods use the spare ones
export const S = 16;
export const GUT = 8;
export const CELL = S + GUT * 2;
export const COLS = 32;
export const ROWS = 48;
export const atlasCanvas = document.createElement('canvas');
atlasCanvas.width = CELL * COLS;
atlasCanvas.height = CELL * ROWS;
const actx = atlasCanvas.getContext('2d');
export const T = {};
export let tileCount = 0;
const c255 = v => Math.max(0, Math.min(255, v | 0));
export const rgb = (c, k = 1) => `rgb(${c255(c[0] * k)},${c255(c[1] * k)},${c255(c[2] * k)})`;
export const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];

export const each = f => {
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) f(x, y);
};

const tileTmp = document.createElement('canvas');
tileTmp.width = tileTmp.height = S;
const tctx = tileTmp.getContext('2d', { willReadFrequently: true });
// One colour grade over every tile: softer contrast, lighter, and a little cooler.
const GRADE = { contrast: 0.8, lift: 0.14, r: 0.95, g: 0.99, b: 1.03, bAdd: 8 };
const WARM = new Set(['planks', 'log_side', 'log_top', 'table_top', 'table_side', 'bedroll_side', 'birch_side']);

function grade(g, name) {
  const d = g.getImageData(0, 0, S, S);
  const p = d.data;
  let sum = 0;
  let n = 0;
  for (let k = 0; k < p.length; k += 4)
    if (p[k + 3]) {
      sum += p[k] * 0.3 + p[k + 1] * 0.59 + p[k + 2] * 0.11;
      n++;
    }
  // plants and other cut-out sprites keep more of their colour
  if (!n) return;
  const m = sum / n;
  const sprite = n < S * S;
  const con = sprite ? 0.95 : GRADE.contrast;
  const lift = sprite ? 0.06 : GRADE.lift;
  for (let k = 0; k < p.length; k += 4) {
    if (!p[k + 3]) continue;
    for (let c = 0; c < 3; c++) {
      let v = m + (p[k + c] - m) * con;
      v += (255 - v) * lift;
      p[k + c] = v;
    }
    const w = WARM.has(name) ? 0.25 : 1; // how much of the cool shift to apply
    p[k] = p[k] * (1 - (1 - GRADE.r) * w);
    p[k + 1] = p[k + 1] * (1 - (1 - GRADE.g) * w);
    p[k + 2] = Math.min(255, p[k + 2] * (1 + (GRADE.b - 1) * w) + GRADE.bAdd * w);
  }
  g.putImageData(d, 0, 0);
}

// copy a 16x16 image into atlas cell i, wrapped into its gutter
function putTile(i, src, sx = 0, sy = 0) {
  const cx = (i % COLS) * CELL;
  const cy = Math.floor(i / COLS) * CELL;
  const G = GUT;
  const a = actx;
  tctx.clearRect(0, 0, S, S);
  tctx.drawImage(src, sx, sy, S, S, 0, 0, S, S);
  a.clearRect(cx, cy, CELL, CELL);
  a.save();
  a.beginPath();
  a.rect(cx, cy, CELL, CELL);
  a.clip();
  for (let dy = -1; dy <= 1; dy++)
    for (let dx = -1; dx <= 1; dx++) a.drawImage(tileTmp, cx + G + dx * S, cy + G + dy * S);
  a.restore();
}

const tileNames = []; // tile index -> name, in texture-pack order

// opts.raw: hand-drawn, skip the colour grade
export function tile(name, draw, opts = {}) {
  const i = tileCount++;
  T[name] = i;
  tileNames[i] = name;
  tctx.clearRect(0, 0, S, S);
  tctx.save();
  draw(tctx, mulberry32(i * 7919 + 17));
  tctx.restore();
  tctx.globalAlpha = 1;
  if (!opts.raw) grade(tctx, name);
  const keep = document.createElement('canvas');
  keep.width = keep.height = S;
  keep.getContext('2d').drawImage(tileTmp, 0, 0);
  putTile(i, keep);
}

/** A place kept for a tile that's drawn by hand (HAND_TILES, below). */
function slot(name) {
  T[name] = tileCount;
  tileNames[tileCount++] = name;
}

const tileUVs = [];

// [u0, v0, u1, v1] of a tile's drawn area (v0 = bottom)
export function tileUV(t) {
  if (tileUVs[t]) return tileUVs[t];
  const W = CELL * COLS;
  const H = CELL * ROWS;
  const x = (t % COLS) * CELL + GUT;
  const y = Math.floor(t / COLS) * CELL + GUT;
  const e = 0.02;
  return (tileUVs[t] = [(x + e) / W, 1 - (y + S - e) / H, (x + S - e) / W, 1 - (y + e) / H]);
}

// ----- pixel helpers -----
export const TAU = Math.PI * 2;
export const pick = (r, list) => list[(r() * list.length) | 0];
const ri = (r, n) => (r() * n) | 0;
export const wrap = v => ((v % S) + S) % S;

export function px(g, x, y, c) {
  g.fillStyle = c;
  g.fillRect(wrap(x), wrap(y), 1, 1);
}

export function fill(g, c) {
  g.fillStyle = c;
  g.fillRect(0, 0, S, S);
}

function speckle(g, r, n, cols) {
  for (let i = 0; i < n; i++) px(g, ri(r, S), ri(r, S), pick(r, cols));
}

// draw a pattern of characters; '.' is see-through
export function sprite(g, rows, pal, ox = 0, oy = 0) {
  rows.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) {
      const c = pal[row[x]];
      if (c) {
        g.fillStyle = c;
        g.fillRect(ox + x, oy + y, 1, 1);
      }
    }
  });
}

// ----- shared painters -----
// Each material has a ramp of 5 tones, darkest first. Shadows lean cooler, highlights lean warmer,
// and everything is lit from the top left. Shapes are drawn as clusters, not single-pixel noise.
export const R = {
  dirt: ['#4a2a2a', '#6b3d32', '#8a5340', '#a86b4e', '#c98b62'],
  turf: ['#1f5a46', '#2f7a4c', '#46994f', '#68b55a', '#9ad36e'],
  stone: ['#40434e', '#5a5e6a', '#767a86', '#9499a3', '#b8bcc4'],
  cobble: ['#383a44', '#52555f', '#6d717c', '#8b8f99', '#b0b4bc'],
  sand: ['#b88a52', '#d0a566', '#e3bd7c', '#efd298', '#f8e7bc'],
  rsand: ['#8f4426', '#b05a32', '#c97342', '#de8e58', '#f0ad78'],
  bark: ['#3e2a20', '#56392a', '#6e4b35', '#876044', '#a07656'],
  wood: ['#74492e', '#93603c', '#ad774a', '#c48f5c', '#dbab76'],
  bush: ['#173f36', '#215643', '#2f7350', '#47925c', '#6db06a'],
  grey: ['#8a8a86', '#a6a6a2', '#bdbdb9', '#d3d3cf', '#ebebe7'], // neutral, tinted per biome
};

// a lit rounded block: highlight top/left, shadow bottom/right, clipped corners
export const lit = (g, x, y, w, h, ramp, base = 2) => {
  for (let j = 0; j < h; j++)
    for (let i = 0; i < w; i++) {
      if ((i === 0 || i === w - 1) && (j === 0 || j === h - 1) && w > 2 && h > 2) continue;
      let k = base;
      if (j === 0 || i === 0) k = base + 1;
      if (j === h - 1 || i === w - 1) k = base - 1;
      if (j === 0 && i > 0 && i < w * 0.5) k = Math.min(4, base + 2);
      px(g, x + i, y + j, ramp[Math.max(0, Math.min(4, k))]);
    }
};

const clump = (g, r, ramp, n, size = [2, 4], base = 2) => {
  for (let i = 0; i < n; i++) {
    const w = size[0] + ri(r, size[1] - size[0] + 1);
    const h = Math.max(2, w - ri(r, 2));
    lit(g, ri(r, S), ri(r, S), w, h, ramp, base);
  }
};

// grass band with a scalloped lower edge (rounded lobes, not drips) and a shadow line
export const turf = (g, r, P, deep = 4) => {
  const lobes = [];
  for (let x = 0; x < S; x++) lobes.push(deep + (Math.sin(((x + 0.5) * Math.PI) / 4) > 0.3 ? 1 : 0));
  for (let x = 0; x < S; x++) {
    const d = lobes[x];
    for (let y = 0; y < d; y++) px(g, x, y, y === 0 ? P[4] : y === 1 ? P[3] : y === d - 1 ? P[1] : P[2]);
    px(g, x, d, '#3a2420'); // dark rim under the grass
  }
  for (let x = ri(r, 3); x < S; x += 3 + ri(r, 2)) {
    px(g, x, 1, P[4]);
    px(g, x + 1, 2, P[3]);
  }
};

// rough rock: overlapping low-contrast lumps, a faint seam, a crack or two
const strata = (g, r, P = R.stone) => {
  fill(g, P[2]);
  for (let i = 0; i < 26; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    px(g, x, y, P[1]);
    px(g, x + 1, y, P[1]);
  }
  for (let i = 0; i < 9; i++) {
    const w = 3 + ri(r, 4);
    const h = 2 + ri(r, 2);
    const x = ri(r, S);
    const y = ri(r, S);
    for (let i2 = 0; i2 < w; i2++) {
      px(g, x + i2, y, P[3]);
      px(g, x + i2, y + h, P[1]);
    }
    px(g, x, y, P[4]);
  }
  const sy = ri(r, S);
  for (let x = 0; x < S; x++) if (r() < 0.7) px(g, x, sy + (x > 8 ? 1 : 0), P[1]);
  for (let i = 0; i < 2; i++) {
    let x = ri(r, S);
    let yy = ri(r, S);
    for (let k = 0; k < 3; k++) {
      px(g, x, yy, P[0]);
      x += r() < 0.5 ? 1 : 0;
      yy++;
    }
  }
};

// four boards: lit top edge, soft grain, a shadow line, one joint per board
const paintPlanks = (g, r, P = R.wood) => {
  for (let b = 0; b < 4; b++) {
    const y0 = b * 4;
    const joint = [11, 4, 13, 7][b];
    for (let x = 0; x < S; x++) {
      px(g, x, y0, P[3]);
      px(g, x, y0 + 1, P[2]);
      px(g, x, y0 + 2, P[2]);
      px(g, x, y0 + 3, P[0]);
    }
    for (let k = 0; k < 2; k++) {
      const gy = y0 + 1 + k;
      const gx = ri(r, S);
      const len = 3 + ri(r, 4);
      for (let i = 0; i < len; i++) px(g, gx + i, gy, P[1]);
    }
    px(g, ri(r, S), y0, P[4]);
    px(g, ri(r, S), y0, P[4]);
    for (let j = 0; j < 3; j++) px(g, joint, y0 + j, P[0]);
    px(g, joint + 1, y0, P[4]);
  }
};

// a small leaf: 3x3 diamond-ish with a lit tip
const leafCluster = (g, x, y, P) => {
  sprite(g, ['.b.', 'bcb', '.a.'], { a: P[1], b: P[2], c: P[3] }, x - 1, y - 1);
  px(g, x - 1, y - 1, P[4]);
};

// foliage: dark gaps behind, lit leaf clusters on top
const paintScales = (g, r, P, berries) => {
  fill(g, P[0]);
  for (let i = 0; i < 30; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    sprite(g, ['bb', 'ab'], { a: P[1], b: P[2] }, x, y);
  }
  for (let i = 0; i < 14; i++) leafCluster(g, ri(r, S), ri(r, S), P);
  if (berries)
    for (let i = 0; i < berries.n; i++) {
      const x = ri(r, S);
      const y = ri(r, S);
      sprite(g, ['hc', 'cd'], { h: berries.hi, c: berries.c, d: berries.d }, x, y);
    }
};

// stone with faceted gem clusters and a sparkle
const paintOre = (g, r, c) => {
  strata(g, r);
  for (let i = 0; i < 3; i++) {
    const x = 1 + ri(r, 12);
    const y = 1 + ri(r, 12);
    sprite(g, ['.ab.', 'abbc', '.bcc', '..c.'], { a: c[0], b: c[1], c: c[2] }, x, y);
  }
  px(g, 3 + ri(r, 10), 3 + ri(r, 10), '#ffffff');
};

const plantStem = (g, x, y0, y1, c) => {
  for (let y = y0; y < y1; y++) px(g, x, y, c);
};

// ----- the tiles -----
for (const n of [
  'grass_top',
  'grass_side',
  'dirt',
  'stone',
  'cobblestone',
  'sand',
  'log_side',
  'log_top',
  'planks',
  'leaves',
])
  slot(n);

// neutral: short wave crests with a soft shadow under each
tile('water', (g, r) => {
  fill(g, '#dfe4e9');
  for (let i = 0; i < 14; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    px(g, x, y, '#d0d6dc');
    px(g, x + 1, y, '#d0d6dc');
  }
  for (let i = 0; i < 5; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    sprite(g, ['.ww.', 'w..w'], { w: '#ffffff' }, x, y);
    px(g, x + 1, y + 1, '#c2cad2');
    px(g, x + 2, y + 1, '#c2cad2');
  }
});

for (const n of ['snow', 'snow_side']) slot(n);

// ribs with lit ridges and little spines
tile('cactus_side', g => {
  const P = ['#1d5a3c', '#2c7a48', '#3f9852', '#62b45e', '#94d07a'];
  each((x, y) => px(g, x, y, P[[1, 3, 4, 3, 2, 2, 1, 0][(x + 8) % 8 === x % 8 ? x % 8 : 0]]));
  for (let y = 2; y < S; y += 4) {
    px(g, 2, y, '#f6f0e0');
    px(g, 10, y + 2, '#f6f0e0');
  }
});

tile('cactus_top', g => {
  const P = ['#1d5a3c', '#2c7a48', '#3f9852', '#62b45e', '#94d07a'];
  fill(g, P[1]);
  lit(g, 1, 1, 14, 14, P, 2);
  lit(g, 4, 4, 8, 8, P, 3);
  sprite(g, ['.p.', 'pyp', '.p.'], { p: '#f07aa8', y: '#ffe066' }, 6, 6);
});

// pale frame with two glints
tile('glass', g => {
  g.fillStyle = '#d8eef6';
  g.fillRect(0, 0, S, 1);
  g.fillRect(0, 0, 1, S);
  g.fillStyle = '#a8cad8';
  g.fillRect(0, S - 1, S, 1);
  g.fillRect(S - 1, 0, 1, S);
  for (let k = 0; k < 4; k++) px(g, 3 + k, 7 - k, '#ffffff');
  for (let k = 0; k < 2; k++) px(g, 5 + k, 8 - k, '#ffffff');
  for (let k = 0; k < 3; k++) px(g, 10 + k, 13 - k, '#eaf6fb');
});

tile('table_top', (g, r) => {
  paintPlanks(g, r);
  g.fillStyle = R.wood[0];
  g.fillRect(0, 0, S, 1);
  g.fillRect(0, S - 1, S, 1);
  g.fillRect(0, 0, 1, S);
  g.fillRect(S - 1, 0, 1, S);
  // a cutting mat
  g.fillStyle = '#4a3a34';
  g.fillRect(3, 3, 10, 10);
  g.fillStyle = '#6a5a52';
  g.fillRect(4, 4, 8, 8);
  g.fillStyle = '#8a7a70';
  g.fillRect(4, 7, 8, 1);
  g.fillRect(7, 4, 1, 8);
});

tile('table_side', (g, r) => {
  paintPlanks(g, r);
  g.fillStyle = R.wood[0];
  g.fillRect(0, 0, S, 2);
  sprite(
    g,
    ['hhhh', 'HHHH', '.s..', '.s..', '.s..', '.S..'],
    { h: '#b4bdcf', H: '#717b94', s: '#986642', S: '#5e3a28' },
    2,
    5,
  );
  sprite(
    g,
    ['bbbbb', 'bbbbB', 'BBBB.', '...s.', '...S.'],
    { b: '#d6dce6', B: '#8f99b0', s: '#986642', S: '#5e3a28' },
    9,
    5,
  );
});

tile('coal_ore', (g, r) => paintOre(g, r, ['#5a5e70', '#2a2c38', '#15161c']));
tile('iron_ore', (g, r) => paintOre(g, r, ['#ffe6cc', '#e4a47c', '#a0603c']));

tile('bedrock', (g, r) => {
  fill(g, '#2a2d38');
  clump(g, r, ['#15161c', '#22242e', '#3a3e4c', '#525868', '#6a7084'], 9, [2, 5], 2);
});

tile('berry_bush', (g, r) => paintScales(g, r, R.bush, { n: 5, c: '#e0546a', d: '#8e2238', hi: '#ffc0c8' }));

// two rows of big bricks, bevelled
tile('stone_bricks', (g, r) => {
  const P = R.stone;
  fill(g, P[0]);
  for (const [x, y] of [
    [0, 0],
    [8, 0],
    [-4, 8],
    [4, 8],
    [12, 8],
  ])
    lit(g, x, y, 8, 8, P, 2);
  for (let i = 0; i < 2; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    px(g, x, y, P[1]);
    px(g, x + 1, y + 1, P[1]);
  }
});

slot('birch_side');

tile('red_sand', (g, r) => {
  const P = R.rsand;
  fill(g, P[2]);
  for (let y = 2; y < S; y += 5)
    for (let x = 0; x < S; x++) {
      const yy = y + (Math.sin((x + y) * 0.55) > 0 ? 1 : 0);
      px(g, x, yy, P[1]);
      px(g, x, yy - 1, P[3]);
    }
  for (let i = 0; i < 8; i++) px(g, ri(r, S), ri(r, S), P[4]);
});

// banded clay: a thin dark seam under a lit band
const paintClay = P => (g, r) => {
  fill(g, P[2]);
  for (let y = 0; y < S; y += 5)
    for (let x = 0; x < S; x++) {
      px(g, x, y, P[3]);
      px(g, x, y + 4, P[1]);
    }
  for (let i = 0; i < 6; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    px(g, x, y, P[1]);
    px(g, x + 1, y, P[1]);
  }
};

tile('terracotta', paintClay(['#6e3a26', '#8e5136', '#b06c4a', '#c48260', '#d89a78']));
tile('terracotta_red', paintClay(['#6e1e18', '#952f20', '#bc4632', '#d06048', '#e07a60']));
tile('terracotta_light', paintClay(['#a8845a', '#c9a476', '#e2c49a', '#f0d8b4', '#faeacc']));
slot('gravel');

// clear blue with long diagonal cracks and glints
tile('ice', (g, r) => {
  fill(g, '#a8d4f0');
  clump(g, r, ['#7ab4dc', '#90c4e6', '#a8d4f0', '#c4e4f8', '#e2f4fc'], 4, [4, 6], 2);
  for (let i = 0; i < 2; i++) {
    const x = ri(r, S);
    const y = ri(r, S);
    for (let k = 0; k < 6; k++) px(g, x + k, y - k, '#ffffff');
  }
});

// knitted: columns of V stitches
tile('wool', g => {
  fill(g, '#cfc4b0');
  for (let y = 0; y < S; y += 2)
    for (let x = 0; x < S; x += 4) sprite(g, ['hmmd', '.hd.'], { h: '#fbf8f2', m: '#ece4d6', d: '#d8ceba' }, x, y);
});

// neutral: curved blades, lit on one side
tile('tall_grass', (g, r) => {
  for (let i = 0; i < 6; i++) {
    const x = 2 + ri(r, 12);
    const h = 7 + ri(r, 7);
    const lean = r() < 0.5 ? -1 : 1;
    for (let k = 0; k < h; k++) {
      const xx = x + (k > h * 0.5 ? lean : 0) + (k > h * 0.85 ? lean : 0);
      px(g, xx, S - 1 - k, k > h - 3 ? '#ecece8' : k < 3 ? '#9a9a96' : '#c4c4c0');
    }
  }
});

export const flower = (petal, dark, center) => g => {
  plantStem(g, 7, 8, 16, '#2f7a4c');
  sprite(g, ['ll.', '.L.'], { l: '#68b55a', L: '#46994f' }, 4, 11);
  sprite(g, ['.ll', '.L.'], { l: '#68b55a', L: '#46994f' }, 8, 12);
  sprite(
    g,
    ['..hp..', '.hppp.', 'hpccpp', 'ppccpd', '.pdpd.', '..dd..'],
    { p: petal, d: dark, c: center, h: '#ffffff' },
    4,
    2,
  );
};

tile('flower_red', flower('#e0546a', '#9e2a40', '#f2d65c'));
tile('flower_yellow', flower('#f2d65c', '#c49a2a', '#c0662a'));
tile('flower_blue', flower('#7e8cf0', '#4a52b8', '#ffffff'));

tile('dead_bush', g => {
  sprite(
    g,
    ['b......b..', '.b....B...', '..b..B..b.', '...bB..B..', '....BBB...', '.....B....', '.....B....', '.....B....'],
    { b: '#b08458', B: '#7a5634' },
    3,
    8,
  );
});

tile('campfire', g => {
  sprite(
    g,
    [
      '......y.....',
      '.....yo.....',
      '....yooy....',
      '....orro....',
      '...orrrro...',
      '...orrrro...',
      '....orro....',
      '.LL.wwww.LL.',
      '..LLLwwLLL..',
      '.lll.ll.lll.',
      'ssssssssssss',
    ],
    { y: '#ffe066', o: '#ff9a2e', r: '#e4502a', w: '#fff0a8', L: '#986642', l: '#5e3a28', s: '#717b94' },
    2,
    5,
  );
});

tile('torch', g => {
  plantStem(g, 7, 6, 16, '#bd8654');
  plantStem(g, 8, 6, 16, '#7d4f32');
  sprite(g, ['.y.', 'yoy', 'ror', '.r.'], { y: '#fff0a0', o: '#ffb43a', r: '#ef6a24' }, 6, 2);
});

export const mushroom = (cap, dark, spots) => g => {
  sprite(
    g,
    ['..hccccc..', '.hcccccccc', 'cccccccccc', 'dddddddddd', '...sssS...', '...sssS...', '...sssS...', '...sssS...'],
    { c: cap, d: dark, h: '#ffffff', s: '#f3efe6', S: '#cfc6b2' },
    3,
    7,
  );
  if (spots)
    for (const [x, y] of [
      [7, 8],
      [10, 8],
      [9, 9],
      [5, 9],
      [11, 9],
    ])
      px(g, x, y, '#fff8ee');
};

tile('mushroom_brown', mushroom('#b07a4c', '#7a4c33', false));
tile('mushroom_red', mushroom('#e04a44', '#9e2a2a', true));

tile('wild_carrot', g => {
  sprite(
    g,
    ['w.w.w', '.lll.', 'l.l.l', '..l..', '..L..', '.hoo.', '.ooO.', '..O..'],
    { w: '#faf6ee', l: '#68b55a', L: '#2f7a4c', o: '#f08a3a', O: '#c0602a', h: '#ffc080' },
    5,
    7,
  );
});

tile('wild_potato', g => {
  sprite(
    g,
    ['f...f...', '.l.l..f.', 'lllll.l.', '.LLlll..', '..LLl...', 'hp..hp..', 'pP..pP..'],
    { f: '#f2eefa', l: '#68b55a', L: '#2f7a4c', p: '#d9b874', P: '#a8884e', h: '#f0d8a0' },
    4,
    8,
  );
});

tile('fallen_apple', g => {
  sprite(
    g,
    ['...sl.', '.rrsrr', 'rwrrrr', 'rrrrrr', 'rrrrrd', '.rddd.'],
    { s: '#5e3a27', l: '#68b55a', r: '#e0546a', d: '#9e2a40', w: '#ffd0d6' },
    5,
    9,
  );
});

tile('nut_pile', g => {
  sprite(
    g,
    [
      '...cc.......',
      '..hbbb.cc...',
      '..bbbd.hbbb.',
      'cc.dd..bbbd.',
      'hbbb.cc.dd..',
      'bbbd.hbbb...',
      '.dd..bbbd...',
      '......dd....',
    ],
    { c: '#7a4c33', b: '#c08a56', h: '#e0b07a', d: '#8a5a34' },
    2,
    8,
  );
});

tile('berry_bush_empty', (g, r) => paintScales(g, r, R.bush));

tile('bedroll_top', g => {
  fill(g, '#b8443a');
  for (let x = 1; x < S; x += 4) for (let y = 0; y < S; y++) px(g, x, y, '#d0644e');
  for (let y = 0; y < S; y++) px(g, S - 1, y, '#8a2e28');
  g.fillStyle = '#f3efe6';
  g.fillRect(2, 1, 12, 4);
  g.fillStyle = '#d8d0c0';
  g.fillRect(2, 4, 12, 1);
  g.fillStyle = '#ffffff';
  g.fillRect(2, 1, 6, 1);
});

tile('bedroll_side', (g, r) => {
  paintPlanks(g, r);
  g.fillStyle = '#b8443a';
  g.fillRect(0, 0, S, 6);
  g.fillStyle = '#f3efe6';
  g.fillRect(0, 6, S, 2);
  for (let x = 1; x < S; x += 4) for (let y = 0; y < 6; y++) px(g, x, y, '#d0644e');
});

// Trees and plants drawn by hand (HAND_TILES, below).
for (const n of [
  'spruce_log_side',
  'jungle_log_side',
  'acacia_log_side',
  'spruce_leaves',
  'jungle_leaves',
  'vine',
  'fern',
  'shrub',
  'cattail',
  'lily_pad',
])
  slot(n);

// More of what grows wild (Content.wild_plants)
const BUSH = [
  '................',
  '......gh........',
  '...gh.nn.hg.....',
  '..hnng.nnng.gh..',
  '..gnmnhnmnhnng..',
  '.hnnmnnnnmnnmnh.',
  '.nmnnhnmnnhnnnn.',
  'hnnmnnnnnmnnmnng',
  'nnhnnmnhnnnmnnhm',
  'nmnnnnnmnnhnnmnm',
  '.mnmnhnnmnnnnmm.',
  '.mmnnmnnnnmnmmk.',
  '..kmmnnmmnmmkk..',
  '...kkmmkmmkk....',
  '.....kk.kk......',
  '......k.k.......',
];

const LOW = [
  ...Array(6).fill('................'),
  '.....hg...gh....',
  '..hgnnn.hnnng...',
  '.gnnmnhnnmnhng..',
  '.nmnnnmnnnnmnnh.',
  'hnnhnnnnmnhnnmn.',
  'nmnnmnhnnnnmnnmk',
  '.mnnnnmnnmnnnmk.',
  '.kmmnmmnmmnmmk..',
  '..kkmkkmkkmkk...',
  '....k...k..k....',
];

const bush = (rows, pal, berry, spots) => g => {
  sprite(g, rows, pal);
  for (const [x, y] of spots) sprite(g, ['ha', 'ab'], berry, x, y);
};

const LEAFY1 = { h: '#86b860', n: '#5b9448', g: '#74a856', m: '#44783c', k: '#5a4630' };
const LEAFY2 = { h: '#7fae78', n: '#4f8a5e', g: '#689e6c', m: '#3a6e4e', k: '#54432f' };
const RASP = { a: '#d8345e', b: '#96203e', h: '#ff9ab0' };
const BLUE = { a: '#5060b8', b: '#323c80', h: '#a4b2f0' };

const ON_BUSH = [
  [3, 5],
  [8, 4],
  [12, 6],
  [5, 8],
  [10, 8],
  [2, 10],
  [8, 11],
  [12, 11],
];

const ON_LOW = [
  [3, 9],
  [7, 8],
  [11, 9],
  [5, 11],
  [9, 11],
  [12, 12],
  [2, 12],
];

tile('raspberry_bush', bush(BUSH, LEAFY1, RASP, ON_BUSH));
tile('raspberry_bush_empty', bush(BUSH, LEAFY1, RASP, []));
tile('blueberry_bush', bush(LOW, LEAFY2, BLUE, ON_LOW));
tile('blueberry_bush_empty', bush(LOW, LEAFY2, BLUE, []));
const GREEN = { l: '#68b55a', L: '#46994f', D: '#2f7a4c' };

tile('foxglove', g => {
  plantStem(g, 7, 2, 16, '#46994f');
  sprite(g, ['..ll..ll..', '.lLLllLLl.', 'lLL.LL.LLl', '....DD....'], GREEN, 2, 12);
  sprite(
    g,
    ['...hp...', '..hpp...', '..pp.p..', '.hp.hpp.', 'hppd.ppd', '.pwd.pwd', 'hpp.hppp', 'ppwd.pwd', '.pd...d.'],
    { p: '#c65aa6', h: '#eba0d2', d: '#8a3474', w: '#f8dcee' },
    3,
    1,
  );
  sprite(g, ['h..', 'pp.', 'pw.', '.d.'], { p: '#c65aa6', h: '#eba0d2', d: '#8a3474', w: '#f8dcee' }, 9, 9);
});

tile('bluebell', g => {
  const pal = { ...GREEN, b: '#6a78e0', B: '#4450a8', h: '#aab4ff' };
  sprite(
    g,
    [
      '................',
      '....LLL.........',
      '...L...b..LLL...',
      '..L...hbb.b..L..',
      '..L...bBb.hb..L.',
      '..L.......bB..L.',
      '..L.b.........L.',
      '..L.hb....b...L.',
      '..L.bB...hbb..L.',
      '.lL......bBb..L.',
      '.lL...l.......Ll',
      '..Ll..l...l..lL.',
      '..lLl.L..l..lLL.',
      '...LLlL.lL.lLL..',
      '....LLLlLLlLL...',
      '.....DLLLLDD....',
    ],
    pal,
  );
});

tile('daisy', g => {
  for (const [x, y] of [
    [3, 10],
    [8, 8],
    [12, 11],
  ])
    plantStem(g, x, y, 16, '#46994f');
  const p = { w: '#ffffff', s: '#d8dcec', y: '#f2c83c' };
  for (const [x, y] of [
    [2, 8],
    [7, 6],
    [11, 9],
  ])
    sprite(g, ['.w.', 'wyw', '.s.'], p, x, y);
  sprite(g, ['l..l..l..l', '.LlLL.LlL.'], GREEN, 3, 14);
});

tile('lupine', g => {
  plantStem(g, 5, 4, 16, '#46994f');
  plantStem(g, 10, 6, 16, '#46994f');
  const p = { p: '#7a58c8', h: '#b49af0', d: '#4e3690', w: '#efe4ff' };
  sprite(g, ['.h.', '.p.', 'hpp', 'pdp', 'hpw', 'pdp', 'wpp', '.d.'], p, 4, 0);
  sprite(g, ['.h.', 'hpp', 'pdp', 'wph', 'pdp', '.d.'], p, 9, 3);
  sprite(g, ['l..l...l..l', '.ll.l.l.ll.', 'LLlLlLlLlLL', '..L.LLL.L..', '....D.D....'], GREEN, 2, 11);
});

tile('heather', g => {
  const p = { p: '#b468a8', h: '#dca0d0', d: '#7e4478', g: '#5a7e50', G: '#40603c' };
  sprite(
    g,
    [
      '...h....h...h...',
      '.h.p.h..p.h.p..h',
      '.p.d.p.hp.p.d.hp',
      'hp.p.dhpd.dhp.pd',
      'pdhp.ppdphppdhpp',
      'dppdhpdpppdpppdp',
      '.dppdgppdgppdgp.',
      '.gdpgpgdpgpdgpg.',
      '.GgGpgGgGgdGgGg.',
      '..GgGgGGgGgGgG..',
      '...G.GG.G.GG....',
    ],
    p,
    0,
    5,
  );
});

tile('clover', g => {
  const p = { l: '#74b860', L: '#4e9448', D: '#38743c', w: '#f4e6f0', p: '#d8a0c0' };
  sprite(
    g,
    [
      '...wp......wp...',
      '...pw..ll..pw...',
      '.ll.L.lLLl.L.ll.',
      'lLLlLlllLLLlLLLl',
      'lLllLLLDLlllDLll',
      '.DLLDlLLDLLDLLD.',
      '..D.D.D.D.D..D..',
    ],
    p,
    0,
    9,
  );
});

tile('bracken', g => {
  const p = { h: '#a8bc62', n: '#7e9e4c', m: '#5e8240', k: '#7a5c34' };
  sprite(
    g,
    [
      'h......hh......h',
      'nh....hnnh....hn',
      '.nn.h..nn..h.nn.',
      '.hnnn.hnnh.nnnh.',
      '...nnn.nn.nnn...',
      'h.hnmnhnnhnmnh.h',
      'nn..nmn.kn.mn.nn',
      '.nnn.mmnk.nm.nn.',
      '..hnnnmmknmnnnh.',
      '.h...nmmkmmn...h',
      '.nnn..nmkmn..nn.',
      '...nnn.mkm.nnn..',
      '.....nmmkmmn....',
      '.......mk.......',
      '.......kk.......',
      '........k.......',
    ],
    p,
  );
});

tile('sapling', g => {
  const p = { h: '#9cc06a', n: '#6f9c46', m: '#4d7434', k: '#6b4a2e', l: '#8a6440' };
  sprite(
    g,
    [
      '................',
      '.......hn.......',
      '......hnnm......',
      '...hn..nm.......',
      '..hnnm.k..hn....',
      '...nm..kk.nnm...',
      '....k..k..km....',
      '.....k.k.k......',
      '.hn...kkk..hn...',
      'hnnm...k..hnnm..',
      '.nmk...k..knm...',
      '....kk.k.k......',
      '......kkk.......',
      '.......kl.......',
      '.......kl.......',
      '.......kl.......',
    ],
    p,
  );
});

tile('young_fir', g => {
  const p = { h: '#7fae86', n: '#4f8a66', m: '#376c50', k: '#5e4630' };
  sprite(
    g,
    [
      '.......h........',
      '.......n........',
      '......hnh.......',
      '......nmn.......',
      '.....hnmnh......',
      '....hn.m.nh.....',
      '.....hnmnnh.....',
      '....hnnmnnnh....',
      '...hn.nmmn.nh...',
      '....hnnmnnnh....',
      '...hnnnmmnnnh...',
      '..hnn.nmmn.nnh..',
      '...hnnnmmnnnnh..',
      '.hnnmnnmmnnmnnh.',
      '.......kk.......',
      '.......kk.......',
    ],
    p,
  );
});

// ivy over shingles: small three-lobed leaves on a few stems, in greys like the other leaves (the game colours them)
const LEAF = ['.n.', 'hnm', '.k.'];
const ivy = many => (g, r) => {
  g.clearRect(0, 0, S, S);
  const dot = (x, y, c) => px(g, (x + S) % S, (y + S) % S, c);
  for (let i = 0; i < 3; i++) {
    let x = ri(r, S);
    for (let y = 0; y < S; y++) {
      dot(x, y, '#7a7a74');
      if (r() < 0.4) x += r() < 0.5 ? 1 : -1;
    }
  }
  for (let i = 0; i < many; i++) {
    const [x, y] = [ri(r, S), ri(r, S)];
    const dark = r() < 0.4;
    LEAF.forEach((row, b) =>
      [...row].forEach((c, a) => {
        if (c !== '.')
          dot(
            x + a,
            y + b,
            { h: '#dadad6', n: '#b8b8b4', m: '#a0a09b', k: '#74746f' }[
              dark && c === 'h' ? 'n' : dark && c === 'n' ? 'm' : c
            ],
          );
      }),
    );
  }
};
tile('ivy', ivy(38));
tile('ivy_thin', ivy(13));

tile('moss', (g, r) => {
  fill(g, '#5f8a45');
  for (let i = 0; i < 46; i++) {
    const x = ri(r, 16);
    const y = ri(r, 16);
    px(g, x, y, ['#79a552', '#4c7439', '#8cb660', '#567f40'][i % 4]);
    if (i % 3 === 0) px(g, (x + 1) % 16, y, '#79a552');
  }
});

export const atlas = new THREE.CanvasTexture(atlasCanvas);
atlas.magFilter = THREE.NearestFilter;
atlas.minFilter = THREE.NearestMipmapLinearFilter;
atlas.colorSpace = THREE.SRGBColorSpace;

// Hand-built mipmaps: each tile is shrunk on its own and wrapped into its own cell at every level, so distant
// blocks never pick up colour from the neighbouring tile in the atlas.
/** The smaller copies of these tiles, after their pictures changed (buildMips makes them all). */
function redrawMips(list) {
  const mips = atlas.mipmaps;
  if (!mips?.length || !list.length) return;
  let tiles = list.map(i => {
    const c = document.createElement('canvas');
    c.width = c.height = S;
    c.getContext('2d').drawImage(
      atlasCanvas,
      (i % COLS) * CELL + GUT,
      Math.floor(i / COLS) * CELL + GUT,
      S,
      S,
      0,
      0,
      S,
      S,
    );
    return c;
  });
  for (let L = 1; CELL >> L >= 1 && L < mips.length; L++) {
    const cell = CELL >> L;
    const s = Math.max(1, S >> L);
    const g = mips[L].getContext('2d');
    tiles = tiles.map(t => {
      const c = document.createElement('canvas');
      c.width = c.height = s;
      const x = c.getContext('2d');
      x.imageSmoothingQuality = 'high';
      x.drawImage(t, 0, 0, s, s);
      return c;
    });
    tiles.forEach((t, k) => mipTile(g, t, list[k], cell, s));
  }
  atlas.needsUpdate = true;
}

function mipTile(g, t, i, cell, s) {
  const cx = (i % COLS) * cell;
  const cy = Math.floor(i / COLS) * cell;
  const gut = (cell - s) / 2;
  g.save();
  g.beginPath();
  g.rect(cx, cy, cell, cell);
  g.clip();
  g.clearRect(cx, cy, cell, cell);
  for (let dy = -2; dy <= 2; dy++)
    for (let dx = -2; dx <= 2; dx++) g.drawImage(t, cx + gut + dx * s, cy + gut + dy * s);
  g.restore();
}

export function buildMips() {
  const W = atlasCanvas.width;
  const H = atlasCanvas.height;
  const mips = [atlasCanvas];
  let tiles = [];
  for (let i = 0; i < tileCount; i++) {
    const c = document.createElement('canvas');
    c.width = c.height = S;
    c.getContext('2d').drawImage(
      atlasCanvas,
      (i % COLS) * CELL + GUT,
      Math.floor(i / COLS) * CELL + GUT,
      S,
      S,
      0,
      0,
      S,
      S,
    );
    tiles.push(c);
  }
  for (let L = 1; W >> L >= 1 || H >> L >= 1; L++) {
    const w = Math.max(1, W >> L);
    const h = Math.max(1, H >> L);
    const cv = document.createElement('canvas');
    cv.width = w;
    cv.height = h;
    const g = cv.getContext('2d');
    const cell = CELL >> L;
    if (cell >= 1) {
      const s = Math.max(1, S >> L);
      tiles = tiles.map(t => {
        const c = document.createElement('canvas');
        c.width = c.height = s;
        const x = c.getContext('2d');
        x.imageSmoothingEnabled = true;
        x.imageSmoothingQuality = 'high';
        x.drawImage(t, 0, 0, s, s);
        return c;
      });
      tiles.forEach((t, i) => mipTile(g, t, i, cell, s));
    } else {
      g.imageSmoothingEnabled = true;
      g.drawImage(mips[L - 1], 0, 0, w, h);
    }
    mips.push(cv);
    if (w === 1 && h === 1) break;
  }
  atlas.mipmaps = mips;
  atlas.generateMipmaps = false;
  atlas.needsUpdate = true;
}

buildMips();

// ----- Hand-drawn tiles -----
// Each is a 16x16 grid: one character per pixel, looked up in the tile's palette ('.' is see-through). These replace
// the generated versions of the same blocks. Edit a row to change pixels, or a palette entry to recolour every pixel
// using it. Leaves, grass tops, vines, ferns and shrubs are drawn in greys because the game colours them per biome.
const HAND_TILES = {
  grass_top: {
    pal: { 'b': '#c9c9c5', 'h': '#eaeae6', 'l': '#dadad6', 'd': '#b2b2ae', 'D': '#a2a29e' },
    rows: [
      'bbhbbbbbbbbbbbbd',
      'bbdbbbDbblbbbbbb',
      'bDbbbbbbbdbbbhbb',
      'bbbbblbbbbbDbdbb',
      'bbbbbdbbbbbbbbbD',
      'hbbbbbbbbbblbbbb',
      'dbbbDbbhbbbdbbbb',
      'bbbbbbbdbbbbbDbb',
      'bbblbbbbDbbbbbhb',
      'DbbdbDbbblbbbbdb',
      'bbbbbbbbbdbDbbbb',
      'bhbbbblbbbbbbbbb',
      'bdbbbbdbbbbbhbDb',
      'bbDbbbbbDbbbdbbb',
      'bbbblbbbbbhbbbbb',
      'bbbbdbbbbbdbDbbl',
    ],
  },
  dirt: {
    pal: {
      'm': '#9c7364',
      'l': '#b08676',
      'h': '#c29a88',
      'd': '#876152',
      'D': '#704f44',
      'p': '#b8a69c',
      'q': '#8e7a70',
    },
    rows: [
      'mmmhmmmDmmmmdmmm',
      'mmmmdmmmmmmlmmmm',
      'DmmmmmmmmmmmDmmm',
      'mmmmmmmlmmmmmmmm',
      'mmmmDmmmdmmmmmhm',
      'mlmmmmmmmDmmmmmd',
      'mmdmmmmmmmmmpmmm',
      'mmmmmmmmmmlmqqmm',
      'mmmmmhmmmmmdmmmD',
      'mDmmmmdmmmmmmmmm',
      'mmmmmmmDmmmmmlmm',
      'mmlmmmmmmmmDmmdm',
      'mmmdmmmmhmmmmmmm',
      'mmmmDmmmmdmmmmml',
      'dmmmmlmmmmmmmmmm',
      'mmmmmmdmmmmhmDmm',
    ],
  },
  grass_side: {
    pal: {
      'm': '#9c7364',
      'l': '#b08676',
      'h': '#c29a88',
      'd': '#876152',
      'D': '#704f44',
      'p': '#b8a69c',
      'q': '#8e7a70',
      '3': '#a6d39a',
      '2': '#86c07e',
      '1': '#6aa867',
      '0': '#558f58',
      'r': '#5e4540',
    },
    rows: [
      '3333233333332333',
      '2222222322222222',
      '1112111111121111',
      'r001r000r001r000',
      'mrrrmmrrrmrrrmrr',
      'mlmmmmmmmDmmmmmd',
      'mmdmmmmmmmmmpmmm',
      'mmmmmmmmmmlmqqmm',
      'mmmmmhmmmmmdmmmD',
      'mDmmmmdmmmmmmmmm',
      'mmmmmmmDmmmmmlmm',
      'mmlmmmmmmmmDmmdm',
      'mmmdmmmmhmmmmmmm',
      'mmmmDmmmmdmmmmml',
      'dmmmmlmmmmmmmmmm',
      'mmmmmmdmmmmhmDmm',
    ],
  },
  stone: {
    pal: { 's': '#9b9fa8', 'l': '#adb1b9', 'h': '#bdc1c8', 'd': '#8a8e98', 'D': '#7b7f8a' },
    rows: [
      'sssshlssssssdsss',
      'sssdddsssssllsss',
      'lssssssssssddsss',
      'dsssslhsssssssls',
      'sssssdddsssshlsd',
      'ssllssssssssddss',
      'sddsssssllssssss',
      'sssssssssdddssss',
      'hlssssdssssssllh',
      'ddssssssssssssdd',
      'sssssssddsssssss',
      'sssslhssssslssss',
      'lsssdddssshddssl',
      'dsssssssssssssds',
      'sslssssdssssllss',
      'ssddsssssssssdds',
    ],
  },
  cobblestone: {
    pal: { 'm': '#6e727c', 'a': '#c0c4ca', 'b': '#a5a9b1', 'c': '#8d919a' },
    rows: [
      'mabbbcmmabbbbcmm',
      'abbbbbcmbbbbbbcm',
      'bbbbbbcmbbbbbbcm',
      'cbbbbccmcbbbbccm',
      'mccccmmmmccccmmm',
      'mmmabbbbcmmabbbc',
      'bcmbbbbbbcmbbbbb',
      'bcmbbbbbbcmbbbbb',
      'ccmcbbbbccmcbbbc',
      'mmmmccccmmmmcccm',
      'abbcmmabbbbcmmab',
      'bbbbcmbbbbbbcmbb',
      'bbbbcmbbbbbbcmbb',
      'cbbccmcbbbbccmcb',
      'mccmmmmcccccmmmc',
      'mmmmabbbmmmmmabm',
    ],
  },
  sand: {
    pal: { 's': '#e8d7b0', 'l': '#f3e6c6', 'd': '#d9c49a', 'g': '#c9b38a', 'w': '#faf2de' },
    rows: [
      'ssssssssssdddgss',
      'lllssslsssssssss',
      'dddlllwsssssssss',
      'sssdddssslllssss',
      'sssssssssddgllls',
      'ssgsssssssssddds',
      'sssslllsssllssws',
      'ssssdddllgddssss',
      'sssssssdddssssss',
      'swlsssssssssllls',
      'lldsssssssssdddl',
      'ddllsssssssssssd',
      'sdddlllssswssssg',
      'ssssdddsssssssss',
      'ssssssslllssslls',
      'sssssgsdddllldds',
    ],
  },
  log_side: {
    pal: { 'a': '#a88262', 'b': '#8c6649', 'c': '#6e4e37', 'd': '#4f3726' },
    rows: [
      'accbbdabbbbbbcbb',
      'cdcbbdabbbbbbbbc',
      'cccbcdabbbbbccbc',
      'dabccdabbbbbbdab',
      'dabdbdabbbcbbdab',
      'dabdacdabbdacdab',
      'dabdaccbbbdabdab',
      'dacdabbbbcdacdab',
      'dacdabcbbbdabdab',
      'cbbdabdabbdacdab',
      'bbbdabdabcdabcbb',
      'cbcdabdabdabbdab',
      'dabdabdabdabbdac',
      'dacdacdabdabbdac',
      'daccbbdabdabbdac',
      'dabbbdabbcbbbdab',
    ],
  },
  log_top: {
    pal: { 'x': '#4f3726', 'y': '#6e4e37', 'o': '#dcb48a', 'p': '#c9a077', 'q': '#a98159' },
    rows: [
      'xxxxxxxxxxxxxxxx',
      'xyyyyyyyyyyyyyyx',
      'xyqqppqqqqppqqyx',
      'xyqpqqqppqqqpqyx',
      'xypqqpoqqopqqpyx',
      'xypqpqqooqqpqpyx',
      'xyqqoqpqqpqoqqyx',
      'xyqpqoqqqqoqpqyx',
      'xyqpqoqqqqoqpqyx',
      'xyqqoqpqqpqoqqyx',
      'xypqpqqooqqpqpyx',
      'xypqqpoqqopqqpyx',
      'xyqpqqqppqqqpqyx',
      'xyqqppqqqqppqqyx',
      'xyyyyyyyyyyyyyyx',
      'xxxxxxxxxxxxxxxx',
    ],
  },
  planks: {
    pal: { 'h': '#d8b088', 'a': '#c49c74', 'b': '#b58d66', 'g': '#a27b57', 'd': '#7d5a40' },
    rows: [
      'hhhhhhhhhhhdhhhh',
      'aaaggaaaaaadaaaa',
      'aaaaaaaabbbdaaaa',
      'dddddddddddddddd',
      'hhhhdhhhhhhhhhhh',
      'aaaadaaagggaaaaa',
      'abbbdaaaaaaaaaaa',
      'dddddddddddddddd',
      'hhhhhhhhhhhhhdhh',
      'aaaaaagggaaaadaa',
      'aaaaaaaaaaabbdaa',
      'dddddddddddddddd',
      'hhhhhhhdhhhhhhhh',
      'aaggaaadaaaaaaaa',
      'aaaaaaadaaaabbba',
      'dddddddddddddddd',
    ],
  },
  leaves: {
    pal: { 'k': '#6e6e6a', 'm': '#9a9a96', 'n': '#b8b8b4', 'h': '#dadad6' },
    rows: [
      'nnnnnknknhmh..hk',
      'nnnnnknknnnnh.hn',
      'nnmnnknknnnmkhmk',
      'knmmknkkknkk.hkn',
      'nknknnnnnnnn.hkn',
      'nnnnnk.hmnk...hm',
      'nnnkn.hnnnk...hm',
      'mmk..hknnnk....h',
      'hk..hknnnmk.....',
      '....hnknkkn.....',
      'hh..hnnknnk....h',
      'nk..hmmnnmk...hn',
      'nk..hnnmnn...hnn',
      'nkhhnnkkk....hnn',
      'knmknknnn....hnm',
      'nnknnnnmn.h..hkk',
    ],
  },
  birch_side: {
    pal: { 'w': '#eeeae2', 'v': '#ddd8cd', 'e': '#c9c3b6', 'k': '#3f3a36', 'g': '#8f877e' },
    rows: [
      'wwwwwwwwwwwwwwve',
      'wwwwwwwwwwkkkkke',
      'vwwwwwwwwwwgggwe',
      'wwwwwwwwwwwwwwwe',
      'wwwkkwwwwwwwwwve',
      'wwwwwwwwwwwwwwwe',
      'wwwwwwwwwwwwwwve',
      'kkkkkwwwwwwwwwwe',
      'wgggwwwwwwwwwwve',
      'wwwwwwwwwwwwvwve',
      'wwkkkkkwwwwwwwve',
      'wwwgggwwwwwwwwve',
      'wwwwwwwwwwwwwwve',
      'wwwwwwwwwwwwwwve',
      'wwwwkkkkkwwwwwwe',
      'wwwwwgggwwwwwwwe',
    ],
  },
  gravel: {
    pal: {
      'm': '#7a736e',
      'a': '#beb6ad',
      'b': '#a1988f',
      'c': '#867d76',
      'e': '#b0aaa8',
      'f': '#928e8c',
      'g': '#6a6460',
    },
    rows: [
      'mabbgmmeffgmabgm',
      'mbccgmefffgmbcgm',
      'mgggmabbgggmggga',
      'effgmbccgmabbgmb',
      'fffgmgggmmbccgmc',
      'gggmmabbgmgggmeg',
      'abbgmbccgeffgmfg',
      'bccgmgggmfffgmgg',
      'gggmabbgmgggmabb',
      'meffbccgmmabbbcc',
      'mfffgggmeffbccgg',
      'mgggmmmmfffgggmm',
      'abbgmabgggggmeff',
      'bccgmbcgmabbgfff',
      'gggmmggmmbccgggg',
      'meffgmmmmgggmmab',
    ],
  },
  snow: {
    pal: { 's': '#f1f5fa', 'w': '#ffffff', 'd': '#dde5ef', 'b': '#cad5e3' },
    rows: [
      'ssssssssdsssssss',
      'sswwssssssssssss',
      'sssdsssssswwssss',
      'sssssssssssdssss',
      'sssssssssssssdss',
      'ssssssssssssbsss',
      'dssssswwssssssss',
      'sssssssdssssssww',
      'sssssssssssssssd',
      'ssssdsssssssssss',
      'swwsssssssssdsss',
      'ssdsssssswwsssss',
      'ssssssssssdsssss',
      'sssbssssssssssss',
      'ssssswwsssssswss',
      'ssssssdsssssssss',
    ],
  },
  snow_side: {
    pal: {
      'm': '#9c7364',
      'l': '#b08676',
      'h': '#c29a88',
      'd': '#d6dfeb',
      'D': '#704f44',
      'p': '#b8a69c',
      'q': '#8e7a70',
      'w': '#ffffff',
      's': '#eef3f9',
      'r': '#5e4540',
    },
    rows: [
      'wwwwswwwwwwwswww',
      'ssssssswssssssss',
      'sdsssssssssdssss',
      'rssdrsssrssdrsss',
      'mrrrmmrrrmrrrmrr',
      'mlmmmmmmmDmmmmmd',
      'mmdmmmmmmmmmpmmm',
      'mmmmmmmmmmlmqqmm',
      'mmmmmhmmmmmdmmmD',
      'mDmmmmdmmmmmmmmm',
      'mmmmmmmDmmmmmlmm',
      'mmlmmmmmmmmDmmdm',
      'mmmdmmmmhmmmmmmm',
      'mmmmDmmmmdmmmmml',
      'dmmmmlmmmmmmmmmm',
      'mmmmmmdmmmmhmDmm',
    ],
  },
  spruce_log_side: {
    pal: { 'a': '#7a5a44', 'b': '#634936', 'c': '#4d3829', 'd': '#35261c' },
    rows: [
      'dabbdabbcdabbbbc',
      'dccbdabbcdabbbbc',
      'dbdbdabbcdabbbbb',
      'dbddabbcddabbcbc',
      'dbddabbbddabcdab',
      'dbddabbcddabbdab',
      'dbddabbcddabbdab',
      'dcddabbbddabcdbc',
      'cbddabbbddabbdac',
      'bbdcbbbbbdabbdab',
      'cbdabbbbddaaccab',
      'dcdabbbbccbcdcab',
      'dcdbcbbbbbbcccac',
      'dbccdabbbcbbcdab',
      'dabbdabbbdabbcbc',
      'dabbdabbbdabbbbc',
    ],
  },
  jungle_log_side: {
    pal: { 'a': '#a6865f', 'b': '#8c6c4e', 'c': '#71553d', 'd': '#54402e' },
    rows: [
      'dabbdabbdabbbbbb',
      'cbbbdabbdabbbbbb',
      'bbbbdabbdabbcbbb',
      'bbbbcbbbdabbdabb',
      'bbbbcbbbdaccdabb',
      'cbbbdabbacccdabc',
      'dabbdabbcdccdabb',
      'dabbdabbcccbdabb',
      'dabbdabbdabcdabb',
      'dabbdabbdabcdabb',
      'dabbdabcdabbdabb',
      'dabbdabbdabbdabb',
      'dabbdabbcbbbdabb',
      'dabbdabbcbbbcbbb',
      'dabbdabcdabbdabb',
      'dabcdabbdabccbbb',
    ],
  },
  acacia_log_side: {
    pal: { 'a': '#aaa296', 'b': '#8f877c', 'c': '#746d63', 'd': '#58534c' },
    rows: [
      'cdbdabbdccbbbdac',
      'cdcdabbcbbbcdacc',
      'bdbcbbbbbbbbdcdc',
      'bcbbbbbbbcbbdccc',
      'bbbcbbbccdacdabb',
      'bbbdabbdbdacdabb',
      'bbbdabcdbdabdabb',
      'bbcdabcdbdabdabb',
      'cbbdabbdbdabcbbc',
      'dabdabbdbdabbbbb',
      'dacdabbdbdabbcbb',
      'dacdabbdbcbbbdab',
      'dabcbbcdbdabbdab',
      'dabdabbdbdabbdab',
      'dabdabcdbdabbdab',
      'cdbdabbdbdabcdab',
    ],
  },
  spruce_leaves: {
    pal: { 'k': '#4e4e4a', 'm': '#6e6e6a', 'n': '#8c8c88', 'h': '#acaca8' },
    rows: [
      'mnnnknnnknnnh..h',
      'nnnnknnnknknk.hn',
      'nnkkk.hkknnkk.nk',
      'nn........hnn.hk',
      'nkh.......nk...h',
      'hknh....hhkn....',
      '.hnk.h.hnnnnh...',
      '.hnnhnknkknnnh..',
      'hkkkk.kknnnnnn.h',
      'nk....hnnnknnnhk',
      'n.....hnnnknnnnk',
      'nnh....hnnn.hnnk',
      'nknh...h....hnnk',
      'nnn..hhmh...hnnn',
      'knn.hnkkkh...hnk',
      'nnnhnnnnnnhh..hn',
    ],
  },
  jungle_leaves: {
    pal: { 'k': '#76766f', 'm': '#a2a29c', 'n': '#c0c0ba', 'h': '#e2e2dc' },
    rows: [
      'nnnnnnnh....hkkn',
      '.hmkkkkmh..hnnnn',
      '..hnnnnnk..hnnk.',
      '..hmnnmn...hnnmh',
      '.hmnnnmk...hmmk.',
      '.hmnnnmk....hk..',
      '.hnmnmknh..hnn..',
      '.hnkkknkkhhmmmh.',
      '.hnknnknnnnnnnk.',
      '.hnnknknmnnnnnmh',
      'hmmmnnknnknnnnkn',
      'nnnnknknk.hmmmkn',
      'nnnnkknkn..hkknm',
      'nnnmknnnk....hnm',
      'mmmknnkk....hknm',
      'kkknmnn.....hnkn',
    ],
  },
  vine: {
    pal: { '.': null, 'm': '#a2a29e', 'n': '#c4c4c0', 'h': '#e2e2de', 'k': '#86867f' },
    rows: [
      '.m....n....m....',
      '.m...nhn...mk...',
      'nhn...n...nhn...',
      '.m....m....m....',
      '.k...nm....k..n.',
      '.m...mhn...m.nhn',
      'nhn..m....nhn.m.',
      '.m...k.....m..m.',
      '.m...m.....k..k.',
      '.kn..nhn...m..m.',
      'nhn..m.....m.nhn',
      '.m...m....nhn.m.',
      '.k...k.....m..k.',
      '.m..nhn....k..m.',
      '.m...m.....m..m.',
      '..........nhn...',
    ],
  },
  fern: {
    pal: { '.': null, 'k': '#8a8a86', 'm': '#aaaaa6', 'n': '#c8c8c4', 'h': '#e4e4e0' },
    rows: [
      '................',
      '.......h........',
      '..h....n....h...',
      '..n...hmh...n...',
      '..mn..nmn..nm...',
      'h..mn.nmn.nm..h.',
      'nh..mnnmnnm..hn.',
      '.nn..mmmmm..nn..',
      '..mmn.mmm.nmm...',
      '....mnmkmnm.....',
      '.hnn.mmkmm.nnh..',
      '...mmm.k.mmm....',
      '......mkm.......',
      '.......k........',
      '.......k........',
      '......kkk.......',
    ],
  },
  shrub: {
    pal: { '.': null, 'k': '#7e7e7a', 'm': '#a2a29e', 'n': '#c0c0bc', 'h': '#dcdcd8' },
    rows: [
      '................',
      '................',
      '................',
      '.....hn.hn......',
      '....hnnmnnmh....',
      '...hnnmmnnnm....',
      '..hnnmnhnmnnmh..',
      '..nnmnnnnmnnnm..',
      '.hnmmnhnmmnhnmn.',
      '.nnmnnnnmnnnnmmk',
      '.mmnnmnmmnmnnmkk',
      '.kmmmmmkmmmmmmk.',
      '..kmmkkkmkkmmk..',
      '...kk..k...kk...',
      '.......k........',
      '......kkk.......',
    ],
  },
  cattail: {
    pal: { '.': null, 'g': '#5e9a58', 'G': '#447a42', 'l': '#86b870', 'b': '#7a4e32', 'B': '#5c3a26', 'h': '#9a6a44' },
    rows: [
      '....g......g....',
      '...hb.....hb....',
      '...bB.....bB....',
      '...bB..g..bB....',
      '...bB..g..BB..g.',
      '...BB..g...g..g.',
      '....g..lg..g.lg.',
      '.l..g..g...g.g..',
      '.g..g.lg..gg.g..',
      '.gl.g.g...g.lg..',
      '..g.Gg..g.g.g...',
      '..g.G...glG.g...',
      '..gg.G..g.G.G...',
      '...g.G.g..GG....',
      '...gG.GG..G.....',
      '....GGG..GG.....',
    ],
  },
  lily_pad: {
    pal: {
      '.': null,
      'a': '#4f9a52',
      'b': '#3f8446',
      'c': '#6cb466',
      'v': '#2f6a3a',
      'p': '#f2a2c0',
      'w': '#ffffff',
      'y': '#f2d65c',
    },
    rows: [
      '................',
      '................',
      '.....aaaaa......',
      '...aaccaaaaa....',
      '..accaaavaaaa...',
      '..aaaabvbaaab...',
      '.aaaabbv.bbaab..',
      '.aaabbbv..babb..',
      '.aaaaaav...bbb..',
      '.aaaaavaaaaabb..',
      '..aaavaaapwpab..',
      '..baavaaawywbb..',
      '...bbbaaapwpb...',
      '....bbbbbbbb....',
      '................',
      '................',
    ],
  },
};

/** Tiles with something on them that's dark while the machines have no electricity: which tile, and both pictures of it. */
const live = [];
let powered = true;

export function setPowered(on) {
  if (on === powered) return;
  powered = on;
  for (const l of live) putTile(l.i, on ? l.on : l.off);
  redrawMips(live.map(l => l.i));
}

function drawGrid(t) {
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d');
  t.rows.forEach((row, y) => {
    for (let x = 0; x < S; x++) {
      const col = t.pal[row[x]];
      if (!col) continue;
      g.fillStyle = col;
      g.fillRect(x, y, 1, 1);
    }
  });
  return c;
}

for (const [name, t] of Object.entries(HAND_TILES)) if (T[name] !== undefined) putTile(T[name], drawGrid(t));

// Blocks name their textures (tex); this turns those names into tile numbers per face: +x, -x, +y (top), -y (bottom),
// +z, -z.
export function resolveTiles(b) {
  const t = b.tex;
  const id = n => {
    if (T[n] === undefined) throw new Error(`No texture tile named "${n}"`);
    return T[n];
  };
  if (!t) {
    b.tiles = [0, 0, 0, 0, 0, 0];
    return;
  }
  b.tiles =
    typeof t === 'string'
      ? Array(6).fill(id(t))
      : [id(t.side), id(t.side), id(t.top), id(t.bottom ?? t.top), id(t.side), id(t.side)];
  // a model whose boxes wear different textures (a bed)
  if (b.model?.paint && typeof t !== 'string')
    b.paint = [b.model.paint, b.model.headPaint || b.model.paint].map(l =>
      // (one for each box, or three: seen from the side, from above, from the front)
      l.map(n => (Array.isArray(n) ? n.map(v => id(t[v])) : id(t[n]))),
    );
  // a trapdoor with more of the same door on its left (1), its right (2) or both
  if (t.join_l) b.joined = ['side', 'join_l', 'join_r', 'join_lr'].map(n => id(t[n]));
  // what grows over it: the picture close to it, and the one a little further off
  if (t.ivy) b.ivy = [id(t.ivy), id(t.ivy_thin)];
  b.log = /(^|_)log$/.test(b.name); // can lie on its side (meshing.js)
  if (b.facing && typeof t !== 'string') {
    // rtiles[d]: the tile on each face (+x, -x, +y, -y, +z, -z) when the front points north, east, south or west
    // (meta & 3)
    const side = n => id(t[n] ?? t.side);
    // clockwise from the front, seen from above
    const ring = [side('front'), side('right'), side('back'), side('left')];
    const at = (d, dir) => ring[(dir - d + 4) & 3]; // dir: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x)
    b.rtiles = [0, 1, 2, 3].map(d => [at(d, 1), at(d, 3), id(t.top), id(t.bottom ?? t.top), at(d, 2), at(d, 0)]);
    b.tiles = b.rtiles[2]; // icons show the block facing the viewer
  }
  if ((['trough', 'pipe', 'spill'].includes(b.form) || b.laid) && t.water) b.waterTiles = Array(6).fill(id(t.water));
  if (b.parts && typeof t !== 'string') {
    // a model: each part's tile per face (+x, -x, +y, -y, +z, -z)
    const tilesOf = list =>
      list.map(p => {
        const n = typeof p.tex === 'string' ? { side: p.tex } : p.tex;
        const f = k => id(t[n[k] ?? n.side ?? n.top]);
        return [f('x'), f('x'), f('top'), f('bottom'), f('z'), f('z')];
      });
    b.ptiles = tilesOf(b.parts);
    if (b.hung) b.htiles = tilesOf(b.hung);
    // a plumbed model's stubs use its 'pipe' texture; one with flanges of its own ('port') needs none
    if (t.pipe && !t.port) b.pipeTiles = Array(6).fill(id(t.pipe));
  }
}

// ----- generated materials: a pattern painted in a ramp made from one real colour -----
// ramp: five shades, dark to light, around the base colour (index 2), the same shape as the hand-made palettes
function ramp(hexCol) {
  const c = hex(hexCol);
  const k = [0.62, 0.8, 1, 1.12, 1.26];
  return k.map(m => rgb(c.map(v => v * m + (m > 1 ? (255 - v) * (m - 1) * 0.35 : 0))));
}

const GEN = {
  planks: (g, r, P) => paintPlanks(g, r, P),
  log_top: (g, r, P, spec) => {
    // growth rings inside a bark rim
    const B = ramp(spec.rim || '#5a4030');
    each((x, y) => {
      const d = Math.hypot(x - 7.5, y - 7.5);
      px(g, x, y, d > 7.2 ? B[1] : d > 6.3 ? B[3] : [P[4], P[3], P[3], P[2]][Math.floor(d) % 4]);
    });
    px(g, 7, 7, P[1]);
    px(g, 8, 8, P[1]);
  },
  bark: (g, r, P) => {
    // vertical ridges with short breaks
    fill(g, P[2]);
    for (let x = 0; x < S; x += 4) {
      const o = ri(r, 3);
      for (let y = 0; y < S; y++) {
        px(g, x, y, P[3]);
        px(g, x + 1, y, P[2]);
        px(g, x + 2, y, P[1]);
        px(g, x + 3, y, P[0]);
      }
      for (let k = 0; k < 2; k++) {
        const y = (o + k * 7 + ri(r, 3)) % S;
        px(g, x, y, P[1]);
        px(g, x + 1, y, P[1]);
      }
    }
  },
  rock: (g, r, P) => {
    strata(g, r, P);
    for (let i = 0; i < 10; i++) px(g, ri(r, S), ri(r, S), r() < 0.5 ? P[4] : P[0]);
  },
  cobble: (g, r, P) => {
    // rounded rubble in darker mortar
    fill(g, P[0]);
    for (const [x, y, w, h] of [
      [0, 0, 6, 5],
      [6, 0, 5, 4],
      [11, 0, 5, 5],
      [0, 5, 4, 5],
      [4, 4, 6, 6],
      [10, 5, 6, 4],
      [0, 10, 5, 6],
      [5, 10, 6, 6],
      [11, 9, 5, 7],
    ])
      lit(g, x + ri(r, 1), y, w, h, P, 2 + (r() < 0.3 ? -1 : 0));
  },
  polished: (g, r, P) => {
    // a smooth dressed face with a bevelled edge
    fill(g, P[2]);
    for (let i = 0; i < 14; i++) px(g, ri(r, S), ri(r, S), r() < 0.5 ? P[3] : P[1]);
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[4]);
      px(g, 0, k, P[3]);
      px(g, k, S - 1, P[0]);
      px(g, S - 1, k, P[1]);
    }
    for (let k = 2; k < S - 2; k++) {
      px(g, k, 2, P[3]);
      px(g, k, S - 3, P[1]);
    }
  },
  bricks: (g, r, P) => {
    fill(g, P[0]);
    for (const [x, y] of [
      [0, 0],
      [8, 0],
      [-4, 8],
      [4, 8],
      [12, 8],
    ])
      lit(g, x, y, 8, 8, P, 2);
    for (let i = 0; i < 6; i++) px(g, ri(r, S), ri(r, S), P[1]);
  },
  bricks_clay: (g, r, P) => {
    // fired bricks, four courses, in pale mortar
    fill(g, '#cfc6b8');
    for (let row = 0; row < 4; row++)
      for (let b = -1; b < 2; b++) {
        const x = b * 8 + (row % 2) * 4;
        const y = row * 4;
        const sh = P[1 + ri(r, 3)];
        for (let j = 0; j < 3; j++)
          for (let i = 0; i < 7; i++) px(g, x + i, y + j, j === 0 ? P[3] : j === 2 ? P[1] : sh);
      }
  },
  clay: (g, r, P) => {
    fill(g, P[2]);
    clump(g, r, P, 5, [3, 5], 2);
    for (let i = 0; i < 12; i++) px(g, ri(r, S), ri(r, S), P[3]);
  },
  wool: (g, r, P) => {
    fill(g, P[1]);
    for (let y = 0; y < S; y += 2)
      for (let x = 0; x < S; x += 4) sprite(g, ['hmmd', '.hd.'], { h: P[4], m: P[3], d: P[2] }, x, y);
  },
  glass: (g, r, P) => {
    // stained glass: the colour in a fine screen (every other pixel), a pale frame and glints
    each((x, y) => {
      if ((x + y) % 2 === 0) px(g, x, y, P[2]);
    });
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[4]);
      px(g, 0, k, P[4]);
      px(g, k, S - 1, P[1]);
      px(g, S - 1, k, P[1]);
    }
    for (let k = 0; k < 4; k++) px(g, 3 + k, 7 - k, '#ffffff');
  },
  concrete: (g, r, P) => {
    fill(g, P[2]);
    for (let i = 0; i < 30; i++) px(g, ri(r, S), ri(r, S), r() < 0.5 ? P[1] : P[3]);
    for (let i = 0; i < 3; i++) px(g, ri(r, S), ri(r, S), P[0]);
  },
  ore: (g, r, P) => {
    // the mineral in clusters in grey stone
    const St = ramp('#8c8c8c');
    strata(g, r, St);
    for (let k = 0; k < 5; k++) {
      const cx = 2 + ri(r, 12);
      const cy = 2 + ri(r, 12);
      for (let i = 0; i < 4; i++) {
        const x = cx + ri(r, 3) - 1;
        const y = cy + ri(r, 3) - 1;
        px(g, x, y, P[2]);
        px(g, x + 1, y, P[1]);
        if (r() < 0.5) px(g, x, y - 1, P[4]);
      }
    }
  },
  metal: (g, r, P) => {
    // a cast block: smooth, with a rim and a soft sheen
    fill(g, P[2]);
    each((x, y) => {
      if ((x + y) % 7 === 0 && x > 1 && y > 1 && x < 14 && y < 14) px(g, x, y, P[3]);
    });
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[4]);
      px(g, 0, k, P[3]);
      px(g, k, S - 1, P[0]);
      px(g, S - 1, k, P[1]);
    }
    for (let k = 3; k < 13; k++) {
      px(g, k, 3, P[3]);
      px(g, 3, k, P[3]);
      px(g, k, 12, P[1]);
      px(g, 12, k, P[1]);
    }
  },
  // the face: worn bright where the hammer lands, with a square hole and a round one at the back
  anvil_top: (g, r, P) => {
    fill(g, P[2]);
    speckle(g, r, 18, [P[1], P[3]]);
    for (let y = 5; y < 12; y++) for (let x = 4; x < 12; x++) px(g, x, y, r() < 0.3 ? P[4] : P[3]);
    for (let x = 3; x < 13; x++) {
      px(g, x, 4, P[4]);
      px(g, x, 15, P[0]);
    }
    for (let y = 4; y < 16; y++) {
      px(g, 3, y, P[4]);
      px(g, 12, y, P[1]);
    }
    for (const [x, y] of [
      [9, 13],
      [10, 13],
      [9, 14],
      [10, 14],
      [5, 13],
    ])
      px(g, x, y, '#15171b');
    for (const [x, y] of [
      [6, 9],
      [7, 8],
      [8, 9],
      [10, 7],
    ])
      px(g, x, y, P[1]);
  },
  // dark forged iron: hammer marks, a bright edge along the top of the face and of the foot, and shadow under them
  anvil_side: (g, r, P) => {
    fill(g, P[1]);
    speckle(g, r, 46, [P[0], P[2]]);
    speckle(g, r, 10, [P[3]]);
    for (let x = 0; x < S; x++) {
      px(g, x, 2, P[4]);
      px(g, x, 3, P[2]);
      px(g, x, 6, P[0]);
      px(g, x, 7, P[0]);
      px(g, x, 12, P[3]);
      px(g, x, 13, P[2]);
      px(g, x, 15, P[0]);
    }
  },
  // farming
  farmland: (g, r, P) => {
    // tilled rows: ridges and furrows
    fill(g, P[2]);
    for (let y = 0; y < S; y++)
      for (let x = 0; x < S; x++) {
        const k = y % 4;
        px(g, x, y, k === 0 ? P[3] : k === 3 ? P[0] : r() < 0.15 ? P[1] : P[2]);
      }
  },
  crop: (g, r, P, spec) => {
    // a crop at one of four stages, drawn see-through (it's a cross-shaped plant)
    const F = ramp(spec.fruit || '#d0b040');
    const st = spec.stage | 0;
    const ripe = st === 3;
    const H = [4, 7, 11, 14][st];
    const b = S - 1;
    const stem = (x, h, c) => {
      for (let y = b; y > b - h; y--) px(g, x, y, c);
    };
    const leaf = (x, y, dx, n, c) => {
      for (let k = 0; k < n; k++) px(g, x + dx * (k + 1), y - (k >> 1), c);
    };
    const blob = (cx, cy, w, h, R) => {
      for (let y = 0; y < h; y++)
        for (let x = 0; x < w; x++) {
          const u = ((x + 0.5) / w) * 2 - 1;
          const v = ((y + 0.5) / h) * 2 - 1;
          if (u * u + v * v <= 1)
            px(g, cx - (w >> 1) + x, cy - (h >> 1) + y, u + v < -0.6 ? R[4] : u + v > 0.7 ? R[0] : R[2]);
        }
    };
    switch (spec.form) {
      case 'grain':
        for (const x0 of [1, 4, 7, 10, 13]) {
          const x = x0 + ri(r, 2);
          const h = H - ri(r, 2);
          const C = ripe ? F : P;
          stem(x, h, C[2]);
          if (st >= 1) leaf(x, b - 2, x < 8 ? -1 : 1, 2, P[1]);
          if (st >= 2)
            for (let k = 0; k < 4; k++) {
              px(g, x, b - h + 1 + k, C[3]);
              px(g, x + (k % 2 ? 1 : -1), b - h + 1 + k, C[1]);
            }
        }
        break;
      case 'stalk':
        for (const x of [4, 11]) {
          stem(x, H + 1, P[2]);
          stem(x + 1, H, P[1]);
          for (let k = 2; k < H; k += 3) leaf(x, b - k, k % 2 ? -1 : 1, 3, P[3]);
          if (ripe) {
            for (let y = 6; y < 11; y++) {
              px(g, x + 2, y, F[y % 2 ? 2 : 3]);
              px(g, x + 3, y, F[1]);
            }
            px(g, x + 2, 5, P[3]);
            for (let k = 0; k < 3; k++) px(g, x - 1 + k, 0, '#c8a860');
          }
        }
        break;
      case 'sunflower':
        stem(7, H, P[2]);
        stem(8, H, P[1]);
        leaf(7, b - 3, -1, 3, P[3]);
        leaf(8, b - 5, 1, 3, P[3]);
        if (st >= 2) leaf(7, b - 8, -1, 3, P[3]);
        if (st === 2) blob(8, b - H + 1, 4, 4, P);
        if (ripe) {
          blob(8, 4, 10, 9, F);
          blob(8, 4, 5, 5, ramp('#5a3a1a'));
        }
        break;
      case 'root':
        for (let k = 0; k < 5; k++) {
          const x = 4 + k * 2;
          const h = Math.max(2, H - 5 + ri(r, 3));
          stem(x, h, P[2 + (k % 2)]);
          if (st >= 1) leaf(x, b - h + 1, k % 2 ? 1 : -1, 1, P[3]);
        }
        if (ripe) blob(8, b - 1, 8, 4, F);
        break;
      case 'leafy':
        blob(8, b - ([3, 5, 7, 9][st] >> 1), [5, 8, 12, 15][st], [3, 5, 7, 9][st], P);
        if (ripe) blob(8, b - 4, 8, 7, F);
        break;
      case 'bush':
        for (const x of [5, 8, 11]) {
          stem(x, H, P[1]);
          for (let k = 2; k < H; k += 2) leaf(x, b - k, k % 4 ? -1 : 1, 2, P[3]);
        }
        if (ripe)
          for (const [x, y] of [
            [4, 6],
            [9, 4],
            [11, 9],
            [6, 11],
            [10, 12],
            [7, 8],
          ]) {
            px(g, x, y, F[3]);
            px(g, x + 1, y, F[2]);
            px(g, x, y + 1, F[2]);
            px(g, x + 1, y + 1, F[1]);
          }
        break;
      case 'vine':
        for (let k = 0; k < [2, 4, 6, 7][st]; k++) {
          const x = 1 + ri(r, 14);
          const y = b - ri(r, Math.min(6, H));
          blob(x, y, 4, 3, P);
        }
        stem(8, 2, P[1]);
        if (ripe) {
          blob(8, b - 3, 11, 7, F);
          for (const x of [5, 8, 11]) for (let y = b - 5; y < b; y++) px(g, x, y, F[1]);
          px(g, 8, b - 7, P[0]);
        }
        break;
      case 'flower':
        for (const x0 of [2, 5, 8, 11, 14]) {
          const x = x0 + ri(r, 2) - 1;
          const h = H - ri(r, 3);
          stem(x, h, P[2]);
          if (ripe) {
            px(g, x, b - h, F[3]);
            px(g, x - 1, b - h + 1, F[2]);
            px(g, x + 1, b - h + 1, F[2]);
            px(g, x, b - h + 1, '#f0e060');
          }
        }
        break;
    }
  },
  // kitchen workstations
  quern_top: (g, r, P) => {
    GEN.polished(g, r, P);
    each((x, y) => {
      const d = Math.hypot(x - 7.5, y - 7.5);
      if (d < 6.5) px(g, x, y, d > 5.6 ? P[0] : d < 1.5 ? '#2a2a2a' : (x * 7 + y * 3) % 5 ? P[2] : P[1]);
    });
    sprite(g, ['hh', 'hh'], { h: '#8a6440' }, 11, 3);
  },
  counter_top: (g, r, P) => {
    GEN.polished(g, r, P);
    sprite(g, ['bbbbbb', 'bBBBBb', 'bBBBBb', 'bbbbbb'], { b: '#8a6440', B: '#c09060' }, 2, 8);
    sprite(g, ['.ww', 'ww.', 'k..'], { w: '#c8ccd4', k: '#3a2a1a' }, 10, 3);
  },
  embers: (g, r) => {
    fill(g, '#2a1814');
    for (let i = 0; i < 70; i++)
      px(g, ri(r, S), ri(r, S), ['#ff9a2e', '#e4502a', '#ffd060', '#8a2a18', '#4a2018'][ri(r, 5)]);
  },
  counter_side: (g, r, P) => {
    // a stone top, a panel under it, and a foot
    fill(g, P[2]);
    for (let y = 6; y < 13; y++)
      for (let x = 2; x < 14; x++) px(g, x, y, y === 6 || x === 2 ? P[1] : y === 12 || x === 13 ? P[4] : P[3]);
    for (let x = 0; x < S; x++) {
      px(g, x, 0, '#d2cec2');
      px(g, x, 1, '#b8b4a8');
      px(g, x, 2, '#8c897f');
      px(g, x, 3, P[0]);
      px(g, x, 14, P[0]);
      px(g, x, 15, '#2e2620');
    }
  },
  counter_front: (g, r, P) => {
    // a drawer over two cupboard doors
    GEN.counter_side(g, r, P);
    const box = (x0, y0, x1, y1) => {
      for (let y = y0; y <= y1; y++)
        for (let x = x0; x <= x1; x++) px(g, x, y, y === y0 || x === x0 ? P[4] : y === y1 || x === x1 ? P[1] : P[3]);
    };
    for (let y = 4; y < 14; y++) for (let x = 0; x < S; x++) px(g, x, y, P[0]);
    box(1, 4, 14, 6);
    box(1, 8, 7, 13);
    box(8, 8, 14, 13);
    for (const [x, y] of [
      [7, 5],
      [8, 5],
      [6, 10],
      [9, 10],
    ])
      px(g, x, y, '#d8dce2');
  },
  oven_side: (g, r, P, spec) => {
    // the mouth of the oven; _on: with a fire in it
    GEN.bricks_clay(g, r, P);
    const on = spec?.on;
    sprite(
      g,
      ['..dddddddddd..', '.dddddddddddd.', 'ddoooooooooodd', 'ddoyyoyyoyyodd', 'ddoooooooooodd', 'dddddddddddddd'],
      on ? { d: '#2a1a14', o: '#d0602a', y: '#ffd060' } : { d: '#2a1a14', o: '#17100c', y: '#17100c' },
      1,
      8,
    );
  },
  oven_side_on: (g, r, P) => GEN.oven_side(g, r, P, { on: true }),
  stove_top: (g, r, P) => {
    fill(g, P[1]);
    for (const [cx, cy] of [
      [4, 4],
      [11, 4],
      [4, 11],
      [11, 11],
    ])
      each((x, y) => {
        const d = Math.hypot(x - cx, y - cy);
        if (d < 3) px(g, x, y, d < 1.5 ? P[0] : P[3]);
      });
  },
  stove_top_on: (g, r, P) => {
    GEN.stove_top(g, r, P);
    for (const [cx, cy] of [
      [4, 4],
      [11, 4],
      [4, 11],
      [11, 11],
    ])
      each((x, y) => {
        const d = Math.hypot(x - cx, y - cy);
        if (d < 3) px(g, x, y, d < 1.5 ? '#ffb050' : '#d0502a');
      });
  },
  stove_side: (g, r, P) => {
    fill(g, P[2]);
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[4]);
      px(g, k, 1, P[3]);
      px(g, k, S - 1, P[0]);
      px(g, 0, k, P[3]);
      px(g, S - 1, k, P[1]);
    }
  },
  // its dial between two knobs, and the window of the firebox; _on: with a fire in it, and the dial turned
  stove_front: (g, r, P, spec) => {
    const on = spec?.on;
    GEN.stove_side(g, r, P);
    sprite(
      g,
      on ? ['.wwww.', 'wwwwww', 'wwwrrr', 'wwwwww', '.dddd.'] : ['.wkkw.', 'wwkkww', 'wwwwww', 'wwwwww', '.dddd.'],
      { w: '#d8dce2', d: '#9aa1ab', k: '#2a2b30', r: '#ff4b20' },
      5,
      2,
    );
    for (const x of [2, 3, 12, 13]) for (const y of [3, 4]) px(g, x, y, y === 3 ? '#a9b0ba' : '#6f7782');
    sprite(
      g,
      ['kkkkkkkkkk', 'kooooooook', 'koyyYYyyok', 'koyYYYYyok', 'kooooooook', 'kkkkkkkkkk'],
      {
        k: '#1a1a1e',
        ...(on ? { o: '#c05020', y: '#ff9a30', Y: '#ffe080' } : { o: '#26272c', y: '#2e3036', Y: '#2e3036' }),
      },
      3,
      8,
    );
  },
  stove_front_on: (g, r, P) => GEN.stove_front(g, r, P, { on: true }),
  // furniture and fixtures
  // vertical boards in a frame, with two cross rails and a latch. join: the sides where another of these carries on
  // ('l', 'r', 'lr')
  door: (g, r, P, spec) => {
    const J = spec?.join || '';
    const L = J.includes('l');
    const R = J.includes('r');
    fill(g, P[2]);
    for (let x = 0; x < S; x++)
      for (let y = 0; y < S; y++) {
        if (x % 4 === 0) px(g, x, y, P[1]);
        else if (r() < 0.06) px(g, x, y, P[3]);
      }
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[0]);
      px(g, k, S - 1, P[0]);
      if (!L) px(g, 0, k, P[0]);
      if (!R) px(g, S - 1, k, P[0]);
    }
    for (const y of [4, 11])
      for (let x = L ? 0 : 1; x < (R ? S : S - 1); x++) {
        px(g, x, y, P[3]);
        px(g, x, y + 1, P[1]);
      }
    if (!R) {
      px(g, 12, 8, '#3a3a40');
      px(g, 13, 8, '#6a6a72');
    }
  },
  // a pale board with a darker edge (the board is rows 3 to 12 of its tile), plain enough to write on
  sign: (g, r, P) => {
    fill(g, P[3]);
    speckle(g, r, 14, [P[2]]);
    speckle(g, r, 8, [P[4]]);
    for (let k = 0; k < S; k++) {
      for (const y of [0, 3, 12, 15]) px(g, k, y, P[1]);
      px(g, 0, k, P[1]);
      px(g, S - 1, k, P[1]);
    }
  },
  plate: (g, r, P) => {
    // the same wood, small (rows 10 to 15)
    fill(g, P[3]);
    speckle(g, r, 12, [P[2]]);
    speckle(g, r, 6, [P[4]]);
    for (let k = 1; k < S - 1; k++) for (const y of [0, 10, 15]) px(g, k, y, P[1]);
    for (let y = 0; y < S; y++) for (const x of [0, 1, 14, 15]) px(g, x, y, P[1]);
  },
  chest_side: (g, r, P) => {
    // boards with an iron band at the lid and a lock plate
    paintPlanks(g, r, P);
    for (let x = 0; x < S; x++) {
      px(g, x, 5, '#4a4a52');
      px(g, x, 6, '#2e2e34');
    }
    for (let k = 0; k < S; k++) {
      px(g, 0, k, P[0]);
      px(g, S - 1, k, P[0]);
    }
    sprite(g, ['hhh', 'hkh', 'hhh'], { h: '#a8acb4', k: '#2a2a30' }, 7, 5);
  },
  chest_top: (g, r, P) => {
    paintPlanks(g, r, P);
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[0]);
      px(g, k, S - 1, P[0]);
      px(g, 0, k, P[0]);
      px(g, S - 1, k, P[0]);
    }
  },
  barrel_side: (g, r, P) => {
    // staves held by two iron hoops
    for (let x = 0; x < S; x++) for (let y = 0; y < S; y++) px(g, x, y, x % 4 === 0 ? P[0] : x % 4 === 1 ? P[3] : P[2]);
    for (const y of [2, 3, 12, 13]) for (let x = 0; x < S; x++) px(g, x, y, y % 2 ? '#3a3a42' : '#6a6e78');
  },
  barrel_top: (g, r, P) => {
    paintPlanks(g, r, P);
    each((x, y) => {
      const d = Math.hypot(x - 7.5, y - 7.5);
      if (d > 6.6) px(g, x, y, '#4a4e56');
      else if (d > 6) px(g, x, y, P[0]);
    });
  },
  carpenter_top: (g, r, P) => {
    // a workbench with a vice, a square and a mallet
    paintPlanks(g, r, P);
    sprite(g, ['vvvv', 'vVVv'], { v: '#5a5e68', V: '#8a8e98' }, 1, 1);
    sprite(g, ['ssssss', 's.....', 's.....', 's.....'], { s: '#d0b060' }, 8, 3);
    sprite(g, ['mmm', 'mmm', '.h.', '.h.', '.h.'], { m: '#6a4a2e', h: '#b08858' }, 3, 9);
  },
  metal_door: (g, r, P, spec) => {
    // a riveted iron plate with a panel
    const J = spec?.join || '';
    const L = J.includes('l');
    const R = J.includes('r');
    GEN.metal(g, r, P);
    for (let y = 1; y < S - 1; y++) {
      if (L) px(g, 0, y, P[2]);
      if (R) px(g, S - 1, y, P[2]);
    }
    for (const [x, y] of [
      [2, 2],
      [13, 2],
      [2, 13],
      [13, 13],
      [2, 7],
      [13, 7],
    ].filter(([x]) => (x < 8 ? !L : !R))) {
      px(g, x, y, P[4]);
      px(g, x + 1, y + 1, P[0]);
    }
    if (!R) {
      px(g, 11, 8, '#2a2a30');
      px(g, 11, 9, '#2a2a30');
    }
  },
  lantern: (g, r, P) => {
    // a metal frame round a warm glass glow
    fill(g, P[1]);
    for (let y = 2; y < S - 2; y++)
      for (let x = 2; x < S - 2; x++) px(g, x, y, Math.hypot(x - 7.5, y - 8) < 3.5 ? '#fff2b0' : '#ffc860');
    for (let k = 0; k < S; k++) {
      px(g, k, 0, P[3]);
      px(g, 0, k, P[2]);
      px(g, S - 1, k, P[0]);
      px(g, k, S - 1, P[0]);
    }
    for (let y = 2; y < S - 2; y++) {
      px(g, 7, y, P[1]);
      px(g, 8, y, P[2]);
    }
  },
  // workstations
  sawbench_top: (g, r, P) => {
    paintPlanks(g, r, P);
    // the blade across the bench
    for (let x = 1; x < S - 1; x++) {
      px(g, x, 7, '#c8ccd4');
      px(g, x, 8, '#8a909c');
      if (x % 2) px(g, x, 9, '#6a707c');
    }
  },
  bench_side: (g, r, P) => {
    paintPlanks(g, r, P);
    for (let y = 6; y < S; y++) {
      px(g, 2, y, P[0]);
      px(g, 3, y, P[1]);
      px(g, 12, y, P[0]);
      px(g, 13, y, P[1]);
    }
    for (let x = 0; x < S; x++) px(g, x, 5, P[0]);
  },
  mason_top: (g, r, P) => {
    GEN.polished(g, r, P);
    sprite(g, ['ssssssss', 'S.......'], { s: '#d0b060', S: '#8a7030' }, 2, 4); // a square rule
    sprite(g, ['hh', 'hh', '.w', '.w', '.w'], { h: '#7a5232', w: '#b8bcc4' }, 10, 8); // a chisel
  },
  kiln_top: (g, r, P) => {
    GEN.bricks_clay(g, r, P);
    for (let y = 5; y < 11; y++) for (let x = 5; x < 11; x++) px(g, x, y, (x + y) % 3 ? '#2a1a14' : '#4a2a1a');
  },
  kiln_side: (g, r, P) => {
    GEN.bricks_clay(g, r, P);
    sprite(
      g,
      ['..dddd..', '.dddddd.', 'ddoooodd', 'dooyyood', 'doyyyyod', 'doooooood'.slice(0, 8)],
      { d: '#2a1a14', o: '#d0602a', y: '#ffd060' },
      4,
      9,
    );
  },
  furnace_top: (g, r, P) => {
    GEN.cobble(g, r, P);
    for (let y = 6; y < 10; y++) for (let x = 6; x < 10; x++) px(g, x, y, '#1e1e22');
  },
  furnace_side: (g, r, P) => {
    GEN.cobble(g, r, P);
    sprite(
      g,
      ['dddddddd', 'd......d', 'dooooood', 'doyyyyod', 'dddddddd'],
      { d: '#1e1e22', '.': null, o: '#d0602a', y: '#ffd060' },
      4,
      7,
    );
    for (let y = 8; y < 9; y++) for (let x = 5; x < 11; x++) px(g, x, y, '#2a2a30');
  },
  vat_top: (g, r, P) => {
    paintPlanks(g, r, P);
    each((x, y) => {
      const d = Math.hypot(x - 7.5, y - 7.5);
      if (d < 6.5) px(g, x, y, d < 5 ? ((x + y) % 4 ? '#5a3a8a' : '#7a5aaa') : P[0]);
    });
  },
  vat_side: (g, r, P) => {
    // barrel staves with two iron hoops
    each((x, y) => px(g, x, y, [P[3], P[2], P[2], P[1]][x % 4]));
    for (const y of [3, 12])
      for (let x = 0; x < S; x++) {
        px(g, x, y, '#5a5e6a');
        px(g, x, y + 1, '#3a3e48');
      }
  },
};

// ----- textures for mod blocks: a colour, or a 16x16 pixel grid, per face (block.texData, sent by the server);
// generated materials: { pattern, color } -----
function paintSpec(spec) {
  if (spec && typeof spec === 'object' && spec.pattern) {
    const P = ramp(spec.color || '#888888');
    const fn = GEN[spec.pattern] || GEN.polished;
    return (g, r) => fn(g, r, P, spec);
  }
  if (typeof spec === 'string') {
    const base = hex(spec);
    return (g, r) => {
      fill(g, rgb(base));
      speckle(g, r, 40, [rgb(base, 0.88)]);
      speckle(g, r, 16, [rgb(base, 1.1)]);
      for (let x = 0; x < S; x++) {
        px(g, x, 0, rgb(base, 1.1));
        px(g, x, S - 1, rgb(base, 0.82));
      }
    };
  }
  return g => {
    g.drawImage(drawGrid(spec), 0, 0);
  };
}

const GEN_CACHE = new Map(); // a generated material's tile, shared by every block made of it
/** Make the tiles a mod block needs, once (a world opened again reuses them). Returns true if any were made. */
const modTileCache = new Map(); // the same picture on several mod blocks shares one tile

export function modTiles(b) {
  if (!b.texData) return false;
  let made = false;
  const seen = modTileCache;
  for (const face of Object.keys(b.texData)) {
    const spec = b.texData[face];
    const k = JSON.stringify(spec);
    const tname = `${b.name}#${face}`;
    if (T[tname] !== undefined) continue;
    // reuse a built-in texture
    if (typeof spec === 'string' && spec.startsWith('tile:')) {
      T[tname] = T[spec.slice(5)] ?? 0;
      continue;
    }
    // same material in another form (slab, stairs)
    if (GEN_CACHE.has(k)) {
      T[tname] = GEN_CACHE.get(k);
      continue;
    }
    if (seen.has(k)) {
      T[tname] = seen.get(k);
      continue;
    }
    if (tileCount >= COLS * ROWS) throw new Error('No texture space left for more mod blocks');
    // pixel grids keep their exact colours
    tile(tname, paintSpec(spec), { raw: typeof spec !== 'string' && !spec.pattern && !spec.graded });
    if (spec?.dead) {
      const l = { i: T[tname], on: drawGrid(spec), off: drawGrid({ ...spec, pal: { ...spec.pal, ...spec.dead } }) };
      live.push(l);
      if (!powered) putTile(l.i, l.off);
    }
    seen.set(k, T[tname]);
    if (spec && spec.pattern) GEN_CACHE.set(k, T[tname]);
    made = true;
  }
  return made;
}
