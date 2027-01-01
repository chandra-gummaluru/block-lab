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
  topAt,
  fits,
  hooks,
  setBlock,
  settings,
} from './engine.js';
import { boxMessage } from './boxes.js';
import { AREAS, CAMP, SPOTS, START, inHut, indoors, within } from './meadow.js';
import { animals, removeAnimal, spawnAnimal } from './animals.js';
import { fishing } from './interaction.js';
import { on as when } from './scripting.js';
import { player } from './player.js';
import { camera, scene } from './render.js';
import { send, stepOut } from './net.js';
import { giveGuide } from './books.js';
import { quitToTitle, save } from './save.js';
import { addItem, selectSlot, torchesBurn } from './inventory.js';
import { setWeather, uiClick } from './weather.js';
import { $, forceWeather, lockPointer, toast } from './ui.js';
import { icon } from './icons.js';

const survival = () => G.mode === 'survival';
const inPack = () => G.state === 'inventory' && G.craftSize === 2 && !G.box && !G.station;
/** How many of these there are in the pack, on the mouse and in the grid. */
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
  // and none that's only passing stands about on the fire or in front of the workbenches
  if (on())
    for (const a of animals)
      if (!a.sp.predator && !herd.some(h => h.a === a) && Math.hypot(a.pos.x - 239.5, a.pos.z - 22.5) < 6) {
        a.fleeT = 1;
        a.fleeFrom = new THREE.Vector3(239.5, a.pos.y, 22.5);
      }
  // no animal comes in at the hut's door: shut in with them, it would stand on the bed
  if (on())
    for (const a of animals)
      if (inHut(a.pos)) {
        a.pos.x = SPOTS.door[0][0] - 0.6;
        a.targetYaw = Math.PI / 2;
      }
  if (on()) spare();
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
  gifts.push({ item, n: k });
};

const square = (c, i) => `#invScreen .slot[data-c="${c}"][data-i="${i}"]`;
const has = (b, item) => !!b?.slots.some(s => s?.item === item);
const isHoe = n => ITEMS[n]?.tool?.type === 'hoe';
const isDoor = n => /_door$/.test(n);
const doorIs = open => isDoor(nameAt(SPOTS.door[0])) && !!(getMeta(...SPOTS.door[0]) & 4) === open;
const atDoor = t => !!t && isDoor(BLOCKS[t.id].name);

const isChest = n => /_chest$/.test(n);

/** Steps that come up over and over. On the worktable: what's made (which the grid shows see-through), test, what counts as one; parts, what goes in: [test, how many, item]; know, what to say afterwards. */
const craft = (text, item, test, more, parts, n = 1, know = '') => ({
  text,
  keys: ['left'],
  inside: 'table',
  table: true,
  recipe: item,
  make: test,
  mark: SPOTS.table,
  more,
  know,
  fix: () => {
    if (count(test) < n) for (const p of parts) need(...p);
  },
  done: () => count(test) >= n,
});

/** And at one of the workbenches. */
const bench = (where, text, item, test, more, parts, n = 1, know = '') => ({
  ...craft(text, item, test, more, parts, n, know),
  table: false,
  inside: where,
  use: t => !!t && same(cell(t), SPOTS[where]),
  mark: SPOTS[where],
});

// what's on the campfire: { slots, t: how many seconds each has been there }
let onFire = null;
const cooking = item => !!onFire?.slots.some(s => s?.item === item);
const inHand = n =>
  !!n && !isLog(n) && !isPlank(n) && !isStick(n) && !['coal', 'charcoal', 'flint_and_steel'].includes(n);

/** Something goes on the fire. */
const putOn = (text, item, name, know = '') => ({
  text,
  keys: ['right'],
  know,
  mark: SPOTS.fire,
  start: () => burn(),
  fix: () => {
    if (!onFire?.slots.some(Boolean)) need(is(item), 1, item);
  },
  hold: is(item),
  name,
  use: t => isFire(t) && is(item)(held()),
  done: () => cooking(item) || cooking(ITEMS[item].info.cook),
});

/** And comes off it when it's done. spoilt: what they have instead if they took it off too early or too late. */
const takeOff = (text, item, spoilt, more, know) => ({
  text,
  keys: ['right'],
  more: () =>
    cooking(item)
      ? "It's done! Right-click the fire to take it off."
      : spoilt.some(cooking)
        ? `${more} Then right-click the fire, with no wood in your hand.`
        : 'That was too early or too late. Put another one on.',
  know,
  mark: SPOTS.fire,
  start: () => {
    // (nothing in the hand that burns)
    if (held() && !inHand(held())) {
      const i = G.inv.slice(0, 9).findIndex(s => !s || inHand(s.item));
      if (i >= 0) selectSlot(i);
    }
  },
  fix: () => {
    burn();
    if (!cooking(item) && !spoilt.some(cooking) && !count(is(item))) need(is(spoilt[0]), 1, spoilt[0]);
  },
  use: t => isFire(t) && (!held() || inHand(held())),
  done: () => count(is(item)) > 0,
});

const close = () => ({ text: 'Close it', keys: ['E'], done: () => G.state === 'playing' });

