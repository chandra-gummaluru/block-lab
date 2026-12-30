"""Builds sites/wired-to-survive-hut.json, the world CSC258's groups start from: a hut in a forest clearing by a lake,
and everything the labs need, already cabled.

    python tools/build_hut.py

The land comes from the 'wilds' landscape (blocklab/land.py), so only what's built here is saved. Cables are
conduits: wires inside the ground, the walls and the floors, which are otherwise as they were. A router finds each
one a way of its own. Pipes are blocks, laid underground so that no two of them touch. Every cable ends in a cover
plate with its name on it, where people use it and where that lab's controller goes.
"""

import json, math, random, re, sys, tempfile
from heapq import heappop, heappush
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'blocklab' / 'builtin' / 'outpost')]
import numpy as np
from blocklab.land import Wilds, clearing
from blocklab.room import Room
from blocklab.trees import grow

# what's written on the map in the house: a name, where, whether it's a place or water, and on which side of its mark
# the name goes
PLACES = [
    ['House', 0, -26, 'place', 'w'],
    ['Greenhouse', 15, -25, 'place', 'n'],
    ['Weather Station', 1, -48, 'place', 'e'],
    ['Terrace', 28, -27, 'place', 'e'],
    ['Lookout', -20, -45, 'place', 'n'],
    ['Yard', -22, -14, 'place', 'w'],
    ['Cave', 24, -12, 'place', 'e'],
    ['Campfire', -3, -13, 'place', 's'],
    ['Lake', 3, 6, 'water'],
]
SEED, LAKE = 1825156137, 54  # the valley, and the lake's top layer of water
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
N, E, S_, W = 0, 1, 2, 3
add = lambda p, d: (p[0] + d[0], p[1] + d[1], p[2] + d[2])


class Site:
    def __init__(self, room):
        self.room, self.w = room, room.world
        self.B, self.names = self.w.reg.B, [b.name if b else '' for b in self.w.reg.blocks]
        self.rnd = random.Random(258)
        for cx in range(-7, 7):
            for cz in range(-5, 5):
                self.w.chunk(cx, cz)
        self.top = {}  # (x, z) -> the ground's height, where it has been changed
        self.hidden = set()  # built cells above the ground that cables may go through: inside the thick walls
        self.outlets = []  # where people start laying cable: nothing falls across there
        self.solid = set()  # built cells that cables mustn't go through
        # cell -> net, for cells that belong to a net (its wires, and the parts it joins)
        self.owner = {'wire': {}, 'pipe': {}}
        self.zone = {'wire': {}, 'pipe': {}}  # cell -> the nets it would touch
        self.nets = {'wire': {}, 'pipe': {}}  # net -> [chains of cells]
        # cable -> its ends: [the cells it starts with, the side of the first that's open, its name or None, the
        # plate's turn]
        self.plugs = {}
        self.dug = set()  # cells no cable can go through, because they're dug out later

    # ----- blocks -----
    def set(self, x, y, z, name, meta=0):
        self.w.set_block(x, y, z, self.B[name], meta)

    def get(self, x, y, z):
        return self.names[self.w.get_block(x, y, z)]

    def pick(self, *names):
        return self.rnd.choice(names)

    def H(self, x, z):
        if (x, z) not in self.top:
            self.top[x, z] = self.w.gen.column_info(x, z)[0]
        return self.top[x, z]

    def ground(self, x, z, h, mat='grass', under='dirt'):
        """Make the ground here h high, and clear what stands on it."""
        old = self.H(x, z)
        for y in range(min(h, old) - 2, h):
            self.set(x, y, z, under)
        self.set(x, h, z, mat)
        for y in range(h + 1, max(h, old) + 9):
            if self.get(x, y, z) != 'air':
                self.set(x, y, z, 'air')
        self.top[x, z] = h

    def clear(self, x, z):
        for y in range(self.H(x, z) + 1, self.H(x, z) + 9):
            if self.get(x, y, z) != 'air':
                self.set(x, y, z, 'air')

    def plug(self, net, cells, side, name=None, turn=0, part=None):
        """One end of a cable: it comes out of this side (as in SIX) of the first of these blocks, through a cover
        plate if it has a name. part: what it joins there.
        """
        cells = [cells] if isinstance(cells[0], int) else list(cells)
        self.plugs.setdefault(net, []).append((cells, side, name, turn))
        for c in cells:
            self.claim('wire', net, c)
        if part:
            self.claim('wire', net, part)

    def plate(self, net, cell, back, turn=0):
        """The same, with its name on it. back: the wall it's in (N, E, S_ or W), or SIX's 2 for the floor."""
        self.plug(net, cell, {N: 4, E: 1, S_: 5, W: 0}[back], net, turn)

    def keep(self, x0, y0, z0, x1, y1, z1):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    self.solid.add((x, y, z))

    # ----- cables and pipes -----
    def claim(self, kind, net, p):
        self.owner[kind][p] = net
        for d in SIX:
            self.zone[kind].setdefault(add(p, d), set()).add(net)

    def end(self, kind, net, *cells, part=None):
        """One end of a cable: the cells it starts with, the last of them where the router takes over. part: the block
        it joins there.
        """
        self.nets[kind].setdefault(net, []).append(list(cells))
        for c in cells:
            self.claim(kind, net, c)
        if part:
            self.claim(kind, net, part)

    def call(self, part, name):
        self.room.mods.mods['circuits'].circuits.set_params(part, name=name)

    def cable(self, net, part, block, meta=0, *via, name=None):
        """A sensor or machine standing on the ground or a floor, with its cable going down from under it. via: the
        first cells it goes through. name: what this one is called.
        """
        self.set(*part, block, meta)
        self.solid.add(part)
        if name:
            self.call(part, name)
        self.plug(net, via or (part[0], part[1] - 1, part[2]), 2, part=part)

    def outlet(self, x, y, z, back, net='power'):
        """A power outlet in this block of a wall. Those in the house are on one cable, which starts at the battery
        and runs through the walls and the ground like the others.
        """
        self.plug(net, (x, y, z), {N: 4, E: 1, S_: 5, W: 0}[back], '')
        self.outlets.append((x, z))

    def lead(self, net, cell, part):
        """For a machine with its pin on its side: a wire on the floor beside it, and the cable from under that."""
        self.set(*cell, 'power:wire')
        self.solid.add(cell)
        self.claim('wire', net, cell)
        self.plug(net, (cell[0], cell[1] - 1, cell[2]), 2, part=part)

    def wire_up(self, tries=30):
        """Find every cable a way through solid blocks, from end to end, and put the conduits in. Two of them can lie
        side by side, but not share a block.
        """
        reg, w = self.w.reg, self.w
        ends = {c for es in self.plugs.values() for cells, *_ in es for c in cells}
        good, price = {}, {}

        def cost(p):
            """What a block costs to go through, or None: out of sight of anybody digging is better, and nothing that
            falls, burns or gets chopped down.
            """
            if p not in good:
                b = reg.blocks[w.get_block(*p)]
                ok = (
                    p[1] >= 30
                    and p not in self.dug
                    and p not in self.owner['pipe']
                    and w.takes_conduit(b.id)
                    and not re.search('log|sand|gravel|farmland|ore$', b.name)
                )
                good[p] = None if not ok else 1 + 3 * any(not reg.blocks[w.get_block(*add(p, d))].opaque for d in SIX)
            return good[p]

        def way(tree, goal, taken):
            far = lambda p: sum(abs(a - b) for a, b in zip(p, goal))
            best, back, done = {t: 0 for t in tree}, {}, set()
            todo = [(far(t), 0, t) for t in tree]
            todo.sort()
            while todo:
                _, n, p = heappop(todo)
                if p in done:
                    continue
                done.add(p)
                if p == goal:
                    break
                if len(done) > 150000:
                    return None
                for d in SIX:
                    q = add(p, d)
                    if q in done or q != goal and (q in taken or q in ends or cost(q) is None):
                        continue
                    m = n + (0 if q == goal else cost(q) + price.get(q, 0))
                    if m < best.get(q, 1e9):
                        best[q] = m
                        back[q] = p
                        heappush(todo, (m + far(q), m, q))
            else:
                return None
            path = [goal]
            while path[-1] in back:
                path.append(back[path[-1]])
            return path

        length = lambda n: max(
            sum(abs(a - b) for a, b in zip(p[0][-1], q[0][-1])) for p in self.plugs[n] for q in self.plugs[n]
        )
        order = sorted(self.plugs, key=length)
        for _ in range(tries):
            taken, joined = set(), {}
            for net in order:
                pairs = [(a, b) for cells, *_ in self.plugs[net] for a, b in zip(cells, cells[1:])]
                tree = {self.plugs[net][0][0][-1]}
                for cells, *_ in self.plugs[net][1:]:
                    path = way(tree, cells[-1], taken)
                    if not path:
                        break
                    tree.update(path)
                    pairs += zip(path, path[1:])
                else:
                    joined[net] = pairs
                    taken |= tree
                    continue
                # it's shut in: let it go first
                order.remove(net)
                order.insert(0, net)
                break
            else:
                break
        else:
            raise RuntimeError(f'no way through for {net}')
        for net, pairs in joined.items():
            sides = {}
            for a, b in pairs:
                i = SIX.index(tuple(q - p for p, q in zip(a, b)))
                sides[a] = sides.get(a, 0) | 1 << i
                sides[b] = sides.get(b, 0) | 1 << (i ^ 1)
            plates = {}
            for cells, side, name, turn in self.plugs[net]:
                assert w.takes_conduit(w.get_block(*cells[0])), (net, cells[0], self.get(*cells[0]))
                sides[cells[0]] = sides.get(cells[0], 0) | 1 << side
                if name is not None:
                    plates.setdefault(cells[0], {})[side] = [name, turn]
            for c, o in sides.items():
                w.set_conduit(c, {'o': o, 'p': plates.get(c), 'w': net.startswith('power')})
                self.claim('wire', net, c)
        return {net: list({c for p in pairs for c in p}) for net, pairs in joined.items()}

    def allowed(self, kind, net, p):
        x, y, z = p
        if p in self.solid or y < 33 or (y >= self.H(x, z) and p not in self.hidden):
            return False
        for other in self.zone[kind].get(p, ()):
            if other != net:
                return False
        for k in ('wire', 'pipe'):
            if self.owner[k].get(p, net if k == kind else None) != (net if k == kind else None):
                return False
        n = self.get(x, y, z)
        return n not in ('air', 'water', 'bedrock')

    def shows(self, p):
        """In the side of a bank, where it would be seen: only if there's no other way."""
        x, y, z = p
        return p not in self.hidden and any(y > self.H(x + a, z + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    def route(self, kind, block, tries=8):
        """Join each net's ends through the ground. As on a circuit board, nets may cross at first, at a price that
        goes up every round (and stays up where they keep meeting) until every one has found a way of its own.
        """
        for luck in range(tries):  # now and then it gets stuck: start again, moving them in another order
            paths = self.untangle(kind, random.Random(luck))
            if paths:
                break
        else:
            raise RuntimeError('no way through')
        nets = self.nets[kind]
        order = list(nets)
        for net in order:
            for c in paths[net]:
                self.set(*c, block)
                self.claim(kind, net, c)
            for e in nets[net]:
                for c in e:
                    self.set(*c, block)
        return {n: [*paths[n], *(c for e in nets[n] for c in e)] for n in order}

    def untangle(self, kind, rnd):
        nets = self.nets[kind]
        paths, touch, worn = {}, {}, {}

        def lay(net, sign):
            for c in paths.get(net, ()):
                for q in (c, *(add(c, d) for d in SIX)):
                    t = touch.setdefault(q, {})
                    t[net] = t.get(net, 0) + sign
                    if not t[net]:
                        del t[net]

        clash = lambda net, p: len(touch.get(p, {}).keys() - {net})
        fine = {}

        def ok(net, p):
            if (net, p) not in fine:
                fine[net, p] = self.allowed(kind, net, p)
            return fine[net, p]

        order = sorted(nets, key=lambda n: self.span(nets[n]))
        for turn in range(70):
            price = 0.5 * 1.35 ** min(turn, 14)
            redo = order if turn == 0 else [n for n in order if any(clash(n, c) for c in paths[n])]
            if turn and not redo:
                break
            if '-v' in sys.argv and turn % 5 == 4:
                print(turn, {n: [c for c in paths[n] if clash(n, c)][:2] for n in redo}, flush=True)
            # stuck: move some of the others too
            if turn > 14:
                redo = redo + rnd.sample([n for n in order if n not in redo], 8)
            if turn > 6:
                rnd.shuffle(redo)
            for net in redo:
                lay(net, -1)
                paths[net] = self.join(
                    nets[net],
                    lambda p: ok(net, p),
                    lambda p: 1 + 12 * self.shows(p) + (price + worn.get(p, 0)) * clash(net, p),
                )
                if paths[net] is None:
                    raise RuntimeError(f'{net} is shut in: {nets[net]}')
                lay(net, 1)
            for net in order:
                for c in paths[net]:
                    if clash(net, c):
                        worn[c] = worn.get(c, 0) + (1 if turn < 12 else 4)
        else:
            return None
        return paths

    @staticmethod
    def span(ends):
        return max(sum(abs(a - b) for a, b in zip(p[-1], q[-1])) for p in ends for q in ends)

    @staticmethod
    def join(ends, ok, cost):
        """The cells that join these ends, the cheapest way found."""
        tree, new = {ends[0][-1]}, []
        for end in ends[1:]:
            goal = end[-1]
            back = {t: None for t in tree}
            best = {t: 0 for t in tree}
            far = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1]) + abs(p[2] - goal[2])
            todo = [(far(t), 0, t) for t in tree]
            todo.sort()
            done = set()
            while todo:
                _, n, p = heappop(todo)
                if p in done:
                    continue
                done.add(p)
                # there's no way out of here
                if len(done) > 200000:
                    return None
                if p == goal:
                    break
                for d in SIX:
                    q = add(p, d)
                    if q in done or (q != goal and not ok(q)):
                        continue
                    m = n + (0 if q == goal else cost(q))
                    if m < best.get(q, 1e9):
                        best[q] = m
                        back[q] = p
                        heappush(todo, (m + far(q), m, q))
            else:
                return None
            p = goal
            while p is not None and p not in tree:
                tree.add(p)
                if p != goal:
                    new.append(p)
                p = back[p]
        return new


