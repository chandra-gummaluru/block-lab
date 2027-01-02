// The browser half of mods. A mod's game logic (blocks, rules, commands) is Python and runs on the server;
// a mod can also have a client.js for things that happen on screen: panels, keys, toasts, and messages to and
// from its Python half. The server lists them when you join a world; each world gets a fresh start.
//
//   export default function setup(api) {
//     const panel = api.panel('Scores');
//     api.net.on('score', s => { panel.el.textContent = s; });
//     api.key('KeyG', () => { panel.toggle(); api.net.send('score?'); }, 'Show scores');
//   }
import './net.js'; // load order: the module before this one runs first
import { G } from './state.js';
import { BLOCKS, ITEMS, hooks, settings } from './engine.js';
import { player } from './player.js';
import { addItem, usableSlots } from './inventory.js';
import { $, lockPointer, toast } from './ui.js';
import { keys } from './player.js';
import { mouse } from './interaction.js';
import { logError } from './scripting.js';
import { net, netModHooks } from './net.js';
import { clearBodies, machineAPI } from './bodies.js';
import { nameHooks, swapHeld } from './interaction.js';
import { makeBook } from './book.js';
import { icon } from './icons.js';
import { setPowered } from './textures.js';

const modules = new Map(); // url -> imported module (a page imports each mod file once)
const keyBindings = new Map(); // KeyboardEvent.code -> { fn, help, mod }
const handlers = new Map(); // "mod\ntype" -> fn
const blockUses = []; // what mods' tools do to a block (api.onBlock)

hooks.useBlock = (t, item) =>
  blockUses.some(fn => {
    try {
      return (
        fn({
          x: t.x,
          y: t.y,
          z: t.z,
          block: BLOCKS[t.id].name,
          item: item ?? null,
          point: [t.point.x, t.point.y, t.point.z],
        }) === true
      );
    } catch (e) {
      logError(e.message);
      return false;
    }
  });

export const running = []; // the mods in the current world: { id, name, version }

const RESERVED = new Set([
  'KeyW',
  'KeyA',
  'KeyS',
  'KeyD',
  'KeyE',
  'KeyF',
  'KeyK',
  'KeyT',
  'Space',
  'Enter',
  'Escape',
  'Backquote',
  'F3',
  'ShiftLeft',
  'ShiftRight',
]);

addEventListener('keydown', e => {
  if (G.state !== 'playing' || e.repeat) return;
  const k = keyBindings.get(e.code);
  if (!k) return;
  try {
    k.fn();
  } catch (err) {
    logError(`${k.mod} key ${e.code}: ${err.message}`);
  }
});

function makePanel(mod, title) {
  const box = document.createElement('div');
  box.className = 'modPanel hidden';
  box.dataset.mod = mod;
  const head = document.createElement('div');
  head.className = 'modPanelHead';
  head.textContent = title;
  const body = document.createElement('div');
  body.className = 'modPanelBody';
  box.append(head, body);
  $('modPanels').appendChild(box);
  return {
    el: body,
    get visible() {
      return !box.classList.contains('hidden');
    },
    show() {
      box.classList.remove('hidden');
    },
    hide() {
      box.classList.add('hidden');
    },
    toggle() {
      box.classList.toggle('hidden');
    },
    setTitle(t) {
      head.textContent = t;
    },
  };
}

/** A small form in the middle of the screen. The mouse is freed and the game stops taking keys until it closes.
 *  spec: { title, text, fields: [{ name, label, value, type: 'text'|'number'|'select', options: [...] }], buttons: ['OK', 'Cancel'] }
 *  Resolves to { button, values } (button: the label pressed), or null if closed with Escape or the last button. */
let dialogOpen = null;

