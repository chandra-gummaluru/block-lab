// Geese on their way: south in the fall, and north again in early spring, in a V high overhead. When a flock comes is
// worked out from the time of year, so everyone in a world sees the same one. They never land.
import { G } from './state.js';
import { change, season } from './seasons.js';
import * as THREE from 'three';
import { columnInfo, hash, settings, topAt } from './engine.js';
import { camera, scene } from './render.js';
import { mergeParts, toonAll } from './animals.js';
import { weather } from './weather.js';
import { player } from './player.js';
import { honk } from './sounds.js';

const MOST = 13;
const EVERY = 75; // seconds from one flock's turn to the next
const FAR = 120; // blocks to each side of where they pass
const PACE = 9;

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
let turn = null;
let callT = 0;

/** Seconds, the same in everybody's browser. */
const time = () =>
  (settings.season ?? 'cycle') === 'cycle'
    ? G.year * 4 * (settings.seasonDays || 6) * 600
    : settings.daylight
      ? G.dayTime * 600
      : performance.now() / 1000;

/** South (1) in the fall, north (-1) when spring comes, and 0 when none are on their way. */
const heading = () => (!season.on ? 0 : G.year > 0.52 && G.year < 0.78 ? 1 : G.year < 0.1 || G.year > 0.97 ? -1 : 0);

export function sendGeese(way = heading() || 1, n = 9, seed = 0) {
  const cell = v => Math.round(v / 64) * 64;
  flock = {
    way,
    n,
    age: 0,
    x: cell(player.pos.x) + (hash(seed, 1, 0, 5) - 0.5) * 40,
    z: cell(player.pos.z),
    slant: (hash(seed, 2, 0, 5) - 0.5) * 0.7,
    y: Math.max(topAt(Math.floor(player.pos.x), Math.floor(player.pos.z)), 60) + 20 + hash(seed, 3, 0, 5) * 12,
  };
  callT = 2;
}

export function updateGeese(dt) {
  const now = Math.floor(time() / EVERY);
  if (now !== turn) {
    const first = turn === null;
    turn = now;
    const day = Math.sin(G.dayTime * Math.PI * 2) > 0.05;
    const { t } = columnInfo(Math.floor(player.pos.x), Math.floor(player.pos.z));
    if (!first && !flock && day && settings.animals && heading() && change(t) > 0.4 && !weather.storminess)
      if (hash(now, 0, 7, 5) < 0.55) sendGeese(heading(), 7 + Math.floor(hash(now, 4, 0, 5) * 7), now);
  }
  for (const m of parts) m.visible = !!flock;
  if (!flock) return;
  const f = flock;
  f.age += dt;
  const along = f.age * PACE - FAR;
  if (along > FAR || G.state === 'title') {
    flock = null;
    return;
  }
  const yaw = Math.atan2(-f.slant * f.way, -f.way);
  const [sin, cos] = [Math.sin(yaw), Math.cos(yaw)];
  for (let i = 0; i < f.n; i++) {
    // the leader, then one behind another down the two arms
    const row = Math.ceil(i / 2);
    const side = (i % 2 ? 1 : -1) * row * 1.7 + Math.sin(f.age * 0.5 + i * 2.3) * 0.25;
    const back = row * 1.6 + Math.sin(f.age * 0.37 + i * 1.7) * 0.4;
    const beat = Math.sin(f.age * 7.5 - row * 0.8 + i * 0.4);
    bird.position.set(
      f.x + f.slant * f.way * along + cos * side + sin * back,
      f.y + Math.sin(f.age * 0.4 + i) * 0.35 - beat * 0.07,
      f.z + f.way * along - sin * side + cos * back,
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
  }
  for (const m of parts) {
    m.count = f.n;
    m.instanceMatrix.needsUpdate = true;
  }
  callT -= dt;
  if (callT <= 0) {
    callT = 0.35 + Math.random() * 1.6;
    parts[0].getMatrixAt(Math.floor(Math.random() * f.n), bird.matrixWorld);
    const at = new THREE.Vector3().setFromMatrixPosition(bird.matrixWorld);
    honk(at, at.distanceTo(camera.position));
  }
}
