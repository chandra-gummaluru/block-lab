// What you can see of the things in the world's boxes: what's on a shelf, a counter or a stove stands there for everybody to see (a block's `shows`), and a
// chest's lid is up while anybody is looking in it (its model's `lid`). The server says what's in them and which are open (room.py).
import * as THREE from 'three';
import { BLOCKS, CHUNK, ITEMS, MODEL, getBlock, getChunk, getMeta, hooks, lidsUp, sunk } from './engine.js';
import { addSway, scene, solidMat } from './render.js';
import { bodyGeometry } from './bodies.js';
import { dropLook } from './interaction.js';
import { player } from './player.js';

const has = new Map(), drawn = new Map(), lids = new Map(), FAR = 18;      // 'x,y,z' -> [[item, count] or 0]; -> what's drawn of it; -> an open lid
// the pictures of all the items that are out somewhere, on one sheet, so that what's on a shelf is drawn in one go
const CELL = 32, WIDE = 32, sheet = document.createElement('canvas'); sheet.width = sheet.height = CELL * WIDE;
const paper = sheet.getContext('2d'), tex = new THREE.CanvasTexture(sheet); tex.magFilter = tex.minFilter = THREE.NearestFilter; tex.generateMipmaps = false; tex.colorSpace = THREE.SRGBColorSpace;
const sheetMat = new THREE.MeshBasicMaterial({ map: tex, alphaTest: 0.5, vertexColors: true }); addSway(sheetMat, 'wind');
const cells = new Map();
const at = k => k.split(',').map(Number);

