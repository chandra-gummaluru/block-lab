// Moving machines: a group of blocks lifted out of the grid so it can turn or travel (a water wheel, a lift's
// platform, a cart). The server decides what moves and where; a mod's client.js makes a body for each one and sets
// where it is every tick. This file draws them, lets players stand on them and be carried, and handles seats.
import * as THREE from 'three';
import { G } from './state.js';

import {
  B,
  BLOCKS,
  CROSS,
  OPAQUE,
  SHAPE,
  SOLID,
  getBlock,
  hooks,
  isHung,
  mountOf,
  mountPoints,
  shapeBoxes,
} from './engine.js';

import { tileUV } from './textures.js';
import { CROSS_QUADS, CU, CV, FACES } from './meshing.js';
import { scene, solidMat } from './render.js';
import { colliders, moveAxis } from './physics.js';
import { player } from './player.js';
import { logError } from './scripting.js';
import { net } from './net.js';

export const bodies = new Set();
const ticks = [];
const frames = []; // mods' functions run every tick and every frame
const useFns = [];
const hitFns = [];
const rideFns = [];

// as in meshing.js
const TURN_FACES = [
  [0, 1, 2, 3, 4, 5],
  [5, 4, 2, 3, 0, 1],
  [1, 0, 2, 3, 5, 4],
  [4, 5, 2, 3, 1, 0],
];

const turnBox = (bx, f) => {
  const [, y0, , , y1] = bx;
  let [x0, , z0, x1, , z1] = bx;
  for (let i = 0; i < f; i++) [x0, z0, x1, z1] = [16 - z1, x0, 16 - z0, x1];
  return [x0, y0, z0, x1, y1, z1];
};

// grass, leaves and water are drawn in greys and get their colour from where they stand in the world; here it's a
// meadow's
const GREENS = { grass: [0.056, 0.43, 0.106], foliage: [0.036, 0.325, 0.076], water: [0.029, 0.24, 0.7] };

