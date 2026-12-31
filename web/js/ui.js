// UI: HUD, toasts, inventory and crafting screens, pause menu, keyboard and mouse handlers.
import { G } from './state.js';
import './survival.js'; // load order: the module before this one runs first

import { BLOCKS, DAY_LENGTH, ITEMS, RECIPES, STATIONS, toolDur, fits, hooks, matchRecipe, settings } from './engine.js';

import { ICONS, icon } from './icons.js';
import { buildSpiral } from './meshing.js';
import { canvas, shaderTime } from './render.js';
import { seasonName } from './seasons.js';
import { settle, initAudio, setVolume, setWeather, uiClick, weatherLabel } from './weather.js';
import { FRESH_STATS, keys, player } from './player.js';
import { addItem, canAdd, packSlots, pour, roomOn, selectSlot, stackMax, usableSlots } from './inventory.js';
import { dropAtFeet, mouse, nameTarget, pickBlock, spawnDrop, throwHeld } from './interaction.js';
import { tempLabel } from './survival.js';
import { quitToTitle, save } from './save.js';
import { closeConsole, consoleOpen, openConsole } from './scripting.js';
import { net, send } from './net.js'; // net.js loads later: used only inside functions here
export const $ = id => document.getElementById(id);

const hotbarEl = $('hotbar');

for (let i = 0; i < 9; i++) {
  const d = document.createElement('div');
  d.className = 'slot';
  hotbarEl.appendChild(d);
}

// freshness for food, wear for tools
function slotBar(s) {
  const it = ITEMS[s.item];
  const maxDur = it.tool ? toolDur(it.tool) : it.maxDur;
  if (maxDur && s.dur !== undefined && settings.durability) {
    const f = s.dur / maxDur;
    return `<i class="bar" style="width:${Math.round(f * 100)}%;background:hsl(${f * 120},70%,45%)"></i>`;
  }
  // a torch that's been lit
  if (s.out !== undefined && settings.torchMinutes) {
    const f = Math.max(0, Math.min(1, s.out / (settings.torchMinutes * 1200)));
    return `<i class="bar" style="width:${Math.round(f * 100)}%;background:hsl(${f * 40},85%,50%)"></i>`;
  }
  const sp = it.info?.spoil;
  if (sp && s.age && settings.spoilage) {
    const f = 1 - s.age / (sp * DAY_LENGTH);
    return `<i class="bar" style="width:${Math.round(Math.max(0, f) * 100)}%;background:hsl(${f * 120},70%,45%)"></i>`;
  }
  return '';
}

const slotHTML = s =>
  s
    ? `<img src="${icon(s.item)}" alt="${ITEMS[s.item]?.display ?? ''}" draggable="false">${ITEMS[s.item]?.label ? `<span class="nm">${ITEMS[s.item].label}</span>` : ''}${s.count > 1 ? `<span class="cnt">${s.count}</span>` : ''}${slotBar(s)}`
    : '';

/** Put an item's picture in a slot, but only if it changed: rebuilding images is what makes a screen stutter. */
function setSlot(d, html) {
  if (d._html !== html) {
    d._html = html;
    d.innerHTML = html;
  }
}

let toastTimer = 0;

export function toast(msg, ms = 1800) {
  // the game's own line is out of sight behind the staff pages
  const onPage = !$('courseScreen').classList.contains('hidden');
  const t = $(onPage ? 'staffMsg' : 'toast');
  t.textContent = msg;
  t.classList.toggle('on', !!msg);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('on'), onPage ? 4500 : ms);
}

export function renderHUD() {
  if (G.invDirty) {
    [...hotbarEl.children].forEach((d, i) => {
      setSlot(d, slotHTML(G.inv[i]));
      d.classList.toggle('sel', i === G.selected);
    });
    G.invDirty = false;
    if (G.state === 'inventory') renderInv();
  }
  const surv = G.mode === 'survival';
  const p = player;
  const chips = [];
  if (surv) {
    const tl = settings.temperature ? tempLabel(p.bodyTemp) : '';
    if (tl) chips.push([tl, p.bodyTemp < 36 ? 'cold' : 'hot']);
    if (p.wet > 0 && settings.temperature) chips.push(['Wet', 'cold']);
    if (p.poison > 0) chips.push(['Poisoned', 'bad']);
    if (p.bleed > 0) chips.push(['Bleeding: use a bandage', 'bad']);
    if (settings.fatigue && p.energy < 5) chips.push([p.energy < 1 ? 'Exhausted' : 'Tired', 'warn']);
    if (settings.thirst && p.thirst < 4) chips.push(['Thirsty', 'warn']);
    if (settings.hunger && p.hunger < 4) chips.push(['Starving', 'warn']);
  }
  const sig = `${surv}|${p.health}|${p.hunger}|${Math.ceil(p.thirst)}|${Math.ceil(p.energy)}|${Math.ceil(p.air)}|${p.headInWater}|${chips.map(c => c[0]).join()}|${settings.temperature ? p.bodyTemp.toFixed(1) : ''}`;
  $('poisonTint').style.opacity = surv && p.poison > 0 ? 0.35 + 0.15 * Math.sin(shaderTime.value * 2) : 0;
  $('coldTint').style.opacity = surv && settings.temperature ? Math.max(0, Math.min(1, (35.5 - p.bodyTemp) / 2)) : 0;
  $('hotTint').style.opacity = surv && settings.temperature ? Math.max(0, Math.min(1, (p.bodyTemp - 38.2) / 1.5)) : 0;
  if (sig === G.lastBars) return;
  G.lastBars = sig;
  // one panel, top left: an icon and a percentage for each need, then body temperature and any warnings
  const pct = (v, max) => Math.max(0, Math.min(100, Math.round((v / max) * 100)));
  const rows = [];
  if (surv) {
    rows.push(['heartFull', 'Health', pct(p.health, 20) + '%', p.health <= 4]);
    if (settings.hunger) rows.push(['foodFull', 'Food', pct(p.hunger, 20) + '%', p.hunger < 4]);
    if (settings.thirst) rows.push(['dropFull', 'Water', pct(p.thirst, 20) + '%', p.thirst < 4]);
    if (settings.fatigue) rows.push(['boltFull', 'Energy', pct(p.energy, 20) + '%', p.energy < 4]);
    if (settings.temperature)
      rows.push([
        'thermo',
        'Body temperature',
        p.bodyTemp.toFixed(1) + '°C',
        p.bodyTemp < 35.5 || p.bodyTemp > 38.2,
        p.bodyTemp < 36 ? 'cold' : p.bodyTemp > 38 ? 'hot' : '',
      ]);
    if (p.headInWater || p.air < 10) rows.push(['bubble', 'Air', pct(p.air, 10) + '%', p.air < 3]);
  }
  $('vitals').classList.toggle('hidden', !surv);
  $('vitals').innerHTML =
    rows
      .map(
        ([ic, name, val, low, k]) =>
          `<div class="vital${low ? ' low' : ''}${k ? ' ' + k : ''}" title="${name}"><img alt="${name}" src="${ICONS[ic]}"><b>${val}</b></div>`,
      )
      .join('') + chips.map(([t, k]) => `<div class="vnote ${k}">${t}</div>`).join('');
}

// Inventory screen
function makeSlots(el, n, c, start = 0) {
  el.innerHTML = '';
  for (let i = 0; i < n; i++) {
    const d = document.createElement('div');
    d.className = 'slot';
    d.dataset.c = c;
    d.dataset.i = String(start + i);
    el.appendChild(d);
  }
}

