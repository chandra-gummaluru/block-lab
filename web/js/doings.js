// What people and things do, to hear: steps on whatever is underfoot, digging and building, doors, chests, eating, and
// machines while they run. Made out of tones and noise, like the rest (sounds.js). Machines are quiet: only the nearest
// of each kind is heard, from a few steps away, walls keep it in, and it fades while you stay beside it.
import { G } from './state.js';
import { B, BLOCKS, HEIGHT, OPAQUE, SOLID, getBlock, getChunk, hooks } from './engine.js';
import { camera } from './render.js';
import { player } from './player.js';
import { play, note, rnd, slide, soundsNow, through } from './sounds.js';
import { softGround } from './tracks.js';
import { bodies } from './bodies.js';
import { net } from './net.js';
import { wild } from './critters.js';
import { drop } from './effects.js';
import { season } from './seasons.js';
import { weather } from './weather.js';

// ----- what things are made of, by ear -----
const STUFF = [
  [/^snow/, 'snow'],
  [/glass|^ice/, 'glass'],
  [/wool|carpet|hide|sheepskin|bed|sack|armchair/, 'cloth'],
  [/^(red_)?sand$/, 'sand'],
  [/gravel|rubble/, 'gravel'],
  [/^(dirt|clay|mud|farmland)/, 'earth'],
  [/grass|turf|moss|leaves|hay|straw/, 'grass'],
  [/iron|steel|copper_block|brass|bronze|gold_block|silver|anvil|metal/, 'metal'],
];
const known = new WeakMap(); // a block -> what it sounds like
function stuffOf(id) {
  const b = BLOCKS[id];
  let s = known.get(b);
  if (s) return s;
  s =
    STUFF.find(([re]) => re.test(b.name))?.[1] ||
    (b.cross
      ? 'leaf'
      : b.tool === 'axe'
        ? 'wood'
        : b.name.includes(':')
          ? 'part'
          : b.tool === 'pickaxe'
            ? 'stone'
            : 'leaf');
  known.set(b, s);
  return s;
}

/** A puff of noise: a grain of the sound of something being trodden on or struck. */
function puff(c, to, t, [type, hz, q, long, v, late = 0], loud, noise) {
  const s = c.createBufferSource();
  const g = c.createGain();
  const k = rnd(0.88, 1.12);
  t += late;
  s.buffer = noise;
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(v * loud, t + 0.004);
  g.gain.exponentialRampToValueAtTime(0.0003, t + long);
  s.connect(through(c, g, type, hz * k, q));
  g.connect(to);
  s.start(t, Math.random() * 1.7, long + 0.02);
}

// noise: [filter, hertz, how narrow, how long, how loud, how late], and tones: [hertz, how long, how loud]
const HITS = {
  grass: {
    noise: [
      ['bandpass', 1700, 0.6, 0.09, 0.5],
      ['lowpass', 300, 0.6, 0.07, 0.7],
    ],
  },
  leaf: { noise: [['bandpass', 2700, 0.5, 0.11, 0.6]] },
  earth: { noise: [['lowpass', 420, 0.7, 0.1, 1.7]] },
  sand: {
    noise: [
      ['bandpass', 2300, 0.5, 0.13, 0.5],
      ['lowpass', 350, 0.5, 0.07, 0.5],
    ],
  },
  gravel: {
    noise: [
      ['bandpass', 1400, 0.9, 0.05, 0.9],
      ['bandpass', 2100, 0.9, 0.05, 0.7, 0.03],
    ],
  },
  snow: {
    noise: [
      ['bandpass', 2900, 0.6, 0.14, 0.4],
      ['lowpass', 520, 0.6, 0.09, 0.6],
    ],
  },
  stone: {
    noise: [
      ['bandpass', 1050, 1.2, 0.035, 1.2],
      ['lowpass', 280, 0.7, 0.06, 0.8],
    ],
  },
  wood: { noise: [['lowpass', 650, 1, 0.05, 1]], tones: [[178, 0.075, 0.13]] },
  metal: {
    noise: [['bandpass', 2100, 3, 0.04, 0.8]],
    tones: [
      [620, 0.14, 0.1],
      [985, 0.11, 0.06],
    ],
  },
  glass: { noise: [['bandpass', 3100, 2, 0.03, 0.6]], tones: [[1650, 0.07, 0.09]] },
  cloth: { noise: [['lowpass', 380, 0.5, 0.09, 1.3]] },
  part: { noise: [['bandpass', 1900, 2, 0.025, 0.9]], tones: [[420, 0.03, 0.12]] },
};
const hit = (what, c, to, t, v, noise) => {
  const h = HITS[what];
  for (const n of h.noise) puff(c, to, t, n, v, noise);
  for (const [hz, long, loud] of h.tones || []) {
    const k = hz * rnd(0.93, 1.07);
    note(c, to, t, long, slide(k, k * 0.9), loud * v, 'sine', 0.003);
  }
};
const crunch = (hz, long = 0.06) => ['bandpass', hz, 0.9, long, 1];

