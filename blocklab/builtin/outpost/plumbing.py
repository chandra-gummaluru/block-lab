"""The outpost's plumbing: pipes, tanks you can see the water in, the pump, valves, the filter and the lake intake,
and how water moves through them.

Water only moves along connected pipe. A pump that's on pulls from whatever its back (intake) side reaches and
pushes into whatever its front (outlet) side reaches. Pipes, open valves and the filter pass water; a closed valve
stops it. Lake water comes in through an intake that sits next to the lake, and it must pass through the filter
on its way to the pump."""

from blocklab import kit
import appliances


LEVELS = 4  # a tank shows its water in quarters
ALL = ('front', 'back', 'left', 'right', 'up', 'down')
# where a cable joins these: the pin's on the right, since the pipes are at the front and the back
SIDE_PIN = ['right', 'down']
DIRS6 = ((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))


def side_of(facing, meta, d):
    """Which of a block's own sides faces direction d."""
    dx, dy, dz = d
    if dy:
        return 'up' if dy > 0 else 'down'
    f = meta & 3 if facing else 0
    fx, fz = FACING[f]
    rx, rz = FACING[(f + 1) & 3]
    if (dx, dz) == (fx, fz):
        return 'front'
    if (dx, dz) == (-fx, -fz):
        return 'back'
    if (dx, dz) == (rx, rz):
        return 'right'
    return 'left'


# ===================== how they look =====================
def textures(tx):
    G = tx.Grid

    m = {
        'pipe': kit.MATERIALS['steel'],
        'base': kit.MATERIALS['slate'],
        'brass': kit.MATERIALS['brass'],
        'black': kit.MATERIALS['dark'],
        'steel': kit.MATERIALS['steel'],
        **kit.TERMINALS,
    }

    def tank(level, water, wood=False):
        """A tank's side: a frame round a window; the water shows up to its level."""
        frame, edge = ('#8a6a42', '#6b4f2e') if wood else ('#9aa0a8', '#6c727b')
        t = G('f')
        t.frame('e')
        if wood:
            for x in (4, 8, 12):
                t.rect(x, 1, x, 14, 'e')
            t.rect(1, 3, 14, 3, 'b')
            t.rect(1, 12, 14, 12, 'b')
        t.rect(3, 2, 12, 13, 'g') if not wood else t.rect(6, 4, 9, 11, 'g')
        top, bottom = (2, 13) if not wood else (4, 11)
        h = round((bottom - top + 1) * level / LEVELS)
        x0, x1 = (3, 12) if not wood else (6, 9)
        if h:
            t.rect(x0, bottom - h + 1, x1, bottom, 'w')
            t.rect(x0, bottom - h + 1, x1, bottom - h + 1, 'W')
        for y in range(top + 2, bottom, 3):
            t.px(x1, y, 'k')
        t.rect(x0, top, x0, bottom, 'h')
        return t.tex(
            {
                'f': frame,
                'e': edge,
                'g': '#cfe3ee' if not wood else '#3b2a18',
                'w': water,
                'W': '#9cd0ff',
                'k': '#5b6b78',
                'h': '#f4fbff' if not wood else '#4a3622',
                'b': '#5f646b',
            }
        )

    def lid(wood=False):
        t = G('f')
        t.frame('e')
        if wood:
            for x in (4, 8, 12):
                t.rect(x, 1, x, 14, 'e')
            t.rect(3, 3, 12, 12, 'k')
        else:
            t.rect(5, 5, 10, 10, 'e')
            t.rect(6, 6, 9, 9, 'h')
            t.rect(7, 4, 8, 4, 'e')
        return t.tex(
            {
                'f': '#8a6a42' if wood else '#9aa0a8',
                'e': '#6b4f2e' if wood else '#6c727b',
                'h': '#b8bec6',
                'k': '#2a3a4a',
            }
        )

    t = G('a')
    t.rect(0, 0, 15, 15, 'a')
    for x in range(0, 16, 3):
        for y in range(0, 16, 3):
            t.px(x + 1, y + 1, 'k')
    strainer = t.tex({'a': '#6d747e', 'k': '#1d2024'})

    return m, {'tank': tank, 'lid': lid, 'strainer': strainer}


