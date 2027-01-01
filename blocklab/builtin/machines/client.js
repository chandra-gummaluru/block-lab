// The browser half of machines: draws the moving wheels, lifts and vehicles, and steers for whoever is
// driving. The server (mod.py) says what there is; between its messages everything moves on here by the same rules.

// blocks per second (as in mod.py); how high a rider's feet are in a seat
const LIFT_SPEED = 2.5;
const ROPE_SPEED = 1.5;
const SEAT_EYE = 0.25;

// The ready-made boats: what they're drawn with (the pieces of looks.py, by where they go), and where people sit: to the
// side, up, and back from the middle. They ride high, so that the water outside doesn't show inside.
const UP = 0.7;
const SIT = 0.64; // how high somebody's feet would be over the boat's own y, if they stood where they sit
const pieces = (n, at) => at.map(([x, z], i) => [x, 0, z, `machines:boat_${n}_${i}`, 0]);
const HULL = pieces('hull', [
  [-1, -2],
  [-1, -1],
  [-1, 0],
  [-1, 1],
  [-1, 2],
  [0, -2],
  [0, -1],
  [0, 0],
  [0, 1],
  [0, 2],
  [1, -2],
  [1, -1],
  [1, 0],
  [1, 1],
  [1, 2],
]);
const FRONT = [[-0.42, SIT, -0.55], [0.42, SIT, -0.55]]; // prettier-ignore
const BOATS = {
  rowboat: {
    name: 'Rowing boat',
    blocks: [
      ...HULL,
      ...pieces('bench', [
        [-1, 1],
        [0, 1],
        [1, 1],
      ]),
    ],
    seats: [...FRONT, [-0.42, SIT, 0.75], [0.42, SIT, 0.75]],
  },
  cargo_boat: {
    name: 'Cargo boat',
    blocks: [
      ...HULL,
      ...pieces('hold', [
        [-1, 0],
        [-1, 1],
        [-1, 2],
        [0, 0],
        [0, 1],
        [0, 2],
        [1, 0],
        [1, 1],
        [1, 2],
      ]),
    ],
    seats: FRONT,
    hold: [[-0.75, 0.3, 0.4, 0.75, 0.95, 1.55], 27],
  },
};
const OAR = pieces('oar', [
  [0, 0],
  [1, 0],
]);

const FACING = [
  [0, -1],
  [1, 0],
  [0, 1],
  [-1, 0],
];

// ----- ready-made round things: what they're made of (see turnedGeometry in bodies.js) -----
const TAU = Math.PI * 2;
const ring = (n, f) => Array.from({ length: n }, (_, i) => f((i * TAU) / n, i)).flat();

const rim = (n, r, thick, z, tex, off = 0) =>
  ring(n, a => ({
    r: [r * Math.cos(Math.PI / n) - thick, r * Math.cos(Math.PI / n)],
    w: 2 * r * Math.sin(Math.PI / n) * 1.03,
    z,
    at: a + off,
    tex,
  }));

function waterWheel(R, half) {
  const n = R > 4 ? 20 : 16;
  const wood = 'spruce_planks';
  const pale = 'planks';
  const side = [];
  for (const z of [
    [-half, -half + 0.16],
    [half - 0.16, half],
  ])
    side.push(
      ...rim(n, R, 0.42, z, wood),
      ...ring(8, a => ({ r: [0.2, R - 0.3], w: 0.2, z: [z[0] + 0.02, z[1] - 0.02], at: a, tex: 'spruce_log' })),
    );
  return [
    ...side,
    ...rim(n, R - 0.5, 0.08, [-half + 0.16, half - 0.16], pale), // the drum behind the buckets
    ...ring(n, a => [
      { r: [R - 0.62, R + 0.1], w: 0.09, z: [-half + 0.14, half - 0.14], at: a + Math.PI / n, tex: pale },
    ]), // the buckets' boards
    ...rim(8, 0.42, 0.42, [-half - 0.12, half + 0.12], 'spruce_log'),
    ...rim(8, 0.5, 0.12, [-half + 0.05, -half + 0.2], 'iron_block'),
    ...rim(8, 0.5, 0.12, [half - 0.2, half - 0.05], 'iron_block'),
  ];
}