// each: (where sound is made, where it goes, when, how loud, the noise)
const DOINGS = {
  step: (c, to, t, v, n, what) => hit(what, c, to, t, v * 0.55, n),
  dig: (c, to, t, v, n, what) => hit(what, c, to, t, v * 0.8, n),
  place: (c, to, t, v, n, what) => hit(what, c, to, t, v * 1.3, n),
  break: (c, to, t, v, n, what) => {
    for (const [late, k] of [
      [0, 1.3],
      [0.045, 0.9],
      [0.1, 0.6],
    ])
      hit(what, c, to, t + late, v * k, n);
  },
  land: (c, to, t, v, n, what) => {
    hit(what, c, to, t, v, n);
    puff(c, to, t, ['lowpass', 170, 0.7, 0.12, 1.6], v, n);
  },
  open: (c, to, t, v, n, what) => {
    hit('part', c, to, t, v * 0.7, n);
    creak(c, to, t + 0.05, 0.24, 105, 150, v * (what === 'metal' ? 0.25 : 0.4));
  },
  close: (c, to, t, v, n, what) => {
    creak(c, to, t, 0.13, 140, 110, v * 0.25);
    hit(what, c, to, t + 0.12, v * 1.4, n);
    hit('part', c, to, t + 0.15, v * 0.6, n);
  },
  lid: (c, to, t, v) => creak(c, to, t, 0.2, 130, 190, v * 0.4),
  shut: (c, to, t, v, n) => hit('wood', c, to, t, v * 1.2, n),
  click: (c, to, t, v, n) => {
    puff(c, to, t, ['bandpass', 2300, 1.6, 0.018, 1], v, n);
    puff(c, to, t, ['bandpass', 1300, 1.6, 0.025, 0.8, 0.028], v, n);
  },
  pop: (c, to, t, v) => note(c, to, t, 0.075, slide(rnd(400, 480), rnd(680, 760)), v * 0.4, 'sine', 0.01),
  eat: (c, to, t, v, n) => {
    for (let i = 0; i < 3; i++) puff(c, to, t + i * 0.15, crunch(rnd(1000, 1700)), v, n);
  },
  drink: (c, to, t, v) => {
    for (let i = 0; i < 3; i++)
      note(c, to, t + i * 0.2, 0.1, slide(rnd(200, 230), rnd(290, 330)), v * 0.6, 'sine', 0.03);
  },
  pour: (c, to, t, v, n) => {
    for (let i = 0; i < 7; i++)
      puff(c, to, t + i * 0.07, ['bandpass', rnd(700, 1300), 1.4, 0.13, 0.7], v * (1 - i * 0.09), n);
  },
  splash: (c, to, t, v, n) => {
    puff(c, to, t, ['lowpass', 1000, 0.5, 0.34, 1.6], v, n);
    for (let i = 0; i < 4; i++) puff(c, to, t + rnd(0.08, 0.4), ['bandpass', rnd(1100, 2300), 3, 0.05, 0.7], v, n);
  },
  swim: (c, to, t, v, n) => puff(c, to, t, ['bandpass', rnd(420, 620), 0.8, 0.34, 1], v, n),
  hurt: (c, to, t, v, n) => {
    puff(c, to, t, ['lowpass', 260, 0.8, 0.12, 1.6], v, n);
    note(c, to, t, 0.14, slide(170, 95), v * 0.8, 'triangle', 0.005);
  },
  strike: (c, to, t, v, n) => {
    hit('metal', c, to, t, v, n);
    puff(c, to, t + 0.02, ['highpass', 3500, 0.7, 0.09, 0.4], v, n);
  },
  // a saw through wood: one long pull
  saw: (c, to, t, v, n) => {
    for (let i = 0; i < 9; i++) puff(c, to, t + i * 0.045, ['bandpass', 1500 + i * 60, 1.4, 0.05, 0.8], v, n);
  },
  thud: (c, to, t, v, n) => {
    puff(c, to, t, ['lowpass', 150, 0.8, 0.22, 2.4], v, n);
    hit('stone', c, to, t, v * 0.6, n);
  },
  // two short barks
  bark: (c, to, t, v, n) => {
    for (const at of [0, 0.24]) {
      note(c, to, t + at, 0.13, slide(rnd(430, 480), 210), v, 'sawtooth', 0.008);
      puff(c, to, t + at, ['bandpass', 900, 0.8, 0.1, 0.9], v, n);
    }
  },
  // a hammer on hot iron; and air out of the bellows
  clang: (c, to, t, v, n) => {
    hit('metal', c, to, t, v, n);
    note(c, to, t, 0.5, slide(1320, 1300), v * 0.3, 'triangle', 0.002);
    note(c, to, t, 0.35, slide(2210, 2180), v * 0.15, 'sine', 0.002);
  },
  whoosh: (c, to, t, v, n) => puff(c, to, t, ['bandpass', 520, 0.6, 0.45, 1.4], v, n),
  hiss: (c, to, t, v, n) => puff(c, to, t, ['bandpass', 3000, 0.4, 0.9, 0.7], v, n),
  // the Fabricator laying down what it makes: a soft to and fro
  print: (c, to, t, v) => {
    const f = through(c, to, 'lowpass', 900, 0.7);
    for (let i = 0; i < 6; i++)
      note(c, f, t + i * 0.3, 0.26, i % 2 ? slide(262, 233) : slide(208, 247), v * 0.3, 'triangle', 0.07);
  },
  ding: (c, to, t, v) => {
    note(c, to, t, 0.5, slide(784, 784), v * 0.35, 'sine', 0.006);
    note(c, to, t + 0.13, 0.7, slide(1047, 1047), v * 0.3, 'sine', 0.006);
  },
  // a trunk giving way, and coming down through the branches
  crack: (c, to, t, v, n) => {
    for (let i = 0; i < 5; i++) hit('wood', c, to, t + i * rnd(0.1, 0.22), v * (0.5 + i * 0.15), n);
    creak(c, to, t + 0.2, 1.3, 70, 130, v * 0.35);
  },
  crash: (c, to, t, v, n) => {
    puff(c, to, t + 0.9, ['bandpass', 1500, 0.4, 0.9, 0.5], v, n);
    puff(c, to, t + 1.5, ['lowpass', 140, 0.7, 0.55, 2.6], v, n);
    for (let i = 0; i < 6; i++) hit('leaf', c, to, t + rnd(1, 2.2), v * 0.6, n);
  },
  drip: (c, to, t, v) => {
    const k = rnd(0.85, 1.25);
    note(c, to, t, 0.05, slide(1250 * k, 620 * k), v, 'sine', 0.003);
    note(c, to, t + 0.055, 0.07, slide(780 * k, 1500 * k), v * 0.55, 'sine', 0.006);
  },
  squeak: (c, to, t, v) => {
    for (let i = 0, m = 2 + ((Math.random() * 4) | 0); i < m; i++) {
      const hz = rnd(5200, 6900);
      note(c, to, t + i * rnd(0.05, 0.08), 0.028, slide(hz, hz * 0.72), v, 'sine', 0.004);
    }
  },
  flutter: (c, to, t, v, n) => {
    for (let i = 0; i < 7; i++) puff(c, to, t + i * 0.068, ['lowpass', rnd(480, 700), 0.6, 0.05, 1], v, n);
  },
  // wood turning on wood
  creak: (c, to, t, v) => creak(c, to, t, rnd(0.35, 0.6), rnd(75, 95), rnd(90, 120), v * 0.4),
};
function creak(c, to, t, long, from, till, v) {
  const f = through(c, to, 'bandpass', 620, 1.6);
  note(c, f, t, long, slide(from * rnd(0.92, 1.08), till), v, 'sawtooth', 0.04);
}

