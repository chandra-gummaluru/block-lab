// The tutorial. The first time someone enters a world (or after it was started over), a card on the left teaches the basics in a few short
// parts. Each part is a list of things to do: they're ticked off as they're done, in any order, and the one to do next shows its keys. When it's
// about something in the world, an arrow points the way. A mod can add a part of its own (api.lesson in mods.js), for what its world is about.
// Afterwards a few things are explained the first time they matter: hunger, thirst, the dark.
// The server keeps how far each player got with the world (playerState in save.js), so a world that's replaced or reset teaches again.
import { G } from './state.js';
import './loop.js';   // load order: the module before this one runs first
import { BLOCKS, getBlock, hooks, settings } from './engine.js';
import { player } from './player.js';
import { camera } from './render.js';
import { net } from './net.js';
import { save } from './save.js';
import { torchesBurn } from './inventory.js';
import { uiClick } from './weather.js';
import { $, resume } from './ui.js';

const survival = () => G.mode === 'survival', build = () => G.rules?.build !== false;
const has = test => G.inv.some(s => s && test(s.item)) || (G.equip?.left && test(G.equip.left.item));
const isLog = b => b.name === 'log' || b.name.endsWith('_log'), isLeaf = b => b.name.endsWith('leaves'), logItem = n => n === 'log' || n.endsWith('_log');
const inPack = () => G.state === 'inventory' && !G.craftSize && !G.box;

/** The nearest block like this to a point (the player), or null: [x, y, z]. ok(x, y, z): is it really the one? */
function nearest(test, ok = null, from = null, r = 28) {
  const ids = new Set(); BLOCKS.forEach((b, i) => { if (b && i && test(b)) ids.add(i); }); if (!ids.size) return null;
  const [x0, y0, z0] = from || [Math.floor(player.pos.x), Math.floor(player.pos.y), Math.floor(player.pos.z)], found = [];
  for (let y = Math.max(1, y0 - 9); y <= y0 + 10; y++) for (let x = x0 - r; x <= x0 + r; x++) for (let z = z0 - r; z <= z0 + r; z++)
    if (ids.has(getBlock(x, y, z))) found.push([(x - x0) ** 2 + (z - z0) ** 2 + 4 * (y - y0) ** 2, x, y, z]);
  found.sort((a, b) => a[0] - b[0]);
  for (const [, x, y, z] of found.slice(0, 400)) if (!ok || ok(x, y, z)) return [x, y, z];
  return null;
}
/** A trunk that's part of a tree, and not a beam in somebody's house: there are leaves near the top of it, and you can reach it from the ground. */
const ofATree = (x, y, z) => {
  if (isLog(BLOCKS[getBlock(x, y - 1, z)])) return false;
  let top = y; while (top < y + 14 && isLog(BLOCKS[getBlock(x, top + 1, z)])) top++;
  for (let a = -1; a <= 1; a++) for (let c = -1; c <= 1; c++) for (let b = 0; b < 2; b++) if (isLeaf(BLOCKS[getBlock(x + a, top + b, z + c)])) return true;
  return false;
};
const tree = () => nearest(isLog, ofATree), table = () => nearest(b => b.name === 'crafting_table');