export function ask(mod, spec = {}) {
  if (dialogOpen) dialogOpen.close(null);
  return new Promise(resolve => {
    const prev = G.state === 'dialog' ? 'playing' : G.state;
    G.state = 'dialog';
    keys.clear();
    mouse.left = mouse.right = false;
    if (document.pointerLockElement) document.exitPointerLock();
    const box = document.createElement('div');
    box.className = 'modPanel modDialog';
    box.dataset.mod = mod;
    box.setAttribute('role', 'dialog');
    const head = document.createElement('div');
    head.className = 'modPanelHead';
    head.textContent = spec.title || mod;
    const body = document.createElement('div');
    body.className = 'modPanelBody';
    if (spec.text) {
      const p = document.createElement('p');
      p.textContent = spec.text;
      body.appendChild(p);
    }
    const inputs = {};
    for (const f of spec.fields || []) {
      const lab = document.createElement('label');
      lab.className = 'modField';
      const span = document.createElement('span');
      span.textContent = f.label ?? f.name;
      let inp;
      if (f.type === 'select') {
        inp = document.createElement('select');
        for (const o of f.options || []) {
          const opt = document.createElement('option');
          const [v, t] = Array.isArray(o) ? o : [o, o];
          opt.value = v;
          opt.textContent = t;
          inp.appendChild(opt);
        }
        if (f.value !== undefined) inp.value = f.value;
      } else {
        inp = document.createElement(f.type === 'area' ? 'textarea' : 'input');
        if (f.type === 'area') {
          inp.rows = f.rows || 4;
          inp.maxLength = f.max || 500;
        } else inp.type = f.type === 'number' ? 'number' : 'text';
        if (f.value !== undefined) inp.value = f.value;
        if (f.placeholder) inp.placeholder = f.placeholder;
      }
      inputs[f.name] = inp;
      lab.append(span, inp);
      body.appendChild(lab);
      if (inp.type === 'number') {
        // a button on each side of it, in place of the browser's little arrows
        const step = document.createElement('span');
        step.className = 'modStep';
        const bump = (word, sign, by) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = sign;
          b.tabIndex = -1;
          b.setAttribute('aria-label', word);
          b.onclick = e => {
            e.preventDefault();
            inp.value = Math.max(
              f.min ?? -Infinity,
              Math.min(f.max ?? Infinity, Math.round((Number(inp.value) || 0) + by)),
            );
            inp.focus();
          };
          return b;
        };
        inp.replaceWith(step);
        step.append(bump('Less', '−', -1), inp, bump('More', '+', 1));
      }
    }
    if (spec.lines) {
      const pre = document.createElement('pre');
      pre.className = 'modLines';
      pre.textContent = spec.lines.join('\n');
      body.appendChild(pre);
    }
    const row = document.createElement('div');
    row.className = 'modButtons';
    const labels = spec.buttons || ['OK', 'Cancel'];
    const done = button => {
      const values = {};
      for (const [k, inp] of Object.entries(inputs)) values[k] = inp.type === 'number' ? Number(inp.value) : inp.value;
      close(button === null || (labels.length > 1 && button === labels[labels.length - 1]) ? null : { button, values });
    };
    for (const b of labels) {
      const btn = document.createElement('button');
      btn.textContent = b;
      btn.onclick = () => done(b);
      row.appendChild(btn);
    }
    body.appendChild(row);
    box.append(head, body);
    document.body.appendChild(box);
    const onKey = e => {
      if (e.key === 'Escape') {
        e.preventDefault();
        done(null);
      } else if (
        e.key === 'Enter' &&
        e.target.tagName !== 'SELECT' &&
        !(e.target.tagName === 'TEXTAREA' && e.shiftKey)
      ) {
        e.preventDefault();
        done(labels[0]);
      }
      e.stopPropagation();
    };
    box.addEventListener('keydown', onKey);
    function close(result) {
      box.remove();
      dialogOpen = null;
      if (G.state === 'dialog') {
        G.state = prev === 'dialog' ? 'playing' : prev;
        if (G.state === 'playing') lockPointer();
      }
      resolve(result);
    }
    dialogOpen = { close };
    const first = Object.values(inputs)[0] || row.querySelector('button');
    setTimeout(() => first?.focus(), 0);
  });
}

/** A large window in the middle of the screen, for reading (a book, a manual). The mouse is freed and the game stops
 *  taking keys until it closes (Escape, or its close button). Returns { el, head, close }. */
