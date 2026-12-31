// The animals that the server moves (blocklab/wildlife.py), the same ones for everybody in the world. It says where
// each one is going, a stretch at a time, and here it's worked out where along it they are. Bees, butterflies,
// songbirds, ducks and bats have their looks in this file; the bigger ones are drawn and hit like those of a world you play
// alone (animals.js).
import { G } from './state.js';
import './effects.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { hooks, settings } from './engine.js';
import { scene } from './render.js';
import { animals, bite, heartBurst, mergeParts, removeAnimal, setGrowth, spawnAnimal, toonAll } from './animals.js';
import { player } from './player.js';
import { consumeSelected } from './inventory.js';
import { spawnDrop } from './interaction.js';
import { toast } from './ui.js';
import { clearPets } from './pets.js';

// [width, height, length, x, y, z, colour], facing -z; wing: one of the two, from its hinge outward
const LOOKS = {
  bee: [
    {
      body: [
        [0.13, 0.12, 0.2, 0, 0, 0, 0xf2b52c],
        [0.135, 0.125, 0.04, 0, 0, -0.02, 0x2a211a],
        [0.135, 0.125, 0.04, 0, 0, 0.06, 0x2a211a],
        [0.1, 0.1, 0.05, 0, 0, -0.12, 0x2a211a],
        [0.03, 0.03, 0.04, 0, 0, 0.12, 0x2a211a],
      ],
      wing: [[0.13, 0.01, 0.08, 0.065, 0, 0, 0xe8f2f8]],
      hinge: [0.04, 0.07, 0],
    },
  ],
  butterfly: [0xf08a2c, 0x5a8ee0, 0xf4ecd0, 0xe8c83a].map(c => ({
    body: [[0.025, 0.03, 0.16, 0, 0, 0, 0x2a211a]],
    wing: [
      [0.14, 0.008, 0.13, 0.07, 0, -0.04, c],
      [0.1, 0.008, 0.09, 0.05, 0, 0.06, c],
      [0.03, 0.01, 0.05, 0.13, 0, -0.07, 0x2a211a],
    ],
    hinge: [0.01, 0.01, 0],
  })),
  bird: [
    [0x5a7fb8, 0xe8a070],
    [0x7a5a40, 0xd8c0a0],
    [0xb8433a, 0xb8433a],
    [0x4a4a50, 0xe8e8e8],
  ].map(([a, b]) => ({
    body: [
      [0.16, 0.15, 0.26, 0, 0.13, 0, a],
      [0.12, 0.09, 0.16, 0, 0.09, -0.05, b],
      [0.13, 0.13, 0.13, 0, 0.25, -0.13, a],
      [0.04, 0.035, 0.07, 0, 0.24, -0.22, 0xe0a030],
      [0.14, 0.02, 0.02, 0, 0.28, -0.18, 0x15130f],
      [0.09, 0.03, 0.17, 0, 0.16, 0.2, a],
      [0.02, 0.07, 0.02, -0.04, 0.03, 0, 0x8a6a3a],
      [0.02, 0.07, 0.02, 0.04, 0.03, 0, 0x8a6a3a],
    ],
    wing: [[0.2, 0.025, 0.16, 0.1, 0, 0, a]],
    hinge: [0.08, 0.18, 0],
  })),
  crow: [0x1c1d22, 0x23242b].map(c => ({
    body: [
      [0.2, 0.19, 0.36, 0, 0.17, 0, c],
      [0.16, 0.16, 0.17, 0, 0.32, -0.19, c],
      [0.05, 0.05, 0.14, 0, 0.3, -0.32, 0x3a3b42],
      [0.17, 0.025, 0.025, 0, 0.35, -0.24, 0xc8c8d0],
      [0.13, 0.03, 0.22, 0, 0.2, 0.27, c],
      [0.025, 0.09, 0.025, -0.05, 0.04, 0, 0x2a2b30],
      [0.025, 0.09, 0.025, 0.05, 0.04, 0, 0x2a2b30],
    ],
    wing: [[0.34, 0.025, 0.22, 0.17, 0, 0, c]],
    hinge: [0.1, 0.24, 0],
  })),
  bat: [0x3b2f2a, 0x4a3a30].map(c => ({
    body: [
      [0.11, 0.11, 0.2, 0, 0.1, 0, c],
      [0.12, 0.11, 0.1, 0, 0.13, -0.13, c],
      [0.035, 0.08, 0.02, -0.04, 0.21, -0.12, 0x6a5148],
      [0.035, 0.08, 0.02, 0.04, 0.21, -0.12, 0x6a5148],
      [0.08, 0.015, 0.01, 0, 0.15, -0.183, 0x0c0a09],
    ],
    wing: [
      [0.16, 0.015, 0.17, 0.08, 0, 0, 0x2a211e],
      [0.14, 0.015, 0.12, 0.23, 0, -0.02, 0x2a211e],
      [0.3, 0.02, 0.02, 0.15, 0.005, -0.085, c],
    ],
    hinge: [0.05, 0.12, 0],
  })),
  duck: [
    {
      body: [
        [0.34, 0.2, 0.5, 0, 0.06, 0, 0x8a7a68],
        [0.3, 0.06, 0.34, 0, 0.18, 0.02, 0x6e5f50],
        [0.12, 0.22, 0.12, 0, 0.24, -0.24, 0x1f6b48],
        [0.17, 0.16, 0.2, 0, 0.38, -0.28, 0x1f6b48],
        [0.13, 0.03, 0.13, 0, 0.15, -0.24, 0xf2f2ee],
        [0.1, 0.05, 0.13, 0, 0.34, -0.44, 0xe6a92e],
        [0.18, 0.04, 0.02, 0, 0.42, -0.33, 0x12100c],
        [0.14, 0.1, 0.12, 0, 0.16, 0.28, 0xe8e4da],
      ],
      wing: [[0.03, 0.14, 0.3, 0.015, -0.05, 0.02, 0x9a8a76]],
      hinge: [0.17, 0.14, 0],
    },
    {
      body: [
        [0.34, 0.2, 0.5, 0, 0.06, 0, 0x9a7a54],
        [0.3, 0.06, 0.34, 0, 0.18, 0.02, 0x7a5e40],
        [0.12, 0.22, 0.12, 0, 0.24, -0.24, 0x8a6c4a],
        [0.17, 0.16, 0.2, 0, 0.38, -0.28, 0x8a6c4a],
        [0.1, 0.05, 0.13, 0, 0.34, -0.44, 0xc88a2e],
        [0.18, 0.04, 0.02, 0, 0.42, -0.33, 0x12100c],
        [0.14, 0.1, 0.12, 0, 0.16, 0.28, 0x8a6c4a],
      ],
      wing: [[0.03, 0.14, 0.3, 0.015, -0.05, 0.02, 0x7a5e40]],
      hinge: [0.17, 0.14, 0],
    },
  ],
};

