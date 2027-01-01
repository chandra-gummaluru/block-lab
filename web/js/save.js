// The title screen, entering a world, and saving. Worlds are kept by the server (in the worlds folder); this
// browser saves only its player's own things there: where you are, your inventory and how you're doing.
import { G, emptyEquip } from './state.js';
import './ui.js'; // load order: the module before this one runs first
import {
  DEFAULT_SETTINGS,
  HEIGHT,
  ITEMS,
  SOLID,
  blockAtPos,
  cap,
  chunks,
  hooks,
  limitRecipes,
  settings,
} from './engine.js';
import { buildSpiral, dirtyQueue, disposeChunk } from './meshing.js';
import { lights } from './render.js';
import { initAudio } from './weather.js';
import { FRESH_STATS, player } from './player.js';
import { animals, removeAnimal } from './animals.js';
import { clearWild } from './critters.js';
import { clearBoxes } from './boxes.js';
import { icon } from './icons.js';
import { clearMaps } from './maps.js';
import { endFishing, fishing, mouse } from './interaction.js';
import { $, TABS, forceWeather, lockPointer, pageOf, showScreen, toast } from './ui.js';
import { consoleOpen } from './scripting.js';
// net.js loads after this module; its exports are used only inside functions here
import { freshTitle, joinShared, net, send } from './net.js';
import { forget, renderStaff, staffEvent } from './staff.js';

export const SETTING_LABELS = {
  weather: 'Weather',
  animals: 'Animals',
  predators: 'Predators',
  hunger: 'Hunger',
  thirst: 'Thirst',
  temperature: 'Temperature',
  fatigue: 'Sleep',
  spoilage: 'Food spoils',
  injuries: 'Injuries',
  durability: 'Tool wear',
  daylight: 'Day/night cycle',
  fallDamage: 'Fall damage',
  oreGrowth: 'Ore grows back',
  treesFall: 'Storms fell trees',
};

// how fast food, water and energy go down
export const NEEDS = [
  [1 / 4, '1/4'],
  [1 / 3, '1/3'],
  [1 / 2, '1/2'],
  [1, 'Normal'],
  [3 / 2, '1.5×'],
  [2, '2×'],
];
/** The one of those that a rate is. */
export const needsOf = v => NEEDS.reduce((a, b) => (Math.abs(b[0] - v) < Math.abs(a[0] - v) ? b : a))[0];

const SEASONS = {
  cycle: 'they pass',
  spring: 'always spring',
  summer: 'always summer',
  fall: 'always fall',
  winter: 'always winter',
  none: 'off',
};

export function applySetting(k, v) {
  settings[k] = v;
  G.lastBars = '';
  if (G.online) send({ t: 'admin', op: 'settings', value: { [k]: v } }); // the world's settings live on the server
  if (k === 'animals' && !v) for (const a of [...animals]) removeAnimal(a);
  if (k === 'predators' && !v) for (const a of animals.filter(a => a.sp.predator)) removeAnimal(a);
  if (k === 'weather' && !v) forceWeather('clear');
}

function renderToggles(el, obj, live) {
  el.innerHTML = '';
  for (const [k, label] of Object.entries(SETTING_LABELS)) {
    const b = document.createElement('button');
    b.className = 'toggle';
    b.setAttribute('aria-pressed', obj[k] ? 'true' : 'false');
    b.textContent = `${label}: ${obj[k] ? 'on' : 'off'}`;
    b.onclick = () => {
      if (live) applySetting(k, !obj[k]);
      else obj[k] = !obj[k];
      renderToggles(el, obj, live);
    };
    el.appendChild(b);
  }
  // these aren't just on or off: each click is the next choice
  const n = document.createElement('button');
  const i = NEEDS.findIndex(([v]) => v === needsOf(obj.needs || 1));
  n.className = 'toggle';
  n.setAttribute('aria-pressed', 'true');
  n.textContent = `Food, water, energy go down: ${NEEDS[i][1].toLowerCase()}${i < 3 ? ' speed' : ''}`;
  n.onclick = () => {
    const next = NEEDS[(i + 1) % NEEDS.length][0];
    if (live) applySetting('needs', next);
    else obj.needs = next;
    renderToggles(el, obj, live);
  };
  el.appendChild(n);
  const b = document.createElement('button');
  const all = Object.keys(SEASONS);
  b.className = 'toggle';
  b.setAttribute('aria-pressed', obj.season === 'none' ? 'false' : 'true');
  b.textContent = `Seasons: ${SEASONS[obj.season] || SEASONS.cycle}`;
  b.onclick = () => {
    const next = all[(all.indexOf(obj.season) + 1) % all.length];
    if (live) applySetting('season', next);
    else obj.season = next;
    renderToggles(el, obj, live);
  };
  el.appendChild(b);
}

