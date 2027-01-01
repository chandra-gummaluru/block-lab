// Small things that move: flames, embers and smoke over fires, leaves coming off the trees, pollen by day and
// fireflies at night. They're all one set of points, drawn in one go and only near you, so a forest of them costs
// about as much as one animal.
import { G } from './state.js';
import { season, warmth } from './seasons.js';
import './weather.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { B, BLOCKS, LEAFY, biomeAtPos, getBlock, getMeta, topAt } from './engine.js';
import { camera, dayU, lights, morning, renderer, scene } from './render.js';
import { weather } from './weather.js';

const N = 900;
const SQUARE = 0;
const LEAF = 1;
const GLOW = 2;
const PUFF = 3;
// look: size (in blocks), turn, kind
const pos = new Float32Array(N * 3);
const col = new Float32Array(N * 4);
const look = new Float32Array(N * 3);
const P = Array.from({ length: N }, () => ({ life: 0 }));
const geo = new THREE.BufferGeometry();
const scaleU = { value: 500 };
geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
geo.setAttribute('aCol', new THREE.BufferAttribute(col, 4));
geo.setAttribute('aLook', new THREE.BufferAttribute(look, 3));

const mat = new THREE.ShaderMaterial({
  transparent: true,
  depthWrite: false,
  uniforms: { uScale: scaleU },
  vertexShader: `attribute vec4 aCol; attribute vec3 aLook; uniform float uScale; varying vec4 vCol; varying vec2 vLook;
    void main() { vec4 m = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * m; gl_PointSize = max(1.5, aLook.x * uScale / max(0.1, -m.z)); vCol = aCol; vLook = aLook.yz; }`,
  fragmentShader: `varying vec4 vCol; varying vec2 vLook;
    void main() {
      vec2 p = gl_PointCoord - 0.5; float a = vCol.a; vec3 c = vCol.rgb;
      if (vLook.y > 2.5) {      // a wisp of mist: a flat puff, thicker in the middle, in a few steps
        p = (floor(p * 14.0) + 0.5) / 14.0; float d = length(vec2(p.x, p.y * 2.3 + 0.25 * sin(p.x * 11.0 + vLook.x) * 0.3));
        a *= floor(smoothstep(0.5, 0.05, d) * 5.0 + 0.4) / 5.0; if (a <= 0.0) discard;
      } else if (vLook.y > 1.5) {      // a firefly: a bright speck in a round glow that fades out in a few steps
        p = (floor(p * 15.0) + 0.5) / 15.0; float d = length(p);
        float glow = floor(pow(smoothstep(0.5, 0.0, d), 2.0) * 6.0 + 0.5) / 6.0;
        c = mix(c, vec3(1.0, 1.0, 0.82), step(d, 0.09)); a *= d < 0.09 ? 1.0 : 0.5 * glow; if (a <= 0.004) discard;
      }
      else if (vLook.y > 0.5) {      // a leaf of a few pixels, turning over as it falls
        float s = sin(vLook.x), k = cos(vLook.x); p = mat2(k, -s, s, k) * p; p.y /= 0.35 + 0.65 * abs(cos(vLook.x * 1.7));
        p = (floor(p * 7.0) + 0.5) / 7.0; if (abs(p.y) > 0.34 - abs(p.x) * 0.55 || abs(p.x) > 0.5) discard; if (abs(p.y) < 0.08) c *= 0.8;
      }
      gl_FragColor = vec4(c, a);
      #include <colorspace_fragment>
    }`,
});

export const points = new THREE.Points(geo, mat);
points.frustumCulled = false;
points.renderOrder = 3;
scene.add(points);

const lin = h => {
  const c = new THREE.Color(h);
  return [c.r, c.g, c.b];
};

