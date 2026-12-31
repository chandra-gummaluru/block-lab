// The animals: how they look, move, eat, breed and hunt (what each kind is: species.js).
import { G } from './state.js';
import './player.js'; // load order: the module before this one runs first
import * as THREE from 'three';

import {
  B,
  BIOMES,
  BLOCKS,
  CHUNK,
  ITEMS,
  LAYER,
  MAX_ANIMALS,
  SEA,
  SEED,
  SOLID,
  TICK,
  biomeAtPos,
  blockAtPos,
  columnInfo,
  getBlock,
  getChunk,
  hash,
  hooks,
  makeRng,
  rand,
  settings,
  topAt,
} from './engine.js';

import { FAVORITE, SPECIES } from './species.js';
import { about, change, season } from './seasons.js';
import { ICONS } from './icons.js';

import { lightAt, scene } from './render.js';
import { weather } from './weather.js';
import { moveEntity } from './physics.js';
import { player } from './player.js';
import { consumeSelected } from './inventory.js';
import { heldTool, isNight, spawnDrop, wearTool } from './interaction.js';
import { hurt } from './survival.js';
import { toast } from './ui.js';
import { emit } from './scripting.js';
import { stepWild } from './critters.js';
import { petOf } from './pets.js';
import { send } from './net.js';

export const animals = [];

const matCache = {};
const geoCache = {};

const toonRamp = (() => {
  const t = new THREE.DataTexture(new Uint8Array([90, 90, 90, 255, 175, 175, 175, 255, 255, 255, 255, 255]), 3, 1);
  t.minFilter = t.magFilter = THREE.NearestFilter;
  t.needsUpdate = true;
  return t;
})();

const lambert = c => (matCache[c] ??= new THREE.MeshToonMaterial({ color: c, gradientMap: toonRamp }));
const hurtMat = new THREE.MeshLambertMaterial({ color: 0xff3030, emissive: 0x661010 });
const boxGeo = (x, y, z) => (geoCache[`${x},${y},${z}`] ??= new THREE.BoxGeometry(x, y, z));
/** Boxes made into one shape, coloured corner by corner, so that a whole body is drawn in one go: [width, height, length, x, y, z, colour]. */
export const toonAll = new THREE.MeshToonMaterial({ vertexColors: true, gradientMap: toonRamp });

export function mergeParts(parts) {
  const P = [];
  const N = [];
  const C = [];
  const I = [];
  const k = new THREE.Color();
  for (const [sx, sy, sz, x, y, z, col] of parts) {
    const b = new THREE.BoxGeometry(sx, sy, sz);
    const p = b.attributes.position;
    const n = b.attributes.normal;
    const at = P.length / 3;
    k.set(col);
    for (let i = 0; i < p.count; i++) {
      P.push(p.getX(i) + x, p.getY(i) + y, p.getZ(i) + z);
      N.push(n.getX(i), n.getY(i), n.getZ(i));
      C.push(k.r, k.g, k.b);
    }
    for (const i of b.index.array) I.push(i + at);
    b.dispose();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3));
  g.setIndex(I);
  return g;
}

export function buildModel(sp, fur) {
  const g = new THREE.Group();
  const head = new THREE.Group();
  const rig = { legs: [], tails: [], wings: [], head, meshes: [] };
  head.position.set(...sp.neck);
  g.add(head);
  for (const part of ['body', 'head']) {
    // what moves together is one shape
    const o = part === 'head' ? sp.neck : [0, 0, 0];
    const list = sp.parts
      .filter(p => p[0] === part)
      .map(([, sx, sy, sz, x, y, z, c]) => [sx, sy, sz, x - o[0], y - o[1], z - o[2], c === 'FUR' ? fur : c]);
    if (!list.length) continue;
    const mesh = new THREE.Mesh((geoCache[`${sp.name}:${fur}:${part}`] ??= mergeParts(list)), toonAll);
    rig.meshes.push(mesh);
    (part === 'head' ? head : g).add(mesh);
  }
  for (const [kind, sx, sy, sz, x, y, z, col] of sp.parts) {
    if (kind === 'body' || kind === 'head') continue;
    const mesh = new THREE.Mesh(boxGeo(sx, sy, sz), lambert(col === 'FUR' ? fur : col));
    rig.meshes.push(mesh);
    {
      const pivot = new THREE.Group();
      if (kind === 'tail' && sp.aquatic) {
        pivot.position.set(x, y, z - sz / 2);
        mesh.position.set(0, 0, sz / 2);
      } else {
        pivot.position.set(x, y + (kind === 'leg' ? 0 : sy / 2 - 0.02), z);
        mesh.position.set(0, -sy / 2, 0);
      }
      pivot.add(mesh);
      g.add(pivot);
      (kind === 'leg' ? rig.legs : kind === 'wing' ? rig.wings : rig.tails).push({
        pivot,
        sign: x < 0 !== z < 0 ? 1 : -1,
        side: Math.sign(x) || 1,
      });
    }
  }
  return { group: g, rig };
}

