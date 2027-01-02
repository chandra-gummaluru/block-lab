// Electricity and circuits in the tutorial, where no server minds the world: the browser works them out itself, by
// the same rules (blocklab/builtin/circuits and power). Only the parts that are in it (mods.py: TUTORIAL), on the floor, a wall or a ceiling.
import { G } from './state.js';
import { B, BLOCKS, getBlock, getMeta, hooks, mountTurn, setBlock, setCause } from './engine.js';
import { on as when } from './scripting.js';
import { startAlone } from './mods.js';
import { addItem } from './inventory.js';

const SIX = [
  [1, 0, 0],
  [-1, 0, 0],
  [0, 1, 0],
  [0, -1, 0],
  [0, 0, 1],
  [0, 0, -1],
];
const D4 = [
  [0, -1],
  [1, 0],
  [0, 1],
  [-1, 0],
];
// a bit of a wire's meta for each of its sides, as if it lay on the floor: is it joined to the wire there
const LAID = [
  [[0, 0, -1], 1],
  [[1, 0, 0], 2],
  [[0, 0, 1], 32],
  [[-1, 0, 0], 64],
  [[0, 1, 0], 128],
];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const neg = v => v.map(x => -x + 0);
const key = p => p.join();
const at = k => k.split(',').map(Number);
const nameAt = p => BLOCKS[getBlock(...p)]?.name || '';
/** Its name without how it looks now: power:wire_on is a power:wire. */
const base = n => n.replace(/_on$/, '').replace(/^(outpost:dial)_\d+$/, '$1');
const fixed = m => (m >> 2) & 7;

/** Which way one of a part's own sides points. */
function side(s, meta) {
  const f = D4[meta & 3];
  const r = D4[((meta & 3) + 1) & 3];
  const v = {
    front: [f[0], 0, f[1]],
    back: [-f[0], 0, -f[1]],
    right: [r[0], 0, r[1]],
    left: [-r[0], 0, -r[1]],
    up: [0, 1, 0],
    down: [0, -1, 0],
  }[s];
  return mountTurn(fixed(meta), v).map(x => x + 0);
}

const sides = m => LAID.map(([v, b]) => [mountTurn(fixed(m), v).map(x => x + 0), b]);
const bitFor = (p, d) => sides(getMeta(...p)).find(([v]) => key(v) === key(d))?.[1] || 0;
const isWire = p => base(nameAt(p)) === 'power:wire';
const isOver = p => nameAt(p).startsWith('circuits:cross');
const joinedTo = p =>
  isWire(p)
    ? sides(getMeta(...p))
        .filter(([, b]) => getMeta(...p) & b)
        .map(([v]) => v)
    : [];

// what each part has: its pins [side, 'in' or 'out', which of its blocks], its other blocks, and what it puts out.
// needs: it does nothing without electricity
const PARTS = {
  'circuits:switch': { pins: [[['front', 'down'], 'out', 0]], out: c => [[c.name.endsWith('_on') ? 1 : 0, 1]] },
  'outpost:dial': { pins: [[['front', 'down'], 'out', 0]], out: c => [[+c.name.split('_')[1] || 0, 3]] },
  'circuits:lamp': { pins: [[['back', 'down'], 'in', 0]] },
  'power:light': { pins: [[['back', 'down'], 'in', 0]], needs: true },
  'circuits:pin_in': { pins: [[['front'], 'out', 0]], out: c => [[state.params[c.key]?.v ? 1 : 0, 1]] },
  'circuits:pin_out': { pins: [[['back'], 'in', 0]] },
  'power:not': {
    pins: [
      [['back'], 'in', 0],
      [['front'], 'out', 0],
    ],
    needs: true,
    out: (c, [a]) => [[~a[0] & ((1 << a[1]) - 1), a[1]]],
  },
  'power:and': {
    rest: ['power:and_b'],
    pins: [
      [['back'], 'in', 0],
      [['back'], 'in', 1],
      [['front'], 'out', 0],
    ],
    needs: true,
    out: (c, [a, b]) => [[a[0] & b[0], Math.max(a[1], b[1])]],
  },
  'power:dff': {
    rest: ['power:dff_b'],
    pins: [
      [['back'], 'in', 0],
      [['back'], 'in', 1],
      [['front'], 'out', 0],
    ],
    needs: true,
    out: c => [state.held[c.key]?.q || [0, 1]],
    // once everything's settled: does it take in something new
    clock: (c, [d, clk]) => {
      const s = (state.held[c.key] ||= { q: [0, 1], clk: 1 });
      const was = s.q;
      if (clk[0] & 1 && !s.clk) s.q = d;
      s.clk = clk[0] & 1;
      return s.q.join() !== was.join();
    },
  },
};
const REST = new Map(Object.entries(PARTS).flatMap(([n, p]) => (p.rest || []).map(r => [r, n])));

