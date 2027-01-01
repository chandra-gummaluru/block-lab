// BlockLab in the browser. Modules are imported in dependency order; each one sets itself up when loaded.
// Then the world's hooks are connected: redrawing chunks, lights, animals and errors. net.js connects to the
// server as it loads; the server sends the definitions and the title screen.
import { B, BLOCKS, CROSS, LAYER, LEAFY, currentCause, hooks, settings } from './engine.js';
// the last module: importing it first loads every module in order (each imports the one before it)
import './mods.js';
import { net } from './net.js';
import { G } from './state.js';
import { dirtyQueue } from './meshing.js';
import { scene, trackLight } from './render.js';
import { trackMap } from './maps.js';
import { spawnAnimalsFor, spawnPredatorsFor } from './animals.js';
import { settleSpawn } from './save.js';
import { logError } from './scripting.js';
import './raft.js'; // and the tutorial

// what you change is drawn at once; what comes from the server a little at a time, nearest first (updateChunks)
hooks.chunkDirty = ch => {
  if (currentCause !== 'net') dirtyQueue.add(ch);
};

hooks.chunkReplaced = old => {
  for (const k of ['mesh', 'water'])
    if (old[k]) {
      scene.remove(old[k]);
      old[k].geometry.dispose();
      old[k] = null;
    }
};

hooks.light = (x, y, z, id) => {
  trackLight(x, y, z, id);
  trackMap(x, y, z, id);
};

hooks.chunkReady = ch => {
  settleSpawn(ch);
  // playing alone, the bigger animals live in this browser; else the server has them (critters.js)
  if ((net.single || G.away) && settings.animals && settings.worldType === 'normal') {
    const heights = groundHeights(ch);
    spawnAnimalsFor(ch, heights);
    if (settings.predators) spawnPredatorsFor(ch, heights);
  }
};

/** The ground under each column: the highest block that isn't air, water, a plant, leaves or a tree trunk. */
function groundHeights(ch) {
  const h = new Int16Array(LAYER);
  for (let c = 0; c < LAYER; c++) {
    let y = ch.top[c];
    for (; y > 0; y--) {
      const id = ch.data[c + y * LAYER];
      if (id && id !== B.water && !CROSS[id] && !LEAFY[id] && !/log|cactus/.test(BLOCKS[id].name)) break;
    }
    h[c] = y;
  }
  return h;
}

hooks.error = msg => logError(msg);
hooks.api = window.game;
