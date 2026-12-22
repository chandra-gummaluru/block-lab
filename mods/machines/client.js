// The browser half of the machines mod: draws the moving wheels, lifts and vehicles, and steers for whoever is driving.
// The server (mod.py) says what there is; between its messages everything moves on here by the same rules.
const LIFT_SPEED = 2.5, SEAT_EYE = 0.25;          // blocks per second (as in mod.py); how high a rider's feet are in a seat
const FACING = [[0, -1], [1, 0], [0, 1], [-1, 0]];

// ----- ready-made round things: what they're made of (see turnedGeometry in bodies.js) -----
const TAU = Math.PI * 2, ring = (n, f) => Array.from({ length: n }, (_, i) => f(i * TAU / n, i)).flat();
const rim = (n, r, thick, z, tex, off = 0) => ring(n, a => ({ r: [r * Math.cos(Math.PI / n) - thick, r * Math.cos(Math.PI / n)], w: 2 * r * Math.sin(Math.PI / n) * 1.03, z, at: a + off, tex }));
function waterWheel(R, half) {
  const n = R > 4 ? 20 : 16, wood = 'spruce_planks', pale = 'planks', side = [];
  for (const z of [[-half, -half + 0.16], [half - 0.16, half]]) side.push(...rim(n, R, 0.42, z, wood), ...ring(8, a => ({ r: [0.2, R - 0.3], w: 0.2, z: [z[0] + 0.02, z[1] - 0.02], at: a, tex: 'spruce_log' })));
  return [...side,
    ...rim(n, R - 0.5, 0.08, [-half + 0.16, half - 0.16], pale),                                                             // the drum behind the buckets
    ...ring(n, a => [{ r: [R - 0.62, R + 0.1], w: 0.09, z: [-half + 0.14, half - 0.14], at: a + Math.PI / n, tex: pale }]),     // the buckets' boards
    ...rim(8, 0.42, 0.42, [-half - 0.12, half + 0.12], 'spruce_log'), ...rim(8, 0.5, 0.12, [-half + 0.05, -half + 0.2], 'iron_block'), ...rim(8, 0.5, 0.12, [half - 0.2, half - 0.05], 'iron_block')];
}
function sails(R) {
  return [...rim(8, 0.45, 0.45, [-0.5, 0.35], 'spruce_log'), ...ring(4, a => [
    { r: [0.2, R], w: 0.24, z: [-0.12, 0.12], at: a, tex: 'spruce_log' },
    ...[0, 1, 2, 3, 4, 5, 6, 7].map(k => ({ r: [1.7 + k * (R - 1.9) / 7, 1.78 + k * (R - 1.9) / 7], w: 2.9, z: [-0.03, 0.05], at: a, tex: 'spruce_planks', tilt: 0.16 })),
    { r: [1.7, R - 0.1], w: 1.28, z: [0.06, 0.1], at: a, tex: 'wool', shift: 0.76, tilt: 0.16 }, { r: [1.7, R - 0.1], w: 1.28, z: [0.06, 0.1], at: a, tex: 'wool', shift: -0.76, tilt: 0.16 }])];
}
const cog = off => [...rim(12, 0.86, 0.2, [-0.16, 0.16], 'planks'), ...ring(4, a => ({ r: [0.1, 0.72], w: 0.18, z: [-0.1, 0.1], at: a, tex: 'spruce_planks' })),
  ...ring(12, a => ({ r: [0.8, 1.06], w: 0.18, z: [-0.12, 0.12], at: a + off, tex: 'spruce_log' })), ...rim(8, 0.3, 0.3, [-0.26, 0.26], 'spruce_log')];
const shaft = [{ r: [-0.2, 0.2], w: 0.4, z: [-0.5, 0.5], at: 0, tex: 'spruce_log' }, { r: [-0.2, 0.2], w: 0.4, z: [-0.5, 0.5], at: Math.PI / 4, tex: 'spruce_log' }];
const stone = [...rim(12, 0.92, 0.92, [-0.1, 0.2], 'diorite'), ...rim(12, 0.96, 0.08, [-0.02, 0.08], 'iron_block'), { r: [-0.55, 0.55], w: 0.16, z: [0.2, 0.28], at: 0, tex: 'iron_block' }, ...rim(8, 0.2, 0.2, [0.2, 0.5], 'spruce_log')];
const GEAR = { shaft, shaft_up: shaft, cog: cog(0), cog_flat: cog(Math.PI / 12), millstone: stone };