def define(api, tx, cat, board, levels, use_filter):
    """Blocks for the plumbing. levels(pos): what the pin of the tank there says, as (value, bits); of the filter, for
    None. levels(pos, True): what the pump there is doing, in words.
    """
    m, T = textures(tx)
    B = api.blocks

    # pipes: glass between steel collars, and another block for one with water running through it (see Plumbing.path)
    G = tx.Grid
    glass = G('.')
    glass.rect(0, 5, 15, 5, 'e')
    glass.rect(0, 10, 15, 10, 'e')
    glass.rect(1, 6, 15, 6, 'h')
    for x in (0, 4, 5, 10, 14):
        glass.px(x, 6, '.')
    glass = glass.tex({'e': '#a9c4d0', 'h': '#eef8fc'})
    icon = G('.')
    icon.rect(1, 5, 14, 10, 'g')
    icon.rect(1, 5, 14, 5, 'e')
    icon.rect(1, 10, 14, 10, 'e')
    icon.rect(2, 7, 13, 9, 'w')
    icon.rect(2, 6, 13, 6, 'h')
    icon.rect(4, 8, 6, 8, 'W')
    icon.rect(10, 7, 12, 7, 'W')
    for x in (0, 14):
        icon.rect(x, 4, x + 1, 11, 's')
    icon = icon.tex({'g': '#cfe3ee', 'e': '#a9c4d0', 'h': '#eef8fc', 'w': '#3f7fd0', 'W': '#9cd0ff', 's': kit.STEEL})
    flow = G('w')
    for x in (0, 8):
        flow.rect(x, 0, x + 2, 15, 'W')
        flow.rect(x + 1, 6, x + 4, 7, 'f')
        flow.rect(x + 4, 8, x + 5, 9, 'W')
        flow.rect(x + 6, 5, x + 6, 10, 'd')
    flow = flow.tex({'w': '#3f7fd0', 'W': '#6aa6ea', 'f': '#d6efff', 'd': '#336bb4'})
    for wet in (False, True):
        B.define(
            'pipe_wet' if wet else 'pipe',
            display='Pipe',
            hardness=0.4,
            shape='pipe',
            group='pipe',
            drops='pipe' if wet else None,
            texture={'side': glass, 'top': icon, 'bottom': m['steel'], **({'water': flow} if wet else {})},
        )

    # water running out of the open end of a pipe. It waters the soil round it, and isn't there to pick up or bump
    # into.
    B.define(
        'spill',
        display='Water running out',
        hardness=0,
        shape='spill',
        plumb=True,
        wet=True,
        ghost=True,
        drops=[],
        listed=False,
        texture={'side': flow, 'water': flow},
    )

    # Tanks: one block per quarter of water; the mod swaps them as the level changes. Tanks beside or on top of each
    # other are one bigger tank (see Tanks). Each has flanges for the pipes, and one copper pin on its right that says
    # how many buckets are in it. The house and garden tanks are plain tanks from before there was just one kind:
    # they're only here for worlds built with them.
    looks = {
        'tank': ('Tank (8 buckets; put more beside it for a bigger one)', '#3f7fd0', False),
        'rain_barrel': ('Rain barrel (8 buckets; fills when it rains)', '#3f7fd0', True),
        'house_tank': ('Tank', '#3f7fd0', False),
        'garden_tank': ('Tank', '#3f9fb0', False),
    }
    for name, (display, water, wood) in looks.items():
        blocks = []
        for q in range(LEVELS + 1):
            parts = appliances.barrel() if wood else appliances.tank()
            tex = {'wall': T['tank'](q, water, wood), 'steel': m['steel'], 'port': appliances.port()}
            if wood:
                tex.update(
                    wood=kit.metal('#8a6a42', '#9c7b50', '#6b4f2e'),
                    water=kit.metal(water, '#9cd0ff', water) if q else kit.metal('#3b2a18', '#4a3622', '#2c1f12'),
                )
            else:
                tex.update(black=appliances.BLACK, lid=T['lid'](wood))
            blocks.append(name if q == 0 else f'{name}_{q}')
            B.define(
                blocks[-1],
                display=display,
                hardness=0.8,
                drops=name,
                listed=False if name in ('house_tank', 'garden_tank') else None,
                plumb=['front'] if wood else ['front', 'back'],
                connects=SIDE_PIN,
                facing=True,
                shape='model',
                solid=True,
                # just over the foot
                texture={**m, **tex, 'side': tex['wall'], 'top': kit.portrait(parts, tex)},
                parts=[
                    *parts,
                    *(
                        {**p, 'only': 'bottom', 'box': [p['box'][0], 2, p['box'][2], p['box'][3], 5, p['box'][5]]}
                        for p in kit.contacts({'right': 'out'})
                    ),
                ],
            )
        cat.add(
            name,
            {
                'kind': 'src',
                'display': display,
                'ports': [(('right', 'down'), 'out', 'y')],
                'in_chips': False,
                'read': lambda b, c: levels(c['pos']),
            },
            [f'outpost:{n}' for n in blocks],
        )

    # the lake intake: a strainer on a foot, set next to (or in) the lake, and the pipe that goes from it
    B.define(
        'intake',
        display='Lake intake (put it next to the lake)',
        hardness=0.6,
        shape='model',
        plumb=['front'],
        facing=True,
        texture={**m, 'top': tx.icon('rain_barrel'), 'strainer': T['strainer'], 'port': appliances.port()},
        parts=[
            {'box': [4, 0, 4, 12, 11, 12], 'tex': {'side': 'strainer', 'top': 'steel'}, 'fit': True},
            {'box': [3, 11, 3, 13, 12, 13], 'tex': 'steel'},
            {'box': [3, 0, 3, 13, 1, 13], 'tex': 'steel'},
            {'box': [6, 6, 1, 10, 10, 4], 'tex': 'pipe'},
            *appliances.flanges('front'),
        ],
    )

    # the pump: water goes in the back and out the front (the arrow on top)
    for on in (False, True):
        parts, tex = appliances.pump(on)
        B.define(
            'pump_on' if on else 'pump',
            display='Pump (on)' if on else 'Pump (water in the back, out the front)',
            hardness=0.8,
            drops='pump',
            connects=SIDE_PIN,
            facing=True,
            shape='model',
            plumb=['front', 'back'],
            texture={**m, **tex, 'top': kit.portrait(parts, tex)},
            parts=[*parts, *kit.contacts({'right': 'in'}, reach=3)],
        )
    cat.add(
        'pump',
        {
            'kind': 'sink',
            'display': 'Pump',
            'says': lambda c: levels(c['pos'], True),
            'ports': [(('right', 'down'), 'in', 'a')],
            'in_chips': False,
        },
        ['outpost:pump', 'outpost:pump_on'],
    )

    # valves: the handwheel is up when it's open, and lights at the foot show open (green) or shut (red). A 1 on its
    # pin opens it, and you can turn its wheel by hand: it stays how you left it until what its wire says changes.
    def wired(c):
        return any(board.sim.read(n)[0] for n in board.sim.ins[c['part']])

    def use_valve(x, y, z, w):
        pos = (x, y, z)
        c = board.comp_at.get(pos)
        is_open = w.get_block(x, y, z).endswith('_on')
        board.data.setdefault('params', {}).setdefault(f'{x},{y},{z}', {})['hand'] = [
            not is_open,
            bool(c and board.sim and wired(c)),
        ]
        name = w.get_block(x, y, z)
        w.set_block(x, y, z, name[:-3] if is_open else name + '_on', w.get_meta(x, y, z))
        return True

    def is_open(b, c):
        p = board.params(c['pos'])
        on = wired(c)
        if 'hand' not in p:
            return on
        if p['hand'][1] == on:
            return p['hand'][0]
        del p['hand']
        return on

    # one valve; the four for one place each are from before
    valves = {
        'valve': 'Valve (right-click to turn it by hand)',
        'valve_house': 'Valve',
        'valve_garden': 'Valve',
        'valve_barrel': 'Valve',
        'valve_lake': 'Valve',
    }
    for name, display in valves.items():
        for on in (False, True):
            parts, tex = appliances.valve(name[6:] or 'house', on)
            B.define(
                f'{name}_on' if on else name,
                display=f'{display.split(" (")[0]} (open)' if on else display,
                hardness=0.6,
                drops=name,
                listed=None if name == 'valve' else False,
                on_use=use_valve,
                connects=SIDE_PIN,
                facing=True,
                shape='model',
                plumb=['front', 'back'],
                texture={**m, **tex, 'top': kit.portrait(parts, tex, 'top')},
                parts=[*parts, *kit.contacts({'right': 'in'})],
            )
        cat.add(
            name,
            {
                'kind': 'sink',
                'display': 'Valve',
                'ports': [(('right', 'down'), 'in', 'a')],
                'in_chips': False,
                'lit': is_open,
            },
            [f'outpost:{name}', f'outpost:{name}_on'],
        )

    # the filter: water goes straight through it; its pin says when it's clogged
    parts, tex = appliances.water_filter()
    B.define(
        'filter',
        display='Water filter (right-click to clean it; 1 bit)',
        hardness=0.8,
        shape='model',
        facing=True,
        plumb=['front', 'back'],
        connects=SIDE_PIN,
        on_use=use_filter,
        texture={**m, **tex, 'top': kit.portrait(parts, tex)},
        parts=[*parts, *kit.contacts({'right': 'out'}, reach=4)],
    )
    cat.add(
        'filter',
        {
            'kind': 'src',
            'display': 'Water filter (1 bit)',
            'ports': [(('right', 'down'), 'out', 'y')],
            'in_chips': False,
            'read': lambda b, c: levels(None),
        },
        ['outpost:filter'],
    )