const fresh = () => ({
  params: {}, // where a pin is -> its name, how many bits it has, and what it says
  held: {}, // where a flip-flop is -> what it holds
  chips: {}, // a chip's name -> { ins, outs, table: what it puts out for each of what can come in }
  chipAt: {}, // where a chip is -> its name
  fire: {}, // where a generator is -> how many seconds its coal will last
  last: null, // the wire they laid last
  hand: null, // the chip they've made
});
let state = fresh();
let board = null; // what's built, worked out again when something changes
let dirty = true;
let tell = () => {};

const spots = new Set(); // every block of a circuit there is
const OURS = /^(power|circuits|outpost):/;

/** Every part, and the wires between them. */
function build() {
  const up = new Map();
  const find = a => {
    while (up.get(a) !== a) a = up.get(a);
    return a;
  };
  const node = k => (up.has(k) || up.set(k, k), k);
  const join = (a, b) => up.set(find(node(a)), find(node(b)));
  const ports = new Map(); // place and side -> { node, out }
  const parts = [];
  const cable = [];
  for (const k of spots) {
    const p = at(k);
    const name = nameAt(p);
    if (!OURS.test(name)) {
      spots.delete(k);
      continue;
    }
    const meta = getMeta(...p);
    const b = base(name);
    if (b === 'power:wire') node(k);
    else if (isOver(p)) {
      node(`${k} ns`);
      node(`${k} ew`);
    } else if (b === 'power:cable') cable.push(p);
    else {
      const row = n =>
        Array.from({ length: n }, (_, i) =>
          add(
            p,
            side('right', meta).map(v => v * i),
          ),
        );
      let def = PARTS[b];
      let segs = [p];
      if (def) {
        segs = row(1 + (def.rest || []).length);
        if (segs.slice(1).some((s, i) => base(nameAt(s)) !== def.rest[i])) continue;
      } else if (/^circuits:splitter(_\d)?$/.test(b)) {
        const n = b === 'circuits:splitter' ? 2 : +b.slice(-1);
        segs = row(n);
        if (segs.slice(1).some((s, i) => nameAt(s) !== `circuits:splitter_bit${n - 2 - i}`)) continue;
        def = {
          pins: [[['back'], 'in', 0], ...segs.map((_, i) => [['front'], 'out', i])],
          out: (c, [a]) => segs.map((_, i) => [(a[0] >> (n - 1 - i)) & 1, 1]),
        };
      } else if (b === 'circuits:chip' && state.chipAt[k]) {
        const chip = state.chips[state.chipAt[k]];
        segs = row(Math.max(chip.ins.length, chip.outs.length));
        def = {
          needs: true,
          pins: [...chip.ins.map((_, i) => [['back'], 'in', i]), ...chip.outs.map((_, i) => [['front'], 'out', i])],
          out: (c, ins) => chip.table[ins.reduce((n, v, i) => n | ((v[0] & 1) << i), 0)].map(v => [v, 1]),
        };
      } else continue;
      const c = { key: k, pos: p, name, base: b, def, segs, meta, ins: [], outs: [] };
      for (const [i, [ways, dir, seg]] of def.pins.entries()) {
        const n = node(`${k} pin ${i}`);
        c[dir === 'in' ? 'ins' : 'outs'].push(n);
        for (const w of ways) ports.set(`${key(segs[seg])} ${key(side(w, meta))}`, { node: n, out: dir === 'out' });
      }
      parts.push(c);
    }
  }
  const axis = (p, d) => {
    // which of a crossing's two wires ends on this side
    const m = fixed(getMeta(...p));
    if ([-1, 1].some(z => key(mountTurn(m, [0, 0, z]).map(x => x + 0)) === key(d))) return 'ns';
    return [-1, 1].some(x => key(mountTurn(m, [x, 0, 0]).map(v => v + 0)) === key(d)) ? 'ew' : '';
  };
  for (const k of spots) {
    const p = at(k);
    if (isWire(p))
      for (const d of joinedTo(p)) {
        const q = add(p, d);
        if (isWire(q) && joinedTo(q).some(e => key(e) === key(neg(d)))) join(k, key(q));
        else if (isOver(q) && axis(q, neg(d))) join(k, `${key(q)} ${axis(q, neg(d))}`);
      }
    if (isOver(p))
      for (const d of SIX) {
        const q = add(p, d);
        if (axis(p, d) && isOver(q) && axis(q, neg(d))) join(`${k} ${axis(p, d)}`, `${key(q)} ${axis(q, neg(d))}`);
      }
  }
  for (const [where, a] of ports) {
    const [k, d] = where.split(' ');
    const way = at(d);
    const q = add(at(k), way);
    if (isWire(q)) join(a.node, key(q));
    else if (isOver(q) && axis(q, neg(way))) join(a.node, `${key(q)} ${axis(q, neg(way))}`);
    else {
      const b = ports.get(`${key(q)} ${key(neg(way))}`);
      if (b && b.out !== a.out) join(a.node, b.node);
    }
  }
  board = { parts, cable, net: k => (up.has(k) ? find(k) : null), ports };
  dirty = false;
}