# the dishes that can be made from what grows here
RECIPES = (
    'salad',
    'baked_potato',
    'vegetable_soup',
    'tomato_soup',
    'pea_soup',
    'barley_soup',
    'boiled_beans',
    'cooked_fish',
    'flask_clean',
)


def build(site):
    import fabricator

    s, rnd, pick = site, site.rnd, site.pick
    SHELF = fabricator.CHEST
    near = lambda x, z: float(clearing(np.array([float(x)]), np.array([float(z)]), SEED)[0])
    noise = lambda x, z, k=0: (
        s.w.gen.land and float(__import__('blocklab.noise', fromlist=['noise2']).noise2(x / 6, z / 6, SEED + 77 + k))
    )
    wall = lambda: pick('cobblestone', 'cobblestone', 'cobblestone', 'stone', 'andesite_rubble', 'stone_bricks')

    # ===================== the lake =====================
    lake = lambda x, z: math.sqrt(((x - 1) / 27) ** 2 + ((z - 7) / 17) ** 2) + (noise(x, z) - 0.5) * 0.28
    for x in range(-56, 60):
        for z in range(-24, 44):
            d = lake(x, z)
            if d < 1:
                s.H(x, z)
                bed = LAKE - min(6, 1 + int((1 - d) * 11))
                s.ground(x, z, bed, 'sand' if d > 0.8 else pick('gravel', 'sand', 'dirt', 'sand'), 'dirt')
                for y in range(bed + 1, LAKE + 1):
                    s.set(x, y, z, 'water')
                if 0.72 < d < 0.93 and rnd.random() < 0.05:
                    s.set(x, LAKE + 1, z, 'lily_pad')
            elif d < 1.9:
                h = min(s.H(x, z), LAKE + 1 + int((d - 1) * 9))
                sandy = d < 1.13 and noise(x, z, 3) > 0.42
                if h < s.H(x, z) or sandy or s.get(x, h, z) != 'grass':
                    s.ground(x, z, h, 'sand' if sandy else 'grass')
                q = rnd.random()
                if s.get(x, h + 1, z) == 'air' and s.get(x, h, z) == 'grass':
                    if d < 1.12 and q < 0.3:
                        s.set(x, h + 1, z, 'cattail')
                        s.set(x, h + 2, z, 'cattail')
                    elif q < 0.3:
                        s.set(x, h + 1, z, pick('tall_grass', 'tall_grass', 'fern', 'shrub'))
    wet = lambda x, z: lake(x, z) < 1

    # ===================== the ground the hut stands on =====================
    Y = 57  # the hut's floor
    for x in range(-36, 22):  # firm ground for the cables: no little caves just under it
        for z in range(-40, 12):
            for y in range(44, s.H(x, z) - 1):
                if s.get(x, y, z) == 'air' and not wet(x, z):
                    s.set(x, y, z, 'stone')
    for x in range(-24, 20):  # level ground, easing into the hill behind
        for z in range(-44, -16):
            far = max(-10 - x, x - 11, -34 - z, 0)
            want = (
                max(s.H(x, z), Y if z < -17 else 56)
                if -16 <= x < 11 and z >= -36 and not (x > 8 and z > -20)
                else s.H(x, z)
            )
            want = min(want, Y + max(0, far - 1) // 2)
            if want != s.H(x, z):
                s.ground(x, z, want)
    for x in range(-2, 5):
        for z in range(-19, -8):
            if not wet(x, z) and s.H(x, z) > 57:
                s.ground(x, z, 57)

    # ===================== the cellar, and the pump room beside it: all fieldstone =====================
    F, C, rooms = 49, 53, [(-6, -28, 8, -20), (-14, -27, -8, -21)]  # the floor, the ceiling
    inside = lambda x, z: any(a <= x <= c and b <= z <= d for a, b, c, d in rooms)
    for a, b, c, d in rooms:
        for x in range(a - 1, c + 2):
            for z in range(b - 1, d + 2):
                for y in range(F, C + 1):
                    if inside(x, z) and F < y < C:
                        s.set(x, y, z, 'air')
                    elif y == F:
                        s.set(x, y, z, pick('stone_bricks', 'cobblestone', 'andesite_rubble', 'stone', 'cobblestone'))
                    elif y == C:
                        s.set(x, y, z, pick('stone', 'cobblestone', 'cobblestone'))
                    else:
                        s.set(x, y, z, wall())
                s.solid.update((x, y, z) for y in range(F, C + 1))
    for z in (-25, -24, -23):  # the way through to the pump room
        for y in (50, 51):
            s.set(-7, y, z, 'air')
        s.set(-7, 52, z, 'spruce_log', 8)
    for x in range(-6, 9):  # beams, on posts
        for z in (-26, -22):
            s.set(x, 53, z, 'spruce_log', 4)

    # A cable's name says what it carries, in three letters, and where the thing at its far end is: 1 the house (and
    # the cellar), 2 the greenhouse, 3 outdoors,
    # 4 the lake, 5 the yard. It's on the cover plate at each end, and it's the name of the chip's pin
    def rows(first, y, reads, zi, drives, zo):
        """The place for a controller: what it reads comes out of the wall at zi and what it drives goes into the one
        across from it, at zo, in the order of the chip's pins and as close together, so that every wire runs
        straight. A chip facing south has its first pin furthest east. None: no cable for that pin.
        """
        for nets, z, back in ((reads, zi, N), (drives, zo, S_)):
            for i, net in enumerate(nets):
                if net:
                    s.plate(net, (first - i, y, z), back)

    def fell(x0, x1, z0, z1):
        """Take down the trees that stand here, crowns and all, but leave their neighbours' alone."""
        trunk = lambda x, z: any(s.get(x, y, z).endswith('log') for y in range(s.H(x, z) + 1, s.H(x, z) + 4))
        near_by = {(x, z) for x in range(x0 - 12, x1 + 13) for z in range(z0 - 12, z1 + 13) if trunk(x, z)}
        gone = {(x, z) for x, z in near_by if x0 <= x <= x1 and z0 <= z <= z1}
        dist = lambda a, b: max(abs(a[0] - b[0]), abs(a[1] - b[1]))
        for x in range(x0 - 5, x1 + 6):
            for z in range(z0 - 5, z1 + 6):
                mine = min((dist((x, z), t) for t in gone), default=99)
                inside_ = x0 <= x <= x1 and z0 <= z <= z1
                if not inside_ and (mine > 5 or min((dist((x, z), t) for t in near_by - gone), default=99) <= mine):
                    continue
                for y in range(s.H(x, z) + 1, s.H(x, z) + 34):
                    n = s.get(x, y, z)
                    if n.endswith('leaves') or (n.endswith('log') and (inside_ or mine < 3)):
                        s.set(x, y, z, 'air')

    # the level ground of the glades, where nothing grows; (x, z, height) of the rocks the plates are in
    s.posts = {}
    s.open = set()
    s.rocks = []

    def stone_at(x, y, z):  # rock lies in patches, not a different one for each block
        v = noise(x * 1.5 + y * 1.1, z * 1.5 - y * 1.7, 7)
        return (
            'andesite_rubble' if v > 0.66 else 'andesite' if v < 0.3 else 'cobblestone' if 0.47 < v < 0.56 else 'stone'
        )

    trodden = lambda x, z: 'gravel' if noise(x * 1.6, z * 1.6, 31) > 0.56 else 'dirt'

    def meadow(x, z):
        v = noise(x * 1.2, z * 1.2, 32)
        return trodden(x, z) if v > 0.7 else 'grass'

    def shelf(x, z):  # bare rock, with soil and grass where some has gathered
        v = noise(x * 1.1, z * 1.1, 33)
        return 'grass' if v > 0.6 else 'dirt' if v > 0.55 else stone_at(x, 60, z)

    def knoll(x, z):
        v = noise(x * 1.3, z * 1.3, 34)
        return stone_at(x, 61, z) if v > 0.64 else trodden(x, z) if v < 0.24 else 'grass'

    def shingle(x, z):  # by the water: gravel, sandier toward the lake, with grass creeping in at the back
        v = noise(x * 1.2, z * 1.2, 35) + (z + 12) * 0.012
        return 'grass' if v < 0.36 else 'dirt' if v < 0.42 else 'sand' if v > 0.7 else 'gravel'

    built = lambda x, z: -11 <= x <= 11 and -35 <= z <= -15 or 10 <= x <= 20 and -35 <= z <= -15
    standing = lambda x, z: (
        s.get(x, s.H(x, z) + 1, z).startswith(
            ('outpost', 'circuits', 'spruce_fence', 'spruce_chest', 'barrel', 'campfire', 'spruce_bench')
        )
        or s.get(x, s.H(x, z), z).startswith(('cobblestone', 'spruce_planks'))
    )

    def glade(xa, xb, za, zb, D, floor):
        """A natural clearing: level from one corner to the other, and as far again as the ground happens to let it,
        in an uneven line. Past that the ground goes back, by easy steps, to how it was.
        """
        fell(xa - 1, xb + 1, za - 1, zb + 1)
        out = lambda x, z: math.hypot(max(xa - x, 0, x - xb), max(za - z, 0, z - zb))
        edge = lambda x, z: 0.4 + 4.6 * noise(x * 1.5, z * 1.5, 41) ** 1.4
        cells = {(x, z): out(x, z) - edge(x, z) for x in range(xa - 13, xb + 14) for z in range(za - 13, zb + 14)}
        for (x, z), q in cells.items():
            sure = xa <= x <= xb and za <= z <= zb
            if not sure and (built(x, z) or wet(x, z) or standing(x, z) or (x, z) in s.open):
                continue
            if sure or q <= 0:
                s.ground(x, z, D, floor(x, z))
                s.open.add((x, z))
                continue
            slack = math.ceil(q * 0.55 + (noise(x * 2, z * 2, 42) - 0.4) * 1.6)
            h = s.H(x, z)
            to = min(max(h, D - max(0, slack)), D + max(0, slack))
            if to != h:
                s.ground(x, z, to, stone_at(x, to, z) if abs(to - h) > 2 and noise(x * 2, z * 2, 43) > 0.6 else 'grass')

    def outcrop(first, n, z, d, D):
        """The rock the plates are in: it comes up out of the ground, stands two or three blocks high behind them, and
        runs out into boulders at both ends.
        """
        lo, hi = first - n - 1, first + 2
        for x in range(lo - 4, hi + 5):
            k = max(lo - x, 0, x - hi)
            v = noise(x * 1.9, z * 3, 44)
            if k > 1 and v < 0.2 + 0.1 * k:
                continue
            s.open.discard((x, z))
            high = 1 if k < 2 else 0
            if k == 0 or v > 0.3 + 0.12 * k:
                s.ground(x, z, D, 'grass' if k else 'dirt')
                s.set(
                    x,
                    D + 1,
                    z,
                    stone_at(x, D + 1, z)
                    if k < 3
                    else pick('andesite_rubble_slab', 'cobblestone_slab', 'andesite_rubble'),
                )
            for b in range(1, 5):  # the ground banked up behind it
                q = (x, z + b * d)
                s.open.discard(q)
                if built(*q) or wet(*q) or standing(*q):
                    break
                top = D + 1 + high + (1 if k == 0 and v > 0.5 and b < 3 else 0) - max(0, b - 2) - k // 2
                if b == 1 and k == 0:
                    top = max(top, D + 2)
                if s.H(*q) < top or b == 1 and k == 0 and s.H(*q) != top and s.H(*q) < D + 4:
                    s.ground(
                        *q,
                        top,
                        stone_at(q[0], top, q[1]) if noise(q[0] * 2, q[1] * 2, 45) > 0.52 else 'grass',
                        'stone' if b == 1 else 'dirt',
                    )
            s.rocks.append((x, z, d))

    def place(first, D, xa, xb, reads, zi, drives, zo, floor, name):
        """One of those out in the open: a level glade with the plates in an outcrop of rock on either side."""
        glade(xa, xb, zi, zo, D, floor)
        for nets, z, d in ((reads, zi, -1), (drives, zo, 1)):
            outcrop(first, len(nets), z, d, D)
        s.outlet(first + 1, D + 1, zi, N, 'power_' + name.lower())
        rows(first, D + 1, reads, zi, drives, zo)
        s.keep(xa, D + 1, zi, xb, D + 4, zo)
        s.solid.update((x, D, z) for x in range(xa, xb + 1) for z in range(zi, zo + 1))

    for z in (-29, -19):  # the water controller, down here with the tanks and the pump: boards between two posts
        for y in (F + 1, F + 2, F + 3):
            for x in range(-7, 4):
                s.set(x, y, z, 'spruce_log' if x in (-7, 3) else 'spruce_planks')
    rows(
        1,
        F + 1,
        ('clg4', 'ice4', 'lvl1', 'lvl2', 'lvl3', 'mud4', 'wet3'),
        -29,
        ('low1', 'pmp1', 'vlv1', 'vlv2', 'vlv3', 'vlv4'),
        -19,
    )
    for y in (50, 51, 52):
        s.set(4, y, -22, 'spruce_log')
    s.outlet(2, F + 1, -29, N)  # power for the controller, at the end of the plates where its first pin is
    # where the electricity comes from, behind the ladder: the generator, the breaker that cuts it off, the battery,
    # and the cable that goes into the wall and to all the house. How full the battery is comes out next to what the
    # water controller reads, and a circuit can work the breaker from across from there
    s.set(5, 50, -28, 'power:generator', N)
    s.cable('brk1', (6, 50, -28), 'power:breaker', N, name='Breaker (brk1, 1 bit)')
    s.cable('bat1', (7, 50, -28), 'power:battery', N, name='Battery (bat1, 3 bits)')
    s.plate('bat1', (-6, F + 1, -29), N)
    s.plate('brk1', (-6, F + 1, -19), S_)
    s.set(8, 50, -28, 'power:cable')
    s.plug('power', (8, 50, -29), 4, part=(8, 50, -28))
    s.solid.update((x, y, -28) for x in range(5, 9) for y in (50, 51, 52))
    s.room.mods.mods['power'].data['mains'] = True
    # at the other end, past the ladder, where things are made: two furnaces under a chimney breast, a chest for ore
    # and coal, wood for charcoal, and along the wall the anvil, the crafting table and another chest
    for z in (-25, -24, -23):
        for y in (50, 51, 52):
            s.set(8, y, z, 'stone_bricks')
    for z in (-25, -23):
        s.set(8, 50, z, 'furnace')
    s.set(8, 50, -26, 'spruce_chest', E)
    s.w.boxes['8,50,-26'] = [
        {'item': 'coal', 'count': 24},
        *({'item': 'power:cable', 'count': n} for n in (64, 64, 32)),
    ]
    s.set(7, 50, -20, 'anvil')
    s.set(6, 50, -20, 'crafting_table')
    s.set(5, 50, -20, 'spruce_chest', S_)
    s.set(8, 50, -21, 'spruce_log', 8)
    s.set(8, 50, -20, 'spruce_log', 8)
    s.set(8, 51, -20, 'spruce_log', 8)
    s.solid.update((8, y, z) for y in (50, 51, 52) for z in range(-28, -19))

    # --- the pump room: the lake and the barrel come in on the west, and go out to one tank or the other
    pipe = lambda *c: s.set(*c, 'outpost:pipe')
    s.set(-11, 50, -24, 'outpost:pump', E)
    s.lead('pmp1', (-11, 50, -23), (-11, 50, -24))
    s.owner['pipe'][-11, 50, -24] = 'pump'
    s.cable('vlv4', (-13, 50, -24), 'outpost:valve', E, name='Lake valve (vlv4, 1 bit)')
    s.cable('vlv3', (-12, 50, -25), 'outpost:valve', S_, name='Rain barrel valve (vlv3, 1 bit)')
    s.cable('vlv1', (-9, 50, -25), 'outpost:valve', N, name='House tank valve (vlv1, 1 bit)')
    s.cable('vlv2', (-9, 50, -23), 'outpost:valve', S_, name='Garden tank valve (vlv2, 1 bit)')
    for c in ((-12, 50, -24), (-10, 50, -24), (-9, 50, -24)):
        pipe(*c)
    # two tanks, one on the other: 16 buckets
    for y in (50, 51):
        s.set(-9, y, -26, 'outpost:tank', N)
    s.call((-9, 50, -26), 'House tank (lvl1, 4 bits)')
    s.call((-9, 51, -26), 'House tank (lvl1, 4 bits)')
    s.solid.update((-9, y, -26) for y in (50, 51))
    s.lead('lvl1', (-8, 50, -26), (-9, 50, -26))
    s.plate('low1', (-10, 51, -28), N)  # the low-water light (Lab 2), beside the tank it's about
    s.end('pipe', 'lake', (-14, 50, -24), (-15, 50, -24))
    s.end('pipe', 'garden', (-9, 50, -22), (-9, 50, -21), (-9, 50, -20))
    s.end(
        'pipe', 'barrel', (-12, 50, -26), (-12, 51, -26), (-12, 52, -26), (-12, 53, -26), (-12, 54, -26), (-12, 55, -26)
    )

    # =====
    # the hut: a frame of dark logs filled in with light boards, on a course of fieldstone, under a roof of walnut
    # shingles that comes down to the ground, with ivy growing up it
    x0, x1, z0, z1 = -5, 5, -32, -20  # the room's walls, with earth banked up outside the long ones
    top = lambda x: 67 - abs(x)  # the roof's height
    north, south = z0 - 1, z1 + 1  # the eaves
    # a post, and beams that lie east to west and north to south
    LOG, ACROSS, ALONG = ('spruce_log', 0), ('spruce_log', 4), ('spruce_log', 8)
    BOARDS = ('pine_planks', 0)
    STONE = lambda: (pick('cobblestone', 'cobblestone', 'cobblestone', 'stone', 'andesite_rubble'), 0)

    def gable(x, y, front):
        """One of the two ends."""
        a, t = abs(x), top(x)
        # the banks on either side, and the foot of the wall
        if a > x1 or y == 58:
            return STONE()
        if y == 61:
            return ACROSS
        # the rafters
        if y == t - 1:
            return LOG
        if y < 61:
            return (
                LOG
                if a == x1 or (a == 1 if front else x == -2)
                else ('glass_pane', 0)
                if front and a in (3, 4)
                else BOARDS
            )
        # a window in the gable, lighting the loft, and a small one at the back
        return ('glass_pane', 0) if y > 62 and (front or a < 2 and y < 65) else BOARDS

    def wall_in(x, y, z):
        """The room's own walls: the foot of stone, boards, and posts."""
        if y == 58:
            return STONE()
        return ALONG if y == 61 else LOG if z in (-30, -26, -22) else BOARDS

    # The ivy comes up from the ground: thick at the back corners, by the front on the left and round the chimney, a few
    # stems of it in between, some of them all the way to the ridge
    twig = random.Random(4)
    stems = {(side, z): twig.choice((0, 0, 0, 0, 0, 2, 3, 6)) for side in (-1, 1) for z in range(north, south + 1)}

    def ivy(x, y, z):
        side = -1 if x < 0 else 1
        clump = lambda z0, high, wide: high * max(0, 1 - abs(z - z0) / wide)
        reach = (
            max(clump(-33, 8, 4.5), clump(-19, 6, 3.2)) if side < 0 else max(clump(-33, 7, 4.5), clump(-27, 2.5, 2))
        ) + twig.uniform(-0.8, 0.8)
        up = y - 57
        if side < 0 and abs(z + 25) < 2 and 59 < y < 65 and twig.random() < 0.6:
            return '_ivy' if twig.random() < 0.5 else '_ivy_thin'
        if up < reach:
            return '_ivy' if twig.random() < 0.85 else '_ivy_thin'
        return '_ivy_thin' if up < reach + 1.2 or up <= stems[side, z] else ''

    for x in range(-9, 10):
        for z in range(north, south + 1):
            t = top(x)
            eave, room = z in (north, south), x0 < x < x1 and z0 < z < z1
            up = 1 if x < 0 else 3
            if not eave:
                s.set(x, 56, z, 'cobblestone' if abs(x) <= x1 else 'dirt')
                s.set(x, Y, z, 'spruce_planks' if room else pick('cobblestone', 'stone') if abs(x) <= x1 else 'dirt')
                s.top[x, z] = Y
            for y in range(Y + 1, 70):
                if y > t:
                    b = ('air', 0)
                elif y == t:
                    b = ALONG if x == 0 else ('walnut_stairs' + ivy(x, y, z), up)
                    # (chances not taken any more: without them everything that's placed after this would move)
                    if x and not eave and y <= 60 + 3.6 * noise(z, x * 9, 5) and z not in (-30, -26, -22):
                        if rnd.random() < 0.05:
                            pick('flower_yellow', 'flower_red', 'flower_blue', 'tall_grass', 'fern')
                elif eave:
                    b = ('air', 0)
                elif z in (z0, z1):
                    b = gable(x, y, z == z1)
                elif y == t - 1:
                    b = ALONG if z % 3 == 0 and room else ('larch_planks', 0)  # the ceiling: boards on rafters
                elif room:
                    b = ('air', 0)
                elif abs(x) == x1:
                    b = wall_in(x, y, z)
                else:
                    b = ('dirt', 0)
                s.set(x, y, z, *b)
            for y in range(Y, 70):
                (
                    s.hidden
                    if north + 1 < z < z1 and not eave and y < min(t, 61) and (abs(x) > x1 or z < z0)
                    else s.solid
                ).add((x, y, z))
    # the ridge
    for z in range(north - 1, south + 2):
        s.set(0, 67, z, *ALONG)
        s.set(0, 68, z, 'walnut_slab')
    # vines hanging from the edge of the roof at either end, clear of the windows
    for x, z, n in (
        (-7, south, 1),
        (-6, south, 2),
        (6, south, 2),
        (7, south, 1),
        (-4, north, 2),
        (-5, north, 3),
        (5, north, 2),
    ):
        for y in range(top(x) - 1, top(x) - 1 - n, -1):
            if s.get(x, y, z) == 'air':
                s.set(x, y, z, 'vine')
    # the stove's pipe, up to a chimney
    for y in range(59, 62):
        s.set(-4, y, -25, 'basalt_brick_wall')
    for y in (62, 63, 64, 65):
        s.set(-4, y, -25, 'stone_bricks')
    s.set(-4, 66, -25, 'stone_brick_wall')
    # the front: a door under a scrap of the plane's skin, shutters by the windows, and a deck along it
    s.set(0, 58, z1, 'mahogany_door', 2)
    s.set(0, 59, z1, 'mahogany_door', 10)
    for x in (-1, 0, 1):
        for z in (-19, -18):
            s.set(x, 60, z, 'white_concrete_slab', 1)
    for x in (-5, -2, 2, 5):
        for y in (59, 60):
            s.set(x, y, south, 'mahogany_shutter', N)
    for x in range(-3, 2):  # firewood along the back
        for y in (58, 59):
            s.set(x, y, north, *ALONG)
    # against a stone post, with a cable down inside it: the wall in front of it is full
    for y in (58, 59):
        s.set(2, y, north, 'cobblestone')
    s.set(2, 60, north, 'cobblestone_slab')
    # one ladder all the way, up the front wall beside the door: from the cellar, where it's on a post, through a
    # hatch in the floor, which is shut, and on up to the loft
    for y in range(50, 57):
        s.set(2, y, -20, 'spruce_log')
        s.set(2, y, -21, 'ladder', S_)
        if y > 52:
            for x, z in ((1, -21), (3, -21), (2, -22)):
                if (y, z) != (53, -22):
                    s.set(x, y, z, 'cobblestone')
    s.set(2, 57, -21, 'mahogany_trapdoor', N | 8)
    s.solid.update((x, y, z) for x in (1, 2, 3) for y in range(50, 58) for z in (-22, -21, -20))
    for y in (50, 51, 52):
        s.set(4, y, -26, 'spruce_log')
    # a loft over the door, to sleep in, at the top of the ladder: three beds under the window, each with a shelf over
    # it, and nothing else
    for x in range(x0 + 1, x1):
        for z in (-24, -23, -22, -21):
            s.set(x, 61, z, *(ACROSS if z == -24 else ('larch_planks', 0)))
    for y in range(58, 62):
        s.set(2, y, -21, 'ladder', S_)
    # heads to the wall
    for x, bed in ((1, 'red_bed'), (-1, 'blue_bed'), (-3, 'green_bed')):
        s.set(x, 62, -21, bed, S_ | 8)
        s.set(x, 62, -22, bed, S_)
    # and a rail along the edge
    for x in range(-3, 4):
        s.set(x, 62, -24, 'spruce_fence')
    # a dormer on the east side of it, with a door out to a deck laid on the roof
    for x in (3, 4, 5):
        for z in (-24, -23, -22, -21):
            s.set(x, 65, z, 'walnut_slab')
            if x < 5:
                s.set(x, 64, z, 'larch_planks')
    for z in (-24, -21):
        for y in (62, 63):
            s.set(4, y, z, *LOG)
        s.set(3, 63, z, *BOARDS)
    s.set(3, 63, -22, 'air')
    for y in (62, 63):
        s.set(3, y, -23, 'air')
        s.set(4, y, -22, 'glass_pane')
    s.set(4, 62, -23, 'mahogany_door', E)
    s.set(4, 63, -23, 'mahogany_door', E | 8)
    for x in (1, -1, -3):
        s.set(x, 63, z1, 'teak_shelves', S_)
    dk = range(-25, -19)
    for x in range(5, 9):
        for z in dk:
            for y in range(62, 65):
                s.set(x, y, z, 'air')
            s.set(x, 61, z, 'spruce_planks')
            if x == 8:
                s.set(x, 60, z, *(LOG if z in (-25, -20) else ('air', 0)))
            if x == 8 or z in (-25, -20):
                s.set(x, 62, z, 'spruce_fence')
    s.set(5, 62, -24, 'turf')
    s.set(5, 63, -24, 'flower_red')
    s.set(5, 62, -21, 'turf')
    s.set(5, 63, -21, 'fern')

    # Everything with a job has its own wall. Across from the door is everything about temperature: the display (Lab
    # 3), one row at eye level, with the dial, what it's showing and the reading; and left of the post, what the
    # heating goes by (Lab 4), the dial for how warm it should be in here and the thermometer
    for i, net in enumerate(('sel1', 'lbl1', 'sgn1', 'ten1', 'one1')):
        s.plate(net, (i - 1, 59, z0), N)
    s.plate('set1', (-4, 59, z0), N)
    s.set(-3, 59, z0 + 1, 'outpost:thermometer', 1 << 2)
    s.call((-3, 59, z0 + 1), 'Indoor temperature sensor (tmp1, 5 bits)')
    s.plug('tmp1', (-3, 59, z0), 4, part=(-3, 59, z0 + 1))
    s.solid.add((-3, 59, z0 + 1))
    # The beacon (Labs 1 and 5), on the right past the hatch: the switch's plate, and the light's two over it, so that
    # one piece of wire between them joins the two. The light's cable comes out in the floor of the deck too, where
    # the light itself goes The house light (Lab 1): its circuit goes on the floor in the corner under that, with an
    # outlet at the foot of the wall beside it, and its cable goes up the wall to where the light goes
    s.plate('lgt1', (4, 58, z0), N)
    s.plate('lgt1', (4, 60, z0), N)
    s.outlet(2, 58, z0, N)
    # and more, wherever somebody might need one: by the back wall, by the workshop, and in the loft, between the beds
    for x, y, z, b in ((-5, 58, -30, W), (3, 58, z1, S_)):
        s.outlet(x, y, z, b)
    s.plug('power', [(-2, y, z1) for y in (62, 61, 60)], 5, '')
    # and outside, by the front door and at the back: from there the players run cable to where they build
    s.outlet(5, 58, z1, N)
    s.outlet(-5, 58, z0, S_)
    s.plug('power', (5, 58, -25), 1, part=(4, 58, -25))  # the workshop's own
    s.plate('swt1', (5, 59, -29), E)
    s.plate('bcn3', (5, 61, -29), E)
    s.plug('bcn3', (7, 61, -23), 2, 'bcn3', 1)
    # on the left, the kitchen, round the stove that heats the house (Lab 4): a counter, the stove to cook on, and the
    # oven, with the food in the chest at the end and the recipes on a shelf in the wall over the counter
    s.cable('fur1', (-4, 58, -25), 'outpost:furnace', E)
    s.set(-4, 58, -28, 'spruce_chest', W)
    s.w.boxes['-4,58,-28'] = [
        {'item': i, 'count': n}
        for i, n in (
            ('ration', 16),
            ('ration', 16),
            ('ration', 16),
            *[('flask_clean', 1)] * 12,
            ('potato', 12),
            ('carrot', 6),
            ('onion', 6),
            ('cabbage', 4),
            ('lettuce', 4),
            ('tomato', 4),
            ('wooden_bowl', 8),
            ('coal', 6),
        )
    ]
    s.set(-5, 60, -27, 'teak_shelves', W)
    s.w.boxes['-5,60,-27'] = [{'item': 'recipe_' + i, 'count': 1} for i in RECIPES]
    s.set(-4, 58, -26, 'stove', E)
    s.set(-4, 58, -27, 'kitchen_counter', E)
    s.set(-4, 58, -24, 'oven', E)
    # the front door opens by itself
    for z in (z1 + 1, z1 - 1):
        s.set(0, 58, z, 'pressure_plate')
    # on the right, past the hatch, the workshop, all in one row along the wall: the computer, with the screen on top
    # of it and the keyboard on a slab in front, and then its bus toward the window. What's plugged in stands on it:
    # the disk drive, the Fabricator and the chip tester, 0 to 2. The last socket is for Lab 7's radio. The shelves
    # over it are set into the wall: disks, scrapped parts, and the schematics
    rack = lambda z, box: (s.set(5, 60, z, 'teak_shelves', E), s.w.boxes.__setitem__(f'5,60,{z}', box))
    for i, z in enumerate((-23, -22, -21)):
        rack(z, [dict(x) for x in SHELF[i * 9 : i * 9 + 9]])
    s.room.mods.mods['outpost'].outpost['state']()['schematics'] = True
    s.set(4, 58, -25, 'outpost:computer', W)
    s.set(4, 59, -25, 'outpost:screen', W)
    s.set(3, 58, -25, 'spruce_slab', 0)
    s.set(3, 59, -25, 'outpost:keyboard', W)
    for z, b in ((-24, 'outpost:disk_drive'), (-23, 'outpost:fabricator'), (-22, 'circuits:tester'), (-21, None)):
        s.set(4, 58, z, 'outpost:serial_bus_on' if b else 'outpost:serial_bus', W)
        if b:
            s.set(4, 59, z, b, W)
    rack(
        -25,
        [{'item': 'outpost:disk', 'count': 1} for _ in range(4)]
        + [
            {'item': 'outpost:schematic_disk', 'count': 4},
            *(
                {'item': f'outpost:schematic_{n}', 'count': 4}
                for n in ('radio', 'battery', 'daylight', 'soldering_iron')
            ),
        ],
    )
    # the scrapped parts
    state = s.room.mods.mods['outpost'].outpost['state']()
    rack(-24, fabricator.scrap(state.pop('materials')))
    state['unpacked'] = True
    # and the books, set into the wall over the stools, across from the schematics: a shelf for each person, which
    # fills up as the labs open (books.py)
    for z in (-23, -22, -21):
        s.set(-5, 60, z, 'bookshelf', W)
    # it's a hut to get through a winter in: two sawn logs to sit on by the stove, what they've stored, and what they
    # use hung on the walls. Nothing soft but the beds
    s.set(-4, 58, -22, 'log_stool')
    s.set(-3, 58, -21, 'log_stool')
    s.set(-4, 58, -21, 'sack')
    s.set(4, 58, -27, 'spruce_chest', E)
    s.set(4, 58, -26, 'crate')
    s.set(-4, 58, -31, 'bucket')
    s.set(-4, 60, -29, 'dried_herbs', W)
    s.set(-2, 60, -21, 'coiled_rope', S_)
    for z in (-28, -27, -26):  # a map of the whole valley, on the wall by the table
        for y in (59, 60):
            s.set(4, y, z, 'wall_map', E)
    s.set(-5, 60, -28, 'teak_shelves', W)
    s.w.boxes['-5,60,-28'] = [
        {'item': i, 'count': n}
        for i, n in (
            ('wooden_bowl', 1),
            ('wooden_bowl', 1),
            ('wooden_bowl', 1),
            ('tomato', 1),
            ('onion', 1),
            ('carrot', 1),
            ('potato', 1),
            ('cabbage', 1),
            ('lettuce', 1),
        )
    ]
    # a table to eat at
    for x in (-1, 0):
        s.set(x, 58, -27, 'spruce_table')
        s.set(x, 58, -28, 'spruce_chair', N)
        s.set(x, 58, -26, 'spruce_chair', S_)
    # what came off the plane, in a chest beside the front door
    s.set(2, 58, -19, 'spruce_chest', N)
    s.solid.add((2, 58, -19))
    # nothing grows right in front of it, or where players start
    bare = {(x, z) for x in range(-1, 4) for z in range(-19, -14)} | {
        (x, z) for x in (-8, -7, -6) for z in (-15, -14, -13)
    }
    s.w.boxes['2,58,-19'] = [
        {'item': i, 'count': n}
        for i, n in (
            ('outpost:beacon', 1),
            ('iron_axe', 1),
            ('iron_pickaxe', 1),
            ('iron_shovel', 1),
            ('pliers', 1),
            ('pliers', 1),
            ('pliers', 1),
            ('power:soldering_iron', 1),
            ('power:soldering_iron', 1),
            ('power:daylight', 1),
            ('wooden_pail', 1),
            ('torch', 24),
            ('flint_and_steel', 1),
            ('flint_and_steel', 1),
            ('bandage', 6),
        )
    ]

    # ===================== round the hut =====================
    for net, x, z, b in (
        ('wet3', -11, -32, 'sensor_rain'),
        ('day3', 0, -35, 'daylight'),
        ('tmp3', 6, -35, 'thermometer'),
    ):
        s.cable(
            net,
            (x, s.H(x, z) + 1, z),
            'outpost:' + b,
            name='Outdoor temperature sensor (tmp3, 5 bits)' if net == 'tmp3' else None,
        )
    bx, bz = 3, -18
    h = 57
    for x in (2, 3, 4, 5):
        for z in (bz, bz + 1):
            s.ground(x, z, h)
    # its water goes out to the east, and down
    s.cable('lvl3', (bx, h + 1, bz), 'outpost:rain_barrel', E, name='Rain barrel (lvl3, 3 bits)')
    s.end('pipe', 'barrel', (bx + 1, h + 1, bz), (bx + 1, h, bz), (bx + 1, h - 1, bz))
    s.solid.add((bx + 1, h + 1, bz))

    for x in range(-5, 6):  # the deck, and a step down from it
        for z in (-19, -18, -17):
            if (x, z) in ((bx, bz), (bx + 1, bz)):
                continue
            if s.H(x, z) != 57:
                s.ground(x, z, 57)
            s.set(x, 57, z, 'spruce_planks')
    for x in (-1, 0, 1, 2):
        if s.H(x, -16) < 57:
            s.set(x, s.H(x, -16) + 1, -16, 'spruce_slab')
    for x in (-8, -7, -6, 6, 7, 8):
        s.clear(x, -19)
        s.set(x, s.H(x, -19) + 1, -19, pick('flower_red', 'flower_yellow', 'flower_blue', 'fern', 'shrub'))

    # =====
    # the greenhouse: a long glass roof on a timber frame, over beds with irrigation channels between them
    # its walls, and how high the roof is over a column
    G = 58
    gx0, gx1, gz0, gz1 = 11, 19, -33, -17
    mid = 15
    high = lambda x: G + 3 + min(4, 4 - abs(x - mid)) + 0
    for x in range(gx0 - 1, gx1 + 2):
        for z in range(gz0 - 1, gz1 + 2):
            s.ground(x, z, G if gx0 <= x <= gx1 and gz0 <= z <= gz1 else max(G - 1, min(G + 1, s.H(x, z))))
            [s.set(x, y, z, 'air') for y in range(G + 1, G + 10) if s.H(x, z) < y]
    for x in range(gx0, gx1 + 1):
        for z in range(gz0, gz1 + 1):
            end, side = z in (gz0, gz1), x in (gx0, gx1)
            rib = z in (gz0, -29, -25, -21, gz1)
            t = high(x)
            if end or side:
                s.set(x, G, z, 'cobblestone')
                post = side and rib or end and x in (13, 17)
                s.set(
                    x,
                    G + 1,
                    z,
                    'spruce_log'
                    if post
                    else pick('stone_bricks', 'cobblestone', 'cobblestone')
                    if side
                    else 'pine_planks',
                )
                for y in range(G + 2, t):
                    s.set(x, y, z, 'spruce_log' if post else 'glass')
            else:
                s.set(x, G, z, 'gravel')
            s.set(x, t, z, *(ALONG if x == mid or side else ('spruce_log', 4) if rib else ('glass',)))
            s.solid.update((x, y, z) for y in range(G, t + 1))
    s.set(gx0, G + 1, -20, 'spruce_door', W)
    s.set(gx0, G + 2, -20, 'spruce_door', W | 8)
    # the beds: four rows, with a channel between each two, from the tank at the far end down to the path
    beds = {
        12: ('lettuce', 'tomato', 'onion'),
        14: ('potato', 'potato', 'carrot'),
        16: ('cabbage', 'beans', 'potato'),
        18: ('tomato', 'barley', 'wheat'),
    }
    for x, kinds in beds.items():
        for z in range(-31, -21):
            s.set(x, G, z, 'farmland_wet')
            s.set(
                x,
                G + 1,
                z,
                f'{kinds[(z + 31) * 3 // 10]}_crop_{rnd.choice((0, 1, 1, 2, 2))}' if rnd.random() < 0.85 else 'air',
            )
    for x in (13, 17):
        for z in range(-31, -21):
            s.set(x, G + 1, z, 'outpost:channel_wet')
    for x in (14, 16):
        s.set(x, G, -31, 'gravel')
        s.set(x, G + 1, -31, 'outpost:channel_wet')
    for x in (12, 18):
        s.set(x, G, -31, 'gravel')
        s.set(x, G + 1, -31, 'air')
    s.solid.update((x, G, z) for x in range(gx0, gx1 + 1) for z in range(gz0, gz1 + 1))
    for x in (12, 13, 17, 18):
        s.set(
            x,
            G + 1,
            -32,
            'barrel' if x == 12 else pick('spruce_leaves', 'flower_red', 'fern') if x != 18 else 'spruce_chest',
            *((N,) if x == 18 else ()),
        )
    s.w.boxes[f'18,{G + 1},-32'] = [
        {'item': i, 'count': n}
        for i, n in (
            ('wheat_seeds', 8),
            ('barley_seeds', 8),
            ('tomato', 4),
            ('beans', 6),
            ('potato', 6),
            ('carrot', 6),
            ('iron_hoe', 1),
            ('outpost:channel', 8),
        )
        if i in s.w.reg.items
    ]
    s.cable('lvl2', (mid, G + 1, -31), 'outpost:tank', S_, name='Garden tank (lvl2, 3 bits)')
    s.end('pipe', 'garden', (mid, G + 1, -32), (mid, G, -32), (mid, G - 1, -32))
    s.set(gx1, G + 1, -20, 'pine_planks')
    s.set(gx1 - 1, G + 1, -20, 'outpost:thermometer', 2 << 2)
    s.call((gx1 - 1, G + 1, -20), 'Greenhouse temperature sensor (tmp2, 5 bits)')
    s.plug('tmp2', (gx1, G + 1, -20), 1, part=(gx1 - 1, G + 1, -20))
    s.solid.add((gx1 - 1, G + 1, -20))
    s.cable('htr2', (13, G + 1, -18), 'outpost:heater', N)
    # a post up to the vents, with their cable in it
    for y in (G + 1, G + 2):
        s.set(17, y, -18, 'spruce_log')
    s.cable('vnt2', (17, G + 3, -18), 'outpost:vents', N, (17, G + 2, -18), (17, G + 1, -18), (17, G, -18))

    # its two dials (Lab 4) across from the door, either side of the temperature sensor, and the frost light outside,
    # by the door
    for net, z in (('set2', -21), ('dft2', -19)):
        s.set(gx1, G + 2, z, 'pine_planks')
        s.set(gx1, G + 1, z, 'pine_planks')
        s.plate(net, (gx1, G + 1, z), E)
    s.set(gx1, G + 2, -20, 'pine_planks')
    s.ground(10, -21, G)
    s.set(gx0, G + 1, -21, 'pine_planks')
    s.set(gx0, G + 2, -21, 'pine_planks')
    [s.set(x, G + 1, z, 'air') for x in (9, 10) for z in (-22, -21, -20) if s.H(x, z) <= G]
    s.plate('frs2', (gx0, G + 1, -21), E)

    # ===================== the other controllers, each where its work is =====================
    # the weather station: a clearing dug into the slope behind the house, among the instruments, with a mast
    place(3, 58, -7, 9, ('sel1', 'tmp1', 'tmp2', 'tmp3'), -57, ('lbl1', 'one1', 'sgn1', 'ten1'), -38, meadow, 'Weather')
    for y in range(s.H(-2, -38) + (2 if s.get(-2, 59, -38) != 'air' else 1), 65):
        s.set(-2, y, -38, 'spruce_fence')
    s.set(-3, 64, -38, 'wool')
    s.set(-3, 63, -38, 'wool')
    # the heating: a shelf of rock in the hillside, beside the greenhouse, with the firewood
    place(
        31,
        60,
        23,
        34,
        ('dft2', 'set1', 'set2', 'tmp1', 'tmp2', 'tmp3'),
        -33,
        ('frs2', 'fur1', 'htr2', 'vnt2'),
        -21,
        shelf,
        'Heating',
    )
    for z in (-28, -27, -26, -25):
        s.ground(22, z, 59, stone_at(22, 59, z))
        s.ground(21, z, 58, stone_at(21, 58, z))
        s.open -= {(21, z), (22, z)}
    for z, k in ((-28, 2), (-27, 2), (-26, 1)):
        s.ground(35, z, 60)
        for y in range(k):
            s.set(35, 61 + y, z, 'spruce_log', 4)
    # the lookout, on the knoll over the house: for the beacon. (The first pin is the clock's, which goes in there by
    # hand)
    place(-19, 61, -26, -15, (None, 'day3', 'swt1'), -53, ('bcn3',), -37, knoll, 'Lookout')
    fell(-24, -16, -36, -18)  # with a view down to the lake
    for z in (-41, -40):
        s.clear(-28, z)
        s.set(-28, s.H(-28, z) + 1, z, 'spruce_log')

    # ===================== the lake line: an intake, and the filter on the way up =====================
    ix = -9
    iz = min(z for z in range(-14, 6) if wet(ix, z)) + 1
    s.set(ix, LAKE, iz, 'outpost:intake', N)
    for y in range(s.H(ix, iz), LAKE):
        s.set(ix, y, iz, 'cobblestone')
    fz = iz - 5
    f = s.H(ix, fz)
    for z in range(fz - 2, fz + 3):
        for x in (ix - 1, ix, ix + 1):
            s.ground(x, z, f)
    s.set(ix, f + 1, fz, 'outpost:filter', N)
    s.end('pipe', 'raw', (ix, LAKE, iz - 1))
    s.claim('pipe', 'raw', (ix, LAKE, iz))
    s.H(ix, iz - 1)
    s.end('pipe', 'raw', (ix, f + 1, fz + 1), (ix, f, fz + 1), (ix, f - 1, fz + 1))
    s.end('pipe', 'lake', (ix, f + 1, fz - 1), (ix, f, fz - 1), (ix, f - 1, fz - 1))
    s.solid.update((ix, y, fz) for y in range(f - 3, f + 2))
    if s.H(ix, iz - 1) <= LAKE:
        s.ground(ix, iz - 1, LAKE + 1, 'sand')
    s.lead('clg4', (ix + 1, f + 1, fz), (ix, f + 1, fz))  # from the pin on its right, into the ground
    # what watches the lake is by the intake
    for net, x, z, b, m in (('ice4', ix - 3, iz - 1, 'sensor_ice', S_), ('mud4', ix + 3, iz - 3, 'sensor_mud', E)):
        if s.H(x, z) <= LAKE:
            s.ground(x, z, LAKE + 1, 'sand')
        s.clear(x, z)
        s.cable(net, (x, s.H(x, z) + 1, z), 'outpost:' + b, m)

    # ===== the point: sand and rock running out into the lake, where the fishing machine stands =====
    D = LAKE + 1
    plank = lambda: pick(*['spruce_planks'] * 7, 'larch_planks', 'pine_planks')

    def point(x, z):  # under 1 on the point, more in the water beside it
        side = abs(x + 19.5 - 1.4 * math.sin(z / 4)) / (3.9 - 0.16 * z) + (noise(x, z, 11) - 0.5) * 0.5
        return max(side, 1 + (z - 8) / 5 + (noise(x, z, 12) - 0.5) * 0.4 if z > 5 else 0)

    gear = {
        'arm5': (-19, 7),
        'rel5': (-17, 5),
        'cut5': (-21, 5),
        'lin5': (-17, 2),
        'out5': (-22, 2),
        'flt5': (-23, -1),
        'fsh5': (-20, 0),
        'cht5': (-18, -2),
        'store': (-16, -2),
    }
    flat = {(x + a, z + b) for x, z in gear.values() for a in (-1, 0, 1) for b in (-1, 0, 1)}
    for x in range(-31, -11):
        for z in range(-9, 17):
            q = 0 if (x, z) in flat else point(x, z)
            if not wet(x, z) or q > 1.7:
                continue
            h = D if q < 1 else max(s.H(x, z), LAKE - 1 - int((q - 1) * 6))
            rock = noise(x, z, 13) > 0.74
            s.ground(
                x,
                z,
                h,
                pick('stone', 'cobblestone', 'andesite_rubble', 'gravel') if rock else 'grass' if q < 0.72 else 'sand',
                'stone' if rock else 'dirt',
            )
            for y in range(h + 1, LAKE + 1):
                s.set(x, y, z, 'water')
            if 0.8 < q < 1 and (x, z) not in flat and not rock and rnd.random() < 0.35:
                s.set(x, h + 1, z, 'cattail')
                s.set(x, h + 2, z, 'cattail')
    land = {(x, z) for x in range(-31, -11) for z in range(-9, 17) if s.H(x, z) == D and s.top.get((x, z)) == D}
    # no cable shows at the water's edge
    s.solid.update(
        (x, LAKE - i, z)
        for x, z in land - flat
        if any((x + a, z + b) not in land for a in (-1, 0, 1) for b in (-1, 0, 1))
        for i in range(5)
    )
    for x, z, k in ((-15, 0, 1), (-24, 2, 1), (-21, 8, 1), (-17, 8, 1)):  # boulders
        if (x, z) in land and (x, z) not in gear.values():
            for y in range(k):
                s.set(x, D + 1 + y, z, pick('stone', 'andesite_rubble', 'cobblestone'))
    # a short jetty on posts, off the end of it
    end = max(z for x, z in land if x in (-19, -18))
    for z in range(end - 1, end + 6):
        for x in (-19, -18):
            s.set(x, D, z, plank())
    for x, z, k in ((-20, end + 1, 1), (-17, end + 1, 0), (-20, end + 5, 2), (-17, end + 5, 1), (-17, end + 3, 0)):
        for y in range(s.H(x, z) + 1, D + 1 + k):
            s.set(x, y, z, 'spruce_log' if y <= D else 'spruce_fence')

    # ===================== the yard: a gravelly bank at the water's edge =====================
    wx0, wx1, wz0 = -30, -14, -23
    glade(-29, -15, wz0, -5, D, shingle)
    s.ground(wx1, -2, D, 'gravel', 'cobblestone')
    s.solid.update((wx1, y, -2) for y in range(LAKE - 5, D + 1))
    for z in (-10, -9):
        s.clear(wx0 - 2, z)
        s.set(wx0 - 2, s.H(wx0 - 2, z) + 1, z, 'barrel')
    s.keep(wx0, D, wz0, wx1, D + 4, -3)
    # what the controller reads comes out of the wall at the back, and what it drives goes into one across from it, by
    # the water: in the order of its pins, as in the cellar
    outcrop(-18, 8, wz0, -1, D)
    for x in range(-23, -16):
        for z in (-4, -3):
            s.ground(x, z, D, 'cobblestone', 'cobblestone')
            s.set(x, D + 1, z, stone_at(x, D + 1, z))
            s.open.discard((x, z))
    for x, b in ((-24, 'andesite_rubble'), (-25, 'andesite_rubble_slab'), (-16, 'cobblestone_slab')):
        s.set(x, D + 1, -4, b)
    s.outlet(-17, D + 1, wz0, N, 'power_yard')
    rows(
        -18,
        D + 1,
        ('bai5', None, 'flt5', 'fsh5', 'ful5', 'ice4', 'lin5', 'out5'),
        wz0,
        ('arm5', 'cht5', 'cut5', 'rel5'),
        -4,
    )
    # behind the boxes, so their backs don't show from the point
    for x in range(-22, -18):
        s.set(x, D + 1, -2, stone_at(x, D + 1, -2))
    dev = lambda net, b, m=S_: s.cable(net, (gear[net][0], D + 1, gear[net][1]), 'outpost:' + b, m)
    dev('arm5', 'arm')
    dev('rel5', 'reel', E)
    dev('cut5', 'cutter', W)
    dev('lin5', 'line_in', E)
    dev('out5', 'line_out', W)
    dev('flt5', 'float_sensor', W)
    dev('fsh5', 'hook_sensor')
    dev('cht5', 'chute', E)
    fx, fz_ = gear['store']
    s.set(fx, D + 1, fz_, 'outpost:fish_store', W)
    s.solid.add((fx, D + 1, fz_))
    s.plug('ful5', (fx, D, fz_), 2, part=(fx, D + 1, fz_))
    # where the ground is soft, for worms
    bait = (-33, -8)
    s.clear(*bait)
    s.cable('bai5', (bait[0], s.H(*bait) + 1, bait[1]), 'outpost:bait_box', E)

    # An outlet at the near side of each of those places, on a cable of its own to the one by the plates. The players
    # run cable to it from one on the house (the back for the weather station, the lookout and the yard, the front for
    # the heating)
    for name, x, z, back in (
        ('weather', -8, -39, N),
        ('lookout', -14, -39, N),
        ('yard', -14, -19, W),
        ('heating', 22, -22, E),
    ):
        dx, dz = {N: (0, 1), W: (1, 0), E: (-1, 0)}[back]
        y = s.H(x + dx, z + dz) + 1
        s.ground(x, z, y - 1)
        s.set(x, y, z, 'stone_bricks')
        s.outlet(x, y, z, back, 'power_' + name)
        s.solid.add((x, y, z))
        s.open.discard((x, z))
        s.posts[name] = (x, y, z)
        s.clear(x + dx, z + dz)
        s.open.add((x + dx, z + dz))

    # ===================== a bench along the front wall, the fire, and what's lying about =====================
    s.set(-5, s.H(-5, -19) + 1, -19, 'barrel')
    for x in (-4, -3):
        s.set(x, 58, -19, 'spruce_bench', N)
    # what hangs out here: snowshoes by the door, and a net to mend
    s.set(1, 59, -19, 'snowshoes', N)
    s.set(-1, 59, -19, 'fishing_net', N)
    s.set(3, 58, -19, 'wood_pile', N)
    s.set(4, 58, -19, 'crate')
    # a place to sit by the fire: a round of gravel built out over the water's edge, with a kerb of rubble and a low
    # wall on the lake side, a bench and logs round it, and a pole over the fire to hang a pot from
    fire = (-3, -13)
    fy = s.H(*fire)
    for x in range(fire[0] - 5, fire[0] + 6):
        for z in range(fire[1] - 5, fire[1] + 6):
            d = math.dist((x, z), fire)
            # (where players start, and what watches the water)
            if d > 4.3 or x < -6 or x == -6 and z >= -12:
                continue
            s.clear(x, z)
            s.ground(
                x,
                z,
                fy,
                pick('andesite_rubble', 'cobblestone', 'andesite_rubble')
                if d > 3.3
                else pick('gravel', 'gravel', 'gravel', 'gravel', 'andesite_rubble')
                if d > 1.5
                else 'cobblestone',
            )
            for y in (fy + 1, fy + 2, fy + 3):
                s.set(x, y, z, 'air')
            if d > 3.6 and z > fire[1] + 1:
                s.set(
                    x,
                    fy + 1,
                    z,
                    pick('andesite_rubble_wall', 'cobblestone_wall', 'andesite_rubble_wall')
                    if abs(x - fire[0]) > 1
                    else pick('andesite_rubble_slab', 'cobblestone_slab'),
                )
    s.set(*add((fire[0], fy, fire[1]), (0, 1, 0)), 'campfire', 12)
    s.w.jobs[f'{fire[0]},{fy + 1},{fire[1]}'] = {'wood': 10 * 60 * 20}
    for z in (fire[1] - 1, fire[1] + 1):
        for y in (1, 2):
            s.set(fire[0], fy + y, z, 'spruce_fence')
    for z in (-1, 0, 1):
        s.set(fire[0], fy + 3, fire[1] + z, 'spruce_slab', 0)
    for z in (-15, -14, -13):
        s.set(-6, fy + 1, z, 'spruce_bench', W)
    for x in (-4, -3, -2):
        s.set(x, fy + 1, -16, 'spruce_log', 4)
    for x, z, b in (
        (-1, -11, 'log_stool'),
        (-5, -10, 'log_stool'),
        (0, -12, 'log_stool'),
        (-1, -15, 'bucket'),
        (-5, -16, 'fern'),
        (-1, -16, 'flower_yellow'),
    ):
        s.set(x, fy + 1, z, b)
    # firewood under a little roof across the path, and the block it's split on
    for z in range(-15, -10):
        s.clear(6, z)
        s.ground(6, z, fy, 'cobblestone')
        [s.set(6, y, z, 'air') for y in range(fy + 1, fy + 5)]
        s.set(6, fy + 4 - 1, z, 'walnut_slab')
    for z in (-15, -11):
        for y in (1, 2):
            s.set(6, fy + y, z, 'spruce_fence')
    for z, k in ((-14, 2), (-13, 2), (-12, 1)):
        for y in range(k):
            s.set(6, fy + 1 + y, z, 'wood_pile', W)
    s.clear(5, -10)
    s.ground(5, -10, fy)
    s.set(5, fy + 1, -10, 'spruce_log')
    for z in range(-16, -7):  # the path from the deck down to the lake, between stones
        for x in range(0, 5):
            c = 1.5 + 0.25 * (z + 16)
            d = abs(x - c)
            if d < 1.9 and not wet(x, z):
                if s.get(x, s.H(x, z) + 1, z) not in ('air', 'spruce_slab'):
                    s.clear(x, z)
                if d < 1.1:
                    s.set(x, s.H(x, z), z, pick('gravel', 'gravel', 'cobblestone'))
                elif s.get(x, s.H(x, z), z) in ('grass', 'sand', 'dirt', 'gravel') and rnd.random() < 0.45:
                    s.set(x, s.H(x, z), z, 'andesite_rubble')
    stumps = {(22, -19), (-17, -27), (38, -27)}
    for x, z in sorted(stumps):
        if (
            near(x, z) < 1
            and not wet(x, z)
            and (x, s.H(x, z) + 1, z) not in s.solid
            and s.get(x, s.H(x, z) + 1, z) in ('air', 'tall_grass', 'fern', 'shrub')
        ):
            s.set(x, s.H(x, z) + 1, z, 'spruce_log')

    # scrub growing back over the clearing
    for x in range(-30, 48):
        for z in range(-40, 30):
            if near(x, z) > 1.15 or wet(x, z):
                continue
            h = s.H(x, z)
            if (x, z) in bare:
                if s.get(x, h + 1, z) in (
                    'tall_grass',
                    'fern',
                    'shrub',
                    'dead_bush',
                    'berry_bush',
                    'mushroom_brown',
                    'spruce_leaves',
                ):
                    s.set(x, h + 1, z, 'air')
                continue
            if s.get(x, h, z) != 'grass' or s.get(x, h + 1, z) not in ('air', 'tall_grass'):
                continue
            q = rnd.random() / (1.5 if near(x, z) > 0.7 else 0.8)
            if q < 0.16:
                s.set(x, h + 1, z, 'shrub')
            elif q < 0.32:
                s.set(x, h + 1, z, 'fern')
            elif q < 0.5:
                s.set(x, h + 1, z, 'tall_grass')
            elif q < 0.515:
                s.set(x, h + 1, z, pick('dead_bush', 'berry_bush', 'mushroom_brown'))
            elif q < 0.53 and near(x, z) > 0.75 and s.get(x + 1, h + 1, z) == 'air':
                for a, b, c in ((0, 1, 0), (0, 2, 0), (1, 1, 0), (-1, 1, 0), (0, 1, 1), (0, 1, -1)):
                    if s.get(x + a, h + b, z + c) in ('air', 'tall_grass', 'fern', 'shrub'):
                        s.set(x + a, h + b, z + c, 'spruce_leaves')

    # ===== the hill the cave is in: ledges of bare rock, grass and trees on top, and lower mounds round it =====
    # the way in, at the foot of its west face
    mx, mz = 23, -12
    my = s.H(mx, mz)
    rock = lambda: pick('stone', 'stone', 'stone', 'andesite', 'andesite_rubble', 'cobblestone')

    def beds(x, y, z):
        """The rock at a place: it lies in patches that lean and run on from block to block, not a different one for
        each.
        """
        v = noise(x * 1.5 + y * 1.1, z * 1.5 - y * 1.7, 7)
        return (
            'andesite_rubble' if v > 0.68 else 'andesite' if v < 0.3 else 'cobblestone' if 0.5 < v < 0.53 else 'stone'
        )

    mounds = [
        (44, -27, 9, 7),
        (32, -35, 8, 6),
        (50, 2, 8, 7),
        (54, -13, 10, 9),
        (36, -45, 9, 6),
        (19, -5, 4, 2),
        (14, -34, 5, 3),
    ]

    def raised(x, z):
        h = base = s.H(x, z)
        # how far from the terrace
        away = max(22 - x, x - 35, -35 - z, z + 20) + (noise(x * 1.9, z * 1.9, 4) - 0.5) * 1.6
        # the greenhouse, the terrace, the lake, and the way up to the cave
        if (
            9 <= x <= 21
            and -36 <= z <= -18
            or 21 <= x <= 35
            and -35 <= z <= -20
            or wet(x, z)
            or x <= 23
            and abs(z - mz) <= 2
        ):
            return base
        if x <= 12 and z > -32:
            return base
        q = ((x - 37) / 14.6) ** 2 + ((z + 11) / 13) ** 2 + (noise(x, z, 7) - 0.5) * 0.4
        if q < 1:
            h = max(
                h,
                57
                + round(
                    13 * (1 - q) ** (0.42 if abs(z - mz) < 7 and x < 31 else 0.75)
                    + (noise(x * 2.3, z * 2.3, 8) - 0.5) * 3
                ),
            )
        for cx, cz, rr, up in mounds:
            q = math.hypot(x - cx, z - cz) / rr + (noise(x, z, 9) - 0.5) * 0.5
            if q < 1:
                h = max(h, base + round(up * (1 - q * q)))
        # enough rock over the opening
        if 24 <= x <= 32 and abs(z - mz) <= 4:
            h = max(h, my + 5 + round(3 * noise(x * 2.1, z * 2.1, 6)) - (x == 24) * (abs(z - mz) // 2))
        # it comes down to the terrace in ledges
        if away < 9:
            h = max(
                min(h, 61 + round(max(0, away) * 1.25 + (noise(x * 2.7, z * 2.7, 9) - 0.35) * 2.6)),
                min(base, 61) if away < 2 else base,
            )
        shore = lake(x, z)
        return h if shore > 1.5 else min(h, base + int((shore - 1) * 9))

    up_to = {(x, z): raised(x, z) for x in range(9, 66) for z in range(-56, 14)}
    for (x, z), h in up_to.items():
        if h <= s.H(x, z):
            continue
        steep = max(h - up_to.get((x + a, z + b), h) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        bare_rock = (
            steep >= 2
            and noise(x * 1.7, z * 1.7, 3) > 0.3
            or noise(x, z, 10) > 0.66
            or math.dist((x, z), (mx + 2, mz)) < 5.5
        )
        s.ground(x, z, h, beds(x, h, z) if bare_rock else 'grass', 'stone')
        if rnd.random() < (0.12 if bare_rock else 0.35):
            s.set(x, h + 1, z, pick('fern', 'tall_grass', 'shrub', 'fern', 'mushroom_brown'))
    # boulders that came down from it
    for cx, cz, rr in (
        (21, -7, 1.6),
        (22, -15, 1.3),
        (18, -9, 1.1),
        (24, -4, 1.9),
        (17, -3, 1.4),
        (29, 1, 1.5),
        (40, -30, 2),
        (30, -31, 1.7),
        (21, -4, 1),
        (47, -6, 1.8),
        (23.6, -8, 1.5),
        (24, -16, 1.4),
        (22, -9, 0.9),
    ):
        if wet(cx, cz) or 20 <= cx <= 37 and -36 <= cz <= -17:
            continue
        cy = s.H(int(cx), cz) + 0.4
        for x in range(int(cx) - 3, int(cx) + 5):
            for z in range(cz - 3, cz + 4):
                for y in range(s.H(x, z) + 1, int(cy + rr) + 2):
                    if (
                        math.dist((x, y, z), (cx, cy, cz)) < rr + (noise(x * 3 + y, z * 3, 12) - 0.5) * 0.8
                        and not (x <= 23 and abs(z - mz) <= 2)
                        and s.get(x, y, z) in ('air', 'tall_grass', 'fern', 'shrub', 'mushroom_brown')
                    ):
                        s.set(x, y, z, rock())
    for (x, z), h in up_to.items():  # and where a side of it shows, the same patches
        for y in range(56, h):
            if s.get(x, y, z) == 'stone' and any(
                s.get(x + a, y, z + b) in ('air', 'tall_grass', 'fern', 'shrub')
                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
            ):
                s.set(x, y, z, beds(x, y, z))
    path = [(mx, my, mz), (32, my - 6, mz), (44, 44, -5), (37, 36, 2), (22, 25, -2), (16, 15, -14)]
    pts = []
    for (ax, ay, az), (bx, by, bz) in zip(path, path[1:]):
        n = int(math.dist((ax, az), (bx, bz)) * 2)
        pts += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n, az + (bz - az) * i / n) for i in range(n)]
    pts.append(path[-1])
    hollow = set()
    floor = {}
    for i, (px, y, pz) in enumerate(pts):
        near_mouth = i < 14
        r = 1.75 + (noise(i * 2, 5, 6) - 0.5) * 0.5 if near_mouth else 1.7 + noise(i, 3, 5) * 1.3
        if not near_mouth:
            px += math.sin((i - 14) / 7) * 1.2
            pz += math.sin((i - 14) / 9) * 1.2
        for x in range(int(px - 4), int(px + 5)):
            for z in range(int(pz - 4), int(pz + 5)):
                if math.hypot(x - px, z - pz) > r:
                    continue
                base = math.floor(y)
                floor[x, z, base // 12] = min(floor.get((x, z, base // 12), 999), base)
                for k in range(
                    0,
                    (4 if math.hypot(x - px, z - pz) < 1.3 else 3 if math.hypot(x - px, z - pz) < 2 else 2)
                    if near_mouth
                    else 4
                    if math.hypot(x - px, z - pz) > r - 1
                    else 5,
                ):
                    hollow.add((x, base + 1 + k, z))
    s.solid.update(c for h_ in hollow for c in (h_, *(add(h_, d) for d in SIX)))  # and no cable shows in its walls
    s.dug = {c for h_ in hollow for c in (h_, *(add(h_, d) for d in SIX))} | {
        (x, y, z) for x in range(mx, mx + 10) for y in range(my - 6, my + 8) for z in range(mz - 4, mz + 5)
    }

    # ===== the grounds: grass that slopes where it used to step, and old trees round the clearing =====
    plants = (
        'air',
        'tall_grass',
        'fern',
        'shrub',
        'flower_red',
        'flower_yellow',
        'flower_blue',
        'dead_bush',
        'berry_bush',
        'mushroom_brown',
        'spruce_leaves',
    )
    on_grass = lambda x, z: s.get(x, s.H(x, z), z) == 'grass'
    for x in range(-30, 40):
        for z in range(-44, 24):
            if near(x, z) > 1.1 or wet(x, z) or not on_grass(x, z) or (x, z) in bare:
                continue
            h = s.H(x, z)
            if s.get(x, h + 1, z) not in plants or s.get(x, h + 2, z) not in ('air', 'cattail'):
                continue
            up = [
                f
                for f, (a, b) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0)))
                if not wet(x + a, z + b) and s.H(x + a, z + b) == h + 1 and on_grass(x + a, z + b)
            ]
            if len(up) == 1 or len(up) == 2 and (up[1] - up[0]) % 2:
                s.set(x, h + 1, z, 'turf_stairs', up[0])

    # the house, the greenhouse, the labs' places, the cave, and the paths between them
    taken = [
        (-10, -35, 10, -8),
        (-14, -38, -9, -10),
        (9, -36, 21, -14),
        (20, -30, 22, -14),
        (-17, -36, -13, -14),
        (-23, -37, -17, -26),
        (-33, -4, -11, 15),
        (-34, -10, -31, -7),
        (-9, -40, 7, -34),
        (17, -16, 27, -7),
        (-4, -18, 6, 0),
    ]
    grown = []  # (x, z, how much room it has, its cells: {place: block})
    soft = {*plants, 'air', 'turf_stairs', 'leaves', 'spruce_leaves'}
    in_taken = lambda x, z, m=0: any(a - m <= x <= c + m and b - m <= z <= d + m for a, b, c, d in taken)

    def plant(x, z, big=False):
        """One tree, if there's room for the whole of it: what grows in that part of the forest (worldgen.py), or an old
        one. A tree that would have to lose a part doesn't grow there.
        """
        key = s.w.biome_at(x, z)['key']
        # firs keep together, here as in the rest of the forest
        firs = (
            key in ('taiga', 'snowy_taiga', 'mountains')
            or noise(x / 2.2, z / 2.2, 88) + rnd.uniform(-0.12, 0.12) > 0.52
        )
        if big:
            kind, wood, leaf, room = (
                ('old fir', 'spruce_log', 'spruce_leaves', 5) if firs else ('old oak', 'log', 'leaves', 6)
            )
        else:
            kind, wood, leaf, room = s.w.gen.tree_kind('taiga' if firs else 'forest', rnd.random(), x, z)
            if kind.startswith('old'):
                return
        r = random.Random(rnd.random())
        foot = 2 if big else 0
        spot = [(x + i, z + k) for i in range(-foot, foot + 1) for k in range(-foot, foot + 1)]
        if (
            any(math.dist((x, z), g[:2]) < max(room, g[2]) for g in grown)
            or any(in_taken(*c, 1) or c in s.open or c in bare or wet(*c) for c in spot)
            or any(s.get(a, s.H(a, b), b) not in ('grass', 'dirt', 'sand') for a, b in spot)
            or max(s.H(*c) for c in spot) - min(s.H(*c) for c in spot) > 2
            or lake(x, z) < 1.06
        ):
            return
        t, g = grow(kind, r), s.H(x, z) + 1
        at = lambda c: (x + c[0], g + c[1], z + c[2])
        cells = {at(c): (leaf,) for c in t.leaves}
        # (the roots go down to the ground, and no further)
        cells |= {at(c): (wood, 12 if limb else 0) for c, limb in t.wood.items() if g + c[1] > s.H(x + c[0], z + c[2])}
        if any(
            s.get(*c) not in soft or in_taken(c[0], c[2]) or (c[0], c[2]) in s.open and c[1] < s.H(c[0], c[2]) + 6
            for c in cells
        ):
            return
        for c, b in cells.items():
            if len(b) > 1 or s.get(*c) in ('air', *plants):
                s.set(*c, *b)
        grown.append((x, z, room, cells))

    x0_, z0_, x1_, z1_ = Wilds.PLANTED
    spot_in = lambda: (rnd.randrange(x0_, x1_), rnd.randrange(z0_, z1_))
    for _ in range(1500):
        plant(*spot_in(), big=True)
    for _ in range(9000):
        x, z = spot_in()
        if near(x, z) > 1 or rnd.random() < 0.3:  # few of them in the clearing
            plant(x, z)
    # thicker woods round the glades, right up to their edges
    ring = sorted({(x + a, z + b) for x, z in s.open for a in range(-8, 9) for b in range(-8, 9)} - s.open)
    rnd.shuffle(ring)
    for x, z in ring[:900]:
        plant(x, z)
    for x in range(-44, 48):  # and what grows under them
        for z in range(-60, 34):
            if (
                on_grass(x, z)
                and not wet(x, z)
                and s.get(x, s.H(x, z) + 1, z) == 'air'
                and (x, z) not in bare
                and (x, z) not in s.open
                and rnd.random() < 0.3
                and any(math.dist((x, z), g[:2]) < 4 for g in grown)
            ):
                s.set(
                    x,
                    s.H(x, z) + 1,
                    z,
                    pick(
                        'fern',
                        'bracken',
                        'shrub',
                        'tall_grass',
                        'tall_grass',
                        'mushroom_brown',
                        'raspberry_bush',
                        'blueberry_bush',
                        'young_fir',
                    ),
                )
    # whatever is left hanging in the air of trees that were taken down goes too
    woody = {
        (x, y, z)
        for x in range(-50, 60)
        for z in range(-62, 34)
        for y in range(s.H(x, z) + 1, min(127, s.H(x, z) + 30))
        if s.get(x, y, z).endswith(('leaves', 'log'))
    }
    todo = [c for c in woody if s.get(*c).endswith('log') and c[1] <= s.H(c[0], c[2]) + 2] + [
        c for c in woody if c[0] in (-50, 59) or c[2] in (-62, 33)
    ]
    held = set(todo)
    near_ = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
    while todo:
        c = todo.pop()
        for d in near_:
            q = add(c, d)
            if q in woody and q not in held:
                held.add(q)
                todo.append(q)
    for c in woody - held:
        if c[1] > s.H(c[0], c[2]) + 3:
            s.set(*c, 'air')
    # and stumps with no tree
    for c in [
        c for c in held if s.get(*c) in ('birch_log', 'log', 'pine_log', 'larch_log') and c[1] <= s.H(c[0], c[2]) + 1
    ]:
        up = [y for y in range(c[1], c[1] + 5) if s.get(c[0], y, c[2]).endswith('log')]
        if len(up) < 4 and not any(
            s.get(c[0] + a, y, c[2] + b).endswith('leaves')
            for a in range(-2, 3)
            for b in range(-2, 3)
            for y in range(c[1], c[1] + 5)
        ):
            for y in up:
                s.set(c[0], y, c[2], 'air')
    print(
        len(grown),
        'trees;',
        len(woody - held),
        'loose leaves',
    )

    # ===================== lay it all =====================
    # the few pipes first: the cables find a way round them
    laid = {'pipe': s.route('pipe', 'outpost:pipe'), 'wire': s.wire_up()}

    seen_ = [c for cells in laid['pipe'].values() for c in cells if s.shows(c)]
    print(len(seen_), 'cells of pipe show in a bank:', seen_[:12])

    for x in range(-50, 62):  # a bank two or more high is rock, not bare earth
        for z in range(-58, 30):
            low = min(s.H(x + a, z + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if s.H(x, z) - low < 2 or -10 <= x <= 9 and -34 <= z <= -19:
                continue
            for y in range(low + 1, s.H(x, z) + 1):
                if s.get(x, y, z) == 'dirt' and (x, y, z) not in s.owner['wire'] and (x, y, z) not in s.owner['pipe']:
                    s.set(x, y, z, rock())

    s.plants = {b.name for b in s.w.reg.blocks if b.cross and b.name not in ('torch', 'vine')}
    # the undergrowth: thickest along the edge of a glade, in patches, each with its own few plants; and a scattering
    # in the grass everywhere
    kinds = [
        ('raspberry_bush', 'raspberry_bush', 'bracken', 'tall_grass'),
        ('foxglove', 'fern', 'bracken'),
        ('bluebell', 'bluebell', 'bluebell', 'fern'),
        ('blueberry_bush', 'blueberry_bush', 'heather', 'moss'),
        ('daisy', 'daisy', 'tall_grass', 'clover'),
        ('bracken', 'bracken', 'fern'),
        ('young_fir', 'shrub', 'fern', 'moss'),
        ('lupine', 'lupine', 'tall_grass'),
        ('shrub', 'berry_bush', 'fern'),
        ('heather', 'heather', 'moss', 'tall_grass'),
    ]
    spots = [(rnd.randrange(-46, 50), rnd.randrange(-62, 30), rnd.choice(kinds)) for _ in range(330)]
    for x in range(-46, 50):
        for z in range(-62, 30):
            if (
                (x, z) in bare
                or wet(x, z)
                or (x, z) in s.open
                or not on_grass(x, z)
                or s.get(x, s.H(x, z) + 1, z) not in ('air', 'tall_grass')
            ):
                continue
            edge_ = min(
                (abs(a) + abs(b) for a in range(-4, 5) for b in range(-4, 5) if (x + a, z + b) in s.open), default=9
            )
            if rnd.random() < (0.72 if edge_ < 4 else 0.5 if edge_ < 7 else 0.3):
                s.set(x, s.H(x, z) + 1, z, pick(*min(spots, key=lambda c: (c[0] - x) ** 2 + (c[1] - z) ** 2)[2]))
    # short grass and a few flowers in the open, where they're no trouble: what you build takes their place
    for x, z in sorted(s.open):
        if (
            on_grass(x, z)
            and s.get(x, s.H(x, z) + 1, z) == 'air'
            and rnd.random() < 0.5 * max(0, noise(x * 1.6, z * 1.6, 51) - 0.35)
        ):
            s.set(x, s.H(x, z) + 1, z, pick('tall_grass', 'tall_grass', 'clover', 'daisy'))
    rim = sorted({(x + a, z + b) for x, z in s.open for a in range(-3, 4) for b in range(-3, 4)} - s.open)
    rnd.shuffle(rim)
    logs = []
    for x, z in bare:
        if s.get(x, s.H(x, z) + 1, z) in s.plants:
            s.set(x, s.H(x, z) + 1, z, 'air')
    free = lambda x, z: (
        (x, z) not in s.open
        and not wet(x, z)
        and on_grass(x, z)
        and (x, z) not in bare
        and all(math.dist((x, z), o) > 3.5 for o in s.outlets)
        and s.get(x, s.H(x, z) + 1, z)
        in plants
        + (
            'bracken',
            'daisy',
            'clover',
            'heather',
            'moss',
            'bluebell',
            'foxglove',
            'lupine',
            'young_fir',
            'raspberry_bush',
            'blueberry_bush',
        )
    )
    for x, z in rim:  # trees that came down long ago, mossy, with mushrooms on them; and boulders
        if any(math.dist((x, z), l) < 11 for l in logs):
            continue
        ex, ez = rnd.choice(((1, 0), (0, 1)))
        run = [(x + ex * i, z + ez * i) for i in range(rnd.choice((3, 4, 4, 5)))]
        if all(free(*c) and s.H(*c) == s.H(x, z) for c in run):
            logs.append((x, z))
            y = s.H(x, z) + 1
            kind = pick('spruce_log', 'birch_log', 'log')
            for c in run:
                s.set(c[0], y, c[1], kind, 4 if ex else 8)
                s.set(c[0], y + 1, c[1], pick('moss', 'moss', 'moss', 'mushroom_brown', 'mushroom_red', 'air'))
    stones = []
    for x, z in rim[::-1]:
        if len(stones) > 26 or any(math.dist((x, z), l) < 5 for l in stones + logs) or not free(x, z):
            continue
        stones.append((x, z))
        y = s.H(x, z) + 1
        for c, h_ in ((x, z), 1), ((x + 1, z), rnd.random() < 0.6), ((x, z + 1), rnd.random() < 0.5):
            if h_ and free(*c) and s.H(*c) == y - 1:
                s.set(c[0], y, c[1], stone_at(c[0], y, c[1]))
                s.set(c[0], y + 1, c[1], pick('moss', 'air', 'air', 'andesite_rubble_slab') if c == (x, z) else 'air')
    for x, z, d in s.rocks:  # bushes and ferns on the outcrops, hanging over their front here and there
        y = s.H(x, z + d) + 1
        v = noise(x * 2.1, z * 5, 4)
        if s.get(x, y, z + d) in plants and s.get(x, y - 1, z + d) in ('grass', 'dirt') and rnd.random() < 0.6:
            s.set(x, y, z + d, pick('fern', 'heather', 'bracken', 'foxglove', 'tall_grass', 'blueberry_bush'))
        if (
            v < 0.4
            and s.get(x, s.H(x, z) + 2, z) == 'air'
            and s.get(x, s.H(x, z) + 1, z) in ('stone', 'andesite', 'cobblestone', 'andesite_rubble')
        ):
            s.set(x, s.H(x, z) + 2, z, pick('spruce_leaves', 'moss', 'moss'))

    # and nothing hangs over the places to build in
    for x0_, x1_, z0_, z1_, h in (
        (-7, 9, -56, -39, 58),
        (23, 34, -32, -22, 60),
        (-26, -15, -52, -38, 61),
        (-29, -15, -22, -5, D),
    ):
        for x in range(x0_, x1_ + 1):
            for z in range(z0_, z1_ + 1):
                for y in range(h + 1, h + 5):
                    if s.get(x, y, z).endswith('leaves') or s.get(x, y, z) in plants:
                        s.set(x, y, z, 'air')

    # ===== the way down to the caves: dug now that it's clear where the cables go =====
    assert not any(c in s.owner[k] for c in hollow for k in ('wire', 'pipe')), 'the way down runs into a cable'
    for x, y, z in hollow:
        if s.get(x, y, z) != 'air' and s.get(x, y, z) != 'bedrock':
            s.set(x, y, z, 'air')
    for c in hollow:  # rock all the way down
        for d in SIX:
            q = add(c, d)
            if q not in hollow and q[0] > mx and s.get(*q) in ('dirt', 'grass', 'turf') and q[1] < s.H(q[0], q[2]):
                s.set(*q, rock())
    for x, y, z in list(hollow):  # something to walk on
        if (x, y - 1, z) not in hollow and s.get(x, y - 1, z) in ('air', 'water'):
            s.set(x, y - 1, z, 'stone')
    # the mouth: a crooked arch, wide and high at the lip and closing in, with rock left leaning in at the sides. Its
    # roof stays level, so that from outside you see the floor go down
    for x in range(mx, mx + 9):
        t = (x - mx) / 8
        floor_at = my - (x - mx) * 6 // 9
        for z in range(mz - 4, mz + 5):
            dz = z - mz + 0.35
            w = 3.5 - 1.5 * t + (noise(x * 1.3, 40 * (dz > 0), 4) - 0.5) * 1.8
            if abs(dz) >= w:
                continue
            ceiling = (
                my + 0.7 + (4.8 - 1.7 * t) * math.sqrt(1 - (dz / w) ** 2) + (noise(x * 2.3, z * 2.3, 3) - 0.5) * 1.7
            )
            for y in range(floor_at + 1 + (0 if abs(dz) < 1.8 else 1 if abs(dz) < 2.5 else 2), math.ceil(ceiling)):
                if s.get(x, y, z) in (
                    'stone',
                    'cobblestone',
                    'dirt',
                    'andesite',
                    'andesite_rubble',
                    'grass',
                    'gravel',
                    'turf',
                    'cobblestone_stairs',
                ):
                    s.set(x, y, z, 'air')
    # fallen rock along the walls, roots and creepers over the opening, points of rock under the roof
    for x in range(mx, mx + 9):
        for z in range(mz - 4, mz + 5):
            col = [y for y in range(my - 6, my + 6) if s.get(x, y, z) == 'air']
            if not col:
                continue
            lo = next((y for y in col if s.get(x, y - 1, z) != 'air'), None)
            hi = next((y for y in reversed(col) if s.get(x, y + 1, z) not in ('air', 'vine')), None)
            if lo and lo <= my + 1 and abs(z - mz) >= 2 and rnd.random() < 0.45:
                s.set(
                    x,
                    lo,
                    z,
                    *pick(
                        ('andesite_rubble_slab',),
                        ('andesite_rubble_stairs', 1 if z > mz else 3),
                        ('cobblestone_slab',),
                        ('mushroom_brown',),
                        ('fern',),
                    ),
                )
            if not hi or hi < my + 2 or x == mx:
                continue
            if x <= mx + 3 and rnd.random() < 0.5:
                for y in range(hi, hi - (1 if abs(z - mz) < 2 else rnd.choice((1, 2, 3))), -1):
                    if s.get(x, y, z) == 'air' and y > my + 1:
                        s.set(x, y, z, 'vine')
            elif x > mx + 2 and hi > my + 2 and rnd.random() < 0.3:
                s.set(x, hi, z, 'andesite_rubble_wall')
    way = [(3, -14), (5, -16), (9, -16), (18, -15), (mx, mz)]  # a trodden way from the door, past the greenhouse
    for (ax, az), (bx, bz) in zip(way, way[1:]):
        n = 3 * max(abs(bx - ax), abs(bz - az))
        for i in range(n + 1):
            for k in (0, 1):
                x, z = round(ax + (bx - ax) * i / n), round(az + (bz - az) * i / n) + k
                if (
                    s.get(x, s.H(x, z), z) not in ('grass', 'dirt', 'sand')
                    or (x, s.H(x, z), z) in s.owner['wire']
                    or s.get(x, s.H(x, z) + 1, z).startswith(('outpost', 'circuits', 'spruce_log'))
                ):
                    continue
                s.clear(x, z)
                s.set(x, s.H(x, z), z, trodden(x, z))
    way = [(0, -17), (-5, -16), (-12, -17), (-14, -14), (-16, -10), (-19, -3), (-19, 4)]
    # and one along the shore, to the yard and the point
    for (ax, az), (bx, bz) in zip(way, way[1:]):
        for i in range(21):
            for k in (0, 1):
                x, z = round(ax + (bx - ax) * i / 20) + k, round(az + (bz - az) * i / 20)
                if (
                    s.get(x, s.H(x, z), z) in ('grass', 'dirt')
                    and (x, s.H(x, z), z) not in s.owner['wire']
                    and rnd.random() < 0.7
                ):
                    s.clear(x, z) if not s.get(x, s.H(x, z) + 1, z).startswith(
                        ('outpost', 'spruce', 'barrel', 'cobblestone', 'andesite', 'stone', 'campfire')
                    ) else None
                    s.set(x, s.H(x, z), z, trodden(x, z))
    # round the house to the weather station, up to the lookout, and to the heating
    for way in (
        [(-12, -17), (-14, -21), (-14, -33), (-9, -36), (-4, -40)],
        [(-14, -33), (-15, -37), (-16, -40)],
        [(19, -15), (21, -17), (21, -26)],
    ):
        for (ax, az), (bx, bz) in zip(way, way[1:]):
            for i in range(41):
                for k in (0, 1):
                    x, z = round(ax + (bx - ax) * i / 40) + k, round(az + (bz - az) * i / 40)
                    if s.get(x, s.H(x, z), z) in ('grass', 'dirt') and (x, s.H(x, z), z) not in s.owner['wire']:
                        if any(s.get(x, y, z).endswith('log') for y in range(s.H(x, z) + 1, s.H(x, z) + 4)):
                            fell(x, x, z, z)
                        if not s.get(x, s.H(x, z) + 1, z).startswith(
                            ('outpost', 'spruce', 'barrel', 'cobblestone', 'andesite', 'stone', 'circuits')
                        ):
                            s.clear(x, z)
                        if rnd.random() < 0.75:
                            s.set(x, s.H(x, z), z, trodden(x, z))
    rx, rz = 14, -16
    ry = next(y for y in range(30, 4, -1) if s.get(rx, y, rz) == 'air' and s.get(rx, y - 1, rz) not in ('air', 'water'))
    for x in range(rx - 2, rx + 3):
        for z in range(rz - 2, rz + 3):
            for y in (ry, ry + 1):
                s.set(x, y, z, 'air') if s.get(x, y, z) != 'air' else None
            if s.get(x, ry - 1, z) in ('air', 'water'):
                s.set(x, ry - 1, z, 'stone')
    s.set(rx, ry, rz, 'outpost:robot', W)
    # a trunk whose tree went when something else was built there
    trunks = ('birch_log', 'log', 'pine_log', 'larch_log')
    for x, y, z in woody:
        if (
            s.get(x, y, z) not in trunks
            or s.get(x, y + 1, z) in trunks
            or s.get(x, y + 1, z).endswith('leaves')
            or (x, z) in stumps
        ):
            continue
        low = y
        while s.get(x, low - 1, z) in trunks:
            low -= 1
        if y - low < 3 and s.get(x, low - 1, z) in (
            'grass',
            'dirt',
            'turf',
            'stone',
            'cobblestone',
            'gravel',
            'andesite',
            'andesite_rubble',
            'sand',
        ):
            for q in range(low, y + 1):
                s.set(x, q, z, 'air')
    # bushes that have grown up against the hut, over the foot of its roof at three of the corners
    for side, z, high in (
        (-1, -32, 3), (-1, -31, 3), (-1, -30, 1), (-1, -29, 1), (-1, -22, 1), (-1, -21, 2),
        (1, -32, 3), (1, -31, 1), (1, -30, 1),
    ):  # fmt: skip
        for x, y in ((10, s.H(10 * side, z) + 1), (9, 59), (8, 60))[:high]:
            b = s.w.reg.blocks[s.w.get_block(side * x, y, z)]
            if y < 61 and (not b.id or b.cross):
                s.set(side * x, y, z, 'leaves')
    # Whatever was done since the trees were planted may have taken pieces out of some. They all come down, and those that
    # there's still room for go up again, whole.
    for *_, cells in grown:
        for c, b in cells.items():
            if s.get(*c) == b[0]:
                s.set(*c, 'air')
    stand = 0
    for *_, cells in grown:
        if all(s.get(*c) in soft for c in cells):
            stand += 1
            for c, b in cells.items():
                if len(b) > 1 or s.get(*c) in ('air', *plants):
                    s.set(*c, *b)
    print(stand, 'of them still have room at the end')
    tidy(s)
    homes(s, rnd, lake, lambda x, z: in_taken(x, z, 1) or (x, z) in s.open or (x, z) in bare or not on_grass(x, z))
    return {'laid': laid, 'robot': (rx, ry, rz), 'filter': (ix, f + 1, fz), 'intake': (ix, LAKE, iz)}


def homes(s, rnd, lake, kept):
    """Where the animals round the hut live, and sap on a few of the trees. kept(x, z): not there."""
    from blocklab.homes import FACE, lodge

    # the beavers' is across the water from the hut
    near = [(x, z) for z in range(26, 12, -1) for x in range(-14, 12) if s.H(x, z) in (LAKE - 1, LAKE - 2)]
    for x, z in sorted(near, key=lambda c: abs(c[0] + 6)):
        if any(s.get(x + i, LAKE, z + j) != 'water' for i in (-1, 0, 1) for j in (-1, 0, 1)):
            continue
        faces = [
            f for f, (a, b) in enumerate(FACE) if any(s.H(x + a * n, z + b * n) in (LAKE, LAKE + 1) for n in (2, 3))
        ]
        if faces:
            lodge(
                lambda i, q, j: s.get(x + i, LAKE + q, z + j),
                lambda i, q, j, name, face=0: s.set(x + i, LAKE + q, z + j, name, face),
                faces[0],
                s.H(x, z) + 1 - LAKE,
                lambda i, q, j: rnd.random(),
            )
            print('beavers at', x, z)
            break
    clear = lambda x, z: all(s.get(x, s.H(x, z) + k, z) in ('air', 'tall_grass', 'fern', 'shrub') for k in (1, 2))
    x0, z0, x1, z1 = Wilds.PLANTED
    left = {'burrow': 6, 'hollow_log': 4}
    for _ in range(4000):
        x, z, f = rnd.randrange(x0 + 2, x1 - 2), rnd.randrange(z0 + 2, z1 - 2), rnd.randrange(4)
        what = next((k for k, n in left.items() if n), None)
        if not what:
            break
        cells = [(x, z)] + ([(x + 1 - f % 2, z + f % 2)] if what == 'hollow_log' else [])
        if any(kept(*c) or not clear(*c) or s.H(*c) != s.H(x, z) for c in cells):
            continue
        for a, b in cells:
            s.set(a, s.H(a, b) + 1, b, what, f if what == 'burrow' else f % 2)
        left[what] -= 1
    # in the trees
    left = {'wild_hive': 2, 'nest': 9, 'sap': 9}
    for _ in range(30000):
        if not any(left.values()):
            break
        x, z = rnd.randrange(x0 + 2, x1 - 2), rnd.randrange(z0 + 2, z1 - 2)
        h = s.H(x, z)
        y = h + rnd.randrange(2, 12)
        if kept(x, z) or s.get(x, y, z) != 'air':
            continue
        if s.get(x, y + 1, z).endswith('leaves') and y - h > 3:
            if left['wild_hive'] and 'spruce' not in s.get(x, y + 1, z):
                s.set(x, y, z, 'wild_hive', rnd.randrange(4))
                left['wild_hive'] -= 1
            elif left['nest']:
                s.set(x, y + 1, z, 'nest', rnd.randrange(4))
                left['nest'] -= 1
        elif left['sap'] and y - h < 6:
            for f, (a, b) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                if s.get(x + a, y, z + b) in ('spruce_log', 'pine_log', 'larch_log') and s.get(
                    x + a, y - 1, z + b
                ).endswith('log'):
                    s.set(x, y, z, 'sap', f)
                    left['sap'] -= 1
                    break


def tidy(s):
    """Whatever clearing and digging left hanging: leaves that no tree holds (from leaf to leaf, side by side, to a
    branch), wood the same, and plants with no ground under them.
    """
    x0, x1, z0, z1, y0 = -80, 80, -72, 64, 30
    reg = s.w.reg
    kind = {}
    for b in reg.blocks:
        if b:
            kind[b.id] = (
                'leaf'
                if b.name.endswith('leaves')
                else 'log'
                if b.name.endswith('_log') or b.name == 'log'
                else 'plant'
                if b.cross and b.name not in ('vine', 'torch')
                else 'vine'
                if b.name == 'vine'
                else 'solid'
                if reg.solid[b.id]
                else ''
            )
    cells = {}
    for cx in range(x0 >> 4, x1 >> 4):
        for cz in range(z0 >> 4, z1 >> 4):
            data = np.asarray(s.w.chunk(cx, cz).data).reshape(128, 16, 16)
            for y, z, x in zip(*np.nonzero(data[y0:])):
                k = kind.get(int(data[y0 + y, z, x]))
                if k:
                    cells[cx * 16 + int(x), y0 + int(y), cz * 16 + int(z)] = k
    edge = lambda c: c[0] in (x0, x1 - 1) or c[2] in (z0 >> 4 << 4, (z1 >> 4 << 4) - 1)
    round_ = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
    gone = {}
    todo = [
        c
        for c, k in cells.items()
        if k in ('log', 'leaf')
        and (
            edge(c)
            or (
                any(cells.get(add(c, d)) == 'solid' for d in SIX)
                if k == 'log'
                else cells.get(add(c, (0, -1, 0))) == 'solid'
            )
        )
    ]
    held = set(todo)
    while todo:
        c = todo.pop()
        k = cells[c]
        for d in round_:
            q = add(c, d)
            to = cells.get(q)
            if q not in held and to in ('log', 'leaf') and (sum(map(abs, d)) == 1 or k == to == 'log'):
                held.add(q)
                todo.append(q)
    for c in [c for c, k in cells.items() if k in ('log', 'leaf') and c not in held]:
        gone[cells[c]] = gone.get(cells[c], 0) + 1
        del cells[c]
        s.set(*c, 'air')
    for c in sorted(
        (c for c, k in cells.items() if k in ('plant', 'vine')),
        key=lambda c: (cells[c] == 'vine', c[1] if cells[c] == 'plant' else -c[1]),
    ):
        n = s.get(*c)
        under = cells.get(add(c, (0, -1, 0)))
        ok = (
            n == 'lily_pad' or under in ('solid', 'log', 'leaf') or n == 'cattail' and s.get(*add(c, (0, -1, 0))) == n
            if cells[c] == 'plant'
            else cells.get(add(c, (0, 1, 0))) in ('solid', 'log', 'leaf', 'vine')
            or any(cells.get(add(c, d)) in ('solid', 'log') for d in SIX if not d[1])
        )
        if not ok:
            gone[cells[c] + 's'] = gone.get(cells[c] + 's', 0) + 1
            del cells[c]
            s.set(*c, 'air')
    print('left hanging:', gone)


def main(out=ROOT / 'sites' / 'wired-to-survive-hut.json'):
    tmp = Path(tempfile.mkdtemp())
    r = Room(tmp, ROOT / 'mods', log=lambda *a: None)
    r.open(
        'hut',
        create={
            'seed': SEED,
            'mode': 'survival',
            'mods': ['csc258'],
            'settings': {
                'story': 'wired-to-survive',
                'geology': False,
                'land': 'wilds',
                'animals': True,
                'predators': True,
                'torchMinutes': 5,
                'spawn': [-6.5, 57, -13.5],
                'map': {'area': [-52, -60, 65, 18], 'places': PLACES},
            },
        },
    )
    # what the plane brought, and nobody can make more of; and light is something you carry here
    import recipes

    lanterns = {n for n in r.registry.items if n.endswith('lantern')}
    r.world.settings['uncraftable'] = sorted({what for what, *_ in recipes.HOW} | lanterns)
    site = Site(r)
    info = build(site)
    # what the thermometers and the heating go by
    o = r.mods.mods['outpost'].outpost
    o['state']()['places'] = {'house': [-14, 49, -33, 9, 68, -19], 'green': [11, 58, -33, 19, 66, -17]}
    for p, buckets in (((-9, 50, -26), 5), ((15, 59, -31), 2)):
        o['tanks'].fill(o['tanks'].at(p), buckets * 8)
    # let the circuits and the tanks settle
    for _ in range(45):
        r.tick()
    for z in (-23, -22, -21):
        r.books.moved((-5, 60, z), True)
    d = r.to_json()
    d['title'] = 'Wired to Survive: the hut'
    d['players'] = {}
    d['tick'] = 0
    d['dayTime'] = 0.05
    # Lab 1 starts late in the fall, with snow on the way. A season lasts 24 days here, about four hours of playing
    d['year'] = 0.64
    d['settings']['seasonDays'] = 24
    d['weather'] = 'clear'
    for k in ('epoch', 'lastSol', 'log', 'mudUntil'):
        d['modData'].get('outpost', {}).pop(k, None)
    Path(out).parent.mkdir(exist_ok=True)
    Path(out).write_text(json.dumps(d, separators=(',', ':')), encoding='utf-8')
    return r, site, info


if __name__ == '__main__':
    r, site, info = main()
    f = ROOT / 'sites' / 'wired-to-survive-hut.json'
    print(
        f'{f.name}: {f.stat().st_size // 1024} KB, {sum(len(c) for c in info["laid"]["wire"].values())} blocks of wire, robot at {info["robot"]}'
    )
