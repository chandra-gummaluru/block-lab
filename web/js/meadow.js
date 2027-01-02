// The tutorial's world: a meadow in the hills, with old trees and a dry gully that shows the rock under it. It's a
// piece of the ordinary country that the title screen looks out over, which the server makes for anybody (seed 2024,
// 'preview' in server.py), so it's as natural as any world and goes on in every direction. All that's put there is a
// little camp, a pond, a lake, a few things to pick, and a hut that isn't finished. What a player does in it stays in their browser and is gone when they leave. What there is to do at
// each place is in tutorial.js, and tests/test_tutorial.py checks that the ground there is still as it's described
// here.
export const START = [250.5, 51, 55.5];

export const SPOTS = {
  walk: [250, 50, 48],
  step: [253, 51, 44],
  run: [
    [244, 50, 41],
    [244, 50, 25],
  ],
  dirt: [245, 51, 20],
  put: [244, 52, 20],
  tree: [235, 53, 25],
  tree2: [245, 50, 28],
  table: [239, 52, 22],
  rock: [
    [239, 50, 13],
    [239, 49, 13],
    [240, 49, 13],
  ],
  rock2: [
    [239, 50, 12],
    [239, 49, 12],
    [239, 51, 13],
  ],
  coal: [
    [238, 50, 13],
    [238, 51, 13],
  ],
  iron: [240, 50, 13],
  furnace: [238, 52, 22],
  bench: [237, 53, 22],
  anvil: [236, 53, 22],
  fire: [241, 52, 22],
  pond: [247, 49, 30],
  bush: [241, 51, 26],
  grass: [
    [245, 50, 33],
    [246, 50, 33],
    [247, 50, 33],
  ],
  plot: [245, 49, 30],
  wild: [243, 51, 30],
  hen: [242, 51, 31],
  sheep: [251, 51, 31],
  // the hut: what's missing from its wall, where the light goes, the bed, and the doorway
  gaps: [
    [251, 52, 26],
    [252, 52, 26],
    [251, 53, 26],
    [252, 53, 26],
  ],
  light: [253, 52, 25],
  bed: [252, 52, 23],
  chest: [251, 52, 25],
  window: [254, 53, 24],
  // where a wolf comes from, and where they are at night: [x, z]
  look: [246, 50, 34],
  wolf: [244, 41],
  pack: [
    [260, 23],
    [262, 26],
  ],
  // the lake: where they swim to and get out, where the boat goes, and where they row to
  swim: [256, 50, 38],
  shore: [248, 50, 36],
  launch: [252, 50, 37],
  row: [260, 50, 38],
  door: [
    [250, 52, 24],
    [250, 53, 24],
  ],
  // behind the hut, on the level ground there: where everything electrical goes. Each place is the part's first block
  yard: [257, 51, 23],
  generator: [262, 52, 21],
  light2: [255, 52, 21],
  mains: [261, 260, 259, 258, 257, 256].map(x => [x, 52, 21]),
  // a switch, a wire along the hut to the light, and a lamp on a branch of it
  switch: [255, 52, 26],
  wire: [25, 24, 23, 22].map(z => [255, 52, z]),
  branch: [256, 52, 25],
  lamp: [257, 52, 25],
  toNot: [22, 23, 24].map(z => [256, 52, z]),
  // two switches, a gate and a lamp
  and: [259, 52, 24],
  toAnd: [22, 23, 24].map(z => [258, 52, z]),
  both: [
    [259, 52, 25],
    [260, 52, 25],
  ],
  andLamp: [259, 52, 23],
  chipper: [260, 52, 23],
  // a dial, and its three bits
  dial: [263, 52, 29],
  number: [262, 52, 29],
  bits: [29, 28, 27].map(z => [261, 52, z]),
  bitLamps: [29, 28, 27].map(z => [260, 52, z]),
  // a flip-flop, what goes into it and its clock, and its lamp
  flipflop: [257, 52, 29],
  toFlipflop: [
    [258, 52, 25],
    [258, 52, 26],
    [258, 52, 27],
    [257, 52, 27],
  ],
  data: [258, 52, 29],
  clock: [258, 52, 28],
  held: [256, 52, 29],
  // and where the chip goes
  chip: [262, 52, 25],
  chipSwitches: [
    [262, 52, 26],
    [263, 52, 26],
  ],
  chipLamp: [262, 52, 24],
  toChip: [
    [261, 52, 24],
    [261, 52, 25],
  ],
};

