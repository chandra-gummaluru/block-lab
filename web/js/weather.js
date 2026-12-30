// Weather is world-wide; what falls depends on the biome you're in (none in deserts, snow when cold or high up).
import { G } from './state.js';
import { snowsHere } from './seasons.js';
import './render.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { B, SEA, biomeAtPos, columnInfo, getBlock, lerp, rand, topAt } from './engine.js';
import { CLOUD_Y, camera, dayU, renderer, scene, shaderTime, waveAmp, windAmp } from './render.js';

import { toast } from './ui.js';

// How each kind of weather looks: wet (how hard it rains), grey (how overcast it is), mist, storm, gust (how much the wind
// blows). Two numbers are for when it's at its lightest and at its worst (weather.force)
const KINDS = {
  clear: {},
  cloudy: { grey: [0.6, 0.85] },
  windy: { grey: 0.15, gust: [0.5, 1.2] },
  fog: { grey: 0.5, mist: [0.5, 1] },
  drizzle: { wet: [0.2, 0.42], grey: 0.8, mist: 0.2 },
  rain: { wet: [0.55, 1], grey: [0.9, 1], gust: [0, 0.3] },
  storm: { wet: [0.88, 1], grey: 1, storm: [0.35, 1], gust: [0.4, 1] },
};
const part = k => {
  const v = KINDS[weather.type]?.[k] || 0;
  return v.length ? lerp(v[0], v[1], weather.force) : v;
};

const PARTS = { wet: 'intensity', grey: 'grey', mist: 'mist', gust: 'gust', storm: 'storminess' };

