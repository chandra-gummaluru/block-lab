// Weather is world-wide; what falls depends on the biome you're in (none in deserts, snow when cold or high up).
import { G } from './state.js';
import { snowsHere } from './seasons.js';
import './render.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { B, SEA, biomeAtPos, columnInfo, getBlock, lerp, rand, topAt } from './engine.js';
import { CLOUD_Y, camera, scene, shaderTime, waveAmp, windAmp } from './render.js';

import { toast } from './ui.js';

// How each kind of weather looks: wet (how hard it rains), grey (how overcast it is), mist, gust (how much the wind
// blows)
const KINDS = {
  clear: {},
  cloudy: { grey: 0.75 },
  windy: { grey: 0.15, gust: 1 },
  fog: { grey: 0.5, mist: 1 },
  drizzle: { wet: 0.35, grey: 0.8, mist: 0.2 },
  rain: { wet: 1, grey: 1, gust: 0.1 },
  storm: { wet: 1, grey: 1, storm: 1, gust: 0.5 },
};

const PARTS = { wet: 'intensity', grey: 'grey', mist: 'mist', gust: 'gust', storm: 'storminess' };

export const weather = {
  type: 'clear',
  intensity: 0,
  grey: 0,
  mist: 0,
  gust: 0,
  storminess: 0,
  wind: 1,
  boltT: 8,
  precip: 'none',
  cold: false,
  rained: 0,
  dark: 0, // the same, but only well down, where there's no sky to see
  deep: 0, // how far underground you are, 0 to 1 (sounds.js)
};

const WEATHER_NAMES = {
  clear: 'Clear',
  cloudy: 'Overcast',
  windy: 'Windy',
  fog: 'Fog',
  drizzle: 'Drizzle',
  rain: 'Rain',
  storm: 'Thunderstorm',
};

const SAYS = {
  clear: 'The skies are clearing',
  cloudy: "It's clouding over",
  windy: 'The wind is picking up',
  fog: 'Fog is rolling in',
  drizzle: "It's starting to drizzle",
  rain: 'Clouds are gathering',
  storm: 'A thunderstorm is rolling in',
};

export function weatherLabel() {
  if (weather.type === 'clear') return weather.intensity > 0.3 ? 'Clearing up' : 'Clear';
  if (!KINDS[weather.type]?.wet) return WEATHER_NAMES[weather.type];
  const storm = weather.type === 'storm';
  const light = weather.type === 'drizzle';
  return {
    rain: WEATHER_NAMES[weather.type],
    snow: storm ? 'Blizzard' : light ? 'Light snow' : 'Snow',
    dust: storm ? 'Severe sandstorm' : 'Sandstorm',
    none: 'Overcast, dry',
  }[weather.precip];
}

/** Everything as it is once the weather has settled in, with nothing left of the weather before. */
export function settle() {
  for (const [k, p] of Object.entries(PARTS)) weather[p] = KINDS[weather.type]?.[k] || 0;
}

export function setWeather(type) {
  if (!KINDS[type]) type = 'clear';
  weather.type = type;
  weather.wind =
    (rand() < 0.5 ? -1 : 1) *
    (type === 'storm' ? 3 + rand() * 3 : type === 'windy' ? 4 + rand() * 2 : type === 'fog' ? 0.2 : 0.5 + rand() * 2.5);
  weather.boltT = 3 + rand() * 6;
  if (G.state === 'playing')
    toast(
      KINDS[type].wet && (weather.cold || weather.precip === 'snow')
        ? type === 'storm'
          ? 'A blizzard is rolling in'
          : "It's starting to snow"
        : SAYS[type],
    );
}

const RAIN_N = 1400;
const SNOW_N = 900;
const DUST_N = 900;
const SPLASH_N = 300;
const BOX = 26;
const dustPos = new Float32Array(DUST_N * 3);
const dustGeo = new THREE.BufferGeometry();
dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));

export const dust = new THREE.Points(
  dustGeo,
  new THREE.PointsMaterial({
    color: 0xd8b47a,
    size: 2.5,
    sizeAttenuation: false,
    transparent: true,
    opacity: 0,
    depthWrite: false,
  }),
);

const splashPos = new Float32Array(SPLASH_N * 3).fill(-999);
const splashLife = new Float32Array(SPLASH_N);
const splashGeo = new THREE.BufferGeometry();
splashGeo.setAttribute('position', new THREE.BufferAttribute(splashPos, 3));

