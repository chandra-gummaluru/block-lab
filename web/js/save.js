// The title screen, entering a world, and saving. Worlds are kept by the server (in the worlds folder); this
// browser saves only its player's own things there: where you are, your inventory and how you're doing.
import { G, emptyEquip } from './state.js';
import './ui.js';   // load order: the module before this one runs first
import { DEFAULT_SETTINGS, HEIGHT, SOLID, blockAtPos, cap, chunks, getChunk, hooks, settings } from './engine.js';
import { PACK_COLS as COLS, PACK_KEY, S, builtinCount, loadPackFromURL, packName, resetTextures, sheetFromAtlas, textureGuide } from './textures.js';
import { buildSpiral, dirtyQueue, disposeChunk } from './meshing.js';
import { lights } from './render.js';
import { initAudio } from './weather.js';
import { FRESH_STATS, player } from './player.js';
import { animals, removeAnimal } from './animals.js';
import { clearWild } from './critters.js';
import { clearBoxes } from './boxes.js';
import { clearMaps } from './maps.js';
import { endFishing, fishing, mouse } from './interaction.js';
import { $, forceWeather, lockPointer, pause, showScreen, toast } from './ui.js';
import { consoleOpen, openConsole } from './scripting.js';
// net.js loads after this module; its exports are used only inside functions here
import { ask, freshTitle, joinShared, net, send } from './net.js';
import { forget, renderStaff, staffEvent } from './staff.js';

export const SETTING_LABELS = { weather: 'Weather', animals: 'Animals', predators: 'Predators', hunger: 'Hunger', thirst: 'Thirst', temperature: 'Temperature', fatigue: 'Sleep', spoilage: 'Food spoils', injuries: 'Injuries', durability: 'Tool wear', daylight: 'Day/night cycle', fallDamage: 'Fall damage', oreGrowth: 'Ore grows back' };
export function applySetting(k, v) {
  settings[k] = v; G.lastBars = '';
  if (G.online) send({ t: 'admin', op: 'settings', value: { [k]: v } });   // the world's settings live on the server
  if (k === 'animals' && !v) for (const a of [...animals]) removeAnimal(a);
  if (k === 'predators' && !v) for (const a of animals.filter(a => a.sp.predator)) removeAnimal(a);
  if (k === 'weather' && !v) forceWeather('clear');
}
export function renderToggles(el, obj, live) {
  el.innerHTML = '';
  for (const [k, label] of Object.entries(SETTING_LABELS)) {
    const b = document.createElement('button');
    b.className = 'toggle'; b.setAttribute('aria-pressed', obj[k] ? 'true' : 'false'); b.textContent = `${label}: ${obj[k] ? 'on' : 'off'}`;
    b.onclick = () => { if (live) applySetting(k, !obj[k]); else obj[k] = !obj[k]; renderToggles(el, obj, live); };
    el.appendChild(b);
  }
}

// ----- your own things, saved with the world on the server -----
export function playerState() {
  const p = player;
  return { told: G.told || [], pos: [+p.pos.x.toFixed(2), +p.pos.y.toFixed(2), +p.pos.z.toFixed(2)], inv: G.inv, equip: G.equip, spawn: G.spawn,
    p: { x: p.pos.x, y: p.pos.y, z: p.pos.z, yaw: p.yaw, pitch: p.pitch, health: p.health, hunger: p.hunger, flying: p.flying,
      thirst: p.thirst, energy: p.energy, bodyTemp: p.bodyTemp, poison: p.poison, bleed: p.bleed } };
}
export function save() {
  if (!G.online || G.state === 'title') return;
  send({ t: 'state', data: playerState() });
}
export function seedFrom(str) {
  if (!str) return null;   // the server picks one
  if (/^-?\d+$/.test(str)) return parseInt(str, 10) | 0;
  let h = 7; for (const ch of str) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return h | 0;
}

