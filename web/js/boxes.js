// What you can see of the things in the world's boxes: what's on a shelf, a counter or a stove stands there for
// everybody to see (a block's `shows`), and a chest's lid is up while anybody is looking in it (its model's `lid`).
// The server says what's in them and which are open (room.py).
import * as THREE from 'three';
import { BLOCKS, ITEMS, MODEL, getBlock, getChunk, getMeta, hooks, lidsUp, sunk } from './engine.js';
import { addSway, scene, solidMat } from './render.js';
import { bodyGeometry } from './bodies.js';
import { dropLook } from './interaction.js';
import { player } from './player.js';

// 'x,y,z' -> [[item, count] or 0]; -> what's drawn of it; -> an open lid
const has = new Map();
const drawn = new Map();
const lids = new Map();
const FAR = 18;
// the pictures of all the items that are out somewhere, on one sheet, so that what's on a shelf is drawn in one go
const CELL = 32;
const WIDE = 32;
const sheet = document.createElement('canvas');
sheet.width = sheet.height = CELL * WIDE;
const paper = sheet.getContext('2d');
const tex = new THREE.CanvasTexture(sheet);
tex.magFilter = tex.minFilter = THREE.NearestFilter;
tex.generateMipmaps = false;
tex.colorSpace = THREE.SRGBColorSpace;
const sheetMat = new THREE.MeshBasicMaterial({ map: tex, alphaTest: 0.5, vertexColors: true });
addSway(sheetMat, 'wind');
const cells = new Map();
const at = k => k.split(',').map(Number);

/** An item's shape and where its picture is on the sheet, or null while the picture is still being made. */
function lookOf(item, again) {
  const look = dropLook(item);
  if (!look.flat) return look;
  if (!look.cut) {
    (look.ready ??= []).push(again);
    return null;
  }
  if (!cells.has(item)) {
    const n = cells.size;
    if (n >= WIDE * WIDE) return null;
    cells.set(item, n);
    paper.imageSmoothingEnabled = false;
    paper.drawImage(look.img, (n % WIDE) * CELL, ((n / WIDE) | 0) * CELL, CELL, CELL);
    tex.needsUpdate = true;
  }
  return look;
}

// Schematics and recipes are kept rolled up on a shelf, their ends to the front: 4 squares of the blocks' size thick
// with the corners off, and a ribbon round them. The colours: the paper, its shaded side, the hole in it, the ribbon
const PAPERS = {
  plan: ['#3f74ae', '#2c5788', '#173450', '#c2a266'],
  dish: ['#d6c396', '#ab9566', '#6b5636', '#a5483a'],
};
const END = ['.ll.', 'ldhl', 'lhdl', '.dd.'];
const ROLL = END.length;

/** A roll's picture: its end in the corner of a cell, its side from 8 on, the front at the left. */
function paperCell(kind) {
  const key = `roll:${kind}`;
  if (cells.has(key)) return cells.get(key);
  const n = cells.size;
  cells.set(key, n);
  const [l, d, h, ribbon] = PAPERS[kind];
  const fill = (color, x, y, wide, high) => {
    paper.fillStyle = color;
    paper.fillRect((n % WIDE) * CELL + x, ((n / WIDE) | 0) * CELL + y, wide, high);
  };
  END.forEach((row, y) => [...row].forEach((c, x) => c !== '.' && fill({ l, d, h }[c], x, y, 1, 1)));
  fill(l, 8, 0, 16, 1);
  fill(ribbon, 10, 0, 1, 1);
  tex.needsUpdate = true;
  return n;
}

/** Four corners of a face, from its bottom left and anticlockwise, with the part of a cell that's on it. */
function face(o, cell, corners, shade, u, v, wide, high) {
  const q = o.pos.length / 3;
  const uvs = [
    [u, v + high],
    [u + wide, v + high],
    [u + wide, v],
    [u, v],
  ];
  corners.forEach((p, i) => {
    o.pos.push(p[0] / 16, p[1] / 16, p[2] / 16);
    o.uv.push(((cell % WIDE) + uvs[i][0] / CELL) / WIDE, 1 - (((cell / WIDE) | 0) + uvs[i][1] / CELL) / WIDE);
    o.col.push(shade, shade, shade);
  });
  o.idx.push(q, q + 1, q + 2, q, q + 2, q + 3);
}

