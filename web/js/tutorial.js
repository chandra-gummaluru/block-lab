// The tutorial. The first time someone enters a world (or after it was started over), a window asks whether they want one; the pause menu has it too. It takes
// them to a little island of its own (island.js), which is only in their browser, and through it a step at a time: a card at the top of the screen says what
// to do now, an arrow points to where, and it waits until they've done it. Nothing else works meanwhile: they can go no further than the step they're at,
// break only the marked block, put it only in the marked spot, and make only what's asked for (hooks.may). Then it's back into the world, as they left it.
// It's about the game itself, the same whatever world they came from, and never about what one world is for.
// Afterwards a few things are explained the first time they matter: hunger, thirst, the dark.
// The server keeps whether each player has had it with the world (playerState in save.js), so a world that's replaced or reset asks again.
import { G } from './state.js';
import './loop.js';   // load order: the module before this one runs first
import * as THREE from 'three';
import { B, BLOCKS, ITEMS, getBlock, getChunk, getMeta, hooks, setBlock, settings } from './engine.js';
import { CLIFF, GATE, SPOTS, START, STEP, WIDE, islandChunk } from './island.js';
import { on as when } from './scripting.js';
import { player } from './player.js';
import { camera, scene } from './render.js';
import { comeBack, stepOut } from './net.js';
import { save } from './save.js';
import { addItem, selectSlot, torchesBurn } from './inventory.js';
import { uiClick } from './weather.js';
import { $, resume } from './ui.js';
import { ask } from './mods.js';

const survival = () => G.mode === 'survival', has = test => G.inv.some(s => s && test(s.item)) || (G.equip?.left && test(G.equip.left.item));
const inPack = () => G.state === 'inventory' && !G.craftSize && !G.box;
/** How many of these there are in the pack, on the mouse and in the crafting grid. */
const count = test => [...G.inv, G.cursor, ...(G.craft || [])].reduce((n, s) => n + (s && test(s.item) ? s.count : 0), 0);
const isLog = n => n === 'log' || n.endsWith('_log'), isPlank = n => n === 'planks' || n.endsWith('_planks'), isStick = n => n === 'stick', isPick = n => ITEMS[n]?.tool?.type === 'pickaxe', isDirt = n => n === 'dirt';
const held = () => G.inv[G.selected]?.item || '', away = ([x, , z]) => Math.hypot(x + .5 - player.pos.x, z + .5 - player.pos.z), there = ([x, y, z], b) => getBlock(x, y, z) === B[b];
const trunk = () => { const [x, y, z] = SPOTS.tree, out = []; for (let k = 0; k < 4; k++) if (there([x, y + k, z], 'log')) out.push([x, y + k, z]); return out; };
/** If they've used up what a step needs, they get it back. */
const late = () => performance.now() - m.since > 9000;
const need = (test, n, item) => { const k = n - count(test); if (k > 0) addItem(item, k); };

