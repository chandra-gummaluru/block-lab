// The tutorial: a world that's always there on the title screen, for anybody and as often as they like. It's a real
// piece of country (meadow.js), only in the player's own browser, and they're led through it a step at a time: a card
// at the top of the screen says what to do now, an arrow points to where, and it waits until they've done it. Nothing
// else works meanwhile: they can go no further than the step they're at, break only the marked block, put it only in
// the marked spot, and make only what's asked for (hooks.may). At the end they can leave, or stay and do as they
// like. It's about the game itself and never about what one world is for.
// In every other world, a line says so when you're getting hungry or thirsty, or the first time it gets dark.
import { G } from './state.js';
import './loop.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { B, CROSS, ITEMS, SOLID, getBlock, getChunk, hooks, settings } from './engine.js';
import { AREAS, CAMP, SPOTS, START, within } from './meadow.js';
import { on as when } from './scripting.js';
import { player } from './player.js';
import { camera, scene } from './render.js';
import { stepOut } from './net.js';
import { quitToTitle, save } from './save.js';
import { addItem, selectSlot, torchesBurn } from './inventory.js';
import { uiClick } from './weather.js';
import { $ } from './ui.js';
import { ask } from './mods.js';

const survival = () => G.mode === 'survival';
const inPack = () => G.state === 'inventory' && !G.craftSize && !G.box;
/** How many of these there are in the pack, on the mouse and in the crafting grid. */
const count = test =>
  [...G.inv, G.cursor, ...(G.craft || [])].reduce((n, s) => n + (s && test(s.item) ? s.count : 0), 0);
const isLog = n => n === 'log' || n.endsWith('_log');
const isPlank = n => n === 'planks' || n.endsWith('_planks');
const isStick = n => n === 'stick';
const isPick = n => ITEMS[n]?.tool?.type === 'pickaxe';
const isDirt = n => n === 'dirt';
const held = () => G.inv[G.selected]?.item || '';
const away = ([x, , z]) => Math.hypot(x + 0.5 - player.pos.x, z + 0.5 - player.pos.z);
const there = ([x, y, z], b) => getBlock(x, y, z) === B[b];

const trunk = () => {
  const [x, y, z] = SPOTS.tree;
  const out = [];
  for (let k = 0; k < 4; k++) if (there([x, y + k, z], 'log')) out.push([x, y + k, z]);
  return out;
};

/** If they've used up what a step needs, they get it back. */
const late = () => performance.now() - m.since > 9000;

const need = (test, n, item) => {
  const k = n - count(test);
  if (k > 0) addItem(item, k);
};