/** What has electricity: everything that cable, or a part that lets it through, joins to a generator that's burning. */
function electricity(dt) {
  const fed = new Set();
  for (const k of spots) {
    const p = at(k);
    if (base(nameAt(p)) !== 'power:generator') continue;
    const near = feeds(p);
    let left = state.fire[k] || 0;
    if (left <= 0 && near.length && hooks.burnCoal?.(p)) left = 600;
    const lit = left > 0;
    state.fire[k] = Math.max(0, left - (near.length ? dt : 0));
    show(p, lit && near.length ? 'power:generator_on' : 'power:generator');
    if (!lit) continue;
    const todo = [...near];
    while (todo.length) {
      const q = todo.pop();
      if (fed.has(key(q))) continue;
      fed.add(key(q));
      if (base(nameAt(q)) !== 'power:generator') todo.push(...feeds(q));
    }
  }
  return fed;
}

const feedsOn = (p, d) => {
  const def = BLOCKS[getBlock(...p)];
  if (def.group === 'power') return true;
  return Array.isArray(def.feeds) && def.feeds.some(s => key(side(s, def.facing ? getMeta(...p) : 0)) === key(d));
};
/** What a cable or a part is joined to for its electricity. */
const feeds = p => {
  const near = SIX.filter(d => feedsOn(p, d) && feedsOn(add(p, d), neg(d))).map(d => add(p, d));
  // and straight through a gate, which is two blocks wide
  const n = base(nameAt(p));
  const right = side('right', getMeta(...p));
  if (PARTS[n]?.rest) near.push(add(p, right));
  else if (REST.has(n)) near.push(add(p, neg(right)));
  return near;
};

function show(p, name) {
  const now = nameAt(p);
  if (now !== name && B[name]) setBlock(...p, B[name], getMeta(...p));
}

