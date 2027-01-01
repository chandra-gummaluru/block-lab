// The connection to the BlockLab server (Python). The server owns the world: it sends the definitions and chunks,
// runs block rules, time and weather, and saves everything. This browser draws the world, moves the player and
// sends what the player does. Playing alone and hosting work the same way; playing alone, the server is on this
// computer and the title screen also lists your worlds.
import './api.js'; // load order: the module before this one runs first
import { G, emptyEquip } from './state.js';
import { setYear } from './seasons.js';
import * as THREE from 'three';

import {
  locks,
  ITEMS,
  addItems,
  lightConduits,
  setConduit,
  setConduits,
  B,
  BLOCKS,
  PROTOCOL_VERSION,
  addChunk,
  hooks,
  key,
  limitRecipes,
  loadRegistry,
  receiveChunk,
  setBlock,
  setCause,
  setSeed,
  setTickCount,
  settings,
} from './engine.js';

import { buildMips, modTiles, resolveTiles } from './textures.js';
import { iconCache } from './icons.js';
import { carried, scene } from './render.js';
import { buildSpiral, chunkHooks } from './meshing.js';
import { forceWeather } from './ui.js';
import { setWeather, weather } from './weather.js';
import { FRESH_STATS, player } from './player.js';
import { $, resume, showScreen, toast } from './ui.js';
import { animals, removeAnimal } from './animals.js';
import { wildMessage } from './critters.js';
import {
  clearWorld,
  courseEvent,
  courseHello,
  craftsArrived,
  enterWorld,
  formError,
  renderTitle,
  savedSession,
} from './save.js';
import { emit } from './scripting.js';
import { bookEvent } from './staff.js';
import { setSign, setSigns, signChanged } from './signs.js';
import { boxGone, boxMessage } from './boxes.js';
import { chartCame, takeMap } from './maps.js';
import { hurt } from './survival.js';
import { inTheirHand } from './hand.js';
import { arrowCame } from './bow.js';
import { petsCame } from './pets.js';
import { baited, composted, dropsCame, gotDrop } from './interaction.js';
import { bookChanged, guideCame, otherBooks, receive, showBook } from './books.js';
import { helped, lockPointer, setMode } from './ui.js';

export const net = {
  ws: null,
  id: 0,
  name: '',
  url: '',
  single: true, // playing alone (the server is on this computer and lists your worlds)
  lobby: null, // the last title-screen information from the server
  others: new Map(),
  outgoing: [],
  lastSent: '',
  lastWant: '',
  wantAt: 0,
  requested: new Map(), // chunk key -> when we asked for it
  chain: Promise.resolve(),
  pending: new Map(), // answers we're waiting for (findBiome)
  nextAsk: 1,
};

// Filled in by mods.js (which loads after this module).
export const netModHooks = { start: async _list => {}, message: (_mod, _type, _data) => {} };

const serverURL = () => new URL('ws', location.href).href.replace(/^http/, 'ws');

export const send = msg => {
  if (net.ws?.readyState === 1) net.ws.send(JSON.stringify(msg));
};

/** After an update a page that's been open since before it still runs the old game: load it again (once: if that didn't help, carry on). */
function freshPage(version) {
  const mine = document.querySelector('meta[name=blocklab-version]')?.content;
  if (!mine || mine === version) return;
  try {
    if (sessionStorage.getItem('blocklab-version') === version) return;
    sessionStorage.setItem('blocklab-version', version);
  } catch {
    return;
  }
  location.reload();
}