export const splashes = new THREE.Points(
  splashGeo,
  new THREE.PointsMaterial({
    color: 0xd6e6f5,
    size: 2,
    sizeAttenuation: false,
    transparent: true,
    opacity: 0.85,
    depthWrite: false,
  }),
);

dust.frustumCulled = splashes.frustumCulled = false;
scene.add(dust, splashes);
let splashNext = 0;

export function splash(x, y, z) {
  for (let k = 0; k < 2; k++) {
    const i = splashNext;
    splashNext = (splashNext + 1) % SPLASH_N;
    splashPos[i * 3] = x + (Math.random() - 0.5) * 0.3;
    splashPos[i * 3 + 1] = y + Math.random() * 0.12;
    splashPos[i * 3 + 2] = z + (Math.random() - 0.5) * 0.3;
    splashLife[i] = 0.12 + Math.random() * 0.15;
  }
}

const rainPos = new Float32Array(RAIN_N * 6);
const snowPos = new Float32Array(SNOW_N * 3);
const snowPhase = new Float32Array(SNOW_N);
const rainGeo = new THREE.BufferGeometry();
rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
const snowGeo = new THREE.BufferGeometry();
snowGeo.setAttribute('position', new THREE.BufferAttribute(snowPos, 3));

export const rain = new THREE.LineSegments(
  rainGeo,
  new THREE.LineBasicMaterial({ color: 0xa9bfd6, transparent: true, opacity: 0, depthWrite: false }),
);

export const snow = new THREE.Points(
  snowGeo,
  new THREE.PointsMaterial({
    color: 0xffffff,
    size: 3,
    sizeAttenuation: false,
    transparent: true,
    opacity: 0,
    depthWrite: false,
  }),
);

rain.frustumCulled = snow.frustumCulled = false;
scene.add(rain, snow);

export const bolt = new THREE.Line(
  new THREE.BufferGeometry(),
  new THREE.LineBasicMaterial({ color: 0xf4f6ff, fog: false }),
);

bolt.visible = false;
bolt.frustumCulled = false;
scene.add(bolt);
let boltLife = 0;

function respawnDrop(arr, i, stride, c, top) {
  arr[i * stride] = c.x + (Math.random() * 2 - 1) * BOX;
  arr[i * stride + 2] = c.z + (Math.random() * 2 - 1) * BOX;
  arr[i * stride + 1] = c.y + (top ? 18 + Math.random() * 4 : (Math.random() * 2 - 1) * 18);
}

const sheltered = (x, y, z) => topAt(Math.floor(x), Math.floor(z)) >= y;

