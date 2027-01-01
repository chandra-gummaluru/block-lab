// Each need can be switched off in settings. Values are 0..20 like health; body temperature is in °C.
import { G } from './state.js';
import { change, warmth } from './seasons.js';
import './interaction.js'; // load order: the module before this one runs first
import {
  BLOCKS,
  DAY_LENGTH,
  ITEMS,
  SEA,
  biomeAtPos,
  blockAtPos,
  columnInfo,
  hooks,
  settings,
  tickCount,
  topAt,
} from './engine.js';
import { lightAt, lights } from './render.js';
import { weather } from './weather.js';
import { player } from './player.js';

import { die, toast } from './ui.js';

// how warm it is where the player stands
function ambientTemp() {
  const p = player;
  const x = Math.floor(p.pos.x);
  const z = Math.floor(p.pos.z);
  const climate = columnInfo(x, z).t;
  let t = -8 + climate * 46; // biome: about -8 °C in tundra to 38 °C in deserts
  t += (warmth() < 0 ? 11 : 7) * warmth() * change(climate); // the time of year
  const sun = Math.sin(G.dayTime * Math.PI * 2);
  t += sun > 0 ? sun * 6 : sun * 10; // warm days, cold nights
  if (p.pos.y > SEA + 30) t -= (p.pos.y - SEA - 30) * 0.35; // colder higher up
  const open = topAt(x, z) < p.pos.y + 1.5;
  if (open) {
    const wet = weather.intensity;
    // it's freezing when it snows, and a blizzard's wind makes it far worse
    if (weather.precip === 'snow' && wet > 0.1) t = Math.min(t, 2) - 6 * wet - 14 * weather.storminess;
    else if (weather.precip === 'rain') t -= 6 * wet;
    t -= 4 * weather.gust;
  }
  if (!open) t += 3;
  if (p.wet > 0) t -= 8;
  for (const l of lights.values()) {
    // fires and torches warm you up
    const d = Math.hypot(l[0] - p.pos.x, l[1] - (p.pos.y + 1), l[2] - p.pos.z);
    if (l[3] >= 12 && d < 6) t += 24 * (1 - d / 6);
    else if (d < 2.5) t += 5;
  }
  // clothes you wear keep the cold off
  const worn = Object.values(G.equip || {}).reduce((w, s) => w + (s ? ITEMS[s.item]?.warmth || 0 : 0), 0);
  if (t < 18 && worn) t = Math.min(18, t + worn);
  return t;
}

export function tempLabel(b) {
  return b < 34 ? 'Freezing' : b < 35.5 ? 'Cold' : b > 39.5 ? 'Overheating' : b > 38.2 ? 'Hot' : '';
}

// is the player in a fire? Its flames fill the middle of the block: brushing past the edge, or jumping over, is safe
function inFire() {
  const { x, y, z } = player.pos;
  const near = 0.25; // how close the middle of the player gets to the edge of the block
  const mid = v => v - Math.floor(v) > near && v - Math.floor(v) < 1 - near;
  return y - Math.floor(y) < 0.8 && mid(x) && mid(z) && !!BLOCKS[blockAtPos(x, y, z)]?.burns;
}

const BURN = 20; // how many seconds a burn hurts for
let fireT = 0; // seconds until the fire they're standing in hurts again