/** Connect to the server this page came from. Reconnects by itself if the connection drops. */
export function connect() {
  const ws = new WebSocket(serverURL());
  ws.binaryType = 'arraybuffer';
  net.ws = ws;
  net.url = serverURL();
  ws.onopen = () => {
    $('connMsg').classList.add('hidden');
    ws.send(JSON.stringify({ t: 'hello', version: PROTOCOL_VERSION, session: savedSession() }));
    courseHello();
  };
  ws.onclose = () => {
    if (net.ws !== ws) return;
    net.ws = null;
    const wasIn = G.online;
    G.online = false;
    clearOthers();
    if (wasIn) {
      clearWorld();
      G.state = 'title';
      showScreen('title');
    }
    $('connMsg').textContent = 'Not connected to BlockLab. Is it still running? (Trying again…)';
    $('connMsg').classList.remove('hidden');
    setTimeout(connect, 2000);
  };
  // Messages are applied strictly in order, so a block change never overtakes the chunk it belongs to.
  // Chunks start decompressing as soon as they arrive; only putting them in place waits its turn.
  ws.onmessage = ev => {
    const d = ev.data;
    const ready =
      d instanceof ArrayBuffer
        ? receiveChunk(d).then(ch => [String.fromCharCode(new Uint8Array(d, 0, 1)[0]), ch])
        : null;
    net.chain = net.chain
      .then(() => (ready ? ready.then(([kind, ch]) => placeChunk(kind, ch)) : handle(d)))
      .catch(e => console.error(e));
  };
}

hooks.use = (x, y, z) => send({ t: 'use', at: [x, y, z] });
hooks.toast = m => toast(m);
hooks.slept = () => G.online && send({ t: 'sleep' });

function placeChunk(kind, ch) {
  net.requested.delete(key(ch.cx, ch.cz));
  if (!(kind === 'C' ? G.online : G.away || G.state === 'title')) return; // 'P': the country behind the title screen
  addChunk(ch);
  if (!G.away) return;
  setCause('net');
  for (const [x, y, z, name, meta] of G.away.put)
    if (x >> 4 === ch.cx && z >> 4 === ch.cz) setBlock(x, y, z, B[name], meta);
  setCause('script');
}