// Creative's items, sorted onto pages by what they are. Each page: its name, and what belongs on it (the first page
// that takes an item has it).
const inMod = m => (it, b) => (it.mod || b?.mod) === m;

const PAGES = [
  ['Circuits', (it, b) => ['circuits', 'switches'].includes(it.mod || b?.mod)],
  [
    'Water',
    (it, b) =>
      (b && (b.plumb || b.form === 'pipe' || b.form === 'trough' || b.fills || b.empties || b.liquid)) ||
      /flask|^water|pail|bucket/.test(it.name),
  ],
  ['Machines', inMod('machines')],
  ['Devices', inMod('outpost')],
  [
    'Tools',
    it =>
      it.tool ||
      it.maxDur ||
      it.wear ||
      it.armor ||
      (/rod$|bandage|torch|compass/.test(it.name) && !/_rod$/.test(it.name)) ||
      it.name === 'fishing_rod',
  ],
  [
    'Food and farming',
    (it, b) =>
      it.food ||
      it.info ||
      it.plant ||
      it.cook ||
      b?.farmland ||
      /seeds|_crop|dough|flour|egg|wheat|barley|oats|rye|maize|cake|pie|bread|stew|soup|sugar/.test(it.name),
  ],
  [
    'Colours',
    it => /_dye$|wool$|carpet$|_bed$|^bed$|concrete$|glass(_pane)?$|^terracotta(_red|_light)?$/.test(it.name),
  ],
  [
    'Furniture',
    (it, b) =>
      b &&
      (b.model || b.container || b.station || b.light || /bedroll|campfire|^crafting_table$/.test(b.name)) &&
      b.shape !== 'fence',
  ],
  [
    'Nature',
    (it, b) =>
      b &&
      !b.shape &&
      (b.cross ||
        b.flat ||
        b.tintName ||
        /_ore$|log$|leaves|berry_bush|^(grass|dirt|sand|red_sand|gravel|clay|snow|ice|stone|cactus|bedrock|coarse_dirt|podzol|mud|granite|diorite|andesite|basalt|limestone|sandstone|red_sandstone|marble|slate|shale|coal_ore|farmland.*|.*_block_raw)$/.test(
          b.name,
        )),
  ],
  ['Slabs and stairs', (it, b) => b?.shape],
  ['Building', (it, b) => !!b],
  ['Materials', () => true],
];

// the order you see them in
export const TABS = [
  'Building',
  'Slabs and stairs',
  'Colours',
  'Nature',
  'Furniture',
  'Tools',
  'Food and farming',
  'Materials',
  'Circuits',
  'Water',
  'Machines',
  'Devices',
];

let page = 'Building';

/** Which page of the items a thing is on. */
export const pageOf = n => {
  const it = { name: n, ...ITEMS[n] };
  const b = it.block !== undefined ? BLOCKS[it.block] : null;
  return PAGES.find(p => p[1](it, b))[0];
};

function buildPalette() {
  const pal = $('palette');
  const used = new Set();
  for (const n of Object.keys(ITEMS)) {
    if (ITEMS[n].state) continue;
    const d = document.createElement('div');
    d.className = 'slot';
    d.dataset.c = 'pal';
    d.dataset.n = n;
    d.dataset.q = `${n} ${ITEMS[n].display} ${ITEMS[n].hint || ''}`.toLowerCase().replace(/_/g, ' ');
    d.dataset.page = pageOf(n);
    used.add(d.dataset.page);
    d.innerHTML = `<img alt="${esc(ITEMS[n].display)}" src="${icon(n)}">`;
    pal.appendChild(d);
  }
  if (!used.has(page)) page = [...used][0];
  // a tab for each page, after Inventory and Recipes
  document.querySelectorAll('.inv-tabs [data-page]').forEach(b => b.remove());
  document.querySelector('.inv-tabs').append(
    ...TABS.filter(t => used.has(t)).map(name => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'gtab';
      b.dataset.page = name;
      b.textContent = name;
      b.onclick = () => {
        page = name;
        $('palSearch').value = '';
        invTab('palette');
        pal.scrollTop = 0;
      };
      return b;
    }),
  );
}

// the page that's open; a search looks through all of them
function filterPalette() {
  const q = $('palSearch').value.trim().toLowerCase();
  for (const d of $('palette').children)
    d.classList.toggle('hidden', q ? !d.dataset.q.includes(q) : d.dataset.page !== page);
  $('palTitle').textContent = q ? 'All items' : page;
  markTabs();
}

$('palSearch').oninput = filterPalette;
// A chest, barrel or shelves: G.box holds its slots while it's open, and every change goes to the server. A machine
// with slots says how to set them out (layout, see blocks.define in mods.py): boxRules has what each slot takes, and
// boxNote is the line under them, which the server writes.
let boxAt = null;
let boxRules = null;

const boxTakes = (i, item) => {
  const r = boxRules?.[i];
  return !r || (!r.out && (!r.only || new RegExp(r.only).test(item)));
};

function layBox(def) {
  const grid = $('boxGrid');
  boxRules = null;
  grid.classList.toggle('laid', !!def.layout);
  if (!def.layout) {
    makeSlots(grid, def.container, 'box');
    return;
  }
  grid.innerHTML = '';
  boxRules = [];
  for (const g of def.layout) {
    const d = document.createElement('div');
    grid.appendChild(d);
    if (g === 'row') {
      d.className = 'boxRow';
      continue;
    }
    if (g === 'dial' || g.act) {
      // turned with a click: what comes of it is up to the server
      d.className = g === 'dial' ? 'boxDial' : 'boxAct';
      const b = document.createElement('button');
      b.type = 'button';
      d.appendChild(b);
      if (g === 'dial') {
        b.setAttribute('aria-label', 'On or off');
        b.innerHTML = '<i></i>';
        d.insertAdjacentHTML('beforeend', '<span>Off</span>');
      } else b.textContent = g.act;
      b.onclick = () => send({ t: 'boxTurn', at: boxAt });
      continue;
    }
    if (g === 'arrow') {
      d.className = 'boxArrow';
      d.appendChild(document.createElement('i'));
      continue;
    }
    d.className = `grid${g.big ? ' big' : ''}`;
    d.style.gridTemplateColumns = `repeat(${g.cols || g.slots},auto)`;
    makeSlots(d, g.slots, 'box', boxRules.length);
    for (let i = 0; i < g.slots; i++) boxRules.push(g);
    if (g.meter) d.insertAdjacentHTML('beforeend', '<span class="boxMeter"><i></i></span>');
  }
}

