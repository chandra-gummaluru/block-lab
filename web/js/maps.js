// Maps on the wall: the country from above, drawn like an old map from what the server says is there (maps.py). Map
// blocks side by side make one map; right-click for a close look.
import * as THREE from 'three';
import { BLOCKS, getBlock, getMeta, hooks } from './engine.js';
import { ICON_TINT, tileCanvas } from './icons.js';
import { bigWindow } from './mods.js';
import { net, send } from './net.js';
import { player } from './player.js';
import { G } from './state.js';
import { hungUp, scene } from './render.js';
import { skyOf } from './boxes.js';

// where the map blocks are; 'x,y,z' of a map's corner -> its picture on the wall; -> what the server said is on it
const FAR = 28;
const spots = new Set();
const hung = new Map();
const sheets = new Map();
const asked = new Set();
const PAPER = [233, 217, 178];
const INK = '#3a2716';
const RED = '#a5301f';

export function trackMap(x, y, z, id) {
  const k = `${x},${y},${z}`;
  if (BLOCKS[id].map) spots.add(k);
  else spots.delete(k);
}

export function clearMaps() {
  for (const k of [...hung.keys()]) drop(k);
  spots.clear();
  sheets.clear();
  asked.clear();
  colours.clear();
}

let font = null;
let big = null;

/** Map blocks that hang side by side are one map: [corner, wide, high, meta], from the lower left as you look at it. */
const right = f =>
  [
    [1, 0],
    [0, 1],
    [-1, 0],
    [0, -1],
  ][f];

function groups() {
  const left = new Set([...spots].filter(k => BLOCKS[getBlock(...k.split(',').map(Number))]?.map));
  const out = [];
  const has = (x, y, z, f) => left.has(`${x},${y},${z}`) && (getMeta(x, y, z) & 3) === f;
  for (const k of [...left]) {
    if (!left.has(k)) continue;
    let [x, y, z] = k.split(',').map(Number);
    let w = 1;
    let h = 1;
    const f = getMeta(x, y, z) & 3;
    const [a, b] = right(f);
    while (has(x - a, y, z - b, f)) {
      x -= a;
      z -= b;
    }
    while (has(x, y - 1, z, f)) y--;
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
  const def = BLOCKS[id];
  let c = PAPER;
  if (id && def?.tiles) {
    const px = tileCanvas(def.tiles[2], ICON_TINT[def.tint?.[2]]);
    const d = px.getContext('2d').getImageData(0, 0, px.width, px.height).data;
    const s = [0, 0, 0];
    let n = 0;
    for (let i = 0; i < d.length; i += 4)
      if (d[i + 3] > 128) {
        n++;
        for (let k = 0; k < 3; k++) s[k] += d[i + k];
      }
    if (n) c = s.map(v => v / n);
  }
  if (def?.liquid) c = [112, 158, 178];
  c = c.map((v, k) => (def?.liquid ? v * 0.85 : v * 0.68) + PAPER[k] * (def?.liquid ? 0.15 : 0.34));
  colours.set(id, c);
  return c;
}

const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));

/** The country, a pixel for a block, with light from the north-west, and ink along the water. */
function ground(m) {
  const c = document.createElement('canvas');
  c.width = m.w;
  c.height = m.h;
  const g = c.getContext('2d');
  const im = g.createImageData(m.w, m.h);
  const ids = new Uint16Array(bytes(m.ids).buffer);
  const high = bytes(m.high);
  const wet = i => BLOCKS[ids[i]]?.liquid;
  for (let z = 0, i = 0; z < m.h; z++)
    for (let x = 0; x < m.w; x++, i++) {
      const up = high[i] - high[x && z ? i - m.w - 1 : i];
      const w = wet(i);
      const shore =
        w &&
        ((x && !wet(i - 1)) || (z && !wet(i - m.w)) || (x < m.w - 1 && !wet(i + 1)) || (z < m.h - 1 && !wet(i + m.w)));
      let k = shore
        ? 0.72
        : w
          ? 1 + ((x * 7 + z * 13) % 11 === 0 ? 0.06 : 0)
          : 1 + Math.max(-0.2, Math.min(0.14, up * 0.05));
      k *= 0.985 + (((x * 31 + z * 17) ^ (x * z)) % 5) * 0.008;
      const col = colourOf(ids[i]);
      for (let n = 0; n < 3; n++) im.data[i * 4 + n] = col[n] * k;
      im.data[i * 4 + 3] = 255;
    }
  g.putImageData(im, 0, 0);
  return c;
}