// A part: { id, title, steps }. A step: text, and more (a line of detail); keys, what to press ('mouse', 'left' and 'right' draw the mouse); done(m): is it
// done, given what the player did since the step began; start: what happens as it begins; mark: where the arrow points; show: what on the screen it's about;
// inside: it's done in this screen ('pack' or 'table'), so when it's closed the keys are the ones that open it. What they're allowed: learn, a way of moving
// that they have from now on; area, how far along the island they can go, from z to z; cells(), the blocks they can break, with: only holding this; put, where
// they can put what they hold; make, what they can craft; fix: puts right what they've wasted.
// m: { turned, walked, ran, jumped, flew, selected, pack, moved, break, place, pickup, craft, use, out }, where out is the names of the blocks they took out.
const PARTS = [
  { id: 'move', title: 'Moving', steps: [
    { text: 'Look around', keys: ['mouse'], more: 'Move the mouse.', area: [2.5, -9.6], done: m => m.turned > 3 },
    { text: 'Walk to the arrow', keys: ['W', 'A', 'S', 'D'], learn: 'walk', mark: SPOTS.gate, done: () => away(SPOTS.gate) < 1.8 },
    { text: 'Run to the next arrow', keys: ['Shift', '+', 'W'], more: 'Go through the gate, and hold Shift as you walk.', learn: 'run', start: () => { for (const g of GATE) setBlock(...g, B.oak_fence_gate, getMeta(...g) | 4); }, area: [2.5, STEP + 1.3], mark: SPOTS.run, done: m => m.ran > 5 && player.pos.z < SPOTS.run[2] + 2.2 },
    { text: 'Jump up the step', keys: ['Space'], more: 'Jump while you walk forward.', learn: 'jump', area: [-12, CLIFF + 2.4], mark: [0, 44, STEP - 1], done: () => player.pos.y >= 45 && player.pos.z < STEP + .9 },
  ] },
  { id: 'build', title: 'Digging and building', steps: [
    { text: 'Dig up the marked block', keys: ['left'], more: 'Look at it, and hold the button down until it breaks.', area: [STEP + .6, CLIFF + 2.4], cells: () => [SPOTS.dirt], mark: SPOTS.dirt, done: () => !there(SPOTS.dirt, 'dirt') },
    { text: 'Walk over it to pick it up', keys: ['W', 'A', 'S', 'D'], mark: SPOTS.dirt, fix: () => { if (late()) need(isDirt, 1, 'dirt'); }, done: () => count(isDirt) > 0 },
    { text: 'Hold it in your hand', keys: ['1', '–', '9'], more: 'Each square at the bottom of the screen has a number. The mouse wheel works too.', show: '#hotbar', done: () => isDirt(held()) },
    { text: 'Put it in the marked spot', keys: ['right'], more: 'Look at the ground there.', put: SPOTS.put, with: isDirt, mark: SPOTS.put, done: () => there(SPOTS.put, 'dirt') },
    { text: 'Climb up on it', keys: ['Space'], more: 'Jump onto your block, and from there to the top.', area: [STEP + .6, -48.7], mark: [0, 46, CLIFF - 1], done: () => player.pos.y >= 47 && player.pos.z < CLIFF + .7 },
  ] },
  { id: 'craft', title: 'Crafting', steps: [
    { text: 'Get two logs from the tree', keys: ['left'], more: 'Hold the button down on the trunk, and pick up what falls out.', area: [CLIFF + .6, -48.7], cells: trunk, mark: SPOTS.tree, fix: () => { if (!trunk().length && late()) need(isLog, 2, 'log'); }, done: () => count(isLog) >= 2 },
    { text: 'Open your inventory', keys: ['E'], pack: true, done: m => m.pack },
    { text: 'Move the logs to another square', inside: 'pack', pack: true, more: 'Click them, then click the square', done: m => m.moved },
    { text: 'Close it', keys: ['E'], done: () => G.state === 'playing' },
    { text: 'Open the crafting table', keys: ['right'], table: true, mark: SPOTS.table, done: () => G.state === 'inventory' && G.craftSize === 3 },
    { text: 'Make planks', keys: ['left'], inside: 'table', table: true, make: isPlank, show: '#craftWrap', more: 'Put the logs in the grid, then hold Shift and click the planks to take them all', done: () => count(isPlank) >= 5 },
    { text: 'Make sticks', keys: ['right'], inside: 'table', table: true, make: isStick, show: '#craftWrap', more: 'Pick up the planks, and right-click two squares, one above the other. Then Shift-click the sticks', done: () => count(isStick) >= 2 },
    { text: 'Make a pickaxe', keys: ['right'], inside: 'table', table: true, make: isPick, show: '#craftWrap', more: 'Three planks along the top, and two sticks under the middle one. Then Shift-click it', fix: () => { if (!count(isPick)) { need(isPlank, 3, 'planks'); need(isStick, 2, 'stick'); } }, done: () => count(isPick) > 0 },
    { text: 'Close it', keys: ['E'], done: () => G.state === 'playing' },
  ] },
  { id: 'mine', title: 'Mining', steps: [
    { text: 'Hold your pickaxe', start: () => { if (isPick(held())) selectSlot(8); }, keys: ['1', '–', '9'], show: '#hotbar', done: () => isPick(held()) },
    { text: 'Mine through the rock', keys: ['left'], more: 'Take out the marked blocks. You need a pickaxe for stone.', cells: () => SPOTS.rock.filter(c => there(c, 'stone')), with: isPick, mark: SPOTS.rock[0], done: () => !SPOTS.rock.some(c => there(c, 'stone')) },
    { text: 'Go through to the other side', keys: ['W', 'A', 'S', 'D'], area: [CLIFF + .6, -58.7], mark: SPOTS.end, done: () => away(SPOTS.end) < 2 },
  ] },
];
// The first time it matters. when: now; done: they've done it; after: how long it stays, in seconds, if they don't
const TIPS = [
  { id: 'hungry', title: 'You\'re getting hungry', text: 'Hold some food and right-click to eat it.', keys: ['right'], when: () => settings.hunger && player.hunger < 13, start: () => player.hunger, done: h => player.hunger > h + 0.5 },
  { id: 'thirsty', title: 'You\'re getting thirsty', text: 'Hold a flask of water and right-click to drink.', keys: ['right'], when: () => settings.thirst && player.thirst < 13, start: () => player.thirst, done: h => player.thirst > h + 0.5 },
  { id: 'dark', title: 'It\'s getting dark', text: () => has(n => n === 'torch') ? `Hold a torch. It burns while it's in your hand, for ${settings.torchMinutes} minutes in all.` : 'You need a torch. A piece of coal and a stick make four.', when: () => torchesBurn() && settings.daylight && G.dayTime > 0.49 && G.dayTime < 0.9 && !G.torch, done: () => G.torch },
];
const card = document.createElement('div'); card.id = 'lesson'; card.className = 'hidden'; card.setAttribute('role', 'status');
const arrow = document.createElement('div'); arrow.id = 'lessonArrow'; arrow.className = 'hidden'; arrow.innerHTML = '<i></i><b></b>'; document.body.append(card, arrow);
let at = -1, steps = [], n = 0, m = null, was = null, good = 0, shown = '', no = 0;   // the part that's on (-1: none), its steps, the one to do now, what was done since it began, how things were a moment ago, when it was done, when they last tried something else
let can = new Set(), area = [0, 0];      // the ways of moving they've learned, and how far they can go
let tip = null, told = new Set(), goal = null;
const on = () => at >= 0, next = () => steps[n];
const REOPEN = { pack: ['E'], table: ['right'] };
const open = name => (name === 'pack' ? inPack() : G.state === 'inventory' && G.craftSize === 3);
const fresh = () => ({ since: performance.now(), turned: 0, walked: 0, ran: 0, out: [] });