function boxSays(n) {
  const el = $('boxNote');
  el.innerHTML = '';
  el.classList.toggle('says', !!n);
  if (!n) return;
  const add = (tag, cls, text = '') => {
    const e = document.createElement(tag);
    e.className = cls;
    e.textContent = text;
    el.appendChild(e);
    return e;
  };
  for (const [item, count, short] of n.need || []) {
    const s = add('span', `need${short ? ' short' : ''}`);
    const im = document.createElement('img');
    im.src = icon(item);
    im.alt = '';
    s.append(im, `${count} ${ITEMS[item]?.display ?? item}`);
  }
  if (n.need?.length) add('b', 'br');
  if (n.light !== undefined) add('i', `lamp ${n.light}`);
  if (n.text) add('span', '', n.text);
  if (n.button)
    add('button', '', n.button).onclick = () => {
      const at = boxAt;
      closeInventory();
      hooks.use(...at);
    };
  const dial = document.querySelector('.boxDial');
  const act = document.querySelector('.boxAct button');
  const meter = document.querySelector('.boxMeter i');
  if (dial) {
    dial.classList.toggle('on', !!n.dial);
    dial.querySelector('button').setAttribute('aria-pressed', String(!!n.dial));
    dial.querySelector('span').textContent = n.dial ? 'On' : 'Off';
  }
  if (act) act.disabled = !n.act;
  if (meter) meter.style.height = `${Math.round((n.meter || 0) * 100)}%`;
  const bar = document.querySelector('#boxGrid .boxArrow i');
  if (bar) bar.style.width = `${Math.round((n.bar || 0) * 100)}%`;
}

export function openBox(at, def) {
  boxAt = at;
  G.box = new Array(def.container).fill(null);
  G.boxName = def.name;
  $('boxTitle').textContent = def.display;
  boxSays(null);
  layBox(def);
  send({ t: 'boxGet', at });
  openInventory(0, true);
}

hooks.openBox = openBox;

hooks.boxSlots = msg => {
  if (boxAt && msg.at.join() === boxAt.join()) {
    if (msg.slots) G.box = msg.slots.map(s => s && { ...s });
    if (msg.note !== undefined) boxSays(msg.note);
    renderInv();
  }
};

hooks.spill = msg => {
  for (const s of msg.slots) spawnDrop(s.item, s.count, msg.at[0] + 0.5, msg.at[1] + 0.4, msg.at[2] + 0.5);
};

const boxSave = () => {
  if (boxAt) send({ t: 'boxSet', at: boxAt, slots: G.box });
};

export function openInventory(size, box = false) {
  if (!box) {
    boxAt = null;
    G.box = null;
  }
  $('boxWrap').classList.toggle('hidden', !box);
  G.craftSize = size;
  G.craft = new Array(size * size).fill(null);
  G.state = 'inventory';
  mouse.left = mouse.right = false;
  keys.clear();
  if (document.pointerLockElement) document.exitPointerLock();
  const win = !!size || box;
  $('invCard').classList.toggle('boxed', win);
  $('boxRecipes').classList.toggle('hidden', !size);
  if (size) $('boxTitle').textContent = 'Crafting table';
  // the inventory (E) has no crafting: that happens at a crafting table
  $('craftWrap').classList.toggle('hidden', !size);
  $('equipWrap').classList.toggle('hidden', !!size || box);
  const cg = $('craftGrid');
  cg.style.gridTemplateColumns = `repeat(${size},var(--slot))`;
  makeSlots(cg, size * size, 'craft');
  layoutPack();
  makeSlots($('hotInv'), 9, 'inv', 0);
  const creative = G.mode === 'creative' && !win;
  $('invCard').classList.toggle('creative', creative);
  if (creative && !$('palette').children.length) buildPalette();
  $('palSearch').value = '';
  invTab(creative ? 'palette' : 'items');
  $('invScreen').classList.remove('hidden');
  renderInv();
}

function closeInventory() {
  // what doesn't fit lands at your feet
  for (const s of G.craft) if (s) dropAtFeet(s.item, addItem(s.item, s.count, s.out));
  if (G.cursor) dropAtFeet(G.cursor.item, addItem(G.cursor.item, G.cursor.count, G.cursor.out));
  G.cursor = null;
  G.craft = [];
  $('invScreen').classList.add('hidden');
  $('cursorStack').innerHTML = '';
  if (boxAt) {
    boxSave();
    send({ t: 'boxShut', at: boxAt });
    boxAt = null;
    G.box = null;
  }
  $('tip').classList.add('hidden');
  G.state = 'playing';
  G.invDirty = true;
  lockPointer();
}

const EQ_LABEL = { head: 'head', body: 'body', legs: 'legs', feet: 'feet', back: 'back', left: 'left hand' };

/** Backpack slots: as many as the pack on your back gives. */
function layoutPack() {
  const n = packSlots();
  const b = G.equip.back;
  makeSlots($('mainInv'), n, 'inv', 9);
  $('mainInv').classList.toggle('hidden', !n);
  $('packEmpty').classList.toggle('hidden', !!n);
  document.querySelector('.invTop').classList.toggle('packed', !!n);
  $('packTitle').textContent = b ? `${ITEMS[b.item].display} · ${n} slots` : 'Backpack';
}

const packEmptyFrom = n => G.inv.slice(9 + n, 36).every(x => !x); // nothing kept beyond the first n backpack slots

const firstColour = it => {
  const pal = it?.icon?.[1];
  const c = pal && (pal[4] || Object.values(pal)[0]);
  return c ? `rgb(${c.join(',')})` : null;
};

/** Click on an equipment slot: wear it, take it off, or swap. */
function clickEquip(k, shift) {
  const cur = G.equip[k];
  const cursor = G.cursor;
  if (shift || !cursor) {
    // take it off: to the cursor, or with shift straight into the hotbar or backpack
    if (!cur) return;
    if (k === 'back' && !packEmptyFrom(0)) {
      toast('Empty your backpack before taking it off');
      return;
    }
    if (shift) {
      const left = addItem(cur.item, cur.count, cur.out);
      if (left) cur.count = left;
      else G.equip[k] = null;
    } else {
      G.cursor = cur;
      G.equip[k] = null;
    }
  } else {
    const it = ITEMS[cursor.item];
    if (k !== 'left' && it.wear !== k) {
      toast(`${it.display} doesn't go on your ${EQ_LABEL[k]}`);
      return;
    }
    if (k === 'back' && !packEmptyFrom(it.slots || 0)) {
      toast('Empty the backpack slots that would be lost first');
      return;
    }
    if (k === 'left') {
      // the left hand holds a stack of anything, like a hotbar slot
      if (cur && cur.item === cursor.item) {
        pour(cursor, cur, Math.min(cursor.count, roomOn(cur)));
        if (!cursor.count) G.cursor = null;
      } else {
        G.equip[k] = cursor;
        G.cursor = cur;
      }
    } else if (!cur) {
      G.equip[k] = { ...cursor, count: 1 };
      if (!--cursor.count) G.cursor = null;
    } else if (cursor.count === 1) {
      G.equip[k] = cursor;
      G.cursor = cur;
    }
  }
  if (k === 'back') layoutPack();
}

