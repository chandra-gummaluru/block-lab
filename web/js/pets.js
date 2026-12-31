// Dogs and horses that belong to somebody (blocklab/pets.py): winning them over, riding, and a dog that smells trouble.
import { G } from './state.js';
import { hooks, makeRng, settings } from './engine.js';
import { animals, removeAnimal } from './animals.js';
import { wild } from './critters.js';
import { consumeSelected } from './inventory.js';
import { net, send } from './net.js';
import { player } from './player.js';
import { moveAxis } from './physics.js';
import { toast } from './ui.js';

const TRUST = 3;
export const UP = 1.12; // how much higher you sit on a horse
const known = new Map(); // id -> { mine, name, stay, rider }
let smelt = 0;

export function petsCame(list) {
  for (const [id, mine, name, stay, rider] of list) known.set(id, { mine, name, stay, rider });
  const on = [...known].find(([id, k]) => k.rider === net.id && wild.has(id));
  if (on && !G.riding) toast('Shift to get off');
  if (!on && G.riding) {
    // down beside it
    moveAxis(player, 0, Math.cos(player.yaw) * 1.2);
    moveAxis(player, 2, -Math.sin(player.yaw) * 1.2);
  }
  G.riding = on ? on[0] : 0;
  for (const o of net.others.values()) o.saddle = [...known.values()].some(k => k.rider === o.info.id) ? UP : 0;
}

export function clearPets() {
  known.clear();
  G.riding = 0;
}

/** The number that gives another one the same coat (spawnAnimal in animals.js). */
function like(a) {
  const n = a.sp.fur?.list?.length;
  for (let s = 1 + ((Math.random() * 900) | 0); ; s++)
    if (!n || a.sp.fur.list[(makeRng(s * 65537 + 1)() * n) | 0] === a.fur) return s;
}

export const petOf = a => (a.wild ? known.get(a.wild.id) : null);

/** Right-click on a dog or a horse with something in the hand. Whether that was all. */
hooks.pet = (a, item, fav) => {
  if (petOf(a)) {
    if (item && fav?.includes(item)) return false; // (feeding: animals.js)
    send({ t: 'pet', op: 'use', id: a.wild.id });
    return true;
  }
  if (!G.online || (a.type !== 'dog' && a.type !== 'horse') || a.baby) return false;
  if (!fav.includes(item)) {
    toast(
      a.type === 'dog'
        ? 'A stray dog. Feed it meat a few times and it will come with you'
        : 'A wild horse. Feed it apples, carrots or grain a few times and you can ride it',
    );
    return true;
  }
  if (a.wild) return false; // (the server counts)
  a.trust = (a.trust || 0) + 1;
  a.fleeT = 0;
  a.timer = 3;
  a.moving = false;
  if (G.mode === 'survival') consumeSelected();
  if (a.trust < TRUST) toast(`It eats from your hand. ${a.trust} of ${TRUST}`);
  else {
    send({ t: 'pet', op: 'tame', kind: a.type, seed: like(a), at: a.pos.toArray() });
    removeAnimal(a);
  }
  return true;
};

/** Where a ridden one is: under whoever rides it. (critters.js) */
hooks.ridden = (a, c) => {
  const k = known.get(c.id);
  if (!k || k.rider === null || k.rider === undefined) return false;
  const me = k.rider === net.id;
  const o = me ? null : net.others.get(k.rider);
  if (!me && !o) return false;
  const p = me ? player.pos : o.group.position;
  const was = a.pos.clone();
  a.pos.set(p.x, p.y - (me ? 0 : UP), p.z);
  a.yaw = me ? player.yaw : o.group.rotation.y;
  const v = Math.hypot(a.pos.x - was.x, a.pos.z - was.z) * 20;
  a.moving = v > 0.5;
  a.vel.set(v, 0, 0);
  c.path = [a.pos.toArray()];
  c.want = a.yaw;
  c.off = [0, 0, 0];
  return true;
};

let held = false;
/** 20 times a second. */
export function updatePets(shift) {
  if (G.riding && !wild.has(G.riding)) G.riding = 0;
  if (G.riding && shift && !held) send({ t: 'pet', op: 'off' });
  held = shift;
  if ((smelt -= 0.05) > 0 || !settings.animals) return;
  smelt = 1;
  for (const [id, k] of known) {
    const dog = wild.get(id)?.a;
    if (dog?.type !== 'dog' || !k.mine || dog.pos.distanceTo(player.pos) > 20) continue;
    const near = animals
      .filter(a => a.sp.predator && a.pos.distanceTo(dog.pos) < 32)
      .sort((a, b) => a.pos.distanceTo(player.pos) - b.pos.distanceTo(player.pos))[0];
    if (!near) continue;
    const dx = near.pos.x - player.pos.x;
    const dz = near.pos.z - player.pos.z;
    const way = ['north', 'east', 'south', 'west'][Math.round(Math.atan2(dx, -dz) / (Math.PI / 2) + 4) % 4];
    dog.wild.want = Math.atan2(dog.pos.x - near.pos.x, dog.pos.z - near.pos.z);
    hooks.hear('bark', dog.pos);
    toast(`Your dog barks: a ${near.sp.name.toLowerCase()} to the ${way}`);
    smelt = 25;
    return;
  }
}