// ----- leaving and entering worlds -----
export function clearWorld() {
  if (G.away) { Object.assign(settings, G.away.settings); G.away = null; }
  clearWild(); clearBoxes(); clearMaps();
  $('chatLog').replaceChildren(); $('chatLog').classList.remove('open'); $('chatInput').value = ''; $('chatInput').classList.add('hidden');      // what was said in it stays in it
  hooks.worldCleared?.();
  for (const ch of [...chunks.values()]) disposeChunk(ch); for (const a of [...animals]) removeAnimal(a);
  chunks.clear(); dirtyQueue.clear(); G.control = null; G.mining = null; G.target = null; G.targetAnimal = null;
  if (fishing.active) endFishing();
  G.animalIds = 0; G.regenT = G.starveT = G.drownT = 0; G.prevAttack = false; lights.clear(); G.survT = 0; G.nightSpawnT = 0;
  Object.assign(mouse, { left: false, right: false, placeCd: 0, breakCd: 0, attackCd: 0, clicked: false, wasUse: false });
  Object.assign(player, { onGround: false, hitWall: false, inWater: false, headInWater: false, sprinting: false, moving: false });
}
/** The server welcomed us into a world: put the player where they were (or at the spawn point) and start playing. */
export function enterWorld(you, spawn, world) {
  G.inv = you?.inv || new Array(36).fill(null); G.selected = 0; G.cursor = null;
  G.equip = { ...emptyEquip(), ...(you?.equip || {}) };
  // saved before backpacks existed: things beyond the hotbar stay reachable, in a backpack
  if (!G.equip.back && G.inv.some((s, i) => i >= 9 && s)) G.equip.back = { item: 'backpack', count: 1 };
  if (!you?.inv && G.mode === 'survival') G.inv[0] = { item: 'crafting_table', count: 1 };   // crafting only happens at a table, so new players start with one
  Object.assign(player, { ...FRESH_STATS, health: 20, hunger: 20, air: 10, exhaustion: 0, fallPeak: null, flying: false, yaw: 0, pitch: 0 });
  player.vel.set(0, 0, 0);
  const p = you?.p;
  if (p) {
    player.pos.set(p.x, p.y, p.z);
    Object.assign(player, { yaw: p.yaw, pitch: p.pitch, health: p.health, hunger: p.hunger, flying: !!p.flying && G.mode === 'creative' });
    for (const k of ['thirst', 'energy', 'bodyTemp', 'poison', 'bleed']) if (p[k] !== undefined) player[k] = p[k];
    G.spawn = you.spawn || spawn;
  } else { G.spawn = spawn; player.pos.set(...spawn); G.safeSpawn = true; }
  player.prev.copy(player.pos); player.prevYaw = player.yaw;
  buildSpiral(); G.invDirty = true; G.lastBars = ''; G.acc = 0;
  $('palette').innerHTML = '';
  showScreen(null); G.state = consoleOpen ? 'console' : 'playing'; initAudio(); if (!consoleOpen) lockPointer();
  G.told = you?.told || [];
  hooks.entered?.(); toast(G.mode === 'creative' ? 'Creative mode: press E for every item, F to fly' : settings.worldType === 'normal' ? 'Punch a tree to get started' : `${cap(settings.worldType)} world`);
}
/** A new player's spawn point is on the ground, but a tree may stand there: once the chunk arrives, step up into the open. */
export function settleSpawn(ch) {
  if (!G.safeSpawn || ch.cx !== Math.floor(player.pos.x) >> 4 || ch.cz !== Math.floor(player.pos.z) >> 4) return;
  G.safeSpawn = false;
  let y = Math.floor(player.pos.y);
  while (y < HEIGHT - 2 && (SOLID[blockAtPos(player.pos.x, y, player.pos.z)] || SOLID[blockAtPos(player.pos.x, y + 1, player.pos.z)])) y++;
  player.pos.y = y; player.prev.copy(player.pos); G.spawn = [player.pos.x, y, player.pos.z];
}
/** Back to the title screen (the world keeps running on the server; playing alone, it's saved and closed). */
export function quitToTitle() {
  save(); const tutorial = !!G.away;      // (which the server knows nothing of)
  if (tutorial) net.requested.clear(); else if (net.single) send({ t: 'close' }); else send({ t: 'leave' });
  G.online = false; clearWorld(); G.state = 'title'; showScreen('title'); if (tutorial && net.missed) freshTitle(); else renderTitle();
}

