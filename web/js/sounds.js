// The sounds of a place: birdsong, crickets and frogs, an owl or a wolf far off at night, geese going over, water at the
// shore and a crackling fire. All of it is made here out of tones and noise, so there are no sound files. (Rain, wind and
// thunder are in weather.js.)
import { G } from './state.js';
import { change, season, warmth } from './seasons.js';
import { B, BLOCKS, biomeAtPos, columnInfo, getBlock, settings, smooth, topAt } from './engine.js';
import { camera } from './render.js';
import { sound, weather } from './weather.js';
import { effects } from './effects.js';
import { animals } from './animals.js';
import { wild } from './critters.js';

const rnd = (a, b) => a + Math.random() * (b - a);

// ----- what each is made of: c is where sound is made, to is where it goes, t when, v how loud -----
/** One note, gliding through the pitches in f, each [when, hertz]. */
function note(c, to, t, long, f, v, type = 'sine', soft = 0.012) {
  const o = c.createOscillator();
  const g = c.createGain();
  o.type = type;
  o.frequency.setValueAtTime(f[0][1], t);
  for (const [at, hz] of f.slice(1)) o.frequency.linearRampToValueAtTime(hz, t + at * long);
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(v, t + Math.min(soft, long * 0.4));
  g.gain.setValueAtTime(v, t + long * 0.55);
  g.gain.linearRampToValueAtTime(0, t + long);
  o.connect(g).connect(to);
  o.start(t);
  o.stop(t + long + 0.02);
}

const through = (c, to, type, hz, q = 1) => {
  const f = c.createBiquadFilter();
  f.type = type;
  f.frequency.value = hz;
  f.Q.value = q;
  f.connect(to);
  return f;
};

const slide = (a, b) => [
  [0, a],
  [1, b],
];

// a song for each of the four birds in critters.js
const SONGS = [
  // a few low, soft warbles
  (c, to, t, v) => {
    for (let i = 0, n = 3 + ((Math.random() * 3) | 0); i < n; i++) {
      const hz = rnd(2100, 2900);
      note(
        c,
        to,
        t,
        0.16,
        [
          [0, hz],
          [0.4, hz * 1.12],
          [1, hz * 0.86],
        ],
        v,
      );
      t += rnd(0.2, 0.32);
    }
  },
  // two or three notes, and a trill
  (c, to, t, v) => {
    const hz = rnd(3500, 4200);
    for (let i = 0; i < 3; i++) note(c, to, t + i * 0.19, 0.11, slide(hz, hz * 0.94), v);
    for (let i = 0, n = 9 + ((Math.random() * 7) | 0); i < n; i++)
      note(c, to, t + 0.62 + i * 0.058, 0.045, slide(hz * 1.15, hz * 0.88), v * 0.7);
  },
  // long whistles, falling
  (c, to, t, v) => {
    for (let i = 0, n = 2 + ((Math.random() * 3) | 0); i < n; i++)
      note(
        c,
        to,
        t + i * 0.46,
        0.36,
        [
          [0, 3700],
          [0.25, 3400],
          [1, 1900],
        ],
        v,
      );
  },
  // fee-bee
  (c, to, t, v) => {
    const hz = rnd(3500, 3900);
    note(c, to, t, 0.38, slide(hz, hz * 0.99), v * 0.8, 'sine', 0.04);
    note(c, to, t + 0.46, 0.44, slide(hz * 0.86, hz * 0.85), v * 0.8, 'sine', 0.04);
  },
];

