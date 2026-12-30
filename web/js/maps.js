// Maps on the wall: the country from above, drawn like an old map from what the server says is there (maps.py). Map blocks side by side make one map; right-click for a close look.
import * as THREE from 'three';
import { BLOCKS, getBlock, getMeta, hooks } from './engine.js';
import { ICON_TINT, tileCanvas } from './icons.js';
import { bigWindow } from './mods.js';
import { net, send } from './net.js';
import { player } from './player.js';
import { scene } from './render.js';

const FAR = 28, spots = new Set(), hung = new Map(), sheets = new Map(), asked = new Set();      // where the map blocks are; 'x,y,z' of a map's corner -> its picture on the wall; -> what the server said is on it
const PAPER = [233, 217, 178], INK = '#3a2716', RED = '#a5301f';
export function trackMap(x, y, z, id) { const k = `${x},${y},${z}`; if (BLOCKS[id].map) spots.add(k); else if (!spots.delete(k)) return; stale = true; }
export function clearMaps() { for (const k of [...hung.keys()]) drop(k); spots.clear(); sheets.clear(); asked.clear(); colours.clear(); }
let stale = false, font = null, big = null;

/** Map blocks that hang side by side are one map: [corner, wide, high, meta], from the lower left as you look at it. */
const right = f => [[1, 0], [0, 1], [-1, 0], [0, -1]][f];
function groups() {
  const left = new Set([...spots].filter(k => BLOCKS[getBlock(...k.split(',').map(Number))]?.map)), out = [], has = (x, y, z, f) => left.has(`${x},${y},${z}`) && (getMeta(x, y, z) & 3) === f;
  for (const k of [...left]) {
    if (!left.has(k)) continue; let [x, y, z] = k.split(',').map(Number), w = 1, h = 1; const f = getMeta(x, y, z) & 3, [a, b] = right(f);
    while (has(x - a, y, z - b, f)) { x -= a; z -= b; } while (has(x, y - 1, z, f)) y--;
    while (has(x + a * w, y, z + b * w, f)) w++;
    while ([...Array(w).keys()].every(i => has(x + a * i, y + h, z + b * i, f))) h++;
    for (let i = 0; i < w; i++) for (let j = 0; j < h; j++) left.delete(`${x + a * i},${y + j},${z + b * i}`);
    out.push({ at: [x, y, z], w, h, f });
  }
  return out;
}