function step(i, k) {
  if (k >= PARTS[i].steps.length) { i++; k = 0; }
  if (i >= PARTS.length) return finish();
  at = i; n = k; steps = PARTS[i].steps; m = fresh(); was = null; good = 0; shown = ''; const s = steps[k];
  if (s.learn) can.add(s.learn); if (s.area) area = s.area; s.start?.(); goal = s.mark || null; outline();
}
/** A curtain between the world and the island, until the ground they stand on is drawn. */
const curtain = document.createElement('div'); curtain.id = 'curtain'; curtain.className = 'hidden'; document.body.append(curtain);
let behind = null;
function veil(text) { behind = { away: !!G.away, t: performance.now() }; curtain.textContent = text; curtain.classList.remove('hidden'); }
function unveil() {
  if (!behind || G.state !== 'title' && (!!G.away === behind.away || !getChunk(Math.floor(player.pos.x) >> 4, Math.floor(player.pos.z) >> 4)?.mesh) && performance.now() - behind.t < 20000) return;
  behind = null; curtain.classList.add('hidden'); if (tip?.until) tip.until = performance.now() + 9000;
}
/** Off to the island. */
async function start() {
  if (G.away) return;
  veil('Off to the island…'); G.tutorial = 'on'; tip = null; can = new Set(); await stepOut(islandChunk, START); if (!G.away) return;
  if (G.state !== 'playing') resume(); step(0, 0); draw();
}
/** Back to the world: done, or stopped. It doesn't ask again there. */
function leave(finished) {
  veil('Back to the world…'); at = -1; steps = []; good = 0; goal = null; outline(); draw(); G.tutorial = 'done'; comeBack({ tutorial: 'done' });
  if (!finished) tip = later('That\'s fine');
}
async function finish() {
  at = -1; goal = null; outline(); draw();
  await ask('tutorial', { title: 'That\'s the tutorial', text: 'You can move, build, craft and mine. Press Esc any time for the list of keys, or to do this again.', buttons: ['Go to the world'] });
  if (G.away) leave(true);
}
const later = title => ({ title, text: 'If you want it later, press Esc and choose Tutorial.', keys: ['Esc'], until: performance.now() + 9000 });
/** Someone who's new here: ask whether they want it. */
async function offer() {
  const yes = 'Yes, show me', r = await ask('tutorial', { title: 'Would you like a tutorial?', text: 'It shows you how to move, build, craft and mine, on a little island of its own. Then you come back here.', buttons: [yes, 'No thanks'] });
  if (G.state === 'title') return;
  if (r?.button === yes) return start();
  G.tutorial = 'done'; tip = later('No tutorial, then'); draw(); save();
}

