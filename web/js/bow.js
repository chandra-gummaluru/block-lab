// The bow: hold the right button to draw it, let go to shoot. An arrow flies in the browser of whoever shot it, which
// decides what it hits; the others only see it go by.
import * as THREE from 'three';
import { G } from './state.js';
import { SOLID, blockAtPos, hooks } from './engine.js';
import { scene } from './render.js';
import { animals, attackAnimal, rayBox } from './animals.js';
import { send } from './net.js';
import { toast } from './ui.js';

const FULL = 0.9; // seconds to draw it all the way
const FALL = 14;
const arrows = [];
const geo = new THREE.BoxGeometry(0.035, 0.035, 0.7);
const tip = new THREE.BoxGeometry(0.06, 0.06, 0.1);
const fletch = new THREE.BoxGeometry(0.13, 0.02, 0.14);
const mats = [0x8a6440, 0xc8ced6, 0xe8e4da].map(color => new THREE.MeshLambertMaterial({ color }));
let drawn = 0;

function fly(from, vel, mine) {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(geo, mats[0]));
  const head = new THREE.Mesh(tip, mats[1]);
  head.position.z = 0.36;
  const tail = new THREE.Mesh(fletch, mats[2]);
  tail.position.z = -0.3;
  g.add(head, tail);
  scene.add(g);
  arrows.push({ g, pos: from.clone(), vel: vel.clone(), t: 0, mine });
}

/** Another player's. */
export const arrowCame = m => fly(new THREE.Vector3(...m.from), new THREE.Vector3(...m.vel), false);

/** How far it's drawn, 0 to 1: the hand shows it. */
export const pull = () => Math.min(1, drawn / FULL);

const supply = () => G.inv.findIndex(s => s?.item === 'arrow');

/** 20 times a second, with a bow in the hand. Whether it was let go. */
export function bow(dt, held, eye, dir) {
  if (held) {
    if (!drawn && G.mode === 'survival' && supply() < 0) {
      if (drawn === 0) toast('You need arrows');
      return false;
    }
    if (!drawn) hooks.hear('creak');
    drawn += dt;
    return false;
  }
  const k = pull();
  drawn = 0;
  if (k < 0.25) return false;
  if (G.mode === 'survival') {
    const s = G.inv[supply()];
    if (!s) return false;
    if (--s.count <= 0) G.inv[G.inv.indexOf(s)] = null;
    G.invDirty = true;
  }
  const from = eye.clone().addScaledVector(dir, 0.5);
  const vel = dir.clone().multiplyScalar(10 + 24 * k);
  fly(from, vel, true);
  arrows.at(-1).power = k;
  if (G.online) send({ t: 'hunt', op: 'arrow', from: from.toArray(), vel: vel.toArray() });
  hooks.hear('flutter');
  return true;
}

export const slack = () => {
  drawn = 0;
};

export function updateArrows(dt) {
  for (let i = arrows.length - 1; i >= 0; i--) {
    const a = arrows[i];
    a.t += dt;
    a.vel.y -= FALL * dt;
    const step = a.vel.length() * dt;
    const dir = a.vel.clone().normalize();
    let done = a.t > 8;
    if (a.mine) {
      const hit = animals.map(o => [rayBox(a.pos, dir, o), o]).filter(([t]) => t < step);
      if (hit.length) {
        const [, o] = hit.sort((p, q) => p[0] - q[0])[0];
        attackAnimal(o, 2 + Math.round(6 * a.power));
        done = true;
      }
    }
    for (let d = 0; !done && d < step; d += 0.15) {
      if (SOLID[blockAtPos(a.pos.x + dir.x * 0.15, a.pos.y + dir.y * 0.15, a.pos.z + dir.z * 0.15)]) {
        done = true;
        hooks.hear('thud', a.pos);
        if (a.mine && G.mode === 'survival' && Math.random() < 0.8)
          hooks.spawnDrop?.('arrow', 1, a.pos.x, a.pos.y + 0.05, a.pos.z);
        break;
      }
      a.pos.addScaledVector(dir, 0.15);
    }
    a.g.position.copy(a.pos);
    a.g.lookAt(a.pos.x + dir.x, a.pos.y + dir.y, a.pos.z + dir.z);
    if (done) {
      scene.remove(a.g);
      arrows.splice(i, 1);
    }
  }
}
