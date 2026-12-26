// Inventory: the hotbar (slots 0-8) and, only while a pack is worn on the back, backpack slots (9 onwards).
// G.equip holds what the player wears and carries: head, body, legs, feet, back, and the left hand.
// The right hand is whatever hotbar slot is selected.
import { G, EQUIP_SLOTS, emptyEquip } from './state.js';
export { EQUIP_SLOTS, emptyEquip };
import './animals.js';   // load order: the module before this one runs first
import { BLOCKS, ITEMS } from './engine.js';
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
export function addItem(name, count = 1) {
  if (!ITEMS[name]) return count;
  const max = stackMax(name);
  const slots = usableSlots();
  for (const i of slots) { if (!count) break; const s = G.inv[i]; if (s && s.item === name && s.count < max) { const mv = Math.min(count, max - s.count); s.count += mv; count -= mv; } }
  for (const i of slots) { if (!count) break; if (!G.inv[i]) { const mv = Math.min(count, max); G.inv[i] = { item: name, count: mv }; count -= mv; } }
  if (count) toast(packSlots() ? 'Your backpack is full' : 'Your hotbar is full. A pouch or backpack carries more.');
  G.invDirty = true; return count;
}
export function canAdd(name, count) {
  const max = stackMax(name); let room = 0;
  for (const i of usableSlots()) { const s = G.inv[i]; room += !s ? max : (s.item === name ? roomOn(s) : 0); }
  return room >= count;
}
export function consumeSelected(n = 1) { const s = G.inv[G.selected]; if (!s) return; s.count -= n; if (s.count <= 0) G.inv[G.selected] = null; G.invDirty = true; }
export function selectSlot(i) { G.selected = (i + 9) % 9; G.invDirty = true; const s = G.inv[G.selected]; toast(s ? s.title || ITEMS[s.item].display : ''); }