export function spawnAnimal(type, x, y, z, biomeKey, opts = {}) {
  if ((animals.length >= MAX_ANIMALS && opts.seed === undefined) || !SPECIES[type]) return null;
  const sp = SPECIES[type];
  const rng = makeRng(
    opts.seed !== undefined
      ? opts.seed * 65537 + 1
      : hash(Math.floor(x * 8), Math.floor(y * 8), Math.floor(z * 8), SEED) * 4294967296,
  );
  let fur = 0xffffff;
  if (sp.fur) {
    if (sp.fur.list) fur = sp.fur.list[(rng() * sp.fur.list.length) | 0];
    else
      fur = /snow|tundra|taiga_snow|snowy/.test(biomeKey)
        ? sp.fur.snow
        : /desert|badlands|savanna/.test(biomeKey)
          ? sp.fur.sand
          : sp.fur.default;
  }
  const { group, rig } = buildModel(sp, fur);
  const a = {
    id: ++G.animalIds,
    type,
    fur,
    sp,
    rng,
    pos: new THREE.Vector3(x, y, z),
    prev: new THREE.Vector3(x, y, z),
    vel: new THREE.Vector3(),
    hw: sp.w / 2,
    h: sp.h,
    yaw: rng() * Math.PI * 2,
    prevYaw: 0,
    targetYaw: 0,
    hp: sp.hp,
    moving: false,
    timer: rng() * 3,
    fleeT: 0,
    hurtT: 0,
    phase: rng() * 6,
    onGround: false,
    hitWall: false,
    group,
    rig,
    swimY: y,
  };
  a.targetYaw = a.prevYaw = a.yaw;
  group.position.copy(a.pos);
  group.rotation.y = a.yaw;
  scene.add(group);
  animals.push(a);
  if (opts.baby) {
    a.baby = true;
    a.growth = 0;
    a.breedCd = BREED_COOLDOWN;
    setGrowth(a);
  }
  return a;
}

export function spawnAnimalsFor(ch, heights) {
  if (animals.length >= MAX_ANIMALS - 4) return;
  const r = hash(ch.cx, 77, ch.cz, SEED + 61);
  if (r > 0.3) return;
  const col = (hash(ch.cx, 78, ch.cz, SEED) * LAYER) | 0;
  const bio = BIOMES[ch.biome[col]];
  if (!bio.animals.length) return;
  const type = bio.animals[(hash(ch.cx, 79, ch.cz, SEED) * bio.animals.length) | 0];
  if (rand() > about(type, ch.temp[col] / 255)) return;
  const sp = SPECIES[type];
  const n = 2 + ((hash(ch.cx, 80, ch.cz, SEED) * 3) | 0);
  for (let i = 0; i < n; i++) {
    const c = (col + i * 37) % LAYER;
    const lx = c & 15;
    const lz = c >> 4;
    const h = heights[c];
    const wx = ch.cx * CHUNK + lx + 0.5;
    const wz = ch.cz * CHUNK + lz + 0.5;
    if (sp.aquatic) {
      if (h > SEA - 2 || ch.data[c + SEA * LAYER] !== B.water) continue;
      spawnAnimal(type, wx, SEA - 1 - hash(wx | 0, 5, wz | 0, SEED) * Math.min(4, SEA - h - 1), wz, bio.key);
    } else {
      if (
        h < SEA ||
        !NATURAL.test(BLOCKS[ch.data[c + h * LAYER]].name) ||
        SOLID[ch.data[c + (h + 1) * LAYER]] ||
        ch.data[c + (h + 1) * LAYER] === B.water
      )
        continue; // (not on anybody's roof)
      spawnAnimal(type, wx, h + 1, wz, bio.key);
    }
  }
}

/** Now and then one more turns up out of sight, as long as there are only a few around, so that a walk in the woods always meets someone. */
// awake: also after dark, when the others are asleep somewhere
const WANT = 14;
const NO_YOUNG = /^(fish|crab|lizard|frog|snake|turtle|meerkat)$/;
/** In spring many of them have young ones with them. */
const young = (kind, t) => season.on && G.year < 0.28 && change(t) > 0.4 && !NO_YOUNG.test(kind) && rand() < 0.4;

