// Game state shared between modules. Anything more than one module changes lives here, read and written as G.name.
export const G = {
  animalIds: 0,   // was in animals.ts
  target: null,   // was in interaction.ts
  targetAnimal: null,   // was in interaction.ts
  mining: null,   // was in interaction.ts
  prevAttack: false,   // was in interaction.ts
  inv: new Array(36).fill(null),   // 0-8 hotbar, 9-35 backpack (usable only up to the worn pack's size)
  equip: { head: null, body: null, legs: null, feet: null, back: null, left: null },   // what you wear, and your left hand
  selected: 0,   // was in inventory.ts
  invDirty: true,   // was in inventory.ts
  cursor: null,   // was in inventory.ts
  craft: [],   // was in inventory.ts
  craftSize: 2,   // was in inventory.ts
  acc: 0,   // was in loop.ts
  simFrozen: false,   // was in loop.ts
  simSpeed: 1,   // was in loop.ts
  RENDER_DIST: 5,   // was in meshing.ts
  mode: 'survival',   // was in player.ts
  spawn: [0.5, 60, 0.5],   // was in player.ts
  control: null,   // was in player.ts
  dayTime: 0.05,   // was in render.ts
  flash: 0,   // was in render.ts
  regenT: 0,   // was in survival.ts
  starveT: 0,   // was in survival.ts
  drownT: 0,   // was in survival.ts
  survT: 0,   // was in survival.ts
  nightSpawnT: 0,   // was in survival.ts
  state: 'title',   // was in ui.ts
  lastBars: '',   // was in ui.ts
  soundOn: true,
  away: null,   // the player is in the tutorial, which is only in this browser (net.js: stepOut)
  online: false,   // connected to a multiplayer server (see net.ts)   // was in weather.ts
}





























 ;

export const EQUIP_SLOTS = ['head', 'body', 'legs', 'feet', 'back', 'left'];
export const emptyEquip = () => Object.fromEntries(EQUIP_SLOTS.map(k => [k, null]));