/** The hut is five blocks square, on level ground (its floor's the grass at y 51), with a room three square inside. */
const HUT = { x: 250, y: 52, z: 22 };

function hut() {
  const out = [];
  const open = new Set([...SPOTS.gaps, ...SPOTS.door].map(String));
  for (let i = 0; i < 5; i++)
    for (let k = 0; k < 5; k++) {
      const [x, z] = [HUT.x + i, HUT.z + k];
      const edge = i % 4 === 0 || k % 4 === 0;
      const corner = i % 4 === 0 && k % 4 === 0;
      for (let y = HUT.y; y < HUT.y + 2; y++)
        out.push([x, y, z, edge && !open.has(String([x, y, z])) ? (corner ? 'log' : 'planks') : 'air', 0]);
      out.push([x, HUT.y + 2, z, 'planks', 0]);
    }
  const [x, y, z] = SPOTS.bed;
  // a window, to see the storm from
  out.push([HUT.x + 4, HUT.y + 1, HUT.z + 2, 'glass', 0]);
  return [...out, [x, y, z, 'bedroll', 1], [x + 1, y, z, 'bedroll', 9]];
}

/** Whether a place is inside it. */
export const indoors = p =>
  p.x > HUT.x + 1 && p.x < HUT.x + 4 && p.z > HUT.z + 1 && p.z < HUT.z + 4 && p.y > HUT.y - 0.5 && p.y < HUT.y + 2;

/** Whether a place is anywhere in it, the doorway too. */
export const inHut = p =>
  p.x > HUT.x && p.x < HUT.x + 5 && p.z > HUT.z && p.z < HUT.z + 5 && p.y > HUT.y - 0.5 && p.y < HUT.y + 2;

/** The pond: a block deep, and two in the middle. */
const pond = () => {
  const out = [[247, 48, 30, 'water', 0]];
  for (let x = 246; x <= 248; x++)
    for (let z = 29; z <= 31; z++) out.push([x, 49, z, 'water', 0], [x, 50, z, 'air', 0]);
  return out;
};

/** The lake, over the far side of the meadow: three blocks deep in the middle, its water level with the grass on this
 *  side. */
const LAKE = { x: 257, z: 38, rx: 8.4, rz: 4.9 };

const lake = () => {
  const out = [];
  for (let x = 244; x <= 267; x++)
    for (let z = 32; z <= 44; z++) {
      const d = ((x - LAKE.x) / LAKE.rx) ** 2 + ((z - LAKE.z) / LAKE.rz) ** 2;
      if (d < 1) {
        const bed = d < 0.55 ? 47 : d < 0.85 ? 48 : 49;
        for (let y = 45; y <= 50; y++) out.push([x, y, z, y < bed ? 'dirt' : y === bed ? 'sand' : 'water', 0]);
        for (let y = 51; y <= 60; y++) out.push([x, y, z, 'air', 0]);
      } else if (x <= 250 && z >= 34 && z <= 38) {
        // its bank on this side, where the ground was lower
        for (let y = 47; y <= 50; y++) out.push([x, y, z, y < 50 ? 'dirt' : 'grass', 0]);
        out.push([x, 51, z, 'air', 0]);
      } else if (d < 1.7) for (let y = 46; y <= (x < 254 ? 49 : 50); y++) out.push([x, y, z, 'dirt', 0]);
    }
  return out;
};

/** A hole in the meadow that goes too deep to climb out of is filled in. */
const filled = () => {
  const out = [];
  for (let x = 236; x <= 240; x++)
    for (let z = 41; z <= 44; z++) for (let y = 44; y <= 50; y++) out.push([x, y, z, y < 50 ? 'dirt' : 'grass', 0]);
  return out;
};

/** Level ground outside the hut's window, so that what's out there at night can be seen. */
const outside = () => {
  const out = [];
  for (let x = 255; x <= 263; x++)
    for (let z = 20; z <= 29; z++) {
      out.push([x, 50, z, 'dirt', 0], [x, 51, z, 'grass', 0]);
      for (let y = 52; y <= 57; y++) out.push([x, y, z, 'air', 0]);
    }
  return out;
};

