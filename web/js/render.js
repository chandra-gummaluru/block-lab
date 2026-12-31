// Rendering: the three.js scene, block materials and their shaders (wind, waves, torch light, sky light), sky dome,
// sun, moon, clouds, day/night.
import { G } from './state.js';
import './meshing.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { BLOCKS, CHUNK, HEIGHT, chunks, columnInfo, mulberry32, smooth } from './engine.js';
import { CELL, COLS, GUT, atlas, atlasCanvas } from './textures.js';
import {
  ICE_MOVE,
  ICE_PAINT,
  SEASON_COLOURS,
  SEASON_MOVE,
  SEASON_PAINT,
  SEASON_VERTEX,
  change,
  season,
  seasonU,
} from './seasons.js';

import { weather } from './weather.js';
import { player } from './player.js';

export const canvas = document.getElementById('c');
export const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
// a pixel-art game needs no extra screen resolution: high-DPI screens would draw up to 4x the pixels
renderer.setPixelRatio(1);
atlas.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
export const scene = new THREE.Scene();
export const camera = new THREE.PerspectiveCamera(75, 1, 0.05, 900);
camera.rotation.order = 'YXZ';
scene.fog = new THREE.Fog(0x87ceeb, 40, 80);

export const solidMat = new THREE.MeshBasicMaterial({
  map: atlas,
  vertexColors: true,
  alphaTest: 0.5,
  side: THREE.FrontSide,
});

// the same, for pieces of the world no torch or lamp reaches: nothing to work out for each pixel (see litChunks)
export const shadeMat = solidMat.clone();

export const waterMat = new THREE.MeshBasicMaterial({
  map: atlas,
  vertexColors: true,
  transparent: true,
  opacity: 0.8,
  depthWrite: false,
  side: THREE.DoubleSide,
});

// Wind and waves: vertices with a "sway" weight are moved in the vertex shader (plants, leaves, water surface)
export const shaderTime = { value: 0 };
export const windAmp = { value: 0.04 };
export const waveAmp = { value: 0.025 };
// Light: daylight scales everything; up to MAX_LIGHTS nearby torches and fires add warm light on top
export const SKY_MIN = 0.28; // daylight left in places that see no sky (deep shade, caves)
export const MAX_LIGHTS = 16;
export const lightU = { value: Array.from({ length: MAX_LIGHTS }, () => new THREE.Vector4()) };
export const lightCountU = { value: 0 };
export const dayU = { value: 1 };
const FLOW = ((0.5 * 16) / atlasCanvas.width).toFixed(8); // half a tile, as part of the whole atlas

/** The end of a fragment shader: daylight, less of it where little sky is seen, and the warm light of what burns nearby. */
const lightOn = lamps => `
      float tl = 0.0;
      ${
        lamps
          ? `float near = 1.0;      // the nearest light, as part of its reach, squared (w: 1 / reach squared)
      for (int i = 0; i < ${MAX_LIGHTS}; i++) { if (i >= uLightCount) break; vec3 to = vWorld - uLights[i].xyz; near = min(near, dot(to, to) * uLights[i].w); }
      tl = 1.0 - sqrt(near); tl = tl * tl * (3.0 - 2.0 * tl);`
          : ''
      }
      float lit = uDay * mix(${SKY_MIN.toFixed(2)}, 1.0, vSky * vSky * (3.0 - 2.0 * vSky));   // shaded places get less daylight
      outgoingLight *= vec3(lit) + vec3(1.0, 0.8, 0.55) * tl * (1.05 - lit);`;

const LIGHTS = `uniform vec4 uLights[${MAX_LIGHTS}];\nuniform int uLightCount;\nuniform float uDay;\nvarying vec3 vWorld;\n`;

