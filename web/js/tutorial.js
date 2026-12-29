// The tutorial. The first time someone enters a world (or after it was started over), a window asks whether they want one. If they do, it takes them
// through it a step at a time: a card at the top of the screen says what to do now, an arrow points to where, and it waits until they've done it. Steps that
// make no sense here, or are already as they should be, are left out. It's about the game itself, the same in every world, and never about what one world is for.
// Afterwards a few things are explained the first time they matter: hunger, thirst, the dark.
// The server keeps how far each player got with the world (playerState in save.js), so a world that's replaced or reset asks again.
import { G } from './state.js';
import './loop.js';   // load order: the module before this one runs first
import { BLOCKS, ITEMS, getBlock, hooks, settings } from './engine.js';
import { on as when } from './scripting.js';
import { player } from './player.js';
import { camera } from './render.js';
import { net } from './net.js';
import { save } from './save.js';
import { torchesBurn } from './inventory.js';
import { uiClick } from './weather.js';
import { $, resume } from './ui.js';
import { ask } from './mods.js';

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
const tree = () => nearest(isLog, ofATree), isTable = n => n === 'crafting_table', table = () => nearest(b => isTable(b.name));
const close = p => !!p && Math.abs(p[1] - player.pos.y) < 4 && Math.hypot(p[0] + .5 - player.pos.x, p[2] + .5 - player.pos.z) < 9;
const ROCK = /^(stone|granite|diorite|andesite|basalt|limestone|sandstone|red_sandstone|marble|slate|shale|coal_ore|iron_ore)$/, isRock = (x, y, z) => ROCK.test(BLOCKS[getBlock(x, y, z)].name);
/** The nearest bare rock you can stand in front of outdoors, or null: rock that goes down, and not something somebody built. */
function cliff(r = 28) {
  const x0 = Math.floor(player.pos.x), y0 = Math.floor(player.pos.y), z0 = Math.floor(player.pos.z); let best = null, far = 1e9;
  for (let x = x0 - r; x <= x0 + r; x++) for (let z = z0 - r; z <= z0 + r; z++) {
    let y = y0 + 12; while (y > y0 - 8 && !BLOCKS[getBlock(x, y, z)].solid) y--;
    const d = (x - x0) ** 2 + (z - z0) ** 2 + 4 * (y - y0) ** 2; if (d < far && y < y0 + 12 && isRock(x, y, z) && isRock(x, y - 1, z) && isRock(x, y - 2, z) && !getBlock(x, y + 1, z)) { best = [x, y, z]; far = d; }
  }
  return best;
}
/** How many of these there are in the pack, on the mouse and in the crafting grid. */
const count = test => [...G.inv, G.cursor, ...(G.craft || [])].reduce((n, s) => n + (s && test(s.item) ? s.count : 0), 0);
const isPlank = n => n === 'planks' || n.endsWith('_planks'), isStick = n => n === 'stick', isPick = n => ITEMS[n]?.tool?.type === 'pickaxe';

const door = () => nearest(b => b.name.endsWith('_door'));
const away = p => (p ? Math.hypot(p[0] + .5 - player.pos.x, p[2] + .5 - player.pos.z) : 99);
let way = null;      // where the step about walking leads