// runs every frame; only visuals and sound
export function updateWeather(dt) {
  for (const [k, p] of Object.entries(PARTS))
    weather[p] = lerp(weather[p], KINDS[weather.type]?.[k] || 0, Math.min(1, dt * (k === 'mist' ? 0.12 : 0.25)));
  const c = camera.position;
  const bio = biomeAtPos(c.x, c.z);
  weather.precip =
    bio.precip === 'none'
      ? bio.key === 'desert' || bio.key === 'badlands'
        ? 'dust'
        : 'none'
      : weather.cold ||
          bio.precip === 'snow' ||
          c.y > SEA + 50 ||
          snowsHere(columnInfo(Math.floor(c.x), Math.floor(c.z)).t)
        ? 'snow'
        : 'rain';
  const wI = weather.intensity;
  const storm = weather.storminess;
  const rainOn = weather.precip === 'rain' ? wI : 0;
  const snowOn = weather.precip === 'snow' ? wI : 0;
  const dustOn = weather.precip === 'dust' ? wI : 0;
  rain.material.opacity = 0.55 * rainOn;
  snow.material.opacity = 0.95 * snowOn;
  dust.material.opacity = 0.75 * dustOn;
  rain.visible = rainOn > 0.02;
  snow.visible = snowOn > 0.02;
  dust.visible = dustOn > 0.02;
  // splashes fade out
  let anySplash = false;
  for (let i = 0; i < SPLASH_N; i++)
    if (splashLife[i] > 0) {
      anySplash = true;
      splashLife[i] -= dt;
      splashPos[i * 3 + 1] += dt * 1.2;
      if (splashLife[i] <= 0) splashPos[i * 3 + 1] = -999;
    }
  if (anySplash || rain.visible) splashGeo.attributes.position.needsUpdate = true;
  if (rain.visible) {
    const n = Math.floor(RAIN_N * rainOn);
    const w = weather.wind;
    for (let i = 0; i < RAIN_N; i++) {
      const o = i * 6;
      if (i >= n) {
        rainPos[o + 1] = rainPos[o + 4] = -999;
        continue;
      }
      let x = rainPos[o];
      let y = rainPos[o + 1];
      let z = rainPos[o + 2];
      y -= 22 * dt;
      x += w * dt;
      const tp = topAt(Math.floor(x), Math.floor(z));
      if (y > -100 && y < tp + 1 && Math.abs(x - c.x) < 16 && Math.abs(z - c.z) < 16 && Math.random() < 0.5)
        splash(x, tp + (getBlock(Math.floor(x), tp, Math.floor(z)) === B.water ? 0.9 : 1.02), z);
      if (y < c.y - 18 || Math.abs(x - c.x) > BOX || Math.abs(z - c.z) > BOX || y < tp + 1 || y < -100) {
        respawnDrop(rainPos, i, 6, c, y > -100 && Math.abs(x - c.x) <= BOX);
        x = rainPos[o];
        y = rainPos[o + 1];
        z = rainPos[o + 2];
        if (sheltered(x, y, z)) y = -999;
      }
      rainPos[o] = x;
      rainPos[o + 1] = y;
      rainPos[o + 2] = z;
      rainPos[o + 3] = x - w * 0.04;
      rainPos[o + 4] = y + 0.7;
      rainPos[o + 5] = z;
    }
    rainGeo.attributes.position.needsUpdate = true;
  }
  if (snow.visible) {
    const n = Math.floor(SNOW_N * snowOn);
    for (let i = 0; i < SNOW_N; i++) {
      const o = i * 3;
      if (i >= n) {
        snowPos[o + 1] = -999;
        continue;
      }
      snowPhase[i] += dt;
      let x = snowPos[o];
      let y = snowPos[o + 1];
      let z = snowPos[o + 2];
      y -= (2.2 + 4 * storm) * dt;
      x += (Math.sin(snowPhase[i] * 1.3 + i) * 0.8 + weather.wind * (0.3 + 2.5 * storm)) * dt;
      z += Math.cos(snowPhase[i] + i) * 0.6 * dt;
      if (y < c.y - 18 || Math.abs(x - c.x) > BOX || Math.abs(z - c.z) > BOX || sheltered(x, y, z) || y < -100) {
        respawnDrop(snowPos, i, 3, c, y > -100 && Math.abs(x - c.x) <= BOX);
        x = snowPos[o];
        y = snowPos[o + 1];
        z = snowPos[o + 2];
        if (sheltered(x, y, z)) y = -999;
      }
      snowPos[o] = x;
      snowPos[o + 1] = y;
      snowPos[o + 2] = z;
    }
    snowGeo.attributes.position.needsUpdate = true;
  }
  if (dust.visible) {
    // sand blows sideways with the wind
    const n = Math.floor(DUST_N * dustOn);
    const ws = Math.sign(weather.wind) * (6 + 3 * storm) + weather.wind;
    for (let i = 0; i < DUST_N; i++) {
      const o = i * 3;
      if (i >= n) {
        dustPos[o + 1] = -999;
        continue;
      }
      let x = dustPos[o];
      let y = dustPos[o + 1];
      let z = dustPos[o + 2];
      x += ws * dt * (0.7 + (i % 5) * 0.12);
      y += Math.sin(shaderTime.value * 3 + i) * 0.8 * dt;
      z += Math.sin(shaderTime.value + i * 0.7) * 1.2 * dt;
      if (Math.abs(x - c.x) > BOX || Math.abs(z - c.z) > BOX || Math.abs(y - c.y) > 10 || y < -100) {
        x = c.x + (y < -100 ? Math.random() * 2 - 1 : -Math.sign(ws)) * BOX * (0.6 + Math.random() * 0.4);
        z = c.z + (Math.random() * 2 - 1) * BOX;
        y = c.y + (Math.random() * 2 - 1) * 8;
      }
      dustPos[o] = x;
      dustPos[o + 1] = y;
      dustPos[o + 2] = z;
    }
    dustGeo.attributes.position.needsUpdate = true;
  }
  // wind strength drives plant sway and water waves
  windAmp.value = lerp(
    windAmp.value,
    0.035 + 0.07 * wI + 0.08 * storm + 0.13 * weather.gust * (0.75 + 0.25 * Math.sin(shaderTime.value * 0.9)),
    Math.min(1, dt),
  );
  waveAmp.value = lerp(waveAmp.value, 0.025 + 0.05 * wI + 0.04 * storm + 0.05 * weather.gust, Math.min(1, dt));
  skyLights(dt, rainOn);
  // lightning
  boltLife -= dt;
  bolt.visible = boltLife > 0;
  if (weather.storminess > 0.6 && (G.state === 'playing' || G.state === 'inventory' || G.state === 'console')) {
    weather.boltT -= dt;
    if (weather.boltT <= 0) {
      weather.boltT = 4 + Math.random() * 12;
      strike();
    }
  }
  updateSound(rainOn, Math.max(dustOn, snowOn * storm, storm * 0.6, wI * 0.25, weather.gust * 0.75));
}

