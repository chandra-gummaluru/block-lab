// The public scripting API: window.game. Everything a student script can do goes through here.
import { G } from './state.js';
import { seasonName } from './seasons.js';
import './loop.js'; // load order: the module before this one runs first
import * as THREE from 'three';

import {
  B,
  BIOMES,
  BLOCKS,
  DEFAULT_SETTINGS,
  DIRS6,
  ITEMS,
  REACH,
  RECIPES,
  biomeAtPos,
  columnInfo,
  getBlock,
  getMeta,
  rand,
  setBlock,
  settings,
  tickCount,
} from './engine.js';

import { camera, scene } from './render.js';
import { weather } from './weather.js';
import { EYE, player } from './player.js';
import { animals, feedAnimal, spawnAnimal } from './animals.js';
import { FAVORITE, SPECIES } from './species.js';
import { addItem, selectSlot } from './inventory.js';
import { eye, eyeRay, fishing, lookDir, mouse, raycast } from './interaction.js';
import { forceWeather, setMode } from './ui.js';
import { SETTING_LABELS, applySetting, enabledMods, exportWorld, importWorld, save, seedFrom } from './save.js';
import { listeners, on, print } from './scripting.js';
import { tick } from './loop.js';
import { ask, net, say, send } from './net.js'; // net.js and mods.js load later: used only inside functions here
import { running } from './mods.js';
export const vec = v => [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)];

