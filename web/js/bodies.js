// Moving machines: a group of blocks lifted out of the grid so it can turn or travel (a water wheel, a lift's platform, a
// cart). The server decides what moves and where; a mod's client.js makes a body for each one and sets where it is
// every tick. This file draws them, lets players stand on them and be carried, and handles seats.
import * as THREE from 'three';
import { G } from './state.js';
import { B, BLOCKS, CROSS, OPAQUE, SHAPE, getBlock, hooks, shapeBoxes } from './engine.js';
import { tileUV } from './textures.js';
import { CROSS_QUADS, CU, CV, FACES } from './meshing.js';
import { scene, solidMat } from './render.js';
import { colliders, moveAxis } from './physics.js';
import { player } from './player.js';
import { logError } from './scripting.js';
import { net } from './net.js';

const bodies = new Set();
const ticks = [], frames = [];             // mods' functions run every tick and every frame
let useFn = null, rideFn = null;

const TURN_FACES = [[0, 1, 2, 3, 4, 5], [5, 4, 2, 3, 0, 1], [1, 0, 2, 3, 5, 4], [4, 5, 2, 3, 1, 0]];   // as in meshing.js
const turnBox = (bx, f) => { let [x0, y0, z0, x1, y1, z1] = bx; for (let i = 0; i < f; i++) [x0, z0, x1, z1] = [16 - z1, x0, 16 - z0, x1]; return [x0, y0, z0, x1, y1, z1]; };