/** A roll: x is its left side, y its underside and z its front end; it goes `long` back into the shelf. In 16ths, from the middle of the block. */
function roll(o, kind, x, y, z, long) {
  const cell = paperCell(kind);
  const b = z - long;
  const [r, t] = [x + ROLL, y + ROLL];
  face(
    o,
    cell,
    [
      [x, y, z],
      [r, y, z],
      [r, t, z],
      [x, t, z],
    ],
    1,
    0,
    0,
    ROLL,
    ROLL,
  );
  // round it, corner by corner: a square off each one
  const ring = [
    [1, 0],
    [3, 0],
    [3, 1],
    [4, 1],
    [4, 3],
    [3, 3],
    [3, 4],
    [1, 4],
    [1, 3],
    [0, 3],
    [0, 1],
    [1, 1],
  ];
  ring.forEach(([u, v], i) => {
    const [p, q] = ring[(i + 1) % ring.length];
    const shade = v === q ? (p > u ? 0.5 : 1) : 0.75; // (underneath, on top, at the sides)
    const [x0, y0, x1, y1] = [x + u, y + v, x + p, y + q];
    face(
      o,
      cell,
      [
        [x0, y0, z],
        [x0, y0, b],
        [x1, y1, b],
        [x1, y1, z],
      ],
      shade,
      8,
      0,
      long,
      1,
    );
  });
}

// Books stand upright, their spines to the front. They're drawn in the same pixels as the blocks: a book is 2 or 3
// wide and 5 or 6 high.
const DESIGNS = [
  w => [0, 1, w, 1], // a gold band near the top
  (w, h) => [0, h - 2, w, 1], // or near the foot
  w => [w > 2 ? 1 : 0, 1, 1, 2], // or a small label
];

/** A number for a book, from its name: the same book looks the same wherever it stands. */
const bookNumber = item => [...item].reduce((n, c) => (n * 31 + c.charCodeAt(0)) >>> 0, 7);

/** Its picture: the spine (w x h) in the corner of a cell, the top beside it at 8, and the cover at 16. */
function bookCell(item, w, h) {
  const key = `book:${item}:${w}:${h}`;
  if (cells.has(key)) return cells.get(key);
  const n = cells.size;
  cells.set(key, n);
  const fill = (color, x, y, wide = 1, high = 1) => {
    paper.fillStyle = color;
    paper.fillRect((n % WIDE) * CELL + x, ((n / WIDE) | 0) * CELL + y, wide, high);
  };
  const rgb = [1, 3, 5].map(i => parseInt(ITEMS[item].color.slice(i, i + 2), 16));
  const tone = k => `rgb(${rgb.map(v => Math.min(255, Math.round(v * k))).join()})`;
  fill(tone(1), 0, 0, w, h);
  fill(tone(0.84), w - 1, 0, 1, h);
  fill(tone(0.84), 0, h - 1, w);
  fill(tone(1.14), 0, 0, 1, h - 1);
  fill('#857246', ...DESIGNS[bookNumber(item) % DESIGNS.length](w, h));
  fill(tone(0.9), 8, 0, w);
  fill('#d9cfb0', 9, 0, Math.max(1, w - 2));
  fill(tone(0.8), 16, 0);
  tex.needsUpdate = true;
  return n;
}

