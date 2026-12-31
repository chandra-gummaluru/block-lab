"""The animals of a world, the same ones for everybody in it. The server decides where each one goes, a stretch at a
time: a path, how fast, and since when. Players are only told when one sets off, so it costs little, and their
browsers (web/js/critters.js) work out where along it the animal is. They're kept near the players: what's left
behind goes, and others turn up a little way off.

In rain and storms they go home if they have one near (homes.py), and if not, under a tree. They come out again when it
clears.

Bees, butterflies, songbirds, ducks and bats are the server's in every world. Whoever plays alone has the bigger animals,
and the predators, in their own browser (web/js/animals.js); in a shared world those come from here too, without
the predators.
"""

import math
import random

import numpy as np

from . import seasons
from .homes import HOME_OF, LIVES
from .pets import TAME, TRUST

TICK = 0.05
#         speed, health, height in blocks, shy of people, what it drops
LAND = {
    'cow': (1.3, 10, 2, 0, [('raw_meat', 1, 3)]),
    'sheep': (1.1, 8, 2, 0, [('raw_meat', 1, 2), ('wool', 1, 2)]),
    'chicken': (1.0, 4, 1, 0, [('raw_meat', 1, 1)]),
    'deer': (2.0, 8, 2, 1, [('raw_meat', 1, 3)]),
    'rabbit': (2.2, 3, 1, 1, [('raw_meat', 1, 1)]),
    'fox': (2.1, 6, 1, 1, []),
    'squirrel': (2.4, 2, 1, 1, []),
    'hedgehog': (0.6, 3, 1, 0, []),
    'goat': (1.5, 8, 2, 0, [('raw_meat', 1, 2)]),
    'penguin': (0.9, 6, 1, 0, []),
    'frog': (1.6, 3, 1, 0, []),
    'capybara': (1.0, 8, 1, 0, [('raw_meat', 1, 2)]),
    'seal': (0.7, 8, 1, 0, [('raw_meat', 1, 2)]),
    'caribou': (1.9, 10, 2, 1, [('raw_meat', 1, 3)]),
    'moose': (1.4, 18, 3, 0, [('raw_meat', 3, 5)]),
    'arctic_fox': (2.1, 6, 1, 1, []),
    'boar': (1.4, 10, 1, 0, [('raw_meat', 1, 3)]),
    'raccoon': (1.3, 4, 1, 0, []),
    'beaver': (0.8, 5, 1, 0, []),
    'turtle': (0.4, 8, 1, 0, []),
    'crab': (0.9, 3, 1, 0, []),
    'flamingo': (0.8, 5, 2, 1, []),
    'horse': (2.1, 12, 2, 1, [('raw_meat', 1, 3)]),
    'bison': (1.2, 20, 2, 0, [('raw_meat', 2, 5), ('wool', 0, 2)]),
    'zebra': (2.0, 10, 2, 1, [('raw_meat', 1, 3)]),
    'giraffe': (1.5, 16, 4, 0, [('raw_meat', 2, 4)]),
    'elephant': (0.9, 40, 3, 0, [('raw_meat', 4, 7)]),
    'camel': (1.2, 14, 2, 0, [('raw_meat', 1, 3)]),
    'meerkat': (1.9, 2, 1, 1, []),
    'lizard': (1.8, 2, 1, 1, []),
    'monkey': (2.0, 5, 1, 1, []),
    'llama': (1.3, 10, 2, 0, [('raw_meat', 1, 2), ('wool', 1, 2)]),
    'dog': (2.0, 10, 1, 0, []),
}
FISH = (1.6, 2, 1, 0, [('raw_fish', 1, 1)])
# speed, health, height, how close it notices you, and how fast it comes, the time between bites; how hard it bites is
# in the browser (animals.js)
HUNT = {
    'wolf': (1.5, 10, 1, 15, 5.0, 1.2, [('raw_meat', 1, 2)]),
    'bear': (1.1, 26, 2, 9, 4.4, 1.5, [('raw_meat', 3, 5)]),
    'snake': (0.9, 4, 1, 4, 3.0, 1.2, []),
    'polar_bear': (1.1, 30, 2, 11, 4.4, 1.5, [('raw_meat', 3, 5)]),
    'lion': (1.3, 18, 2, 13, 4.9, 1.3, [('raw_meat', 1, 3)]),
}
HERDS = {'deer', 'caribou', 'zebra', 'horse', 'bison', 'seal', 'meerkat', 'flamingo', 'monkey', 'penguin', 'llama'}
NIGHT = {
    'fox',
    'hedgehog',
    'frog',
    'raccoon',
    'arctic_fox',
    'beaver',
}  # who's about after dark, besides the hunters; the others sleep
LIKES = {
    'cow': ('plant_fiber', 'apple', 'carrot', 'wheat', 'barley'),
    'sheep': ('plant_fiber', 'carrot', 'wheat', 'oats'),
    'goat': ('plant_fiber', 'apple', 'cabbage'),
    'chicken': ('wheat_seeds', 'barley_seeds', 'oats_seeds', 'rye_seeds', 'maize_seeds', 'sunflower_seeds'),
    'deer': ('apple', 'carrot', 'berries'),
    'rabbit': ('carrot', 'berries'),
    'fox': ('berries', 'raw_fish'),
    'squirrel': ('apple', 'berries', 'nuts'),
    'hedgehog': ('berries', 'mushroom_brown'),
    'capybara': ('berries', 'apple'),
    'penguin': ('raw_fish',),
    'frog': ('berries',),
    'caribou': ('plant_fiber', 'apple', 'berries'),
    'moose': ('plant_fiber', 'apple', 'berries'),
    'boar': ('apple', 'potato', 'mushroom_brown', 'nuts'),
    'raccoon': ('berries', 'apple', 'raw_fish'),
    'beaver': ('stick', 'plant_fiber'),
    'turtle': ('lettuce', 'cabbage', 'plant_fiber'),
    'horse': ('apple', 'carrot', 'wheat', 'oats'),
    'bison': ('plant_fiber', 'wheat', 'barley'),
    'zebra': ('plant_fiber', 'apple', 'wheat'),
    'giraffe': ('plant_fiber', 'apple'),
    'elephant': ('apple', 'plant_fiber', 'maize'),
    'camel': ('plant_fiber', 'wheat', 'carrot'),
    'monkey': ('apple', 'berries', 'nuts'),
    'llama': ('plant_fiber', 'wheat', 'carrot'),
    'seal': ('raw_fish',),
    'dog': ('raw_meat', 'cooked_meat', 'smoked_meat'),
}
MOST = {
    'hunter': 3,
    'land': 13,
    'fish': 5,
    'duck': 5,
    'bird': 7,
    'bee': 5,
    'butterfly': 4,
    'bat': 5,
    'crow': 0,  # (they come for the crops: farm.py)
}  # around each player
# how far off they turn up
RING = {
    'hunter': (26, 42),
    'land': (22, 42),
    'fish': (10, 34),
    'duck': (16, 40),
    'bird': (18, 36),
    'bee': (7, 22),
    'butterfly': (7, 22),
    'bat': (5, 20),
    'crow': (24, 40),
}
FOUL = ('rain', 'storm')  # weather to be at home in
# who doesn't mind the rain
WET_ONES = {'frog', 'turtle', 'crab', 'capybara', 'seal', 'penguin', 'flamingo'}
FAR, NEAR = 72, 48  # blocks: farther than this from everybody, it goes; closer, it counts as being around someone
NO_YOUNG = {'crab', 'lizard', 'frog', 'snake', 'turtle', 'meerkat'}
LOVE, REST, GROW = 30, 300, 600  # seconds: in love, until the next time, and until a baby is grown
GROUND = {
    'grass',
    'dirt',
    'coarse_dirt',
    'podzol',
    'mud',
    'sand',
    'red_sand',
    'gravel',
    'snow_block',
    'stone',
    'moss_block',
    'ice',
    'packed_ice',
}