async function handle(data) {
  const msg = JSON.parse(data);
  if (G.away && !HEARD_AWAY.has(msg.t)) return;
  switch (msg.t) {
    case 'version':
      freshPage(msg.version);
      break;
    case 'items':
      addItems(msg.items);
      break;
    case 'sound':
      hooks.hear(msg.kind, msg.at && { x: msg.at[0] + 0.5, y: msg.at[1] + 0.5, z: msg.at[2] + 0.5 });
      break;
    case 'crafts':
      // the things there are pictures of now: those of every mod too
      if (msg.registry && G.state === 'title' && !G.online) {
        net.lobby.registry = msg.registry;
        loadRegistry(msg.registry);
        applyTextures();
      }
      craftsArrived(msg.items);
      break;
    case 'lobby':
      net.lobby = msg;
      net.single = msg.single;
      if (G.away) net.missed = true;
      else if (!G.online) freshTitle();
      break;
    case 'welcome':
      otherBooks();
      await onWelcome(msg);
      break;
    case 'session':
    case 'codeSent':
    case 'invite':
    case 'groups':
    case 'students':
    case 'notice':
      courseEvent(msg);
      break;
    case 'error':
      if (G.state === 'title' && formError(msg.message)) break;
      toast(msg.message);
      if (G.state === 'title') $('titleMsg').textContent = msg.message;
      break;
    case 'chapter':
    case 'bookPicture':
      bookEvent(msg);
      break;
    case 'sign':
      setSign(msg.at, msg.text);
      break;
    case 'conduit':
      setConduit(msg.at, msg.v);
      break;
    case 'lit':
      lightConduits(msg.on, msg.off);
      break;
    case 'fire':
      hooks.fire(msg);
      break;
    case 'sizzle':
      hooks.hear('hiss', { x: msg.at[0] + 0.5, y: msg.at[1] + 0.5, z: msg.at[2] + 0.5 });
      break;
    case 'toast':
      toast(msg.message);
      break;
    case 'book':
      showBook(msg);
      break;
    case 'guide':
      guideCame(msg);
      break;
    case 'bookChanged':
      bookChanged();
      break;
    case 'give':
      receive(msg);
      break;
    case 'box':
      hooks.boxSlots?.(msg);
      break; // what's in a chest someone has open (ui.js)
    case 'drops': // what's on the ground
      dropsCame(msg);
      break;
    case 'pets':
      petsCame(msg.list);
      break;
    case 'arrow':
      arrowCame(msg);
      break;
    case 'baited':
      baited(msg);
      break;
    case 'chart':
      chartCame(msg);
      break;
    case 'stung':
      hurt(2, 'Bees stung you.');
      break;
    case 'locking':
      G.locking = msg.on;
      hooks.locking(msg.on);
      break;
    case 'locks':
      if (msg.all) locks.clear();
      for (const [k, n] of Object.entries(msg.all || msg.some)) n ? locks.set(k, n) : locks.delete(k);
      break;
    case 'farm':
      composted(msg);
      break;
    case 'helped':
      helped(msg.by);
      break;
    case 'got':
      gotDrop(msg);
      break;
    case 'rules': // course staff changed what students can do here
      G.rules = msg.rules;
      if (msg.mode && msg.mode !== G.mode) setMode(msg.mode, false);
      toast('Course staff changed the rules for this world');
      break;
    case 'kicked': // the session is over: back to the title screen (the lobby follows)
      G.online = false;
      G.rules = null;
      clearWorld();
      G.state = 'title';
      showScreen('title');
      net.kickedMsg = msg.message;
      $('titleMsg').textContent = msg.message;
      toast(msg.message);
      break;
    case 'blocks':
      setCause('net');
      for (const [x, y, z, name, meta] of msg.list) {
        const id = B[name];
        if (id !== undefined) setBlock(x, y, z, id, meta);
      }
      setCause('script');
      break;
    case 'join':
      addOther(msg.player);
      break;
    case 'leave': {
      const o = net.others.get(msg.id);
      if (o) {
        scene.remove(o.group);
        net.others.delete(msg.id);
        carried.delete(msg.id);
      }
      break;
    }
    case 'poses':
      for (const [id, x, y, z, yaw, , torch, held, down] of msg.list) {
        const o = net.others.get(id);
        if (o) {
          o.target.set(x, y + (o.saddle || 0), z);
          o.yaw = yaw;
          o.down = !!down;
          carries(o, torch, held);
        }
      }
      break;
    case 'chat':
      chatLine(msg.from, msg.text, msg.color);
      emit('chat', { from: msg.from, text: msg.text });
      break;
    case 'wild':
      wildMessage(msg);
      break;
    case 'map':
      takeMap(msg);
      break;
    case 'shown':
    case 'lid':
      boxMessage(msg);
      break;
    case 'mod':
      netModHooks.message(msg.mod, msg.type, msg.data);
      break;
    case 'clock':
      G.dayTime = msg.dayTime;
      setTickCount(msg.tick);
      if (msg.settings) applyServerSettings(msg.settings);
      // a gentle change, not a jump
      weather.cold = !!msg.cold;
      setYear(msg.year);
      if (msg.weather && msg.weather !== weather.type) setWeather(msg.weather, msg.force);
      weather.force = msg.force ?? 0.5;
      break;
    case 'found': {
      const fn = net.pending.get(msg.id);
      net.pending.delete(msg.id);
      fn?.(msg.at);
      break;
    }
    case 'worldFile': {
      const fn = net.pending.get('worldFile');
      net.pending.delete('worldFile');
      fn?.(msg);
      break;
    }
  }
}

/** The title screen, as the server last described it. */
export function freshTitle() {
  net.missed = false;
  loadRegistry(net.lobby.registry);
  applyTextures();
  renderTitle();
}

// ----- the tutorial (tutorial.js): a place that's only in this browser. The server sends its ground, as it does for
// the title screen, and hears no more of it -----
const HEARD_AWAY = new Set(['version', 'lobby', 'error', 'notice', 'session', 'groups', 'students', 'guide']);

