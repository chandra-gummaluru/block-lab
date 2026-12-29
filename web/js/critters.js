// The animals that the server moves (blocklab/wildlife.py), the same ones for everybody in the world. It says where each one is going, a stretch at a time, and
// here it's worked out where along it they are. Bees, butterflies, songbirds and ducks have their looks in this file; the bigger ones are drawn and hit like
// those of a world you play alone (animals.js).
import { G } from './state.js';
import './effects.js';   // load order: the module before this one runs first
import * as THREE from 'three';
import { settings } from './engine.js';
import { scene } from './render.js';
import { animals, bite, heartBurst, mergeParts, removeAnimal, setGrowth, spawnAnimal, toonAll } from './animals.js';
import { player } from './player.js';
import { consumeSelected } from './inventory.js';
import { spawnDrop } from './interaction.js';
import { toast } from './ui.js';

// [width, height, length, x, y, z, colour], facing -z; wing: one of the two, from its hinge outward
const LOOKS = {
  bee: [{ body: [[.13, .12, .2, 0, 0, 0, 0xf2b52c], [.135, .125, .04, 0, 0, -.02, 0x2a211a], [.135, .125, .04, 0, 0, .06, 0x2a211a], [.1, .1, .05, 0, 0, -.12, 0x2a211a], [.03, .03, .04, 0, 0, .12, 0x2a211a]], wing: [[.13, .01, .08, .065, 0, 0, 0xe8f2f8]], hinge: [.04, .07, 0] }],
  butterfly: [0xf08a2c, 0x5a8ee0, 0xf4ecd0, 0xe8c83a].map(c => ({ body: [[.025, .03, .16, 0, 0, 0, 0x2a211a]], wing: [[.14, .008, .13, .07, 0, -.04, c], [.1, .008, .09, .05, 0, .06, c], [.03, .01, .05, .13, 0, -.07, 0x2a211a]], hinge: [.01, .01, 0] })),
  bird: [[0x5a7fb8, 0xe8a070], [0x7a5a40, 0xd8c0a0], [0xb8433a, 0xb8433a], [0x4a4a50, 0xe8e8e8]].map(([a, b]) => ({ body: [[.16, .15, .26, 0, .13, 0, a], [.12, .09, .16, 0, .09, -.05, b], [.13, .13, .13, 0, .25, -.13, a], [.04, .035, .07, 0, .24, -.22, 0xe0a030], [.14, .02, .02, 0, .28, -.18, 0x15130f], [.09, .03, .17, 0, .16, .2, a], [.02, .07, .02, -.04, .03, 0, 0x8a6a3a], [.02, .07, .02, .04, .03, 0, 0x8a6a3a]], wing: [[.2, .025, .16, .1, 0, 0, a]], hinge: [.08, .18, 0] })),
  duck: [{ body: [[.34, .2, .5, 0, .06, 0, 0x8a7a68], [.3, .06, .34, 0, .18, .02, 0x6e5f50], [.12, .22, .12, 0, .24, -.24, 0x1f6b48], [.17, .16, .2, 0, .38, -.28, 0x1f6b48], [.13, .03, .13, 0, .15, -.24, 0xf2f2ee], [.1, .05, .13, 0, .34, -.44, 0xe6a92e], [.18, .04, .02, 0, .42, -.33, 0x12100c], [.14, .1, .12, 0, .16, .28, 0xe8e4da]], wing: [[.03, .14, .3, .015, -.05, .02, 0x9a8a76]], hinge: [.17, .14, 0] },
         { body: [[.34, .2, .5, 0, .06, 0, 0x9a7a54], [.3, .06, .34, 0, .18, .02, 0x7a5e40], [.12, .22, .12, 0, .24, -.24, 0x8a6c4a], [.17, .16, .2, 0, .38, -.28, 0x8a6c4a], [.1, .05, .13, 0, .34, -.44, 0xc88a2e], [.18, .04, .02, 0, .42, -.33, 0x12100c], [.14, .1, .12, 0, .16, .28, 0x8a6c4a]], wing: [[.03, .14, .3, .015, -.05, .02, 0x7a5e40]], hinge: [.17, .14, 0] }] };