// ----- the title screen -----
export const newWorldSettings = { ...DEFAULT_SETTINGS };
const MODS_KEY = 'blocklab.mods';
export function enabledMods() {   // the mods new worlds get (chosen on the Mods screen; until you choose, all but the examples)
  const mods = net.lobby?.mods || [], all = mods.map(m => m.id);
  try { const v = JSON.parse(localStorage.getItem(MODS_KEY)); if (Array.isArray(v)) return v.filter(id => all.includes(id)); } catch (e) { /* none saved */ }
  return mods.filter(m => !m.example).map(m => m.id);
}
const setEnabledMods = ids => { try { localStorage.setItem(MODS_KEY, JSON.stringify(ids)); } catch (e) { /* storage blocked */ } };
export const button = (label, cls, fn) => { const b = document.createElement('button'); b.textContent = label; if (cls) b.className = cls; b.onclick = fn; return b; };
// Pixel-art pictures for the menu buttons, one character per pixel ('.' is empty)
export const pix = (rows, pal) => {
  const w = Math.max(...rows.map(r => r.length)), h = rows.length; let rects = '';
  rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) if (pal[r[x]]) rects += `<rect x="${x}" y="${y}" width="1" height="1" fill="${pal[r[x]]}"/>`; });
  return `<svg class="mi" viewBox="0 0 ${w} ${h}" width="${w * 3}" height="${h * 3}" aria-hidden="true" shape-rendering="crispEdges">${rects}</svg>`;
};
const INK = '#1d2a3a';
const MENU_ICONS = {
  newWorld: pix([   // a grass block with a sparkle
    '...........Y..', '..........YWY.', 'OOOOOOOOOO.Y..', 'OGGgGGGgGO....', 'OggggggggO....', 'OgdggdgdgO....', 'OddddddddO....',
    'OddkddddkO....', 'OddddddddO....', 'OdkdddkddO....', 'OddddddddO....', 'OOOOOOOOOO....'],
    { O: INK, G: '#8fd45e', g: '#6cc04a', d: '#9a6a44', k: '#7a5234', Y: '#ffffff', W: INK }),
  openWorld: pix([   // a chest, where saved worlds are kept
    '..............', '.OOOOOOOOOOOO.', '.OhhhhhhhhhhO.', '.OwwwwwwwwwwO.', '.OwwwwwwwwwwO.', '.OOOOOYYOOOOO.',
    '.OwwwwYyw wwO.'.replace(' ', 'w'), '.OwwwwwwwwwwO.', '.OkwwwwwwwwkO.', '.OwwwwwwwwwwO.', '.OOOOOOOOOOOO.'],
    { O: INK, h: '#d9a873', w: '#b5824f', k: '#8a5e36', Y: '#ffb703', y: '#c98a00' }),
  mods: pix([   // a puzzle piece
    '.....OOO.....', '....OpppO....', '..OOOpppOOO..', '..OppppppPO..', '..OpppppppOO.', '..OppppppppPO',
    '..OpppppppOO.', '..OppppppPO..', '..OppppppPO..', '..OPPPPPPPO..', '..OOOOOOOOO..'],
    { O: INK, p: '#6cc04a', P: '#478a2c' }),
};
const iconButton = (label, icon, cls, fn) => { const b = button('', cls, fn); b.classList.add('withIcon'); b.innerHTML = `${icon}<span>${label}</span>`; return b; };

export function renderTitle() {
  const L = net.lobby, btns = $('titleBtns'); btns.innerHTML = ''; $('titleMsg').textContent = net.kickedMsg || ''; net.kickedMsg = '';
  if (!L) { $('titleMsg').textContent = 'Connecting to BlockLab…'; return; }
  $('hostJoin').classList.toggle('hidden', L.single || !!L.course);
  $('course').classList.toggle('hidden', !L.course);
  $('courseSub').classList.toggle('hidden', !L.course);
  if (L.course) { renderCourse(); return; }
  if (!L.single) {   // hosting: one shared world to join
    $('hostWorld').textContent = L.world || 'the shared world';
    $('hostPlayers').textContent = L.players?.length ? `Playing now: ${L.players.join(', ')}` : 'Nobody is playing yet.';
    if (!$('joinName').value) try { $('joinName').value = localStorage.getItem('blocklab.name') || ''; } catch (e) { /* storage blocked */ }
    btns.appendChild(button('Join', 'primary', () => joinShared($('joinName').value.trim() || 'Player')));
    btns.appendChild(button('Tutorial', '', () => hooks.startTutorial()));
    return;
  }
  btns.appendChild(button('New world', 'primary', openCreate));
  btns.appendChild(button('Open world', '', openWorlds));
  btns.appendChild(button('Tutorial', '', () => hooks.startTutorial()));
  btns.appendChild(button('Mods', '', () => openModsScreen()));
  if (!$('worldsScreen').classList.contains('hidden')) renderWorlds();   // the list changed (a world was deleted)
}