// how loud each is, and how far off it's half as loud
const LOUD = {
  step: [0.26, 3],
  dig: [0.2, 5],
  place: [0.18, 6],
  break: [0.2, 7],
  land: [0.18, 5],
  open: [0.19, 7],
  close: [0.13, 7],
  lid: [0.12, 5],
  shut: [0.1, 5],
  click: [0.15, 4],
  pop: [0.1, 4],
  eat: [0.2, 4],
  drink: [0.06, 4],
  pour: [0.16, 5],
  splash: [0.13, 8],
  swim: [0.1, 4],
  hurt: [0.1, 6],
  strike: [0.13, 6],
  hiss: [0.09, 6],
  saw: [0.16, 9],
  thud: [0.25, 10],
  clang: [0.2, 10],
  bark: [0.2, 14],
  whoosh: [0.14, 6],
  print: [0.05, 3],
  ding: [0.07, 6],
  creak: [0.07, 4],
  crack: [0.3, 26],
  crash: [0.32, 30],
  drip: [0.06, 6],
  squeak: [0.03, 7],
  flutter: [0.12, 4],
};

const last = {}; // when each was last heard: two halves of a door are one door
let busy = 0;
/** Something was done, at a place (or by you, with none). what: what it's made of, for those that depend on it. */
export function hear(kind, p = null, what = 'part', v = 1) {
  const now = performance.now();
  if (now - (last[kind] ?? -1e9) < 55 || busy > 8 || !LOUD[kind]) return;
  last[kind] = now;
  busy++;
  const [loud, reach] = LOUD[kind];
  play((c, to, t, l, noise) => DOINGS[kind](c, to, t, l, noise, what), p || camera.position, loud * v, reach);
}
hooks.hear = hear;

