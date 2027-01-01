// Conduits and cover plates in your hand: they go into the block you click, instead of beside it. Pliers take them
// out again. While you hold any of them, the wires inside the blocks near you show through.
import * as THREE from 'three';

import {
  BLOCKS,
  DIRS6,
  ITEMS,
  conduits,
  cell,
  fitted,
  getBlock,
  getMeta,
  hooks,
  isLocked,
  locks,
  mountOf,
  mountTurn,
  setConduit,
  takesConduit,
} from './engine.js';

import { G } from './state.js';
import { player } from './player.js';
import { scene } from './render.js';
import { send } from './net.js';
import { addItem } from './inventory.js';

const NEAR = 9;
const sideOf = n => DIRS6.findIndex(d => d.every((v, i) => v === n[i]));

/** The block and the side of it you're pointing at: through a wire or a part that's fixed to it, too. */
function spot() {
  const t = G.target;
  if (!t) return null;
  if (takesConduit(t.id)) return { at: [t.x, t.y, t.z], side: sideOf(t.normal) };
  const def = BLOCKS[t.id];
  if (!def.mount) return null;
  const d = mountTurn(mountOf(def, getMeta(t.x, t.y, t.z)), [0, -1, 0]);
  const at = [t.x + d[0], t.y + d[1], t.z + d[2]];
  return takesConduit(getBlock(...at)) ? { at, side: sideOf(d) ^ 1 } : null;
}

const turn = () => {
  const fx = -Math.sin(player.yaw);
  const fz = -Math.cos(player.yaw);
  return Math.abs(fx) > Math.abs(fz) ? (fx > 0 ? 1 : 3) : fz > 0 ? 2 : 0;
};

/** Do it here straight away, tell the server, and settle what you're holding: a new conduit or plate is used up, and one that's gone comes back. */
function fit(at, side, op) {
  const c = conduits.get(cell(...at));
  const v = fitted(c, side, op, turn());
  const count = x => [!!(x?.o ?? x?.[0]), Object.keys(x?.p ?? x?.[1] ?? {}).length];
  const [c0, p0] = count(c);
  const [c1, p1] = count(v);
  setConduit(at, v);
  send({ t: 'fit', at, side, op, turn: turn() });
  if (G.mode !== 'survival') return;
  for (const [name, had, has] of [
    ['circuits:conduit', +c0, +c1],
    ['circuits:cover_plate', p0, p1],
  ]) {
    if (has > had) {
      const s = G.inv[G.selected];
      if (s?.item === name && !--s.count) G.inv[G.selected] = null;
      G.invDirty = true;
    } else if (has < had) hooks.dropAtFeet(name, addItem(name, had - has));
  }
}

/** Right-click with something in hand. Returns true if that was a conduit, a plate, or an empty hand on a plate. */
export function useFitting(held, off) {
  const kind = ITEMS[held?.item]?.fitting;
  const s = kind || !held ? spot() : null;
  const plate = s && conduits.get(cell(...s.at))?.p[s.side];
  if (!kind && !plate) return false;
  if (!s) {
    hooks.toast(G.target ? 'That goes in a whole, solid block' : 'Point at a block');
    return true;
  }
  if (off()) return true;
  if (isLocked(...s.at) && !(G.online && !G.rules && G.place?.group)) {
    if (!kind) return false;
    hooks.toast("This is part of the world. It can't be changed");
    return true;
  }
  if (kind === 'conduit') {
    fit(s.at, s.side, 'open');
    hooks.did?.('place');
    return true;
  }
  if (kind && !plate) {
    fit(s.at, s.side, 'plate');
    hooks.did?.('place');
  }
  hooks.editPlate(s.at, s.side);
  return true;
}