export default function setup(api) {
  const M = api.machines, all = new Map();
  let riding = null, outAt = 0;                    // { id, seat }
  const spin = (x, z, yaw) => [x * Math.cos(yaw) + z * Math.sin(yaw), -x * Math.sin(yaw) + z * Math.cos(yaw)];

  function show(m) {
    const old = all.get(m.id);
    if (old?.body && (!m.blocks || old.count !== m.blocks.length || old.kind !== m.kind)) { old.body.remove(); old.body = null; }
    const it = Object.assign(old || {}, m);
    if (m.model && !it.body) { it.count = 0; it.body = M.turned(m.model === 'sails' ? sails(m.radius) : waterWheel(m.radius, m.model === 'water_wheel' ? 0.8 : 1.1), m.axis); }
    else if (m.blocks && !it.body) {
      it.count = m.blocks.length;
      it.body = M.body(m.blocks, { solid: m.kind === 'lift', pivot: m.kind === 'wheel' ? [0.5, 0.5, 0.5] : m.kind === 'vehicle' ? [0.5, 0, 0.5] : [0, 0, 0] });
    }
    if (m.kind === 'vehicle') {
      const mine = Object.entries(m.riders || {}).find(([, pid]) => pid === M.me());
      if (mine && (riding?.id !== m.id || riding.seat !== +mine[0])) { const first = riding?.id !== m.id; riding = { id: m.id, seat: +mine[0] }; if (first) { it.v = 0; outAt = performance.now() + 400; } }
      else if (!mine && riding?.id === m.id) riding = null;
      if (!(riding?.id === m.id && riding.seat === 0) || !it.at3) { it.goal = [...m.pos]; it.goalYaw = m.yaw; it.at3 ||= [...m.pos]; it.now ??= m.yaw; }
    }
    all.set(m.id, it); pose(it);
  }
  function pose(it) {
    if (!it.body) return;
    if (it.kind === 'wheel') it.body.place(it.centre.map(v => v + 0.5), it.axis === 'x' ? [it.turned ?? it.angle, 0, 0] : [0, 0, it.turned ?? it.angle]);
    else if (it.kind === 'lift') it.body.place([it.at[0], it.at[1] + 1 + it.off, it.at[2]]);
    else it.body.place(it.at3, [0, it.now, 0]);
  }
  function drop(id) {
    const it = all.get(id); if (!it) return;
    if (riding?.id === id) { riding = null; stepOut(it); }
    it.body?.remove(); all.delete(id);
  }
  /** Leaving a seat: stand on top of it, clear of the blocks that come back. */
  function stepOut(it) {
    const p = M.player; p.pos.y = it.at3[1] + (it.tall || 1) + 0.6; p.vel.set(0, 0, 0); p.prev.copy(p.pos); p.fallPeak = null;
  }

  api.net.on('machine', show);
  api.net.on('gone', drop);
  api.net.on('turn', ([id, angle, speed, target]) => { const it = all.get(id); if (it) { Object.assign(it, { angle, speed, target }); it.fix = true; } });
  api.net.on('lift', ([id, off, to, dir]) => { const it = all.get(id); if (it) { if (Math.abs(it.off - off) > 0.4) it.off = off; else it.off += (off - it.off) * 0.3; it.to = to; it.dir = dir; } });
  api.net.on('vehicle', ([id, x, y, z, yaw]) => { const it = all.get(id); if (it) { it.goal = [x, y, z]; it.goalYaw = yaw; } });

  // shafts, gears and millstones: each turns with the wheel it's joined to
  const geared = new Map();
  api.net.on('gears', list => {
    const keep = new Set();
    for (const [x, y, z, name, axis, wheel, sign] of list) {
      const k = `${x},${y},${z},${name},${axis}`; keep.add(k);
      let g = geared.get(k); if (!g) { g = { pos: [x + 0.5, y + 0.5, z + 0.5], i: 'xyz'.indexOf(axis), body: M.turned(GEAR[name], axis), a: 0 }; geared.set(k, g); }
      g.wheel = wheel; g.sign = sign;
    }
    for (const [k, g] of geared) if (!keep.has(k)) { g.body.remove(); geared.delete(k); }
  });
  function splash(it, dt) {           // where the water lands on a wheel: the side that's going down
    const p = M.player.pos, c = it.centre; if (!it.model || it.model === 'sails' || Math.abs(it.speed) < 0.08 || Math.hypot(p.x - c[0], p.z - c[2]) > 45) return;
    for (let k = 0; k < 3; k++) {
      if (Math.random() > 0.75) continue;
      const s = it.axis === 'x' ? Math.sign(it.speed) : -Math.sign(it.speed), low = Math.random() < 0.5, a = low ? -1.2 + Math.random() * 0.5 : -0.5 + Math.random() * 0.7;
      const h = s * Math.cos(a) * it.radius, w = (Math.random() - 0.5) * 1.6, y = c[1] + 0.5 + Math.sin(a) * it.radius, out = s * (Math.random() * 1.4 - 0.4), up = 0.8 + Math.random() * 1.6;
      if (it.axis === 'x') M.spray(c[0] + 0.5 + w, y, c[2] + 0.5 + h, (Math.random() - 0.5) * 1.2, up, out); else M.spray(c[0] + 0.5 + h, y, c[2] + 0.5 + w, out, up, (Math.random() - 0.5) * 1.2);
    }
  }

  const near = (a, b) => { let d = (b - a) % (2 * Math.PI); if (d > Math.PI) d -= 2 * Math.PI; if (d < -Math.PI) d += 2 * Math.PI; return d; };
  M.onTick(dt => {
    for (const it of all.values()) {
      if (!it.body) continue;
      if (it.kind === 'wheel') {
        it.speed += (it.target - it.speed) * 0.04; it.angle += it.speed * dt;
        it.turned ??= it.angle; it.turned += it.speed * dt;          // never jumps: small corrections are eased in
        it.turned += near(it.turned, it.angle) * 0.05;
      } else if (it.kind === 'lift') {
        if (it.dir && !it.held) { it.off += it.dir * LIFT_SPEED * dt; if ((it.to - it.off) * it.dir <= 0) it.off = it.to; }
      } else if (!(riding?.id === it.id && riding.seat === 0)) {
        for (let k = 0; k < 3; k++) it.at3[k] += (it.goal[k] - it.at3[k]) * 0.35;
        it.now += near(it.now, it.goalYaw) * 0.35;
      }
      pose(it);
      if (it.kind === 'wheel') splash(it, dt);
    }
    for (const g of geared.values()) { const w = g.wheel && all.get(g.wheel), r = [0, 0, 0]; if (w) g.a = (w.turned ?? 0) * g.sign; r[g.i] = g.a; g.body.place(g.pos, r); }
  });

  // ----- sitting in a cart or a boat -----
  const seatPos = (it, seat) => { const s = it.seats[seat] || [0, 0, 0], [x, z] = spin(s[0], s[2], it.now); return [it.at3[0] + x, it.at3[1] + s[1] + SEAT_EYE, it.at3[2] + z]; };
  let sent = 0;
  M.onRide((dt, input) => {
    const it = riding && all.get(riding.id); if (!it?.body) return false;
    if (input?.shift && performance.now() > outAt) { outAt = performance.now() + 1000; api.net.send('out'); }
    if (riding.seat === 0) steer(it, dt, input);
    const p = M.player, s = seatPos(it, riding.seat);
    p.pos.set(...s); p.vel.set(0, 0, 0); p.onGround = true; p.fallPeak = null; p.moving = false; p.inWater = p.headInWater = false; p.flying = false;
    return true;
  });
  function steer(it, dt, input) {
    const [hx, hz] = it.half, e = it.box ||= { pos: M.vec(0, 0, 0), vel: M.vec(0, 0, 0), hw: Math.min(hx, hz) - 0.05, h: Math.max(1, it.tall - 0.05), vy: 0 };
    e.pos.set(...it.at3);
    const go = input ? (input.f ? 1 : 0) - (input.b ? 1 : 0) : 0, turn = input ? (input.l ? 1 : 0) - (input.r ? 1 : 0) : 0;
    const wet = y => M.block(e.pos.x, y, e.pos.z) === 'water';
    const afloat = !it.land && (wet(e.pos.y) || wet(e.pos.y + 0.5) || wet(e.pos.y - 0.2));
    const top = it.land ? (go < 0 ? 3 : 8) : afloat ? (go < 0 ? 1.5 : 5) : 0;
    it.v += (go * top - it.v) * Math.min(1, dt * (go ? 1.2 : it.land ? 1.5 : 0.6));
    if (Math.abs(it.v) < 0.02 && !go) it.v = 0;
    const dyaw = turn * dt * 1.6 * Math.max(-1, Math.min(1, it.v / 2));
    it.now += dyaw; M.player.yaw += dyaw;
    const [fx, fz] = spin(...FACING[it.dir], it.now), dx = fx * it.v * dt, dz = fz * it.v * dt;
    // forward: over a step one block high if there's room, otherwise it stops
    const y0 = e.pos.y, x0 = e.pos.x, z0 = e.pos.z;
    const go2 = () => { const a = M.moveAxis(e, 0, dx), b = M.moveAxis(e, 2, dz); return a || b; };
    if (go2()) {
      let stuck = true;
      if (it.land) { e.pos.set(x0, y0, z0); if (!M.moveAxis(e, 1, 1.02) && !go2()) stuck = false; else { e.pos.set(x0, y0, z0); go2(); } }
      if (stuck) it.v *= 0.3;
    }
    if (it.land) {
      e.vy = Math.max(-20, e.vy - 28 * dt);
      if (M.moveAxis(e, 1, Math.max(-0.9, e.vy * dt))) e.vy = 0;
    } else {                                                        // a boat settles with its lowest layer in the water
      let s = Math.floor(e.pos.y + 1.2); while (s > e.pos.y - 3 && M.block(e.pos.x, s, e.pos.z) !== 'water') s--;
      const want = s;
      if (afloat || M.block(e.pos.x, s, e.pos.z) === 'water') M.moveAxis(e, 1, Math.max(-0.2, Math.min(0.2, want - e.pos.y)));
      else if (!M.moveAxis(e, 1, -0.2)) it.v *= 0.9;
    }
    it.at3 = [e.pos.x, e.pos.y, e.pos.z];
    if (++sent % 2 === 0) api.net.send('drive', { id: it.id, pos: it.at3.map(v => +v.toFixed(3)), yaw: +it.now.toFixed(4) });
  }

  // ----- right-clicking a machine that isn't blocks right now -----
  const hitBox = (o, d, b, max) => {
    let t0 = 0, t1 = max;
    for (let k = 0; k < 3; k++) {
      if (Math.abs(d[k]) < 1e-9) { if (o[k] < b[k] || o[k] > b[k + 3]) return null; continue; }
      let a = (b[k] - o[k]) / d[k], c = (b[k + 3] - o[k]) / d[k]; if (a > c) [a, c] = [c, a];
      t0 = Math.max(t0, a); t1 = Math.min(t1, c); if (t0 > t1) return null;
    }
    return t0;
  };
  M.onUse((eye, dir, max) => {
    if (riding) return true;
    for (const it of all.values()) {
      if (!it.body) continue;
      if (it.kind === 'lift') { if (it.body.worldBoxes().some(b => hitBox(eye, dir, b, max) !== null)) { api.net.send('use', { id: it.id }); return true; } }
      else if (it.kind === 'vehicle') {
        const [ox, oz] = spin(eye[0] - it.at3[0], eye[2] - it.at3[2], -it.now), [dx, dz] = spin(dir[0], dir[2], -it.now), o = [ox + 0.5, eye[1] - it.at3[1], oz + 0.5], d = [dx, dir[1], dz];
        const s = it.seats.findIndex(q => hitBox(o, d, [q[0], q[1], q[2], q[0] + 1, q[1] + 1, q[2] + 1], max) !== null);
        if (s >= 0 || it.blocks.some(q => hitBox(o, d, [q[0], q[1], q[2], q[0] + 1, q[1] + 1, q[2] + 1], max) !== null)) { api.net.send('use', { id: it.id, seat: Math.max(0, s) }); return true; }
      }
    }
    return false;
  });

  api.net.send('hello');
}