/** blocks: [[x, y, z, name, meta]], in the body's own block coordinates. One mesh, with the world's textures and light. */
function bodyGeometry(blocks) {
  const at = new Map(); for (const b of blocks) at.set(`${b[0]},${b[1]},${b[2]}`, b);
  const get = (x, y, z) => { const b = at.get(`${x},${y},${z}`); return b ? B[b[3]] ?? 0 : 0; };
  const o = { pos: [], uv: [], col: [], idx: [] };
  const vert = (x, y, z, u, v, c) => { o.pos.push(x, y, z); o.uv.push(u, v); o.col.push(c[0], c[1], c[2]); };
  // one face of a box inside the block at (x, y, z), showing the matching part of its tile (or, with fit, all of it)
  const face = (x, y, z, bx, f, tile, fit, turn = 0) => {
    const F = FACES[f], [u0, v0, u1, v1] = tileUV(tile), lo = bx, hi = [bx[3], bx[4], bx[5]];
    const ua = F.u[0] ? 0 : F.u[1] ? 1 : 2, va = F.v[0] ? 0 : F.v[1] ? 1 : 2, us = F.u[ua], vs = F.v[va], base = o.pos.length / 3;
    for (let i = 0; i < 4; i++) {
      const c = [0, 0, 0];
      for (let k = 0; k < 3; k++) c[k] = F.o[k] + F.u[k] * CU[i] + F.v[k] * CV[i] ? hi[k] : lo[k];
      let fu = us > 0 ? c[ua] : 1 - c[ua], fv = vs > 0 ? c[va] : 1 - c[va];
      if (fit) { fu = CU[i]; fv = CV[i]; }
      for (let r = 0; r < turn; r++) [fu, fv] = [1 - fv, fu];
      vert(x + c[0], y + c[1], z + c[2], u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv, F.c);
    }
    o.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
  };
  for (const [x, y, z, name, meta] of blocks) {
    const id = B[name]; if (!id) continue;
    const def = BLOCKS[id];
    if (CROSS[id]) {
      const [u0, v0, u1, v1] = tileUV(def.tiles[0]);
      for (const [a, b] of CROSS_QUADS) {
        const base = o.pos.length / 3, c = [0.9, 0.9, 0.9];
        vert(x + a[0], y, z + a[1], u0, v0, c); vert(x + b[0], y, z + b[1], u1, v0, c); vert(x + b[0], y + 1, z + b[1], u1, v1, c); vert(x + a[0], y + 1, z + a[1], u0, v1, c);
        o.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
      }
    } else if (def.form === 'parts') {
      const f = def.facing ? meta & 3 : 0;
      def.parts.forEach((p, i) => { const bx = turnBox(p.box, f).map(v => v / 16), t = TURN_FACES[f].map(k => def.ptiles[i][k]); for (let k = 0; k < 6; k++) face(x, y, z, bx, k, t[k], !!p.fit, k === 2 ? f : 0); });
    } else if (def.form) {      // plates, wires and pipes ride along as low boxes
      const h = def.form === 'plate' ? (def.height || 3) / 16 : 1 / 16, m = meta & 3, t = def.rtiles ? def.rtiles[m] : def.tiles;
      for (let k = 0; k < 6; k++) face(x, y, z, [0, 0, 0, 1, h, 1], k, t[k], false, def.rtiles && k === 2 ? m : 0);
    } else {
      const boxes = SHAPE[id] ? shapeBoxes(id, meta, x, y, z, get) : [[0, 0, 0, 1, 1, 1]], t = def.rtiles ? def.rtiles[meta & 3] : def.tiles;
      for (const bx of boxes) for (let f = 0; f < 6; f++) {
        const n = FACES[f].n, ax = n[0] ? 0 : n[1] ? 1 : 2, edge = n[ax] > 0 ? bx[ax + 3] === 1 : bx[ax] === 0;
        if (edge && OPAQUE[get(x + n[0], y + n[1], z + n[2])]) continue;
        face(x, y, z, bx, f, t[f], false, def.rtiles && f === 2 ? meta & 3 : 0);
      }
    }
  }
  const g = new THREE.BufferGeometry(), n = o.pos.length / 3;
  g.setAttribute('position', new THREE.Float32BufferAttribute(o.pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(o.uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(o.col, 3));
  g.setAttribute('sway', new THREE.Float32BufferAttribute(new Float32Array(n), 1));
  g.setAttribute('sky', new THREE.Float32BufferAttribute(new Float32Array(n).fill(1), 1));
  g.setIndex(o.idx); g.computeBoundingSphere();
  return g;
}

/** A moving group of blocks. pivot: the point (in its own block coordinates) it turns about and that `pos` places.
 *  solid: players stand on it and are carried up and down (it must not be turned). */
class Body {
  constructor(blocks, { pivot = [0, 0, 0], solid = false } = {}) {
    this.blocks = blocks; this.pivot = pivot; this.solid = solid;
    this.pos = new THREE.Vector3(); this.prev = new THREE.Vector3();
    this.rot = [0, 0, 0]; this.prevRot = [0, 0, 0];
    this.group = new THREE.Group();
    this.mesh = new THREE.Mesh(bodyGeometry(blocks), solidMat);
    this.mesh.position.set(-pivot[0], -pivot[1], -pivot[2]);
    this.group.add(this.mesh); scene.add(this.group);
    this.boxes = [];
    if (solid) {
      const at = new Map(blocks.map(b => [`${b[0]},${b[1]},${b[2]}`, B[b[3]] ?? 0])), get = (x, y, z) => at.get(`${x},${y},${z}`) ?? 0;
      for (const [x, y, z, name, meta] of blocks) {
        const id = B[name]; if (!id || !BLOCKS[id].solid) continue;
        for (const b of SHAPE[id] ? shapeBoxes(id, meta, x, y, z, get) : [[0, 0, 0, 1, 1, 1]])
          this.boxes.push([x + b[0] - pivot[0], y + b[1] - pivot[1], z + b[2] - pivot[2], x + b[3] - pivot[0], y + b[4] - pivot[1], z + b[5] - pivot[2]]);
      }
    }
    this.fresh = true; bodies.add(this);
  }
  /** Where it is from this tick on: [x, y, z] and turns about x, y and z in radians. Drawn smoothly in between. */
  place(pos, rot = [0, 0, 0]) {
    this.prev.copy(this.pos); this.prevRot = this.rot;
    this.pos.set(...pos); this.rot = [...rot];
    if (this.fresh) { this.prev.copy(this.pos); this.prevRot = this.rot; this.fresh = false; }
  }
  worldBoxes() { const p = this.pos; return this.boxes.map(b => [b[0] + p.x, b[1] + p.y, b[2] + p.z, b[3] + p.x, b[4] + p.y, b[5] + p.z]); }
  remove() { bodies.delete(this); scene.remove(this.group); this.mesh.geometry.dispose(); }
}

/** Is an entity standing on one of these boxes (their tops, before they moved)? */
const standsOn = (e, boxes) => boxes.some(b => Math.abs(e.pos.y - b[4]) < 0.12 && e.pos.x + e.hw > b[0] && e.pos.x - e.hw < b[3] && e.pos.z + e.hw > b[2] && e.pos.z - e.hw < b[5]);

const guard = (fn, ...a) => { try { return fn(...a); } catch (e) { logError(`machine: ${e.message}`); return false; } };
hooks.machinesTick = dt => {
  const before = [...bodies].filter(b => b.solid && !b.fresh).map(b => [b, b.pos.clone(), standsOn(player, b.worldBoxes()) && player.vel.y < 1]);
  for (const fn of ticks) guard(fn, dt);
  colliders.length = 0;
  for (const [b, from, on] of before) {
    if (!on || !bodies.has(b)) continue;          // carried: moved with it before their own step
    const dx = b.pos.x - from.x, dy = b.pos.y - from.y, dz = b.pos.z - from.z;
    if (dy > 0) player.pos.y += dy; else if (dy < 0) moveAxis(player, 1, dy);
    if (dx) moveAxis(player, 0, dx); if (dz) moveAxis(player, 2, dz);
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
};
hooks.useMachine = (eye, dir, max) => useFn ? guard(useFn, [eye.x, eye.y, eye.z], [dir.x, dir.y, dir.z], max) : false;
hooks.ride = (dt, input) => rideFn ? guard(rideFn, dt, input) : false;

export function clearBodies() { for (const b of [...bodies]) b.remove(); ticks.length = frames.length = colliders.length = 0; useFn = rideFn = null; }

hooks.worldCleared = clearBodies;

/** What a mod's client.js gets as api.machines. */
export const machineAPI = _mod => ({
  body: (blocks, opts) => new Body(blocks, opts),
  onTick: fn => { ticks.push(fn); }, onFrame: fn => { frames.push(fn); },
  /** Right-click: fn(eye, direction, distance to the block behind) returns true if it hit a machine. */
  onUse: fn => { useFn = fn; },
  /** While someone sits in a machine: fn(dt, input) moves them and returns true (their own walking is off). */
  onRide: fn => { rideFn = fn; },
  /** Move a box-shaped thing ({ pos, vel, hw, h }) through the world by d along an axis (0 x, 1 y, 2 z); true if it hit something. */
  moveAxis, vec: (x, y, z) => new THREE.Vector3(x, y, z), player,
  block: (x, y, z) => BLOCKS[getBlock(Math.floor(x), Math.floor(y), Math.floor(z))]?.name ?? 'air',
  /** This player's id, as the server knows it (player.id in mod.py). */
  me: () => net.id,
  get mode() { return G.mode; },
});