const AWAKE = new Set(['fox', 'hedgehog', 'frog', 'raccoon', 'arctic_fox', 'beaver']);
const HERDS = new Set([
  'deer',
  'caribou',
  'zebra',
  'horse',
  'bison',
  'seal',
  'meerkat',
  'flamingo',
  'monkey',
  'penguin',
  'llama',
]);
let moreT = 0;

export function moreAnimals(dt) {
  if ((moreT -= dt) > 0 || settings.worldType !== 'normal') return;
  moreT = 1.5;
  if (
    animals.filter(
      a =>
        !a.sp.predator &&
        !a.sp.aquatic &&
        Math.abs(a.pos.x - player.pos.x) < 48 &&
        Math.abs(a.pos.z - player.pos.z) < 48,
    ).length >=
      (isNight() ? 4 : WANT) * about('', columnInfo(Math.floor(player.pos.x), Math.floor(player.pos.z)).t) ||
    animals.length >= MAX_ANIMALS - 6
  )
    return;
  const t = rand() * 6.283;
  const d = 18 + rand() * 22;
  const x = Math.floor(player.pos.x + Math.cos(t) * d);
  const z = Math.floor(player.pos.z + Math.sin(t) * d);
  const bio = biomeAtPos(x, z);
  const kinds = bio.animals.filter(
    k => !SPECIES[k]?.aquatic && (AWAKE.has(k) || !isNight()) && (WET_ONES.has(k) || !FOUL.has(weather.type)),
  );
  // not right in front of you
  const fx = -Math.sin(player.yaw);
  const fz = -Math.cos(player.yaw);
  if (!kinds.length || (d < 30 && fx * Math.cos(t) + fz * Math.sin(t) > 0.5)) return;
  let y = topAt(x, z);
  while (y > SEA - 2 && !NATURAL.test(BLOCKS[getBlock(x, y, z)].name)) {
    const n = BLOCKS[getBlock(x, y, z)].name;
    if (n !== 'air' && !/leaves|log|grass$|fern|flower|bush|shrub/.test(n)) return;
    y--;
  }
  if (
    !NATURAL.test(BLOCKS[getBlock(x, y, z)].name) ||
    SOLID[getBlock(x, y + 1, z)] ||
    SOLID[getBlock(x, y + 2, z)] ||
    getBlock(x, y + 1, z) === B.water
  )
    return;
  const kind = kinds[(rand() * kinds.length) | 0];
  if (rand() > about(kind, columnInfo(x, z).t)) return;
  for (let i = HERDS.has(kind) && rand() < 0.6 ? 2 : 1; i--;)
    spawnAnimal(kind, x + 0.5 + i * 0.3, y + 1, z + 0.5, bio.key);
  if (young(kind, columnInfo(x, z).t))
    for (let i = 1 + ((rand() * 2) | 0); i--;)
      spawnAnimal(kind, x + 0.3 + i * 0.4, y + 1, z + 0.3, bio.key, { baby: true });
}

const NATURAL = /^(grass|dirt|coarse_dirt|podzol|mud|snow|snow_block|sand|red_sand|gravel|terracotta.*|ice)$/;

export function spawnPredatorsFor(ch, heights) {
  if (hash(ch.cx, 81, ch.cz, SEED + 63) > 0.07 || animals.length >= MAX_ANIMALS - 4) return;
  // give new players a safe start
  if (Math.hypot(ch.cx * CHUNK + 8 - G.spawn[0], ch.cz * CHUNK + 8 - G.spawn[2]) < 40) return;
  const col = (hash(ch.cx, 82, ch.cz, SEED) * LAYER) | 0;
  const bio = BIOMES[ch.biome[col]];
  if (!bio.predators) return;
  const type = bio.predators[(hash(ch.cx, 83, ch.cz, SEED) * bio.predators.length) | 0];
  const n = type === 'wolf' ? 2 + ((hash(ch.cx, 84, ch.cz, SEED) * 2) | 0) : 1;
  for (let i = 0; i < n; i++) {
    const c = (col + i * 41) % LAYER;
    const h = heights[c];
    if (
      h < SEA ||
      !SOLID[ch.data[c + h * LAYER]] ||
      ch.data[c + (h + 1) * LAYER] === B.water ||
      SOLID[ch.data[c + (h + 1) * LAYER]]
    )
      continue;
    spawnAnimal(type, ch.cx * CHUNK + (c & 15) + 0.5, h + 1, ch.cz * CHUNK + (c >> 4) + 0.5, bio.key);
  }
}