/** Work out what every wire carries. Parts pass on what they get until nothing changes any more. */
function run(fed, only = null) {
  const val = new Map();
  const read = n => val.get(board.net(n)) || [0, 1];
  for (let round = 0; round < 60; round++) {
    const next = new Map();
    for (const c of board.parts) {
      if (!c.def.out) continue;
      c.name = nameAt(c.pos);
      c.fed = !c.def.needs || c.segs.some(s => fed.has(key(s)));
      const out = c.fed ? (only?.(c) ?? c.def.out(c, c.ins.map(read))) : c.outs.map(() => [0, 1]);
      if (!c.fed) delete state.held[c.key];
      c.outs.forEach((n, i) => {
        const net = board.net(n);
        const had = next.get(net);
        next.set(net, had ? [had[0] | out[i][0], Math.max(had[1], out[i][1])] : out[i]);
      });
    }
    const same = next.size === val.size && [...next].every(([n, v]) => val.get(n)?.join() === v.join());
    val.clear();
    for (const [n, v] of next) val.set(n, v);
    if (!same) continue;
    const ready = board.parts.filter(c => c.def.clock && c.fed).map(c => [c, c.ins.map(read)]);
    if (!ready.map(([c, ins]) => c.def.clock(c, ins)).some(Boolean)) break;
  }
  return read;
}

let read = () => [0, 1];
let fed = new Set();

function tick(dt) {
  if (!spots.size) return;
  if (dirty) build();
  fed = electricity(dt);
  read = run(fed);
  for (const k of spots) {
    const p = at(k);
    const b = base(nameAt(p));
    if (b === 'power:wire') show(p, read(k)[0] ? 'power:wire_on' : b);
    else if (b === 'power:cable') show(p, fed.has(k) ? 'power:cable_on' : b);
    else if (isOver(p)) {
      const [a, c] = ['ns', 'ew'].map(x => read(`${k} ${x}`)[0]);
      show(p, a && c ? 'circuits:cross_on' : a ? 'circuits:cross_ns' : c ? 'circuits:cross_ew' : 'circuits:cross');
    }
  }
  for (const c of board.parts) {
    const on = c.ins.length && read(c.ins[0])[0];
    if (c.base === 'circuits:lamp') show(c.pos, on ? 'circuits:lamp_on' : c.base);
    else if (c.base === 'power:light') show(c.pos, on && c.segs.some(s => fed.has(key(s))) ? 'power:light_on' : c.base);
    else if (/^power:(not|and|dff)$/.test(c.base)) {
      const live = c.segs.some(s => fed.has(key(s)));
      c.segs.forEach((s, i) => show(s, `${i ? c.def.rest[i - 1] : c.base}${live ? '_on' : ''}`));
    }
  }
}

// ----- laying wire, and putting parts down and taking them out -----
function turn(p, d, on) {
  if (!isWire(p)) return;
  const b = bitFor(p, d);
  const m = getMeta(...p);
  if (b && !!(m & b) !== on) setBlock(...p, getBlock(...p), m ^ b);
}

/** Join two wires side by side, or take them apart. */
export function solder(a, b, on = true) {
  const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
  turn(a, d, on);
  turn(b, neg(d), on);
  dirty = true;
}

export const soldered = (a, b) => {
  const d = key([b[0] - a[0], b[1] - a[1], b[2] - a[2]]);
  return joinedTo(a).some(v => key(v) === d) && joinedTo(b).some(v => key(neg(v)) === d);
};

/** These are one length of wire, one piece after another. */
export function length(places) {
  places.forEach((p, i) => i && isWire(p) && isWire(places[i - 1]) && solder(places[i - 1], p));
}