// A part: { id, title, steps }. A step: text, and more (a line of detail); keys, what to press ('mouse', 'left' and
// 'right' draw the mouse); done(m): is it done, given what the player did since the step began; start: what happens
// as it begins; mark: where the arrow points; show: what on the screen it's about; inside: it's done in this screen
// ('pack' or 'table'), so when it's closed the keys are the ones that open it. What they're allowed: learn, a way of
// moving that they have from now on; area, where they can go (AREAS in meadow.js), from now on; cells(), the blocks
// they can break, with: only holding this; put, where they can put what they hold; make, what they can craft; fix:
// puts right what they've wasted.
// m: { turned, walked, ran, jumped, flew, selected, pack, moved, break, place, pickup, craft, use, out }, where out
// is the names of the blocks they took out.
const PARTS = [
  {
    id: 'move',
    title: 'Moving',
    steps: [
      { text: 'Look around', keys: ['mouse'], more: 'Move the mouse.', area: 'walk', done: m => m.turned > 3 },
      {
        text: 'Walk to the arrow',
        keys: ['W', 'A', 'S', 'D'],
        learn: 'walk',
        mark: SPOTS.walk,
        done: () => away(SPOTS.walk) < 1.8,
      },
      {
        text: 'Jump up the step',
        keys: ['Space'],
        more: 'Jump while you walk forward.',
        learn: 'jump',
        area: 'step',
        mark: SPOTS.step,
        done: () => player.pos.y >= 51.9 && away(SPOTS.step) < 2.6,
      },
      {
        text: 'Run to the next arrow',
        keys: ['Shift', '+', 'W'],
        more: "Hold Shift as you walk. Jump if there's something in the way.",
        learn: 'run',
        area: 'run',
        mark: () => SPOTS.run[player.pos.z > SPOTS.run[0][2] + 2 ? 0 : 1],
        done: m => m.ran > 5 && away(SPOTS.run[1]) < 2.2,
      },
    ],
  },
  {
    id: 'build',
    title: 'Digging and building',
    steps: [
      {
        text: 'Dig up the marked block',
        keys: ['left'],
        more: 'Look at it, and hold the button down until it breaks.',
        area: 'build',
        cells: () => [SPOTS.dirt],
        mark: SPOTS.dirt,
        done: () => !there(SPOTS.dirt, 'grass'),
      },
      {
        text: 'Walk over it to pick it up',
        keys: ['W', 'A', 'S', 'D'],
        mark: SPOTS.dirt,
        fix: () => {
          if (late()) need(isDirt, 1, 'dirt');
        },
        done: () => count(isDirt) > 0,
      },
      {
        text: 'Hold it in your hand',
        keys: ['1', '–', '9'],
        more: 'Each square at the bottom of the screen has a number. The mouse wheel works too.',
        show: '#hotbar',
        done: () => isDirt(held()),
      },
      {
        text: 'Put it in the marked spot',
        keys: ['right'],
        more: 'Look at the ground there.',
        put: SPOTS.put,
        with: isDirt,
        mark: SPOTS.put,
        done: () => there(SPOTS.put, 'dirt'),
      },
    ],
  },
  {
    id: 'craft',
    title: 'Crafting',
    steps: [
      {
        text: 'Get two logs from the tree',
        keys: ['left'],
        more: 'Hold the button down on the trunk, and pick up what falls out.',
        area: 'camp',
        cells: trunk,
        mark: SPOTS.tree,
        fix: () => {
          if (!trunk().length && late()) need(isLog, 2, 'log');
        },
        done: () => count(isLog) >= 2,
      },
      { text: 'Open your inventory', keys: ['E'], pack: true, done: m => m.pack },
      {
        text: 'Move the logs to another square',
        inside: 'pack',
        pack: true,
        more: 'Click them, then click the square',
        done: m => m.moved,
      },
      { text: 'Close it', keys: ['E'], done: () => G.state === 'playing' },
      {
        text: 'Open the crafting table',
        keys: ['right'],
        table: true,
        mark: SPOTS.table,
        done: () => G.state === 'inventory' && G.craftSize === 3,
      },
      {
        text: 'Make planks',
        keys: ['left'],
        inside: 'table',
        table: true,
        make: isPlank,
        show: '#craftWrap',
        more: 'Put the logs in the grid, then hold Shift and click the planks to take them all',
        done: () => count(isPlank) >= 5,
      },
      {
        text: 'Make sticks',
        keys: ['right'],
        inside: 'table',
        table: true,
        make: isStick,
        show: '#craftWrap',
        more: 'Pick up the planks, and right-click two squares, one above the other. Then Shift-click the sticks',
        done: () => count(isStick) >= 2,
      },
      {
        text: 'Make a pickaxe',
        keys: ['right'],
        inside: 'table',
        table: true,
        make: isPick,
        show: '#craftWrap',
        more: 'Three planks along the top, and two sticks under the middle one. Then Shift-click it',
        fix: () => {
          if (!count(isPick)) {
            need(isPlank, 3, 'planks');
            need(isStick, 2, 'stick');
          }
        },
        done: () => count(isPick) > 0,
      },
      { text: 'Close it', keys: ['E'], done: () => G.state === 'playing' },
    ],
  },
  {
    id: 'mine',
    title: 'Mining',
    steps: [
      {
        text: 'Hold your pickaxe',
        start: () => {
          if (isPick(held())) selectSlot(8);
        },
        keys: ['1', '–', '9'],
        show: '#hotbar',
        done: () => isPick(held()),
      },
      {
        text: 'Mine the marked stone',
        keys: ['left'],
        more: 'You need a pickaxe for stone. Hold the button down until it breaks.',
        area: 'rock',
        cells: () => SPOTS.rock.filter(c => getBlock(...c)),
        with: isPick,
        mark: SPOTS.rock[0],
        done: () => !SPOTS.rock.some(c => getBlock(...c)),
      },
    ],
  },
];