// A rainbow across from the sun when it comes out after rain, and now and then a shooting star on a clear night
const BANDS = ['#d8505a', '#e8924a', '#f0d25a', '#6cc070', '#5aa0e0', '#6a6cd0', '#9a64c8'];

const bow = (() => {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 64;
  const g = c.getContext('2d');
  for (let y = 0; y < 64; y++)
    for (let x = 0; x < 128; x++) {
      const k = Math.floor((62.5 - Math.hypot(x - 63.5, 63.5 - y)) / 1.4);
      if (k >= 0 && k < 7) {
        g.fillStyle = BANDS[k];
        g.fillRect(x, y, 1, 1);
      }
    }
  const t = new THREE.CanvasTexture(c);
  t.magFilter = t.minFilter = THREE.NearestFilter;
  t.generateMipmaps = false;
  t.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(520, 260),
    new THREE.MeshBasicMaterial({
      map: t,
      transparent: true,
      opacity: 0,
      fog: false,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
  );
  m.renderOrder = -8;
  m.frustumCulled = false;
  m.visible = false;
  scene.add(m);
  return m;
})();

const star = new THREE.Line(
  new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(6), 3)),
  new THREE.LineBasicMaterial({ color: 0xf4f6ff, transparent: true, opacity: 0, fog: false, depthWrite: false }),
);

star.frustumCulled = false;
star.visible = false;
star.renderOrder = -8;
scene.add(star);
let starT = 12;
let starAt = null;

function skyLights(dt, rainOn) {
  const a = G.dayTime * Math.PI * 2;
  const up = Math.sin(a);
  const c = camera.position;
  weather.rained = rainOn > 0.6 ? 70 : Math.max(0, weather.rained - dt);
  const want =
    weather.rained > 0 && rainOn < 0.5 && up > 0.08 && up < 0.8 && weather.grey < 0.75
      ? 0.42 * Math.min(1, weather.rained / 15) * (1 - weather.grey)
      : 0;
  bow.material.opacity = lerp(bow.material.opacity, want, Math.min(1, dt * 0.5));
  bow.visible = bow.material.opacity > 0.01;
  if (bow.visible) {
    bow.position.set(c.x - Math.sign(Math.cos(a)) * 400, c.y + 105 - up * 110, c.z - 60);
    bow.lookAt(c.x, bow.position.y, c.z);
  }
  starT -= dt;
  const dark = up < -0.25 && weather.grey < 0.3;
  if (starT <= 0) {
    starT = 12 + Math.random() * 30;
    if (dark) {
      const h = Math.random() * 6.28;
      const e = 0.5 + Math.random() * 0.6;
      const d = Math.random() * 6.28;
      starAt = {
        t: 0,
        x: Math.cos(h) * Math.cos(e) * 400,
        y: Math.sin(e) * 400,
        z: Math.sin(h) * Math.cos(e) * 400,
        vx: Math.cos(d) * 260,
        vy: -110,
        vz: Math.sin(d) * 260,
      };
    }
  }
  star.visible = !!starAt;
  if (!starAt) return;
  const s = starAt;
  const p = star.geometry.attributes.position;
  s.t += dt;
  if (s.t > 0.7) {
    starAt = null;
    star.visible = false;
    return;
  }
  const h = s.t;
  const b = Math.max(0, s.t - 0.16);
  p.setXYZ(0, c.x + s.x + s.vx * h, c.y + s.y + s.vy * h, c.z + s.z + s.vz * h);
  p.setXYZ(1, c.x + s.x + s.vx * b, c.y + s.y + s.vy * b, c.z + s.z + s.vz * b);
  p.needsUpdate = true;
  star.material.opacity = Math.sin(Math.min(1, s.t / 0.7) * Math.PI);
}