/** blocks: [[x, y, z, name, meta]], in the body's own block coordinates. One mesh, with the world's textures and light. */
// only: just these boxes of a block's model, such as a lid
export function bodyGeometry(blocks, only) {
  const at = new Map();
  for (const b of blocks) at.set(`${b[0]},${b[1]},${b[2]}`, b);
  const get = (x, y, z) => {
    const b = at.get(`${x},${y},${z}`);
    return b ? (B[b[3]] ?? 0) : 0;
  };
  const o = { pos: [], uv: [], col: [], idx: [] };
  const vert = (x, y, z, u, v, c) => {
    o.pos.push(x, y, z);
    o.uv.push(u, v);
    o.col.push(c[0], c[1], c[2]);
  };
  // one face of a box inside the block at (x, y, z), showing the matching part of its tile (or, with fit, all of it)
  const face = (x, y, z, bx, f, tile, fit, turn = 0, green = null) => {
    const F = FACES[f];
    const shade = green ? F.c.map((v, i) => v * green[i]) : F.c;
    const [u0, v0, u1, v1] = tileUV(tile);
    const lo = bx;
    const hi = [bx[3], bx[4], bx[5]];
    const ua = F.u[0] ? 0 : F.u[1] ? 1 : 2;
    const va = F.v[0] ? 0 : F.v[1] ? 1 : 2;
    const us = F.u[ua];
    const vs = F.v[va];
    const base = o.pos.length / 3;
    for (let i = 0; i < 4; i++) {
      const c = [0, 0, 0];
      for (let k = 0; k < 3; k++) c[k] = F.o[k] + F.u[k] * CU[i] + F.v[k] * CV[i] ? hi[k] : lo[k];
      let fu = us > 0 ? c[ua] : 1 - c[ua];
      let fv = vs > 0 ? c[va] : 1 - c[va];
      if (fit) {
        fu = CU[i];
        fv = CV[i];
      }
      for (let r = 0; r < turn; r++) [fu, fv] = [1 - fv, fu];
      // drawn at the face's own size, in its tile's corner
      if (fit) {
        const w = hi[ua] - lo[ua];
        const h = hi[va] - lo[va];
        fu *= turn & 1 ? h : w;
        fv *= turn & 1 ? w : h;
      }
      vert(x + c[0], y + c[1], z + c[2], u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv, shade);
    }
    o.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
  };
  for (const [x, y, z, name, meta] of blocks) {
    const id = B[name];
    if (!id) continue;
    const def = BLOCKS[id];
    const from = o.pos.length;
    if (CROSS[id]) {
      const [u0, v0, u1, v1] = tileUV(def.tiles[0]);
      for (const [a, b] of CROSS_QUADS) {
        const base = o.pos.length / 3;
        const c = (GREENS[def.tint[0]] || [1, 1, 1]).map(v => v * 0.9);
        vert(x + a[0], y, z + a[1], u0, v0, c);
        vert(x + b[0], y, z + b[1], u1, v0, c);
        vert(x + b[0], y + 1, z + b[1], u1, v1, c);
        vert(x + a[0], y + 1, z + a[1], u0, v1, c);
        o.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
      }
    } else if (def.form === 'parts') {
      const f = def.facing ? meta & 3 : 0;
      const hung = def.hung && isHung(def, meta);
      const tiles = hung ? def.htiles : def.ptiles;
      (hung ? def.hung : def.parts).forEach((p, i) => {
        const bx = turnBox(p.box, f).map(v => v / 16);
        const t = TURN_FACES[f].map(k => tiles[i][k]);
        for (let k = 0; k < 6; k++) face(x, y, z, bx, k, t[k], !!p.fit, k === 2 ? f : 0);
      });
    } else if (def.form) {
      // plates, wires and pipes ride along as low boxes
      const h = def.form === 'plate' ? (def.height || 3) / 16 : 1 / 16;
      const m = meta & 3;
      const t = def.rtiles ? def.rtiles[m] : def.tiles;
      for (let k = 0; k < 6; k++) face(x, y, z, [0, 0, 0, 1, h, 1], k, t[k], false, def.rtiles && k === 2 ? m : 0);
    } else {
      const boxes = only || (SHAPE[id] ? shapeBoxes(id, meta, x, y, z, get) : [[0, 0, 0, 1, 1, 1]]);
      const t = def.rtiles ? def.rtiles[meta & 3] : def.tiles;
      const paint = def.paint?.[meta & 8 ? 1 : 0];
      for (const [nth, bx] of boxes.entries())
        for (let f = 0; f < 6; f++) {
          const n = FACES[f].n;
          const ax = n[0] ? 0 : n[1] ? 1 : 2;
          const edge = n[ax] > 0 ? bx[ax + 3] === 1 : bx[ax] === 0;
          if (def.model?.flat && bx[ax + 3] - bx[ax] > 0.1) continue;
          if (edge && OPAQUE[get(x + n[0], y + n[1], z + n[2])]) continue;
          face(
            x,
            y,
            z,
            bx,
            f,
            paint ? (paint[nth].length ? paint[nth][ax] : paint[nth]) : t[f],
            false,
            def.rtiles && f === 2 ? meta & 3 : 0,
            GREENS[def.tint?.[f]],
          );
        }
    }
    if (def.mount) mountPoints(mountOf(def, meta), o.pos, from, x, y, z);
  }
  const g = new THREE.BufferGeometry();
  const n = o.pos.length / 3;
  g.setAttribute('position', new THREE.Float32BufferAttribute(o.pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(o.uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(o.col, 3));
  g.setAttribute('sway', new THREE.Float32BufferAttribute(new Float32Array(n), 1));
  g.setAttribute('sky', new THREE.Float32BufferAttribute(new Float32Array(n).fill(1), 1));
  g.setIndex(o.idx);
  g.computeBoundingSphere();
  return g;
}

/** Round things made of straight pieces (a mill wheel, a gear), about the origin. pieces: [{ r: [from, to] out from the
 *  middle, w: how wide across, z: [from, to] along the axle, at: its angle, tex: a block whose texture it wears,
 *  tilt: turned about its own length, shift: how far beside its line }]. axis: which way the axle points, 'x', 'y' or 'z'. */
function turnedGeometry(pieces, axis) {
  const pos = [];
  const uv = [];
  const col = [];
  const idx = [];
  const out = axis === 'x' ? ([a, b, c]) => [c, b, -a] : axis === 'y' ? ([a, b, c]) => [a, c, -b] : p => p;
  for (const p of pieces) {
    const [r0, r1] = p.r;
    const h = p.w / 2;
    const [z0, z1] = p.z;
    const ca = Math.cos(p.at || 0);
    const sa = Math.sin(p.at || 0);
    const t = p.tilt || 0;
    const zm = (z0 + z1) / 2;
    const tiles = BLOCKS[B[p.tex] ?? 0]?.tiles || [0, 0, 0, 0, 0, 0];
    const at = (r, s0, z) => {
      const s = s0 + (p.shift || 0);
      const zz = z - zm;
      const s2 = s * Math.cos(t) - zz * Math.sin(t);
      const z2 = zm + s * Math.sin(t) + zz * Math.cos(t);
      return out([r * ca - s2 * sa, r * sa + s2 * ca, z2]);
    };
    const L = r1 - r0;
    const W = p.w;
    const D = z1 - z0;
    // each face: four corners, its two lengths (for the texture), how light it is
    for (const [q, lu, lv, b] of [
      [[at(r0, -h, z1), at(r1, -h, z1), at(r1, h, z1), at(r0, h, z1)], L, W, 0.92],
      [[at(r1, -h, z0), at(r0, -h, z0), at(r0, h, z0), at(r1, h, z0)], L, W, 0.86],
      [[at(r1, -h, z1), at(r1, -h, z0), at(r1, h, z0), at(r1, h, z1)], D, W, 1],
      [[at(r0, -h, z0), at(r0, -h, z1), at(r0, h, z1), at(r0, h, z0)], D, W, 0.7],
      [[at(r0, h, z1), at(r1, h, z1), at(r1, h, z0), at(r0, h, z0)], L, D, 0.96],
      [[at(r0, -h, z0), at(r1, -h, z0), at(r1, -h, z1), at(r0, -h, z1)], L, D, 0.76],
    ]) {
      // long pieces repeat the texture every block
      const n = Math.max(1, Math.ceil(lu));
      const [u0, v0, u1, v1] = tileUV(tiles[0]);
      for (let k = 0; k < n; k++) {
        const f0 = k / n;
        const f1 = (k + 1) / n;
        const mix = (a, c, f) => a.map((v, i) => v + (c[i] - v) * f);
        const base = pos.length / 3;
        const cs = [mix(q[0], q[1], f0), mix(q[0], q[1], f1), mix(q[3], q[2], f1), mix(q[3], q[2], f0)];
        const du = Math.min(1, lu / n);
        const dv = Math.min(1, lv);
        for (const c of cs) {
          pos.push(...c);
          col.push(b, b, b);
        }
        uv.push(u0, v0, u0 + (u1 - u0) * du, v0, u0 + (u1 - u0) * du, v0 + (v1 - v0) * dv, u0, v0 + (v1 - v0) * dv);
        idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
      }
    }
  }
  const g = new THREE.BufferGeometry();
  const n = pos.length / 3;
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setAttribute('sway', new THREE.Float32BufferAttribute(new Float32Array(n), 1));
  g.setAttribute('sky', new THREE.Float32BufferAttribute(new Float32Array(n).fill(0.9), 1));
  g.setIndex(idx);
  g.computeBoundingSphere();
  return g;
}

// ----- spray: little drops where water hits a wheel -----
const DROPS = 160;
const drops = [];

const dropMesh = new THREE.InstancedMesh(
  new THREE.BoxGeometry(1, 1, 1),
  new THREE.MeshBasicMaterial({ color: 0xcfe8ff, transparent: true, opacity: 0.8 }),
  DROPS,
);

dropMesh.count = 0;
dropMesh.frustumCulled = false;
scene.add(dropMesh);
const dropM = new THREE.Matrix4();

function spray(x, y, z, vx, vy, vz) {
  if (drops.length < DROPS)
    drops.push({ x, y, z, vx, vy, vz, t: 0.5 + Math.random() * 0.5, s: 0.04 + Math.random() * 0.06 });
}

function moveDrops(dt) {
  for (let i = drops.length - 1; i >= 0; i--) {
    const d = drops[i];
    d.t -= dt;
    if (d.t <= 0) {
      drops[i] = drops[drops.length - 1];
      drops.pop();
      continue;
    }
    d.vy -= 9 * dt;
    d.x += d.vx * dt;
    d.y += d.vy * dt;
    d.z += d.vz * dt;
  }
  drops.forEach((d, i) => {
    dropM.makeScale(d.s, d.s, d.s);
    dropM.setPosition(d.x, d.y, d.z);
    dropMesh.setMatrixAt(i, dropM);
  });
  dropMesh.count = drops.length;
  dropMesh.instanceMatrix.needsUpdate = true;
}

/** A moving group of blocks. pivot: the point (in its own block coordinates) it turns about and that `pos` places.
 *  solid: players stand on it and are carried up and down (it must not be turned). */
class Body {
  constructor(blocks, { pivot = [0, 0, 0], solid = false, pieces = null, axis = 'z' } = {}) {
    this.blocks = blocks;
    this.pivot = pivot;
    this.solid = solid;
    this.pos = new THREE.Vector3();
    this.prev = new THREE.Vector3();
    this.rot = [0, 0, 0];
    this.prevRot = [0, 0, 0];
    this.group = new THREE.Group();
    this.mesh = new THREE.Mesh(pieces ? turnedGeometry(pieces, axis) : bodyGeometry(blocks), solidMat);
    this.mesh.position.set(-pivot[0], -pivot[1], -pivot[2]);
    this.group.add(this.mesh);
    scene.add(this.group);
    this.boxes = [];
    if (solid) {
      const at = new Map(blocks.map(b => [`${b[0]},${b[1]},${b[2]}`, B[b[3]] ?? 0]));
      const get = (x, y, z) => at.get(`${x},${y},${z}`) ?? 0;
      for (const [x, y, z, name, meta] of blocks) {
        const id = B[name];
        if (!id || !BLOCKS[id].solid) continue;
        for (const b of SHAPE[id] ? shapeBoxes(id, meta, x, y, z, get) : [[0, 0, 0, 1, 1, 1]])
          this.boxes.push([
            x + b[0] - pivot[0],
            y + b[1] - pivot[1],
            z + b[2] - pivot[2],
            x + b[3] - pivot[0],
            y + b[4] - pivot[1],
            z + b[5] - pivot[2],
          ]);
      }
    }
    this.fresh = true;
    bodies.add(this);
  }
  /** Where it is from this tick on: [x, y, z] and turns about x, y and z in radians. Drawn smoothly in between. */
  place(pos, rot = [0, 0, 0]) {
    this.prev.copy(this.pos);
    this.prevRot = this.rot;
    this.pos.set(...pos);
    this.rot = [...rot];
    if (this.fresh) {
      this.prev.copy(this.pos);
      this.prevRot = this.rot;
      this.fresh = false;
    }
  }
  worldBoxes() {
    const p = this.pos;
    return this.boxes.map(b => [b[0] + p.x, b[1] + p.y, b[2] + p.z, b[3] + p.x, b[4] + p.y, b[5] + p.z]);
  }
  remove() {
    bodies.delete(this);
    scene.remove(this.group);
    this.mesh.geometry.dispose();
  }
}

/** Is an entity standing on one of these boxes (their tops, before they moved)? */
const standsOn = (e, boxes) =>
  boxes.some(
    b =>
      Math.abs(e.pos.y - b[4]) < 0.12 &&
      e.pos.x + e.hw > b[0] &&
      e.pos.x - e.hw < b[3] &&
      e.pos.z + e.hw > b[2] &&
      e.pos.z - e.hw < b[5],
  );

const guard = (fn, ...a) => {
  try {
    return fn(...a);
  } catch (e) {
    logError(`machine: ${e.message}`);
    return false;
  }
};

hooks.machinesTick = dt => {
  const before = [...bodies]
    .filter(b => b.solid && !b.fresh)
    .map(b => [b, b.pos.clone(), standsOn(player, b.worldBoxes()) && player.vel.y < 1]);
  for (const fn of ticks) guard(fn, dt);
  colliders.length = 0;
  for (const [b, from, on] of before) {
    if (!on || !bodies.has(b)) continue; // carried: moved with it before their own step
    const dx = b.pos.x - from.x;
    const dy = b.pos.y - from.y;
    const dz = b.pos.z - from.z;
    if (dy > 0) player.pos.y += dy;
    else if (dy < 0) moveAxis(player, 1, dy);
    if (dx) moveAxis(player, 0, dx);
    if (dz) moveAxis(player, 2, dz);
    player.fallPeak = null;
  }
  for (const b of bodies) if (b.solid) colliders.push(...b.worldBoxes());
};

hooks.machinesFrame = (alpha, dt) => {
  for (const b of bodies) {
    b.group.position.lerpVectors(b.prev, b.pos, alpha);
    b.group.rotation.set(...b.rot.map((r, i) => b.prevRot[i] + (r - b.prevRot[i]) * alpha));
  }
  for (const fn of frames) guard(fn, dt);
  moveDrops(dt);
};

const any = (fns, eye, dir, max) => fns.some(fn => guard(fn, [eye.x, eye.y, eye.z], [dir.x, dir.y, dir.z], max));
hooks.useMachine = (eye, dir, max) => any(useFns, eye, dir, max);
hooks.hitMachine = (eye, dir, max) => any(hitFns, eye, dir, max);
hooks.ride = (dt, input) => rideFns.some(fn => guard(fn, dt, input));

export function clearBodies() {
  drops.length = 0;
  dropMesh.count = 0;
  for (const b of [...bodies]) b.remove();
  ticks.length = frames.length = colliders.length = 0;
  useFns.length = hitFns.length = rideFns.length = 0;
  G.burden = 1;
  hooks.bigFish = null;
}

hooks.worldCleared = clearBodies;

/** What a mod's client.js gets as api.machines. */
export const machineAPI = _mod => ({
  body: (blocks, opts) => new Body(blocks, opts),
  /** A round thing made of straight pieces, turning about its middle: see turnedGeometry above. */
  turned: (pieces, axis) => new Body([], { pieces, axis }),
  /** A drop of water, thrown from (x, y, z). */
  spray,
  onTick: fn => {
    ticks.push(fn);
  },
  onFrame: fn => {
    frames.push(fn);
  },
  /** Right-click: fn(eye, direction, distance to the block behind) returns true if it hit a machine. */
  onUse: fn => {
    useFns.push(fn);
  },
  /** A left-click: the same. */
  onHit: fn => {
    hitFns.push(fn);
  },
  /** While someone sits in a machine: fn(dt, input) moves them and returns true (their own walking is off). */
  onRide: fn => {
    rideFns.push(fn);
  },
  /** A big fish bites: fn(op, at) with 'bite', then 'reel' for each right-click, and 'lost' if they let go. fishOff() ends it. */
  onBigFish: fn => {
    hooks.bigFish = (op, at) => guard(fn, op, at);
  },
  fishOff: () => hooks.fishOff?.(),
  /** Move a box-shaped thing ({ pos, vel, hw, h }) through the world by d along an axis (0 x, 1 y, 2 z); true if it hit something. */
  moveAxis,
  vec: (x, y, z) => new THREE.Vector3(x, y, z),
  player,
  block: (x, y, z) => BLOCKS[getBlock(Math.floor(x), Math.floor(y), Math.floor(z))]?.name ?? 'air',
  /** Whether one can walk through the block there. */
  clear: (x, y, z) => !SOLID[getBlock(Math.floor(x), Math.floor(y), Math.floor(z))],
  /** The other players here: [{ id, name, pos }]. */
  others: () => [...net.others.values()].map(o => ({ id: o.info.id, name: o.info.name, pos: o.group.position })),
  /** Who's sitting down: player id -> how far their seat is under where their feet would be. They're drawn like that. */
  seated: who => {
    for (const o of net.others.values()) o.sit = who.get(o.info.id);
  },
  /** How fast this player walks while they carry something, 1 for as usual. */
  burden: k => {
    G.burden = k;
  },
  /** This player's id, as the server knows it (player.id in mod.py). */
  me: () => net.id,
  get mode() {
    return G.mode;
  },
});
