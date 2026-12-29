// Item and status icons: little isometric cubes for blocks, pixel patterns for items, shaded hearts and bars for the HUD.
import './textures.js';   // load order: the module before this one runs first
import { BLOCKS, ITEMS, SHAPE, shapeBoxes } from './engine.js';
import { CELL, COLS, GUT, S, TAU, atlasCanvas, fill, hex, rgb } from './textures.js';

import { on } from './scripting.js';
export function drawPattern(g, rows, pal) {   // item art from a 16x16 pattern, one square per character, flat colours
  const k = g.canvas.width / 16, at = (x, y) => (rows[y] || '')[x], on = (x, y) => { const ch = at(x, y); return ch && pal[ch]; };
  rows.forEach((row, y) => { for (let x = 0; x < row.length; x++) { let c = pal[row[x]]; if (!c) continue; if (typeof c === 'string') c = hex(c);
    g.fillStyle = rgb(c, 1); g.fillRect(x * k, y * k, k, k); } });
}
// Item icons (blocks as little isometric cubes, plants and items as flat pixel art)
export const ICON_TINT = { grass: [0.45, 0.72, 0.3], foliage: [0.38, 0.62, 0.26], water: [0.25, 0.45, 0.9] };
export function tileCanvas(t, tint) {
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(atlasCanvas, (t % COLS) * CELL + GUT, Math.floor(t / COLS) * CELL + GUT, S, S, 0, 0, S, S);
  if (tint) { const d = g.getImageData(0, 0, S, S); for (let i = 0; i < d.data.length; i += 4) { d.data[i] *= tint[0]; d.data[i + 1] *= tint[1]; d.data[i + 2] *= tint[2]; } g.putImageData(d, 0, 0); }
  return c;
}
export function iconTile(t, tint, cells = 4) {   // a tile simplified to cells x cells flat squares, for small icons
  const src = tileCanvas(t, tint), d = src.getContext('2d').getImageData(0, 0, S, S).data, k = S / cells;
  let solid = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 128) solid++;
  if (solid < S * S * 0.6) return flatFace(t, tint);   // see-through tiles (glass): a pale fill and a frame
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d');
  let mr = 0, mg = 0, mb = 0; for (let i = 0; i < d.length; i += 4) { mr += d[i]; mg += d[i + 1]; mb += d[i + 2]; }
  mr /= S * S; mg /= S * S; mb /= S * S;
  const avg        = [], accent        = [];
  for (let cy = 0; cy < cells; cy++) for (let cx = 0; cx < cells; cx++) {
    let r = 0, gg = 0, b = 0, a = 0;
    for (let y = cy * k; y < (cy + 1) * k; y++) for (let x = cx * k; x < (cx + 1) * k; x++) { const i = (y * S + x) * 4, w = d[i + 3] / 255; r += d[i] * w; gg += d[i + 1] * w; b += d[i + 2] * w; a += w; }
    avg.push(a ? [r / a, gg / a, b / a, a / (k * k)] : [0, 0, 0, 0]);
    // a strongly different colour covering a few pixels of this square (ore gems, berries) wins the square
    let best = null, bd = 0;
    for (let y = cy * k; y < (cy + 1) * k; y++) for (let x = cx * k; x < (cx + 1) * k; x++) {
      const i = (y * S + x) * 4, dr = d[i] - mr, dg = d[i + 1] - mg, db = d[i + 2] - mb, lum = (dr + dg + db) / 3;
      const hue = Math.abs(dr - lum) + Math.abs(dg - lum) + Math.abs(db - lum), dd = hue > 70 ? 200 + hue : Math.abs(lum) > 100 ? 200 : 0;   // a different colour, or much darker/lighter (coal)
      if (dd > bd) { bd = dd; best = i; } }
    let n = 0; if (bd > 120) for (let y = cy * k; y < (cy + 1) * k; y++) for (let x = cx * k; x < (cx + 1) * k; x++) { const i = (y * S + x) * 4; if (Math.abs(d[i] - d[best]) + Math.abs(d[i + 1] - d[best + 1]) + Math.abs(d[i + 2] - d[best + 2]) < 60) n++; }
    accent.push(n >= 3 ? [d[best], d[best + 1], d[best + 2]] : null);
  }
  const m = [0, 1, 2].map(j => avg.reduce((s, v) => s + v[j], 0) / avg.length);
  avg.forEach(([r, gg, b, a], i) => {
    if (accent[i]) { g.fillStyle = `rgb(${accent[i].join(',')})`; g.fillRect((i % cells) * k, Math.floor(i / cells) * k, k, k); return; }   // pull each square halfway to the tile's average colour, unless it's clearly a different colour (a grass band)
    const far = Math.abs(r - m[0]) + Math.abs(gg - m[1]) + Math.abs(b - m[2]) > 90, f = far ? 0.85 : 0.5;
    g.fillStyle = `rgba(${m[0] + (r - m[0]) * f | 0},${m[1] + (gg - m[1]) * f | 0},${m[2] + (b - m[2]) * f | 0},${a > 0.4 ? 1 : 0})`;
    g.fillRect((i % cells) * k, Math.floor(i / cells) * k, k, k);
  });
  return c;
}
export function flatFace(t, tint) {   // a tile reduced to one flat colour, keeping only a top band (grass sides) and accent dots (ores)
  const src = tileCanvas(t, tint), d = src.getContext('2d').getImageData(0, 0, S, S).data;
  const avg = (y0, y1) => { let r = 0, g = 0, b = 0, a = 0; for (let y = y0; y < y1; y++) for (let x = 0; x < S; x++) { const i = (y * S + x) * 4, w = d[i + 3] / 255; r += d[i] * w; g += d[i + 1] * w; b += d[i + 2] * w; a += w; }
    return a ? [r / a, g / a, b / a, a / ((y1 - y0) * S)] : [0, 0, 0, 0]; };
  const all = avg(0, S), top = avg(0, S / 4), rest = avg(S / 4, S), diff = (u, v) => Math.abs(u[0] - v[0]) + Math.abs(u[1] - v[1]) + Math.abs(u[2] - v[2]);
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d');
  const col = (v, a = 1) => `rgba(${v[0] | 0},${v[1] | 0},${v[2] | 0},${a})`;
  if (all[3] < 0.6 && !tint) {   // see-through (glass, ice): pale fill and a frame
    g.fillStyle = col(all, 0.45); g.fillRect(0, 0, S, S); g.strokeStyle = col(all.map((v, i) => i < 3 ? v * 0.75 : v)); g.lineWidth = 2; g.strokeRect(1, 1, S - 2, S - 2); return c; }
  const band = diff(top, rest) > 90;
  g.fillStyle = col(band ? rest : all); g.fillRect(0, 0, S, S);
  if (band) { g.fillStyle = col(top); g.fillRect(0, 0, S, S / 4); }
  // accent: a clearly different colour covering a handful of pixels (ore gems, coal) becomes two dots
  let best = null, n = 0;
  for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 128) continue; const dr = d[i] - all[0], dg = d[i + 1] - all[1], db = d[i + 2] - all[2], lum = (dr + dg + db) / 3;
    const hue = Math.abs(dr - lum) + Math.abs(dg - lum) + Math.abs(db - lum); if (hue > 90 || Math.abs(lum) > 75) { n++; if (!best || Math.abs(lum) + hue > best[3]) best = [d[i], d[i + 1], d[i + 2], Math.abs(lum) + hue]; } }
  if (!band && best && n >= 6 && n < S * S * 0.35) { g.fillStyle = col(best); g.fillRect(3, 4, 4, 4); g.fillRect(9, 9, 4, 4); }
  return c;
}
export function flatSprite(c) {   // a plant or flat sprite at half resolution: chunkier pixels, flat colours
  const n = 8, k = S / n, d = c.getContext('2d').getImageData(0, 0, S, S).data, out = document.createElement('canvas'); out.width = out.height = S; const g = out.getContext('2d');
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let r = 0, gg = 0, b = 0, a = 0, m = 0;
    for (let yy = 0; yy < k; yy++) for (let xx = 0; xx < k; xx++) { const i = ((y * k + yy) * S + x * k + xx) * 4; if (d[i + 3] > 100) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; m++; } }
    if (m >= 2) { g.fillStyle = `rgb(${r / m | 0},${gg / m | 0},${b / m | 0})`; g.fillRect(x * k, y * k, k, k); } }
  return out;
}
export function sticker(c) {   // a crisp dark outline around an icon, one icon-pixel wide
  const n = c.width, out = document.createElement('canvas'); out.width = out.height = n; const g = out.getContext('2d');
  const sil = document.createElement('canvas'); sil.width = sil.height = n; const s = sil.getContext('2d');
  s.drawImage(c, 0, 0); s.globalCompositeOperation = 'source-in'; s.fillStyle = '#1d2a3a'; s.fillRect(0, 0, n, n);
  for (const [dx, dy] of [[-3, 0], [3, 0], [0, -3], [0, 3]]) g.drawImage(sil, dx, dy);
  g.drawImage(c, 0, 0);
  return out;
}
export const iconCache = {};
export let ICON_GRID = 14;   // block icons are drawn on this many pixels (outline included), like the 11x11 status icons
/** One pixel of outline around everything drawn on a small canvas (which must leave a 1-pixel margin).
 *  Like the status icons, the outline is a very dark shade of whatever it surrounds, not one flat colour. */