export const weather = {
  type: 'clear',
  force: 0.5, // how hard, 0 to 1, for its kind (the server says)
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

/** Which of three, for how hard it is. */
const grade = (light, usual, heavy) => (weather.force < 0.33 ? light : weather.force > 0.75 ? heavy : usual);

export function weatherLabel() {
  const t = weather.type;
  if (t === 'clear') return weather.intensity > 0.3 ? 'Clearing up' : 'Clear';
  if (t === 'windy') return grade('Breezy', 'Windy', 'Gale');
  if (t === 'fog') return grade('Mist', 'Fog', 'Thick fog');
  if (!KINDS[t]?.wet) return WEATHER_NAMES[t];
  return {
    rain:
      t === 'storm'
        ? grade('Thunderstorm', 'Thunderstorm', 'Severe thunderstorm')
        : t === 'rain'
          ? grade('Light rain', 'Rain', 'Heavy rain')
          : 'Drizzle',
    snow:
      t === 'storm'
        ? grade('Snowstorm', 'Blizzard', 'Severe blizzard')
        : t === 'rain'
          ? grade('Snow', 'Snow', 'Heavy snow')
          : 'Light snow',
    dust: t === 'storm' ? 'Severe sandstorm' : 'Sandstorm',
    none: 'Overcast, dry',
  }[weather.precip];
}

/** Everything as it is once the weather has settled in, with nothing left of the weather before. */
export function settle() {
  for (const [k, p] of Object.entries(PARTS)) weather[p] = part(k);
}

export function setWeather(type, force = 0.5) {
  if (!KINDS[type]) type = 'clear';
  weather.force = force;
  weather.type = type;
  weather.wind =
    (rand() < 0.5 ? -1 : 1) *
    (type === 'storm' ? 3 + rand() * 3 : type === 'windy' ? 4 + rand() * 2 : type === 'fog' ? 0.2 : 0.5 + rand() * 2.5);
  weather.boltT = 3 + rand() * 6;
  if (G.state === 'playing')
    toast(
      KINDS[type].wet && (weather.cold || weather.precip === 'snow')
        ? type === 'storm'
          ? grade('A snowstorm is coming', 'A blizzard is rolling in', 'A severe blizzard is rolling in')
          : "It's starting to snow"
        : SAYS[type],
    );
}

const RAIN_N = 24000;
// flakes round you: a few when it snows a little, and a blizzard has all of them
const SNOW_N = 42000;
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

// The graphics card moves the rain and the snow: each drop and flake has a place in a box that repeats, and goes with the
// wind (uGone is how far it has blown). What's under a roof, or in the ground, is left out: uTops is how high the land is
// round you.
const TOPS = 64;
const BOX_GL = 'const vec3 box = vec3(40.0, 26.0, 40.0);';
const TOP_GL = `float top = texture2D(uTops, (floor(p.xz) + 0.5) / ${TOPS.toFixed(1)}).r * 255.0;`;
const tops = new Uint8Array(TOPS * TOPS);
const topsTex = new THREE.DataTexture(tops, TOPS, TOPS, THREE.RedFormat, THREE.UnsignedByteType);
topsTex.magFilter = topsTex.minFilter = THREE.NearestFilter;
topsTex.wrapS = topsTex.wrapT = THREE.RepeatWrapping;
topsTex.unpackAlignment = 1;

// what the flakes look like from close by, in squares; farther off they're specks
const FLAKES = [
  ['...#...', '.#.#.#.', '..###..', '#######', '..###..', '.#.#.#.', '...#...'],
  ['..#.#..', '...#...', '#..#..#', '.#####.', '#..#..#', '...#...', '..#.#..'],
  ['.......', '..#.#..', '.##.##.', '...#...', '.##.##.', '..#.#..', '.......'],
  ['...#...', '..#.#..', '.#.#.#.', '#.###.#', '.#.#.#.', '..#.#..', '...#...'],
  ['.......', '...#...', '...#...', '.#####.', '...#...', '...#...', '.......'],
  ['.......', '.......', '..#.#..', '...#...', '..#.#..', '.......', '.......'],
];
const flakeTex = new THREE.DataTexture(
  Uint8Array.from({ length: 48 * 8 }, (_, i) => (FLAKES[(i % 48) >> 3][(i / 48) | 0]?.[i & 7] === '#' ? 255 : 0)),
  48,
  8,
  THREE.RedFormat,
  THREE.UnsignedByteType,
);
flakeTex.magFilter = flakeTex.minFilter = THREE.NearestFilter;
flakeTex.unpackAlignment = 1;
flakeTex.needsUpdate = true;

const snowU = {
  uGone: { value: new THREE.Vector3() },
  uFlakes: { value: flakeTex },
  uTime: shaderTime,
  uTops: { value: topsTex },
  uSize: { value: 400 },
  uAlpha: { value: 0 },
  uDay: dayU,
};

const snowGeo = new THREE.BufferGeometry();
snowGeo.setAttribute(
  'position',
  new THREE.BufferAttribute(
    Float32Array.from({ length: SNOW_N * 3 }, () => Math.random()),
    3,
  ),
);

export const snow = new THREE.Points(
  snowGeo,
  new THREE.ShaderMaterial({
    uniforms: snowU,
    transparent: true,
    depthWrite: false,
    vertexShader: `uniform vec3 uGone; uniform float uTime, uSize; uniform sampler2D uTops;
      varying float vFade, vKind, vWide;
      void main() {
        ${BOX_GL}
        float own = fract(position.x * 91.7 + position.z * 37.3);
        vec3 p = position * box + uGone * (0.75 + 0.5 * own);
        p.x += sin(uTime * 1.3 + own * 40.0) * 0.5; p.z += cos(uTime + own * 60.0) * 0.45;      // they waver as they come down
        p = mod(p - cameraPosition + box * 0.5, box) - box * 0.5 + cameraPosition;
        ${TOP_GL}
        vec4 at = projectionMatrix * viewMatrix * vec4(p, 1.0);
        gl_Position = p.y < top + 1.0 ? vec4(2.0, 2.0, 2.0, 1.0) : at;
        // whole squares, so that every one of them keeps its shape
        float across = uSize * (0.12 + 0.13 * fract(own * 7.0)) / max(1.2, at.w);
        vWide = across < 5.5 ? 0.0 : 7.0 * max(1.0, floor(across / 7.0 + 0.5));
        gl_PointSize = vWide > 0.0 ? vWide : clamp(across * 0.7, 2.0, 4.0);
        vKind = floor(fract(own * 53.0) * ${FLAKES.length}.0);
        vFade = smoothstep(0.7, 2.0, at.w) * (1.0 - smoothstep(box.x * 0.36, box.x * 0.5, length(p.xz - cameraPosition.xz)));
      }`,
    fragmentShader: `uniform float uAlpha, uDay; uniform sampler2D uFlakes; varying float vFade, vKind, vWide;
      void main() {
        if (vWide > 0.0) {
          vec2 c = min(floor(gl_PointCoord * 7.0), 6.0);
          if (texture2D(uFlakes, (vec2(vKind * 8.0, 0.0) + c + 0.5) / vec2(48.0, 8.0)).r < 0.5) discard;
        }
        gl_FragColor = vec4(vec3(0.96, 0.98, 1.0) * (0.22 + 0.78 * uDay), uAlpha * vFade * 0.95);
        #include <colorspace_fragment>
      }`,
  }),
);

const rainU = {
  uGone: { value: new THREE.Vector3() },
  uBlows: { value: new THREE.Vector3() }, // how fast, for how a drop leans
  uTops: snowU.uTops,
  uSize: snowU.uSize,
  uAlpha: { value: 0 },
  uDay: dayU,
};

const rainGeo = new THREE.BufferGeometry();
rainGeo.setAttribute(
  'position',
  new THREE.BufferAttribute(
    Float32Array.from({ length: RAIN_N * 3 }, () => Math.random()),
    3,
  ),
);

export const rain = new THREE.Points(
  rainGeo,
  new THREE.ShaderMaterial({
    uniforms: rainU,
    transparent: true,
    depthWrite: false,
    vertexShader: `uniform vec3 uGone, uBlows; uniform float uSize; uniform sampler2D uTops;
      varying vec2 vLine; varying float vFade, vWide;
      void main() {
        ${BOX_GL}
        float own = fract(position.x * 91.7 + position.z * 37.3);
        vec3 p = mod(position * box + uGone * (0.9 + 0.2 * own) - cameraPosition + box * 0.5, box) - box * 0.5 + cameraPosition;
        ${TOP_GL}
        vec4 at = projectionMatrix * viewMatrix * vec4(p, 1.0);
        vec4 was = projectionMatrix * viewMatrix * vec4(p - uBlows * (0.022 + 0.016 * own), 1.0);
        gl_Position = p.y < top + 1.0 || was.w < 0.3 ? vec4(2.0, 2.0, 2.0, 1.0) : at;
        // a streak from where it was to where it is, a square or two wide
        float wide = clamp(uSize * 0.022 / max(1.0, at.w), 1.5, 5.0);
        vec2 line = (at.xy / at.w - was.xy / was.w) * uSize * vec2(1.0 / projectionMatrix[0][0], 1.0 / projectionMatrix[1][1]);
        gl_PointSize = min(200.0, wide + 2.0 * length(line));
        vLine = line * 2.0 / gl_PointSize; vWide = wide / gl_PointSize;
        vFade = smoothstep(1.0, 2.5, at.w) * (1.0 - smoothstep(box.x * 0.36, box.x * 0.5, length(p.xz - cameraPosition.xz)));
      }`,
    fragmentShader: `uniform float uAlpha, uDay; varying vec2 vLine; varying float vFade, vWide;
      void main() {
        vec2 q = vec2(gl_PointCoord.x - 0.5, 0.5 - gl_PointCoord.y);
        float l = max(length(vLine), 0.001); vec2 n = vLine / l;
        if (abs(dot(q, vec2(-n.y, n.x))) > vWide * 0.5 || abs(dot(q, n)) > l * 0.25 + vWide * 0.5) discard;
        gl_FragColor = vec4(vec3(0.52, 0.64, 0.8) * (0.25 + 0.75 * uDay), uAlpha * vFade);
        #include <colorspace_fragment>
      }`,
  }),
);

rain.frustumCulled = snow.frustumCulled = false;
scene.add(rain, snow);

const blows = new THREE.Vector3(); // how fast the snow goes, and where to
let topsAt = '';
let topsIn = 0;
/** The land's height round you, for the snow: each column at its place in a square that repeats. */
function lookUp(dt, c) {
  const x0 = Math.floor(c.x) - TOPS / 2;
  const z0 = Math.floor(c.z) - TOPS / 2;
  const here = `${x0 >> 2},${z0 >> 2}`;
  if ((topsIn -= dt) > 0 && here === topsAt) return;
  topsAt = here;
  topsIn = 1;
  for (let z = z0; z < z0 + TOPS; z++)
    for (let x = x0; x < x0 + TOPS; x++) tops[(x & (TOPS - 1)) + (z & (TOPS - 1)) * TOPS] = topAt(x, z);
  topsTex.needsUpdate = true;
}

export const bolt = new THREE.Line(
  new THREE.BufferGeometry(),
  new THREE.LineBasicMaterial({ color: 0xf4f6ff, fog: false }),
);

bolt.visible = false;
bolt.frustumCulled = false;
scene.add(bolt);
let boltLife = 0;

// runs every frame; only visuals and sound
export function updateWeather(dt) {
  for (const [k, p] of Object.entries(PARTS))
    weather[p] = lerp(weather[p], part(k), Math.min(1, dt * (k === 'mist' ? 0.12 : 0.25)));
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
  rainU.uAlpha.value = Math.min(0.6, 1.2 * rainOn);
  snowU.uAlpha.value = Math.min(1, 1.6 * snowOn);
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
  if (rain.visible || snow.visible) {
    lookUp(dt, c);
    snowU.uSize.value = renderer.domElement.height * 0.5 * camera.projectionMatrix.elements[5];
  }
  // it all comes in gusts when it storms
  const t = shaderTime.value;
  const gust = 1 + storm * (0.35 * Math.sin(t * 0.7) + 0.25 * Math.sin(t * 1.9 + 1));
  if (rain.visible) {
    rainGeo.setDrawRange(0, Math.floor(RAIN_N * Math.min(1, rainOn ** 1.6 * (0.42 + 0.58 * storm))));
    rainU.uBlows.value.set(weather.wind * (0.6 + 0.9 * storm) * gust, -21, weather.wind * 0.3 * storm);
    rainU.uGone.value.addScaledVector(rainU.uBlows.value, dt);
    // where they land
    for (let k = 900 * dt * rainOn * (0.4 + 0.6 * storm); k > 0; k--) {
      if (Math.random() > k) break;
      const x = c.x + (Math.random() * 2 - 1) * 15;
      const z = c.z + (Math.random() * 2 - 1) * 15;
      const tp = topAt(Math.floor(x), Math.floor(z));
      splash(x, tp + (getBlock(Math.floor(x), tp, Math.floor(z)) === B.water ? 0.9 : 1.02), z);
    }
  }
  if (snow.visible) {
    snowGeo.setDrawRange(0, Math.floor(SNOW_N * Math.min(1, snowOn ** 1.7 * (0.46 + 0.54 * storm))));
    // a blizzard is nearly sideways
    blows.set(
      weather.wind * (0.3 + 2.6 * storm) * gust,
      -(2.2 + 4.2 * storm),
      weather.wind * 0.9 * storm * Math.sin(t * 0.13),
    );
    snowU.uGone.value.addScaledVector(blows, dt);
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
  // (no lightning in a blizzard or a sandstorm)
  if (
    weather.storminess > 0.25 &&
    weather.precip === 'rain' &&
    (G.state === 'playing' || G.state === 'inventory' || G.state === 'console')
  ) {
    weather.boltT -= dt;
    if (weather.boltT <= 0) {
      weather.boltT = (4 + Math.random() * 12) / (0.35 + storm * 0.9);
      strike();
    }
  }
  updateSound(rainOn, Math.max(dustOn, 1.5 * snowOn * storm, storm * 0.6, wI * 0.25, weather.gust * 0.75));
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
