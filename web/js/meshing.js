// Meshing: turns chunks into triangles (hidden faces skipped, corner shading, sky light, biome tint), and
// loads/unloads chunks around the player.
import { LOOK, change } from './seasons.js';
import { G } from './state.js';
import './icons.js'; // load order: the module before this one runs first
import * as THREE from 'three';

import {
  MODEL,
  lidsUp,
  DIRS6 as SIDES,
  conduitsIn,
  mountOf as fixedTo,
  opens,
  plateAxes,
  doorJoins,
  B,
  BLOCKS,
  CHUNK,
  HEIGHT,
  LAYER,
  LEAFY,
  OPAQUE,
  SHAPE,
  stairFront,
  SITS,
  SKY_PASS,
  sunk,
  topAt,
  chunks,
  getChunk,
  hash,
  isHung,
  key,
  mountBack,
  mountOf,
  mountPoints,
  mountTurn,
  shapeBoxes,
} from './engine.js';

import { tileUV } from './textures.js';
import { lights, scene, solidMat, waterMat } from './render.js';
import { player } from './player.js';

// Each face: normal n, corner origin o, and edge vectors u, v (u x v = n, so triangles face outward).
export const FACES = [
  { n: [1, 0, 0], o: [1, 0, 1], u: [0, 0, -1], v: [0, 1, 0], c: [0.9, 0.86, 0.82] },
  { n: [-1, 0, 0], o: [0, 0, 0], u: [0, 0, 1], v: [0, 1, 0], c: [0.8, 0.8, 0.88] },
  { n: [0, 1, 0], o: [0, 1, 1], u: [1, 0, 0], v: [0, 0, -1], c: [1.03, 1.0, 0.92] },
  { n: [0, -1, 0], o: [0, 0, 0], u: [1, 0, 0], v: [0, 0, 1], c: [0.55, 0.57, 0.7] },
  { n: [0, 0, 1], o: [0, 0, 1], u: [1, 0, 0], v: [0, 1, 0], c: [0.76, 0.76, 0.86] },
  { n: [0, 0, -1], o: [1, 0, 0], u: [-1, 0, 0], v: [0, 1, 0], c: [0.88, 0.85, 0.82] },
];

export const CROSS_QUADS = [
  [
    [0.15, 0.15],
    [0.85, 0.85],
  ],
  [
    [0.85, 0.85],
    [0.15, 0.15],
  ],
  [
    [0.85, 0.15],
    [0.15, 0.85],
  ],
  [
    [0.15, 0.85],
    [0.85, 0.15],
  ],
];

export const CU = [0, 1, 1, 0];
export const CV = [0, 0, 1, 1];
const AO = [0.56, 0.7, 0.85, 1.0];
const TINT_OFS = { grass: 0, foliage: 3, water: 6 };

const neighborsReady = ch => {
  for (let dz = -1; dz <= 1; dz++)
    for (let dx = -1; dx <= 1; dx++) {
      const n = getChunk(ch.cx + dx, ch.cz + dz);
      if (!n || !n.generated) return false;
    }
  return true;
};

// Where a mesh is put together: a position, texture place, colour, sway and sky light for each corner. They grow to
// fit, and are kept.
const parts = room => ({
  n: 0,
  room,
  // the corners of the triangles, in three lists: what's always drawn; the small stuff that's left out far away (plants,
  // ivy, the leaves inside a tree); and the walls of caves deep in the rock, which nobody outside can see
  idx: new Uint32Array(room * 1.5),
  ni: 0,
  fine: new Uint32Array(room * 1.5),
  nf: 0,
  deep: new Uint32Array(room * 1.5),
  nd: 0,
  pos: new Float32Array(room * 3),
  uv: new Float32Array(room * 2),
  col: new Float32Array(room * 3),
  sw: new Float32Array(room),
  sk: new Float32Array(room),
  lk: new Uint8Array(room * 4),
});

const SOLID = parts(60000);
const WATER = parts(4000);

function grow(o) {
  const n = parts(o.room * 2);
  for (const k of ['pos', 'uv', 'col', 'sw', 'sk', 'lk', 'idx', 'fine', 'deep']) {
    n[k].set(o[k]);
    o[k] = n[k];
  }
  o.room *= 2;
}

const SMALL = 1;
const DEEP = 2;

/** Two triangles over the four corners put down last, starting at base. of: which list they're in. turned: split along the other diagonal. */
function face(o, base, of = 0, turned = false) {
  const to = of === SMALL ? o.fine : of === DEEP ? o.deep : o.idx;
  let n = of === SMALL ? o.nf : of === DEEP ? o.nd : o.ni;
  const a = turned ? 1 : 0;
  to[n++] = base + a;
  to[n++] = base + a + 1;
  to[n++] = base + a + 2;
  to[n++] = base + a;
  to[n++] = base + a + 2;
  to[n++] = base + ((a + 3) & 3);
  if (of === SMALL) o.nf = n;
  else if (of === DEEP) o.nd = n;
  else o.ni = n;
}

// what grows wild: it's mostly under the snow in winter
const WILD =
  /^(tall_grass|flower_|fern|shrub|bluebell|foxglove|daisy|lupine|heather|clover|bracken|mushroom|wild_|nut_pile|fallen_apple|dead_bush|.*berry_bush)/;
const GREEN = /^(grass|turf|moss)/;
const SPRING_FLOWERS = ['daisy', 'flower_yellow', 'bluebell', 'clover', 'flower_red', 'flower_blue', 'lupine'];

// How that array is laid out, and in it: how far it is to the next cell in the direction of each face, and to the three
// round each of the face's corners
const M = 3;
const SW = CHUNK + 2 * M;
const SS = SW * SW;
const off = (...v) => v.reduce((t, [a, b, c]) => t + a + b * SS + c * SW, 0);
const times = (v, k) => v.map(n => n * k);
const STEP = FACES.map(F => off(F.n));
const CORNERS = FACES.map(F =>
  CU.map((_, i) => {
    const u = times(F.u, CU[i] ? 1 : -1);
    const v = times(F.v, CV[i] ? 1 : -1);
    return [off(F.n, u), off(F.n, v), off(F.n, u, v)];
  }),
);

// What the mesher asks about every block, over and over. BLOCKS has it all, but no two of those records are built alike,
// and that makes looking anything up in them slow; these all are.
const quick = [];
let made = null; // the list they were made from (another world has other blocks)

function looksOf(id) {
  if (made !== BLOCKS[1]) {
    quick.length = 0;
    made = BLOCKS[1];
  }
  const d = BLOCKS[id];
  return (quick[id] ??= {
    name: d.name,
    liquid: !!d.liquid,
    flat: !!d.flat,
    form: d.form || null,
    cross: !!d.cross,
    log: !!d.log,
    transparent: !!d.transparent,
    tiles: d.tiles,
    rtiles: d.rtiles || null,
    tint: d.tint,
    joined: d.joined || null,
    paint: d.paint || null,
    light: d.light,
    ivy: d.ivy || null,
    mount: d.mount || null,
    runs: d.runs || 0,
    wild: WILD.test(d.name),
    green: GREEN.test(d.name),
  });
}

const PAD = { id: new Uint16Array(0) }; // working space, kept from one chunk to the next

