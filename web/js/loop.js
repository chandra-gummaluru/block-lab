// Main loop: fixed 20 Hz ticks for the simulation, every frame for drawing.
import { G } from './state.js';
import { seasonName, tickYear, updateSeason } from './seasons.js';
import './scripting.js'; // load order: the module before this one runs first

import {
  BLOCKS,
  DAY_LENGTH,
  SEA,
  SEED,
  TICK,
  biomeAtPos,
  chunks,
  columnInfo,
  hooks,
  setTickCount,
  settings,
  tickCount,
} from './engine.js';

import { buildSpiral, flushDirty, updateChunks } from './meshing.js';
import { burnTorches } from './inventory.js';
import { camera, crack, highlight, renderer, scene, shaderTime, updateLightUniforms, updateSky } from './render.js';
import { updateWeather, weatherLabel } from './weather.js';
import { eyeUp, keys, player, readInput, updatePlayer } from './player.js';
import { updateEffects } from './effects.js';
import { updateCritters } from './critters.js';
import { updatePets } from './pets.js';
import { updateArrows } from './bow.js';
import { updateGeese } from './geese.js';
import { updateSounds } from './sounds.js';
import { updateDoings } from './doings.js';
import { updateTracks } from './tracks.js';
import { animals, moreAnimals, nightSpawns, renderAnimals, updateAnimals, updateFloaters } from './animals.js';
import { renderFishing, updateDrops, updateInteraction } from './interaction.js';
import { updateSurvival } from './survival.js';
import { $, renderHUD } from './ui.js';
import { emit } from './scripting.js';
import { updateSigns } from './signs.js';
import { chartWalk, updateCompass, updateMaps } from './maps.js';
import { updateBoxes } from './boxes.js';
import { showInside } from './fittings.js';
import { drawHand, swimView } from './hand.js';
import { net, netTick, renderOthers } from './net.js';
let signTick = 0;
export let last = performance.now();
export let fps = 0;
export let fpsAcc = 0;
export let fpsN = 0;
let titleView = false;

const simActive = () =>
  G.state === 'playing' ||
  G.state === 'inventory' ||
  G.state === 'down' ||
  G.state === 'console' ||
  G.state === 'chat' ||
  G.state === 'dialog';

// one fixed step of the whole world
export function tick() {
  setTickCount(tickCount + 1);
  player.prev.copy(player.pos);
  player.prevYaw = player.yaw;
  hooks.machinesTick?.(TICK); // moving machines, and whoever stands on them (bodies.js)
  // unless a machine is carrying them in a seat
  if (!hooks.ride?.(TICK, readInput())) updatePlayer(TICK, readInput());
  if (G.state === 'playing' || G.control) updateInteraction(TICK);
  else {
    highlight.visible = false;
    crack.visible = false;
  }
  if (G.state === 'playing' || G.control || G.state === 'title') updateDrops(TICK);
  updateSurvival(TICK);
  burnTorches();
  chartWalk();
  updateArrows(TICK);
  updatePets(!!readInput()?.shift);
  if (settings.animals) {
    updateAnimals(TICK);
    if (net.single || G.away) {
      moreAnimals(TICK);
      nightSpawns(TICK);
    }
  }
  // block rules, weather and the clock run on the server; between its clock messages the day moves on here too
  // a world (or mod) can set its own day length in seconds
  if (settings.daylight) G.dayTime = (G.dayTime + TICK / (settings.dayLength || DAY_LENGTH)) % 1;
  tickYear();
  if (tickCount % 10 === 0) updateSeason();
  updateTracks(TICK);
  netTick(tickCount);
  emit('tick', tickCount);
}