// A part: { id, title, mode, when, steps }. A step: text, and more (a line of detail); keys, what to press ('mouse', 'left' and 'right' draw the mouse); done(m): is
// it done, given what the player did since the step began; when: does it make sense here; mark(): where the arrow points; show: what on the screen it's
// about; inside: it's done in this screen ('pack' or 'table'), so when it's closed the keys are the ones that open it.
// m: { turned, walked, ran, jumped, flew, selected, pack, moved, break, place, pickup, craft, use, out }, where out is the names of the blocks they took out.
const PARTS = [
  { id: 'move', title: 'Getting around', steps: [
    { text: 'Look around', keys: ['mouse'], more: 'Turn all the way round.', done: m => m.turned > 4 },
    { text: 'Walk to the arrow', keys: ['W', 'A', 'S', 'D'], when: () => { way = door(); return away(way) > 4; }, mark: () => way, done: () => away(way) < 3 },
    { text: 'Walk around', keys: ['W', 'A', 'S', 'D'], when: () => away(way) <= 4 || !way, done: m => m.walked > 6 },
    { text: 'Hold Shift and run', keys: ['Shift', '+', 'W'], done: m => m.ran > 6 },
    { text: 'Jump', keys: ['Space'], more: 'It gets you up onto a block.', done: m => m.jumped },
    { text: 'Take off', keys: ['F'], when: () => G.mode === 'creative', done: m => m.flew },
    { text: 'Land again', keys: ['F'], more: 'While you fly, Space takes you up and Shift takes you down.', when: () => G.mode === 'creative', done: () => !player.flying },
  ] },
  { id: 'build', title: 'Digging and building', mode: 'survival', when: build, steps: [
    { text: 'Dig up a block of ground', keys: ['left'], more: 'Look at the ground outside, and hold the button down until it breaks.', done: m => m.break },
    { text: 'Walk over it to pick it up', keys: ['W', 'A', 'S', 'D'], done: m => m.pickup },
    { text: 'Hold it in your hand', keys: ['1', '–', '9'], more: 'The numbers are the squares at the bottom of the screen. The mouse wheel works too.', show: '#hotbar', done: m => (m.selected || G.selected !== undefined) && BLOCKS[ITEMS[G.inv[G.selected]?.item]?.block ?? 0]?.id > 0 },
    { text: 'Put it back down', keys: ['right'], more: 'Look at the spot where you want it.', done: m => m.place },
  ] },
  { id: 'make', title: 'Building', mode: 'creative', when: build, steps: [
    { text: 'Open your inventory', keys: ['E'], done: m => m.pack },
    { text: 'Take a block', inside: 'pack', more: 'Click any block, then click a square in the bottom row.', done: m => m.moved },
    { text: 'Put it down', keys: ['right'], more: 'E closes the inventory. Hold the block with 1 to 9 or the mouse wheel.', done: m => m.place },
    { text: 'Break it', keys: ['left'], done: m => m.break },
  ] },
  { id: 'things', title: 'Your things', mode: 'survival', steps: [
    { text: 'Open your inventory', keys: ['E'], done: m => m.pack },
    { text: 'Move something to another square', inside: 'pack', more: 'Click it, then click the square.', when: () => G.inv.some(Boolean), done: m => m.moved },
    { text: 'Look through the recipes', inside: 'pack', show: '[data-inv=recipes]', more: 'They show how to make everything.', done: () => $('invCard').classList.contains('showRecipes') && G.state === 'inventory' },
    { text: 'Close it', keys: ['E'], done: () => G.state === 'playing' },
  ] },
  { id: 'craft', title: 'Crafting', mode: 'survival', when: () => build() && (has(isTable) || table()), steps: [
    { text: 'Get two logs', keys: ['left'], more: 'Break the trunk of a tree, and pick up what falls out.', mark: tree, done: () => count(logItem) >= 2 || count(isPlank) >= 5 },
    { text: 'Put your crafting table down', keys: ['right'], more: 'Hold it, and click the ground.', when: () => has(isTable) && !close(table()), done: () => close(table()) },
    { text: 'Open the crafting table', keys: ['right'], mark: table, done: () => G.state === 'inventory' && G.craftSize === 3 },
    { text: 'Make planks', keys: ['left'], inside: 'table', show: '#craftWrap', more: 'Put the logs in the grid, then hold Shift and click the planks to take them all', done: () => count(isPlank) >= 5 },
    { text: 'Make sticks', keys: ['right'], inside: 'table', show: '#craftWrap', more: 'Pick up the planks, and right-click two squares, one above the other. Then Shift-click the sticks', done: () => count(isStick) >= 2 },
    { text: 'Make a pickaxe', keys: ['right'], inside: 'table', show: '#craftWrap', more: 'Three planks along the top, and two sticks under the middle one. Then Shift-click it', done: () => count(isPick) > 0 },
  ] },
  { id: 'mine', title: 'Mining', mode: 'survival', when: () => build() && has(isPick), steps: [
    { text: 'Hold your pickaxe', keys: ['1', '–', '9'], more: 'If it isn\'t in the bottom row, press E and move it there.', show: '#hotbar', done: () => G.state === 'playing' && isPick(G.inv[G.selected]?.item) },
    { text: 'Mine some stone', keys: ['left'], more: () => (cliff() ? 'Hold the button down until it breaks. Without a pickaxe, stone gives you nothing.' : 'There\'s stone under the dirt. Dig down to it, a step at a time.'), mark: cliff, done: m => m.out.some(n => ROCK.test(n)) },
    { text: 'Pick it up', keys: ['W', 'A', 'S', 'D'], more: 'With stone you can make better tools.', done: m => m.pickup },
  ] },
  { id: 'last', title: 'Before you go', steps: [
    { text: 'Open the chat', keys: ['T'], more: 'Everyone here can read it. Enter sends.', when: () => !net.single && G.rules?.chat !== false, done: () => G.state === 'chat' },
    { text: 'Find the list of keys', keys: ['Esc'], more: 'It\'s under Controls. You can start this tutorial again from there too.', done: () => G.state === 'paused' },
  ] },
];
// The first time it matters. when: now; done: they've done it; after: how long it stays, in seconds, if they don't
const TIPS = [
  { id: 'hungry', title: 'You\'re getting hungry', text: 'Hold some food and right-click to eat it.', keys: ['right'], when: () => settings.hunger && player.hunger < 13, start: () => player.hunger, done: h => player.hunger > h + 0.5 },
  { id: 'thirsty', title: 'You\'re getting thirsty', text: 'Hold a flask of water and right-click to drink.', keys: ['right'], when: () => settings.thirst && player.thirst < 13, start: () => player.thirst, done: h => player.thirst > h + 0.5 },
  { id: 'dark', title: 'It\'s getting dark', text: () => has(n => n === 'torch') ? `Hold a torch. It burns for ${settings.torchMinutes} minutes, even if you put it away.` : 'You need a torch. A piece of coal and a stick make four.', when: () => torchesBurn() && settings.daylight && G.dayTime > 0.49 && G.dayTime < 0.9 && !G.torch, done: () => G.torch },
];
const card = document.createElement('div'); card.id = 'lesson'; card.className = 'hidden'; card.setAttribute('role', 'status');
const arrow = document.createElement('div'); arrow.id = 'lessonArrow'; arrow.className = 'hidden'; arrow.innerHTML = '<i></i><b></b>'; document.body.append(card, arrow);
let at = -1, steps = [], n = 0, m = null, was = null, good = 0, shown = '';   // the part that's on (-1: none), its steps, the one to do now, what was done since it began, how things were a moment ago, when it was done
let tip = null, told = new Set(), goal = null, looked = 0;
const on = () => at >= 0, next = () => steps[n];
const REOPEN = { pack: ['E'], table: ['right'] };
const open = name => (name === 'pack' ? inPack() : G.state === 'inventory' && G.craftSize === 3);
const fresh = () => ({ turned: 0, walked: 0, ran: 0, out: [] });
const forMode = p => !p.mode || (p.mode === 'survival') === survival(), fits = p => forMode(p) && (!p.when || p.when());