window.game = {
  THREE,
  scene,
  camera,
  player,
  BLOCKS,
  B,
  ITEMS,
  RECIPES,
  BIOMES,
  SPECIES,
  settings,
  get tick() {
    return tickCount;
  },
  /** What the game is doing: title, playing, paused, inventory, chat, console, dead. */
  get state() {
    return G.state;
  },
  // world
  getBlock: (x, y, z) => BLOCKS[getBlock(Math.floor(x), Math.floor(y), Math.floor(z))].name,
  getMeta: (x, y, z) => getMeta(Math.floor(x), Math.floor(y), Math.floor(z)),
  setBlock(x, y, z, name, meta = 0) {
    if (B[name] === undefined) throw new Error(`Unknown block "${name}"`);
    if (![x, y, z].every(Number.isFinite))
      throw new Error(`setBlock needs numbers for x, y and z (got ${x}, ${y}, ${z})`);
    return setBlock(Math.floor(x), Math.floor(y), Math.floor(z), B[name], meta & 255);
  },
  fill(x1, y1, z1, x2, y2, z2, name) {
    if (B[name] === undefined) throw new Error(`Unknown block "${name}"`);
    const id = B[name];
    let n = 0;
    for (let y = Math.min(y1, y2); y <= Math.max(y1, y2); y++)
      for (let z = Math.min(z1, z2); z <= Math.max(z1, z2); z++)
        for (let x = Math.min(x1, x2); x <= Math.max(x1, x2); x++) if (setBlock(x, y, z, id)) n++;
    return `${n} blocks set`;
  },
  getRegion(x1, y1, z1, x2, y2, z2) {
    const [ax, bx] = [Math.min(x1, x2), Math.max(x1, x2)];
    const [ay, by] = [Math.min(y1, y2), Math.max(y1, y2)];
    const [az, bz] = [Math.min(z1, z2), Math.max(z1, z2)];
    const w = bx - ax + 1;
    const h = by - ay + 1;
    const d = bz - az + 1;
    const blocks = [];
    const meta = [];
    for (let y = ay; y <= by; y++)
      for (let z = az; z <= bz; z++)
        for (let x = ax; x <= bx; x++) {
          blocks.push(BLOCKS[getBlock(x, y, z)].name);
          meta.push(getMeta(x, y, z));
        }
    return { origin: [ax, ay, az], size: [w, h, d], blocks, meta };
  },
  setRegion(x, y, z, r) {
    const [w, h, d] = r.size;
    let i = 0;
    for (let dy = 0; dy < h; dy++)
      for (let dz = 0; dz < d; dz++)
        for (let dx = 0; dx < w; dx++, i++) {
          const id = B[r.blocks[i]];
          if (id !== undefined) setBlock(x + dx, y + dy, z + dz, id, r.meta ? r.meta[i] : 0);
        }
    return `${w * h * d} blocks written`;
  },
  neighbors: (x, y, z) => DIRS6.map(([dx, dy, dz]) => BLOCKS[getBlock(x + dx, y + dy, z + dz)].name),
  isNear: (x, y, z, name) => DIRS6.some(([dx, dy, dz]) => getBlock(x + dx, y + dy, z + dz) === B[name]),
  raycast(max = REACH, includeWater = false) {
    eyeRay();
    const r = raycast(eye, lookDir, max, includeWater);
    return r ? { block: BLOCKS[r.id].name, x: r.x, y: r.y, z: r.z, face: r.normal, distance: +r.t.toFixed(3) } : null;
  },
  columnInfo,
  blocks: () => BLOCKS.map(b => b.name),
  items: () => Object.keys(ITEMS),
  // simulation
  pause() {
    G.simFrozen = true;
    return 'Simulation paused';
  },
  resume() {
    G.simFrozen = false;
    G.acc = 0;
    return 'Simulation running';
  },
  // your player's steps; the world runs on the server
  step(n = 1) {
    for (let i = 0; i < n; i++) tick();
    return tickCount;
  },
  setSpeed(x) {
    G.simSpeed = Math.max(0, Math.min(10, +x || 0));
    return `Speed ×${G.simSpeed}`;
  },
  wait: ticks =>
    new Promise(res => {
      const end = tickCount + Math.max(1, ticks | 0);
      const off = on('tick', t => {
        if (t >= end) {
          off();
          res(t);
        }
      });
    }),
  random: rand,
  // events
  on,
  off: (ev, fn) => listeners[ev]?.delete(fn),
  // player
  observe() {
    const p = player;
    const r = this.raycast();
    return {
      tick: tickCount,
      pos: vec(p.pos),
      vel: vec(p.vel),
      yaw: +p.yaw.toFixed(4),
      pitch: +p.pitch.toFixed(4),
      onGround: p.onGround,
      inWater: p.inWater,
      hitWall: !!p.hitWall,
      flying: p.flying,
      health: p.health,
      hunger: p.hunger,
      thirst: +p.thirst.toFixed(2),
      energy: +p.energy.toFixed(2),
      bodyTemp: +p.bodyTemp.toFixed(2),
      wet: p.wet > 0,
      poisoned: p.poison > 0,
      bleeding: p.bleed > 0,
      burned: p.burn > 0,
      air: +p.air.toFixed(2),
      selected: G.selected,
      held: G.inv[G.selected]?.item ?? null,
      predatorsNear: animals
        .filter(a => a.sp.predator && a.pos.distanceTo(p.pos) < 16)
        .map(a => ({ type: a.type, distance: +a.pos.distanceTo(p.pos).toFixed(2) })),
      inventory: G.inv.map(s => (s ? { item: s.item, count: s.count } : null)),
      target: r,
      time: +G.dayTime.toFixed(4),
      weather: weather.type,
      season: seasonName().toLowerCase() || null,
      biome: biomeAtPos(p.pos.x, p.pos.z).key,
    };
  },
  control(c) {
    G.control = c ? { ...c } : null;
    if (!c) {
      mouse.left = mouse.right = false;
      G.prevAttack = false;
      mouse.wasUse = false;
    }
    return G.control;
  },
  look(yaw, pitch = player.pitch) {
    player.yaw = yaw;
    player.pitch = Math.max(-1.55, Math.min(1.55, pitch));
  },
  lookAt(x, y, z) {
    const dx = x - player.pos.x;
    const dy = y - (player.pos.y + EYE);
    const dz = z - player.pos.z;
    this.look(Math.atan2(-dx, -dz), Math.atan2(dy, Math.hypot(dx, dz)));
  },
  select(i) {
    selectSlot(i | 0);
    return G.inv[G.selected]?.item ?? null;
  },
  give: (name, count = 64) => {
    if (!ITEMS[name]) throw new Error(`Unknown item "${name}"`);
    return addItem(name, count) === 0 ? `Gave ${count} ${name}` : 'Inventory full';
  },
  teleport: (x, y, z) => {
    if (!Number.isFinite(x) || !Number.isFinite(z) || (y !== undefined && !Number.isFinite(y)))
      throw new Error('teleport(x, y, z): y may be left out (lands on the ground), x and z may not');
    player.pos.set(x, y ?? columnInfo(Math.floor(x), Math.floor(z)).h + 2, z);
    player.prev.copy(player.pos);
    player.vel.set(0, 0, 0);
  },
  here: () => [Math.floor(player.pos.x), Math.floor(player.pos.y), Math.floor(player.pos.z)],
  // blocks, items, recipes
  defineBlock() {
    throw new Error('New blocks come from mods now, written in Python: see docs/MODS.md');
  },
  addRecipe: r => {
    RECIPES.push(r);
    return RECIPES.length;
  },
  // world and environment
  newWorld(o = {}) {
    // playing alone: make a new world and go there (o: seed, mode, name, mods, and any setting)
    if (!net.single) throw new Error('Only when playing alone');
    const st = {};
    for (const k of Object.keys(DEFAULT_SETTINGS)) if (o[k] !== undefined) st[k] = o[k];
    send({
      t: 'create',
      name: o.name,
      seed: o.seed ?? seedFrom(''),
      mode: o.mode || 'survival',
      settings: { ...DEFAULT_SETTINGS, ...st },
      mods: o.mods ?? enabledMods(),
    });
    return 'Making a new world…';
  },
  openWorld(name) {
    if (!net.single) throw new Error('Only when playing alone');
    send({ t: 'open', name });
    return `Opening ${name}…`;
  },
  worlds: () => (net.lobby?.worlds || []).map(w => w.name),
  setSetting(k, v) {
    if (k === 'season') {
      applySetting(k, String(v)); // 'cycle', one it stays at, or 'none'
      return { ...settings };
    }
    if (k === 'needs') {
      applySetting(k, Math.max(0.1, Math.min(5, +v || 1))); // how fast food, water and energy go down: 1, or 0.5 for half
      return { ...settings };
    }
    if (!(k in SETTING_LABELS)) throw new Error(`Settings: ${Object.keys(SETTING_LABELS).join(', ')}`);
    applySetting(k, !!v);
    return { ...settings };
  },
  setTime: t => {
    // a number (0 sunrise, 0.25 noon, 0.5 sunset, 0.75 midnight) or one of those names
    const named = {
      sunrise: 0,
      day: 0.05,
      morning: 0.1,
      noon: 0.25,
      afternoon: 0.38,
      sunset: 0.48,
      dusk: 0.52,
      night: 0.75,
      midnight: 0.75,
    };
    if (typeof t === 'string') {
      if (!(t in named)) throw new Error(`Times: a number 0-1, or ${Object.keys(named).join(', ')}`);
      t = named[t];
    }
    if (!Number.isFinite(t)) throw new Error('setTime needs a number from 0 to 1, or a name like "noon"');
    G.dayTime = ((t % 1) + 1) % 1;
    send({ t: 'admin', op: 'time', value: G.dayTime });
  },
  setSeason: name => {
    send({ t: 'admin', op: 'season', value: String(name).toLowerCase() });
    return `Season: ${name}`;
  },
  setWeather: (type, seconds) => {
    forceWeather(type, seconds);
    send({ t: 'admin', op: 'weather', value: type });
    return `Weather: ${type}`;
  },
  spawn(type, count = 1) {
    let n = 0;
    for (let i = 0; i < count; i++) {
      const a = player.yaw;
      const x = player.pos.x - Math.sin(a) * 3 + (rand() - 0.5);
      const z = player.pos.z - Math.cos(a) * 3 + (rand() - 0.5);
      if (spawnAnimal(type, x, player.pos.y + 1, z, biomeAtPos(x, z).key)) n++;
    }
    return `Spawned ${n} ${type}`;
  },
  animals: () =>
    animals.map(a => ({
      id: a.id,
      type: a.type,
      predator: !!a.sp.predator,
      baby: !!a.baby,
      inLove: a.love > 0,
      pos: vec(a.pos),
      hp: a.hp,
    })),
  feed(id, item) {
    const a = animals.find(a => a.id === id);
    if (!a) throw new Error(`No animal with id ${id}`);
    return feedAnimal(a, item, false);
  },
  favoriteFoods: type => FAVORITE[type] || [],
  fishing: () => ({
    active: fishing.active,
    inWater: fishing.inWater,
    biting: fishing.biteWindow > 0,
    pos: fishing.active ? vec(fishing.pos) : null,
  }),
  setStat(k, v) {
    if (!['health', 'hunger', 'thirst', 'energy', 'bodyTemp', 'poison', 'bleed', 'burn'].includes(k))
      throw new Error('Stats: health, hunger, thirst, energy, bodyTemp, poison, bleed, burn');
    player[k] = +v;
    G.lastBars = '';
    return player[k];
  },
  async findBiome(name) {
    // the server knows the whole world: it finds the nearest place, and you go there
    if (!BIOMES.some(b => b.key === name)) throw new Error(`Biomes: ${BIOMES.map(b => b.key).join(', ')}`);
    const at = await ask({ t: 'admin', op: 'find', value: name });
    if (!at) return 'Not found nearby';
    player.pos.set(at[0], at[1], at[2]);
    player.prev.copy(player.pos);
    player.vel.set(0, 0, 0);
    G.safeSpawn = true;
    return `Teleported to ${BIOMES.find(b => b.key === name).name} at ${Math.floor(at[0])}, ${Math.floor(at[2])}`;
  },
  exportWorld: () => exportWorld(), // a promise of the world file as text
  importWorld(text, name) {
    importWorld(text, name);
    return 'Loading the world…';
  },
  setMode,
  save,
  print,
  // multiplayer
  // mods loaded in this page, and their data
  // the mods in this world (their game logic runs in Python on the server)
  mods: {
    get loaded() {
      return running.map(m => ({ ...m }));
    },
  },
  net: {
    say: text => say(text),
    players: () =>
      [...net.others.values()].map(o => ({ id: o.info.id, name: o.info.name, pos: vec(o.group.position) })),
    get online() {
      return G.online;
    },
    get id() {
      return net.id;
    },
  },
};