/** From the title screen into the country behind it, at this spot. put: what's been put there, as [x, y, z, block, meta]. */
export function stepOut(put, spawn) {
  return (net.chain = net.chain.then(() => {
    if (G.online || G.away || !net.lobby) return;
    const was = { ...settings };
    clearWorld();
    clearOthers();
    net.requested.clear();
    setSigns({});
    setConduits({}, []);
    for (const k of Object.keys(settings)) if (settings[k] === true) settings[k] = false;
    // survival, as in any world: but the day and the weather are the tutorial's to say, and nothing hunts them yet
    Object.assign(settings, {
      animals: true,
      hunger: true,
      thirst: true,
      temperature: true,
      fatigue: true,
      injuries: true,
      durability: true,
      torchMinutes: 0,
      dayLength: 0,
      worldType: 'normal',
      uncraftable: [],
    });
    limitRecipes();
    G.away = { settings: was, put };
    G.rules = null;
    G.mode = 'survival';
    G.dayTime = 0.13;
    weather.cold = false;
    setYear(null);
    forceWeather('clear');
    G.torch = false;
    G.told = [];
    G.inv = new Array(36).fill(null);
    G.equip = emptyEquip();
    G.selected = 4;
    G.spawn = [...spawn];
    G.safeSpawn = false;
    G.cursor = null;
    G.invDirty = true;
    G.lastBars = '';
    G.acc = 0;
    Object.assign(player, {
      ...FRESH_STATS,
      health: 20,
      hunger: 20,
      air: 10,
      exhaustion: 0,
      fallPeak: null,
      flying: false,
      yaw: 0,
      pitch: 0,
    });
    player.pos.set(...spawn);
    player.vel.set(0, 0, 0);
    player.prev.copy(player.pos);
    player.prevYaw = 0;
    buildSpiral();
    $('palette').innerHTML = '';
    resume();
  }));
}

/** Ask the server something and wait for the answer (finding a biome). */
export function ask(msg) {
  const id = net.nextAsk++;
  return new Promise(res => {
    net.pending.set(id, res);
    send({ ...msg, id });
  });
}

function applyTextures() {
  let made = false;
  for (const b of BLOCKS) {
    if (modTiles(b)) made = true;
    resolveTiles(b);
  }
  if (made) buildMips();
  for (const k of Object.keys(iconCache)) delete iconCache[k];
  $('palette').innerHTML = '';
}

function applyServerSettings(s) {
  const was = String(settings.uncraftable);
  Object.assign(settings, s);
  if (String(settings.uncraftable) !== was) {
    limitRecipes();
  }
  if (!settings.animals) for (const a of [...animals]) removeAnimal(a);
}

async function onWelcome(msg) {
  clearWorld();
  clearOthers();
  net.requested.clear();
  loadRegistry(msg.registry);
  applyTextures();
  setSigns(msg.signs);
  setConduits(msg.conduits, msg.lit);
  net.id = msg.id;
  net.name = msg.name;
  net.single = msg.single;
  G.online = true;
  const w = msg.world;
  setSeed(w.seed);
  setTickCount(w.tick);
  applyServerSettings(w.settings);
  G.place = { title: w.title, group: w.group };
  G.mode = w.mode || 'survival';
  G.dayTime = w.dayTime;
  weather.cold = !!w.cold;
  setYear(w.year);
  forceWeather(w.weather, w.force);
  G.locking = false;
  hooks.locking(false);
  G.rules = msg.rules || null; // a course world's limits for students; null for staff and playing alone
  for (const p of msg.players) addOther(p);
  await netModHooks.start(msg.mods || []);
  enterWorld(msg.you, msg.spawn, w);
  if (msg.motd) chatLine('', msg.motd);
}

// ----- sending: block changes this player makes (batched once per tick), where the player is, chunks we need -----
hooks.blockChange = (x, y, z, from, to, meta, cause) => {
  hooks.changed(x, y, z, from, to, meta, cause);
  if (from !== to) {
    signChanged(x, y, z);
    boxGone(x, y, z);
  }
  emit('blockChange', { x, y, z, from: BLOCKS[from].name, to: BLOCKS[to].name, meta, cause });
  if (G.online && cause !== 'net')
    net.outgoing.push(
      to && G.placing && G.placing !== BLOCKS[to].name
        ? [x, y, z, BLOCKS[to].name, meta, G.placing]
        : [x, y, z, BLOCKS[to].name, meta],
    );
};

/** From now on what you place is locked, or isn't. What you've placed so far goes first. */
hooks.lockPlacing = on => {
  if (!G.online) return;
  if (net.outgoing.length) send({ t: 'set', list: net.outgoing });
  net.outgoing = [];
  send({ t: 'lock', mode: on });
};