function pixelOutline(c) {
  const n = c.width, g = c.getContext('2d'), im = g.getImageData(0, 0, n, n), d = im.data, solid = i => d[i * 4 + 3] > 0;
  const add = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const i = y * n + x; if (solid(i)) continue;
    const nb = [x > 0 && i - 1, x < n - 1 && i + 1, y > 0 && i - n, y < n - 1 && i + n].filter(j => j !== false && solid(j));
    if (!nb.length) continue;
    let r = 0, gg = 0, bb = 0; for (const j of nb) { r += d[j * 4]; gg += d[j * 4 + 1]; bb += d[j * 4 + 2]; }
    add.push([i, r / nb.length * 0.28 + 6, gg / nb.length * 0.28 + 6, bb / nb.length * 0.28 + 10]);
  }
  for (const [i, r, gg, bb] of add) { d[i * 4] = r; d[i * 4 + 1] = gg; d[i * 4 + 2] = bb; d[i * 4 + 3] = 255; }
  g.putImageData(im, 0, 0); return c;
}
/** A block as a little isometric pixel-art cube: each face sampled from the block's own (simplified) texture. */
function cubeArt(def, G) {
  // An isometric picture of the block's boxes (one box for a cube; a slab, stairs, a wall... for shaped blocks).
  // Screen position of (X, Y, Z) in 0..1: x = 1 + w/2 + (X - Z) w/2, y = 1 + (X + Z) q + (1 - Y) h; the viewer looks
  // along -(1, 1, 1), so of all the faces under a pixel the one with the largest X + Y + Z is in front.
  const w = G - 2, h = w / 2, q = w / 4;
  const sx = (X, Z) => 1 + w / 2 + (X - Z) * w / 2, sy = (X, Y, Z) => 1 + (X + Z) * q + (1 - Y) * h;
  const id = def.id, shape = SHAPE[id];
  const meta = shape === 2 ? 1 : 0;   // stairs: high side to the back right, steps coming towards you
  const boxes = shape ? shapeBoxes(id, meta, 0, 0, 0, (ax, ay, az) => (az === 0 && ax !== 0 ? id : 0)) : [[0, 0, 0, 1, 1, 1]];
  const c = document.createElement('canvas'); c.width = c.height = G; const g = c.getContext('2d'), im = g.createImageData(G, G), d = im.data;
  const faceTile = [2, 4, 0].map(f => iconTile(def.tiles[f], ICON_TINT[def.tint[f]], 4).getContext('2d').getImageData(0, 0, S, S).data);
  const lits = [1.06, 0.84, 0.66];
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
    const px = x + 0.5, py = y + 0.5;
    let best = -1, bk = -1, bu = 0, bv = 0;
    for (const b of boxes) {
      const [x0, y0, z0, x1, y1, z1] = b;
      // top face (Y = y1): solve for X, Z from the screen position
      { const Y = y1, a = (px - 1 - w / 2) / (w / 2), s2 = (py - 1 - (1 - Y) * h) / q;   // a = X - Z, s2 = X + Z
        const X = (s2 + a) / 2, Z = (s2 - a) / 2;
        if (X >= x0 && X < x1 && Z >= z0 && Z < z1 && X + Y + Z > best) { best = X + Y + Z; bk = 0; bu = X; bv = Z; } }
      // front-left face (Z = z1): X and Y vary
      { const Z = z1, X = (px - 1 - w / 2) / (w / 2) + Z, Y = 1 - (py - 1 - (X + Z) * q) / h;
        if (X >= x0 && X < x1 && Y >= y0 && Y < y1 && X + Y + Z > best) { best = X + Y + Z; bk = 1; bu = X; bv = 1 - Y; } }
      // front-right face (X = x1): Z and Y vary
      { const X = x1, Z = X - (px - 1 - w / 2) / (w / 2), Y = 1 - (py - 1 - (X + Z) * q) / h;
        if (Z >= z0 && Z < z1 && Y >= y0 && Y < y1 && X + Y + Z > best) { best = X + Y + Z; bk = 2; bu = 1 - Z; bv = 1 - Y; } }
    }
    if (bk < 0) continue;
    const td = faceTile[bk], tx = Math.max(0, Math.min(S - 1, Math.floor(bu * S))), ty = Math.max(0, Math.min(S - 1, Math.floor(bv * S))), ti = (ty * S + tx) * 4;
    let r = td[ti], gg = td[ti + 1], bb = td[ti + 2], al = td[ti + 3];
    if (al < 40 && !def.transparent) { r = td[0]; gg = td[1]; bb = td[2]; al = 255; }   // gaps in leaves: a solid leafy colour
    if (al < 40) continue;
    const o4 = (y * G + x) * 4, lit = lits[bk];
    d[o4] = Math.min(255, r * lit); d[o4 + 1] = Math.min(255, gg * lit); d[o4 + 2] = Math.min(255, bb * lit); d[o4 + 3] = Math.max(al, 150);
  }
  g.putImageData(im, 0, 0); return pixelOutline(c);
}
/** Items and plants: their art at half resolution (each pixel 2x2 of the original), cropped to its own shape so small
 *  things come out big, with a lit edge, a shaded edge and a tinted outline, like the status icons. */
