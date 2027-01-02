"""From blocks in the world to a circuit, and back again.

Every circuit block's position is kept in api.data['parts']. When one is placed or broken, the whole circuit is
worked out again on the next tick (labs are small enough that this is quick, and it is much simpler than patching).

How blocks connect:
  - Wire joins wire with the same colour of band on all six sides. Different bands can run side by side without touching.
  - A crossover is two wires that don't touch, one running north-south and one east-west. Each goes straight through to whatever is on that
    side: a wire, a port, or the next crossover. So a row of crossovers side by side carries that many signals without joining them.
  - A conduit is a wire through a solid block. It joins whatever is in front of each of its open sides, and nothing else, so conduits can run
    side by side. They're kept with the world (World.conduits), not as blocks.
  - A terminal is what cables ended in before there were conduits: one wire, from its front to its back, and down.
  - A part's port connects to whatever is right next to that side: a wire of any colour, or another part's port
    on the side facing back.
  - Parts that face a direction (gates, pins, chips) have their ports on named sides; switches, clocks and lamps
    connect on every side.
The same code turns a group of blocks into a saved chip: input pins become the chip's inputs and output pins its
outputs.
"""

from sim import Sim, ChipError, EMPTY

DIRS4 = ((0, -1), (1, 0), (0, 1), (-1, 0))  # facing (meta & 3): north, east, south, west, as (dx, dz)
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
AXES = {'ns': (0, 1), 'ew': (1, 0)}  # a crossover's two wires, as (dx, dz)
GATE_KINDS = ('and', 'or', 'xor', 'nand', 'nor', 'xnor')


def key(x, y, z):
    return f'{x},{y},{z}'


def unkey(k):
    return tuple(int(v) for v in k.split(','))


def mounted(m, v):
    """A direction of a part on the floor, turned to where it points when it's fixed to m: 0 the floor, 1-4 the wall
    to its north, east, south or west, 5 the ceiling (as mountTurn in web/js/engine.js).
    """
    x, y, z = v
    return (v, (x, -z, y), (-y, -z, x), (-x, -z, -y), (y, -z, -x), (x, -y, -z))[m if m < 6 else 0]


def side_vec(side, meta):
    """Which way one of a part's own sides points. meta: its quarter turn, and what it's fixed to."""
    f = meta & 3
    fx, fz = DIRS4[f]
    rx, rz = DIRS4[(f + 1) & 3]
    return mounted(
        meta >> 2 & 7,
        {
            'front': (fx, 0, fz),
            'back': (-fx, 0, -fz),
            'right': (rx, 0, rz),
            'left': (-rx, 0, -rz),
            'up': (0, 1, 0),
            'down': (0, -1, 0),
        }[side],
    )


# Wire that's laid (power) joins only the wires it was laid or soldered to: a bit of its meta for each of its
# sides, as if it lay on the floor
LAID = (((0, 0, -1), 1), ((1, 0, 0), 2), ((0, 0, 1), 32), ((-1, 0, 0), 64), ((0, 1, 0), 128))


def laid(meta):
    """{which way: its bit} for a piece of laid wire: the sides another wire can be joined to, whether one is or not."""
    return {mounted(meta >> 2 & 7, v): b for v, b in LAID}


def joined(meta):
    """Which ways a piece of laid wire is joined to another wire."""
    return [d for d, b in laid(meta).items() if meta & b]


def row(pos, meta, n):
    """The n blocks of a part that's a row, from its first, going to its right."""
    r = side_vec('right', meta)
    return [(pos[0] + r[0] * i, pos[1] + r[1] * i, pos[2] + r[2] * i) for i in range(n)]


class Catalog:
    """What each kind of circuit block is. Filled in by mod.py (and outpost.py for the story's devices)."""

    def __init__(self):
        self.family = {}  # block name -> family ('circuits:wire_on' -> 'wire:copper')
        self.specs = {}  # family -> spec dict
        self.variants = {}  # family -> (off block, on block)

    def add(self, family, spec, blocks):
        self.specs[family] = spec
        for b in blocks:
            self.family[b] = family
        if len(blocks) == 2:
            self.variants[family] = tuple(blocks)

    def of(self, block):
        return self.family.get(block)