export function netTick(tick) {
  if (!G.online || !net.ws || net.ws.readyState !== 1) return;
  if (net.outgoing.length) {
    send({ t: 'set', list: net.outgoing });
    net.outgoing = [];
  }
  if (tick % 2 === 0) {
    const p = player.pos;
    const s = `${p.x.toFixed(2)},${p.y.toFixed(2)},${p.z.toFixed(2)},${player.yaw.toFixed(2)},${player.pitch.toFixed(2)},${!!G.torch},${G.inv[G.selected]?.item},${G.state === 'down'}`;
    if (s !== net.lastSent) {
      net.lastSent = s;
      send({
        t: 'move',
        p: [+p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)],
        yaw: +player.yaw.toFixed(2),
        pitch: +player.pitch.toFixed(2),
        torch: !!G.torch,
        held: G.inv[G.selected]?.item || '',
        ...(G.state === 'down' && { down: true }),
      });
    }
  }
}

/** The chunks we'd like, nearest first (meshing.js asks every frame; we tell the server when the list changes). */
function wantChunks(list, preview) {
  if (G.away) preview = true;
  if (preview && net.ws?.readyState !== 1) return;
  const now = performance.now();
  // not ones already on their way
  const ask = list
    .filter(c => !(now - (net.requested.get(key(c[0], c[1])) ?? -1e9) < 10000))
    .slice(0, preview ? 32 : 300);
  if (!ask.length || now - net.wantAt < 250) return;
  net.wantAt = now;
  for (const c of ask) net.requested.set(key(c[0], c[1]), now);
  // the server keeps the whole list, nearest first
  send(preview ? { t: 'preview', want: ask } : { t: 'chunks', want: list.slice(0, 300) });
}

function droppedChunk(cx, cz) {
  if (G.online) send({ t: 'chunks', want: [], drop: [[cx, cz]] });
}

chunkHooks.want = wantChunks;
chunkHooks.dropped = droppedChunk;

export function say(text) {
  if (!net.ws) throw new Error('Not connected');
  // switching game mode is handled here, then told to the server
  const m = /^\/mode\s+(survival|creative)\s*$/.exec(String(text));
  if (m && G.rules && !(G.rules.commands || []).includes('mode')) {
    chatLine('', '/mode is turned off in this world.');
    return;
  }
  if (m) {
    setMode(m[1]);
    return;
  }
  if (G.rules && !G.rules.chat && !String(text).startsWith('/')) {
    chatLine('', 'Chat is turned off in this world.');
    return;
  }
  send({ t: 'chat', text: String(text) });
}

// ----- other players: a simple figure in their colour with a name tag, moving smoothly between updates -----
function nameTag(name) {
  const c = document.createElement('canvas');
  const g = c.getContext('2d');
  g.font = '600 28px "Pixelify Sans", monospace';
  const w = Math.ceil(g.measureText(name).width) + 20;
  c.width = w;
  c.height = 40;
  g.font = '600 28px "Pixelify Sans", monospace';
  g.fillStyle = 'rgba(30,34,44,0.6)';
  g.fillRect(0, 0, w, 40);
  g.fillStyle = '#fff';
  g.textBaseline = 'middle';
  g.fillText(name, 10, 21);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
  s.scale.set(w / 80, 0.5, 1);
  s.renderOrder = 10;
  return s;
}