/** A book: x is its left side, y its foot and z its spine; w wide, h high, l deep. In 16ths, from the middle of the block. */
function volume(o, item, x, y, z, w, h, l) {
  const cell = bookCell(item, w, h);
  const r = x + w;
  const t = y + h;
  const b = z - l;
  // the spine, the two covers and the top
  face(
    o,
    cell,
    [
      [x, y, z],
      [r, y, z],
      [r, t, z],
      [x, t, z],
    ],
    0.86,
    0,
    0,
    w,
    h,
  );
  face(
    o,
    cell,
    [
      [r, y, z],
      [r, y, b],
      [r, t, b],
      [r, t, z],
    ],
    0.6,
    16.2,
    0.2,
    0.6,
    0.6,
  );
  face(
    o,
    cell,
    [
      [x, y, b],
      [x, y, z],
      [x, t, z],
      [x, t, b],
    ],
    0.6,
    16.2,
    0.2,
    0.6,
    0.6,
  );
  face(
    o,
    cell,
    [
      [x, t, z],
      [r, t, z],
      [r, t, b],
      [x, t, b],
    ],
    0.8,
    8,
    0,
    w,
    1,
  );
}

/** How much of the sky the block gets: what its own part of the chunk was drawn with. What's inside it counts first, since the
 *  corners it shares with its neighbours can be out in the open on the other side of a wall. */
export function skyOf(x, y, z) {
  const ch = getChunk(x >> 4, z >> 4);
  const g = ch?.mesh?.geometry;
  if (!g) return null;
  const p = g.attributes.position.array;
  const s = g.attributes.sky.array;
  const k = g.attributes.sky.normalized ? 1 / (s instanceof Uint8Array ? 255 : 65535) : 1;
  const off = ch.mesh.position;
  const a = x - off.x;
  const b = y - off.y;
  const c = z - off.z;
  const low = sunk(x, y, z);
  const within = (v, from) => v > from + 0.01 && v < from + 0.99;
  let best = -1;
  let sum = 0;
  let n = 0;
  for (let i = 0, j = 0; j < s.length; i += 3, j++) {
    const u = p[i];
    const v = p[i + 1];
    const w = p[i + 2];
    if (u < a - 0.01 || u > a + 1.01 || w < c - 0.01 || w > c + 1.01 || v < b - 0.6 || v > b + 1.01) continue;
    if (within(u, a) && within(v, b - low) && within(w, c)) {
      sum += s[j];
      n++;
    }
    if (s[j] > best) best = s[j];
  }
  return n ? (sum / n) * k : best < 0 ? 1 : best * k;
}

function hide(k) {
  const d = drawn.get(k);
  if (!d) return;
  drawn.delete(k);
  for (const m of d.meshes) {
    scene.remove(m);
    m.geometry.dispose();
  }
}

