// Interaction: what the player looks at, mining, placing, using blocks, hitting animals, fishing, sleeping.
import { G, mayChange } from './state.js';
import './inventory.js'; // load order: the module before this one runs first
import * as THREE from 'three';

import {
  isLocked,
  DIRS6,
  opens,
  hingeAxis,
  B,
  BLOCKS,
  CROSS,
  ITEMS,
  MODEL,
  REACH,
  SHAPE,
  SITS,
  SOLID,
  sunk,
  toolDur,
  biomeAtPos,
  blockAtPos,
  dropsOf,
  formBox,
  getBlock,
  getMeta,
  hooks,
  mountOf,
  mountTurn,
  placeMeta,
  rand,
  setBlock,
  setCause,
  settings,
  shapeBoxes,
} from './engine.js';

import { CRACKS, camera, crack, crackMat, dayU, highlight, scene, shaderTime, solidMat } from './render.js';
import { splash } from './weather.js';
import { net, send } from './net.js';
import { EYE, eyeUp, player } from './player.js';
import { animals, attackAnimal, feedAnimal, rayBox } from './animals.js';
import { addItem, consumeSelected, roomFor, selectSlot, stackMax, takeIn, torchesBurn } from './inventory.js';
import { icon } from './icons.js';
import { bodyGeometry } from './bodies.js';
import { bow, slack } from './bow.js';
import { petOf } from './pets.js';
import { openInventory, toast } from './ui.js';
import { emit, logError } from './scripting.js';
import { breakFitting, useFitting } from './fittings.js';

export function raycast(o, d, max, hitWater = false) {
  let x = Math.floor(o.x);
  let y = Math.floor(o.y);
  let z = Math.floor(o.z);
  const sx = Math.sign(d.x);
  const sy = Math.sign(d.y);
  const sz = Math.sign(d.z);
  const tdx = sx ? Math.abs(1 / d.x) : Infinity;
  const tdy = sy ? Math.abs(1 / d.y) : Infinity;
  const tdz = sz ? Math.abs(1 / d.z) : Infinity;
  let tx = sx > 0 ? (x + 1 - o.x) * tdx : sx < 0 ? (o.x - x) * tdx : Infinity;
  let ty = sy > 0 ? (y + 1 - o.y) * tdy : sy < 0 ? (o.y - y) * tdy : Infinity;
  let tz = sz > 0 ? (z + 1 - o.z) * tdz : sz < 0 ? (o.z - z) * tdz : Infinity;
  let normal = [0, 0, 0];
  let t = 0;
  const hit = (x, y, z, id, normal, t) => ({
    x,
    y,
    z,
    id,
    normal,
    t,
    point: { x: o.x + d.x * t, y: o.y + d.y * t, z: o.z + d.z * t },
  });
  // the ray against the block's own boxes, moved down by `down`
  const boxed = (x, y, z, id, down) => {
    let best = null;
    for (const b of SHAPE[id]
      ? shapeBoxes(id, getMeta(x, y, z), x, y, z)
      : BLOCKS[id].form
        ? [formBox(BLOCKS[id], getMeta(x, y, z))]
        : [[0.1, 0, 0.1, 0.9, 0.9, 0.9]]) {
      let t0 = -Infinity;
      let t1 = Infinity;
      let n0 = null;
      for (let k = 0; k < 3; k++) {
        const oc = [o.x, o.y, o.z][k];
        const dc = [d.x, d.y, d.z][k];
        const at = [x, y - down, z][k];
        const lo = at + b[k];
        const hi = at + b[k + 3];
        if (Math.abs(dc) < 1e-9) {
          if (oc < lo || oc > hi) {
            t0 = Infinity;
            break;
          }
          continue;
        }
        const nn = [0, 0, 0];
        let a = (lo - oc) / dc;
        let c = (hi - oc) / dc;
        nn[k] = -Math.sign(dc);
        if (a > c) [a, c] = [c, a];
        if (a > t0) {
          t0 = a;
          n0 = nn;
        }
        if (c < t1) t1 = c;
      }
      if (t0 <= t1 && t0 >= 0 && t0 <= max && (!best || t0 < best.t)) best = hit(x, y, z, id, n0 || normal, t0);
    }
    return best;
  };
  while (t <= max) {
    const id = getBlock(x, y, z);
    const over = getBlock(x, y + 1, z);
    // running water: aim through it
    const ghost = id && !hitWater && BLOCKS[id].ghost;
    const form = id && !SHAPE[id] ? BLOCKS[id].form : null;
    // what stands on a half slab reaches down into the slab's own block
    const down = SITS[id] ? sunk(x, y, z) : 0;
    const low = SITS[over] ? sunk(x, y + 1, z) : 0;
    const above = low ? boxed(x, y + 1, z, over, low) : null;
    // a shaped block: the ray has to hit one of its boxes, not just enter the cell
    if (id && (SHAPE[id] || form || down) && !ghost) {
      const best = boxed(x, y, z, id, down);
      if (best && !(above && above.t < best.t)) return best;
    } else if (id && !ghost && (id !== B.water || hitWater)) return hit(x, y, z, id, normal, t);
    if (above) return above;
    if (tx < ty && tx < tz) {
      x += sx;
      t = tx;
      tx += tdx;
      normal = [-sx, 0, 0];
    } else if (ty < tz) {
      y += sy;
      t = ty;
      ty += tdy;
      normal = [0, -sy, 0];
    } else {
      z += sz;
      t = tz;
      tz += tdz;
      normal = [0, 0, -sz];
    }
  }
  return null;
}

/** The tool you are using: the one in your right hand (the selected hotbar slot), or else the one in your left hand. */
function handTool() {
  const r = G.inv[G.selected];
  if (r && ITEMS[r.item]?.tool) return [r, 'right'];
  const l = G.equip?.left;
  if (l && ITEMS[l.item]?.tool) return [l, 'left'];
  return [null, 'right'];
}

export const heldTool = () => {
  const [s] = handTool();
  return s ? ITEMS[s.item].tool : null;
};

function canHarvest(b) {
  const tool = heldTool();
  return !b.tier || (tool && tool.type === b.tool && tool.tier >= b.tier);
}

/** Whether what's in hand can take this block out at all: some need a tool of their own (only: 'pliers'), and pliers are no use on anything else. */
const rightTool = b => {
  const held = heldTool()?.type;
  return b.only ? held === b.only : held !== 'pliers';
};

function breakTime(id) {
  const b = BLOCKS[id];
  if (b.hardness < 0) return Infinity;
  if (b.hardness === 0) return 0.05;
  const tool = heldTool();
  const right = tool && tool.type === (b.only || b.tool);
  if (!canHarvest(b)) return b.hardness * 5;
  return Math.max(0.05, (b.hardness * 1.5) / (right ? tool.speed : 1));
}

const AHEAD = [
  [0, -1],
  [1, 0],
  [0, 1],
  [-1, 0],
];

/** Where the other half of a door (above) or a bed (its head, further on) is; null for anything else. The second half has 8 in its meta. */
function otherHalf(id, x, y, z, meta) {
  const m = MODEL[id];
  const d = meta & 8 ? -1 : 1;
  if (m?.door) return [x, y + d, z];
  if (m?.bed) {
    const [dx, dz] = AHEAD[meta & 3];
    return [x + dx * d, y, z + dz * d];
  }
  return null;
}

let buildToastAt = 0;

// a course world where staff turned building off for students
function buildingOff() {
  if (!G.rules || G.rules.build !== false) return false;
  if (performance.now() - buildToastAt > 3000) {
    buildToastAt = performance.now();
    hooks.toast?.('Building is turned off in this world.');
  }
  return true;
}