function spriteArt(src16) {
  const sd = src16.getContext('2d').getImageData(0, 0, S, S).data;
  let x0 = S, y0 = S, x1 = -1, y1 = -1;
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) if (sd[(y * S + x) * 4 + 3] > 100) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  if (x1 < 0) { x0 = y0 = 0; x1 = y1 = S - 1; }
  const n = Math.max(3, Math.ceil(Math.max(x1 - x0 + 1, y1 - y0 + 1) / 2)), cx = (x0 + x1 + 1) / 2, cy = (y0 + y1 + 1) / 2;   // half-resolution size
  const c = document.createElement('canvas'); c.width = c.height = n + 2; const g = c.getContext('2d'), im = g.createImageData(n + 2, n + 2), d = im.data;
  const on = new Array(n * n).fill(false), col = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {   // each art pixel: the 2x2 source pixels it covers
    let r = 0, gg = 0, b = 0, m = 0;
    for (let dy = 0; dy < 2; dy++) for (let dx = 0; dx < 2; dx++) {
      const sx = Math.floor(cx - n + 2 * x + dx), sy = Math.floor(cy - n + 2 * y + dy);
      if (sx < 0 || sy < 0 || sx >= S || sy >= S) continue; const i = (sy * S + sx) * 4;
      if (sd[i + 3] > 100) { r += sd[i]; gg += sd[i + 1]; b += sd[i + 2]; m++; }
    }
    if (m >= 2) { on[y * n + x] = true; col[y * n + x] = [r / m, gg / m, b / m]; }
  }
  const at = (x, y) => x >= 0 && y >= 0 && x < n && y < n && on[y * n + x];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    if (!on[y * n + x]) continue;
    const k = !at(x, y - 1) || !at(x - 1, y) ? 1.22 : !at(x, y + 1) || !at(x + 1, y) ? 0.74 : 1;   // lit top-left edge, shaded bottom-right edge
    const o = ((y + 1) * (n + 2) + x + 1) * 4, [r, gg, b] = col[y * n + x];
    d[o] = Math.min(255, r * k); d[o + 1] = Math.min(255, gg * k); d[o + 2] = Math.min(255, b * k); d[o + 3] = 255;
  }
  g.putImageData(im, 0, 0); return pixelOutline(c);
}
/** A mod's part, at full size: its symbol has to be readable (a gate, a dial). A wire is a strip of itself. */
function partArt(def) {
  const src = tileCanvas(def.tiles[2], null); if (def.form !== 'wire') return src;
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d'); g.imageSmoothingEnabled = false;
  g.drawImage(src, 0, 6, S, 4, 0, 4, S, 8); return c;
}
/** An item's picture, in as few pixels as it's drawn with. */
function artOf(name) {
  const it = ITEMS[name];
  if (it.block !== undefined && !it.icon) {   // a block as a little cube (doors, ladders, lanterns have their own pictures)
    const def = BLOCKS[it.block];
    return def.cross ? spriteArt(tileCanvas(def.tiles[0], ICON_TINT[def.tint[0]])) : def.form ? partArt(def) : cubeArt(def, ICON_GRID);
  } else return spriteArt(smallArt(it));   // items: their 16x16 art redrawn at 8x8, so each pixel is twice the size
}
function smallArt(it) {
  const a64 = document.createElement('canvas'); a64.width = a64.height = 64; const ag = a64.getContext('2d'); ag.imageSmoothingEnabled = false;
  if (it.draw) it.draw(ag); else if (it.icon) drawPattern(ag, it.icon[0], it.icon[1]);
  const small = document.createElement('canvas'); small.width = small.height = S; const sg = small.getContext('2d'); sg.imageSmoothingEnabled = false;
  sg.drawImage(a64, 0, 0, S, S); return small;
}
/** An item's picture as it was drawn, 16 pixels square with no outline round it: what it's made of in your hand (hand.js). Null if there's only its icon. */
export function plainArt(name) {
  const it = ITEMS[name]; if (it.plan || it.dish) return null; if (it.block === undefined || it.icon) return smallArt(it);
  const def = BLOCKS[it.block]; return def.cross ? tileCanvas(def.tiles[0], ICON_TINT[def.tint[0]]) : def.form ? partArt(def) : tileCanvas(def.tiles[2], ICON_TINT[def.tint[2]]);
}
/** A schematic: blue paper with a grid, and on it the part it's of, in white. */
function planIcon(of) {
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'); g.imageSmoothingEnabled = false;
  const box = (x, y, w, h, col) => { g.fillStyle = col; g.fillRect(x * 4, y * 4, w * 4, h * 4); };
  box(1, 0, 14, 16, '#173e6b'); box(1.5, .5, 13, 15, '#2f69a8');
  for (let i = 3; i < 15; i += 3) { box(1.5, i, 13, .5, '#4480bf'); box(i + .5, .5, .5, 15, '#4480bf'); }
  const art = artOf(of), p = document.createElement('canvas'), k = Math.max(1, Math.floor(56 / Math.max(art.width, art.height))); p.width = art.width; p.height = art.height; const pg = p.getContext('2d', { willReadFrequently: true }); pg.drawImage(art, 0, 0);
  const d = pg.getImageData(0, 0, p.width, p.height);
  for (let i = 0; i < d.data.length; i += 4) if (d.data[i + 3]) { const v = .45 + .75 * Math.max(d.data[i], d.data[i + 1], d.data[i + 2]) / 255; d.data[i] = Math.min(255, 190 * v); d.data[i + 1] = Math.min(255, 222 * v); d.data[i + 2] = Math.min(255, 250 * v); }
  pg.putImageData(d, 0, 0); g.drawImage(p, (64 - p.width * k) >> 1, (64 - p.height * k) >> 1, p.width * k, p.height * k);
  return c.toDataURL();
}
/** A recipe card: cream card with a red line across the top, and the dish on it. */
function dishIcon(of) {
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'); g.imageSmoothingEnabled = false;
  const box = (x, y, w, h, col) => { g.fillStyle = col; g.fillRect(x * 4, y * 4, w * 4, h * 4); };
  box(1, 0, 14, 16, '#7a5c3a'); box(1.5, .5, 13, 15, '#f1e4c4'); box(1.5, 2, 13, .5, '#c8503c'); box(1.5, 14, 13, .5, '#d9c79c'); box(1.5, 12.5, 13, .5, '#d9c79c');
  const art = artOf(of), k = Math.max(1, Math.floor(44 / Math.max(art.width, art.height))); g.drawImage(art, (64 - art.width * k) >> 1, 34 - ((art.height * k) >> 1), art.width * k, art.height * k);
  return c.toDataURL();
}
export function icon(name) {
  if (iconCache[name]) return iconCache[name];
  if (ITEMS[name].plan) return iconCache[name] = planIcon(ITEMS[name].plan);
  if (ITEMS[name].dish) return iconCache[name] = dishIcon(ITEMS[name].dish);
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'); g.imageSmoothingEnabled = false;
  const art = artOf(name);
  const k = Math.floor(64 / art.width), off = (64 - art.width * k) >> 1;   // scaled up with hard edges, centred
  g.drawImage(art, off, off, art.width * k, art.height * k);
  return iconCache[name] = c.toDataURL();
}
/** Try another block-icon size (for comparing): clears the icon cache. */
export function setIconGrid(n) { ICON_GRID = n; for (const k in iconCache) delete iconCache[k]; }
export function pixelIcon(rows, pal) {
  const c = document.createElement('canvas'); c.width = c.height = 9; const g = c.getContext('2d');
  rows.forEach((row, y) => { for (let x = 0; x < row.length; x++) { const col = pal[row[x]]; if (col) { g.fillStyle = col; g.fillRect(x, y, 1, 1); } } });
  return c.toDataURL();
}
// Status icons: 11x11 shaded pixel art. O outline · b base · h highlight · w glint · s shadow · c detail
export const HEART = ['..OOO.OOO..', '.OwhbObbbO.', 'OwhbbbbbbsO', 'OhbbbbbbbsO', 'ObbbbbbbbsO', '.ObbbbbbsO.', '..ObbbbsO..', '...ObbsO...', '....OsO....', '.....O.....'];
export const LOAF = ['', '', '...OOOOO...', '..OwhhhbO..', '.OhhbcbbbO.', 'OhbbcbbcbsO', 'ObbcbbcbbsO', 'ObbbbbbbssO', '.OsssssssO.', '..OOOOOOO..'];
export const DROP = ['.....O.....', '....OhO....', '...OhbbO...', '...OwbbO...', '..OhwbbbO..', '.OhbbbbbsO.', '.ObbbbbbsO.', '.ObbbbbssO.', '..ObbbssO..', '...OOOOO...'];
export const BOLT = ['......OOOO.', '.....OhhbO.', '....OhbbO..', '...OhbbO...', '..OhbbbOOO.', '.OwhbbbbbO.', '.OOOObbsO..', '....ObsO...', '...ObsO....', '..OsO......', '..OO.......'];
export const THERMO = ['....OOO....', '...OhbsO...', '...OhbsO...', '...OhbsO...', '...OwbsO...', '...OhbsO...', '..OhbbbsO..', '.OhwbbbbsO.', '.ObbbbbbsO.', '..OsssssO..', '...OOOOO...'];
export const BUBBLE = ['', '...OOOOO...', '..OwwbbbO..', '.OwwbbbbbO.', '.OwbbbbbbO.', '.ObbbbbbsO.', '.ObbbbbbsO.', '..ObbbssO..', '...OOOOO...'];
export function shadedIcon(rows, full, empty, mode) {
  const c = document.createElement('canvas'); c.width = c.height = 11; const g = c.getContext('2d');
  rows.forEach((row, y) => { for (let x = 0; x < row.length; x++) {
    const ch = row[x]; if (ch === '.') continue;
    const useFull = mode === 'full' || (mode === 'halfL' && x <= 5) || (mode === 'halfR' && x >= 5);
    const col = (useFull ? full : empty)[ch]; if (col) { g.fillStyle = col; g.fillRect(x, y, 1, 1); }
  } });
  return c.toDataURL();
}
export const EMPTY = { O: '#1c1517', b: '#3a2f33', h: '#4a3e42', w: '#574a4e', s: '#2c2326', c: '#3a2f33' };
export const iconSet = (name, rows, full, halfMode) => ({ [name + 'Full']: shadedIcon(rows, full, EMPTY, 'full'), [name + 'Half']: shadedIcon(rows, full, EMPTY, halfMode), [name + 'Empty']: shadedIcon(rows, full, EMPTY, 'empty') });
// Painted status icons (44px, shown at 22px): a soft gradient body, dark rim and a glossy highlight
export const ICON_SHAPES = {
  heart: g => { g.moveTo(22, 39); g.bezierCurveTo(6, 27, 2, 17, 7, 10); g.bezierCurveTo(12, 3, 21, 5, 22, 12); g.bezierCurveTo(23, 5, 32, 3, 37, 10); g.bezierCurveTo(42, 17, 38, 27, 22, 39); },
  food: g => { g.moveTo(22, 14); g.bezierCurveTo(14, 8, 5, 13, 6, 23); g.bezierCurveTo(7, 33, 14, 40, 22, 37); g.bezierCurveTo(30, 40, 37, 33, 38, 23); g.bezierCurveTo(39, 13, 30, 8, 22, 14); },
  drop: g => { g.moveTo(22, 4); g.quadraticCurveTo(36, 21, 35, 28); g.arc(22, 28, 13, 0, Math.PI, false); g.quadraticCurveTo(8, 21, 22, 4); },
  bolt: g => { g.moveTo(27, 3); g.lineTo(9, 25); g.lineTo(20, 25); g.lineTo(15, 41); g.lineTo(35, 17); g.lineTo(24, 17); g.lineTo(31, 3); g.closePath(); },
  bubble: g => { g.arc(22, 22, 15, 0, TAU); },
};
export const ICON_PAINT = {
  heart: ['#ff8a8a', '#e3343e', '#9e1626', '#4a0a12'], food: ['#ff9a7a', '#e2463a', '#a51e24', '#4a1010'],
  drop: ['#a8dcff', '#3f92ec', '#1f5fb4', '#0c2a56'], bolt: ['#fff0a0', '#f6c232', '#d08a10', '#4a3000'], bubble: ['rgba(230,246,255,0.6)', 'rgba(170,215,250,0.4)', 'rgba(110,170,230,0.5)', '#2f6fae'],
};
export function paintIcon(kind, mode) {   // mode: full | empty | halfL | halfR
  const c = document.createElement('canvas'); c.width = c.height = 44; const g = c.getContext('2d'), [hi, mid, lo, rim] = ICON_PAINT[kind];
  const body = (fill) => { g.beginPath(); ICON_SHAPES[kind](g); g.fillStyle = fill; g.fill(); };
  const empty = () => { body('rgba(58,42,36,0.55)'); g.lineWidth = 2.4; g.strokeStyle = 'rgba(40,26,20,0.85)'; g.beginPath(); ICON_SHAPES[kind](g); g.stroke(); };
  const full = () => {
    const gr = g.createRadialGradient(15, 13, 2, 22, 24, 24); gr.addColorStop(0, hi); gr.addColorStop(0.45, mid); gr.addColorStop(1, lo); body(gr);
    g.lineWidth = 2.4; g.strokeStyle = rim; g.beginPath(); ICON_SHAPES[kind](g); g.stroke();
    if (kind === 'food') { g.strokeStyle = '#5a3a20'; g.lineWidth = 2.6; g.lineCap = 'round'; g.beginPath(); g.moveTo(22, 14); g.quadraticCurveTo(22, 8, 25, 5); g.stroke();
      g.fillStyle = '#5fa23e'; g.beginPath(); g.ellipse(29, 9, 6, 3, -0.5, 0, TAU); g.fill(); }
    g.fillStyle = 'rgba(255,255,255,0.75)'; g.beginPath(); g.ellipse(kind === 'drop' ? 17 : 14, kind === 'drop' ? 24 : 15, 4.5, 2.6, -0.7, 0, TAU); g.fill();
  };
  if (mode === 'full') full(); else if (mode === 'empty') empty();
  else { empty(); g.save(); g.beginPath(); mode === 'halfL' ? g.rect(0, 0, 22, 44) : g.rect(22, 0, 22, 44); g.clip(); full(); g.restore(); }
  return c;
}
export const iconSet2 = (name, kind, halfMode) => ({ [name + 'Full']: paintIcon(kind, 'full').toDataURL(), [name + 'Half']: paintIcon(kind, halfMode).toDataURL(), [name + 'Empty']: paintIcon(kind, 'empty').toDataURL() });
export const ICONS = {
  ...iconSet('heart', HEART, { O: '#3a0a0e', b: '#e0303a', h: '#ff7a80', w: '#ffffff', s: '#a01822' }, 'halfL'),
  ...iconSet('food', LOAF, { O: '#4a2a10', b: '#d69a4a', h: '#f0c47a', w: '#fff0c8', s: '#a86a28', c: '#b87a30' }, 'halfR'),
  ...iconSet('drop', DROP, { O: '#0e2a52', b: '#3d8ee8', h: '#8cc8ff', w: '#ffffff', s: '#2163b0' }, 'halfR'),
  ...iconSet('bolt', BOLT, { O: '#4a3400', b: '#f4c430', h: '#ffe680', w: '#ffffff', s: '#c08a10' }, 'halfL'),
  thermo: shadedIcon(THERMO, { O: '#3a0a0e', b: '#ef5a3c', h: '#ff9a80', w: '#ffffff', s: '#b02a1a' }, EMPTY, 'full'),
  bubble: shadedIcon(BUBBLE, { O: '#2a6aa8', b: '#bfe6ff', w: '#ffffff', s: 'rgba(120,180,230,0.75)' }, EMPTY, 'full'),
};