// ----- the picture -----
const colours = new Map();
/** What a block looks like from far above: the middle of all the colours of its top, a little faded. */
function colourOf(id) {
  if (colours.has(id)) return colours.get(id);
  const def = BLOCKS[id]; let c = PAPER;
  if (id && def?.tiles) {
    const px = tileCanvas(def.tiles[2], ICON_TINT[def.tint?.[2]]), d = px.getContext('2d').getImageData(0, 0, px.width, px.height).data, s = [0, 0, 0]; let n = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128) { n++; for (let k = 0; k < 3; k++) s[k] += d[i + k]; }
    if (n) c = s.map(v => v / n);
  }
  if (def?.liquid) c = [112, 158, 178];
  c = c.map((v, k) => (def?.liquid ? v * .85 : v * .68) + PAPER[k] * (def?.liquid ? .15 : .34)); colours.set(id, c); return c;
}
const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
/** The country, a pixel for a block, with light from the north-west, and ink along the water. */
function ground(m) {
  const c = document.createElement('canvas'); c.width = m.w; c.height = m.h; const g = c.getContext('2d'), im = g.createImageData(m.w, m.h), ids = new Uint16Array(bytes(m.ids).buffer), high = bytes(m.high), wet = i => BLOCKS[ids[i]]?.liquid;
  for (let z = 0, i = 0; z < m.h; z++) for (let x = 0; x < m.w; x++, i++) {
    const up = high[i] - high[x && z ? i - m.w - 1 : i], w = wet(i), shore = w && ((x && !wet(i - 1)) || (z && !wet(i - m.w)) || (x < m.w - 1 && !wet(i + 1)) || (z < m.h - 1 && !wet(i + m.w)));
    let k = shore ? .72 : w ? 1 + ((x * 7 + z * 13) % 11 === 0 ? .06 : 0) : 1 + Math.max(-.2, Math.min(.14, up * .05)); k *= .985 + ((x * 31 + z * 17 ^ x * z) % 5) * .008;
    const col = colourOf(ids[i]); for (let n = 0; n < 3; n++) im.data[i * 4 + n] = col[n] * k; im.data[i * 4 + 3] = 255;
  }
  g.putImageData(im, 0, 0); return c;
}
/** All of it: the country with its names, k pixels to a block of it. ratio: how wide it is for how high; what doesn't fit is left off at the edges. */
function paint(m, k, ratio) {
  m.ground ??= ground(m);
  const w = Math.min(m.w, Math.round(m.h * ratio)), h = Math.min(m.h, Math.round(m.w / ratio)), x0 = m.w - w >> 1, z0 = m.h - h >> 1, c = document.createElement('canvas'); c.width = w * k; c.height = h * k; const g = c.getContext('2d');
  g.imageSmoothingEnabled = false; g.drawImage(m.ground, x0, z0, w, h, 0, 0, w * k, h * k);
  const at = (x, z) => [(x + .5 - m.x - x0) * k, (z + .5 - m.z - z0) * k];
  // the edge: a line of ink, and the paper going brown
  const b = Math.max(2, Math.round(k / 2)); g.strokeStyle = INK; g.lineWidth = b; g.strokeRect(b * 2.5, b * 2.5, c.width - b * 5, c.height - b * 5); g.fillStyle = 'rgb(214,192,146)'; for (const [x, y, u, v] of [[0, 0, c.width, b * 2], [0, c.height - b * 2, c.width, b * 2], [0, 0, b * 2, c.height], [c.width - b * 2, 0, b * 2, c.height]]) g.fillRect(x, y, u, v);
  // which way is north
  { const n = Math.round(k * .8), X = c.width - k * 8, Y = k * 7; g.fillStyle = INK; for (let i = 0; i < 6; i++) g.fillRect(X - (i >> 1) * n - n / 2, Y + i * n, ((i >> 1) * 2 + 1) * n, n); g.fillRect(X - n / 2, Y + 6 * n, n, n * 3); g.font = `${Math.round(k * 5)}px VT323, monospace`; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillText('N', X, Y - n * .6); }
  const size = Math.max(16, Math.round(k * 5.6)); g.textBaseline = 'middle';
  for (const [name, x, z, kind = 'place', side = 's'] of m.places) {
    const [X, Y] = at(x, z), water = kind === 'water'; if (X < 0 || Y < 0 || X > c.width || Y > c.height) continue;
    g.font = `${size}px VT323, monospace`; g.lineJoin = 'round'; g.lineWidth = k * 1.3; g.strokeStyle = water ? 'rgba(150,186,196,.9)' : 'rgba(240,226,190,.92)';
    if (!water) for (const [q, col] of [[1.5, INK], [.85, RED]]) { g.fillStyle = col; const s = Math.round(q * k); g.fillRect(X - s, Y - s, 2 * s, 2 * s); }
    const gap = k * 2.6; g.textAlign = side === 'e' ? 'left' : side === 'w' ? 'right' : 'center'; const tx = X + (side === 'e' ? gap : side === 'w' ? -gap : 0), ty = Y + (water ? 0 : side === 's' ? gap + size * .35 : side === 'n' ? -gap - size * .35 : 0);
    g.strokeText(name, tx, ty); g.fillStyle = water ? '#1f4d63' : INK; g.fillText(name, tx, ty);
  }
  return { c, at };
}