// ----- the Open a world screen: saved worlds, or a world file -----
function renderWorlds() {
  const worlds = net.lobby?.worlds || [], list = $('worldList'); list.innerHTML = '';
  if (!worlds.length) { const p = document.createElement('p'); p.className = 'small'; p.textContent = 'No saved worlds yet.'; list.appendChild(p); }
  for (const w of worlds) {
    const row = document.createElement('div'); row.className = 'worldRow';
    const name = document.createElement('span'); name.className = 'wname'; name.textContent = w.name;
    const info = document.createElement('span'); info.className = 'dim'; info.textContent = w.mode + (w.worldType !== 'normal' ? ', ' + w.worldType : '');
    info.title = w.mods.length ? 'Mods: ' + w.mods.join(', ') : 'No mods';
    const del = button('Delete', '', () => {
      if (del.dataset.sure) send({ t: 'delete', name: w.name }); else { del.dataset.sure = '1'; del.textContent = 'Sure?'; }
    });
    row.append(name, info, button('Open', '', () => send({ t: 'open', name: w.name })), del);
    list.appendChild(row);
  }
  const file = button('Open a world file instead', 'linkish', () => openWorldFile(false)); list.appendChild(file);
}
export function openWorlds() { renderWorlds(); showScreen('worldsScreen'); }
$('worldsBack').onclick = () => { renderTitle(); showScreen('title'); };

// ----- the Create a world screen -----
let newWorldMode = 'survival';
function renderCreate() {
  document.querySelectorAll('[data-nm]').forEach(b => b.setAttribute('aria-pressed', b.dataset.nm === newWorldMode ? 'true' : 'false'));
  document.querySelectorAll('[data-wt]').forEach(b => b.setAttribute('aria-pressed', b.dataset.wt === newWorldSettings.worldType ? 'true' : 'false'));
  renderToggles($('titleToggles'), newWorldSettings, false);
}
export function openCreate() { renderCreate(); showScreen('createScreen'); }
document.querySelectorAll('[data-nm]').forEach(b => b.onclick = () => { newWorldMode = b.dataset.nm; renderCreate(); });
document.querySelectorAll('[data-wt]').forEach(b => b.onclick = () => { newWorldSettings.worldType = b.dataset.wt; renderCreate(); });
$('moreSettings').onclick = () => {
  const open = $('titleToggles').classList.toggle('hidden') === false;
  $('moreSettings').setAttribute('aria-expanded', String(open)); $('moreSettings').textContent = open ? 'Fewer settings ▾' : 'More settings ▸';
};
$('createBtn').onclick = () => send({ t: 'create', seed: seedFrom($('seedInput').value.trim()), mode: newWorldMode, settings: { ...newWorldSettings }, mods: enabledMods() });
$('createBack').onclick = () => { renderTitle(); showScreen('title'); };
$('joinName').onkeydown = e => { if (e.code === 'Enter') joinShared($('joinName').value.trim() || 'Player'); };

// ----- the Mods screen: which mods new worlds start with -----
export function openModsScreen() {
  const list = $('modList'), on = new Set(enabledMods()), mods = net.lobby?.mods || [];
  list.innerHTML = '';
  if (!mods.length) list.textContent = 'There are no mods in the mods folder.';
  for (const m of mods) {
    const row = document.createElement('div'); row.className = 'modRow';
    const b = document.createElement('button'); b.className = 'toggle';
    const paint = () => { b.setAttribute('aria-pressed', on.has(m.id) ? 'true' : 'false'); b.textContent = on.has(m.id) ? 'On' : 'Off'; };
    b.onclick = () => { if (on.has(m.id)) on.delete(m.id); else on.add(m.id); setEnabledMods([...on]); paint(); };
    paint();
    const info = document.createElement('div');
    const title = document.createElement('b'); title.textContent = `${m.name} `;
    const ver = document.createElement('span'); ver.className = 'dim'; ver.textContent = `${m.id} ${m.version}`;
    const desc = document.createElement('div'); desc.className = 'dim'; desc.textContent = m.description ?? '';
    info.append(title, ver, desc);
    row.append(b, info); list.appendChild(row);
  }
  showScreen('modsScreen');
}
$('modsBack').onclick = () => { G.state = 'title'; renderTitle(); showScreen('title'); };