function renderInv() {
  document.querySelectorAll('#invScreen .slot[data-c="eq"]').forEach(d => {
    const x = G.equip[d.dataset.k];
    setSlot(d, slotHTML(x));
    d.title = x ? '' : `Nothing on your ${EQ_LABEL[d.dataset.k]}`;
  });
  const rh = G.inv[G.selected];
  setSlot($('rightHand'), slotHTML(rh));
  $('rightHand').title = rh ? '' : 'Your right hand holds the selected hotbar slot';
  // the figure wears what you wear
  const col = k => firstColour(G.equip[k] && ITEMS[G.equip[k].item]);
  // the explorer hat, or what you wear on your head
  $('fgHair').setAttribute('fill', col('head') || '#b89b62');
  $('fgBrim').setAttribute('fill', col('head') || '#9c8250');
  $('fgBody').setAttribute('fill', col('body') || '#e9edf0'); // the lab coat, or what you wear over it
  for (const a of ['fgArmR', 'fgArmL']) $(a).setAttribute('fill', col('body') || '#e9edf0');
  $('fgLegs').setAttribute('fill', col('legs') || '#7d7356');
  for (const f of ['fgFeetR', 'fgFeetL']) $(f).setAttribute('fill', col('feet') || '#5a3a22');
  document.querySelectorAll('#invScreen .slot[data-c="inv"]').forEach(d => {
    const s = G.inv[+d.dataset.i];
    setSlot(d, slotHTML(s));
  });
  document
    .querySelectorAll('#invScreen .slot[data-c="craft"]')
    .forEach(d => setSlot(d, slotHTML(G.craft[+d.dataset.i])));
  if (G.box)
    document.querySelectorAll('#invScreen .slot[data-c="box"]').forEach(d => {
      const s = G.box[+d.dataset.i];
      const ghost = !s && boxRules?.[+d.dataset.i]?.ghost;
      setSlot(d, ghost ? `<img class="ghost" src="${icon(ghost)}" alt="">` : slotHTML(s));
    });
  const r = G.craftSize ? matchRecipe(G.craft, G.craftSize) : null;
  setSlot($('craftOut'), r ? slotHTML({ item: r.out[0], count: r.out[1] }) : '');
  setSlot($('cursorStack'), slotHTML(G.cursor));
}

function takeCraft(shift) {
  let made = false;
  for (let n = 0; n < (shift ? 64 : 1); n++) {
    const r = G.craftSize ? matchRecipe(G.craft, G.craftSize) : null;
    if (!r) break;
    const [item, count] = r.out;
    if (!hooks.may('craft', item)) break;
    if (shift) {
      if (!canAdd(item, count)) break;
    } else if (G.cursor && (G.cursor.item !== item || G.cursor.count + count > stackMax(item))) break;
    for (let i = 0; i < G.craft.length; i++) if (G.craft[i] && --G.craft[i].count <= 0) G.craft[i] = null;
    hooks.did?.('craft');
    if (shift) addItem(item, count);
    else if (G.cursor) G.cursor.count += count;
    else G.cursor = { item, count };
    made = true;
  }
  if (made) hooks.hear('place', null, 'wood');
}

function clickSlot(arr, i, button, shift) {
  const s = arr[i];
  if (shift && s) {
    if (arr === G.inv && G.box) {
      // shift-click moves things between you and an open chest
      const max = stackMax(s.item);
      for (let j = 0; j < G.box.length && s.count; j++) {
        const t = G.box[j];
        if (t && t.item === s.item && t.count < max && boxTakes(j, s.item)) {
          pour(s, t, Math.min(s.count, max - t.count));
        }
      }
      for (let j = 0; j < G.box.length && s.count; j++)
        if (!G.box[j] && boxTakes(j, s.item)) {
          G.box[j] = { ...s };
          s.count = 0;
        }
      if (!s.count) G.inv[i] = null;
    } else if (arr === G.inv) {
      const w = ITEMS[s.item].wear;
      if (w && !G.equip[w] && s.count === 1 && !(w === 'back' && i >= 9)) {
        G.equip[w] = s;
        G.inv[i] = null;
        if (w === 'back') layoutPack();
        return;
      }
      const range = i < 9 ? [9, 9 + packSlots()] : [0, 9];
      const max = stackMax(s.item);
      for (let j = range[0]; j < range[1] && s.count; j++) {
        const t = G.inv[j];
        if (t && t.item === s.item && t.count < max) {
          pour(s, t, Math.min(s.count, max - t.count));
        }
      }
      for (let j = range[0]; j < range[1] && s.count; j++)
        if (!G.inv[j]) {
          G.inv[j] = { ...s };
          s.count = 0;
        }
      if (!s.count) G.inv[i] = null;
    } else {
      const left = addItem(s.item, s.count, s.out);
      if (left) {
        s.count = left;
        delete s.out;
      } else arr[i] = null;
    }
    return;
  }
  // it doesn't go there. What a machine made goes on top of the same thing in your hand
  if (arr === G.box && G.cursor && !boxTakes(i, G.cursor.item)) {
    if (boxRules[i].out && s?.item === G.cursor.item && s.count <= roomOn(G.cursor)) {
      pour(s, G.cursor, s.count);
      arr[i] = null;
    }
    return;
  }
  if (button === 0) {
    if (!G.cursor) {
      G.cursor = s;
      arr[i] = null;
    } else if (!s) {
      arr[i] = G.cursor;
      G.cursor = null;
    } else if (s.item === G.cursor.item) {
      pour(G.cursor, s, Math.min(G.cursor.count, roomOn(s)));
      if (!G.cursor.count) G.cursor = null;
    } else {
      arr[i] = G.cursor;
      G.cursor = s;
    }
  } else if (button === 2) {
    if (!G.cursor && s) {
      const h = Math.ceil(s.count / 2);
      G.cursor = h === s.count ? { ...s } : { item: s.item, count: h };
      s.count -= h;
      if (!s.count) arr[i] = null;
    } else if (G.cursor && (!s || (s.item === G.cursor.item && s.count < stackMax(s.item)))) {
      if (!s) arr[i] = G.cursor.count === 1 ? { ...G.cursor } : { item: G.cursor.item, count: 1 };
      else if (G.cursor.count === 1) {
        pour(G.cursor, s, 1);
        G.cursor.count = 1;
      } else s.count++;
      if (!--G.cursor.count) G.cursor = null;
    }
  }
}

$('invScreen').addEventListener('mousedown', e => {
  const d = e.target.closest('.slot');
  if (!d) return;
  e.preventDefault();
  const c = d.dataset.c;
  if (c === 'inv') clickSlot(G.inv, +d.dataset.i, e.button, e.shiftKey);
  else if (c === 'craft') clickSlot(G.craft, +d.dataset.i, e.button, e.shiftKey);
  else if (c === 'box' && G.box) clickSlot(G.box, +d.dataset.i, e.button, e.shiftKey);
  else if (c === 'eq') clickEquip(d.dataset.k, e.shiftKey);
  else if (c === 'out') takeCraft(e.shiftKey);
  else if (c === 'pal') {
    if (G.cursor) G.cursor = null;
    else if (e.shiftKey) addItem(d.dataset.n, stackMax(d.dataset.n));
    else G.cursor = { item: d.dataset.n, count: stackMax(d.dataset.n) };
  }
  G.invDirty = true;
  renderInv();
  if (G.box && (c === 'box' || (c === 'inv' && e.shiftKey))) boxSave();
});

addEventListener('contextmenu', e => e.preventDefault());

// Screens and pointer lock. While playing, the game holds the mouse; in every other state it doesn't. The browser can
// refuse the mouse (for a second or so after Esc, or until the next key or click) or grant it late, so rather than
// asking once, keepMouse() below checks a few times a second and puts right whatever doesn't match.
let lockAsked = -1e9; // when the game last asked for the mouse
// the browser has given the game the mouse before (some embedded pages never do: there, moving the mouse still looks
// around)
let lockWorks = false;
let freeSince = 0; // since when the game has been playing without the mouse; 0: it has it
const locked = () => !!document.pointerLockElement;
// Esc closes what's open and no more. The browser also takes the mouse away for as long as the key is down, so the
// game asks for the mouse only once it's up, and until a moment after that losing the mouse, or the same key again as
// it repeats, doesn't pause the game.
let escDown = false;
let escAt = -1e9;
const escClosed = () => escDown || performance.now() - escAt < 400;

