"""The outpost's plumbing: pipes, tanks you can see the water in, the pump, valves, the filter and the lake intake,
and how water moves through them.

Water only moves along connected pipe. A pump that's on pulls from whatever its back (intake) side reaches and
pushes into whatever its front (outlet) side reaches. Pipes, open valves and the filter pass water; a closed valve
stops it. Lake water comes in through an intake that sits next to the lake, and it must pass through the filter
on its way to the pump."""
from blocklab import kit
import appliances


LEVELS = 4                      # a tank shows its water in quarters
ALL = ('front', 'back', 'left', 'right', 'up', 'down')
DIRS6 = ((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))


def side_of(facing, meta, d):
    """Which of a block's own sides faces direction d."""
    dx, dy, dz = d
    if dy: return 'up' if dy > 0 else 'down'
    f = meta & 3 if facing else 0
    fx, fz = FACING[f]; rx, rz = FACING[(f + 1) & 3]
    if (dx, dz) == (fx, fz): return 'front'
    if (dx, dz) == (-fx, -fz): return 'back'
    if (dx, dz) == (rx, rz): return 'right'
    return 'left'


# ===================== how they look =====================
def textures(tx):
    G = tx.Grid

    m = {'pipe': kit.MATERIALS['steel'], 'base': kit.MATERIALS['slate'], 'brass': kit.MATERIALS['brass'], 'black': kit.MATERIALS['dark'], 'steel': kit.MATERIALS['steel'], **kit.TERMINALS}

    def tank(level, water, wood=False):
        """A tank's side: a frame round a window; the water shows up to its level."""
        frame, edge = ('#8a6a42', '#6b4f2e') if wood else ('#9aa0a8', '#6c727b')
        t = G('f'); t.frame('e')
        if wood:
            for x in (4, 8, 12): t.rect(x, 1, x, 14, 'e')
            t.rect(1, 3, 14, 3, 'b'); t.rect(1, 12, 14, 12, 'b')
        t.rect(3, 2, 12, 13, 'g') if not wood else t.rect(6, 4, 9, 11, 'g')
        top, bottom = (2, 13) if not wood else (4, 11)
        h = round((bottom - top + 1) * level / LEVELS)
        x0, x1 = (3, 12) if not wood else (6, 9)
        if h: t.rect(x0, bottom - h + 1, x1, bottom, 'w'); t.rect(x0, bottom - h + 1, x1, bottom - h + 1, 'W')
        for y in range(top + 2, bottom, 3): t.px(x1, y, 'k')
        t.rect(x0, top, x0, bottom, 'h')
        return t.tex({'f': frame, 'e': edge, 'g': '#cfe3ee' if not wood else '#3b2a18', 'w': water, 'W': '#9cd0ff',
                      'k': '#5b6b78', 'h': '#f4fbff' if not wood else '#4a3622', 'b': '#5f646b'})

    def lid(wood=False):
        t = G('f'); t.frame('e')
        if wood:
            for x in (4, 8, 12): t.rect(x, 1, x, 14, 'e')
            t.rect(3, 3, 12, 12, 'k')
        else:
            t.rect(5, 5, 10, 10, 'e'); t.rect(6, 6, 9, 9, 'h'); t.rect(7, 4, 8, 4, 'e')
        return t.tex({'f': '#8a6a42' if wood else '#9aa0a8', 'e': '#6b4f2e' if wood else '#6c727b', 'h': '#b8bec6', 'k': '#2a3a4a'})

    t = G('a')
    t.rect(0, 0, 15, 15, 'a')
    for x in range(0, 16, 3):
        for y in range(0, 16, 3): t.px(x + 1, y + 1, 'k')
    strainer = t.tex({'a': '#6d747e', 'k': '#1d2024'})

    return m, {'tank': tank, 'lid': lid, 'strainer': strainer}