export function bigWindow(mod, title, cls = '') {
  if (dialogOpen) dialogOpen.close(null);
  const prev = G.state === 'dialog' ? 'playing' : G.state;
  G.state = 'dialog';
  keys.clear();
  mouse.left = mouse.right = false;
  if (document.pointerLockElement) document.exitPointerLock();
  const box = document.createElement('div');
  box.className = `modPanel modWindow ${cls}`.trim();
  box.dataset.mod = mod;
  box.setAttribute('role', 'dialog');
  box.tabIndex = -1;
  const head = document.createElement('div');
  head.className = 'modPanelHead';
  const t = document.createElement('span');
  t.textContent = title;
  const x = document.createElement('button');
  x.className = 'modWindowX';
  x.textContent = '×';
  x.title = 'Close (Esc)';
  head.append(t, x);
  const body = document.createElement('div');
  body.className = 'modPanelBody';
  box.append(head, body);
  document.body.appendChild(box);
  const close = () => {
    if (!box.isConnected) return;
    box.remove();
    dialogOpen = null;
    if (G.state === 'dialog') {
      G.state = prev === 'dialog' ? 'playing' : prev;
      if (G.state === 'playing') lockPointer();
    }
  };
  x.onclick = close;
  box.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      e.preventDefault();
      close();
    }
    e.stopPropagation();
  });
  dialogOpen = { close };
  setTimeout(() => box.focus(), 0);
  return {
    el: body,
    head: t,
    close,
    get open() {
      return box.isConnected;
    },
  };
}

/** The object a mod's client.js setup(api) receives. */
function clientAPI(mod) {
  return {
    id: mod,
    toast: (t, ms) => toast(String(t), ms),
    // someone asks what they're looking at (middle click or N): fn({ x, y, z })
    onName: fn => {
      nameHooks.push(fn);
    },
    /** Ask the player something in a small form (see ask() above). */
    ask: spec => ask(mod, spec),
    /** A panel on the right of the screen to put your own HTML in. */
    panel: title => makePanel(mod, title),
    /** A large window to read in (see bigWindow above): { el, head, close }. */
    window: (title, cls) => bigWindow(mod, title, cls),
    /** An open book with pages that turn (see makeBook in book.js): book.show({ id, title, over, html, cover, tabs, note }), book.open. */
    book: () => makeBook(bigWindow(mod, 'Book', 'bookWin')),
    /** The chest or machine whose slots are open: { block, slots }, or null. */
    box: () => (G.state === 'inventory' && G.box ? { block: G.boxName, slots: G.box } : null),
    /** Open a box that's no block (api.boxes.hold in mod.py): where it's kept, its name, and how many slots it has. */
    openBox: (at, title, size) => hooks.openBox(at, { name: `${mod}:hold`, display: title, container: size }),
    /** The URL of a file in this mod's assets/ folder, e.g. an image for a book. */
    asset: file => `mods/${mod}/assets/${file}`,
    /** Run fn when the player right-clicks while holding this item (and isn't using a block). If fn returns false, the item does what it normally does. */
    onUse(item, fn) {
      const n = ITEMS[item] ? item : `${mod}:${item}`;
      (G.itemUse ||= new Map()).set(n, () => {
        try {
          return fn(n);
        } catch (err) {
          logError(`${mod} use ${n}: ${err.message}`);
        }
      });
    },
    /** Run fn when the player right-clicks a block: fn({ x, y, z, block, item, point }), where item is what's in their hand and point where they hit it. Return true if it did something. */
    onBlock(fn) {
      blockUses.push(fn);
    },
    /** Run fn when a key is pressed while playing (KeyboardEvent.code, e.g. 'KeyG'). */
    key(code, fn, help = '') {
      if (RESERVED.has(code)) throw new Error(`Key ${code} is used by the game; pick another`);
      const taken = keyBindings.get(code);
      if (taken && taken.mod !== mod) logError(`Mods ${taken.mod} and ${mod} both use ${code}; ${mod} wins`);
      keyBindings.set(code, { fn, help, mod });
    },
    /** Messages to and from this mod's Python half (api.net in mod.py). */
    net: {
      on: (type, fn) => {
        handlers.set(`${mod}\n${type}`, fn);
      },
      send: (type, data = null) => {
        if (net.ws?.readyState === 1) net.ws.send(JSON.stringify({ t: 'mod', mod, type, data }));
      },
    },
    /** The local player: position, where they look, and their inventory. */
    me: () => ({
      pos: [player.pos.x, player.pos.y, player.pos.z],
      yaw: player.yaw,
      pitch: player.pitch,
      held: G.inv[G.selected]?.item ?? null,
      inventory: G.inv.map(s => (s ? { item: s.item, count: s.count } : null)),
    }),
    /** The world's settings: worldType, season, story... */
    settings: () => ({ ...settings }),
    /** 'survival' or 'creative'. */
    mode: () => G.mode,
    /** Where the player is looking: the block and the face hit, or null. */
    target: () => {
      const t = G.target;
      return t
        ? {
            x: t.x,
            y: t.y,
            z: t.z,
            block: BLOCKS[t.id ?? 0]?.name ?? 'air',
            face: t.normal ? [...t.normal] : [0, 0, 0],
          }
        : null;
    },
    /** Whether the machines have electricity: their lights and screens are dark without it (the colours a texture gives as `dead`). */
    powered: on => setPowered(on),
    /** Groups of blocks that move: see machineAPI in bodies.js and docs/MODS.md. */
    machines: machineAPI(mod),
    give: (item, count = 1) => {
      const n = ITEMS[item] ? item : `${mod}:${item}`;
      if (!ITEMS[n]) throw new Error(`No item "${item}"`);
      addItem(n, count);
    },
    /** An item's picture (a data URL) and its name. */
    icon: item => (ITEMS[item] ? icon(item) : ''),
    itemName: item => ITEMS[item]?.display ?? item,
    /** How many of an item the player carries. */
    count: item => usableSlots().reduce((n, i) => n + (G.inv[i]?.item === item ? G.inv[i].count : 0), 0),
    /** Turn one of the item in the player's hand into another, in the same place (a pail filled or emptied). False if they aren't holding it any more. */
    swap(item, to) {
      if (G.inv[G.selected]?.item !== item || !ITEMS[to]) return false;
      swapHeld(to);
      G.invDirty = true;
      return true;
    },
    /** Take up to `count` out of the player's hand: { item, count, dur }, or null. In creative the hand keeps it. */
    takeHeld(count = 1) {
      const s = G.inv[G.selected];
      if (!s) return null;
      const n = Math.min(count, s.count);
      const out = { ...s, count: n };
      if (G.mode !== 'creative') {
        s.count -= n;
        if (s.count <= 0) G.inv[G.selected] = null;
        G.invDirty = true;
      }
      return out;
    },
    /** Take up to `count` of an item out of the player's inventory. Returns how many were taken. */
    take(item, count = 1) {
      let left = count;
      for (const i of usableSlots()) {
        const s = G.inv[i];
        if (!left || !s || s.item !== item) continue;
        const n = Math.min(left, s.count);
        s.count -= n;
        left -= n;
        if (s.count <= 0) G.inv[i] = null;
      }
      G.invDirty = true;
      return count - left;
    },
  };
}

