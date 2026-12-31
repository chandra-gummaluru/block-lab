// The tutorial: a world that's always there on the title screen, for anybody and as often as they like. It's a real
// piece of country (meadow.js), only in the player's own browser, and they're led through it a step at a time: a card
// at the top of the screen says what to do now, an arrow points to where, and it waits until they've done it. Nothing
// else works meanwhile: they can go no further than the step they're at, break only the marked block, put it only in
// the marked spot, and make only what's asked for (hooks.may). At the end they can leave, or stay and do as they
// like. It goes through a whole first day: by the end they've done everything it takes to stay alive, and the Survival
// Guide is for looking things up. It's in survival, with hunger, thirst, cold and tiredness as in any world, but what
// hunts by night only comes once they stay on. It's about the game itself and never about what one world is for.
// In every other world, a line says so when you're getting hungry or thirsty, or the first time it gets dark.
import { G } from './state.js';
import './loop.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import {
  B,
  BLOCKS,
  CROSS,
  ITEMS,
  RECIPES,
  SOLID,
  biomeAtPos,
  getBlock,
  getChunk,
  getMeta,
  fits,
  hooks,
  setBlock,
  settings,
} from './engine.js';
import { AREAS, CAMP, SPOTS, START, inHut, indoors, within } from './meadow.js';
import { animals, spawnAnimal } from './animals.js';
import { isNight } from './interaction.js';
import { on as when } from './scripting.js';
import { player } from './player.js';
import { camera, scene } from './render.js';
import { stepOut } from './net.js';
import { quitToTitle, save } from './save.js';
import { addItem, selectSlot, torchesBurn } from './inventory.js';
import { setWeather, uiClick } from './weather.js';
import { $, forceWeather } from './ui.js';
import { ask } from './mods.js';
import { icon } from './icons.js';

const survival = () => G.mode === 'survival';
const inPack = () => G.state === 'inventory' && !G.craftSize && !G.box && !G.station;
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

const is = n => k => k === n;
const isBerry = n => n === 'berries' || !!ITEMS[n]?.tags?.includes('berries');
const isFlask = n => /^flask_/.test(n);
const nameAt = p => BLOCKS[getBlock(...p)]?.name || '';
const up = ([x, y, z]) => [x, y + 1, z];
const same = (a, b) => a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
const cell = t => [t.x, t.y, t.z];
const isBush = t => /berry_bush$/.test(BLOCKS[t.id].name);
const isFire = t => !!t && (t.id === B.campfire || t.id === B.campfire_out);
/** Whether what they'd put down now would go in one of these places. */
const goesIn = (t, places) =>
  !!t && places.some(p => same(p, [t.x + t.normal[0], t.y + t.normal[1], t.z + t.normal[2]]));

/** The campfire's burning, if it wasn't. */
const burn = () => {
  if (!there(SPOTS.fire, 'campfire')) setBlock(...SPOTS.fire, B.campfire);
};

// the animals a step is about: { a, kind, home, r, fed }. They stay near their place
let herd = [];
const boxes = new Map(); // what's in its furnaces and chests (see hooks.boxAway)

function beast(kind, [x, y, z], r) {
  const a = spawnAnimal(kind, x + 0.5, y, z + 0.5, biomeAtPos(x, z).key, { seed: x * 31 + z });
  if (a) herd.push({ a, kind, home: [x + 0.5, z + 0.5], r, fed: false });
}

const whereIs = (kind, test = () => true) => {
  const h = herd.find(h => h.kind === kind && test(h));
  return h && [h.a.pos.x - 0.5, h.a.pos.y, h.a.pos.z - 0.5];
};
const fed = () => herd.filter(h => h.fed).length;

when('tick', () => {
  // no animal comes in at the hut's door: shut in with them, it would stand on the bed
  if (on())
    for (const a of animals)
      if (inHut(a.pos)) {
        a.pos.x = SPOTS.door[0][0] - 0.6;
        a.targetYaw = Math.PI / 2;
      }
  if (!herd.length) return;
  herd = herd.filter(h => animals.includes(h.a));
  for (const { a, home, r } of herd) {
    const dx = home[0] - a.pos.x;
    const dz = home[1] - a.pos.z;
    if (Math.hypot(dx, dz) < r) continue;
    a.fleeT = 0;
    a.targetYaw = Math.atan2(-dx, -dz);
    a.moving = true;
    a.timer = 1.5;
  }
});

const trunk = ([x, y, z], high = 4) => {
  const out = [];
  for (let k = 0; k < high; k++) if (isLog(nameAt([x, y + k, z]))) out.push([x, y + k, z]);
  return out;
};
const wood = () => [...trunk(SPOTS.tree2, 5), ...trunk(SPOTS.tree)];

/** What they've been handed, that they didn't get for themselves: { item, n, t: when, now: at the step they're at }. */
let gifts = [];
const late = () => performance.now() - m.since > 9000;

/** If they haven't got what a step needs (they've used it up, or skipped to here) they're handed it, and the card says so. */
const need = (test, n, item) => {
  const k = n - count(test);
  if (k <= 0) return;
  addItem(item, k);
  gifts.push({ item, n: k, t: performance.now(), now: true });
};

const has = (b, item) => !!b?.slots.some(s => s?.item === item);
const isHoe = n => ITEMS[n]?.tool?.type === 'hoe';
const isDoor = n => /_door$/.test(n);
const doorIs = open => isDoor(nameAt(SPOTS.door[0])) && !!(getMeta(...SPOTS.door[0]) & 4) === open;
const atDoor = t => !!t && isDoor(BLOCKS[t.id].name);