def define(api, tx, cat, S, levels, use_filter):
    """Blocks for the plumbing. levels: name -> (state key, capacity) for the tanks."""
    m, T = textures(tx)
    B = api.blocks

    B.define('pipe', display='Pipe', hardness=0.4, shape='pipe', group='pipe', texture=m['pipe'])

    # tanks: one block per quarter of water; the mod swaps them as the level changes
    looks = {'house_tank': ('House tank (16 buckets)', '#3f7fd0', False), 'garden_tank': ('Garden tank (8 buckets)', '#3f9fb0', False),
             'rain_barrel': ('Rain barrel (8 buckets)', '#3f7fd0', True)}
    for name, (display, water, wood) in looks.items():
        for q in range(LEVELS + 1):
            B.define(name if q == 0 else f'{name}_{q}', display=display, hardness=0.8, drops=name, plumb=True,
                     texture={'top': T['lid'](wood), 'side': T['tank'](q, water, wood), 'bottom': m['base']})

    # the lake intake: a strainer on a foot, set next to (or in) the lake
    B.define('intake', display='Lake intake (put it next to the lake)', hardness=0.6, shape='model', plumb=True,
             texture={**m, 'top': tx.icon('rain_barrel'), 'strainer': T['strainer']},
             parts=[{'box': [4, 0, 4, 12, 8, 12], 'tex': {'side': 'strainer', 'top': 'steel'}, 'fit': True},
                    {'box': [3, 8, 3, 13, 9, 13], 'tex': 'steel'},
                    {'box': [5, 9, 5, 11, 11, 11], 'tex': 'pipe'}])

    # the pump: water goes in the back and out the front (the arrow on top)
    for on in (False, True):
        parts, tex = appliances.pump(on)
        B.define('pump_on' if on else 'pump', display='Pump (on)' if on else 'Pump (water in the back, out the front)', hardness=0.8,
                 drops='pump', light=4 if on else 0, connects=True, facing=True, shape='model', plumb=['front', 'back'],
                 texture={**m, **tex, 'top': kit.portrait(parts, tex)}, parts=[*parts, *kit.contacts({'left': 'in', 'right': 'in'}, reach=3)])
    cat.add('pump', {'kind': 'sink', 'display': 'Pump', 'ports': [('all', 'in', 'a')], 'in_chips': False}, ['outpost:pump', 'outpost:pump_on'])

    # valves: the handwheel is up when it's open, and lights at the foot show open (green) or shut (red)
    valves = {'valve_house': 'House tank valve', 'valve_garden': 'Garden tank valve',
              'valve_barrel': 'Rain barrel valve', 'valve_lake': 'Lake valve'}
    for name, display in valves.items():
        for on in (False, True):
            parts, tex = appliances.valve(name[6:], on)
            B.define(f'{name}_on' if on else name, display=f'{display} (open)' if on else f'{display} (shut)', hardness=0.6, drops=name,
                     connects=True, shape='model', plumb=True, texture={**m, **tex, 'top': kit.portrait(parts, tex, 'top')}, parts=[*parts, *kit.contacts('all in')])
        cat.add(name, {'kind': 'sink', 'display': display, 'ports': [('all', 'in', 'a')], 'in_chips': False}, [f'outpost:{name}', f'outpost:{name}_on'])

    parts, tex = appliances.water_filter()
    B.define('filter', display='Water filter (right-click to clean)', hardness=0.8, shape='model', plumb=True, on_use=use_filter,
             texture={**m, **tex, 'top': kit.portrait(parts, tex)}, parts=parts)


# ===================== how water moves =====================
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
            if not k or not self.opens(k, meta, (-came[0], -came[1], -came[2])): continue
            if (p, filt) in seen: continue
            seen.add((p, filt))
            kind = k[0]
            if kind in ('pipe', 'valve_open', 'filter'):
                f2 = filt or kind == 'filter'
                for d in DIRS6:
                    if d == (-came[0], -came[1], -came[2]) or not self.opens(k, meta, d): continue
                    todo.append(((p[0] + d[0], p[1] + d[1], p[2] + d[2]), d, f2))
            elif kind != 'valve':
                out.setdefault((kind, filt), []).append(p)
        return out