// at night, predators come out of the dark
export function nightSpawns(dt) {
  if ((G.nightSpawnT += dt) < 20) return;
  G.nightSpawnT = 0;
  if (!settings.predators || !settings.animals || G.mode !== 'survival' || !isNight() || settings.worldType === 'empty')
    return;
  const near = animals.filter(a => a.sp.predator && a.pos.distanceTo(player.pos) < 48).length;
  if (near >= 4 || animals.length >= MAX_ANIMALS - 2) return;
  const ang = rand() * Math.PI * 2;
  const d = 24 + rand() * 16;
  const x = Math.floor(player.pos.x + Math.cos(ang) * d);
  const z = Math.floor(player.pos.z + Math.sin(ang) * d);
  const top = topAt(x, z);
  const ground = getBlock(x, top, z);
  if (!SOLID[ground] || getBlock(x, top + 1, z) !== 0 || lightAt(x, top + 1, z)) return;
  const bio = biomeAtPos(x, z);
  if (!bio.predators) return;
  const type = bio.predators[(rand() * bio.predators.length) | 0];
  if (rand() > about(type, columnInfo(x, z).t)) return;
  for (let i = 0; i < (type === 'wolf' ? 2 : 1); i++) spawnAnimal(type, x + 0.5 + i, top + 1, z + 0.5, bio.key);
}

export function removeAnimal(a) {
  scene.remove(a.group);
  animals.splice(animals.indexOf(a), 1);
}

// ----- bad weather: home, or under a tree (the server's animals do the same: wildlife.py, homes.py) -----
const FOUL = new Set(['rain', 'storm']);
const WET_ONES = new Set(['frog', 'turtle', 'crab', 'capybara', 'seal', 'penguin', 'flamingo']);
const HOMES = {
  burrow: ['rabbit', 'fox', 'arctic_fox', 'hedgehog', 'meerkat', 'lizard'],
  hollow_log: ['raccoon', 'squirrel', 'hedgehog'],
  den: ['fox', 'wolf', 'bear', 'boar'],
  beaver_door: ['beaver'],
};

/** Where it goes when it rains: { x, y, z, home } or null. */
function shelterFor(a) {
  const homes = Object.keys(HOMES)
    .filter(k => HOMES[k].includes(a.type))
    .map(k => B[k]);
  const [px, py, pz] = [a.pos.x, a.pos.y, a.pos.z].map(Math.floor);
  let best = null;
  let near = 1e9;
  for (let dx = -14; dx <= 14; dx++)
    for (let dz = -14; dz <= 14; dz++) {
      const x = px + dx;
      const z = pz + dz;
      const d = Math.hypot(dx, dz);
      if (d >= near && best?.home) continue;
      for (let y = py - 2; y <= py + 3; y++) {
        const home = homes.includes(getBlock(x, y, z));
        const dry =
          !home && !best?.home && d < near && SOLID[getBlock(x, y - 1, z)] && !getBlock(x, y, z) && topAt(x, z) > y + 1;
        if (!home && !dry) continue;
        if (home && best?.home && d >= near) continue;
        best = { x: x + 0.5, y, z: z + 0.5, home };
        near = d;
        break;
      }
    }
  return best;
}

/** In bad weather: where it's walking to, or null when it does as it likes. */
function shelterThink(a) {
  if (!FOUL.has(weather.type) || a.sp.aquatic || WET_ONES.has(a.type)) return void (a.dry = null);
  if (!a.dry || (a.dryT -= TICK) <= 0) {
    a.dry = shelterFor(a) || { none: true };
    a.dryT = 12;
  }
  return a.dry.none ? null : a.dry;
}

const isWater = (x, y, z) => blockAtPos(x, y, z) === B.water;

