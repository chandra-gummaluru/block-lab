"""Electricity, and the parts of a circuit that need it.

A generator burns coal, a battery keeps some for later, and power cable carries it. Power cable never joins signal
wires. Everything that needs power has a socket on its left and one on its right, and power goes straight through
it, so gates side by side only need cable at one end of the row.

Cable also runs inside walls and under the ground (conduits marked as power), and comes out at outlets, which have
power only if they're joined to something. In a world that says so (data['mains']), every machine and the
workshop's things are on the biggest of those: the house's wiring. In others machines need no electricity, and
anything that has its own sockets needs a cable. Cable on the ground goes up and down steps a block high.

A breaker is a switch in a cable. Its lever joins its two sides or cuts them apart, and so can a circuit: a 1 on
its pin cuts it, so that when a circuit loses its power the breaker is back to what its lever says. A battery's pin
puts out how full it is, 0 to 6, in 3 bits.

What uses it, in watts: a device (a light, a pump, a heater, the computer...) DEVICE while it's on, and a gate or a
flip-flop GATE all the time. A refrigerator uses FRIDGE, and is
on unless there's a 1 on its pin. A chip uses as much as the gates in it. Wires, switches, sensors, valves, lamps and
displays use none. One coal runs one device for one sol. A generator that's giving power, however little, burns
HEAT as well, so it's cheaper to fill the battery now and then and cut the generator off in between. When a cable
has nothing left, everything on it stops: gates put out 0, and flip-flops forget what they held. None is used while
nobody is in the world.
"""

import sys

import looks
from wires import setup_wires
from blocklab import kit

DEVICE, GATE = 500, 1  # watts
FRIDGE = 100
SOL = 24000  # ticks
COAL = DEVICE * SOL  # what one coal gives, in watts for a tick
CELLS = 6  # what the gauge on its front shows
BATTERY = 2 * COAL  # what a battery holds
CHARGE = 4 * DEVICE  # how fast a generator fills batteries, on top of what's in use
HEAT = DEVICE // 2  # what a generator burns just to keep its fire going, whenever it's giving any power at all
LOOK = 100  # ticks between a battery's readings of how full it is, so what it says doesn't flicker
EVERY = 5  # ticks between looks at what's used
FUEL = ('coal', 'charcoal')
# the outpost's, that run on their signal
FREE = (
    'warning',
    'frost',
    'display',
    'display_sign',
    'display_tens',
    'valve',
    'valve_house',
    'valve_garden',
    'valve_barrel',
    'valve_lake',
)
# what a cable is fixed to (mount in board.py) -> the way to that wall
STEPS = {1: (0, -1), 2: (1, 0), 3: (0, 1), 4: (-1, 0)}
LABELS = {'and': 'AND', 'or': 'OR', 'xor': 'XOR', 'nand': 'NAND', 'nor': 'NOR', 'xnor': 'XNOR'}
FULL = 'power:'