const geos = {};
export const wild = new Map();      // id -> what the server says about it, and what's drawn
function build(kind, seed) {
  const i = seed % LOOKS[kind].length, L = LOOKS[kind][i], g = new THREE.Group(), geo = (k, parts) => geos[`${kind}${i}${k}`] ??= mergeParts(parts);
  g.add(new THREE.Mesh(geo('body', L.body), toonAll)); const wings = [1, -1].map(s => { const w = new THREE.Mesh(geo('wing' + s, L.wing.map(([a, b, c, x, y, z, k]) => [a, b, c, x * s, y, z, k])), toonAll); w.position.set(L.hinge[0] * s, L.hinge[1], L.hinge[2]); w.side = s; g.add(w); return w; });
  scene.add(g); return { g, wings };
}

/** Where it is now, and which way it's going: the same sum as in wildlife.py. */
function place(c) {
  const p = c.path, n = p.length, t = c.t; if (n === 1) { c.x = p[0][0]; c.y = p[0][1]; c.z = p[0][2]; c.going = false; return; }
  c.going = true;
  if (c.mode === 'fly') {
    const k = Math.min(1, t / Math.max(.01, c.long)), e = k * k * (3 - 2 * k), [a, b] = p; c.x = a[0] + (b[0] - a[0]) * e; c.y = a[1] + (b[1] - a[1]) * e + Math.sin(k * Math.PI) * c.rise; c.z = a[2] + (b[2] - a[2]) * e;
    c.want = Math.atan2(a[0] - b[0], a[2] - b[2]); c.going = k < 1; return;
  }
  let d = t * c.pace;
  for (let i = 1; i < n; i++) {
    const a = p[i - 1], b = p[i], len = c.mode === 'flit' ? Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) : Math.hypot(b[0] - a[0], b[2] - a[2]);
    if (d <= len || i === n - 1) {
      const k = Math.min(1, len ? d / len : 1), h = c.mode === 'walk' ? Math.max(0, Math.min(1, (k - (b[1] > a[1] ? .1 : .5)) / .4)) : k; c.x = a[0] + (b[0] - a[0]) * k; c.y = a[1] + (b[1] - a[1]) * h; c.z = a[2] + (b[2] - a[2]) * k;
      c.want = Math.atan2(a[0] - b[0], a[2] - b[2]); if (d > len) c.going = false; return;
    }
    d -= len;
  }
}
const turn = (from, to, most) => { const d = Math.atan2(Math.sin(to - from), Math.cos(to - from)); return from + Math.sign(d) * Math.min(Math.abs(d), most); };