/** All of it: the country with its names, k pixels to a block of it. ratio: how wide it is for how high; what doesn't fit is left off at the edges. */
export function paint(m, k, ratio) {
  m.ground ??= ground(m);
  const w = Math.min(m.w, Math.round(m.h * ratio));
  const h = Math.min(m.h, Math.round(m.w / ratio));
  const x0 = (m.w - w) >> 1;
  const z0 = (m.h - h) >> 1;
  const c = document.createElement('canvas');
  c.width = w * k;
  c.height = h * k;
  const g = c.getContext('2d');
  g.imageSmoothingEnabled = false;
  g.drawImage(m.ground, x0, z0, w, h, 0, 0, w * k, h * k);
  const at = (x, z) => [(x + 0.5 - m.x - x0) * k, (z + 0.5 - m.z - z0) * k];
  // the edge: a line of ink, and the paper going brown
  const b = Math.max(2, Math.round(k / 2));
  g.strokeStyle = INK;
  g.lineWidth = b;
  g.strokeRect(b * 2.5, b * 2.5, c.width - b * 5, c.height - b * 5);
  g.fillStyle = 'rgb(214,192,146)';
  for (const [x, y, u, v] of [
    [0, 0, c.width, b * 2],
    [0, c.height - b * 2, c.width, b * 2],
    [0, 0, b * 2, c.height],
    [c.width - b * 2, 0, b * 2, c.height],
  ])
    g.fillRect(x, y, u, v);
  // which way is north
  {
    const n = Math.round(k * 0.8);
    const X = c.width - k * 8;
    const Y = k * 7;
    g.fillStyle = INK;
    for (let i = 0; i < 6; i++) g.fillRect(X - (i >> 1) * n - n / 2, Y + i * n, ((i >> 1) * 2 + 1) * n, n);
    g.fillRect(X - n / 2, Y + 6 * n, n, n * 3);
    g.font = `${Math.round(k * 5)}px VT323, monospace`;
    g.textAlign = 'center';
    g.textBaseline = 'alphabetic';
    g.fillText('N', X, Y - n * 0.6);
  }
  const size = Math.max(16, Math.round(k * 5.6));
  g.textBaseline = 'middle';
  for (const [name, x, z, kind = 'place', side = 's'] of m.places) {
    const [X, Y] = at(x, z);
    const water = kind === 'water';
    if (X < 0 || Y < 0 || X > c.width || Y > c.height) continue;
    g.font = `${size}px VT323, monospace`;
    g.lineJoin = 'round';
    g.lineWidth = k * 1.3;
    g.strokeStyle = water ? 'rgba(150,186,196,.9)' : 'rgba(240,226,190,.92)';
    if (!water)
      for (const [q, col] of [
        [1.5, INK],
        [0.85, RED],
      ]) {
        g.fillStyle = col;
        const s = Math.round(q * k);
        g.fillRect(X - s, Y - s, 2 * s, 2 * s);
      }
    const gap = k * 2.6;
    g.textAlign = side === 'e' ? 'left' : side === 'w' ? 'right' : 'center';
    const tx = X + (side === 'e' ? gap : side === 'w' ? -gap : 0);
    const ty = Y + (water ? 0 : side === 's' ? gap + size * 0.35 : side === 'n' ? -gap - size * 0.35 : 0);
    g.strokeText(name, tx, ty);
    g.fillStyle = water ? '#1f4d63' : INK;
    g.fillText(name, tx, ty);
  }
  return { c, at };
}

// ----- on the wall -----
function drop(k) {
  const m = hung.get(k);
  if (!m) return;
  scene.remove(m);
  m.geometry.dispose();
  m.material.map.dispose();
  m.material.dispose();
  hung.delete(k);
}

function hang({ at: [x, y, z], w, h, f }, m, sky) {
  const W = w - 2 / 16;
  const H = h - 2 / 16;
  const { c } = paint(m, 6, W / H);
  const t = new THREE.CanvasTexture(c);
  t.magFilter = THREE.NearestFilter;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  const o = new THREE.Mesh(
    new THREE.PlaneGeometry(W, H),
    hungUp(new THREE.MeshBasicMaterial({ map: t, polygonOffset: true, polygonOffsetFactor: -1 }), sky),
  );
  const a = (-f * Math.PI) / 2;
  const [rx, rz] = right(f);
  const out = 1 / 16 + 0.004 - 0.5;
  o.rotation.y = a;
  o.position.set(
    x + 0.5 + (rx * (w - 1)) / 2 + Math.sin(a) * out,
    y + h / 2,
    z + 0.5 + (rz * (w - 1)) / 2 + Math.cos(a) * out,
  );
  o.userData.is = `${w},${h},${f}`;
  scene.add(o);
  return o;
}