// ----- blocks that change -----
const base = n => n.replace(/(_on|_off|_\d+)$/, '');
const HANDLED = /switch|lever|button|valve|breaker|dial|pressure_plate/;
const mid = (x, y, z) => ({ x: x + 0.5, y: y + 0.5, z: z + 0.5 });

/** cause: 'player' is you. Others' digging and building is heard beside them; what changes by itself isn't, but for doors and switches. */
hooks.changed = (x, y, z, from, to, meta, cause) => {
  if (Math.abs(x - camera.position.x) + Math.abs(z - camera.position.z) > 28) return;
  const b = BLOCKS[to];
  const a = BLOCKS[from];
  if (
    from === to ? HANDLED.test(b.name) && /plate/.test(b.name) : HANDLED.test(b.name) && base(a.name) === base(b.name)
  )
    return hear('click', mid(x, y, z));
  if (from === to) {
    if (b.toggle) hear(meta & 4 ? 'open' : 'close', mid(x, y, z), stuffOf(to));
    return;
  }
  if (cause !== 'player') {
    if (cause !== 'net' || (from && to)) return;
    let near = false;
    for (const o of net.others.values()) if (o.group.position.distanceTo(mid(x, y, z)) < 7) near = true;
    if (!near) return;
  }
  if (from === B.water || to === B.water) {
    if (cause === 'player' && !(from === B.ice)) hear('pour', mid(x, y, z));
  } else if (!to) hear('break', mid(x, y, z), stuffOf(from));
  else if (!from || BLOCKS[from].cross) hear('place', mid(x, y, z), stuffOf(to));
};