// ----- your own things, saved with the world on the server -----
function playerState() {
  const p = player;
  return {
    told: G.told || [],
    pos: [+p.pos.x.toFixed(2), +p.pos.y.toFixed(2), +p.pos.z.toFixed(2)],
    inv: G.inv,
    equip: G.equip,
    spawn: G.spawn,
    p: {
      x: p.pos.x,
      y: p.pos.y,
      z: p.pos.z,
      yaw: p.yaw,
      pitch: p.pitch,
      health: p.health,
      hunger: p.hunger,
      flying: p.flying,
      thirst: p.thirst,
      energy: p.energy,
      bodyTemp: p.bodyTemp,
      poison: p.poison,
      bleed: p.bleed,
      burn: p.burn,
    },
  };
}

export function save() {
  if (!G.online || G.state === 'title') return;
  send({ t: 'state', data: playerState() });
}

export function seedFrom(str) {
  if (!str) return null; // the server picks one
  if (/^-?\d+$/.test(str)) return parseInt(str, 10) | 0;
  let h = 7;
  for (const ch of str) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return h | 0;
}

// ----- leaving and entering worlds -----
export function clearWorld() {
  if (G.away) {
    Object.assign(settings, G.away.settings);
    limitRecipes();
    G.away = null;
  }
  clearWild();
  clearBoxes();
  clearMaps();
  // what was said in it stays in it
  $('chatLog').replaceChildren();
  $('chatLog').classList.remove('open');
  $('chatInput').value = '';
  $('chatInput').classList.add('hidden');
  hooks.worldCleared?.();
  for (const ch of [...chunks.values()]) disposeChunk(ch);
  for (const a of [...animals]) removeAnimal(a);
  chunks.clear();
  dirtyQueue.clear();
  G.control = null;
  G.mining = null;
  G.target = null;
  G.targetAnimal = null;
  if (fishing.active) endFishing();
  G.animalIds = 0;
  G.regenT = G.starveT = G.drownT = 0;
  G.prevAttack = false;
  lights.clear();
  G.survT = 0;
  G.nightSpawnT = 0;
  Object.assign(mouse, {
    left: false,
    right: false,
    placeCd: 0,
    breakCd: 0,
    attackCd: 0,
    clicked: false,
    wasUse: false,
  });
  Object.assign(player, {
    onGround: false,
    hitWall: false,
    inWater: false,
    headInWater: false,
    sprinting: false,
    moving: false,
  });
}

/** The server welcomed us into a world: put the player where they were (or at the spawn point) and start playing. */
export function enterWorld(you, spawn) {
  G.inv = you?.inv || new Array(36).fill(null);
  G.selected = 0;
  G.cursor = null;
  G.equip = { ...emptyEquip(), ...(you?.equip || {}) };
  // saved before backpacks existed: things beyond the hotbar stay reachable, in a backpack
  if (!G.equip.back && G.inv.some((s, i) => i >= 9 && s)) G.equip.back = { item: 'backpack', count: 1 };
  // most things are made at a worktable, so new players start with one
  if (!you?.inv && G.mode === 'survival') G.inv[0] = { item: 'crafting_table', count: 1 };
  Object.assign(player, {
    ...FRESH_STATS,
    health: 20,
    hunger: 20,
    air: 10,
    exhaustion: 0,
    fallPeak: null,
    flying: false,
    yaw: 0,
    pitch: 0,
  });
  player.vel.set(0, 0, 0);
  const p = you?.p;
  if (p) {
    player.pos.set(p.x, p.y, p.z);
    Object.assign(player, {
      yaw: p.yaw,
      pitch: p.pitch,
      health: p.health,
      hunger: p.hunger,
      flying: !!p.flying && G.mode === 'creative',
    });
    for (const k of ['thirst', 'energy', 'bodyTemp', 'poison', 'bleed', 'burn'])
      if (p[k] !== undefined) player[k] = p[k];
    G.spawn = you.spawn || spawn;
  } else {
    G.spawn = spawn;
    player.pos.set(...spawn);
    G.safeSpawn = true;
  }
  player.prev.copy(player.pos);
  player.prevYaw = player.yaw;
  buildSpiral();
  G.invDirty = true;
  G.lastBars = '';
  G.acc = 0;
  $('palette').innerHTML = '';
  showScreen(null);
  G.state = consoleOpen ? 'console' : 'playing';
  initAudio();
  if (!consoleOpen) lockPointer();
  G.told = you?.told || [];
  hooks.entered?.();
  toast(
    G.mode === 'creative'
      ? 'Creative mode: press E for every item, F to fly'
      : settings.worldType === 'normal'
        ? 'Punch a tree to get started'
        : `${cap(settings.worldType)} world`,
  );
}

