// The tutorial: the first time someone enters a world (or after it was started over), a card at the top of the screen
// walks them through the basics. A step is finished by doing it. The server keeps who has done it with the world
// (playerState in save.js), so a world that is replaced or reset teaches again.
import { G } from './state.js';
import './loop.js';   // load order: the module before this one runs first
import { BLOCKS, getBlock, hooks, settings } from './engine.js';
import { player } from './player.js';
import { net } from './net.js';
import { save } from './save.js';
import { uiClick } from './weather.js';
import { $, resume } from './ui.js';

const survival = () => G.mode === 'survival', build = () => G.rules?.build !== false;
const has = test => G.inv.some(s => s && test(s.item)), isLog = n => n === 'log' || n.endsWith('_log');
const trees = () => settings.worldType === 'normal' || near(b => isLog(b.name));
const inTable = () => G.state === 'inventory' && G.craftSize === 3;
/** Is there such a block around the player? */
function near(test, r = 20) {
  const ids = new Set(BLOCKS.map((b, i) => b && test(b) ? i : 0)); ids.delete(0); ids.delete(undefined);
  const x0 = Math.floor(player.pos.x), y0 = Math.floor(player.pos.y), z0 = Math.floor(player.pos.z);
  for (let y = y0 - 5; y <= y0 + 7; y++) for (let x = x0 - r; x <= x0 + r; x++) for (let z = z0 - r; z <= z0 + r; z++) if (ids.has(getBlock(x, y, z))) return true;
  return false;
}

// keys: what to press; text: what for; done(m): m holds what the player did since the step began (see watch() and did());
// when: whether it makes sense in this world; inside: the step that opens the screen it happens in; show: what on the screen it's about
const STEPS = [
  { id: 'look', keys: ['Mouse'], text: 'Look around.', done: m => m.turned > 1.5 },
  { id: 'walk', keys: ['W', 'A', 'S', 'D'], text: 'Walk a few steps.', done: m => m.walked > 4 },
  { id: 'jump', keys: ['Space'], text: 'Jump. You need it to climb up a block.', done: m => m.jumped },
  { id: 'run', keys: ['Shift', 'W'], text: 'Hold both to run.', done: m => m.ran > 5 },
  { id: 'fly', keys: ['F'], text: 'Fly. Space takes you up and Shift takes you down. F again and you walk.', when: () => G.mode === 'creative', done: m => m.flew && !player.flying },
  { id: 'break', keys: ['Left click'], text: 'Hold it down on the ground to dig up a block.', when: build, done: m => m.break },
  { id: 'pickup', text: 'Walk over what came out of it to pick it up.', when: () => survival() && build() && !ever.pickup, done: () => ever.pickup },
  { id: 'hotbar', keys: ['1', '–', '9'], text: 'Choose what you hold. Scrolling works too.', show: '#hotbar', done: m => m.selected },
  { id: 'place', keys: ['Right click'], text: 'Hold a block, and click where you want to put it.', when: () => build() && survival(), show: '#hotbar', done: m => m.place },
  { id: 'pack', keys: ['E'], text: 'Open your inventory.', done: () => G.state === 'inventory' && !G.craftSize },
  { id: 'take', text: 'Click any block to take some, then click a square in the hotbar to put it there.', inside: 'pack', when: () => G.mode === 'creative', done: m => m.moved },
  { id: 'move', text: 'Click a thing to pick it up, and click a square to put it down.', inside: 'pack', when: () => survival() && G.inv.some(Boolean), done: m => m.moved },
  { id: 'recipes', text: 'Open Recipes. It shows how to make everything.', inside: 'pack', show: '[data-inv=recipes]', done: () => $('invCard').classList.contains('showRecipes') },
  { id: 'close', keys: ['E'], text: 'Close it again. Esc works too.', done: () => G.state === 'playing' },
  { id: 'place2', keys: ['Right click'], text: 'Hold a block, and click where you want to put it.', when: () => build() && !survival(), show: '#hotbar', done: m => m.place },
  { id: 'log', keys: ['Left click'], text: 'Break a tree trunk, and pick up the log.', when: () => survival() && build() && trees(), done: () => has(isLog) },
  { id: 'table', keys: ['Right click'], text: () => near(b => b.name === 'crafting_table', 8) || !has(n => n === 'crafting_table') ? 'Open a crafting table.' : 'Put your crafting table down, and click it to open it.',
    when: () => survival() && build() && has(isLog) && (has(n => n === 'crafting_table') || near(b => b.name === 'crafting_table')), done: inTable },
  { id: 'craft', text: 'Put the log in the grid, and take the planks it makes.', inside: 'table', when: () => survival() && build() && has(isLog), show: '#craftWrap', done: m => m.craft },
  { id: 'use', keys: ['Right click'], text: 'Open a door or a chest.', when: () => near(b => b.toggle || b.container), done: m => m.use || (G.state === 'inventory' && G.box) },
  { id: 'eat', text: 'Keep an eye on these. To eat, hold food and right-click. To drink, right-click water with an empty hand.', when: () => survival() && (settings.hunger || settings.thirst), show: '#vitals', done: m => m.time > 9 },
  { id: 'book', keys: ['B'], text: 'Read your book.', when: () => has(n => n === 'book'), done: () => !!document.querySelector('.bookWin') },
  { id: 'chat', keys: ['T'], text: 'Talk to everyone here. Enter sends it.', when: () => !net.single && G.rules?.chat !== false, done: () => G.state === 'chat' },
  { id: 'pause', keys: ['Esc'], text: 'Pause. Every key is listed there, under Controls.', done: () => G.state === 'paused' },
];