function drop(c) { if (c.a) { if (animals.includes(c.a)) removeAnimal(c.a); } else if (c.g) scene.remove(c.g); wild.delete(c.id); }
export function clearWild() { for (const c of [...wild.values()]) drop(c); }
export function wildMessage(m) {
  for (const id of m.gone || []) { const c = wild.get(id); if (c) drop(c); }
  for (const [id, kind, seed, mode, pace, t, long, yaw, rise, grown, flat] of m.list || []) {
    let c = wild.get(id); const old = c && { x: c.x, y: c.y, z: c.z };
    if (!c) {
      c = { id, kind, yaw, age: seed % 97, off: [0, 0, 0] };
      const [x, y, z] = flat; if (LOOKS[kind]) Object.assign(c, build(kind, seed)); else { c.a = spawnAnimal(kind, x, y, z, '', { seed }); if (!c.a) continue; c.a.wild = c; c.a.yaw = c.a.prevYaw = yaw; }
      wild.set(id, c);
    }
    const path = []; for (let i = 0; i < flat.length; i += 3) path.push(flat.slice(i, i + 3)); Object.assign(c, { mode, pace, t, long, rise, path, want: yaw }); place(c);
    if (old) { c.off = [old.x + c.off[0] - c.x, old.y + c.off[1] - c.y, old.z + c.off[2] - c.z]; if (Math.hypot(...c.off) > 4) c.off = [0, 0, 0]; }      // what's left of where we thought it was fades out
    if (c.a && (grown < 1) !== !!c.a.baby || c.a?.baby) { c.a.baby = grown < 1; c.a.growth = grown; setGrowth(c.a); }
  }
  const one = id => wild.get(id)?.a;
  if (m.hurt && one(m.hurt)) one(m.hurt).hurtT = .3;
  if (m.love && one(m.love)) one(m.love).love = 30;
  if (m.born && one(m.born)) heartBurst(one(m.born).pos, 6);
  if (m.drops && G.mode === 'survival') for (const [item, n] of m.drops) if (n) spawnDrop(item, n, m.at[0], m.at[1] + .6, m.at[2]);
  if (m.bite && one(m.bite) && G.state !== 'dead') bite(one(m.bite), player);
  if (m.fed && one(m.fed)) { if (!m.ok) toast(`This ${one(m.fed).sp.name.toLowerCase()} isn't ready to breed again yet`); else if (G.mode === 'survival') consumeSelected(); }
}
/** The bigger ones move with the other animals, 20 times a second (updateAnimals). */
export function stepWild(a, dt) {
  const c = a.wild; c.t += dt; place(c); fade(c, dt); a.pos.set(c.x + c.off[0], c.y + c.off[1], c.z + c.off[2]); a.yaw = turn(a.yaw, c.want, 6 * dt); a.moving = c.going; a.vel.set(c.going ? c.pace : 0, 0, 0); a.love = (a.love || 0) - dt; a.hurtT -= dt;
  if (a.sp.hop && c.going) a.pos.y += Math.abs(Math.sin(c.t * 9)) * a.h * .45;
}
const fade = (c, dt) => { const k = Math.max(0, 1 - dt * 5); for (let i = 0; i < 3; i++) c.off[i] *= k; };
export function updateCritters(dt) {
  if (!settings.animals || G.state === 'title') { if (wild.size && !settings.animals) clearWild(); return; }
  for (const c of wild.values()) {
    if (c.a) continue; c.t += dt; c.age += dt; place(c); fade(c, dt);
    const far = Math.hypot(c.x - player.pos.x, c.z - player.pos.z); c.g.visible = far < 56; if (!c.g.visible) continue;
    let y = c.y, x = c.x, z = c.z, flap = null; const s = c.age; c.yaw = turn(c.yaw, c.want, 7 * dt);
    if (c.kind === 'bee') { flap = Math.sin(s * 90) * .7; x += Math.sin(s * 5) * .12; y += Math.sin(s * 7.3) * .08; z += Math.cos(s * 4.1) * .12; }
    else if (c.kind === 'butterfly') { flap = c.going ? Math.sin(s * 16) * 1.1 + .2 : Math.sin(s * 2.5) * .5 + .8; if (c.going) { x += Math.sin(s * 3.1) * .25; y += Math.abs(Math.sin(s * 4.7)) * .3; z += Math.cos(s * 2.6) * .25; } }
    else if (c.kind === 'bird') { if (c.going) flap = Math.sin(s * 22) * .9; else { const h = s % 2.9; if (h < .22) y += Math.sin(h / .22 * Math.PI) * .12; } }
    else y += Math.sin(s * 1.8) * .025;
    c.g.position.set(x + c.off[0], y + c.off[1], z + c.off[2]); c.g.rotation.y = c.yaw;
    for (const w of c.wings) w.rotation.z = c.kind === 'duck' ? 0 : flap === null ? -w.side * 1.35 : w.side * flap;
  }
}