when('blockChange', e => {
  if (!G.away) return;
  const p = [e.x, e.y, e.z];
  const k = key(p);
  if (!OURS.test(e.to) && !OURS.test(e.from)) return;
  if (OURS.test(e.to)) spots.add(k);
  dirty = true;
  if (base(e.from) === base(e.to) || e.cause !== 'player') return;
  const meta = getMeta(...p);
  const right = side('right', meta);
  const to = base(e.to);
  const beside = (q, name) => !getBlock(...q) && setBlock(...q, B[name], meta);
  // what was there goes, the whole of it
  if (OURS.test(e.from)) {
    const was = base(e.from);
    for (const d of SIX) turn(add(p, d), neg(d), false);
    const other = PARTS[was]?.rest?.[0] || REST.get(was);
    if (other) for (const d of SIX) if (base(nameAt(add(p, d))) === other) setBlock(...add(p, d), 0);
    if (was === 'circuits:chip') for (const d of SIX) if (nameAt(add(p, d)) === was) setBlock(...add(p, d), 0);
    delete state.params[k];
    delete state.chipAt[k];
    delete state.held[k];
  }
  setCause('script');
  if (to === 'power:wire') {
    const last = state.last && at(state.last);
    const d = last && SIX.find(v => key(add(p, v)) === state.last);
    if (d && isWire(last) && joinedTo(last).length < 2) solder(p, last);
    state.last = k;
  } else if (PARTS[to]?.rest) beside(add(p, right), PARTS[to].rest[0]);
  else if (to === 'circuits:chip' && state.hand) {
    const chip = state.chips[state.hand];
    state.chipAt[k] = state.hand;
    for (let i = 1; i < Math.max(chip.ins.length, chip.outs.length); i++) {
      const q = add(
        p,
        right.map(v => v * i),
      );
      if (!getBlock(...q)) setBlock(...q, B['circuits:chip'], meta | (i << 2));
    }
  } else if (to.startsWith('circuits:splitter')) row(p, meta);
});

/** Splitters side by side are one: the first says how many, and the others which bit they are. */
function row(p, meta) {
  const r = side('right', meta);
  const mine = q => nameAt(q).startsWith('circuits:splitter') && getMeta(...q) === meta;
  let q = p;
  while (mine(add(q, neg(r)))) q = add(q, neg(r));
  const all = [];
  for (; mine(q) && all.length < 4; q = add(q, r)) all.push(q);
  const n = all.length;
  all.forEach((s, i) =>
    setBlock(...s, B[i ? `circuits:splitter_bit${n - 1 - i}` : `circuits:splitter${n === 2 ? '' : `_${n}`}`], meta),
  );
}
export const lineUp = row;

// ----- using them: what the server does in any other world -----
hooks.usePart = (x, y, z) => {
  const p = [x, y, z];
  const n = nameAt(p);
  const m = getMeta(...p);
  if (/^circuits:switch/.test(n)) setBlock(...p, B[n.endsWith('_on') ? 'circuits:switch' : 'circuits:switch_on'], m);
  else if (/^outpost:dial/.test(n)) {
    const k = ((+n.split('_')[1] || 0) + 1) % 8;
    setBlock(...p, B[k ? `outpost:dial_${k}` : 'outpost:dial'], m);
  } else if (n === 'circuits:pin_in') {
    const s = (state.params[key(p)] ||= {});
    s.v = s.v ? 0 : 1;
  } else if (n === 'circuits:chipper') chipper(p);
  hooks.did?.('use');
  tick(0);
};

const says = ([v, w]) => (w === 1 ? String(v) : `${v.toString(2).padStart(w, '0')} (= ${v}) · ${w} bits`);