const FLAME = ['#fff3b0', '#ffd23f', '#ff9a24', '#f2621c', '#c23616'].map(lin);
const SMOKE = ['#5b5a60', '#77767c'].map(lin);
const STEAM = lin('#e8ecf0');
const MIST = lin('#e4eaee');
const POLLEN = lin('#fff6d0');
const FLY = lin('#d8ff6a');
const LEAVES = ['#5f8f3a', '#74a043', '#8fae45'].map(lin);
const TURNED = ['#c9a33a', '#d9b04a', '#d08a32', '#c4602c', '#a8382a', '#8a5a34'].map(lin);
const PETALS = ['#e8b8c4', '#f2d4da', '#dc9cae'].map(lin);
const rnd = (a, b) => a + Math.random() * (b - a);
let next = 0;
let live = 0;

/** One more of them: o has x, y, z, how fast (vx, vy, vz), life in seconds, size, and what it does every frame (step). */
function add(o) {
  for (let k = 0; k < 24; k++) {
    next = (next + 1) % N;
    if (P[next].life <= 0) break;
  }
  if (P[next].life > 0) return;
  P[next] = { turn: 0, kind: SQUARE, a: 1, c: POLLEN, vx: 0, vy: 0, vz: 0, age: 0, ...o, full: o.life };
}

/** A drop falling: h is how far, colour what it looks like, slow how much slower than water. */
export const drop = (x, y, z, h, colour, slow = 1) =>
  add({
    x,
    y,
    z,
    life: Math.sqrt((2 * h) / 18) * slow,
    size: 0.05,
    a: 0.9,
    c: lin(colour),
    step: (p, dt) => {
      p.vy -= (18 / slow ** 2) * dt;
    },
  });

const FOAM = ['#dfeef4', '#b9d6e4', '#ffffff'].map(lin);

/** A few drops thrown up where a hand goes into the water. */
export function ripple(x, y, z, n = 5) {
  for (let i = 0; i < n; i++)
    add({
      x: x + rnd(-0.1, 0.1),
      y,
      z: z + rnd(-0.1, 0.1),
      vx: rnd(-0.5, 0.5),
      vy: rnd(0.7, 1.5),
      vz: rnd(-0.5, 0.5),
      life: rnd(0.2, 0.32),
      size: rnd(0.035, 0.06),
      a: 0.8,
      c: FOAM[(Math.random() * 3) | 0],
      step: (p, dt) => {
        p.vy -= 9 * dt;
      },
    });
}

const wind = () => weather.wind * (0.25 + 0.5 * Math.max(weather.intensity, weather.gust));

function flame(x, y, z, wide, high) {
  add({
    x: x + rnd(-wide, wide),
    y,
    z: z + rnd(-wide, wide),
    vy: rnd(0.7, 1.25) * high,
    life: rnd(0.35, 0.75),
    size: 0.1 + wide * 0.45,
    step: (p, dt, t) => {
      p.x += (x - p.x) * dt * 2.2;
      p.z += (z - p.z) * dt * 2.2;
      p.now = p.size * (1.1 - t * 0.85);
      const f = Math.min(3.999, t * 4.6);
      const i = f | 0;
      p.c = FLAME[i];
      p.a = t > 0.85 ? (1 - t) / 0.15 : 0.95;
    },
  });
}

const smoke = (x, y, z, size, life, alpha, c) =>
  add({
    x: x + rnd(-0.1, 0.1),
    y,
    z: z + rnd(-0.1, 0.1),
    vy: rnd(0.5, 0.8),
    life: rnd(0.7, 1.1) * life,
    size,
    c: c || SMOKE[(Math.random() * 2) | 0],
    step: (p, dt, t) => {
      p.x += (wind() * 0.5 * t + Math.sin(p.age * 1.7 + p.full * 9) * 0.12) * dt;
      p.now = p.size * (1 + t * 2.4);
      p.a = alpha * Math.min(1, t * 6) * (1 - t);
    },
  });

const ember = (x, y, z) =>
  add({
    x: x + rnd(-0.15, 0.15),
    y,
    z: z + rnd(-0.15, 0.15),
    vx: rnd(-0.3, 0.3),
    vy: rnd(0.9, 1.9),
    vz: rnd(-0.3, 0.3),
    life: rnd(0.7, 1.7),
    size: rnd(0.025, 0.045),
    c: FLAME[2],
    step: (p, dt, t) => {
      p.vx += (rnd(-3, 3) + wind() * 0.6) * dt;
      p.vz += rnd(-3, 3) * dt;
      p.vy -= 0.5 * dt;
      p.a = 1 - t * t;
    },
  });