/** An item's shape and where its picture is on the sheet, or null while the picture is still being made. */
function lookOf(item, again) {
  const look = dropLook(item); if (!look.flat) return look;
  if (!look.cut) { (look.ready ??= []).push(again); return null; }
  if (!cells.has(item)) { const n = cells.size; if (n >= WIDE * WIDE) return null; cells.set(item, n); paper.imageSmoothingEnabled = false; paper.drawImage(look.img, n % WIDE * CELL, (n / WIDE | 0) * CELL, CELL, CELL); tex.needsUpdate = true; }
  return look;
}
// Schematics and recipes are kept rolled up on a shelf, their ends to the front
const PAPERS = { plan: ['#2f69a8', '#173e6b', '#8fb8e0', '#d8c28a'], dish: ['#f1e4c4', '#a98e60', '#fff8e4', '#c8503c'] };      // the paper, the gaps between its turns, its edge, and the ribbon round it
const END = ['..eeee..', '.eppppe.', 'epgggppe', 'epgppgpe', 'epgpggpe', 'eppgpppe', '.epppge.', '..eeee..'];
function paperCell(kind) {      // the end of a roll, 16 x 16, and beside it a patch of each of its colours
  const key = `roll:${kind}`; if (cells.has(key)) return cells.get(key);
  const n = cells.size, X = n % WIDE * CELL, Y = (n / WIDE | 0) * CELL, [p, g, e, r] = PAPERS[kind]; cells.set(key, n);
  END.forEach((row, y) => [...row].forEach((c, x) => { if (c === '.') return; paper.fillStyle = { e, p, g }[c]; paper.fillRect(X + x * 2, Y + y * 2, 2, 2); }));
  [p, r, e].forEach((c, i) => { paper.fillStyle = c; paper.fillRect(X + 16, Y + i * 8, 16, 8); }); tex.needsUpdate = true; return n;
}
/** A roll with the middle of its front end at (x, y, z), w thick and l long, going back into the shelf. In 16ths, from the middle of the block. */
function roll(o, kind, x, y, z, w, l) {
  const cell = paperCell(kind), at_ = (u, v) => [(cell % WIDE + u / 32) / WIDE, 1 - ((cell / WIDE | 0) + v / 32) / WIDE];
  const quad = (ps, shade, uvs) => { const b = o.pos.length / 3; ps.forEach((p, i) => { o.pos.push(p[0] / 16, p[1] / 16, p[2] / 16); o.uv.push(...at_(...uvs[i])); o.col.push(shade, shade, shade); }); o.idx.push(b, b + 1, b + 2, b, b + 2, b + 3); };
  const tube = (rx, ry, z0, z1, i) => {      // the sides of a box along z
    const c = Array(4).fill([24, i * 8 + 4]), [a, b, d, e] = [x - rx, x + rx, y - ry, y + ry];
    quad([[a, e, z1], [b, e, z1], [b, e, z0], [a, e, z0]], 1, c); quad([[a, d, z0], [b, d, z0], [b, d, z1], [a, d, z1]], .55, c); quad([[b, d, z1], [b, d, z0], [b, e, z0], [b, e, z1]], .8, c); quad([[a, d, z0], [a, d, z1], [a, e, z1], [a, e, z0]], .8, c);
  };
  const h = w / 2; tube(h, h / 2, z - l, z, 0); tube(h / 2, h, z - l, z, 0); tube(h * .75, h * .75, z - l, z, 0); tube(h * 1.08, h * .56, z - 1.7, z - .9, 1); tube(h * .56, h * 1.08, z - 1.7, z - .9, 1); tube(h * .82, h * .82, z - 1.7, z - .9, 1);
  quad([[x - h, y - h, z], [x + h, y - h, z], [x + h, y + h, z], [x - h, y + h, z]], .95, [[0, 16], [16, 16], [16, 0], [0, 0]]);
}
// Books stand upright, their spines to the front
function bookCell(item) {      // the spine, 16 x 32, and beside it a patch of the cover and one of the pages' edges
  const key = `book:${item}`; if (cells.has(key)) return cells.get(key);
  const n = cells.size, X = n % WIDE * CELL, Y = (n / WIDE | 0) * CELL, fill = (c, x, y, w, h) => { paper.fillStyle = c; paper.fillRect(X + x, Y + y, w, h); }, base = ITEMS[item].color, mix = k => '#' + [1, 3, 5].map(i => Math.max(0, Math.min(255, Math.round(parseInt(base.slice(i, i + 2), 16) * k + (k > 1 ? 5 : 0)))).toString(16).padStart(2, '0')).join(''), gold = '#94794a'; cells.set(key, n);
  [.5, .66, .78, .86, .92, .95, .92, .86, .78, .66, .5].forEach((k, i) => fill(mix(k), Math.round(i * 16 / 11), 0, 2, 32));      // round, so it catches the light in the middle
  for (const y of [2, 4, 27, 29]) fill(gold, 1, y, 14, 1); for (const y of [8, 23]) fill(mix(.55), 0, y, 16, 1);
  fill(mix(.74), 3, 11, 10, 9); fill(gold, 4, 11, 8, 1); fill(gold, 4, 19, 8, 1); fill(gold, 5, 14, 6, 1); fill(gold, 6, 16, 4, 1);      // where its title is stamped, too small to read
  fill(mix(.92), 16, 0, 16, 16); fill('#efe6cf', 16, 16, 16, 16); for (let x = 17; x < 32; x += 3) fill('#d5c8a4', x, 16, 1, 16); tex.needsUpdate = true; return n;
}
/** A book with the foot of its spine at (x, y, z): w thick, h high and l deep, leaning to the left. In 16ths, from the middle of the block. */
function volume(o, item, x, y, z, w, h, l, lean = 0) {
  const cell = bookCell(item), cs = Math.cos(lean), sn = Math.sin(lean), a = -w / 2, b = w / 2, k = z - l;
  const quad = (ps, shade, uvs) => { const q = o.pos.length / 3; ps.forEach((p, i) => { const u = p[0] - a; o.pos.push((x + a + u * cs - p[1] * sn) / 16, (y + u * sn + p[1] * cs) / 16, p[2] / 16); o.uv.push((cell % WIDE + uvs[i][0] / 32) / WIDE, 1 - ((cell / WIDE | 0) + uvs[i][1] / 32) / WIDE); o.col.push(shade, shade, shade); }); o.idx.push(q, q + 1, q + 2, q, q + 2, q + 3); };
  const cover = Array(4).fill([24, 8]), f = z - .35;      // the spine is round: its edges are further in than its middle
  const m0 = a + w * .25, m1 = b - w * .25;
  quad([[a, 0, f], [m0, 0, z], [m0, h, z], [a, h, f]], .8, [[0, 32], [4, 32], [4, 0], [0, 0]]); quad([[m0, 0, z], [m1, 0, z], [m1, h, z], [m0, h, z]], 1, [[4, 32], [12, 32], [12, 0], [4, 0]]); quad([[m1, 0, z], [b, 0, f], [b, h, f], [m1, h, z]], .8, [[12, 32], [16, 32], [16, 0], [12, 0]]);
  quad([[b, 0, f], [b, 0, k], [b, h, k], [b, h, f]], .7, cover); quad([[a, 0, k], [a, 0, f], [a, h, f], [a, h, k]], .7, cover);
  const t = h - .35, e = .3; quad([[a, h, f], [a + e, h, f], [a + e, h, k], [a, h, k]], .85, cover); quad([[b - e, h, f], [b, h, f], [b, h, k], [b - e, h, k]], .85, cover); quad([[a, h, f], [m0, h, z], [m1, h, z], [b, h, f]], .85, cover);
  quad([[a + e, t, f], [b - e, t, f], [b - e, t, k], [a + e, t, k]], .95, [[16.5, 31.5], [31.5, 31.5], [31.5, 16.5], [16.5, 16.5]]); quad([[a + e, t, f - .4], [b - e, t, f - .4], [b - e, h, f - .4], [a + e, h, f - .4]], .6, cover);      // the pages, down between the covers
}
/** How much of the sky the block gets: what its own part of the chunk was drawn with. */
function skyOf(x, y, z) {
  const ch = getChunk(x >> 4, z >> 4), g = ch?.mesh?.geometry; if (!g) return null;
  const p = g.attributes.position.array, s = g.attributes.sky.array, k = g.attributes.sky.normalized ? 1 / (s instanceof Uint8Array ? 255 : 65535) : 1, off = ch.mesh.position, a = x - off.x, b = y - off.y, c = z - off.z; let best = -1;
  for (let i = 0, j = 0; j < s.length; i += 3, j++) if (p[i] > a - .01 && p[i] < a + 1.01 && p[i + 1] > b - .6 && p[i + 1] < b + 1.01 && p[i + 2] > c - .01 && p[i + 2] < c + 1.01 && s[j] > best) best = s[j];
  return best < 0 ? 1 : best * k;
}
function hide(k) { const d = drawn.get(k); if (!d) return; drawn.delete(k); for (const m of d.meshes) { scene.remove(m); m.geometry.dispose(); } }
function show(k) {
  const [x, y, z] = at(k), def = BLOCKS[getBlock(x, y, z)], S = def.shows, sky = skyOf(x, y, z); if (sky === null) return;
  const list = has.get(k), out = [], made = [{ pos: [], uv: [], col: [], idx: [] }, { pos: [], uv: [], col: [], idx: [] }];
  for (const [i, s] of S.slots.entries()) { const it = list[s]; if (it && ITEMS[it[0]]) out.push([S.pack ? out.length : i, ...it]); }
  if (S.books) {      // side by side from the left, a gap where one's missing; the last one leans on the others
    let first = 0;
    for (const [y, n] of S.books) {
      const row = list.slice(first, first + n).map(it => it && ITEMS[it[0]]?.read ? it[0] : null); let x = 1.15, last = -1;
      row.forEach((item, i) => {
        if (!item) { x += 2.6; return; }
        const r = Math.abs(Math.sin((first + i + 1) * 12.9898) * 43758.5453) % 1, w = 2.15 + r * .4, h = 5.3 + (r * 7 % 1) * .75, l = 9.5 + (r * 13 % 1), lean = i && last === i - 1 && i < n - 1 && !row.slice(i + 1).some(Boolean) ? .17 : 0;
        if (lean) x += h * Math.sin(lean); volume(made[1], item, x + w / 2 - 8, y, 14.4 - 8 - (r * 5 % 1) * .5, w, h, l, lean); x += w + .06; last = i;
      });
      first += n;
    }
  }
  for (const [spot, item, count] of out) {
    if (!S.spots[spot]) break;
    const kind = !S.lie && (ITEMS[item].plan ? 'plan' : ITEMS[item].dish ? 'dish' : null);
    if (ITEMS[item].read && S.books) continue;
    if (ITEMS[item].read && !S.lie) { const [x, y, z] = S.spots[spot]; volume(made[1], item, x - 8, y, z - 8, S.size * .52, S.size * 1.02, 8); continue; }
    if (kind) { const [x, y, z] = S.spots[spot], w = S.size * .54; for (const [a, b, c] of (count > 1 ? [[-.5, 0, 1.8], [.5, 0, 1.3], [0, .85, .8]] : [[0, 0, 1.6]]).slice(0, count)) roll(made[1], kind, x - 8 + a * w, y + w * (.52 + b), z - 8 + c, w, 9); continue; }
    const look = lookOf(item, () => hide(k)); if (!look) continue;      // drawn again once its picture is there
    const flat = look.flat, o = made[flat ? 1 : 0], size = S.size / 16 * (flat ? 1 : .82), [sx, sy, sz] = S.spots[spot].map(v => v / 16);
    const src = flat ? look.cut : { pos: look.geo.attributes.position.array, uv: look.geo.attributes.uv.array, col: look.geo.attributes.color.array, idx: look.geo.index.array };
    const cell = cells.get(item), n = flat && count > 1 && !S.lie ? 2 : 1;
    for (let c = 0; c < n; c++) {      // more than one: another behind it
      const base = o.pos.length / 3;
      for (let i = 0; i < src.pos.length; i += 3) {
        let [a, b, d] = [src.pos[i] * size, src.pos[i + 1] * size, src.pos[i + 2] * size];
        if (S.lie && flat) [b, d] = [d + size / 32 + .002, -b]; else b += size / 2;
        o.pos.push(sx - .5 + a + c * .03, sy + b, sz - .5 + d - c * .1);
      }
      for (let i = 0; i < src.uv.length; i += 2) if (flat) o.uv.push((cell % WIDE + src.uv[i]) / WIDE, 1 - ((cell / WIDE | 0) + 1 - src.uv[i + 1]) / WIDE); else o.uv.push(src.uv[i], src.uv[i + 1]);
      for (const v of src.col) o.col.push(v * (c ? .8 : 1)); for (const v of src.idx) o.idx.push(v + base);
    }
  }
  const meshes = [], meta = getMeta(x, y, z);
  made.forEach((o, i) => { if (!o.idx.length) return; const m = new THREE.Mesh(geometry(o, sky), i ? sheetMat : solidMat); m.position.set(x + .5, y - sunk(x, y, z), z + .5); m.rotation.y = -(meta & 3) * Math.PI / 2; scene.add(m); meshes.push(m); });
  drawn.set(k, { meshes, meta, id: def.id });
}
function geometry(o, sky) {
  const g = new THREE.BufferGeometry(), n = o.pos.length / 3;
  for (const [k, v, w] of [['position', o.pos, 3], ['uv', o.uv, 2], ['color', o.col, 3], ['sway', new Float32Array(n), 1], ['sky', new Float32Array(n).fill(sky), 1]]) g.setAttribute(k, new THREE.Float32BufferAttribute(v, w));
  g.setIndex(o.idx); g.computeBoundingSphere(); return g;
}