// A part: { id, title, icon, steps, from: where they come back to if they fall, ready: what there is by then }. A step:
// text, what to do; more, how; know, what's worth knowing about it, which they read once they've done it (then they
// press Tab to go on: nothing goes away by itself before it's been read); keys, what to press ('mouse', 'left',
// 'right' and 'wheel' draw the mouse); done(m): is it done, given what the player did since the step began; start: what happens
// as it begins; mark: where the arrow points; show: what on the screen it's about, or a function that says; inside: it's done in this screen
// ('pack', 'table', 'furnace', 'chest' or the name of a workbench in SPOTS), so when it's closed the keys are the ones
// that open it; recipe: what the grid shows them how to lay out. What they're allowed: learn, a way of moving that they
// have from now on; area, where they can go (AREAS in meadow.js), from now on; cells(), the blocks they can break,
// with: only holding this; put, where they can put what they hold; make, what they can make; fix: puts right what
// they've wasted; hold, what has to be in their hand, and name, what the card calls it; use(t), what they can
// right-click; spots(), the marked places that aren't blocks yet; prey, the animal they can hit; sky, the weather it
// brings; time, how late it gets; wane, how far down their needs go, little by little.
// m: { turned, walked, ran, jumped, flew, selected, pack, moved, break, place, pickup, craft, use, out }, where out
// is the names of the blocks they took out.
const PARTS = [
  {
    id: 'move',
    title: 'Moving',
    from: START,
    icon: 'wool_boots',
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
        know: 'Running makes you hungry, thirsty and tired much faster, and animals hear you from further away. Walk when you have the time.',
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
    icon: 'dirt',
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
        keys: ['wheel', '1', '–', '9'],
        more: 'Scroll the mouse wheel to move along the squares at the bottom, or press the number of a square.',
        show: '#hotbar',
        done: () => isDirt(held()),
      },
      {
        text: 'Put it in the marked spot',
        keys: ['right'],
        more: 'Look at the ground there.',
        know: 'Nearly everything you see can be dug up and put down somewhere else. That is how you build.',
        put: SPOTS.put,
        with: isDirt,
        mark: SPOTS.put,
        done: () => there(SPOTS.put, 'dirt'),
      },
    ],
  },
  {
    id: 'craft',
    title: 'Making things',
    from: [243, 52, 21],
    icon: 'crafting_table',
    steps: [
      {
        text: 'Get three logs from the tree',
        keys: ['left'],
        more: 'Hold the button down on the trunk, and pick up what falls out.',
        area: 'camp',
        cells: () => trunk(SPOTS.tree),
        mark: SPOTS.tree,
        fix: () => {
          if (!trunk(SPOTS.tree).length && late()) need(isLog, 3, 'log');
        },
        done: () => count(isLog) >= 3,
      },
      { text: 'Open your inventory', keys: ['E'], pack: true, done: m => m.pack },
      {
        text: 'Move the logs to another square',
        keys: ['left'],
        inside: 'pack',
        pack: true,
        more: 'Click them, then click the square.',
        done: m => m.moved,
      },
      {
        ...craft('Make planks', 'planks', isPlank, '', []),
        inside: 'pack',
        table: false,
        pack: true,
        mark: null,
        more: 'Click the logs to pick them up, and click the see-through log in the grid to put them down. Then hold Shift and click the planks.',
        know: 'Shift makes as many as it can, and puts them in your inventory. Without it, you get one at a time.',
        fix: () => {
          if (!count(isLog)) need(isPlank, 12, 'planks');
        },
        done: () => count(isPlank) >= 12,
      },
      close(),
      {
        text: 'Open the worktable',
        keys: ['right'],
        know: 'Your own grid is two squares by two. This one is three by three, for bigger things. You always start out with a table, and four planks in your own grid make another. The Recipes button shows you how everything is laid out.',
        table: true,
        mark: SPOTS.table,
        done: () => open('table'),
      },
      craft(
        'Make eight sticks',
        'stick',
        isStick,
        'The see-through planks show where they go. Click each of them to fill it in, then Shift-click the sticks. Do it twice.',
        [[isPlank, 4, 'planks']],
        8,
      ),
      craft(
        'Make a pickaxe',
        'wooden_pickaxe',
        isPick,
        'Fill in the squares, then Shift-click the pickaxe.',
        [
          [isPlank, 3, 'planks'],
          [isStick, 2, 'stick'],
        ],
        1,
        'The bar under a tool shows how much use is left in it. When it runs out, the tool breaks and you make another.',
      ),
      close(),
    ],
  },
  {
    id: 'mine',
    title: 'Mining and metal',
    from: [240, 52, 21],
    icon: 'stone_pickaxe',
    steps: [
      {
        text: 'Put on the backpack',
        keys: ['left'],
        inside: 'pack',
        pack: true,
        area: 'camp',
        more: 'Hold Shift and click it to wear it.',
        know: 'It gives you 27 more squares to carry things in. You can make one from a fibre pouch and eight wool, and a fibre pouch from eight plant fibres.',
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
        keys: ['wheel', '1', '–', '9'],
        show: '#hotbar',
        done: () => isPick(held()),
      },
      {
        text: 'Mine the marked stones',
        keys: ['left'],
        more: 'There are six: four in front, and two behind them. Hold the button down until each one breaks, and pick up the cobblestone.',
        know: 'You need a pickaxe for stone. With your bare hands it breaks slowly and gives you nothing.',
        area: 'rock',
        cells: () => [...SPOTS.rock, ...SPOTS.rock2].filter(c => getBlock(...c)),
        with: isPick,
        mark: () => [...SPOTS.rock, ...SPOTS.rock2].find(c => getBlock(...c)) || SPOTS.rock[0],
        done: () => ![...SPOTS.rock, ...SPOTS.rock2].some(c => getBlock(...c)),
      },
      {
        text: 'Mine the coal beside it',
        keys: ['left'],
        more: 'You need both pieces.',
        know: 'Coal shows as black specks in rock. You burn it in torches and furnaces, so take all you see.',
        cells: () => SPOTS.coal.filter(p => there(p, 'coal_ore')),
        with: isPick,
        mark: () => SPOTS.coal.find(p => there(p, 'coal_ore')) || SPOTS.coal[0],
        fix: () => {
          if (late() && !SPOTS.coal.some(p => there(p, 'coal_ore'))) need(is('coal'), 2, 'coal');
        },
        done: () => count(is('coal')) >= 2,
      },
      craft(
        'Make a stone pickaxe',
        'stone_pickaxe',
        is('stone_pickaxe'),
        "It's the same shape as the wooden one, with stone along the top.",
        [
          [is('cobblestone'), 3, 'cobblestone'],
          [isStick, 2, 'stick'],
        ],
      ),
      craft(
        'Make a stone axe',
        'stone_axe',
        is('stone_axe'),
        'Fill in the squares, then Shift-click the axe.',
        [
          [is('cobblestone'), 3, 'cobblestone'],
          [isStick, 2, 'stick'],
        ],
        1,
        'Stone tools last twice as long as wooden ones and work twice as fast. An axe cuts wood quickly, and it hits harder than anything else you can hold.',
      ),
      close(),
      {
        text: 'Mine the iron',
        keys: ['left'],
        know: 'A wooden pickaxe gets nothing out of iron. A stone one does.',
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
        // what to click next
        show: () => {
          const b = boxes.get(SPOTS.furnace.join());
          const made = b?.slots.findIndex(x => x?.item === 'iron_ingot') ?? -1;
          if (made >= 0) return square('box', made);
          if (b?.on) return '';
          if (count(is('iron_ingot'))) return has(b, 'coal') ? square('box', FUEL) : '';
          for (const it of ['raw_iron', 'coal'])
            if (!has(b, it))
              return square(
                'inv',
                G.inv.findIndex(x => x?.item === it),
              );
          return '.boxDial button';
        },
        more: () => {
          const b = boxes.get(SPOTS.furnace.join());
          if (has(b, 'iron_ingot')) return 'Hold Shift and click the ingot to take it.';
          if (count(is('iron_ingot'))) return "Take back the coal that's left too. You'll need it.";
          if (b?.on) return 'It takes ten seconds. The arrow shows how far it is.';
          if (has(b, 'raw_iron') && has(b, 'coal')) return 'Turn the dial to start it.';
          return 'Hold Shift and click the iron, then the coal. The iron goes at the top and the coal at the bottom.';
        },
        know: 'One piece of coal melts one piece of ore, or eight at once, so wait until you have eight. You can walk away while it works. Eight cobblestone make a furnace.',
        fix: () => {
          const b = boxes.get(SPOTS.furnace.join());
          if (b?.on || has(b, 'iron_ingot') || count(is('iron_ingot'))) return;
          if (!has(b, 'raw_iron')) need(is('raw_iron'), 1, 'raw_iron');
          if (!has(b, 'coal')) need(is('coal'), 1, 'coal');
        },
        done: () => count(is('iron_ingot')) > 0 && !has(boxes.get(SPOTS.furnace.join()), 'coal'),
      },
      close(),
      bench(
        'anvil',
        'Hammer the iron into rods',
        'iron_rod',
        is('iron_rod'),
        'Click the see-through ingot to fill it in, then Shift-click the rods. It takes a moment.',
        [[is('iron_ingot'), 1, 'iron_ingot']],
        1,
        'Metal is worked at an anvil, which takes seven iron ingots to make. An ingot can be a plate or two rods: when there is a choice, the arrows under it change what you get.',
      ),
      bench(
        'anvil',
        'Hammer a rod into nails',
        'iron_nails',
        is('iron_nails'),
        'Fill in the rod, then Shift-click the nails.',
        [[is('iron_rod'), 1, 'iron_rod']],
        2,
        "You'll need the nails for a door, before it gets dark.",
      ),
      close(),
    ],
  },
  {
    id: 'water',
    title: 'Water and fire',
    from: [243, 52, 21],
    icon: 'campfire',
    steps: [
      {
        text: 'See how you are',
        more: 'At the top left are your health, food, water, energy and body heat. They go down as you work. Act before one turns red: at zero, food and water start to cost you health.',
        know: "You're getting thirsty and hungry. Water always runs out first, so see to that before anything else.",
        area: 'home',
        show: '#vitals',
        wane: { thirst: 8, hunger: 10 },
        done: () => player.thirst <= 8.2,
      },
      {
        text: 'Get six more logs',
        keys: ['left'],
        more: 'Both marked trees will do. Your axe is the fastest.',
        know: 'You need wood for a fire and a flask, and later for a hoe, a wall and a door.',
        cells: wood,
        mark: () => wood()[0] || SPOTS.tree2,
        fix: () => {
          if (!wood().length && late()) need(isLog, 6, 'log');
        },
        done: () => count(isLog) >= 6,
      },
      craft(
        'Make more sticks',
        'stick',
        isStick,
        'Fill in the two planks, then Shift-click the sticks.',
        [[isPlank, 2, 'planks']],
        5,
      ),
      craft('Make a campfire', 'campfire', is('campfire'), 'A log with three sticks round it.', [
        [isStick, 3, 'stick'],
        [isLog, 1, 'log'],
      ]),
      {
        ...craft('Make the other logs into planks', 'planks', isPlank, '', []),
        more: 'Different kinds of wood go in one kind at a time.',
        fix: () => {
          if (!count(isLog)) need(isPlank, 4, 'planks');
        },
        done: () => !count(isLog) && count(isPlank) >= 4,
      },
      craft(
        'Make torches',
        'torch',
        is('torch'),
        'Coal above a stick.',
        [
          [is('coal'), 1, 'coal'],
          [isStick, 1, 'stick'],
        ],
        1,
        'One piece of coal makes four. Always take some with you underground.',
      ),
      craft('Make a flask', 'flask_empty', isFlask, 'Three planks, in the shape of a V.', [[isPlank, 3, 'planks']]),
      close(),
      {
        text: 'Put the campfire in the marked spot',
        keys: ['right'],
        more: 'Look at the ground there.',
        know: "It has three minutes of wood on it, but it isn't burning yet.",
        spots: () => [SPOTS.fire],
        mark: SPOTS.fire,
        fix: () => {
          if (!isFire({ id: getBlock(...SPOTS.fire) })) need(is('campfire'), 1, 'campfire');
        },
        hold: is('campfire'),
        name: 'the campfire',
        use: t => goesIn(t, [SPOTS.fire]) && is('campfire')(held()),
        done: () => isFire({ id: getBlock(...SPOTS.fire) }),
      },
      {
        text: 'Put some wood on it',
        keys: ['right'],
        know: 'A log burns for two minutes and coal for three. Planks and sticks burn too.',
        mark: SPOTS.fire,
        fix: () => need(n => next().hold(n), 1, 'planks'),
        hold: n => isLog(n) || isPlank(n) || isStick(n),
        name: 'some planks',
        use: t => isFire(t) && next().hold(held()),
        done: m => m.wood,
      },
      {
        text: 'Light it with a torch',
        keys: ['right'],
        more: 'Right-click the fire.',
        know: 'A fire keeps you warm, cooks your food, and keeps wild animals away. When the wood runs out, add more and light it again. You keep the torch.',
        mark: SPOTS.fire,
        fix: () => need(is('torch'), 1, 'torch'),
        hold: is('torch'),
        name: 'a torch',
        use: t => isFire(t) && is('torch')(held()),
        done: () => there(SPOTS.fire, 'campfire'),
      },
      {
        text: 'Fill your flask at the pond',
        keys: ['right'],
        more: 'Look at the water.',
        know: "Don't drink it yet. Water from a river or a pond makes you sick one time in three, and sea water only makes you thirstier.",
        mark: SPOTS.pond,
        fix: () => {
          if (!count(isFlask)) need(is('flask_empty'), 1, 'flask_empty');
        },
        hold: is('flask_empty'),
        name: 'the flask',
        use: () => is('flask_empty')(held()),
        done: () => count(is('flask_dirty')) > 0,
      },
      putOn('Put the flask on the fire', 'flask_dirty', 'the flask'),
      takeOff(
        'Take it off when it boils',
        'flask_clean',
        ['flask_dirty', 'flask_empty'],
        'It takes six seconds.',
        "Boiled water is always safe. Don't forget about it, though: after half a minute on the fire it has all boiled away.",
      ),
      {
        text: 'Drink it',
        keys: ['right'],
        more: 'Look away from the fire first.',
        hold: is('flask_clean'),
        name: 'the flask',
        use: t => !isFire(t) && is('flask_clean')(held()),
        fix: () => {
          if (!m.drank && !count(is('flask_clean')) && !count(is('flask_empty')))
            need(is('flask_clean'), 1, 'flask_clean');
        },
        done: () => !count(is('flask_clean')),
      },
    ],
  },
  {
    id: 'food',
    title: 'Food',
    from: [243, 52, 21],
    icon: 'cooked_meat',
    steps: [
      {
        text: 'Pick some berries',
        keys: ['right'],
        know: "They're the quickest food there is, and the bush grows more in about five minutes. Never eat the red mushroom with white spots.",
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
        more: "Berries won't fill you, but meat does. Hit it until it drops. It runs, so keep up.",
        start: () => beast('chicken', SPOTS.hen, 5),
        mark: () => whereIs('chicken') || SPOTS.hen,
        hold: n => ITEMS[n]?.tool?.type === 'axe',
        name: 'your axe',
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
      putOn('Put it on the fire', 'raw_meat', 'the meat', 'Raw meat makes you sick half the time.'),
      takeOff(
        "Take it off when it's done",
        'cooked_meat',
        ['raw_meat', 'burnt_food'],
        'Meat takes eight seconds.',
        'Three things fit on a fire at once. Food that stays on for half a minute after it is done burns.',
      ),
      {
        text: 'Eat it',
        keys: ['right'],
        more: 'Look away from the fire first.',
        know: 'While your food and water are both high, your health comes back by itself. Food you carry goes bad in time: the bar under it shows how fresh it is.',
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
    icon: 'potato',
    steps: [
      craft('Make a hoe', 'wooden_hoe', isHoe, 'Fill in the squares, then Shift-click the hoe.', [
        [isPlank, 2, 'planks'],
        [isStick, 2, 'stick'],
      ]),
      close(),
      {
        text: 'Dig up the wild potatoes',
        keys: ['left'],
        know: 'Many crops grow wild. One plant is enough to start a field.',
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
        know: 'Crops grow three times as fast with water within four blocks. That is why this field is beside the pond.',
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
        know: 'It will be ready tomorrow. Seeds go in the same way: you find those by breaking tall grass. Grow something else in the same soil now and then, or it gets tired and gives you half as much.',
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
    icon: 'wool',
    ready: () => {
      for (const p of SPOTS.grass) if (!getBlock(...p)) setBlock(...p, B.tall_grass);
      beast('sheep', SPOTS.sheep, 4);
      beast('sheep', [SPOTS.sheep[0] + 1, SPOTS.sheep[1], SPOTS.sheep[2] - 2], 4);
    },
    steps: [
      {
        text: 'Cut the tall grass',
        keys: ['left'],
        know: 'About one in three has plant fibre in it, and some have seeds. You need seven fibres for the next jobs, so the rest have been added.',
        area: 'home',
        cells: () => SPOTS.grass.filter(p => there(p, 'tall_grass')),
        mark: () => SPOTS.grass.find(p => there(p, 'tall_grass')) || SPOTS.grass[1],
        // (what there wasn't in it)
        fix: () => {
          if (!SPOTS.grass.some(p => there(p, 'tall_grass'))) need(is('plant_fiber'), 7, 'plant_fiber');
        },
        done: () => count(is('plant_fiber')) >= 7 && !SPOTS.grass.some(p => there(p, 'tall_grass')),
      },
      {
        text: 'Feed a sheep',
        keys: ['right'],
        more: 'Walk up to it slowly.',
        fix: () => {
          if (!fed()) need(is('plant_fiber'), 1, 'plant_fiber');
        },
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
        know: 'Two animals of a kind that you feed have a young one. Every kind has its own favourite food. Fence in a few and you never run out of wool, milk, eggs or meat. A stray dog or a wild horse that you feed three times is yours.',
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
    id: 'fish',
    title: 'Fishing',
    from: [244, 50, 31],
    icon: 'fishing_rod',
    steps: [
      craft('Make more sticks', 'stick', isStick, 'You need three for a rod.', [[isPlank, 2, 'planks']], 3),
      craft('Make a fishing rod', 'fishing_rod', is('fishing_rod'), 'Fill in the squares, then Shift-click the rod.', [
        [isStick, 3, 'stick'],
        [is('plant_fiber'), 2, 'plant_fiber'],
      ]),
      close(),
      {
        text: 'Cast it into the pond',
        keys: ['right'],
        more: 'Stand back a little, and look at the water.',
        area: 'home',
        mark: SPOTS.pond,
        hold: is('fishing_rod'),
        name: 'the fishing rod',
        done: () => fishing.active && fishing.inWater,
      },
      {
        text: 'Wait for a bite, then reel it in',
        keys: ['right'],
        more: () =>
          fishing.biteWindow > 0
            ? 'Now! Right-click!'
            : fishing.active
              ? 'Watch the float. When it goes under, right-click at once.'
              : 'It got away. Cast again.',
        know: 'Rivers, lakes and the sea never run out of fish. Cook them before you eat them. Now and then a really big one bites, and a friend with a landing net can help you land it.',
        mark: SPOTS.pond,
        hold: is('fishing_rod'),
        name: 'the fishing rod',
        fix: () => {
          // (a bite sooner than most, and longer to notice it)
          if (fishing.inWater && fishing.biteT > 5) fishing.biteT = 5;
          if (fishing.biteWindow > 1.1 && !m.bit) {
            m.bit = true;
            fishing.biteWindow = 3.5;
          } else if (fishing.biteWindow <= 0) m.bit = false;
        },
        done: m => m.fish,
      },
    ],
  },
  {
    id: 'storm',
    title: 'Before dark',
    from: [243, 52, 21],
    icon: 'oak_door',
    steps: [
      {
        text: 'Look at the sky',
        more: "The wind is up and it's getting late.",
        know: 'A storm is coming. Rain chills you, and wolves and bears come out in the dark. You need a light, walls, a roof and a door.',
        area: 'home',
        sky: ['windy', 0.7],
        time: 0.4,
        done: m => m.turned > 1.5 || performance.now() - m.since > 6000,
      },
      bench(
        'bench',
        'Make a door',
        'oak_door',
        isDoor,
        'Fill in the squares with planks and nails, then Shift-click the door.',
        [
          [isPlank, 6, 'planks'],
          [is('iron_nails'), 2, 'iron_nails'],
        ],
        1,
        "This is a carpenter's bench, for furniture, doors, chests and fences. Four planks and four sticks make one.",
      ),
      close(),
      {
        text: 'Fill the gaps in the hut',
        keys: ['right'],
        more: 'Put planks in the marked spots.',
        know: "If you have no hut and it's getting dark, dig into a hillside: that's three walls and a roof for nothing.",
        sky: ['cloudy', 0.8],
        time: 0.46,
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
        time: 0.49,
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
    ],
  },
  {
    id: 'night',
    title: 'The night',
    from: [248, 52, 24],
    icon: 'torch',
    steps: [
      {
        text: 'Something has frightened the sheep. Go and look',
        keys: ['W', 'A', 'S', 'D'],
        more: 'They are down by the pond.',
        time: 0.53,
        area: 'home',
        mark: SPOTS.look,
        done: () => away(SPOTS.look) < 2.2,
      },
      {
        text: 'A wolf! Fight it off',
        keys: ['left'],
        more: 'Hit it with your axe when it comes close.',
        know: 'It stayed away from the light of your fire, and came for you in the dark. An axe does the most damage, and a wolf that is badly hurt runs away. You can outrun them too, but not if you are hungry or tired.',
        start: () => {
          settings.predators = true;
          const [x, z] = SPOTS.wolf;
          beast('wolf', [x, topAt(x, z) + 1, z], 30);
        },
        mark: () => whereIs('wolf') || SPOTS.look,
        hold: n => ITEMS[n]?.tool?.type === 'axe',
        name: 'your axe',
        prey: 'wolf',
        fix: () => {
          for (const h of herd)
            if (h.kind === 'wolf') {
              h.a.hunger = 0; // (it's after them, not the sheep)
              h.a.provoked = 5;
            }
        },
        done: () => !herd.some(h => h.kind === 'wolf' && h.a.hp > 3),
      },
      {
        ...craft('Make a bandage', 'bandage', is('bandage'), "You're bleeding. Three plant fibres make a bandage.", [
          [is('plant_fiber'), 3, 'plant_fiber'],
        ]),
        start: () => {
          // (if they were quicker than it was)
          if (player.bleed > 0) return;
          player.bleed = 40;
          player.health = Math.min(player.health, 16);
          toast('It bit you: you are bleeding');
        },
      },
      close(),
      {
        text: 'Use the bandage',
        keys: ['right'],
        know: 'Bleeding takes half your health in 40 seconds, so make two bandages before you need them. If a friend goes down, you have a minute to right-click them with one.',
        hold: is('bandage'),
        name: 'the bandage',
        use: t => !(t && (BLOCKS[t.id].station || t.id === B.crafting_table)) && is('bandage')(held()),
        done: () => !count(is('bandage')),
      },
      {
        text: 'Open the door',
        keys: ['right'],
        time: 0.56,
        mark: SPOTS.door[0],
        use: atDoor,
        done: () => doorIs(true),
      },
      {
        text: 'Go in and put a torch in the corner',
        keys: ['right'],
        know: 'Animals that hunt stay away from light. A torch in your hand keeps them off too.',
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
        time: 0.6,
        area: 'hut',
        mark: SPOTS.door[0],
        use: atDoor,
        done: () => doorIs(false),
      },
      {
        text: 'Watch from the window',
        more: 'The storm is here.',
        know: "Wolves hunt out there until morning, and you'd be freezing in minutes. If you're ever caught in a storm, get under any roof and light a fire.",
        sky: ['storm', 0.9],
        time: 0.7,
        mark: SPOTS.window,
        start: () => {
          for (const [x, z] of SPOTS.pack) beast('wolf', [x, topAt(x, z) + 1, z], 0.6);
        },
        fix: () => {
          // up and down in front of it, just out of the light
          const pack = herd.filter(h => h.kind === 'wolf');
          pack.forEach((h, i) => {
            h.a.hunger = 0;
            h.home[1] = SPOTS.window[2] + 0.5 + 3 * Math.sin(performance.now() / 1800 + i * 2);
          });
        },
        done: m => G.dayTime > 0.68 && performance.now() - m.since > 7000,
      },
      {
        text: 'Sleep until morning',
        keys: ['right'],
        more: 'Use the bedroll.',
        know: 'Sleep fills your energy and skips the rest of the night, but you wake up hungry and thirsty. If you ever die, you come back where you last slept, with all your things. Three wool make a bedroll.',
        mark: SPOTS.bed,
        start: () => {
          // (they've gone off to hunt: nobody can sleep with one at the door)
          for (const h of herd) if (h.kind === 'wolf') removeAnimal(h.a);
          settings.predators = false;
          G.dayTime = 0.72;
        },
        use: t => !!t && t.id === B.bedroll,
        done: () => G.dayTime < 0.3,
      },
    ],
  },
  {
    id: 'day',
    title: 'A new day',
    from: [252, 52, 24],
    icon: 'oak_chest',
    steps: [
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
        know: "They're ripe when they look like that. You always get more than you planted, so eat some and plant the rest.",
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
      putOn('Bake a potato on the fire', 'potato', 'the potatoes'),
      takeOff("Take it off when it's done", 'baked_potato', ['potato', 'burnt_food'], 'It takes eight seconds.', ''),
      {
        text: 'Have some breakfast',
        keys: ['right'],
        more: 'Look away from the fire first.',
        start: m => {
          player.hunger = Math.min(player.hunger, 15);
          m.had = count(is('baked_potato'));
        },
        hold: is('baked_potato'),
        name: 'the baked potato',
        use: t => !isFire(t) && is('baked_potato')(held()),
        done: m => count(is('baked_potato')) < m.had,
      },
      {
        text: 'Get two more logs',
        keys: ['left'],
        more: 'They are for a chest.',
        cells: () => trunk(SPOTS.tree, 6),
        mark: () => trunk(SPOTS.tree, 6)[0] || SPOTS.tree,
        fix: () => {
          if (!trunk(SPOTS.tree, 6).length && late()) need(isLog, 2, 'log');
        },
        done: () => count(isLog) >= 2,
      },
      {
        text: 'Plant a sapling where you cut a tree',
        keys: ['right'],
        know: 'It grows into a tree again in an hour or two. Saplings fall from the leaves of trees that you cut. Plant one for each tree, and you always have wood near home.',
        spots: () => [SPOTS.tree2],
        mark: SPOTS.tree2,
        fix: () => {
          if (!there(SPOTS.tree2, 'sapling')) need(is('sapling'), 1, 'sapling');
        },
        hold: is('sapling'),
        name: 'the sapling',
        use: t => goesIn(t, [SPOTS.tree2]) && is('sapling')(held()),
        done: () => there(SPOTS.tree2, 'sapling'),
      },
      {
        ...craft('Make planks from the logs', 'planks', isPlank, 'You need eight.', []),
        fix: () => {
          if (!count(isLog)) need(isPlank, 8, 'planks');
        },
        done: () => count(isPlank) >= 8 && !count(isLog),
      },
      close(),
      bench('bench', 'Make a chest', 'oak_chest', isChest, 'Eight planks, round an empty square.', [
        [isPlank, 8, 'planks'],
      ]),
      close(),
      {
        text: 'Put it in the marked spot',
        keys: ['right'],
        more: "It's inside your hut.",
        spots: () => [SPOTS.chest],
        mark: () => (indoors(player.pos) || !doorIs(false) ? SPOTS.chest : SPOTS.door[0]),
        fix: () => {
          if (!isChest(nameAt(SPOTS.chest))) need(isChest, 1, 'oak_chest');
        },
        hold: isChest,
        name: 'the chest',
        use: t => atDoor(t) || (goesIn(t, [SPOTS.chest]) && isChest(held())),
        done: () => isChest(nameAt(SPOTS.chest)),
      },
      {
        text: 'Put something in it',
        keys: ['left'],
        inside: 'chest',
        more: 'Hold Shift and click something in your inventory.',
        know: "Food lasts twice as long in a chest as it does in your inventory, and longer still in an ice box. Leave what you don't need at home, and take only what you do.",
        use: t => !!t && same(cell(t), SPOTS.chest),
        mark: SPOTS.chest,
        done: () => !!boxes.get(SPOTS.chest.join())?.slots.some(Boolean),
      },
      close(),
      {
        text: 'Find out where you are',
        more: 'Turn around, and watch the compass below.',
        know: "The letters are the way you're facing. The numbers are where you're standing: write them down at home, and you can always walk back to them. A field map draws the country you walk through, and you can mark places on it.",
        start: m => {
          m.seen = 0;
        },
        fix: () => need(is('compass'), 1, 'compass'),
        hold: is('compass'),
        name: 'the compass',
        done: m => {
          // (only what they turn with it in their hand counts)
          if (!is('compass')(held())) m.seen = m.turned;
          return m.turned - m.seen > 1.5;
        },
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
      (name === 'table'
        ? G.craftSize === 3 && !G.station
        : name === 'furnace' || name === 'chest'
          ? !!G.box && G.boxName.endsWith(name)
          : !!G.station);
let laid = ''; // which step's recipe the open grid shows
let tabbed = false; // they've pressed Tab to go on
/** Whether they've something to read before the card goes on. */
const reading = () => !!next().know || gifts.length > 0;
const fresh = () => ({ since: performance.now(), turned: 0, walked: 0, ran: 0, out: [] });

function step(i, k) {
  if (k >= PARTS[i].steps.length) {
    i++;
    k = 0;
  }
  if (i >= PARTS.length) return finish();
  const part = PARTS[i];
  gifts = [];
  laid = '';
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
  late0 = s.time ?? late0;
  s.start?.(m);
  goal = s.mark || null;
  outline();
}

const stand = ([x, y, z]) => (x % 1 ? [x, y, z] : [x + 0.5, y, z + 0.5]);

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
  onFire = null;
  been = true;
  await stepOut(CAMP, START);
  if (G.away) {
    send({ t: 'guide?' });
    step(0, 0);
    draw();
  }
};

const page = document.createElement('div');
page.className = 'hidden';
page.id = 'lessonEnd';
document.body.append(page);

function picture(item) {
  const im = document.createElement('img');
  im.src = icon(item);
  im.alt = '';
  return im;
}

function finish() {
  at = -1;
  goal = null;
  late0 = null;
  gifts = [];
  outline();
  draw();
  // from now on it's a world like any other
  Object.assign(settings, { predators: true, daylight: true });
  G.dayTime = Math.max(0.08, Math.min(G.dayTime, 0.2));
  setWeather('clear');
  G.state = 'dialog';
  if (document.pointerLockElement) document.exitPointerLock();
  const leave = elt('button', 'primary', 'Leave the tutorial');
  const stay = elt('button', '', 'Stay and explore');
  leave.onclick = () => {
    page.classList.add('hidden');
    if (G.away) quitToTitle();
  };
  stay.onclick = () => {
    page.classList.add('hidden');
    G.state = 'playing';
    lockPointer();
  };
  const buttons = elt('div', 'endButtons');
  buttons.append(leave, stay);
  const book = giveGuide();
  const row = elt('div', 'endGift');
  if (book) {
    const words = elt('div', '');
    words.append(
      elt('b', '', 'A Survival Guide has been added to your inventory'),
      elt(
        'span',
        '',
        'Click with it in your hand to read it. It has every recipe, and how to do everything else out here.',
      ),
    );
    row.append(picture(book), words);
  }
  const box = elt('div', 'endCard');
  box.append(
    elt('h2', '', 'You made it through the night'),
    elt('p', 'endLead', 'You can find water, cook, build, farm, fight and sleep safely.'),
    ...(book ? [row] : []),
    buttons,
  );
  page.replaceChildren(box);
  page.classList.remove('hidden');
  leave.focus({ preventScroll: true });
  page.scrollTop = 0;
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
  // (there's nobody to talk to)
  if (!G.away) return true;
  if (!on()) return !['chat', 'console'].includes(what);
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

// whatever they fish up in here, there's a fish on the line too
when('fishCaught', e => {
  if (!on()) return;
  m.fish = true;
  if (e.item !== 'raw_fish') need(is('raw_fish'), 1, 'raw_fish');
});

/** Nobody dies in the tutorial: nothing hurts them further than this, or lets them run dry. */
const LEAST = { health: 4, hunger: 3, thirst: 3, energy: 6 };
hooks.spares = k => (G.away && on() ? Math.max(0, Math.min(k, player.health - LEAST.health)) : k);

function spare() {
  for (const [k, v] of Object.entries(LEAST)) if (player[k] < v) player[k] = v;
  player.bodyTemp = Math.max(34.3, Math.min(39.3, player.bodyTemp));
}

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
  lit => `<svg class="lessonMouse" viewBox="0 0 13 17" shape-rendering="crispEdges" aria-label="${{ mouse: 'Move the mouse', left: 'Left mouse button', right: 'Right mouse button', wheel: 'Mouse wheel' }[lit]}">
<path fill="#0c0b10" d="M3 0h7v1h2v2h1v11h-1v2h-2v1H3v-1H1v-2H0V3h1V1h2z"/><path fill="#d9d3c2" d="M3 1h7v1h1v1h1v11h-1v1h-1v1H3v-1H2v-1H1V3h1V2h1z"/><path fill="#0c0b10" d="M1 7h11v1H1zM6 1h1v6H6z"/>
<path class="${lit === 'left' ? 'lit' : ''}" fill="#d9d3c2" d="M3 1h3v6H1V3h1V2h1z"/><path class="${lit === 'right' ? 'lit' : ''}" fill="#d9d3c2" d="M7 1h3v1h1v1h1v4H7z"/>${lit === 'wheel' ? '<path fill="#0c0b10" d="M4 1h5v6H4z"/><path class="lit" fill="#d9d3c2" d="M5 2h3v4H5z"/>' : ''}</svg>`;

const CODES = {
  W: ['KeyW'],
  A: ['KeyA'],
  S: ['KeyS'],
  D: ['KeyD'],
  E: ['KeyE'],
  F: ['KeyF'],
  T: ['KeyT'],
  Shift: ['ShiftLeft', 'ShiftRight'],
  Space: ['Space'],
  Esc: ['Escape'],
  Tab: ['Tab'],
  F3: ['F3'],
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
    if (['mouse', 'left', 'right', 'wheel'].includes(k)) row.insertAdjacentHTML('beforeend', MOUSE(k));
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
  if (k > 1) return `${k} ${mass || /[^s]s$/.test(name) ? name : name.replace(/o$/, 'oe').replace(/ch$/, 'che') + 's'}`;
  if (/[^s]s$/.test(name) || (mass && !/^flask/.test(name))) return `some ${name}`;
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
  const one = all.size === 1 && [...all.values()][0] === 1 && !/[^s]s$/.test(names[0]);
  const last = names.pop();
  const list = names.length ? `${names.join(', ')} and ${last}` : last;
  row.append(
    elt('span', '', `${list[0].toUpperCase()}${list.slice(1)} ${one ? 'has' : 'have'} been added to your inventory.`),
  );
  return row;
}

const say = t => (typeof t === 'function' ? t() : t) || '';
const empty = s => !!s.hold && G.state === 'playing' && !s.hold(held());
const keysOf = s =>
  s.inside && !open(s.inside) ? REOPEN[s.inside] || ['right'] : empty(s) ? ['wheel', '1', '–', '9'] : s.keys;
const moreOf = s =>
  empty(s) ? `First hold ${s.name}: scroll the mouse wheel to it, or press the number of its square.` : say(s.more);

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
  const show = how && !good ? say(now?.show) : '';
  for (const el of document.querySelectorAll('.taught')) if (!show || !el.matches(show)) el.classList.remove('taught');
  card.classList.toggle('hidden', !how);
  if (!how) {
    shown = '';
    return;
  }
  if (show) document.querySelector(show)?.classList.add('taught');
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
  const read = good && reading();
  const row = elt('div', 'lessonRow next');
  row.append(
    ...(good ? [elt('i', 'lessonBox')] : []),
    elt(
      'span',
      'lessonText',
      how === 'full' ? now.text : good ? 'Done!' : ended([now.text, say(now.more)].filter(Boolean).join('. ')),
    ),
    ...(good ? (read ? [keyRow(['Tab'])] : []) : [keyRow(keysOf(now))]),
  );
  const gift = gifts.length ? [giftRow()] : [];
  if (how === 'line') {
    card.replaceChildren(row, ...gift, ...(read && now.know ? [elt('p', '', now.know)] : []));
    return;
  }
  const head = elt('h3', '', PARTS[at].title);
  const pips = elt('span', 'lessonPips');
  PARTS.forEach((p, i) => {
    pips.append(elt('i', i < at ? 'did' : i === at ? 'now' : ''));
  });
  head.append(pips);
  const foot = elt('div', 'lessonFoot');
  if (read) foot.append(elt('kbd', '', 'Tab'), elt('span', '', 'Go on'));
  foot.append(elt('kbd', '', 'Esc'), elt('span', '', 'Leave'));
  const words = good ? now.know : moreOf(now);
  card.replaceChildren(head, row, ...gift, ...(words ? [elt('p', '', ended(words))] : []), foot);
}

// ----- with a window open, the card stands on top of it, as wide as it is -----
const GAP = 16;
let stood = 0; // where the window's top has been moved to: it doesn't jump back up while it's open

function stack() {
  const win = $('invCard');
  if (!card.classList.contains('line') || G.state !== 'inventory') {
    if (!stood) return;
    stood = 0;
    win.style.translate = win.style.zoom = card.style.width = card.style.top = '';
    return;
  }
  card.style.width = `${win.getBoundingClientRect().width}px`;
  const above = card.offsetHeight + 2 * GAP;
  // (a small screen: the window makes room)
  const zoom = Math.min(1, (innerHeight - above - GAP) / win.offsetHeight);
  const middle = (innerHeight - win.offsetHeight * zoom) / 2;
  stood = Math.min(Math.max(stood, above, middle), innerHeight - GAP - win.offsetHeight * zoom);
  stood = Math.max(stood, above);
  win.style.zoom = zoom < 1 ? zoom : '';
  win.style.translate = `0 ${Math.round((stood - middle) / zoom)}px`;
  card.style.top = `${stood - GAP - card.offsetHeight}px`;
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
  stack();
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
  const s = next();
  if (s.hold && G.state === 'playing') handy(s.hold);
  if (s.recipe && !good && open(s.inside) && laid !== `${at} ${n}`) {
    laid = `${at} ${n}`;
    const all = RECIPES.filter(r => r.out[0] === s.recipe || (s.recipe === 'planks' && isPlank(r.out[0])));
    hooks.showRecipe(
      all.find(
        r =>
          (r.station || null) === (G.station || null) &&
          (r.pattern || [r.shapeless]).flat().every(x => !x || count(k => fits(x, k)) > 0),
      ) || all.find(r => (r.station || null) === (G.station || null)),
    );
  } else if (G.state !== 'inventory') laid = '';
  for (const [k, to] of Object.entries(s.wane || {})) if (player[k] > to) player[k] = Math.max(to, player[k] - 0.18);
  if (good) {
    if (reading() ? tabbed : t - good > 900) step(at, n + 1);
  } else if (s.done(m)) {
    tabbed = false;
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

// its campfire: the server minds the fires of every other world, and what's cooking on them (fires.py)
const COOK = 8;
const BOIL = 6;
const KEEP = 30;

function tellFire(at) {
  boxMessage({ t: 'shown', at, has: onFire.slots.map(s => (s ? [s.item, 1] : 0)) });
}

hooks.campfire = ({ op, at: [x, y, z], item }) => {
  if (op === 'out' && on()) return;
  if (onFire?.at.join() !== [x, y, z].join()) onFire = { at: [x, y, z], slots: [null, null, null], t: [0, 0, 0] };
  const f = onFire;
  if (op === 'cook') {
    const i = f.slots.findIndex(s => !s);
    if (i < 0) return toast("There's no more room on the fire");
    f.slots[i] = { item };
    f.t[i] = 0;
  } else if (op === 'take') {
    const all = [0, 1, 2].filter(i => f.slots[i]);
    const i = all.sort(
      (a, b) => !!ITEMS[f.slots[a].item].info?.cook - !!ITEMS[f.slots[b].item].info?.cook || f.t[b] - f.t[a],
    )[0];
    if (i === undefined) return;
    item = f.slots[i].item;
    f.slots[i] = null;
  } else if (op === 'add') m && (m.wood = true);
  else setBlock(x, y, z, op === 'light' ? B.campfire : B.campfire_out);
  if (op === 'cook' || op === 'take') tellFire(f.at);
  hooks.fire({ op, item, ok: true });
};

function heat(dt) {
  const f = onFire;
  if (!f || getBlock(...f.at) !== B.campfire) return;
  f.slots.forEach((s, i) => {
    if (!s) return;
    const food = ITEMS[s.item].info;
    const wet = food?.empty;
    // (while there's something to read, nothing burns)
    if (!food?.cook && on() && good) return;
    f.t[i] += dt;
    let to = null;
    if (food?.cook && f.t[i] >= (wet ? BOIL : COOK)) to = food.cook;
    else if (food && !food.cook && s.item !== 'burnt_food' && f.t[i] >= KEEP) to = wet || 'burnt_food';
    if (!to) return;
    toast(
      food.cook
        ? wet
          ? 'The water has boiled. Take it off the fire'
          : `${ITEMS[to].display}: done. Take it off the fire`
        : wet
          ? 'The water has all boiled away'
          : `${ITEMS[s.item].display}: burnt`,
    );
    hooks.hear('hiss', { x: f.at[0] + 0.5, y: f.at[1] + 0.5, z: f.at[2] + 0.5 });
    f.slots[i] = { item: to };
    f.t[i] = 0;
    tellFire(f.at);
  });
}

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
  heat(dt);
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
    if (e.code === 'Tab' && on() && ['playing', 'inventory'].includes(G.state)) {
      e.preventDefault();
      if (good && !e.repeat) tabbed = true;
    }
    if (e.code === 'Space' && on() && G.state === 'playing') m.jumped = true;
  },
  true,
);