/** Left-click on a block with one of these in it. Returns true if it has one: the block itself stays until that's out. */
export function breakFitting(tool, clicked, off) {
  const t = G.target;
  if (!t || !conduits.has(cell(t.x, t.y, t.z))) return false;
  if (!clicked) return true;
  if (tool !== 'pliers')
    hooks.toast(
      conduits.get(cell(t.x, t.y, t.z)).o
        ? "There's a wire in this block. Take it out with pliers first"
        : 'Take the plate off with pliers first',
    );
  else if (!off()) fit([t.x, t.y, t.z], sideOf(t.normal), 'out');
  return true;
}

// ----- the wires inside -----
const ray = new THREE.InstancedMesh(
  new THREE.BoxGeometry(1, 1, 1),
  new THREE.MeshBasicMaterial({ depthTest: false, transparent: true, opacity: 0.75 }),
  900,
);

ray.frustumCulled = false;
ray.renderOrder = 5;
ray.count = 0;
const M = new THREE.Matrix4();
const OFF = new THREE.Color('#e08a4a');
const ON = new THREE.Color('#ffc070');
const VOLT = new THREE.Color('#f2e23c');

// ----- with a padlock in your hand, everything that's locked -----
const LOOK = 20;
const DEEP = 7; // and the ones behind something, as a small dot
const MOST = 4000;
const look = (size, o) => {
  const m = new THREE.InstancedMesh(
    new THREE.BoxGeometry(size, size, size),
    new THREE.MeshBasicMaterial({ color: '#ffc53d', transparent: true, depthWrite: false, ...o }),
    MOST,
  );
  m.frustumCulled = false;
  m.renderOrder = 5;
  return m;
};
const tint = look(1.01, { opacity: 0.38 });
const dots = look(0.16, { opacity: 0.85, depthTest: false });

function showLocks() {
  const n = [0, 0];
  if (G.state === 'playing' && G.inv[G.selected]?.item === 'padlock')
    for (const k of locks.keys()) {
      const [x, y, z] = k.split(',').map(Number);
      const p = player.pos;
      const far = Math.max(Math.abs(x - p.x), Math.abs(y - p.y), Math.abs(z - p.z));
      if (far > LOOK || !isLocked(x, y, z)) continue;
      M.makeTranslation(x + 0.5, y + 0.5, z + 0.5);
      if (n[0] < MOST) tint.setMatrixAt(n[0]++, M);
      if (far < DEEP && n[1] < MOST) dots.setMatrixAt(n[1]++, M);
    }
  [tint, dots].forEach((m, i) => {
    if (n[i] && !m.parent) scene.add(m);
    if (!n[i] && m.parent) scene.remove(m);
    m.count = n[i];
    m.instanceMatrix.needsUpdate = true;
  });
}

export function showInside() {
  const held = ITEMS[G.inv[G.selected]?.item];
  showLocks();
  const on = G.state === 'playing' && conduits.size && (held?.fitting || held?.tool?.type === 'pliers');
  let n = 0;
  if (on)
    for (const c of conduits.values()) {
      if (
        Math.abs(c.x + 0.5 - player.pos.x) > NEAR ||
        Math.abs(c.y - player.pos.y - 1) > NEAR ||
        Math.abs(c.z + 0.5 - player.pos.z) > NEAR
      )
        continue;
      for (let f = 0; f < 6 && n < 900; f++)
        if ((c.o >> f) & 1) {
          const d = DIRS6[f];
          const s = d.map(v => (v ? 0.5 : 0.1));
          M.makeScale(...s);
          M.setPosition(c.x + 0.5 + d[0] * 0.25, c.y + 0.5 + d[1] * 0.25, c.z + 0.5 + d[2] * 0.25);
          ray.setMatrixAt(n, M);
          ray.setColorAt(n++, c.w ? VOLT : c.lit ? ON : OFF);
        }
    }
  if (n && !ray.parent) scene.add(ray);
  if (!n && ray.parent) scene.remove(ray);
  ray.count = n;
  ray.instanceMatrix.needsUpdate = true;
  if (ray.instanceColor) ray.instanceColor.needsUpdate = true;
}
