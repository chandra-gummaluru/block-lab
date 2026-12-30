"""The life of the woods. When it blows hard, now and then a tree comes down. It lies where it fell while its leaves
go, moss comes and the wood rots; then a sapling comes up at its foot, and in time the tree that stood there stands there
again. A sapling somebody plants grows too, and sap runs again where it was taken.

What's under way is in world.woods, saved with the world: a list of dicts, each with the tick it's due and the step it's
at. A tree that's back as it was takes no room in the world's file.
"""

import math
import random

import numpy as np

from .trees import grow

EVERY = 20  # ticks between looks
MOST = 14  # trees down at one time
# how likely one is to fall in a second of each kind of weather
BLOWS = {'windy': 1 / 420, 'storm': 1 / 200}
FALLS = {'oak', 'old oak', 'young oak', 'birch', 'fir', 'old fir', 'pine', 'acacia', 'swamp', 'jungle'}
YOUNG = {'fir': 'young fir', 'old fir': 'young fir', 'pine': 'young fir', 'acacia': 'bush', 'young fir': 'young fir'}
# days: until the leaves are gone, the wood is rotten, all of it is gone, there's a young tree, and a grown one
DAYS = {'leaves': 1, 'rot': 2, 'gone': 3, 'young': 3, 'grown': 4}
PLANTED = {'young': 1, 'grown': 3}  # one that somebody planted
SAP = 30 * 60 * 20
EARTH = {'grass', 'snow', 'dirt', 'sand', 'gravel', 'snow_block', 'turf', 'mud', 'stone'}
WAYS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Forest:
    def __init__(self, room):
        self.room, self.rng = room, random.Random()
        self.quiet = False
        self.tidy = set()  # chunks where something is back as it was

    # ----- small things -----
    @property
    def w(self):
        return self.room.world

    def day(self):
        return 20 * (self.w.settings.get('dayLength') or 1200)

    def due(self, days):
        return self.w.tick_count + int(days * self.day() * self.rng.uniform(0.8, 1.3))

    def on(self):
        return self.w.gen.natural and self.w.settings.get('treesFall', True)

    def loaded(self, cells):
        return all((x >> 4, z >> 4) in self.w.chunks for x, _, z in cells)

    def free(self, x, y, z):
        b = self.room.registry.blocks[self.w.get_block(x, y, z)]
        return b.name == 'air' or b.cross or 'leaves' in b.name or b.name == 'moss'

    def put(self, x, y, z, name, meta=0):
        self.w.set_block(x, y, z, self.room.registry.B[name], meta)

    def far(self, x, z, r):
        return all(math.hypot(p.pos[0] - x, p.pos[2] - z) > r for p in self.room.players.values())

    def tree(self, t):
        """The natural tree at a place: (kind, wood, leaves' block, {cell: meta} of its wood, its leaves, its vines)."""
        gen, blocks = self.w.gen, self.room.registry.blocks
        wood, leaf, trunk, limbs, leaves, vines = gen.tree_at(*t)
        cells = {tuple(c): 0 for c in trunk.tolist()}
        cells.update({tuple(c): 12 for c in limbs.tolist()})
        from .noise import hash3

        kind = gen.tree_kind(gen.keys[t[3]], hash3(t[0], 11, t[1], gen.seed + 9), t[0], t[1])[0]
        return (
            kind,
            blocks[wood].name,
            blocks[leaf].name,
            cells,
            [tuple(c) for c in leaves.tolist()],
            [tuple(c) for c in vines.tolist()],
        )

    # ----- a tree comes down -----
    def blow(self):
        """One of the trees round somebody, if there's one that can fall without landing on anything."""
        ps = list(self.room.players.values())
        if not ps or sum(d['k'] == 'down' for d in self.w.woods) >= MOST:
            return False
        p = self.rng.choice(ps)
        x, z = int(p.pos[0]), int(p.pos[2])
        near = self.w.gen.trees_near(x - 44, z - 44, x + 44, z + 44)
        self.rng.shuffle(near)
        for t in near[:14]:
            if self.far(t[0], t[1], 12) and self.fell(t):
                return True
        return False

    def fell(self, t, way=None):
        x, z, h, _ = t
        if any(d.get('t') and d['t'][:2] == [x, z] for d in self.w.woods):
            return False
        kind, wood, leaf, cells, leaves, vines = self.tree(t)
        all_ = [*cells, *leaves, *vines]
        if kind not in FALLS or not self.loaded(all_):
            return False
        w, B = self.w, self.room.registry.B
        standing = [c for c in cells if c[1] > h]
        if sum(w.get_block(*c) == B[wood] for c in standing) < 0.95 * len(standing):
            return False  # somebody has been at it
        high = max(y for a, y, b in cells if abs(a - x) + abs(b - z) <= 2) - h
        ways = [way] if way else self.rng.sample(WAYS, 4)
        own = set(all_)
        for dx, dz in ways:
            path, y = [], h
            for i in range(2, high + 1):
                a, b = x + dx * i, z + dz * i
                if (a >> 4, b >> 4) not in w.chunks:
                    break
                g = next(
                    (
                        q
                        for q in (y, y + 1, y - 1, y - 2)
                        if w.block_name(a, q, b) in EARTH and self.clear(a, q + 1, b, own)
                    ),
                    None,
                )
                if g is None or not self.far(a, b, 5):
                    break
                y = g
                path.append((a, g + 1, b))
            if len(path) >= max(4, high * 0.55):
                break
        else:
            return False
        for c in all_:
            if w.get_block(*c) in (B[wood], B[leaf], B['vine']):
                w.set_block(*c, 0)
        lying = 4 if dx else 8
        for c in path:
            self.put(*c, wood, lying)
        for k in range(1, 3 if high > 8 else 2):  # what's left standing
            self.put(x, h + k, z, wood)
        # its crown, broken over the end of it
        tops = []
        for i, (a, b, c) in enumerate(path):
            if i < len(path) * 0.45:
                continue
            for s in (-2, -1, 0, 1, 2):
                for up in (0, 1):
                    q = (a + dz * s, b + up, c + dx * s)
                    if (
                        (s or up)
                        and self.rng.random() < (0.62 if abs(s) + up < 2 else 0.3)
                        and self.free(*q)
                        and not self.free(q[0], q[1] - 1, q[2])
                    ):
                        self.put(*q, leaf)
                        tops.append(list(q))
        self.w.woods.append(
            {
                'k': 'down',
                'n': 0,
                'due': self.due(DAYS['leaves']),
                't': list(map(int, t)),
                'logs': [list(c) for c in path],
                'tops': tops,
                'wood': wood,
                'leaf': leaf,
            }
        )
        self.room.sound('crack', x, h + 2, z, 60)
        self.room.sound('crash', path[-1][0], h + 1, path[-1][2], 60)
        self.room.dirty = True
        return True

    def clear(self, x, y, z, own):
        """Room for a trunk to lie: nothing there but what's soft, or the tree itself."""
        return all(self.free(x, y + k, z) or (x, y + k, z) in own for k in range(2))

    # ----- and what comes after -----
    def step(self, d):
        """The next thing to happen to it. Returns False when there's no more."""
        w, B, r = self.w, self.room.registry.B, self.rng
        if d['k'] == 'sap':
            x, y, z, m = d['at']
            back = ((0, -1), (1, 0), (0, 1), (-1, 0))[m & 3]
            if self.free(x, y, z) and w.block_name(x + back[0], y, z + back[1]).endswith('log'):
                self.put(x, y, z, 'sap', m)
            return False
        if d['k'] == 'down':
            logs = [tuple(c) for c in d['logs']]
            if d['n'] == 0:
                for c in d.pop('tops', []):
                    if w.get_block(*c) == B[d['leaf']]:
                        w.set_block(*c, 0)
                for x, y, z in logs:
                    if w.get_block(x, y, z) == B[d['wood']] and w.get_block(x, y + 1, z) == 0 and r.random() < 0.4:
                        self.put(x, y + 1, z, 'moss')
                d['due'] = self.due(DAYS['rot'])
            elif d['n'] == 1:
                for c in logs:
                    if w.get_block(*c) == B[d['wood']]:
                        self.put(*c, 'rotten_log', w.get_meta(*c))
                        up = (c[0], c[1] + 1, c[2])
                        if w.get_block(*up) == 0 and r.random() < 0.25:
                            self.put(*up, r.choice(('mushroom_brown', 'mushroom_brown', 'mushroom_red')))
                d['due'] = self.due(DAYS['gone'])
            else:
                for x, y, z in logs:
                    if w.get_block(x, y, z) in (B['rotten_log'], B[d['wood']]):
                        if w.block_name(x, y + 1, z) in ('moss', 'mushroom_brown', 'mushroom_red'):
                            w.set_block(x, y + 1, z, 0)
                        w.set_block(x, y, z, 0)
                x, z, h, _ = d['t']
                for y in (h + 2, h + 1):
                    if w.get_block(x, y, z) == B[d['wood']]:
                        w.set_block(x, y, z, 0)
                if not self.free(x, h + 1, z) or w.block_name(x, h, z) not in EARTH:
                    return False  # somebody has built there
                self.put(x, h + 1, z, 'young_fir' if 'spruce' in d['leaf'] else 'sapling')
                w.woods.append({'k': 'grow', 'n': 0, 'due': self.due(DAYS['young']), 't': d['t'], 'at': [x, h + 1, z]})
                return False
        elif d['k'] == 'grow':
            return self.taller(d)
        d['n'] += 1
        return True

    def taller(self, d):
        """A sapling becomes a young tree, and that a grown one."""
        w = self.w
        x, y, z = d['at']
        if d.get('t'):
            kind, wood, leaf, cells, leaves, vines = self.tree(d['t'])
        else:
            kind, wood, leaf = d['kind'], d['wood'], d['leaf']
        if d['n'] == 0:
            if w.block_name(x, y, z) not in ('sapling', 'young_fir'):
                return False
            t = grow(YOUNG.get(kind, 'young oak'), random.Random(d['due']))
            have = [[x + a, y + b, z + c, wood, 12 * limb] for (a, b, c), limb in t.wood.items() if b >= 0]
            have += [[x + a, y + b, z + c, leaf, 0] for a, b, c in t.leaves if b >= 0]
        else:
            if w.block_name(x, y, z) != wood:
                return False
            for a, b, c, name, _ in d.pop('young'):
                if w.block_name(a, b, c) == name:
                    w.set_block(a, b, c, 0)
            if not d.get('t'):
                t = grow(kind, random.Random(d['due']))
                cells = {(x + a, y + b, z + c): 12 * limb for (a, b, c), limb in t.wood.items()}
                leaves, vines = [(x + a, y + b, z + c) for a, b, c in t.leaves], []
            have = (
                [[*c, wood, m] for c, m in cells.items() if c[1] >= y]
                + [[*c, leaf, 0] for c in leaves]
                + [[*c, 'vine', 0] for c in vines]
            )
        for a, b, c, name, meta in have:
            if (
                (a >> 4, c >> 4) in w.chunks
                and 0 < b < 127
                and (self.free(a, b, c) if name == wood else w.get_block(a, b, c) == 0 or (a, b, c) == (x, y, z))
            ):
                self.put(a, b, c, name, meta)
        if d['n'] == 0:
            d.update(n=1, due=self.due((DAYS if d.get('t') else PLANTED)['grown']), young=have)
            return True
        if d.get('t'):
            self.tidy |= {((x + a) >> 4, (z + b) >> 4) for a in (-24, -12, 0, 12, 24) for b in (-24, -12, 0, 12, 24)}
        return False

    def forget(self, k):
        """What's as it was before anybody came needn't be saved: one chunk's worth."""
        w = self.w
        e = w.edits.get(k)
        if not e:
            return
        g = w.gen.generate(*k)
        ids, metas = np.asarray(g[0]), np.asarray(g[4])
        for i in [i for i, v in e.items() if v == int(ids[i]) | int(metas[i]) << 16]:
            del e[i]
        if not e:
            del w.edits[k]

    # ----- what people do -----
    def changed(self, x, y, z, old, new, meta):
        if self.quiet:
            return
        w = self.w
        if new in ('sapling', 'young_fir') and len(w.woods) < 400:
            t = w.biome_at(x, z)['key']
            fir = new == 'young_fir'
            kind, wood, leaf = (
                ('fir', 'spruce_log', 'spruce_leaves')
                if fir
                else ('birch', 'birch_log', 'leaves')
                if t == 'birch_forest'
                else ('oak', 'log', 'leaves')
            )
            w.woods.append(
                {
                    'k': 'grow',
                    'n': 0,
                    'due': self.due(PLANTED['young']),
                    'at': [x, y, z],
                    'kind': kind,
                    'wood': wood,
                    'leaf': leaf,
                }
            )
        elif old == 'sap' and new == 'air' and len(w.woods) < 400:
            w.woods.append(
                {
                    'k': 'sap',
                    'n': 0,
                    'due': w.tick_count + int(SAP * self.rng.uniform(0.7, 1.5)),
                    'at': [x, y, z, self.was],
                }
            )

    was = 0  # how the last sap taken faced (room.py says)

    def tick(self):
        w = self.w
        if w.tick_count % EVERY or w.settings.get('worldType', 'normal') == 'empty':
            return
        if (
            self.on()
            and self.room.players
            and self.rng.random() < BLOWS.get(self.room.weather, 0) * (0.3 + 1.4 * self.room.force)
        ):
            self.quiet = True
            self.blow()
            self.quiet = False
        if self.tidy:
            self.forget(self.tidy.pop())
        now = w.tick_count
        for d in [d for d in w.woods if d['due'] <= now][:3]:
            x, z = (d['t'][0], d['t'][1]) if d.get('t') else (d['at'][0], d['at'][2])
            around = [(x + a, 0, z + b) for a in (-12, 0, 12) for b in (-12, 0, 12)]
            if not self.loaded(around) or d['k'] == 'grow' and not self.far(x, z, 3):
                d['due'] = now + 200  # when somebody's about, and not standing in it
                continue
            self.quiet = True
            go_on = self.step(d)
            self.quiet = False
            if not go_on:
                w.woods.remove(d)
            self.room.dirty = True