// What a line on the screen says when it happens, for a few seconds. Hunger and thirst say it again the next time,
// once they've been better (over); the dark only the first time
const TIPS = [
  {
    id: 'hungry',
    title: "You're getting hungry",
    when: () => settings.hunger && player.hunger < 13,
    over: () => player.hunger > 15,
  },
  {
    id: 'thirsty',
    title: "You're getting thirsty",
    when: () => settings.thirst && player.thirst < 13,
    over: () => player.thirst > 15,
  },
  {
    id: 'dark',
    title: "It's getting dark",
    when: () => torchesBurn() && settings.daylight && G.dayTime > 0.49 && G.dayTime < 0.9 && !G.torch,
  },
];

const card = document.createElement('div');
card.id = 'lesson';
card.className = 'hidden';
card.setAttribute('role', 'status');
const arrow = document.createElement('div');
arrow.id = 'lessonArrow';
arrow.className = 'hidden';
arrow.innerHTML = '<i></i><b></b>';
document.body.append(card, arrow);
// the part that's on (-1: none), its steps, the one to do now, what was done since it began, how things were a moment
// ago, when it was done, when they last tried something else
let at = -1;
let steps = [];
let n = 0;
let m = null;
let was = null;
let good = 0;
let shown = '';
let no = 0;
let can = new Set();
let area = null; // the ways of moving they've learned, and how far they can go
// low: what they've been reminded of and hasn't got better yet
let tip = null;
let told = new Set();
let low = new Set();
let goal = null;
const on = () => at >= 0;
const next = () => steps[n];
const REOPEN = { pack: ['E'], table: ['right'] };
const open = name => (name === 'pack' ? inPack() : G.state === 'inventory' && G.craftSize === 3);
const fresh = () => ({ since: performance.now(), turned: 0, walked: 0, ran: 0, out: [] });

function step(i, k) {
  if (k >= PARTS[i].steps.length) {
    i++;
    k = 0;
  }
  if (i >= PARTS.length) return finish();
  at = i;
  n = k;
  steps = PARTS[i].steps;
  m = fresh();
  was = null;
  good = 0;
  shown = '';
  const s = steps[k];
  if (s.learn) can.add(s.learn);
  if (s.area) area = AREAS[s.area];
  s.start?.();
  goal = s.mark || null;
  outline();
}

/** A curtain over the screen until the ground they stand on is drawn. */
const curtain = document.createElement('div');
curtain.id = 'curtain';
curtain.className = 'hidden';
curtain.textContent = 'Tutorial';
document.body.append(curtain);
let since = 0;

function unveil() {
  if (
    !since ||
    (G.away &&
      !getChunk(Math.floor(player.pos.x) >> 4, Math.floor(player.pos.z) >> 4)?.mesh &&
      performance.now() - since < 20000)
  )
    return;
  since = 0;
  curtain.classList.add('hidden');
}

/** Into the tutorial, from the title screen. */
hooks.startTutorial = async () => {
  if (G.away || G.online) return;
  since = performance.now();
  curtain.classList.remove('hidden');
  tip = null;
  can = new Set();
  await stepOut(CAMP, START);
  if (G.away) {
    step(0, 0);
    draw();
  }
};

async function finish() {
  at = -1;
  goal = null;
  outline();
  draw();
  const r = await ask('tutorial', {
    title: "That's the tutorial",
    text: "You can move, build, craft and mine. A few more keys: Q drops what you're holding, B reads the book you have with you, and T is for talking to the others in your world.",
    buttons: ['Leave', 'Stay a while'],
  });
  if (G.away && r?.button === 'Leave') quitToTitle();
}

// ----- what they're allowed: only what the step is about -----
const same = (a, b) => a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
const cell = t => [t.x, t.y, t.z];

const RULES = {
  walk: () => can.has('walk'),
  run: () => can.has('run'),
  jump: () => can.has('jump'),
  break: (s, t) =>
    (!!s.cells && !!t && CROSS[t.id]) ||
    (!!s.cells && !!t && (!s.with || s.with(held())) && s.cells().some(c => same(c, cell(t)))),
  use: (s, t) =>
    !!t &&
    (s.table
      ? t.id === B.crafting_table
      : !!s.put && s.with(held()) && same(s.put, [t.x + t.normal[0], t.y + t.normal[1], t.z + t.normal[2]])),
  pack: s => !!s.pack,
  craft: (s, item) => !!s.make?.(item) && !s.done(m),
};

