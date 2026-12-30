// Item and status icons: little isometric cubes for blocks, pixel patterns for items, shaded hearts and bars for the
// HUD.
import './textures.js'; // load order: the module before this one runs first
import { BLOCKS, ITEMS, SHAPE, shapeBoxes } from './engine.js';
import { CELL, COLS, GUT, S, atlasCanvas, hex, rgb } from './textures.js';

// item art from a 16x16 pattern, one square per character, flat colours
function drawPattern(g, rows, pal) {
  const k = g.canvas.width / 16;
  rows.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) {
      let c = pal[row[x]];
      if (!c) continue;
      if (typeof c === 'string') c = hex(c);
      g.fillStyle = rgb(c, 1);
      g.fillRect(x * k, y * k, k, k);
    }
  });
}

// Item icons (blocks as little isometric cubes, plants and items as flat pixel art)
export const ICON_TINT = { grass: [0.45, 0.72, 0.3], foliage: [0.38, 0.62, 0.26], water: [0.25, 0.45, 0.9] };

export function tileCanvas(t, tint) {
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(atlasCanvas, (t % COLS) * CELL + GUT, Math.floor(t / COLS) * CELL + GUT, S, S, 0, 0, S, S);
  if (tint) {
    const d = g.getImageData(0, 0, S, S);
    for (let i = 0; i < d.data.length; i += 4) {
      d.data[i] *= tint[0];
      d.data[i + 1] *= tint[1];
      d.data[i + 2] *= tint[2];
    }
    g.putImageData(d, 0, 0);
  }
  return c;
}

// a tile simplified to cells x cells flat squares, for small icons
function iconTile(t, tint, cells = 4) {
  const src = tileCanvas(t, tint);
  const d = src.getContext('2d').getImageData(0, 0, S, S).data;
  const k = S / cells;
  let solid = 0;
  for (let i = 3; i < d.length; i += 4) if (d[i] > 128) solid++;
  if (solid < S * S * 0.6) return flatFace(t, tint); // see-through tiles (glass): a pale fill and a frame
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d');
  let mr = 0;
  let mg = 0;
  let mb = 0;
  for (let i = 0; i < d.length; i += 4) {
    mr += d[i];
    mg += d[i + 1];
    mb += d[i + 2];
  }
  mr /= S * S;
  mg /= S * S;
  mb /= S * S;
  const avg = [];
  const accent = [];
  for (let cy = 0; cy < cells; cy++)
    for (let cx = 0; cx < cells; cx++) {
      let r = 0;
      let gg = 0;
      let b = 0;
      let a = 0;
      for (let y = cy * k; y < (cy + 1) * k; y++)
        for (let x = cx * k; x < (cx + 1) * k; x++) {
          const i = (y * S + x) * 4;
          const w = d[i + 3] / 255;
          r += d[i] * w;
          gg += d[i + 1] * w;
          b += d[i + 2] * w;
          a += w;
        }
      avg.push(a ? [r / a, gg / a, b / a, a / (k * k)] : [0, 0, 0, 0]);
      // a strongly different colour covering a few pixels of this square (ore gems, berries) wins the square
      let best = null;
      let bd = 0;
      for (let y = cy * k; y < (cy + 1) * k; y++)
        for (let x = cx * k; x < (cx + 1) * k; x++) {
          const i = (y * S + x) * 4;
          const dr = d[i] - mr;
          const dg = d[i + 1] - mg;
          const db = d[i + 2] - mb;
          const lum = (dr + dg + db) / 3;
          // a different colour, or much darker/lighter (coal)
          const hue = Math.abs(dr - lum) + Math.abs(dg - lum) + Math.abs(db - lum);
          const dd = hue > 70 ? 200 + hue : Math.abs(lum) > 100 ? 200 : 0;
          if (dd > bd) {
            bd = dd;
            best = i;
          }
        }
      let n = 0;
      if (bd > 120)
        for (let y = cy * k; y < (cy + 1) * k; y++)
          for (let x = cx * k; x < (cx + 1) * k; x++) {
            const i = (y * S + x) * 4;
            if (Math.abs(d[i] - d[best]) + Math.abs(d[i + 1] - d[best + 1]) + Math.abs(d[i + 2] - d[best + 2]) < 60)
              n++;
          }
      accent.push(n >= 3 ? [d[best], d[best + 1], d[best + 2]] : null);
    }
  const m = [0, 1, 2].map(j => avg.reduce((s, v) => s + v[j], 0) / avg.length);
  avg.forEach(([r, gg, b, a], i) => {
    // pull each square halfway to the tile's average colour, unless it's clearly a different colour (a grass band)
    if (accent[i]) {
      g.fillStyle = `rgb(${accent[i].join(',')})`;
      g.fillRect((i % cells) * k, Math.floor(i / cells) * k, k, k);
      return;
    }
    const far = Math.abs(r - m[0]) + Math.abs(gg - m[1]) + Math.abs(b - m[2]) > 90;
    const f = far ? 0.85 : 0.5;
    g.fillStyle = `rgba(${(m[0] + (r - m[0]) * f) | 0},${(m[1] + (gg - m[1]) * f) | 0},${(m[2] + (b - m[2]) * f) | 0},${a > 0.4 ? 1 : 0})`;
    g.fillRect((i % cells) * k, Math.floor(i / cells) * k, k, k);
  });
  return c;
}