class _UF:
    def __init__(self):
        self.p = []

    def new(self):
        self.p.append(len(self.p))
        return len(self.p) - 1

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[b] = a


def build(blocks, cat, params, chips, chip_at, mode='world', conduits=None):
    """blocks: {pos: (block name, meta)}. params(pos) -> that block's settings. chips(name) -> a saved chip's record.
    chip_at(pos) -> (anchor pos, record) for chip body blocks. conduits: {pos: its open sides, a bit for each of SIX}.
    Returns a Netlist: parts and nets for the simulator, plus where each part and net is in the world."""
    uf = _UF()
    wire_node = {}  # pos -> node
    cross_node = {}  # (pos, 'ns' or 'ew') -> node: the two wires of a crossover
    end_at = {}  # (pos, dir) -> node: the four ends of those
    port_at = {}  # (pos, dir) -> node: a port someone next door can connect to
    is_out = {}  # node -> True for an output port
    comps = []  # {'pos', 'family', 'kind', 'p', 'ins': [node], 'outs': [node], 'key'}
    problems = []
    anchors_done = set()

    for pos, (name, meta) in blocks.items():
        fam = cat.of(name)
        if fam is None:
            continue
        spec = cat.specs[fam]
        if spec['kind'] == 'wire':
            wire_node[pos] = uf.new()
            continue
        if spec['kind'] == 'cross':
            for axis, (dx, dz) in AXES.items():
                node = cross_node[(pos, axis)] = uf.new()
                m = meta >> 2 & 7
                end_at[(pos, mounted(m, (dx, 0, dz)))] = end_at[(pos, mounted(m, (-dx, 0, -dz)))] = node
            continue
        if spec['kind'] == 'through':  # a terminal: one wire, straight through it, or down out of it
            f = meta & 3
            node = cross_node[(pos, 'ew' if f & 1 else 'ns')] = uf.new()
            for side in ('front', 'back', 'down'):
                end_at[(pos, side_vec(side, f))] = node
            continue
        # a splitter or a combiner: a row of blocks, found from its first one, which says how many
        if spec['kind'] in ('split', 'merge'):
            n = spec['size'].get(name)
            if n is None:
                continue
            segs = row(pos, meta, n)
            if any(blocks.get(s) != (spec['bits'][n - 1 - i], meta) for i, s in enumerate(segs) if i):
                problems.append(f'{spec["display"]} at {key(*pos)} is missing some of its blocks')
                continue
            c = {
                'pos': pos,
                'family': fam,
                'kind': spec['kind'],
                'p': {**(params(pos) or {}), 'n': n},
                'ins': [],
                'outs': [],
                'key': key(*pos),
                'segs': segs,
            }
            front, back = side_vec('front', meta), side_vec('back', meta)
            split = spec['kind'] == 'split'
            node = uf.new()
            c['ins' if split else 'outs'].append(node)
            port_at[(pos, back if split else front)] = node
            is_out[node] = not split
            for s in segs:
                node = uf.new()
                c['outs' if split else 'ins'].append(node)
                port_at[(s, front if split else back)] = node
                is_out[node] = split
            comps.append(c)
            continue
        if spec['kind'] == 'chipbody':
            got = chip_at(pos)
            if not got:
                continue
            anchor, rec = got
            if anchor in anchors_done:
                continue
            anchors_done.add(anchor)
            chip = chips(rec['name'])
            if not chip:
                problems.append(f'A chip at {key(*anchor)} is "{rec["name"]}", which no longer exists')
                continue
            net = chip['netlist']
            f = rec['f']
            rx, rz = DIRS4[(f + 1) & 3]
            n = max(len(net['inputs']), len(net['outputs']), 1)
            segs = [(anchor[0] + rx * i, anchor[1], anchor[2] + rz * i) for i in range(n)]
            if any(blocks.get(s, ('', 0))[0] != name for s in segs):
                problems.append(f'Chip "{rec["name"]}" at {key(*anchor)} is missing some of its blocks')
                continue
            c = {
                'pos': anchor,
                'family': fam,
                'kind': 'chip',
                'p': {'name': rec['name']},
                'ins': [],
                'outs': [],
                'key': key(*anchor),
                'segs': segs,
            }
            fx, fz = DIRS4[f]
            for i, port in enumerate(net['inputs']):
                node = uf.new()
                c['ins'].append(node)
                port_at[(segs[i], (-fx, 0, -fz))] = node
                is_out[node] = False
            for i, port in enumerate(net['outputs']):
                node = uf.new()
                c['outs'].append(node)
                port_at[(segs[i], (fx, 0, fz))] = node
                is_out[node] = True
            comps.append(c)
            continue
        if mode == 'chip' and not spec.get('in_chips', True):
            problems.append(f'{spec.get("display", fam)} can\'t go inside a chip (at {key(*pos)})')
            continue
        # a part several blocks wide, found from its first: the names its other blocks go by, for each one after it
        rest = spec.get('rest', ())
        if any(name in r for r in rest):
            continue
        segs = row(pos, meta, 1 + len(rest))
        if any(blocks.get(s, ('', 0))[0] not in r or blocks[s][1] != meta for s, r in zip(segs[1:], rest)):
            problems.append(f'{spec["display"]} at {key(*pos)} is missing some of its blocks')
            continue
        p = dict(params(pos) or {})
        c = {
            'pos': pos,
            'family': fam,
            'kind': spec['kind'],
            'p': p,
            'ins': [],
            'outs': [],
            'key': key(*pos),
            'names': [],
            'segs': segs,
        }
        for side, d, pname, *nth in spec['ports']:  # nth: which of its blocks the port is on, if not the first
            at = segs[nth[0]] if nth else pos
            dirs = SIX if side == 'all' else [side_vec(s, meta) for s in ([side] if isinstance(side, str) else side)]
            if d == 'out' or side != 'all':  # one pin, wherever it can be reached from
                node = uf.new()
                c['outs' if d == 'out' else 'ins'].append(node)
                is_out[node] = d == 'out'
                for dv in dirs:
                    port_at[(at, dv)] = node
            else:
                for dv in dirs:
                    node = uf.new()
                    c['ins'].append(node)
                    port_at[(at, dv)] = node
                    is_out[node] = False
            c['names'].append(pname)
        comps.append(c)

    conduit_node = {}
    for pos, sides in (conduits or {}).items():
        node = conduit_node[pos] = uf.new()
        for i, d in enumerate(SIX):
            if sides >> i & 1:
                end_at[(pos, d)] = node

    # wires join same-colour wires
    for pos, node in wire_node.items():
        fam = cat.of(blocks[pos][0])
        own = cat.specs[fam].get('laid')
        for dx, dy, dz in joined(blocks[pos][1]) if own else SIX:
            n = (pos[0] + dx, pos[1] + dy, pos[2] + dz)
            if n in wire_node and cat.of(blocks[n][0]) == fam and (not own or (-dx, -dy, -dz) in joined(blocks[n][1])):
                uf.union(node, wire_node[n])
    # the ends of a crossover or a conduit join what's next to them
    for (pos, dv), node in end_at.items():
        n = (pos[0] + dv[0], pos[1] + dv[1], pos[2] + dv[2])
        other = wire_node.get(n, end_at.get((n, (-dv[0], -dv[1], -dv[2]))))
        # a crossing, and a wire that only passes its end
        if (
            n in wire_node
            and pos in blocks
            and cat.specs[cat.of(blocks[n][0])].get('laid')
            and (-dv[0], -dv[1], -dv[2]) not in joined(blocks[n][1])
        ):
            continue
        if other is not None:
            uf.union(node, other)
    # ports join the wire, crossover or port next to them
    for (pos, dv), node in port_at.items():
        n = (pos[0] + dv[0], pos[1] + dv[1], pos[2] + dv[2])
        back = (-dv[0], -dv[1], -dv[2])
        if n in wire_node:
            uf.union(node, wire_node[n])
        elif (n, back) in end_at:
            uf.union(node, end_at[(n, back)])
        else:
            other = port_at.get((n, back))
            # an output straight into an input
            if other is not None and is_out[other] != is_out[node]:
                uf.union(node, other)

    # number the nets
    net_of_root, net = {}, lambda node: net_of_root.setdefault(uf.find(node), len(net_of_root))
    parts = []
    for c in comps:
        part = {'k': c['kind'], 'p': {}, 'i': [net(n) for n in c['ins']], 'o': [net(n) for n in c['outs']]}
        k, p = c['kind'], c['p']
        if k == 'chip':
            part['p'] = {'name': p['name']}
        elif k == 'const':
            part['p'] = {'v': int(p.get('v', 0)), 'w': int(p.get('w', 1))}
        elif k == 'tap':
            part['p'] = {'lo': int(p.get('lo', 0)), 'hi': int(p.get('hi', 0))}
        elif k in ('split', 'merge'):
            part['p'] = {'n': p['n']}
        elif k == 'src':
            part['p'] = {'v': 0, 'w': int(p.get('w', 1))}
        c['part'] = len(parts)
        parts.append(part)
    wire_net = {pos: net(node) for pos, node in wire_node.items()}
    cross_net = {at: net(node) for at, node in cross_node.items()}
    # (first, since a cable with nothing on it gets its number only here, and the count has to take it in)
    conduit_net = {pos: net(node) for pos, node in conduit_node.items()}
    return {
        'nets': len(net_of_root),
        'parts': parts,
        'comps': comps,
        'wire_net': wire_net,
        'cross_net': cross_net,
        'conduit_net': conduit_net,
        'problems': problems,
        'pins': {*port_at, *((p, d) for p, d in end_at if p not in blocks)},
    }