def setup(api):
    host = api._host
    board = host.mods['circuits'].circuits
    geo = sys.modules['blocklab_mod_circuits.board']
    AXES = geo.AXES
    SIX = geo.SIX
    key = geo.key
    side_vec = geo.side_vec
    unkey = geo.unkey
    GATES = geo.GATE_KINDS
    room, cat = api._host.room, board.cat
    setup_wires(api, board, geo, board.textures)
    looks_of = {}  # family -> (its blocks without power, its blocks with it): one name for each block it's made of
    grid = {'nets': [], 'net_of': {}, 'stale': True}

    # ===================== the parts =====================
    # the one-block gates, and the lamp that needs no power, aren't on any list
    for n in (*LABELS, 'not', 'dff', 'wire', 'cross'):
        room.registry.items[f'circuits:{n}']['state'] = f'circuits:{n}'
    # and there's one copper wire: what the anvil draws from a rod, and what other recipes ask for, is the one that's
    # laid
    reg = room.registry
    if 'copper_wire' in reg.items:
        reg.items['copper_wire']['state'] = 'power:wire'
    swap = {'circuits:wire': 'power:wire'}
    for r in reg.recipes:
        if r.get('out') and r['out'][0] in swap:
            r['out'][0] = swap[r['out'][0]]
        if 'shapeless' in r:
            r['shapeless'] = [swap.get(i, i) for i in r['shapeless']]
        if 'pattern' in r:
            r['pattern'] = [[swap.get(i, i) for i in row] for row in r['pattern']]
    # a lamp says something, but it's too dim to light a room
    for n in ('', '_red', '_green', '_blue'):
        reg.block(reg.B[f'circuits:lamp{n}_on']).light = 5

    wide = {}  # block name -> (first block's item, which half it is)

    def two(name, display, kind, ports):
        """A part two blocks wide: an input at the back of each block, and its output at the front of the left one."""
        names = [[name + h + s for h in ('', '_b')] for s in ('', '_on')]
        for on in (0, 1):
            for half in (0, 1):
                n = names[on][half]
                wide[FULL + n] = (FULL + name, half)
                api.blocks.define(
                    n,
                    display=display,
                    facing=True,
                    mount=True,
                    shape='model',
                    hardness=0.3,
                    drops=None if n == name else name,
                    connects=['back', 'front'] if half == 0 else ['back'],
                    feeds=['right' if half else 'left'],
                    **looks.gate(kind, half, bool(on)),
                )
        cat.add(
            FULL + name,
            {
                'kind': kind,
                'display': display,
                'watts': GATE,
                'rest': [{FULL + names[0][1], FULL + names[1][1]}],
                'ports': ports,
            },
            [FULL + n for ns in names for n in ns],
        )
        looks_of[FULL + name] = [[FULL + n for n in ns] for ns in names]

    for g, label in LABELS.items():
        two(g, f'{label} gate', g, [('back', 'in', 'a'), ('back', 'in', 'b', 1), ('front', 'out', 'y')])
    two('dff', 'D flip-flop', 'dff', [('back', 'in', 'd'), ('back', 'in', 'clk', 1), ('front', 'out', 'q')])

    for on in (False, True):
        api.blocks.define(
            'not_on' if on else 'not',
            display='NOT gate',
            facing=True,
            mount=True,
            shape='model',
            hardness=0.3,
            drops='not' if on else None,
            connects=['back', 'front'],
            feeds=['left', 'right'],
            **looks.inverter(on),
        )
    cat.add(
        'power:not',
        {'kind': 'not', 'display': 'NOT gate', 'watts': GATE, 'ports': [('back', 'in', 'a'), ('front', 'out', 'y')]},
        ['power:not', 'power:not_on'],
    )
    del cat.variants['power:not']
    looks_of['power:not'] = [['power:not'], ['power:not_on']]

    for on in (False, True):
        api.blocks.define(
            'light_on' if on else 'light',
            display='House light',
            facing=True,
            mount=True,
            shape='model',
            hardness=0.3,
            drops='light' if on else None,
            light=14 if on else 0,
            connects=kit.JOINS['in'],
            feeds=['left', 'right'],
            **looks.house_light(on),
        )
    cat.add(
        'power:light',
        {
            'kind': 'sink',
            'display': 'House light',
            'watts': DEVICE,
            'ports': kit.PORT['in'],
            'in_chips': False,
            'lit': lambda b, c: wants(c) and fed(c),
        },
        ['power:light', 'power:light_on'],
    )

    # the refrigerator: it's on whenever it has power (larder.py says what that does for what's in it)
    for on in (False, True):
        api.blocks.define(
            'fridge_on' if on else 'fridge',
            display='Refrigerator',
            facing=True,
            shape='model',
            solid=True,
            hardness=1.5,
            drops='fridge' if on else None,
            container=19,
            layout=[{'slots': 18, 'cols': 6}, 'row', {'slots': 1, 'out': True, 'ghost': 'ice_chunk'}],
            connects=kit.JOINS['in'],
            feeds=['left', 'right'],
            **looks.fridge(on),
        )
    cat.add(
        'power:fridge',
        {
            'kind': 'sink',
            'display': 'Refrigerator (1 turns it off)',
            'watts': FRIDGE,
            'always': True,
            'ports': kit.PORT['in'],
            'in_chips': False,
            'lit': lambda b, c: wants(c) and (fed(c) or not room.electric),
        },
        ['power:fridge', 'power:fridge_on'],
    )
    api.recipes.add(('fridge', 1), ['ppp', 'pwp', 'rcr'], {'p': 'iron_plate', 'w': 'power:wire', 'r': 'iron_rod', 'c': 'copper_ingot'})

    api.blocks.define(
        'daylight',
        display='Daylight sensor',
        facing=True,
        mount=True,
        shape='model',
        hardness=0.3,
        connects=kit.JOINS['out'],
        **kit.photocell(),
    )
    cat.add(
        'power:daylight',
        {
            'kind': 'src',
            'display': 'Daylight sensor',
            'ports': kit.PORT['out'],
            'in_chips': False,
            'read': lambda b, c: (int(room.day_time < 0.5), 1),
        },
        ['power:daylight'],
    )

    for on in (False, True):
        api.blocks.define(
            'cable_on' if on else 'cable',
            display='Power cable',
            shape='wire',
            group='power',
            mount=True,
            hardness=0.1,
            drops='cable' if on else None,
            texture={'top': looks.cable(on), 'side': looks.cable(on), 'bottom': looks.cable(on, True)},
        )
        api.blocks.define(
            'generator_on' if on else 'generator',
            display='Coal generator',
            facing=True,
            shape='model',
            solid=True,
            hardness=1.5,
            drops='generator' if on else None,
            light=8 if on else 0,
            feeds=['left', 'right'],
            container=1,
            layout=[{'slots': 1, 'only': '^(coal|charcoal)$', 'big': True, 'ghost': 'coal'}],
            **looks.generator(on),
        )
    for n in range(CELLS + 1):
        api.blocks.define(
            f'battery_{n}' if n else 'battery',
            display='Battery',
            facing=True,
            shape='model',
            solid=True,
            hardness=1.5,
            drops='battery' if n else None,
            feeds=['left', 'right'],
            **looks.battery(n),
            on_use=lambda x, y, z, w: say(api.actor(), (x, y, z)),
        )
    api.blocks.define(
        'meter',
        listed=False,
        display='Power meter',
        facing=True,
        shape='model',
        hardness=0.5,
        feeds=['left', 'right', 'down'],
        label='meter',
        on_use=lambda x, y, z, w: say(api.actor(), (x, y, z)),
        **looks.meter(),
    )

    def flip(x, y, z, w):
        off = api.data.setdefault('open', {})
        k = key(x, y, z)
        if not off.pop(k, None):
            off[k] = True
        grid['stale'] = True
        return True

    for on in (False, True):
        api.blocks.define(
            'breaker_on' if on else 'breaker',
            display='Breaker',
            facing=True,
            shape='model',
            solid=True,
            hardness=0.6,
            drops='breaker' if on else None,
            connects=kit.JOINS['in'],
            feeds=['left', 'right'],
            on_use=flip,
            **looks.breaker(on),
        )
    closed = lambda pos: (
        key(*pos) not in api.data.get('open', {})
        and not any(
            board.sim.read(n)[0]
            for c in [board.comp_at.get(tuple(pos))]
            if c and board.sim
            for n in board.sim.ins[c['part']]
        )
    )
    cat.add(
        'power:breaker',
        {
            'kind': 'sink',
            'display': 'Breaker',
            'ports': kit.PORT['in'],
            'in_chips': False,
            'lit': lambda b, c: closed(c['pos']),
        },
        ['power:breaker', 'power:breaker_on'],
    )
    cat.add(
        'power:battery',
        {
            'kind': 'src',
            'display': 'Battery',
            'ports': kit.PORT['out'],
            'in_chips': False,
            'read': lambda b, c: (reading.get(c['pos'], 0), 3),
        },
        [f'power:battery_{n}' if n else 'power:battery' for n in range(CELLS + 1)],
    )

    # no world gets these any more, but some may still have them
    for on in (False, True):
        api.blocks.define(
            'panel_on' if on else 'panel',
            listed=False,
            display='Fuse box',
            facing=True,
            shape='model',
            hardness=0.5,
            drops='panel' if on else None,
            feeds=['left', 'right', 'down'],
            on_use=lambda x, y, z, w: say(api.actor(), (x, y, z)),
            **looks.panel(on),
        )
        api.blocks.define(
            'outlet_on' if on else 'outlet',
            listed=False,
            display='Power outlet',
            shape='model',
            hardness=0.5,
            drops='outlet' if on else None,
            feeds=['front', 'back', 'left', 'right', 'up', 'down'],
            on_use=lambda x, y, z, w: say(api.actor(), (x, y, z)),
            **looks.outlet(on),
        )

    # only for its pictures: an outlet in a wall, without power and with it
    api.blocks.define('fittings', facing=True, listed=False, texture=looks.fittings())

    PLAIN = {
        **{f'power:{k}{s}': k for k in ('panel', 'outlet') for s in ('', '_on')},
        'power:cable': 'cable',
        'power:cable_on': 'cable',
        'power:generator': 'generator',
        'power:generator_on': 'generator',
        'power:meter': 'meter',
        **{f'power:battery_{n}' if n else 'power:battery': 'battery' for n in range(CELLS + 1)},
        'power:breaker': 'breaker',
        'power:breaker_on': 'breaker',
    }

    # ===================== putting them down and taking them out =====================
    busy = []

    def quietly(p, name, meta=0):
        w = board.world
        was = w.cause
        w.cause = 'script'
        busy.append(1)
        try:
            w.set_block(*p, w.reg.B[name] if name else 0, meta)
        finally:
            w.cause = was
            busy.pop()

    def beside(pos, meta, step):
        r = side_vec('right', meta)
        return tuple(a + b * step for a, b in zip(pos, r))

    @api.on('block_change')
    def changed(e):
        pos = (e['x'], e['y'], e['z'])
        a, b = e['from'], e['to']
        pa, pb = PLAIN.get(a), PLAIN.get(b)
        if pa != pb:
            kept = api.data.setdefault('parts', {})
            k = key(*pos)
            kept.pop(k, None)
            for d in ('left', 'stored', 'open'):
                api.data.setdefault(d, {}).pop(k, None)
            if pb:
                kept[k] = pb
            if pb == 'panel':
                api.data['mains'] = True
            if pa == 'meter':
                board.world.signs.pop(k, None)
            grid['stale'] = True
        elif (
            not pa
            and not grid['stale']
            and any(key(*(p + q for p, q in zip(pos, d))) in api.data.get('parts', {}) for d in SIX)
        ):
            grid['stale'] = True  # what a cable lies on, or a step it goes up
        if a.startswith('circuits:cross') != b.startswith('circuits:cross'):
            grid['stale'] = True
        if busy:
            return
        wa, wb = wide.get(a), wide.get(b)
        same = wa and wb and wa == wb
        if wa and not same:  # half of it went, so the other half goes too
            for d in SIX:
                other = tuple(p + q for p, q in zip(pos, d))
                name, meta = board.block(other)
                if wide.get(name) == (wa[0], 1 - wa[1]) and beside(other, meta, 1 if wa[1] else -1) == pos:
                    quietly(other, None)
                    break
        if wb and not same and wb[1] == 0 and e['cause'] == 'player':
            other = beside(pos, e['meta'], 1)
            if board.world.get_block(*other) != 0:
                quietly(pos, None)
                who = e.get('player')
                if who:
                    api.chat('That part is 2 blocks wide: it needs an empty block to its right.', to=who)
                    board.give_back(who, wb[0])
            else:
                quietly(other, wb[0] + '_b', e['meta'])

    @api.on('conduit_change')
    def fitted(e):
        grid['stale'] = True

    # ===================== what's joined to what =====================
    def watts_of(c):
        """What a part of the circuit uses while it's on."""
        if not room.electric:
            return 0
        if c['kind'] == 'chip':
            return GATE * gates_in(c['p']['name'])
        spec = cat.specs[c['family']]
        if (
            'watts' not in spec
            and api.data.get('mains')
            and c['kind'] == 'sink'
            and board.block(c['pos'])[0].startswith('outpost:')
            and c['family'] not in FREE
        ):
            return DEVICE
        return spec.get('watts', 0)

    def gates_in(name, depth=0):
        rec = board.library(name)
        if not rec or depth > 12:
            return 0
        return sum(
            gates_in(p['p'].get('name'), depth + 1) if p['k'] == 'chip' else p['k'] in GATES or p['k'] in ('not', 'dff')
            for p in rec['netlist']['parts']
        )

    def wants(c):
        return bool(cat.specs[c['family']].get('always')) != any(board.sim.read(n)[0] for n in board.sim.wired.get(c['part'], board.sim.ins[c['part']]))

    def fed(c):
        return c['part'] not in board.sim.dead

    def work_out(b=None):
        """Which generators, batteries, meters and parts are on the same cable."""
        grid['stale'] = False
        up = []

        def new():
            up.append(len(up))
            return len(up) - 1

        def find(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i

        def join(i, j):
            up[find(i)] = find(j)

        cables, ends, made, walls, inside = {}, {}, [], [], []
        for k, kind in list(api.data.setdefault('parts', {}).items()):
            pos = unkey(k)
            name, meta = board.block(pos)
            if PLAIN.get(name) != kind:
                del api.data['parts'][k]
                continue
            i = new()
            if kind == 'cable':
                cables[pos] = i
                continue
            made.append((kind, pos, i))
            if kind == 'breaker':
                ends[pos, side_vec('left', meta & 3)] = i
                ends[pos, side_vec('right', meta & 3)] = i if closed(pos) else new()
                continue
            if kind == 'outlet':
                for d in SIX:
                    ends[pos, d] = i
                walls.append(i)
                continue
            if kind == 'panel':
                walls.append(i)
            for s in (
                ('left', 'right', 'down', 'front')
                if kind == 'panel'
                else ('left', 'right', 'down')
                if kind == 'meter'
                else ('left', 'right')
            ):
                ends[pos, side_vec(s, meta & 3)] = i
        # the wiring in the walls
        for i in walls[1:]:
            join(i, walls[0])
        for pos in list(board.parts()):  # crossovers carry power as well as signals
            pos = unkey(pos)
            name, meta = board.block(pos)
            if cat.of(name) != 'cross':
                continue
            for axis, (dx, dz) in AXES.items():
                i = new()
                for s in ('front', 'back') if axis == 'ns' else ('left', 'right'):
                    ends[pos, side_vec(s, meta & ~3)] = i
        for pos, v in board.world.conduits.items():
            if not v['o']:
                continue
            i = new()
            inside.append((tuple(pos), i))
            for n, d in enumerate(SIX):
                if v['o'] >> n & 1:
                    ends[tuple(pos), d] = i
        users, loose = [], []
        for c in (board.built or {}).get('comps', ()):
            if not watts_of(c):
                continue
            i = new()
            users.append((c, i))
            if c['kind'] == 'sink' and 'watts' not in cat.specs[c['family']]:
                loose.append(i)
                continue
            if c['kind'] == 'sink':
                loose.append(i)
            first, last = c['segs'][0], c['segs'][-1]
            meta = board.block(first)[1]
            if c['kind'] == 'chip':
                meta &= 3
            ends[first, side_vec('left', meta)] = i
            ends[last, side_vec('right', meta)] = i
        solid = lambda *p: board.world.reg.blocks[board.world.get_block(*p)].opaque
        on_what = lambda p: board.block(p)[1] >> 2 & 7
        for pos, i in cables.items():
            for d in SIX:
                j = cables.get(tuple(a + b for a, b in zip(pos, d)))
                if j is not None:
                    join(i, j)
            x, y, z = pos
            for wall, (dx, dz) in STEPS.items():  # up a step, to the cable that lies on top of it
                j = cables.get((x + dx, y + 1, z + dz))
                if (
                    j is not None
                    and solid(x + dx, y, z + dz)
                    and not solid(x, y + 1, z)
                    and on_what((x + dx, y + 1, z + dz)) == 0
                    and on_what(pos) in (0, wall)
                ):
                    join(i, j)
        for (pos, d), i in ends.items():
            n = tuple(a + b for a, b in zip(pos, d))
            j = cables.get(n, ends.get((n, tuple(-a for a in d))))
            if j is not None:
                join(i, j)
        # the house's wiring: the most of the cable that's in walls and in the ground
        if api.data.get('mains') and not walls and inside:
            size = {}
            for pos, i in inside:
                if board.world.conduits[pos].get('w'):
                    size[find(i)] = size.get(find(i), 0) + 1
            if size:
                walls.append(max(size, key=lambda i: (size[i], i)))
        fed_by = {find(i) for i in [*cables.values(), *(i for _, _, i in made)]}
        for i in loose:  # a machine with no cable of its own is on the wiring in the walls
            if walls and find(i) not in fed_by:
                join(i, walls[0])
        nets = {}
        at = lambda i: nets.setdefault(
            find(i),
            {
                'cable': [],
                'generator': [],
                'battery': [],
                'meter': [],
                'panel': [],
                'outlet': [],
                'breaker': [],
                'inside': [],
                'users': [],
                'on': None,
                'using': 0,
            },
        )
        for pos, i in cables.items():
            at(i)['cable'].append(pos)
        for kind, pos, i in made:
            at(i)[kind].append(pos)
        for c, i in users:
            at(i)['users'].append(c)
        for pos, i in inside:
            if find(i) in nets:
                nets[find(i)]['inside'].append(pos)
        grid['nets'] = list(nets.values())
        grid['net_of'] = {}
        grid['mains'] = nets.get(find(walls[0])) if walls else None
        for n in grid['nets']:
            for kind in ('cable', 'generator', 'battery', 'meter', 'panel', 'outlet', 'breaker', 'inside'):
                for pos in n[kind]:
                    grid['net_of'][pos] = n
            for c in n['users']:
                for s in c['segs']:
                    grid['net_of'][s] = n
            switch(n, energy(n) > 0)

    board.rebuilt.append(work_out)

    # ===================== running =====================
    loads = {}  # the workshop's things that are at work: name -> (watts, until when)

    class Mains:
        """The wiring in the walls, for things that aren't part of any circuit: the computer, the Fabricator, the chip
        tester.
        """

        def on(self):
            return not api.data.get('mains') or bool(grid.get('mains') and grid['mains']['on'])

        def use(self, what, ticks=20, watts=DEVICE):
            loads[what] = (watts, board.world.tick_count + ticks)

    board.mains = Mains()
    # of the coal that's burning; in each battery
    left = lambda: api.data.setdefault('left', {})
    stored = lambda: api.data.setdefault('stored', {})

    def lumps(pos):
        s = api.boxes.get(pos)[0]
        return s['count'] if s and s['item'] in FUEL else 0

    def energy(n):
        return sum(left().get(key(*p), 0) + COAL * lumps(p) for p in n['generator']) + sum(
            stored().get(key(*p), 0) for p in n['battery']
        )

    def look(pos, name):
        was, meta = board.block(pos)
        if was != name:
            quietly(pos, name, meta)

    def switch(n, on):
        """A cable has electricity, or has none left."""
        if board.sim:
            for c in n['users']:
                board.sim.set_dead(c['part'], not on)
        if n['on'] == on:
            return
        n['on'] = on
        for kind in ('cable', 'panel', 'outlet'):
            for p in n[kind]:
                look(p, f'power:{kind}_on' if on else f'power:{kind}')
        for c in n['users']:
            if c['family'] in looks_of:
                for p, name in zip(c['segs'], looks_of[c['family']][on]):
                    look(p, name)

    def burn(n, need):
        """Take this much from the generators on a cable. Returns what they couldn't give."""
        for p in n['generator']:
            k = key(*p)
            while need > 0:
                have = left().get(k, 0)
                if have <= 0:
                    if not lumps(p):
                        break
                    s = api.boxes.get(p)[0]
                    api.boxes.set(p, [{**s, 'count': s['count'] - 1} if s['count'] > 1 else None])
                    have = COAL
                use = min(have, need)
                left()[k] = have - use
                need -= use
        return need

    def run(n, ticks):
        gates = [c for c in n['users'] if c['kind'] != 'sink']
        devices = [c for c in n['users'] if c['kind'] == 'sink' and wants(c)] if board.sim else []
        n['using'] = (
            sum(map(watts_of, gates + devices)) + (sum(w for w, _ in loads.values()) if n is grid.get('mains') else 0)
            if n['on']
            else 0
        )
        need = n['using'] * ticks
        had = {p: left().get(key(*p), 0) + COAL * lumps(p) for p in n['generator']}
        short = burn(n, need)
        for p in n['battery']:
            if short <= 0:
                break
            k = key(*p)
            use = min(stored().get(k, 0), short)
            stored()[k] = stored().get(k, 0) - use
            short -= use
        if short <= 0 and need >= 0:
            room_for = CHARGE * ticks
            for p in n['battery']:
                k = key(*p)
                more = min(BATTERY - stored().get(k, 0), room_for)
                if more > 0:
                    got = more - burn(n, more)
                    stored()[k] = stored().get(k, 0) + got
                    room_for -= got
        lit = [p for p in n['generator'] if left().get(key(*p), 0) + COAL * lumps(p) < had[p]]
        n['fire'] = len(lit)
        for p in lit:
            burn({'generator': [p]}, HEAT * ticks)
        for p in n['generator']:
            look(p, 'power:generator_on' if left().get(key(*p), 0) + COAL * lumps(p) < had[p] else 'power:generator')
        if short > 0:  # nothing left: what there was of it is gone too, so it doesn't flicker
            for p in n['battery']:
                stored()[key(*p)] = 0
        on = short <= 0 and energy(n) > 0
        switch(n, on)
        if not on:
            n['using'] = 0
        n['spent'] = need - max(0, short) + HEAT * ticks * n['fire']

    was_closed, told, reading = {}, {}, {}

    @api.on('player_join')
    def tell(p):
        api.net.send('mains', board.mains.on(), to=p)

    def tick(b):
        for pos in [p for n in grid['nets'] for p in n['breaker']]:
            if was_closed.get(pos) != closed(pos):
                was_closed[pos] = closed(pos)
                grid['stale'] = True
        if grid['stale']:
            work_out()
        t = board.world.tick_count
        for p in [p for n in grid['nets'] for p in n['battery']]:
            if p not in reading or t % LOOK == 0:
                reading[p] = level(p)
        for k in [k for k, (_, until) in loads.items() if until < t]:
            del loads[k]
        if t % EVERY:
            return
        for n in grid['nets']:
            if not (n['generator'] or n['battery']):
                if n['on']:
                    switch(n, False)
            elif room.players:
                run(n, EVERY)
                keep(n, t)
            elif (energy(n) > 0) != n['on']:
                switch(n, energy(n) > 0)
            if t % 20 == 0:
                show(n)
        if t % 20 == 0:
            for pos in seen():
                note(pos)
        on = board.mains.on()
        if told.get('on') != on:
            told['on'] = on
            api.net.send('mains', on)

    board.devices.append(tick)

    # what has been used, in twentieths of a sol, for the meter
    def keep(n, t):
        for p in (n['battery'] or n['panel'] or n['meter'])[:1]:
            log = api.data.setdefault('log', {}).setdefault(key(*p), [])
            slot = t // (SOL // 20)
            if not log or log[-1][0] != slot:
                log.append([slot, 0])
                del log[:-20]
            log[-1][1] += n['spent']

    # ===================== what they say =====================
    number = lambda v: f'{v:.1f}'.rstrip('0').rstrip('.') if v < 10 else f'{v:.0f}' if v < 100 else 'over 99'

    def lasts(n):
        return energy(n) / ((n['using'] + HEAT * n.get('fire', 0)) * SOL) if n['using'] else None

    def level(p):
        f = stored().get(key(*p), 0) / BATTERY
        return 0 if f <= 0 else min(CELLS, 1 + int(f * CELLS))

    def show(n):
        for p in n['battery']:
            lv = level(p)
            look(p, f'power:battery_{lv}' if lv else 'power:battery')
        text = (
            'No power'
            if not n['on']
            else f'{n["using"]} W\n'
            + (f'{number(lasts(n))} sols'.replace('over ', '>') if n['using'] else 'nothing on')
        )
        for p in n['meter']:
            if board.world.signs.get(key(*p)) != text:
                room.write_sign(*p, text)

    def seen():
        return {
            tuple(q.box)
            for q in room.players.values()
            if q.box and board.block(tuple(q.box))[0].startswith('power:generator')
        }

    def note(pos):
        have = left().get(key(*pos), 0)
        burning = board.block(pos)[0] == 'power:generator_on'
        api.boxes.note(
            pos,
            text='Burning' if burning else 'Ready: nothing needs power' if energy_at(pos) else 'Put coal in',
            light='green' if burning else 'yellow' if energy_at(pos) else 'red',
            bar=have / COAL,
        )

    def energy_at(pos):
        return left().get(key(*pos), 0) + COAL * lumps(pos)

    @api.on('box_open')
    @api.on('box_change')
    def opened(e):
        pos = (e['x'], e['y'], e['z'])
        if board.block(pos)[0].startswith('power:generator'):
            note(pos)

    def lines_of(pos):
        """What a part of the power system says about itself."""
        name = board.block(pos)[0]
        kind = PLAIN.get(name)
        n = grid['net_of'].get(tuple(pos))
        out = []
        if kind:
            out.append(room.registry.items[name]['display'])
        if kind == 'generator':
            out.append(f'Coal: {number(energy_at(pos) / COAL)}')
        if kind == 'breaker':
            return [
                *out,
                'On: its two sides are joined'
                if closed(pos)
                else 'Off'
                if key(*pos) in api.data.get('open', {})
                else 'Cut by a 1 on its pin',
            ]
        if kind == 'battery':
            f = stored().get(key(*pos), 0) / BATTERY
            out.append(f'{f * 100:.0f}% full: as much as {number(f * BATTERY / COAL)} coal')
        if kind and n:
            on = (
                sum(1 for c in n['users'] if c['kind'] == 'sink' and wants(c))
                + (len(loads) if n is grid.get('mains') else 0)
                if n['on'] and board.sim
                else 0
            )
            gates = sum(watts_of(c) for c in n['users'] if c['kind'] != 'sink') if n['on'] else 0
            if not n['on']:
                out.append('No power on this cable')
            else:
                out.append(f'In use: {on} machine{"s" * (on != 1)}, {gates} gate{"s" * (gates != 1)}')
            if n['on'] and n['using']:
                out.append(f'At this rate there\'s power for {number(lasts(n))} sols')
            if kind in ('meter', 'battery', 'panel'):
                first = (n['battery'] or n['panel'] or n['meter'])[0]
                used = sum(v for _, v in api.data.get('log', {}).get(key(*first), []))
                out.append(f'Used in the last sol: {number(used / COAL)} coal')
        return out

    def say(player, pos):
        if player:
            ls = lines_of(pos)
            board.tell(player, ls[0], ls[1:])
        return True

    def about(pos, lines):
        pos = tuple(pos)
        v = board.world.conduits.get(pos)
        if v and v.get('w'):
            n = grid['net_of'].get(pos)
            return ['Power outlet' if v['p'] else 'Power cable', 'It has power' if n and n['on'] else 'No power']
        if board.block(pos)[0] in PLAIN:
            return lines_of(pos)
        c = board.comp_at.get(pos)
        if lines and c and board.sim and not board.dirty and watts_of(c):
            lines = lines + (
                [f'Uses {watts_of(c)} W' + (' when it\'s on' if c['kind'] == 'sink' else '')]
                if fed(c)
                else ['No power']
            )
        return lines

    board.about = about
    board.lit_too = lambda: [
        p for n in grid['nets'] if n['on'] for p in n['inside'] if board.world.conduits.get(p, {}).get('p')
    ]
    # for the tests
    api.power = {
        'grid': grid,
        'left': left,
        'stored': stored,
        'energy': energy,
        'COAL': COAL,
        'BATTERY': BATTERY,
        'CHARGE': CHARGE,
        'HEAT': HEAT,
        'LOOK': LOOK,
        'energy_at': energy_at,
        'work_out': work_out,
    }
