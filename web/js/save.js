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
import { endFishing, fishing, mouse } from './interaction.js';
import { $, forceWeather, lockPointer, pause, showScreen, toast } from './ui.js';
import { consoleOpen, openConsole } from './scripting.js';
// net.js loads after this module; its exports are used only inside functions here
import { ask, joinShared, net, send } from './net.js';

export const SETTING_LABELS = { weather: 'Weather', animals: 'Animals', predators: 'Predators', hunger: 'Hunger', thirst: 'Thirst', temperature: 'Temperature', fatigue: 'Sleep', spoilage: 'Food spoils', injuries: 'Injuries', durability: 'Tool wear', daylight: 'Day/night cycle', fallDamage: 'Fall damage' };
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
  return { pos: [+p.pos.x.toFixed(2), +p.pos.y.toFixed(2), +p.pos.z.toFixed(2)], inv: G.inv, equip: G.equip, spawn: G.spawn,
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
  toast(G.mode === 'creative' ? 'Creative mode: press E for every item, F to fly' : settings.worldType === 'normal' ? 'Punch a tree to get started' : `${cap(settings.worldType)} world`);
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
  save();
  if (net.single) send({ t: 'close' }); else send({ t: 'leave' });
  G.online = false; clearWorld(); G.state = 'title'; showScreen('title'); renderTitle();
}

// ----- the title screen -----
export const newWorldSettings = { ...DEFAULT_SETTINGS };
const MODS_KEY = 'blocklab.mods';
export function enabledMods() {   // the mods new worlds get (chosen on the Mods screen; all of them until you choose)
  const all = (net.lobby?.mods || []).map(m => m.id);
  try { const v = JSON.parse(localStorage.getItem(MODS_KEY)); if (Array.isArray(v)) return v.filter(id => all.includes(id)); } catch (e) { /* none saved */ }
  return all;
}
const setEnabledMods = ids => { try { localStorage.setItem(MODS_KEY, JSON.stringify(ids)); } catch (e) { /* storage blocked */ } };
const button = (label, cls, fn) => { const b = document.createElement('button'); b.textContent = label; if (cls) b.className = cls; b.onclick = fn; return b; };
// Pixel-art pictures for the menu buttons, one character per pixel ('.' is empty)
const pix = (rows, pal) => {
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
    return;
  }
  btns.appendChild(button('New world', 'primary', openCreate));
  btns.appendChild(button('Open world', '', openWorlds));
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
addEventListener('pagehide', save);



// ----- a course server: sign in, then your worlds (students) or every group's copy (staff) -----
const el = (tag, props = {}, ...kids) => { const e = document.createElement(tag); Object.assign(e, props); for (const k of kids) if (k != null) e.append(k); return e; };
const field = (label, input) => el('label', { className: 'field cfield' }, el('span', { textContent: label }), input);
const SESSION_KEY = 'blocklab.session:' + location.pathname;   // one per course when several share a site
export function savedSession() { try { return localStorage.getItem(SESSION_KEY) || null; } catch (e) { return null; } }
const C = { step: 'email', email: '', staff: false, invite: null, inviteEmail: null, groups: null, groupsWorld: null, editing: null, drafts: {} };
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
  else if (msg.t === 'groups') { C.groups = msg.groups; C.groupsWorld = msg.world; renderGroups(); }
  else if (msg.t === 'notice') {
    toast(msg.message); $('titleMsg').textContent = msg.message;
    if (msg.message === 'Saved.' && C.saving) { delete C.drafts[C.saving]; if (C.editing === C.saving) C.editing = null; C.saving = null; }
  }
}

// Under the logo: "CSC258 Winter 2027" shows as CSC258 with the term below it.
function courseSubtitle(name) {
  const sub = $('courseSub'), m = /^(\S+)\s+(.+)$/.exec(name || '');
  sub.replaceChildren(m ? m[1] : name || '');
  if (m) sub.append(el('small', { textContent: m[2] }));
  document.title = name ? `${name} · BlockLab` : 'BlockLab';
}