function show(k) {
  const [x, y, z] = at(k);
  const def = BLOCKS[getBlock(x, y, z)];
  const S = def.shows;
  const sky = skyOf(x, y, z);
  if (sky === null) return;
  const list = has.get(k);
  const out = [];
  const made = [
    { pos: [], uv: [], col: [], idx: [] },
    { pos: [], uv: [], col: [], idx: [] },
  ];
  for (const [i, s] of S.slots.entries()) {
    const it = list[s];
    if (it && ITEMS[it[0]]) out.push([S.pack ? out.length : i, ...it]);
  }
  if (S.books) {
    // side by side from the left, a gap where one's missing
    let first = 0;
    for (const [y, n] of S.books) {
      let x = 1;
      for (let i = 0; i < n; i++) {
        const item = list[first + i]?.[0];
        const w = i % 3 === 1 ? 2 : 3;
        if (ITEMS[item]?.read) volume(made[1], item, x - 8, y, 6, w, 5 + (bookNumber(item) % 2), 9);
        x += w;
      }
      first += n;
    }
  }
  for (const [spot, item, count] of out) {
    if (!S.spots[spot]) break;
    const kind = !S.lie && (ITEMS[item].plan ? 'plan' : ITEMS[item].dish ? 'dish' : null);
    if (ITEMS[item].read && S.books) continue;
    if (ITEMS[item].read && !S.lie) {
      const [x, y, z] = S.spots[spot];
      volume(made[1], item, Math.round(x) - 9, y, Math.round(z) - 8, 3, 5, 6);
      continue;
    }
    if (kind) {
      const [x, y, z] = S.spots[spot];
      roll(made[1], kind, Math.round(x) - 8 - ROLL / 2, y, Math.round(z) - 7 - (spot % 2), 9);
      continue;
    }
    // drawn again once its picture is there
    const look = lookOf(item, () => hide(k));
    if (!look) continue;
    const flat = look.flat;
    const o = made[flat ? 1 : 0];
    const size = (S.size / 16) * (flat ? 1 : 0.82);
    const [sx, sy, sz] = S.spots[spot].map(v => v / 16);
    const src = flat
      ? look.cut
      : {
          pos: look.geo.attributes.position.array,
          uv: look.geo.attributes.uv.array,
          col: look.geo.attributes.color.array,
          idx: look.geo.index.array,
        };
    const cell = cells.get(item);
    const n = flat && count > 1 && !S.lie ? 2 : 1;
    for (let c = 0; c < n; c++) {
      // more than one: another behind it
      const base = o.pos.length / 3;
      for (let i = 0; i < src.pos.length; i += 3) {
        const a = src.pos[i] * size;
        let b = src.pos[i + 1] * size;
        let d = src.pos[i + 2] * size;
        if (S.lie && flat) [b, d] = [d + size / 32 + 0.002, -b];
        else b += size / 2;
        o.pos.push(sx - 0.5 + a + c * 0.03, sy + b, sz - 0.5 + d - c * 0.1);
      }
      for (let i = 0; i < src.uv.length; i += 2)
        if (flat) o.uv.push(((cell % WIDE) + src.uv[i]) / WIDE, 1 - (((cell / WIDE) | 0) + 1 - src.uv[i + 1]) / WIDE);
        else o.uv.push(src.uv[i], src.uv[i + 1]);
      for (const v of src.col) o.col.push(v * (c ? 0.8 : 1));
      for (const v of src.idx) o.idx.push(v + base);
    }
  }
  const meshes = [];
  const meta = getMeta(x, y, z);
  made.forEach((o, i) => {
    if (!o.idx.length) return;
    const m = new THREE.Mesh(geometry(o, sky), i ? sheetMat : solidMat);
    m.position.set(x + 0.5, y - sunk(x, y, z), z + 0.5);
    m.rotation.y = (-(meta & 3) * Math.PI) / 2;
    scene.add(m);
    meshes.push(m);
  });
  drawn.set(k, { meshes, meta, id: def.id, sky, from: getChunk(x >> 4, z >> 4).mesh.geometry });
}

/** The chunk was drawn again: its light may be another. */
function relight(d, x, y, z) {
  const sky = skyOf(x, y, z);
  if (sky === null) return;
  d.from = getChunk(x >> 4, z >> 4).mesh.geometry;
  if (Math.abs(sky - d.sky) < 0.01) return;
  d.sky = sky;
  for (const m of d.meshes) {
    m.geometry.attributes.sky.array.fill(sky);
    m.geometry.attributes.sky.needsUpdate = true;
  }
}

function geometry(o, sky) {
  const g = new THREE.BufferGeometry();
  const n = o.pos.length / 3;
  for (const [k, v, w] of [
    ['position', o.pos, 3],
    ['uv', o.uv, 2],
    ['color', o.col, 3],
    ['sway', new Float32Array(n), 1],
    ['sky', new Float32Array(n).fill(sky), 1],
  ])
    g.setAttribute(k, new THREE.Float32BufferAttribute(v, w));
  g.setIndex(o.idx);
  g.computeBoundingSphere();
  return g;
}

// ----- lids -----

// chunks to draw again, at the next frame (not while a message from the server is being read)
const stale = new Set();
const redraw = (x, z) => stale.add(`${x >> 4},${z >> 4}`);

function lift(k, up) {
  const l = lids.get(k);
  if (l) {
    if (l.to && !up) hooks.hear('shut', l.g.position);
    l.to = up ? 1 : 0;
    l.gone = 0;
    return;
  }
  if (!up) return;
  const [x, y, z] = at(k);
  const id = getBlock(x, y, z);
  const M = MODEL[id];
  if (!M?.lid) return;
  hooks.hear('lid', { x, y, z });
  const [, y0, z0] = M.lid;
  const geo = bodyGeometry([[0, 0, 0, BLOCKS[id].name, 0]], [M.lid]).translate(-0.5, -y0, -z0);
  const sky = skyOf(x, y, z) ?? 1;
  geo.attributes.sky.array.fill(sky);
  const g = new THREE.Group();
  const m = new THREE.Mesh(geo, solidMat);
  g.add(m);
  m.position.set(0, y0, z0 - 0.5);
  g.position.set(x + 0.5, y - sunk(x, y, z), z + 0.5);
  g.rotation.y = (-(getMeta(x, y, z) & 3) * Math.PI) / 2;
  scene.add(g);
  lids.set(k, { g, m, id, now: 0, to: 1, gone: 0 });
  lidsUp.add(k);
  redraw(x, z);
}

