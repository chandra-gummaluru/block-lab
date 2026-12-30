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
function bookCell(item) {      // the spine, 8 x 16, and beside it a patch of the cover and one of the pages' edges
  const key = `book:${item}`; if (cells.has(key)) return cells.get(key);
  const n = cells.size, X = n % WIDE * CELL, Y = (n / WIDE | 0) * CELL, fill = (c, x, y, w, h) => { paper.fillStyle = c; paper.fillRect(X + x, Y + y, w, h); }, c = ITEMS[item].color, dark = '#' + [1, 3, 5].map(i => Math.round(parseInt(c.slice(i, i + 2), 16) * .62).toString(16).padStart(2, '0')).join(''); cells.set(key, n);
  fill(c, 0, 0, 16, 32); fill(dark, 0, 0, 2, 32); fill(dark, 14, 0, 2, 32); for (const y of [4, 24]) fill('#e3b448', 0, y, 16, 3); fill('#efe6cf', 4, 11, 8, 8); fill(c, 16, 0, 16, 16); fill('#efe6cf', 16, 16, 16, 16); tex.needsUpdate = true; return n;
}
/** A book with the foot of its spine at (x, y, z): w thick, h high and l deep. In 16ths, from the middle of the block. */
function volume(o, item, x, y, z, w, h, l) {
  const cell = bookCell(item), quad = (ps, shade, uvs) => { const b = o.pos.length / 3; ps.forEach((p, i) => { o.pos.push(p[0] / 16, p[1] / 16, p[2] / 16); o.uv.push((cell % WIDE + uvs[i][0] / 32) / WIDE, 1 - ((cell / WIDE | 0) + uvs[i][1] / 32) / WIDE); o.col.push(shade, shade, shade); }); o.idx.push(b, b + 1, b + 2, b, b + 2, b + 3); };
  const cover = Array(4).fill([24, 8]), pages = Array(4).fill([24, 24]), a = x - w / 2, b = x + w / 2, t = y + h, k = z - l;
  quad([[a, y, z], [b, y, z], [b, t, z], [a, t, z]], .95, [[0, 32], [16, 32], [16, 0], [0, 0]]); quad([[b, y, z], [b, y, k], [b, t, k], [b, t, z]], .7, cover); quad([[a, y, k], [a, y, z], [a, t, z], [a, t, k]], .7, cover);
  quad([[a, t, z], [b, t, z], [b, t, k], [a, t, k]], .8, cover); quad([[a + .4, t + .01, z - .5], [b - .4, t + .01, z - .5], [b - .4, t + .01, k], [a + .4, t + .01, k]], .9, pages);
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
  for (const [spot, item, count] of out) {
    if (!S.spots[spot]) break;
    const kind = !S.lie && (ITEMS[item].plan ? 'plan' : ITEMS[item].dish ? 'dish' : null);
    if (ITEMS[item].read && !S.lie) { const [x, y, z] = S.spots[spot]; volume(made[1], item, x - 8, y, z - 8, S.size * .74, S.size * .99, 8); continue; }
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
  if (++n % 8) return;
  for (const k of [...waiting]) { const [x, y, z] = at(k); if (MODEL[getBlock(x, y, z)]?.lid) { waiting.delete(k); lift(k, true); } }
  let left = 3;      // a few at a time
  for (const k of has.keys()) {
    const [x, y, z] = at(k), near = Math.abs(x - player.pos.x) < FAR && Math.abs(y - player.pos.y) < FAR && Math.abs(z - player.pos.z) < FAR, d = drawn.get(k);
    if (d && (!near || d.meta !== getMeta(x, y, z))) hide(k); else if (near && !d && left && BLOCKS[getBlock(x, y, z)].shows) { left--; show(k); }
  }
}
void CHUNK;