// ----- machines, and water that runs: one of each kind goes on all the time, as loud as the nearest one is -----
const wobble = (c, param, hz, much) => {
  const o = c.createOscillator();
  const g = c.createGain();
  o.frequency.value = hz;
  g.gain.value = much;
  o.connect(g).connect(param);
  o.start();
};
const hum = (c, to, hz, v, type = 'triangle') => {
  const o = c.createOscillator();
  const g = c.createGain();
  o.type = type;
  o.frequency.value = hz;
  g.gain.value = v;
  o.connect(g).connect(to);
  o.start();
  return g;
};
const wash = (c, to, noise, type, hz, q, v, rate = 0.8) => {
  const s = c.createBufferSource();
  const g = c.createGain();
  s.buffer = noise;
  s.loop = true;
  s.playbackRate.value = rate;
  g.gain.value = v;
  s.connect(through(c, g, type, hz, q));
  g.connect(to);
  s.start();
  return g;
};
const RUNNING = [
  {
    is: /:generator_on$/,
    loud: 0.035,
    reach: 2.6,
    make(c, to, n) {
      const g = wash(c, to, n, 'lowpass', 150, 0.8, 1.4, 0.6);
      wobble(c, g.gain, 7.5, 0.35);
      hum(c, to, 58, 0.5);
    },
  },
  {
    is: /:pump_on$/,
    loud: 0.045,
    reach: 2.4,
    make(c, to, n) {
      wobble(c, wash(c, to, n, 'lowpass', 270, 1, 0.8, 0.7).gain, 1.5, 0.6);
      hum(c, to, 82, 0.25);
    },
  },
  {
    is: /:(vents|heater)_on$/,
    loud: 0.03,
    reach: 2.2,
    make: (c, to, n) => wash(c, to, n, 'bandpass', 380, 0.5, 1, 0.6),
  },
  {
    is: /^(stove|oven)_on$|^outpost:furnace_on$/,
    loud: 0.035,
    reach: 2.4,
    make: (c, to, n) => wobble(c, wash(c, to, n, 'lowpass', 330, 0.6, 1, 0.5).gain, 0.7, 0.3),
  },
  {
    is: /:(motor|arm|reel|cutter|chute)_on$/,
    loud: 0.018,
    reach: 2.4,
    make(c, to) {
      const f = through(c, to, 'lowpass', 380, 0.6);
      wobble(c, hum(c, f, 98, 0.8).gain, 3, 0.15);
      hum(c, f, 147, 0.2);
    },
  },
  // (water that flows or falls. A lake is still)
  {
    is: /^water$/,
    loud: 0.06,
    reach: 3.2,
    outside: true,
    make(c, to, n) {
      wobble(c, wash(c, to, n, 'bandpass', 620, 0.6, 1, 0.7).gain, 0.9, 0.25);
      wobble(c, wash(c, to, n, 'bandpass', 1700, 1.4, 0.35, 0.9).gain, 2.3, 0.2);
    },
  },
];
const STREAM = RUNNING.length - 1;
let which = null; // block id -> 1 + its place in RUNNING
let registry = null;
const loops = []; // for each: {gain, ears: how used to it you are}
let lookIn = 0;

/** How much of a sound gets here from there: less through each wall. */
function behindWalls(x, y, z) {
  const p = camera.position;
  const n = Math.ceil(Math.hypot(x - p.x, y - p.y, z - p.z) / 0.8);
  let k = 1;
  let was = null;
  for (let i = 1; i < n; i++) {
    const at = [p.x + ((x - p.x) * i) / n, p.y + ((y - p.y) * i) / n, p.z + ((z - p.z) * i) / n].map(Math.floor);
    const key = at.join();
    if (key !== was && OPAQUE[getBlock(...at)]) k *= 0.5;
    was = key;
  }
  return Math.max(0.1, k);
}

const FAR = 8;
/** The nearest of each kind within a few steps, as [how loud, x, y, z]. */
function lookAround() {
  if (registry !== BLOCKS[1]) {
    registry = BLOCKS[1];
    which = Uint8Array.from(BLOCKS, b => 1 + RUNNING.findIndex(r => r.is.test(b.name)));
  }
  const p = camera.position;
  const best = RUNNING.map(() => null);
  let flows = 0;
  const [px, py, pz] = [p.x, p.y, p.z].map(Math.floor);
  const y1 = Math.min(HEIGHT - 1, py + 5);
  for (let x = px - FAR; x <= px + FAR; x++)
    for (let z = pz - FAR; z <= pz + FAR; z++) {
      const ch = getChunk(x >> 4, z >> 4);
      if (!ch) continue;
      const col = (x & 15) + (z & 15) * 16;
      for (let y = Math.max(0, py - 6); y <= y1; y++) {
        const i = col + y * 256;
        const k = which[ch.data[i]];
        if (!k) continue;
        if (k - 1 === STREAM) {
          if (!ch.meta[i]) continue;
          flows += ch.meta[i] & 8 ? 2 : 1;
        }
        const d = Math.hypot(x + 0.5 - p.x, y + 0.5 - p.y, z + 0.5 - p.z);
        const r = RUNNING[k - 1];
        const v = r.loud / (1 + (d / r.reach) ** 2);
        if (d < FAR && v > (best[k - 1]?.[0] ?? 0)) best[k - 1] = [v, x + 0.5, y + 0.5, z + 0.5, d];
      }
    }
  if (best[STREAM]) best[STREAM][0] *= Math.min(1, 0.2 + flows / 10);
  return best;
}

