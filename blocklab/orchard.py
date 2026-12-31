"""Fruit trees that people plant, and the beehives they keep beside them.

A young fruit tree is made of a fruit and compost. It grows for about a day, and from then on it blooms, bears and rests, over
and over; in winter nothing happens. Bees within reach of the blossom double the fruit. A hive fills with honey as fast
as there are flowers round it, and its bees sting whoever opens it, unless a fire smokes beside it.
"""

import math
import random

FRUIT = {'apple': ('Apple', '#c8342c'), 'pear': ('Pear', '#c9c24a'), 'cherry': ('Cherry', '#a81f3c')}
BLOOM = {'apple': '#f6dfe4', 'pear': '#fbfaf2', 'cherry': '#f2a8c0'}
GROW, REST, BLOSSOM = 1.0, 0.25, 0.12  # days until it's grown, between two crops, and in bloom
BEARS = 9  # how many of its leaves have fruit at a time
REACH = 12  # blocks bees go
HONEY = 480  # seconds to fill a hive with a dozen flowers round it
SMOKE = 3
FLOWERS = ('flower', 'bluebell', 'foxglove', 'daisy', 'lupine', 'heather', 'clover', 'sunflower', 'berry_bush', '_bloom', 'lavender')


def leaves(seed, spots=(), w=2, h=2):
    """A leaf block's face, with something in it: [(x, y, colour)]."""
    r = random.Random(seed)
    rows = [[r.choices('.abcd', (9, 34, 26, 20, 11))[0] for _ in range(16)] for _ in range(16)]
    pal = {'a': '#4c8a34', 'b': '#3f7529', 'c': '#5d9c42', 'd': '#335f22'}
    for x, y, col in spots:
        k = next((k for k, v in pal.items() if v == col), None)
        if not k:
            k = 'mnopq'[len(pal) - 4]
            pal[k] = col
        for i in range(w):
            for j in range(h):
                rows[(y + j) % 16][(x + i) % 16] = k
    return {'pal': pal, 'rows': [''.join(q) for q in rows]}


