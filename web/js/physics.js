// An entity has pos (feet, centre), vel, hw (half width), h (height).
import './weather.js'; // load order: the module before this one runs first
import { MODEL, SHAPE, SITS, SOLID, getBlock, getMeta, shapeBoxes, sunk } from './engine.js';
/** Solid boxes that aren't blocks: moving machines (bodies.js). Each is [x0, y0, z0, x1, y1, z1] in the world. */
export const colliders = [];

export function moveAxis(e, axis, d) {
  if (!d) return false;
  const p = e.pos;
  const hw = e.hw;
  const H = e.h;
  p.setComponent(axis, p.getComponent(axis) + d);
  const x0 = Math.floor(p.x - hw);
  const x1 = Math.floor(p.x + hw - 1e-7);
  const y0 = Math.floor(p.y);
  const y1 = Math.floor(p.y + H - 1e-7);
  const z0 = Math.floor(p.z - hw);
  const z1 = Math.floor(p.z + hw - 1e-7);
  // every box the entity now overlaps pushes it back; the one that pushes furthest wins (with slabs and stairs the
  // first box found isn't always the right one: settling onto a slab must stop on the slab, not the ground under it)
  const ex0 = p.x - hw;
  const ex1 = p.x + hw;
  const ey0 = p.y;
  const ey1 = p.y + H;
  const ez0 = p.z - hw;
  const ez1 = p.z + hw;
  const E = 1e-6;
  let hit = false;
  let best = d > 0 ? Infinity : -Infinity;
  const take = v => {
    hit = true;
    best = d > 0 ? Math.min(best, v) : Math.max(best, v);
  };
  const box = (bx0, by0, bz0, bx1, by1, bz1) => {
    if (ex1 <= bx0 + E || ex0 >= bx1 - E || ey1 <= by0 + E || ey0 >= by1 - E || ez1 <= bz0 + E || ez0 >= bz1 - E)
      return;
    if (axis === 0) take(d > 0 ? bx0 - hw - 1e-6 : bx1 + hw + 1e-6);
    else if (axis === 1) take(d > 0 ? by0 - H - 1e-6 : by1);
    else take(d > 0 ? bz0 - hw - 1e-6 : bz1 + hw + 1e-6);
  };
  for (let y = y0; y <= y1 + 1; y++)
    for (let z = z0; z <= z1; z++)
      for (let x = x0; x <= x1; x++) {
        const id = getBlock(x, y, z);
        if (!SOLID[id] || (MODEL[id]?.door && getMeta(x, y, z) & 4)) continue; // an open door is out of your way
        // on a half slab: it reaches down into the block below
        const s = SITS[id] ? sunk(x, y, z) : 0;
        if (y > y1 && !s) continue;
        if (s) {
          for (const b of SHAPE[id] ? shapeBoxes(id, getMeta(x, y, z), x, y, z) : [[0, 0, 0, 1, 1, 1]])
            box(x + b[0], y - s + b[1], z + b[2], x + b[3], y - s + b[4], z + b[5]);
        } else if (SHAPE[id]) {
          for (const b of shapeBoxes(id, getMeta(x, y, z), x, y, z))
            box(x + b[0], y + b[1], z + b[2], x + b[3], y + b[4], z + b[5]);
        } else box(x, y, z, x + 1, y + 1, z + 1);
      }
  for (const b of colliders) box(b[0], b[1], b[2], b[3], b[4], b[5]);
  if (hit) p.setComponent(axis, best);
  return hit;
}

/** Walking into something half a block high (a slab, a stair) steps up onto it instead of stopping. */
function stepUp(e, axis, d) {
  const save = e.pos.clone();
  // no headroom
  if (moveAxis(e, 1, 0.55)) {
    e.pos.copy(save);
    return false;
  }
  // still blocked: it's taller than a step
  if (moveAxis(e, axis, d)) {
    e.pos.copy(save);
    return false;
  }
  moveAxis(e, 1, -0.6); // settle onto the step
  return true;
}

/** Walking into the frame of an open door, a little to one side: along the wall and into the doorway, instead of stopping. */
function slipIn(e, axis, d) {
  const save = e.pos.clone();
  const other = 2 - axis;
  const ahead = Math.sign(d) * (e.hw + 0.1);
  for (const s of [0.15, -0.15, 0.3, -0.3, 0.45, -0.45]) {
    const q = [save.x, save.y, save.z];
    q[axis] += ahead;
    q[other] += s;
    const [x, y, z] = q.map(Math.floor);
    if (!MODEL[getBlock(x, y, z)]?.door || !(getMeta(x, y, z) & 4)) continue;
    const free = !moveAxis(e, other, s) && !moveAxis(e, axis, d);
    e.pos.copy(save);
    if (free) {
      moveAxis(e, other, Math.sign(s) * Math.min(Math.abs(s), Math.abs(d)));
      return true;
    }
  }
  return false;
}

export function moveEntity(e, dt) {
  const dx = e.vel.x * dt;
  const dy = e.vel.y * dt;
  const dz = e.vel.z * dt;
  const steps = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy), Math.abs(dz)) / 0.4));
  const canStep = e.stepUp && e.onGround; // on the ground last step: allowed to step up onto a slab or stair
  e.onGround = false;
  let hitY = false;
  let hitX = false;
  let hitZ = false;
  for (let i = 0; i < steps; i++) {
    if (moveAxis(e, 1, dy / steps)) {
      hitY = true;
      if (dy < 0) e.onGround = true;
    }
    if (moveAxis(e, 0, dx / steps) && !(canStep && (stepUp(e, 0, dx / steps) || slipIn(e, 0, dx / steps)))) hitX = true;
    if (moveAxis(e, 2, dz / steps) && !(canStep && (stepUp(e, 2, dz / steps) || slipIn(e, 2, dz / steps)))) hitZ = true;
  }
  if (hitY) e.vel.y = 0;
  if (hitX) e.vel.x = 0;
  if (hitZ) e.vel.z = 0;
  e.hitWall = hitX || hitZ;
}