// Fires: what's burning nearby is looked up twice a second, from the list of lights
let fires = [];
let fireT = 0;

function findFires() {
  fires = [];
  const c = camera.position;
  for (const l of lights.values()) {
    const d = Math.hypot(l[0] - c.x, l[1] - c.y, l[2] - c.z);
    if (d > 70) continue;
    const x = Math.floor(l[0]);
    const y = Math.floor(l[1]);
    const z = Math.floor(l[2]);
    const n = BLOCKS[getBlock(x, y, z)]?.name || '';
    if (n === 'campfire') {
      if (d < 40)
        fires.push({
          kind: 'camp',
          x: l[0],
          y,
          z: l[2],
          due: {},
          big: [1, 0.5, 1.3, 1.6][(getMeta(x, y, z) >> 2) & 3],
        });
    } else if (n === 'torch') {
      if (d < 18) fires.push({ kind: 'torch', x: l[0], y: y + 0.72, z: l[2], due: {} });
    } else if (n === 'stove_on' && d < 14) fires.push({ kind: 'pan', x: l[0], y: y + 1.05, z: l[2], due: {} });
    else if (/(^|:)(furnace|oven)_on$/.test(n)) {
      let t = y + 1;
      while (t < y + 14 && getBlock(x, t, z)) t++;
      if (t > y + 2 && topAt(x, z) === t - 1) fires.push({ kind: 'chimney', x: l[0], y: t + 0.1, z: l[2], due: {} });
    }
  }
}

const every = (f, k, rate, dt, make) => {
  f.due[k] = (f.due[k] ?? Math.random()) + rate * dt;
  while (f.due[k] >= 1) {
    f.due[k]--;
    make();
  }
};

function burn(dt) {
  if ((fireT -= dt) <= 0) {
    fireT = 0.5;
    const old = fires;
    findFires();
    for (const f of fires) {
      const o = old.find(q => q.x === f.x && q.y === f.y && q.z === f.z);
      if (o) f.due = o.due;
    }
  }
  for (const f of fires) {
    if (f.kind === 'camp') {
      const b = f.big;
      every(f, 'f', 70 * b, dt, () =>
        flame(f.x, f.y + 0.24 + 0.4 * (b - 1) * (b > 1), f.z, 0.17 + 0.08 * b, 0.55 + 0.45 * b),
      );
      every(f, 'e', 3 * b * b, dt, () => ember(f.x, f.y + 0.3 + 0.2 * b, f.z));
      every(f, 's', 5, dt, () => smoke(f.x, f.y + 0.6 + 0.4 * b, f.z, 0.1 + 0.03 * b, 3.4, 0.34));
    } else if (f.kind === 'torch') {
      every(f, 'f', 16, dt, () => flame(f.x, f.y, f.z, 0.03, 0.45));
      every(f, 's', 0.8, dt, () => smoke(f.x, f.y + 0.3, f.z, 0.05, 1.4, 0.25));
    } else if (f.kind === 'pan')
      every(f, 's', 4, dt, () => smoke(f.x + rnd(-0.25, 0.25), f.y, f.z + rnd(-0.25, 0.25), 0.07, 1.3, 0.4, STEAM));
    else every(f, 's', 6, dt, () => smoke(f.x, f.y, f.z, 0.24, 5, 0.42));
  }
}

// Outdoors: leaves that let go of their tree, pollen in the light, fireflies after dark
const count = { leaf: 0, mote: 0, fly: 0, mist: 0 };
const outside = c => topAt(Math.floor(c.x), Math.floor(c.z)) < c.y + 14;