def add(c):
    """Blocks, items and recipes. c: the Content that's being built (content.py)."""
    c.item('pear', 'Pear', food={'food': 4, 'drink': 1, 'spoil': 6})
    c.item('cherry', 'Cherries', food={'food': 3, 'drink': 1, 'spoil': 4})
    c.reg.items['pear']['icon'] = {
        'pal': {'a': '#c9c24a', 'l': '#e0da74', 'd': '#a39c34', 's': '#6b4a2c', 'g': '#4c8a34'},
        'rows': ['', '........ss......', '.......ss.gg....', '.......s.ggg....', '......aas.......', '.....alaad......', '.....alaad......', '.....alaad......', '....alaaaad.....', '...alaaaaaad....', '...alaaaaaad....', '...aaaaaaaad....', '...aaaaaaadd....', '....aaaaadd.....', '.....ddddd......', ''],
    }
    c.reg.items['cherry']['icon'] = {
        'pal': {'a': '#a81f3c', 'l': '#e0607a', 'd': '#7a1228', 's': '#4c6a2a', 'g': '#4c8a34'},
        'rows': ['', '.........gggg...', '........sggg....', '.......ss.......', '......s.s.......', '.....s...s......', '....s.....s.....', '...ss.....s.....', '..aaaa....ss....', '.alaaad..aaaa...', '.alaaad.alaaad..', '.aaaaad.alaaad..', '.aaaadd.aaaaad..', '..dddd..aaaadd..', '.........dddd...', ''],
    }
    r = random.Random(4)
    for f, (disp, col) in FRUIT.items():
        spots = [(r.randrange(16), r.randrange(16)) for _ in range(9)]
        c.reg.define_block(
            f'{f}_sapling',
            display=f'Young {disp} Tree',
            tex='sapling',
            hardness=0,
            cross=True,
        )
        c.reg.items[f'{f}_sapling']['icon'] = {
            'pal': {'s': '#6b4a2c', 'g': '#4c8a34', 'l': '#6aa84a', 'f': col},
            'rows': ['', '......ggg.......', '....gglllg......', '...glgfglgg.....', '...gggggggfg....', '..gfglggglggg...', '..ggggsggggg....', '...gg.s.ggf.....', '....ggsgg.......', '......sg........', '......s.........', '......s.........', '......s.........', '.....sss........', '................', ''],
        }
        for stage, tex in (
            ('', leaves(f)),
            ('_bloom', leaves(f, [(x, y, BLOOM[f] if i % 3 else '#ffffff') for i, (x, y) in enumerate(spots)])),
            ('_ripe', leaves(f, [(x, y, col) for x, y in spots[:5]], 2, 3 if f == 'pear' else 2)),
        ):
            n = f'{f}_leaves{stage}'
            c.reg.define_block(
                n,
                display=f'{disp} Leaves',
                tex={k: f'{n}#{k}' for k in ('top', 'side', 'bottom')},
                tex_data={k: tex for k in ('top', 'side', 'bottom')},
                hardness=0.2,
                transparent=True,
                drops=[[f, 1, 2, 1]] if stage == '_ripe' else [['stick', 1, 1, 0.1]],
            )
            if stage:
                c.reg.items[n]['state'] = f'{f}_leaves'
        c.reg.recipes.append({'shapeless': [f, 'compost'], 'out': [f'{f}_sapling', 1]})
    # (pears and cherries fall from the trees of the woods too, now and then)
    c.reg.blocks[c.reg.B['leaves']].drops += [['pear', 1, 1, 0.03], ['cherry', 1, 1, 0.03]]
    c.item('honey', 'Honey', food={'food': 5, 'drink': 1})
    c.reg.items['honey']['icon'] = {
        'pal': {'w': '#8a6440', 'g': '#d8e4ea', 'h': '#e8a020', 'l': '#ffd060', 'd': '#b8740c'},
        'rows': ['', '....wwwwwwww....', '....wwwwwwww....', '.....gggggg.....', '....gggggggg....', '...ghhhhhhhhg...', '...glhhhhhhhg...', '...glhhhhhhhg...', '...glhhhhhhdg...', '...ghhhhhhhdg...', '...ghhhhhhhdg...', '...ghhhhhhddg...', '...ghhhhhdddg...', '....gggggggg....', '', ''],
    }
    c.tag('honey', 'sugar')
    wood, wax = 'tile:planks', '#e8a020'
    part = lambda *b, t='wood': {'box': list(b), 'tex': t}
    for full in (False, True):
        n = 'beehive_full' if full else 'beehive'
        data = {'top': wood, 'side': wood, 'bottom': wood, 'wood': wood, 'roof': '#8a8c93', 'dark': wax if full else '#241a12', 'leg': 'tile:log_side'}
        c.reg.define_block(
            n,
            display='Beehive',
            tex={f: f'{n}#{f}' for f in data},
            tex_data=data,
            hardness=1,
            tool='axe',
            transparent=True,
            solid=True,
            facing=True,
            form='parts',
            height=16,
            group=None,
            drops=[['beehive', 1, 1, 1]],
            parts=[
                part(2, 0, 2, 4, 4, 4, t='leg'), part(12, 0, 2, 14, 4, 4, t='leg'), part(2, 0, 12, 4, 4, 14, t='leg'), part(12, 0, 12, 14, 4, 14, t='leg'),
                part(1, 4, 1, 15, 9, 15), part(2, 9, 2, 14, 13, 14), part(0, 13, 0, 16, 15, 16, t='roof'),
                part(5, 5, 0, 11, 6, 1, t='dark'), part(4, 4, 0, 12, 5, 1, t='leg'), *([part(4, 10, 1, 6, 12, 2, t='dark'), part(9, 9, 1, 11, 12, 2, t='dark')] if full else []),
            ],
        )
    c.reg.items['beehive_full']['state'] = 'beehive'
    c.reg.items['beehive']['icon'] = {
        'pal': {'r': '#8a8c93', 'w': '#a9814a', 'd': '#8a6637', 'k': '#241a12', 'l': '#6b4a2c', 'y': '#f2b52c'},
        'rows': ['', '.rrrrrrrrrrrrrr.', '.rrrrrrrrrrrrrr.', '..wwwwwwwwwwww..', '..wwwwwwwwwwww..', '..dddddddddddd..', '.wwwwwwwwwwwwww.', '.wwwwwwwwwwwwww.', '.wwwwwwwwwwwwww.', '.wwwwkkkkkkwwww.', '.dddddddddddddd.', '..ll........ll..', '..ll..yk....ll..', '..ll........ll..', '..ll........ll..', ''],
    }
    c.shaped(['PPP', 'SHS', 'P P'], {'P': 'planks', 'S': 'stick', 'H': 'plant_fiber'}, 'beehive')