// A part: { id, title, when, steps }. A step: text, and more (a line of detail) while it's the next one; keys, what to press ('mouse', 'left' and
// 'right' draw the mouse); done(m, ever, rest), what was done since the part began and at all, and whether everything before it is; when: does it make sense here; mark(): where the arrow
// points; show: what on the screen it's about; inside: it's done in this screen ('pack' or 'table'), so when it's closed the keys are the ones that open it.
const PARTS = [
  { id: 'move', title: 'Getting around', steps: [
    { text: 'Look around', keys: ['mouse'], done: m => m.turned > 1.5 },
    { text: 'Walk', keys: ['W', 'A', 'S', 'D'], done: m => m.walked > 4 },
    { text: 'Run', keys: ['Shift', '+', 'W'], done: m => m.ran > 6 },
    { text: 'Jump', keys: ['Space'], more: 'It gets you up onto a block.', done: m => m.jumped },
    { text: 'Fly, and land again', keys: ['F'], more: 'Space takes you up, Shift takes you down.', when: () => G.mode === 'creative', done: m => m.flew && !player.flying },
  ] },
  { id: 'build', title: 'Digging and building', when: () => build() && survival(), steps: [
    { text: 'Dig up a block', keys: ['left'], more: 'Look at the ground, and hold the button down.', done: m => m.break },
    { text: 'Pick it up', more: 'Walk over it.', done: (m, ever) => ever.pickup },
    { text: 'Change what you hold', keys: ['1', '–', '9'], more: 'The numbers are the squares at the bottom. The mouse wheel works too.', show: '#hotbar', done: m => m.selected },
    { text: 'Put the block down', keys: ['right'], more: 'Hold it, and look at the spot where you want it.', done: m => m.place },
  ] },
  { id: 'make', title: 'Building', when: () => build() && !survival(), steps: [
    { text: 'Open your inventory', keys: ['E'], done: m => m.pack },
    { text: 'Take some blocks', inside: 'pack', more: 'Click any block, then click a square in the hotbar.', done: m => m.moved },
    { text: 'Put one down', keys: ['right'], more: 'Hold it with 1 to 9 or the mouse wheel. E closes the inventory.', done: m => m.place },
    { text: 'Break one', keys: ['left'], done: m => m.break },
  ] },
  { id: 'things', title: 'Your things', when: survival, steps: [
    { text: 'Open your inventory', keys: ['E'], done: m => m.pack },
    { text: 'Move something to another square', inside: 'pack', more: 'Click it, then click the square.', when: () => G.inv.some(Boolean), done: m => m.moved },
    { text: 'Look through the recipes', inside: 'pack', show: '[data-inv=recipes]', more: 'They show how to make everything.', done: () => $('invCard').classList.contains('showRecipes') && G.state === 'inventory' },
    { text: 'Close it', keys: ['E'], done: (m, ever, rest) => rest && G.state === 'playing' },
  ] },
  { id: 'craft', title: 'Making things', when: () => survival() && build() && (has(logItem) || tree()) && (has(n => n === 'crafting_table') || table()), steps: [
    { text: 'Get a log', keys: ['left'], more: 'Break a tree trunk, and pick up what falls out.', mark: tree, done: () => has(logItem) },
    { text: 'Open a crafting table', keys: ['right'], more: () => { const t = table(); return !t ? 'Put yours down first.' : t[1] < player.pos.y - 4 ? 'It\'s downstairs, where it\'s dark. Bring a torch.' : ''; }, mark: table, done: () => G.state === 'inventory' && G.craftSize === 3 },
    { text: 'Make planks', inside: 'table', show: '#craftWrap', more: 'Put the log in the grid, then click the planks it makes.', done: m => m.craft },
  ] },
  { id: 'last', title: 'Before you go', steps: [
    { text: 'Read your book', keys: ['B'], when: () => has(n => n === 'book'), done: () => !!document.querySelector('.bookWin') },
    { text: 'Open the chat', keys: ['T'], more: 'Everyone here can read it. Enter sends.', when: () => !net.single && G.rules?.chat !== false, done: () => G.state === 'chat' },
    { text: 'Find the list of keys', keys: ['Esc'], more: 'It\'s under Controls.', done: () => G.state === 'paused' },
  ] },
];
// The first time it matters. when: now; done: they've done it; after: how long it stays, in seconds, if they don't
const TIPS = [
  { id: 'hungry', title: 'You\'re getting hungry', text: 'Hold some food and right-click to eat it.', keys: ['right'], when: () => settings.hunger && player.hunger < 13, start: () => player.hunger, done: h => player.hunger > h + 0.5 },
  { id: 'thirsty', title: 'You\'re getting thirsty', text: 'Hold a flask of water and right-click to drink.', keys: ['right'], when: () => settings.thirst && player.thirst < 13, start: () => player.thirst, done: h => player.thirst > h + 0.5 },
  { id: 'dark', title: 'It\'s getting dark', text: () => has(n => n === 'torch') ? `Hold a torch. It burns for ${settings.torchMinutes} minutes, even if you put it away.` : 'You need a torch. A piece of coal and a stick make four.', when: () => torchesBurn() && settings.daylight && G.dayTime > 0.49 && G.dayTime < 0.9 && !G.torch, done: () => G.torch },
];
let extra = [];      // the parts mods add, which come before the last one
hooks.lesson = (mod, part) => { extra = extra.filter(p => p.id !== part.id); extra.push({ ...part, mod }); };
hooks.lessonsOff = () => { extra = []; };
const parts = () => [...PARTS.slice(0, -1), ...extra, PARTS.at(-1)];

const card = document.createElement('div'); card.id = 'lesson'; card.className = 'hidden'; card.setAttribute('role', 'status');
const arrow = document.createElement('div'); arrow.id = 'lessonArrow'; arrow.className = 'hidden'; arrow.innerHTML = '<i></i><b></b>'; document.body.append(card, arrow);
let plan = [], at = -1, steps = [], m = null, was = null, wait = 0, shown = '';   // the parts to do, the one that's on (-1: none), its steps, what was done in it, how things were a moment ago, when to go on
let ever = {}, tip = null, told = new Set(), goal = null, looked = 0;
const on = () => at >= 0, next = () => steps.find(s => !s.ok);
const REOPEN = { pack: ['E'], table: ['right'] };
const open = name => (name === 'pack' ? inPack() : G.state === 'inventory' && G.craftSize === 3);
const fresh = () => ({ turned: 0, walked: 0, ran: 0 });