/** A new player's spawn point is on the ground, but a tree may stand there: once the chunk arrives, step up into the open. */
export function settleSpawn(ch) {
  if (!G.safeSpawn || ch.cx !== Math.floor(player.pos.x) >> 4 || ch.cz !== Math.floor(player.pos.z) >> 4) return;
  G.safeSpawn = false;
  let y = Math.floor(player.pos.y);
  while (
    y < HEIGHT - 2 &&
    (SOLID[blockAtPos(player.pos.x, y, player.pos.z)] || SOLID[blockAtPos(player.pos.x, y + 1, player.pos.z)])
  )
    y++;
  player.pos.y = y;
  player.prev.copy(player.pos);
  G.spawn = [player.pos.x, y, player.pos.z];
}

/** Back to the title screen (the world keeps running on the server; playing alone, it's saved and closed). */
export function quitToTitle() {
  // (which the server knows nothing of)
  save();
  const tutorial = !!G.away;
  if (tutorial) {
    hooks.keepPlace?.();
    net.requested.clear();
  } else if (net.single) send({ t: 'close' });
  else send({ t: 'leave' });
  G.online = false;
  clearWorld();
  G.state = 'title';
  showScreen('title');
  if (tutorial && net.missed) freshTitle();
  else renderTitle();
}

// ----- the title screen -----
export const newWorldSettings = { ...DEFAULT_SETTINGS };
const MODS_KEY = 'blocklab.mods';

// the mods new worlds get (chosen on the Mods screen; until you choose, all but the examples)
export function enabledMods() {
  const mods = net.lobby?.mods || [];
  const all = mods.map(m => m.id);
  try {
    const v = JSON.parse(localStorage.getItem(MODS_KEY));
    // (a choice from when more of the game was mods doesn't count)
    if (Array.isArray(v) && v.every(id => all.includes(id))) return v;
  } catch (e) {
    /* none saved */
  }
  return mods.filter(m => !m.example).map(m => m.id);
}

const setEnabledMods = ids => {
  try {
    localStorage.setItem(MODS_KEY, JSON.stringify(ids));
  } catch (e) {
    /* storage blocked */
  }
};

export const button = (label, cls, fn) => {
  const b = document.createElement('button');
  b.textContent = label;
  if (cls) b.className = cls;
  b.onclick = fn;
  return b;
};

// Pixel-art pictures for the menu buttons, one character per pixel ('.' is empty)
export const pix = (rows, pal) => {
  const w = Math.max(...rows.map(r => r.length));
  const h = rows.length;
  let rects = '';
  rows.forEach((r, y) => {
    for (let x = 0; x < r.length; x++)
      if (pal[r[x]]) rects += `<rect x="${x}" y="${y}" width="1" height="1" fill="${pal[r[x]]}"/>`;
  });
  return `<svg class="mi" viewBox="0 0 ${w} ${h}" width="${w * 3}" height="${h * 3}" aria-hidden="true" shape-rendering="crispEdges">${rects}</svg>`;
};

export function renderTitle() {
  const L = net.lobby;
  const btns = $('titleBtns');
  btns.innerHTML = '';
  $('titleMsg').textContent = net.kickedMsg || '';
  net.kickedMsg = '';
  if (!L) {
    $('titleMsg').textContent = 'Connecting to BlockLab…';
    return;
  }
  $('hostJoin').classList.toggle('hidden', L.single || !!L.course);
  $('course').classList.toggle('hidden', !L.course);
  $('courseSub').classList.toggle('hidden', !L.course);
  if (L.course) {
    renderCourse();
    return;
  }
  if (!L.single) {
    // hosting: one shared world to join
    $('hostWorld').textContent = L.world || 'the shared world';
    $('hostPlayers').textContent = L.players?.length
      ? `Playing now: ${L.players.join(', ')}`
      : 'Nobody is playing yet.';
    if (!$('joinName').value)
      try {
        $('joinName').value = localStorage.getItem('blocklab.name') || '';
      } catch (e) {
        /* storage blocked */
      }
    btns.appendChild(button('Join', 'primary', () => joinShared($('joinName').value.trim() || 'Player')));
    btns.appendChild(button('Tutorial', '', () => hooks.startTutorial()));
    return;
  }
  btns.appendChild(button('New world', 'primary', openCreate));
  btns.appendChild(button('Open world', '', openWorlds));
  btns.appendChild(button('Tutorial', '', () => hooks.startTutorial()));
  btns.appendChild(button('Mods', '', () => openModsScreen()));
  if (!$('worldsScreen').classList.contains('hidden')) renderWorlds(); // the list changed (a world was deleted)
}