// a tile reduced to one flat colour, keeping only a top band (grass sides) and accent dots (ores)
function flatFace(t, tint) {
  const src = tileCanvas(t, tint);
  const d = src.getContext('2d').getImageData(0, 0, S, S).data;
  const avg = (y0, y1) => {
    let r = 0;
    let g = 0;
    let b = 0;
    let a = 0;
    for (let y = y0; y < y1; y++)
      for (let x = 0; x < S; x++) {
        const i = (y * S + x) * 4;
        const w = d[i + 3] / 255;
        r += d[i] * w;
        g += d[i + 1] * w;
        b += d[i + 2] * w;
        a += w;
      }
    return a ? [r / a, g / a, b / a, a / ((y1 - y0) * S)] : [0, 0, 0, 0];
  };
  const all = avg(0, S);
  const top = avg(0, S / 4);
  const rest = avg(S / 4, S);
  const diff = (u, v) => Math.abs(u[0] - v[0]) + Math.abs(u[1] - v[1]) + Math.abs(u[2] - v[2]);
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d');
  const col = (v, a = 1) => `rgba(${v[0] | 0},${v[1] | 0},${v[2] | 0},${a})`;
  if (all[3] < 0.6 && !tint) {
    // see-through (glass, ice): pale fill and a frame
    g.fillStyle = col(all, 0.45);
    g.fillRect(0, 0, S, S);
    g.strokeStyle = col(all.map((v, i) => (i < 3 ? v * 0.75 : v)));
    g.lineWidth = 2;
    g.strokeRect(1, 1, S - 2, S - 2);
    return c;
  }
  const band = diff(top, rest) > 90;
  g.fillStyle = col(band ? rest : all);
  g.fillRect(0, 0, S, S);
  if (band) {
    g.fillStyle = col(top);
    g.fillRect(0, 0, S, S / 4);
  }
  // accent: a clearly different colour covering a handful of pixels (ore gems, coal) becomes two dots
  let best = null;
  let n = 0;
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] < 128) continue;
    const dr = d[i] - all[0];
    const dg = d[i + 1] - all[1];
    const db = d[i + 2] - all[2];
    const lum = (dr + dg + db) / 3;
    const hue = Math.abs(dr - lum) + Math.abs(dg - lum) + Math.abs(db - lum);
    if (hue > 90 || Math.abs(lum) > 75) {
      n++;
      if (!best || Math.abs(lum) + hue > best[3]) best = [d[i], d[i + 1], d[i + 2], Math.abs(lum) + hue];
    }
  }
  if (!band && best && n >= 6 && n < S * S * 0.35) {
    g.fillStyle = col(best);
    g.fillRect(3, 4, 4, 4);
    g.fillRect(9, 9, 4, 4);
  }
  return c;
}

export const iconCache = {};
const ICON_GRID = 16; // every picture is drawn on this many pixels, its outline included

/** One pixel of outline around everything drawn on a small canvas (which must leave a 1-pixel margin).
 *  Like the status icons, the outline is a very dark shade of whatever it surrounds, not one flat colour. */