function updateRunning(s) {
  const { c, close, to, noise } = s;
  if (loops.c !== c) {
    loops.length = 0;
    loops.c = c;
  }
  const LOOK = 0.4;
  lookAround().forEach((b, i) => {
    let l = loops[i];
    if (!b && !l) return;
    if (!l) {
      const gain = c.createGain();
      gain.gain.value = 0;
      gain.connect(RUNNING[i].outside ? to : close);
      RUNNING[i].make(c, gain, noise);
      l = loops[i] = { gain, ears: 0 };
    }
    // quite near 0 at the edge, so nothing starts or stops with a jump
    const v = b ? b[0] * Math.min(1, (FAR - b[4]) / 3) * behindWalls(b[1], b[2], b[3]) : 0;
    l.ears = Math.max(0, Math.min(1, l.ears + (b ? LOOK / 20 : -LOOK / 45)));
    l.gain.gain.setTargetAtTime(v * (1 - (i === STREAM ? 0.3 : 0.65) * l.ears), c.currentTime, 0.35);
  });
}

// ----- what drips: stalactites, and sap on a trunk. And bats -----
let drips = [];
let dripIds = null;
function findDrips() {
  if (dripIds?.of !== BLOCKS[1]) dripIds = { of: BLOCKS[1], stone: B.stalactite, sap: B.sap };
  drips = [];
  const [px, py, pz] = [camera.position.x, camera.position.y, camera.position.z].map(Math.floor);
  for (let x = px - 11; x <= px + 11; x++)
    for (let z = pz - 11; z <= pz + 11; z++) {
      const ch = getChunk(x >> 4, z >> 4);
      if (!ch) continue;
      const col = (x & 15) + (z & 15) * 16;
      for (let y = Math.max(1, py - 7); y <= Math.min(HEIGHT - 1, py + 11); y++) {
        const id = ch.data[col + y * 256];
        if (id && (id === dripIds.stone || id === dripIds.sap))
          drips.push([x, y, z, id === dripIds.sap, ch.meta[col + y * 256]]);
      }
    }
}

let looked = 0;
const falling = []; // [when it lands, x, y, z, into water?]
function updateDrips(dt) {
  if ((looked -= dt) <= 0) {
    looked = 1.5;
    findDrips();
  }
  // each lets one go every few seconds, but never so many at once that it's a rain
  const calm = Math.min(1, 6 / (drips.length || 1));
  // sap doesn't run in the cold
  const frost = weather.precip === 'snow' || season.snow > 0.3;
  for (const [x, y, z, sap, m] of drips) {
    if (sap && frost) continue;
    if (Math.random() > (sap ? dt / 9 : (dt / 5) * calm)) continue;
    const at = sap
      ? [x + 0.5, z + 0.5].map(
          (v, i) =>
            v +
            0.46 *
              [
                [0, -1],
                [1, 0],
                [0, 1],
                [-1, 0],
              ][m & 3][i],
        )
      : [x + 0.5, z + 0.5];
    let to = y - 1;
    while (to > y - 24 && to > 0 && !SOLID[getBlock(x, to, z)] && getBlock(x, to, z) !== B.water) to--;
    const from = sap ? y + 0.1 : y;
    const h = Math.max(0.1, from - to - 1);
    drop(at[0], from, at[1], h, sap ? '#d8922e' : '#a9c6d6', sap ? 2.2 : 1);
    if (!sap) falling.push([Math.sqrt((2 * h) / 18), at[0], to + 1, at[1], getBlock(x, to, z) === B.water]);
  }
  for (let i = falling.length - 1; i >= 0; i--) {
    const f = falling[i];
    if ((f[0] -= dt) > 0) continue;
    falling.splice(i, 1);
    hear('drip', { x: f[1], y: f[2], z: f[3] }, null, f[4] ? 1 : 0.6);
  }
  for (const c of wild.values()) {
    if (c.kind !== 'bat' || Math.hypot(c.x - camera.position.x, c.z - camera.position.z) > 12) continue;
    if (c.going && Math.random() < dt * 1.4) hear('flutter', c);
    if (Math.random() < dt * (c.going ? 0.5 : 0.06)) hear('squeak', c);
  }
}