function renderCourse() {
  const L = net.lobby, box = $('course'), user = L.course.user, staff = !!user && user.role !== 'student'; box.innerHTML = '';
  box.classList.toggle('hidden', staff);
  if (!staff && !$('courseScreen').classList.contains('hidden')) showScreen('title');   // signed out meanwhile
  courseSubtitle(L.course.name);
  if (!user) return void box.append(C.invite ? inviteForm() : signInForm());
  const signOut = () => { try { localStorage.removeItem(SESSION_KEY); } catch (e) { /* storage blocked */ } C.page = null; send({ t: 'signOut' }); };
  const worlds = L.course.worlds || [];
  const out = [button('Sign out', '', signOut), el('div', { className: 'small signedIn', textContent: `Signed in as ${user.email}` })];
  if (user.role === 'student') {
    $('titleBtns').append(...out);
    if (!worlds.length) box.append(el('p', { className: 'small', textContent: 'No worlds are open yet. Your course staff will open them when a lab starts.' }));
    for (const w of worlds) box.append(el('div', { className: 'worldRow' },
      el('span', { className: 'wname' }, w.title, w.when ? el('small', { className: 'when' + (w.open ? ' open' : ''), textContent: w.when }) : null),
      el('span', { className: 'dim gtag', textContent: w.group ? `Group ${w.group}${w.section ? ` · ${w.section}` : ''}` : 'Not in a group' }),
      !w.group ? el('span', { className: 'dim', textContent: 'Ask course staff' })
        : w.open ? button('Join', 'primary', () => send({ t: 'join', world: w.id }))
        : Object.assign(button('Closed', '', null), { disabled: true, title: w.when || 'Not open right now' })));
    return;
  }
  // staff: a button for each page
  $('titleBtns').append(button('Worlds', 'primary', () => openPage('worlds')));
  if (user.role === 'owner') $('titleBtns').append(button('Staff', '', () => openPage('staff')), button('Server settings', '', () => openPage('server')));
  $('titleBtns').append(...out);
  if (C.page) renderPage();
}

/** A whole page over the menu: 'worlds', 'staff' or 'server'. */
function openPage(page) { C.page = page; C.editing = C.making = C.inviting = null; $('coursePage').scrollTop = 0; renderTitle(); showScreen('courseScreen'); }
$('pageBack').onclick = () => { C.page = null; renderTitle(); showScreen('title'); };
document.addEventListener('keydown', e => { if (e.key !== 'Escape') return; for (const [s, b] of [['groupsScreen', 'groupsBack'], ['courseScreen', 'pageBack']]) if (!$(s).classList.contains('hidden')) return void $(b).click(); });