const geos = {};
export const wild = new Map(); // id -> what the server says about it, and what's drawn

function build(kind, seed) {
  const i = seed % LOOKS[kind].length;
  const L = LOOKS[kind][i];
  const g = new THREE.Group();
  const geo = (k, parts) => (geos[`${kind}${i}${k}`] ??= mergeParts(parts));
  g.add(new THREE.Mesh(geo('body', L.body), toonAll));
  const wings = [1, -1].map(s => {
    const w = new THREE.Mesh(
      geo(
        'wing' + s,
        L.wing.map(([a, b, c, x, y, z, k]) => [a, b, c, x * s, y, z, k]),
      ),
      toonAll,
    );
    w.position.set(L.hinge[0] * s, L.hinge[1], L.hinge[2]);
    w.side = s;
    g.add(w);
    return w;
  });
  scene.add(g);
  return { g, wings };
}

/** Where it is now, and which way it's going: the same sum as in wildlife.py. */
function place(c) {
  const p = c.path;
  const n = p.length;
  const t = c.t;
  if (n === 1) {
    c.x = p[0][0];
    c.y = p[0][1];
    c.z = p[0][2];
    c.going = false;
    return;
  }
  c.going = true;
  if (c.mode === 'fly') {
    const k = Math.min(1, t / Math.max(0.01, c.long));
    const e = k * k * (3 - 2 * k);
    const [a, b] = p;
    c.x = a[0] + (b[0] - a[0]) * e;
    c.y = a[1] + (b[1] - a[1]) * e + Math.sin(k * Math.PI) * c.rise;
    c.z = a[2] + (b[2] - a[2]) * e;
    c.want = Math.atan2(a[0] - b[0], a[2] - b[2]);
    c.going = k < 1;
    return;
  }
  let d = t * c.pace;
  for (let i = 1; i < n; i++) {
    const a = p[i - 1];
    const b = p[i];
    const len =
      c.mode === 'flit' ? Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) : Math.hypot(b[0] - a[0], b[2] - a[2]);
    if (d <= len || i === n - 1) {
      const k = Math.min(1, len ? d / len : 1);
      const h = c.mode === 'walk' ? Math.max(0, Math.min(1, (k - (b[1] > a[1] ? 0.1 : 0.5)) / 0.4)) : k;
      c.x = a[0] + (b[0] - a[0]) * k;
      c.y = a[1] + (b[1] - a[1]) * h;
      c.z = a[2] + (b[2] - a[2]) * k;
      c.want = Math.atan2(a[0] - b[0], a[2] - b[2]);
      if (d > len) c.going = false;
      return;
    }
    d -= len;
  }
}