// ----- what they're allowed: only what the step is about -----
const same = (a, b) => a[0] === b[0] && a[1] === b[1] && a[2] === b[2], cell = t => [t.x, t.y, t.z];
const RULES = {
  walk: () => can.has('walk'), run: () => can.has('run'), jump: () => can.has('jump'),
  break: (s, t) => !!s.cells && !!t && (!s.with || s.with(held())) && s.cells().some(c => same(c, cell(t))),
  use: (s, t) => !!t && (s.table ? t.id === B.crafting_table : !!s.put && s.with(held()) && same(s.put, [t.x + t.normal[0], t.y + t.normal[1], t.z + t.normal[2]])),
  pack: s => !!s.pack, craft: (s, item) => !!s.make?.(item) && !s.done(m),
};
hooks.may = (what, on2) => {
  if (!G.away) return true;
  const s = next(), ok = !!s && (!good || ['walk', 'run', 'jump'].includes(what)) && !!RULES[what]?.(s, on2);
  if (!ok && s && !good && !(what === 'break' && !on2) && performance.now() - no > 900) { no = performance.now(); card.classList.remove('no'); void card.offsetWidth; card.classList.add('no'); }      // the card shakes its head
  return ok;
};
hooks.keepIn = p => {
  if (!G.away || !on()) return; const x = Math.max(.5 - WIDE, Math.min(.5 + WIDE, p.pos.x)), z = Math.max(area[1], Math.min(area[0], p.pos.z));
  if (x !== p.pos.x) { p.pos.x = x; p.vel.x = 0; } if (z !== p.pos.z) { p.pos.z = z; p.vel.z = 0; }
};

/** Entering a world: due says whether the server thinks this player still has the tutorial to do. */
hooks.tutorial = due => {
  at = -1; told = new Set(G.told || []); G.tutorial = due ? null : 'done'; outline(); draw();
  if (due) setTimeout(() => { if (G.state !== 'title' && G.online && G.tutorial !== 'done') offer(); }, 1500);      // (its mods have started by then)
};
/** Something the player just did (interaction.js, ui.js): 'break', 'pickup', 'place', 'craft' or 'use'. */
hooks.did = what => { if (on()) m[what] = true; };
when('blockChange', e => { if (on() && e.cause === 'player' && e.to === 'air') m.out.push(e.from); });

function watch() {
  const p = player.pos, now = { x: p.x, z: p.z, yaw: player.yaw, pitch: player.pitch, cur: !!G.cursor, sel: G.selected };
  if (was && G.state === 'playing') {
    const far = Math.min(3, Math.hypot(now.x - was.x, now.z - was.z)); m.walked += far; if (player.sprinting) m.ran += far;
    m.turned += Math.min(1.5, Math.abs(now.yaw - was.yaw) + Math.abs(now.pitch - was.pitch));
    if (player.flying) m.flew = true;
    if (now.sel !== was.sel) m.selected = true;
  }
  if (inPack()) m.pack = true;
  if (was?.cur && !now.cur && G.state === 'inventory') m.moved = true;
  was = now;
}