/** For a picture that hangs on something (a map, the words on a sign): as light or dark as the wall there. sky: how much of the sky it gets. */
export function hungUp(mat, sky) {
  mat.customProgramCacheKey = () => 'hung';
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, { uLights: lightU, uLightCount: lightCountU, uDay: dayU, uSky: { value: sky } });
    sh.fragmentShader = `${LIGHTS}uniform float uSky;\n#define vSky uSky\n${sh.fragmentShader.replace(
      '#include <opaque_fragment>',
      `${lightOn(true)}\n#include <opaque_fragment>`,
    )}`;
    sh.vertexShader = `varying vec3 vWorld;\n${sh.vertexShader.replace(
      '#include <project_vertex>',
      '#include <project_vertex>\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;',
    )}`;
  };
  return mat;
}

export function addSway(mat, body, lamps = true) {
  mat.customProgramCacheKey = () => `${body} ${lamps}`;
  mat.onBeforeCompile = sh => {
    sh.uniforms.uTime = shaderTime;
    sh.uniforms.uAmp = body === 'wave' ? waveAmp : windAmp;
    sh.uniforms.uLights = lightU;
    sh.uniforms.uLightCount = lightCountU;
    sh.uniforms.uDay = dayU;
    const wind = body === 'wind';
    Object.assign(sh.uniforms, { uSeasonOn: seasonU.on, uLeaves: seasonU.leaves, uGround: seasonU.ground });
    if (!wind) sh.uniforms.uHole = seasonU.hole;
    if (wind)
      Object.assign(sh.uniforms, {
        uTiles: { value: [COLS, atlasCanvas.height / CELL] },
        uCell: { value: [CELL, GUT] },
      });
    sh.fragmentShader =
      `${LIGHTS}varying float vSky;\n` +
      SEASON_COLOURS +
      (wind ? '' : 'uniform vec3 uHole;\n') +
      sh.fragmentShader
        .replace('#include <alphatest_fragment>', `${wind ? SEASON_PAINT : ICE_PAINT}\n#include <alphatest_fragment>`)
        .replace(
          '#include <opaque_fragment>',
          `${lightOn(lamps)}
      #include <opaque_fragment>`,
        );
    sh.vertexShader =
      'varying vec3 vWorld;\nattribute float sky;\nvarying float vSky;\n' +
      sh.vertexShader.replace(
        '#include <project_vertex>',
        '#include <project_vertex>\n      vWorld = (modelMatrix * vec4(transformed, 1.0)).xyz; vSky = sky;',
      );
    sh.vertexShader =
      `attribute float sway;\nuniform float uTime;\nuniform float uAmp;\n${SEASON_VERTEX}varying float vBright;\n` +
      sh.vertexShader.replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
      ${wind ? SEASON_MOVE : ICE_MOVE} vBright = look.w;
      if (sway < 0.0) vMapUv.x -= fract(uTime * (sway < -1.5 ? 3.0 : 1.1)) * ${FLOW};   // water running through a pipe, or (three times a second) a conveyor belt: its picture repeats every half tile, and moves along
      if (sway > 0.0) {
        vec3 wp = (modelMatrix * vec4(transformed, 1.0)).xyz;
        ${
          body === 'wave'
            ? 'transformed.y += (sin(uTime * 1.7 + wp.x * 0.8 + wp.z * 0.55) + sin(uTime * 2.3 - wp.x * 0.45 + wp.z * 0.9)) * 0.5 * sway * uAmp * still;'
            : 'float ph = uTime * 2.2 + wp.x * 0.37 + wp.z * 0.23 + wp.y * 0.1; transformed.x += (sin(ph) + 0.4 * sin(ph * 2.7)) * sway * uAmp; transformed.z += cos(ph * 0.83) * sway * uAmp * 0.6;'
        }
      }`,
      );
  };
}

addSway(solidMat, 'wind');
addSway(shadeMat, 'wind', false);
addSway(waterMat, 'wave');
export const lights = new Map(); // "x,y,z" -> [cx, cy, cz, radius] for every light-giving block that is loaded

export function trackLight(x, y, z, id) {
  const k = x + ',' + y + ',' + z;
  const r = BLOCKS[id].light;
  if (r) lights.set(k, [x + 0.5, y + 0.5, z + 0.5, r]);
  else lights.delete(k);
}

export const lightAt = (x, y, z, f = 1) => {
  for (const l of lights.values()) {
    const dx = l[0] - x;
    const dy = l[1] - y;
    const dz = l[2] - z;
    if (dx * dx + dy * dy + dz * dz < (l[3] * f) ** 2) return l;
  }
  return null;
};

/** Only the chunks a light reaches are drawn with the lights. */
function litChunks(list) {
  for (const ch of chunks.values()) {
    if (!ch.mesh) continue;
    const x0 = ch.cx * CHUNK;
    const z0 = ch.cz * CHUNK;
    let lit = false;
    for (const [, [x, , z, r]] of list) {
      const dx = Math.max(x0 - x, 0, x - x0 - CHUNK);
      const dz = Math.max(z0 - z, 0, z - z0 - CHUNK);
      if (dx * dx + dz * dz < r * r) {
        lit = true;
        break;
      }
    }
    ch.mesh.material = lit ? solidMat : shadeMat;
  }
}

/** The other players who carry a burning torch: id -> where they are (net.js). */
export const carried = new Map();

export function updateLightUniforms() {
  const c = camera.position;
  const list = [];
  for (const l of lights.values()) {
    const d = (l[0] - c.x) ** 2 + (l[1] - c.y) ** 2 + (l[2] - c.z) ** 2;
    if (d < 70 * 70) list.push([d, l]);
  }
  // a torch in hand lights your way, and that of anyone with you
  if (G.torch && G.state !== 'title')
    list.push([
      0,
      [
        player.pos.x,
        player.pos.y + 1.2,
        player.pos.z,
        11 * (0.4 + 0.6 * G.torch) + 0.25 * Math.sin(shaderTime.value * 9) * Math.sin(shaderTime.value * 5.3),
      ],
    ]);
  for (const p of carried.values()) {
    const d = p.distanceToSquared(c);
    if (d < 70 * 70) list.push([d * 0.05, [p.x, p.y + 1.2, p.z, 11]]);
  }
  list.sort((a, b) => a[0] - b[0]);
  const near = list.slice(0, MAX_LIGHTS);
  near.forEach(([, [x, y, z, r]], i) => lightU.value[i].set(x, y, z, 1 / (r * r)));
  lightCountU.value = near.length;
  litChunks(near);
}

// Sky dome: a gradient from a deep zenith to a warm, hazy horizon, with a soft glow around the sun
const skyU = {
  top: { value: new THREE.Color() },
  horizon: { value: new THREE.Color() },
  ground: { value: new THREE.Color() },
  sunDir: { value: new THREE.Vector3(0, 1, 0) },
  glow: { value: new THREE.Color() },
  aurora: { value: 0 },
  uTime: shaderTime,
};

const skyDome = new THREE.Mesh(
  new THREE.SphereGeometry(600, 32, 16),
  new THREE.ShaderMaterial({
    uniforms: skyU,
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    vertexShader:
      'varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `uniform vec3 top; uniform vec3 horizon; uniform vec3 ground; uniform vec3 sunDir; uniform vec3 glow; uniform float aurora; uniform float uTime; varying vec3 vDir;
    float rnd1(float x) { return fract(sin(x * 127.1) * 43758.5); }
    float soft(float x) { float i = floor(x), f = fract(x); return mix(rnd1(i), rnd1(i + 1.0), f * f * (3.0 - 2.0 * f)); }
    void main() {
      float h = vDir.y;
      vec3 c = h > 0.0 ? mix(horizon, top, pow(h, 0.55)) : mix(horizon, ground, clamp(-h * 4.0, 0.0, 1.0));
      float s = max(dot(normalize(vDir), sunDir), 0.0);
      c += glow * (pow(s, 6.0) * 0.35 + pow(s, 60.0) * 0.6);
      if (aurora > 0.01 && h > 0.0) {      // the northern lights: curtains hanging over the north, in the moon's pixels
        float az = floor(atan(vDir.x, -vDir.z) * 70.0) / 70.0, up = floor(asin(h) * 70.0) / 70.0;
        float north = smoothstep(1.7, 0.5, abs(az));
        for (int k = 0; k < 3; k++) {
          float n = float(k), low = 0.2 + 0.17 * n + 0.07 * sin(az * 2.6 + uTime * 0.05 + n * 2.1) + 0.03 * sin(az * 7.0 - uTime * 0.09 + n);
          float t = (up - low) / (0.3 + 0.12 * soft(az * 3.0 + uTime * 0.07 + n * 9.0));
          if (t < 0.0 || t > 1.0) continue;
          float ray = 0.35 + 0.65 * soft(az * 26.0 + n * 31.0 + uTime * 0.35) * soft(az * 5.0 - uTime * 0.11 + n * 17.0) * 1.6;
          float glows = pow(1.0 - t, 1.6) * smoothstep(0.0, 0.1, t) * ray * north;
          c += mix(vec3(0.1, 0.85, 0.42), vec3(0.45, 0.18, 0.75), smoothstep(0.15, 0.75, t)) * floor(glows * 7.0 + 0.5) / 7.0 * aurora * (0.5 - 0.1 * n);
        }
      }
      gl_FragColor = vec4(c, 1.0);
      #include <colorspace_fragment>
    }`,
  }),
);

skyDome.renderOrder = -10;
skyDome.frustumCulled = false;
scene.add(skyDome);

// Sun and moon: chunky pixel discs (16x16) with a stepped glow
function discTexture(core, edge, halo) {
  const c = document.createElement('canvas');
  c.width = c.height = 16;
  const g = c.getContext('2d');
  for (let y = 0; y < 16; y++)
    for (let x = 0; x < 16; x++) {
      const d = Math.max(Math.abs(x - 7.5), Math.abs(y - 7.5)) * 0.55 + Math.hypot(x - 7.5, y - 7.5) * 0.45;
      const col = d < 2.6 ? core : d < 4.2 ? edge : d < 6.4 ? halo : null;
      if (col) {
        g.fillStyle = col;
        g.fillRect(x, y, 1, 1);
      }
    }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.magFilter = THREE.NearestFilter;
  t.minFilter = THREE.NearestFilter;
  return t;
}

export const sun = new THREE.Sprite(
  new THREE.SpriteMaterial({
    map: discTexture('#fffbe8', '#ffe39a', 'rgba(255,214,140,0.35)'),
    fog: false,
    transparent: true,
    depthWrite: false,
  }),
);

const moon = new THREE.Sprite(
  new THREE.SpriteMaterial({
    map: discTexture('#f4f6ff', '#d6deef', 'rgba(190,205,240,0.18)'),
    fog: false,
    transparent: true,
    depthWrite: false,
  }),
);

sun.scale.setScalar(150);
moon.scale.setScalar(90);
sun.renderOrder = moon.renderOrder = -9;
scene.add(sun, moon);
const starGeo = new THREE.BufferGeometry();

{
  const a = [];
  const r = mulberry32(5);
  for (let i = 0; i < 600; i++) {
    const th = r() * Math.PI * 2;
    const ph = Math.acos(r() * 2 - 1);
    a.push(Math.sin(ph) * Math.cos(th) * 450, Math.abs(Math.cos(ph)) * 450, Math.sin(ph) * Math.sin(th) * 450);
  }
  starGeo.setAttribute('position', new THREE.Float32BufferAttribute(a, 3));
}

const stars = new THREE.Points(
  starGeo,
  new THREE.PointsMaterial({
    color: 0xffffff,
    size: 1.6,
    sizeAttenuation: false,
    fog: false,
    transparent: true,
    depthWrite: false,
  }),
);

scene.add(stars);
// Pixel clouds: chunky rounded-rectangle puffs on a big plane that follows the camera (one texel = 4 m)
const cloudCanvas = document.createElement('canvas');
cloudCanvas.width = cloudCanvas.height = 128;

{
  const g = cloudCanvas.getContext('2d');
  const r = mulberry32(77);
  const N = 128;
  const put = (x, y, c) => {
    g.fillStyle = c;
    g.fillRect(((x % N) + N) % N, ((y % N) + N) % N, 1, 1);
  };
  for (let i = 0; i < 16; i++) {
    const cx = (r() * N) | 0;
    const cy = (r() * N) | 0;
    const w = 6 + ((r() * 10) | 0);
    const h = 4 + ((r() * 4) | 0);
    for (let k = 0; k < 3; k++) {
      const ox = cx + ((r() * w) | 0) - (w >> 1);
      const oy = cy + ((r() * 2) | 0);
      const ww = 3 + ((r() * w) | 0);
      const hh = h + ((r() * 2) | 0);
      for (let y = 0; y < hh; y++)
        for (let x = 0; x < ww; x++) {
          if ((y === 0 || y === hh - 1) && (x === 0 || x === ww - 1)) continue; // clipped corners
          put(ox + x, oy + y, y === hh - 1 ? 'rgba(214,224,238,0.95)' : 'rgba(255,255,255,0.97)');
        }
    }
  }
}

const cloudTex = new THREE.CanvasTexture(cloudCanvas);
cloudTex.colorSpace = THREE.SRGBColorSpace;
cloudTex.magFilter = THREE.NearestFilter;
cloudTex.minFilter = THREE.NearestFilter;
cloudTex.wrapS = cloudTex.wrapT = THREE.RepeatWrapping;
cloudTex.repeat.set(3, 3);

const cloudMat = new THREE.MeshBasicMaterial({
  map: cloudTex,
  transparent: true,
  opacity: 0.9,
  depthWrite: false,
  fog: false,
  side: THREE.DoubleSide,
});

const clouds = new THREE.Mesh(new THREE.PlaneGeometry(1200, 1200), cloudMat);
clouds.rotation.x = -Math.PI / 2;
scene.add(clouds);
export const CLOUD_Y = HEIGHT + 12;
export const CLOUD_TILE = 1200 / 3;
let cloudDrift = 0;
// Lights only affect the animals (the world uses baked vertex lighting)
const ambient = new THREE.AmbientLight(0xffffff, 0.7);
const sunLight = new THREE.DirectionalLight(0xffffff, 0.6);
scene.add(ambient, sunLight, sunLight.target);

export const highlight = new THREE.LineSegments(
  new THREE.EdgesGeometry(new THREE.BoxGeometry(1.006, 1.006, 1.006)),
  new THREE.LineBasicMaterial({ color: 0xfff6dc, transparent: true, opacity: 0.85 }),
);

// Breaking a block shows cracks spreading across it in 10 stages, as pixel art (the same cracks every time).
function makeCracks(stages = 10) {
  const S = 16;
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d');
  let seed = 9;
  const r = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
  // a few crack lines start near the middle and grow outwards, one pixel at a time, sometimes forking
  const cracks = [
    [7, 7, 1, -1],
    [8, 8, -1, 1],
    [8, 7, 1, 1],
  ]; // x, y, direction x, direction y
  const out = [];
  for (let st = 0; st < stages; st++) {
    for (const k of cracks.slice()) {
      for (let n = 0; n < 2; n++) {
        // a jagged diagonal
        if (r() < 0.5) k[0] += k[2];
        else k[1] += k[3];
        if (k[0] < 0 || k[0] >= S || k[1] < 0 || k[1] >= S) break;
        g.fillStyle = 'rgba(20,16,12,0.85)';
        g.fillRect(k[0], k[1], 1, 1);
      }
      // fork
      if (st > 1 && r() < 0.3 && cracks.length < 9)
        cracks.push([k[0], k[1], r() < 0.5 ? k[2] : -k[2], r() < 0.5 ? -k[3] : k[3]]);
    }
    const snap = document.createElement('canvas');
    snap.width = snap.height = S;
    snap.getContext('2d').drawImage(c, 0, 0);
    const tex = new THREE.CanvasTexture(snap);
    tex.magFilter = THREE.NearestFilter;
    tex.minFilter = THREE.NearestFilter;
    tex.colorSpace = THREE.SRGBColorSpace;
    out.push(tex);
  }
  return out;
}

export const CRACKS = makeCracks();

export const crackMat = new THREE.MeshBasicMaterial({
  map: CRACKS[0],
  transparent: true,
  depthWrite: false,
  polygonOffset: true,
  polygonOffsetFactor: -1,
});

export const crack = new THREE.Mesh(new THREE.BoxGeometry(1.008, 1.008, 1.008), crackMat);
scene.add(highlight, crack);

export function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}

addEventListener('resize', resize);
resize();

// 0 = sunrise, 0.25 = noon, 0.5 = sunset, 0.75 = midnight
// lightning flash, fades out
const NIGHT = new THREE.Color(0.03, 0.04, 0.12);
const DAY = new THREE.Color(0.42, 0.68, 0.95);
const DUSK = new THREE.Color(1.0, 0.5, 0.32);
const OVERCAST = new THREE.Color(0.52, 0.55, 0.6);
const WARM_HAZE = new THREE.Color(1.0, 0.93, 0.8);
const skyTop = new THREE.Color();
const skyHorizon = new THREE.Color();
export const sky = new THREE.Color();
export const tmp = new THREE.Vector3();

/** How far into the misty part of the morning it is: 1 just after the sun is up, 0 the rest of the day. */
export const morning = () =>
  Math.max(0, 1 - Math.abs(((G.dayTime + 0.5) % 1) - 0.53) / 0.07) *
  (1 - weather.gust) *
  (1 - Math.max(weather.grey, weather.intensity));

export function updateSky(dt) {
  const a = G.dayTime * Math.PI * 2;
  const elev = Math.sin(a);
  const wet = weather.intensity;
  const wI = Math.max(weather.grey, wet);
  const storm = weather.storminess;
  // a little mist most mornings, and more of it in spring and fall, when the nights are cold and the water isn't
  const dawn = morning() * (season.on ? 0.24 + 0.2 * season.fresh + 0.3 * season.turned * (1 - season.snow) : 0.32);
  const mist = Math.min(1, weather.mist + dawn);
  let light = (0.1 + 0.9 * smooth(-0.12, 0.3, elev)) * (1 - 0.3 * wI - 0.2 * storm); // nights are dark: bring a torch
  sky.copy(NIGHT).lerp(DAY, smooth(-0.2, 0.3, elev));
  sky.lerp(DUSK, Math.max(0, 1 - Math.abs(elev) / 0.25) * 0.5 * (1 - wI));
  sky.lerp(OVERCAST.clone().multiplyScalar(0.2 + 0.8 * smooth(-0.2, 0.3, elev) * (1 - 0.4 * storm)), wI * 0.85);
  G.flash = Math.max(0, G.flash - dt * 4);
  light = Math.min(1.2, light + G.flash * 0.9);
  sky.lerp(new THREE.Color(0.85, 0.88, 1), G.flash * 0.8);
  dayU.value = light;
  ambient.intensity = 0.6 + 1.2 * light;
  sunLight.intensity = 1.6 * light * (1 - wI * 0.6);
  tmp.set(Math.cos(a), elev, 0.25).normalize();
  sunLight.position.copy(camera.position).addScaledVector(tmp, elev > 0 ? 50 : -50);
  sunLight.target.position.copy(camera.position);
  sun.position.copy(camera.position).addScaledVector(tmp, 400);
  moon.position.copy(camera.position).addScaledVector(tmp, -400);
  sun.material.opacity = moon.material.opacity = (1 - wI * 0.9) * (1 - 0.7 * weather.mist);
  skyU.sunDir.value.copy(tmp);
  skyDome.position.copy(camera.position);
  stars.position.copy(camera.position);
  stars.material.opacity = (1 - smooth(-0.3, 0.1, elev)) * (1 - wI);
  // on clear nights in winter, and any time of year where it's always cold; they come and go
  const { t } = columnInfo(Math.floor(camera.position.x), Math.floor(camera.position.z));
  const north = Math.max(t < 0.25 ? 1 : 0, season.on ? season.snow * smooth(0.12, 0.8, change(t)) : 0);
  skyU.aurora.value =
    north *
    (1 - smooth(-0.35, -0.12, elev)) *
    (1 - wI) *
    (1 - mist) *
    (0.55 + 0.45 * Math.sin(shaderTime.value * 0.021));
  cloudDrift += dt * (1.5 + Math.abs(weather.wind) * 1.5);
  clouds.position.set(camera.position.x, CLOUD_Y, camera.position.z);
  cloudTex.offset.set((camera.position.x + cloudDrift) / CLOUD_TILE, -camera.position.z / CLOUD_TILE);
  cloudMat.color
    .setScalar(Math.min(1, light * (1 - wI * 0.45) + 0.05))
    .lerp(new THREE.Color(1, 0.72, 0.55), Math.max(0, 1 - Math.abs(elev) / 0.3) * 0.5 * (1 - wI));
  cloudMat.opacity = (0.85 + wI * 0.12) * (1 - 0.8 * mist);
  if (player.headInWater) {
    scene.background = new THREE.Color(0.08, 0.2, 0.45).multiplyScalar(light);
    scene.fog.color.copy(scene.background);
    scene.fog.near = 0.1;
    scene.fog.far = 16;
    skyU.top.value.copy(scene.background);
    skyU.horizon.value.copy(scene.background);
    skyU.ground.value.copy(scene.background);
    skyU.glow.value.setRGB(0, 0, 0);
  } else {
    const dustI = weather.precip === 'dust' ? wet : 0;
    const blizz = weather.precip === 'snow' ? wet * (0.4 + 0.6 * storm) : 0;
    sky.lerp(new THREE.Color(0.8, 0.66, 0.46).multiplyScalar(0.3 + 0.7 * light), dustI * 0.85);
    sky.lerp(new THREE.Color(0.86, 0.89, 0.93).multiplyScalar(0.3 + 0.7 * light), blizz * 0.6);
    sky.lerp(new THREE.Color(0.8, 0.84, 0.87).multiplyScalar(0.12 + 0.88 * smooth(-0.2, 0.3, elev)), mist * 0.8);
    // the zenith is deeper; the horizon is a warm haze (orange at sunrise/sunset), and the fog matches it
    const dusk = Math.max(0, 1 - Math.abs(elev) / 0.3) * (1 - wI);
    skyTop
      .copy(sky)
      .multiplyScalar(0.78)
      .lerp(new THREE.Color(0.12, 0.2, 0.5), 0.15 * smooth(-0.1, 0.4, elev));
    skyHorizon
      .copy(sky)
      .lerp(WARM_HAZE.clone().multiplyScalar(0.25 + 0.75 * smooth(-0.15, 0.3, elev)), 0.45 * (1 - wI) * (1 - mist))
      .lerp(DUSK, dusk * 0.75);
    skyU.top.value.copy(skyTop);
    skyU.horizon.value.copy(skyHorizon);
    skyU.ground.value.copy(skyHorizon).multiplyScalar(0.8);
    skyU.glow.value.setRGB(1, 0.78, 0.5).multiplyScalar(smooth(-0.15, 0.1, elev) * (1 - wI) * (0.6 + dusk));
    scene.background = skyHorizon;
    scene.fog.color.copy(skyHorizon);
    scene.fog.far =
      G.RENDER_DIST *
      CHUNK *
      (1 - 0.15 * wI - 0.25 * wet) *
      (1 - 0.68 * mist) *
      (1 - 0.65 * dustI) *
      (1 - 0.68 * blizz);
    scene.fog.near =
      scene.fog.far * Math.max(0.02, 0.55 - 0.1 * wI - 0.3 * wet - 0.5 * mist - 0.3 * dustI - 0.3 * blizz);
    cloudMat.opacity *= 1 - 0.95 * blizz;
    // deep in a cave the distance is black, not sky
    if (weather.dark > 0.01) {
      const k = 1 - 0.96 * weather.dark;
      for (const c of [skyU.top.value, skyU.ground.value, skyU.glow.value, scene.fog.color, skyHorizon])
        c.multiplyScalar(k);
      skyU.horizon.value.copy(skyHorizon);
      cloudMat.opacity *= 1 - weather.dark;
      sun.material.opacity *= 1 - weather.dark;
      moon.material.opacity *= 1 - weather.dark;
      stars.material.opacity *= 1 - weather.dark;
    }
  }
}
