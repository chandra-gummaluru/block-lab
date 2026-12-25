"""Builds sites/wired-to-survive-hut.json, the world CSC258's groups start from: a hut in a forest clearing by a lake, the wreck of the plane that
brought you, and everything the labs need, already cabled.

    python tools/build_hut.py

The land comes from the 'wilds' landscape (blocklab/land.py), so only what's built here is saved. Cables and pipes are laid by a router that finds its
own way through the ground and never lets two of them touch. Every cable ends in a bare wire in a wall of the cellar, where that lab's controller goes."""
import json, math, random, sys, tempfile
from heapq import heappop, heappush
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
from blocklab.land import clearing
from blocklab.room import Room

SEED, LAKE = 1825156137, 54          # the valley, and the lake's top layer of water
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
N, E, S_, W = 0, 1, 2, 3
add = lambda p, d: (p[0] + d[0], p[1] + d[1], p[2] + d[2])


class Site:
    def __init__(self, room):
        self.room, self.w = room, room.world
        self.B, self.names = self.w.reg.B, [b.name if b else '' for b in self.w.reg.blocks]
        self.rnd = random.Random(258)
        for cx in range(-7, 7):
            for cz in range(-5, 5): self.w.chunk(cx, cz)
        self.top = {}                       # (x, z) -> the ground's height, where it has been changed
        self.solid = set()                  # built cells that cables mustn't go through
        self.owner = {'wire': {}, 'pipe': {}}      # cell -> net, for cells that belong to a net (its wires, and the parts it joins)
        self.zone = {'wire': {}, 'pipe': {}}       # cell -> the nets it would touch
        self.nets = {'wire': {}, 'pipe': {}}       # net -> [chains of cells]

    # ----- blocks -----
    def set(self, x, y, z, name, meta=0): self.w.set_block(x, y, z, self.B[name], meta)
    def get(self, x, y, z): return self.names[self.w.get_block(x, y, z)]
    def pick(self, *names): return self.rnd.choice(names)
    def H(self, x, z):
        if (x, z) not in self.top: self.top[x, z] = self.w.gen.column_info(x, z)[0]
        return self.top[x, z]

    def ground(self, x, z, h, mat='grass', under='dirt'):
        """Make the ground here h high, and clear what stands on it."""
        old = self.H(x, z)
        for y in range(min(h, old) - 2, h): self.set(x, y, z, under)
        self.set(x, h, z, mat)
        for y in range(h + 1, max(h, old) + 9):
            if self.get(x, y, z) != 'air': self.set(x, y, z, 'air')
        self.top[x, z] = h

    def clear(self, x, z):
        for y in range(self.H(x, z) + 1, self.H(x, z) + 9):
            if self.get(x, y, z) != 'air': self.set(x, y, z, 'air')

    def keep(self, x0, y0, z0, x1, y1, z1):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1): self.solid.add((x, y, z))

    # ----- cables and pipes -----
    def claim(self, kind, net, p):
        self.owner[kind][p] = net
        for d in SIX: self.zone[kind].setdefault(add(p, d), set()).add(net)

    def end(self, kind, net, *cells, part=None):
        """One end of a cable: the cells it starts with, the last of them where the router takes over. part: the block it joins there."""
        self.nets[kind].setdefault(net, []).append(list(cells))
        for c in cells: self.claim(kind, net, c)
        if part: self.claim(kind, net, part)

    def cable(self, net, part, block, meta=0, *via):
        """A sensor or machine standing on the ground or a floor, with its cable going down from under it."""
        self.set(*part, block, meta); self.solid.add(part)
        self.end('wire', net, *(via or ((part[0], part[1] - 1, part[2]),)), part=part)

    def allowed(self, kind, net, p):
        x, y, z = p
        if p in self.solid or y < 44 or y >= self.H(x, z): return False
        for other in self.zone[kind].get(p, ()):
            if other != net: return False
        for k in ('wire', 'pipe'):
            if self.owner[k].get(p, net if k == kind else None) != (net if k == kind else None): return False
        n = self.get(x, y, z)
        return n not in ('air', 'water', 'bedrock')

    def route(self, kind, block):
        """Join each net's ends through the ground. As on a circuit board, nets may cross at first, at a price that goes up every round
        (and stays up where they keep meeting) until every one has found a way of its own."""
        nets = self.nets[kind]; paths, touch, worn = {}, {}, {}

        def lay(net, sign):
            for c in paths.get(net, ()):
                for q in (c, *(add(c, d) for d in SIX)):
                    t = touch.setdefault(q, {}); t[net] = t.get(net, 0) + sign
                    if not t[net]: del t[net]
        clash = lambda net, p: len(touch.get(p, {}).keys() - {net})
        fine = {}
        def ok(net, p):
            if (net, p) not in fine: fine[net, p] = self.allowed(kind, net, p)
            return fine[net, p]
        order = sorted(nets, key=lambda n: self.span(nets[n]))
        for turn in range(120):
            price = .5 * 1.35 ** min(turn, 14); redo = order if turn == 0 else [n for n in order if any(clash(n, c) for c in paths[n])]
            if turn and not redo: break
            if turn > 6: self.rnd.shuffle(redo)
            for net in redo:
                lay(net, -1); paths[net] = self.join(nets[net], lambda p: ok(net, p), lambda p: 1 + (price + worn.get(p, 0)) * clash(net, p)); lay(net, 1)
                if paths[net] is None: raise RuntimeError(f'{net} is shut in')
            for net in order:
                for c in paths[net]:
                    if clash(net, c): worn[c] = worn.get(c, 0) + 1
        else: raise RuntimeError(f'no way through for {redo}')
        for net in order:
            for c in paths[net]: self.set(*c, block); self.claim(kind, net, c)
            for e in nets[net]:
                for c in e: self.set(*c, block)
        return {n: [*paths[n], *(c for e in nets[n] for c in e)] for n in order}

    @staticmethod
    def span(ends): return max(sum(abs(a - b) for a, b in zip(p[-1], q[-1])) for p in ends for q in ends)

    @staticmethod
    def join(ends, ok, cost):
        """The cells that join these ends, the cheapest way found."""
        tree, new = {ends[0][-1]}, []
        for end in ends[1:]:
            goal = end[-1]; back = {t: None for t in tree}; best = {t: 0 for t in tree}
            far = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1]) + abs(p[2] - goal[2])
            todo = [(far(t), 0, t) for t in tree]; todo.sort(); done = set()
            while todo:
                _, n, p = heappop(todo)
                if p in done: continue
                done.add(p)
                if p == goal: break
                for d in SIX:
                    q = add(p, d)
                    if q in done or (q != goal and not ok(q)): continue
                    m = n + (0 if q == goal else cost(q))
                    if m < best.get(q, 1e9): best[q] = m; back[q] = p; heappush(todo, (m + far(q), m, q))
            else: return None
            p = goal
            while p is not None and p not in tree:
                tree.add(p)
                if p != goal: new.append(p)
                p = back[p]
        return new