const turn = (from, to, most) => {
  const d = Math.atan2(Math.sin(to - from), Math.cos(to - from));
  return from + Math.sign(d) * Math.min(Math.abs(d), most);
};

function drop(c) {
  if (c.a) {
    if (animals.includes(c.a)) removeAnimal(c.a);
  } else if (c.g) scene.remove(c.g);
  wild.delete(c.id);
}

export function clearWild() {
  for (const c of [...wild.values()]) drop(c);
  clearPets();
}

export function wildMessage(m) {
  for (const id of m.gone || []) {
    const c = wild.get(id);
    if (c) drop(c);
  }
  for (const [id, kind, seed, mode, pace, t, long, yaw, rise, grown, flat] of m.list || []) {
    let c = wild.get(id);
    const old = c && { x: c.x, y: c.y, z: c.z };
    if (!c) {
      c = { id, kind, seed, yaw, age: seed % 97, off: [0, 0, 0] };
      const [x, y, z] = flat;
      if (LOOKS[kind]) Object.assign(c, build(kind, seed));
      else {
        c.a = spawnAnimal(kind, x, y, z, '', { seed });
        if (!c.a) continue;
        c.a.wild = c;
        c.a.yaw = c.a.prevYaw = yaw;
      }
      wild.set(id, c);
    }
    const path = [];
    for (let i = 0; i < flat.length; i += 3) path.push(flat.slice(i, i + 3));
    Object.assign(c, { mode, pace, t, long, rise, path, grown, want: yaw });
    place(c);
    // what's left of where we thought it was fades out
    if (old) {
      c.off = [old.x + c.off[0] - c.x, old.y + c.off[1] - c.y, old.z + c.off[2] - c.z];
      if (Math.hypot(...c.off) > 4) c.off = [0, 0, 0];
    }
    if ((c.a && grown < 1 !== !!c.a.baby) || c.a?.baby) {
      c.a.baby = grown < 1;
      c.a.growth = grown;
      setGrowth(c.a);
    }
  }
  const one = id => wild.get(id)?.a;
  if (m.hurt && one(m.hurt)) one(m.hurt).hurtT = 0.3;
  if (m.love && one(m.love)) one(m.love).love = 30;
  if (m.born && one(m.born)) heartBurst(one(m.born).pos, 6);
  if (m.drops && G.mode === 'survival')
    for (const [item, n] of m.drops) if (n) spawnDrop(item, n, m.at[0], m.at[1] + 0.6, m.at[2]);
  if (m.bite && one(m.bite) && G.state !== 'dead' && G.state !== 'down') bite(one(m.bite), player);
  if (m.fed && one(m.fed)) {
    if (!m.ok) toast(`This ${one(m.fed).sp.name.toLowerCase()} isn't ready to breed again yet`);
    else if (G.mode === 'survival') consumeSelected();
  }
}

