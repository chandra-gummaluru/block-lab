// The tutorial's world: a meadow in the hills, with old trees and a dry gully that shows the rock under it. It's a
// piece of the ordinary country that the title screen looks out over, which the server makes for anybody (seed 2024,
// 'preview' in server.py), so it's as natural as any world and goes on in every direction. All that's put there is a
// little camp. What a player does in it stays in their browser and is gone when they leave. What there is to do at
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
  table: [239, 52, 22],
  rock: [
    [239, 50, 13],
    [239, 49, 13],
  ],
};

/** The camp: a crafting table by a fire that's burnt down, and logs to sit on. [x, y, z, block, meta] */
export const CAMP = [
  [...SPOTS.table, 'crafting_table', 0],
  [241, 52, 22, 'campfire_out', 0],
  [242, 52, 21, 'log', 8],
  [242, 52, 22, 'log', 8],
  [241, 52, 20, 'log', 4],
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