def build(site):
    s, rnd, pick = site, site.rnd, site.pick
    near = lambda x, z: float(clearing(np.array([float(x)]), np.array([float(z)]), SEED)[0])
    noise = lambda x, z, k=0: s.w.gen.land and float(__import__('blocklab.noise', fromlist=['noise2']).noise2(x / 6, z / 6, SEED + 77 + k))
    wall = lambda: pick('cobblestone', 'cobblestone', 'cobblestone', 'stone', 'andesite_rubble', 'stone_bricks')
    log = lambda: pick('spruce_log', 'spruce_log', 'spruce_log', 'pine_log', 'larch_log')

    # ===================== the lake =====================
    lake = lambda x, z: math.sqrt(((x - 1) / 27) ** 2 + ((z - 7) / 17) ** 2) + (noise(x, z) - .5) * .28
    for x in range(-56, 60):
        for z in range(-24, 44):
            d = lake(x, z)
            if d < 1:
                s.H(x, z); bed = LAKE - min(6, 1 + int((1 - d) * 11))
                s.ground(x, z, bed, 'sand' if d > .8 else pick('gravel', 'sand', 'dirt', 'sand'), 'dirt')
                for y in range(bed + 1, LAKE + 1): s.set(x, y, z, 'water')
                if .72 < d < .93 and rnd.random() < .05: s.set(x, LAKE + 1, z, 'lily_pad')
            elif d < 1.9:
                h = min(s.H(x, z), LAKE + 1 + int((d - 1) * 9))
                sandy = d < 1.13 and noise(x, z, 3) > .42
                if h < s.H(x, z) or sandy or s.get(x, h, z) != 'grass': s.ground(x, z, h, 'sand' if sandy else 'grass')
                q = rnd.random()
                if s.get(x, h + 1, z) == 'air' and s.get(x, h, z) == 'grass':
                    if d < 1.12 and q < .3:
                        s.set(x, h + 1, z, 'cattail'); s.set(x, h + 2, z, 'cattail')
                    elif q < .3: s.set(x, h + 1, z, pick('tall_grass', 'tall_grass', 'fern', 'shrub'))
    wet = lambda x, z: lake(x, z) < 1

    # ===================== the ground the hut stands on =====================
    Y = 57                                                     # the hut's floor
    for x in range(-22, 22):                                    # firm ground for the cables: no little caves just under it
        for z in range(-36, 12):
            for y in range(44, s.H(x, z) - 1):
                if s.get(x, y, z) == 'air' and not wet(x, z): s.set(x, y, z, 'stone')
    for x in range(-16, 10):
        for z in range(-32, -16):
            if x > 8 and z > -20: continue
            want = max(s.H(x, z), Y if z < -17 else 56)
            if -7 <= x <= 7 and -31 <= z <= -27: want = 61       # the hill it's dug into, and the banks against its sides
            elif (5 <= abs(x) <= 7) and -27 < z <= -20: want = 61 if abs(x) < 7 else 60
            elif x in (-8, 8) and -32 < z < -20 or z == -32 and -7 <= x <= 7: want = max(want, 59 if z > -28 else 60)
            bank = 5 <= abs(x) <= 8 and -27 <= z <= -20
            if z == -20 and bank: want = min(want, 59 if abs(x) < 7 else 58)
            if want != s.H(x, z): s.ground(x, z, want, under='cobblestone' if bank else 'dirt')
    for x in range(-2, 5):
        for z in range(-19, -8):
            if not wet(x, z) and s.H(x, z) > 57: s.ground(x, z, 57)

    # ===================== the cellar, and the pump room beside it: all fieldstone =====================
    F, C = 51, 55                                              # the floor and the ceiling
    rooms = [(-6, -28, 6, -20), (-14, -27, -8, -21)]
    inside = lambda x, z: any(a <= x <= c and b <= z <= d for a, b, c, d in rooms)
    for a, b, c, d in rooms:
        for x in range(a - 1, c + 2):
            for z in range(b - 1, d + 2):
                for y in range(F, C + 1):
                    if inside(x, z) and F < y < C: s.set(x, y, z, 'air')
                    elif y == F: s.set(x, y, z, pick('stone_bricks', 'cobblestone', 'andesite_rubble', 'stone', 'cobblestone'))
                    elif y == C: s.set(x, y, z, pick('stone', 'cobblestone', 'cobblestone'))
                    else: s.set(x, y, z, wall())
                s.solid.update((x, y, z) for y in range(F, C + 1))
    for z in (-25, -24, -23):                                   # the way through to the pump room
        for y in (52, 53): s.set(-7, y, z, 'air')
        s.set(-7, 54, z, 'spruce_log')
    for x in range(-6, 7):                                      # beams, on posts
        for z in (-26, -22): s.set(x, C, z, 'spruce_log')
    for x, z in ((-4, -26), (4, -26), (4, -22)):
        for y in (52, 53, 54): s.set(x, y, z, 'spruce_log')
    for x, z in ((-3, -26), (5, -22), (0, -22), (-13, -22), (-13, -26)): s.set(x, 52, z, 'lantern')

    def stub(net, x, y, z):                                     # a cable's bare end, in a wall
        d = (0, 0, -1) if z == -29 else (0, 0, 1) if z == -19 else (1, 0, 0) if x == 7 else (-1, 0, 0)
        cells = [(x, y, z)] + [(x + d[0] * i, y, z + d[2] * i) for i in range(1, 4 if y > 53 else 2)]      # the top row goes further out before
        cells += [(cells[-1][0], h, cells[-1][2]) for h in range(y - 1, 48, -1)]                          # it turns down, clear of the bottom row
        s.end('wire', net, *cells)

    # --- Lab 2, on the north wall: what the water controller reads, then what it drives
    for net, x, y in (('htlvl', -6, 54), ('gtlvl', -4, 54), ('rblvl', -2, 54), ('clogged', -6, 52), ('muddy', -4, 52), ('frozen', -2, 52), ('raining', 0, 52),
                      ('pump', 2, 54), ('housevalve', 4, 54), ('gardenvalve', 6, 54), ('barrelvalve', 2, 52), ('lakevalve', 4, 52), ('warning', 6, 52)): stub(net, x, y, -29)
    # --- Lab 4, on the east wall
    for net, z, y in (('itemp', -28, 54), ('gtemp', -26, 54), ('gtarget', -24, 54), ('htarget', -28, 52), ('otemp', -26, 52), ('gtol', -24, 52),
                      ('furnace', -22, 54), ('gheater', -22, 52), ('vents', -20, 54), ('frost', -20, 52)): stub(net, 7, y, z)
    # --- Lab 3 and Lab 5, on the south wall
    for net, x, y in (('otemp', -6, 54), ('itemp', -6, 52), ('gtemp', -4, 54), ('sel', -4, 52), ('shown', -2, 54), ('ones', -2, 52), ('sign', 0, 54), ('tens', 0, 52),
                      ('day', 3, 54), ('on', 3, 52), ('light', 5, 54)): stub(net, x, y, -19)

    # --- the pump room: the lake and the barrel come in on the west, and go out to one tank or the other
    pipe = lambda *c: s.set(*c, 'outpost:pipe')
    s.set(-11, 52, -24, 'outpost:pump', E); s.end('wire', 'pump', (-11, 52, -23), (-11, 51, -23), part=(-11, 52, -24))
    s.owner['pipe'][-11, 52, -24] = 'pump'
    s.cable('lakevalve', (-13, 52, -24), 'outpost:valve_lake'); s.cable('housevalve', (-9, 52, -25), 'outpost:valve_house'); s.cable('gardenvalve', (-9, 52, -23), 'outpost:valve_garden')
    s.cable('barrelvalve', (-12, 53, -24), 'outpost:valve_barrel', 0, (-12, 53, -25), (-12, 52, -25), (-12, 51, -25))
    for c in ((-12, 52, -24), (-10, 52, -24), (-9, 52, -24)): pipe(*c)
    for x in (-9, -8):
        for z in (-27, -26):
            for y in (52, 53): s.set(x, y, z, 'outpost:house_tank')
    s.cable('htlvl', (-11, 52, -27), 'outpost:gauge_house')
    s.end('pipe', 'lake', (-14, 52, -24), (-15, 52, -24)); s.end('pipe', 'garden', (-9, 52, -22), (-9, 52, -21), (-9, 52, -20))
    s.end('pipe', 'barrel', (-12, 54, -24), (-12, 55, -24), (-12, 56, -24))

    # ===================== the hut: one room, 7 by 5 =====================
    x0, x1, z0, z1 = -4, 4, -26, -20
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, x1) or z in (z0, z1)
            s.set(x, 56, z, 'cobblestone' if edge else 'dirt')
            s.set(x, Y, z, pick('cobblestone', 'stone') if edge else pick('spruce_planks', 'spruce_planks', 'spruce_planks', 'larch_planks'))
            for y in range(Y + 1, Y + 9):
                s.set(x, y, z, log() if edge and y <= Y + 3 else 'air')
            s.top[x, z] = Y
            s.solid.update((x, y, z) for y in range(Y, Y + 10))
    for x in range(x0 - 1, x1 + 2):                             # the roof: split boards, a strip of the plane's skin, and a corner of parachute
        for z, y, m in ((-26, 61, 2), (-25, 62, 2), (-24, 63, 2), (-19, 60, 0), (-20, 61, 0), (-21, 62, 0), (-22, 63, 0), (-23, 64, None)):
            skin, cloth = x in (2, 3) and z >= -23, x <= -4 and z >= -21
            if m is None: s.set(x, y, z, 'white_concrete_slab' if skin else pick('spruce_slab', 'spruce_slab', 'pine_slab')); continue
            if cloth: s.set(x, y, z, 'orange_wool'); continue
            s.set(x, y, z, 'white_concrete_stairs' if skin else pick('spruce_stairs', 'spruce_stairs', 'spruce_stairs', 'larch_stairs', 'pine_stairs'), m)
        for z in range(-25, -20):
            for y in range(61, 64):
                roof_y = {-25: 62, -24: 63, -23: 64, -22: 63, -21: 62}[z]
                if y < roof_y and x in (x0, x1): s.set(x, y, z, pick('spruce_planks', 'spruce_planks', 'larch_planks'))
    for y in range(Y, 67): s.set(-5, y, -23, 'cobblestone' if y < 65 else 'cobblestone_wall')       # the stove's chimney
    s.set(0, 58, z1, 'spruce_door', 2); s.set(0, 59, z1, 'spruce_door', 10)
    s.set(-2, 59, z1, 'glass_pane'); s.set(1, 59, z1, 'glass_pane'); s.set(2, 59, z1, 'glass_pane')
    # a hatch down to the cellar
    for y in range(52, 58): s.set(-3, y, -21, 'ladder', W)
    for y in range(52, 57): s.set(-4, y, -21, 'spruce_log')
    s.solid.update((-3, y, -21) for y in range(52, 58)); s.solid.update((-4, y, -21) for y in range(52, 58))
    s.set(-3, 58, -21, 'air')

    # the display board on the back wall (Lab 3): what's shown over the dial, and the three digits side by side
    s.end('wire', 'shown', (-1, 60, -26), (-1, 60, -27)); s.end('wire', 'sel', (-1, 58, -26), (-1, 58, -27))
    for x in range(-2, 5):
        for y in (58, 59, 60): s.set(x, y, -26, 'spruce_planks')
    for net, x in (('sign', 1), ('tens', 2), ('ones', 3)):
        s.set(x, 59, -26, 'circuits:cross'); s.claim('wire', net, (x, 59, -26))
        if net == 'tens': s.end('wire', net, (2, 59, -27), (2, 58, -27))
        else:
            s.set(x, 59, -27, 'circuits:cross'); s.claim('wire', net, (x, 59, -27)); s.solid.add((x, 59, -27))
            s.end('wire', net, (x, 59, -28), (x, 58, -28))
    # the switch and the beacon from Lab 1, for Lab 5
    s.end('wire', 'on', (-3, 58, -26), (-3, 58, -27)); s.end('wire', 'light', (-3, 60, -26), (-3, 60, -27))
    # the three dials (Lab 4) on the right, and the two lights on the left over the stove
    for net, y, z in (('htarget', 60, -23), ('gtarget', 60, -21), ('gtol', 58, -23)): s.end('wire', net, (4, y, z), (5, y, z))
    for net, z in (('warning', -25), ('frost', -21)): s.end('wire', net, (-4, 60, z), (-5, 60, z))
    s.set(3, 60, -25, 'outpost:thermo_house', E); s.end('wire', 'itemp', (4, 60, -25), (5, 60, -25), part=(3, 60, -25)); s.solid.add((3, 60, -25))
    s.cable('furnace', (-3, 58, -23), 'outpost:furnace', E, (-3, 57, -23), (-3, 56, -23))
    # what's in it
    s.set(-2, 58, -21, 'outpost:fabricator', N); s.set(-1, 58, -21, 'outpost:book_stand', N)
    s.set(1, 58, -21, 'outpost:keyboard', N); s.set(2, 58, -21, 'outpost:computer', N); s.set(2, 59, -21, 'outpost:screen', N)
    for x in (1, 2, 3): s.set(x, 58, -25, 'bedroll')
    s.set(-2, 58, -25, 'spruce_chest', S_); s.set(-2, 59, -25, 'lantern')
    s.w.boxes['-2,58,-25'] = [{'item': i, 'count': n} for i, n in (('outpost:beacon', 1), ('iron_axe', 1), ('iron_pickaxe', 1), ('iron_shovel', 1), ('wooden_pail', 1), ('torch', 8))]

    # ===================== round the hut =====================
    s.cable('raining', (-6, 62, -29), 'outpost:sensor_rain'); s.cable('day', (0, 62, -30), 'outpost:daylight'); s.cable('otemp', (6, 62, -29), 'outpost:thermo_out')
    bx, bz = 3, -18; h = 57
    for x in (3, 4, 5): s.ground(x, bz, h)
    s.set(bx, h + 1, bz, 'outpost:rain_barrel'); s.end('pipe', 'barrel', (bx, h, bz), (bx, h - 1, bz), part=(bx, h + 1, bz)); s.solid.add((bx, h + 1, bz))
    s.cable('rblvl', (bx + 2, h + 1, bz), 'outpost:gauge_barrel')

    # ===================== the greenhouse: planks, and the plane's windows =====================
    G = 58
    for x in range(10, 19):
        for z in range(-24, -15): s.ground(x, z, G if 10 < x < 18 and -24 < z < -16 else max(G - 1, min(G + 1, s.H(x, z))))
    for x in range(11, 18):
        for z in range(-23, -16):
            corner, edge = x in (11, 17) and z in (-23, -17), x in (11, 17) or z in (-23, -17)
            if edge:
                s.set(x, G, z, 'cobblestone')
                s.set(x, G + 1, z, 'spruce_log' if corner else pick('spruce_planks', 'larch_planks', 'spruce_planks', 'glass'))
                s.set(x, G + 2, z, 'spruce_log' if corner else pick('glass', 'glass', 'glass', 'spruce_planks'))
            else: s.set(x, G, z, 'farmland_wet')
            s.set(x, G + 3, z, 'spruce_slab' if edge or x == 14 else 'glass')
            s.solid.update((x, y, z) for y in range(G, G + 5))
    s.set(11, G + 1, -20, 'spruce_door', W); s.set(11, G + 2, -20, 'spruce_door', W | 8)
    for x in range(12, 17): s.set(x, G, -20, pick('gravel', 'cobblestone'))
    s.set(16, G, -20, 'water')
    for x in range(12, 17):
        for z in (-22, -21, -19, -18):
            if z in (-21, -19) or x in (13, 15): s.set(x, G + 1, z, pick('potato_crop_1', 'carrot_crop_1', 'cabbage_crop_0', 'potato_crop_2', 'air'))
    for y in (G + 1, G + 2): s.set(16, y, -22, 'outpost:garden_tank')
    s.end('pipe', 'garden', (16, G, -22), (16, G - 1, -22), part=(16, G + 1, -22))
    under = lambda x, z: ((x, G, z), (x, G - 1, z))
    s.cable('gtlvl', (14, G + 1, -22), 'outpost:gauge_garden', 0, *under(14, -22)); s.cable('gtemp', (12, G + 1, -22), 'outpost:thermo_green', 0, *under(12, -22))
    s.cable('gheater', (12, G + 1, -18), 'outpost:heater', N, *under(12, -18))
    s.cable('vents', (16, G + 3, -18), 'outpost:vents', N, (16, G + 2, -18), (16, G + 1, -18), *under(16, -18))

    # ===================== the lake line: an intake, and the filter on the way up =====================
    ix = -9; iz = min(z for z in range(-14, 6) if wet(ix, z)) + 1
    s.set(ix, LAKE, iz, 'outpost:intake')
    for y in range(s.H(ix, iz), LAKE): s.set(ix, y, iz, 'cobblestone')
    fz = iz - 5; f = s.H(ix, fz)
    for z in range(fz - 2, fz + 3):
        for x in (ix - 1, ix, ix + 1): s.ground(x, z, f)
    s.set(ix, f + 1, fz, 'outpost:filter')
    s.end('pipe', 'raw', (ix, LAKE, iz - 1)); s.claim('pipe', 'raw', (ix, LAKE, iz)); s.H(ix, iz - 1)
    s.end('pipe', 'raw', (ix, f + 1, fz + 1), (ix, f, fz + 1), (ix, f - 1, fz + 1)); s.end('pipe', 'lake', (ix, f + 1, fz - 1), (ix, f, fz - 1), (ix, f - 1, fz - 1))
    s.solid.update((ix, y, fz) for y in range(f - 3, f + 2))
    if s.H(ix, iz - 1) <= LAKE: s.ground(ix, iz - 1, LAKE + 1, 'sand')
    s.cable('clogged', (ix - 2, s.H(ix - 2, fz) + 1, fz), 'outpost:sensor_filter')

    # ===================== the dock: a crib of logs filled with stone, big enough for the fishing machine =====================
    boards = {x: pick('spruce_planks', 'spruce_planks', 'spruce_planks', 'larch_planks', 'pine_planks') for x in range(-4, 13)}
    D = LAKE + 1; za, zb = -6, 6
    for x in range(-4, 13):
        for z in range(za, zb + 1):
            rim = x in (-4, 12) or z in (za, zb)
            for y in range(s.H(x, z) if wet(x, z) else 50, D): s.set(x, y, z, 'spruce_log' if rim else 'cobblestone')
            s.set(x, D, z, boards[x]); s.top[x, z] = D
            for y in range(D + 1, D + 6):
                if s.get(x, y, z) != 'air': s.set(x, y, z, 'air')
    for z in range(-14, za):                                    # the walk out to it
        for x in (3, 4, 5):
            if wet(x, z) or s.H(x, z) <= D:
                for y in range(s.H(x, z), D): s.set(x, y, z, 'cobblestone')
                s.set(x, D, z, boards[x]); s.top[x, z] = D; s.clear(x, z)
    dev = lambda net, x, z, b, m=S_: s.cable(net, (x, D + 1, z), 'outpost:' + b, m)
    dev('arm', 4, 5, 'arm'); dev('reel', 7, 5, 'reel'); dev('out', 9, 5, 'line_out'); dev('linein', 11, 3, 'line_in', E); dev('cutter', 11, 0, 'cutter', E); dev('chute', 11, -3, 'chute', E)
    s.set(10, D + 1, -5, 'outpost:fish_store', N); s.solid.add((10, D + 1, -5)); s.end('wire', 'full', (10, D, -5), part=(10, D + 1, -5))
    dev('fish', 1, 5, 'hook_sensor'); dev('bite', -1, 5, 'float_sensor'); dev('bait', -3, 3, 'bait_box', W); dev('frozen', -3, 0, 'sensor_ice', W); dev('muddy', -3, -3, 'sensor_mud', W)
    for net, x, z in (('bait', 0, -3), ('full', 0, -1), ('frozen', 0, 1), ('out', 0, 3), ('linein', 2, -2), ('bite', 2, 0), ('fish', 2, 2),
                      ('arm', 8, -3), ('reel', 8, -1), ('chute', 8, 1), ('cutter', 8, 3)): s.end('wire', net, (x, D, z))
    for x, z in ((-4, -6), (12, -6), (-4, 6), (12, 6)):
        s.set(x, D + 1, z, 'spruce_fence'); s.set(x, D + 2, z, 'lantern' if (x, z) in ((-4, -6), (12, 6)) else 'air')

    # ===================== the wreck =====================
    cz, py = -13, 56
    def ring(x, cy, r, mat):
        for dz in range(-r, r + 1):
            for dy in range(-r, r + 1):
                d = math.hypot(dz, dy)
                if r - .75 < d <= r + .45: s.set(x, cy + dy, cz + dz, mat(x, dy, dz))
                elif d <= r - .75: s.set(x, cy + dy, cz + dz, 'air')
    skin = lambda x, dy, dz: ('red_concrete' if x % 3 else 'black_glass') if dy == 0 and abs(dz) >= 2 else 'white_concrete' if rnd.random() < .9 else 'concrete'
    for x in range(-68, -17):                                   # the scar it cut through the trees
        for z in range(-20, -5):
            off = abs(z - cz)
            if near(x, z) >= 1 or wet(x, z): continue
            if off < 4 + noise(x, z): s.ground(x, z, min(s.H(x, z), 57) - (1 if off < 2 and x < -36 else 0), pick('dirt', 'dirt', 'dirt', 'gravel', 'grass'))
    py = max(s.H(x, cz) for x in (-34, -28, -22))
    for x in range(-36, -18):
        for z in range(cz - 3, cz + 4): s.ground(x, z, py - (1 if abs(z - cz) < 2 else 0), pick('dirt', 'dirt', 'grass'))
    cy = py + 2
    for x in range(-35, -21):
        ring(x, cy, 2, skin)
        for z in range(cz - 1, cz + 2): s.set(x, cy - 1, z, 'grey_carpet' if rnd.random() < .6 else 'air')
    white = lambda *a: 'white_concrete'
    ring(-21, cy, 2, white); ring(-20, cy, 1, white)
    for y in (cy, cy + 1):
        for z in (cz - 1, cz, cz + 1): s.set(-21, y, z, 'black_glass')
    s.set(-19, cy, cz, 'iron_block'); s.set(-19, cy + 1, cz, 'spruce_slab'); s.set(-19, cy, cz + 1, 'iron_trapdoor')
    for x, y, z in ((-35, 2, 0), (-35, 1, -2), (-34, 2, 0), (-35, 2, -1), (-35, 2, 1), (-35, 0, -2), (-34, 2, 1), (-29, 1, 2), (-29, 0, 2), (-30, 0, 2), (-30, 1, 2), (-30, -1, 2), (-29, -1, 2)): s.set(x, cy + y, cz + z, 'air')
    for x in (-33, -31, -27, -25): s.set(x, cy - 1, cz - 1, 'spruce_chair', W)
    s.set(-24, cy - 1, cz + 1, 'spruce_chest', N); s.w.boxes[f'-24,{cy - 1},{cz + 1}'] = [{'item': i, 'count': n} for i, n in (('white_carpet', 6), ('string', 8), ('glass_pane', 6)) if i in s.w.reg.items]
    for k in range(0, 7):                                       # one wing, torn off and left behind
        for x in range(-45, -41):
            if rnd.random() < .9 and near(x, cz + 3 + k) < 1.6: s.clear(x, cz + 3 + k); s.set(x, s.H(x, cz + 3 + k) + 1, cz + 3 + k, 'white_concrete_slab' if k < 5 else 'red_concrete_slab')
    tx = -58; ty = s.H(tx + 2, cz)
    for x in range(tx, tx + 6):
        ring(x, ty + 2, 1 if x < tx + 2 else 2, skin)
    for k in range(1, 5):
        for x in range(tx, tx + 3 - k // 2): s.set(x, ty + 3 + k, cz, 'red_concrete' if k > 2 else 'white_concrete')
    for z in (cz - 3, cz - 2, cz + 2, cz + 3):
        for x in (tx, tx + 1): s.set(x, ty + 3, z, 'white_concrete_slab')
    for x, z, b in ((-38, -11, 'iron_block'), (-40, -15, 'white_concrete_slab'), (-48, -12, 'white_concrete_slab'), (-50, -14, 'grey_wool'), (-37, -16, 'spruce_chest'), (-17, -10, 'barrel'), (-52, -11, 'red_concrete_slab')):
        s.clear(x, z); s.set(x, s.H(x, z) + 1, z, b)
    for x, z in ((-54, -17), (-49, -9), (-43, -17), (-62, -10), (-39, -8), (-46, -17), (-64, -15)):      # trees it snapped off
        s.clear(x, z)
        for k in range(rnd.randint(1, 3)): s.set(x, s.H(x, z) + 1 + k, z, 'spruce_log')

    # ===================== the workshop, the fire, and what's lying about =====================
    kx, kz = -14, -19
    for x in range(kx - 1, kx + 5):
        for z in range(kz - 1, kz + 5): s.ground(x, z, 56) if s.H(x, z) != 56 else s.clear(x, z)
    for x in (kx, kx + 3):
        for z in (kz, kz + 3):
            for y in range(57, 60 if z == kz else 59): s.set(x, y, z, 'spruce_fence')
    for x in range(kx - 1, kx + 5):
        for z in range(kz - 1, kz + 5): s.set(x, 60 if z < kz + 2 else 59, z, 'orange_wool')
    s.set(kx + 1, 57, kz, 'furnace'); s.set(kx + 2, 57, kz, 'crafting_table'); s.set(kx, 57, kz + 1, 'sawbench'); s.set(kx + 3, 57, kz + 1, 'barrel')
    fire = (-3, -13); s.clear(*fire); s.set(fire[0], s.H(*fire) + 1, fire[1], 'campfire')
    for x, z in ((-5, -13), (-5, -12), (-3, -15), (-2, -11)): s.clear(x, z); s.set(x, s.H(x, z) + 1, z, 'spruce_log')
    for x, z, k in ((9, -21, 2), (9, -22, 2), (9, -23, 1)):       # firewood
        s.clear(x, z)
        for y in range(k): s.set(x, s.H(x, z) + 1 + y, z, 'spruce_log')
    for z in range(-19, -9):                                    # a worn path from the door to the dock
        for x in (0, 1, 2, 3, 4):
            if abs(x - (0 + 4 * max(0, (z + 18)) / 8)) < 1.3 and not wet(x, z) and s.get(x, s.H(x, z), z) == 'grass' and rnd.random() < .8:
                if s.get(x, s.H(x, z) + 1, z) not in ('air', 'outpost:rain_barrel'): s.clear(x, z)
                s.set(x, s.H(x, z), z, pick('dirt', 'dirt', 'gravel'))
    if s.H(0, -19) < 57: s.set(0, 57, -19, 'cobblestone_slab')
    for x, z in ((8, -14), (-9, -18), (19, -13), (13, -12), (-8, -10), (22, -20), (-17, -27), (10, -28), (18, -27), (25, -24), (7, -11)):      # stumps
        if near(x, z) < 1 and not wet(x, z) and s.get(x, s.H(x, z) + 1, z) in ('air', 'tall_grass', 'fern', 'shrub'): s.set(x, s.H(x, z) + 1, z, 'spruce_log')

    # scrub growing back over the clearing
    for x in range(-30, 48):
        for z in range(-40, 30):
            if near(x, z) > 1.15 or wet(x, z): continue
            h = s.H(x, z)
            if s.get(x, h, z) != 'grass' or s.get(x, h + 1, z) not in ('air', 'tall_grass'): continue
            q = rnd.random() / (1.5 if near(x, z) > .7 else .8)
            if q < .16: s.set(x, h + 1, z, 'shrub')
            elif q < .32: s.set(x, h + 1, z, 'fern')
            elif q < .5: s.set(x, h + 1, z, 'tall_grass')
            elif q < .515: s.set(x, h + 1, z, pick('dead_bush', 'berry_bush', 'mushroom_brown'))
            elif q < .53 and near(x, z) > .75 and s.get(x + 1, h + 1, z) == 'air':
                for a, b, c in ((0, 1, 0), (0, 2, 0), (1, 1, 0), (-1, 1, 0), (0, 1, 1), (0, 1, -1)):
                    if s.get(x + a, h + b, z + c) in ('air', 'tall_grass', 'fern', 'shrub'): s.set(x + a, h + b, z + c, 'spruce_leaves')

    # ===================== lay it all =====================
    s.keep(-4, D, za, 12, D, zb)
    s.solid.update((x, y, z) for x in range(-4, 13) for z in range(za, zb + 1) for y in range(48, D) if x in (-4, 12) or z == zb)
    laid = {'wire': s.route('wire', 'circuits:wire'), 'pipe': s.route('pipe', 'outpost:pipe')}

    # ===================== the way down to the caves =====================
    path = [(40, s.H(40, -34), -34), (48, 47, -20), (37, 36, 2), (22, 25, -2), (16, 15, -14)]
    pts = []
    for (ax, ay, az), (bx, by, bz) in zip(path, path[1:]):
        n = int(math.dist((ax, az), (bx, bz)) * 2)
        pts += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n, az + (bz - az) * i / n) for i in range(n)]
    pts.append(path[-1]); hollow = set(); floor = {}
    for i, (px, y, pz) in enumerate(pts):
        px += math.sin(i / 7) * 1.2; pz += math.cos(i / 9) * 1.2; r = 1.7 + noise(i, 3, 5) * 1.3
        for x in range(int(px - 4), int(px + 5)):
            for z in range(int(pz - 4), int(pz + 5)):
                if math.hypot(x - px, z - pz) > r: continue
                base = math.floor(y); floor[x, z, base // 12] = min(floor.get((x, z, base // 12), 999), base)
                for k in range(0, 4 if math.hypot(x - px, z - pz) > r - 1 else 5): hollow.add((x, base + 1 + k, z))
    for x, y, z in hollow:
        if s.get(x, y, z) != 'air' and s.get(x, y, z) != 'bedrock': s.set(x, y, z, 'air')
    for x, y, z in list(hollow):                                # something to walk on
        if (x, y - 1, z) not in hollow and s.get(x, y - 1, z) in ('air', 'water'): s.set(x, y - 1, z, 'stone')
    for i in range(6, len(pts), 26):
        px, y, pz = pts[i]; spot = next(((int(px) + a, z) for a, z in ((0, int(pz)), (1, int(pz)), (-1, int(pz)))), None)
        yy = math.floor(y) + 1
        for a in (2, -2, 1, -1, 0):
            c = (int(px) + a, yy, int(pz))
            if s.get(*c) == 'air' and s.get(c[0], yy - 1, c[2]) not in ('air', 'water'): s.set(*c, 'torch'); break
    lx, lz = 36, -33                                            # a light by the way in
    s.clear(lx, lz); s.set(lx, s.H(lx, lz) + 1, lz, 'spruce_fence'); s.set(lx, s.H(lx, lz) + 2, lz, 'lantern')
    for i in range(0, 25):                                      # and a trodden way to it
        x = 12 + i; z = round(-26 - 7 * i / 24 + math.sin(i / 4))
        for k in (0, 1):
            if s.get(x, s.H(x, z + k), z + k) == 'grass' and rnd.random() < .75:
                if s.get(x, s.H(x, z + k) + 1, z + k) in ('fern', 'shrub', 'tall_grass', 'spruce_leaves', 'mushroom_brown', 'dead_bush', 'berry_bush'): s.set(x, s.H(x, z + k) + 1, z + k, 'air')
                s.set(x, s.H(x, z + k), z + k, 'dirt')
    rx, rz = 14, -16
    ry = next(y for y in range(30, 4, -1) if s.get(rx, y, rz) == 'air' and s.get(rx, y - 1, rz) not in ('air', 'water'))
    for x in range(rx - 2, rx + 3):
        for z in range(rz - 2, rz + 3):
            for y in (ry, ry + 1): s.set(x, y, z, 'air') if s.get(x, y, z) != 'air' else None
            if s.get(x, ry - 1, z) in ('air', 'water'): s.set(x, ry - 1, z, 'stone')
    s.set(rx, ry, rz, 'outpost:robot', W); s.set(rx + 2, ry, rz + 2, 'lantern')
    return {'laid': laid, 'robot': (rx, ry, rz), 'filter': (ix, f + 1, fz), 'intake': (ix, LAKE, iz), 'wreck': cy}


def main(out=ROOT / 'sites' / 'wired-to-survive-hut.json'):
    tmp = Path(tempfile.mkdtemp())
    r = Room(tmp, ROOT / 'mods', log=lambda *a: None)
    r.open('hut', create={'seed': SEED, 'mode': 'survival', 'mods': ['circuits', 'outpost', 'machines'],
                          'settings': {'geology': False, 'land': 'wilds', 'animals': False, 'predators': False, 'spawn': [-15.5, 58, -15.5]}})
    site = Site(r); info = build(site)
    for _ in range(45): r.tick()                                 # let the circuits and the tanks settle
    d = r.to_json()
    d['title'] = 'Wired to Survive: the hut'; d['players'] = {}; d['tick'] = 0; d['dayTime'] = 0.05; d['weather'] = 'clear'
    for k in ('epoch', 'lastSol', 'log', 'mudUntil'): d['modData'].get('outpost', {}).pop(k, None)
    Path(out).parent.mkdir(exist_ok=True); Path(out).write_text(json.dumps(d, separators=(',', ':')), encoding='utf-8')
    return r, site, info


if __name__ == '__main__':
    r, site, info = main()
    f = ROOT / 'sites' / 'wired-to-survive-hut.json'
    print(f'{f.name}: {f.stat().st_size // 1024} KB, {sum(len(c) for c in info["laid"]["wire"].values())} blocks of wire, robot at {info["robot"]}')