// ----- world files: export by copying text (pages can't start downloads), import by pasting or opening a file -----
export let worldFileFrom = 'title';
export function exportWorld() {
  return new Promise(res => { net.pending.set('worldFile', m => res(JSON.stringify(m.data))); send({ t: 'export' }); });
}
export async function openWorldFile(fromGame) {
  worldFileFrom = fromGame ? 'pause' : 'title';
  $('wfText').value = fromGame ? await exportWorld() : '';
  $('wfCopy').classList.toggle('hidden', !fromGame);
  $('wfLoad').classList.toggle('hidden', !!fromGame || !net.single);
  $('wfMsg').textContent = fromGame ? `This world as text (${Math.round($('wfText').value.length / 1024)} KB). Copy it to keep or share it.` : 'Paste a world, or open a saved world file.';
  showScreen('worldFile');
}
export function importWorld(text, name = '') {
  const d = JSON.parse(text);
  if (d.format !== 'blocklab-world') throw new Error('That is not a BlockLab world.');
  send({ t: 'import', name, data: d });
}
let wfName = '';
$('wfCopy').onclick = async () => { try { await navigator.clipboard.writeText($('wfText').value); $('wfMsg').textContent = 'Copied. Paste it into a .json file to keep it.'; } catch (e) { $('wfText').select(); $('wfMsg').textContent = 'Press Ctrl+C (or Cmd+C) to copy the selected text.'; } };
$('wfLoad').onclick = () => { try { importWorld($('wfText').value, wfName); } catch (e) { $('wfMsg').textContent = `Could not load: ${e.message}`; } };
$('wfFile').onchange = async e => { const f = e.target.files[0]; if (!f) return; $('wfText').value = await f.text(); wfName = f.name.replace(/\.json$/i, ''); $('wfMsg').textContent = `Loaded ${f.name}. Press "Load this world" to open it.`; };
$('wfBack').onclick = () => { if (worldFileFrom === 'pause') pause(); else { G.state = 'title'; showScreen('title'); } };
if ($('fileBtn')) $('fileBtn').onclick = () => openWorldFile(true);
// Textures screen: download the current pack or the labelled layout, load a pack image, or go back to built-in
export const texMsg = t => { $('texMsg').textContent = t; };
export function showTexImage(url, label, pixelScale) {   // pages can't start downloads, so show the image to save with right-click
  const im = $('texImg'); im.src = url; im.alt = label; im.style.width = pixelScale ? (pixelScale * COLS * S) + 'px' : '100%';
  $('texPreview').classList.remove('hidden'); texMsg(`${label}: right-click the image and choose "Save image as".`);
}
if ($('texBtn')) $('texBtn').onclick = () => { showScreen('texScreen'); $('texPreview').classList.add('hidden'); texMsg(`Current textures: ${packName}.`); };
$('texBack').onclick = () => pause();
$('texExport').onclick = () => showTexImage(sheetFromAtlas(builtinCount).toDataURL(), 'Current texture pack', 3);
$('texGuide').onclick = () => showTexImage(textureGuide().toDataURL(), 'Layout guide', 0);
$('texReset').onclick = () => texMsg(resetTextures() + '.');
$('texFile').onchange = e => {
  const f = (e.target       ).files[0]; if (!f) return; const rd = new FileReader();
  rd.onload = () => loadPackFromURL(rd.result, f.name.replace(/\.png$/i, '')).then(m => texMsg(m + '.')).catch(err => texMsg(err.message + '.'));
  rd.readAsDataURL(f); (e.target       ).value = '';
};
try { const saved = JSON.parse(localStorage.getItem(PACK_KEY) || 'null'); if (saved && saved.url) loadPackFromURL(saved.url, saved.name, false).catch(() => {}); } catch (e) { /* no saved pack */ }
if ($('consoleBtn')) $('consoleBtn').onclick = () => { showScreen(null); openConsole(); };
setInterval(() => { if (G.state === 'playing' || G.state === 'console') save(); }, 15000);
addEventListener('pagehide', save);      // closing the tab keeps what you were carrying
addEventListener('pagehide', save);



