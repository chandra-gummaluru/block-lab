// What more than one module changes lives here, read and written as G.name.
export const EQUIP_SLOTS = ['head', 'body', 'legs', 'feet', 'back', 'left'];
export const emptyEquip = () => Object.fromEntries(EQUIP_SLOTS.map(k => [k, null]));

export const G = {
  // ----- the game -----
  /** What's on: 'title', 'playing', 'paused', 'inventory', 'console', 'dead'... */
  state: 'title',
  /** 'survival' or 'creative' */
  mode: 'survival',
  /** Connected to a server. */
  online: false,
  /** What a course world lets you do; null outside a course, and for staff. */
  rules: null,
  /** In the tutorial, which is only in this browser (net.js: stepOut). */
  away: null,
  volume: 1, // of every sound, 0 to 1
  mouseSpeed: 1,
  place: null, // the world you're in: { title, group }

  // ----- what you carry -----
  /** 0 to 8 are the hotbar, 9 to 35 the backpack (as far as the one you wear goes). */
  inv: new Array(36).fill(null),
  /** What you wear, and what's in your left hand. */
  equip: emptyEquip(),
  /** Which hotbar slot is in your right hand. */
  selected: 0,
  /** What the pointer is holding while a window is open. */
  cursor: null,
  /** Something you carry changed: draw it again. */
  invDirty: true,
  /** The needs as they were last drawn, so that they're drawn only when they change. */
  lastBars: '',
  /** The chest or machine that's open: what's in it. */
  box: null,
  boxName: null,
  /** What's in the squares things are made on, and how many they are across. */
  craft: [],
  craftSize: 2,
  /** How fast you walk with what you carry between you, 1 for as usual. */
  burden: 1,
  /** Everything you place can't be broken by others (the K key: blocklab/locks.py). */
  locking: false,
  /** The id of the horse you're on, or 0. */
  riding: 0,

  // ----- where you look and what you do -----
  /** The block, and the animal, you look at. */
  target: null,
  targetAnimal: null,
  /** The block you're breaking, and how far. */
  mining: null,
  /** The torch in your hand: how much of it is left, 0 for none. */
  torch: 0,
  /** The left button was down the last time we looked. */
  prevAttack: false,
  /** The item being placed, when the block it becomes has another name. */
  placing: null,
  /** What mods do when you use an item: name -> function. */
  itemUse: new Map(),
  /** What a script holds down instead of the keyboard (api.js). */
  control: null,
  /** Where you start, and start again. */
  spawn: [0.5, 60, 0.5],
  /** Your first place still has to be moved to solid ground, once that part of the world is here. */
  safeSpawn: false,

  // ----- time -----
  /** 0 is sunrise, 0.5 is sunset. */
  dayTime: 0.05,
  /** The time of year, 0 to 1 from the first day of spring (seasons.js). */
  year: 0.36,
  /** Time that's still to be worked through, in fixed steps. */
  acc: 0,
  simFrozen: false,
  simSpeed: 1,
  /** Seconds since you last healed, went hungry, ran out of air, and warmed up or cooled down; and since animals last came out at night. */
  regenT: 0,
  starveT: 0,
  drownT: 0,
  survT: 0,
  nightSpawnT: 0,

  /** The reminders you've had already (tutorial.js). */
  told: [],

  // ----- the picture -----
  /** How far you see, in chunks. */
  RENDER_DIST: 5,
  /** Lightning, from 1 down to 0. */
  flash: 0,
  /** The number the next animal gets. */
  animalIds: 0,
};

/** Whether you can change a locked block: staff in a group's copy, and whoever is placing locked blocks. */
export const mayChange = () => G.locking || (G.online && !G.rules && !!G.place?.group);