def shape(x, y, z):
    """A small round tree standing on (x, y - 1, z): (its trunk, its leaves)."""
    trunk = [(x, y + k, z) for k in range(4)]
    crown = [(x + i, y + k, z + j) for k in (2, 3, 4) for i in (-1, 0, 1) for j in (-1, 0, 1) if not (k == 4 and i and j)]
    crown += [(x + i, y + 3, z + j) for i, j in ((2, 0), (-2, 0), (0, 2), (0, -2))]
    crown.append((x, y + 5, z))
    return trunk, [c for c in crown if c not in trunk]


class Orchard:
    def __init__(self, room):
        self.room, self.rng = room, random.Random()
        self.clear()

    def clear(self):
        self.trees, self.hives = {}, {}  # (x, y, z) -> {'fruit', 'stage', 'due'}; -> how full, 0 to 1

    def load(self, d):
        d = d if isinstance(d, dict) else {}
        at = lambda k: tuple(int(v) for v in k.split(','))
        self.trees = {at(k): v for k, v in (d.get('trees') or {}).items()}
        self.hives = {at(k): float(v) for k, v in (d.get('hives') or {}).items()}

    def to_json(self):
        k = lambda p: ','.join(map(str, p))
        return {'trees': {k(p): v for p, v in self.trees.items()}, 'hives': {k(p): round(v, 3) for p, v in self.hives.items()}}

    def install(self, reg):
        """What a right-click does."""
        for f in FRUIT:
            reg.blocks[reg.B[f'{f}_leaves_ripe']].on_use = self.pick
        for n in ('beehive', 'beehive_full'):
            reg.blocks[reg.B[n]].on_use = self.open

    # ----- -----
    @property
    def w(self):
        return self.room.world

    def day(self):
        return 20 * (self.w.settings.get('dayLength') or 1200)

    def due(self, days):
        return self.w.tick_count + int(days * self.day() * self.rng.uniform(0.85, 1.2))

    def put(self, p, name):
        self.w.set_block(*p, self.room.registry.B[name])

    def person(self):
        return self.room.players.get(getattr(self.w.actor, 'id', None))

    # ----- trees -----
    def changed(self, x, y, z, old, new):
        p = (x, y, z)
        fruit = new.removesuffix('_sapling')
        if new != fruit and fruit in FRUIT:
            self.trees[p] = {'fruit': fruit, 'stage': 'young', 'due': self.due(GROW)}
        elif p in self.trees and new != 'log':
            del self.trees[p]
        if new == 'beehive' and old != 'beehive_full':
            self.hives[p] = 0
        elif not new.startswith('beehive'):
            self.hives.pop(p, None)

    def compost(self, p):
        """Compost round a young one: half the time that's left (farm.py)."""
        t = self.trees.get(p)
        if not t or t['stage'] != 'young':
            return False
        t['due'] = self.w.tick_count + max(0, t['due'] - self.w.tick_count) // 2
        return True

    def grow(self, p, t):
        w, reg = self.w, self.room.registry
        trunk, crown = shape(*p)
        free = lambda q: (n := w.block_name(*q)) == 'air' or 'leaves' in n or reg.blocks[w.get_block(*q)].cross
        if not all(free(q) for q in trunk[1:]):
            t['due'] = self.due(0.1)  # something's in the way
            return
        t['stage'], t['due'] = 'rest', self.due(REST / 2)
        for q in trunk:
            self.put(q, 'log')
        for q in crown:
            if free(q):
                self.put(q, f'{t["fruit"]}_leaves')

    def crown(self, p, t):
        f = f'{t["fruit"]}_leaves'
        return [q for q in shape(*p)[1] if self.w.block_name(*q).startswith(f)]

    def bees(self, p):
        return any(math.dist(p, h) < REACH for h in self.hives)

    def turn(self, p, t):
        """The next thing in its year."""
        if t['stage'] == 'young':
            self.grow(p, t)
            return
        f, crown = f'{t["fruit"]}_leaves', self.crown(p, t)
        if not crown:
            del self.trees[p]
            return
        if t['stage'] == 'rest':
            if self.room.seasons.name == 'winter':
                t['due'] = self.due(0.2)
                return
            t['stage'], t['due'] = 'bloom', self.due(BLOSSOM)
            for q in crown:
                self.put(q, f'{f}_bloom')
        elif t['stage'] == 'bloom':
            many = BEARS * (2 if self.bees(p) else 1)
            self.rng.shuffle(crown)
            for i, q in enumerate(crown):
                self.put(q, f'{f}_ripe' if i < many else f)
            t['stage'], t['due'] = 'ripe', self.due(1.5)
        else:  # what nobody picked falls
            for q in crown:
                if self.w.block_name(*q) == f'{f}_ripe':
                    self.put(q, f)
                    if self.rng.random() < 0.4:
                        self.room.drops.put(t['fruit'], 1, (q[0] + 0.5, q[1], q[2] + 0.5))
            t['stage'], t['due'] = 'rest', self.due(REST)

    def pick(self, w, x, y, z):
        name = w.block_name(x, y, z)
        f = name.split('_')[0]
        self.put((x, y, z), f'{f}_leaves')
        self.room.drops.put(f, self.rng.randint(1, 2), (x + 0.5, y - 0.1, z + 0.5))
        for p, t in self.trees.items():
            if t['stage'] == 'ripe' and (x, y, z) in shape(*p)[1] and not any(w.block_name(*q).endswith('_ripe') for q in self.crown(p, t)):
                t['stage'], t['due'] = 'rest', self.due(REST)
        return True

    # ----- bees -----
    def flowers(self, p):
        w, reg = self.w, self.room.registry
        x, y, z = p
        n = 0
        for a in range(x - 8, x + 9):
            for b in range(z - 8, z + 9):
                if (a >> 4, b >> 4) not in w.chunks:
                    continue
                for h in range(y - 2, y + 6):
                    i = w.get_block(a, h, b)
                    if i and any(k in reg.blocks[i].name for k in FLOWERS):
                        n += 1
                        if n >= 24:
                            return n
        return n

    def smoked(self, p):
        x, y, z = p
        r = range(-SMOKE, SMOKE + 1)
        return any(self.w.block_name(x + a, y + h, z + b) == 'campfire' for a in r for b in r for h in (-1, 0, 1))

    def open(self, w, x, y, z):
        p, who = (x, y, z), self.person()
        if not who:
            return True
        say = lambda text: who.send({'t': 'toast', 'message': text})
        if w.block_name(x, y, z) == 'beehive':
            n = self.flowers(p)
            say('There are no flowers near it for the bees' if not n else f'Honey: {int(self.hives.get(p, 0) * 100)}%')
            return True
        self.hives[p] = 0
        w.set_block(x, y, z, self.room.registry.B['beehive'], w.get_meta(x, y, z))
        self.room.drops.put('honey', 3, (x + 0.5, y + 1, z + 0.5))
        if not self.smoked(p):
            who.send({'t': 'stung'})
            say('The bees sting. With a fire beside the hive they stay calm')
        return True

    def tick(self):
        w = self.w
        n = w.tick_count
        if n % 20 == 0:
            for p, t in list(self.trees.items()):
                if t['due'] <= n and (p[0] >> 4, p[2] >> 4) in w.chunks:
                    self.turn(p, t)
                    self.room.dirty = True
        if n % 200 == 0 and not self.room.wildlife.dark() and self.room.seasons.name != 'winter':
            for p in list(self.hives):
                if (p[0] >> 4, p[2] >> 4) not in w.chunks or self.hives[p] >= 1:
                    continue
                flowers = self.flowers(p)
                self.hives[p] = min(1, self.hives[p] + 10 / HONEY * min(2, flowers / 12))
                if self.hives[p] >= 1 and w.block_name(*p) == 'beehive':
                    w.set_block(*p, self.room.registry.B['beehive_full'], w.get_meta(*p))
                wild = self.room.wildlife
                # its bees, for whoever is near enough to see them
                if flowers and wild.on() and wild.closest(p[0], p[2])[0] < 24 and sum(c.kind == 'bee' for c in wild.all.values()) < 8:
                    wild.add('bee', p[0] + 0.5, p[1] + 0.6, p[2] + 0.5)
