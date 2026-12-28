// Inventory: the hotbar (slots 0-8) and, only while a pack is worn on the back, backpack slots (9 onwards).
// G.equip holds what the player wears and carries: head, body, legs, feet, back, and the left hand.
// The right hand is whatever hotbar slot is selected.
import { G, EQUIP_SLOTS, emptyEquip } from './state.js';
export { EQUIP_SLOTS, emptyEquip };
import './animals.js';   // load order: the module before this one runs first
import { BLOCKS, ITEMS, settings, tickCount } from './engine.js';
import { toast } from './ui.js';
/** How many backpack slots the worn pack gives (0 with nothing on your back). */
export const packSlots = () => { const b = G.equip?.back; return b ? (ITEMS[b.item]?.slots || 0) : 0; };
/** The inventory slots you can use now: the hotbar, then the backpack. */
export const usableSlots = () => { const n = 9 + packSlots(), out = []; for (let i = 0; i < n; i++) out.push(i); return out; };

const isPail = it => { const b = it.block !== undefined && BLOCKS[it.block]; return !!(b && (b.fills || b.empties)) || it.info?.empty === 'wooden_pail'; };
/** How many of an item fit in one slot. In creative full pails stack like empty ones. */
export const stackMax = name => (G.mode === 'creative' && isPail(ITEMS[name]) ? Math.max(16, ITEMS[name].stack) : ITEMS[name].stack);
/** How many more fit on a stack (none, if it was made in creative and is already more than you could stack now). */
export const roomOn = s => Math.max(0, stackMax(s.item) - s.count);
/** out: when the lit torch in this stack burns out (see below); it goes to the first slot that takes some. Returns how many didn't fit. */
export function addItem(name, count = 1, out) {
  if (!ITEMS[name]) return count;
  const lit = s => { if (out !== undefined) { s.out = Math.min(s.out ?? Infinity, out); out = undefined; } };
  const max = stackMax(name);
  const slots = usableSlots();
  for (const i of slots) { if (!count) break; const s = G.inv[i]; if (s && s.item === name && s.count < max) { const mv = Math.min(count, max - s.count); s.count += mv; count -= mv; lit(s); } }
  for (const i of slots) { if (!count) break; if (!G.inv[i]) { const mv = Math.min(count, max); G.inv[i] = { item: name, count: mv }; count -= mv; lit(G.inv[i]); } }
  if (count) toast(packSlots() ? 'Your backpack is full' : 'Your hotbar is full. A pouch or backpack carries more.');
  G.invDirty = true; return count;
}
export function canAdd(name, count) {
  const max = stackMax(name); let room = 0;
  for (const i of usableSlots()) { const s = G.inv[i]; room += !s ? max : (s.item === name ? roomOn(s) : 0); }
  return room >= count;
}
/** Move n of the things in s onto the stack t, which holds the same. */
export function pour(s, t, n) { t.count += n; s.count -= n; if (!s.count && s.out !== undefined) t.out = Math.min(t.out ?? Infinity, s.out); }

// Torches. In a world with torchMinutes set, a torch lights when you first hold it and burns down from then on, wherever it is: a stack's `out` is the
// world's tick at which its lit torch is gone. Then the next one lights, if you're still holding them. You carry them; they can't be left standing.
export const torchesBurn = () => settings.torchMinutes > 0 && G.mode !== 'creative';
const inHand = () => [G.inv[G.selected], G.equip?.left].find(s => s?.item === 'torch');
/** Every tick. G.torch: is there a burning torch in one of your hands? (render.js lights the way with it, net.js tells the others.) */
export function burnTorches() {
  if (!torchesBurn()) { G.torch = !!inHand(); return; }
  const gone = (s, clear) => { if (s?.out === undefined || s.out > tickCount) return; delete s.out; if (--s.count <= 0) clear(); G.invDirty = true; toast('Your torch burned out'); };
  G.inv.forEach((s, i) => gone(s, () => { G.inv[i] = null; })); gone(G.equip?.left, () => { G.equip.left = null; }); gone(G.cursor, () => { G.cursor = null; });
  const s = inHand(); if (s && s.out === undefined && G.state === 'playing') { s.out = tickCount + settings.torchMinutes * 1200; G.invDirty = true; toast(`Torch lit: it burns for ${settings.torchMinutes} minutes`); }
  G.torch = !!s && s.out > tickCount;
  if (tickCount % 100 === 0 && [...G.inv, G.equip?.left].some(s => s?.out)) G.invDirty = true;      // the bar that shows how much is left
}
export function consumeSelected(n = 1) { const s = G.inv[G.selected]; if (!s) return; s.count -= n; if (s.count <= 0) G.inv[G.selected] = null; G.invDirty = true; }
export function selectSlot(i) { G.selected = (i + 9) % 9; G.invDirty = true; const s = G.inv[G.selected]; toast(s ? s.title || ITEMS[s.item].display : ''); }