// ----- feet -----
/** What's underfoot, or null in the air. */
function ground(x, y, z) {
  if (softGround(x, y, z)?.[2] > 0.5) return 'snow';
  const bx = Math.floor(x);
  const bz = Math.floor(z);
  for (const by of [Math.floor(y - 0.02), Math.floor(y - 0.6)]) {
    const id = getBlock(bx, by, bz);
    if (id && id !== B.water && (SOLID[id] || (BLOCKS[id].shape && !BLOCKS[id].cross))) return stuffOf(id);
  }
  return null;
}

const gait = new WeakMap(); // who -> where they were, and how far they've gone since their last step
function feet(who, p, stride, v) {
  const f = gait.get(who);
  if (!f) return void gait.set(who, { x: p.x, z: p.z, gone: 0 });
  const d = Math.hypot(p.x - f.x, p.z - f.z);
  f.x = p.x;
  f.z = p.z;
  if (d > 2) return; // (carried off somewhere)
  f.gone += d;
  if (f.gone < stride) return;
  f.gone = 0;
  if (getBlock(Math.floor(p.x), Math.floor(p.y + 0.3), Math.floor(p.z)) === B.water)
    return hear('swim', who === player ? null : p);
  const what = ground(p.x, p.y, p.z);
  if (what) hear('step', who === player ? null : p, what, v);
}

let wasWet = false;
let wasUp = false;
let fell = 0;
let digging = 0;
let climbed = 0;
let turned = 0;

/** Every frame. */
export function updateDoings(dt) {
  const s = soundsNow();
  if (!s) return;
  busy = Math.max(0, busy - dt * 24);
  if ((lookIn -= dt) <= 0) {
    lookIn = 0.4;
    updateRunning(s);
  }
  updateDrips(dt);
  if (G.state === 'dead') return;
  const p = player;
  if (!p.flying) {
    if (p.onGround || p.inWater) feet(p, p.pos, p.inWater ? 1.9 : p.sprinting ? 2.5 : 2.1, p.sprinting ? 1.25 : 1);
    else if (p.onLadder && Math.abs(p.vel.y) > 1 && (climbed -= dt) <= 0) {
      climbed = 0.4;
      hear('step', null, 'wood');
    }
    if (p.onGround && wasUp && fell < -9 && !p.inWater) {
      const what = ground(p.pos.x, p.pos.y, p.pos.z);
      if (what) hear('land', null, what, Math.min(1.6, -fell / 14));
    }
    if (p.inWater && !wasWet) hear(fell < -5 ? 'splash' : 'swim');
  }
  wasUp = !p.onGround;
  wasWet = p.inWater;
  fell = p.vel.y;
  if (G.mining?.progress > 0) {
    if ((digging -= dt) <= 0) {
      digging = 0.26;
      hear('dig', mid(G.mining.x, G.mining.y, G.mining.z), stuffOf(getBlock(G.mining.x, G.mining.y, G.mining.z)));
    }
  } else digging = 0;
  for (const o of net.others.values()) if (o.group.position.distanceTo(p.pos) < 12) feet(o, o.group.position, 2.2, 1);
  // a wheel, a lift or a cart creaks now and then as it moves
  if ((turned -= dt) <= 0) {
    turned = rnd(1.8, 3.8);
    let near = null;
    for (const b of bodies) {
      const moves = b.pos.distanceTo(b.prev) > 0.004 || b.rot.some((r, i) => Math.abs(r - b.prevRot[i]) > 0.004);
      if (moves && b.pos.distanceTo(p.pos) < 10 && !(near && near.distanceTo(p.pos) < b.pos.distanceTo(p.pos)))
        near = b.pos;
    }
    if (near) hear('creak', near);
  }
}

/** For trying them out, as `calls` is in sounds.js. */
export const doings = { DOINGS, LOUD, RUNNING, HITS, loops, last };