// whoever builds the world has locked this one (locks.py). Staff in a group's copy can still change it
const fixed = t => !!t && isLocked(t.x, t.y, t.z) && !mayChange();
let lockToastAt = 0;
function saysFixed() {
  if (performance.now() - lockToastAt < 2000) return;
  lockToastAt = performance.now();
  toast("This is part of the world. It can't be taken out");
}

// the padlock: right-click one block; left-click two corners for everything between them
let corner = null;
function padlock() {
  const t = G.target;
  if (!t || !(mouse.clicked || mouse.rightEdge)) return;
  const at = [t.x, t.y, t.z];
  if (mouse.rightEdge) send({ t: 'lock', at });
  else if (corner) {
    send({ t: 'lock', at: corner, to: at });
    corner = null;
  } else {
    corner = at;
    toast('Now left-click the opposite corner');
  }
}

// the player breaks a block (water flows in by itself through block updates)
function breakBlock(x, y, z) {
  if (buildingOff()) return;
  if (fixed({ x, y, z })) {
    saysFixed();
    return;
  }
  const id = getBlock(x, y, z);
  const b = BLOCKS[id];
  const breakMeta = getMeta(x, y, z);
  if (!id || b.hardness < 0) return;
  if (emit('blockBreak', { x, y, z, block: b.name })) return; // a script returned true: cancelled
  setCause('player');
  const ok = setBlock(x, y, z, id === B.ice ? B.water : 0);
  setCause('script');
  if (!ok) return;
  const other = otherHalf(id, x, y, z, breakMeta);
  // both halves of a door or a bed
  if (other && getBlock(...other) === id && (getMeta(...other) & 8) !== (breakMeta & 8)) {
    setCause('player');
    setBlock(...other, 0);
    setCause('script');
  }
  const twice = SHAPE[id] === 1 && breakMeta === 2; // a double slab is two slabs
  // (tired soil gives half: farm.py)
  const poor = b.crop === undefined && /_crop_3$/.test(b.name) && /_poor/.test(BLOCKS[getBlock(x, y - 1, z)].name);
  if (G.mode === 'survival' && canHarvest(b))
    for (const [name, n] of b.empties && breakMeta ? [[b.empties, 1]] : dropsOf(b))
      spawnDrop(name, twice ? n * 2 : poor ? Math.ceil(n / 2) : n, x + 0.5, y + 0.4, z + 0.5);
  if (b.hardness > 0) wearTool();
  player.exhaustion += 0.005;
  player.noise = 2;
  hooks.did?.('break');
}

function intersectsEntity(e, x, y, z) {
  const p = e.pos;
  return p.x - e.hw < x + 1 && p.x + e.hw > x && p.y < y + 1 && p.y + e.h > y && p.z - e.hw < z + 1 && p.z + e.hw > z;
}

/** Somebody who's down, in front of you: a bandage gets them up. */
function helpUp() {
  const at = new THREE.Vector3();
  for (const o of net.others.values()) {
    if (!o.down) continue;
    at.copy(o.group.position)
      .setY(o.group.position.y + 0.3)
      .sub(eye);
    const far = at.length();
    if (far > 4 || at.normalize().dot(lookDir) < 1 - 0.25 / Math.max(1, far)) continue;
    mouse.right = false;
    if (G.inv[G.selected]?.item !== 'bandage') {
      toast(`${o.info.name} needs a bandage: three plant fibres`);
      return true;
    }
    send({ t: 'help', id: o.info.id });
    consumeSelected();
    return true;
  }
  return false;
}

/** What they had in their hand is in the snare now. */
export function baited({ item }) {
  hooks.hear('place', null, 'leaf');
  if (G.mode === 'survival' && G.inv[G.selected]?.item === item) consumeSelected();
}

/** The compost they had in their hand is on the field now. */
export function composted({ at: [x, y, z] }) {
  hooks.hear('place', { x: x + 0.5, y, z: z + 0.5 }, 'earth');
  if (G.mode === 'survival' && G.inv[G.selected]?.item === 'compost') consumeSelected();
}

/** Put the bandage in your hand on yourself. */
function bandage() {
  const p = player;
  if (G.mode !== 'survival' || (p.bleed <= 0 && p.burn <= 0 && p.health >= 20)) return;
  p.bleed = 0;
  p.burn = 0;
  p.health = Math.min(20, p.health + 3);
  consumeSelected();
  toast('Bandaged');
}