function begin(i) {
  for (; i < PARTS.length; i++) { if (!fits(PARTS[i])) continue; steps = PARTS[i].steps; if (step(i, 0)) return; }
  stop(true);
}
/** Go on to the first step from here that isn't done already. False if there's none left in this part. */
function step(i, k) {
  const got = m?.break && m.pickup; m = fresh(); m.pickup = got; was = null;      // (what you dig up can be in your pack before the step that says so)
  for (; k < steps.length; k++) {
    const s = steps[k]; if (s.when && !s.when() || s.done(m)) continue;
    at = i; n = k; G.tutorial = PARTS[i].id; good = 0; shown = ''; looked = 0; goal = null; return true;
  }
  return false;
}
const onward = () => { if (!step(at, n + 1)) begin(at + 1); };
/** Finished, stopped or not wanted: it doesn't ask again in this world. */
function stop(finished = false) {
  const wasOn = on(); at = -1; good = 0; G.tutorial = 'done'; steps = []; goal = null;
  if (wasOn && finished) tip = { title: 'That\'s the tutorial', text: 'The rest is up to you.', keys: [], until: performance.now() + 7000 };
  else if (!finished) tip = { title: 'No tutorial, then', text: 'If you want it later, press Esc and choose Tutorial.', keys: ['Esc'], until: performance.now() + 9000 };
  draw(); save();
}
/** Ask whether they want it, and start if they do. from: the part they were in when they left, if they were. */
async function offer(from = null) {
  const back = PARTS.findIndex(p => p.id === from), yes = back > 0 ? 'Carry on' : 'Yes, show me', r = await ask('tutorial', back > 0 ? { title: 'Carry on with the tutorial?', text: 'You were in the middle of it when you left.', buttons: [yes, 'No thanks'] } :
    { title: 'Would you like a tutorial?', text: `It shows you how to move, ${survival() ? 'dig, build, craft and mine' : 'fly and build'}. You do each thing yourself, one step at a time.`, buttons: [yes, 'No thanks'] });
  if (G.state === 'title') return;
  if (r?.button !== yes) return stop();
  tip = null; begin(Math.max(0, back)); draw();
}
/** Entering a world: due says whether the server thinks this player still has the tutorial to do, and from is where they were in it. */
hooks.tutorial = (due, from) => {
  at = -1; tip = null; told = new Set(G.told || []); G.tutorial = due ? null : 'done'; draw();
  if (due) setTimeout(() => { if (G.state !== 'title' && !on() && G.tutorial !== 'done') offer(from); }, 1500);      // (its mods have started by then)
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
  $('tutorialBtn').textContent = on() ? 'Stop the tutorial' : 'Tutorial';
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
  const head = elt('h3', '', PARTS[at].title), pips = elt('span', 'lessonPips'); PARTS.forEach((p, i) => { if (forMode(p)) pips.append(elt('i', i < at ? 'did' : i === at ? 'now' : '')); }); head.append(pips);
  const row = elt('div', 'lessonRow next'); row.append(...(good ? [elt('i', 'lessonBox')] : []), elt('span', 'lessonText', now.text), keyRow(keysOf(now)));
  const foot = elt('div', 'lessonFoot'); foot.append(elt('kbd', '', 'Tab'), elt('span', '', 'Skip this step'), elt('kbd', '', 'Esc'), elt('span', '', 'Stop the tutorial'));
  card.replaceChildren(head, row, ...(say(now.more) ? [elt('p', '', say(now.more))] : []), foot);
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
    const k = Math.min((w / 2 - edge) / Math.abs(dx || 1e-6), (h / 2 - edge - 70) / Math.abs(dy || 1e-6)); sx = w / 2 + dx * k; sy = h / 2 + dy * k; const c = card.getBoundingClientRect(); if (sx > c.left - edge && sx < c.right + edge && sy < c.bottom + edge) sy = c.bottom + edge;      // under the card, not behind it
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
  watch(); const s = next();
  if (good) { if (t - good > 900) onward(); }
  else if (s.done(m)) { good = t; goal = null; uiClick(); }
  else if (t - looked > 1000) { looked = t; goal = s.mark ? s.mark() : null; }
  draw();
}, 100);
const press = down => e => { for (const k of card.querySelectorAll('kbd[data-key]')) if (k.dataset.key.split(' ').includes(e.code)) k.classList.toggle('down', down); };
addEventListener('keyup', press(false), true); addEventListener('blur', () => card.querySelectorAll('kbd.down').forEach(k => k.classList.remove('down')));
addEventListener('keydown', e => {
  press(true)(e);
  if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  if (e.code !== 'Tab' || !(G.state === 'playing' || (G.state === 'inventory' && !card.classList.contains('hidden'))) || (!on() && !tip)) return;
  e.preventDefault(); if (e.repeat) return; if (on()) onward(); else tip = null; draw();
}, true);
$('tutorialBtn').onclick = () => { if (on()) { stop(); resume(); } else { resume(); setTimeout(offer, 60); } };