// ----- a course server: sign in, then your worlds (students) or every group's copy (staff) -----
export const el = (tag, props = {}, ...kids) => { const e = document.createElement(tag); Object.assign(e, props); for (const k of kids) if (k != null) e.append(k); return e; };
export const field = (label, input) => el('label', { className: 'field cfield' }, el('span', { textContent: label }), input);
const SESSION_KEY = 'blocklab.session:' + location.pathname;   // one per course when several share a site
export function savedSession() { try { return localStorage.getItem(SESSION_KEY) || null; } catch (e) { return null; } }
const C = { step: 'email', email: '', staff: false, invite: null, inviteEmail: null };
try { const t = new URLSearchParams(location.search).get('invite'); if (t) C.invite = t; } catch (e) { /* no invite */ }
/** After connecting to a course server: look up the invite in the address, if there is one. */
export function courseHello() { if (C.invite && !C.inviteEmail) send({ t: 'inviteInfo', token: C.invite }); }

/** Messages only a course server sends. */
export function courseEvent(msg) {
  if (msg.t === 'session') {
    try { localStorage.setItem(SESSION_KEY, msg.token); } catch (e) { /* storage blocked */ }
    if (C.invite) { C.invite = null; history.replaceState(null, '', location.pathname); }
    C.step = 'email'; C.staff = false;
  }
  else if (msg.t === 'codeSent') { const again = C.step === 'code'; C.step = 'code'; C.email = msg.email; renderTitle(); if (again) formError('A new code is on its way.', true); }
  else if (msg.t === 'invite') { C.inviteEmail = msg.email; renderTitle(); }
  else if (msg.t === 'groups' || msg.t === 'students') staffEvent(msg);
  else if (msg.t === 'notice') {
    toast(msg.message); $('titleMsg').textContent = msg.message; staffEvent(msg);
  }
}

// Under the logo: "CSC258 Winter 2027" shows as CSC258 with the term below it.
function courseSubtitle(name) {
  const sub = $('courseSub'), m = /^(\S+)\s+(.+)$/.exec(name || '');
  sub.replaceChildren(m ? m[1] : name || '');
  if (m) sub.append(el('small', { textContent: m[2] }));
  document.title = name ? `${name} · BlockLab` : 'BlockLab';
}

export const signOut = () => { try { localStorage.removeItem(SESSION_KEY); } catch (e) { /* storage blocked */ } forget(); send({ t: 'signOut' }); };
function renderCourse() {
  const L = net.lobby, box = $('course'), user = L.course.user, staff = !!user && user.role !== 'student'; box.innerHTML = '';
  box.classList.toggle('hidden', staff);
  if (!staff && !$('courseScreen').classList.contains('hidden')) showScreen('title');   // signed out meanwhile
  courseSubtitle(L.course.name);
  if (!user) return void box.append(C.invite ? inviteForm() : signInForm());
  const worlds = L.course.worlds || [];
  const out = [button('Sign out', '', signOut), el('div', { className: 'small signedIn', textContent: `Signed in as ${user.email}` })];
  if (user.role === 'student') {
    $('titleBtns').append(...out);
    if (!worlds.length) box.append(el('p', { className: 'small', textContent: 'No worlds are open yet. Your course staff will open them when a lab starts.' }));
    for (const w of worlds) box.append(el('div', { className: 'worldRow' },
      el('span', { className: 'wname' }, w.title, el('small', { className: 'when', textContent: w.group ? `Group ${w.group}${w.section ? ` · ${w.section}` : ''}` : 'Not in a group' }),
        w.when ? el('small', { className: 'when' + (w.open ? ' open' : ''), textContent: w.when }) : null),
      !w.group ? el('span', { className: 'dim', textContent: 'Ask course staff' })
        : w.open ? button('Join', 'primary', () => send({ t: 'join', world: w.id }))
        : Object.assign(button('Closed', '', null), { disabled: true, title: w.when || 'Not open right now' })));
    if (L.course.tutorial) box.append(el('div', { className: 'worldRow' }, el('span', { className: 'wname' }, 'Tutorial', el('small', { className: 'when', textContent: 'How to move, build, craft and mine' })), button('Join', 'primary', () => hooks.startTutorial())));
    return;
  }
  renderStaff();
}