export function updateMaps() {
  if (!spots.size && !hung.size) return;
  if (!font) {
    font = document.fonts?.load('32px VT323').catch(() => {}) || Promise.resolve();
    font.then(() => {
      font.ready = true;
    });
  }
  if (!font.ready) return;
  const all = groups();
  const now = new Set();
  for (const g of all) {
    const k = g.at.join();
    const near = Math.hypot(g.at[0] - player.pos.x, g.at[2] - player.pos.z) < FAR;
    const m = sheets.get(k);
    if (!near) continue;
    now.add(k);
    if (!m) {
      if (!asked.has(k)) {
        asked.add(k);
        send({ t: 'map?', at: g.at });
      }
      continue;
    }
    const was = hung.get(k);
    if (was && was.userData.is === `${g.w},${g.h},${g.f}`) continue;
    const sky = skyOf(...g.at);
    if (sky === null) continue; // (the wall isn't drawn yet)
    drop(k);
    hung.set(k, hang(g, m, sky));
  }
  for (const k of [...hung.keys()]) if (!now.has(k)) drop(k);
}

export function takeMap(m) {
  const k = m.at.join();
  sheets.set(k, m);
  drop(k);
  if (big?.k === k) big.draw();
}

// ----- a close look -----
/** You, on the map: a marker drawn square by square, like everything else, turned in sixteenths of a circle. turn: how far round, clockwise from north. */
const markers = new Map();
const MARK = 15;

function marker(turn) {
  const step = ((Math.round(turn / (Math.PI / 8)) % 16) + 16) % 16;
  if (markers.has(step)) return markers.get(step);
  const c = document.createElement('canvas');
  c.width = c.height = MARK;
  const g = c.getContext('2d');
  const a = (step * Math.PI) / 8;
  const mid = (MARK - 1) / 2;
  // which part of the arrow a square is in, once it's turned back to point north: 'l'eft half, 'r'ight half, or none
  const part = (x, y) => {
    const u = (x - mid) * Math.cos(a) + (y - mid) * Math.sin(a);
    const v = (y - mid) * Math.cos(a) - (x - mid) * Math.sin(a);
    const inside = Math.abs(u) <= (v + 6.2) * 0.36 && v <= 2.6 + Math.abs(u) * 0.6;
    return inside ? (u < 0 ? 'l' : 'r') : null;
  };
  const FILL = { l: '#f4f1e6', r: '#b9b4a4' };
  const EDGE = '#241a12';
  for (let y = 0; y < MARK; y++)
    for (let x = 0; x < MARK; x++) {
      const p = part(x, y);
      const edge =
        !p &&
        [
          [1, 0],
          [-1, 0],
          [0, 1],
          [0, -1],
        ].some(([i, j]) => part(x + i, y + j));
      if (p || edge) {
        g.fillStyle = p ? FILL[p] : EDGE;
        g.fillRect(x, y, 1, 1);
      }
    }
  markers.set(step, c);
  return c;
}

hooks.readMap = (x, y, z) => {
  const g = groups().find(({ at: [a, b, c], w, h, f }) => {
    const [r, s] = right(f);
    const i = r ? (x - a) * r : (z - c) * s;
    return i >= 0 && i < w && (r ? z === c : x === a) && y >= b && y < b + h;
  });
  if (g) lookAt(g.at.join(), 'Map', () => send({ t: 'map?', at: g.at }));
};

/** A map in a window of its own. ask: has the server send it as it is now. */
function lookAt(k, title, ask) {
  const win = bigWindow('map', title, 'mapWin');
  const view = document.createElement('canvas');
  const pen = view.getContext('2d');
  win.el.append(view);
  let base = null;
  const draw = () => {
    const m = sheets.get(k);
    if (!m) return;
    const s = Math.max(3, Math.floor(Math.min((innerWidth * 0.92) / m.w, (innerHeight - 110) / m.h)));
    base = paint(m, s, m.w / m.h);
    base.s = s;
    view.width = base.c.width;
    view.height = base.c.height;
    where();
  };
  /** Where everybody is: a marker for you, a dot with a name for the others. */
  const where = () => {
    if (!base) return;
    pen.drawImage(base.c, 0, 0);
    const s = base.s;
    pen.font = `${s * 4}px VT323, monospace`;
    pen.textAlign = 'center';
    pen.textBaseline = 'alphabetic';
    for (const o of net.others.values()) {
      const [X, Y] = base.at(o.target.x - 0.5, o.target.z - 0.5);
      pen.fillStyle = INK;
      pen.fillRect(X - s * 1.2, Y - s * 1.2, s * 2.4, s * 2.4);
      pen.fillStyle = o.info.color || '#3f76e4';
      pen.fillRect(X - s * 0.7, Y - s * 0.7, s * 1.4, s * 1.4);
      pen.lineWidth = s;
      pen.strokeStyle = 'rgba(240,226,190,.92)';
      pen.strokeText(o.info.name, X, Y - s * 2);
      pen.fillStyle = INK;
      pen.fillText(o.info.name, X, Y - s * 2);
    }
    const [X, Y] = base.at(player.pos.x - 0.5, player.pos.z - 0.5);
    const k = Math.max(2, Math.round(s / 2));
    const left = Math.round(X - (MARK * k) / 2);
    const top = Math.round(Y - (MARK * k) / 2);
    pen.imageSmoothingEnabled = false;
    pen.drawImage(marker(-player.yaw), left, top, MARK * k, MARK * k);
  };
  // as it is now: people build things
  big = { k, draw };
  draw();
  ask();
  const every = setInterval(() => {
    if (!win.open) {
      clearInterval(every);
      if (big?.k === k) big = null;
    } else where();
  }, 250);
  return win;
}

