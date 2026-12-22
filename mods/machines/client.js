// The browser half of the machines mod: draws the moving wheels, lifts and vehicles, and steers for whoever is driving.
// The server (mod.py) says what there is; between its messages everything moves on here by the same rules.
const LIFT_SPEED = 2.5, SEAT_EYE = 0.25;          // blocks per second (as in mod.py); how high a rider's feet are in a seat
const FACING = [[0, -1], [1, 0], [0, 1], [-1, 0]];

export default function setup(api) {
  const M = api.machines, all = new Map();
  let riding = null, outAt = 0;                    // { id, seat }
  const spin = (x, z, yaw) => [x * Math.cos(yaw) + z * Math.sin(yaw), -x * Math.sin(yaw) + z * Math.cos(yaw)];

  function show(m) {
    const old = all.get(m.id);
    if (old?.body && (!m.blocks || old.count !== m.blocks.length || old.kind !== m.kind)) { old.body.remove(); old.body = null; }
    const it = Object.assign(old || {}, m);
    if (m.blocks && !it.body) {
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
    }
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