function unlift(k) {
  const l = lids.get(k);
  if (l) {
    scene.remove(l.g);
    l.m.geometry.dispose();
    lids.delete(k);
  }
  if (lidsUp.delete(k)) redraw(at(k)[0], at(k)[2]);
}

export function boxMessage(m) {
  if (m.all) {
    clearBoxes();
    for (const [k, v] of Object.entries(m.all)) has.set(k, v);
    for (const a of m.lids || []) waiting.add(a.join());
    return;
  }
  const k = m.at.join();
  if (m.t === 'lid') {
    waiting.delete(k);
    lift(k, m.open);
    return;
  }
  has.set(k, m.has);
  hide(k);
}

const waiting = new Set(); // open already when you came in, before their chunk did

export function boxGone(x, y, z) {
  const k = `${x},${y},${z}`;
  if (drawn.has(k) && drawn.get(k).id !== getBlock(x, y, z)) hide(k);
  if (has.has(k) && !BLOCKS[getBlock(x, y, z)].container && !BLOCKS[getBlock(x, y, z)].shows) has.delete(k);
  if (lids.has(k) && lids.get(k).id !== getBlock(x, y, z)) unlift(k);
}

/** What's to be seen there: [[item, count] or 0], or null. */
export const seenAt = (x, y, z) => has.get(`${x},${y},${z}`) || null;

hooks.seenAt = seenAt;

export function clearBoxes() {
  for (const k of [...drawn.keys()]) hide(k);
  for (const k of [...lids.keys()]) {
    const l = lids.get(k);
    scene.remove(l.g);
    lids.delete(k);
  }
  lidsUp.clear();
  has.clear();
  waiting.clear();
}

let n = 0;

export function updateBoxes(dt) {
  for (const k of stale) {
    const ch = getChunk(...at(k));
    if (ch) hooks.chunkDirty(ch);
  }
  stale.clear();
  for (const [k, l] of lids) {
    l.now += Math.sign(l.to - l.now) * Math.min(Math.abs(l.to - l.now), dt * 3.6);
    const e = 1 - (1 - l.now) ** 3;
    l.m.rotation.x = -e * 1.4;
    // the chunk is drawn with the lid down again before this one goes
    if (!l.to && !l.now) {
      if (!l.gone) {
        lidsUp.delete(k);
        redraw(at(k)[0], at(k)[2]);
      }
      if ((l.gone += dt || 0.001) > 0.25) unlift(k);
    } else if (l.to && !lidsUp.has(k)) {
      lidsUp.add(k);
      redraw(at(k)[0], at(k)[2]);
    }
  }
  if (++n % 4) return;
  for (const k of [...waiting]) {
    const [x, y, z] = at(k);
    if (MODEL[getBlock(x, y, z)]?.lid) {
      waiting.delete(k);
      lift(k, true);
    }
  }
  let left = 5; // a few at a time
  for (const k of has.keys()) {
    const [x, y, z] = at(k);
    const near =
      Math.abs(x - player.pos.x) < FAR && Math.abs(y - player.pos.y) < FAR && Math.abs(z - player.pos.z) < FAR;
    const d = drawn.get(k);
    if (d && (!near || d.meta !== getMeta(x, y, z))) hide(k);
    else if (d && d.from !== getChunk(x >> 4, z >> 4)?.mesh?.geometry) relight(d, x, y, z);
    else if (near && !d && left && BLOCKS[getBlock(x, y, z)].shows) {
      left--;
      show(k);
    }
  }
}