# ===================== how water moves =====================
WATER_WAYS = ('pipe', 'valve_open', 'filter')  # what lets water through


class Plumbing:
    """Follows pipes through the world. kinds: block name -> (kind, sides, facing) where kind is 'pipe', 'valve',
    'valve_open', 'filter', 'pump', 'intake', or a tank's state key ('house', 'garden', 'barrel')."""

    def __init__(self, world, kinds, limit=4000):
        self.w, self.kinds, self.limit = world, kinds, limit

    def at(self, p):
        name = self.w.get_block(*p)
        k = self.kinds.get(name)
        return (k, self.w.get_meta(*p)) if k else (None, 0)

    def opens(self, k, meta, d):
        return side_of(k[2], meta, d) in k[1]

    def reach(self, start, d0):
        """What water can reach from the block at start going out its side d0: {(kind, filtered): [positions]}.
        Only pipes, open valves and the filter let water through."""
        out = {}
        sx, sy, sz = start
        first = (sx + d0[0], sy + d0[1], sz + d0[2])
        todo, seen = [(first, d0, False)], set()
        while todo and len(seen) < self.limit:
            p, came, filt = todo.pop()
            k, meta = self.at(p)
            if not k or not self.opens(k, meta, (-came[0], -came[1], -came[2])):
                continue
            if (p, filt) in seen:
                continue
            seen.add((p, filt))
            kind = k[0]
            if kind in WATER_WAYS:
                f2 = filt or kind == 'filter'
                for d in DIRS6:
                    if d == (-came[0], -came[1], -came[2]) or not self.opens(k, meta, d):
                        continue
                    todo.append(((p[0] + d[0], p[1] + d[1], p[2] + d[2]), d, f2))
            elif kind != 'valve':
                out.setdefault((kind, filt), []).append(p)
        return out

    def spill(self, start, d0, free):
        """Where the water comes out if the pipe from start, out of its side d0, just ends: the way there, as path
        gives it, the cell it runs into, and the direction. free(cell): can water run into it? None if every end is
        shut or up against something.
        """
        first = tuple(a + b for a, b in zip(start, d0))
        todo, back = [(first, d0)], {(first, d0): None}
        if not self.at(first)[0] and free(first):
            return [], first, d0
        for p, came in todo:
            k, meta = self.at(p)
            rev = (-came[0], -came[1], -came[2])
            if not k or k[0] not in WATER_WAYS or not self.opens(k, meta, rev) or len(todo) > self.limit:
                continue
            ways = [d for d in (came, (0, -1, 0), *DIRS6) if d != rev and self.opens(k, meta, d)]
            on = []
            for d in ways:
                q = tuple(a + b for a, b in zip(p, d))
                kq, mq = self.at(q)
                if kq and self.opens(kq, mq, (-d[0], -d[1], -d[2])) and (q, d) not in on:
                    on.append((q, d))
            if not on:
                out = next((d for d in ways if free(tuple(a + b for a, b in zip(p, d)))), None)
                if out:
                    steps, at, o = [], (p, came), out
                    while at:
                        steps.append((at[0], at[1], o))
                        o = at[1]
                        at = back[at]
                    return steps[::-1], tuple(a + b for a, b in zip(p, out)), out
            for n in on:
                if n not in back:
                    back[n] = (p, came)
                    todo.append(n)
        return None

    def path(self, start, d0, goal):
        """The shortest way the water can go from start, out of its side d0, to a block of the kind goal: the cells
        between them in order, each with the direction the water enters it and the one it leaves by.
        """
        first = tuple(a + b for a, b in zip(start, d0))
        todo, back = [(first, d0)], {(first, d0): None}
        for p, came in todo:  # grows as it goes
            k, meta = self.at(p)
            rev = (-came[0], -came[1], -came[2])
            if not k or not self.opens(k, meta, rev) or len(todo) > self.limit:
                continue
            if k[0] == goal:
                steps, at, out = [], back[p, came], came
                while at:
                    steps.append((at[0], at[1], out))
                    out = at[1]
                    at = back[at]
                return steps[::-1]
            if k[0] not in WATER_WAYS:
                continue
            for d in DIRS6:
                n = tuple(a + b for a, b in zip(p, d)), d
                if d != rev and self.opens(k, meta, d) and n not in back:
                    back[n] = (p, came)
                    todo.append(n)
        return []