// ----- the card -----
const MOUSE = lit => `<svg class="lessonMouse" viewBox="0 0 13 17" shape-rendering="crispEdges" aria-label="${{ mouse: 'Move the mouse', left: 'Left mouse button', right: 'Right mouse button' }[lit]}">
<path fill="#0c0b10" d="M3 0h7v1h2v2h1v11h-1v2h-2v1H3v-1H1v-2H0V3h1V1h2z"/><path fill="#d9d3c2" d="M3 1h7v1h1v1h1v11h-1v1h-1v1H3v-1H2v-1H1V3h1V2h1z"/><path fill="#0c0b10" d="M1 7h11v1H1zM6 1h1v6H6z"/>
<path class="${lit === 'left' ? 'lit' : ''}" fill="#d9d3c2" d="M3 1h3v6H1V3h1V2h1z"/><path class="${lit === 'right' ? 'lit' : ''}" fill="#d9d3c2" d="M7 1h3v1h1v1h1v4H7z"/></svg>`;
const CODES = { W: ['KeyW'], A: ['KeyA'], S: ['KeyS'], D: ['KeyD'], E: ['KeyE'], F: ['KeyF'], B: ['KeyB'], T: ['KeyT'], Shift: ['ShiftLeft', 'ShiftRight'], Space: ['Space'], Esc: ['Escape'] };
const elt = (tag, cls, text) => { const e = document.createElement(tag); e.className = cls; if (text) e.textContent = text; return e; };
function keyRow(keys = []) {
  const row = elt('span', 'lessonKeys');
  for (const k of keys) {
    if (['mouse', 'left', 'right'].includes(k)) row.insertAdjacentHTML('beforeend', MOUSE(k));
    else if (k === '–' || k === '+') row.append(elt('span', '', k)); else { const e = elt('kbd', '', k); e.dataset.key = (CODES[k] || []).join(' '); row.append(e); }
  }
  return row;
}
const say = t => (typeof t === 'function' ? t() : t) || '';
const keysOf = s => (s.inside && !open(s.inside) ? REOPEN[s.inside] : s.keys);
/** How much of the card shows: all of it while playing, one line over a screen that's open, nothing over the menus. */
function place() {
  if (G.state === 'playing') return 'full';
  const s = next(); if (!on() || !s) return '';
  return G.state === 'inventory' ? 'line' : '';
}
function draw() {
  $('tutorialBtn').textContent = G.away ? 'Stop the tutorial' : 'Tutorial';
  const how = on() ? place() : tip && G.state === 'playing' ? 'full' : '', now = on() ? next() : null;
  for (const el of document.querySelectorAll('.taught')) if (!how || !now?.show || !el.matches(now.show)) el.classList.remove('taught');
  card.classList.toggle('hidden', !how); if (!how) { shown = ''; return; }
  if (now?.show) document.querySelector(now.show)?.classList.add('taught');
  if (how === 'full' && !on()) { const v = $('vitals'); card.style.top = `${v.classList.contains('hidden') ? 12 : v.offsetTop + v.offsetHeight + 16}px`; } else card.style.top = '';
  const key = on() ? `${PARTS[at].id}|${n}|${!!good}|${how}|${say(now.more) + keysOf(now)}` : `tip|${say(tip.text)}`;
  if (key === shown) return; const same = shown.split('|').slice(0, 2).join() === key.split('|').slice(0, 2).join(); shown = key;
  card.className = `${on() && how === 'full' ? 'step' : how}${good ? ' good' : ''}${same ? '' : ' enter'}`;
  if (!on()) {
    const row = elt('div', 'lessonRow next'); row.append(elt('span', 'lessonText', say(tip.text)), keyRow(tip.keys)); card.replaceChildren(elt('h3', '', tip.title), row); return;
  }
  if (how === 'line') { const row = elt('div', 'lessonRow next'); row.append(...(good ? [elt('i', 'lessonBox')] : []), elt('span', 'lessonText', good ? 'Done!' : [now.text, say(now.more)].filter(Boolean).join('. ').replace(/([^.])$/, '$1.')), ...(good ? [] : [keyRow(keysOf(now))])); card.replaceChildren(row); return; }
  const head = elt('h3', '', PARTS[at].title), pips = elt('span', 'lessonPips'); PARTS.forEach((p, i) => { pips.append(elt('i', i < at ? 'did' : i === at ? 'now' : '')); }); head.append(pips);
  const row = elt('div', 'lessonRow next'); row.append(...(good ? [elt('i', 'lessonBox')] : []), elt('span', 'lessonText', now.text), keyRow(keysOf(now)));
  const foot = elt('div', 'lessonFoot'); foot.append(elt('kbd', '', 'Esc'), elt('span', '', 'Stop the tutorial'));
  card.replaceChildren(head, row, ...(say(now.more) ? [elt('p', '', say(now.more))] : []), foot);
}