function begin(i) {
  plan = parts();
  for (; i < plan.length; i++) {
    if (plan[i].when && !plan[i].when()) continue;
    steps = plan[i].steps.filter(s => !s.when || s.when()).map(s => ({ ...s, ok: false })); if (steps.length) break;
  }
  if (i >= plan.length) return stop(true);
  at = i; G.tutorial = plan[i].id; wait = 0; shown = ''; goal = null; looked = 0; m = fresh(); was = null;
}
/** Finished or skipped: it doesn't come back in this world, unless someone asks for it. */
function stop(finished = false) {
  const was = on(); at = -1; G.tutorial = 'done'; steps = []; goal = null;
  if (was && finished) tip = { title: 'That\'s the basics', text: has(n => n === 'book') ? 'Your book says what to do next. Press B to open it.' : 'The rest is up to you.', keys: has(n => n === 'book') ? ['B'] : [], until: performance.now() + 9000, done: () => !!document.querySelector('.bookWin') };
  draw(); save();
}
/** Entering a world: due says whether the server thinks this player still has the tutorial to do, and from is where they were in it. */
hooks.tutorial = (due, from) => {
  at = -1; ever = {}; tip = null; told = new Set(G.told || []); G.tutorial = due ? null : 'done'; draw();
  if (due) setTimeout(() => { if (G.state === 'title' || on() || G.tutorial === 'done') return; plan = parts(); begin(Math.max(0, plan.findIndex(p => p.id === from))); }, 1200);      // (its mods have started by then)
};
/** Something the player just did (interaction.js, ui.js): 'break', 'pickup', 'place', 'craft' or 'use'. */
hooks.did = what => { ever[what] = true; if (on()) m[what] = true; };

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
/** Words, with what's between `backticks` as something to type. */
const words = (tag, cls, text) => { const e = elt(tag, cls); text.split('`').forEach((t, i) => t && e.append(i % 2 ? elt('code', '', t) : t)); return e; };
const keysOf = s => (s.inside && !open(s.inside) ? REOPEN[s.inside] : s.keys);
/** Where the card goes and how much of it shows: all of it on the left while playing, one line over a screen that's open, nothing over the menus. */
function place() {
  if (G.state === 'playing') return 'full';
  const s = next(); if (!on() || !s) return '';
  if (G.state === 'inventory') return 'line';
  return G.state === 'dialog' && s.window && document.querySelector(s.window) ? 'line' : '';
}
function draw() {
  $('tutorialBtn').textContent = on() ? 'Skip tutorial' : 'Tutorial';
  const how = on() ? place() : tip && G.state === 'playing' ? 'full' : '', now = on() ? next() : null;
  for (const el of document.querySelectorAll('.taught')) if (!how || !now?.show || !el.matches(now.show)) el.classList.remove('taught');
  card.classList.toggle('hidden', !how); if (!how) { shown = ''; return; }
  if (now?.show) document.querySelector(now.show)?.classList.add('taught');
  if (how === 'full') { const v = $('vitals'); card.style.top = `${v.classList.contains('hidden') ? 12 : v.offsetTop + v.offsetHeight + 16}px`; } else card.style.top = '';
  const key = on() ? `${plan[at].id}|${steps.map(s => +s.ok).join('')}|${steps.indexOf(now)}|${how}|${now ? say(now.more) + keysOf(now) : ''}` : `tip|${say(tip.text)}`;
  if (key === shown) return; const same = shown.split('|')[0] === key.split('|')[0]; shown = key;
  card.className = `${how}${on() && !now ? ' finished' : ''}${same ? '' : ' enter'}`;
  if (!on()) {
    const row = elt('div', 'lessonRow next'); row.append(elt('span', 'lessonText', say(tip.text)), keyRow(tip.keys)); card.replaceChildren(elt('h3', '', tip.title), row); return;
  }
  if (how === 'line') { const row = elt('div', 'lessonRow next'); row.append(words('span', 'lessonText', [now.text, say(now.more)].filter(Boolean).join('. ').replace(/([^.])$/, '$1.')), keyRow(keysOf(now))); card.replaceChildren(row); return; }
  const head = elt('h3', '', plan[at].title), pips = elt('span', 'lessonPips'); plan.forEach((p, i) => { if (i === at || !p.when || p.when(true)) pips.append(elt('i', i < at ? 'did' : i === at ? 'now' : '')); }); head.append(pips);
  const list = elt('div', 'lessonList');
  for (const s of steps) {
    const row = elt('div', `lessonRow${s.ok ? ' ok' : s === now ? ' next' : ''}`); row.append(elt('i', 'lessonBox'), elt('span', 'lessonText', s.text), keyRow(s === now ? keysOf(s) : s.keys)); list.append(row);
    if (s === now && say(s.more)) list.append(words('p', '', say(s.more)));
  }
  const foot = elt('div', 'lessonFoot'); foot.append(elt('kbd', '', 'Tab'), elt('span', '', 'Skip this part')); card.replaceChildren(head, list, foot);
}