addEventListener(
  'keydown',
  e => {
    if (e.code === 'Escape' && !e.repeat && !['playing', 'paused', 'title', 'dead'].includes(G.state)) escDown = true;
  },
  true,
);

addEventListener(
  'keyup',
  e => {
    if (e.code === 'Escape' && escDown) {
      escDown = false;
      escAt = performance.now();
      if (G.state === 'playing') lockPointer();
    }
  },
  true,
);

export function lockPointer() {
  if (locked() || escDown) return;
  lockAsked = performance.now();
  freeSince ||= lockAsked;
  try {
    const r = canvas.requestPointerLock();
    if (r && r.catch) r.catch(() => {});
  } catch (e) {
    /* embedded page */
  }
}

/** Playing, but the browser won't give the mouse back by itself: the view stays put and a click carries on. */
const needsClick = () =>
  lockWorks && G.state === 'playing' && !locked() && freeSince > 0 && performance.now() - freeSince > 1800;

function keepMouse() {
  if (G.state !== 'playing') {
    freeSince = 0;
    if (locked()) document.exitPointerLock();
  } else if (locked()) freeSince = 0;
  else if (lockWorks && document.hasFocus() && performance.now() - lockAsked > 150) lockPointer();
  // hides the pointer, so only the crosshair shows
  document.body.classList.toggle('playing', G.state === 'playing' && !needsClick());
  $('grab').classList.toggle('hidden', !needsClick());
}

setInterval(keepMouse, 100);

// Losing the mouse while playing means the player pressed Esc: pause. But a release the game caused itself (opening
// chat) can be reported just after the game asked for the mouse back, so ignore releases right after asking.
document.addEventListener('pointerlockchange', () => {
  // it has the mouse: the next release is the player's
  if (locked()) {
    lockWorks = true;
    lockAsked = -1e9;
  } else if (G.state === 'playing' && performance.now() - lockAsked > 250 && !escClosed()) pause();
  keepMouse();
});

addEventListener(
  'keydown',
  e => {
    if (G.state === 'playing' && lockWorks && !locked() && e.code !== 'Escape') lockPointer();
  },
  true,
);

export function showScreen(id) {
  for (const s of [
    'title',
    'courseScreen',
    'worldsScreen',
    'createScreen',
    'pause',
    'dead',
    'invScreen',
    'stationScreen',
    'worldFile',
    'modsScreen',
  ])
    $(s).classList.toggle('hidden', s !== id);
}

const partOfDay = () =>
  ['morning', 'midday', 'afternoon', 'evening', 'night', 'night', 'night', 'night'][Math.floor(G.dayTime * 8) % 8];

export function pause() {
  const others = [...net.others.values()].map(o => o.info.name);
  $('pauseWorld').textContent = G.away ? 'Tutorial' : G.place?.title || 'Paused';
  $('pauseNow').textContent = [
    G.place?.group && !G.away ? `Group ${G.place.group}` : '',
    others.length ? `with ${others.length > 3 ? `${others.length} others` : others.join(', ')}` : '',
    seasonName(),
    partOfDay(),
    weatherLabel().toLowerCase(),
  ]
    .filter(Boolean)
    .join(' · ');
  $('quitBtn').textContent = G.away ? 'Leave tutorial' : 'Leave world';
  $('fullBtn').textContent = document.fullscreenElement ? 'Leave full screen' : 'Full screen';
  G.state = 'paused';
  keys.clear();
  mouse.left = mouse.right = false;
  if (locked()) document.exitPointerLock();
  showScreen('pause');
  showPrefs();
  $('pauseInfo').textContent = G.away ? '' : 'The world is saved automatically.';
  save();
}

export function resume() {
  showScreen(null);
  G.state = consoleOpen ? 'console' : 'playing';
  initAudio();
  if (!consoleOpen) lockPointer();
}

export function die(why) {
  G.state = 'dead';
  keys.clear();
  mouse.left = mouse.right = false;
  if (document.pointerLockElement) document.exitPointerLock();
  $('deathMsg').textContent = `${why || ''} Your inventory is kept.`;
  showScreen('dead');
}

$('resumeBtn').onclick = resume;
// Item names: a tooltip that follows the mouse over any slot with an item in it
const tip = document.createElement('div');
tip.id = 'tip';
tip.className = 'hidden';
document.body.appendChild(tip);

document.addEventListener('mousemove', e => {
  const img = e.target.closest?.('.slot')?.querySelector('img[alt]:not([alt=""])');
  if (!img || G.cursor) {
    tip.classList.add('hidden');
    return;
  }
  tip.textContent = img.alt;
  tip.classList.remove('hidden');
  tip.style.left = Math.min(innerWidth - tip.offsetWidth - 4, e.clientX + 16) + 'px';
  tip.style.top = Math.max(4, e.clientY - 30) + 'px';
});

// Buttons click
document.addEventListener(
  'pointerdown',
  e => {
    if (e.button === 0 && e.target.closest?.('button')) {
      initAudio();
      uiClick();
    }
  },
  true,
);

// The inventory's Recipes tab: every recipe the world has (mods' too), drawn as the crafting-table shape, then what a
// campfire cooks. Recipes that differ only in which kind of an ingredient they take (planks from any log) share one
// card whose icons take turns.
const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
// A recipe can ask for a kind of thing (a tag such as 'fuel' or 'planks') instead of one item.
const kinds = it => (ITEMS[it] ? [it] : Object.keys(ITEMS).filter(k => ITEMS[k].tags?.includes(it)));

const itemName = n =>
  ITEMS[n]?.display ??
  (kinds(n).length
    ? `${n[0].toUpperCase()}${n.slice(1).replace(/_/g, ' ')} (${kinds(n)
        .map(k => ITEMS[k].display)
        .join(' or ')})`
    : n);

const ingIcon = it => {
  const v = kinds(it);
  return `src="${icon(v[0] || it)}"${v.length > 1 ? ` data-v="${esc(v.join(','))}"` : ''}`;
};

function recipeCards() {
  const groups = new Map();
  for (const r of RECIPES) {
    if (!ITEMS[r.out[0]] || r.station) continue; // workstation recipes get their own sections
    let w, cells;
    if (r.shapeless) {
      w = 0;
      cells = [...r.shapeless].sort();
    } else {
      w = Math.max(...r.pattern.map(row => row.length));
      cells = r.pattern.flatMap(row => [...row, ...Array(w - row.length).fill(null)]).map(x => x ?? null);
    }
    const key = [
      r.out[0],
      r.out[1],
      r.shapeless ? 'any' : w + 'x' + r.pattern.length,
      cells.map(c => (c ? 1 : 0)).join(''),
    ].join('|');
    const g = groups.get(key);
    if (g)
      cells.forEach((c, i) => {
        if (c && !g.cells[i].includes(c)) g.cells[i].push(c);
      });
    else groups.set(key, { out: r.out, shapeless: !!r.shapeless, w, cells: cells.map(c => (c ? [c] : [])) });
  }
  return [...groups.values()].sort((a, b) => itemName(a.out[0]).localeCompare(itemName(b.out[0])));
}

function cellHTML(variants) {
  if (!variants.length) return '<i></i>';
  const names = variants.map(itemName).join(' or ');
  return `<i title="${esc(names)}"><img alt="${esc(names)}" src="${icon(variants[0])}"${variants.length > 1 ? ` data-v="${esc(variants.join(','))}"` : ''}></i>`;
}

let recipesBuilt = false;