function pixelOutline(c) {
  const n = c.width;
  const g = c.getContext('2d');
  const im = g.getImageData(0, 0, n, n);
  const d = im.data;
  const solid = i => d[i * 4 + 3] > 0;
  const add = [];
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const i = y * n + x;
      if (solid(i)) continue;
      const nb = [x > 0 && i - 1, x < n - 1 && i + 1, y > 0 && i - n, y < n - 1 && i + n].filter(
        j => j !== false && solid(j),
      );
      if (!nb.length) continue;
      let r = 0;
      let gg = 0;
      let bb = 0;
      for (const j of nb) {
        r += d[j * 4];
        gg += d[j * 4 + 1];
        bb += d[j * 4 + 2];
      }
      add.push([i, (r / nb.length) * 0.28 + 6, (gg / nb.length) * 0.28 + 6, (bb / nb.length) * 0.28 + 10]);
    }
  for (const [i, r, gg, bb] of add) {
    d[i * 4] = r;
    d[i * 4 + 1] = gg;
    d[i * 4 + 2] = bb;
    d[i * 4 + 3] = 255;
  }
  g.putImageData(im, 0, 0);
  return c;
}

/** A block as a little isometric pixel-art cube: each face sampled from the block's own (simplified) texture. */
function cubeArt(def, G) {
  // An isometric picture of the block's boxes (one box for a cube; a slab, stairs, a wall... for shaped blocks).
  // Screen position of (X, Y, Z) in 0..1: x = 1 + w/2 + (X - Z) w/2, y = 1 + (X + Z) q + (1 - Y) h; the viewer looks
  // along -(1, 1, 1), so of all the faces under a pixel the one with the largest X + Y + Z is in front.
  const w = G - 2;
  const h = w / 2;
  const q = w / 4;
  const id = def.id;
  const shape = SHAPE[id];
  const meta = shape === 2 ? 1 : 0; // stairs: high side to the back right, steps coming towards you
  const boxes = shape
    ? shapeBoxes(id, meta, 0, 0, 0, (ax, ay, az) => (az === 0 && ax !== 0 ? id : 0))
    : [[0, 0, 0, 1, 1, 1]];
  const c = document.createElement('canvas');
  c.width = c.height = G;
  const g = c.getContext('2d');
  const im = g.createImageData(G, G);
  const d = im.data;
  const faces = [2, 4, 0];
  const cut = (t, f) => iconTile(t, ICON_TINT[def.tint[f]], 4).getContext('2d').getImageData(0, 0, S, S).data;
  const plain = faces.map(f => cut(def.tiles[f], f));
  // (each box of a model may wear its own)
  const worn = {};
  const paint = def.paint?.[0];
  const faceTile = (nth, k) => {
    if (!paint) return plain[k];
    const t = paint[nth].length ? paint[nth][faces[k] >> 1] : paint[nth];
    return (worn[`${t} ${k}`] ||= cut(t, faces[k]));
  };
  const lits = [1.06, 0.84, 0.66];
  for (let y = 0; y < G; y++)
    for (let x = 0; x < G; x++) {
      const px = x + 0.5;
      const py = y + 0.5;
      let best = -1;
      let bk = -1;
      let bn = 0;
      let bu = 0;
      let bv = 0;
      for (const [nth, b] of boxes.entries()) {
        const [x0, y0, z0, x1, y1, z1] = b;
        // top face (Y = y1): solve for X, Z from the screen position
        {
          const Y = y1;
          const a = (px - 1 - w / 2) / (w / 2);
          const s2 = (py - 1 - (1 - Y) * h) / q; // a = X - Z, s2 = X + Z
          const X = (s2 + a) / 2;
          const Z = (s2 - a) / 2;
          if (X >= x0 && X < x1 && Z >= z0 && Z < z1 && X + Y + Z > best) {
            best = X + Y + Z;
            bk = 0;
            bn = nth;
            bu = X;
            bv = Z;
          }
        }
        // front-left face (Z = z1): X and Y vary
        {
          const Z = z1;
          const X = (px - 1 - w / 2) / (w / 2) + Z;
          const Y = 1 - (py - 1 - (X + Z) * q) / h;
          if (X >= x0 && X < x1 && Y >= y0 && Y < y1 && X + Y + Z > best) {
            best = X + Y + Z;
            bk = 1;
            bn = nth;
            bu = X;
            bv = 1 - Y;
          }
        }
        // front-right face (X = x1): Z and Y vary
        {
          const X = x1;
          const Z = X - (px - 1 - w / 2) / (w / 2);
          const Y = 1 - (py - 1 - (X + Z) * q) / h;
          if (Z >= z0 && Z < z1 && Y >= y0 && Y < y1 && X + Y + Z > best) {
            best = X + Y + Z;
            bk = 2;
            bn = nth;
            bu = 1 - Z;
            bv = 1 - Y;
          }
        }
      }
      if (bk < 0) continue;
      const td = faceTile(bn, bk);
      const tx = Math.max(0, Math.min(S - 1, Math.floor(bu * S)));
      const ty = Math.max(0, Math.min(S - 1, Math.floor(bv * S)));
      const ti = (ty * S + tx) * 4;
      let r = td[ti];
      let gg = td[ti + 1];
      let bb = td[ti + 2];
      let al = td[ti + 3];
      // gaps in leaves: a solid leafy colour
      if (al < 40 && !def.transparent) {
        r = td[0];
        gg = td[1];
        bb = td[2];
        al = 255;
      }
      if (al < 40) continue;
      const o4 = (y * G + x) * 4;
      const lit = lits[bk];
      d[o4] = Math.min(255, r * lit);
      d[o4 + 1] = Math.min(255, gg * lit);
      d[o4 + 2] = Math.min(255, bb * lit);
      d[o4 + 3] = Math.max(al, 150);
    }
  g.putImageData(im, 0, 0);
  return pixelOutline(c);
}