const CALLS = {
  bird: (c, to, t, v, seed = 0) => SONGS[seed % 4](c, to, t, v),
  cricket: (c, to, t, v, seed = 0) => {
    for (let i = 0; i < 3; i++)
      note(c, to, t + i * 0.052, 0.034, slide(4300 + (seed % 5) * 130, 4250 + (seed % 5) * 130), v);
  },
  frog: (c, to, t, v) => {
    const f = through(c, to, 'bandpass', rnd(700, 1000), 2);
    for (let i = 0, n = 5 + ((Math.random() * 4) | 0); i < n; i++)
      note(c, f, t + i * 0.036, 0.03, slide(150, 190), v * 2, 'sawtooth');
  },
  duck: (c, to, t, v) => {
    const f = through(c, to, 'bandpass', 1150, 2.2);
    for (let i = 0, n = 2 + ((Math.random() * 3) | 0); i < n; i++)
      note(
        c,
        f,
        t + i * 0.24,
        0.15,
        [
          [0, 260],
          [0.2, 330],
          [1, 215],
        ],
        v * (1 - i * 0.18) * 1.8,
        'sawtooth',
      );
  },
  goose: (c, to, t, v) => {
    const f = through(c, to, 'bandpass', 950, 1.4);
    const k = rnd(0.88, 1.12);
    note(c, f, t, 0.11, slide(300 * k, 330 * k), v, 'sawtooth');
    note(
      c,
      f,
      t + 0.1,
      0.24,
      [
        [0, 470 * k],
        [0.3, 500 * k],
        [1, 400 * k],
      ],
      v * 1.7,
      'sawtooth',
    );
  },
  owl: (c, to, t, v) => {
    for (const [at, long] of [
      [0, 0.2],
      [0.42, 0.13],
      [0.62, 0.2],
      [1.05, 0.42],
    ])
      note(
        c,
        to,
        t + at,
        long,
        [
          [0, 345],
          [0.4, 375],
          [1, 340],
        ],
        v,
        'sine',
        0.05,
      );
  },
  wolf: (c, to, t, v) => {
    const f = through(c, to, 'lowpass', 900, 0.5);
    const k = rnd(0.9, 1.1);
    const line = [
      [0, 260],
      [0.18, 470],
      [0.4, 540],
      [0.7, 510],
      [1, 330],
    ].map(([a, hz]) => [a, hz * k]);
    note(c, f, t, 3, line, v, 'triangle', 0.4);
    note(
      c,
      f,
      t + 0.02,
      3,
      line.map(([a, hz]) => [a, hz * 2.01]),
      v * 0.16,
      'sine',
      0.5,
    );
  },
  crackle: (c, to, t, v, seed, noise) => {
    const s = c.createBufferSource();
    const g = c.createGain();
    const long = rnd(0.006, 0.03);
    s.buffer = noise;
    g.gain.setValueAtTime(v, t);
    g.gain.exponentialRampToValueAtTime(0.0005, t + long);
    s.connect(g).connect(through(c, to, 'bandpass', rnd(900, 3400), 0.9));
    s.start(t, Math.random() * 1.8, long + 0.01);
  },
};

// ----- where they come from -----
let out = null; // everything goes through here: quieter and duller when you're indoors
let lap = null;
let indoors = 0;

function wire(s) {
  if (out?.c === s.audio) return out;
  const c = s.audio;
  const gain = c.createGain();
  gain.connect(c.destination);
  const dull = through(c, gain, 'lowpass', 12000, 0.3);
  out = { c, to: dull, dull, gain };
  // water: noise that comes and goes
  const src = c.createBufferSource();
  src.buffer = s.noise;
  src.loop = true;
  src.playbackRate.value = 0.55;
  lap = c.createGain();
  lap.gain.value = 0;
  src.connect(through(c, lap, 'bandpass', 520, 0.6));
  lap.connect(dull);
  src.start();
  return out;
}

/** Makes a sound at a place: v is how loud it is close by, and reach how far off it's still half as loud. */
function at(kind, p, v, reach = 9, seed = 0) {
  const s = sound();
  if (!s) return;
  const { c, to } = wire(s);
  const dx = p.x - camera.position.x;
  const dz = p.z - camera.position.z;
  const d = Math.hypot(dx, dz, p.y - camera.position.y);
  const loud = v / (1 + (d / reach) ** 2);
  if (loud < 0.0008) return;
  const pan = c.createStereoPanner();
  const yaw = camera.rotation.y;
  pan.pan.value = d < 0.5 ? 0 : Math.max(-0.85, Math.min(0.85, (dx * Math.cos(yaw) - dz * Math.sin(yaw)) / d));
  pan.connect(to);
  CALLS[kind](c, pan, c.currentTime + 0.02, loud, seed, s.noise);
}

export const honk = p => at('goose', p, 0.1, 34);

/** Somewhere around you, at that distance. */
const around = d => {
  const a = Math.random() * 6.283;
  return { x: camera.position.x + Math.cos(a) * d, y: camera.position.y + 4, z: camera.position.z + Math.sin(a) * d };
};

const due = { bird: 2, duck: 6, frog: 3, owl: 20, wolf: 60, look: 0 };
const crickets = Array.from({ length: 4 }, (_, i) => ({ t: i, seed: i, p: null }));
let shore = 0; // how much water is near, 0 to 1
let shoreAt = null;

function lookForWater() {
  let n = 0;
  let near = null;
  let best = 1e9;
  const { x, y, z } = camera.position;
  for (let i = 0; i < 28; i++) {
    const a = (i / 28) * 6.283;
    const r = 2 + (i % 4) * 3;
    const bx = Math.floor(x + Math.cos(a) * r);
    const bz = Math.floor(z + Math.sin(a) * r);
    const t = topAt(bx, bz);
    if (Math.abs(t - y) > 9 || getBlock(bx, t, bz) !== B.water) continue;
    n += 1 / (1 + r / 5);
    if (r < best) {
      best = r;
      near = { x: bx, y: t, z: bz };
    }
  }
  shore = Math.min(1, n / 5);
  shoreAt = near;
}