def add(g):
    """Its blocks, into the registry (content.py)."""
    amber = lambda c: {'pattern': 'polished', 'color': c}
    g.block(
        'sap',
        'Sap',
        {'top': amber('#c8791e'), 'side': amber('#c8791e'), 'pale': amber('#e8a83c')},
        shape='model',
        model={
            'boxes': [
                [6.6, 3, 0, 8.6, 14, 0.7],
                [5.2, 8, 0, 6.8, 12, 0.5],
                [8.4, 5.5, 0, 9.8, 10, 0.5],
                [6.9, 1.4, 0, 8.3, 3.2, 1],
            ],
            'paint': ['side', 'pale', 'side', 'pale'],
            'wall': True,
        },
        hardness=0.3,
        solid=False,
        drops='resin',
    )
    g.reg.items['sap']['listed'] = True
    g.item(
        'resin',
        'Resin',
        {
            'pal': {'a': '#c8791e', 'b': '#e8a83c', 'c': '#f8d684', 'd': '#8f4f12'},
            'rows': [
                '................',
                '................',
                '................',
                '......dd........',
                '.....dbbd.......',
                '....dbccbd......',
                '....dbcbbad.....',
                '...dbbbbbaad....',
                '...dbcbbaaad....',
                '..dbbbbbaaaad...',
                '..dabbbaaaaad...',
                '..daabaaaaaad...',
                '...daaaaaaad....',
                '....dddddddd....',
                '................',
                '................',
            ],
        },
    )
    g.reg.recipes.append({'shapeless': ['resin', 'stick', 'stick'], 'out': ['torch', 4]})
    g.block(
        'rotten_log',
        'Rotten Log',
        {
            'top': {'pattern': 'log_top', 'color': '#8d7a5c', 'rim': '#54432c'},
            'side': {'pattern': 'bark', 'color': '#73603f'},
        },
        hardness=0.8,
        tool='axe',
        drops=[['stick', 1, 3, 1], ['mushroom_brown', 1, 1, 0.3]],
    )
    g.reg.define_block('sapling', display='Sapling', tex='sapling', hardness=0, cross=True)