function buildRecipes() {
  const cards = recipeCards();
  const cookBy = new Map(); // what comes out -> what can go in (river or sea water both boil to clean water)
  for (const n of Object.keys(ITEMS)) {
    const out = ITEMS[n].info?.cook;
    if (out && ITEMS[out]) cookBy.set(out, [...(cookBy.get(out) || []), n]);
  }
  const cooks = [...cookBy.keys()].sort((a, b) => itemName(a).localeCompare(itemName(b)));
  const section = (title, hint) => `<div class="rsec"><h3>${title}</h3><p class="small">${hint}</p></div>`;
  $('recipeList').innerHTML =
    section(
      'Make at a crafting table',
      'Right-click a crafting table and lay the items out in this shape, anywhere in the grid.',
    ) +
    cards
      .map(c => {
        const ing = [...new Set(c.cells.flat())];
        const kinds = c.cells.some(v => v.length > 1);
        const grid = c.shapeless
          ? `<div class="rless">${c.cells.map(cellHTML).join('<span class="plus">+</span>')}</div>`
          : `<div class="rgrid" style="grid-template-columns:repeat(${c.w},34px)">${c.cells.map(cellHTML).join('')}</div>`;
        const note = [c.shapeless && c.cells.length > 1 ? 'any arrangement' : '', kinds ? 'any kind works' : '']
          .filter(Boolean)
          .join(' · ');
        const q = [c.out[0], itemName(c.out[0]), ...ing, ...ing.map(itemName)]
          .join(' ')
          .toLowerCase()
          .replace(/_/g, ' ');
        return `<div class="rcard" data-q="${esc(q)}"><div class="rhead"><span class="rname">${esc(itemName(c.out[0]))}</span>${note ? `<span class="rnote">${note}</span>` : ''}</div>
      <div class="rbody">${grid}<span class="rarrow">→</span><span class="rout"><img alt="" src="${icon(c.out[0])}">${c.out[1] > 1 ? '×' + c.out[1] : ''}</span></div></div>`;
      })
      .join('') +
    Object.entries(STATIONS)
      .map(([sid, info]) => {
        const list = RECIPES.filter(r => r.station === sid && ITEMS[r.out[0]]).sort((a, b) =>
          itemName(a.out[0]).localeCompare(itemName(b.out[0])),
        );
        if (!list.length) return '';
        return (
          section(`At the ${info.name.toLowerCase().replace("mason's", "mason's")}`, info.about) +
          list
            .map(r => {
              const q = [r.out[0], itemName(r.out[0]), ...r.in.flatMap(([it]) => [it, itemName(it)]), sid, info.name]
                .join(' ')
                .toLowerCase()
                .replace(/_/g, ' ');
              return `<div class="rcard scard" data-q="${esc(q)}"><div class="rhead"><span class="rname">${esc(itemName(r.out[0]))}</span>${r.out[1] > 1 ? `<span class="rnote">makes ${r.out[1]}</span>` : ''}</div>
        <div class="rbody"><span class="ins">${r.in.map(([it, n]) => `<i title="${esc(itemName(it))}"><img alt="${esc(itemName(it))}" ${ingIcon(it)}><b>${n > 1 ? n : ''}</b></i>`).join('')}</span><span class="rarrow">→</span><span class="rout"><img alt="" src="${icon(r.out[0])}">${r.out[1] > 1 ? '×' + r.out[1] : ''}</span></div></div>`;
            })
            .join('')
        );
      })
      .join('') +
    (cooks.length
      ? section('Cook at a campfire', 'Hold it in your hand and right-click a lit campfire.') +
        cooks
          .map(out => {
            const ins = cookBy.get(out);
            const q = [out, itemName(out), ...ins, ...ins.map(itemName), 'cook campfire']
              .join(' ')
              .toLowerCase()
              .replace(/_/g, ' ');
            return `<div class="rcard" data-q="${esc(q)}"><div class="rhead"><span class="rname">${esc(itemName(out))}</span></div>
      <div class="rbody"><span class="rcook">${cellHTML(ins)}${ITEMS.campfire ? `<img class="fire" alt="campfire" title="Campfire" src="${icon('campfire')}">` : ''}</span><span class="rarrow">→</span><span class="rout"><img alt="" src="${icon(out)}"></span></div></div>`;
          })
          .join('')
      : '') +
    '<p class="rnone hidden">No recipes match.</p>';
  recipesBuilt = true;
  filterRecipes();
}

function filterRecipes() {
  const q = $('recipeSearch').value.trim().toLowerCase();
  let shown = 0;
  for (const c of $('recipeList').querySelectorAll('.rcard')) {
    const on = !q || c.dataset.q.includes(q);
    c.classList.toggle('hidden', !on);
    shown += on;
  }
  for (const h of $('recipeList').querySelectorAll('.rsec')) {
    // a heading stays only if something under it is shown
    let n = h.nextElementSibling;
    let any = false;
    while (n && n.classList.contains('rcard')) {
      if (!n.classList.contains('hidden')) {
        any = true;
        break;
      }
      n = n.nextElementSibling;
    }
    h.classList.toggle('hidden', !any);
  }
  $('recipeList')
    .querySelector('.rnone')
    ?.classList.toggle('hidden', shown > 0);
}

let tab = 'items';

function markTabs() {
  const searching = !!$('palSearch').value.trim();
  document
    .querySelectorAll('.inv-tabs .gtab')
    .forEach(b =>
      b.setAttribute(
        'aria-pressed',
        String(b.dataset.page ? tab === 'palette' && !searching && b.dataset.page === page : b.dataset.inv === tab),
      ),
    );
}

/** What the inventory screen shows: 'items' (what you wear and carry), 'recipes', or in creative 'palette' (one page of all the items). The hotbar stays under the first and the last. */
function invTab(which) {
  tab = which;
  $('tip')?.classList.add('hidden');
  $('invCard').classList.toggle('showRecipes', which === 'recipes');
  $('invCard').classList.toggle('showPalette', which === 'palette');
  $('boxRecipes').setAttribute('aria-pressed', String(which === 'recipes'));
  $('boxRecipes').textContent = which === 'recipes' ? 'Back' : 'Recipes';
  if (which === 'palette') filterPalette();
  else markTabs();
  if (which === 'recipes') {
    if (!recipesBuilt) buildRecipes();
    $('recipeSearch').focus();
  }
}

document.querySelectorAll('.inv-tabs [data-inv]').forEach(b => {
  b.onclick = () => invTab(b.dataset.inv);
});

$('boxRecipes').onclick = () => invTab(tab === 'recipes' ? 'items' : 'recipes');
$('boxClose').onclick = () => closeInventory();
$('recipeSearch').oninput = filterRecipes;

// ingredients that come in kinds take turns, once a second
setInterval(() => {
  if ((!$('invCard').classList.contains('showRecipes') || $('invScreen').classList.contains('hidden')) && !station)
    return;
  for (const img of document.querySelectorAll('#recipeList img[data-v], #stationList img[data-v]')) {
    const v = img.dataset.v.split(',');
    const k = ((+img.dataset.k || 0) + 1) % v.length;
    img.dataset.k = String(k);
    img.src = icon(v[k]);
  }
}, 1000);

export function recipesChanged() {
  recipesBuilt = false;
}

// ----- workstations: right-click a sawbench, mason's bench, kiln, furnace or dye vat to make what it makes -----