/** What the panel says about a block. */
function about(p) {
  const k = key(p);
  const n = nameAt(p);
  if (!OURS.test(n) || /generator|chipper|cable/.test(n)) return null;
  const title = BLOCKS[getBlock(...p)].display.replace(/ \(.*/, '');
  if (isWire(p)) return [title, `Value: ${says(read(k))}`];
  if (isOver(p)) return [title, `One wire: ${says(read(`${k} ns`))}`, `The other: ${says(read(`${k} ew`))}`];
  const c = board?.parts.find(c => c.segs.some(s => key(s) === k));
  if (!c) return [title, '(not connected)'];
  const own = c.base === 'circuits:chip' ? `Chip: ${state.chipAt[c.key]}` : title;
  const pin = state.params[c.key]?.name;
  return [
    pin ? `${own} "${pin}"` : own,
    ...(c.def.needs && !c.segs.some(s => fed.has(key(s))) ? ['No power'] : []),
    ...c.ins.map((i, j) => `Input${c.ins.length > 1 ? ` ${'ab'[j] || j + 1}` : ''}: ${says(read(i))}`),
    ...c.outs.map((o, j) => `Output${c.outs.length > 1 ? ` ${c.outs.length - 1 - j}` : ''}: ${says(read(o))}`),
  ];
}

const NAME = /^[a-z][a-z0-9_]{0,31}$/;
let form = null; // what to do with the answer to the form that's open
const ask = (spec, then) => {
  form = then;
  tell('ask', { ...spec, id: 1 });
};

function settingsOf(p) {
  const n = nameAt(p);
  if (!/^circuits:pin_/.test(n)) return;
  const s = state.params[key(p)] || {};
  ask(
    {
      title: n === 'circuits:pin_in' ? 'Input pin' : 'Output pin',
      fields: [{ name: 'name', label: 'Name', value: s.name || '', placeholder: 'e.g. a' }],
      buttons: ['Save', 'Cancel'],
    },
    v => {
      const name = String(v.name || '')
        .trim()
        .toLowerCase();
      if (!NAME.test(name))
        return hooks.toast('A name uses lowercase letters, digits and _, and starts with a letter.');
      state.params[key(p)] = { ...s, name };
    },
  );
}

/** Make the circuit that touches a Circuit Chipper into a chip. */
function chipper(p) {
  build();
  // everything that's joined to it, by wire or side by side
  const near = new Set();
  const todo = SIX.map(d => key(add(p, d)));
  while (todo.length) {
    const k = todo.pop();
    if (near.has(k) || !spots.has(k) || /cable|generator|chipper/.test(nameAt(at(k)))) continue;
    near.add(k);
    for (const c of board.parts) if (c.segs.some(s => key(s) === k)) todo.push(...c.segs.map(key));
    todo.push(...SIX.map(d => key(add(at(k), d))));
  }
  const mine = board.parts.filter(c => near.has(c.key));
  const of = kind =>
    mine
      .filter(c => c.base === `circuits:pin_${kind}`)
      .map(c => ({ c, name: state.params[c.key]?.name || '' }))
      .sort((a, b) => (a.name < b.name ? -1 : 1));
  const [ins, outs] = [of('in'), of('out')];
  const title = 'Circuit Chipper';
  const why = !mine.length
    ? 'No circuit is touching it.'
    : !ins.length || !outs.length
      ? 'A chip needs input and output pins.'
      : [...ins, ...outs].some(x => !x.name)
        ? 'Every pin needs a name: look at it and press R.'
        : new Set([...ins, ...outs].map(x => x.name)).size < ins.length + outs.length
          ? 'Two pins have the same name.'
          : mine.some(c => /switch|dial|light|lamp/.test(c.base))
            ? "A switch or a light can't go inside a chip. Use pins."
            : '';
  if (why) return ask({ title, lines: [why], buttons: ['OK'] }, () => {});
  ask(
    {
      title,
      lines: [`Inputs: ${ins.map(x => x.name).join(', ')}`, `Outputs: ${outs.map(x => x.name).join(', ')}`],
      fields: [{ name: 'name', label: 'Name', placeholder: 'e.g. both' }],
      buttons: ['Make a chip', 'Cancel'],
    },
    v => {
      const name = String(v.name || '')
        .trim()
        .toLowerCase();
      if (!NAME.test(name))
        return hooks.toast('A name uses lowercase letters, digits and _, and starts with a letter.');
      state.chips[name] = design(ins, outs);
      state.hand = name;
      addItem('circuits:chip', 1);
      hooks.did?.('chip');
    },
  );
}

/** What a circuit puts out for everything that can come in. */
function design(ins, outs) {
  const all = { has: () => true };
  const table = [];
  for (let n = 0; n < 1 << ins.length; n++) {
    const of = new Map(ins.map((x, i) => [x.c.key, (n >> i) & 1]));
    const r = run(all, c => (of.has(c.key) ? [[of.get(c.key), 1]] : undefined));
    table.push(outs.map(x => r(x.c.ins[0])[0] & 1));
  }
  return { ins: ins.map(x => x.name), outs: outs.map(x => x.name), table };
}

/** A design made without being asked for, and the chip: for a step that does itself. */
export function makeChip(name, ins, outs) {
  build();
  const pick = all => all.map(p => ({ c: board.parts.find(c => c.key === key(p)), name: state.params[key(p)]?.name }));
  state.chips[name] = design(pick(ins), pick(outs));
  state.hand = name;
}

/** The server's side of what the circuits' and the electricity's own screens send. */
hooks.workshop = async () => {
  const other = await startAlone(
    'power',
    (type, d) => {
      const p = d?.at;
      if (type === 'solder' && isWire(p)) {
        const hit = [0, 1, 2].map(i => d.point[i] - p[i] - 0.5);
        const ways = sides(getMeta(...p))
          .map(([v]) => v)
          .filter(v => isWire(add(p, v)));
        if (!ways.length) return hooks.toast('No other wire touches it');
        const aim = v => v.reduce((n, x, i) => n + x * hit[i], 0);
        const apart = ways.filter(v => !soldered(p, add(p, v)));
        let best = ways.reduce((a, b) => (aim(b) > aim(a) ? b : a));
        if (aim(best) < 0.15 && apart.length === 1) [best] = apart;
        const on = !soldered(p, add(p, best));
        solder(p, add(p, best), on);
        hooks.toast(on ? 'Soldered' : 'Taken apart');
        hooks.did?.('solder');
      } else if (type === 'solder' && isOver(p)) {
        setBlock(...p, B['power:wire'], getMeta(...p) & 28);
        for (const [v] of sides(getMeta(...p))) if (isWire(add(p, v))) solder(p, add(p, v));
      } else if (type === 'across' && isWire(p) && p) {
        const ends = joinedTo(p);
        setBlock(...p, B['circuits:cross'], getMeta(...p) & 28);
        for (const v of SIX)
          if (isWire(add(p, v)) && (ends.some(e => key(e) === key(v)) || state.last === key(add(p, v))))
            turn(add(p, v), neg(v), true);
        state.last = key(p);
        other.tell('used', { item: 'power:wire' });
      }
      tick(0);
    },
    true,
  );
  const mod = await startAlone(
    'circuits',
    (type, d) => {
      const p = d && [d.x, d.y, d.z];
      if (type === 'probe') {
        mod.tell('probe', { lines: (p && about(p)) || [] });
        if (p) hooks.did?.('probe');
      } else if (type === 'configure') settingsOf(p);
      else if (type === 'answer') {
        const then = form;
        form = null;
        if (d.button) then?.(d.values || {});
        tick(0);
      }
    },
    true,
  );
  tell = mod.tell;
};

// ----- for the tutorial -----
export const wiring = {
  /** What to remember about it, and back again. */
  save: () => ({ ...state }),
  load: s => {
    state = { ...fresh(), ...s };
    spots.clear();
    for (const k of G.away.changed.keys()) if (OURS.test(G.away.changed.get(k)[3])) spots.add(k);
    dirty = true;
  },
  value: p => read(key(p)),
  lit: p => /_on$/.test(nameAt(p)),
  fed: p => fed.has(key(p)),
  name: (p, name) => {
    if (name !== undefined) state.params[key(p)] = { ...state.params[key(p)], name };
    return state.params[key(p)]?.name || '';
  },
  chip: p => state.chipAt[key(p)],
  again: () => {
    dirty = true;
    tick(0);
  },
};

let clock = performance.now();
setInterval(() => {
  const dt = Math.min(1, (performance.now() - clock) / 1000);
  clock = performance.now();
  if (G.away && G.state !== 'paused') tick(dt);
}, 100);
