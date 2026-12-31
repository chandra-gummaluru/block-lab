// Work for two (mod.py): the thing two people carry, drawn between them, and the log that goes on the long saw.
export default function setup(api) {
  const M = api.machines;
  const loads = new Map(); // id -> { who, body }

  api.net.on('load', ({ id, block, who }) => {
    loads.get(id)?.body.remove();
    loads.delete(id);
    if (block) loads.set(id, { who, body: M.body([[0, 0, 0, block, 0]], { pivot: [0.5, 0, 0.5] }) });
    M.burden([...loads.values()].some(l => l.who.includes(M.me())) ? 0.5 : 1);
  });

  M.onFrame(() => {
    for (const { who, body } of loads.values()) {
      const [a, b] = who.map(id => (id === M.me() ? M.player.pos : M.others().find(o => o.id === id)?.pos));
      if (!a || !b) continue;
      body.place(
        [(a.x + b.x) / 2, Math.min(a.y, b.y) + 0.65, (a.z + b.z) / 2],
        [0, Math.atan2(b.x - a.x, b.z - a.z), 0],
      );
    }
  });

  // ----- the forge: what's in the hand goes in the fire, or hammers -----
  const STEEL = /^(iron|steel|bronze|copper)_(pickaxe|axe|shovel|hoe|sword|spear|knife|scythe|shears|sickle)$/;
  api.onBlock(({ x, y, z, block, item }) => {
    if (!/^together:forge/.test(block) || !item) return false;
    const at = [x, y, z];
    if (item === 'together:hammer') {
      api.net.send('strike', { at });
      return true;
    }
    if (item !== 'iron_ingot' && !STEEL.test(item)) return false;
    const free = api.mode() !== 'survival';
    const coal = free || api.count('coal') > 0;
    if (!coal) {
      api.toast('The forge needs a piece of coal too');
      return true;
    }
    const s = api.takeHeld(item === 'iron_ingot' ? 4 : 1);
    if (!s) return true;
    if (!free) api.take('coal', 1);
    api.net.send('forge', { at, item, count: s.count, dur: s.dur, coal });
    return true;
  });

  // ----- the winch: its rope, whoever hangs on it, and the crank -----
  const winches = new Map(); // id -> { at, len, goal, top, who, go, n, body, loop }
  let shift = false;
  let asked = 0;
  api.net.on('winch', m => {
    let w = winches.get(m.id);
    if (m.len === null || m.len === undefined) {
      w?.body?.remove();
      w?.loop.remove();
      w?.arm.remove();
      winches.delete(m.id);
      return;
    }
    if (!w) {
      w = { len: m.len, n: -1, loop: M.body([[0, 0, 0, 'together:rope_loop', 0]], { pivot: [0.5, 0, 0.5] }) };
      w.arm = M.body([[0, 0, 0, 'together:winch_arm', 0]], { pivot: [0.5, 0, 0.5] });
      w.arm.place(m.top, [0, (-m.dir * Math.PI) / 2, 0]);
      winches.set(m.id, w);
    }
    Object.assign(w, { at: m.id.split(',').map(Number), goal: m.len, top: m.top, who: m.who, go: m.go });
  });
  api.net.on('stand', ([x, y, z]) => {
    const w = hanging();
    if (w) w.who = null;
    M.player.pos.set(x, y, z);
    M.player.fallPeak = null;
  });
  const hanging = () => [...winches.values()].find(w => w.who === M.me());
  M.onTick(() => {
    for (const w of winches.values()) {
      w.len += (w.goal - w.len) * 0.35;
      const n = Math.max(1, Math.ceil(w.len - 0.15));
      if (n !== w.n) {
        w.body?.remove();
        w.body = M.body(
          Array.from({ length: n }, (_, k) => [0, k, 0, 'together:rope_piece', 0]),
          { pivot: [0.5, 0, 0.5] },
        );
        w.n = n;
      }
      const [x, y, z] = w.top;
      w.loop.place([x, y - w.len, z], [0, 0, 0]);
      w.body.place([x, y + 0.85 - n, z], [0, 0, 0]);
    }
  });
  M.onRide((dt, input) => {
    const was = shift;
    shift = !!input?.shift;
    const w = hanging();
    if (!w) return false;
    if (shift && !was) api.net.send('winch', { at: w.at, op: 'off' });
    const way = input?.f || input?.jump ? 1 : input?.b ? -1 : 0;
    if (way && performance.now() > asked) {
      asked = performance.now() + 150;
      api.net.send('winch', { at: w.at, op: 'climb', way });
    }
    const p = M.player;
    p.pos.set(w.top[0], w.top[1] - w.len + 0.06, w.top[2]);
    p.vel.set(0, 0, 0);
    p.onGround = true;
    p.fallPeak = null;
    p.moving = p.flying = false;
    return true;
  });
  M.onUse((eye, dir, max) => {
    if (hanging()) return false;
    for (const w of winches.values()) {
      if (w.who) continue;
      const o = [w.top[0] - eye[0], w.top[1] - w.len + 0.6 - eye[1], w.top[2] - eye[2]];
      const along = o[0] * dir[0] + o[1] * dir[1] + o[2] * dir[2];
      if (along < 0 || along > max + 0.1 || Math.hypot(...o.map((v, k) => v - dir[k] * along)) > 0.6) continue;
      api.net.send('winch', { at: w.at, op: 'hang' });
      return true;
    }
    const t = api.target();
    if (t?.block !== 'together:winch') return false;
    api.net.send('winch', { at: [t.x, t.y, t.z], op: 'turn', way: shift ? 1 : -1 });
    return true;
  });

  // ----- the big fish -----
  M.onBigFish((op, at) => api.net.send('fish', { op, at }));
  api.net.on('fish_off', () => M.fishOff());
  api.onUse('together:landing_net', () => {
    api.net.send('net');
    return true;
  });

  const LOG = /(^|_)log$/;
  api.onBlock(({ x, y, z, block, item }) => {
    if (block !== 'together:saw' || !item || !LOG.test(item)) return false;
    if (api.mode() === 'survival' && !api.take(item, 1)) return false;
    api.net.send('log', { at: [x, y, z], log: item });
    return true;
  });

  api.key(
    'KeyG',
    () => {
      const t = api.target();
      api.net.send('grab', { at: t ? [t.x, t.y, t.z] : null });
    },
    'Lift something heavy with somebody, or put it down',
  );
  api.net.send('hello');
}