/** Steps that come up over and over. Made on the crafting table: test, what it makes; parts, what goes in: [test, how many, item]. */
const craft = (text, test, more, parts, n = 1) => ({
  text,
  keys: ['right'],
  inside: 'table',
  table: true,
  make: test,
  mark: SPOTS.table,
  show: '#craftWrap',
  more,
  fix: () => {
    if (count(test) < n) for (const p of parts) need(...p);
  },
  done: () => count(test) >= n,
});

/** And at one of the workbenches, which show what they make in a list. */
const bench = (where, text, test, more, parts, n = 1) => ({
  text,
  keys: ['left'],
  inside: where,
  use: t => !!t && same(cell(t), SPOTS[where]),
  make: test,
  mark: SPOTS[where],
  more,
  fix: () => {
    if (count(test) < n) for (const p of parts) need(...p);
  },
  done: () => count(test) >= n,
});

const close = () => ({ text: 'Close it', keys: ['E'], done: () => G.state === 'playing' });

// A part: { id, title, steps, from: where to stand if they skip to it, ready: what they need by then }. A step: text, and more (a line of detail); keys, what to press ('mouse', 'left' and
// 'right' draw the mouse); done(m): is it done, given what the player did since the step began; start: what happens
// as it begins; mark: where the arrow points; show: what on the screen it's about; inside: it's done in this screen
// ('pack', 'table' or the name of a workbench in SPOTS), so when it's closed the keys are the ones that open it. What they're allowed: learn, a way of
// moving that they have from now on; area, where they can go (AREAS in meadow.js), from now on; cells(), the blocks
// they can break, with: only holding this; put, where they can put what they hold; make, what they can craft; fix:
// puts right what they've wasted; hold, what has to be in their hand, and name, what the card calls it; use(t), what
// they can right-click; spots(), the marked places that aren't blocks yet; prey, the animal they can hit; read, how many
// seconds it's up when there's nothing to do but read it; sky, the weather it brings; time, how late it gets.
// m: { turned, walked, ran, jumped, flew, selected, pack, moved, break, place, pickup, craft, use, out }, where out
// is the names of the blocks they took out.
const PARTS = [
  {
    id: 'move',
    title: 'Moving',
    from: START,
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
    from: [244, 51, 25],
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
    from: [243, 52, 21],
    steps: [
      {
        text: 'Get two logs from the tree',
        keys: ['left'],
        more: 'Hold the button down on the trunk, and pick up what falls out.',
        area: 'camp',
        cells: () => trunk(SPOTS.tree),
        mark: SPOTS.tree,
        fix: () => {
          if (!trunk(SPOTS.tree).length && late()) need(isLog, 2, 'log');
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
      close(),
      {
        text: 'Open the crafting table',
        keys: ['right'],
        more: 'You make most things on one of these. In other worlds, you start with one in your inventory.',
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
      close(),
    ],
  },
  {
    id: 'mine',
    title: 'Mining and metal',
    from: [240, 52, 21],
    ready: () => need(isPick, 1, 'wooden_pickaxe'),
    steps: [
      {
        text: 'Put on the backpack',
        keys: ['left'],
        inside: 'pack',
        pack: true,
        area: 'camp',
        more: 'Hold Shift and click it to wear it. It gives you 27 more squares to carry things in. In other worlds, you make one from plant fibre and wool',
        fix: () => {
          if (!G.equip.back) need(is('backpack'), 1, 'backpack');
        },
        done: () => !!G.equip.back,
      },
      close(),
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
        text: 'Mine the three marked stones',
        keys: ['left'],
        more: 'You need a pickaxe for stone. Hold the button down until each one breaks, and pick up the cobblestone.',
        area: 'rock',
        cells: () => SPOTS.rock.filter(c => getBlock(...c)),
        with: isPick,
        mark: SPOTS.rock[0],
        done: () => !SPOTS.rock.some(c => getBlock(...c)),
      },
      {
        text: 'Mine the coal beside it',
        keys: ['left'],
        more: 'Black specks in rock are coal, for torches and furnaces. You need two pieces.',
        cells: () => SPOTS.coal.filter(p => there(p, 'coal_ore')),
        with: isPick,
        mark: () => SPOTS.coal.find(p => there(p, 'coal_ore')) || SPOTS.coal[0],
        fix: () => {
          if (late() && !SPOTS.coal.some(p => there(p, 'coal_ore'))) need(is('coal'), 2, 'coal');
        },
        done: () => count(is('coal')) >= 2,
      },
      {
        text: 'Make a stone pickaxe',
        keys: ['right'],
        inside: 'table',
        table: true,
        make: is('stone_pickaxe'),
        mark: SPOTS.table,
        show: '#craftWrap',
        more: 'Like the wooden one, with three cobblestone along the top. It lasts twice as long, and works on iron',
        fix: () => {
          if (!count(is('stone_pickaxe'))) {
            need(is('cobblestone'), 3, 'cobblestone');
            need(isStick, 2, 'stick');
          }
        },
        done: () => count(is('stone_pickaxe')) > 0,
      },
      close(),
      {
        text: 'Mine the iron',
        keys: ['left'],
        more: 'A wooden pickaxe gets nothing out of iron. A stone one does.',
        cells: () => (there(SPOTS.iron, 'iron_ore') ? [SPOTS.iron] : []),
        hold: is('stone_pickaxe'),
        name: 'the stone pickaxe',
        with: is('stone_pickaxe'),
        mark: SPOTS.iron,
        fix: () => {
          if (late() && !there(SPOTS.iron, 'iron_ore')) need(is('raw_iron'), 1, 'raw_iron');
        },
        done: () => count(is('raw_iron')) > 0,
      },
      {
        text: 'Melt the iron in the furnace',
        keys: ['left'],
        inside: 'furnace',
        use: t => !!t && same(cell(t), SPOTS.furnace),
        mark: SPOTS.furnace,
        show: '#boxWrap',
        more: () => {
          const b = boxes.get(SPOTS.furnace.join());
          if (b?.slots.some(s => s?.item === 'iron_ingot')) return 'Hold Shift and click the ingot to take it';
          if (b?.on) return 'It takes ten seconds. The arrow shows how far it is';
          if (b && has(b, 'raw_iron') && has(b, 'coal')) return 'Turn the dial to start it';
          return 'Hold Shift and click the iron, then the coal: the iron goes at the top and the coal at the bottom. In other worlds, you make a furnace from eight cobblestone';
        },
        fix: () => {
          const b = boxes.get(SPOTS.furnace.join());
          if (b?.on || has(b, 'iron_ingot') || count(is('iron_ingot'))) return;
          if (!has(b, 'raw_iron')) need(is('raw_iron'), 1, 'raw_iron');
          if (!has(b, 'coal')) need(is('coal'), 1, 'coal');
        },
        done: () => count(is('iron_ingot')) > 0,
      },
      close(),
      bench(
        'anvil',
        'Hammer the iron into rods',
        is('iron_rod'),
        'Iron is worked at an anvil. Press Make by the iron rod. In other worlds, you make an anvil from seven ingots',
        [[is('iron_ingot'), 1, 'iron_ingot']],
      ),
      bench(
        'anvil',
        'Make nails from a rod',
        is('iron_nails'),
        "Press Make by the iron nails. They're for a door, which you'll want before tonight",
        [[is('iron_rod'), 1, 'iron_rod']],
        2,
      ),
      close(),
    ],
  },
  {
    id: 'water',
    title: 'Water and fire',
    from: [243, 52, 21],
    ready: () => {
      if (!G.equip.back) {
        G.equip.back = { item: 'backpack', count: 1 };
        // (they may have skipped putting it on)
        const i = G.inv.findIndex(s => s?.item === 'backpack');
        if (i >= 0) G.inv[i] = null;
        else gifts.push({ item: 'backpack', n: 1, t: performance.now(), now: true });
      }
      player.thirst = Math.min(player.thirst, 8);
      player.hunger = Math.min(player.hunger, 9);
      G.invDirty = true;
    },
    steps: [
      {
        text: 'See how you are',
        more: 'Top left: health, food, water, energy and body heat. Act before one turns red. Water runs out first, and you need some now.',
        area: 'home',
        show: '#vitals',
        read: 9,
      },
      {
        text: 'Get six more logs',
        keys: ['left'],
        more: 'Both marked trees will do. You need wood for a fire and a flask, and later for a hoe, a wall and a door.',
        cells: wood,
        mark: () => wood()[0] || SPOTS.tree2,
        fix: () => {
          if (!wood().length && late()) need(isLog, 6, 'log');
        },
        done: () => count(isLog) >= 6,
      },
      craft(
        'Make sticks',
        isStick,
        'Two planks, one above the other, as before. A fire takes three sticks',
        [[isPlank, 2, 'planks']],
        3,
      ),
      craft('Make a campfire', is('campfire'), 'A log in the middle, with a stick above it and one on each side', [
        [isStick, 3, 'stick'],
        [isLog, 1, 'log'],
      ]),
      {
        ...craft(
          'Make the other logs into planks',
          isPlank,
          'Put them in the grid, and Shift-click the planks. Different kinds of log go in one at a time',
          [],
        ),
        fix: () => {
          if (!count(isLog)) need(isPlank, 4, 'planks');
        },
        done: () => !count(isLog) && count(isPlank) >= 4,
      },
      craft('Make a flask', isFlask, 'Three planks in a V: two with a gap between them, and one below the gap', [
        [isPlank, 3, 'planks'],
      ]),
      close(),
      {
        text: 'Put the campfire in the marked spot',
        keys: ['right'],
        more: 'Look at the ground there. A new fire is already burning.',
        spots: () => [SPOTS.fire],
        mark: SPOTS.fire,
        fix: () => {
          if (!isFire({ id: getBlock(...SPOTS.fire) })) need(is('campfire'), 1, 'campfire');
        },
        hold: is('campfire'),
        name: 'the campfire',
        use: t => goesIn(t, [SPOTS.fire]) && is('campfire')(held()),
        done: () => there(SPOTS.fire, 'campfire'),
      },
      {
        text: 'Put some wood on it',
        keys: ['right'],
        more: 'It has three minutes of wood to begin with. Logs, planks, sticks and coal all burn. If a fire goes out, flint and steel lights it again.',
        mark: SPOTS.fire,
        fix: () => need(n => next().hold(n), 1, 'planks'),
        hold: n => isLog(n) || isPlank(n) || isStick(n),
        name: 'some planks',
        use: t => isFire(t) && next().hold(held()),
        done: m => m.wood,
      },
      {
        text: 'Fill your flask at the pond',
        keys: ['right'],
        more: 'Look at the water.',
        mark: SPOTS.pond,
        fix: () => {
          if (!count(isFlask)) need(is('flask_empty'), 1, 'flask_empty');
        },
        hold: is('flask_empty'),
        name: 'the flask',
        use: () => is('flask_empty')(held()),
        done: () => count(is('flask_dirty')) > 0,
      },
      {
        text: 'Boil the water',
        keys: ['right'],
        more: 'River water can make you sick, and boiling makes it safe. Use the full flask on the fire.',
        mark: SPOTS.fire,
        start: () => {
          burn();
          if (!count(isFlask)) need(is('flask_dirty'), 1, 'flask_dirty');
        },
        hold: is('flask_dirty'),
        name: 'the flask',
        use: t => isFire(t) && is('flask_dirty')(held()),
        done: () => count(is('flask_clean')) > 0,
      },
      {
        text: 'Drink it',
        keys: ['right'],
        more: 'Look away from the fire first. Boiled water is always safe. Never drink from the sea.',
        hold: is('flask_clean'),
        name: 'the flask',
        use: t => !isFire(t) && is('flask_clean')(held()),
        done: () => !count(is('flask_clean')),
      },
    ],
  },
  {
    id: 'food',
    title: 'Food',
    from: [243, 52, 21],
    ready: () => {
      burn();
      player.hunger = Math.min(player.hunger, 9);
    },
    steps: [
      {
        text: 'Pick some berries',
        keys: ['right'],
        more: "They're the quickest food there is. The bush grows more later.",
        area: 'home',
        mark: SPOTS.bush,
        spots: () => [SPOTS.bush],
        // (any bush will do)
        use: t => !!t && isBush(t),
        fix: () => {
          if (late() && !there(SPOTS.bush, 'raspberry_bush')) need(isBerry, 1, 'raspberries');
        },
        done: () => count(isBerry) > 0,
      },
      {
        text: 'Eat one',
        keys: ['right'],
        start: m => {
          m.had = count(isBerry);
        },
        hold: isBerry,
        name: 'the berries',
        use: t => !isFire(t) && !(t && isBush(t)) && isBerry(held()),
        done: m => count(isBerry) < m.had,
      },
      {
        text: 'Hunt the chicken',
        keys: ['left'],
        more: "Berries won't fill you, but meat does. Hit it until it drops: it runs, so keep up. An axe hits hardest.",
        start: () => beast('chicken', SPOTS.hen, 5),
        mark: () => whereIs('chicken') || SPOTS.hen,
        prey: 'chicken',
        done: () => !herd.some(h => h.kind === 'chicken') || count(is('raw_meat')) > 0,
      },
      {
        text: 'Pick up the meat',
        keys: ['W', 'A', 'S', 'D'],
        fix: () => {
          if (late()) need(is('raw_meat'), 1, 'raw_meat');
        },
        done: () => count(is('raw_meat')) > 0,
      },
      {
        text: 'Cook it on the fire',
        keys: ['right'],
        more: 'Raw meat makes you sick half the time.',
        mark: SPOTS.fire,
        hold: is('raw_meat'),
        name: 'the meat',
        use: t => isFire(t) && is('raw_meat')(held()),
        done: () => count(is('cooked_meat')) > 0,
      },
      {
        text: 'Eat it',
        keys: ['right'],
        more: 'Look away from the fire first. While food and water are high, you heal by yourself.',
        start: m => {
          player.hunger = Math.min(player.hunger, 15);
          m.had = count(is('cooked_meat'));
        },
        hold: is('cooked_meat'),
        name: 'the meat',
        use: t => !isFire(t) && is('cooked_meat')(held()),
        done: m => count(is('cooked_meat')) < m.had,
      },
    ],
  },
  {
    id: 'farm',
    title: 'Growing food',
    from: [244, 50, 31],
    steps: [
      craft('Make some more sticks', isStick, 'Two planks, one above the other', [[isPlank, 2, 'planks']], 2),
      craft('Make a hoe', isHoe, 'Two planks side by side at the top, and two sticks under the second one', [
        [isPlank, 2, 'planks'],
        [isStick, 2, 'stick'],
      ]),
      close(),
      {
        text: 'Dig up the wild potatoes',
        keys: ['left'],
        more: 'Many crops grow wild. One plant is enough to start a field.',
        area: 'home',
        cells: () => [SPOTS.wild].filter(p => getBlock(...p)),
        mark: SPOTS.wild,
        fix: () => {
          if (late() && !getBlock(...SPOTS.wild)) need(is('potato'), 1, 'potato');
        },
        done: () => count(is('potato')) > 0,
      },
      {
        text: 'Turn the marked grass into soil',
        keys: ['right'],
        more: 'Use your hoe. Crops grow three times as fast with water within four blocks.',
        spots: () => [SPOTS.plot],
        mark: SPOTS.plot,
        fix: () => need(isHoe, 1, 'wooden_hoe'),
        hold: isHoe,
        name: 'the hoe',
        use: t => !!t && same(cell(t), SPOTS.plot) && isHoe(held()),
        done: () => !!BLOCKS[getBlock(...SPOTS.plot)]?.farmland,
      },
      {
        text: 'Plant a potato in it',
        keys: ['right'],
        more: 'Seeds go in the same way. You find them by breaking tall grass.',
        spots: () => [SPOTS.plot],
        mark: SPOTS.plot,
        fix: () => {
          if (!/^potato_crop/.test(nameAt(up(SPOTS.plot)))) need(is('potato'), 1, 'potato');
        },
        hold: is('potato'),
        name: 'the potatoes',
        use: t => !!t && same(cell(t), SPOTS.plot) && is('potato')(held()),
        done: () => /^potato_crop/.test(nameAt(up(SPOTS.plot))),
      },
    ],
  },
  {
    id: 'animals',
    title: 'Keeping animals',
    from: [244, 50, 31],
    ready: () => {
      for (const p of SPOTS.grass) if (!getBlock(...p)) setBlock(...p, B.tall_grass);
      beast('sheep', SPOTS.sheep, 4);
      beast('sheep', [SPOTS.sheep[0] + 1, SPOTS.sheep[1], SPOTS.sheep[2] - 2], 4);
    },
    steps: [
      {
        text: 'Cut the tall grass',
        keys: ['left'],
        more: 'About one in three has plant fibre in it. You need five: three for a bandage, and two for the sheep.',
        area: 'home',
        cells: () => SPOTS.grass.filter(p => there(p, 'tall_grass')),
        mark: SPOTS.grass[1],
        // (what there wasn't in it)
        fix: () => {
          if (!SPOTS.grass.some(p => there(p, 'tall_grass'))) need(is('plant_fiber'), 5, 'plant_fiber');
        },
        done: () => count(is('plant_fiber')) >= 5 && !SPOTS.grass.some(p => there(p, 'tall_grass')),
      },
      craft('Make a bandage', is('bandage'), 'Three plant fibres, anywhere in the grid', [
        [is('plant_fiber'), 3, 'plant_fiber'],
      ]),
      close(),
      {
        text: 'Bandage your hand',
        keys: ['right'],
        more: "You cut it on the grass, and it's bleeding. Bleeding takes half your health in 40 seconds, and a bite can start it too, so always carry a bandage.",
        start: () => {
          player.health = Math.min(player.health, 16);
          player.bleed = 40;
        },
        hold: is('bandage'),
        name: 'the bandage',
        use: t => !(t && (BLOCKS[t.id].station || t.id === B.crafting_table)) && is('bandage')(held()),
        done: () => !count(is('bandage')),
      },
      {
        text: 'Feed a sheep',
        keys: ['right'],
        fix: () => {
          if (!fed()) need(is('plant_fiber'), 1, 'plant_fiber');
        },
        more: 'They like plant fibre. Walk up slowly. Every animal has its own favourite food.',
        mark: () => whereIs('sheep', h => !h.fed) || SPOTS.sheep,
        hold: is('plant_fiber'),
        name: 'the plant fibre',
        done: () => fed() > 0,
      },
      {
        text: 'Feed the other one too',
        keys: ['right'],
        mark: () => whereIs('sheep', h => !h.fed) || SPOTS.sheep,
        fix: () => {
          if (fed() < 2) need(is('plant_fiber'), 1, 'plant_fiber');
        },
        hold: is('plant_fiber'),
        name: 'the plant fibre',
        done: () => fed() > 1,
      },
      {
        text: 'Wait for their lamb',
        more: 'Two that are fed have a young one. Keep a few and you never run out of wool, milk, eggs or meat.',
        mark: () => whereIs('sheep') || SPOTS.sheep,
        // they may have forgotten it by now
        fix: () => {
          for (const h of herd) if (h.kind === 'sheep' && !(h.a.love > 0) && !(h.a.breedCd > 0)) h.a.love = 30;
        },
        done: m => animals.some(a => a.type === 'sheep' && a.baby) || performance.now() - m.since > 25000,
      },
    ],
  },
  {
    id: 'storm',
    title: 'A storm is coming',
    from: [243, 52, 21],
    steps: [
      {
        text: 'Get ready for the night',
        more: "The wind is up and it's getting late. Rain chills you, and wolves and bears come out in the dark. You need a light, walls and a roof.",
        area: 'home',
        sky: ['windy', 0.7],
        time: 0.36,
        read: 9,
      },
      craft('Make torches', is('torch'), 'One coal above one stick makes four. Then Shift-click them', [
        [is('coal'), 1, 'coal'],
        [isStick, 1, 'stick'],
      ]),
      close(),
      bench(
        'bench',
        'Make a door',
        isDoor,
        "Type door in the search box, and press Make by the oak door. It takes six planks and two of your nails. In other worlds, you make a carpenter's bench from four planks and four sticks",
        [
          [isPlank, 6, 'planks'],
          [is('iron_nails'), 2, 'iron_nails'],
        ],
      ),
      close(),
      {
        text: 'Fill the gaps in the hut',
        keys: ['right'],
        more: "Put planks in the marked spots to finish the wall. In other worlds, you can also dig into a hillside: that's three walls and a roof for nothing.",
        sky: ['cloudy', 0.8],
        time: 0.42,
        spots: () => SPOTS.gaps.filter(p => !getBlock(...p)),
        mark: () => SPOTS.gaps.find(p => !getBlock(...p)) || SPOTS.gaps[0],
        fix: () => need(isPlank, SPOTS.gaps.filter(p => !getBlock(...p)).length, 'planks'),
        hold: isPlank,
        name: 'the planks',
        use: t => goesIn(t, SPOTS.gaps) && isPlank(held()),
        done: () => SPOTS.gaps.every(p => getBlock(...p)),
      },
      {
        text: 'Put the door in the doorway',
        keys: ['right'],
        more: 'Stand outside, and look at the ground in the doorway.',
        spots: () => SPOTS.door.filter(p => !getBlock(...p)),
        mark: SPOTS.door[0],
        fix: () => {
          if (!isDoor(nameAt(SPOTS.door[0]))) need(isDoor, 1, 'oak_door');
        },
        hold: isDoor,
        name: 'the door',
        use: t => goesIn(t, [SPOTS.door[0]]) && isDoor(held()),
        done: () => isDoor(nameAt(SPOTS.door[0])),
      },
      {
        text: 'Open the door',
        keys: ['right'],
        mark: SPOTS.door[0],
        use: atDoor,
        done: () => doorIs(true),
      },
      {
        text: 'Go in and put a torch in the corner',
        keys: ['right'],
        more: 'Animals that hunt stay away from light.',
        time: 0.46,
        spots: () => [SPOTS.light],
        mark: () => (indoors(player.pos) ? SPOTS.light : SPOTS.door[0]),
        fix: () => {
          if (!there(SPOTS.light, 'torch')) need(is('torch'), 1, 'torch');
        },
        hold: is('torch'),
        name: 'a torch',
        use: t => atDoor(t) || (indoors(player.pos) && goesIn(t, [SPOTS.light]) && is('torch')(held())),
        done: () => there(SPOTS.light, 'torch') && indoors(player.pos),
      },
      {
        text: 'Close the door behind you',
        keys: ['right'],
        more: 'With no door, fill the doorway with two blocks and dig them out in the morning.',
        area: 'hut',
        mark: SPOTS.door[0],
        use: atDoor,
        done: () => doorIs(false),
      },
      {
        text: 'Watch the storm from the window',
        more: "Out there you'd be freezing before long. If you're ever caught in one, get under any roof and light a fire.",
        sky: ['storm', 0.9],
        time: 0.6,
        read: 12,
        when: isNight,
      },
      {
        text: 'Sleep until morning',
        keys: ['right'],
        more: "Use the bedroll. In other worlds, you make one from three wool. Sleep fills your energy, and it's where you wake up if you die.",
        mark: SPOTS.bed,
        start: () => {
          if (!isNight()) G.dayTime = 0.6;
        },
        use: t => !!t && t.id === B.bedroll,
        done: () => G.dayTime < 0.3,
      },
      {
        text: 'Open the door',
        keys: ['right'],
        more: 'The storm has passed.',
        sky: ['clear', 0.5],
        start: () => {
          const p = up(SPOTS.plot);
          if (/^potato_crop/.test(nameAt(p))) setBlock(...p, B.potato_crop_3);
        },
        mark: SPOTS.door[0],
        use: atDoor,
        done: () => doorIs(true),
      },
      {
        text: 'Dig up your potatoes',
        keys: ['left'],
        more: "They're ripe when they look like this. Eat some, and plant the rest.",
        area: 'home',
        use: atDoor,
        start: () => {
          const p = up(SPOTS.plot);
          if (/^potato_crop/.test(nameAt(p))) return;
          setBlock(...SPOTS.plot, B.farmland_wet);
          setBlock(...p, B.potato_crop_3);
        },
        cells: () => [up(SPOTS.plot)].filter(p => getBlock(...p)),
        mark: up(SPOTS.plot),
        done: () => !getBlock(...up(SPOTS.plot)),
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
let late0 = null; // how late it's getting (see time)
let been = false; // they've been in it since the title screen
let area = null; // the ways of moving they've learned, and how far they can go
// low: what they've been reminded of and hasn't got better yet
let tip = null;
let told = new Set();
let low = new Set();
let goal = null;
const on = () => at >= 0;
const next = () => steps[n];
const REOPEN = { pack: ['E'] };
const open = name =>
  name === 'pack'
    ? inPack()
    : G.state === 'inventory' &&
      (name === 'table' ? G.craftSize === 3 : name === 'furnace' ? !!G.box && G.boxName === 'furnace' : !!G.station);
const fresh = () => ({ since: performance.now(), turned: 0, walked: 0, ran: 0, out: [] });

function step(i, k) {
  if (k >= PARTS[i].steps.length) {
    i++;
    k = 0;
  }
  if (i >= PARTS.length) return finish();
  const part = PARTS[i];
  // (long enough to be read, if the step was over at once)
  gifts = gifts.filter(g => performance.now() - g.t < 5000).map(g => ({ ...g, now: false }));
  if (!k) {
    part.ready?.();
    G.spawn = stand(part.from);
  }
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
  if (s.sky) setWeather(...s.sky);
  late0 = s.time ?? null;
  s.start?.(m);
  goal = s.mark || null;
  outline();
}

const stand = ([x, y, z]) => (x % 1 ? [x, y, z] : [x + 0.5, y, z + 0.5]);

/** On to the next part, for somebody who knows this one. */
function skip() {
  for (const s of PARTS[at].steps) if (s.learn) can.add(s.learn);
  const to = PARTS[at + 1];
  if (to) {
    player.pos.set(...stand(to.from));
    player.vel.set(0, 0, 0);
    player.prev.copy(player.pos);
    player.fallPeak = null;
    last = null;
  }
  step(at + 1, 0);
  draw();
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
  herd = [];
  boxes.clear();
  gifts = [];
  been = true;
  await stepOut(CAMP, START);
  if (G.away) {
    step(0, 0);
    draw();
  }
};

async function finish() {
  at = -1;
  goal = null;
  late0 = null;
  outline();
  draw();
  // from now on it's a world like any other
  Object.assign(settings, { predators: true, daylight: true });
  G.dayTime = 0.08;
  if (G.state === 'playing') setWeather('clear');
  const r = await ask('tutorial', {
    title: "That's the tutorial",
    text: "You've lasted a day and a night: water, fire, food, animals, tools, and a roof over your head. In other worlds, you make the workbenches yourself: a furnace, a carpenter's bench, and an anvil once you have seven iron ingots. The Survival Guide has every recipe and number when you need one: press B to read it. Q drops what you're holding, and T is for talking to the others in your world.",
    buttons: ['Leave', 'Stay a while'],
  });
  if (G.away && r?.button === 'Leave') quitToTitle();
}

// ----- what they're allowed: only what the step is about -----
const RULES = {
  walk: () => can.has('walk'),
  run: () => can.has('run'),
  jump: () => can.has('jump'),
  break: (s, t) =>
    (!!s.cells && !!t && CROSS[t.id]) ||
    (!!s.cells && !!t && (!s.with || s.with(held())) && s.cells().some(c => same(c, cell(t)))),
  attack: s => !!s.prey && G.targetAnimal?.type === s.prey,
  use: (s, t) =>
    s.use
      ? !!s.use(t)
      : !!t &&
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
  herd = [];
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
  // what was in a box that's broken falls out of it
  const k = [e.x, e.y, e.z].join();
  const b = G.away && e.from !== e.to && boxes.get(k);
  if (b) {
    boxes.delete(k);
    hooks.spill({ at: b.at, slots: b.slots.filter(Boolean) });
  }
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

const ended = t => t.replace(/([^.])$/, '$1.');

/** So many of an item, in words: 'a backpack', '6 planks', '2 coal'. */
function amount(item, k) {
  const name = ITEMS[item].display.replace(/ \(.*/, '').toLowerCase();
  const mass = /^(coal|dirt|cobblestone|raw \w+|flask of .*)$/.test(name);
  if (k > 1) return `${k} ${mass || /s$/.test(name) ? name : name.replace(/o$/, 'oe').replace(/ch$/, 'che') + 's'}`;
  if (/s$/.test(name) || (mass && !/^flask/.test(name))) return `some ${name}`;
  return `${/^[aeiou]/.test(name) ? 'an' : 'a'} ${name}`;
}

/** What they've just been handed, with its picture. */
function giftRow() {
  const row = elt('div', 'lessonGift');
  const all = new Map();
  for (const g of gifts) all.set(g.item, (all.get(g.item) || 0) + g.n);
  for (const item of all.keys()) {
    const im = document.createElement('img');
    im.src = icon(item);
    im.alt = '';
    row.append(im);
  }
  const names = [...all].map(([item, k]) => amount(item, k));
  const one = all.size === 1 && [...all.values()][0] === 1 && !/s$/.test(names[0]);
  const last = names.pop();
  const list = names.length ? `${names.join(', ')} and ${last}` : last;
  row.append(
    elt('span', '', `${list[0].toUpperCase()}${list.slice(1)} ${one ? 'has' : 'have'} been added to your inventory.`),
  );
  return row;
}

const say = t => (typeof t === 'function' ? t() : t) || '';
const empty = s => !!s.hold && G.state === 'playing' && !s.hold(held());
const keysOf = s => (s.inside && !open(s.inside) ? REOPEN[s.inside] || ['right'] : empty(s) ? ['1', '–', '9'] : s.keys);
const moreOf = s => (empty(s) ? `First hold ${s.name}: press the number of its square at the bottom.` : say(s.more));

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
  const key = on()
    ? `${PARTS[at].id}|${n}|${!!good}|${how}|${moreOf(now) + keysOf(now)}|${gifts.map(g => g.item + g.n)}`
    : `tip|${tip.id}`;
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
      elt('span', 'lessonText', good ? 'Done!' : ended([now.text, say(now.more)].filter(Boolean).join('. '))),
      ...(good ? [] : [keyRow(keysOf(now))]),
    );
    card.replaceChildren(row, ...(gifts.length ? [giftRow()] : []));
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
  foot.append(elt('kbd', '', 'Esc'), elt('span', '', 'Leave'), elt('kbd', '', 'K'), elt('span', '', 'Skip this part'));
  card.replaceChildren(
    head,
    row,
    ...(gifts.length ? [giftRow()] : []),
    ...(moreOf(now) ? [elt('p', '', ended(moreOf(now)))] : []),
    foot,
  );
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
  const list = s ? s.cells?.() || s.spots?.() || (s.put ? [s.put] : []) : [];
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
    // (not its storm, or its night)
    if (been) {
      been = false;
      herd = [];
      late0 = null;
      forceWeather('clear');
      G.dayTime = 0.13;
    }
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
  if (late0 !== null && G.state !== 'paused') {
    if (G.dayTime < late0) G.dayTime = Math.min(late0, G.dayTime + 0.0035);
    else late0 = null;
  }
  for (const h of herd) if (h.a.love > 0) h.fed = true;
  gifts = gifts.filter(g => g.now || t - g.t < 5000);
  const s = next();
  if (s.hold && G.state === 'playing') handy(s.hold);
  if (good) {
    if (t - good > 900) step(at, n + 1);
  } else if (s.read ? t - m.since > s.read * 1000 && (!s.when || s.when()) : s.done(m)) {
    good = t;
    goal = null;
    uiClick();
  } else s.fix?.();
  draw();
}, 100);

/** What a step needs is where a number key can reach it: out of the backpack, if that's where it went. */
function handy(test) {
  if (G.inv.slice(0, 9).some(s => s && test(s.item))) return;
  const i = G.inv.findIndex(s => s && test(s.item));
  if (i < 0) return;
  let to = G.inv.slice(0, 9).findIndex(s => !s);
  // (not in place of a tool, or of what's in their hand)
  if (to < 0) to = G.inv.slice(0, 9).findIndex((s, k) => k !== G.selected && !ITEMS[s.item]?.tool);
  if (to < 0) to = (G.selected + 1) % 9;
  [G.inv[i], G.inv[to]] = [G.inv[to], G.inv[i]];
  G.invDirty = true;
}

// its campfire: the server minds the fires of every other world (fires.py)
hooks.campfire = ({ op, at: [x, y, z], item }) => {
  if (op === 'out' && on()) return;
  if (op === 'add') m && (m.wood = true);
  else setBlock(x, y, z, op === 'light' ? B.campfire : B.campfire_out);
  hooks.fire({ op, item, ok: true });
};

// and its boxes: { slots, and for a furnace or a kiln on, done and fuel, in seconds }, by where they are. The server has
// those of every other world, and minds what's melting (kitchen.py)
const FUEL = 6;
const IN = [0, 1, 2];
const OUT = [3, 4, 5];
const fuelFor = r => (r.in.some(([it]) => it === 'fuel') ? r.time : 0);
const inOf = r => r.in.filter(([it]) => it !== 'fuel');
const enough = (b, r) =>
  inOf(r).every(
    ([it, k]) => IN.reduce((n, i) => n + (b.slots[i] && fits(it, b.slots[i].item) ? b.slots[i].count : 0), 0) >= k,
  );

/** What it makes of what's in it: the most at once that there's enough for. */
function melts(b, station) {
  const kinds = IN.filter(i => b.slots[i]).map(i => b.slots[i].item);
  const found = RECIPES.filter(
    r =>
      r.station === station &&
      kinds.length &&
      kinds.every(k => inOf(r).some(([it]) => fits(it, k))) &&
      inOf(r).every(([it]) => kinds.some(k => fits(it, k))),
  ).sort((x, y) => x.in[0][1] - y.in[0][1]);
  return found.filter(r => enough(b, r)).at(-1) || found[0] || null;
}

const roomFor = (b, [item, k]) =>
  OUT.find(i => !b.slots[i] || (b.slots[i].item === item && b.slots[i].count + k <= 64));

function trouble(b, r) {
  if (!r) return IN.some(i => b.slots[i]) ? "That doesn't make anything here" : 'Nothing in it';
  if (!enough(b, r)) return 'Not enough in it';
  if (roomFor(b, r.out) === undefined) return "Take out what's done first";
  if (fuelFor(r) && b.fuel <= 0 && !b.slots[FUEL]) return 'No fuel';
  return '';
}

function tellBox(b) {
  const msg = { at: b.at, slots: b.slots };
  if (b.station) {
    const r = melts(b, b.station);
    const why = trouble(b, r);
    const of = r && `${ITEMS[r.out[0]].display}${r.out[1] > 1 ? ` ×${r.out[1]}` : ''}`;
    const done = !r && OUT.some(i => b.slots[i]);
    msg.note = b.on
      ? {
          text: `${of}: ${Math.ceil(r.time - b.done)} s`,
          light: 'yellow',
          bar: b.done / r.time,
          dial: true,
          meter: b.fuel / r.time,
        }
      : {
          text: done ? 'Done' : why || `Ready to make ${of}: turn the dial`,
          light: why && !done ? '' : 'green',
          dial: false,
        };
  }
  hooks.boxSlots(msg);
}

hooks.boxAway = msg => {
  const k = msg.at.join();
  const def = BLOCKS[getBlock(...msg.at)];
  let b = boxes.get(k);
  if (!b || b.name !== def.name) {
    if (!def.container) return;
    b = { at: msg.at, name: def.name, slots: new Array(def.container).fill(null), on: false, done: 0, fuel: 0 };
    if (def.cooker?.melts) b.station = def.cooker.station;
    boxes.set(k, b);
  }
  if (msg.t === 'boxShut') return;
  if (msg.t === 'boxSet') b.slots = msg.slots.map(s => s && { ...s });
  if (msg.t === 'boxTurn' && b.station) {
    b.on = !b.on && !trouble(b, melts(b, b.station));
    b.done = 0;
  }
  melt(b, 0);
  tellBox(b);
};

/** Some seconds of melting. */
function melt(b, dt) {
  if (!b.on) return;
  const r = melts(b, b.station);
  if (r !== b.making) b.done = 0;
  b.making = r;
  if (trouble(b, r)) {
    b.on = false;
    b.done = 0;
    return;
  }
  const take = (i, k) => {
    const s = b.slots[i];
    b.slots[i] = s.count > k ? { ...s, count: s.count - k } : null;
  };
  if (fuelFor(r) && b.fuel <= 0) {
    b.fuel = r.time;
    take(FUEL, 1);
  }
  b.fuel = Math.max(0, b.fuel - dt);
  b.done += dt;
  if (b.done < r.time) return;
  b.done = 0;
  b.fuel = 0;
  for (let [it, k] of inOf(r))
    for (const i of IN) {
      const s = b.slots[i];
      if (!k || !s || !fits(it, s.item)) continue;
      const j = Math.min(k, s.count);
      take(i, j);
      k -= j;
    }
  const to = roomFor(b, r.out);
  b.slots[to] = { item: r.out[0], count: (b.slots[to]?.count || 0) + r.out[1] };
  b.on = !trouble(b, melts(b, b.station));
}

let clock = performance.now();
setInterval(() => {
  const dt = Math.min(1, (performance.now() - clock) / 1000);
  clock = performance.now();
  if (!G.away || G.state === 'paused') return;
  for (const b of boxes.values())
    if (b.on) {
      melt(b, dt);
      tellBox(b);
    }
}, 250);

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
    if (e.code === 'KeyK' && !e.repeat && on() && !good && G.state === 'playing') skip();
    if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  },
  true,
);
