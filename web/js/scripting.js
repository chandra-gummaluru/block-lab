// Scripting: events (game.on), the in-game console and the API reference shown in it.
import { G } from './state.js';
import './save.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { keys } from './player.js';
import { mouse } from './interaction.js';
import { $, lockPointer } from './ui.js';
export const listeners = {};

export function on(ev, fn) {
  (listeners[ev] ??= new Set()).add(fn);
  return () => listeners[ev].delete(fn);
}

// returns true if any handler returned true (used to cancel player actions)
export function emit(ev, ...args) {
  let cancel = false;
  const s = listeners[ev];
  if (!s || !s.size) return cancel;
  for (const fn of [...s]) {
    try {
      if (fn(...args) === true) cancel = true;
    } catch (e) {
      logError(`on('${ev}') handler: ${e.message}`);
    }
  }
  return cancel;
}

export let consoleOpen = false;
export const history = [];
export let histPos = 0;

function fmt(v) {
  if (typeof v === 'string') return v;
  if (typeof v === 'function') return '[function]';
  if (v instanceof THREE.Vector3) return `Vector3(${v.x.toFixed(2)}, ${v.y.toFixed(2)}, ${v.z.toFixed(2)})`;
  try {
    const s = JSON.stringify(
      v,
      (k, x) =>
        x instanceof THREE.Object3D ? '[3D object]' : typeof x === 'number' && !Number.isInteger(x) ? +x.toFixed(3) : x,
      1,
    );
    return s === undefined ? String(v) : s.length > 3000 ? s.slice(0, 3000) + ' …' : s;
  } catch (e) {
    return String(v);
  }
}

export function log(text, kind = 'out') {
  const el = $('conLog');
  const d = document.createElement('div');
  d.className = 'l-' + kind;
  d.textContent = text;
  el.appendChild(d);
  while (el.children.length > 400) el.firstChild.remove();
  el.scrollTop = el.scrollHeight;
}

export const print = (...a) => log(a.map(fmt).join(' '));
let lastErr = '';

export function logError(msg) {
  if (msg === lastErr) return;
  lastErr = msg;
  log(String(msg), 'err');
  console.warn('[BlockLab]', msg);
}

const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;

async function runCode(src) {
  if (!src.trim()) return;
  log('› ' + src, 'in');
  history.push(src);
  histPos = history.length;
  // Try, in order: the whole input as an expression; statements with the last one returned; plain statements
  const body = src.trim().replace(/;$/, '');
  const cut = Math.max(body.lastIndexOf(';'), body.lastIndexOf('\n'));
  const tries = [`return (${body}\n);`];
  if (cut > 0) tries.push(`${body.slice(0, cut + 1)}\nreturn (${body.slice(cut + 1)}\n);`);
  tries.push(src);
  let fn, err;
  for (const t of tries) {
    try {
      fn = new AsyncFunction('game', 'print', t);
      break;
    } catch (e) {
      err = err || e;
      if (t === src) err = e;
    }
  }
  if (!fn) {
    if (err instanceof EvalError || /unsafe-eval|Content Security/i.test(err.message))
      log(
        "This page is not allowed to run typed code here. Open your browser's developer console instead: the same `game` object is available there.",
        'err',
      );
    else log(err.message, 'err');
    return;
  }
  try {
    const r = await fn(window.game, print);
    if (r !== undefined) log(fmt(r));
  } catch (e) {
    log(e && e.message ? e.message : String(e), 'err');
  }
}

export function openConsole() {
  consoleOpen = true;
  G.state = 'console';
  keys.clear();
  mouse.left = mouse.right = false;
  if (document.pointerLockElement) document.exitPointerLock();
  $('consolePanel').classList.remove('hidden');
  setTimeout(() => $('conInput').focus(), 0);
}

export function closeConsole() {
  consoleOpen = false;
  $('consolePanel').classList.add('hidden');
  $('conInput').blur();
  G.state = 'playing';
  lockPointer();
}

$('conClose').onclick = closeConsole;

$('conRunBtn').onclick = () => {
  const v = $('conInput').value;
  $('conInput').value = '';
  runCode(v);
};

$('conClear').onclick = () => {
  $('conLog').innerHTML = '';
};