class Tanks:
    """The water in the tanks and barrels. Blocks of the same kind that touch are one bigger tank. How many cups are
    in each block is kept in water (so breaking one takes its share), and it settles: the lowest blocks fill first.
    """

    def __init__(self, cells, water, per):
        # cells(): 'x,y,z' -> 'tank' or 'barrel'; water(): 'x,y,z' -> cups; per: what one block holds
        self.cells, self.water, self.per = cells, water, per

    def all(self):
        """Every tank: {'kind', 'cells': lowest first}."""
        left = {tuple(int(v) for v in p.split(',')): k for p, k in self.cells().items()}
        out = []
        while left:
            p, k = left.popitem()
            group, todo = [p], [p]
            while todo:
                q = todo.pop()
                for d in DIRS6:
                    n = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                    if left.get(n) == k:
                        del left[n]
                        group.append(n)
                        todo.append(n)
            out.append({'kind': k, 'cells': sorted(group, key=lambda c: (c[1], c[0], c[2]))})
        return out

    def at(self, p):
        return next((t for t in self.all() if tuple(p) in t['cells']), None)

    def cap(self, t):
        return self.per * len(t['cells'])

    def level(self, t):
        return sum(self.water().get(f'{x},{y},{z}', 0) for x, y, z in t['cells'])

    def fill(self, t, cups):
        """Set how much is in a tank, from the bottom up."""
        left, w = max(0, min(self.cap(t), int(cups))), self.water()
        for y in sorted({c[1] for c in t['cells']}):
            row = [c for c in t['cells'] if c[1] == y]
            here = min(left, self.per * len(row))
            left -= here
            for i, c in enumerate(row):
                w['%d,%d,%d' % c] = here // len(row) + (i < here % len(row))