/** What went wrong goes right under the form's button, on a line kept free for it, so nothing moves. It clears as soon as they try again. False if there's no form. */
export function formError(text, good = false) {
  const line = $('course').querySelector('.formMsg'); if (!line || !line.offsetHeight) return false;
  line.textContent = text; line.classList.toggle('good', good); return true;
}
const formMsg = () => el('p', { className: 'small formMsg', role: 'status' });
$('course').addEventListener('input', () => formError(''));
$('course').addEventListener('click', e => { if (e.target.closest('button')) formError(''); }, true);
$('course').addEventListener('keydown', e => { if (e.key === 'Enter') formError(''); }, true);

/** Signing in: students with a code sent to their email, staff with a password. */
function signInForm() {
  const f = el('div', { className: 'cform signIn' });
  const enter = (input, go) => { input.onkeydown = e => { if (e.key === 'Enter') go(); }; return input; };
  if (!C.staff && C.step === 'code') {
    const code = el('input', { inputMode: 'numeric', autocomplete: 'one-time-code', maxLength: 6, placeholder: '123456' }), go = () => send({ t: 'codeVerify', email: C.email, code: code.value.trim() });
    f.append(el('p', { className: 'small', textContent: `If ${C.email} is on the course roster, a 6-digit code is on its way. It works for 10 minutes.` }), field('Code', el('span', { className: 'withButton' }, enter(code, go), button('Resend', '', () => send({ t: 'codeRequest', email: C.email })))),
      button('Sign in', 'primary', go), button('Back', 'wide', () => { C.step = 'email'; renderTitle(); }), formMsg());
    setTimeout(() => code.focus(), 0);
    return f;
  }
  const who = (staff, label) => { const b = button(label, 'gtab', () => { C.staff = staff; renderTitle(); }); b.setAttribute('aria-pressed', String(C.staff === staff)); return b; };
  const email = el('input', { type: 'email', autocomplete: 'username', placeholder: 'you@school.edu', value: C.email, oninput: () => { C.email = email.value.trim(); } });
  f.append(el('div', { className: 'guide-tabs' }, who(false, 'Student'), who(true, 'Staff')),
    el('p', { className: 'small', textContent: C.staff ? 'Enter your staff email and the password you chose when you set up your account.' : 'Enter your institutional email, the one on the class register. We\'ll send a sign-in code to it.' }),
    field('Email', email));
  if (C.staff) {
    const pw = el('input', { type: 'password', autocomplete: 'current-password' }), go = () => send({ t: 'staffSignIn', email: C.email, password: pw.value });
    enter(email, () => pw.focus()); f.append(field('Password', enter(pw, go)), button('Sign in', 'primary', go), formMsg());
  } else {
    const go = () => send({ t: 'codeRequest', email: C.email });
    enter(email, go); f.append(button('Email me a code', 'primary', go), formMsg());
  }
  return f;
}
function inviteForm() {
  const name = el('input', { autocomplete: 'name', placeholder: 'Your name' }), pw = el('input', { type: 'password', autocomplete: 'new-password' }), pw2 = el('input', { type: 'password', autocomplete: 'new-password' });
  const go = () => {
    if (pw.value.length < 8) return void formError('Use a password of at least 8 characters.');
    if (pw.value !== pw2.value) return void formError('The two passwords are different.');
    send({ t: 'inviteAccept', token: C.invite, name: name.value.trim(), password: pw.value });
  };
  return el('div', { className: 'cform signIn' }, el('p', { className: 'small', textContent: C.inviteEmail ? `Set up your staff account for ${C.inviteEmail}.` : 'Checking your invite…' }),
    field('Name', name), field('Password', pw), field('Password again', pw2), button('Create account', 'primary', go), formMsg());
}