function useItem() {
  if (!hooks.may('use', G.target)) return;
  if (helpUp()) return;
  // a wound comes before whatever they're looking at
  if (G.inv[G.selected]?.item === 'bandage' && (player.bleed > 0 || player.burn > 0)) {
    bandage();
    mouse.right = false;
    return;
  }
  const snare = G.target && BLOCKS[G.target.id].name.startsWith('snare');
  if (snare && G.online) {
    send({ t: 'hunt', at: [G.target.x, G.target.y, G.target.z], item: G.inv[G.selected]?.item ?? null });
    mouse.right = false;
    return;
  }
  // a moving machine is nearer than the block behind it
  if (hooks.useMachine?.(eye, lookDir, G.target ? G.target.t : REACH)) return;
  if (G.target) {
    const def = BLOCKS[G.target.id];
    if (
      emit('use', {
        x: G.target.x,
        y: G.target.y,
        z: G.target.z,
        block: def.name,
        item: G.inv[G.selected]?.item ?? null,
      })
    )
      return;
    // a mod's tool, on the block (api.onBlock)
    if (hooks.useBlock?.(G.target, G.inv[G.selected]?.item)) {
      mouse.right = false;
      hooks.did?.('use');
      return;
    }
    const use = USE[def.name];
    if (use) {
      let r;
      setCause('player');
      try {
        r = use(G.target.x, G.target.y, G.target.z);
      } catch (e) {
        logError(e.message);
      }
      setCause('script');
      if (r) return;
    } else if (def.usable && !def.container) {
      hooks.use(G.target.x, G.target.y, G.target.z);
      return;
    } // a mod block: its on_use runs on the server
    if (G.target.id === B.crafting_table && !G.control) {
      openInventory(3);
      return;
    }
    // a workstation: its screen (ui.js)
    if (def.station && !G.control) {
      hooks.openStation?.(def.station);
      return;
    }
    const { x: tx, y: ty, z: tz } = G.target;
    if (def.toggle) {
      // open or close a door, trapdoor or gate (both halves of a door)
      if (buildingOff()) return;
      const id = G.target.id;
      const was = getMeta(tx, ty, tz);
      const m = was ^ 4;
      const all = [[tx, tz]];
      if (MODEL[id]?.flip)
        for (const s of [-1, 1]) {
          // the whole of a wide trapdoor opens at once
          const [dx, , dz] = hingeAxis(was);
          for (
            let k = 1;
            k < 8 &&
            getBlock(tx + s * k * dx, ty, tz + s * k * dz) === id &&
            getMeta(tx + s * k * dx, ty, tz + s * k * dz) === was;
            k++
          )
            all.push([tx + s * k * dx, tz + s * k * dz]);
        }
      setCause('player');
      for (const [x, z] of all) setBlock(x, ty, z, id, m);
      if (MODEL[G.target.id]?.door) {
        const oy = m & 8 ? ty - 1 : ty + 1;
        if (getBlock(tx, oy, tz) === G.target.id) setBlock(tx, oy, tz, G.target.id, m ^ 8);
      }
      setCause('script');
      player.noise = 2;
      hooks.did?.('use');
      return;
    }
    const inHand = G.inv[G.selected]; // (a part you hold goes against a terminal)
    if (
      def.sign &&
      def.sign !== 'meter' &&
      !G.control &&
      !(def.sign === 'label' && inHand && ITEMS[inHand.item].block !== undefined)
    ) {
      if (!buildingOff()) hooks.editSign?.(tx, ty, tz);
      mouse.right = false;
      return;
    }
    if (def.map && !G.control) {
      mouse.right = false;
      hooks.readMap?.(tx, ty, tz);
      return;
    }
    // a chest, barrel or shelves (ui.js)
    if (def.container && !G.control) {
      hooks.openBox?.([tx, ty, tz], def);
      return;
    }
    if (def.sleep) {
      trySleep(tx, ty, tz);
      return;
    }
  }
  // a conduit or a cover plate goes into the block
  if (useFitting(G.inv[G.selected], buildingOff)) {
    mouse.right = false;
    return;
  }
  if (G.inv[G.selected]?.item === 'book') {
    hooks.readBook(G.inv[G.selected].book);
    mouse.right = false;
    return;
  }
  {
    const it = ITEMS[G.inv[G.selected]?.item];
    if (it?.read) {
      hooks.readBook(...it.read);
      mouse.right = false;
      return;
    }
  }
  // an item a mod does something with
  const modUse = G.inv[G.selected] && G.itemUse?.get(G.inv[G.selected].item);
  // once for each click, however long it's held
  if (modUse && modUse() !== false) {
    mouse.right = false;
    return;
  }
  // Water: drink with an empty hand, fill an empty flask or a pail, or pour a pail out
  const held = G.inv[G.selected];
  const pail = held && BLOCKS[ITEMS[held.item]?.block ?? 0];
  if (useBucket(held, pail)) {
    mouse.right = false;
    return;
  }
  if (!held || held.item === 'flask_empty' || pail.fills || pail.empties) {
    eyeRay();
    const w = raycast(eye, lookDir, REACH, true);
    if (w && (w.id === B.water || BLOCKS[w.id].wet) && (!G.target || w.t <= G.target.t + 0.01)) {
      if (pail?.fills || pail?.empties) {
        swapHeld(pail.fills || pail.empties);
        splash(w.point.x, w.point.y, w.point.z);
        toast(pail.fills ? `Filled: ${ITEMS[pail.fills].display}` : 'Poured back');
        mouse.right = false;
      } else useWater(held);
      return;
    }
  }
  const s = held;
  if (!s) return;
  if (s.item === 'torch' && torchesBurn()) return; // carried, not left standing
  let it = ITEMS[s.item];
  // on a floor or a ceiling it stands the other way
  if (it.block !== undefined && G.target?.normal[1] && BLOCKS[it.block].upright) it = ITEMS[BLOCKS[it.block].upright];
  if (s.item === 'bandage') {
    bandage();
    return;
  }
  if (G.target && it.tool?.type === 'hoe') {
    till();
    return;
  }
  if (s.item === 'field_map') {
    mouse.right = false;
    hooks.openChart();
    return;
  }
  if (ITEMS[s.item]?.note) {
    mouse.right = false;
    hooks.readNote(ITEMS[s.item]);
    return;
  }
  if (s.item === 'compost' && G.target) {
    if (!buildingOff() && G.online) send({ t: 'farm', at: [G.target.x, G.target.y, G.target.z] });
    mouse.right = false;
    return;
  }
  // sow seeds (or plant a potato, an onion set...) in tilled soil
  if (G.target && it.plant && BLOCKS[G.target.id].farmland) {
    const { x, y, z } = G.target;
    if (getBlock(x, y + 1, z) || buildingOff()) return;
    setCause('player');
    const ok = setBlock(x, y + 1, z, B[it.plant]);
    setCause('script');
    if (ok && G.mode === 'survival') consumeSelected();
    return;
  }
  if (it.info) {
    consume(s, it);
    return;
  }
  if (it.block === undefined || !G.target) return;
  // a second slab on a slab of the same kind makes a full block
  if (SHAPE[it.block] === 1 && G.target.id === it.block) {
    const m = getMeta(G.target.x, G.target.y, G.target.z);
    const n = G.target.normal[1];
    if ((m === 0 && n === 1) || (m === 1 && n === -1)) {
      if (buildingOff() || emit('blockPlace', { x: G.target.x, y: G.target.y, z: G.target.z, block: s.item })) return;
      setCause('player');
      const ok = setBlock(G.target.x, G.target.y, G.target.z, it.block, 2);
      setCause('script');
      if (ok && G.mode === 'survival') consumeSelected();
      return;
    }
  }
  let x = G.target.x + G.target.normal[0];
  let y = G.target.y + G.target.normal[1];
  let z = G.target.z + G.target.normal[2];
  // replace plants
  if (CROSS[G.target.id]) {
    x = G.target.x;
    y = G.target.y;
    z = G.target.z;
  }
  const cur = getBlock(x, y, z);
  if (cur !== 0 && cur !== B.water && !CROSS[cur] && !BLOCKS[cur].ghost) return;
  if (SOLID[it.block] && (intersectsEntity(player, x, y, z) || animals.some(a => intersectsEntity(a, x, y, z)))) return;
  if (
    CROSS[it.block] &&
    !SOLID[getBlock(x, y - 1, z)] &&
    !(it.block === B.lily_pad && getBlock(x, y - 1, z) === B.water) &&
    it.block !== B.vine
  )
    return;
  if (emit('blockPlace', { x, y, z, block: s.item })) return;
  if (buildingOff()) return;
  let meta = placeMeta(it.block, G.target, player.yaw);
  // beside another trapdoor it turns the same way, and becomes part of it
  if (MODEL[it.block]?.flip)
    for (const [dx, dz] of [
      [1, 0],
      [-1, 0],
      [0, 1],
      [0, -1],
    ]) {
      const m = getMeta(x + dx, y, z + dz);
      if (getBlock(x + dx, y, z + dz) === it.block && !!dx === !!hingeAxis(m)[0]) {
        meta = m;
        break;
      }
    }
  const second = otherHalf(it.block, x, y, z, meta);
  if (second) {
    // a door or a bed needs two blocks of room
    const there = getBlock(...second);
    if ((there !== 0 && !CROSS[there]) || second[1] >= 128) return;
    if (
      MODEL[it.block].bed &&
      (intersectsEntity(player, ...second) || animals.some(a => intersectsEntity(a, ...second)))
    )
      return;
  }
  setCause('player');
  // mod parts turn to face the way the player is looking: 0 north, 1 east, 2 south, 3 west
  if (BLOCKS[it.block].facing && !SHAPE[it.block]) {
    const fx = -Math.sin(player.yaw);
    const fz = -Math.cos(player.yaw);
    meta = Math.abs(fx) > Math.abs(fz) ? (fx > 0 ? 1 : 3) : fz > 0 ? 2 : 0;
  }
  if (BLOCKS[it.block].mount) meta = mountMeta(BLOCKS[it.block], G.target, meta);
  meta = lineUp(BLOCKS[it.block], x, y, z, meta);
  if (G.away) meta = hooks.turned?.([x, y, z]) ?? meta;
  G.placing = s.item;
  const placed = setBlock(x, y, z, it.block, meta);
  G.placing = null;
  if (placed && second) setBlock(...second, it.block, meta | 8);
  setCause('script');
  if (placed) hooks.did?.('place');
  if (placed && G.mode === 'survival') consumeSelected();
  if (placed && BLOCKS[it.block].sign && !G.control) {
    mouse.right = false;
    hooks.editSign?.(x, y, z);
  }
}