// ----- the marked blocks -----
const marks = new THREE.Group(); scene.add(marks);
const EDGE = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(1.02, 1.02, 1.02)), new THREE.LineBasicMaterial({ color: 0xffd35a })), FILL = new THREE.Mesh(new THREE.BoxGeometry(1.015, 1.015, 1.015), new THREE.MeshBasicMaterial({ color: 0xffc83c, transparent: true, opacity: 0.25, depthWrite: false }));
let marked = '';
function outline() {
  const s = on() && !good ? next() : null, list = s ? s.cells?.() || (s.put ? [s.put] : []) : [], sig = list.join('|'); if (sig === marked) return; marked = sig;
  marks.clear(); for (const [x, y, z] of list) for (const o of [EDGE, FILL]) { const c = o.clone(); c.position.set(x + .5, y + .5, z + .5); marks.add(c); }
}

// ----- the arrow -----
const spot = camera.position.clone();
function point() {
  requestAnimationFrame(point);
  FILL.material.opacity = 0.2 + 0.13 * Math.sin(performance.now() / 260); const show = on() && goal && G.state === 'playing'; arrow.classList.toggle('hidden', !show); if (!show) return;
  const [x, y, z] = goal, far = Math.hypot(x + 0.5 - player.pos.x, y + 0.5 - player.pos.y - 1, z + 0.5 - player.pos.z), w = innerWidth, h = innerHeight, edge = 54;
  spot.set(x + 0.5, y + 1.15, z + 0.5).project(camera); const behind = spot.z > 1;
  let sx = (spot.x * (behind ? -1 : 1) + 1) / 2 * w, sy = (1 - spot.y * (behind ? -1 : 1)) / 2 * h, turn = 0;
  if (behind || sx < edge || sx > w - edge || sy < edge || sy > h - edge) {      // it's off the screen: from the edge, the way to turn
    let dx = sx - w / 2, dy = sy - h / 2; if (behind && Math.abs(dx) < 1) dx = 1;
    const k = Math.min((w / 2 - edge) / Math.abs(dx || 1e-6), (h / 2 - edge - 70) / Math.abs(dy || 1e-6)); sx = w / 2 + dx * k; sy = h / 2 + dy * k; const c = card.getBoundingClientRect(); if (sx > c.left - edge && sx < c.right + edge && sy < c.bottom + edge) sy = c.bottom + edge;      // under the card, not behind it
    turn = Math.round((Math.atan2(dy, dx) * 180 / Math.PI - 90) / 45) * 45;
  }
  arrow.style.transform = `translate(${Math.round(sx)}px,${Math.round(sy)}px)`; arrow.firstChild.style.setProperty('--turn', `${turn}deg`);
  const text = far > 5 ? `${Math.round(far)} blocks` : ''; if (arrow.lastChild.textContent !== text) arrow.lastChild.textContent = text;
}
requestAnimationFrame(point);

// ----- keeping up -----
setInterval(() => {
  const t = performance.now(); document.body.classList.toggle('onIsland', !!G.away); unveil();
  if (G.state === 'title') { if (on() || tip) { at = -1; tip = null; goal = null; outline(); draw(); } return; }
  if (!on()) {
    if (tip) { if (tip.done?.(tip.was) || t > (tip.until || Infinity)) { if (tip.id) uiClick(); tip = null; } }
    else if (G.tutorial === 'done' && survival() && G.state === 'playing') {
      const n = TIPS.find(x => !told.has(x.id) && x.when()); if (n) { told.add(n.id); G.told = [...told]; tip = { ...n, was: n.start?.(), until: t + 25000 }; save(); }
    }
    draw(); return;
  }
  watch(); outline(); const s = next();
  if (good) { if (t - good > 900) step(at, n + 1); }
  else if (s.done(m)) { good = t; goal = null; uiClick(); }
  else s.fix?.();
  draw();
}, 100);
const press = down => e => { for (const k of card.querySelectorAll('kbd[data-key]')) if (k.dataset.key.split(' ').includes(e.code)) k.classList.toggle('down', down); };
addEventListener('keyup', press(false), true); addEventListener('blur', () => card.querySelectorAll('kbd.down').forEach(k => k.classList.remove('down')));
addEventListener('keydown', e => {
  press(true)(e);
  if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  if (e.code === 'Tab' && tip && G.state === 'playing') { e.preventDefault(); tip = null; draw(); }
}, true);
$('tutorialBtn').onclick = () => { if (G.away) { resume(); leave(false); } else if (G.online) start(); };