function renderPage() {
  const L = net.lobby, user = L.course.user, worlds = L.course.worlds || [], owner = user.role === 'owner', list = $('coursePage'), top = list.scrollTop, add = $('pageNew');
  list.innerHTML = ''; $('pageTitle').textContent = { worlds: 'Worlds', staff: 'Staff', server: 'Server settings' }[C.page];
  if (C.inviting && L.course.staff?.invites.some(i => i.email === (C.inviting.email || '').trim().toLowerCase() && i.expires > C.inviting.since)) C.inviting = null;   // it's been sent
  if (C.making && worlds.length > C.making.had) C.making = null;   // it's been made
  const staffPage = C.page === 'staff';
  add.classList.toggle('hidden', !owner || C.page === 'server' || !!(staffPage ? C.inviting : C.making)); add.textContent = staffPage ? '+ Add staff' : '+ New world';
  add.onclick = () => { if (staffPage) C.inviting = { role: 'staff', since: 0 }; else C.making = { had: worlds.length }; list.scrollTop = 0; renderTitle(); };
  if (C.page === 'server') { list.append(emailPanel(L.course.email)); list.scrollTop = top; return; }
  if (staffPage) {
    if (C.inviting) list.append(newStaffForm());
    list.append(...staffRows(user, L.course.staff));
    list.scrollTop = top; return;
  }
  if (C.making) list.append(newWorldForm());
  if (!worlds.length && !C.making) list.append(el('p', { className: 'small', textContent: user.role === 'owner' ? 'No worlds yet.' : 'No worlds yet. The server owner makes them.' }));
  for (const w of worlds) {
    const row = el('div', { className: 'worldRow' },
      el('span', { className: 'wname' }, w.title + (w.hidden ? ' (hidden)' : ''),
        el('small', { className: 'when', textContent: w.hidden ? 'Students can\'t see it yet' : w.schedule === 'Any time' ? 'Open to students any time' : `Lab sessions: ${w.schedule}` }),
        el('small', { className: 'when', textContent: `${w.groups} ${w.groups === 1 ? 'group' : 'groups'} · ${w.started} started · ${w.online} playing` })),
      button('Groups', '', () => { C.groupsWorld = w.id; C.groups = null; send({ t: 'groups', world: w.id }); showScreen('groupsScreen'); renderGroups(); }));
    const tpl = button('Template', '', () => send({ t: 'join', world: w.id, group: '__template__' }));
    tpl.title = 'Edit the world every group starts from. What you build here only reaches groups that haven\'t started; commands like /weather and /givebook run in every group\'s copy.';
    row.append(tpl);
    row.append(button(C.editing === w.id ? 'Close' : 'Settings', '', () => { C.editing = C.editing === w.id ? null : w.id; delete C.drafts[w.id]; renderTitle(); }));
    list.append(row);
    if (C.editing === w.id) list.append(worldSettingsForm(w, L.course));
  }
  list.scrollTop = top;   // redrawn, but still where you had scrolled to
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
// staff: a world's title, whether students see it, when they can play and what they can do
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const check = (label, on, onchange, hint) => { const i = el('input', { type: 'checkbox', checked: !!on, onchange: () => onchange(i.checked) });
  return el('label', { className: 'check' }, i, el('span', {}, label, hint ? el('small', { className: 'dim', textContent: ` ${hint}` }) : null)); };
function toggles(options, value, set) {
  const row = el('div', { className: 'row opts' });
  for (const [v, label] of options) { const b = button(label, 'toggle', () => { set(v); row.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); }); b.setAttribute('aria-pressed', String(v === value)); row.append(b); }
  return row;
}
const zoneLabel = z => z.replace(/_/g, ' ');
const myZone = () => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { return ''; } };
/** Every time zone the browser knows, with the one in use and this computer's own first. */
function zoneSelect(value, onchange) {
  let all = []; try { all = Intl.supportedValuesOf('timeZone'); } catch (e) { /* older browser: just the two below */ }
  const first = [...new Set([value, myZone(), 'UTC'])].filter(Boolean);
  const opt = z => el('option', { value: z, textContent: zoneLabel(z), selected: z === value });
  const s = el('select', { onchange: () => onchange(s.value) }, ...first.map(opt), el('hr'), ...all.filter(z => !first.includes(z)).map(opt));
  return s;
}
/** A moment as 'YYYY-MM-DDTHH:MM' on the clocks of a time zone. */
function wallTime(date, zone) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
    .formatToParts(date).map(x => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}
