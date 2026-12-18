// An entity has pos (feet, centre), vel, hw (half width), h (height).
import './weather.js';   // load order: the module before this one runs first
import { SOLID, getBlock } from './engine.js';
export function moveAxis(e, axis, d) {
  if (!d) return false;
  const p = e.pos, hw = e.hw, H = e.h;
  p.setComponent(axis, p.getComponent(axis) + d);
  const x0 = Math.floor(p.x - hw), x1 = Math.floor(p.x + hw - 1e-7);
  const y0 = Math.floor(p.y), y1 = Math.floor(p.y + H - 1e-7);
  const z0 = Math.floor(p.z - hw), z1 = Math.floor(p.z + hw - 1e-7);
  for (let y = y0; y <= y1; y++) for (let z = z0; z <= z1; z++) for (let x = x0; x <= x1; x++) {
    if (!SOLID[getBlock(x, y, z)]) continue;
    if (axis === 0) p.x = d > 0 ? x - hw - 1e-6 : x + 1 + hw + 1e-6;
    else if (axis === 1) p.y = d > 0 ? y - H - 1e-6 : y + 1;
    else p.z = d > 0 ? z - hw - 1e-6 : z + 1 + hw + 1e-6;
    return true;
  }
  return false;
}
export function moveEntity(e, dt) {
  const dx = e.vel.x * dt, dy = e.vel.y * dt, dz = e.vel.z * dt;
  const steps = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy), Math.abs(dz)) / 0.4));
  e.onGround = false; let hitY = false, hitX = false, hitZ = false;
  for (let i = 0; i < steps; i++) {
    if (moveAxis(e, 1, dy / steps)) { hitY = true; if (dy < 0) e.onGround = true; }
    if (moveAxis(e, 0, dx / steps)) hitX = true;
    if (moveAxis(e, 2, dz / steps)) hitZ = true;
  }
  if (hitY) e.vel.y = 0; if (hitX) e.vel.x = 0; if (hitZ) e.vel.z = 0;
  e.hitWall = hitX || hitZ;
}