/** A mod's part, at full size: its symbol has to be readable (a gate, a dial). A wire is a strip of itself. */
function partArt(def) {
  const src = tileCanvas(def.tiles[2], null);
  if (def.form !== 'wire') return src;
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d');
  g.imageSmoothingEnabled = false;
  g.drawImage(src, 0, 6, S, 4, 0, 4, S, 8);
  return c;
}

/** An item's picture, 16 pixels square, with a dark outline where there's room for one. */
function artOf(name) {
  const it = ITEMS[name];
  // a block as a little cube (doors, ladders, lanterns have their own pictures)
  const def = it.block !== undefined && !it.icon ? BLOCKS[it.block] : null;
  if (!def) return pixelOutline(smallArt(it));
  if (def.cross) return pixelOutline(tileCanvas(def.tiles[0], ICON_TINT[def.tint[0]]));
  return def.form ? partArt(def) : cubeArt(def, ICON_GRID);
}

function smallArt(it) {
  const c = document.createElement('canvas');
  c.width = c.height = S;
  if (it.icon) drawPattern(c.getContext('2d'), it.icon[0], it.icon[1]);
  return c;
}

/** An item's picture as it was drawn, 16 pixels square with no outline round it: what it's made of in your hand (hand.js). Null if there's only its icon. */
export function plainArt(name) {
  const it = ITEMS[name];
  if (it.plan || it.dish) return null;
  if (it.block === undefined || it.icon) return smallArt(it);
  const def = BLOCKS[it.block];
  return def.cross
    ? tileCanvas(def.tiles[0], ICON_TINT[def.tint[0]])
    : def.form
      ? partArt(def)
      : tileCanvas(def.tiles[2], ICON_TINT[def.tint[2]]);
}

/** A sheet of paper, 16 pixels square with a margin at the sides, and an item's picture on it. */
function paperIcon(of, { edge, paper, lines }, ink) {
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d');
  const box = (color, ...at) => {
    g.fillStyle = color;
    g.fillRect(...at);
  };
  box(edge, 0, 0, S, S);
  box(paper, 1, 1, S - 2, S - 2);
  for (const [color, ...at] of lines) box(color, ...at);
  const art = ink ? artOf(of) : smallArt(ITEMS[of]);
  if (ink) {
    // a white drawing: what's dark in the picture is the paper showing through
    const p = art.getContext('2d');
    const im = p.getImageData(0, 0, S, S);
    const [from, to] = [hex(paper), hex(ink)];
    for (let i = 0; i < im.data.length; i += 4) {
      const light = Math.sqrt(Math.max(0, Math.max(im.data[i], im.data[i + 1], im.data[i + 2]) / 255 - 0.16) / 0.84);
      from.forEach((v, k) => (im.data[i + k] = v + (to[k] - v) * light));
    }
    p.putImageData(im, 0, 0);
  }
  g.drawImage(art, 1, 1, S - 2, S - 2, 1, 1, S - 2, S - 2);
  return c;
}

const BLUEPRINT = {
  edge: '#173e6b',
  paper: '#2f69a8',
  lines: [4, 8, 12].flatMap(i => [
    ['#3f7ab8', 1, i, 14, 1],
    ['#3f7ab8', i, 1, 1, 14],
  ]),
};
const CARD = { edge: '#6e5030', paper: '#d2b67e', lines: [['#b8483a', 1, 1, 14, 1]] };