/** What a part is fixed to: the wall or ceiling you click, or the same as the part you click beside. On a wall it points the way you click from the middle: up, right, down or left. */
function mountMeta(def, hit, meta) {
  const on = BLOCKS[hit.id];
  const [nx, ny, nz] = hit.normal;
  let m = 0;
  if (on.mount) m = mountOf(on, getMeta(hit.x, hit.y, hit.z));
  else if (SOLID[hit.id]) m = ny > 0 ? 0 : ny < 0 ? 5 : nz > 0 ? 1 : nx < 0 ? 2 : nz < 0 ? 3 : 4;
  // on top of a wire that came up a wall: past the top of the wall, it stands
  if (m > 0 && m < 5 && ny > 0 && def.facing) {
    const [a, b, c] = mountTurn(m, [0, -1, 0]);
    if (!SOLID[getBlock(hit.x + a, hit.y + 1 + b, hit.z + c)]) m = 0;
  }
  if (!m || !def.facing) return (def.facing ? meta & 3 : 0) | (m << 2);
  if (m === 5) return ((meta & 3) ^ (meta & 1 ? 0 : 2)) | (m << 2);
  const [rx, , rz] = mountTurn(m, [1, 0, 0]);
  const u = hit.point.y - hit.y - 0.5;
  const r = (hit.point.x - hit.x - 0.5) * rx + (hit.point.z - hit.z - 0.5) * rz;
  return (
    (Math.abs(u) >= Math.abs(r) || Math.max(Math.abs(u), Math.abs(r)) < 0.2 ? (u < -0.2 ? 2 : 0) : r > 0 ? 1 : 3) |
    (m << 2)
  );
}

/** A part with one pin, or with pipe flanges, turns to meet the wire or pipe that's already beside it. With nothing to meet it stays as it is. */
function lineUp(def, x, y, z, meta) {
  const pins = Array.isArray(def.connects) ? def.connects.filter(s => s !== 'down' && s !== 'up') : [];
  const taps = Array.isArray(def.plumb) ? def.plumb : [];
  if (!def.facing || (pins.length !== 1 && !taps.length)) return meta;
  const OUT = { front: [0, 0, -1], right: [1, 0, 0], back: [0, 0, 1], left: [-1, 0, 0] };
  const m = mountOf(def, meta);
  const at = (side, f) => {
    const b = OUT[side][1];
    let [a, , c] = OUT[side];
    for (let i = 0; i < f; i++) [a, c] = [-c, a];
    const d = mountTurn(m, [a, b, c]);
    return BLOCKS[getBlock(x + d[0], y + d[1], z + d[2])];
  };
  const plug = f => {
    const b = OUT[pins[0]][1];
    let [a, , c] = OUT[pins[0]];
    for (let i = 0; i < f; i++) [a, c] = [-c, a];
    const d = mountTurn(m, [a, b, c]);
    return opens(
      x + d[0],
      y + d[1],
      z + d[2],
      DIRS6.findIndex(e => e.every((v, i) => v === -d[i])),
    );
  };
  const fits = f =>
    (pins.length === 1 && ((at(pins[0], f).form === 'wire' && at(pins[0], f).group !== 'power') || plug(f)) ? 1 : 0) +
    taps.reduce((n, s) => n + (at(s, f).form === 'pipe' || at(s, f).plumb ? 1 : 0), 0);
  let best = meta & 3;
  let most = fits(best);
  for (const f of [0, 1, 2, 3])
    if (fits(f) > most) {
      best = f;
      most = fits(f);
    }
  return (meta & ~3) | best;
}

/** A hoe turns grass or dirt into tilled soil (clearing grass or flowers on top). */
function till() {
  const { x, y, z, id } = G.target;
  if (id !== B.grass && id !== B.dirt) {
    if (!BLOCKS[id].farmland) toast('Use a hoe on grass or dirt');
    return;
  }
  const up = getBlock(x, y + 1, z);
  if (up && !CROSS[up]) return;
  if (buildingOff()) return;
  setCause('player');
  if (up) setBlock(x, y + 1, z, 0);
  const ok = setBlock(x, y, z, B.farmland);
  setCause('script');
  if (ok) {
    wearTool();
    player.exhaustion += 0.01;
  }
}

/** One of the held item becomes another (a pail is filled or emptied). In creative a stack stays as it is, and you're given one of the other if you have none. */
export function swapHeld(to) {
  const s = G.inv[G.selected];
  if (s.count === 1) {
    G.inv[G.selected] = { item: to, count: 1 };
    G.invDirty = true;
  } else if (G.mode === 'creative') {
    if (!G.inv.some(x => x?.item === to)) addItem(to, 1);
  } else {
    consumeSelected();
    dropAtFeet(to, addItem(to, 1));
  }
}

/** Using a pail that's standing (or hanging) somewhere: fill a flask or drink from it, or pour from one pail to another.
 *  A full pail's meta counts what has been taken from it. Returns true if something happened. */
function useBucket(held, pail) {
  const t = G.target;
  const def = t && BLOCKS[t.id];
  if (!def?.fills && !def?.empties) return false;
  const put = (name, meta = 0) => {
    setCause('player');
    setBlock(t.x, t.y, t.z, B[name], meta);
    setCause('script');
  };
  if (def.fills) {
    if (pail?.empties !== def.name || buildingOff()) return false;
    put(def.fills);
    swapHeld(pail.empties);
    toast('Poured');
    return true;
  }
  const used = getMeta(t.x, t.y, t.z);
  if (pail?.fills && used === 0) {
    if (!buildingOff()) {
      put(def.empties);
      swapHeld(pail.fills);
      toast('Poured');
    }
    return true;
  }
  if (held ? held.item !== 'flask_empty' : G.mode !== 'survival' || !settings.thirst || player.thirst >= 20)
    return false;
  if (buildingOff()) return true;
  useWater(held);
  if (used + 1 >= (def.holds || 1)) put(def.empties);
  else put(def.name, used + 1);
  return true;
}

/** Milk a cow or goat into an empty pail. */
export function milk(a) {
  if (!['cow', 'goat'].includes(a.type) || a.baby) {
    toast('Only grown cows and goats give milk');
    return;
  }
  if (a.milkedAt !== undefined && performance.now() - a.milkedAt < 120000) {
    toast(`This ${a.sp.name.toLowerCase()} has been milked recently`);
    return;
  }
  a.milkedAt = performance.now();
  if (G.mode === 'survival') consumeSelected();
  addItem('milk_pail', 1);
  toast('Milked');
}

const salty = () => /ocean|beach/.test(biomeAtPos(player.pos.x, player.pos.z).key);

function useWater(held) {
  hooks.hear(held ? 'pour' : 'drink');
  if (held) {
    held.item = salty() ? 'flask_salt' : 'flask_dirty';
    G.invDirty = true;
    toast(salty() ? 'Filled with sea water' : 'Filled with river water. Boil it at a campfire.');
    return;
  }
  if (G.mode !== 'survival' || !settings.thirst) return;
  if (salty()) {
    player.thirst = Math.max(0, player.thirst - 2);
    toast('Salt water: that made you thirstier');
    return;
  }
  player.thirst = Math.min(20, player.thirst + 3);
  if (rand() < 0.2) {
    player.poison = Math.max(player.poison, 15);
    toast('That water made you feel sick');
  } else toast('You drank some water');
}

// eat or drink the held item
function consume(s, it) {
  const f = it.info;
  const p = player;
  if (G.mode !== 'survival') return;
  const hungry = settings.hunger && f.food && p.hunger < 20;
  const thirsty = settings.thirst && f.drink && p.thirst < 20;
  if (!hungry && !thirsty && !(f.drink < 0)) {
    toast(f.drink ? 'You are not thirsty' : 'You are not hungry');
    return;
  }
  hooks.hear(f.drink && !f.food ? 'drink' : 'eat');
  if (f.food && settings.hunger) p.hunger = Math.min(20, p.hunger + f.food);
  if (f.drink && settings.thirst) p.thirst = Math.max(0, Math.min(20, p.thirst + f.drink));
  // a stack brought from creative
  if (f.empty && s.count > 1) {
    consumeSelected();
    dropAtFeet(f.empty, addItem(f.empty, 1));
  } else if (f.empty) {
    s.item = f.empty;
    G.invDirty = true;
  } else consumeSelected();
  if (f.poison && rand() < f.poison[0]) {
    p.poison = Math.max(p.poison, f.poison[1]);
    toast(`${it.display}: you feel sick`);
  } else
    toast(
      f.drink < 0 ? 'Salt water: that made you thirstier' : `${f.drink && !f.food ? 'Drank' : 'Ate'} ${it.display}`,
    );
}