// ----- the Open a world screen: saved worlds, or a world file -----
function renderWorlds() {
  const worlds = net.lobby?.worlds || [];
  const list = $('worldList');
  list.innerHTML = '';
  if (!worlds.length) {
    const p = document.createElement('p');
    p.className = 'small';
    p.textContent = 'No saved worlds yet.';
    list.appendChild(p);
  }
  for (const w of worlds) {
    const row = document.createElement('div');
    row.className = 'worldRow';
    const name = document.createElement('span');
    name.className = 'wname';
    name.textContent = w.name;
    const info = document.createElement('span');
    info.className = 'dim';
    info.textContent = w.mode + (w.worldType !== 'normal' ? ', ' + w.worldType : '');
    info.title = w.mods.length ? 'Mods: ' + w.mods.join(', ') : 'No mods';
    const del = button('Delete', '', () => {
      if (del.dataset.sure) send({ t: 'delete', name: w.name });
      else {
        del.dataset.sure = '1';
        del.textContent = 'Sure?';
      }
    });
    row.append(
      name,
      info,
      button('Open', '', () => send({ t: 'open', name: w.name })),
      del,
    );
    list.appendChild(row);
  }
  const file = button('Open a world file instead', 'linkish', openWorldFile);
  list.appendChild(file);
}

function openWorlds() {
  renderWorlds();
  showScreen('worldsScreen');
}

$('worldsBack').onclick = () => {
  renderTitle();
  showScreen('title');
};

// ----- the Create a world screen -----
let newWorldMode = 'survival';

function renderCreate() {
  document
    .querySelectorAll('[data-nm]')
    .forEach(b => b.setAttribute('aria-pressed', b.dataset.nm === newWorldMode ? 'true' : 'false'));
  document
    .querySelectorAll('[data-wt]')
    .forEach(b => b.setAttribute('aria-pressed', b.dataset.wt === newWorldSettings.worldType ? 'true' : 'false'));
  renderToggles($('titleToggles'), newWorldSettings, false);
}

function openCreate() {
  renderCreate();
  showScreen('createScreen');
}

document.querySelectorAll('[data-nm]').forEach(
  b =>
    (b.onclick = () => {
      newWorldMode = b.dataset.nm;
      renderCreate();
    }),
);

document.querySelectorAll('[data-wt]').forEach(
  b =>
    (b.onclick = () => {
      newWorldSettings.worldType = b.dataset.wt;
      renderCreate();
    }),
);

$('moreSettings').onclick = () => {
  const open = $('titleToggles').classList.toggle('hidden') === false;
  $('moreSettings').setAttribute('aria-expanded', String(open));
  $('titleCrafts').classList.toggle('hidden', !open);
  if (open)
    $('titleCrafts').replaceChildren(
      el('b', { textContent: "Can't be made" }),
      craftPicker(newWorldSettings.uncraftable, v => (newWorldSettings.uncraftable = v)),
    );
  $('moreSettings').textContent = open ? 'Fewer settings ▾' : 'More settings ▸';
};

$('createBtn').onclick = () =>
  send({
    t: 'create',
    seed: seedFrom($('seedInput').value.trim()),
    mode: newWorldMode,
    settings: { ...newWorldSettings },
    mods: enabledMods(),
  });

$('createBack').onclick = () => {
  renderTitle();
  showScreen('title');
};

$('joinName').onkeydown = e => {
  if (e.code === 'Enter') joinShared($('joinName').value.trim() || 'Player');
};

// ----- the Mods screen: which mods new worlds start with -----
function openModsScreen() {
  const list = $('modList');
  const on = new Set(enabledMods());
  const mods = net.lobby?.mods || [];
  list.innerHTML = '';
  if (!mods.length) list.textContent = 'There are no mods in the mods folder.';
  for (const m of mods) {
    const row = document.createElement('div');
    row.className = 'modRow';
    const b = document.createElement('button');
    b.className = 'toggle';
    const paint = () => {
      b.setAttribute('aria-pressed', on.has(m.id) ? 'true' : 'false');
      b.textContent = on.has(m.id) ? 'On' : 'Off';
    };
    b.onclick = () => {
      if (on.has(m.id)) on.delete(m.id);
      else on.add(m.id);
      setEnabledMods([...on]);
      paint();
    };
    paint();
    const info = document.createElement('div');
    const title = document.createElement('b');
    title.textContent = `${m.name} `;
    const ver = document.createElement('span');
    ver.className = 'dim';
    ver.textContent = `${m.id} ${m.version}`;
    const desc = document.createElement('div');
    desc.className = 'dim';
    desc.textContent = m.description ?? '';
    info.append(title, ver, desc);
    row.append(b, info);
    list.appendChild(row);
  }
  showScreen('modsScreen');
}

