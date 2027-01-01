// The player: movement, swimming, flying and input.
import { G } from './state.js';
import './physics.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { B, BLOCKS, blockAtPos, getChunk, hooks, settings } from './engine.js';
import { moveEntity } from './physics.js';
import { hurt } from './survival.js';

export const EYE = 1.62;
/** How high your eyes are: more on a horse. */
export const eyeUp = () => EYE + (G.riding ? 1.12 : 0);

export const player = {
  stepUp: true,
  noise: 0,
  prev: new THREE.Vector3(),
  prevYaw: 0,
  pos: new THREE.Vector3(),
  vel: new THREE.Vector3(),
  hw: 0.3,
  h: 1.8,
  yaw: 0,
  pitch: 0,
  onGround: false,
  flying: false,
  health: 20,
  hunger: 20,
  thirst: 20,
  energy: 20,
  bodyTemp: 37,
  wet: 0,
  poison: 0,
  bleed: 0,
  burn: 0,
  speedMul: 1,
  air: 10,
  exhaustion: 0,
  fallPeak: null,
  hitWall: false,
  inWater: false,
  headInWater: false,
  sprinting: false,
  moving: false,
};

export const FRESH_STATS = { thirst: 20, energy: 20, bodyTemp: 37, wet: 0, poison: 0, bleed: 0, burn: 0, speedMul: 1 };
export const keys = new Set();
// Scripts can drive the player: game.control({ forward, back, left, right, jump, sprint, attack, use })

export function readInput() {
  if (G.control)
    return {
      f: !!G.control.forward,
      b: !!G.control.back,
      l: !!G.control.left,
      r: !!G.control.right,
      jump: !!G.control.jump,
      shift: !!(G.control.sprint || G.control.sneak),
    };
  if (G.state !== 'playing') return null;
  const on = (what, ...codes) => codes.some(c => keys.has(c)) && hooks.may(what);
  return {
    f: on('walk', 'KeyW'),
    b: on('walk', 'KeyS'),
    l: on('walk', 'KeyA'),
    r: on('walk', 'KeyD'),
    jump: on('jump', 'Space'),
    shift: on('run', 'ShiftLeft', 'ShiftRight'),
  };
}

const wet = (p, up) => blockAtPos(p.pos.x, p.pos.y + up, p.pos.z) === B.water;

/** Out of your depth, and not on the bottom. */
export const swims = p => wet(p, 0.4) && wet(p, 0.9) && !p.onGround;

// at the top of deep water you float with your head out of it: how fast you go up or down to get there
function afloat(p) {
  if (wet(p, 1.9) || !wet(p, -0.2)) return null;
  let top = Math.floor(p.pos.y + 0.4) + 1;
  while (wet(p, top + 0.5 - p.pos.y)) top++;
  return Math.max(-1.5, Math.min(3.5, (top - 1.35 - p.pos.y) * 5));
}

export function updatePlayer(dt, input) {
  const p = player;
  const here = getChunk(Math.floor(p.pos.x) >> 4, Math.floor(p.pos.z) >> 4);
  if (!here || !here.generated) return;
  const fx = -Math.sin(p.yaw);
  const fz = -Math.cos(p.yaw);
  const rx = Math.cos(p.yaw);
  const rz = -Math.sin(p.yaw);
  let mx = 0;
  let mz = 0;
  if (input) {
    if (input.f) {
      mx += fx;
      mz += fz;
    }
    if (input.b) {
      mx -= fx;
      mz -= fz;
    }
    if (input.r) {
      mx += rx;
      mz += rz;
    }
    if (input.l) {
      mx -= rx;
      mz -= rz;
    }
  }
  const len = Math.hypot(mx, mz);
  if (len) {
    mx /= len;
    mz /= len;
  }
  const jump = !!(input && input.jump);
  const shift = !!(input && input.shift);
  p.inWater = blockAtPos(p.pos.x, p.pos.y + 0.4, p.pos.z) === B.water;
  p.headInWater = blockAtPos(p.pos.x, p.pos.y + EYE, p.pos.z) === B.water;
  p.onLadder = !!(
    BLOCKS[blockAtPos(p.pos.x, p.pos.y + 0.2, p.pos.z)]?.climb ||
    BLOCKS[blockAtPos(p.pos.x, p.pos.y + 1.2, p.pos.z)]?.climb
  );
  p.moving = len > 0;
  p.sprinting =
    shift &&
    G.burden === 1 &&
    !p.flying &&
    p.moving &&
    (G.mode === 'creative' || ((!settings.hunger || p.hunger > 6) && (!settings.fatigue || p.energy > 4)));
  if (G.riding) p.sprinting = false;
  if (p.flying) {
    p.vel.set(mx * 11, (jump ? 8 : 0) - (shift ? 8 : 0), mz * 11);
  } else {
    let sp = (p.sprinting ? 5.6 : 4.3) * p.speedMul * G.burden;
    if (G.riding) {
      // a horse, at a gallop, and up a step by itself
      sp = 9.5;
      if (p.hitWall && p.onGround && p.moving) p.vel.y = 8.6;
    }
    if (p.inWater) sp *= 0.5;
    const k = Math.min(1, (p.onGround ? 18 : p.inWater ? 8 : 5) * dt);
    p.vel.x += (mx * sp - p.vel.x) * k;
    p.vel.z += (mz * sp - p.vel.z) * k;
    if (p.inWater) {
      p.vel.y -= 10 * dt;
      p.vel.y *= Math.max(0, 1 - 3 * dt);
      if (jump) p.vel.y = afloat(p) ?? Math.min(p.vel.y + 30 * dt, 3.5);
      if (jump && p.hitWall) p.vel.y = 6;
    } else {
      p.vel.y = Math.max(-50, p.vel.y - 28 * dt);
      if (jump && p.onGround) {
        p.vel.y = 8.6;
        p.exhaustion += p.sprinting ? 0.2 : 0.05;
      }
      if (p.onLadder) {
        // climb: up with jump or walking into it, hold on with sneak, otherwise slide down slowly
        p.vel.y = jump || (p.moving && p.hitWall) ? 3 : shift ? 0 : Math.max(p.vel.y, -2.5);
        p.fallPeak = null;
      }
    }
  }
  moveEntity(p, dt);
  hooks.keepIn?.(p);
  if (p.flying || p.inWater || G.mode === 'creative' || !settings.fallDamage) p.fallPeak = null;
  else if (!p.onGround) p.fallPeak = Math.max(p.fallPeak ?? p.pos.y, p.pos.y);
  else if (p.fallPeak !== null) {
    const d = p.fallPeak - p.pos.y;
    if (d > 3.5) hurt(Math.floor(d - 3), 'You fell too far.');
    p.fallPeak = null;
  }
  if (p.pos.y < -30) {
    p.pos.set(...G.spawn);
    p.vel.set(0, 0, 0);
  }
}