// ----- the arrow -----
const spot = camera.position.clone();
function point() {
  requestAnimationFrame(point);
  const show = on() && goal && G.state === 'playing'; arrow.classList.toggle('hidden', !show); if (!show) return;
  const [x, y, z] = goal, far = Math.hypot(x + 0.5 - player.pos.x, y + 0.5 - player.pos.y - 1, z + 0.5 - player.pos.z), w = innerWidth, h = innerHeight, edge = 54;
  spot.set(x + 0.5, y + 1.15, z + 0.5).project(camera); const behind = spot.z > 1;
  let sx = (spot.x * (behind ? -1 : 1) + 1) / 2 * w, sy = (1 - spot.y * (behind ? -1 : 1)) / 2 * h, turn = 0;
  if (behind || sx < edge || sx > w - edge || sy < edge || sy > h - edge) {      // it's off the screen: from the edge, the way to turn
    let dx = sx - w / 2, dy = sy - h / 2; if (behind && Math.abs(dx) < 1) dx = 1;
    const k = Math.min((w / 2 - edge) / Math.abs(dx || 1e-6), (h / 2 - edge - 70) / Math.abs(dy || 1e-6)); sx = w / 2 + dx * k; sy = h / 2 + dy * k; const c = card.getBoundingClientRect(); if (sx < c.right + edge && sy < c.bottom + edge) sx = c.right + edge;      // beside the card, not under it
    turn = Math.round((Math.atan2(dy, dx) * 180 / Math.PI - 90) / 45) * 45;
  }
  arrow.style.transform = `translate(${Math.round(sx)}px,${Math.round(sy)}px)`; arrow.firstChild.style.setProperty('--turn', `${turn}deg`);
  const text = far > 5 ? `${Math.round(far)} blocks` : ''; if (arrow.lastChild.textContent !== text) arrow.lastChild.textContent = text;
}
requestAnimationFrame(point);

// ----- keeping up -----
setInterval(() => {
  const t = performance.now();
  if (G.state === 'title') { if (on() || tip) { at = -1; tip = null; goal = null; draw(); } return; }
  if (!on()) {
    if (tip) { if (tip.done?.(tip.was) || t > (tip.until || Infinity)) { if (tip.id) uiClick(); tip = null; } }
    else if (G.tutorial === 'done' && survival() && G.state === 'playing') {
      const n = TIPS.find(x => !told.has(x.id) && x.when()); if (n) { told.add(n.id); G.told = [...told]; tip = { ...n, was: n.start?.(), until: t + 25000 }; save(); }
    }
    draw(); return;
  }
  watch();
  let ticked = false;
  steps.forEach((s, i) => { if (!s.ok && s.done(m, ever, steps.slice(0, i).every(x => x.ok))) { s.ok = ticked = true; looked = 0; } });
  if (ticked) uiClick();
  const s = next();
  if (!s) { wait ||= t; if (t - wait > 1100 && G.state !== 'dialog') begin(at + 1); }
  else if (t - looked > 1500) { looked = t; goal = s.mark ? s.mark() : null; }
  if (!s) goal = null;
  draw();
}, 100);
const press = down => e => { for (const k of card.querySelectorAll('kbd[data-key]')) if (k.dataset.key.split(' ').includes(e.code)) k.classList.toggle('down', down); };
addEventListener('keyup', press(false), true); addEventListener('blur', () => card.querySelectorAll('kbd.down').forEach(k => k.classList.remove('down')));
addEventListener('keydown', e => {
  press(true)(e);
  if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  if (e.code !== 'Tab' || !(G.state === 'playing' || (G.state === 'inventory' && !card.classList.contains('hidden'))) || (!on() && !tip)) return;
  e.preventDefault(); if (e.repeat) return; if (on()) begin(at + 1); else tip = null; draw();
}, true);
$('tutorialBtn').onclick = () => { if (on()) stop(); else { ever = {}; tip = null; plan = parts(); begin(0); } resume(); };

/** For mods (api.lesson): what their parts can use. */
export const lessonTools = { has, nearest: (name, by) => { const is = n => b => (n instanceof RegExp ? n.test(b.name) : b.name === n); if (!by) return nearest(is(name)); const a = nearest(is(by)); return a && nearest(is(name), null, a, 8); } };
