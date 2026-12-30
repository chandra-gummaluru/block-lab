"""Trees. Each grows from its own few random numbers: a trunk that leans a little and gets thinner toward the top, limbs
going round it, and leaves in clumps at their ends. The ground they stand on is y = 0.

    tree = grow('oak', random.Random(5))
    tree.wood      {(x, y, z): whether it's part of a limb, and has bark on every side}
    tree.leaves    {(x, y, z), ...}
    tree.vines     [(x, y, z, how long), ...]

worldgen.py puts them in the forests, and tools/build_hut.py round the hut.
"""

import math

REACH = 11  # how far from its foot any tree gets, sideways


class Tree:
    def __init__(self, r):
        self.r, self.wood, self.leaves, self.vines = r, {}, set(), []

    def log(self, x, y, z, limb=False):
        self.wood.setdefault((round(x), round(y), round(z)), limb)

    def limb(self, p, q):
        """Wood along a line."""
        d = [b - a for a, b in zip(p, q)]
        n = max(1, math.ceil(max(map(abs, d)) * 1.5))
        for i in range(n + 1):
            self.log(*(a + b * i / n for a, b in zip(p, d)), True)

    def clump(self, x, y, z, wide, high, rough=0.45):
        """Leaves in a ball, or a flat one, with a ragged edge."""
        r = self.r
        w, h = math.ceil(wide), math.ceil(high)
        cx, cy, cz = round(x), round(y), round(z)
        fx, fy, fz = x - cx, y - cy, z - cz
        for dy in range(-h, h + 1):
            for dz in range(-w, w + 1):
                for dx in range(-w, w + 1):
                    q = ((dx - fx) / wide) ** 2 + ((dy - fy) / high) ** 2 + ((dz - fz) / wide) ** 2
                    if q < 1 - rough or q < 1 + 0.12 - rough * r.random():
                        self.leaves.add((cx + dx, cy + dy, cz + dz))

    def trunk(self, high, lean=0.0, thick=0.0):
        """Up from the ground. thick: how far up, of the whole, the wood round the middle goes. Returns where the
        middle of it is at a height.
        """
        r = self.r
        a = r.random() * math.tau
        lx, lz = math.cos(a) * lean, math.sin(a) * lean
        at = lambda y: (lx * (max(0, y) / high) ** 1.6, lz * (max(0, y) / high) ** 1.6)
        for y in range(-1, high):
            x, z = at(y)
            self.log(x, y, z)
        if thick:
            # each side of it stops at a height of its own, so it narrows bit by bit, and roots spread at the foot
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for y in range(-2, round(high * thick * r.uniform(0.5, 1))):
                    x, z = at(y)
                    self.log(x + dx, y, z + dz)
                if r.random() < 0.75:
                    for y in range(-3, r.choice((1, 1, 2))):
                        self.log(2 * dx, y, 2 * dz)
            for dx, dz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                if r.random() < 0.6:
                    for y in range(-2, r.choice((1, 2, 3))):
                        self.log(dx, y, dz)
        return at

    def tidy(self):
        """No leaves where there's wood, and none off on their own."""
        self.leaves -= self.wood.keys()
        six = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
        todo, held = list(self.wood), set()
        while todo:
            x, y, z = todo.pop()
            for a, b, c in six:
                q = (x + a, y + b, z + c)
                if q in self.leaves and q not in held:
                    held.add(q)
                    todo.append(q)
        self.leaves = held
        return self


def spreading(r, high, spread, limbs, start, clump, lean=0.8, thick=0.0, rise=0.55, flat=0.72, top=1.0):
    """A broad-leaved tree. start: how far up the first limb is; clump: how wide the leaves are at the end of one."""
    t = Tree(r)
    at = t.trunk(high, lean, thick)
    turn = r.random() * math.tau
    for k in range(limbs):
        f = k / max(1, limbs - 1)
        y = high * (start + (0.93 - start) * f) + r.uniform(-0.6, 0.6)
        x, z = at(y)
        # the lower ones are the longest, but for the very lowest
        long = spread * (1 - 0.55 * f) * (0.8 if not k else 1) * r.uniform(0.8, 1.15)
        a = turn + k * 2.4 + r.uniform(-0.35, 0.35)
        q = (x + math.cos(a) * long, y + long * rise * r.uniform(0.7, 1.3), z + math.sin(a) * long)
        if long > 1.9:  # (short ones are twigs, in among the leaves)
            t.limb((x, y, z), q)
        w = clump * r.uniform(0.85, 1.15) * (1 - 0.2 * f)
        t.clump(q[0], q[1] + 0.4, q[2], w, w * flat)
        if long > 4:  # and some on the way
            m = r.uniform(0.5, 0.65)
            b = a + r.choice((-1, 1)) * 0.9
            p = [s + (e - s) * m for s, e in zip((x, y, z), q)]
            e = (p[0] + math.cos(b) * long * 0.4, p[1] + 1.2, p[2] + math.sin(b) * long * 0.4)
            t.limb(p, e)
            t.clump(e[0], e[1] + 0.4, e[2], w * 0.8, w * 0.8 * flat)
    x, z = at(high)
    t.clump(x, high + 0.3, z, clump * top, clump * top * 0.85)
    return t.tidy()