function leaf(c) {
  const x = Math.floor(c.x + rnd(-20, 20));
  const z = Math.floor(c.z + rnd(-20, 20));
  let y = Math.floor(c.y + rnd(-3, 16));
  const id = getBlock(x, y, z);
  if (!LEAFY[id]) return;
  // blossom in spring; in fall most of them, and in winter there are none left. A fir hardly drops any
  const falls = id === B.leaves;
  const [turned, petals] = falls ? [season.turned, season.blossom * 0.6] : [0, 0];
  if (Math.random() > (falls ? season.leaves * (0.35 + 0.65 * turned + petals) : 0.08)) return;
  while (LEAFY[getBlock(x, y - 1, z)] && y > 1) y--;
  if (getBlock(x, y - 1, z)) return;
  count.leaf++;
  const sway = rnd(0.5, 1.2);
  const ph = rnd(0, 6);
  const day = 0.35 + 0.65 * Math.min(1, dayU.value);
  const kinds = Math.random() < turned ? TURNED : Math.random() < petals ? PETALS : LEAVES;
  const c0 = kinds[(Math.random() * kinds.length) | 0];
  add({
    x: x + Math.random(),
    y: y - 0.05,
    z: z + Math.random(),
    vy: -rnd(0.55, 0.95),
    life: 16,
    size: rnd(0.13, 0.2),
    kind: LEAF,
    c: c0.map(v => v * day),
    end: () => count.leaf--,
    step: (p, dt) => {
      if (p.down) {
        p.down -= dt;
        p.a = Math.min(1, p.down);
        if (p.down <= 0) p.life = 0;
        return;
      }
      const s = p.age * 1.6 + ph;
      p.x += (Math.sin(s) * sway + wind()) * dt;
      p.z += Math.cos(s * 0.8) * sway * 0.7 * dt;
      p.turn += (1.2 + Math.sin(s) * 1.4) * dt;
      p.vy = -0.75 + Math.sin(s * 2) * 0.3;
      if (getBlock(Math.floor(p.x), Math.floor(p.y - 0.06), Math.floor(p.z))) {
        p.down = 3;
        p.vy = 0;
        p.y += 0.03;
      }
    },
  });
}

const above = (c, r) => {
  const x = c.x + rnd(-r, r);
  const z = c.z + rnd(-r, r);
  const t = topAt(Math.floor(x), Math.floor(z));
  return Math.abs(t - c.y) < 8 ? [x, t + 1, z] : null;
};

function mote(c) {
  const at = above(c, 12);
  if (!at) return;
  count.mote++;
  const ph = rnd(0, 6);
  add({
    x: at[0],
    y: at[1] + rnd(0.3, 3),
    z: at[2],
    life: rnd(4, 8),
    size: rnd(0.025, 0.045),
    c: POLLEN,
    end: () => count.mote--,
    step: (p, dt, t) => {
      p.x += (Math.sin(p.age * 0.7 + ph) * 0.2 + wind() * 0.5) * dt;
      p.y += Math.sin(p.age + ph) * 0.12 * dt;
      p.z += Math.cos(p.age * 0.6 + ph) * 0.2 * dt;
      p.a = 0.75 * Math.min(1, t * 5, (1 - t) * 5);
    },
  });
}

function firefly(c) {
  const at = above(c, 16);
  if (
    !at ||
    !/grass|leaves|water|fern|reed|cattail|flower|turf/.test(
      BLOCKS[getBlock(Math.floor(at[0]), at[1] - 1, Math.floor(at[2]))].name,
    )
  )
    return;
  count.fly++;
  const ph = rnd(0, 6);
  const y = at[1] + rnd(0.3, 1.8);
  add({
    x: at[0],
    y,
    z: at[2],
    life: rnd(7, 14),
    size: rnd(0.45, 0.6),
    kind: GLOW,
    c: FLY,
    end: () => count.fly--,
    step: (p, dt, t) => {
      p.x += Math.sin(p.age * 0.9 + ph) * 0.5 * dt;
      p.y = y + Math.sin(p.age * 0.7 + ph * 2) * 0.35;
      p.z += Math.cos(p.age * 0.7 + ph) * 0.5 * dt;
      p.a = Math.max(0, Math.sin(p.age * 1.9 + ph)) ** 2 * Math.min(1, t * 6, (1 - t) * 6);
    },
  });
}