const pick = l => l[(Math.random() * l.length) | 0];
const wait = (k, a, b) => {
  if (due[k] > 0) return false;
  due[k] = rnd(a, b);
  return true;
};

export function updateSounds(dt) {
  const s = sound();
  if (!s) {
    if (out) out.gain.gain.setTargetAtTime(0, out.c.currentTime, 0.1);
    return;
  }
  const { c, dull, gain } = wire(s);
  for (const k in due) due[k] -= dt;
  const p = camera.position;
  if (due.look <= 0) {
    due.look = 0.6;
    lookForWater();
    indoors = topAt(Math.floor(p.x), Math.floor(p.z)) > p.y + 0.5 && !/leaves|log/.test(overhead(p)) ? 1 : 0;
  }
  const now = c.currentTime;
  gain.gain.setTargetAtTime(indoors ? 0.4 : 1, now, 0.3);
  dull.frequency.setTargetAtTime(indoors ? 1600 : 12000, now, 0.3);
  const sun = Math.sin(G.dayTime * Math.PI * 2);
  const night = smooth(0.05, -0.2, sun);
  const wet = weather.intensity;
  const bio = biomeAtPos(p.x, p.z);
  const { t } = columnInfo(Math.floor(p.x), Math.floor(p.z));
  const frozen = season.on ? season.snow * smooth(0.12, 0.9, change(t)) : 0;
  lap.gain.setTargetAtTime(
    shore * 0.05 * (1 - 0.6 * frozen) * (0.6 + 0.4 * Math.sin(now * 1.1) * Math.sin(now * 0.43 + 1)),
    now,
    0.4,
  );
  for (const f of effects.fires) {
    const d = Math.hypot(f.x - p.x, f.y - p.y, f.z - p.z);
    if (f.kind === 'camp' && d < 18 && Math.random() < dt * 9 * f.big) at('crackle', f, rnd(0.05, 0.22), 4);
  }
  if (!settings.animals) return;
  // how warm it is, for what sings at night: summer, or anywhere hot
  const warm = t < 0.3 ? 0 : season.on ? smooth(-0.25, 0.6, warmth() * change(t) + (1 - change(t))) : 1;
  if (sun > -0.05 && wet < 0.5) {
    // the most of it is just after sunrise
    const early = Math.max(0, 1 - Math.abs(sun - 0.2) / 0.3) * (G.dayTime < 0.25 || G.dayTime > 0.9 ? 1 : 0);
    if (wait('bird', 2.5 - early * 1.6, 9 - early * 5)) {
      const b = [...wild.values()].filter(o => o.kind === 'bird' && !o.going && Math.hypot(o.x - p.x, o.z - p.z) < 44);
      if (b.length) {
        const o = pick(b);
        at('bird', o, 0.055, 13, o.seed);
      }
    }
    if (wait('duck', 6, 20)) {
      const b = [...wild.values()].filter(o => o.kind === 'duck' && Math.hypot(o.x - p.x, o.z - p.z) < 36);
      if (b.length) at('duck', pick(b), 0.07, 10);
    }
  }
  if (night > 0.3 && wet < 0.4 && warm > 0.05 && bio.precip !== 'none')
    for (const k of crickets) {
      if ((k.t -= dt) > 0) continue;
      if (!k.p || Math.random() < 0.04 || Math.hypot(k.p.x - p.x, k.p.z - p.z) > 26) k.p = around(rnd(6, 16));
      k.t = 0.42 + k.seed * 0.07 + (Math.random() < 0.06 ? rnd(2, 6) : 0);
      at('cricket', k.p, 0.02 * warm * night, 11, k.seed);
    }
  if (night > 0.2 && warm > 0.05 && shoreAt && wait('frog', 0.7, 5)) {
    const l = animals.filter(a => a.type === 'frog' && a.pos.distanceTo(p) < 30);
    at(
      'frog',
      l.length ? pick(l).pos : { x: shoreAt.x + rnd(-6, 6), y: shoreAt.y, z: shoreAt.z + rnd(-6, 6) },
      0.05,
      9,
    );
  }
  if (night > 0.8 && wet < 0.3 && /forest|taiga/.test(bio.key) && wait('owl', 28, 80))
    at('owl', around(rnd(18, 34)), 0.09, 22);
  if (night > 0.8 && settings.predators && bio.predators?.includes('wolf') && wait('wolf', 70, 200))
    at('wolf', around(rnd(45, 70)), 0.12, 45);
}

function overhead(p) {
  const x = Math.floor(p.x);
  const z = Math.floor(p.z);
  return BLOCKS[getBlock(x, topAt(x, z), z)].name;
}

/** For trying them out: the same calls, into any place that takes sound. */
export const calls = CALLS;