function updateAnimal(a, dt) {
  const sp = a.sp;
  const p = a.pos;
  const ch = getChunk(Math.floor(p.x) >> 4, Math.floor(p.z) >> 4);
  if (!ch || !ch.generated) return;
  a.timer -= dt;
  a.hurtT -= dt;
  a.fleeT -= dt;
  a.atkCd = (a.atkCd || 0) - dt;
  a.provoked = (a.provoked || 0) - dt;
  const dxp = p.x - player.pos.x;
  const dzp = p.z - player.pos.z;
  const distP = Math.hypot(dxp, dzp);
  const playerHere = G.mode === 'survival' && G.state !== 'dead' && G.state !== 'down';
  let chase = null;
  if (sp.predator) chase = predatorThink(a, distP, playerHere);
  else {
    chase = breedThink(a);
    // prey: run from nearby predators, from a sprinting player, or from loud noises
    for (const o of animals)
      if (o.sp.predator && Math.abs(o.pos.x - p.x) < 8 && Math.abs(o.pos.z - p.z) < 8) {
        a.fleeT = 2;
        a.fleeFrom = o.pos;
        break;
      }
    if (sp.skittish && a.fleeT <= 0 && distP < (player.noise > 0 ? 9 : 5) && (player.sprinting || player.noise > 0)) {
      a.fleeT = 2.5;
      a.fleeFrom = player.pos;
    }
  }
  if (chase && a.fleeT <= 0) {
    a.targetYaw = Math.atan2(-(chase.x - p.x), -(chase.z - p.z));
    a.moving = true;
  } else if (a.fleeT > 0) {
    const f = a.fleeFrom || player.pos;
    a.targetYaw = Math.atan2(-(p.x - f.x), -(p.z - f.z));
    a.moving = true;
  } // face away from the threat
  else if (!sp.predator && !(a.love > 0) && shelterThink(a)) {
    const { x, z, home } = a.dry;
    const d = Math.hypot(x - p.x, z - p.z);
    if (home && d < 1.5) {
      a.gone = true; // in it goes
      return;
    }
    a.targetYaw = Math.atan2(-(x - p.x), -(z - p.z));
    a.moving = d > 0.7;
  } else if (a.timer <= 0) {
    if (a.moving) {
      a.moving = false;
      a.timer = 2 + a.rng() * 5;
    } else {
      a.moving = true;
      a.timer = 1.5 + a.rng() * 4;
      a.targetYaw =
        !sp.predator && !sp.aquatic && distP > 13 && a.rng() < 0.4
          ? Math.atan2(dxp, dzp) + (a.rng() - 0.5)
          : a.rng() * Math.PI * 2;
    } // the peaceful ones drift your way, up to a point
  }
  let dy = a.targetYaw - a.yaw;
  dy = Math.atan2(Math.sin(dy), Math.cos(dy));
  a.yaw += Math.sign(dy) * Math.min(Math.abs(dy), 4 * dt);
  const fx = -Math.sin(a.yaw);
  const fz = -Math.cos(a.yaw);
  if (chase && !sp.predator && a.fleeT > 0) chase = null;
  const speed =
    (chase && sp.predator
      ? sp.predator.chase * (sp.swims && isWater(p.x, p.y + 0.3, p.z) ? 1.5 : 1)
      : sp.speed * (a.fleeT > 0 ? 2.2 : 1)) * (a.moving ? 1 : 0);
  const inWater = isWater(p.x, p.y + a.h * 0.5, p.z);
  if (sp.aquatic) {
    if (inWater) {
      if (a.moving && !isWater(p.x + fx * 0.8, p.y + 0.15, p.z + fz * 0.8)) {
        a.targetYaw += Math.PI;
        a.moving = true;
      }
      if (a.rng() < dt * 0.4) a.swimY = p.y + (a.rng() - 0.5) * 2;
      const wantY = isWater(p.x, a.swimY + 0.3, p.z) && isWater(p.x, a.swimY, p.z) ? a.swimY - p.y : 0;
      a.vel.set(fx * speed, Math.max(-1, Math.min(1, wantY)), fz * speed);
    } else {
      a.vel.x *= 0.9;
      a.vel.z *= 0.9;
      a.vel.y = Math.max(-30, a.vel.y - 24 * dt);
      if (a.onGround && a.rng() < dt * 3) {
        a.vel.y = 4;
        a.targetYaw += 2;
      }
    }
  } else {
    if (a.moving && a.fleeT <= 0 && !sp.swims && !(chase && sp.predator)) {
      const ax = p.x + fx * (a.hw + 0.6);
      const az = p.z + fz * (a.hw + 0.6);
      const below1 = getBlock(Math.floor(ax), Math.floor(p.y) - 1, Math.floor(az));
      const below2 = getBlock(Math.floor(ax), Math.floor(p.y) - 2, Math.floor(az));
      if (
        isWater(ax, p.y + 0.2, az) ||
        below1 === B.water ||
        (!SOLID[below1] && !SOLID[below2] && !SOLID[getBlock(Math.floor(ax), Math.floor(p.y) - 3, Math.floor(az))])
      ) {
        a.targetYaw = a.yaw + Math.PI * (0.6 + a.rng() * 0.8);
      }
    }
    const k = Math.min(1, (a.onGround ? 10 : 3) * dt);
    a.vel.x += (fx * speed - a.vel.x) * k;
    a.vel.z += (fz * speed - a.vel.z) * k;
    if (inWater) {
      a.vel.y = Math.min(a.vel.y + 30 * dt, 2.2);
    } else {
      a.vel.y = Math.max(-40, a.vel.y - 26 * dt);
      if (a.onGround && a.moving && (a.hitWall || sp.hop)) a.vel.y = sp.hop ? 5 : 7.6;
    }
  }
  moveEntity(a, dt);
  if (a.hitWall && a.onGround && !a.moving) a.targetYaw += 1;
  animate(a, dt, inWater);
}