function sails(R) {
  return [
    ...rim(8, 0.45, 0.45, [-0.5, 0.35], 'spruce_log'),
    ...ring(4, a => [
      { r: [0.2, R], w: 0.24, z: [-0.12, 0.12], at: a, tex: 'spruce_log' },
      ...[0, 1, 2, 3, 4, 5, 6, 7].map(k => ({
        r: [1.7 + (k * (R - 1.9)) / 7, 1.78 + (k * (R - 1.9)) / 7],
        w: 2.9,
        z: [-0.03, 0.05],
        at: a,
        tex: 'spruce_planks',
        tilt: 0.16,
      })),
      { r: [1.7, R - 0.1], w: 1.28, z: [0.06, 0.1], at: a, tex: 'wool', shift: 0.76, tilt: 0.16 },
      { r: [1.7, R - 0.1], w: 1.28, z: [0.06, 0.1], at: a, tex: 'wool', shift: -0.76, tilt: 0.16 },
    ]),
  ];
}

const cog = off => [
  ...rim(12, 0.86, 0.2, [-0.16, 0.16], 'planks'),
  ...ring(4, a => ({ r: [0.1, 0.72], w: 0.18, z: [-0.1, 0.1], at: a, tex: 'spruce_planks' })),
  ...ring(12, a => ({ r: [0.8, 1.06], w: 0.18, z: [-0.12, 0.12], at: a + off, tex: 'spruce_log' })),
  ...rim(8, 0.3, 0.3, [-0.26, 0.26], 'spruce_log'),
];

const shaft = [
  { r: [-0.2, 0.2], w: 0.4, z: [-0.5, 0.5], at: 0, tex: 'spruce_log' },
  { r: [-0.2, 0.2], w: 0.4, z: [-0.5, 0.5], at: Math.PI / 4, tex: 'spruce_log' },
];

const stone = [
  ...rim(12, 0.92, 0.92, [-0.1, 0.2], 'diorite'),
  ...rim(12, 0.96, 0.08, [-0.02, 0.08], 'iron_block'),
  { r: [-0.55, 0.55], w: 0.16, z: [0.2, 0.28], at: 0, tex: 'iron_block' },
  ...rim(8, 0.2, 0.2, [0.2, 0.5], 'spruce_log'),
];

// ----- ropes: the wheel of a pulley (a rope lies in its groove), the drum of a crank, and the rope itself in short
// lengths -----
const PULLEY_R = 0.25;
const DRUM_R = 0.16;
const ROPE = 'planks';
const BIT = 1 / 8;

const pulleyWheel = [
  ...rim(12, PULLEY_R + 0.02, 0.05, [-0.045, 0.045], ROPE),
  ...rim(12, PULLEY_R + 0.06, 0.09, [-0.09, -0.045], 'spruce_planks'),
  ...rim(12, PULLEY_R + 0.06, 0.09, [0.045, 0.09], 'spruce_planks'),
  ...ring(4, a => ({ r: [0, PULLEY_R - 0.02], w: 0.07, z: [-0.04, 0.04], at: a, tex: 'spruce_log' })),
  ...rim(8, 0.07, 0.07, [-0.12, 0.12], 'iron_block'),
];

const crankDrum = [
  ...rim(10, DRUM_R - 0.03, DRUM_R - 0.03, [-0.31, 0.31], 'spruce_log'),
  ...[-3, -2, -1, 0, 1, 2, 3].flatMap(k =>
    rim(10, DRUM_R + (k % 2 ? 0 : 0.015), 0.05, [k * 0.06 - 0.028, k * 0.06 + 0.028], ROPE),
  ),
  ...[-1, 1].flatMap(s => [
    { r: [-0.05, 0.36], w: 0.07, z: s > 0 ? [0.5, 0.55] : [-0.55, -0.5], at: s > 0 ? 0 : Math.PI, tex: 'iron_block' },
    {
      r: [0.29, 0.36],
      w: 0.07,
      z: s > 0 ? [0.55, 0.78] : [-0.78, -0.55],
      at: s > 0 ? 0 : Math.PI,
      tex: 'spruce_planks',
    },
  ]),
];

const strand = (a, b) => ({ r: [-0.03, 0.03], w: 0.06, z: [a, b], at: 0, tex: ROPE });

const HOOK = [
  { r: [-0.035, 0.035], w: 0.07, z: [-0.1, 0.06], at: 0, tex: 'iron_block' },
  { r: [-0.09, 0.09], w: 0.05, z: [-0.14, -0.09], at: 0, tex: 'iron_block' },
];