hooks.may = (what, on2) => {
  // (there's nobody to talk to, and no books)
  if (!G.away) return true;
  if (!on()) return !['chat', 'book', 'console'].includes(what);
  const s = next();
  const ok = !!s && (!good || ['walk', 'run', 'jump'].includes(what)) && !!RULES[what]?.(s, on2);
  // the card shakes its head
  if (!ok && s && !good && !(what === 'break' && !on2) && performance.now() - no > 900) {
    no = performance.now();
    card.classList.remove('no');
    void card.offsetWidth;
    card.classList.add('no');
  }
  return ok;
};

let last = null; // where they last were inside it

hooks.keepIn = p => {
  if (!G.away || !on() || !area) return;
  const [x, z] = within(area, p.pos.x, p.pos.z);
  if (x === p.pos.x && z === p.pos.z) {
    last = [x, z];
    return;
  }
  const y = Math.floor(p.pos.y + 0.1);
  const shut = [-p.hw, p.hw].some(a =>
    [-p.hw, p.hw].some(b => [0, 1].some(k => SOLID[getBlock(Math.floor(x + a), y + k, Math.floor(z + b))])),
  );
  if (!shut) {
    p.pos.x = x;
    p.pos.z = z;
    last = [x, z];
  } else if (last) [p.pos.x, p.pos.z] = last;
};

/** Entering a world. */
hooks.entered = () => {
  at = -1;
  tip = null;
  low = new Set();
  told = new Set(G.told || []);
  outline();
  draw();
};

/** Something the player just did (interaction.js, ui.js): 'break', 'pickup', 'place', 'craft' or 'use'. */
hooks.did = what => {
  if (on()) m[what] = true;
};

when('blockChange', e => {
  if (on() && e.cause === 'player' && e.to === 'air') m.out.push(e.from);
});

function watch() {
  const p = player.pos;
  const now = { x: p.x, z: p.z, yaw: player.yaw, pitch: player.pitch, cur: !!G.cursor, sel: G.selected };
  if (was && G.state === 'playing') {
    const far = Math.min(3, Math.hypot(now.x - was.x, now.z - was.z));
    m.walked += far;
    if (player.sprinting) m.ran += far;
    m.turned += Math.min(1.5, Math.abs(now.yaw - was.yaw) + Math.abs(now.pitch - was.pitch));
    if (player.flying) m.flew = true;
    if (now.sel !== was.sel) m.selected = true;
  }
  if (inPack()) m.pack = true;
  if (was?.cur && !now.cur && G.state === 'inventory') m.moved = true;
  was = now;
}

// ----- the card -----
const MOUSE =
  lit => `<svg class="lessonMouse" viewBox="0 0 13 17" shape-rendering="crispEdges" aria-label="${{ mouse: 'Move the mouse', left: 'Left mouse button', right: 'Right mouse button' }[lit]}">
<path fill="#0c0b10" d="M3 0h7v1h2v2h1v11h-1v2h-2v1H3v-1H1v-2H0V3h1V1h2z"/><path fill="#d9d3c2" d="M3 1h7v1h1v1h1v11h-1v1h-1v1H3v-1H2v-1H1V3h1V2h1z"/><path fill="#0c0b10" d="M1 7h11v1H1zM6 1h1v6H6z"/>
<path class="${lit === 'left' ? 'lit' : ''}" fill="#d9d3c2" d="M3 1h3v6H1V3h1V2h1z"/><path class="${lit === 'right' ? 'lit' : ''}" fill="#d9d3c2" d="M7 1h3v1h1v1h1v4H7z"/></svg>`;

const CODES = {
  W: ['KeyW'],
  A: ['KeyA'],
  S: ['KeyS'],
  D: ['KeyD'],
  E: ['KeyE'],
  F: ['KeyF'],
  B: ['KeyB'],
  T: ['KeyT'],
  Shift: ['ShiftLeft', 'ShiftRight'],
  Space: ['Space'],
  Esc: ['Escape'],
};

