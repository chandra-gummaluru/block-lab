// What's left behind: footprints in snow, sand and mud, of people and animals alike, and the hole somebody makes in the
// thin ice at the edge of a lake. Prints fade in a few minutes, sooner when it snows. They're only in this browser.
import { change, season, seasonU } from './seasons.js';
import * as THREE from 'three';
import { BLOCKS, LEAFY, SOLID, columnInfo, getBlock, smooth, topAt } from './engine.js';
import { dayU, scene } from './render.js';
import { weather } from './weather.js';
import { animals } from './animals.js';
import { player } from './player.js';
import { net } from './net.js';
import { G } from './state.js';

const N = 480; // prints at once: a new one takes the place of the oldest
const LAST = 170; // seconds

// one of each, as wide as its row is long
const SHAPES = [
  ['.##.', '####', '####', '.##.', '.##.', '....', '.##.', '.##.'], // a boot
  ['.#.#', '....', '#..#', '....', '.##.', '####', '.##.', '....'], // a paw
  ['....', '#..#', '##.#', '##.#', '##.#', '##.#', '.#..', '....'], // a hoof
  ['.#..', '.#..', '#.#.', '.##.', '..#.', '..#.', '....', '....'], // a bird's foot
];
const HOOVES = /^(deer|caribou|moose|cow|sheep|goat|horse|bison|boar|zebra|giraffe|camel|llama)$/;
const CLAWS = /^(chicken|penguin|flamingo)$/;
const NONE = /^(fish|seal|turtle|snake|lizard|crab|frog)$/;
const SNOW = [0.3, 0.42, 0.62, 0.5];
const SAND = [0.32, 0.22, 0.1, 0.36];
const MUD = [0.08, 0.05, 0.03, 0.5];

const sheet = (() => {
  const c = document.createElement('canvas');
  c.width = 4 * SHAPES.length;
  c.height = 8;
  const g = c.getContext('2d');
  g.fillStyle = '#fff';
  SHAPES.forEach((rows, k) =>
    rows.forEach((r, y) => [...r].forEach((v, x) => v === '#' && g.fillRect(k * 4 + x, y, 1, 1))),
  );
  const t = new THREE.CanvasTexture(c);
  t.magFilter = t.minFilter = THREE.NearestFilter;
  t.generateMipmaps = false;
  return t;
})();

const pos = new Float32Array(N * 12);
const uv = new Float32Array(N * 8);
const tone = new Float32Array(N * 16);
const born = new Float32Array(N * 4).fill(-1e6);
const geo = new THREE.BufferGeometry();
for (const [name, a, size] of [
  ['position', pos, 3],
  ['uv', uv, 2],
  ['tone', tone, 4],
  ['born', born, 1],
])
  geo.setAttribute(name, new THREE.BufferAttribute(a, size));
geo.setIndex(Array.from({ length: N }, (_, i) => [0, 1, 2, 0, 2, 3].map(k => i * 4 + k)).flat());

const clock = { value: 0 };
const mat = new THREE.ShaderMaterial({
  transparent: true,
  depthWrite: false,
  polygonOffset: true,
  polygonOffsetFactor: -2,
  polygonOffsetUnits: -2,
  side: THREE.DoubleSide,
  uniforms: { map: { value: sheet }, now: clock, day: dayU },
  vertexShader: `attribute vec4 tone; attribute float born; uniform float now; varying vec2 vUv; varying vec4 vTone; varying float vFar;
    void main() { vec4 m = modelViewMatrix * vec4(position, 1.0); vUv = uv; vFar = -m.z;
      vTone = vec4(tone.rgb, tone.a * clamp((${LAST.toFixed(1)} - now + born) / 40.0, 0.0, 1.0)); gl_Position = projectionMatrix * m; }`,
  fragmentShader: `uniform sampler2D map; uniform float day; varying vec2 vUv; varying vec4 vTone; varying float vFar;
    void main() { float a = texture2D(map, vUv).a * vTone.a * (1.0 - smoothstep(22.0, 38.0, vFar)); if (a < 0.01) discard;
      gl_FragColor = vec4(vTone.rgb * day, a);
      #include <colorspace_fragment>
    }`,
});

const prints = new THREE.Mesh(geo, mat);
prints.frustumCulled = false;
prints.renderOrder = 1;
scene.add(prints);

const where = new Array(N).fill(null); // the ground each is on
let next = 0;
let check = 0;

