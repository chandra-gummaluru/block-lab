// Weather is world-wide; what falls depends on the biome you're in (none in deserts, snow when cold or high up).
import { G } from './state.js';
import './render.js';   // load order: the module before this one runs first
import * as THREE from 'three';
import { B, SEA, biomeAtPos, getBlock, lerp, rand, settings, topAt } from './engine.js';
import { px } from './textures.js';
import { CLOUD_Y, camera, scene, shaderTime, waveAmp, windAmp } from './render.js';

import { toast } from './ui.js';
export const weather = { type: 'clear', timer: 90, intensity: 0, storminess: 0, wind: 1, boltT: 8, precip: 'none' };
export const WEATHER_NAMES = { clear: 'Clear', rain: 'Rain', storm: 'Thunderstorm' };
export function weatherLabel() {
  if (weather.type === 'clear') return weather.intensity > 0.3 ? 'Clearing up' : 'Clear';
  const storm = weather.type === 'storm';
  return { rain: storm ? 'Thunderstorm' : 'Rain', snow: storm ? 'Blizzard' : 'Snow', dust: storm ? 'Severe sandstorm' : 'Sandstorm', none: 'Overcast, dry' }[weather.precip];
}
export function setWeather(type        , duration         ) {
  weather.type = type; weather.timer = duration ?? (type === 'clear' ? 120 + rand() * 240 : 60 + rand() * 150);
  weather.wind = (rand() < 0.5 ? -1 : 1) * (type === 'storm' ? 3 + rand() * 3 : 0.5 + rand() * 2.5); weather.boltT = 3 + rand() * 6;
  if (G.state === 'playing') toast(type === 'clear' ? 'The skies are clearing' : type === 'storm' ? 'A thunderstorm is rolling in' : 'Clouds are gathering');
}
export const RAIN_N = 1400, SNOW_N = 900, DUST_N = 900, SPLASH_N = 300, BOX = 26;
export const dustPos = new Float32Array(DUST_N * 3), dustGeo = new THREE.BufferGeometry(); dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
export const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({ color: 0xd8b47a, size: 2.5, sizeAttenuation: false, transparent: true, opacity: 0, depthWrite: false }));
export const splashPos = new Float32Array(SPLASH_N * 3).fill(-999), splashLife = new Float32Array(SPLASH_N), splashGeo = new THREE.BufferGeometry();
splashGeo.setAttribute('position', new THREE.BufferAttribute(splashPos, 3));
export const splashes = new THREE.Points(splashGeo, new THREE.PointsMaterial({ color: 0xd6e6f5, size: 2, sizeAttenuation: false, transparent: true, opacity: 0.85, depthWrite: false }));
dust.frustumCulled = splashes.frustumCulled = false; scene.add(dust, splashes);
export let splashNext = 0;
export function splash(x, y, z) {
  for (let k = 0; k < 2; k++) {
    const i = splashNext; splashNext = (splashNext + 1) % SPLASH_N;
    splashPos[i * 3] = x + (Math.random() - 0.5) * 0.3; splashPos[i * 3 + 1] = y + Math.random() * 0.12; splashPos[i * 3 + 2] = z + (Math.random() - 0.5) * 0.3;
    splashLife[i] = 0.12 + Math.random() * 0.15;
  }
}
export const rainPos = new Float32Array(RAIN_N * 6), snowPos = new Float32Array(SNOW_N * 3), snowPhase = new Float32Array(SNOW_N);
export const rainGeo = new THREE.BufferGeometry(); rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
export const snowGeo = new THREE.BufferGeometry(); snowGeo.setAttribute('position', new THREE.BufferAttribute(snowPos, 3));
export const rain = new THREE.LineSegments(rainGeo, new THREE.LineBasicMaterial({ color: 0xa9bfd6, transparent: true, opacity: 0, depthWrite: false }));
export const snow = new THREE.Points(snowGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 3, sizeAttenuation: false, transparent: true, opacity: 0, depthWrite: false }));
rain.frustumCulled = snow.frustumCulled = false; scene.add(rain, snow);
export const bolt = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0xf4f6ff, fog: false }));
bolt.visible = false; bolt.frustumCulled = false; scene.add(bolt);
export let boltLife = 0;
export function respawnDrop(arr, i, stride, c, top) {
  arr[i * stride] = c.x + (Math.random() * 2 - 1) * BOX;
  arr[i * stride + 2] = c.z + (Math.random() * 2 - 1) * BOX;
  arr[i * stride + 1] = c.y + (top ? 18 + Math.random() * 4 : (Math.random() * 2 - 1) * 18);
}
export const sheltered = (x, y, z) => topAt(Math.floor(x), Math.floor(z)) >= y;
export function weatherTick(dt) {   // runs every tick; decides when the weather changes
  if (!settings.weather) { if (weather.type !== 'clear') weather.type = 'clear'; return; }
  weather.timer -= dt; if (weather.timer <= 0) { const r = rand(); setWeather(weather.type !== 'clear' ? 'clear' : r < 0.25 ? 'storm' : 'rain'); }
}
export function updateWeather(dt) {   // runs every frame; only visuals and sound
  const wet = weather.type !== 'clear';
  weather.intensity = lerp(weather.intensity, wet ? 1 : 0, Math.min(1, dt * 0.25));
  weather.storminess = lerp(weather.storminess, weather.type === 'storm' ? 1 : 0, Math.min(1, dt * 0.25));
  const c = camera.position, bio = biomeAtPos(c.x, c.z);
  weather.precip = bio.precip === 'none' ? (bio.key === 'desert' || bio.key === 'badlands' ? 'dust' : 'none') : (bio.precip === 'snow' || c.y > SEA + 50) ? 'snow' : 'rain';
  const wI = weather.intensity, storm = weather.storminess;
  const rainOn = weather.precip === 'rain' ? wI : 0, snowOn = weather.precip === 'snow' ? wI : 0, dustOn = weather.precip === 'dust' ? wI : 0;
  rain.material.opacity = 0.55 * rainOn; snow.material.opacity = 0.95 * snowOn; dust.material.opacity = 0.75 * dustOn;
  rain.visible = rainOn > 0.02; snow.visible = snowOn > 0.02; dust.visible = dustOn > 0.02;
  // splashes fade out
  let anySplash = false;
  for (let i = 0; i < SPLASH_N; i++) if (splashLife[i] > 0) { anySplash = true; splashLife[i] -= dt; splashPos[i * 3 + 1] += dt * 1.2; if (splashLife[i] <= 0) splashPos[i * 3 + 1] = -999; }
  if (anySplash || rain.visible) splashGeo.attributes.position.needsUpdate = true;
  if (rain.visible) {
    const n = Math.floor(RAIN_N * rainOn), w = weather.wind;
    for (let i = 0; i < RAIN_N; i++) {
      const o = i * 6;
      if (i >= n) { rainPos[o + 1] = rainPos[o + 4] = -999; continue; }
      let x = rainPos[o], y = rainPos[o + 1], z = rainPos[o + 2];
      y -= 22 * dt; x += w * dt;
      const tp = topAt(Math.floor(x), Math.floor(z));
      if (y > -100 && y < tp + 1 && Math.abs(x - c.x) < 16 && Math.abs(z - c.z) < 16 && Math.random() < 0.5) splash(x, tp + (getBlock(Math.floor(x), tp, Math.floor(z)) === B.water ? 0.9 : 1.02), z);
      if (y < c.y - 18 || Math.abs(x - c.x) > BOX || Math.abs(z - c.z) > BOX || y < tp + 1 || y < -100) {
        respawnDrop(rainPos, i, 6, c, y > -100 && Math.abs(x - c.x) <= BOX); x = rainPos[o]; y = rainPos[o + 1]; z = rainPos[o + 2];
        if (sheltered(x, y, z)) y = -999;
      }
      rainPos[o] = x; rainPos[o + 1] = y; rainPos[o + 2] = z;
      rainPos[o + 3] = x - w * 0.04; rainPos[o + 4] = y + 0.7; rainPos[o + 5] = z;
    }
    rainGeo.attributes.position.needsUpdate = true;
  }
  if (snow.visible) {
    const n = Math.floor(SNOW_N * snowOn);
    for (let i = 0; i < SNOW_N; i++) {
      const o = i * 3;
      if (i >= n) { snowPos[o + 1] = -999; continue; }
      snowPhase[i] += dt;
      let x = snowPos[o], y = snowPos[o + 1], z = snowPos[o + 2];
      y -= (2.2 + 4 * storm) * dt; x += (Math.sin(snowPhase[i] * 1.3 + i) * 0.8 + weather.wind * (0.3 + 2.5 * storm)) * dt; z += Math.cos(snowPhase[i] + i) * 0.6 * dt;
      if (y < c.y - 18 || Math.abs(x - c.x) > BOX || Math.abs(z - c.z) > BOX || sheltered(x, y, z) || y < -100) {
        respawnDrop(snowPos, i, 3, c, y > -100 && Math.abs(x - c.x) <= BOX); x = snowPos[o]; y = snowPos[o + 1]; z = snowPos[o + 2];
        if (sheltered(x, y, z)) y = -999;
      }
      snowPos[o] = x; snowPos[o + 1] = y; snowPos[o + 2] = z;
    }
    snowGeo.attributes.position.needsUpdate = true;
  }
  if (dust.visible) {   // sand blows sideways with the wind
    const n = Math.floor(DUST_N * dustOn), ws = Math.sign(weather.wind) * (6 + 3 * storm) + weather.wind;
    for (let i = 0; i < DUST_N; i++) {
      const o = i * 3;
      if (i >= n) { dustPos[o + 1] = -999; continue; }
      let x = dustPos[o], y = dustPos[o + 1], z = dustPos[o + 2];
      x += ws * dt * (0.7 + (i % 5) * 0.12); y += Math.sin(shaderTime.value * 3 + i) * 0.8 * dt; z += Math.sin(shaderTime.value + i * 0.7) * 1.2 * dt;
      if (Math.abs(x - c.x) > BOX || Math.abs(z - c.z) > BOX || Math.abs(y - c.y) > 10 || y < -100) {
        x = c.x + (y < -100 ? (Math.random() * 2 - 1) : -Math.sign(ws)) * BOX * (0.6 + Math.random() * 0.4); z = c.z + (Math.random() * 2 - 1) * BOX; y = c.y + (Math.random() * 2 - 1) * 8;
      }
      dustPos[o] = x; dustPos[o + 1] = y; dustPos[o + 2] = z;
    }
    dustGeo.attributes.position.needsUpdate = true;
  }
  // wind strength drives plant sway and water waves
  windAmp.value = lerp(windAmp.value, 0.035 + 0.07 * wI + 0.12 * storm, Math.min(1, dt));
  waveAmp.value = lerp(waveAmp.value, 0.025 + 0.05 * wI + 0.06 * storm, Math.min(1, dt));
  // lightning
  boltLife -= dt; bolt.visible = boltLife > 0;
  if (weather.storminess > 0.6 && (G.state === 'playing' || G.state === 'inventory' || G.state === 'console')) {
    weather.boltT -= dt;
    if (weather.boltT <= 0) { weather.boltT = 4 + Math.random() * 12; strike(); }
  }
  updateSound(rainOn, Math.max(dustOn, snowOn * storm, storm * 0.6, wI * 0.25));
  const label = weatherLabel(), arrows = Math.max(1, Math.round(Math.abs(weather.wind) / 2));
  const hudText = `${label}  ·  wind ${(weather.wind < 0 ? '◂' : '▸').repeat(arrows)}`;
  if (hudText !== weatherHudText) { weatherHudText = hudText; document.getElementById('weatherHud').textContent = hudText; }
}
export let weatherHudText = '';
export function strike() {
  const c = camera.position, ang = Math.random() * Math.PI * 2, dist = 20 + Math.random() * 70;
  const x = Math.floor(c.x + Math.cos(ang) * dist), z = Math.floor(c.z + Math.sin(ang) * dist);
  const ground = topAt(x, z) + 1, pts = [];
  let px = x + 0.5, pz = z + 0.5;
  for (let y = CLOUD_Y; y > ground; y -= 3 + Math.random() * 4) { pts.push(px, y, pz); px += (Math.random() - 0.5) * 3; pz += (Math.random() - 0.5) * 3; }
  pts.push(x + 0.5, ground, z + 0.5);
  bolt.geometry.dispose(); bolt.geometry = new THREE.BufferGeometry(); bolt.geometry.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  boltLife = 0.18; G.flash = 1;
  thunder(dist / 60, 1 - dist / 120);
}
// Sound: synthesised noise, no audio files. Starts on the first click.
export let audio = null, rainGain = null, windGain = null, noiseBuf = null;
export function initAudio() {
  if (audio) { if (audio.state === 'suspended') audio.resume(); return; }
  try {
    audio = new (window.AudioContext || (window       ).webkitAudioContext)();
    noiseBuf = audio.createBuffer(1, audio.sampleRate * 2, audio.sampleRate);
    const d = noiseBuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const src = audio.createBufferSource(); src.buffer = noiseBuf; src.loop = true;
    const bp = audio.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 1400; bp.Q.value = 0.5;
    rainGain = audio.createGain(); rainGain.gain.value = 0;
    src.connect(bp).connect(rainGain).connect(audio.destination); src.start();
    const src2 = audio.createBufferSource(); src2.buffer = noiseBuf; src2.loop = true; src2.playbackRate.value = 0.7;
    const lp = audio.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 420;
    windGain = audio.createGain(); windGain.gain.value = 0;
    src2.connect(lp).connect(windGain).connect(audio.destination); src2.start();
  } catch (e) { audio = null; }
}
export function updateSound(rainOn, windOn) {
  if (!audio || !rainGain) return;
  const live = G.soundOn && G.state !== 'title' && G.state !== 'paused';
  windGain.gain.setTargetAtTime(live ? windOn * 0.22 * (0.8 + 0.2 * Math.sin(shaderTime.value * 0.7)) : 0, audio.currentTime, 0.6);
  const sheltering = topAt(Math.floor(camera.position.x), Math.floor(camera.position.z)) > camera.position.y;
  const target = G.soundOn && G.state !== 'title' && G.state !== 'paused' ? rainOn * (sheltering ? 0.05 : 0.14) : 0;
  rainGain.gain.setTargetAtTime(target, audio.currentTime, 0.4);
}
/** A short, soft click for buttons. */
export function uiClick() {
  if (!audio || !G.soundOn) return;
  const t = audio.currentTime, o = audio.createOscillator(), g = audio.createGain();
  o.type = 'square'; o.frequency.setValueAtTime(520, t); o.frequency.exponentialRampToValueAtTime(260, t + 0.05);
  g.gain.setValueAtTime(0.05, t); g.gain.exponentialRampToValueAtTime(0.0005, t + 0.07);
  o.connect(g).connect(audio.destination); o.start(t); o.stop(t + 0.08);
}
export function thunder(delay, vol) {
  if (!audio || !G.soundOn) return;
  const t = audio.currentTime + Math.max(0, delay);
  const src = audio.createBufferSource(); src.buffer = noiseBuf; src.loop = true;
  const lp = audio.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 220;
  const g = audio.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.9 * Math.max(0.2, vol), t + 0.06);
  g.gain.exponentialRampToValueAtTime(0.001, t + 3.5);
  src.connect(lp).connect(g).connect(audio.destination); src.start(t); src.stop(t + 3.6);
}