// ----- lids -----
const stale = new Set(), redraw = (x, z) => stale.add(`${x >> 4},${z >> 4}`);      // chunks to draw again, at the next frame (not while a message from the server is being read)
function lift(k, up) {
  const l = lids.get(k); if (l) { l.to = up ? 1 : 0; l.gone = 0; return; } if (!up) return;
  const [x, y, z] = at(k), id = getBlock(x, y, z), M = MODEL[id]; if (!M?.lid) return;
  const [x0, y0, z0, x1, y1, z1] = M.lid, geo = bodyGeometry([[0, 0, 0, BLOCKS[id].name, 0]], [M.lid]).translate(-.5, -y0, -z0), sky = skyOf(x, y, z) ?? 1; geo.attributes.sky.array.fill(sky);
  const g = new THREE.Group(), m = new THREE.Mesh(geo, solidMat); g.add(m); m.position.set(0, y0, z0 - .5); g.position.set(x + .5, y - sunk(x, y, z), z + .5); g.rotation.y = -(getMeta(x, y, z) & 3) * Math.PI / 2; scene.add(g);
  lids.set(k, { g, m, id, now: 0, to: 1, gone: 0 }); lidsUp.add(k); redraw(x, z); void x0; void x1; void y1; void z1;
}
function unlift(k) { const l = lids.get(k); if (l) { scene.remove(l.g); l.m.geometry.dispose(); lids.delete(k); } if (lidsUp.delete(k)) redraw(at(k)[0], at(k)[2]); }