// from the load upward: only as much of it is drawn as is out
const longRope = [...HOOK, ...Array.from({ length: 43 / BIT }, (_, k) => strand(k * BIT, (k + 1) * BIT))];
const GEAR = { shaft, shaft_up: shaft, cog: cog(0), cog_flat: cog(Math.PI / 12), millstone: stone, generator: shaft };

export default function setup(api) {
  const M = api.machines;
  const all = new Map();
  let riding = null;
  let outAt = 0; // { id, seat }
  const spin = (x, z, yaw) => [x * Math.cos(yaw) + z * Math.sin(yaw), -x * Math.sin(yaw) + z * Math.cos(yaw)];

  function show(m) {
    const old = all.get(m.id);
    const boat = m.kind === 'vehicle' && BOATS[m.model];
    if (boat) m = { ...m, blocks: boat.blocks, seats: boat.seats, half: [1.2, 1.2], tall: 2, boat };
    if (
      old?.body &&
      (!m.blocks || old.count !== m.blocks.length || old.kind !== m.kind || (old.rev || 0) !== (m.rev || 0))
    ) {
      old.body.remove();
      old.body = null;
    }
    const it = Object.assign(old || {}, m);
    if (m.model && !boat && !it.body) {
      it.count = 0;
      it.body = M.turned(
        m.model === 'sails' ? sails(m.radius) : waterWheel(m.radius, m.model === 'water_wheel' ? 0.8 : 1.1),
        m.axis,
      );
    } else if (m.blocks?.length && !it.body) {
      it.count = m.blocks.length;
      it.body = M.body(m.blocks, {
        solid: m.kind === 'lift' || m.kind === 'rope',
        pivot: m.kind === 'wheel' ? [0.5, 0.5, 0.5] : m.kind === 'vehicle' ? [0.5, 0, 0.5] : [0, 0, 0],
      });
    }
    if (boat) it.oars ||= [-1, 1].map(side => ({ side, body: M.body(OAR, { pivot: [0.45, 0.5, 0.5] }) }));
    if (m.kind === 'vehicle') {
      const mine = Object.entries(m.riders || {}).find(([, pid]) => pid === M.me());
      if (mine && (riding?.id !== m.id || riding.seat !== +mine[0])) {
        const first = riding?.id !== m.id;
        riding = { id: m.id, seat: +mine[0] };
        if (first) {
          it.v = 0;
          outAt = performance.now() + 400;
        }
      } else if (!mine && riding?.id === m.id) {
        riding = null;
        if (boat) ashore(it);
      }
      if (!(riding?.id === m.id && riding.seat === 0) || !it.at3) {
        it.goal = [...m.pos];
        it.goalYaw = m.yaw;
        it.at3 ||= [...m.pos];
        it.now ??= m.yaw;
      }
    }
    if (m.kind === 'rope') rig(it);
    all.set(m.id, it);
    pose(it);
    seated();
  }
  /** The parts of a rope that are always there: its pulley's wheel, the crank's drum, and the rope between them. */
  function rig(it) {
    const [fx, fz] = FACING[it.dir4];
    const key = `${it.dir4} ${it.crank}`;
    // turning by +sign lets the rope down
    it.axle = fx ? 'z' : 'x';
    it.sign = fx || -fz;
    if (it.rigged === key) return;
    unrig(it);
    it.rigged = key;
    const [x, y, z] = it.at.map(v => v + 0.5);
    const wheel = [x + fx * PULLEY_R, y, z + fz * PULLEY_R];
    it.parts = [
      { body: M.turned(pulleyWheel, it.axle), at: wheel, k: 'xyz'.indexOf(it.axle), per: it.sign / PULLEY_R },
    ];
    it.line = M.turned(longRope, 'y');
    if (!it.crank) return;
    const c = it.crank.map(v => v + 0.5);
    const way = M.block(...it.crank) === 'machines:crank' ? 1 : 0;
    c[1] += 1 / 16;
    const across = Math.abs(c[0] - x) >= Math.abs(c[2] - z);
    const drum = across ? 'z' : 'x';
    it.parts.push({ body: M.turned(crankDrum, drum), at: c, k: 'xyz'.indexOf(drum), per: 2.2 * it.sign * way });
    // from the drum's top to the wheel's far side, along the line that just touches both
    const hx = across ? Math.sign(c[0] - x) : 0;
    const hz = across ? 0 : Math.sign(c[2] - z);
    const top = [wheel[0] + hx * PULLEY_R * 0.8, y + PULLEY_R * 0.6, wheel[2] + hz * PULLEY_R * 0.8];
    const low = [c[0] + hx * DRUM_R * 0.7, c[1] + DRUM_R * 0.7, c[2] + hz * DRUM_R * 0.7];
    const d = top.map((v, i) => v - low[i]);
    const L = Math.hypot(...d);
    const b = M.turned(
      Array.from({ length: Math.ceil(L * 2) }, (_, k, n = Math.ceil(L * 2)) => strand((k * L) / n, ((k + 1) * L) / n)),
      'y',
    );
    b.place(low, [Math.atan2(d[2], d[1]), 0, -Math.asin(d[0] / L)]);
    it.parts.push({ body: b });
  }
  function unrig(it) {
    for (const p of it.parts || []) p.body.remove();
    it.line?.remove();
    it.parts = null;
    it.line = null;
    it.rigged = null;
  }
  function poseRope(it) {
    const p = [it.at[0], it.at[1] - 1 - it.off, it.at[2]];
    it.body?.place(p);
    it.line.place([p[0] + 0.5, p[1] + 1, p[2] + 0.5]);
    for (const q of it.parts)
      if (q.at) {
        const r = [0, 0, 0];
        r[q.k] = it.off * q.per;
        q.body.place(q.at, r);
      }
  }
  M.onFrame(() => {
    for (const it of all.values())
      if (it.line)
        it.line.mesh.geometry.setDrawRange(
          0,
          36 * (HOOK.length + Math.max(1, Math.ceil((it.at[1] + 0.5 - it.line.group.position.y) / BIT))),
        );
  });
  /** A load going into the water splashes; a full pail drips on its way up. */
  function drip(it) {
    if (!it.blocks?.length || !it.dir || it.held) return;
    const x = it.at[0] + 0.5;
    const z = it.at[2] + 0.5;
    const y = it.at[1] - 1 - it.off;
    const wet = M.block(x, y + 0.3, z) === 'water';
    if (wet && it.wet === false)
      for (let k = 0; k < 26; k++) {
        const a = Math.random() * TAU;
        const s = 0.5 + Math.random() * 1.1;
        M.spray(
          x + Math.cos(a) * 0.3,
          Math.floor(y + 0.3) + 0.95,
          z + Math.sin(a) * 0.3,
          Math.cos(a) * s,
          1.6 + Math.random() * 2,
          Math.sin(a) * s,
        );
      }
    if (!wet && it.dir < 0 && Math.random() < 0.3 && it.blocks.some(b => b[3] === 'water_pail'))
      M.spray(x + (Math.random() - 0.5) * 0.5, y, z + (Math.random() - 0.5) * 0.5, 0, 0, 0);
    it.wet = wet;
  }
  function pose(it) {
    if (it.kind === 'rope') {
      poseRope(it);
      return;
    }
    if (!it.body) return;
    if (it.kind === 'wheel')
      it.body.place(
        it.centre.map(v => v + 0.5),
        it.axis === 'x' ? [it.turned ?? it.angle, 0, 0] : [0, 0, it.turned ?? it.angle],
      );
    else if (it.kind === 'lift') it.body.place([it.at[0], it.at[1] + 1 + it.off, it.at[2]]);
    else if (it.boat) row(it);
    else it.body.place(it.at3, [0, it.now, 0]);
  }
  function drop(id) {
    const it = all.get(id);
    if (!it) return;
    if (riding?.id === id) {
      riding = null;
      stepOut(it);
    }
    it.body?.remove();
    for (const o of it.oars || []) o.body.remove();
    unrig(it);
    all.delete(id);
    seated();
  }
  /** Everybody who's in one is drawn sitting down. */
  function seated() {
    const who = new Map();
    for (const it of all.values())
      if (it.kind === 'vehicle') for (const id of Object.values(it.riders || {})) who.set(id, it.boat ? 0 : 0.45);
    M.seated(who);
  }

  /** A rowing boat, rocking a little, and its oars: they pull while it moves, and trail while it lies still. */
  function row(it) {
    const [x, y, z] = it.at3;
    const was = it.was || it.at3;
    const gone = Math.hypot(x - was[0], z - was[2]);
    it.was = [...it.at3];
    it.pull = (it.pull || 0) + ((gone > 0.01 ? 1 : 0) - (it.pull || 0)) * 0.15;
    it.t = (it.t || 0) + 0.05;
    it.stroke = (it.stroke || 0) + Math.min(gone, 1) * 2.4;
    const up = y + UP + Math.sin(it.t * 1.3) * 0.025;
    it.body.place([x, up, z], [0, it.now, 0]);
    for (const o of it.oars) {
      const [dx, dz] = spin(o.side * 0.86, 0, it.now);
      // round: back through the water, and forward over it
      const swing = Math.sin(it.stroke) * 0.5 * it.pull - 0.5 * (1 - it.pull);
      const dip = -0.3 + Math.max(0, Math.cos(it.stroke)) * 0.38 * it.pull;
      const turn = o.side > 0 ? swing : Math.PI - swing;
      o.body.place([x + dx, up + 0.86, z + dz], [0, it.now + turn, dip]);
      const low = Math.cos(it.stroke) < -0.6;
      if (low && !o.low && it.pull > 0.5) {
        const [sx, sz] = spin(o.side * 2, 0, it.now);
        for (let k = 0; k < 5; k++) M.spray(x + sx, y + 0.95, z + sz, Math.random() - 0.5, 1.2, Math.random() - 0.5);
      }
      o.low = low;
    }
  }

  /** Out of a boat: onto the nearest ground, or into the water beside it. */
  function ashore(it) {
    const [x, y, z] = it.at3;
    let best = null;
    for (let a = -4; a <= 4; a++)
      for (let c = -4; c <= 4; c++)
        for (const up of [2, 1, 0]) {
          const p = [Math.floor(x) + a + 0.5, Math.floor(y) + up, Math.floor(z) + c + 0.5];
          const far = Math.hypot(p[0] - x, p[2] - z);
          if (far > 4 || (best && far >= best.far)) continue;
          if (
            M.block(...p) !== 'water' &&
            M.clear(...p) &&
            M.clear(p[0], p[1] + 1, p[2]) &&
            !M.clear(p[0], p[1] - 1, p[2])
          )
            best = { p, far };
        }
    const [sx, sz] = spin(-1.6, 0, it.now);
    const p = M.player;
    p.pos.set(...(best?.p || [x + sx, y, z + sz]));
    p.vel.set(0, 0, 0);
    p.prev.copy(p.pos);
    p.fallPeak = null;
  }

  /** Leaving a seat: stand on top of it, clear of the blocks that come back. */
  function stepOut(it) {
    const p = M.player;
    p.pos.y = it.at3[1] + (it.tall || 1) + 0.6;
    p.vel.set(0, 0, 0);
    p.prev.copy(p.pos);
    p.fallPeak = null;
  }

  api.net.on('machine', show);
  api.net.on('gone', drop);
  api.net.on('power', on => api.toast(on ? 'The power is back' : 'The power is out: nothing is turning the generator'));
  api.net.on('pours', ([id, into]) => {
    const it = all.get(id);
    if (it) it.into = into;
  });
  api.net.on('turn', ([id, angle, speed, target]) => {
    const it = all.get(id);
    if (it) {
      Object.assign(it, { angle, speed, target });
      it.fix = true;
    }
  });
  api.net.on('lift', ([id, off, to, dir]) => {
    const it = all.get(id);
    if (it) {
      if (Math.abs(it.off - off) > 0.4) it.off = off;
      else it.off += (off - it.off) * 0.3;
      it.to = to;
      it.dir = dir;
    }
  });
  api.net.on('vehicle', ([id, x, y, z, yaw]) => {
    const it = all.get(id);
    if (it) {
      it.goal = [x, y, z];
      it.goalYaw = yaw;
    }
  });

  // shafts, gears and millstones: each turns with the wheel it's joined to
  const geared = new Map();
  api.net.on('gears', list => {
    const keep = new Set();
    for (const [x, y, z, name, axis, wheel, sign] of list) {
      const k = `${x},${y},${z},${name},${axis}`;
      keep.add(k);
      let g = geared.get(k);
      if (!g) {
        g = { pos: [x + 0.5, y + 0.5, z + 0.5], i: 'xyz'.indexOf(axis), body: M.turned(GEAR[name], axis), a: 0 };
        geared.set(k, g);
      }
      g.wheel = wheel;
      g.sign = sign;
    }
    for (const [k, g] of geared)
      if (!keep.has(k)) {
        g.body.remove();
        geared.delete(k);
      }
  });
  // where the water lands on a wheel: the side that's going down
  function splash(it) {
    for (const q of it.into || []) {
      // buckets tipping into the trough
      if (Math.random() > 0.6) continue;
      const side = Math.sign(it.axis === 'x' ? q[0] - it.centre[0] : q[2] - it.centre[2]);
      const at = [q[0] + 0.5, q[1] + 1.1 + Math.random() * 0.4, q[2] + 0.5];
      const k = it.axis === 'x' ? 0 : 2;
      at[k] -= side * 0.7;
      at[2 - k] += (Math.random() - 0.5) * 0.7;
      M.spray(...at, k ? 0 : side * 1.3, 0.2, k ? side * 1.3 : 0);
    }
    const p = M.player.pos;
    const c = it.centre;
    if (!it.model || it.model === 'sails' || Math.abs(it.speed) < 0.08 || Math.hypot(p.x - c[0], p.z - c[2]) > 45)
      return;
    for (let k = 0; k < 3; k++) {
      if (Math.random() > 0.75) continue;
      const s = it.axis === 'x' ? Math.sign(it.speed) : -Math.sign(it.speed);
      const low = Math.random() < 0.5;
      const a = low ? -1.2 + Math.random() * 0.5 : -0.5 + Math.random() * 0.7;
      const h = s * Math.cos(a) * it.radius;
      const w = (Math.random() - 0.5) * 1.6;
      const y = c[1] + 0.5 + Math.sin(a) * it.radius;
      const out = s * (Math.random() * 1.4 - 0.4);
      const up = 0.8 + Math.random() * 1.6;
      if (it.axis === 'x') M.spray(c[0] + 0.5 + w, y, c[2] + 0.5 + h, (Math.random() - 0.5) * 1.2, up, out);
      else M.spray(c[0] + 0.5 + h, y, c[2] + 0.5 + w, out, up, (Math.random() - 0.5) * 1.2);
    }
  }

  const near = (a, b) => {
    let d = (b - a) % (2 * Math.PI);
    if (d > Math.PI) d -= 2 * Math.PI;
    if (d < -Math.PI) d += 2 * Math.PI;
    return d;
  };
  M.onTick(dt => {
    for (const it of all.values()) {
      if (it.kind === 'rope') {
        if (it.dir && !it.held) {
          it.off += it.dir * ROPE_SPEED * dt;
          if ((it.to - it.off) * it.dir <= 0) it.off = it.to;
        }
        poseRope(it);
        drip(it);
        continue;
      }
      if (!it.body) continue;
      if (it.kind === 'wheel') {
        it.speed += (it.target - it.speed) * 0.04;
        it.angle += it.speed * dt;
        // never jumps: small corrections are eased in
        it.turned ??= it.angle;
        it.turned += it.speed * dt;
        it.turned += near(it.turned, it.angle) * 0.05;
      } else if (it.kind === 'lift') {
        if (it.dir && !it.held) {
          it.off += it.dir * LIFT_SPEED * dt;
          if ((it.to - it.off) * it.dir <= 0) it.off = it.to;
        }
      } else if (!(riding?.id === it.id && riding.seat === 0)) {
        for (let k = 0; k < 3; k++) it.at3[k] += (it.goal[k] - it.at3[k]) * 0.35;
        it.now += near(it.now, it.goalYaw) * 0.35;
      }
      pose(it);
      if (it.kind === 'wheel') splash(it);
    }
    for (const g of geared.values()) {
      const w = g.wheel && all.get(g.wheel);
      const r = [0, 0, 0];
      if (w) g.a = (w.turned ?? 0) * g.sign;
      r[g.i] = g.a;
      g.body.place(g.pos, r);
    }
  });

  // ----- sitting in a cart or a boat -----
  const seatPos = (it, seat) => {
    const s = it.seats[seat] || [0, 0, 0];
    const [x, z] = spin(s[0], s[2], it.now);
    return [it.at3[0] + x, it.at3[1] + s[1] + (it.boat ? 0 : SEAT_EYE), it.at3[2] + z];
  };
  let sent = 0;
  M.onRide((dt, input) => {
    const it = riding && all.get(riding.id);
    if (!it?.body) return false;
    if (input?.shift && performance.now() > outAt) {
      outAt = performance.now() + 1000;
      api.net.send('out');
    }
    if (riding.seat === 0) steer(it, dt, input);
    const p = M.player;
    const s = seatPos(it, riding.seat);
    p.pos.set(...s);
    p.vel.set(0, 0, 0);
    p.onGround = true;
    p.fallPeak = null;
    p.moving = false;
    p.inWater = p.headInWater = false;
    p.flying = false;
    return true;
  });
  function steer(it, dt, input) {
    const [hx, hz] = it.half;
    const e = (it.box ||= {
      pos: M.vec(0, 0, 0),
      vel: M.vec(0, 0, 0),
      hw: Math.min(hx, hz) - 0.05,
      h: Math.max(1, it.tall - 0.05),
      vy: 0,
    });
    e.pos.set(...it.at3);
    const go = input ? (input.f ? 1 : 0) - (input.b ? 1 : 0) : 0;
    const turn = input ? (input.l ? 1 : 0) - (input.r ? 1 : 0) : 0;
    const wet = y => M.block(e.pos.x, y, e.pos.z) === 'water';
    const afloat = !it.land && (wet(e.pos.y) || wet(e.pos.y + 0.5) || wet(e.pos.y - 0.2));
    const top = it.land ? (go < 0 ? 3 : 8) : afloat ? (go < 0 ? 1.5 : 5) : 0;
    it.v += (go * top - it.v) * Math.min(1, dt * (go ? 1.2 : it.land ? 1.5 : 0.6));
    if (Math.abs(it.v) < 0.02 && !go) it.v = 0;
    const dyaw = turn * dt * 1.6 * Math.max(-1, Math.min(1, it.v / 2));
    it.now += dyaw;
    M.player.yaw += dyaw;
    const [fx, fz] = spin(...FACING[it.dir], it.now);
    const dx = fx * it.v * dt;
    const dz = fz * it.v * dt;
    // forward: over a step one block high if there's room, otherwise it stops
    const y0 = e.pos.y;
    const x0 = e.pos.x;
    const z0 = e.pos.z;
    const go2 = () => {
      const a = M.moveAxis(e, 0, dx);
      const b = M.moveAxis(e, 2, dz);
      return a || b;
    };
    if (go2()) {
      let stuck = true;
      if (it.land) {
        e.pos.set(x0, y0, z0);
        if (!M.moveAxis(e, 1, 1.02) && !go2()) stuck = false;
        else {
          e.pos.set(x0, y0, z0);
          go2();
        }
      }
      if (stuck) it.v *= 0.3;
    }
    if (it.land) {
      e.vy = Math.max(-20, e.vy - 28 * dt);
      if (M.moveAxis(e, 1, Math.max(-0.9, e.vy * dt))) e.vy = 0;
    } else {
      // a boat settles with its lowest layer in the water
      let s = Math.floor(e.pos.y + 1.2);
      while (s > e.pos.y - 3 && M.block(e.pos.x, s, e.pos.z) !== 'water') s--;
      const want = s;
      if (afloat || M.block(e.pos.x, s, e.pos.z) === 'water')
        M.moveAxis(e, 1, Math.max(-0.2, Math.min(0.2, want - e.pos.y)));
      else if (!M.moveAxis(e, 1, -0.2)) it.v *= 0.9;
    }
    it.at3 = [e.pos.x, e.pos.y, e.pos.z];
    if (++sent % 2 === 0)
      api.net.send('drive', { id: it.id, pos: it.at3.map(v => +v.toFixed(3)), yaw: +it.now.toFixed(4) });
  }

  // ----- right-clicking a machine that isn't blocks right now -----
  const hitBox = (o, d, b, max) => {
    let t0 = 0;
    let t1 = max;
    for (let k = 0; k < 3; k++) {
      if (Math.abs(d[k]) < 1e-9) {
        if (o[k] < b[k] || o[k] > b[k + 3]) return null;
        continue;
      }
      let a = (b[k] - o[k]) / d[k];
      let c = (b[k + 3] - o[k]) / d[k];
      if (a > c) [a, c] = [c, a];
      t0 = Math.max(t0, a);
      t1 = Math.min(t1, c);
      if (t0 > t1) return null;
    }
    return t0;
  };
  /** The ready-made boat they look at, and whether it's its hold. */
  function boatAt(eye, dir, max) {
    let best = null;
    for (const it of all.values()) {
      if (!it.boat) continue;
      const [ox, oz] = spin(eye[0] - it.at3[0], eye[2] - it.at3[2], -it.now);
      const [dx, dz] = spin(dir[0], dir[2], -it.now);
      const o = [ox, eye[1] - it.at3[1] - UP, oz];
      const d = [dx, dir[1], dz];
      const hull = hitBox(o, d, [-1, 0, -2, 1, 0.8, 1.9], max);
      const hold = it.boat.hold && hitBox(o, d, it.boat.hold[0], max);
      const t = Math.min(hull ?? Infinity, hold ?? Infinity);
      if (t < (best?.t ?? Infinity)) best = { it, t, hold: hold !== null && hold !== undefined };
    }
    return best;
  }

  /** Where a boat has room on the water near (x, y, z): the middle of three by three blocks of it. */
  function berth(x, y, z) {
    const wet = (a, c) => M.block(a, y, c) === 'water' && M.block(a, y + 1, c) === 'air';
    const near = [];
    for (let i = -2; i <= 2; i++) for (let k = -2; k <= 2; k++) near.push([i, k]);
    near.sort((a, b) => Math.hypot(...a) - Math.hypot(...b));
    for (const [i, k] of near) {
      const c = [Math.floor(x) + i, Math.floor(z) + k];
      if ([-1, 0, 1].every(a => [-1, 0, 1].every(b => wet(c[0] + a, c[1] + b)))) return [c[0] + 0.5, y, c[1] + 0.5];
    }
    return null;
  }

  for (const model of Object.keys(BOATS))
    api.onUse(model, item => {
      const { pos, yaw, pitch } = api.me();
      const eye = [pos[0], pos[1] + 1.62, pos[2]];
      const dir = [-Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch)];
      for (let t = 0; t < 6; t += 0.1) {
        const p = eye.map((v, k) => v + dir[k] * t);
        const b = M.block(...p);
        if (b === 'water') {
          const at = berth(p[0], Math.floor(p[1]), p[2]);
          if (!at) api.toast("There isn't enough room for it here");
          else if (api.mode() !== 'survival' || api.take(item, 1)) api.net.send('launch', { model, at, yaw });
          return true;
        }
        if (b !== 'air' && !M.clear(...p)) break;
      }
      api.toast('Put it on the water');
      return true;
    });

  M.onHit((eye, dir, max) => {
    const b = !riding && boatAt(eye, dir, max);
    if (!b) return false;
    if (Object.keys(b.it.riders || {}).length) api.toast('Somebody is in it');
    else api.net.send('take', { id: b.it.id });
    return true;
  });
  M.onUse((eye, dir, max) => {
    const boat = boatAt(eye, dir, max);
    if (boat?.hold) {
      api.openBox([+boat.it.id, -1, 0], boat.it.boat.name, boat.it.boat.hold[1]);
      return true;
    }
    if (riding) return true;
    if (boat) {
      api.net.send('use', { id: boat.it.id });
      return true;
    }
    for (const it of all.values()) {
      if (!it.body) continue;
      if (it.kind === 'lift' || it.kind === 'rope') {
        if (it.body.worldBoxes().some(b => hitBox(eye, dir, b, max) !== null)) {
          api.net.send('use', { id: it.id });
          return true;
        }
      } else if (it.kind === 'vehicle' && !it.boat) {
        const [ox, oz] = spin(eye[0] - it.at3[0], eye[2] - it.at3[2], -it.now);
        const [dx, dz] = spin(dir[0], dir[2], -it.now);
        const o = [ox + 0.5, eye[1] - it.at3[1], oz + 0.5];
        const d = [dx, dir[1], dz];
        const s = it.seats.findIndex(q => hitBox(o, d, [q[0], q[1], q[2], q[0] + 1, q[1] + 1, q[2] + 1], max) !== null);
        if (
          s >= 0 ||
          it.blocks.some(q => hitBox(o, d, [q[0], q[1], q[2], q[0] + 1, q[1] + 1, q[2] + 1], max) !== null)
        ) {
          api.net.send('use', { id: it.id, seat: Math.max(0, s) });
          return true;
        }
      }
    }
    return false;
  });

  // a piston pushes whoever is in its way
  api.net.on('shoved', d => {
    d.forEach((v, k) => v && M.moveAxis(M.player, k, v * 1.02));
    M.player.fallPeak = null;
  });

  api.net.send('hello');
}