function animate(a, dt, inWater) {
  const sp = a.sp;
  const moveAmt = Math.min(1, Math.hypot(a.vel.x, a.vel.z) / Math.max(0.5, sp.speed));
  a.phase += dt * (4 + sp.speed * 4) * (moveAmt > 0.05 ? 1 : 0.2);
  for (const l of a.rig.legs) l.pivot.rotation.x = Math.sin(a.phase) * 0.7 * moveAmt * l.sign;
  for (const t of a.rig.tails) {
    if (sp.aquatic) t.pivot.rotation.y = Math.sin(a.phase * 2) * 0.6;
    else t.pivot.rotation.z = Math.sin(a.phase * 0.7) * 0.25;
  }
  for (const w of a.rig.wings) w.pivot.rotation.z = (0.15 + Math.max(0, Math.sin(a.phase)) * 0.4 * moveAmt) * -w.side;
  a.rig.head.rotation.x = a.moving ? Math.sin(a.phase * 0.5) * 0.06 : Math.sin(a.phase * 0.3) * 0.15 - 0.12;
  a.waddle = sp.waddle ? Math.sin(a.phase) * 0.18 * moveAmt : 0;
  a.tilt = sp.aquatic && inWater ? -a.vel.y * 0.2 : 0;
  const hurtNow = a.hurtT > 0;
  if (hurtNow !== a.showHurt) {
    a.showHurt = hurtNow;
    for (const m of a.rig.meshes) {
      if (hurtNow) {
        m.userData.mat = m.material;
        m.material = hurtMat;
      } else if (m.userData.mat) m.material = m.userData.mat;
    }
  }
}

export function updateAnimals(dt) {
  const lim = Math.min(76, (G.RENDER_DIST + 1) * CHUNK);
  for (let i = animals.length - 1; i >= 0; i--) {
    const a = animals[i];
    a.prev.copy(a.pos);
    a.prevYaw = a.yaw;
    if (a.wild) {
      stepWild(a, dt);
      a.group.visible = Math.max(Math.abs(a.pos.x - player.pos.x), Math.abs(a.pos.z - player.pos.z)) < 56;
      if (a.group.visible) animate(a, dt, false);
      continue;
    }
    if (
      Math.abs(a.pos.x - player.pos.x) > lim ||
      Math.abs(a.pos.z - player.pos.z) > lim ||
      a.pos.y < -20 ||
      (isNight() &&
        !a.sp.predator &&
        !a.sp.aquatic &&
        !AWAKE.has(a.type) &&
        !a.baby &&
        !(a.breedCd > 0) &&
        a.pos.distanceTo(player.pos) > 16)
    ) {
      removeAnimal(a);
      continue;
    }
    // too far off to see: it waits
    const far = Math.max(Math.abs(a.pos.x - player.pos.x), Math.abs(a.pos.z - player.pos.z)) > 52;
    a.group.visible = !far;
    if (far) continue;
    updateAnimal(a, dt);
    if (a.gone) {
      removeAnimal(a);
      continue;
    }
    if (a.sp.eggs && !a.baby) {
      // hens lay an egg every few minutes
      a.eggT = (a.eggT ?? 120 + a.rng() * 240) - dt;
      if (a.eggT <= 0) {
        a.eggT = 240 + a.rng() * 240;
        spawnDrop('egg', 1, a.pos.x, a.pos.y + 0.2, a.pos.z, null, 0.6);
      }
    }
  }
}

// Predator brain: pick a target (the player or prey), avoid firelight, bite when close. Returns the position to
// chase.
function predatorThink(a, distP, playerHere) {
  const P = a.sp.predator;
  const p = a.pos;
  a.hunger = (a.hunger ?? a.rng() * 60) + TICK;
  // badly hurt: run
  if (a.hp < a.sp.hp * 0.3) {
    a.fleeT = 3;
    a.fleeFrom = player.pos;
    return null;
  }
  // (a torch in your hand counts too)
  const lit = lightAt(p.x, p.y + 0.5, p.z, 0.85) || (G.torch && distP < 7 ? player.pos.toArray() : null);
  // fire scares them
  if (lit) {
    a.fleeT = 1.5;
    a.fleeFrom = new THREE.Vector3(lit[0], lit[1], lit[2]);
    return null;
  }
  if (a.fleeT > 0) return null;
  let target = null;
  let best = Infinity;
  if (playerHere && settings.predators) {
    const r =
      P.aggro[isNight() ? 1 : 0] + (player.sprinting ? 3 : 0) + (player.noise > 0 ? 6 : 0) + (a.provoked > 0 ? 12 : 0);
    if (distP < r && !lightAt(player.pos.x, player.pos.y + 1, player.pos.z, 0.7)) {
      target = player;
      best = distP;
    }
  }
  if (a.hunger > 45)
    for (const o of animals) {
      if (!P.prey.includes(o.type)) continue;
      const d = o.pos.distanceTo(p);
      if (d < 14 && d < best) {
        best = d;
        target = o;
      }
    }
  if (!target) return null;
  if (best < a.hw + target.hw + 0.7 && Math.abs(target.pos.y - p.y) < 1.6 && a.atkCd <= 0) {
    a.atkCd = P.cooldown;
    bite(a, target);
  }
  return target.pos;
}