function addOther(info) {
  if (info.id === net.id || net.others.has(info.id)) return;
  const col = new THREE.Color(info.color);
  const group = new THREE.Group();
  const mat = c => new THREE.MeshLambertMaterial({ color: c });
  // a field scientist: lab coat over a shirt in the player's colour, cargo trousers, explorer hat with goggles
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.8, 0.32), mat(0xe9edf0));
  body.position.y = 1.05;
  const shirt = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.5, 0.02), mat(col));
  shirt.position.set(0, 1.2, -0.17);
  const legs = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.65, 0.3), mat(0x7d7356));
  legs.position.y = 0.33;
  const head = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.42, 0.42), mat(0xf1d6b8));
  head.position.y = 1.66;
  const hat = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.16, 0.46), mat(0xb89b62));
  hat.position.y = 1.93;
  const brim = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.04, 0.66), mat(0x9c8250));
  brim.position.y = 1.86;
  const goggles = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.08, 0.02), mat(0x7fd6e6));
  goggles.position.set(0, 1.79, -0.215);
  // an arm hanging at their left, and one held out in front with what's in it
  const left = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.7, 0.2), mat(0xe2e7eb));
  left.position.set(-0.37, 1.07, 0);
  const right = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.2, 0.52), mat(0xe2e7eb));
  right.position.set(0.37, 1.22, -0.2);
  const fist = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.16, 0.13), mat(0xf1d6b8));
  fist.position.set(0.37, 1.22, -0.5);
  const hand = new THREE.Group();
  hand.position.set(0.37, 1.3, -0.52);
  const tag = nameTag(info.name);
  tag.position.y = 2.35;
  group.add(body, shirt, legs, head, hat, brim, goggles, left, right, fist, hand, tag);
  const [, x, y, z, yaw, , lit, held, down] = info.pose;
  group.position.set(x, y, z);
  group.rotation.y = yaw;
  scene.add(group);
  const o = { info, group, hand, target: new THREE.Vector3(x, y, z), yaw, down: !!down };
  net.others.set(info.id, o);
  carries(o, lit, held);
}

function carries(o, torch, held) {
  inTheirHand(o.hand, ITEMS[held] ? held : '', torch);
  if (torch) carried.set(o.info.id, o.group.position);
  else carried.delete(o.info.id);
}

function clearOthers() {
  carried.clear();
  for (const o of net.others.values()) scene.remove(o.group);
  net.others.clear();
}

export function renderOthers(dt) {
  const k = 1 - Math.exp(-dt * 12);
  for (const o of net.others.values()) {
    o.group.position.lerp(o.target, k);
    o.hand.model?.lit?.(o.hand.lit ? 1 : 0);
    let d = o.yaw - o.group.rotation.y;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    o.group.rotation.y += d * k;
    // (down: flat on their back)
    o.lie = (o.lie || 0) + ((o.down ? 1 : 0) - (o.lie || 0)) * k;
    o.group.rotation.order = 'YXZ';
    o.group.rotation.x = (o.lie * Math.PI) / 2;
    for (const m of o.group.children) if (m.isSprite) m.position.set(0, 2.35 - o.lie * 1.4, -o.lie * 0.9);
  }
}

// ----- chat: Enter opens a line at the bottom left; messages fade after a while -----
function chatLine(from, text, color) {
  const log = $('chatLog');
  const d = document.createElement('div');
  if (from) {
    const b = document.createElement('b');
    b.textContent = from + ': ';
    if (color) b.style.color = color;
    d.appendChild(b);
  } else d.className = 'sys';
  d.appendChild(document.createTextNode(text));
  log.appendChild(d);
  while (log.children.length > 8) log.firstChild.remove();
  setTimeout(() => d.classList.add('old'), 12000);
}

function openChat() {
  G.state = 'chat';
  $('chatInput').classList.remove('hidden');
  $('chatLog').classList.add('open');
  // the key that opened chat is prevented, so it isn't typed
  document.exitPointerLock?.();
  $('chatInput').focus();
}

function closeChat() {
  $('chatInput').value = '';
  $('chatInput').classList.add('hidden');
  $('chatLog').classList.remove('open');
  G.state = 'playing';
  lockPointer();
}

addEventListener(
  'keydown',
  e => {
    if (G.state === 'playing' && (e.code === 'Enter' || e.code === 'KeyT')) {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (hooks.may('chat')) openChat();
      return;
    }
    if (G.state !== 'chat') return;
    e.stopImmediatePropagation();
    if (e.code === 'Escape') {
      e.preventDefault();
      closeChat();
    } else if (e.code === 'Enter') {
      e.preventDefault();
      const t = $('chatInput').value.trim();
      if (t)
        try {
          say(t);
        } catch (err) {
          toast(err.message);
        }
      closeChat();
    }
  },
  true,
);

// ----- hosting: the title screen's "Join" -----
export function joinShared(name) {
  try {
    localStorage.setItem('blocklab.name', name);
  } catch (e) {
    /* storage blocked */
  }
  send({ t: 'join', name });
}

connect();