def to_chip(built, cat, name):
    """A saved chip from a built group of blocks: input pins are its inputs, output pins its outputs."""
    ins, outs, problems = [], [], list(built['problems'])
    for c in built['comps']:
        if c['family'] == 'pin_in':
            ins.append({'name': c['p'].get('name') or '', 'w': int(c['p'].get('w', 1)), 'part': c['part']})
        elif c['family'] == 'pin_out':
            part = built['parts'][c['part']]
            outs.append({'name': c['p'].get('name') or '', 'w': int(c['p'].get('w', 1)), 'net': part['i'][0]})
    if not ins and not outs:
        problems.append('A chip needs input and output pins: there are none in this circuit')
    names = [p['name'] for p in ins + outs]
    for n in names:
        if not n:
            problems.append('Every pin needs a name (look at it and press R)')
        elif names.count(n) > 1:
            problems.append(f'Two pins are both named "{n}"')
    ins.sort(key=lambda p: p['name'])
    outs.sort(key=lambda p: p['name'])
    parts = [dict(p) for p in built['parts']]
    for p in parts:
        if p['k'] == 'sink':
            p['i'] = p['i'][:1]
    return {'nets': built['nets'], 'parts': parts, 'inputs': ins, 'outputs': outs}, sorted(set(problems))