$('conInput').addEventListener('keydown', e => {
  e.stopPropagation();
  if (e.key === 'Escape') {
    closeConsole();
    return;
  }
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    $('conRunBtn').click();
  } else if (e.key === 'ArrowUp' && !$('conInput').value.includes('\n') && history.length) {
    e.preventDefault();
    histPos = Math.max(0, histPos - 1);
    $('conInput').value = history[histPos];
  } else if (e.key === 'ArrowDown' && !$('conInput').value.includes('\n') && history.length) {
    e.preventDefault();
    histPos = Math.min(history.length, histPos + 1);
    $('conInput').value = history[histPos] ?? '';
  }
});

document.querySelectorAll('[data-tab]').forEach(
  b =>
    (b.onclick = () => {
      document.querySelectorAll('[data-tab]').forEach(t => t.setAttribute('aria-pressed', t === b ? 'true' : 'false'));
      for (const id of ['conRun', 'conRef', 'conEx']) $(id).classList.toggle('hidden', id !== b.dataset.tab);
    }),
);

// The reference doubles as documentation: [signature, what it does, example]
const REFERENCE = [
  [
    'World',
    [
      ['getBlock(x, y, z)', 'Name of the block at a position.', 'game.getBlock(...game.here())'],
      [
        'setBlock(x, y, z, name, meta?)',
        'Place a block (meta is an optional 0–255 state number).',
        "const [x, y, z] = game.here(); game.setBlock(x, y + 3, z, 'glass')",
      ],
      ['getMeta(x, y, z)', 'The stored state number of a block.', 'game.getMeta(0, 40, 0)'],
      [
        'fill(x1, y1, z1, x2, y2, z2, name)',
        'Fill a box with one block.',
        "const [x, y, z] = game.here(); game.fill(x + 2, y, z - 2, x + 6, y + 4, z + 2, 'stone_bricks')",
      ],
      [
        'getRegion(x1, y1, z1, x2, y2, z2)',
        'Copy a box: { size: [w, h, d], blocks: [names], meta: [numbers] }, x fastest, then z, then y.',
        'const [x, y, z] = game.here(); const r = game.getRegion(x - 2, y - 1, z - 2, x + 2, y - 1, z + 2); r.blocks',
      ],
      [
        'setRegion(x, y, z, region)',
        'Paste a region (from getRegion) with its lowest corner at x, y, z.',
        'const [x, y, z] = game.here(); game.setRegion(x + 5, y, z, game.getRegion(x - 2, y - 1, z - 2, x + 2, y + 3, z + 2))',
      ],
      ['neighbors(x, y, z)', 'Names of the six blocks around a position.', 'game.neighbors(...game.here())'],
      [
        'isNear(x, y, z, name)',
        'True if any of the six neighbours is that block.',
        "game.isNear(...game.here(), 'grass')",
      ],
      [
        'raycast(maxDistance?, includeWater?)',
        'What the player is looking at: block, position and the face it was hit on.',
        'game.raycast()',
      ],
      [
        'columnInfo(x, z)',
        'Ground height, temperature (0..1) and biome of a column near you.',
        'game.columnInfo(0, 0)',
      ],
      ['blocks()', 'All block names.', 'game.blocks()'],
    ],
  ],
  [
    'Simulation',
    [
      ['tick', 'Current tick number (20 ticks per game second).', 'game.tick'],
      ['pause() / resume()', 'Freeze or continue the simulation (rendering continues).', 'game.pause()'],
      [
        'step(n = 1)',
        'Run n ticks right now. Loads nearby terrain first, so runs replay exactly.',
        'game.pause(); game.step(20); game.observe().pos',
      ],
      ['setSpeed(x)', 'Real-time speed multiplier (0.25 = slow motion, 4 = fast).', 'game.setSpeed(0.25)'],
      [
        'wait(ticks)',
        'A promise that resolves after some ticks. Use with await.',
        "await game.wait(40); print('2 seconds later')",
      ],
      [
        'random()',
        'Seeded random number in [0, 1). Use this instead of Math.random() for reproducible worlds.',
        'game.random()',
      ],
    ],
  ],
  [
    'Events',
    [
      [
        "on('tick', fn)",
        'Run fn every tick. on() returns a function that removes the handler.',
        "const stop = game.on('tick', t => { if (t % 20 === 0) print('tick', t) }); setTimeout(stop, 5000)",
      ],
      [
        "on('blockChange', fn)",
        'Any block change: { x, y, z, from, to, meta, cause } where cause is player, update or script.',
        "game.on('blockChange', e => e.cause === 'player' && print(e.from, '→', e.to))",
      ],
      [
        "on('blockBreak', fn)",
        'The player breaks a block. Return true to cancel it.',
        "game.on('blockBreak', e => { if (e.block === 'stone_bricks') { print('protected'); return true } })",
      ],
      [
        "on('blockPlace', fn)",
        'The player places a block. Return true to cancel it.',
        "game.on('blockPlace', e => print('placed', e.block, 'at', e.x, e.y, e.z))",
      ],
      [
        "on('use', fn)",
        'The player right-clicks a block. Return true to cancel the normal action.',
        "game.on('use', e => print('used', e.block))",
      ],
      [
        "on('fishCaught', fn) / on('animalBorn', fn)",
        'Something was caught, or a baby animal was born.',
        "game.on('animalBorn', e => print('a baby', e.type))",
      ],
    ],
  ],
  [
    'Player',
    [
      [
        'observe()',
        'A snapshot of the player: position, velocity, view, health, hunger, thirst, energy, body temperature, effects, inventory, target, nearby predators, time and more.',
        'game.observe()',
      ],
      [
        'setStat(name, value)',
        'Set health, hunger, thirst, energy, bodyTemp, poison or bleed (seconds) for experiments.',
        "game.setStat('thirst', 2)",
      ],
      [
        'control(actions | null)',
        'Drive the player from code: { forward, back, left, right, jump, sprint, attack, use }. null gives control back.',
        'game.control({ forward: true }); await game.wait(40); game.control(null)',
      ],
      ['look(yaw, pitch) / lookAt(x, y, z)', 'Point the view. Angles are in radians.', 'game.look(0, -0.5)'],
      ['select(slot)', 'Choose hotbar slot 0–8.', 'game.select(0)'],
      ['teleport(x, y?, z)', 'Move the player (y defaults to the ground).', 'game.teleport(0, undefined, 0)'],
      ['here()', "Block position of the player's feet.", 'game.here()'],
      ['give(item, count?)', 'Add items to the inventory.', "game.give('glass', 64)"],
      ['player', 'The live player object (pos, vel, yaw, pitch, health, hunger, onGround…).', 'game.player.health'],
    ],
  ],
  [
    'Blocks, items and recipes',
    [
      [
        'defineBlock()',
        'New blocks and block rules come from mods, written in Python (see docs/MODS.md). The world runs on the server.',
        'game.mods.loaded',
      ],
      [
        'addRecipe(recipe)',
        'Add a crafting recipe: { shapeless: [items], out: [item, count] } or { pattern: [[...], [...]], out: [...] }.',
        "game.addRecipe({ shapeless: ['dirt', 'sand'], out: ['gravel', 2] })",
      ],
      ['items()', 'All item names.', 'game.items()'],
    ],
  ],
  [
    'World and environment',
    [
      [
        'newWorld({ seed, mode, name, mods, worldType, weather, animals, ... }) / openWorld(name) / worlds()',
        "Playing alone: make a world (worldType 'normal', 'flat' or 'empty') or open one of yours.",
        'game.worlds()',
      ],
      [
        'settings / setSetting(name, value)',
        'Read or change weather, animals, hunger, daylight, fallDamage.',
        "game.setSetting('weather', false)",
      ],
      [
        'setTime(t)',
        '0 = sunrise, 0.25 = noon, 0.5 = sunset, 0.75 = midnight. Or a name: sunrise, day, noon, sunset, dusk, night.',
        "game.setTime('noon')",
      ],
      ['setSeason(name)', "'spring', 'summer', 'fall' or 'winter'.", "game.setSeason('winter')"],
      [
        'setWeather(type)',
        "'clear', 'cloudy', 'windy', 'fog', 'drizzle', 'rain' or 'storm'.",
        "game.setWeather('storm')",
      ],
      [
        'spawn(type, count?)',
        'Spawn animals in front of the player. Predators: wolf, bear, crocodile, snake.',
        "game.spawn('sheep', 3)",
      ],
      ['animals()', 'Current animals: id, type, predator, baby, in love, position, health.', 'game.animals()'],
      [
        'feed(id, item)',
        'Feed an animal (as if the player did). Two fed adults of a kind find each other and have a baby.',
        "const s = game.animals().filter(a => a.type === 'sheep').slice(0, 2); s.forEach(a => game.feed(a.id, 'plant_fiber'))",
      ],
      ['favoriteFoods(type)', 'Which foods an animal accepts for breeding.', "game.favoriteFoods('rabbit')"],
      ['fishing()', 'State of the fishing line: cast, in water, biting.', 'game.fishing()'],
      [
        'findBiome(key)',
        'Teleport to the nearest biome of a kind (a promise: await it).',
        "await game.findBiome('jungle')",
      ],
      [
        'exportWorld() / importWorld(text)',
        'The whole world as text (a promise), and back.',
        '(await game.exportWorld()).length',
      ],
      [
        'net.say(text) / net.players()',
        "Chat, and the other players' names and positions. Listen with game.on('chat', ({ from, text }) => ...).",
        'game.net.players()',
      ],
      [
        'mods.loaded',
        'The mods in this world. Their blocks and rules run in Python on the server; panels and keys run here.',
        'game.mods.loaded',
      ],
    ],
  ],
];