/** The bigger ones move with the other animals, 20 times a second (updateAnimals). */
export function stepWild(a, dt) {
  const c = a.wild;
  if (hooks.ridden?.(a, c)) return;
  c.t += dt;
  place(c);
  fade(c, dt);
  a.pos.set(c.x + c.off[0], c.y + c.off[1], c.z + c.off[2]);
  a.yaw = turn(a.yaw, c.want, 6 * dt);
  a.moving = c.going;
  a.vel.set(c.going ? c.pace : 0, 0, 0);
  a.love = (a.love || 0) - dt;
  a.hurtT -= dt;
  if (a.sp.hop && c.going) a.pos.y += Math.abs(Math.sin(c.t * 9)) * a.h * 0.45;
}

const fade = (c, dt) => {
  const k = Math.max(0, 1 - dt * 5);
  for (let i = 0; i < 3; i++) c.off[i] *= k;
};

export function updateCritters(dt) {
  if (!settings.animals || G.state === 'title') {
    if (wild.size && !settings.animals) clearWild();
    return;
  }
  for (const c of wild.values()) {
    if (c.a) continue;
    c.t += dt;
    c.age += dt;
    place(c);
    fade(c, dt);
    const far = Math.hypot(c.x - player.pos.x, c.z - player.pos.z);
    c.g.visible = far < 56;
    if (!c.g.visible) continue;
    let y = c.y;
    let x = c.x;
    let z = c.z;
    let flap = null;
    const s = c.age;
    c.yaw = turn(c.yaw, c.want, 7 * dt);
    if (c.kind === 'bee') {
      flap = Math.sin(s * 90) * 0.7;
      x += Math.sin(s * 5) * 0.12;
      y += Math.sin(s * 7.3) * 0.08;
      z += Math.cos(s * 4.1) * 0.12;
    } else if (c.kind === 'butterfly') {
      flap = c.going ? Math.sin(s * 16) * 1.1 + 0.2 : Math.sin(s * 2.5) * 0.5 + 0.8;
      if (c.going) {
        x += Math.sin(s * 3.1) * 0.25;
        y += Math.abs(Math.sin(s * 4.7)) * 0.3;
        z += Math.cos(s * 2.6) * 0.25;
      }
    } else if (c.kind === 'bird' || c.kind === 'crow') {
      if (c.going) flap = Math.sin(s * (c.kind === 'crow' ? 11 : 22)) * 0.9;
      else {
        const h = s % 2.9;
        if (h < 0.22) y += Math.sin((h / 0.22) * Math.PI) * 0.12;
      }
    } else if (c.kind === 'bat') {
      // hangs by its feet with its wings round it, and flies in jerks
      if (c.going) {
        flap = Math.sin(s * 34) * 1.05;
        y += Math.sin(s * 9.1) * 0.12;
        x += Math.sin(s * 6.3) * 0.1;
      }
      c.g.rotation.x = c.going ? 0 : Math.PI;
    } else y += Math.sin(s * 1.8) * 0.025;
    c.g.position.set(x + c.off[0], y + c.off[1], z + c.off[2]);
    c.g.rotation.y = c.yaw;
    c.g.scale.setScalar(0.45 + 0.55 * (c.grown ?? 1));
    for (const w of c.wings)
      w.rotation.z = c.kind === 'duck' ? 0 : flap === null ? -w.side * (c.kind === 'bat' ? 1.5 : 1.35) : w.side * flap;
  }
}