/** Take down the last world's mod panels and keys. */
function clearMods() {
  if (dialogOpen) dialogOpen.close(null);
  clearBodies();
  setPowered(true);
  keyBindings.clear();
  handlers.clear();
  running.length = 0;
  nameHooks.length = 0;
  blockUses.length = 0;
  G.itemUse = new Map();
  $('modPanels').innerHTML = '';
}

async function load(url) {
  if (!modules.has(url)) modules.set(url, await import(url));
  return modules.get(url).default ?? modules.get(url).setup;
}

/** The browser half of a built-in mod on its own, for the tutorial: nothing it sends goes to the server, answer(type,
 *  data) gets it instead. more: as well as the ones there are. Returns what the server would say: tell(type, data), and its api. */
export async function startAlone(mod, answer, more = false) {
  if (!more) clearMods();
  const api = clientAPI(mod);
  api.net.send = answer;
  api.machines.onBigFish = () => {};
  (await load(new URL(`mods/${mod}/client.js`, location.href).href))(api);
  return { api, tell: (type, data) => netModHooks.message(mod, type, data) };
}

/** A world opened: start its client mods. */
async function startClientMods(list) {
  clearMods();
  for (const m of list) {
    running.push({ id: m.id, name: m.name, version: m.version });
    if (!m.client) continue;
    try {
      const url = new URL(m.client, location.href).href + `?v=${encodeURIComponent(m.version)}`;
      const setup = await load(url);
      if (typeof setup !== 'function') throw new Error('client.js needs: export default function setup(api) { ... }');
      setup(clientAPI(m.id));
    } catch (e) {
      logError(`Mod ${m.id} (client.js): ${e.message}`);
      toast(`Mod ${m.id} couldn't start in the browser: ${e.message}`);
    }
  }
}

netModHooks.start = startClientMods;

netModHooks.message = (mod, type, data) => {
  const fn = handlers.get(`${mod}\n${type}`);
  if (!fn) return;
  try {
    fn(data);
  } catch (e) {
    logError(`Mod ${mod}, message "${type}": ${e.message}`);
  }
};
