// Rails: draws the carts (mod.py moves them), and carries whoever sits in one.
export default function setup(api) {
  const M = api.machines;
  const carts = new Map(); // id -> { kind, at, goal, yaw, want, v, who, body, more }
  let mine = null; // { id, seat }
  let outAt = 0;
  let pumped = false;

  const block = n => [[0, 0, 0, `rails:${n}`, 0]];
  const turn = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));

  function drop(id) {
    const c = carts.get(id);
    c?.body.remove();
    for (const b of Object.values(c?.more || {})) b.remove();
    carts.delete(id);
  }

  api.net.on('cart', m => {
    if (!m.kind) {
      drop(m.id);
      if (mine?.id === m.id) mine = null;
      return;
    }
    let c = carts.get(m.id);
    if (!c) {
      c = { kind: m.kind, at: [...m.at], yaw: m.yaw, more: {}, tilt: 0 };
      c.body = M.body(block(`${m.kind}_body`), { pivot: [0.5, 0, 0.5] });
      if (m.kind === 'handcar') c.more.lever = M.body(block('lever'), { pivot: [0.5, 0.5, 0.5] });
      carts.set(m.id, c);
    }
    if (m.load && !c.more.load) c.more.load = M.body(block('load'), { pivot: [0.5, 0, 0.5] });
    if (!m.load && c.more.load) {
      c.more.load.remove();
      delete c.more.load;
    }
    Object.assign(c, { goal: m.at, want: m.yaw, v: m.v, who: m.who, pump: m.pump });
    const seat = Object.entries(m.who).find(([, id]) => id === M.me());
    if (seat) {
      if (!mine) outAt = performance.now() + 500;
      mine = { id: m.id, seat: +seat[0] };
    } else if (mine?.id === m.id) mine = null;
  });
  api.net.on('off', () => {
    mine = null;
  });

  M.onTick(dt => {
    for (const c of carts.values()) {
      // it runs on by itself between two messages, and slides over to where it should be
      const go = c.v * dt;
      c.goal = [c.goal[0] - Math.sin(c.want) * go, c.goal[1], c.goal[2] - Math.cos(c.want) * go];
      for (let k = 0; k < 3; k++) c.at[k] += (c.goal[k] - c.at[k]) * 0.4;
      c.yaw += turn(c.yaw, c.want) * 0.35;
      const at = [c.at[0], c.at[1] + 0.12, c.at[2]];
      c.body.place(at, [0, c.yaw, 0]);
      c.more.load?.place(at, [0, c.yaw, 0]);
      if (c.more.lever) {
        c.tilt += ((c.pump ? 0.45 : -0.45) - c.tilt) * 0.3;
        c.more.lever.place([at[0], at[1] + 0.85, at[2]], [c.tilt, c.yaw, 0]);
      }
    }
  });

  M.onRide((dt, input) => {
    const c = mine && carts.get(mine.id);
    if (!c) return false;
    if (input?.shift && performance.now() > outAt) {
      outAt = performance.now() + 800;
      api.net.send('out');
    }
    if (input?.jump && !pumped) api.net.send('pump');
    pumped = !!input?.jump;
    const p = M.player;
    // on a handcar one stands at each end
    const back = c.kind === 'cart' ? 0 : mine.seat ? -0.36 : 0.36;
    p.pos.set(
      c.at[0] + Math.sin(c.yaw) * back,
      c.at[1] + (c.kind === 'cart' ? 0.1 : 0.5),
      c.at[2] + Math.cos(c.yaw) * back,
    );
    p.vel.set(0, 0, 0);
    p.onGround = true;
    p.fallPeak = null;
    p.moving = p.inWater = p.headInWater = p.flying = false;
    return true;
  });

  /** The cart somebody looks at, within reach. */
  function aimed(eye, dir, max) {
    let best = null;
    for (const [id, c] of carts) {
      const o = [c.at[0] - eye[0], c.at[1] + 0.5 - eye[1], c.at[2] - eye[2]];
      const along = o[0] * dir[0] + o[1] * dir[1] + o[2] * dir[2];
      if (along < 0 || along > max + 0.4) continue;
      const off = Math.hypot(...o.map((v, k) => v - dir[k] * along));
      if (off < 0.62 && (!best || along < best.along)) best = { id, along };
    }
    return best;
  }
  M.onUse((eye, dir, max) => {
    if (mine) return true;
    const c = aimed(eye, dir, max);
    if (!c) return false;
    api.net.send('use', { id: c.id });
    return true;
  });
  M.onHit((eye, dir, max) => {
    const c = !mine && aimed(eye, dir, max);
    if (!c) return false;
    api.net.send('hit', { id: c.id });
    return true;
  });

  api.onBlock(({ x, y, z, block: b, item }) => {
    const kind = { 'rails:cart': 'cart', 'rails:handcar': 'handcar' }[item];
    if (!kind || !b.startsWith('rails:')) return false;
    if (api.mode() === 'survival' && !api.take(item, 1)) return false;
    api.net.send('put', { at: [x, y, z], kind });
    return true;
  });
  api.net.send('hello');
}