/** The camp: a worktable and the workbenches, logs to sit on round the place for a fire; and the rest. [x, y, z, block, meta] */
export const CAMP = [
  [...SPOTS.table, 'crafting_table', 0],
  [...SPOTS.fire, 'air', 0],
  [242, 52, 21, 'log', 8],
  [242, 52, 22, 'log', 8],
  [241, 52, 20, 'log', 4],
  ...hut(),
  ...outside(),
  ...pond(),
  ...lake(),
  ...filled(),
  ...SPOTS.coal.map(p => [...p, 'coal_ore', 0]),
  [...SPOTS.iron, 'iron_ore', 0],
  [...SPOTS.furnace, 'furnace', 2],
  [...SPOTS.bench, 'carpenters_bench', 2],
  [...SPOTS.anvil, 'anvil', 2],
  ...[...SPOTS.rock, ...SPOTS.rock2].map(p => [...p, 'stone', 0]),
  [...SPOTS.wild, 'potato_crop_3', 0],
  [...SPOTS.bush, 'raspberry_bush', 0],
  ...SPOTS.grass.map(p => [...p, 'tall_grass', 0]),
  // and the grass trodden down where there's something to do
  ...[
    [243, 52, 21],
    [243, 51, 23],
    [244, 52, 21],
    [244, 51, 23],
    [246, 52, 20],
    [245, 52, 19],
    [242, 51, 23],
    [240, 52, 20],
    [240, 52, 21],
    [241, 52, 21],
    [240, 52, 23],
    [239, 52, 24],
    [237, 52, 23],
    [237, 52, 25],
    [236, 53, 23],
    [235, 53, 26],
    [235, 53, 23],
    [234, 53, 25],
    [245, 50, 30],
    [249, 52, 24],
    [248, 52, 24],
    [247, 51, 24],
    [251, 52, 27],
    [252, 52, 27],
    [239, 51, 27],
    [239, 51, 28],
    [239, 53, 20],
    [240, 51, 24],
    [240, 51, 27],
    [241, 51, 27],
    [241, 51, 28],
    [241, 51, 32],
    [242, 51, 26],
    [242, 51, 28],
    [242, 52, 20],
    [243, 50, 29],
    [243, 51, 25],
    [243, 51, 27],
    [243, 51, 31],
    [243, 51, 32],
    [244, 50, 29],
    [244, 50, 30],
    [244, 50, 31],
    [244, 50, 32],
    [244, 51, 34],
    [244, 51, 35],
    [248, 50, 32],
    [248, 51, 26],
    [248, 51, 28],
    [248, 51, 34],
    [249, 51, 27],
    [249, 51, 28],
    [249, 51, 33],
    [249, 52, 22],
    [250, 51, 27],
    [250, 51, 30],
    [250, 51, 31],
    [250, 51, 32],
    [250, 51, 33],
    [251, 51, 30],
    [251, 51, 31],
    [252, 51, 32],
    [252, 52, 28],
  ].map(p => [...p, 'air', 0]),
];

/** How far a player can go at each step: within so many blocks of a line. */
export const AREAS = {
  walk: [[250, 55], [250, 47], 3.5],
  step: [[250, 48], [254, 43], 3.5],
  run: [[253, 44], [244, 40], [244, 24], 4],
  build: [[244, 24], [244, 20], 4],
  camp: [[244, 21], [236, 24], 4.5],
  rock: [[239, 23], [240, 18], [240, 14], 3.5],
  // from here on, the whole of the camp and the meadow by the pond
  home: [[240, 18], [243, 24], [247, 28], [248, 31], 9],
  // and the lake
  lake: [[240, 20], [247, 28], [247, 36], [257, 38], 10],
  // round the back of the hut
  yard: [[247, 25], [249, 28], [257, 27], [258, 25], [261, 25], 5],
  // shut in for the night
  hut: [[252, 24], [253, 24], 1.1],
};

/** The nearest place to (x, z) that's within an area. */
export function within(area, x, z) {
  const r = area.at(-1);
  let best = null;
  let far = Infinity;
  for (let i = 0; i < area.length - 2; i++) {
    const [ax, az] = area[i];
    const [bx, bz] = area[i + 1];
    const dx = bx - ax;
    const dz = bz - az;
    const t = Math.max(0, Math.min(1, ((x - 0.5 - ax) * dx + (z - 0.5 - az) * dz) / (dx * dx + dz * dz || 1)));
    const px = ax + 0.5 + dx * t;
    const pz = az + 0.5 + dz * t;
    const d = Math.hypot(x - px, z - pz);
    if (d < far) {
      far = d;
      best = [px, pz];
    }
  }
  return far <= r ? [x, z] : [best[0] + ((x - best[0]) * r) / far, best[1] + ((z - best[1]) * r) / far];
}