function worldSettingsForm(w, course) {
  const d = C.drafts[w.id] ||= { title: w.title, hidden: w.hidden, timezone: w.timezone, rules: JSON.parse(JSON.stringify(w.rules)), events: JSON.parse(JSON.stringify(w.events || [])) };
  const r = d.rules, sc = r.schedule;
  const redraw = () => renderTitle();
  const title = el('input', { value: d.title, oninput: () => { d.title = title.value; } });
  // when
  const zone = zoneSelect(d.timezone, v => { d.timezone = v; redraw(); });
  const known = w.sections || [], same = (a, b) => (a || '').toLowerCase() === (b || '').toLowerCase();
  const sectionNote = () => {
    const used = sc.sessions.map(x => (x.section || '').trim()).filter(Boolean), out = [];
    const empty = [...new Set(used.filter(s => !known.some(k => same(k, s))))];
    if (empty.length) out.push(`No group is in ${empty.join(', ')} yet: set each group's section under Groups.`);
    if (used.length && w.noSection) out.push(`${w.noSection} ${w.noSection === 1 ? 'group has' : 'groups have'} no section, so ${w.noSection === 1 ? 'it' : 'they'} can only play in sessions for every section.`);
    return out.join(' ');
  };
  const warn = el('p', { className: 'small warn', textContent: sectionNote() });
  const sessions = el('div', { className: 'sessions' });
  sc.sessions.forEach((x, n) => {
    const days = el('div', { className: 'days' }, ...DAYS.map((name, i) => { const b = button(name.slice(0, 2), 'toggle day', () => {
      x.days = x.days.includes(i) ? x.days.filter(k => k !== i) : [...x.days, i].sort(); b.setAttribute('aria-pressed', String(x.days.includes(i))); });
      b.title = name; b.setAttribute('aria-pressed', String(x.days.includes(i))); return b; }));
    const st = el('input', { type: 'time', value: x.start, onchange: () => { x.start = st.value; } });
    const en = el('input', { type: 'time', value: x.end, onchange: () => { x.end = en.value; } });
    const sec = el('input', { className: 'section', value: x.section || '', placeholder: 'Every section', maxLength: 40, title: 'Which section this session is for (blank: every section)',
      onchange: () => { x.section = sec.value.trim(); warn.textContent = sectionNote(); } });
    sec.setAttribute('list', 'sectionIds'); sec.setAttribute('aria-label', 'Section');
    sessions.append(el('div', { className: 'session' }, days, el('span', { className: 'times' }, st, el('span', { className: 'dim', textContent: 'to' }), en), sec,
      Object.assign(button('×', 'linkish', () => { sc.sessions.splice(n, 1); redraw(); }), { title: 'Remove this session' })));
  });
  const from = el('input', { type: 'date', value: sc.from || '', onchange: () => { sc.from = from.value; } });
  const until = el('input', { type: 'date', value: sc.until || '', onchange: () => { sc.until = until.value; } });
  const limited = el('div', { className: sc.limit ? '' : 'hidden' }, el('datalist', { id: 'sectionIds' }, ...known.map(s => el('option', { value: s }))), sessions, warn,
    button('+ Add a session', 'linkish', () => { const last = sc.sessions[sc.sessions.length - 1]; sc.sessions.push(last ? { ...last, days: [...last.days] } : { days: [1], start: '14:00', end: '16:00' }); redraw(); }),
    el('div', { className: 'range' }, field('From', from), field('Until', until)),
    el('p', { className: 'small', textContent: `A session with a section is only for the groups in it. Leave the dates empty to use the sessions every week. Students are warned 5 and 1 minutes before a session ends, then sent back to the title screen; their group's work is saved.` }));
  // scheduled changes
  const ACTIONS = [['commands', 'Run commands'], ['open', 'Open to students'], ['close', 'Close to students'], ['lab', 'Open a lab book']];
  const events = el('div', { className: 'events' });
  d.events.forEach((ev, n) => {
    const at = el('input', { type: 'datetime-local', value: ev.at || '', onchange: () => { ev.at = at.value.slice(0, 16); delete ev.done; } });
    const act = ev.action === 'groups'
      ? el('span', { textContent: `Switch to the teams for ${ev.label || 'the next evaluation'} (${new Set(Object.values(ev.groups || {})).size} teams)` })
      : el('select', { onchange: () => { ev.action = act.value; delete ev.done; redraw(); } },
        ...ACTIONS.map(([v, t]) => el('option', { value: v, textContent: t, selected: ev.action === v })));
    let extra = null;
    if (ev.action === 'commands') {
      const ta = el('textarea', { rows: Math.max(2, (ev.commands || []).length), value: (ev.commands || []).join('\n'), placeholder: '/weather rain\n/givebook 3\n/say Winter is here.',
        onchange: () => { ev.commands = ta.value.split('\n').map(x => x.trim()).filter(Boolean); delete ev.done; } });
      extra = ta;
    } else if (ev.action === 'lab') {
      extra = toggles([[0, 'None'], ...[1, 2, 3, 4, 5, 6, 7].map(k => [k, `Lab ${k}`])], ev.lab || 0, v => { ev.lab = v; delete ev.done; });
    }
    const status = ev.done ? `Done ${new Date(ev.done * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: d.timezone })}` : '';
    events.append(el('div', { className: 'event' },
      el('div', { className: 'row' }, at, act, status ? el('span', { className: 'dim small', textContent: status }) : null,
        Object.assign(button('×', 'linkish', () => { d.events.splice(n, 1); redraw(); }), { title: 'Remove this change' })),
      extra));
  });
  const addEvent = button('+ Add a scheduled change', 'linkish', () => {
    const last = d.events[d.events.length - 1];
    const soon = wallTime(new Date(Date.now() + 3600e3), d.timezone).slice(0, 14) + '00';
    d.events.push({ at: last?.at || soon, action: 'commands', commands: [] }); redraw();
  });
  // what
  const cmds = el('div', { className: 'cmds' }, ...(course.commands || []).map(c => check('/' + c.name, r.commands.includes(c.name),
    on => { r.commands = on ? [...new Set([...r.commands, c.name])] : r.commands.filter(k => k !== c.name); }, c.help)));
  // mods: the owner can turn more on (never off: a world's blocks may be made of them)
  const pick = new Set(), modList = (net.lobby?.mods || []).map(m => { const on = (w.mods || []).includes(m.id);
    const row = check(m.name, on, v => { v ? pick.add(m.id) : pick.delete(m.id); turnOn.disabled = !pick.size; }, m.description); if (on) row.querySelector('input').disabled = true; return row; });
  const turnOn = button('Turn on', '', () => send({ t: 'worldMods', world: w.id, mods: [...pick] })); turnOn.disabled = true;
  const mods = net.lobby?.course?.user?.role !== 'owner' ? null : el('details', { className: 'mods' }, el('summary', { textContent: `Mods: ${(w.mods || []).length} on` }), ...modList,
    el('p', { className: 'small', textContent: 'Mods add blocks, tools and machines. Turning one on adds it to the template and every group\'s copy straight away, when nobody is playing. It can\'t be turned off again here, because things may be built with it.' }), turnOn);
  // the owner can close the valley in with mountains, with caves underneath: in the template, and in started groups only if asked
  const landButton = (label, copies) => { const b = button(label, '', () => {
    if (b.dataset.sure) send({ t: 'worldLand', world: w.id, land: 'valley', copies }); else { b.dataset.sure = '1'; b.textContent = 'Sure? It can\'t be undone here'; } }); return b; };
  const land = net.lobby?.course?.user?.role !== 'owner' ? null : el('details', { className: 'mods land' }, el('summary', { textContent: w.land ? 'Land: mountains and caves' : 'Land: ordinary' }),
    el('p', { className: 'small', textContent: w.land ? 'Mountains stand around the middle of the template, with a large cave system and every kind of ore underneath. Groups that start now get them.'
      : 'Puts a ring of mountains around the middle of the template and a large cave system with every kind of ore underneath. The ground in the middle keeps its shape, and everything built stays. Groups that have already started don\'t change.' }),
    w.land ? null : landButton('Add mountains and caves', false),
    w.land && w.started ? el('p', { className: 'small', textContent: 'Groups that started before this can have them too. Everything they built stays.' }) : null,
    w.land && w.started ? landButton('Add to groups that have started', true) : null);
  // the owner can swap the template for a ready-made world; the old one is kept and can be put back
  const siteButton = (label, site) => { const b = button(label, '', () => {
    if (b.dataset.sure) send({ t: 'templateReplace', world: w.id, site }); else { b.dataset.sure = '1'; b.textContent = 'Sure? The old template is kept'; } }); return b; };
  const sites = Object.entries(net.lobby?.course?.sites || {});
  const swap = net.lobby?.course?.user?.role !== 'owner' || !(sites.length || w.canUndo) ? null : el('details', { className: 'mods swap' }, el('summary', { textContent: 'Starting world' }),
    el('p', { className: 'small', textContent: 'Puts a ready-made world in place of the template. The old template is kept on the server, and you can put it back here. Groups that have already started don\'t change.' }),
    ...sites.map(([k, title]) => siteButton(`Use "${title}"`, k)), w.canUndo ? siteButton('Put back the earlier template', null) : null);
  return el('div', { className: 'cform inset wsettings' },
    field('Title', title),
    check('Students can see this world', !d.hidden, on => { d.hidden = !on; }),
    el('div', { className: 'inv-h', textContent: 'When students can play' }),
    field('Time zone', zone),
    toggles([[false, 'Any time'], [true, 'Only during lab sessions']], !!sc.limit, v => { sc.limit = v; if (v && !sc.sessions.length) sc.sessions.push({ days: [1], start: '14:00', end: '16:00' }); redraw(); }),
    limited,
    el('div', { className: 'inv-h', textContent: 'Lab book' }),
    toggles([[0, 'None'], ...[1, 2, 3, 4, 5, 6, 7].map(n => [n, `Lab ${n}`])], r.lab || 0, v => { r.lab = v; }),
    el('p', { className: 'small', textContent: 'Students read only this lab\'s book (the book stand in the house, or the B key). Staff can read every book.' }),
    el('div', { className: 'inv-h', textContent: 'Scheduled changes' }),
    events, addEvent,
    el('p', { className: 'small', textContent: `Things that happen on their own at a date and time (${zoneLabel(d.timezone)} time). Commands run in the template and in every group's copy, as if staff typed them: for example /weather storm, /time night, /givebook 3 (everyone gets the Lab 3 book), /outpost force otemp -10, or /say followed by a message. Copies that aren't open at that moment get them when they're next opened. Opening and closing the world, and the lab book, change the settings above. A change whose time has already passed happens as soon as you save.` }),
    el('div', { className: 'inv-h', textContent: 'What students can do' }),
    el('div', { className: 'row' }, el('span', { className: 'dim', textContent: 'Game mode' }),
      toggles([['creative', 'Creative'], ['survival', 'Survival']], r.mode || 'survival', v => { r.mode = v; })),
    check('Build and break blocks', r.build, on => { r.build = on; }),
    check('Chat', r.chat, on => { r.chat = on; }),
    check('Script console', r.console, on => { r.console = on; }, '(the ` key)'),
    el('div', { className: 'small', textContent: 'Commands they can use:' }), cmds,
    mods, land, swap,
    el('p', { className: 'small', textContent: 'Staff are never limited. Changes apply right away, also to students who are playing.' }),
    el('div', { className: 'btns' },
      button('Save', 'primary', () => { C.saving = w.id; send({ t: 'worldSet', world: w.id, title: d.title, hidden: d.hidden, timezone: d.timezone, rules: r, events: d.events }); }),
      button('Cancel', '', () => { delete C.drafts[w.id]; C.editing = null; renderTitle(); })));
}
function newWorldForm() {
  const title = el('input', { placeholder: 'Lab 1: Logic gates' });
  let type = 'normal';
  const types = el('div', { className: 'row opts' });
  for (const t of ['normal', 'flat', 'empty']) {
    const b = button(t[0].toUpperCase() + t.slice(1), 'toggle', () => { type = t; types.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); });
    b.setAttribute('aria-pressed', String(t === type)); types.append(b);
  }
  const file = el('input', { type: 'file', accept: '.json,application/json', className: 'hiddenFile' });
  file.onchange = async () => {
    const f = file.files[0]; if (!f) return;
    try { send({ t: 'worldCreate', title: title.value.trim() || f.name.replace(/\.json$/, ''), timezone: myZone(), data: JSON.parse(await f.text()) }); }
    catch (e) { toast('That file is not a BlockLab world.'); }
  };
  return el('div', { className: 'cform inset newWorld' }, el('div', { className: 'inv-h', textContent: 'New world' }),
    el('div', { className: 'cform' }, field('Title', title), field('World', types),
      el('div', { className: 'btns' }, button('Create', 'primary', () => send({ t: 'worldCreate', title: title.value.trim(), timezone: myZone(), settings: { ...newWorldSettings, worldType: type }, mods: enabledMods() })),
        el('label', { className: 'filebtn' }, 'From a world file', file), button('Cancel', '', () => { C.making = null; renderTitle(); })),
      el('p', { className: 'small', textContent: 'New worlds start hidden from students. Build the template, put students in groups (Groups), then show it.' })));
}
const ROLE = { owner: 'Owner', staff: 'Staff' };
/** Someone's role as a menu, which can also remove them. A choice waits for a yes before anything changes. */
function roleMenu(a, removeLabel) {
  const box = el('span', { className: 'roleMenu' }), who = a.name || a.email;
  const menu = () => {
    const s = el('select', { onchange: () => ask(s.value) }, ...Object.entries(ROLE).map(([v, t]) => el('option', { value: v, textContent: t, selected: v === a.role })), el('hr'), el('option', { value: 'remove', textContent: removeLabel }));
    s.setAttribute('aria-label', `Role of ${who}`); box.replaceChildren(s);
  };
  const ask = v => {
    const yes = button(v === 'remove' ? removeLabel : `Make ${v}`, 'primary', () => send(v === 'remove' ? { t: 'removeStaff', email: a.email } : { t: 'staffRole', email: a.email, role: v }));
    box.replaceChildren(yes, button('Keep as is', '', menu)); yes.focus();
  };
  menu(); return box;
}
/** Everyone with an account, one row each like the worlds: your own first, then the others, then invites nobody has used yet. */
function staffRows(user, staff) {
  const row = (name, about, end, pending) => el('div', { className: `worldRow${pending ? ' pending' : ''}` },
    el('span', { className: 'wname' }, name, el('small', { className: 'when', textContent: about })), end);
  return [row(`${user.name || user.email} (you)`, user.email, el('span', { className: 'myRole', textContent: ROLE[user.role] })),
    ...(staff?.accounts || []).filter(a => a.email !== user.email).map(a => row(a.name || a.email, a.email, roleMenu(a, 'Remove'))),
    ...(staff?.invites || []).map(i => row(i.email, `Invited · the link works until ${new Date(i.expires * 1000).toLocaleDateString()}`, roleMenu(i, 'Cancel invite'), true))];
}
function newStaffForm() {
  const d = C.inviting;
  const email = el('input', { type: 'email', placeholder: 'ta@school.edu', value: d.email || '', oninput: () => { d.email = email.value; } });
  const go = () => { if (email.value.trim()) send({ t: 'invite', email: email.value.trim(), role: d.role }); };
  email.onkeydown = e => { if (e.key === 'Enter') go(); };
  return el('div', { className: 'cform inset newWorld' }, el('div', { className: 'inv-h', textContent: 'Add staff' }),
    field('Email', email), field('Role', toggles([['staff', 'Staff'], ['owner', 'Owner']], d.role, v => { d.role = v; })),
    el('div', { className: 'btns' }, button('Send invite', 'primary', go), button('Cancel', '', () => { C.inviting = null; renderTitle(); })),
    el('p', { className: 'small', textContent: 'They get an email with a link to choose their name and password. Staff can enter every group\'s world, edit templates and manage groups. Owners can also make worlds, change the server settings and add or remove staff.' }));
}

