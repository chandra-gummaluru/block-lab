// Geese on their way: south in the fall, and north again in early spring, high overhead, in any world with seasons. Every
// flock is a roll of the dice (when, where, which way, how many, how they fly), but the same dice for everyone in a
// world, so that they all see the same one: they're rolled with the world's own clock. They never land.
import { G } from './state.js';
import { change, season } from './seasons.js';
import * as THREE from 'three';
import { SEED, columnInfo, hash, settings, tickCount, topAt } from './engine.js';
import { camera, scene } from './render.js';
import { mergeParts, toonAll } from './animals.js';
import { weather } from './weather.js';
import { player } from './player.js';
import { honk } from './sounds.js';

const MOST = 24;
const EVERY = 90; // seconds: in each stretch this long there may be one
const CHANCE = 0.3; // about one in five minutes, by day
const FAR = 130; // blocks to each side of where they pass

const BODY = [
  [0.36, 0.3, 0.86, 0, 0, 0, 0x7a6a58],
  [0.3, 0.12, 0.7, 0, -0.14, 0.04, 0xd8d0c2],
  [0.24, 0.16, 0.24, 0, 0, 0.5, 0xe8e4da],
  [0.2, 0.06, 0.16, 0, 0.04, 0.66, 0x2a2622],
  [0.13, 0.13, 0.62, 0, 0.06, -0.7, 0x24211e],
  [0.17, 0.17, 0.24, 0, 0.08, -1.06, 0x24211e],
  [0.18, 0.08, 0.12, 0, 0.02, -1.04, 0xf0ece2],
  [0.09, 0.06, 0.14, 0, 0.05, -1.24, 0x15130f],
];
const WING = [
  [0.5, 0.06, 0.42, 0.25, 0, 0, 0x6a5b4b],
  [0.46, 0.05, 0.3, 0.7, 0, 0.05, 0x4e4338],
];

// (against the sky, so the haze over the land isn't on them)
const feathers = toonAll.clone();
feathers.fog = false;

const mirror = s => WING.map(([w, h, l, x, ...rest]) => [w, h, l, x * s, ...rest]);
const parts = [BODY, mirror(-1), mirror(1)].map(p => {
  const m = new THREE.InstancedMesh(mergeParts(p), feathers, MOST);
  m.frustumCulled = false;
  m.visible = false;
  scene.add(m);
  return m;
});

const bird = new THREE.Object3D();
const wing = new THREE.Object3D();
wing.position.y = 0.08;
bird.add(wing);

let flock = null;
let done = null; // the stretch of time whose turn is over
let callT = 0;

/** South (1) in the fall, north (-1) when spring comes, and 0 when none are on their way. */
const heading = () => (!season.on ? 0 : G.year > 0.52 && G.year < 0.78 ? 1 : G.year < 0.1 || G.year > 0.97 ? -1 : 0);

/** One on its way. seed: everything about it is worked out from this. */
export function sendGeese(way = heading() || 1, seed = Math.floor(Math.random() * 1e6)) {
  const roll = (k, a = 0, b = 1) => a + hash(seed, k, SEED & 0xffff, 5) * (b - a);
  const cell = v => Math.round(v / 96) * 96; // (so that people near each other agree on where)
  const n = 3 + Math.floor(roll(1) ** 2 * (MOST - 3));
  const yaw = (way > 0 ? Math.PI : 0) + roll(2, -0.8, 0.8);
  // both arms alike, one longer than the other, or all in one line
  const one = roll(3) < 0.25 ? 1 : roll(4, 0.3, 0.7);
  const arms = [0, 0];
  const birds = Array.from({ length: n }, (_, i) => {
    if (!i) return { side: 0, back: 0 };
    const arm = arms[0] <= one * i ? 0 : 1;
    const row = ++arms[arm];
    return {
      side: (arm ? 1 : -1) * row * roll(5, 1.2, 1.9) + roll(20 + i, -0.5, 0.5),
      back: row * roll(6, 1.1, 2) + roll(50 + i, -0.7, 0.7),
    };
  });
  // now and then one has fallen behind
  if (n > 5 && roll(7) < 0.35) birds[n - 1].back += roll(8, 4, 11);
  const off = roll(9, -65, 65);
  flock = {
    birds,
    yaw,
    age: 0,
    pace: roll(10, 7, 10.5),
    bend: roll(11, -14, 14),
    x: cell(player.pos.x) + Math.cos(yaw) * off,
    z: cell(player.pos.z) - Math.sin(yaw) * off,
    y: Math.max(topAt(Math.floor(player.pos.x), Math.floor(player.pos.z)), 60) + roll(12, 16, 44),
  };
  callT = roll(13, 1, 6);
}