const burnsOnFire = it =>
  ITEMS[it]?.tags?.some(t => t === 'log' || t === 'planks') ||
  /(^|_)(log|planks)$/.test(it) ||
  ['stick', 'coal', 'charcoal'].includes(it);

const fire = m => (G.away ? hooks.campfire(m) : send(m));

/** A campfire: more wood on it, a torch or flint and steel to light it, and a click with anything that isn't to be put down puts it out. */
function tend(name, at) {
  const it = G.inv[G.selected]?.item;
  const wood = it && burnsOnFire(it);
  if (buildingOff()) return true;
  if (['torch', 'flint_and_steel'].includes(it) && name === 'campfire_out') fire({ t: 'fire', op: 'light', at });
  else if (wood) fire({ t: 'fire', op: 'add', at, item: it });
  else if (it && ITEMS[it].block !== undefined) return false;
  else if (name === 'campfire') {
    if (mouse.rightEdge) fire({ t: 'fire', op: 'out', at });
  } else toast('Right-click with wood to add some, or with a torch or flint and steel to light it');
  mouse.placeCd = 0.5;
  return true;
}

hooks.fire = m => {
  if (!m.ok) return;
  if (m.op === 'take') {
    if (addItem(m.item, 1)) dropAtFeet(m.item, 1);
    hooks.hear('place', null, 'part');
    toast(`Took ${ITEMS[m.item].display} off the fire`);
    return;
  }
  if (G.mode !== 'survival') return;
  const s = G.inv[G.selected];
  hooks.hear(m.op === 'light' ? 'strike' : ['out', 'cook'].includes(m.op) ? 'hiss' : 'place', null, 'wood');
  if (m.op === 'light') wearTool();
  else if (s?.item === m.item) consumeSelected();
};

/** A campfire: what's in the hand goes on it if it cooks, and what's on it comes off. Three things at once. */
function cookAt(name, at) {
  const s = G.inv[G.selected];
  // (what's done comes off before more goes on)
  const done = hooks.seenAt?.(...at)?.some(x => x && !ITEMS[x[0]]?.info?.cook);
  if (name === 'campfire' && s && !done && ITEMS[s.item].info?.cook) {
    if (mouse.rightEdge) fire({ t: 'fire', op: 'cook', at, item: s.item });
    return true;
  }
  // (with wood or a light in the hand, that's for the fire)
  if (
    !hooks.seenAt?.(...at)?.some(Boolean) ||
    (s && (burnsOnFire(s.item) || s.item === 'flint_and_steel' || (s.item === 'torch' && name === 'campfire_out')))
  )
    return false;
  if (mouse.rightEdge) fire({ t: 'fire', op: 'take', at });
  return true;
}

// ----- Fishing: cast a bobber, wait for a bite, right-click while it dips to reel in a catch -----
export const fishing = {
  active: false,
  pos: new THREE.Vector3(),
  vel: new THREE.Vector3(),
  inWater: false,
  landed: false,
  biteT: 0,
  biteWindow: 0,
};

const bobber = new THREE.Group();

{
  const red = new THREE.Mesh(
    new THREE.BoxGeometry(0.16, 0.12, 0.16),
    new THREE.MeshLambertMaterial({ color: 0xd83030 }),
  );
  const white = new THREE.Mesh(
    new THREE.BoxGeometry(0.16, 0.08, 0.16),
    new THREE.MeshLambertMaterial({ color: 0xf2f2f2 }),
  );
  white.position.y = 0.1;
  bobber.add(red, white);
}

const lineGeo = new THREE.BufferGeometry();
lineGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(6), 3));
const fishLine = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0x2a2a2a }));
fishLine.frustumCulled = false;
const BIG = 0.12; // how often what bites is a big one
const CATCH_EXTRA = ['stick', 'plant_fiber', 'nuts', 'coal', 'bandage', 'flask_empty'];

function castOrReel() {
  if (!fishing.active) {
    eyeRay();
    Object.assign(fishing, { active: true, inWater: false, landed: false, biteT: 0, biteWindow: 0 });
    fishing.pos.copy(eye).addScaledVector(lookDir, 0.6);
    fishing.vel.copy(lookDir).multiplyScalar(11);
    fishing.vel.y += 3;
    scene.add(bobber, fishLine);
    return;
  }
  if (fishing.big) {
    hooks.bigFish?.('reel');
    return;
  }
  if (fishing.biteWindow > 0 && G.online && hooks.bigFish && rand() < BIG) {
    Object.assign(fishing, { big: true, biteWindow: 0 });
    hooks.bigFish('bite', fishing.pos.toArray());
    return;
  }
  if (fishing.biteWindow > 0) {
    // reeled in at the right moment
    const r = rand();
    const sea = /ocean/.test(biomeAtPos(fishing.pos.x, fishing.pos.z).key);
    const item = r < (sea ? 0.82 : 0.72) ? 'raw_fish' : CATCH_EXTRA[(rand() * CATCH_EXTRA.length) | 0];
    addItem(item, 1);
    toast(`Caught: ${ITEMS[item].display}`);
    emit('fishCaught', { item });
  } else if (fishing.inWater) toast('Nothing on the line');
  wearTool();
  endFishing();
}

export function endFishing() {
  if (fishing.big) hooks.bigFish?.('lost');
  fishing.active = fishing.big = false;
  scene.remove(bobber, fishLine);
}

hooks.fishOff = () => {
  if (!fishing.big) return;
  fishing.big = false;
  wearTool();
  endFishing();
};

function fishingTick(dt) {
  if (!fishing.active) return;
  const f = fishing;
  if (G.inv[G.selected]?.item !== 'fishing_rod' || f.pos.distanceTo(player.pos) > 24) {
    endFishing();
    return;
  }
  if (!f.inWater && !f.landed) {
    f.vel.y -= 20 * dt;
    f.pos.addScaledVector(f.vel, dt);
    const id = blockAtPos(f.pos.x, f.pos.y, f.pos.z);
    if (id === B.water) {
      f.inWater = true;
      f.vel.set(0, 0, 0);
      splash(f.pos.x, f.pos.y + 0.3, f.pos.z);
      const fishNear = animals.some(a => a.sp.aquatic && a.pos.distanceTo(f.pos) < 10);
      f.biteT = (4 + rand() * 14) * (fishNear ? 0.5 : 1);
    } else if (SOLID[id] || f.pos.y < 0) {
      f.landed = true;
      f.pos.y = Math.floor(f.pos.y) + 1.02;
      f.vel.set(0, 0, 0);
    }
    return;
  }
  if (f.landed || f.big) return;
  let y = Math.floor(f.pos.y);
  while (getBlock(Math.floor(f.pos.x), y + 1, Math.floor(f.pos.z)) === B.water) y++;
  f.pos.y = y + 0.86;
  if (f.biteWindow > 0) {
    f.biteWindow -= dt;
    if (f.biteWindow <= 0) {
      f.biteT = 5 + rand() * 12;
      toast('It got away');
    }
  } else if ((f.biteT -= dt) <= 0) {
    f.biteWindow = 1.3;
    splash(f.pos.x, f.pos.y + 0.1, f.pos.z);
    splash(f.pos.x, f.pos.y + 0.1, f.pos.z);
    toast('Something is biting! Right-click to reel in');
  }
}