export function bite(a, t) {
  const P = a.sp.predator;
  const kx = t.pos.x - a.pos.x;
  const kz = t.pos.z - a.pos.z;
  const kl = Math.hypot(kx, kz) || 1;
  if (t === player) {
    hurt(P.damage, `A ${a.sp.name.toLowerCase()} got you.`);
    player.vel.x += (kx / kl) * 5;
    player.vel.z += (kz / kl) * 5;
    player.vel.y = Math.max(player.vel.y, 4);
    if (settings.injuries && rand() < P.bleed) {
      player.bleed = Math.max(player.bleed, 40);
      toast('You are bleeding');
    }
    if (P.poison) {
      player.poison = Math.max(player.poison, P.poison);
      toast('You were bitten: poisoned');
    }
  } else {
    t.hp -= P.damage;
    t.hurtT = 0.3;
    t.fleeT = 3;
    t.fleeFrom = a.pos;
    t.vel.x += (kx / kl) * 4;
    t.vel.z += (kz / kl) * 4;
    t.vel.y = 4;
    if (t.hp <= 0) {
      removeAnimal(t);
      a.hunger = 0;
    }
  }
}

// ----- Breeding: feed two adults of the same kind a food they like; a baby appears and grows up -----

const BREED_COOLDOWN = 300;
const GROW_TIME = 600; // seconds

export function feedAnimal(a, item, fromPlayer) {
  const fav = FAVORITE[a.type];
  if (fromPlayer && hooks.pet?.(a, item, fav)) return true;
  if (a.wild && fav?.includes(item)) {
    send({ t: 'wild', op: 'feed', id: a.wild.id, item });
    return true;
  }
  if (!item || !fav) return false;
  if (!fav.includes(item)) {
    if (fromPlayer && (ITEMS[item].food || item === 'plant_fiber'))
      toast(`${a.sp.name} doesn't eat that. Try: ${fav.map(n => ITEMS[n].display).join(', ')}`);
    return false;
  }
  if (a.baby) a.growth = Math.min(1, a.growth + 0.1);
  else if (a.breedCd > 0) {
    if (fromPlayer) toast(`This ${a.sp.name.toLowerCase()} isn't ready to breed again yet`);
    return false;
  } else a.love = 30;
  a.hp = Math.min(a.sp.hp, a.hp + 2);
  a.fleeT = 0;
  if (fromPlayer && G.mode === 'survival') consumeSelected();
  return true;
}

export function setGrowth(a) {
  const s = a.baby ? 0.5 + 0.5 * a.growth : 1;
  a.group.scale.setScalar(s);
  a.hw = (a.sp.w / 2) * s;
  a.h = a.sp.h * s;
}

// returns a position to walk to, or null
function breedThink(a) {
  a.love = (a.love || 0) - TICK;
  a.breedCd = (a.breedCd || 0) - TICK;
  if (a.baby) {
    a.growth = Math.min(1, a.growth + TICK / GROW_TIME);
    if (a.growth >= 1) a.baby = false;
    setGrowth(a);
    let mom = null;
    let best = 5; // stay near an adult of the same kind
    for (const o of animals)
      if (o.type === a.type && !o.baby) {
        const d = o.pos.distanceTo(a.pos);
        if (d < 24 && d > best) {
          best = d;
          mom = o;
        }
      }
    return mom ? mom.pos : null;
  }
  if (a.love <= 0) return null;
  let mate = null;
  let best = 12;
  for (const o of animals)
    if (o !== a && o.type === a.type && o.love > 0 && !o.baby) {
      const d = o.pos.distanceTo(a.pos);
      if (d < best) {
        best = d;
        mate = o;
      }
    }
  if (!mate) return null;
  if (best < a.hw + mate.hw + 0.6 && a.id < mate.id) {
    a.love = mate.love = 0;
    a.breedCd = mate.breedCd = BREED_COOLDOWN;
    const baby = spawnAnimal(
      a.type,
      (a.pos.x + mate.pos.x) / 2,
      Math.max(a.pos.y, mate.pos.y),
      (a.pos.z + mate.pos.z) / 2,
      biomeAtPos(a.pos.x, a.pos.z).key,
      { baby: true },
    );
    if (baby) {
      heartBurst(baby.pos, 6);
      emit('animalBorn', { id: baby.id, type: baby.type });
    }
    return null;
  }
  return mate.pos;
}