$('modsBack').onclick = () => {
  G.state = 'title';
  renderTitle();
  showScreen('title');
};

// ----- world files: open one by pasting it or choosing a file; game.exportWorld() in the console gives this world's
// -----
export function exportWorld() {
  return new Promise(res => {
    net.pending.set('worldFile', m => res(JSON.stringify(m.data)));
    send({ t: 'export' });
  });
}

function openWorldFile() {
  $('wfText').value = '';
  $('wfLoad').classList.toggle('hidden', !net.single);
  $('wfMsg').textContent = 'Paste a world, or open a saved world file.';
  showScreen('worldFile');
}

export function importWorld(text, name = '') {
  const d = JSON.parse(text);
  if (d.format !== 'blocklab-world') throw new Error('That is not a BlockLab world.');
  send({ t: 'import', name, data: d });
}

let wfName = '';

$('wfLoad').onclick = () => {
  try {
    importWorld($('wfText').value, wfName);
  } catch (e) {
    $('wfMsg').textContent = `Could not load: ${e.message}`;
  }
};

$('wfFile').onchange = async e => {
  const f = e.target.files[0];
  if (!f) return;
  $('wfText').value = await f.text();
  wfName = f.name.replace(/\.json$/i, '');
  $('wfMsg').textContent = `Loaded ${f.name}. Press "Load this world" to open it.`;
};

$('wfBack').onclick = () => {
  G.state = 'title';
  showScreen('title');
};

setInterval(() => {
  if (G.state === 'playing' || G.state === 'console') save();
}, 15000);

addEventListener('pagehide', save); // closing the tab keeps what you were carrying

// ----- choosing what can't be made -----
let crafts = null; // [item, name] of everything there's a recipe for, once the server has said
const waiting = [];

export function craftsArrived(items) {
  crafts = items;
  waiting.splice(0).forEach(f => f());
}

/** What can't be made, as a list to search, with a Remove button for each; + Add opens everything else there's a recipe for, to search or go
 *  through page by page. list: the names of those that can't. set(list) when it changes. extra: a button to go beside + Add. */
export function craftPicker(list, set, extra) {
  const not = new Set(list);
  const root = el('div', { className: 'crafts' });
  const nameOf = k => crafts?.find(([i]) => i === k)?.[1] || cap(k.replace(/^.*:/, '').replace(/_/g, ' '));
  const picture = k => (ITEMS[k] ? el('img', { src: icon(k), alt: '' }) : el('i'));
  const byName = (a, b) => nameOf(a).localeCompare(nameOf(b));
  let adding = false;
  let page = '';
  let shown = [];
  const change = (ks, off) => {
    for (const k of ks) not[off ? 'add' : 'delete'](k);
    set([...not]);
    drawList();
    drawFound();
  };
  const look = el('input', { type: 'search', placeholder: 'Search', autocomplete: 'off', oninput: () => drawList() });
  look.setAttribute('aria-label', "Search what can't be made");
  const chosen = el('div', { className: 'craftList' });
  const drawList = () => {
    const q = look.value.trim().toLowerCase();
    const rows = [...not].filter(k => nameOf(k).toLowerCase().includes(q)).sort(byName);
    chosen.replaceChildren(
      ...rows.map(k => {
        const b = button('Remove', '', () => change([k], false));
        b.setAttribute('aria-label', `Remove ${nameOf(k)}`);
        return el(
          'div',
          { className: 'worldRow' },
          picture(k),
          el('span', { className: 'wname', textContent: nameOf(k) }),
          b,
        );
      }),
    );
    if (!rows.length)
      chosen.append(
        el('p', {
          className: 'small',
          textContent: not.size ? 'Nothing on the list by that name.' : 'Everything can be made.',
        }),
      );
    look.hidden = !not.size;
  };
  const find = el('input', {
    type: 'search',
    placeholder: 'Search for something to add',
    autocomplete: 'off',
    oninput: () => drawFound(),
  });
  find.setAttribute('aria-label', 'Search everything that can be made');
  const pages = el('select', {
    onchange: () => {
      page = pages.value;
      drawFound();
    },
  });
  pages.setAttribute('aria-label', 'Kind of thing');
  const found = el('div', { className: 'craftFound' });
  const all = button('Add all of these', '', () => change(shown, true));
  const drawFound = () => {
    const q = find.value.trim().toLowerCase();
    const can = (crafts || []).filter(([k]) => ITEMS[k] && !not.has(k));
    const kinds = new Set(can.map(([k]) => pageOf(k)));
    if (page && !kinds.has(page)) page = '';
    pages.replaceChildren(
      ...['', ...TABS.filter(t => kinds.has(t))].map(t =>
        el('option', { value: t, textContent: t || 'Everything', selected: t === page }),
      ),
    );
    shown = can
      .filter(([k, n]) => n.toLowerCase().includes(q) && (!page || pageOf(k) === page))
      .map(([k]) => k)
      .sort(byName);
    found.replaceChildren(
      ...shown.map(k => {
        const b = button('', 'craftPick', () => change([k], true));
        b.append(picture(k), el('span', { textContent: nameOf(k) }));
        return b;
      }),
    );
    if (!shown.length)
      found.append(el('p', { className: 'small', textContent: crafts ? 'Nothing by that name.' : 'Loading…' }));
    all.textContent = `Add all ${shown.length}`;
    // (not the whole game at one click)
    all.hidden = shown.length < 2 || (!q && !page);
  };
  const adder = el(
    'div',
    { className: 'craftAdd' },
    el('div', { className: 'craftTools' }, find, pages),
    found,
    el('div', { className: 'btns' }, all),
  );
  const open = button('+ Add', 'primary', () => {
    adding = !adding;
    open.textContent = adding ? 'Done' : '+ Add';
    adder.hidden = !adding;
    if (adding) find.focus();
  });
  adder.hidden = true;
  const draw = () => {
    drawList();
    drawFound();
  };
  // (its pictures may have come while something else was open)
  if (!crafts || crafts.some(([k]) => !ITEMS[k])) {
    waiting.push(draw);
    send({ t: 'crafts' });
  }
  draw();
  root.append(look, chosen, adder, el('div', { className: 'btns' }, open, extra || ''));
  return root;
}