export function updateGeese(dt) {
  const now = tickCount / 20;
  const turn = Math.floor(now / EVERY);
  const roll = k => hash(turn, k, SEED & 0xffff, 6);
  if (turn !== done && now % EVERY > roll(1) * (EVERY - 5)) {
    done = turn;
    const day = Math.sin(G.dayTime * Math.PI * 2) > 0.05;
    const { t } = columnInfo(Math.floor(player.pos.x), Math.floor(player.pos.z));
    // (not one that's already gone by when you come in)
    const late = (now % EVERY) - roll(1) * (EVERY - 5) > 3;
    if (!late && !flock && day && settings.animals && heading() && change(t) > 0.4 && !weather.storminess)
      if (roll(2) < CHANCE) sendGeese(heading(), turn);
  }
  for (const m of parts) m.visible = !!flock;
  if (!flock) return;
  const f = flock;
  f.age += dt;
  const along = f.age * f.pace - FAR;
  if (along > FAR || G.state === 'title') {
    flock = null;
    return;
  }
  // a wide, slow bend, not a ruled line
  const yaw = f.yaw + (Math.cos((along / FAR) * 1.6) - 0.5) * 0.012 * f.bend;
  const [sin, cos] = [Math.sin(yaw), Math.cos(yaw)];
  const drift = Math.sin((along / FAR) * 1.6) * f.bend;
  const at = [
    f.x - Math.sin(f.yaw) * along + Math.cos(f.yaw) * drift,
    f.z - Math.cos(f.yaw) * along - Math.sin(f.yaw) * drift,
  ];
  f.birds.forEach((b, i) => {
    // each keeps its place, more or less
    const side = b.side + Math.sin(f.age * 0.31 + i * 2.3) * 0.45;
    const back = b.back + Math.sin(f.age * 0.23 + i * 1.7) * 0.7;
    // they beat their wings in their own time, and glide now and then
    const glide = Math.sin(f.age * 0.45 + i * 4.1) > 0.86 ? 0.15 : 1;
    const beat = Math.sin(f.age * (6.6 + (i % 5) * 0.28) + i * 1.9) * glide;
    bird.position.set(
      at[0] + cos * side + sin * back,
      f.y + Math.sin(f.age * 0.27 + i * 1.3) * 0.6 - beat * 0.07,
      at[1] - sin * side + cos * back,
    );
    bird.rotation.set(0, yaw, 0);
    wing.rotation.z = 0;
    bird.updateMatrixWorld();
    parts[0].setMatrixAt(i, bird.matrixWorld);
    for (const [k, s] of [
      [1, -1],
      [2, 1],
    ]) {
      wing.rotation.z = s * (0.12 + beat * 0.6);
      wing.updateMatrixWorld();
      parts[k].setMatrixAt(i, wing.matrixWorld);
    }
  });
  for (const m of parts) {
    m.count = f.birds.length;
    m.instanceMatrix.needsUpdate = true;
  }
  callT -= dt;
  if (callT <= 0) {
    callT = Math.random() < 0.7 ? 0.25 + Math.random() * 1.2 : 3 + Math.random() * 5;
    parts[0].getMatrixAt(Math.floor(Math.random() * f.birds.length), bird.matrixWorld);
    const at = new THREE.Vector3().setFromMatrixPosition(bird.matrixWorld);
    honk(at, at.distanceTo(camera.position));
  }
}

/** Where the first of them is, if there are any. */
export function where() {
  if (!flock) return null;
  parts[0].getMatrixAt(0, bird.matrixWorld);
  return new THREE.Vector3().setFromMatrixPosition(bird.matrixWorld).toArray();
}