const elt = (tag, cls, text) => {
  const e = document.createElement(tag);
  e.className = cls;
  if (text) e.textContent = text;
  return e;
};

function keyRow(keys = []) {
  const row = elt('span', 'lessonKeys');
  for (const k of keys) {
    if (['mouse', 'left', 'right'].includes(k)) row.insertAdjacentHTML('beforeend', MOUSE(k));
    else if (k === '–' || k === '+') row.append(elt('span', '', k));
    else {
      const e = elt('kbd', '', k);
      e.dataset.key = (CODES[k] || []).join(' ');
      row.append(e);
    }
  }
  return row;
}

const say = t => (typeof t === 'function' ? t() : t) || '';
const keysOf = s => (s.inside && !open(s.inside) ? REOPEN[s.inside] : s.keys);

/** How much of the card shows: all of it while playing, one line over a screen that's open, nothing over the menus. */
function place() {
  if (G.state === 'playing') return 'full';
  const s = next();
  if (!on() || !s) return '';
  return G.state === 'inventory' ? 'line' : '';
}

function draw() {
  const how = on() ? place() : tip && G.state === 'playing' ? 'full' : '';
  const now = on() ? next() : null;
  for (const el of document.querySelectorAll('.taught'))
    if (!how || !now?.show || !el.matches(now.show)) el.classList.remove('taught');
  card.classList.toggle('hidden', !how);
  if (!how) {
    shown = '';
    return;
  }
  if (now?.show) document.querySelector(now.show)?.classList.add('taught');
  if (how === 'full' && !on()) {
    const v = $('vitals');
    card.style.top = `${v.classList.contains('hidden') ? 12 : v.offsetTop + v.offsetHeight + 16}px`;
  } else card.style.top = '';
  const key = on() ? `${PARTS[at].id}|${n}|${!!good}|${how}|${say(now.more) + keysOf(now)}` : `tip|${tip.id}`;
  if (key === shown) return;
  const same = shown.split('|').slice(0, 2).join() === key.split('|').slice(0, 2).join();
  shown = key;
  card.className = `${on() && how === 'full' ? 'step' : how}${good ? ' good' : ''}${same ? '' : ' enter'}`;
  if (!on()) {
    card.classList.add('tip');
    card.replaceChildren(elt('h3', '', tip.title));
    return;
  }
  if (how === 'line') {
    const row = elt('div', 'lessonRow next');
    row.append(
      ...(good ? [elt('i', 'lessonBox')] : []),
      elt(
        'span',
        'lessonText',
        good
          ? 'Done!'
          : [now.text, say(now.more)]
              .filter(Boolean)
              .join('. ')
              .replace(/([^.])$/, '$1.'),
      ),
      ...(good ? [] : [keyRow(keysOf(now))]),
    );
    card.replaceChildren(row);
    return;
  }
  const head = elt('h3', '', PARTS[at].title);
  const pips = elt('span', 'lessonPips');
  PARTS.forEach((p, i) => {
    pips.append(elt('i', i < at ? 'did' : i === at ? 'now' : ''));
  });
  head.append(pips);
  const row = elt('div', 'lessonRow next');
  row.append(...(good ? [elt('i', 'lessonBox')] : []), elt('span', 'lessonText', now.text), keyRow(keysOf(now)));
  const foot = elt('div', 'lessonFoot');
  foot.append(elt('kbd', '', 'Esc'), elt('span', '', 'Leave'));
  card.replaceChildren(head, row, ...(say(now.more) ? [elt('p', '', say(now.more))] : []), foot);
}

// ----- the marked blocks -----
const marks = new THREE.Group();
scene.add(marks);

const EDGE = new THREE.LineSegments(
  new THREE.EdgesGeometry(new THREE.BoxGeometry(1.02, 1.02, 1.02)),
  new THREE.LineBasicMaterial({ color: 0xffd35a }),
);

const FILL = new THREE.Mesh(
  new THREE.BoxGeometry(1.015, 1.015, 1.015),
  new THREE.MeshBasicMaterial({ color: 0xffc83c, transparent: true, opacity: 0.25, depthWrite: false }),
);