/** A wisp of mist lying over the water in the early morning. */
function wisp(c) {
  const x = c.x + rnd(-34, 34);
  const z = c.z + rnd(-34, 34);
  const y = topAt(Math.floor(x), Math.floor(z));
  if (Math.abs(y - c.y) > 24 || getBlock(Math.floor(x), y, Math.floor(z)) !== B.water) return;
  count.mist++;
  const day = 0.25 + 0.75 * Math.min(1, dayU.value);
  add({
    x,
    y: y + rnd(1.0, 1.7),
    z,
    vx: rnd(-0.15, 0.15) + wind() * 0.2,
    vz: rnd(-0.15, 0.15),
    vy: 0.02,
    life: rnd(9, 16),
    size: rnd(3, 6.5),
    turn: rnd(0, 6),
    kind: PUFF,
    c: MIST.map(v => v * day),
    end: () => count.mist--,
    step: (p, dt, t) => {
      const far = Math.hypot(p.x - camera.position.x, p.z - camera.position.z);
      p.a = 0.24 * Math.min(1, t * 4, (1 - t) * 4) * Math.min(1, Math.max(0, far - 5) / 6);
    },
  });
}

/** They're out from late spring to the end of summer. */
const fireflies = () => (season.on ? Math.max(0, warmth()) : 1);

export function updateEffects(dt) {
  const c = camera.position;
  if (dt > 0) {
    burn(dt);
    if (G.state !== 'title' && outside(c)) {
      const wet = weather.intensity;
      const bio = biomeAtPos(c.x, c.z);
      const cold = bio.precip === 'snow' || season.snow > 0.2;
      const fall = season.on ? season.turned * season.leaves : 0;
      const gust = 1 + (2 * Math.abs(weather.wind)) / 6;
      for (let k = Math.min(90 + 90 * fall, 260 * dt * gust * (1 + 2 * weather.gust) * (1 + 2 * fall)); k > 0; k--)
        if (count.leaf < 70 + 130 * fall + 110 * weather.gust && Math.random() < k) leaf(c);
      const misty = morning() * (season.on ? 1 - 0.7 * season.snow : 1);
      for (let k = 60 * dt * misty; k > 0; k--) if (count.mist < 90 * misty && Math.random() < k) wisp(c);
      if (!cold && dayU.value > 0.6 && wet < 0.3 && count.mote < 26 && Math.random() < dt * 9) mote(c);
      if (
        !cold &&
        Math.sin(G.dayTime * Math.PI * 2) < 0.02 &&
        wet < 0.3 &&
        count.fly < 24 * fireflies() &&
        Math.random() < dt * 10
      )
        firefly(c);
    }
  }
  scaleU.value = renderer.domElement.height * 0.5 * camera.projectionMatrix.elements[5];
  live = 0;
  for (let i = 0; i < N; i++) {
    const p = P[i];
    if (p.life <= 0) {
      if (look[i * 3]) {
        look[i * 3] = 0;
        pos[i * 3 + 1] = -9999;
      }
      continue;
    }
    live++;
    p.life -= dt;
    p.age += dt;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
    p.z += p.vz * dt;
    p.step?.(p, dt, Math.min(1, 1 - p.life / p.full));
    if (Math.abs(p.x - c.x) > 80 || Math.abs(p.z - c.z) > 80) p.life = 0;
    if (p.life <= 0) {
      p.end?.();
      p.end = null;
    }
    pos[i * 3] = p.x;
    pos[i * 3 + 1] = p.y;
    pos[i * 3 + 2] = p.z;
    col[i * 4] = p.c[0];
    col[i * 4 + 1] = p.c[1];
    col[i * 4 + 2] = p.c[2];
    col[i * 4 + 3] = p.life > 0 ? p.a : 0;
    look[i * 3] = p.now ?? p.size;
    look[i * 3 + 1] = p.turn;
    look[i * 3 + 2] = p.kind;
  }
  points.visible = live > 0;
  if (live) for (const k of ['position', 'aCol', 'aLook']) geo.attributes[k].needsUpdate = true;
}

export const effects = {
  get live() {
    return live;
  },
  count,
  get fires() {
    return fires;
  },
};