# what bees and butterflies go to, besides the flowers
BLOOMS = {
    'berry_bush',
    'raspberry_bush',
    'blueberry_bush',
    'sunflower',
    'bluebell',
    'foxglove',
    'daisy',
    'lupine',
    'heather',
    'clover',
}


class Creature:
    def __init__(self, id, kind, x, y, z, yaw):
        self.id, self.kind, self.seed, self.yaw = id, kind, random.randrange(1 << 16), yaw
        self.group = kind if kind in MOST else 'hunter' if kind in HUNT else 'land'
        self.speed, self.hp, self.tall, self.shy, self.drops = LAND.get(kind) or (
            HUNT[kind][:3] + (0, HUNT[kind][6]) if kind in HUNT else FISH
        )
        self.full, self.bite = self.hp, 0
        self.mode, self.path, self.pace, self.since, self.until, self.rise = 'rest', [(x, y, z)], 0, 0, 0, 0
        self.born, self.love, self.ready, self.home, self.scared = None, 0, 0, (x, y, z), 0
        self.trust, self.rider = 0, None  # how often it has been fed, and who rides it (pets.py)
        self.task, self.errand = None, []  # what a crow is after; places to go and what to do there (farm.py)


class Wildlife:
    def __init__(self, room):
        self.room = room
        self.rng = random.Random()
        self.run = {}
        self.clear()

    def clear(self):
        self.names = []
        self.learn()
        self.all, self.next, self.now, self.news, self.gone, self.was = {}, 1, 0.0, set(), [], {}

    def learn(self):
        """The blocks that matter to them. Again when there are more: mods add theirs as a world opens."""
        blocks = self.room.registry.blocks if getattr(self.room, 'registry', None) else []
        if self.names and len(blocks) == len(self.names):
            return
        self.names = [b.name for b in blocks]
        self.bright = {b.id for b in blocks if (b.light or 0) >= 7}
        self.is_home = np.array([n in LIVES for n in self.names] or [False])
        self.places = {}  # chunk -> the homes in it

    # ----- where they are -----
    def at(self, c):
        """Where it is now: the same sum as in critters.js."""
        p, t = c.path, self.now - c.since
        if len(p) == 1:
            return p[0]
        if c.mode == 'fly':
            k = min(1, t / max(0.01, c.until - c.since))
            e = k * k * (3 - 2 * k)
            a, b = p
            return (
                a[0] + (b[0] - a[0]) * e,
                a[1] + (b[1] - a[1]) * e + math.sin(k * math.pi) * c.rise,
                a[2] + (b[2] - a[2]) * e,
            )
        d = t * c.pace
        for a, b in zip(p, p[1:]):
            n = math.dist(a, b) if c.mode == 'flit' else math.hypot(b[0] - a[0], b[2] - a[2])
            if d <= n:
                k = d / n if n else 1
                return (
                    a[0] + (b[0] - a[0]) * k,
                    a[1]
                    + (b[1] - a[1])
                    * (k if c.mode != 'walk' else max(0, min(1, (k - (0.1 if b[1] > a[1] else 0.5)) / 0.4))),
                    a[2] + (b[2] - a[2]) * k,
                )
            d -= n
        return p[-1]

    def go(self, c, mode, path, pace, stay=None, rise=0):
        """Sets it off along a path (or has it stay where it is, for stay seconds), and tells everybody."""
        n = sum(
            math.dist(a, b) if mode == 'flit' else math.hypot(b[0] - a[0], b[2] - a[2]) for a, b in zip(path, path[1:])
        )
        c.mode, c.path, c.pace, c.since, c.rise = mode, path, pace, self.now, rise
        c.until = self.now + (stay if stay is not None else n / pace)
        if len(path) > 1:
            a, b = path[-2:]
            c.yaw = math.atan2(a[0] - b[0], a[2] - b[2])
        self.news.add(c.id)

    def entry(self, c):
        g = 1 if c.born is None else min(1, round((self.now - c.born) / GROW, 2))
        return [
            c.id,
            c.kind,
            c.seed,
            c.mode,
            round(c.pace, 2),
            round(self.now - c.since, 2),
            round(c.until - c.since, 2),
            round(c.yaw, 2),
            round(c.rise, 1),
            g,
            [round(v, 2) for p in c.path for v in p],
        ]

    # ----- the lie of the land -----
    def block(self, x, y, z):
        return self.room.registry.blocks[self.room.world.get_block(x, y, z)]

    def loaded(self, x, z):
        return (x >> 4, z >> 4) in self.room.world.chunks

    def top(self, x, z):
        return self.room.world.top_at(x, z) if self.loaded(x, z) else -1

    def open(self, x, y, z):
        b = self.block(x, y, z)
        return not b.solid and b.name != 'water'

    def stands(self, x, y, z, tall):
        b = self.block(x, y - 1, z)
        return b.name in GROUND and all(self.open(x, y + k, z) for k in range(tall))

    def wet(self, x, y, z):
        return self.block(x, y, z).name == 'water'

    def step(self, x, y, z, tall):
        """The height it would stand at in that column, coming from height y, or None."""
        if not self.loaded(x, z):
            return None
        # and to go down it has to have come in over the top
        return next(
            (
                q
                for q in (y, y + 1, y - 1, y - 2)
                if self.stands(x, q, z, tall) and all(self.open(x, k, z) for k in range(q + tall, y + tall))
            ),
            None,
        )

    def floats(self, x, z):
        """The height of the water's surface there, if there's open water, else None."""
        y = self.top(x, z)
        return y + 0.82 if y > 0 and self.wet(x, y, z) else None

    def ground(self, x, z):
        """The natural ground under the trees at a column, or None: not on roofs, decks or fields."""
        y = self.top(x, z)
        while y > 1:
            b = self.block(x, y, z)
            if b.name in GROUND:
                return y + 1
            if b.solid and not any(w in b.name for w in ('leaves', 'log')) or b.name == 'water':
                return None
            y -= 1

    def flower(self, x, z, r):
        for _ in range(24):
            a = int(math.floor(x + self.rng.uniform(-r, r)))
            b = int(math.floor(z + self.rng.uniform(-r, r)))
            y = self.top(a, b)
            if y > 0 and ((n := self.block(a, y, b)).name.startswith('flower') or n.name in BLOOMS):
                return (a + 0.5, y + (1.15 if n.solid else 0.85), b + 0.5)

    def perch(self, x, z, r):
        """Somewhere a bird would sit: a treetop, a roof or, more often than not, the open ground, where people can
        see it.
        """
        got = []
        for _ in range(12):
            a = int(math.floor(x + self.rng.uniform(-r, r)))
            b = int(math.floor(z + self.rng.uniform(-r, r)))
            y = self.top(a, b)
            if y > 0 and self.block(a, y, b).solid:
                got.append((a + 0.5, y + 1, b + 0.5))
            if len(got) == 3:
                break
        return None if not got else got[0] if self.rng.random() < 0.35 else min(got, key=lambda p: p[1])

    # ----- deciding what to do next -----
    def people(self):
        return [p for p in self.room.players.values()]

    def closest(self, x, z):
        return min(
            ((math.hypot(p.pos[0] - x, p.pos[2] - z), p) for p in self.people()),
            key=lambda q: q[0],
            default=(1e9, None),
        )

    def line(self, c, at, yaw, far):
        """A walk that way, cell by cell, as far as it can go."""
        dx, dz, x, y, z = -math.sin(yaw), -math.cos(yaw), *at
        cx, cz, cy = int(math.floor(x)), int(math.floor(z)), int(round(y))
        path = [at]
        for k in range(1, int(far * 2) + 1):
            nx, nz = int(math.floor(x + dx * k / 2)), int(math.floor(z + dz * k / 2))
            if (nx, nz) == (cx, cz):
                continue
            if c.kind == 'fish':
                if not all(self.wet(a, cy, b) for a, b in ((nx, nz), (cx, nz), (nx, cz))):
                    break
                up = self.rng.choice((0, 0, 0, 1, -1))
                ny = cy + up if self.wet(nx, cy + up, nz) and self.wet(nx, cy + up + 1, nz) else cy
                spot = (nx + 0.5, ny + 0.3, nz + 0.5)
            elif c.kind == 'duck':
                if (
                    self.floats(nx, nz) != at[1]
                    or self.floats(cx, nz) is None
                    or self.floats(nx, cz) is None
                    or self.floats(nx + (dx > 0) - (dx < 0), nz + (dz > 0) - (dz < 0)) is None
                ):
                    break
                ny = cy
                spot = (nx + 0.5, at[1], nz + 0.5)
            else:
                ny = self.step(nx, cy, nz, c.tall)
                # not round a corner through a wall
                if (
                    ny is None
                    or nx != cx
                    and nz != cz
                    and (self.step(cx, cy, nz, c.tall) is None or self.step(nx, cy, cz, c.tall) is None)
                ):
                    break
                spot = (nx + 0.5, ny, nz + 0.5)
            path.append(spot)
            cx, cz, cy = nx, nz, ny
        return path

    def wander(self, c, yaw=None, wide=math.pi, far=None, fast=1):
        at = self.at(c)
        best = [at]
        for k in range(7):
            p = self.line(
                c,
                at,
                (c.yaw if yaw is None else yaw) + self.rng.uniform(-wide, wide) * (1 if k < 4 else 2),
                far or self.rng.uniform(3, 9),
            )
            if len(p) > len(best):
                best = p
            if len(best) > (3 if far is None else 6):
                break
        if len(best) == 1:
            self.go(c, 'rest', best, 0, stay=self.rng.uniform(1, 3))
            return
        self.go(c, 'walk', best, c.speed * fast * (0.35 if c.kind == 'duck' and fast == 1 else 1))

    # ----- homes, and somewhere to wait out the rain -----
    def homes(self, x, z, r):
        """The homes within r of a place: [(block name, x, y, z)]."""
        w, out = self.room.world, []
        self.learn()
        if len(self.places) > len(w.chunks) + 40:  # (they'd keep what's been unloaded in memory)
            self.places = {k: v for k, v in self.places.items() if w.chunks.get(k) is v[0]}
        for cx in range(int(x - r) >> 4, (int(x + r) >> 4) + 1):
            for cz in range(int(z - r) >> 4, (int(z + r) >> 4) + 1):
                ch = w.chunks.get((cx, cz))
                if not ch:
                    continue
                got = self.places.get((cx, cz))
                if not got or got[0] is not ch or got[1] < self.now:  # look again now and then: people build
                    ids = np.frombuffer(ch.data, dtype=np.uint16)
                    at = np.flatnonzero(self.is_home[ids]).tolist()
                    found = [(self.names[ch.data[i]], cx * 16 + (i & 15), i >> 8, cz * 16 + (i >> 4 & 15)) for i in at]
                    got = self.places[cx, cz] = (ch, self.now + 60, found)
                out += [h for h in got[2] if math.hypot(h[1] + 0.5 - x, h[3] + 0.5 - z) <= r]
        return out

    def foul(self):
        return self.room.weather in FOUL

    def covered(self, x, y, z):
        """Whether something keeps the rain off there."""
        return self.top(int(math.floor(x)), int(math.floor(z))) > y + 1

    def shelter(self, c, at):
        """In bad weather: home, if it has one near, or under a tree. Returns whether it did something about it."""
        if not self.foul() or c.group != 'land' or c.kind in WET_ONES:
            return False
        x, y, z = at
        mine = [h for h in self.homes(x, z, 34) if h[0] in HOME_OF.get(c.kind, ())]
        if mine:
            h = min(mine, key=lambda h: math.dist(h[1:], at))
            far = math.hypot(h[1] + 0.5 - x, h[3] + 0.5 - z)
            if far < 1.9 and abs(h[2] - y) < 3:
                self.remove(c)  # in it goes
                return True
            self.wander(c, math.atan2(x - h[1] - 0.5, z - h[3] - 0.5), 0.35, max(1.5, min(9, far)), 1.6)
            return True
        if self.covered(x, y, z):
            self.go(c, 'rest', [at], 0, stay=self.rng.uniform(6, 20))
            return True
        for _ in range(12):
            a, b = x + self.rng.uniform(-13, 13), z + self.rng.uniform(-13, 13)
            g = self.ground(int(math.floor(a)), int(math.floor(b)))
            if g is not None and self.covered(a, g, b):
                self.wander(c, math.atan2(x - a, z - b), 0.3, max(1.5, math.hypot(a - x, b - z)), 1.5)
                return True
        return False

    def come_out(self, p):
        """When it's fine: somebody comes out of a home not far from there. Returns whether they did."""
        x, z = p.pos[0], p.pos[2]
        near = [
            h for h in self.homes(x, z, 38) if math.hypot(h[1] - x, h[3] - z) > 9 and h[0] not in ('nest', 'wild_hive')
        ]
        if not near:
            return False
        name, hx, hy, hz = self.rng.choice(near)
        ch = self.room.world.chunks[(hx >> 4, hz >> 4)]
        bio = self.room.registry.biomes[ch.biome[(hx & 15) + (hz & 15) * 16]]
        kinds = [k for k in LIVES[name] if k in LAND and k in bio['animals'] and (k in NIGHT or not self.dark())]
        if name == 'beaver_door' and (not self.dark() or self.rng.random() < 0.5):
            kinds = ['beaver']
        spots = [
            (hx + i, y, hz + j)
            for i, j in ((0, 0), (0, -1), (1, 0), (0, 1), (-1, 0), (0, -2), (2, 0), (0, 2), (-2, 0))
            for y in (self.step(hx + i, hy, hz + j, 1),)
            if y is not None
        ]
        if not kinds or not spots:
            return False
        kind = self.rng.choice(kinds)
        if self.rng.random() > self.about(kind, hx, hz):
            return False
        a, y, b = spots[0]
        self.add(kind, a + 0.5, y, b + 0.5)
        return True

    # ----- bats -----
    def buried(self, x, y, z):
        """Whether there's a lot of rock overhead."""
        x, y, z = (int(math.floor(v)) for v in (x, y, z))
        top = self.top(x, z)
        return top - y > 7 and sum(self.block(x, k, z).opaque for k in range(y + 1, top + 1)) > 5

    def roost(self, x, y, z):
        """Under the roof of a cave over a place, or None."""
        for k in range(14):
            if not self.open(x, y + k, z):
                b = self.block(x, y + k, z)
                return (x + 0.5, y + k, z + 0.5) if k > 1 and b.opaque else None

    def flutter(self, c, yaw=None):
        """A few turns through the cave, and up to the roof again."""
        x, y, z = at = self.at(c)
        cx, cy, cz = int(math.floor(x)), int(math.ceil(y)) - 2, int(math.floor(z))
        if not self.open(cx, cy, cz):
            cy += 1
        path, r = [at], self.rng
        yaw = r.uniform(0, math.tau) if yaw is None else yaw
        for _ in range(r.randint(3, 7)):
            for _try in range(6):
                t, far, up = yaw + r.uniform(-1.1, 1.1) * (1 + _try / 3), r.uniform(2.5, 6), r.uniform(-1.5, 1.5)
                n = int(far * 2)
                way = [
                    (cx + 0.5 - math.sin(t) * far * k / n, cy + 0.5 + up * k / n, cz + 0.5 - math.cos(t) * far * k / n)
                    for k in range(1, n + 1)
                ]
                cells = [tuple(int(math.floor(v)) for v in q) for q in way]
                if all(self.loaded(a, b) and self.open(a, h, b) and self.open(a, h - 1, b) for a, h, b in cells):
                    path.append(way[-1])
                    cx, cy, cz = cells[-1]
                    yaw = t
                    break
        end = self.roost(cx, cy, cz)
        if end:
            path.append(end)
        if len(path) == 1:
            self.go(c, 'rest', [at], 0, stay=r.uniform(2, 6))
        else:
            self.go(c, 'flit', path, r.uniform(4, 5.5))

    def think(self, c):
        x, y, z = at = self.at(c)
        r = self.rng
        d, p = self.closest(x, z)
        if c.group == 'pet':
            self.room.pets.think(c)
            return
        if c.kind == 'crow':
            self.room.farm.crow(c)
            return
        if c.errand and self.run_errand(c, at):
            return
        if c.kind == 'bat':
            if c.mode == 'rest' or not self.block(int(math.floor(x)), int(round(y)), int(math.floor(z))).opaque:
                self.flutter(c)
            else:
                self.go(c, 'rest', [at], 0, stay=r.uniform(4, 25))
            return
        if c.kind == 'bird':
            if self.foul() and c.mode == 'rest':  # back to the nest, or in among the leaves
                nest = [h for h in self.homes(x, z, 30) if h[0] == 'nest']
                if nest and math.dist(at, nest[0][1:]) > 1.5:
                    _, a, b, e = min(nest, key=lambda h: math.dist(h[1:], at))
                    self.fly(c, (a + 0.5, b + 0.3, e + 0.5))
                else:
                    self.go(c, 'rest', [at], 0, stay=r.uniform(10, 30))
                return
            if c.mode == 'rest':
                to = self.perch(x, z, 14)
                if to:
                    self.fly(c, to)
                    return
            self.go(c, 'rest', [at], 0, stay=r.uniform(3, 11))
            return
        if c.kind in ('bee', 'butterfly'):
            if c.mode == 'rest':
                to = self.flower(x, z, 10) or tuple(v + r.uniform(-1.5, 1.5) * (k != 1) for k, v in enumerate(c.home))
                self.go(c, 'flit', [at, to], 2.2 if c.kind == 'bee' else 1.3)
            else:
                self.go(c, 'rest', [at], 0, stay=r.uniform(1.5, 6))
            return
        if c.group in ('land', 'hunter'):
            # somebody may have dug it away, or built there
            cx, cz = int(math.floor(x)), int(math.floor(z))
            ny = self.step(cx, int(round(y)), cz, c.tall)
            if ny is None:
                ny = self.ground(cx, cz)
            if ny is None:
                self.remove(c)
                return
            if ny != round(y):
                c.path = [(x, ny, z)]
                c.mode = 'rest'
                self.news.add(c.id)
            if self.shelter(c, at):
                return
            mate = self.mate(c)
            if mate:
                q = self.at(mate)
                self.wander(c, math.atan2(x - q[0], z - q[2]), 0.3, max(1, min(8, math.dist(at, q))))
                return
        if c.mode == 'walk' and r.random() < 0.75:
            self.go(c, 'rest', [at], 0, stay=r.uniform(2, 7))
        elif (
            c.born is not None
            and (
                m := min(
                    (o for o in self.all.values() if o.kind == c.kind and o.born is None),
                    key=lambda o: math.dist(self.at(o), at),
                    default=None,
                )
            )
            and math.dist(self.at(m), at) > 4
        ):
            q = self.at(m)
            self.wander(c, math.atan2(x - q[0], z - q[2]), 0.4)
        elif p and d > 13 and c.group == 'land' and r.random() < 0.4:
            self.wander(c, math.atan2(x - p.pos[0], z - p.pos[2]), 0.6)  # they drift your way, up to a point
        else:
            self.wander(c)

    def run_errand(self, c, at):
        """On its way to do something: [((x, y, z), seconds it takes, fn(x, y, z) -> whether to go on), ...]"""
        spot, stay, do = c.errand[0]
        far = math.hypot(spot[0] + 0.5 - at[0], spot[2] + 0.5 - at[2])
        if far > 1.2:
            c.tries = getattr(c, 'tries', 0) + 1
            if c.tries > 12:
                c.errand = []
                return False
            self.wander(c, math.atan2(at[0] - spot[0] - 0.5, at[2] - spot[2] - 0.5), 0.25, max(1, far))
            return True
        if not getattr(c, 'busy', False):
            c.busy = True
            self.go(c, 'rest', [at], 0, stay=stay)
            return True
        c.busy, c.tries = False, 0
        c.errand.pop(0)
        if not do(*spot):
            c.errand = []
        return bool(c.errand) and self.run_errand(c, at)

    def fly(self, c, to):
        a = self.at(c)
        d = math.hypot(to[0] - a[0], to[2] - a[2])
        self.go(c, 'fly', [a, to], 1, stay=0.8 + d / 6, rise=1.5 + d * 0.22)

    def scare(self, c, x, z):
        """Away from there, quickly."""
        a = self.at(c)
        c.scared = self.now + 2.5
        if c.kind == 'bat':
            self.flutter(c, math.atan2(x - a[0], z - a[2]))
        elif c.kind == 'bird':
            for _ in range(4):
                t = math.atan2(a[2] - z, a[0] - x) + self.rng.uniform(-1, 1)
                d = self.rng.uniform(14, 28)
                to = self.perch(a[0] + math.cos(t) * d, a[2] + math.sin(t) * d, 4)
                if to:
                    self.fly(c, to)
                    return
        else:
            self.wander(c, math.atan2(x - a[0], z - a[2]), 0.5, 9, 2.2)

    def look_out(self):
        """The shy ones run from somebody running, and birds and ducks from anybody close."""
        run = self.run = {}
        for p in self.people():
            o = self.was.get(p.id)
            self.was[p.id] = p.pos
            run[p.id] = o is not None and math.hypot(p.pos[0] - o[0], p.pos[2] - o[2]) / (4 * TICK) > 5
        for c in list(self.all.values()):
            if (
                c.scared > self.now
                or c.mode == 'fly'
                or c.kind == 'bat'
                and c.mode == 'flit'
                or not (c.shy or c.kind in ('bird', 'duck', 'bat', 'crow'))
                or c.errand
            ):
                continue
            a = self.at(c)
            for p in self.people():
                d = math.dist(p.pos, a)
                if c.kind == 'crow' and d < 6:
                    c.scared = self.now + 9
                    self.room.farm.off(c)
                    break
                if d < (4.5 if c.kind in ('bird', 'duck', 'bat') else 7 if run[p.id] else 1.8):
                    self.scare(c, p.pos[0], p.pos[2])
                    break

    def fire(self, x, y, z, r=7):
        """The nearest light a hunter won't go near: a campfire, a torch or a lamp, there or in somebody's hand."""
        for p in self.people():
            if p.torch and math.hypot(p.pos[0] - x, p.pos[2] - z) < r:
                return p.pos
        w, bright = self.room.world, self.bright
        x, y, z = int(x), int(y), int(z)
        for cx in range((x - r) >> 4, ((x + r) >> 4) + 1):
            for cz in range((z - r) >> 4, ((z + r) >> 4) + 1):
                ch = w.chunks.get((cx, cz))
                if not ch:
                    continue
                for k in range(max(z - r, cz * 16), min(z + r + 1, cz * 16 + 16)):
                    a, b = max(x - r, cx * 16) & 15, min(x + r, cx * 16 + 15) & 15
                    for j in range(max(0, y - 3), min(127, y + 5)):
                        i = (k & 15) * 16 + j * 256
                        for n, v in enumerate(ch.data[i + a : i + b + 1]):
                            if v in bright:
                                return (cx * 16 + a + n + 0.5, j, k + 0.5)

    def hunt(self):
        """After dark: toward whoever comes too close, and a bite when it gets there. Fire keeps them off, and so does
        a wall: they never come indoors.
        """
        for c in list(self.all.values()):
            if c.group != 'hunter' or c.scared > self.now:
                continue
            _, _, _, sees, fast, rest, _ = HUNT[c.kind]
            x, y, z = a = self.at(c)
            best = None
            for p in self.people():
                mode = (p.rules or {}).get('mode') or self.room.mode
                d = math.dist(p.pos, a)
                if (
                    mode == 'survival'
                    and d < sees * (1.4 if self.run.get(p.id) else 1) * (1.5 if c.hp < c.full else 1)
                    and (best is None or d < best[0])
                ):
                    best = (d, p)
            if not best:
                continue
            f = self.fire(x, y, z)
            if f or c.hp < c.full * 0.3:
                self.scare(c, *(f or best[1].pos)[::2])
                continue
            d, p = best
            if d < 1.9:
                if c.bite <= self.now:
                    c.bite = self.now + rest
                    p.send({'t': 'wild', 'bite': c.id})
                if c.mode != 'rest':
                    self.go(c, 'rest', [a], 0, stay=0.5)
                yaw = math.atan2(x - p.pos[0], z - p.pos[2])
                if abs(math.atan2(math.sin(yaw - c.yaw), math.cos(yaw - c.yaw))) > 0.4:
                    c.yaw = yaw
                    self.news.add(c.id)
            else:
                self.wander(c, math.atan2(x - p.pos[0], z - p.pos[2]), 0.12, max(1.5, min(7, d - 0.6)), fast / c.speed)

    # ----- coming and going -----
    def add(self, kind, x, y, z):
        c = Creature(self.next, kind, x, y, z, self.rng.uniform(-math.pi, math.pi))
        self.next += 1
        self.all[c.id] = c
        self.go(c, 'rest', [(x, y, z)], 0, stay=self.rng.uniform(0.2, 5))
        return c

    def add_young(self, kind, x, y, z):
        c = self.add(kind, x, y, z)
        c.born = self.now - self.rng.uniform(0, 0.4) * GROW
        return c

    def young(self, kind, x, z):
        """Whether one that turns up has young ones with it: many do in spring."""
        s = self.room.seasons
        return (
            s.name == 'spring'
            and seasons.change(self.climate(x, z)) > 0.4
            and kind not in NO_YOUNG
            and self.rng.random() < 0.4
        )

    def remove(self, c):
        self.all.pop(c.id, None)
        self.news.discard(c.id)
        self.gone.append(c.id)

    def turn_up(self, group, p):
        r = self.rng
        if group == 'land' and r.random() < 0.5 and self.come_out(p):
            return
        a, b = RING[group]
        t, d = r.uniform(0, math.tau), r.uniform(a, b)
        x, z = p.pos[0] + math.cos(t) * d, p.pos[2] + math.sin(t) * d
        cx, cz = int(math.floor(x)), int(math.floor(z))
        if not self.loaded(cx, cz) or self.closest(x, z)[0] < a - 1:
            return
        if group in ('land', 'hunter'):
            ch = self.room.world.chunks[(cx >> 4, cz >> 4)]
            bio = self.room.registry.biomes[ch.biome[(cx & 15) + (cz & 15) * 16]]
            y = self.ground(cx, cz)
            kinds = (
                [k for k in bio['animals'] if k in LAND and (k in NIGHT or not self.dark())]
                if group == 'land'
                else [k for k in bio.get('predators', ()) if k in HUNT]
            )
            if not kinds or y is None:
                return
            kind = r.choice(kinds)
            if r.random() > self.about(kind, cx, cz):
                return
            if self.stands(cx, y, cz, (LAND.get(kind) or HUNT.get(kind))[2]) and not (
                group == 'hunter' and self.fire(x, y, z, 10)
            ):
                self.add(kind, cx + 0.5, y, cz + 0.5)
                # some go about in twos and threes
                for k in range(1, 3 if kind in HERDS and r.random() < 0.6 else 1):
                    ny = self.step(cx + k, y, cz, LAND[kind][2])
                    if ny is not None:
                        self.add(kind, cx + k + 0.5, ny, cz + 0.5)
                if group == 'land' and self.young(kind, cx, cz):
                    for _ in range(r.randint(1, 2)):
                        self.add_young(kind, cx + 0.5 + r.uniform(-0.3, 0.3), y, cz + 0.5)
        elif group == 'bat':
            y = int(p.pos[1] + r.uniform(-3, 5))
            y = next((q for q in (y, y + 1, y - 1, y + 2, y - 2, y + 3, y - 3) if self.open(cx, q, cz)), None)
            at = y and self.buried(cx, y, cz) and self.roost(cx, y, cz)
            if at:
                self.add('bat', *at)
        elif group == 'fish':
            y = self.top(cx, cz) - r.randint(1, 3)
            if y > 1 and self.wet(cx, y, cz) and self.wet(cx, y + 1, cz):
                self.add('fish', cx + 0.5, y + 0.3, cz + 0.5)
        elif group == 'duck':
            y = self.floats(cx, cz)
            if y is not None and all(self.floats(cx + i, cz + j) == y for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                self.add('duck', cx + 0.5, y, cz + 0.5)
                if self.young('duck', cx, cz):
                    for _ in range(r.randint(2, 4)):
                        self.add_young('duck', cx + 0.5 + r.uniform(-0.8, 0.8), y, cz + 0.5 + r.uniform(-0.8, 0.8))
        else:
            at = self.perch(x, z, 3) if group == 'bird' else self.flower(x, z, 5)
            if at and self.closest(at[0], at[2])[0] > 5:
                self.add(group, *at)

    def wanted(self, group, p):
        if group == 'bat':
            return self.buried(*p.pos)
        if group == 'land' and self.foul():
            return False
        if group in ('bee', 'butterfly'):
            x, z = int(p.pos[0]), int(p.pos[2])
            ch = self.room.world.chunks.get((x >> 4, z >> 4))
            if (
                self.room.weather in ('drizzle', 'rain', 'storm')
                or ch
                and self.room.registry.biomes[ch.biome[(x & 15) + (z & 15) * 16]]['precip'] == 'snow'
            ):
                return False
        if group == 'hunter':
            return self.dark() and self.room.world.settings.get('predators', True)
        return group in ('land', 'fish') or not self.dark()  # the rest sleep at night

    def climate(self, x, z):
        ch = self.room.world.chunks.get((x >> 4, z >> 4))
        return ch.temp[(x & 15) + (z & 15) * 16] / 255 if ch else 0.5

    def about(self, kind, x, z):
        """How likely it is to be about there at this time of year, against the usual (seasons.py)."""
        return self.room.seasons.about(kind, self.climate(int(x), int(z)))

    def dark(self):
        return not -0.01 < self.room.day_time < 0.53

    def manage(self):
        groups = [g for g in MOST if not self.room.single or g not in ('land', 'fish', 'hunter')]
        ps = self.people()
        for c in list(self.all.values()):
            if c.group == 'pet':
                if c.born is not None and self.now - c.born > GROW:
                    c.born = None
                    self.news.add(c.id)
                continue
            a = self.at(c)
            d, p = self.closest(a[0], a[2])
            asleep = c.group == 'land' and c.kind not in NIGHT and c.born is None and not c.ready and self.dark()
            if (
                d > FAR
                or p
                and d > (4 if c.group in ('bee', 'butterfly') else 12)
                and (asleep or not (self.wanted(c.group, p) or c.group == 'land') or not self.about(c.kind, a[0], a[2]))
            ):
                self.remove(c)
            elif c.born is not None and self.now - c.born > GROW:
                c.born = None
                self.news.add(c.id)
        where = [(c.group, *self.at(c)) for c in self.all.values()]
        for p in ps:
            for g in groups:
                n = sum(1 for k, x, _, z in where if k == g and abs(x - p.pos[0]) < NEAR and abs(z - p.pos[2]) < NEAR)
                most = (4 if g == 'land' and self.dark() else MOST[g]) * (
                    1 if g in ('hunter', 'fish') else self.about(g, p.pos[0], p.pos[2])
                )
                if n < most and self.wanted(g, p):
                    self.turn_up(g, p)

    # ----- what people do to them -----
    def hit(self, p, id, damage, far=False):
        c = self.all.get(id)
        if not c or c.kind == 'dog' or c.group not in ('land', 'fish', 'hunter') or math.dist(self.at(c), p.pos) > (70 if far else 9):
            return
        c.hp -= max(1, min(12, damage))
        if c.hp > 0:
            self.room.broadcast({'t': 'wild', 'hurt': id})
            if c.group != 'hunter' or c.hp < c.full * 0.3:
                self.scare(c, p.pos[0], p.pos[2])
            return
        a = self.at(c)
        self.remove(c)
        if c.born is None and c.drops:
            p.send(
                {
                    't': 'wild',
                    'drops': [[i, self.rng.randint(lo, hi)] for i, lo, hi in c.drops],
                    'at': [round(v, 2) for v in a],
                }
            )

    def feed(self, p, id, item):
        c = self.all.get(id)
        if not c or item not in LIKES.get(c.kind, ()) or math.dist(self.at(c), p.pos) > 9:
            return
        if c.kind in TAME and c.group != 'pet' and c.born is None:
            c.trust += 1
            p.send({'t': 'wild', 'fed': id, 'ok': True})
            self.go(c, 'rest', [self.at(c)], 0, stay=8)
            c.scared = self.now + 8  # (it doesn't run)
            if c.trust >= TRUST:
                self.room.pets.won(c, p)
            else:
                p.send({'t': 'toast', 'message': f'It eats from your hand. {c.trust} of {TRUST}'})
            return
        ok = c.born is not None or c.ready <= self.now
        if ok and c.born is not None:
            c.born -= GROW * 0.1
            self.news.add(id)
        elif ok:
            c.love = self.now + LOVE
            self.room.broadcast({'t': 'wild', 'love': id})
        p.send({'t': 'wild', 'fed': id, 'ok': ok})

    def mate(self, c):
        """Another one in love, close by. Once they meet there's a baby."""
        self.learn()
        if c.love <= self.now:
            return None
        a = self.at(c)
        o = min(
            (o for o in self.all.values() if o is not c and o.kind == c.kind and o.love > self.now),
            key=lambda o: math.dist(self.at(o), a),
            default=None,
        )
        if not o or math.dist(self.at(o), a) > 14:
            return None
        if math.dist(self.at(o), a) < 2.2:
            c.love = o.love = 0
            c.ready = o.ready = self.now + REST
            b = self.add(c.kind, *a)
            b.born = self.now
            if c.group == 'pet':
                self.room.pets.adopt(b, c.owner, c.named, c.stay)
            self.room.broadcast({'t': 'wild', 'born': b.id})
            return None
        return o

    # ----- every tick -----
    def on(self):
        s = self.room.world.settings
        return s.get('animals', True) and s.get('worldType', 'normal') == 'normal'

    def tick(self):
        self.now += TICK
        n = self.room.world.tick_count
        if not self.on() or not self.room.players:
            for c in list(self.all.values()):
                if c.group != 'pet':
                    self.remove(c)
                elif c.until <= self.now and self.room.players:
                    self.think(c)
        else:
            if n % 4 == 0:
                self.look_out()
            if n % 8 == 0:
                self.hunt()
            if n % 10 == 0:
                self.manage()
            for c in list(self.all.values()):
                if c.until <= self.now and c.id in self.all:
                    self.think(c)
        self.room.pets.tick()
        if self.news or self.gone:
            self.room.broadcast(
                {'t': 'wild', 'list': [self.entry(self.all[i]) for i in self.news if i in self.all], 'gone': self.gone}
            )
            self.news, self.gone = set(), []

    def message(self, p, m):
        id = m.get('id')
        if not isinstance(id, int):
            return
        if m.get('op') == 'hit' and isinstance(m.get('n'), (int, float)):
            self.hit(p, id, m['n'], m.get('far') is True)
        elif m.get('op') == 'feed' and isinstance(m.get('item'), str):
            self.feed(p, id, m['item'])