export function boxMessage(m) {
  if (m.all) { clearBoxes(); for (const [k, v] of Object.entries(m.all)) has.set(k, v); for (const a of m.lids || []) waiting.add(a.join()); return; }
  const k = m.at.join(); if (m.t === 'lid') { waiting.delete(k); lift(k, m.open); return; }
  has.set(k, m.has); hide(k);
}
const waiting = new Set();      // open already when you came in, before their chunk did
export function boxGone(x, y, z) { const k = `${x},${y},${z}`; if (drawn.has(k) && drawn.get(k).id !== getBlock(x, y, z)) hide(k); if (has.has(k) && !BLOCKS[getBlock(x, y, z)].container) has.delete(k); if (lids.has(k) && lids.get(k).id !== getBlock(x, y, z)) unlift(k); }
export function clearBoxes() { for (const k of [...drawn.keys()]) hide(k); for (const k of [...lids.keys()]) { const l = lids.get(k); scene.remove(l.g); lids.delete(k); } lidsUp.clear(); has.clear(); waiting.clear(); }
let n = 0;
export function updateBoxes(dt) {
  for (const k of stale) { const ch = getChunk(...at(k)); if (ch) hooks.chunkDirty(ch); } stale.clear();
  for (const [k, l] of lids) {
    l.now += Math.sign(l.to - l.now) * Math.min(Math.abs(l.to - l.now), dt * 3.6); const e = 1 - (1 - l.now) ** 3; l.m.rotation.x = -e * 1.4;
    if (!l.to && !l.now) { if (!l.gone) { lidsUp.delete(k); redraw(at(k)[0], at(k)[2]); } if ((l.gone += dt || .001) > .25) unlift(k); }      // the chunk is drawn with the lid down again before this one goes
    else if (l.to && !lidsUp.has(k)) { lidsUp.add(k); redraw(at(k)[0], at(k)[2]); }
  }
  if (++n % 4) return;
  for (const k of [...waiting]) { const [x, y, z] = at(k); if (MODEL[getBlock(x, y, z)]?.lid) { waiting.delete(k); lift(k, true); } }
  let left = 5;      // a few at a time
  for (const k of has.keys()) {
    const [x, y, z] = at(k), near = Math.abs(x - player.pos.x) < FAR && Math.abs(y - player.pos.y) < FAR && Math.abs(z - player.pos.z) < FAR, d = drawn.get(k);
    if (d && (!near || d.meta !== getMeta(x, y, z))) hide(k); else if (near && !d && left && BLOCKS[getBlock(x, y, z)].shows) { left--; show(k); }
  }
}
void CHUNK;