const card = document.createElement('div'); card.id = 'lesson'; card.className = 'hidden'; card.setAttribute('role', 'status'); document.body.appendChild(card);
let at = -1, m = null, was = null, finished = 0, shown = '';   // the step (-1: no tutorial), what was done in it, how things were a moment ago
let ever = {};   // what was done in any step: something can be picked up before it's asked for
const on = () => at >= 0;

function begin(i) {
  while (i < STEPS.length && STEPS[i].when && !STEPS[i].when()) i++;
  if (i >= STEPS.length) return stop();
  at = i; G.tutorial = STEPS[i].id; finished = 0; shown = '';
  m = { turned: 0, walked: 0, ran: 0, time: 0 }; was = null;
}
/** Finished or skipped: it doesn't come back in this world, unless someone asks for it. */
function stop() { at = -1; G.tutorial = 'done'; draw(); save(); }
/** Entering a world: due says whether the server thinks this player still has the tutorial to do, and from is where they were in it. */
hooks.tutorial = (due, from) => { at = -1; ever = {}; G.tutorial = due ? null : 'done'; draw(); if (due) begin(Math.max(0, STEPS.findIndex(s => s.id === from))); };
/** Something the player just did (interaction.js, ui.js): 'break', 'pickup', 'place', 'craft' or 'use'. */
hooks.did = what => { if (on()) m[what] = ever[what] = true; };

function watch(dt) {
  const p = player.pos, now = { x: p.x, z: p.z, yaw: player.yaw, pitch: player.pitch, sel: G.selected, cur: !!G.cursor };
  if (was && G.state === 'playing') {
    const far = Math.min(3, Math.hypot(now.x - was.x, now.z - was.z)); m.walked += far; if (player.sprinting) m.ran += far;
    m.turned += Math.min(1.5, Math.abs(now.yaw - was.yaw) + Math.abs(now.pitch - was.pitch));
    if (now.sel !== was.sel) m.selected = true;
    if (player.flying) m.flew = true;
    m.time += dt;
  }
  if (was?.cur && !now.cur && G.state === 'inventory') m.moved = true;
  was = now;
}
function draw() {
  let s = on() ? STEPS[at] : null;
  const inside = G.state === 'inventory';
  if (s?.inside && !inside && !finished) s = STEPS.find(x => x.id === s.inside);      // it happens in a screen that isn't open: how to open it
  const see = s && (G.state === 'playing' || (inside && (s.inside || s.id === 'close' || finished)));
  card.classList.toggle('hidden', !see); $('tutorialBtn').textContent = on() ? 'Skip tutorial' : 'Tutorial';
  for (const el of document.querySelectorAll('.taught')) if (!see || !s.show || !el.matches(s.show)) el.classList.remove('taught');
  if (!see) { shown = ''; return; }
  if (s.show) document.querySelector(s.show)?.classList.add('taught');
  const text = typeof s.text === 'function' ? s.text() : s.text, key = `${s.id}|${text}|${!!finished}|${inside}`;
  if (key === shown) return; shown = key;
  const row = document.createElement('div'); row.className = 'lessonRow';
  for (const k of s.keys || []) { const e = document.createElement(k === '–' ? 'span' : 'kbd'); e.textContent = k; row.appendChild(e); }
  const t = document.createElement('span'); t.className = 'lessonText'; t.textContent = text; row.appendChild(t);
  const foot = document.createElement('div'); foot.className = 'lessonFoot';
  const bar = document.createElement('i'), full = document.createElement('b'); full.style.width = `${Math.round((at + (finished ? 1 : 0)) / STEPS.length * 100)}%`; bar.appendChild(full);
  const tab = document.createElement('kbd'); tab.textContent = 'Tab'; const skip = document.createElement('span'); skip.textContent = 'Skip'; foot.append(bar, tab, skip);
  card.replaceChildren(row, foot); card.classList.toggle('lessonDone', !!finished); card.classList.toggle('inside', inside);
}
let last = performance.now();
setInterval(() => {
  const now = performance.now(), dt = (now - last) / 1000; last = now;
  if (!on()) return;
  if (G.state === 'title') { at = -1; draw(); return; }
  watch(dt);
  if (finished) { if (now - finished > 650) begin(at + 1); }
  else if (STEPS[at].done(m)) { finished = now; uiClick(); }
  draw();
}, 100);
addEventListener('keydown', e => {
  if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  if (e.code !== 'Tab' || !on() || !(G.state === 'playing' || (G.state === 'inventory' && !card.classList.contains('hidden')))) return;
  e.preventDefault(); if (!e.repeat) { begin(at + 1); draw(); }
}, true);
$('tutorialBtn').onclick = () => { if (on()) stop(); else { ever = {}; begin(0); } resume(); };