// job: what this furnace or kiln is making
let station = null;
let stationAt = null;
let job = null;
let jobSeen = 0;
let jobTimer = 0;

const haveCount = name => {
  let n = 0;
  for (const i of usableSlots()) {
    const s = G.inv[i];
    if (s && fits(name, s.item)) n += s.count;
  }
  return n;
};

// remove n of an item (or anything tagged as it) from the hotbar and pack
function takeItems(name, n) {
  for (const i of usableSlots()) {
    const s = G.inv[i];
    if (!n) break;
    if (s && fits(name, s.item)) {
      const k = Math.min(n, s.count);
      s.count -= k;
      n -= k;
      if (!s.count) G.inv[i] = null;
    }
  }
  G.invDirty = true;
}

const batches = r => (G.mode === 'creative' ? 64 : Math.min(...r.in.map(([it, n]) => Math.floor(haveCount(it) / n))));

const ask = m => (G.away ? hooks.furnace(m) : send(m));

export function openStation(id, at) {
  station = id;
  stationAt = at || null;
  job = null;
  if (stationAt) ask({ t: 'stationGet', at: stationAt });
  clearInterval(jobTimer);
  jobTimer = setInterval(showJob, 250);
  const info = STATIONS[id] || { name: id, about: '' };
  $('stationTitle').textContent = info.name;
  $('stationAbout').textContent = info.about + (G.mode === 'creative' ? ' (Creative: nothing is used up.)' : '');
  $('stationSearch').value = '';
  G.state = 'station';
  mouse.left = mouse.right = false;
  keys.clear();
  if (document.pointerLockElement) document.exitPointerLock();
  showScreen('stationScreen');
  renderStation();
}

function closeStation() {
  $('stationScreen').classList.add('hidden');
  station = null;
  clearInterval(jobTimer);
  G.state = 'playing';
  G.invDirty = true;
  lockPointer();
}

// Ticks since the server said where the job was, counted on our own clock (20 a second).
const jobTicks = () => (job ? job.now + (performance.now() - jobSeen) / 50 - job.start : 0);

function showJob() {
  const el = $('stationJob');
  if (!station) return;
  el.classList.toggle('hidden', !job);
  if (!job) return;
  const [out, n] = job.out;
  const left = Math.max(0, Math.ceil((job.dur - jobTicks()) / 20));
  const done = left <= 0;
  const pct = Math.min(100, (jobTicks() / job.dur) * 100);
  el.classList.toggle('done', done);
  const html =
    `<img alt="" src="${icon(out)}"><div class="what"><b>${n} ${esc(itemName(out))}</b> <span class="small">${done ? 'ready' : `${left} s left`}</span><div class="bar"><i style="width:${pct.toFixed(1)}%"></i></div></div>` +
    (done ? '<button class="primary" id="jobTake">Take</button>' : '');
  if (el.dataset.html !== html) {
    el.innerHTML = html;
    el.dataset.html = html;
  }
}

hooks.stationJob = msg => {
  if (!stationAt || msg.at.join() !== stationAt.join()) return;
  const had = !!job;
  job = msg.job ? { ...msg.job, now: msg.now } : null;
  jobSeen = performance.now();
  showJob();
  if (had !== !!job) renderStation();
};

hooks.stationTaken = msg => {
  const [it, n] = msg.out;
  if (!addItem(it, n)) toast(`Took ${n} ${itemName(it)}`);
  renderStation();
};

$('stationJob').addEventListener('click', e => {
  if (e.target.id !== 'jobTake' || !stationAt || !job) return;
  if (!canAdd(job.out[0], job.out[1])) {
    toast('Make room first: ' + (packSlots() ? 'your backpack is full' : 'your hotbar is full'));
    return;
  }
  ask({ t: 'stationTake', at: stationAt });
});

function renderStation() {
  if (!station) return;
  const q = $('stationSearch').value.trim().toLowerCase();
  const onlyCan = $('stationCan').checked;
  // one card per thing made; a card lists each way of making it (bricks from stone or from rubble)
  const groups = new Map();
  RECIPES.forEach((r, i) => {
    if (r.station !== station || !ITEMS[r.out[0]]) return;
    const k = r.out[0];
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push({ r, i, can: batches(r) });
  });
  const cards = [...groups.entries()]
    .map(([out, ways]) => ({ out, ways, can: Math.max(...ways.map(w => w.can)) }))
    .filter(
      c =>
        (!onlyCan || c.can > 0) &&
        (!q ||
          [c.out, itemName(c.out), ...c.ways.flatMap(w => w.r.in.map(([it]) => itemName(it)))]
            .join(' ')
            .toLowerCase()
            .replace(/_/g, ' ')
            .includes(q)),
    )
    .sort((a, b) => (b.can > 0) - (a.can > 0) || itemName(a.out).localeCompare(itemName(b.out)));
  $('stationList').innerHTML =
    cards
      .map(({ out, ways, can }) => {
        const rows = ways
          .map(({ r, i, can }) => {
            const ins = r.in
              .map(([it, n]) => {
                const short = G.mode !== 'creative' && haveCount(it) < n;
                return `<i class="${short ? 'short' : ''}" title="${esc(itemName(it))}: you have ${haveCount(it)}"><img alt="${esc(itemName(it))}" ${ingIcon(it)}><b>${n}</b></i>`;
              })
              .join('');
            const timed = r.time && G.mode !== 'creative' && stationAt;
            const ok = can && !(timed && job);
            const verb = timed ? 'Start' : 'Make';
            return `<div class="rbody"><span class="ins">${ins}</span><span class="rarrow">→</span><span class="rout"><img alt="" src="${icon(out)}">${r.out[1] > 1 ? '×' + r.out[1] : ''}${r.time ? `<span class="secs" title="Time for one batch">${r.time} s</span>` : ''}${r.back ? `<span class="secs" title="You get this back">+ <img alt="${esc(itemName(r.back[0]))}" src="${icon(r.back[0])}" style="width:16px;height:16px;vertical-align:middle"></span>` : ''}</span>
        <span class="make"><button class="primary" data-make="${i}" data-n="1"${ok ? '' : ' disabled'}${timed && job ? ' title="This one is busy: take what it made first"' : ''}>${verb}</button>${ok && can > 1 ? `<button data-make="${i}" data-n="${Math.min(can, 16)}">×${Math.min(can, 16)}</button>` : ''}</span></div>`;
          })
          .join('<div class="or">or</div>');
        return `<div class="rcard scard${can ? '' : ' cant'}"><div class="rhead"><span class="rname">${esc(itemName(out))}</span></div>${rows}</div>`;
      })
      .join('') || '<p class="small">Nothing here matches.</p>';
}

$('stationList').addEventListener('click', e => {
  const b = e.target.closest('button[data-make]');
  if (!b) return;
  const r = RECIPES[+b.dataset.make];
  if (!hooks.may('craft', r.out[0])) return;
  let n = Math.min(+b.dataset.n, batches(r));
  if (r.time && G.mode !== 'creative' && stationAt) {
    // fired or smelted: the items go in, and it takes time
    if (job || n < 1) return;
    for (const [it, k] of r.in) takeItems(it, k * n);
    if (r.back) addItem(r.back[0], r.back[1] * n); // the flask or pail the water or milk came in
    ask({ t: 'stationStart', at: stationAt, out: r.out[0], in: r.in, batches: n, makes: r.out[1] * n, time: r.time * n });
    toast(`${STATIONS[station]?.name || 'It'} is making ${r.out[1] * n} ${itemName(r.out[0])}`);
    return;
  }
  let made = 0;
  for (; n > 0; n--) {
    if (!canAdd(r.out[0], r.out[1])) {
      toast(packSlots() ? 'Your backpack is full' : 'No room: a pouch or backpack carries more.');
      break;
    }
    if (G.mode !== 'creative') for (const [it, k] of r.in) takeItems(it, k);
    addItem(r.out[0], r.out[1]);
    made += r.out[1];
    if (r.back && G.mode !== 'creative') addItem(r.back[0], r.back[1]);
  }
  if (made) hooks.hear('place', null, /anvil/.test(station) ? 'metal' : 'wood');
  if (made) toast(`Made ${made} ${itemName(r.out[0])}`);
  renderStation();
});