let marked = '';

function outline() {
  const s = on() && !good ? next() : null;
  const list = s ? s.cells?.() || (s.put ? [s.put] : []) : [];
  const sig = list.join('|');
  if (sig === marked) return;
  marked = sig;
  marks.clear();
  for (const [x, y, z] of list)
    for (const o of [EDGE, FILL]) {
      const c = o.clone();
      c.position.set(x + 0.5, y + 0.5, z + 0.5);
      marks.add(c);
    }
}

// ----- the arrow -----
const spot = camera.position.clone();

function point() {
  requestAnimationFrame(point);
  FILL.material.opacity = 0.2 + 0.13 * Math.sin(performance.now() / 260);
  const show = on() && goal && G.state === 'playing';
  arrow.classList.toggle('hidden', !show);
  if (!show) return;
  const [x, y, z] = typeof goal === 'function' ? goal() : goal;
  const far = Math.hypot(x + 0.5 - player.pos.x, y + 0.5 - player.pos.y - 1, z + 0.5 - player.pos.z);
  const w = innerWidth;
  const h = innerHeight;
  const edge = 54;
  spot.set(x + 0.5, y + 1.15, z + 0.5).project(camera);
  const behind = spot.z > 1;
  let sx = ((spot.x * (behind ? -1 : 1) + 1) / 2) * w;
  let sy = ((1 - spot.y * (behind ? -1 : 1)) / 2) * h;
  let turn = 0;
  // it's off the screen: from the edge, the way to turn
  if (behind || sx < edge || sx > w - edge || sy < edge || sy > h - edge) {
    const dy = sy - h / 2;
    let dx = sx - w / 2;
    if (behind && Math.abs(dx) < 1) dx = 1;
    // under the card, not behind it
    const k = Math.min((w / 2 - edge) / Math.abs(dx || 1e-6), (h / 2 - edge - 70) / Math.abs(dy || 1e-6));
    sx = w / 2 + dx * k;
    sy = h / 2 + dy * k;
    const c = card.getBoundingClientRect();
    if (sx > c.left - edge && sx < c.right + edge && sy < c.bottom + edge) sy = c.bottom + edge;
    turn = Math.round(((Math.atan2(dy, dx) * 180) / Math.PI - 90) / 45) * 45;
  }
  arrow.style.transform = `translate(${Math.round(sx)}px,${Math.round(sy)}px)`;
  arrow.firstChild.style.setProperty('--turn', `${turn}deg`);
  const text = far > 5 ? `${Math.round(far)} blocks` : '';
  if (arrow.lastChild.textContent !== text) arrow.lastChild.textContent = text;
}

requestAnimationFrame(point);

// ----- keeping up -----
setInterval(() => {
  const t = performance.now();
  document.body.classList.toggle('inTutorial', !!G.away);
  unveil();
  if (G.state === 'title') {
    if (on() || tip) {
      at = -1;
      tip = null;
      goal = null;
      outline();
      draw();
    }
    return;
  }
  if (!on()) {
    if (tip) {
      if (t > tip.until) tip = null;
    } else if (!G.away && survival() && G.state === 'playing') {
      for (const x of TIPS) if (x.over?.()) low.delete(x.id);
      const n = TIPS.find(x => !low.has(x.id) && !told.has(x.id) && x.when());
      if (n) {
        tip = { ...n, until: t + 6000 };
        if (n.over) low.add(n.id);
        else {
          told.add(n.id);
          G.told = [...told];
          save();
        }
      }
    }
    draw();
    return;
  }
  watch();
  outline();
  const s = next();
  if (good) {
    if (t - good > 900) step(at, n + 1);
  } else if (s.done(m)) {
    good = t;
    goal = null;
    uiClick();
  } else s.fix?.();
  draw();
}, 100);

const press = down => e => {
  for (const k of card.querySelectorAll('kbd[data-key]'))
    if (k.dataset.key.split(' ').includes(e.code)) k.classList.toggle('down', down);
};

addEventListener('keyup', press(false), true);
addEventListener('blur', () => card.querySelectorAll('kbd.down').forEach(k => k.classList.remove('down')));

addEventListener(
  'keydown',
  e => {
    press(true)(e);
    if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  },
  true,
);
