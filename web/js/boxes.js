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