// owner: how sign-in codes and staff invites are emailed
const MAIL_PRESETS = {
  'Microsoft 365 / Outlook': { host: 'smtp.office365.com', port: 587, security: 'starttls' },
  'Gmail': { host: 'smtp.gmail.com', port: 587, security: 'starttls' },
};
function emailPanel(e) {
  e = e || { method: 'console', port: 587, security: 'starttls' };
  const sel = (opts, v) => { const s = el('select'); for (const [val, label] of opts) s.append(el('option', { value: val, textContent: label, selected: val === v })); return s; };
  const method = sel([['console', "Don't email (codes show in the server console)"], ['smtp', 'SMTP mail server'], ['sendmail', "This machine's sendmail"]], e.method);
  const from = el('input', { value: e.from || '', placeholder: 'CSC258 BlockLab <you@school.edu>' });
  const host = el('input', { value: e.host || '', placeholder: 'smtp.office365.com' });
  const port = el('input', { value: e.port || 587, inputMode: 'numeric' });
  const security = sel([['starttls', 'STARTTLS (usually port 587)'], ['ssl', 'SSL/TLS (usually port 465)'], ['none', 'None']], e.security);
  const user = el('input', { value: e.user || '', placeholder: 'you@school.edu', autocomplete: 'off' });
  const pw = el('input', { type: 'password', autocomplete: 'new-password',
    placeholder: e.passwordFromEnv ? `Set on the server ($${e.passwordFromEnv})` : e.passwordSaved ? 'Saved. Leave blank to keep it' : 'Password or app password' });
  const presets = el('div', { className: 'small' }, 'Fill in: ', ...Object.entries(MAIL_PRESETS).flatMap(([name, p], i) => [i ? ' · ' : '',
    el('a', { href: '#', textContent: name, onclick: ev => { ev.preventDefault(); host.value = p.host; port.value = p.port; security.value = p.security; } })]));
  const smtpBox = el('div', {}, presets, field('Mail server', host), field('Port', port), field('Security', security), field('Username', user), field('Password', pw),
    e.passwordSaved && !e.passwordFromEnv ? el('div', { className: 'small' }, el('a', { href: '#', textContent: 'Forget the saved password',
      onclick: ev => { ev.preventDefault(); send({ t: 'emailSet', settings: { method: e.method, clearPassword: true } }); } })) : '');
  const fromBox = field('From', from);
  const show = () => { smtpBox.style.display = method.value === 'smtp' ? '' : 'none'; fromBox.style.display = method.value === 'console' ? 'none' : ''; };
  method.onchange = show; show();
  const settings = () => ({ method: method.value, from: from.value, host: host.value, port: port.value, security: security.value, user: user.value, ...(pw.value ? { password: pw.value } : {}) });
  return el('div', { className: 'cform inset' }, el('div', { className: 'inv-h', textContent: 'Email' }),
    el('p', { className: 'small', textContent: 'How students get their sign-in codes and new staff get their invites. Save, then send yourself a test.' }),
    field('Send by', method), fromBox, smtpBox,
    el('div', { className: 'btns' }, button('Save', 'primary', () => { send({ t: 'emailSet', settings: settings() }); pw.value = ''; }),
      button('Send me a test email', '', () => send({ t: 'emailTest' }))));
}