export function updateSurvival(dt) {
  const p = player;
  if (G.state === 'down') return;
  if (G.mode === 'creative') {
    p.air = 10;
    p.speedMul = 1;
    return;
  }
  const hot = p.bodyTemp > 38.2;
  const cold = p.bodyTemp < 35.5;
  // hunger
  if (!settings.hunger) {
    p.hunger = 20;
    p.exhaustion = 0;
  } else p.exhaustion += dt * (0.012 + (p.moving ? 0.012 : 0) + (p.sprinting ? 0.06 : 0) + (cold ? 0.02 : 0));
  // (needs: how fast this world has food, water and energy go down)
  const rate = settings.needs || 1;
  if (p.exhaustion >= 1 / rate) {
    p.exhaustion -= 1 / rate;
    if (p.hunger > 0) p.hunger--;
  }
  // thirst: faster when hot, sprinting or in a desert
  if (!settings.thirst) p.thirst = 20;
  else {
    const dry = biomeAtPos(p.pos.x, p.pos.z).precip === 'none' ? 1.6 : 1;
    p.thirst = Math.max(0, p.thirst - dt * rate * (1 / 40) * dry * (p.sprinting ? 2.2 : 1) * (hot ? 2 : 1));
  }
  // energy: drains while awake, sleep in a bedroll to restore it
  if (!settings.fatigue) p.energy = 20;
  else p.energy = Math.max(0, p.energy - dt * rate * (1 / 42) * (p.sprinting ? 2 : 1));
  // body temperature drifts toward what the surroundings push it to
  p.wet = p.inWater ? 30 : Math.max(0, p.wet - dt * (lightAt(p.pos.x, p.pos.y + 1, p.pos.z, 0.5) ? 6 : 1));
  if (!settings.temperature) p.bodyTemp = 37;
  else if ((G.survT += dt) >= 0.5) {
    const amb = ambientTemp();
    const target = amb < 8 ? 37 - (8 - amb) * 0.22 : amb > 30 ? 37 + (amb - 30) * 0.25 : 37;
    // (you warm up faster than you cool down)
    p.bodyTemp += (target - p.bodyTemp) * Math.min(1, G.survT * (target < p.bodyTemp && target < 37 ? 0.012 : 0.03));
    G.survT = 0;
  }
  // status effects
  if (p.poison > 0) p.poison = Math.max(0, p.poison - dt);
  if (p.bleed > 0) {
    if (!settings.injuries) p.bleed = 0;
    else p.bleed = Math.max(0, p.bleed - dt);
  }
  // a burn goes on hurting, until water cools it
  if (p.burn > 0) p.burn = p.inWater || !settings.injuries ? 0 : Math.max(0, p.burn - dt);
  fireT = Math.max(0, fireT - dt);
  if (!fireT && inFire()) {
    fireT = 0.5;
    if (settings.injuries) {
      if (!p.burn) toast('The fire burned you');
      p.burn = BURN;
    }
    hurt(2, 'You burned in a fire.');
    if (G.state === 'down' || G.state === 'dead') return;
  }
  // speed: tired, exhausted, freezing
  p.speedMul =
    (settings.fatigue && p.energy < 1 ? 0.6 : settings.fatigue && p.energy < 5 ? 0.85 : 1) *
    (p.bodyTemp < 34 ? 0.8 : 1);
  // damage and healing, checked every few seconds
  G.regenT += dt;
  G.starveT += dt;
  if (G.starveT >= 4) {
    G.starveT = 0;
    if (settings.hunger && p.hunger === 0 && p.health > 1) hurt(1, 'You starved.');
    if (settings.thirst && p.thirst < 0.5) hurt(1, 'You died of thirst.');
    if (p.bodyTemp < 34) hurt(1, 'You froze.');
    if (p.bodyTemp > 39.5) hurt(1, 'You overheated.');
    if (p.poison > 0) {
      if (settings.hunger) p.hunger = Math.max(0, p.hunger - 1);
      if (p.health > 2) hurt(1, 'Poisoned.');
    }
    if (p.bleed > 0) hurt(1, 'You bled out.');
    if (p.burn > 0 && p.health > 1) hurt(1, 'You burned in a fire.');
  }
  const canHeal =
    (!settings.hunger || p.hunger >= 16) &&
    (!settings.thirst || p.thirst >= 12) &&
    p.poison <= 0 &&
    p.bleed <= 0 &&
    p.burn <= 0 &&
    (!settings.fatigue || p.energy >= 1);
  if (canHeal && p.health < 20 && G.regenT >= 3) {
    p.health++;
    p.exhaustion += 0.4;
    G.regenT = 0;
  }
  if (p.headInWater) {
    p.air = Math.max(0, p.air - dt);
    if (p.air === 0 && (G.drownT += dt) >= 1) {
      G.drownT = 0;
      hurt(2, 'You drowned.');
    }
  } else p.air = Math.min(10, p.air + dt * 5);
  if (p.noise > 0) p.noise -= dt;
  // food spoils once a second
  if (settings.spoilage && Math.floor(tickCount % 20) === 0)
    for (let i = 0; i < G.inv.length; i++) {
      const s = G.inv[i];
      const sp = s && ITEMS[s.item].info?.spoil;
      if (!sp) continue;
      s.age = (s.age || 0) + 1;
      if (s.age >= sp * DAY_LENGTH) {
        G.inv[i] = { item: 'rotten_food', count: s.count };
        toast(`Your ${ITEMS[s.item].display} rotted`);
      }
      G.invDirty = true;
    }
}

const hurtEl = document.getElementById('hurt');

export function hurt(n, why) {
  if (G.mode === 'creative' || G.state === 'dead' || G.state === 'down') return;
  n = hooks.spares?.(n) ?? n; // (the tutorial never kills anybody)
  player.health -= n;
  hooks.hear('hurt');
  hurtEl.style.opacity = 1;
  setTimeout(() => (hurtEl.style.opacity = 0), 150);
  if (player.health <= 0) {
    player.health = 0;
    die(why);
  }
}