const EXAMPLES = [
  [
    'Build a tower next to you',
    `const [x, y, z] = game.here();
for (let i = 0; i < 12; i++) game.setBlock(x + 3, y + i, z, i % 2 ? 'stone_bricks' : 'glass');`,
  ],
  [
    'Turn on every lever near you (switches mod)',
    `// Mods add blocks in Python; scripts here can still use them.
const [x, y, z] = game.here(); let n = 0;
for (let dx = -8; dx <= 8; dx++) for (let dy = -3; dy <= 3; dy++) for (let dz = -8; dz <= 8; dz++)
  if (game.getBlock(x + dx, y + dy, z + dz) === 'switches:lever') { game.setBlock(x + dx, y + dy, z + dz, 'switches:lever_on'); n++; }
print(n + ' levers switched on');`,
  ],
  [
    'Walk forward until hitting a wall',
    `game.control({ forward: true });
const stop = game.on('tick', () => {
  const o = game.observe();
  if (o.hitWall || o.inWater) { game.control(null); stop(); print('Stopped at', o.pos); }
});`,
  ],
  [
    'Step your player exactly',
    `// Pause your player and move it in exact steps (the world itself keeps running on the server)
game.pause();
game.control({ forward: true, jump: true });
game.step(60);
game.control(null);
print('After 60 ticks:', game.observe().pos);`,
  ],
  [
    'Count the blocks around you',
    `const [x, y, z] = game.here(), r = game.getRegion(x - 8, y - 4, z - 8, x + 8, y + 4, z + 8);
const counts = {};
for (const b of r.blocks) counts[b] = (counts[b] || 0) + 1;
counts`,
  ],
  ['Log what the player breaks', `game.on('blockBreak', e => print('broke', e.block, 'at', e.x, e.y, e.z));`],
];

function renderReference() {
  const esc = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  $('conRef').innerHTML =
    `<p class="small">Everything is on the <code>game</code> object. Press Insert to put an example in the console.</p>` +
    REFERENCE.map(
      ([group, rows]) =>
        `<h3>${esc(group)}</h3>` +
        rows
          .map(
            ([sig, desc, ex]) =>
              `<div class="ref"><code>game.${esc(sig)}</code><p>${esc(desc)}</p><div class="refex"><code>${esc(ex)}</code><button data-insert="${esc(ex)}">Insert</button></div></div>`,
          )
          .join(''),
    ).join('');
  $('conEx').innerHTML = EXAMPLES.map(
    ([title, code]) =>
      `<div class="ref"><b>${esc(title)}</b><pre>${esc(code)}</pre><button data-insert="${esc(code)}">Insert</button></div>`,
  ).join('');
}

renderReference();

$('consolePanel').addEventListener('click', e => {
  const b = e.target.closest('[data-insert]');
  if (!b) return;
  $('conInput').value = b.dataset.insert;
  document.querySelector('[data-tab="conRun"]').click();
  $('conInput').focus();
});