function buildMesh(ch) {
  const nb = [];
  for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) nb.push(getChunk(ch.cx + dx, ch.cz + dz));
  // This chunk's blocks with a margin of 3 around them, up to a little above the highest one: everything below looks
  // blocks up many times over, and one flat array is much quicker than asking which chunk each one is in.
  const SH = Math.min(HEIGHT, nb.reduce((t, c) => Math.max(t, c ? c.maxY : 0), 0) + 3);
  if (PAD.id.length < SS * HEIGHT) {
    PAD.id = new Uint16Array(SS * HEIGHT);
    PAD.sky0 = new Float32Array(SS * HEIGHT);
    PAD.sky1 = new Float32Array(SS * HEIGHT);
    PAD.sky2 = new Float32Array(SS * HEIGHT);
  }
  const { id: P, sky0, sky1, sky2 } = PAD;
  for (let oz = 0; oz < 3; oz++)
    for (let ox = 0; ox < 3; ox++) {
      const c = nb[oz * 3 + ox];
      const x0 = ox === 0 ? CHUNK - M : 0;
      const z0 = oz === 0 ? CHUNK - M : 0;
      const w = ox === 1 ? CHUNK : M;
      const d = oz === 1 ? CHUNK : M;
      const px = ox === 0 ? 0 : ox === 1 ? M : M + CHUNK;
      const pz = oz === 0 ? 0 : oz === 1 ? M : M + CHUNK;
      for (let y = 0; y < SH; y++)
        for (let z = 0; z < d; z++) {
          let to = y * SS + (pz + z) * SW + px;
          if (!c) {
            P.fill(0, to, to + w);
            continue;
          }
          let from = y * LAYER + (z0 + z) * CHUNK + x0;
          for (let k = 0; k < w; k++) P[to++] = c.data[from++];
        }
    }
  const get = (x, y, z) => (y < 0 ? B.bedrock : y >= SH ? 0 : P[y * SS + (z + M) * SW + x + M]);
  // a leaf block on the surface of a canopy: something see-through other than leaves (air, mostly) touches it
  const canopyEdge = (x, y, z) => {
    for (const F of FACES) {
      const id = get(x + F.n[0], y + F.n[1], z + F.n[2]);
      if (!OPAQUE[id] && !LEAFY[id]) return true;
    }
    return false;
  };
  const getM = (x, y, z) => {
    let ox = 1;
    let oz = 1;
    if (x < 0) {
      ox = 0;
      x += 16;
    } else if (x > 15) {
      ox = 2;
      x -= 16;
    }
    if (z < 0) {
      oz = 0;
      z += 16;
    } else if (z > 15) {
      oz = 2;
      z -= 16;
    }
    const c = nb[oz * 3 + ox];
    return c ? c.meta[x + z * CHUNK + y * LAYER] : 0;
  };
  // water surface height from its level (source/falling = full, flowing = lower the further it spreads)
  const waterH = (x, y, z) => {
    if (get(x, y + 1, z) === B.water) return 1;
    const m = getM(x, y, z);
    return m === 0 || m === 8 ? 0.88 : Math.max(0.12, 0.88 - m * 0.11);
  };
  const S = SOLID;
  const W = WATER;
  S.n = W.n = 0;
  S.ni = S.nf = S.nd = W.ni = W.nf = W.nd = 0;
  const maxY = Math.min(SH - 1, ch.maxY + 1);
  const tint = ch.tint;
  const ao = [0, 0, 0, 0];
  const vsk = [1, 1, 1, 1];
  // Sky light: how much open sky each cell sees. Light falls straight down each column (stone stops it, leaves
  // and water let some through), then is softened sideways so shade under trees and overhangs has soft edges.
  for (let col = 0; col < SS; col++) {
    let t = 1;
    for (let y = SH - 1; y >= 0; y--) {
      const i = y * SS + col;
      const id = P[i];
      sky0[i] = t;
      if (id) t = OPAQUE[id] ? 0 : t * SKY_PASS[id];
    }
  }
  sky1.set(sky0.subarray(0, SS * SH));
  // one direction of a 5-wide blur, skipping cells inside solid blocks
  const blur = (src, dst, x0, x1, z0, z1, step) => {
    for (let y = 0; y < SH; y++)
      for (let z = z0; z < z1; z++)
        for (let i = y * SS + z * SW + x0, end = i + x1 - x0; i < end; i++) {
          const a = src[i - 2 * step];
          const b = src[i - step];
          const c = src[i];
          const d = src[i + step];
          const e = src[i + 2 * step];
          // open sky all round, as most of it is
          if (a === 1 && b === 1 && c === 1 && d === 1 && e === 1) {
            dst[i] = 1;
            continue;
          }
          let s = 0;
          let w = 0;
          if (!OPAQUE[P[i - 2 * step]]) {
            s += a * 0.25;
            w += 0.25;
          }
          if (!OPAQUE[P[i - step]]) {
            s += b * 0.6;
            w += 0.6;
          }
          if (!OPAQUE[P[i]]) {
            s += c;
            w += 1;
          }
          if (!OPAQUE[P[i + step]]) {
            s += d * 0.6;
            w += 0.6;
          }
          if (!OPAQUE[P[i + 2 * step]]) {
            s += e * 0.25;
            w += 0.25;
          }
          dst[i] = w ? s / w : c;
        }
  };
  blur(sky0, sky1, 2, SW - 2, 0, SW, 1);
  sky2.set(sky1.subarray(0, SS * SH));
  blur(sky1, sky2, 0, SW, 2, SW - 2, SW);
  for (let i = 0, n = SS * SH; i < n; i++) if (sky2[i] * 0.9 > sky0[i]) sky0[i] = sky2[i] * 0.9;
  const skyAt = (x, y, z) => {
    if (y >= SH) return 1;
    if (y < 0) return 0;
    const i = y * SS + (z + M) * SW + x + M;
    return sky0[i];
  };
  const X0 = ch.cx * CHUNK;
  const Z0 = ch.cz * CHUNK;
  // For the seasons (seasons.js): in each column, the highest thing that keeps snow off what's under it, and whether
  // there are leaves over it that fall
  const roof = new Int16Array(SS);
  const shed = new Uint8Array(SS);
  for (let c = 0; c < SS; c++) {
    let y = SH - 1;
    for (; y > 0; y--) {
      const id = P[y * SS + c];
      if (id === B.leaves) shed[c] = 1;
      if (id && !LEAFY[id] && !BLOCKS[id].cross && !BLOCKS[id].flat) break;
    }
    roof[c] = y;
  }
  const much = new Uint8Array(LAYER); // how much each place changes, of 15
  const fallen = new Uint8Array(LAYER); // how many leaves land there
  for (let z = 0; z < CHUNK; z++)
    for (let x = 0; x < CHUNK; x++) {
      much[x + z * CHUNK] = Math.round(change(ch.temp[x + z * CHUNK] / 255) * 15);
      let n = 0;
      for (let dz = -2; dz <= 2; dz++) for (let dx = -2; dx <= 2; dx++) n += shed[(z + dz + M) * SW + x + dx + M];
      fallen[x + z * CHUNK] = Math.min(255, n * 18);
    }
  const look = [0, 0, 0]; // of the corners being put down: see SEASON_VERTEX
  /** What a face of the block at (x, y, z) looks like through the year. f: which face; whole: its top is the block's own. */
  const dress = (kind, x, y, z, f, whole) => {
    const c = x + z * CHUNK;
    const open = y >= roof[(z + M) * SW + x + M];
    look[0] = kind * 16 + much[c];
    look[1] = !open || f === 3 ? 0 : f === 2 ? 255 : whole ? 128 : 0;
    look[2] = open && f === 2 && kind !== LOOK.leaves ? fallen[c] : 0;
  };
  // how close the shore is to a corner of the water's surface: 1 right at it, 0 three blocks off
  const near = new Float32Array(17 * 17);
  let nearY = -1;
  const shore = (x, y, z) => {
    if (y !== nearY) {
      near.fill(-1);
      nearY = y;
    }
    const i = x + z * 17;
    if (near[i] >= 0) return near[i];
    let d = 3;
    for (let dz = -3; dz < 3; dz++)
      for (let dx = -3; dx < 3; dx++) {
        const id = get(x + dx, y, z + dz);
        if (!id || id === B.water || BLOCKS[id].cross) continue;
        d = Math.min(d, Math.hypot(dx < 0 ? -dx - 1 : dx, dz < 0 ? -dz - 1 : dz));
      }
    return (near[i] = 1 - d / 3);
  };
  const plain = () => {
    look[0] = look[1] = look[2] = 0;
  };
  const push = (out, x, y, z, u, v, b, tr, tg, tb, sw = 0, sk = 1) => {
    if (out.n === out.room) grow(out);
    const n = out.n++;
    const p = n * 3;
    const t = n * 2;
    out.pos[p] = x;
    out.pos[p + 1] = y;
    out.pos[p + 2] = z;
    out.uv[t] = u;
    out.uv[t + 1] = v;
    out.col[p] = b * tr;
    out.col[p + 1] = b * tg;
    out.col[p + 2] = b * tb;
    out.sw[n] = sw;
    out.sk[n] = sk;
    out.lk[n * 4] = look[0];
    out.lk[n * 4 + 1] = look[1];
    out.lk[n * 4 + 2] = look[2];
    out.lk[n * 4 + 3] = b * 255;
  };
  /** Ivy over the treads and risers of a stair: two layers of leaves, the outer one thinner. */
  const creep = (def, x, y, z, boxes, front, col9) => {
    const turn = (hash(X0 + x, y, Z0 + z, 95) * 16) | 0;
    for (const b of boxes)
      for (const f of [2, front]) {
        const F = FACES[f];
        const ax = F.n[0] ? 0 : F.n[1] ? 1 : 2;
        const ua = F.u[0] ? 0 : 2;
        const va = F.v[1] ? 1 : 2;
        const sk = skyAt(x + F.n[0], y + F.n[1], z + F.n[2]);
        for (let k = 0; k < 2; k++) {
          const [u0, v0, u1, v1] = tileUV(def.ivy[k]);
          const base = S.n;
          dress(LOOK.leaves, x, y, z, f, true);
          for (let i = 0; i < 4; i++) {
            const c = [0, 1, 2].map(a => b[a + (F.o[a] + F.u[a] * CU[i] + F.v[a] * CV[i] ? 3 : 0)]);
            let fu = F.u[ua] > 0 ? c[ua] : 1 - c[ua];
            let fv = F.v[va] > 0 ? c[va] : 1 - c[va];
            // not the same leaves on every one
            if (turn & (1 << k)) fu = 1 - fu;
            if (turn & (4 << k)) fv = 1 - fv;
            c[ax] += F.n[ax] * [0.03, 0.095][k];
            push(
              S,
              x + c[0],
              y + c[1],
              z + c[2],
              u0 + (u1 - u0) * fu,
              v0 + (v1 - v0) * fv,
              k ? 1.15 : 0.9,
              F.c[0] * tint[col9 + 3],
              F.c[1] * tint[col9 + 4],
              F.c[2] * tint[col9 + 5],
              k * 0.12,
              sk,
            );
          }
          face(S, base, SMALL);
        }
      }
    plain();
  };
  // Mod blocks that aren't cubes. A plate is a low box; a wire is a thin strip that reaches toward its neighbours.
  // four corners and their uvs, wound to face outward
  const quad = (out, pts, uvs, b, sk) => {
    const base = out.n;
    for (let i = 0; i < 4; i++) push(out, pts[i][0], pts[i][1], pts[i][2], uvs[i][0], uvs[i][1], b, 1, 1, 1, 0, sk);
    face(out, base);
  };
  // a box from (x0, y0, z0) to (x1, y1, z1) inside the block at (x, y, z), each face showing the matching part of its
  // tile
  const box = (x, y, z, x0, y0, z0, x1, y1, z1, tiles, rot, sk, fit = false) => {
    const sub = (t, a0, a1, b0, b1) => {
      const [u0, v0, u1, v1] = tileUV(t);
      return [u0 + (u1 - u0) * a0, v0 + (v1 - v0) * b0, u0 + (u1 - u0) * a1, v0 + (v1 - v0) * b1];
    };
    const P = (a, b, c) => [x + a, y + b, z + c];
    const sides = [
      [0, P(x1, y0, z1), P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), 1 - z1, 1 - z0, y0, y1, 0.86], // +x
      [1, P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1), P(x0, y1, z0), z0, z1, y0, y1, 0.8], // -x
      [4, P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1), x0, x1, y0, y1, 0.78], // +z
      [5, P(x1, y0, z0), P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0), 1 - x1, 1 - x0, y0, y1, 0.84], // -z
    ];
    for (const [f, a, b, c, d, s0, s1, t0, t1, br] of sides) {
      const [u0, v0, u1, v1] = fit ? sub(tiles[f], 0, s1 - s0, 0, t1 - t0) : sub(tiles[f], s0, s1, t0, t1);
      quad(
        S,
        [a, b, c, d],
        [
          [u0, v0],
          [u1, v0],
          [u1, v1],
          [u0, v1],
        ],
        br,
        sk,
      );
    }
    // the top, turned with a facing block; its texture follows x and z so the pieces of one wire line up
    const [tu0, tv0, tu1, tv1] = tileUV(tiles[2]);
    const uvAt = (px, pz) => {
      let a = fit ? (px - x0) / (x1 - x0) : px;
      let b = 1 - (fit ? (pz - z0) / (z1 - z0) : pz); // north (-z) at the top
      for (let r = 0; r < rot; r++) [a, b] = [1 - b, a]; // a block facing east, south or west: turn its top with it
      // drawn at the face's own size, in its tile's corner (see mods.py)
      if (fit) {
        a *= rot & 1 ? z1 - z0 : x1 - x0;
        b *= rot & 1 ? x1 - x0 : z1 - z0;
      }
      return [tu0 + (tu1 - tu0) * a, tv0 + (tv1 - tv0) * b];
    };
    quad(
      S,
      [P(x0, y1, z1), P(x1, y1, z1), P(x1, y1, z0), P(x0, y1, z0)],
      [uvAt(x0, z1), uvAt(x1, z1), uvAt(x1, z0), uvAt(x0, z0)],
      1.0,
      sk,
    );
    if (y0 > 0.001)
      quad(
        S,
        [P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)],
        [uvAt(x0, z0), uvAt(x1, z0), uvAt(x1, z1), uvAt(x0, z1)],
        0.55,
        sk,
      );
  };
  // a wire joins wires of its own colour, and parts with a port on the side it touches: connects is true (every
  // side) or a list of the part's own sides ('front', 'back', 'left', 'right', 'up', 'down')
  const D4 = [
    [0, -1],
    [1, 0],
    [0, 1],
    [-1, 0],
  ];
  // which of its own sides a block at (x, y, z) shows toward the direction (dx, dy, dz)
  const sideOf = (b, x, y, z, dx, dy, dz) => {
    const m = b.mount ? mountOf(b, getM(x, y, z)) : 0;
    if (m) [dx, dy, dz] = mountBack(m, [dx, dy, dz]);
    if (dy) return dy > 0 ? 'up' : 'down';
    const f = b.facing ? getM(x, y, z) & 3 : 0;
    const [fx, fz] = D4[f];
    const [rx, rz] = D4[(f + 1) & 3];
    return dx === fx && dz === fz
      ? 'front'
      : -dx === fx && -dz === fz
        ? 'back'
        : dx === rx && dz === rz
          ? 'right'
          : 'left';
  };
  // laid wire: which bit of its meta says it's joined on each of SIDES, as it would lie on the floor (LAID in
  // builtin/circuits/board.py)
  const LAID = SIDES.map(([a, b, c]) => (c < 0 ? 1 : a > 0 ? 2 : c > 0 ? 32 : a < 0 ? 64 : b > 0 ? 128 : 0));
  const allows = (v, side) => v === true || (Array.isArray(v) && v.includes(side));
  const joins = (def, x, y, z, dx, dy, dz, attr = 'connects') => {
    const nx = x + dx;
    const ny = y + dy;
    const nz = z + dz;
    const n = BLOCKS[get(nx, ny, nz)];
    if (!n || !n.id) return false;
    // the end of a conduit
    if (attr !== 'plumb' && n.opaque)
      return opens(
        nx + X0,
        ny,
        nz + Z0,
        SIDES.findIndex(d => d[0] === -dx && d[1] === -dy && d[2] === -dz),
      );
    if (def.laid && (n.laid || n.over))
      return !!(
        getM(x, y, z) &
        LAID[
          SIDES.findIndex(v => {
            const t = mountTurn(mountOf(def, getM(x, y, z)), v);
            return t[0] === dx && t[1] === dy && t[2] === dz;
          })
        ]
      );
    if (def.group && n.group === def.group) return true;
    if (attr === 'plumb' && def.plumb && !allows(def.plumb, sideOf(def, x, y, z, dx, dy, dz))) return false;
    if (attr === 'plumb' && n.group === 'pipe') return true;
    return allows(n[attr], sideOf(n, nx, ny, nz, -dx, -dy, -dz));
  };
  const DIRS6 = [
    [0, 0, -1],
    [1, 0, 0],
    [0, 0, 1],
    [-1, 0, 0],
    [0, 1, 0],
    [0, -1, 0],
  ];
  // pipe arms from the middle of the block out to each joined neighbour, with a flange where they meet
  const pipeArms = (def, x, y, z, t, sk, r0, r1, body) => {
    const fl = [r0 - 1 / 32, r1 + 1 / 32];
    const fw = 1 / 16;
    for (const [dx, dy, dz] of DIRS6) {
      if (!joins(def, x, y, z, dx, dy, dz, 'plumb')) continue;
      const lo = [r0, r0, r0];
      const hi = [r1, r1, r1];
      const k = dx ? 0 : dy ? 1 : 2;
      const d = dx || dy || dz;
      if (d < 0) {
        lo[k] = 0;
        hi[k] = body ? 0.5 : r0;
      } else {
        lo[k] = body ? 0.5 : r1;
        hi[k] = 1;
      }
      box(x, y, z, lo[0], lo[1], lo[2], hi[0], hi[1], hi[2], t, 0, sk);
      const flo = [fl[0], fl[0], fl[0]];
      const fhi = [fl[1], fl[1], fl[1]];
      if (d < 0) {
        flo[k] = 0;
        fhi[k] = fw;
      } else {
        flo[k] = 1 - fw;
        fhi[k] = 1;
      }
      box(x, y, z, flo[0], flo[1], flo[2], fhi[0], fhi[1], fhi[2], t, 0, sk);
    }
  };
  // One wall of a tube that runs along axis k from a to b: side s of the four round it, r0..r1 across. dir: which way
  // the picture runs (and moves, if flow); the picture's rows are the ones across the tube.
  const tubeWall = (x, y, z, k, a, b, r0, r1, s, tile, dir, flow, sk) => {
    // the other two axes, so that k, i, j turn the right way
    const [i, j] = k === 0 ? [1, 2] : k === 1 ? [2, 0] : [0, 1];
    const at = (l, p, q) => {
      const v = [x, y, z];
      v[k] += l;
      v[i] += p;
      v[j] += q;
      return v;
    };
    const [p0, q0, p1, q1] = [
      [r1, r0, r1, r1],
      [r1, r1, r0, r1],
      [r0, r1, r0, r0],
      [r0, r0, r1, r0],
    ][s];
    const [u0, v0, u1, v1] = tileUV(tile);
    const U = l => u0 + (u1 - u0) * (dir > 0 ? l : 1 - l);
    const V = c => v0 + (v1 - v0) * c;
    const br = [k === 1 ? 0.86 : 1, k === 0 ? 0.8 : 0.86, k === 1 ? 0.8 : 0.6, k === 0 ? 0.78 : 0.84][s];
    const base = S.n;
    for (const [l, p, q, c] of [
      [a, p0, q0, r0],
      [b, p0, q0, r0],
      [b, p1, q1, r1],
      [a, p1, q1, r1],
    ])
      push(S, ...at(l, p, q), U(l), V(c), br, 1, 1, 1, flow ? -1 : 0, sk);
    face(S, base);
  };
  // A pipe is glass between steel collars, so you can see the water in it. When water runs through it, its meta says
  // from which side to which.
  const glassPipe = (def, x, y, z, sk) => {
    const glass = def.tiles[0];
    const steel = Array(6).fill(def.tiles[3]);
    const r0 = 5 / 16;
    const r1 = 11 / 16;
    const f = 1 / 16;
    const open = DIRS6.map(([dx, dy, dz]) => joins(def, x, y, z, dx, dy, dz, 'plumb'));
    if (!open.some(Boolean)) open[1] = open[3] = true; // on its own: a short straight piece
    DIRS6.forEach((d, n) => {
      const k = d[0] ? 0 : d[1] ? 1 : 2;
      const up = d[k] > 0;
      if (!open[n]) {
        // a wall of the middle piece
        const lo = [r0, r0, r0];
        const hi = [r1, r1, r1];
        const along =
          [0, 1, 2].find(
            a => a !== k && (open[DIRS6.findIndex(e => e[a] > 0)] || open[DIRS6.findIndex(e => e[a] < 0)]),
          ) ?? (k + 1) % 3;
        const i = [1, 2, 0][along];
        const s = k === i ? (up ? 0 : 2) : up ? 1 : 3;
        tubeWall(x, y, z, along, lo[along], hi[along], r0, r1, s, glass, 1, false, sk);
        return;
      }
      for (let s = 0; s < 4; s++) tubeWall(x, y, z, k, up ? r1 : 0, up ? 1 : r0, r0, r1, s, glass, 1, false, sk);
      const lo = [r0 - f, r0 - f, r0 - f];
      const hi = [r1 + f, r1 + f, r1 + f];
      if (up) {
        lo[k] = 1 - f;
        hi[k] = 1;
      } else {
        lo[k] = 0;
        hi[k] = f;
      }
      // the collar: a square ring, open in the middle
      for (const [a, b] of [
        [r0 - f, r0],
        [r1, r1 + f],
      ])
        for (const m of [0, 1, 2]) {
          if (m === k) continue;
          const l2 = [...lo];
          const h2 = [...hi];
          const o = 3 - k - m;
          l2[m] = a;
          h2[m] = b;
          if (m > o) {
            l2[o] = r0;
            h2[o] = r1;
          }
          box(x, y, z, ...l2, ...h2, steel, 0, sk);
        }
    });
    if (!def.waterTiles) return;
    const m = getM(x, y, z);
    const from = Math.floor(m / 6) % 6;
    const to = m % 6;
    const w0 = 6 / 16;
    const w1 = 10 / 16;
    [
      [from, false],
      [to, true],
    ].forEach(([n, out]) => {
      const d = DIRS6[n];
      const k = d[0] ? 0 : d[1] ? 1 : 2;
      const up = d[k] > 0;
      const dir = up === out ? 1 : -1;
      for (let s = 0; s < 4; s++)
        tubeWall(x, y, z, k, up ? w0 : 0, up ? 1 : w1, w0, w1, s, def.waterTiles[0], dir, true, sk);
    });
  };
  // per quarter turn, which of the model's faces (+x, -x, +y, -y, +z, -z) ends up on each face
  const TURN_FACES = [
    [0, 1, 2, 3, 4, 5],
    [5, 4, 2, 3, 0, 1],
    [1, 0, 2, 3, 5, 4],
    [4, 5, 2, 3, 1, 0],
  ];
  // a model's box turned with its block: f quarter turns clockwise seen from above (north -> east)
  const turnBox = (bx, f) => {
    const [, y0, , , y1] = bx;
    let [x0, , z0, x1, , z1] = bx;
    for (let i = 0; i < f; i++) [x0, z0, x1, z1] = [16 - z1, x0, 16 - z0, x1];
    return [x0, y0, z0, x1, y1, z1];
  };
  const meshShape = (def, x, y, z) => {
    const sk = skyAt(x, y, z);
    if (def.form === 'parts') {
      const f = def.facing ? getM(x, y, z) & 3 : 0;
      const hung = def.hung && isHung(def, getM(x, y, z));
      const tiles = hung ? def.htiles : def.ptiles;
      (hung ? def.hung : def.parts).forEach((p, i) => {
        // a lid or a foot, in the middle of a stack
        if (p.only && get(x, y + (p.only === 'top' ? 1 : -1), z) === def.id) return;
        const [a0, b0, c0, a1, b1, c1] = turnBox(p.box, f).map(v => v / 16);
        const t = tiles[i];
        box(
          x,
          y,
          z,
          a0,
          b0,
          c0,
          a1,
          b1,
          c1,
          TURN_FACES[f].map(k => t[k]),
          f,
          sk,
          !!p.fit,
        );
      });
      if (def.plumb && def.pipeTiles) pipeArms(def, x, y, z, def.pipeTiles, sk, 5.5 / 16, 10.5 / 16, true);
      return;
    }
    if (def.form === 'pipe') {
      glassPipe(def, x, y, z, sk);
      return;
    }
    // out of the pipe, over the edge and down, and a puddle where it lands. meta: which way it goes, as DIRS6
    if (def.form === 'spill') {
      const d = DIRS6[getM(x, y, z) % 6];
      const k = d[0] ? 0 : d[1] ? 1 : 2;
      const up = d[k] > 0;
      const t = def.waterTiles[0];
      const a = 6 / 16;
      const b = 10 / 16;
      const c = 1 / 16;
      if (k !== 1)
        for (let s = 0; s < 4; s++) tubeWall(x, y, z, k, up ? 0 : a, up ? b : 1, a, b, s, t, up ? 1 : -1, true, sk);
      for (let s = 0; s < 4; s++) tubeWall(x, y, z, 1, 0, k === 1 ? 1 : a, a, b, s, t, -1, true, sk);
      box(x, y, z, 2 * c, 0, 3 * c, 14 * c, c / 2, 13 * c, def.waterTiles, 0, sk);
      box(x, y, z, 4 * c, 0, c, 11 * c, c / 2, 15 * c, def.waterTiles, 0, sk);
      return;
    }
    // a floor, a wall on each side that isn't joined, and the water in it, running down to a lower one
    if (def.form === 'trough') {
      const t = def.tiles;
      const w = 2 / 16;
      const h = 9 / 16;
      const wt = def.waterTiles;
      const top = 6.5 / 16;
      box(x, y, z, 0, 0, 0, 1, w, 1, t, 0, sk);
      const low = [];
      const open = D4.map(([dx, dz]) => {
        const n = BLOCKS[get(x + dx, y, z + dz)];
        const d = BLOCKS[get(x + dx, y - 1, z + dz)];
        if (n && n.group === def.group && n.form === 'trough') return true;
        if (n && !n.id && d && ((d.group === def.group && d.form === 'trough') || d.fills || d.empties)) {
          low.push([dx, dz]);
          return true;
        }
        return false;
      });
      if (!open[0]) box(x, y, z, 0, w, 0, 1, h, w, t, 0, sk);
      if (!open[2]) box(x, y, z, 0, w, 1 - w, 1, h, 1, t, 0, sk);
      if (!open[3]) box(x, y, z, 0, w, open[0] ? 0 : w, w, h, open[2] ? 1 : 1 - w, t, 1, sk);
      if (!open[1]) box(x, y, z, 1 - w, w, open[0] ? 0 : w, 1, h, open[2] ? 1 : 1 - w, t, 1, sk);
      for (const [a, c] of [
        [0, 3],
        [0, 1],
        [2, 3],
        [2, 1],
      ])
        // corner posts where two open sides meet
        if (open[a] && open[c])
          box(x, y, z, c === 1 ? 1 - w : 0, w, a === 2 ? 1 - w : 0, c === 1 ? 1 : w, h, a === 2 ? 1 : w, t, 0, sk);
      if (wt) {
        box(x, y, z, open[3] ? 0 : w, w, open[0] ? 0 : w, open[1] ? 1 : 1 - w, top, open[2] ? 1 : 1 - w, wt, 0, sk);
        for (const [dx, dz] of low) {
          const c = 0.03;
          const a0 = dx > 0 ? 1 : dx < 0 ? -c : w * 1.5;
          const a1 = dx > 0 ? 1 + c : dx < 0 ? 0 : 1 - w * 1.5;
          const b0 = dz > 0 ? 1 : dz < 0 ? -c : w * 1.5;
          const b1 = dz > 0 ? 1 + c : dz < 0 ? 0 : 1 - w * 1.5;
          box(x, y, z, a0, -0.62, b0, a1, top, b1, wt, 0, sk);
        }
      }
      return;
    }
    if (def.form === 'plate') {
      const m = getM(x, y, z) & 3;
      const h = (def.height || 3) / 16;
      box(x, y, z, 0, 0, 0, 1, h, 1, def.rtiles ? def.rtiles[m] : def.tiles, def.rtiles ? m : 0, sk);
      return;
    }
    const t = def.tiles;
    const a = 6 / 16;
    const b = 10 / 16;
    const h = 1 / 16;
    // drawn as if it lay on the floor, then turned to the wall it's on: J asks about the neighbour on one of its own
    // sides
    const mt = mountOf(def, getM(x, y, z));
    const J = (...d) => joins(def, x, y, z, ...mountTurn(mt, d), def.group === 'power' ? 'feeds' : 'connects');
    let n = J(0, 0, -1);
    let e = J(1, 0, 0);
    let s = J(0, 0, 1);
    let w = J(-1, 0, 0);
    let up = J(0, 1, 0);
    const down = J(0, -1, 0);
    let climb = null; // the wire above lies on a wall beside this one: go over to that wall and up it
    if (up) {
      const [ux, uy, uz] = mountTurn(mt, [0, 1, 0]);
      const nd = BLOCKS[get(x + ux, y + uy, z + uz)];
      if (nd.form === 'wire' && nd.mount) {
        const t2 = mountBack(mt, mountTurn(mountOf(nd, getM(x + ux, y + uy, z + uz)), [0, -1, 0]));
        if (!t2[1]) {
          climb = t2;
          up = false;
          if (t2[2] < 0) n = true;
          else if (t2[2] > 0) s = true;
          else if (t2[0] > 0) e = true;
          else w = true;
        }
      }
    }
    const rise = []; // power cable goes up and down steps in the ground: over to the face of the step, and up it
    if (def.group === 'power') {
      const cable = (a, b, c) => BLOCKS[get(a, b, c)]?.group === 'power';
      const on = (a, b, c) => mountOf(BLOCKS[get(a, b, c)], getM(a, b, c));
      const arm = ([a, , c]) => {
        if (c < 0) n = true;
        else if (c > 0) s = true;
        else if (a > 0) e = true;
        else w = true;
      };
      D4.forEach(([dx, dz], k) => {
        const u = [x + dx, y + 1, z + dz];
        const l = [x + dx, y - 1, z + dz];
        if (cable(...u) && !on(...u) && OPAQUE[get(x + dx, y, z + dz)] && !OPAQUE[get(x, y + 1, z)]) {
          if (!mt) {
            arm([dx, 0, dz]);
            rise.push([dx, 0, dz]);
          } else if (mt === k + 1) arm(mountBack(mt, [0, 1, 0]));
        }
        if (
          !mt &&
          y &&
          cable(...l) &&
          [0, ((k + 2) % 4) + 1].includes(on(...l)) &&
          OPAQUE[get(x, y - 1, z)] &&
          !OPAQUE[get(x + dx, y, z + dz)]
        )
          arm([dx, 0, dz]);
      });
    }
    // the texture's top is a stripe running east-west, turned a quarter for arms that run north-south; where
    // the wire turns or branches, the middle shows the bottom tile instead (a plus)
    const ew = e || w;
    const ns = n || s;
    const mid = ew && ns ? [t[0], t[1], t[3], t[3], t[4], t[5]] : t;
    box(x, y, z, a, 0, a, b, h, b, mid, ew && ns ? 0 : ew ? 0 : 1, sk);
    if (n) box(x, y, z, a, 0, 0, b, h, a, t, 1, sk);
    if (s) box(x, y, z, a, 0, b, b, h, 1, t, 1, sk);
    if (e) box(x, y, z, b, 0, a, 1, h, b, t, 0, sk);
    if (w) box(x, y, z, 0, 0, a, a, h, b, t, 0, sk);
    if (!n && !s && !e && !w && !up && !down) {
      // on its own: a short line, so it's easy to see
      box(x, y, z, a, 0, 2 / 16, b, h, a, t, 1, sk);
      box(x, y, z, a, 0, b, b, h, 14 / 16, t, 1, sk);
    }
    // solder, where lines meet
    if (def.laid && n + e + s + w + up > 2)
      box(x, y, z, 5 / 16, 0, 5 / 16, 11 / 16, 2 / 16, 11 / 16, def.waterTiles, 0, sk);
    if (up) box(x, y, z, 7 / 16, h, 7 / 16, 9 / 16, 1, 9 / 16, t, 0, sk);
    for (const [cx, , cz] of climb ? [climb, ...rise] : rise) {
      box(
        x,
        y,
        z,
        cx ? (cx > 0 ? 1 - h : 0) : a,
        h,
        cz ? (cz > 0 ? 1 - h : 0) : a,
        cx ? (cx > 0 ? 1 : h) : b,
        1,
        cz ? (cz > 0 ? 1 : h) : b,
        t,
        0,
        sk,
      );
    }
  };
  const settle = (from, down) => {
    if (down) for (let i = from * 3 + 1; i < S.n * 3; i += 3) S.pos[i] -= down;
  };
  for (let y = 0; y <= maxY; y++)
    for (let z = 0; z < CHUNK; z++)
      for (let x = 0; x < CHUNK; x++) {
        const at = y * SS + (z + M) * SW + x + M;
        const id = P[at];
        if (!id) continue;
        // buried: nothing of it shows (blocks deep in the ground, which is most of them)
        if (
          OPAQUE[P[at + 1]] &&
          OPAQUE[P[at - 1]] &&
          OPAQUE[P[at + SW]] &&
          OPAQUE[P[at - SW]] &&
          y &&
          y + 1 < SH &&
          OPAQUE[P[at + SS]] &&
          OPAQUE[P[at - SS]] &&
          OPAQUE[id]
        )
          continue;
        const def = looksOf(id);
        const { liquid } = def;
        const out = liquid ? W : S;
        const col9 = (x + z * CHUNK) * 9;
        if (def.flat) {
          // a flat pad lying just above the block below (lily pads)
          const [u0, v0, u1, v1] = tileUV(def.tiles[0]);
          const sk = skyAt(x, y, z);
          const h = 0.03;
          const r = (x * 7 + z * 13) & 3;
          const c = [
            [0, 0],
            [1, 0],
            [1, 1],
            [0, 1],
          ];
          const uvs = [
            [u0, v0],
            [u1, v0],
            [u1, v1],
            [u0, v1],
          ];
          const base = out.n;
          for (let i = 0; i < 4; i++) {
            const [a, b] = c[i];
            const [u, v] = uvs[(i + r) & 3];
            push(out, x + a, y + h, z + b, u, v, 1, 1, 1, 1, 0.3, sk);
          }
          face(out, base, SMALL);
          // and from below
          for (const k of [0, 2, 1, 0, 3, 2]) out.fine[out.nf++] = base + k;
          continue;
        }
        const down = SITS[id] ? sunk(x, y, z, get, getM) : 0;
        const was = S.n; // on a half slab
        if (def.form) {
          const from = S.n * 3;
          meshShape(BLOCKS[id], x, y, z);
          if (def.mount) mountPoints(mountOf(def, getM(x, y, z)), S.pos, from, x, y, z, S.n * 3);
          settle(was, down);
          continue;
        }
        if (def.cross) {
          const [u0, v0, u1, v1] = tileUV(def.tiles[0]);
          const to = def.tint[0] ? col9 + TINT_OFS[def.tint[0]] : -1;
          const tr = to < 0 ? 1 : tint[to];
          const tg = to < 0 ? 1 : tint[to + 1];
          const tb = to < 0 ? 1 : tint[to + 2];
          const sk = skyAt(x, y, z);
          const skTop = skyAt(x, y + 1, z) * 0.5 + sk * 0.5;
          if (def.wild) dress(LOOK.plant, x, y, z, 3);
          for (const [a, b] of CROSS_QUADS) {
            const base = out.n;
            push(out, x + a[0], y, z + a[1], u0, v0, 0.8, tr, tg, tb, 0, sk);
            push(out, x + b[0], y, z + b[1], u1, v0, 0.8, tr, tg, tb, 0, sk);
            push(out, x + b[0], y + 1, z + b[1], u1, v1, 1.0, tr, tg, tb, 1, skTop);
            push(out, x + a[0], y + 1, z + a[1], u0, v1, 1.0, tr, tg, tb, 1, skTop);
            face(out, base, SMALL);
          }
          plain();
          settle(was, down);
          continue;
        }
        if (SHAPE[id]) {
          // slabs, stairs, walls, panes, carpets: each box's faces, with the texture cut to fit
          // a chest that's open
          const up =
            lidsUp.size && MODEL[id]?.lid && lidsUp.has(`${ch.cx * CHUNK + x},${y},${ch.cz * CHUNK + z}`) ? 4 : 0;
          const boxes = shapeBoxes(id, getM(x, y, z) | up, x, y, z, get);
          const lo = [0, 0, 0];
          const hi = [0, 0, 0];
          const paint = def.paint?.[getM(x, y, z) & 8 && !MODEL[id]?.stages ? 1 : 0];
          // a trapdoor that's part of a wider door
          const joins = def.joined ? doorJoins(id, getM(x, y, z), x, y, z, get, getM) : 0;
          const along = getM(x, y, z) & 1 ? 2 : 0; // (turned a quarter)
          const flat = MODEL[id]?.flat; // a picture on a wall or the floor: only its face
          let nth = -1;
          for (const bx of boxes) {
            nth++;
            lo[0] = bx[0];
            lo[1] = bx[1];
            lo[2] = bx[2];
            hi[0] = bx[3];
            hi[1] = bx[4];
            hi[2] = bx[5];
            for (let f = 0; f < 6; f++) {
              const F = FACES[f];
              const n = F.n;
              const ax = n[0] ? 0 : n[1] ? 1 : 2;
              if (flat && hi[ax] - lo[ax] > 0.1) continue;
              const pos = n[ax] > 0;
              const onEdge = pos ? hi[ax] === 1 : lo[ax] === 0;
              let fs;
              if (onEdge) {
                const nid = get(x + n[0], y + n[1], z + n[2]);
                if (joins && ax === along && joins & (pos ? 2 : 1)) continue;
                if (OPAQUE[nid] || (nid === id && SHAPE[id] === 1 && getM(x + n[0], y + n[1], z + n[2]) === 2))
                  continue;
                fs = skyAt(x + n[0], y + n[1], z + n[2]);
              } else fs = skyAt(x, y, z);
              let ua = F.u[0] ? 0 : F.u[1] ? 1 : 2;
              let us = F.u[ua];
              let va = F.v[0] ? 0 : F.v[1] ? 1 : 2;
              let vs = F.v[va];
              let tile = paint ? paint[nth] : def.tiles[f];
              // (one that wears different pictures: seen from the side, the top and the front)
              if (tile.length) tile = tile[ax !== 1 && along ? 2 - ax : ax];
              if (joins && ax !== along) {
                // its boards run across the hinge, and the frame goes round the whole door
                if (ua !== along) [ua, us, va, vs] = [va, vs, ua, us];
                tile = def.joined[us > 0 ? joins : (joins & 1 ? 2 : 0) | (joins & 2 ? 1 : 0)];
              }
              const [u0, v0, u1, v1] = tileUV(tile);
              const to = def.tint[f] ? col9 + TINT_OFS[def.tint[f]] : -1;
              const fc = to < 0 ? F.c : [F.c[0] * tint[to], F.c[1] * tint[to + 1], F.c[2] * tint[to + 2]];
              const base = out.n;
              if (!def.light) dress(/turf|moss/.test(def.name) ? LOOK.grass : 0, x, y, z, f, hi[1] === 1);
              for (let i = 0; i < 4; i++) {
                const c = [0, 0, 0];
                for (let k = 0; k < 3; k++) {
                  const unit = F.o[k] + F.u[k] * CU[i] + F.v[k] * CV[i];
                  c[k] = unit ? hi[k] : lo[k];
                }
                const fu = us > 0 ? c[ua] : 1 - c[ua];
                const fv = vs > 0 ? c[va] : 1 - c[va];
                push(
                  out,
                  x + c[0],
                  y + c[1],
                  z + c[2],
                  u0 + (u1 - u0) * fu,
                  v0 + (v1 - v0) * fv,
                  AO[3] * (onEdge ? 1 : 0.92),
                  fc[0],
                  fc[1],
                  fc[2],
                  0,
                  fs,
                );
              }
              face(out, base);
              plain();
            }
          }
          if (def.ivy) creep(def, x, y, z, boxes, stairFront(getM(x, y, z)), col9);
          settle(was, down);
          continue;
        }
        for (let f = 0; f < 6; f++) {
          const F = FACES[f];
          const n = F.n;
          const nid = y + n[1] < 0 ? B.bedrock : P[at + STEP[f]];
          if (nid) {
            if (OPAQUE[nid]) continue;
            if (nid === id && liquid) {
              if (n[1] !== 0 || waterH(x + n[0], y, z + n[2]) >= waterH(x, y, z)) continue;
            } else if (nid === id && def.transparent && !LEAFY[id])
              continue; // glass hides its inner faces
            // leaves have gaps, so a face between two leaf blocks shows, but only one layer in: when the neighbour is on
            // the canopy's surface you can see this face through its gaps; deeper inside a tree nothing can, so it is
            // skipped
            else if (LEAFY[id] && LEAFY[nid] && !canopyEdge(x + n[0], y + n[1], z + n[2])) continue;
            else if (liquid && !BLOCKS[nid].transparent) continue;
          }
          const fm = def.rtiles ? getM(x, y, z) & 3 : 0;
          // a log on its side: 1 east and west, 2 north and south; 3: bark all round
          const lies = def.log ? (getM(x, y, z) >> 2) & 3 : 0;
          const along = lies === 1 ? 0 : 2;
          const tid = def.rtiles ? def.rtiles[fm][f] : lies ? def.tiles[lies < 3 && n[along] ? 2 : 0] : def.tiles[f];
          const uv = tileUV(tid); // (taken apart by hand: this runs for every face there is)
          const u0 = uv[0];
          const v0 = uv[1];
          const u1 = uv[2];
          const v1 = uv[3];
          const fc = F.c;
          // the top of a conveyor belt, in two halves: the picture lies along the way it runs, and moves (render.js)
          if (def.runs && f === 2) {
            const [dx, dz] = [
              [0, -1],
              [1, 0],
              [0, 1],
              [-1, 0],
            ][(fm + (def.runs < 0 ? 2 : 0)) & 3];
            const sk = sky0[at + STEP[f]];
            dress(0, x, y, z, f, true);
            for (const half of [0, 0.5]) {
              const start = out.n;
              for (const [l, p] of [
                [0, 1],
                [0.5, 1],
                [0.5, 0],
                [0, 0],
              ]) {
                const [a, b] = [half + l - 0.5, p - 0.5];
                push(
                  out,
                  x + 0.5 + dx * a - dz * b,
                  y + 1,
                  z + 0.5 + dz * a + dx * b,
                  u0 + (u1 - u0) * (0.5 + l),
                  p ? v0 : v1,
                  1,
                  ...fc,
                  def.runs === 2 ? 0 : -2,
                  sk,
                );
              }
              face(out, start);
            }
            continue;
          }
          // the grain of a log runs along it; a facing block's top turns so its upper edge points to the front
          const rot =
            def.rtiles && f === 2 ? fm : def.rtiles && f === 3 ? (4 - fm) & 3 : lies && lies < 3 && F.u[along] ? 1 : 0;
          const fs = y + n[1] < 0 ? 0 : sky0[at + STEP[f]];
          for (let i = 0; i < 4; i++) {
            if (liquid) {
              ao[i] = 3;
              vsk[i] = fs;
              continue;
            }
            // the two cells beside this corner, and the one diagonally over from it
            const q = CORNERS[f][i];
            const a = at + q[0];
            const b = at + q[1];
            const c = at + q[2];
            const s1 = a < 0 ? 1 : OPAQUE[P[a]];
            const s2 = b < 0 ? 1 : OPAQUE[P[b]];
            const cc = c < 0 ? 1 : OPAQUE[P[c]];
            ao[i] = s1 && s2 ? 0 : 3 - (s1 + s2 + cc);
            let s = fs;
            let n2 = 1; // average the sky of the open cells around this corner
            if (!s1) {
              s += sky0[a];
              n2++;
            }
            if (!s2) {
              s += sky0[b];
              n2++;
            }
            if (!cc && !(s1 && s2)) {
              s += sky0[c];
              n2++;
            }
            vsk[i] = s / n2;
          }
          const to = def.tint[f] ? col9 + TINT_OFS[def.tint[f]] : -1;
          const tr = to < 0 ? 1 : tint[to];
          const tg = to < 0 ? 1 : tint[to + 1];
          const tb = to < 0 ? 1 : tint[to + 2];
          const base = out.n;
          const wh = liquid ? waterH(x, y, z) : 1;
          const leafSway = LEAFY[id] ? 0.35 : 0;
          const lake = liquid && f === 2 && y === roof[(z + M) * SW + x + M];
          if (LEAFY[id]) {
            dress(id === B.leaves ? LOOK.leaves : LOOK.needles, x, y, z, f, !get(x, y + 1, z));
            if (f === 2 && nid) look[1] = 0;
          } else if (!liquid) dress(def.green ? LOOK.grass : 0, x, y, z, f, true);
          for (let i = 0; i < 4; i++) {
            const vx = F.o[0] + F.u[0] * CU[i] + F.v[0] * CV[i];
            let vy = F.o[1] + F.u[1] * CU[i] + F.v[1] * CV[i];
            const vz = F.o[2] + F.u[2] * CU[i] + F.v[2] * CV[i];
            let sw = leafSway;
            if (lake) {
              look[0] = LOOK.water * 16 + much[x + z * CHUNK];
              look[1] = Math.max(1, shore(x + vx, y, z + vz) * 255);
            }
            if (wh < 1 && vy === 1) {
              vy = wh;
              sw = 1;
            }
            const k = (i + rot) & 3;
            push(
              out,
              x + vx,
              y + vy,
              z + vz,
              CU[k] ? u1 : u0,
              CV[k] ? v1 : v0,
              AO[ao[i]],
              tr * fc[0],
              tg * fc[1],
              tb * fc[2],
              sw,
              vsk[i],
            );
          }
          face(
            out,
            base,
            LEAFY[id] && LEAFY[nid] ? SMALL : fs === 0 && y < roof[(z + M) * SW + x + M] - 10 ? DEEP : 0,
            ao[0] + ao[2] < ao[1] + ao[3],
          );
          plain();
        }
      }
  // flowers that come up in spring: a few kinds, each in patches of its own
  const blooms = SPRING_FLOWERS.map(n => BLOCKS[B[n]]?.tiles[0]).filter(t => t !== undefined);
  for (let z = 0; z < CHUNK; z++)
    for (let x = 0; x < CHUNK; x++) {
      const y = roof[(z + M) * SW + x + M];
      if (BLOCKS[get(x, y, z)].name !== 'grass' || get(x, y + 1, z) || much[x + z * CHUNK] < 8) continue;
      const [a, b] = [X0 + x, Z0 + z];
      const patch = hash(a >> 3, 7, b >> 3, 91);
      if (hash(a, 3, b, 92) > 0.05 + 0.5 * Math.max(0, patch - 0.4)) continue;
      const kind = hash(a >> 3, 9, b >> 3, 93) * 0.8 + hash(a, 5, b, 94) * 0.2;
      const [u0, v0, u1, v1] = tileUV(blooms[(kind * blooms.length) | 0]);
      const sk = skyAt(x, y + 1, z);
      dress(LOOK.flower, x, y, z, 3);
      for (const [p, q] of CROSS_QUADS) {
        const base = S.n;
        push(S, x + p[0], y + 1, z + p[1], u0, v0, 0.8, 1, 1, 1, 0, sk);
        push(S, x + q[0], y + 1, z + q[1], u1, v0, 0.8, 1, 1, 1, 0, sk);
        push(S, x + q[0], y + 2, z + q[1], u1, v1, 1, 1, 1, 1, 1, sk);
        push(S, x + p[0], y + 2, z + p[1], u0, v1, 1, 1, 1, 1, 1, sk);
        face(S, base, SMALL);
      }
      plain();
    }
  // cover plates, and the bare holes of conduits: laid on the sides of the blocks they're in
  const own = [BLOCKS[B['circuits:fittings']]?.tiles, BLOCKS[B['power:fittings']]?.tiles];
  const lines = [
    ['circuits:wire', 'circuits:wire_on'],
    ['power:cable', 'power:cable_on'],
  ].map(l => l.map(i => BLOCKS[B[i]]?.tiles[2]));
  if (own[0])
    for (const c of conduitsIn.get(key(ch.cx, ch.cz)) || []) {
      const looks = own[c.w && own[1] ? 1 : 0];
      const copper = lines[c.w ? 1 : 0];
      const x = c.x - X0;
      const y = c.y;
      const z = c.z - Z0;
      for (let f = 0; f < 6; f++) {
        const plate = c.p[f];
        const open = (c.o >> f) & 1;
        if (!plate && !open) continue;
        const [dx, dy, dz] = SIDES[f];
        const fx = x + dx;
        const fy = y + dy;
        const fz = z + dz;
        const front = get(fx, fy, fz);
        if (OPAQUE[front]) continue;
        const { n, r, u } = plateAxes(f, plate?.[1]);
        const sk = skyAt(fx, fy, fz);
        const b = [0.86, 0.8, 1, 0.55, 0.78, 0.84][f];
        const P = 1 / 16;
        const at = (a, v, o) =>
          [0, 1, 2].map(k => [x, y, z][k] + 0.5 + n[k] * (0.5 + o * P) + r[k] * a * P + u[k] * v * P);
        // a rectangle on that side, in sixteenths from its middle, showing that part of the tile
        const lay = (tile, a0, v0, a1, v1, o, turn = false) => {
          const [p0, q0, p1, q1] = tileUV(tile);
          const uv = (a, v) => {
            if (turn) [a, v] = [v, a];
            return [p0 + (p1 - p0) * (a + 8) * P, q0 + (q1 - q0) * (v + 8) * P];
          };
          quad(
            S,
            [at(a0, v0, o), at(a1, v0, o), at(a1, v1, o), at(a0, v1, o)],
            [uv(a0, v0), uv(a1, v0), uv(a1, v1), uv(a0, v1)],
            b,
            sk,
          );
        };
        if (plate) {
          lay(looks[open ? (c.lit ? 3 : 2) : 4], -8, -8, 8, 8, 0.5);
          const [p0, q0, p1, q1] = tileUV(looks[5]);
          const e = [
            [p0, q0],
            [p1, q0],
            [p1, q1],
            [p0, q1],
          ];
          for (const [a0, v0, a1, v1] of [
            [-8, 8, 8, 8],
            [8, 8, 8, -8],
            [8, -8, -8, -8],
            [-8, -8, -8, 8],
          ])
            quad(S, [at(a0, v0, 0.5), at(a1, v1, 0.5), at(a1, v1, 0), at(a0, v0, 0)], e, b * 0.8, sk);
        } else lay(looks[c.lit ? 0 : 1], -3, -3, 3, 3, 0.1);
        // what's in front is on the floor, or on another wall: a bit of wire down to it
        const def = BLOCKS[front];
        if (!open || (!def?.connects && def?.form !== 'wire')) continue;
        const to = mountTurn(def.mount ? fixedTo(def, getM(fx, fy, fz)) : 0, [0, -1, 0]);
        const a = r[0] * to[0] + r[1] * to[1] + r[2] * to[2];
        const v = u[0] * to[0] + u[1] * to[1] + u[2] * to[2];
        if ((!a && !v) || copper[0] === undefined) continue;
        const [e0, w0, e1, w1] = a
          ? [Math.min(0, 8 * a), -2, Math.max(0, 8 * a), 2]
          : [-2, Math.min(0, 8 * v), 2, Math.max(0, 8 * v)];
        lay(copper[c.lit ? 1 : 0], e0, w0, e1, w1, 1, !a);
      }
    }
  for (const k of ['mesh', 'water'])
    if (ch[k]) {
      scene.remove(ch[k]);
      ch[k].geometry.dispose();
      ch[k] = null;
    }
  const make = (o, mat) => {
    const count = o.ni + o.nf + o.nd;
    if (!count) return null;
    // small numbers for the graphics card: a forest is millions of corners
    const g = new THREE.BufferGeometry();
    const col = new Uint8Array(o.n * 4);
    const uv = new Uint16Array(o.n * 2);
    const sw = new Int8Array(o.n * 4);
    for (let i = 0; i < o.n; i++) {
      const c = i * 4;
      const p = i * 3;
      col[c] = Math.min(255, o.col[p] * 255);
      col[c + 1] = Math.min(255, o.col[p + 1] * 255);
      col[c + 2] = Math.min(255, o.col[p + 2] * 255);
      col[c + 3] = 255;
      sw[c] = o.sw[i] * 127;
      uv[i * 2] = o.uv[i * 2] * 65535 + 0.5;
      uv[i * 2 + 1] = o.uv[i * 2 + 1] * 65535 + 0.5;
    }
    const drop = function () {
      this.array = null; // the graphics card has it now
    };
    for (const [name, from, size, whole] of [
      ['position', o.pos.slice(0, o.n * 3), 3],
      ['uv', uv, 2, true],
      ['color', col, 4, true],
      ['sway', sw, 4, true],
      ['look', o.lk.slice(0, o.n * 4), 4, true],
      ['sky', o.sk.slice(0, o.n), 1],
    ]) {
      const a = new THREE.BufferAttribute(from, size, !!whole);
      if (whole) a.onUpload(drop);
      g.setAttribute(name, a);
    }
    const idx = o.n < 65536 ? new Uint16Array(count) : new Uint32Array(count);
    idx.set(o.idx.subarray(0, o.ni));
    idx.set(o.fine.subarray(0, o.nf), o.ni);
    idx.set(o.deep.subarray(0, o.nd), o.ni + o.nf);
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.index.onUpload(drop);
    // how many of them to draw: all, all but the deep ones, and only the first list
    g.counts = [count, o.ni + o.nf, o.ni];
    // round the whole of it, which is quicker than measuring
    const half = SH / 2;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(CHUNK / 2, half, CHUNK / 2), Math.hypot(half, CHUNK * 0.75));
    const m = new THREE.Mesh(g, mat);
    m.position.set(ch.cx * CHUNK, 0, ch.cz * CHUNK);
    m.matrixAutoUpdate = false;
    m.updateMatrix();
    scene.add(m);
    return m;
  };
  ch.mesh = make(S, solidMat);
  ch.mesh?.geometry.setDrawRange(0, ch.mesh.geometry.counts[ch.less ?? 1]);
  ch.water = make(W, waterMat);
  ch.dirty = false;
}