// bobber bobs and dips; line runs from the rod tip
export function renderFishing() {
  if (!fishing.active) return;
  const dip = fishing.biteWindow > 0 || fishing.big ? -0.22 : 0;
  const bob = fishing.inWater ? Math.sin(shaderTime.value * (fishing.big ? 14 : 3)) * (fishing.big ? 0.12 : 0.03) : 0;
  bobber.position.set(fishing.pos.x, fishing.pos.y + dip + bob, fishing.pos.z);
  const fwd = new THREE.Vector3();
  const right = new THREE.Vector3();
  camera.getWorldDirection(fwd);
  right.crossVectors(fwd, camera.up).normalize();
  const tip = camera.position.clone().addScaledVector(fwd, 0.7).addScaledVector(right, 0.3);
  tip.y -= 0.18;
  const arr = lineGeo.attributes.position.array;
  tip.toArray(arr, 0);
  bobber.position.toArray(arr, 3);
  arr[4] += 0.18;
  lineGeo.attributes.position.needsUpdate = true;
}

export const isNight = () => Math.sin(G.dayTime * Math.PI * 2) < -0.04;
const sleepEl = () => document.getElementById('sleepFade');

function trySleep(x, y, z) {
  if (G.mode !== 'survival') {
    toast('Sleeping is for survival mode');
    return;
  }
  const tired = settings.fatigue && player.energy < 12;
  if (!isNight() && !tired) {
    toast('You can only sleep at night, or when tired');
    return;
  }
  if (animals.some(a => a.sp.predator && a.pos.distanceTo(player.pos) < 16)) {
    toast("You can't sleep with danger nearby");
    return;
  }
  G.spawn = [x + 0.5, y + 1, z + 0.5];
  // the night passes for everyone in the world; a nap by day only rests you
  if (isNight()) {
    G.dayTime = 0.02;
    hooks.slept?.();
  }
  player.energy = 20;
  const needs = Math.min(1, settings.needs || 1);
  if (settings.hunger) player.hunger = Math.max(0, player.hunger - 3 * needs);
  if (settings.thirst) player.thirst = Math.max(0, player.thirst - 4 * needs);
  const el = sleepEl();
  el.style.transition = 'none';
  el.style.opacity = 1;
  requestAnimationFrame(() => {
    el.style.transition = 'opacity 1.6s';
    el.style.opacity = 0;
  });
  toast('You slept. Your spawn point is set here.');
}

// tools lose durability with use
export function wearTool() {
  const [ts, hand] = handTool();
  const s = ts || G.inv[G.selected];
  if (!s || !settings.durability || G.mode !== 'survival') return;
  const t = ITEMS[s.item].tool;
  const max = t ? toolDur(t) : ITEMS[s.item].maxDur;
  if (!max) return;
  s.dur = (s.dur ?? max) - 1;
  G.invDirty = true;
  if (s.dur <= 0) {
    if (hand === 'left') G.equip.left = null;
    else G.inv[G.selected] = null;
    toast(`Your ${ITEMS[s.item].display} broke`);
  }
}

export function pickBlock() {
  if (!G.target) return;
  const block = BLOCKS[G.target.id].name;
  const name = ITEMS[block]?.state || block; // a lamp that's on is still a lamp
  const at = G.inv.findIndex((s, i) => i < 9 && s && s.item === name);
  if (at >= 0) selectSlot(at);
  else if (G.mode === 'creative') {
    G.inv[G.selected] = { item: name, count: stackMax(name) };
    selectSlot(G.selected);
  }
  nameTarget();
}

/** Say what you're looking at: its name, and for a mod's part whatever the mod has to add (nameHooks). */
export const nameHooks = [];

export function nameTarget() {
  const a = G.targetAnimal;
  if (a) {
    toast(a.sp?.name || '');
    return;
  }
  if (!G.target) {
    toast('Nothing close enough');
    return;
  }
  toast(BLOCKS[G.target.id].display, 3500);
  for (const f of nameHooks) {
    try {
      f(G.target);
    } catch (e) {
      logError(e.message);
    }
  }
}

export const mouse = {
  wasUse: false,
  left: false,
  right: false,
  placeCd: 0,
  breakCd: 0,
  attackCd: 0,
  clicked: false,
  rightEdge: false,
};

export const lookDir = new THREE.Vector3();
export const eye = new THREE.Vector3();

// from the simulated player (not the smoothed camera), so results are reproducible
export function eyeRay() {
  eye.set(player.pos.x, player.pos.y + eyeUp(), player.pos.z);
  lookDir.set(
    -Math.sin(player.yaw) * Math.cos(player.pitch),
    Math.sin(player.pitch),
    -Math.cos(player.yaw) * Math.cos(player.pitch),
  );
}

export function updateInteraction(dt) {
  if (G.control) {
    // a script is driving: map its actions onto the mouse
    mouse.left = !!G.control.attack;
    mouse.right = !!G.control.use;
    if (G.control.attack && !G.prevAttack) {
      mouse.clicked = true;
      mouse.breakCd = 0;
    }
    if (G.control.use && !mouse.wasUse) {
      mouse.placeCd = 0;
      mouse.rightEdge = true;
    }
    G.prevAttack = !!G.control.attack;
    mouse.wasUse = !!G.control.use;
  }
  eyeRay();
  G.target = raycast(eye, lookDir, REACH);
  G.targetAnimal = null;
  let best = G.target ? G.target.t : REACH;
  for (const a of animals) {
    if (Math.abs(a.pos.x - player.pos.x) > 6 || Math.abs(a.pos.z - player.pos.z) > 6) continue;
    if (G.riding && a.wild?.id === G.riding) continue;
    const t = rayBox(eye, lookDir, a);
    if (t < best) {
      best = t;
      G.targetAnimal = a;
    }
  }
  if (G.targetAnimal) G.target = null;
  highlight.visible = !!G.target;
  if (G.target) {
    // round the whole block, or just round a mod's part
    const def = BLOCKS[G.target.id];
    const b =
      def.form && !SHAPE[G.target.id]
        ? formBox(def, getMeta(G.target.x, G.target.y, G.target.z))
        : def.sign
          ? shapeBoxes(G.target.id, getMeta(G.target.x, G.target.y, G.target.z)).reduce((a, c) =>
              a.map((v, i) => (i < 3 ? Math.min : Math.max)(v, c[i])),
            )
          : [0, 0, 0, 1, 1, 1];
    highlight.position.set(
      G.target.x + (b[0] + b[3]) / 2,
      G.target.y - sunk(G.target.x, G.target.y, G.target.z) + (b[1] + b[4]) / 2,
      G.target.z + (b[2] + b[5]) / 2,
    );
    highlight.scale.set(b[3] - b[0], b[4] - b[1], b[5] - b[2]);
  }
  mouse.placeCd -= dt;
  mouse.breakCd -= dt;
  mouse.attackCd -= dt;
  const book = ITEMS[G.inv[G.selected]?.item]?.read;
  if (G.inv[G.selected]?.item === 'padlock') {
    padlock();
    mouse.left = mouse.right = mouse.rightEdge = false;
    G.mining = null;
  } else corner = null;
  if (mouse.clicked && hooks.hitMachine?.(eye, lookDir, G.target ? G.target.t : REACH)) G.mining = null;
  else if (book && (mouse.left || mouse.clicked)) {
    // (either button opens it: for the right one see useItem)
    G.mining = null;
    if (mouse.clicked) hooks.readBook(...book);
  } else if (G.targetAnimal) {
    G.mining = null;
    if (mouse.clicked && mouse.attackCd <= 0 && hooks.may('attack')) {
      attackAnimal(G.targetAnimal);
      mouse.attackCd = 0.4;
    }
  } else if (mouse.left && !hooks.may('break', G.target)) G.mining = null;
  else if (mouse.left && fixed(G.target)) {
    G.mining = null;
    if (mouse.clicked) saysFixed();
  } else if (mouse.left && breakFitting(heldTool()?.type, mouse.clicked, buildingOff))
    G.mining = null; // there's a conduit or a plate in the way
  else if (mouse.left && G.target && !rightTool(BLOCKS[G.target.id])) {
    // a wire or a part: safe from a stray click
    G.mining = null;
    if (mouse.clicked)
      toast(BLOCKS[G.target.id].only ? 'Use pliers to take this out' : 'Pliers only take out electrical parts');
  } else if (mouse.left && G.target) {
    if (G.mode === 'creative') {
      if (mouse.breakCd <= 0) {
        breakBlock(G.target.x, G.target.y, G.target.z);
        mouse.breakCd = 0.22;
      }
      G.mining = null;
    } else {
      if (!G.mining || G.mining.x !== G.target.x || G.mining.y !== G.target.y || G.mining.z !== G.target.z)
        G.mining = { x: G.target.x, y: G.target.y, z: G.target.z, progress: 0 };
      const t = breakTime(G.target.id);
      G.mining.progress = t === Infinity ? 0 : G.mining.progress + dt / t;
      if (G.mining.progress >= 1) {
        breakBlock(G.target.x, G.target.y, G.target.z);
        G.mining = null;
      }
    }
  } else G.mining = null;
  mouse.clicked = false;
  crack.visible = !!(G.mining && G.mining.progress > 0);
  if (crack.visible) {
    crack.position.set(G.mining.x + 0.5, G.mining.y + 0.5 - sunk(G.mining.x, G.mining.y, G.mining.z), G.mining.z + 0.5);
    crackMat.map = CRACKS[Math.min(CRACKS.length - 1, Math.floor(G.mining.progress * CRACKS.length))];
  }
  const holding = G.inv[G.selected]?.item;
  // (a rod in the hand still opens a door, a chest or a table)
  const at = G.target && BLOCKS[G.target.id];
  const opens = at && (at.container || at.station || at.toggle || at.sleep || at.name === 'crafting_table');
  if (holding !== 'bow') slack();
  if (holding === 'bow' && !opens && !(G.targetAnimal && petOf(G.targetAnimal))) {
    if (bow(dt, mouse.right, eye, lookDir)) wearTool();
  } else if (holding === 'fishing_rod' && !(opens && !fishing.active)) {
    if (mouse.rightEdge) castOrReel();
  } else if (G.targetAnimal && mouse.rightEdge && holding === 'wooden_pail') milk(G.targetAnimal);
  else if (G.targetAnimal && mouse.rightEdge) feedAnimal(G.targetAnimal, holding, true);
  else if (mouse.right && mouse.placeCd <= 0 && !G.targetAnimal) {
    useItem();
    mouse.placeCd = 0.25;
  }
  mouse.rightEdge = false;
  fishingTick(dt);
}

