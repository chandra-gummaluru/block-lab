"""The outpost's plumbing: pipes, tanks you can see the water in, the pump, valves, the filter and the lake intake,
and how water moves through them.

Water only moves along connected pipe. A pump that's on pulls from whatever its back (intake) side reaches and
pushes into whatever its front (outlet) side reaches. Pipes, open valves and the filter pass water; a closed valve
stops it. Lake water comes in through an intake that sits next to the lake, and it must pass through the filter
on its way to the pump."""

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

    def metal(base, light, dark):
        t = G('a')
        for y in range(0, 16, 3):
            for x in range((y * 5) % 7, 16, 7): t.px(x, y, 'l')
        for y in range(1, 16, 4):
            for x in range((y * 3) % 5, 16, 9): t.px(x, y, 'd')
        return t.tex({'a': base, 'l': light, 'd': dark})

    m = {
        'pipe': metal('#8b939d', '#a2a9b2', '#757d87'),
        'base': metal('#4c525b', '#59606a', '#40454d'),
        'brass': metal('#b8913a', '#d3ad55', '#987530'),
        'black': metal('#2a2e34', '#343940', '#22252a'),
        'steel': metal('#b9c0c9', '#d5dbe2', '#9ea6b0'),
    }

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

    # pump: blue casing, an arrow on top showing which way the water goes (the front)
    t = G('b'); t.frame('d'); t.arrow('w', 3); t.rect(7, 6, 8, 12, 'w')
    casing_top = t.tex({'b': '#2f6fb0', 'd': '#244f80', 'w': '#e8eef5'})
    t = G('b'); t.frame('d'); t.rect(3, 4, 12, 11, 'd'); t.rect(4, 5, 11, 10, 'b')
    casing = t.tex({'b': '#2f6fb0', 'd': '#244f80'})
    t = G('m')
    for y in range(1, 16, 2): t.rect(0, y, 15, y, 'f')
    fins = t.tex({'m': '#4a4f57', 'f': '#3a3e45'})
    t = G('m'); t.frame('f'); t.rect(6, 6, 9, 9, 'f')
    motor_end = t.tex({'m': '#4a4f57', 'f': '#3a3e45'})

    def actuator(label, on):
        t = G('g'); t.frame('e'); t.rect(2, 2, 13, 8, 'k'); t.text(label, 3, 'w'); t.rect(6, 11, 9, 13, 'l')
        return t.tex({'g': '#c9ced5', 'e': '#8d949e', 'k': '#2b2f37', 'w': '#f2f2ee', 'l': '#5fe08a' if on else '#d9534f'})

    t = G('g'); t.frame('e')
    act_top = t.tex({'g': '#c9ced5', 'e': '#8d949e'})

    # filter: a canister with a label and a window showing how much grit it has caught
    t = G('c'); t.rect(0, 0, 15, 1, 'e'); t.rect(0, 14, 15, 15, 'e'); t.rect(3, 3, 12, 7, 'w'); t.text('FIL', 3, 'k')
    t.rect(5, 9, 10, 12, 'g'); t.rect(5, 11, 10, 12, 'm'); t.rect(2, 0, 2, 15, 'h')
    canister = t.tex({'c': '#3d6e8c', 'e': '#2c5068', 'w': '#eef0f2', 'k': '#2b2f37', 'g': '#cfe3ee', 'm': '#7a5a36', 'h': '#5a8aa8'})
    t = G('e'); t.frame('d'); t.rect(5, 5, 10, 10, 'h')
    canister_top = t.tex({'e': '#8b939d', 'd': '#6c727b', 'h': '#b9c0c9'})

    return m, {'tank': tank, 'lid': lid, 'strainer': strainer, 'casing_top': casing_top, 'casing': casing, 'fins': fins,
               'motor_end': motor_end, 'actuator': actuator, 'act_top': act_top, 'canister': canister, 'canister_top': canister_top}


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
    pump_parts = [{'box': [2, 0, 2, 14, 2, 14], 'tex': 'base'},
                  {'box': [3, 2, 3, 13, 11, 13], 'tex': {'side': 'casing', 'top': 'casing_top'}, 'fit': True},
                  {'box': [4, 11, 5, 12, 16, 11], 'tex': {'side': 'fins', 'x': 'motor_end', 'top': 'casing_top'}, 'fit': True}]
    for on in (False, True):
        B.define('pump_on' if on else 'pump', display='Pump (on)' if on else 'Pump (water in the back, out the front)', hardness=0.8,
                 drops='pump', light=4 if on else 0, connects=True, facing=True, shape='model', plumb=['front', 'back'],
                 texture={**m, 'top': tx.icon('pump'), 'casing': T['casing'], 'casing_top': T['casing_top'], 'fins': T['fins'],
                          'motor_end': T['motor_end']}, parts=pump_parts)
    cat.add('pump', {'kind': 'sink', 'display': 'Pump', 'ports': [('all', 'in', 'a')], 'in_chips': False}, ['outpost:pump', 'outpost:pump_on'])

    # valves: a ball valve with a motor on top; the light on the motor shows open (green) or shut (red)
    valves = {'valve_house': ('House tank valve', 'VH'), 'valve_garden': ('Garden tank valve', 'VG'),
              'valve_barrel': ('Rain barrel valve', 'VB'), 'valve_lake': ('Lake valve', 'VL')}
    for name, (display, label) in valves.items():
        for on in (False, True):
            B.define(f'{name}_on' if on else name, display=f'{display} (open)' if on else f'{display} (shut)', hardness=0.6, drops=name,
                     connects=True, shape='model', plumb=True,
                     texture={**m, 'top': tx.icon('valve'), 'act': T['actuator'](label, on), 'act_top': T['act_top']},
                     parts=[{'box': [4, 4, 4, 12, 12, 12], 'tex': 'brass'},
                            {'box': [7, 12, 7, 9, 13, 9], 'tex': 'steel'},
                            {'box': [4, 13, 4, 12, 16, 12], 'tex': {'side': 'act', 'top': 'act_top'}, 'fit': True}])
        cat.add(name, {'kind': 'sink', 'display': display, 'ports': [('all', 'in', 'a')], 'in_chips': False}, [f'outpost:{name}', f'outpost:{name}_on'])

    B.define('filter', display='Water filter (right-click to clean)', hardness=0.8, shape='model', plumb=True, on_use=use_filter,
             texture={**m, 'top': tx.icon('filter'), 'canister': T['canister'], 'canister_top': T['canister_top']},
             parts=[{'box': [3, 0, 3, 13, 1, 13], 'tex': 'base'},
                    {'box': [4, 1, 4, 12, 14, 12], 'tex': {'side': 'canister', 'top': 'canister_top'}, 'fit': True},
                    {'box': [3, 14, 3, 13, 16, 13], 'tex': 'steel'}])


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