export function disposeChunk(ch) {
  for (const [k, l] of lights) if (Math.floor(l[0]) >> 4 === ch.cx && Math.floor(l[2]) >> 4 === ch.cz) lights.delete(k);
  for (const k of ['mesh', 'water'])
    if (ch[k]) {
      scene.remove(ch[k]);
      ch[k].geometry.dispose();
    }
  chunks.delete(key(ch.cx, ch.cz));
}

const FINE = 5; // chunks: from here on the small stuff is left out
const NEAR = 3; // and from here on what's deep underground, unless you're down there

function detail(pcx, pcz) {
  const under = topAt(Math.floor(player.pos.x), Math.floor(player.pos.z)) - player.pos.y > 8;
  for (const ch of chunks.values()) {
    const g = ch.mesh?.geometry;
    if (!g) continue;
    const d = Math.max(Math.abs(ch.cx - pcx), Math.abs(ch.cz - pcz));
    ch.less = under || d < NEAR ? 0 : d < FINE ? 1 : 2;
    g.setDrawRange(0, g.counts[ch.less]);
  }
}

export const dirtyQueue = new Set();

export function flushDirty() {
  for (const ch of dirtyQueue) {
    if (chunks.get(key(ch.cx, ch.cz)) === ch && neighborsReady(ch)) buildMesh(ch);
  }
  dirtyQueue.clear();
}

