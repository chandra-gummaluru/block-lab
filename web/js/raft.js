// The tutorial's boat. In every other world the server keeps the boats (builtin/machines/mod.py), and the browser draws
// and steers them (client.js there). The tutorial is only in this browser, so this stands in for the server.
import './tutorial.js'; // load order: the module before this one runs first
import { hooks } from './engine.js';
import { startAlone } from './mods.js';
import { net } from './net.js';
import { spawnDrop } from './interaction.js';

const boats = new Map(); // id -> what the server would keep of it: see `vehicle` in mod.py
let tell = null;
let last = 0;

const inIt = b => b.riders[0] !== undefined;

const DO = {
  launch: ({ model, at, yaw }) => {
    const id = String(++last);
    boats.set(id, { id, kind: 'vehicle', model, pos: at, yaw, land: false, dir: 0, riders: {} });
    return id;
  },
  use: ({ id }) => {
    boats.get(id).riders = { 0: net.id };
    return id;
  },
  out: () => {
    const b = [...boats.values()].find(inIt);
    if (b) b.riders = {};
    return b?.id;
  },
  drive: ({ id, pos, yaw }) => {
    Object.assign(boats.get(id), { pos, yaw });
  },
  take: ({ id }) => {
    if (!hooks.may('take')) return;
    const { model, pos } = boats.get(id);
    boats.delete(id);
    tell('gone', id);
    spawnDrop(`machines:${model}`, 1, pos[0], pos[1] + 1.2, pos[2]);
  },
};

/** As the tutorial begins. */
hooks.boatyard = async () => {
  boats.clear();
  const mod = await startAlone('machines', (type, data) => {
    const id = DO[type]?.(data);
    if (boats.has(id)) tell('machine', { ...boats.get(id) });
  });
  tell = mod.tell;
  await hooks.workshop();
};

/** What the tutorial does with it itself, when a step is skipped. */
hooks.launchBoat = (model, at, yaw) => {
  if (boats.size) return;
  const id = DO.launch({ model, at, yaw });
  tell('machine', { ...boats.get(id) });
};
hooks.enterBoat = () => {
  const b = [...boats.values()].at(-1);
  if (b) tell('machine', { ...boats.get(DO.use({ id: b.id })) });
};
hooks.sinkBoat = () => {
  for (const id of [...boats.keys()]) {
    boats.delete(id);
    tell('gone', id);
  }
};

/** Out of it, for when they're taken somewhere else. */
hooks.leaveBoat = () => {
  const b = [...boats.values()].find(inIt);
  if (!b) return;
  b.riders = {};
  tell('machine', { ...b });
};

/** Where the boat is, and whether they're in it. */
hooks.boat = () => {
  const b = [...boats.values()].at(-1);
  return b && { pos: b.pos, in: inIt(b) };
};