// ----- a course server: sign in, then your worlds (students) or every group's copy (staff) -----
export const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  Object.assign(e, props);
  for (const k of kids) if (k != null) e.append(k);
  return e;
};

export const field = (label, input) =>
  el('label', { className: 'field cfield' }, el('span', { textContent: label }), input);
const SESSION_KEY = 'blocklab.session:' + location.pathname; // one per course when several share a site

export function savedSession() {
  try {
    return localStorage.getItem(SESSION_KEY) || null;
  } catch (e) {
    return null;
  }
}

const C = { step: 'email', email: '', staff: false, invite: null, inviteEmail: null };

try {
  const t = new URLSearchParams(location.search).get('invite');
  if (t) C.invite = t;
} catch (e) {
  /* no invite */
}

/** After connecting to a course server: look up the invite in the address, if there is one. */
export function courseHello() {
  if (C.invite && !C.inviteEmail) send({ t: 'inviteInfo', token: C.invite });
}

/** Messages only a course server sends. */
export function courseEvent(msg) {
  if (msg.t === 'session') {
    try {
      localStorage.setItem(SESSION_KEY, msg.token);
    } catch (e) {
      /* storage blocked */
    }
    if (C.invite) {
      C.invite = null;
      history.replaceState(null, '', location.pathname);
    }
    C.step = 'email';
    C.staff = false;
  } else if (msg.t === 'codeSent') {
    const again = C.step === 'code';
    C.step = 'code';
    C.email = msg.email;
    renderTitle();
    if (again) formError('A new code is on its way.', true);
  } else if (msg.t === 'invite') {
    C.inviteEmail = msg.email;
    renderTitle();
  } else if (msg.t === 'groups' || msg.t === 'students') staffEvent(msg);
  else if (msg.t === 'notice') {
    toast(msg.message);
    $('titleMsg').textContent = msg.message;
    staffEvent(msg);
  }
}

// Under the logo: "CSC258 Winter 2027" shows as CSC258 with the term below it.
function courseSubtitle(name) {
  const sub = $('courseSub');
  const m = /^(\S+)\s+(.+)$/.exec(name || '');
  sub.replaceChildren(m ? m[1] : name || '');
  if (m) sub.append(el('small', { textContent: m[2] }));
  document.title = name ? `${name} · BlockLab` : 'BlockLab';
}

export const signOut = () => {
  try {
    localStorage.removeItem(SESSION_KEY);
  } catch (e) {
    /* storage blocked */
  }
  forget();
  send({ t: 'signOut' });
};