$('stationSearch').oninput = renderStation;
$('stationCan').onchange = renderStation;
$('stationClose').onclick = () => closeStation();
hooks.openStation = openStation;

$('respawnBtn').onclick = () => {
  Object.assign(player, { ...FRESH_STATS, health: 20, hunger: 20, air: 10, exhaustion: 0, fallPeak: null });
  G.lastBars = '';
  player.pos.set(...G.spawn);
  player.vel.set(0, 0, 0);
  resume();
};

$('quitBtn').onclick = () => quitToTitle();

// ----- the sliders of the pause menu, kept in this browser -----
const PREFS = {
  View: { get: () => G.RENDER_DIST, set: v => (G.RENDER_DIST = v), say: v => (v < 5 ? 'near' : v < 8 ? 'mid' : 'far') },
  Sound: { get: () => G.volume * 100, set: v => (G.volume = v / 100), say: v => (v ? `${v}%` : 'off') },
  Mouse: { get: () => G.mouseSpeed * 100, set: v => (G.mouseSpeed = v / 100), say: v => `${v}%` },
};
const PREFS_KEY = 'blocklab.prefs';

function showPrefs() {
  for (const [k, p] of Object.entries(PREFS)) {
    const el = $(`pref${k}`);
    const v = Math.round(p.get());
    el.value = v;
    el.style.setProperty('--at', `${((v - el.min) / (el.max - el.min)) * 100}%`);
    $(`say${k}`).textContent = p.say(v);
  }
}

for (const [k, p] of Object.entries(PREFS))
  $(`pref${k}`).oninput = e => {
    p.set(+e.target.value);
    if (k === 'View') buildSpiral();
    if (k === 'Sound') setVolume();
    showPrefs();
    try {
      localStorage.setItem(
        PREFS_KEY,
        JSON.stringify(Object.fromEntries(Object.entries(PREFS).map(([n, q]) => [n, q.get()]))),
      );
    } catch {
      // private windows may not keep anything
    }
  };

try {
  const kept = JSON.parse(localStorage.getItem(PREFS_KEY)) || {};
  for (const [k, p] of Object.entries(PREFS)) if (Number.isFinite(kept[k])) p.set(kept[k]);
} catch {
  // nothing kept
}

$('fullBtn').onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    toast("This browser doesn't allow full screen here");
  }
  $('fullBtn').textContent = document.fullscreenElement ? 'Leave full screen' : 'Full screen';
};

document.querySelectorAll('[data-time]').forEach(
  b =>
    (b.onclick = () => {
      G.dayTime = +b.dataset.time;
      send({ t: 'admin', op: 'time', value: G.dayTime });
    }),
);

document.querySelectorAll('[data-weather]').forEach(
  b =>
    (b.onclick = () => {
      forceWeather(b.dataset.weather);
      send({ t: 'admin', op: 'weather', value: b.dataset.weather });
    }),
);

export function forceWeather(type, force) {
  setWeather(type, force);
  settle();
}

export function setMode(m, tell = true) {
  G.mode = m;
  if (tell) send({ t: 'admin', op: 'mode', value: m });
  if (m === 'survival') player.flying = false;
  G.lastBars = '';
  $('palette').innerHTML = '';
  toast(m === 'creative' ? 'Creative mode' : 'Survival mode');
}

addEventListener('keydown', e => {
  if (e.code === 'F3') {
    e.preventDefault();
    $('debug').classList.toggle('hidden');
    return;
  }
  if (G.state === 'playing') {
    keys.add(e.code);
    if (e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault();
    if (e.code.startsWith('Digit')) {
      const n = +e.code.slice(5);
      if (n >= 1 && n <= 9) selectSlot(n - 1);
    }
    if (e.code === 'KeyE' && hooks.may('pack')) openInventory(0);
    if (e.code === 'KeyQ' && hooks.may('drop')) throwHeld(e.ctrlKey || e.metaKey);
    if (e.code === 'KeyN') nameTarget();
    if (e.code === 'KeyF' && G.mode === 'creative') {
      player.flying = !player.flying;
      player.vel.set(0, 0, 0);
      toast(player.flying ? 'Flying' : 'Walking');
    }
    if (e.code === 'Escape' && !e.repeat && !escClosed()) pause();
    if (e.code === 'Backquote' && hooks.may('console')) {
      e.preventDefault();
      if (G.rules && !G.rules.console) toast('The script console is turned off in this world.');
      else openConsole();
    }
  } else if (
    G.state === 'inventory' &&
    e.code === 'KeyE' &&
    ['recipeSearch', 'palSearch'].includes(document.activeElement?.id)
  ) {
    /* typing a search */
  } else if (
    G.state === 'station' &&
    (e.code === 'Escape' || (e.code === 'KeyE' && document.activeElement?.id !== 'stationSearch'))
  )
    closeStation();
  else if (G.state === 'inventory' && (e.code === 'KeyE' || e.code === 'Escape')) closeInventory();
  else if (G.state === 'console' && e.code === 'Escape') {
    e.preventDefault();
    closeConsole();
  }
});

addEventListener('keyup', e => keys.delete(e.code));

addEventListener('blur', () => {
  escDown = false;
  keys.clear();
  mouse.left = mouse.right = false;
  if (lockWorks && G.state === 'playing' && !locked()) pause();
});

addEventListener('mousemove', e => {
  if (G.state === 'playing') {
    if (needsClick()) return;
    player.yaw -= e.movementX * 0.0025 * G.mouseSpeed;
    player.pitch -= e.movementY * 0.0025 * G.mouseSpeed;
    player.pitch = Math.max(-1.55, Math.min(1.55, player.pitch));
  } else if (G.state === 'inventory') {
    const c = $('cursorStack');
    c.style.left = e.clientX + 'px';
    c.style.top = e.clientY + 'px';
  }
});

canvas.addEventListener('mousedown', e => {
  if (G.state !== 'playing') return;
  initAudio();
  // this click only takes the mouse back
  if (needsClick()) {
    lockPointer();
    return;
  }
  lockPointer();
  if (e.button === 0) {
    mouse.left = true;
    mouse.clicked = true;
    mouse.breakCd = 0;
  }
  if (e.button === 2) {
    mouse.right = true;
    mouse.placeCd = 0;
    mouse.rightEdge = true;
  }
  if (e.button === 1) {
    e.preventDefault();
    pickBlock();
  }
});

addEventListener('mouseup', e => {
  if (e.button === 0) mouse.left = false;
  if (e.button === 2) mouse.right = false;
});

addEventListener(
  'wheel',
  e => {
    if (G.state === 'playing') selectSlot(G.selected + Math.sign(e.deltaY));
  },
  { passive: true },
);