// ----- the field map: only where you've been with it (maps.py) -----
let last = '';
let wait = 0;

/** 20 times a second: with one in the bag, the country round you goes on it. */
export function chartWalk() {
  if (++wait % 30 || !G.online || !G.inv.some(s => s?.item === 'field_map')) return;
  const at = `${player.pos.x >> 4},${player.pos.z >> 4}`;
  if (at === last) return;
  last = at;
  send({ t: 'chart', op: 'walk' });
}

let marks = null; // the row under the map
export function chartCame(m) {
  sheets.set('chart', m);
  if (big?.k === 'chart') big.draw();
  marks?.(m.places);
}

export function openChart() {
  send({ t: 'chart', op: 'walk' });
  const win = lookAt('chart', 'Field map', () => send({ t: 'chart', op: 'open' }));
  const row = document.createElement('div');
  row.className = 'chartRow';
  win.el.append(row);
  marks = list => {
    if (!win.open) {
      marks = null;
      return;
    }
    const text = document.createElement('input');
    text.placeholder = 'Name this place';
    text.maxLength = 24;
    const add = document.createElement('button');
    add.textContent = 'Mark it';
    add.onclick = () => text.value.trim() && send({ t: 'chart', op: 'mark', name: text.value });
    text.onkeydown = e => {
      e.stopPropagation();
      if (e.key === 'Enter') add.onclick();
    };
    const names = list.map(([name, x, z], n) => {
      const b = document.createElement('button');
      b.className = 'chartMark';
      b.textContent = `${name} (${x}, ${z}) ×`;
      b.title = 'Take it off the map';
      b.onclick = () => send({ t: 'chart', op: 'rub', n });
      return b;
    });
    row.replaceChildren(text, add, ...names);
  };
  marks(sheets.get('chart')?.places || []);
}

// ----- the compass: a strip at the top of the screen while it's in either hand -----
let strip = null;
const NAMES = { 0: 'N', 45: 'NE', 90: 'E', 135: 'SE', 180: 'S', 225: 'SW', 270: 'W', 315: 'NW' };
export function updateCompass() {
  const on = G.state === 'playing' && (G.inv[G.selected]?.item === 'compass' || G.equip.left?.item === 'compass');
  if (!strip) {
    if (!on) return;
    strip = document.createElement('canvas');
    strip.id = 'compass';
    strip.width = 240;
    strip.height = 34;
    document.body.append(strip);
  }
  strip.hidden = !on;
  if (!on) return;
  // (under the tutorial's card, which is in the same place)
  const card = document.getElementById('lesson')?.getBoundingClientRect();
  strip.style.top = `${card?.height ? Math.round(card.bottom) + 10 : 8}px`;
  const g = strip.getContext('2d');
  g.imageSmoothingEnabled = false;
  g.fillStyle = '#1d1e24';
  g.fillRect(0, 0, 240, 34);
  const deg = ((((-player.yaw * 180) / Math.PI) % 360) + 360) % 360;
  g.font = '18px VT323, monospace';
  g.textAlign = 'center';
  for (let a = Math.ceil((deg - 80) / 15) * 15; a <= deg + 80; a += 15) {
    const x = Math.round(120 + (a - deg) * 1.5);
    const n = NAMES[((a % 360) + 360) % 360];
    g.fillStyle = n === 'N' ? '#ff7a5c' : n ? '#ffe9a8' : '#8a8c93';
    if (n) g.fillText(n, x, 15);
    else g.fillRect(x, 8, 2, 5);
  }
  g.fillStyle = '#ffc53d';
  g.fillRect(119, 0, 2, 4);
  g.fillStyle = '#c8cad2';
  g.font = '14px VT323, monospace';
  g.fillText(`x ${Math.floor(player.pos.x)}   z ${Math.floor(player.pos.z)}`, 120, 30);
}

hooks.openChart = openChart;
hooks.readNote = ({ display, note }) => {
  const win = bigWindow('map', display, 'noteWin');
  const p = document.createElement('p');
  p.textContent = note;
  win.el.append(p);
};
