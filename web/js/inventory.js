// Inventory: the hotbar (slots 0-8) and, only while a pack is worn on the back, backpack slots (9 onwards).
// G.equip holds what the player wears and carries: head, body, legs, feet, back, and the left hand.
// The right hand is whatever hotbar slot is selected.
import { G, EQUIP_SLOTS, emptyEquip } from './state.js';
export { EQUIP_SLOTS, emptyEquip };
import './animals.js'; // load order: the module before this one runs first
import { BLOCKS, ITEMS, settings, tickCount } from './engine.js';
import { toast } from './ui.js';

/** How many backpack slots the worn pack gives (0 with nothing on your back). */
export const packSlots = () => {
  const b = G.equip?.back;
  return b ? ITEMS[b.item]?.slots || 0 : 0;
};

/** The inventory slots you can use now: the hotbar, then the backpack. */
export const usableSlots = () => {
  const n = 9 + packSlots();
  const out = [];
  for (let i = 0; i < n; i++) out.push(i);
  return out;
};

const isPail = it => {
  const b = it.block !== undefined && BLOCKS[it.block];
  return !!(b && (b.fills || b.empties)) || it.info?.empty === 'wooden_pail';
};

/** How many of an item fit in one slot. In creative full pails stack like empty ones. */
export const stackMax = name =>
  G.mode === 'creative' && isPail(ITEMS[name]) ? Math.max(16, ITEMS[name].stack) : ITEMS[name].stack;
/** How many more fit on a stack (none, if it was made in creative and is already more than you could stack now). */
export const roomOn = s => Math.max(0, stackMax(s.item) - s.count);

/** out: how much longer the torch in this stack that's been lit burns (see below); it goes to the first slot that takes some. Returns how many didn't fit. */
/** n more of the same, this old, go onto the stack s: its age is what they come to together (as mix in blocklab/larder.py). */
function older(s, n, age = 0) {
  if (s.age || age) s.age = ((s.age || 0) * s.count + age * n) / (s.count + n);
}

export function addItem(name, count = 1, out, age = 0) {
  if (!ITEMS[name]) return count;
  const lit = s => {
    if (out !== undefined) {
      s.out = Math.min(s.out ?? Infinity, out);
      out = undefined;
    }
  };
  const max = stackMax(name);
  const slots = usableSlots();
  for (const i of slots) {
    if (!count) break;
    const s = G.inv[i];
    if (s && s.item === name && s.count < max) {
      const mv = Math.min(count, max - s.count);
      older(s, mv, age);
      s.count += mv;
      count -= mv;
      lit(s);
    }
  }
  for (const i of slots) {
    if (!count) break;
    if (!G.inv[i]) {
      const mv = Math.min(count, max);
      G.inv[i] = { item: name, count: mv, ...(age && { age }) };
      count -= mv;
      lit(G.inv[i]);
    }
  }
  if (count) toast(packSlots() ? 'Your backpack is full' : 'Your hotbar is full. A pouch or backpack carries more.');
  G.invDirty = true;
  return count;
}

/** Something picked up again, as it was: keep has how worn it is, how old, and so on. Returns how many didn't fit. */
export function takeIn(name, count, keep = {}) {
  const { out, ...own } = keep;
  if (Object.keys(own).length) {
    const slots = usableSlots();
    const joins = own.dur === undefined && !own.book && slots.some(i => G.inv[i]?.item === name && roomOn(G.inv[i]));
    const i = slots.find(k => !G.inv[k]);
    if (!joins && i !== undefined) {
      G.inv[i] = { item: name, count, ...keep };
      G.invDirty = true;
      return 0;
    }
  }
  return addItem(name, count, out, own.age);
}

export const canAdd = (name, count) => roomFor(name) >= count;

/** How many more of something they can carry. */
export function roomFor(name) {
  const max = stackMax(name);
  let room = 0;
  for (const i of usableSlots()) {
    const s = G.inv[i];
    room += !s ? max : s.item === name ? roomOn(s) : 0;
  }
  return room;
}

/** Move n of the things in s onto the stack t, which holds the same. */
export function pour(s, t, n) {
  older(t, n, s.age);
  t.count += n;
  s.count -= n;
  if (!s.count && s.out !== undefined) t.out = Math.min(t.out ?? Infinity, s.out);
}

// Torches. In a world with torchMinutes set, a torch burns while it's in one of your hands, and goes out when you put
// it away. Each lasts that long in all:
// a stack's `out` is how many ticks are left of the one that's been lit. When it's burned out the next one lights.
// They can't be left standing.
export const torchesBurn = () => settings.torchMinutes > 0 && G.mode !== 'creative';
const inHand = () => [G.inv[G.selected], G.equip?.left].find(s => s?.item === 'torch');
const full = () => settings.torchMinutes * 1200;

/** Every tick. G.torch: is there a burning torch in one of your hands? How bright, from 0 to 1. (render.js lights the way with it, hand.js shows it, net.js tells the others.) */
export function burnTorches() {
  const s = inHand();
  if (!torchesBurn() || !s) {
    G.torch = s ? 1 : 0;
    return;
  }
  if (s.out === undefined) {
    G.invDirty = true;
    toast(`This torch burns for ${settings.torchMinutes} minutes in your hand`);
  }
  s.out = Math.min(s.out ?? full(), full()) - 1;
  if (s.out <= 0) {
    delete s.out;
    if (--s.count <= 0) {
      if (G.inv[G.selected] === s) G.inv[G.selected] = null;
      else G.equip.left = null;
    }
    G.invDirty = true;
    toast(s.count > 0 ? 'Your torch burned out. You light the next one' : 'Your torch burned out');
  }
  G.torch = s.count > 0 ? 0.45 + 0.55 * Math.min(1, (s.out ?? full()) / 500) : 0; // it burns low before it goes out
  if (tickCount % 100 === 0) G.invDirty = true; // the bar that shows how much is left
}

export function consumeSelected(n = 1) {
  const s = G.inv[G.selected];
  if (!s) return;
  s.count -= n;
  if (s.count <= 0) G.inv[G.selected] = null;
  G.invDirty = true;
}

export function selectSlot(i) {
  G.selected = (i + 9) % 9;
  G.invDirty = true;
  const s = G.inv[G.selected];
  toast(s ? s.title || ITEMS[s.item].display : '');
}
