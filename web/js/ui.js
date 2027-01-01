// UI: HUD, toasts, inventory and the grid screens, pause menu, keyboard and mouse handlers.
import { G } from './state.js';
import './survival.js'; // load order: the module before this one runs first

import {
  BLOCKS,
  DAY_LENGTH,
  ITEMS,
  RECIPES,
  STATIONS,
  toolDur,
  fits,
  hooks,
  matchRecipes,
  settings,
  shapeOf,
} from './engine.js';

import { ICONS, icon } from './icons.js';
import { buildSpiral } from './meshing.js';
import { canvas, shaderTime } from './render.js';
import { seasonName } from './seasons.js';
import { settle, initAudio, setVolume, setWeather, uiClick, weatherLabel } from './weather.js';
import { FRESH_STATS, keys, player } from './player.js';
import { addItem, canAdd, packSlots, pour, roomOn, selectSlot, stackMax, takeIn, usableSlots } from './inventory.js';
import { dropAtFeet, mouse, nameTarget, pickBlock, spawnDrop, throwHeld, toss } from './interaction.js';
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
    if (p.burn > 0) chips.push(['Burned: get into water or use a bandage', 'bad']);
    if (settings.fatigue && p.energy < 5) chips.push([p.energy < 1 ? 'Exhausted' : 'Tired', 'warn']);
    if (settings.thirst && p.thirst < 4) chips.push(['Thirsty', 'warn']);
    if (settings.hunger && p.hunger < 4) chips.push(['Starving', 'warn']);
  }
  const sig = `${surv}|${p.health}|${p.hunger}|${Math.ceil(p.thirst)}|${Math.ceil(p.energy)}|${Math.ceil(p.air)}|${p.air < 10}|${p.headInWater}|${chips.map(c => c[0]).join()}|${settings.temperature ? p.bodyTemp.toFixed(1) : ''}`;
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
  // a tab for each page, after Inventory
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

/** The boxes of every world are the server's; in the tutorial they're its own (tutorial.js). */
const tell = msg => (G.away ? hooks.boxAway(msg) : send(msg));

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
      b.onclick = () => tell({ t: 'boxTurn', at: boxAt });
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
  $('boxTitle').textContent = def.display.replace(/ \(.*/, '');
  boxSays(null);
  layBox(def);
  // (first the window, so that what's in it has somewhere to go)
  openInventory(0, true);
  tell({ t: 'boxGet', at });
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
  for (const { item, count, ...keep } of msg.slots)
    spawnDrop(item, count, msg.at[0] + 0.5, msg.at[1] + 0.4, msg.at[2] + 0.5, null, 0.4, keep);
};

const boxSave = () => {
  if (boxAt) tell({ t: 'boxSet', at: boxAt, slots: G.box });
};