function renderCourse() {
  const L = net.lobby;
  const box = $('course');
  const user = L.course.user;
  const staff = !!user && user.role !== 'student';
  box.innerHTML = '';
  box.classList.toggle('hidden', staff);
  if (!staff && !$('courseScreen').classList.contains('hidden')) showScreen('title'); // signed out meanwhile
  courseSubtitle(L.course.name);
  if (!user) return void box.append(C.invite ? inviteForm() : signInForm());
  const worlds = L.course.worlds || [];
  const out = [
    button('Sign out', '', signOut),
    el('div', { className: 'small signedIn', textContent: `Signed in as ${user.email}` }),
  ];
  if (user.role === 'student') {
    $('titleBtns').append(...out);
    const can = L.course.can || {};
    if (!worlds.length)
      box.append(
        el('p', {
          className: 'small',
          textContent: 'No worlds are open yet. Your course staff will open them when a lab starts.',
        }),
      );
    for (const w of worlds)
      box.append(
        el(
          'div',
          { className: 'worldRow' },
          el(
            'span',
            { className: 'wname' },
            w.title,
            el('small', {
              className: 'when',
              textContent: w.mine
                ? 'You made this'
                : w.group
                  ? `Group ${w.group}${w.section ? ` · ${w.section}` : ''}`
                  : 'Not in a group',
            }),
            w.when ? el('small', { className: 'when' + (w.open ? ' open' : ''), textContent: w.when }) : null,
          ),
          w.mine ? button(C.mine === w.id ? 'Close' : 'Manage', '', () => manage(w.id)) : null,
          !w.group
            ? el('span', { className: 'dim', textContent: 'Ask course staff' })
            : w.open
              ? button('Join', 'primary', () => send({ t: 'join', world: w.id }))
              : Object.assign(button('Closed', '', null), { disabled: true, title: w.when || 'Not open right now' }),
        ),
        ...(w.mine && C.mine === w.id ? [myWorld(w, can)] : []),
      );
    if (L.course.tutorial)
      box.append(
        el(
          'div',
          { className: 'worldRow' },
          el(
            'span',
            { className: 'wname' },
            'Tutorial',
            el('small', { className: 'when', textContent: 'How to play, and how to stay alive' }),
          ),
          button('Join', 'primary', () => hooks.startTutorial()),
        ),
      );
    if (can.worlds) box.append(C.making ? newWorldForm() : button('+ New world', 'primary wide', () => making(true)));
    return;
  }
  renderStaff();
}

const manage = id => {
  C.mine = C.mine === id ? null : id;
  C.making = false;
  renderTitle();
};

const making = on => {
  C.making = on;
  C.mine = null;
  renderTitle();
};

/** A student's own new world. */
function newWorldForm() {
  const name = el('input', { placeholder: 'My world', maxLength: 60 });
  const choose = (label, options) => {
    const s = el('select', {}, ...options.map(([v, t]) => el('option', { value: v, textContent: t })));
    s.setAttribute('aria-label', label);
    return s;
  };
  const land = choose('Land', [
    ['normal', 'Normal'],
    ['flat', 'Flat'],
    ['empty', 'Empty'],
  ]);
  const mode = choose('Play in', [
    ['survival', 'Survival'],
    ['creative', 'Creative'],
  ]);
  return el(
    'div',
    { className: 'cform inset' },
    field('Name', name),
    field('Land', land),
    field('Play in', mode),
    formMsg(),
    el(
      'div',
      { className: 'btns' },
      button('Create', 'primary', () => {
        if (!name.value.trim()) return void formError('Give the world a name.');
        C.making = false;
        send({ t: 'worldCreate', title: name.value.trim(), mode: mode.value, settings: { worldType: land.value } });
      }),
      button('Cancel', '', () => making(false)),
    ),
  );
}

/** Who's in a world a student made, and a button to delete it. */
function myWorld(w, can) {
  const me = net.lobby.course.user.email;
  const email = el('input', { placeholder: 'ann.lee@mail.utoronto.ca', type: 'email' });
  const group = el('input', { placeholder: 'g01', maxLength: 40, value: 'g01' });
  const del = button('Delete world', '', () => {
    if (del.dataset.sure) {
      C.mine = null;
      send({ t: 'worldDelete', world: w.id });
    } else {
      del.dataset.sure = '1';
      del.textContent = 'Delete it for everyone?';
    }
  });
  const people = w.groups.flatMap(g => g.members.map(m => [g.id, m]));
  return el(
    'div',
    { className: 'cform inset' },
    el('p', {
      className: 'small',
      textContent: 'Each group has its own copy. Put people in the same group to play together.',
    }),
    ...people.map(([g, m]) =>
      el(
        'div',
        { className: 'worldRow' },
        el('span', { className: 'wname' }, m, el('small', { className: 'when', textContent: `Group ${g}` })),
        can.groups && m !== me ? button('Remove', '', () => send({ t: 'groupRemove', world: w.id, email: m })) : null,
      ),
    ),
    ...(can.groups
      ? [
          field('Email', email),
          field('Group', group),
          formMsg(),
          el(
            'div',
            { className: 'btns' },
            button('Add', 'primary', () => {
              if (!email.value.trim()) return void formError('Write the email they sign in with.');
              send({ t: 'groupSet', world: w.id, email: email.value.trim(), group: group.value.trim() || 'g01' });
            }),
            del,
          ),
        ]
      : [el('div', { className: 'btns' }, del)]),
  );
}