function strike() {
  const c = camera.position;
  const ang = Math.random() * Math.PI * 2;
  const dist = 20 + Math.random() * 70;
  const x = Math.floor(c.x + Math.cos(ang) * dist);
  const z = Math.floor(c.z + Math.sin(ang) * dist);
  const ground = topAt(x, z) + 1;
  const pts = [];
  let px = x + 0.5;
  let pz = z + 0.5;
  for (let y = CLOUD_Y; y > ground; y -= 3 + Math.random() * 4) {
    pts.push(px, y, pz);
    px += (Math.random() - 0.5) * 3;
    pz += (Math.random() - 0.5) * 3;
  }
  pts.push(x + 0.5, ground, z + 0.5);
  bolt.geometry.dispose();
  bolt.geometry = new THREE.BufferGeometry();
  bolt.geometry.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  boltLife = 0.18;
  G.flash = 1;
  thunder(dist / 60, 1 - dist / 120);
}

// Sound: synthesised noise, no audio files. Starts on the first click.
let audio = null;
let master = null; // every sound goes through here
let rainGain = null;
let windGain = null;
let noiseBuf = null;

export function initAudio() {
  if (audio) {
    if (audio.state === 'suspended') audio.resume();
    return;
  }
  try {
    audio = new (window.AudioContext || window.webkitAudioContext)();
    master = audio.createGain();
    master.gain.value = G.volume;
    master.connect(audio.destination);
    noiseBuf = audio.createBuffer(1, audio.sampleRate * 2, audio.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const src = audio.createBufferSource();
    src.buffer = noiseBuf;
    src.loop = true;
    const bp = audio.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = 1400;
    bp.Q.value = 0.5;
    rainGain = audio.createGain();
    rainGain.gain.value = 0;
    src.connect(bp).connect(rainGain).connect(master);
    src.start();
    const src2 = audio.createBufferSource();
    src2.buffer = noiseBuf;
    src2.loop = true;
    src2.playbackRate.value = 0.7;
    const lp = audio.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 420;
    windGain = audio.createGain();
    windGain.gain.value = 0;
    src2.connect(lp).connect(windGain).connect(master);
    src2.start();
  } catch (e) {
    audio = null;
  }
}

/** As loud as the slider says. */
export const setVolume = () => {
  if (master) master.gain.value = G.volume;
};

/** What the other sounds are made with (sounds.js), or null while there's nothing to be heard. */
export const sound = () =>
  audio && audio.state === 'running' && G.state !== 'title' && G.state !== 'paused'
    ? { audio, out: master, noise: noiseBuf }
    : null;

function updateSound(rainOn, windOn) {
  if (!audio || !rainGain) return;
  const live = G.state !== 'title' && G.state !== 'paused';
  windGain.gain.setTargetAtTime(
    live ? windOn * (1 - weather.deep) * 0.22 * (0.8 + 0.2 * Math.sin(shaderTime.value * 0.7)) : 0,
    audio.currentTime,
    0.6,
  );
  const sheltering = topAt(Math.floor(camera.position.x), Math.floor(camera.position.z)) > camera.position.y;
  const target =
    G.state !== 'title' && G.state !== 'paused' ? rainOn * (1 - weather.deep) * (sheltering ? 0.05 : 0.14) : 0;
  rainGain.gain.setTargetAtTime(target, audio.currentTime, 0.4);
}

/** A short, soft click for buttons. */
export function uiClick() {
  if (!audio) return;
  const t = audio.currentTime;
  const o = audio.createOscillator();
  const g = audio.createGain();
  o.type = 'square';
  o.frequency.setValueAtTime(520, t);
  o.frequency.exponentialRampToValueAtTime(260, t + 0.05);
  g.gain.setValueAtTime(0.05, t);
  g.gain.exponentialRampToValueAtTime(0.0005, t + 0.07);
  o.connect(g).connect(master);
  o.start(t);
  o.stop(t + 0.08);
}

function thunder(delay, vol) {
  if (!audio) return;
  const t = audio.currentTime + Math.max(0, delay);
  const src = audio.createBufferSource();
  src.buffer = noiseBuf;
  src.loop = true;
  const lp = audio.createBiquadFilter();
  lp.type = 'lowpass';
  lp.frequency.value = weather.deep > 0.5 ? 90 : 220;
  vol *= 1 - 0.75 * weather.deep;
  const g = audio.createGain();
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(0.9 * Math.max(weather.deep > 0.5 ? 0.04 : 0.2, vol), t + 0.06);
  g.gain.exponentialRampToValueAtTime(0.001, t + 3.5);
  src.connect(lp).connect(g).connect(master);
  src.start(t);
  src.stop(t + 3.6);
}