/** size: of the grid things are made on (2: your own, 3: a table's or a bench's). box: with a box open (openBox). bench: at a workbench (openStation). */
export function openInventory(size, box = false, bench = null) {
  if (!box) {
    boxAt = null;
    G.box = null;
  }
  station = bench;
  G.station = bench;
  $('boxWrap').classList.toggle('hidden', !box);
  G.craftSize = size;
  G.craft = new Array(size * size).fill(null);
  ghost = null;
  pick = 0;
  stopWork();
  G.state = 'inventory';
  mouse.left = mouse.right = false;
  keys.clear();
  if (document.pointerLockElement) document.exitPointerLock();
  const win = size === 3 || box;
  $('invCard').classList.toggle('boxed', win);
  $('boxRecipes').classList.toggle('hidden', size !== 3);
  if (size === 3) $('boxTitle').textContent = bench ? STATIONS[bench]?.name || bench : 'Worktable';
  $('craftWrap').classList.toggle('hidden', !size);
  $('equipWrap').classList.toggle('hidden', win);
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
  for (const s of [...G.craft, G.cursor]) {
    if (!s) continue;
    const { item, count, ...keep } = s;
    dropAtFeet(item, takeIn(item, count, keep), keep);
  }
  G.cursor = null;
  G.craft = [];
  ghost = null;
  stopWork();
  $('invScreen').classList.add('hidden');
  $('cursorStack').innerHTML = '';
  station = null;
  G.station = null;
  if (boxAt) {
    boxSave();
    tell({ t: 'boxShut', at: boxAt });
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
  document.querySelectorAll('#invScreen .slot[data-c="craft"]').forEach(d => {
    const s = G.craft[+d.dataset.i];
    const g = !s && ghost?.cells[+d.dataset.i];
    const at = g && inPack(g);
    d.classList.toggle('lack', !!g && at < 0);
    setSlot(
      d,
      g
        ? `<img class="ghost" src="${icon(at < 0 ? kinds(g)[0] || g : G.inv[at].item)}" alt="${esc(itemName(g))}">`
        : slotHTML(s),
    );
  });
  if (G.box)
    document.querySelectorAll('#invScreen .slot[data-c="box"]').forEach(d => {
      const s = G.box[+d.dataset.i];
      const ghost = !s && boxRules?.[+d.dataset.i]?.ghost;
      setSlot(d, ghost ? `<img class="ghost" src="${icon(ghost)}" alt="">` : slotHTML(s));
    });
  renderMade();
  setSlot($('cursorStack'), slotHTML(G.cursor));
}

// ----- making things: on the worktable, or on a workbench's grid. A recipe picked from the list stands in the empty
// squares of the grid, see-through, to be filled in; on a workbench it takes a moment of work -----
let ghost = null; // { r, cells: what goes in each square }
let pick = 0; // which of the things that what's in the grid could be
let work = null; // { r, t, many }: what's being made, for how many seconds so far, and whether to go on after it
const WORK = { sawbench: 1.2, masons_bench: 1.8, carpenters_bench: 2, anvil: 1.8, dye_vat: 2.5, quern: 1.5 }; // seconds
const TOOL_SOUND = {
  sawbench: 'wood',
  masons_bench: 'stone',
  carpenters_bench: 'wood',
  anvil: 'metal',
  quern: 'stone',
};

/** Where in the hotbar or the pack there's one of these (or of its kind), or -1. */
const inPack = want => usableSlots().find(i => G.inv[i] && fits(want, G.inv[i].item)) ?? -1;

function options() {
  if (!G.craftSize) return [];
  const all = matchRecipes(G.craft, G.craftSize, station).filter(
    (r, i, l) => l.findIndex(q => q.out[0] === r.out[0]) === i,
  );
  if (ghost) all.sort((a, b) => (b.out[0] === ghost.r.out[0]) - (a.out[0] === ghost.r.out[0]));
  return all;
}

const made = () => {
  const all = options();
  return all[pick % all.length] || null;
};

function renderMade() {
  const all = options();
  const r = all[pick % all.length];
  $('craftOut').classList.toggle('making', !!work);
  setSlot($('craftOut'), r ? slotHTML({ item: r.out[0], count: r.out[1] }) : '');
  $('craftPick').classList.toggle('hidden', all.length < 2);
  $('pickOf').textContent = `${(pick % all.length) + 1} of ${all.length}`;
  $('craftNote').textContent = r
    ? itemName(r.out[0])
    : ghost
      ? // (any planks will do, and it comes out in that wood)
        `${itemName(ghost.r.out[0]).replace(shapeOf(ghost.r).flat().includes('planks') ? /^Oak / : '', '')}: click a square to fill it in`
      : G.craftSize === 3
        ? 'Press Recipes to see how something is laid out'
        : 'Bigger things need a worktable';
}

for (const [id, step] of [
  ['pickLast', -1],
  ['pickNext', 1],
])
  $(id).onclick = () => {
    const n = options().length;
    pick = (pick + step + n) % n;
    stopWork();
    renderInv();
  };

/** Show a recipe in the empty squares of the grid, in the middle of it. */
export function showRecipe(r) {
  const n = G.craftSize;
  if (!n || !r) {
    ghost = null;
    return;
  }
  const rows = shapeOf(r);
  const w = Math.max(...rows.map(row => row.length));
  if (w > n || rows.length > n) return;
  const [x0, y0] = [(n - w) >> 1, (n - rows.length) >> 1];
  const cells = new Array(n * n).fill(null);
  rows.forEach((row, y) => row.forEach((it, x) => (cells[(y + y0) * n + x + x0] = it || null)));
  ghost = { r, cells };
  pick = 0;
  invTab('items');
  renderInv();
}

/** A click on an empty square that shows what goes in it: one of those, from what they carry. */
function fillIn(i) {
  const want = ghost?.cells[i];
  if (!want || G.craft[i] || G.cursor) return false;
  const k = inPack(want);
  if (k < 0) {
    toast(`You have no ${itemName(want).replace(/ \(.*/, '').toLowerCase()} left`);
    return true;
  }
  G.craft[i] = { ...G.inv[k], count: 1 };
  if (!--G.inv[k].count) G.inv[k] = null;
  return true;
}

/** Take what a recipe uses out of the grid and hand over what it makes: into the inventory, or (shift not held) onto the mouse. False: there's no room. */
function finish(r, shift) {
  const [item, count] = r.out;
  const onMouse = !shift && (!G.cursor || (G.cursor.item === item && G.cursor.count + count <= stackMax(item)));
  if (!onMouse && !canAdd(item, count)) return false;
  for (let i = 0; i < G.craft.length; i++) if (G.craft[i] && --G.craft[i].count <= 0) G.craft[i] = null;
  if (!onMouse) addItem(item, count);
  else if (G.cursor) G.cursor.count += count;
  else G.cursor = { item, count };
  if (r.back) addItem(r.back[0], r.back[1]);
  hooks.did?.('craft');
  G.invDirty = true;
  return true;
}

function takeCraft(shift) {
  if (work) return;
  const r = made();
  if (!r || !hooks.may('craft', r.out[0])) return;
  if (station && G.mode !== 'creative') {
    work = { r, t: 0, many: shift };
    $('craftOut').classList.add('making');
    return;
  }
  let any = false;
  for (let n = 0; n < (shift ? 64 : 1); n++) {
    const q = made();
    if (!q || q.out[0] !== r.out[0] || !hooks.may('craft', q.out[0]) || !finish(q, shift)) break;
    any = true;
  }
  if (any) hooks.hear('place', null, 'wood');
}

function stopWork() {
  work = null;
  $('craftBar').style.width = '0';
  $('craftOut').classList.remove('making');
}

setInterval(() => {
  if (!work) return;
  // (they took something out of the grid)
  if (G.state !== 'inventory' || made() !== work.r) return stopWork();
  const long = WORK[station] || 1.5;
  const was = work.t;
  work.t += 0.05;
  if (Math.floor(was / 0.45) !== Math.floor(work.t / 0.45) || !was) {
    if (station === 'dye_vat') hooks.hear('drip');
    else hooks.hear('place', null, TOOL_SOUND[station] || 'wood');
  }
  $('craftBar').style.width = `${Math.min(100, (work.t / long) * 100)}%`;
  if (work.t < long) return;
  const { r, many } = work;
  stopWork();
  if (!finish(r, many)) toast(packSlots() ? 'Your backpack is full' : 'No room: a pouch or a backpack carries more');
  else if (many && made() === r && hooks.may('craft', r.out[0])) work = { r, t: 0, many };
  renderInv();
}, 50);

function clickSlot(arr, i, button, shift) {
  const s = arr[i];
  if (shift && s) {
    if (arr === G.inv && G.box) {
      // shift-click moves things between you and an open chest
      const max = stackMax(s.item);
      const slots = [...G.box.keys()].sort((a, b) => !!boxRules?.[b]?.first - !!boxRules?.[a]?.first);
      for (const j of slots) {
        if (!s.count) break;
        const t = G.box[j];
        if (t && t.item === s.item && t.count < max && boxTakes(j, s.item)) {
          pour(s, t, Math.min(s.count, max - t.count));
        }
      }
      for (const j of slots)
        if (s.count && !G.box[j] && boxTakes(j, s.item)) {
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
      const { item, count, ...keep } = s;
      const left = takeIn(item, count, keep);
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
  if (!d) {
    // outside the window: throw what's on the mouse, all of it, or one with the right button
    if (e.target !== e.currentTarget || !G.cursor || ![0, 2].includes(e.button) || !hooks.may('drop')) return;
    e.preventDefault();
    toss(G.cursor, e.button === 2 ? 1 : G.cursor.count);
    if (!G.cursor.count) G.cursor = null;
    renderInv();
    return;
  }
  e.preventDefault();
  const c = d.dataset.c;
  if (c === 'inv') clickSlot(G.inv, +d.dataset.i, e.button, e.shiftKey);
  else if (c === 'craft') {
    if (!fillIn(+d.dataset.i)) clickSlot(G.craft, +d.dataset.i, e.button, e.shiftKey);
  } else if (c === 'box' && G.box) clickSlot(G.box, +d.dataset.i, e.button, e.shiftKey);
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
    if (e.code === 'Escape' && !e.repeat && !['playing', 'paused', 'title', 'dead', 'down'].includes(G.state))
      escDown = true;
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
    'down',
    'invScreen',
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

// With somebody else in the world you're down for a minute first, and a bandage gets you up again.
const DOWN = 60; // seconds

let downed = null; // { why, until }

function fall(why) {
  downed = { why, until: performance.now() + DOWN * 1000 };
  G.state = 'down';
  keys.clear();
  mouse.left = mouse.right = false;
  if (document.pointerLockElement) document.exitPointerLock();
  showScreen('down');
}

setInterval(() => {
  if (G.state !== 'down') return;
  const left = Math.ceil((downed.until - performance.now()) / 1000);
  $('downLeft').textContent = `${Math.max(0, left)} seconds left.`;
  if (left <= 0 || !net.others.size) die(downed.why);
}, 200);

$('giveUpBtn').onclick = () => die(downed.why);

/** Somebody has put a bandage on you. */
export function helped(name) {
  if (G.state !== 'down') return;
  Object.assign(player, { health: 6, bleed: 0, burn: 0, air: 10, poison: 0, fallPeak: null });
  player.hunger = Math.max(4, player.hunger);
  player.thirst = Math.max(4, player.thirst);
  resume();
  toast(`${name} got you back on your feet`);
}

export function die(why) {
  if (G.state !== 'down' && G.online && net.others.size) {
    fall(why);
    return;
  }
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

// The Recipes button of the worktable and the workbenches: what can be made there, each drawn as it's laid out.
// Recipes that differ only in which kind of an ingredient they take (planks from any log) share one card whose icons
// take turns.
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

/** One card for each thing made on the worktable (null) or a bench, with every recipe that makes it in that shape. */
function recipeCards(bench) {
  const groups = new Map();
  RECIPES.forEach((r, n) => {
    if (!ITEMS[r.out[0]] || (r.station || null) !== bench) return;
    const rows = r.shapeless ? [[...r.shapeless].sort()] : shapeOf(r);
    const w = Math.max(...rows.map(row => row.length));
    const cells = rows.flatMap(row => [...row, ...Array(w - row.length).fill(null)]).map(x => x ?? null);
    const key = [
      r.out[0],
      r.out[1],
      r.shapeless ? 'any' : w + 'x' + rows.length,
      cells.map(c => (c ? 1 : 0)).join(''),
    ].join('|');
    const g = groups.get(key);
    if (g) {
      g.all.push(n);
      cells.forEach((c, i) => {
        if (c && !g.cells[i].includes(c)) g.cells[i].push(c);
      });
    } else
      groups.set(key, { out: r.out, shapeless: !!r.shapeless, w, cells: cells.map(c => (c ? [c] : [])), all: [n] });
  });
  const able = new Map([...groups.values()].map(g => [g, g.all.some(n => can(RECIPES[n]))]));
  return [...groups.values()]
    .map(g => ({ ...g, able: able.get(g) }))
    .sort((a, b) => b.able - a.able || itemName(a.out[0]).localeCompare(itemName(b.out[0])));
}

/** Whether they carry (or have in the grid) all that a recipe takes. */
function can(r) {
  const have = [...usableSlots().map(i => G.inv[i]), ...(G.craft || [])].filter(Boolean).map(s => ({ ...s }));
  return shapeOf(r)
    .flat()
    .filter(Boolean)
    .every(want => {
      const s = have.find(h => h.count && fits(want, h.item));
      if (s) s.count--;
      return !!s;
    });
}

const cardsHTML = cards =>
  cards
    .map(c => {
      const ing = [...new Set(c.cells.flat())];
      const kinds = c.cells.some(v => v.length > 1);
      const grid =
        c.shapeless && c.cells.length > 1
          ? `<div class="rless">${c.cells.map(cellHTML).join('<span class="plus">+</span>')}</div>`
          : `<div class="rgrid" style="grid-template-columns:repeat(${c.w},34px)">${c.cells.map(cellHTML).join('')}</div>`;
      const note = [c.shapeless && c.cells.length > 1 ? 'any arrangement' : '', kinds ? 'any kind works' : '']
        .filter(Boolean)
        .join(' · ');
      const q = [c.out[0], itemName(c.out[0]), ...ing, ...ing.map(itemName)].join(' ').toLowerCase().replace(/_/g, ' ');
      return `<div class="rcard layIt${c.able ? '' : ' cant'}" data-q="${esc(q)}" data-r="${c.all.join()}" role="button" tabindex="0"><div class="rhead"><span class="rname">${esc(itemName(c.out[0]))}</span>${note ? `<span class="rnote">${note}</span>` : ''}</div>
      <div class="rbody">${grid}<span class="rarrow">→</span><span class="rout"><img alt="" src="${icon(c.out[0])}">${c.out[1] > 1 ? '×' + c.out[1] : ''}</span></div></div>`;
    })
    .join('');

function cellHTML(variants) {
  if (!variants.length) return '<i></i>';
  const names = variants.map(itemName).join(' or ');
  return `<i title="${esc(names)}"><img alt="${esc(names)}" src="${icon(variants[0])}"${variants.length > 1 ? ` data-v="${esc(variants.join(','))}"` : ''}></i>`;
}

function buildRecipes() {
  $('recipeList').innerHTML =
    '<div class="rsec"><h3>Pick something to make</h3><p class="small">It shows you what goes in each square. What you have everything for comes first.</p></div>' +
    cardsHTML(recipeCards(station)) +
    '<p class="rnone hidden">No recipes match.</p>';
  filterRecipes();
}

$('recipeList').addEventListener('click', e => {
  const c = e.target.closest('.rcard.layIt');
  if (!c) return;
  const all = c.dataset.r.split(',').map(n => RECIPES[n]);
  showRecipe(all.find(can) || all[0]);
});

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

/** What the inventory screen shows: 'items' (what you wear and carry), 'recipes' (at a table or a bench), or in creative 'palette' (one page of all the items). The hotbar stays under the first and the last. */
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
    buildRecipes();
    $('recipeSearch').focus();
  }
}

document.querySelectorAll('.inv-tabs [data-inv]').forEach(b => {
  b.onclick = () => invTab(b.dataset.inv);
});

$('boxRecipes').onclick = () => invTab(tab === 'recipes' ? 'items' : 'recipes');
hooks.shutInventory = closeInventory;
$('boxClose').onclick = () => closeInventory();
$('recipeSearch').oninput = filterRecipes;

// ingredients that come in kinds take turns, once a second
setInterval(() => {
  if (!$('invCard').classList.contains('showRecipes') || $('invScreen').classList.contains('hidden')) return;
  for (const img of document.querySelectorAll('#recipeList img[data-v]')) {
    const v = img.dataset.v.split(',');
    const k = ((+img.dataset.k || 0) + 1) % v.length;
    img.dataset.k = String(k);
    img.src = icon(v[k]);
  }
}, 1000);

// ----- workstations: right-click a sawbench, mason's bench, carpenter's bench, anvil, quern or dye vat to make what
// it makes. (A furnace or a kiln is a box with slots: kitchen.py) -----
let station = null;

export function openStation(id) {
  openInventory(3, false, id);
}

hooks.openStation = openStation;
hooks.showRecipe = showRecipe;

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

hooks.locking = on => {
  if (!on !== $('locking').hidden)
    toast(on ? "What you place now can't be broken by others" : 'What you place now can be broken');
  $('locking').hidden = !on;
};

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
    if (e.code === 'KeyE' && hooks.may('pack')) openInventory(2);
    if (e.code === 'KeyQ' && hooks.may('drop')) throwHeld(e.ctrlKey || e.metaKey);
    if (e.code === 'KeyN') nameTarget();
    if (e.code === 'KeyK' && !e.repeat && !G.rules && !G.away) hooks.lockPlacing(!G.locking);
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
  } else if (G.state === 'inventory' && (e.code === 'KeyE' || e.code === 'Escape')) closeInventory();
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