// Blocks you can use with right-click (their rules live here because they touch the player and inventory)
// Right-click actions of built-in blocks, by block name. Return true if something happened (so no block is placed).
const USE = {
  berry_bush: (x, y, z) => {
    if (G.mode === 'creative') return false;
    setBlock(x, y, z, B.berry_bush_empty);
    addItem('berries', 1 + ((rand() * 3) | 0));
    toast('Picked berries');
    return true;
  },
  ...Object.fromEntries(
    ['raspberry_bush', 'blueberry_bush'].map(n => [
      n,
      (x, y, z) => {
        if (G.mode === 'creative') return false;
        const [item, left] = BLOCKS[B[n]].picks;
        setBlock(x, y, z, B[left]);
        addItem(item, 1 + ((rand() * 3) | 0));
        toast(`Picked ${ITEMS[item].display.toLowerCase()}`);
        return true;
      },
    ]),
  ),
  campfire: (x, y, z) => cookAt('campfire', [x, y, z]) || tend('campfire', [x, y, z]),
  campfire_out: (x, y, z) => cookAt('campfire_out', [x, y, z]) || tend('campfire_out', [x, y, z]),
};

// ----- items on the ground: what breaking a block (or an animal) leaves behind, picked up by walking over it. In a world
// the server has them (blocklab/drops.py), the same ones for everybody: it says where each is and which way it goes, and
// here they're drawn on their way. In the tutorial they're this browser's own -----
const DROPS = [];
const dropShape = {};
const PICKUP_DIST = 1.4;
const PULL_DIST = 2.6;
const DESPAWN = 300; // blocks, blocks, seconds

/** The shape of a picture cut out of a thin sheet: a front, a back and the edge all round. */
function cutOut(d, N) {
  const on = (x, y) => x >= 0 && y >= 0 && x < N && y < N && d[(y * N + x) * 4 + 3] > 127;
  const pos = [];
  const uv = [];
  const col = [];
  const idx = [];
  const T = 1 / 32;
  const quad = (pts, uvs, b) => {
    const k = pos.length / 3;
    pts.forEach((p, i) => {
      pos.push(...p);
      uv.push(...uvs[i]);
      col.push(b, b, b);
    });
    idx.push(k, k + 1, k + 2, k, k + 2, k + 3);
  };
  quad(
    [
      [-0.5, -0.5, T],
      [0.5, -0.5, T],
      [0.5, 0.5, T],
      [-0.5, 0.5, T],
    ],
    [
      [0, 0],
      [1, 0],
      [1, 1],
      [0, 1],
    ],
    1,
  );
  quad(
    [
      [0.5, -0.5, -T],
      [-0.5, -0.5, -T],
      [-0.5, 0.5, -T],
      [0.5, 0.5, -T],
    ],
    [
      [1, 0],
      [0, 0],
      [0, 1],
      [1, 1],
    ],
    0.9,
  );
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++) {
      // the cut edge, all round it
      if (!on(x, y)) continue;
      const x0 = x / N - 0.5;
      const x1 = x0 + 1 / N;
      const y1 = 0.5 - y / N;
      const y0 = y1 - 1 / N;
      const m = Array(4).fill([(x + 0.5) / N, 1 - (y + 0.5) / N]);
      if (!on(x - 1, y))
        quad(
          [
            [x0, y0, -T],
            [x0, y0, T],
            [x0, y1, T],
            [x0, y1, -T],
          ],
          m,
          0.75,
        );
      if (!on(x + 1, y))
        quad(
          [
            [x1, y0, T],
            [x1, y0, -T],
            [x1, y1, -T],
            [x1, y1, T],
          ],
          m,
          0.75,
        );
      if (!on(x, y - 1))
        quad(
          [
            [x0, y1, T],
            [x1, y1, T],
            [x1, y1, -T],
            [x0, y1, -T],
          ],
          m,
          0.95,
        );
      if (!on(x, y + 1))
        quad(
          [
            [x0, y0, -T],
            [x1, y0, -T],
            [x1, y0, T],
            [x0, y0, T],
          ],
          m,
          0.6,
        );
    }
  return { pos, uv, col, idx };
}

/** What an item looks like on the ground: a block is itself, small; anything else is its picture cut out of a thin sheet. Made once for each item. */
export function dropLook(item) {
  if (dropShape[item]) return dropShape[item];
  const it = ITEMS[item];
  const def = it.block !== undefined && (!it.icon || it.iconSpec?.solid) ? BLOCKS[it.block] : null;
  const look = (dropShape[item] = { geo: null, mat: solidMat, size: 0.28 });
  if (def && !def.cross && !def.flat && (!def.form || def.form === 'parts')) {
    look.geo = bodyGeometry([[0, 0, 0, def.name, 0]]).translate(-0.5, -0.5, -0.5);
    return look;
  }
  look.size = 0.42;
  look.geo = new THREE.BufferGeometry();
  const tex = new THREE.Texture();
  tex.magFilter = tex.minFilter = THREE.NearestFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  look.mat = new THREE.MeshBasicMaterial({ map: tex, alphaTest: 0.5, vertexColors: true });
  look.flat = true;
  const img = new Image();
  img.onload = () => {
    tex.image = img;
    tex.needsUpdate = true;
    const N = 32;
    const c = document.createElement('canvas');
    c.width = c.height = N;
    const g = c.getContext('2d');
    g.imageSmoothingEnabled = false;
    g.drawImage(img, 0, 0, N, N);
    look.cut = cutOut(g.getImageData(0, 0, N, N).data, N);
    const { pos, uv, col, idx } = look.cut;
    look.ready?.forEach(f => f());
    look.ready = null;
    look.img = img;
    look.geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    look.geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    look.geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    look.geo.setIndex(idx);
    look.geo.computeBoundingSphere();
  };
  img.src = icon(item);
  return look;
}