/** What the ground is like to walk on where somebody's feet are: a tone for their prints, or null if they leave none. */
export function softGround(x, y, z) {
  const by = Math.floor(y - 0.05);
  if (Math.abs(y - by - 1) > 0.07) return null;
  const bx = Math.floor(x);
  const bz = Math.floor(z);
  const id = getBlock(bx, by, bz);
  const { name, form } = BLOCKS[id];
  if (!SOLID[id] || form) return null;
  if (/^snow/.test(name)) return SNOW;
  const { t } = columnInfo(bx, bz);
  if (season.on && season.snow * smooth(0.12, 0.9, change(t)) > 0.5) {
    // snow lies where nothing but branches is overhead
    let k = topAt(bx, bz);
    while (k > by && (LEAFY[getBlock(bx, k, bz)] || BLOCKS[getBlock(bx, k, bz)].cross)) k--;
    if (k <= by) return SNOW;
  }
  return /^(red_)?sand$/.test(name) ? SAND : name === 'mud' ? MUD : null;
}

function print(kind, x, y, z, yaw, long, wide, c) {
  const i = next;
  next = (next + 1) % N;
  const fx = (-Math.sin(yaw) * long) / 2;
  const fz = (-Math.cos(yaw) * long) / 2;
  const rx = (Math.cos(yaw) * wide) / 2;
  const rz = (-Math.sin(yaw) * wide) / 2;
  [
    [-1, -1],
    [1, -1],
    [1, 1],
    [-1, 1],
  ].forEach(([r, f], k) => {
    const v = i * 4 + k;
    pos.set([x + rx * r + fx * f, y + 0.012, z + rz * r + fz * f], v * 3);
    uv.set([(kind + (r > 0 ? 1 : 0)) / SHAPES.length, f > 0 ? 1 : 0], v * 2);
    tone.set(c, v * 4);
    born[v] = clock.value;
  });
  where[i] = [x, y, z];
  for (const k of ['position', 'uv', 'tone', 'born']) geo.attributes[k].needsUpdate = true;
}

const feet = new WeakMap(); // who -> where they last put a foot, and which

/** Somebody at p, facing yaw: one more print if they've gone far enough since the last. */
function walk(who, p, yaw, kind, stride, long, wide, apart) {
  let f = feet.get(who);
  if (!f) feet.set(who, (f = { x: p.x, z: p.z, side: 1 }));
  const d = Math.hypot(p.x - f.x, p.z - f.z);
  if (d < stride) return;
  // the way they went, not the way they look
  const way = d < 3 ? Math.atan2(f.x - p.x, f.z - p.z) : yaw;
  f.x = p.x;
  f.z = p.z;
  f.side = -f.side;
  if (d > 3) return;
  const x = p.x + Math.cos(way) * apart * f.side;
  const z = p.z - Math.sin(way) * apart * f.side;
  const c = softGround(x, p.y, z);
  if (c) print(kind, x, p.y, z, way, long, wide, c);
}

const person = (who, p, yaw) => walk(who, p, yaw, 0, 0.72, 0.34, 0.2, 0.12);

let wet = 0;

/** 20 times a second. */
export function updateTracks(dt) {
  if (G.state === 'title') return;
  // new snow covers them
  clock.value += dt * (1 + 4 * (weather.precip === 'snow' ? weather.intensity : 0));
  if (player.onGround && !player.flying) person(player, player.pos, player.yaw);
  for (const o of net.others.values()) person(o, o.group.position, o.group.rotation.y);
  for (const a of animals) {
    if (NONE.test(a.type) || Math.abs(a.pos.x - player.pos.x) > 34 || Math.abs(a.pos.z - player.pos.z) > 34) continue;
    if (!a.wild && !a.onGround) continue;
    const k = a.baby ? 0.5 + 0.5 * (a.growth || 0) : 1;
    const long = Math.min(0.42, Math.max(0.13, a.sp.w * 0.34)) * k;
    walk(
      a,
      a.pos,
      a.yaw,
      HOOVES.test(a.type) ? 2 : CLAWS.test(a.type) ? 3 : 1,
      Math.max(0.32, a.sp.w * 0.7) * k,
      long,
      long * 0.6,
      a.sp.w * 0.24 * k,
    );
  }
  // no prints on ground that's been dug away or built on
  for (let n = 0; n < 12; n++) {
    check = (check + 1) % N;
    const w = where[check];
    if (!w || (softGround(...w) && !SOLID[getBlock(Math.floor(w[0]), Math.floor(w[1] + 0.5), Math.floor(w[2]))]))
      continue;
    where[check] = null;
    born.fill(-1e6, check * 4, check * 4 + 4);
    geo.attributes.born.needsUpdate = true;
  }
  // the ice breaks round you, and closes again behind you
  wet = player.inWater ? Math.min(1.5, wet + dt * 4) : Math.max(0, wet - dt * 0.25);
  if (player.inWater) {
    seasonU.hole.value[0] = player.pos.x;
    seasonU.hole.value[1] = player.pos.z;
  }
  seasonU.hole.value[2] = wet;
}

export const tracks = {
  /** How many prints there are to see. */
  get count() {
    return where.filter((w, i) => w && clock.value - born[i * 4] < LAST).length;
  },
};