class Board:
    """The live circuit in one world."""

    def __init__(self, api, cat, library):
        self.api, self.cat, self.library = api, cat, library
        self.dirty = True
        self.sim = None
        self.built = None
        self.problems = []
        self.comp_at = {}  # pos -> comp (every block of a chip too)
        self.pending = {}  # pos -> (block, meta): visual changes to make this tick
        # fn() -> is there electricity? None: circuits don't need any (see machines' generator)
        self.power = None
        self.shown = None  # wire -> does it look on? None: look at them all
        self.on_net = {}
        self.lit_was = {}
        self.seen = []
        self.devices = []  # fn(board) run every tick: the story's sensors and machines
        self.chip_price = []  # fn(netlist) -> what a chip of it is made from, in words
        # -> conduits that show and aren't carrying a signal, but are on (power's outlets)
        self.lit_too = lambda: ()
        self.rebuilt = []  # fn(board) run when the circuit has been worked out again, before it runs
        # fn(pos, lines or None) -> the lines the info panel says about a block, with what a mod adds (power)
        self.about = None
        # the electricity machines run on (power): .on() and .use(what, watts, ticks). None: they don't need any
        self.mains = None
        self.wired = None  # fn(pos) -> is this machine plugged into a computer? (outpost)
        # fn(player, chip name): makes one, where chips cost something. Without it they're free
        self.chip_making = None

    @property
    def world(self):
        return self.api._host.room.world

    @property
    def data(self):
        return self.api.data

    def wire_at(self, p):
        """What a wire is telling the block at p: a number, or None with no wire touching it."""
        s, b = self.sim, self.built
        if not s or not b:
            return None
        beside = [(p[0] + x, p[1] + y, p[2] + z, 'ew' if x else 'ns', y) for x, y, z in SIX]
        nets = [b['wire_net'][q[:3]] for q in beside if q[:3] in b['wire_net']]
        nets += [b['cross_net'][q[:3], q[3]] for q in beside if not q[4] and (q[:3], q[3]) in b['cross_net']]
        # only wires: a speed gauge beside a motor isn't steering it
        return max(s.read(n)[0] for n in nets) if nets else None

    # ----- what's in the world -----
    def parts(self):
        return self.data.setdefault('parts', {})

    def params(self, pos):
        return self.data.setdefault('params', {}).get(key(*pos), {})

    def set_params(self, pos, **kw):
        d = self.data.setdefault('params', {}).setdefault(key(*pos), {})
        d.update(kw)
        self.dirty = True
        return d

    def chip_at(self, pos):
        """For a block of a chip's body: (anchor, record)."""
        name, meta = self.block(pos)
        if self.cat.of(name) != 'chip':
            return None
        f, i = meta & 3, meta >> 2
        rx, rz = DIRS4[(f + 1) & 3]
        anchor = (pos[0] - rx * i, pos[1], pos[2] - rz * i)
        rec = self.data.setdefault('chipAt', {}).get(key(*anchor))
        return (anchor, rec) if rec else None

    def block(self, pos):
        w = self.world
        x, y, z = pos
        w.chunk(x >> 4, z >> 4)
        return w.block_name(x, y, z), w.get_meta(x, y, z)

    def collect(self, keys):
        out = {}
        for k in keys:
            pos = unkey(k)
            name, meta = self.block(pos)
            if self.cat.of(name):
                out[pos] = (name, meta)
        return out

    # ----- building -----
    def rebuild(self):
        self.dirty = False
        blocks = self.collect(list(self.parts()))
        # forget positions whose blocks have gone
        for k in [k for k in self.parts() if unkey(k) not in blocks]:
            del self.parts()[k]
        old = (
            {c['key']: (c['kind'], self.sim.state[c['part']]) for c in self.built['comps']}
            if self.built and self.sim
            else {}
        )
        built = build(
            blocks,
            self.cat,
            self.params,
            self.library,
            self.chip_at,
            conduits={p: v['o'] for p, v in self.world.conduits.items() if v['o'] and not v.get('w')},
        )
        try:
            sim = Sim(built['nets'], built['parts'], lambda n: (self.library(n) or {}).get('netlist'))
        except ChipError as e:
            self.problems = [str(e)]
            self.sim = None
            self.built = None
            return
        for c in built['comps']:  # keep flip-flops' and chips' memory across rebuilds
            prev = old.get(c['key'])
            if prev and prev[0] == c['kind'] and c['kind'] in ('dff', 'chip'):
                if c['kind'] == 'chip' and getattr(prev[1], 'netlist', None) is not (
                    self.library(c['p']['name']) or {}
                ).get('netlist'):
                    continue
                sim.state[c['part']] = prev[1]
        self.sim, self.built, self.problems = sim, built, built['problems']
        # look at every wire again
        self.comp_at = {}
        self.shown = None
        self.lit_was = {}
        for c in built['comps']:
            for s in c.get('segs', [c['pos']]):
                self.comp_at[s] = c
        # the conduits you can see something of
        w = self.world
        clear = lambda p, i: not w.reg.blocks[w.get_block(*(a + b for a, b in zip(p, SIX[i])))].opaque
        self.seen = [
            (p, n)
            for p, n in built['conduit_net'].items()
            for v in [w.conduits[p]]
            if v['p'] or any(v['o'] >> i & 1 and clear(p, i) for i in range(6))
        ]
        self.refresh_sources()
        for fn in self.rebuilt:
            fn(self)

    def refresh_sources(self):
        """Put switches', pins' and clocks' current values into the simulator."""
        s = self.sim
        if not s:
            return
        for c in self.built['comps']:
            if c['kind'] != 'src':
                continue
            fam, p = c['family'], c['p']
            if fam == 'switch':
                name, _ = self.block(c['pos'])
                s.set_source(c['part'], 1 if name == self.cat.variants['switch'][1] else 0, 1)
            elif fam == 'pin_in':
                s.set_source(c['part'], int(p.get('v', 0)), int(p.get('w', 1)))
            elif fam == 'clock':
                s.set_source(c['part'], self.clock_value(p), 1)
            elif 'read' in self.cat.specs[fam]:
                v, w = self.cat.specs[fam]['read'](self, c)
                s.set_source(c['part'], v, w)

    def clock_value(self, p):
        period = max(2, int(p.get('period', 20)))
        return 1 if (self.world.tick_count % period) < period // 2 else 0

    # ----- every tick -----
    def tick(self):
        if self.dirty:
            self.rebuild()
        on = self.power is None or bool(self.power())
        if self.sim:
            self.sim.off = not on
            if on:
                self.refresh_sources()
                self.sim.run(20000)
        for fn in self.devices:  # the story's machines run even before any circuit is built
            try:
                fn(self)
            except Exception as e:
                self.api.log(f'device error: {e!r}')
        if self.sim:
            self.update_visuals()

    def update_visuals(self):
        """Make wires, lamps and machines look on or off. A world can have thousands of them and few change in a tick,
        so only the wires whose value has changed are looked at (and all of them now and then, in case something
        else changed one).
        """
        s, cat, b = self.sim, self.cat, self.built
        every = self.shown is None or self.world.tick_count % 200 == 0
        if every:
            self.on_net = {}
            for pos, n in b['wire_net'].items():
                self.on_net.setdefault(n, []).append((pos, cat.of(self.block(pos)[0])))
            for (pos, _), n in b['cross_net'].items():
                if cat.of(self.block(pos)[0]) == 'cross':
                    self.on_net.setdefault(n, []).append((pos, 'cross'))
            self.shown = {}
        more = self.lit_too()
        if self.seen or more or self.world.lit:
            self.api._host.room.light_conduits([*(p for p, n in self.seen if s.read(n)[0]), *more])
        want = {}
        for n, there in self.on_net.items():
            on = s.read(n)[0] != 0
            if self.shown.get(n) == on:
                continue
            self.shown[n] = on
            for pos, fam in there:
                want[pos] = (
                    fam,
                    tuple(s.read(b['cross_net'][(pos, a)])[0] != 0 for a in AXES) if fam == 'cross' else on,
                )
        for c in b['comps']:
            fam = c['family']
            if fam not in cat.variants or c['kind'] == 'src':
                continue
            lit = cat.specs[fam].get('lit')
            on = bool(lit(self, c) if lit else any(s.read(n)[0] for n in s.ins[c['part']]))
            if every or self.lit_was.get(c['pos']) != on:
                want[c['pos']] = (fam, on)
                self.lit_was[c['pos']] = on
        for pos, (fam, on) in want.items():
            name, meta = self.block(pos)
            target = cat.specs[fam]['looks'][on] if fam == 'cross' else cat.variants[fam][1 if on else 0]
            if name != target:
                self.world.set_block(*pos, self.world.reg.B[target], meta)

    # ----- looking at things -----
    def value_text(self, v):
        val, w = v
        if w == 1:
            return str(val)
        return f'{val:0{w}b} (= {val}, 0x{val:X}) · {w} bits'

    def ends(self, n):
        """What a net joins: the parts that drive it and the parts that read it, by name, so that a cable's bare end
        says what it's for.
        """
        came, went = [], []
        for c in self.built['comps']:
            if c['part'] is None or c['part'] < 0:
                continue
            says = c['p'].get('name') or (
                self.cat.specs[c['family']].get('display', c['family']) if c['kind'] != 'chip' else 'a chip'
            )
            if n in self.sim.outs[c['part']] and says not in came:
                came.append(says)
            if n in self.sim.wired.get(c['part'], self.sim.ins[c['part']]) and says not in went:
                went.append(says)
        short = lambda names: ', '.join(names[:3]) + (f' and {len(names) - 3} more' if len(names) > 3 else '')
        return ([f'From: {short(came)}'] if came else []) + ([f'To: {short(went)}'] if went else [])

    def describe(self, pos):
        """Lines for the info panel about the block at pos."""
        lines = self._describe(pos)
        return self.about(pos, lines) if self.about else lines

    def _describe(self, pos):
        name, meta = self.block(pos)
        fam = self.cat.of(name)
        if fam is None:
            v = self.world.conduits.get(tuple(pos))
            if not v:
                return None
            word = next((n for n, _ in v['p'].values() if n), '')
            lines = [word or ('Conduit' if v['o'] else 'Cover plate')]
            n = self.built['conduit_net'].get(tuple(pos)) if self.built and not self.dirty else None
            if n is None:
                return lines if not v['o'] else lines + ['(working out the circuit...)']
            if self.sim.off:
                return lines + ['No power: the generator isn\'t turning.']
            lines.append('Value: ' + self.value_text(self.sim.read(n)))
            lines += self.ends(n)
            return lines + (['Problem: more than one output drives this wire'] if self.sim.conflict[n] else [])
        spec = self.cat.specs[fam]
        lines = [spec.get('display', fam)]
        if spec['kind'] in ('src', 'sink') and fam not in ('pin_in', 'pin_out') and self.params(pos).get('name'):
            lines[0] = self.params(pos)['name']
        if self.sim and self.sim.off:
            return lines + ['No power: the generator isn\'t turning.']
        if self.dirty or not self.sim:
            return lines + ['(working out the circuit...)']
        s = self.sim
        if spec['kind'] == 'wire':
            n = self.built['wire_net'].get(pos)
            if n is None:
                return lines
            lines.append('Value: ' + self.value_text(s.read(n)))
            lines += self.ends(n)
            if s.conflict[n]:
                lines.append('Problem: more than one output drives this wire')
            return lines
        if spec['kind'] == 'through':
            n = self.built['cross_net'].get((pos, 'ew' if meta & 1 else 'ns'))
            if n is None:
                return lines
            word = self.world.signs.get(key(*pos))
            if word:
                lines[0] = f'Terminal: {word}'
            lines.append('Value: ' + self.value_text(s.read(n)))
            lines += self.ends(n)
            if s.conflict[n]:
                lines.append('Problem: more than one output drives this wire')
            return lines
        if spec['kind'] == 'cross':
            for axis, shown in (('ns', 'North-south'), ('ew', 'East-west')):
                n = self.built['cross_net'].get((pos, axis))
                if n is None:
                    continue
                lines.append(f'{shown} wire: ' + self.value_text(s.read(n)))
                if s.conflict[n]:
                    lines.append('Problem: more than one output drives this wire')
            return lines
        c = self.comp_at.get(pos)
        if not c:
            return lines + ['(not connected)']
        part = c['part']
        if c['kind'] == 'chip':
            rec = self.library(c['p']['name']) or {}
            net = rec.get('netlist', {})
            seg = c['segs'].index(pos) if pos in c['segs'] else 0
            lines = [f'Chip: {c["p"]["name"]}  (block {seg + 1} of {len(c["segs"])})']
            if seg < len(net.get('inputs', [])):
                p = net['inputs'][seg]
                lines.append(f'Back, input {p["name"]}: ' + self.value_text(s.read(s.ins[part][seg])))
            if seg < len(net.get('outputs', [])):
                p = net['outputs'][seg]
                lines.append(f'Front, output {p["name"]}: ' + self.value_text(s.last[part][seg]))
            ins = ', '.join(f'{p["name"]} ({p["w"]})' for p in net.get('inputs', []))
            outs = ', '.join(f'{p["name"]} ({p["w"]})' for p in net.get('outputs', []))
            lines.append(f'Inputs, left to right: {ins or "none"}')
            lines.append(f'Outputs, left to right: {outs or "none"}')
            return lines
        if c['kind'] in ('split', 'merge'):
            n = c['p']['n']
            i = c['segs'].index(pos) if pos in c['segs'] else 0
            many = f'{n} pins of 1 bit'
            split = c['kind'] == 'split'
            bus = s.read(s.ins[part][0]) if split else s.last[part][0]
            lines[0] += f': 1 pin of {n} bits in, {many} out' if split else f': {many} in, 1 pin of {n} bits out'
            lines.append(f'Bit {n - 1 - i}: {s.last[part][i][0] if split else s.read(s.ins[part][i])[0] & 1}')
            lines.append(('In: ' if split else 'Out: ') + self.value_text(bus))
            if split and bus[1] != n and s.drivers[s.ins[part][0]]:
                lines.append(
                    f'Its wire has {bus[1]} bit{"s" if bus[1] > 1 else ""}, not {n}: put as many side by side as the wire has bits'
                )
            if not split and any(s.read(k)[1] > 1 for k in s.ins[part]):
                lines.append('Each pin takes 1 bit. A wider wire gives only its lowest bit.')
            return lines
        if c['family'] in ('pin_in', 'pin_out'):
            lines[0] += f' "{c["p"].get("name", "")}" · {c["p"].get("w", 1)} bit' + (
                's' if int(c['p'].get('w', 1)) != 1 else ''
            )
        if c['kind'] == 'tap':
            lines.append(f'Takes bits {c["p"].get("lo", 0)} to {c["p"].get("hi", 0)}')
        if c['family'] == 'clock':
            lines.append(f'Period: {c["p"].get("period", 20)} ticks')
        names = cat_port_names(self.cat.specs[c['family']])
        ii = 0
        for nm, d in names:
            if d == 'in':
                if nm == '*':
                    vals = [s.read(n) for n in s.ins[part]]
                    lines.append('Input: ' + self.value_text(max(vals, key=lambda v: v[0]) if vals else EMPTY))
                else:
                    lines.append(f'Input {nm}: ' + self.value_text(s.read(s.ins[part][ii])))
                    ii += 1
        if 'says' in spec:
            lines += [l for l in [spec['says'](c)] if l]
        for k, (nm, d) in enumerate([n for n in names if n[1] == 'out']):
            lines.append((f'Output {nm}: ' if nm else 'Output: ') + self.value_text(s.last[part][k]))
        return lines


def cat_port_names(spec):
    out = []
    for side, d, name, *_ in spec['ports']:
        out.append(
            (
                '*'
                if (side == 'all' or not isinstance(side, str)) and d == 'in'
                else ''
                if not isinstance(side, str)
                else name,
                d,
            )
        )
    return out