/** Put an item on the ground at (x, y, z). It pops up a little, falls, and can be picked up after `delay` seconds. */
// keep: what's particular about it, as on its slot: dur, age, out...
export function spawnDrop(item, count, x, y, z, vel = null, delay = 0.4, keep = {}) {
  if (!count || !ITEMS[item]) return;
  if (G.online) {
    const v = vel && [vel.x, vel.y, vel.z];
    send({ t: 'drop', item, count, at: [x, y, z], wait: delay, ...(v && { vel: v }), keep });
    return;
  }
  const v = vel || new THREE.Vector3((rand() - 0.5) * 2.2, 3.2, (rand() - 0.5) * 2.2);
  lay({ item, count, keep, p: new THREE.Vector3(x, y, z), vel: v, wait: delay });
  if (DROPS.length > 400) removeDrop(DROPS[0]);
}

/** Draw something that's on the ground. d: { item, count, p, vel, wait }, and id if it's the server's. */
function lay(d) {
  // a stack shows as a few of them
  const look = dropLook(d.item);
  const sprite = new THREE.Group();
  const n = d.count > 32 ? 4 : d.count > 16 ? 3 : d.count > 1 ? 2 : 1;
  for (let i = 0; i < n; i++) {
    const m = new THREE.Mesh(look.geo, look.mat);
    m.scale.setScalar(look.size);
    if (i)
      m.position.set(
        look.flat ? 0 : [0, 0.09, -0.08, 0.05][i],
        look.flat ? 0 : [0, 0.06, 0.1, 0.15][i],
        look.flat ? i * 0.035 : [0, -0.07, 0.06, 0.1][i],
      );
    sprite.add(m);
  }
  sprite.position.copy(d.p);
  scene.add(sprite);
  DROPS.push({
    ground: false,
    ...d,
    sprite,
    look,
    off: new THREE.Vector3(), // how far from where it is it's drawn: on its way to whoever picks it up, or catching up
    turn: rand() * 6.28,
    age: -d.wait,
    asked: 0,
  });
}

function removeDrop(d) {
  scene.remove(d.sprite);
  DROPS.splice(DROPS.indexOf(d), 1);
}

/** The server about what's on the ground. */
export function dropsCame(msg) {
  if (msg.all) while (DROPS.length) removeDrop(DROPS[0]);
  for (const id of msg.gone) {
    const d = DROPS.find(o => o.id === id);
    if (d) removeDrop(d);
  }
  for (const [id, item, count, x, y, z, vx, vy, vz, g, wait] of msg.new) {
    const was = DROPS.find(o => o.id === id);
    if (was) removeDrop(was);
    if (!ITEMS[item]) continue;
    lay({ id, item, count, p: new THREE.Vector3(x, y, z), vel: new THREE.Vector3(vx, vy, vz), ground: !!g, wait });
    if (was) Object.assign(DROPS.at(-1), { off: was.off, turn: was.turn });
  }
  for (const [id, x, y, z, vx, vy, vz, g] of msg.at) {
    const d = DROPS.find(o => o.id === id);
    if (!d) continue;
    // it's drawn where it was, and slides over to where it is
    d.off.add(d.p);
    d.p.set(x, y, z);
    d.off.sub(d.p);
    d.vel.set(vx, vy, vz);
    d.ground = !!g;
  }
}

/** The server handed over something that was on the ground. */
export function gotDrop({ item, count, keep }) {
  const left = takeIn(item, count, keep);
  if (left) dropAtFeet(item, left, keep);
  hooks.did?.('pickup');
  hooks.hear('pop');
}

const solidAt = (x, y, z) => SOLID[getBlock(Math.floor(x), Math.floor(y), Math.floor(z))];

export function updateDrops(dt) {
  if (G.state === 'title') {
    while (DROPS.length) removeDrop(DROPS[0]);
    return;
  }
  const light = Math.min(1, 0.3 + dayU.value);
  const to = new THREE.Vector3();
  for (const d of [...DROPS]) {
    d.age += dt;
    const { p } = d;
    if (!d.id && (d.age > DESPAWN || p.y < -10)) {
      removeDrop(d);
      continue;
    }
    to.copy(player.pos).sub(d.sprite.position);
    to.y += 0.6;
    const dist = to.length();
    const room = d.age > 0 && G.state !== 'dead' ? roomFor(d.item) : 0;
    if (room && dist < PICKUP_DIST) {
      if (d.id) {
        if (performance.now() - d.asked > 600) {
          d.asked = performance.now();
          send({ t: 'pick', id: d.id, n: room });
        }
      } else {
        removeDrop(d);
        gotDrop(d);
        continue;
      }
    }
    // pulled toward you
    if (room && dist < PULL_DIST) d.off.addScaledVector(to, (Math.min(dist, 7 * dt) || 0) / (dist || 1));
    else d.off.multiplyScalar(Math.max(0, 1 - 9 * dt));
    const rides = d.ground && d.vel.lengthSq() > 0;
    if (rides) p.addScaledVector(d.vel, dt);
    else if (!d.ground) {
      d.vel.y -= 20 * dt;
      const nx = p.x + d.vel.x * dt;
      const nz = p.z + d.vel.z * dt;
      const ny = p.y + d.vel.y * dt;
      if (solidAt(nx, p.y, p.z)) d.vel.x = 0;
      else p.x = nx;
      if (solidAt(p.x, p.y, nz)) d.vel.z = 0;
      else p.z = nz;
      if (d.vel.y < 0 && solidAt(p.x, ny - 0.21, p.z)) {
        p.y = Math.floor(ny - 0.21) + 1.21;
        d.vel.set(0, 0, 0);
        d.ground = true;
      } else p.y = ny;
    } else if (!d.id && !solidAt(p.x, p.y - 0.25, p.z)) d.ground = false; // the block under it went
    d.sprite.position.copy(p).add(d.off);
    if (!rides) d.turn += dt * 1.6;
    d.sprite.rotation.y = d.turn;
    for (const m of d.sprite.children)
      m.position.y = (m.home ??= m.position.y) + (rides ? 0 : Math.sin(d.age * 2.4 + d.turn) * 0.045);
    if (d.look.flat) d.look.mat.color.setScalar(light);
  }
}

/** Throw the selected item (one, or the whole stack) the way you're looking. */
export function throwHeld(all) {
  const s = G.inv[G.selected];
  if (!s) return;
  toss(s, all ? s.count : 1);
  if (!s.count) G.inv[G.selected] = null;
}

/** Throw n of the stack s the way you're looking. */
export function toss(s, n) {
  const dir = new THREE.Vector3();
  camera.getWorldDirection(dir);
  // (the lit torch of a stack goes first)
  const { item, count: _, ...keep } = s;
  delete s.out;
  s.count -= n;
  G.invDirty = true;
  spawnDrop(
    item,
    n,
    camera.position.x + dir.x * 0.5,
    camera.position.y - 0.3 + dir.y * 0.5,
    camera.position.z + dir.z * 0.5,
    new THREE.Vector3(dir.x * 6, dir.y * 6 + 2, dir.z * 6),
    1.5,
    keep,
  );
}

/** Items that don't fit anywhere land at your feet instead of being lost. */
hooks.dropAtFeet = (item, count) => dropAtFeet(item, count);

export function dropAtFeet(item, count, keep) {
  if (count) spawnDrop(item, count, player.pos.x, player.pos.y + 1.2, player.pos.z, null, 1.5, keep);
}

hooks.spawnDrop = spawnDrop;
