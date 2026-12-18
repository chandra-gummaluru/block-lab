// The browser half of mods. A mod's game logic (blocks, rules, commands) is Python and runs on the server;
// a mod can also have a client.js for things that happen on screen: panels, keys, toasts, and messages to and
// from its Python half. The server lists them when you join a world; each world gets a fresh start.
//
//   export default function setup(api) {
//     const panel = api.panel('Scores');
//     api.net.on('score', s => { panel.el.textContent = s; });
//     api.key('KeyG', () => { panel.toggle(); api.net.send('score?'); }, 'Show scores');
//   }
import './net.js';   // load order: the module before this one runs first
import { G } from './state.js';
import { BLOCKS, ITEMS } from './engine.js';
import { player } from './player.js';
import { addItem } from './inventory.js';
import { $, toast } from './ui.js';
import { logError } from './scripting.js';
import { net, netModHooks } from './net.js';

const modules = new Map();        // url -> imported module (a page imports each mod file once)
const keyBindings = new Map();    // KeyboardEvent.code -> { fn, help, mod }
const handlers = new Map();       // "mod\ntype" -> fn
export const running = [];        // the mods in the current world: { id, name, version }
const RESERVED = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyE', 'KeyF', 'KeyT', 'Space', 'Enter', 'Escape', 'Backquote', 'F3', 'ShiftLeft', 'ShiftRight']);

addEventListener('keydown', e => {
  if (G.state !== 'playing' || e.repeat) return;
  const k = keyBindings.get(e.code); if (!k) return;
  try { k.fn(); } catch (err) { logError(`${k.mod} key ${e.code}: ${err.message}`); }
});

function makePanel(mod, title) {
  const box = document.createElement('div'); box.className = 'modPanel hidden'; box.dataset.mod = mod;
  const head = document.createElement('div'); head.className = 'modPanelHead'; head.textContent = title;
  const body = document.createElement('div'); body.className = 'modPanelBody';
  box.append(head, body); $('modPanels').appendChild(box);
  return {
    el: body,
    get visible() { return !box.classList.contains('hidden'); },
    show() { box.classList.remove('hidden'); }, hide() { box.classList.add('hidden'); },
    toggle() { box.classList.toggle('hidden'); }, setTitle(t) { head.textContent = t; },
  };
}

/** The object a mod's client.js setup(api) receives. */
function clientAPI(mod) {
  return {
    id: mod,
    toast: t => toast(String(t)),
    /** A panel on the right of the screen to put your own HTML in. */
    panel: title => makePanel(mod, title),
    /** Run fn when a key is pressed while playing (KeyboardEvent.code, e.g. 'KeyG'). */
    key(code, fn, help = '') {
      if (RESERVED.has(code)) throw new Error(`Key ${code} is used by the game; pick another`);
      const taken = keyBindings.get(code); if (taken && taken.mod !== mod) logError(`Mods ${taken.mod} and ${mod} both use ${code}; ${mod} wins`);
      keyBindings.set(code, { fn, help, mod });
    },
    /** Messages to and from this mod's Python half (api.net in mod.py). */
    net: {
      on: (type, fn) => { handlers.set(`${mod}\n${type}`, fn); },
      send: (type, data = null) => { if (net.ws?.readyState === 1) net.ws.send(JSON.stringify({ t: 'mod', mod, type, data })); },
    },
    /** The local player: position, where they look, and their inventory. */
    me: () => ({ pos: [player.pos.x, player.pos.y, player.pos.z], yaw: player.yaw, pitch: player.pitch, inventory: G.inv.map(s => s ? { item: s.item, count: s.count } : null) }),
    /** Where the player is looking: the block and the face hit, or null. */
    target: () => { const t = G.target; return t ? { x: t.x, y: t.y, z: t.z, block: BLOCKS[t.id ?? 0]?.name ?? 'air', face: t.normal ? [...t.normal] : [0, 0, 0] } : null; },
    give: (item, count = 1) => { const n = ITEMS[item] ? item : `${mod}:${item}`; if (!ITEMS[n]) throw new Error(`No item "${item}"`); addItem(n, count); },
  };
}

/** A world opened: take down the last world's mod panels and keys, then start this world's client mods. */
async function startClientMods(list) {
  keyBindings.clear(); handlers.clear(); running.length = 0;
  $('modPanels').innerHTML = '';
  for (const m of list) {
    running.push({ id: m.id, name: m.name, version: m.version });
    if (!m.client) continue;
    try {
      const url = new URL(m.client, location.href).href + `?v=${encodeURIComponent(m.version)}`;
      if (!modules.has(url)) modules.set(url, await import(url));
      const setup = modules.get(url).default ?? modules.get(url).setup;
      if (typeof setup !== 'function') throw new Error('client.js needs: export default function setup(api) { ... }');
      setup(clientAPI(m.id));
    } catch (e) { logError(`Mod ${m.id} (client.js): ${e.message}`); toast(`Mod ${m.id} couldn't start in the browser: ${e.message}`); }
  }
}
netModHooks.start = startClientMods;
netModHooks.message = (mod, type, data) => {
  const fn = handlers.get(`${mod}\n${type}`); if (!fn) return;
  try { fn(data); } catch (e) { logError(`Mod ${mod}, message "${type}": ${e.message}`); }
};
/** Mod keys, for the help screen. */
export const modKeys = () => [...keyBindings].map(([code, k]) => ({ code, help: k.help, mod: k.mod }));