def fir(r, high, wide, start=2):
    """A cone of needles in tiers, each with its tips hanging a little."""
    t = Tree(r)
    t.trunk(high, 0.0, 0.25 if high > 15 else 0)
    phase = r.randrange(3)
    for y in range(start, high + 2):
        down = (high + 1 - y) / (high + 1 - start)  # 0 at the top, 1 at the lowest branches
        k = (high + 1 - y + phase) % 3  # where in its tier: 0 the top of one, 2 the wide bottom
        w = 0.35 + wide * down**0.85 * (0.62 + 0.19 * k)
        n = math.ceil(w)
        for dz in range(-n, n + 1):
            for dx in range(-n, n + 1):
                d = math.hypot(dx, dz)
                if d > w + 0.3 or d > w - 0.7 and r.random() < 0.3:
                    continue
                t.leaves.add((dx, y, dz))
                if k == 2 and d > w - 0.8 and d > 1.2 and y > start and r.random() < 0.45:
                    t.leaves.add((dx, y - 1, dz))
    t.leaves |= {(0, high, 0), (0, high + 1, 0)}
    return t.tidy()


def pine(r, high):
    """Tall and bare, with flat clouds of needles near the top."""
    t = Tree(r)
    at = t.trunk(high, r.uniform(0.3, 1.6), 0.2 if high > 15 else 0)
    n, turn = r.randint(4, 6), r.random() * math.tau
    for k in range(n):
        f = k / (n - 1)
        y = high * (0.52 + 0.4 * f)
        x, z = at(y)
        a, long = turn + k * 2.4, r.uniform(1.6, 3.2) * (1 - 0.45 * f)
        q = (x + math.cos(a) * long, y + 0.7, z + math.sin(a) * long)
        t.limb((x, y, z), q)
        t.clump(q[0], q[1] + 0.5, q[2], r.uniform(1.6, 2.3), 0.95)
    x, z = at(high)
    t.clump(x, high, z, 1.9, 1.5)
    return t.tidy()


def acacia(r, high):
    """A leaning trunk that forks, each fork under a wide flat crown."""
    t = Tree(r)
    fork = high * r.uniform(0.45, 0.6)
    a = r.random() * math.tau
    for y in range(-1, math.ceil(fork)):
        t.log(0, y, 0)
    for k in range(r.choice((2, 2, 3))):
        b = a + k * 2.4
        long = r.uniform(2, 3.6)
        q = (math.cos(b) * long, high - 1.3 * k, math.sin(b) * long)
        t.limb((0, fork - 1, 0), q)
        t.clump(q[0], q[1] + 0.6, q[2], r.uniform(2.4, 3.2), 0.95)
    return t.tidy()


def hang(t, share, longest):
    """Vines from the lowest leaves."""
    for x, y, z in sorted(t.leaves):
        if (x, y - 1, z) not in t.leaves and (x, y - 1, z) not in t.wood and t.r.random() < share:
            t.vines.append((x, y - 1, z, t.r.randint(1, longest)))
    return t


def cactus(r):
    t = Tree(r)
    for y in range(r.randint(1, 3)):
        t.log(0, y, 0)
    return t


def bush(r):
    t = Tree(r)
    t.log(0, 0, 0)
    t.clump(r.uniform(-0.3, 0.3), 0.45, r.uniform(-0.3, 0.3), r.uniform(1.3, 1.9), r.uniform(1, 1.35))
    t.leaves = {c for c in t.leaves if c[1] >= 0}
    return t.tidy()


KINDS = {
    'oak': lambda r: spreading(r, r.randint(6, 9), 2.8, r.randint(5, 7), 0.5, 2.3, flat=0.85, rise=0.7),
    'young oak': lambda r: spreading(r, r.randint(4, 5), 1.2, 3, 0.6, 1.75, lean=0.3, flat=0.9),
    'old oak': lambda r: spreading(
        r, r.randint(12, 17), 6.2, r.randint(7, 9), 0.38, 2.8, lean=1.2, thick=0.6, rise=0.55, flat=0.78, top=1.15
    ),
    'birch': lambda r: spreading(
        r, r.randint(8, 12), 1.9, r.randint(5, 7), 0.42, 1.55, lean=1.0, rise=0.9, flat=0.95, top=0.95
    ),
    'fir': lambda r: fir(r, r.randint(8, 13), r.uniform(2.3, 3.1), r.choice((1, 2, 2, 3))),
    'young fir': lambda r: fir(r, r.randint(4, 6), r.uniform(1.5, 1.9), 1),
    'old fir': lambda r: fir(r, r.randint(16, 22), r.uniform(3.6, 4.6), r.randint(3, 5)),
    'pine': lambda r: pine(r, r.randint(11, 17)),
    'jungle': lambda r: hang(
        spreading(r, r.randint(10, 15), 3.6, r.randint(4, 6), 0.62, 2.6, lean=1.2, rise=0.5, flat=0.6), 0.1, 6
    ),
    'jungle giant': lambda r: hang(
        spreading(r, r.randint(19, 26), 6.5, r.randint(7, 9), 0.6, 3.1, lean=1, thick=0.7, rise=0.4, flat=0.6), 0.1, 9
    ),
    'swamp': lambda r: hang(
        spreading(r, r.randint(5, 7), 3.4, r.randint(4, 5), 0.55, 2.4, lean=1.4, thick=0.3, rise=0.25, flat=0.55),
        0.2,
        4,
    ),
    'acacia': lambda r: acacia(r, r.randint(5, 7)),
    'bush': bush,
    'cactus': cactus,
}


def grow(kind, r):
    return KINDS[kind](r)