# ----- in the land from the start -----
WOOD = {
    'forest': 'log',
    'swamp': 'log',
    'birch_forest': 'birch_log',
    'taiga': 'spruce_log',
    'snowy_taiga': 'spruce_log',
    'jungle': 'jungle_log',
}


def strew(gen, data, meta, x0, z0, h, keys):
    """Trees that fell long ago, and sap on some of those that stand, in one chunk (data, meta: by x + z*16 + y*256)."""
    from .noise import hash3

    B, S = gen.reg.B, gen.seed + 787
    r = lambda n: hash3(x0, n, z0, S)
    d, m = data.reshape(128, 16, 16), meta.reshape(128, 16, 16)
    top, bio = h.reshape(16, 16), np.asarray(keys).reshape(16, 16)
    soft = np.asarray(gen.reg.cross, dtype=bool)
    earth = {B[n] for n in ('grass', 'dirt', 'snow', 'snow_block') if n in B}
    k = str(bio[8, 8])
    if k in WOOD and r(1) < 0.3:
        long, along = 4 + int(r(2) * 5), r(3) < 0.5
        a, b = 1 + int(r(4) * (14 - long)), 2 + int(r(5) * 11)
        cells = [(a + i, b) if along else (b, a + i) for i in range(long + 2)]
        y = int(top[cells[0][1], cells[0][0]])
        flat = all(
            int(top[z, x]) == y and d[y, z, x] in earth and (d[y + 1, z, x] == 0 or soft[d[y + 1, z, x]])
            for x, z in cells
        )
        if flat and not (gen.land and gen.land.woods and gen.land.treeless(x0 + cells[0][0], z0 + cells[0][1])):
            old = r(6) < 0.6
            wood = B['rotten_log' if old else WOOD[k]]
            for i, (x, z) in enumerate(cells):
                if i == 1:
                    continue  # it broke off its stump there
                d[y + 1, z, x], m[y + 1, z, x] = wood, 0 if not i else 4 if along else 8
                q = hash3(x0 + x, 9, z0 + z, S)
                d[y + 2, z, x] = B['moss'] if old and q < 0.5 else B['mushroom_brown'] if old and q < 0.62 else 0
                m[y + 2, z, x] = 0
    # sap, on the bark of firs and pines more than the rest
    logs = {B['spruce_log']: 0.05, B['log']: 0.012}
    logs.update(
        {B[n]: 0.05 for n in ('pine_log', 'larch_log', 'cedar_log') if n in B}
        | {B[n]: 0.03 for n in ('maple_log', 'cherry_log') if n in B}
    )
    ys, zs, xs = np.nonzero(np.isin(d, list(logs)) & (m == 0))
    for y, z, x in zip(ys.tolist(), zs.tolist(), xs.tolist()):
        up = y - int(top[z, x])
        if not 2 <= up <= 5:
            continue
        q = hash3(x0 + x, y, z0 + z, S + 1)
        if q > logs[int(d[y, z, x])]:
            continue
        face = int(q * 1e5) & 3
        a, b = ((0, 1), (-1, 0), (0, -1), (1, 0))[face]  # it hangs on that side, with the trunk at its back
        if 0 <= x + a < 16 and 0 <= z + b < 16 and d[y, z + b, x + a] == 0:
            d[y, z + b, x + a], m[y, z + b, x + a] = B['sap'], face