export function icon(name) {
  if (iconCache[name]) return iconCache[name];
  const it = ITEMS[name];
  const art = it.plan ? paperIcon(it.plan, BLUEPRINT, '#e8f4ff') : it.dish ? paperIcon(it.dish, CARD) : artOf(name);
  // four times the size, with hard edges
  const c = document.createElement('canvas');
  c.width = c.height = S * 4;
  const g = c.getContext('2d');
  g.imageSmoothingEnabled = false;
  g.drawImage(art, 0, 0, S * 4, S * 4);
  return (iconCache[name] = c.toDataURL());
}

// Status icons: 11x11 shaded pixel art. O outline · b base · h highlight · w glint · s shadow · c detail
/** A small picture from rows of letters, one square each: `colours` says what each letter is. */
function statusIcon(colours, rows) {
  const c = document.createElement('canvas');
  c.width = c.height = 11;
  const g = c.getContext('2d');
  rows.forEach((row, y) =>
    [...row].forEach((letter, x) => {
      if (colours[letter]) {
        g.fillStyle = colours[letter];
        g.fillRect(x, y, 1, 1);
      }
    }),
  );
  return c.toDataURL();
}

/** The pictures beside your health, food, water, energy, warmth and air. */
export const ICONS = {
  heartFull: statusIcon({ O: '#3a0a0e', b: '#e0303a', h: '#ff7a80', w: '#ffffff', s: '#a01822' }, [
    '..OOO.OOO..',
    '.OwhbObbbO.',
    'OwhbbbbbbsO',
    'OhbbbbbbbsO',
    'ObbbbbbbbsO',
    '.ObbbbbbsO.',
    '..ObbbbsO..',
    '...ObbsO...',
    '....OsO....',
    '.....O.....',
  ]),
  foodFull: statusIcon({ O: '#4a2a10', b: '#d69a4a', h: '#f0c47a', w: '#fff0c8', s: '#a86a28', c: '#b87a30' }, [
    '',
    '',
    '...OOOOO...',
    '..OwhhhbO..',
    '.OhhbcbbbO.',
    'OhbbcbbcbsO',
    'ObbcbbcbbsO',
    'ObbbbbbbssO',
    '.OsssssssO.',
    '..OOOOOOO..',
  ]),
  dropFull: statusIcon({ O: '#0e2a52', b: '#3d8ee8', h: '#8cc8ff', w: '#ffffff', s: '#2163b0' }, [
    '.....O.....',
    '....OhO....',
    '...OhbbO...',
    '...OwbbO...',
    '..OhwbbbO..',
    '.OhbbbbbsO.',
    '.ObbbbbbsO.',
    '.ObbbbbssO.',
    '..ObbbssO..',
    '...OOOOO...',
  ]),
  boltFull: statusIcon({ O: '#4a3400', b: '#f4c430', h: '#ffe680', w: '#ffffff', s: '#c08a10' }, [
    '......OOOO.',
    '.....OhhbO.',
    '....OhbbO..',
    '...OhbbO...',
    '..OhbbbOOO.',
    '.OwhbbbbbO.',
    '.OOOObbsO..',
    '....ObsO...',
    '...ObsO....',
    '..OsO......',
    '..OO.......',
  ]),
  thermo: statusIcon({ O: '#3a0a0e', b: '#ef5a3c', h: '#ff9a80', w: '#ffffff', s: '#b02a1a' }, [
    '....OOO....',
    '...OhbsO...',
    '...OhbsO...',
    '...OhbsO...',
    '...OwbsO...',
    '...OhbsO...',
    '..OhbbbsO..',
    '.OhwbbbbsO.',
    '.ObbbbbbsO.',
    '..OsssssO..',
    '...OOOOO...',
  ]),
  bubble: statusIcon({ O: '#2a6aa8', b: '#bfe6ff', w: '#ffffff', s: 'rgba(120,180,230,0.75)' }, [
    '',
    '...OOOOO...',
    '..OwwbbbO..',
    '.OwwbbbbbO.',
    '.OwbbbbbbO.',
    '.ObbbbbbsO.',
    '.ObbbbbbsO.',
    '..ObbbssO..',
    '...OOOOO...',
  ]),
};