// Filled in by net.js (which loads later): asking the server for chunks, and telling it when we drop one.
export const chunkHooks = { want: (_list, _preview) => {}, dropped: (_cx, _cz) => {} };
export let spiral = [];

export function buildSpiral() {
  spiral = [];
  const R = G.RENDER_DIST + 1;
  for (let dz = -R; dz <= R; dz++)
    for (let dx = -R; dx <= R; dx++) {
      const d2 = dx * dx + dz * dz;
      if (d2 <= R * R + 1) spiral.push([dx, dz, d2]);
    }
  spiral.sort((a, b) => a[2] - b[2]);
}

let unloadTick = 0;

export function updateChunks() {
  const pcx = Math.floor(player.pos.x / CHUNK);
  const pcz = Math.floor(player.pos.z / CHUNK);
  const t0 = performance.now();
  const mr = G.RENDER_DIST * G.RENDER_DIST + 1;
  // ask the server for the chunks we don't have yet, nearest first (it sends them as it makes them)
  const missing = [];
  for (const [dx, dz] of spiral) if (!getChunk(pcx + dx, pcz + dz)) missing.push([pcx + dx, pcz + dz]);
  chunkHooks.want(missing, G.state === 'title');
  for (const [dx, dz, d2] of spiral) {
    if (d2 > mr) continue;
    const ch = getChunk(pcx + dx, pcz + dz);
    // at most ~6 ms a frame, so walking stays smooth
    if (ch && ch.dirty && neighborsReady(ch)) {
      buildMesh(ch);
      if (performance.now() - t0 > 6) break;
    }
  }
  if (unloadTick % 10 === 0) detail(pcx, pcz);
  if (++unloadTick % 60 === 0) {
    const lim = G.RENDER_DIST + 3;
    for (const ch of [...chunks.values()])
      if (Math.abs(ch.cx - pcx) > lim || Math.abs(ch.cz - pcz) > lim) {
        disposeChunk(ch);
        chunks.delete(key(ch.cx, ch.cz));
        chunkHooks.dropped(ch.cx, ch.cz);
      }
  }
}