/** What went wrong goes right under the form's button, on a line kept free for it, so nothing moves. It clears as soon as they try again. False if there's no form. */
export function formError(text, good = false) {
  const line = $('course').querySelector('.formMsg');
  if (!line || !line.offsetHeight) return false;
  line.textContent = text;
  line.classList.toggle('good', good);
  return true;
}

const formMsg = () => el('p', { className: 'small formMsg', role: 'status' });
$('course').addEventListener('input', () => formError(''));

$('course').addEventListener(
  'click',
  e => {
    if (e.target.closest('button')) formError('');
  },
  true,
);

$('course').addEventListener(
  'keydown',
  e => {
    if (e.key === 'Enter') formError('');
  },
  true,
);

/** Signing in: students with a code sent to their email, staff with a password. */
function signInForm() {
  const f = el('div', { className: 'cform signIn' });
  const enter = (input, go) => {
    input.onkeydown = e => {
      if (e.key === 'Enter') go();
    };
    return input;
  };
  if (!C.staff && C.step === 'code') {
    const code = el('input', {
      inputMode: 'numeric',
      autocomplete: 'one-time-code',
      maxLength: 6,
      placeholder: '123456',
    });
    const go = () => send({ t: 'codeVerify', email: C.email, code: code.value.trim() });
    f.append(
      el('p', {
        className: 'small',
        textContent: `If ${C.email} is on the course roster, a 6-digit code is on its way. It works for 10 minutes.`,
      }),
      field(
        'Code',
        el(
          'span',
          { className: 'withButton' },
          enter(code, go),
          button('Resend', '', () => send({ t: 'codeRequest', email: C.email })),
        ),
      ),
      button('Sign in', 'primary', go),
      button('Back', 'wide', () => {
        C.step = 'email';
        renderTitle();
      }),
      formMsg(),
    );
    setTimeout(() => code.focus(), 0);
    return f;
  }
  const who = (staff, label) => {
    const b = button(label, 'gtab', () => {
      C.staff = staff;
      renderTitle();
    });
    b.setAttribute('aria-pressed', String(C.staff === staff));
    return b;
  };
  const email = el('input', {
    type: 'email',
    autocomplete: 'username',
    placeholder: 'you@school.edu',
    value: C.email,
    oninput: () => {
      C.email = email.value.trim();
    },
  });
  f.append(
    el('div', { className: 'guide-tabs' }, who(false, 'Student'), who(true, 'Staff')),
    el('p', {
      className: 'small',
      textContent: C.staff
        ? 'Enter your staff email and the password you chose when you set up your account.'
        : "Enter your institutional email, the one on the class register. We'll send a sign-in code to it.",
    }),
    field('Email', email),
  );
  if (C.staff) {
    const pw = el('input', { type: 'password', autocomplete: 'current-password' });
    const go = () => send({ t: 'staffSignIn', email: C.email, password: pw.value });
    enter(email, () => pw.focus());
    f.append(field('Password', enter(pw, go)), button('Sign in', 'primary', go), formMsg());
  } else {
    const go = () => send({ t: 'codeRequest', email: C.email });
    enter(email, go);
    f.append(button('Email me a code', 'primary', go), formMsg());
  }
  return f;
}

function inviteForm() {
  const name = el('input', { autocomplete: 'name', placeholder: 'Your name' });
  const pw = el('input', { type: 'password', autocomplete: 'new-password' });
  const pw2 = el('input', { type: 'password', autocomplete: 'new-password' });
  const go = () => {
    if (pw.value.length < 8) return void formError('Use a password of at least 8 characters.');
    if (pw.value !== pw2.value) return void formError('The two passwords are different.');
    send({ t: 'inviteAccept', token: C.invite, name: name.value.trim(), password: pw.value });
  };
  return el(
    'div',
    { className: 'cform signIn' },
    el('p', {
      className: 'small',
      textContent: C.inviteEmail ? `Set up your staff account for ${C.inviteEmail}.` : 'Checking your invite…',
    }),
    field('Name', name),
    field('Password', pw),
    field('Password again', pw2),
    button('Create account', 'primary', go),
    formMsg(),
  );
}