// ----- on the wall -----
function drop(k) { const m = hung.get(k); if (!m) return; scene.remove(m); m.geometry.dispose(); m.material.map.dispose(); m.material.dispose(); hung.delete(k); }
function hang({ at: [x, y, z], w, h, f }, m) {
  const W = w - 2 / 16, H = h - 2 / 16, { c } = paint(m, 6, W / H), t = new THREE.CanvasTexture(c); t.magFilter = THREE.NearestFilter; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  const o = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshBasicMaterial({ map: t, polygonOffset: true, polygonOffsetFactor: -1 })), a = -f * Math.PI / 2, [rx, rz] = right(f), out = 1 / 16 + .004 - .5;
  o.rotation.y = a; o.position.set(x + .5 + rx * (w - 1) / 2 + Math.sin(a) * out, y + h / 2, z + .5 + rz * (w - 1) / 2 + Math.cos(a) * out); o.userData.is = `${w},${h},${f}`; scene.add(o); return o;
}
export function updateMaps() {
  if (!spots.size && !hung.size) return;
  if (!font) { font = document.fonts?.load('32px VT323').catch(() => {}) || Promise.resolve(); font.then(() => { font.ready = true; }); }
  if (!font.ready) return;
  const all = groups(), now = new Set(); stale = false;
  for (const g of all) {
    const k = g.at.join(), near = Math.hypot(g.at[0] - player.pos.x, g.at[2] - player.pos.z) < FAR, m = sheets.get(k); if (!near) continue; now.add(k);
    if (!m) { if (!asked.has(k)) { asked.add(k); send({ t: 'map?', at: g.at }); } continue; }
    const was = hung.get(k); if (was && was.userData.is === `${g.w},${g.h},${g.f}`) continue;
    drop(k); hung.set(k, hang(g, m));
  }
  for (const k of [...hung.keys()]) if (!now.has(k)) drop(k);
}
export function takeMap(m) { const k = m.at.join(); sheets.set(k, m); drop(k); stale = true; if (big?.k === k) big.draw(); }

// ----- a close look -----
hooks.readMap = (x, y, z) => {
  const g = groups().find(({ at: [a, b, c], w, h, f }) => { const [r, s] = right(f), i = r ? (x - a) * r : (z - c) * s; return i >= 0 && i < w && (r ? z === c : x === a) && y >= b && y < b + h; }); if (!g) return;
  const k = g.at.join(), win = bigWindow('map', 'Map', 'mapWin'), view = document.createElement('canvas'), pen = view.getContext('2d'); win.el.append(view); let base = null;
  const draw = () => { const m = sheets.get(k); if (!m) return; const s = Math.max(3, Math.floor(Math.min(innerWidth * .92 / m.w, (innerHeight - 110) / m.h))); base = paint(m, s, m.w / m.h); base.s = s; view.width = base.c.width; view.height = base.c.height; where(); };
  /** Where everybody is: an arrow for you, a dot with a name for the others. */
  const where = () => {
    if (!base) return; pen.drawImage(base.c, 0, 0); const s = base.s; pen.font = `${s * 4}px VT323, monospace`; pen.textAlign = 'center'; pen.textBaseline = 'alphabetic';
    for (const o of net.others.values()) { const [X, Y] = base.at(o.target.x - .5, o.target.z - .5); pen.fillStyle = INK; pen.fillRect(X - s * 1.2, Y - s * 1.2, s * 2.4, s * 2.4); pen.fillStyle = o.info.color || '#3f76e4'; pen.fillRect(X - s * .7, Y - s * .7, s * 1.4, s * 1.4); pen.lineWidth = s; pen.strokeStyle = 'rgba(240,226,190,.92)'; pen.strokeText(o.info.name, X, Y - s * 2); pen.fillStyle = INK; pen.fillText(o.info.name, X, Y - s * 2); }
    const [X, Y] = base.at(player.pos.x - .5, player.pos.z - .5); pen.save(); pen.translate(X, Y); pen.rotate(-player.yaw); pen.beginPath(); pen.moveTo(0, -s * 3); pen.lineTo(s * 2, s * 2.2); pen.lineTo(0, s * 1.1); pen.lineTo(-s * 2, s * 2.2); pen.closePath(); pen.lineWidth = s * .9; pen.strokeStyle = '#fff6dc'; pen.lineJoin = 'miter'; pen.stroke(); pen.fillStyle = '#d3271a'; pen.fill(); pen.restore();
  };
  big = { k, draw }; draw(); send({ t: 'map?', at: g.at });      // as it is now: people build things
  const every = setInterval(() => { if (!win.open) { clearInterval(every); if (big?.k === k) big = null; } else where(); }, 250);
};