// staff: one world's groups, with a search box
function renderGroups() {
  const L = net.lobby, w = (L?.course?.worlds || []).find(x => x.id === C.groupsWorld), box = $('groupList');
  $('groupsTitle').textContent = w ? `${w.title}: groups` : 'Groups';
  const q = $('groupSearch').value.trim().toLowerCase();
  box.innerHTML = '';
  if (!C.groups) return void box.append(el('p', { className: 'small', textContent: 'Loading…' }));
  $('gIds').replaceChildren(...C.groups.map(g => el('option', { value: g.id })));
  if (!C.groups.length) box.append(el('p', { className: 'small', textContent: 'No groups yet. Add students above, or upload a groups file.' }));
  const shown = C.groups.filter(g => !q || g.id.toLowerCase().includes(q) || g.section.toLowerCase().includes(q) || g.members.some(m => m.includes(q)));
  $('gSections').replaceChildren(...[...new Set(C.groups.map(g => g.section).filter(Boolean))].sort().map(s => el('option', { value: s })));
  for (const g of shown.slice(0, 200)) {
    const sec = el('input', { className: 'section', value: g.section, placeholder: 'Section', maxLength: 40, title: `The section group ${g.id} is in, like PRA0101`,
      onchange: () => send({ t: 'groupSection', world: C.groupsWorld, group: g.id, section: sec.value.trim() }) });
    sec.setAttribute('list', 'gSections'); sec.setAttribute('aria-label', `Section of group ${g.id}`);
    const reset = g.started && !g.online ? button('Reset', '', () => { if (reset.dataset.sure) send({ t: 'copyReset', world: C.groupsWorld, group: g.id }); else { reset.dataset.sure = '1'; reset.textContent = 'Sure?'; } }) : null;
    if (reset) reset.title = "Throw this group's copy away; next time they start again from the template";
    box.append(el('div', { className: 'worldRow' },
      el('span', { className: 'wname', textContent: g.id }), sec,
      el('span', { className: 'dim members' }, ...g.members.map(m => el('span', { className: 'member' }, m,
        Object.assign(button('×', '', () => send({ t: 'groupRemove', world: C.groupsWorld, email: m })), { title: `Take ${m} out of ${g.id}` })))),
      el('span', { className: 'dim', textContent: g.online ? `${g.online} playing` : g.started ? 'started' : 'not started' }),
      button('Enter', 'primary', () => send({ t: 'join', world: C.groupsWorld, group: g.id })), reset));
  }
}
$('groupSearch').oninput = renderGroups;
$('gAddBtn').onclick = () => {
  const email = $('gAddEmail').value.trim(), group = $('gAddGroup').value.trim();
  if (!email || !group) return void toast('Type the student\'s email and a group ID.');
  send({ t: 'groupSet', world: C.groupsWorld, email, group }); $('gAddEmail').value = ''; $('gAddEmail').focus();
};
$('gAddEmail').onkeydown = $('gAddGroup').onkeydown = e => { if (e.key === 'Enter') $('gAddBtn').click(); };
$('gUpload').onchange = async () => {
  const f = $('gUpload').files[0]; $('gUpload').value = ''; if (!f) return;
  let data; try { data = JSON.parse(await f.text()); } catch (e) { return void toast(`${f.name} is not valid JSON.`); }
  send({ t: 'groupsUpload', world: C.groupsWorld, data, replace: $('gReplace').checked }); $('gReplace').checked = false;
};
$('gDownload').onclick = () => {
  const out = {}; for (const g of C.groups || []) out[g.id] = g.section ? { section: g.section, members: g.members } : g.members;
  const w = (net.lobby?.course?.worlds || []).find(x => x.id === C.groupsWorld);
  const a = el('a', { href: URL.createObjectURL(new Blob([JSON.stringify(out, null, 2)], { type: 'application/json' })), download: `${w?.id || 'groups'}-groups.json` });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$('groupsBack').onclick = () => { showScreen('courseScreen'); send({ t: 'worlds' }); };