// Floating hearts over animals in love
const heartTex = new THREE.TextureLoader().load(ICONS.heartFull);
heartTex.magFilter = THREE.NearestFilter;
heartTex.colorSpace = THREE.SRGBColorSpace;
const floaters = [];

export function heartBurst(pos, n = 1) {
  for (let i = 0; i < n; i++) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: heartTex, transparent: true, depthWrite: false }));
    s.scale.setScalar(0.32);
    s.position.set(
      pos.x + (Math.random() - 0.5) * 0.6,
      pos.y + 0.8 + Math.random() * 0.4,
      pos.z + (Math.random() - 0.5) * 0.6,
    );
    scene.add(s);
    floaters.push({ s, life: 1.2 });
  }
}

export function updateFloaters(dt) {
  for (const a of animals)
    if (a.love > 0 && Math.random() < dt * 2.5)
      heartBurst({ x: a.group.position.x, y: a.group.position.y + a.h * 0.6, z: a.group.position.z });
  for (let i = floaters.length - 1; i >= 0; i--) {
    const f = floaters[i];
    f.life -= dt;
    f.s.position.y += dt * 0.7;
    f.s.material.opacity = Math.min(1, f.life * 1.5);
    if (f.life <= 0) {
      scene.remove(f.s);
      f.s.material.dispose();
      floaters.splice(i, 1);
    }
  }
}

// smooth motion between ticks
export function renderAnimals(alpha) {
  for (const a of animals) {
    a.group.position.lerpVectors(a.prev, a.pos, alpha);
    let dy = a.yaw - a.prevYaw;
    dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    a.group.rotation.set(
      a.tilt || 0,
      a.prevYaw + dy * alpha + (a.sp.slither ? Math.sin(a.phase * 1.5) * 0.25 : 0),
      a.waddle || 0,
    );
  }
}

export function rayBox(o, d, a) {
  const min = [a.pos.x - a.hw, a.pos.y, a.pos.z - a.hw];
  const max = [a.pos.x + a.hw, a.pos.y + a.h, a.pos.z + a.hw];
  const oo = [o.x, o.y, o.z];
  const dd = [d.x, d.y, d.z];
  let t0 = 0;
  let t1 = Infinity;
  for (let i = 0; i < 3; i++) {
    if (Math.abs(dd[i]) < 1e-9) {
      if (oo[i] < min[i] || oo[i] > max[i]) return Infinity;
      continue;
    }
    let ta = (min[i] - oo[i]) / dd[i];
    let tb = (max[i] - oo[i]) / dd[i];
    if (ta > tb) [ta, tb] = [tb, ta];
    t0 = Math.max(t0, ta);
    t1 = Math.min(t1, tb);
    if (t0 > t1) return Infinity;
  }
  return t0;
}

/** by: how hard an arrow hits; without it, what's in the hand does. */
export function attackAnimal(a, by = 0) {
  if (a.type === 'dog' || petOf(a)) return; // (nobody hurts those)
  hooks.hear('dig', a.pos, 'cloth');
  const tool = heldTool();
  const dmg =
    by || (!tool ? 1 : tool.type === 'axe' ? 3 + tool.tier : tool.type === 'pickaxe' ? 2 + tool.tier : 1 + tool.tier);
  // the server's: it says what comes of it
  if (a.wild) {
    send({ t: 'wild', op: 'hit', id: a.wild.id, n: dmg, far: by > 0 });
    a.hurtT = 0.3;
    if (!by) wearTool();
    player.exhaustion += 0.1;
    return;
  }
  a.hp -= dmg;
  a.hurtT = 0.3;
  if (a.sp.predator && a.hp > a.sp.hp * 0.3) a.provoked = 30;
  else {
    a.fleeT = 5;
    a.fleeFrom = player.pos;
  }
  if (!by) wearTool();
  const kx = a.pos.x - player.pos.x;
  const kz = a.pos.z - player.pos.z;
  const kl = Math.hypot(kx, kz) || 1;
  a.vel.x = (kx / kl) * 6;
  a.vel.z = (kz / kl) * 6;
  a.vel.y = 5;
  player.exhaustion += 0.1;
  if (a.hp <= 0) {
    removeAnimal(a);
    if (G.mode === 'survival' && !a.baby)
      for (const [item, lo, hi] of a.sp.drops) {
        const n = lo + Math.floor(a.rng() * (hi - lo + 1));
        if (n) spawnDrop(item, n, a.pos.x, a.pos.y + 0.6, a.pos.z);
      }
  }
}