export function frame(now) {
  requestAnimationFrame(frame);
  // a screen that shows 120 pictures a second gets every other one: drawing them all only makes a laptop hot, and a hot
  // laptop slows down
  if (now - last < 10.5) return;
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  fpsAcc += dt;
  fpsN++;
  if (fpsAcc > 0.5) {
    fps = Math.round(fpsN / fpsAcc);
    fpsAcc = 0;
    fpsN = 0;
  }
  if (G.state === 'title') {
    // slowly orbit the menu background
    // the server sends a fixed world for the backdrop
    if (!titleView) {
      titleView = true;
      player.pos.set(0, 70, 0);
      buildSpiral();
    }
    player.yaw += dt * 0.05;
    player.pitch = -0.15;
    const target = Math.max(columnInfo(Math.floor(player.pos.x), Math.floor(player.pos.z)).h + 14, SEA + 14);
    player.pos.y += (target - player.pos.y) * Math.min(1, dt * 2);
    player.prev.copy(player.pos);
    player.prevYaw = player.yaw;
  } else if (simActive()) {
    titleView = false;
    if (G.state === 'playing') {
      // arrow keys look around (handy when the mouse can't be captured)
      if (keys.has('ArrowLeft')) player.yaw += 2.2 * dt;
      if (keys.has('ArrowRight')) player.yaw -= 2.2 * dt;
      if (keys.has('ArrowUp')) player.pitch += 1.6 * dt;
      if (keys.has('ArrowDown')) player.pitch -= 1.6 * dt;
      player.pitch = Math.max(-1.55, Math.min(1.55, player.pitch));
    }
    if (!G.simFrozen) {
      G.acc += dt * G.simSpeed;
      let n = 0;
      while (G.acc >= TICK && n < 10) {
        tick();
        G.acc -= TICK;
        n++;
      }
      if (n === 10) G.acc = 0; // too slow to keep up: drop the backlog rather than spiral
    }
  }
  const alpha = G.simFrozen || !simActive() ? 1 : Math.min(1, G.acc / TICK);
  updateChunks();
  updateCompass();
  flushDirty();
  updateBoxes(dt);
  if (++signTick % 12 === 0) updateSigns();
  if (signTick % 24 === 6) updateMaps();
  if (signTick % 6 === 0) showInside();
  camera.position.lerpVectors(player.prev, player.pos, alpha);
  camera.position.y += eyeUp();
  camera.rotation.set(player.pitch, player.yaw, 0);
  swimView(G.state === 'paused' ? 0 : dt);
  renderAnimals(alpha);
  updateFloaters(dt);
  hooks.machinesFrame?.(alpha, dt);
  renderFishing();
  renderOthers(dt);
  if (G.state !== 'paused') shaderTime.value += dt;
  updateWeather(G.state === 'paused' ? 0 : dt);
  updateEffects(G.state === 'paused' ? 0 : dt);
  updateCritters(G.state === 'paused' ? 0 : dt);
  if (G.state !== 'paused') {
    updateGeese(dt);
    updateSounds(dt);
    updateDoings(dt);
  } else updateSounds(0);
  updateSky(dt);
  updateLightUniforms();
  $('waterTint').classList.toggle('hidden', !player.headInWater || G.state === 'title');
  // menus over the world: draw it at a fraction of the resolution and let the browser stretch it smoothly, which
  // looks like a soft, out-of-focus background and costs a small part of a full frame
  const scale =
    G.state === 'title'
      ? 0.5
      : G.state === 'playing' || G.state === 'chat' || G.state === 'console' || G.control
        ? 1
        : 0.5;
  if (renderer.getPixelRatio() !== scale) {
    renderer.setPixelRatio(scale);
    renderer.domElement.style.imageRendering = scale < 1 ? 'auto' : '';
  }
  renderer.render(scene, camera);
  drawHand(dt);
  if (G.state !== 'title') renderHUD();
  for (const id of ['hud', 'crosshair', 'vitals', 'poisonTint', 'coldTint', 'hotTint', 'modPanels'])
    $(id).style.visibility = G.state === 'title' ? 'hidden' : '';
  if (!$('debug').classList.contains('hidden')) {
    const p = player.pos;
    const h = (G.dayTime * 24 + 6) % 24;
    $('debug').textContent =
      `BlockLab  ${fps} fps\nXYZ ${p.x.toFixed(1)} ${p.y.toFixed(1)} ${p.z.toFixed(1)}\nChunk ${Math.floor(p.x) >> 4}, ${Math.floor(p.z) >> 4}  loaded ${chunks.size}  animals ${animals.length}\n` +
      `Tick ${tickCount}${G.simFrozen ? ' (paused)' : G.simSpeed !== 1 ? ` (×${G.simSpeed})` : ''}\n` +
      `Biome ${biomeAtPos(p.x, p.z).name}  World ${settings.worldType}\nWeather ${weatherLabel()}  ${seasonName()}\nTime ${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor((h % 1) * 60)).padStart(2, '0')}  Seed ${SEED}\n` +
      `Mode ${G.mode}${player.flying ? ' (flying)' : ''}${G.control ? ' (scripted)' : ''}  Target ${G.targetAnimal ? G.targetAnimal.sp.name : G.target ? BLOCKS[G.target.id].name + ` @ ${G.target.x} ${G.target.y} ${G.target.z}` : 'none'}`;
  }
}

requestAnimationFrame(frame);
