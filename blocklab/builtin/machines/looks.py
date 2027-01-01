"""What the machines look like: small box models and 16x16 textures."""

from blocklab import kit


class Grid:
    def __init__(self, fill='a'):
        self.g = [[fill] * 16 for _ in range(16)]

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(15, y1) + 1):
            for x in range(max(0, x0), min(15, x1) + 1):
                self.g[y][x] = c
        return self

    def frame(self, c):
        return self.rect(0, 0, 15, 0, c).rect(0, 15, 15, 15, c).rect(0, 0, 0, 15, c).rect(15, 0, 15, 15, c)

    def disc(self, r, c, r0=0):
        for y in range(16):
            for x in range(16):
                d = ((x - 7.5) ** 2 + (y - 7.5) ** 2) ** 0.5
                if r0 <= d < r:
                    self.g[y][x] = c
        return self

    def tex(self, **pal):
        return {'pal': pal, 'rows': [''.join(r) for r in self.g]}


def metal(a, l, d):
    g = Grid('a')
    for y in range(0, 16, 4):
        for x in range((y * 5) % 7, 16, 7):
            g.rect(x, y, x, y, 'l')
        for x in range((y * 3) % 5, 16, 9):
            g.rect(x, y + 2, x, y + 2, 'd')
    return g.tex(a=a, l=l, d=d)


def wood(a, l, d):
    g = Grid('a')
    for y in (3, 7, 11, 15):
        g.rect(0, y, 15, y, 'd')
    for y in (0, 4, 8, 12):
        g.rect(0, y, 15, y, 'l')
    return g.tex(a=a, l=l, d=d)


STEEL, IRON, BRASS = (kit.MATERIALS[k] for k in ('steel', 'slate', 'brass'))
OAK, DARK, LEATHER = (
    wood('#a9814a', '#bb9359', '#8a6637'),
    wood('#5f4630', '#6d523a', '#4c3725'),
    metal('#8a3b2e', '#a04a3a', '#6f2e24'),
)
RUBBER = metal('#2a2c31', '#383b41', '#1e2024')
HUB = Grid('s').disc(7.5, 'd').disc(5.5, 's').disc(2.6, 'b').tex(s=kit.STEEL, d=kit.STEEL_LO, b=kit.BRASS)
COIL = Grid('c')
for _x in range(0, 16, 2):
    COIL.rect(_x, 0, _x, 15, 'o')
COIL = COIL.tex(c=kit.COPPER, o='#7d4a2a')
PORTS = kit.TERMINALS
GAUGE = (
    Grid('k').disc(7, 'w').disc(6, 'g', 4.6).rect(7, 3, 8, 8, 'n').tex(k=kit.FACE, w=kit.INK, g=kit.GREEN, n=kit.RED)
)


def lamp(on):
    return Grid('k').disc(6.6, 'r').disc(5, 'y').tex(k=kit.SLATE, r=kit.STEEL, y=kit.AMBER if on else '#6b6245')


def bulb(on):
    return Grid('y').rect(6, 0, 7, 15, 'h').tex(y=kit.AMBER if on else '#6b6245', h='#ffe9b0' if on else '#857a58')


def arrows(on):
    g = Grid('p').frame('e')
    c = 'y' if on else 'k'
    for i in range(4):
        g.rect(7 - i, 3 + i, 8 + i, 3 + i, c)
        g.rect(7 - i, 12 - i, 8 + i, 12 - i, c)
    return g.tex(p=kit.FACE, e=kit.SLATE_HI, k=kit.STEEL, y=kit.AMBER)


PLATE_TOP = Grid('a').frame('e')
for _i in range(2, 14, 4):
    for _j in range(2, 14, 4):
        PLATE_TOP.rect(_i, _j, _i + 1, _j, 'l').rect(_i + 2, _j + 2, _i + 2, _j + 3, 'l')
PLATE_TOP = PLATE_TOP.tex(a=kit.STEEL, e=kit.STEEL_LO, l=kit.STEEL_HI)
PLATE_SIDE = Grid('a').rect(0, 0, 15, 1, 'y').rect(0, 7, 15, 9, 'y').tex(a=kit.SLATE, y=kit.AMBER)

# models face north (their front is -z)
AXLE = dict(
    texture={'top': HUB, 'side': STEEL, 'iron': IRON, 'hub': HUB, 'wood': DARK},
    parts=[
        {'box': [5, 5, 0, 11, 11, 16], 'tex': 'wood'},
        {'box': [3, 3, 5, 13, 13, 11], 'tex': {'side': 'iron', 'z': 'hub', 'top': 'iron'}, 'fit': True},
        {'box': [4, 0, 6, 12, 3, 10], 'tex': 'side'},
    ],
)


def motor(on):
    return dict(
        texture={'top': HUB, 'side': STEEL, 'iron': IRON, 'hub': HUB, 'coil': COIL, 'lamp': bulb(on), **PORTS},
        parts=[
            {'box': [6, 6, 0, 10, 10, 4], 'tex': 'side'},
            {'box': [2, 2, 4, 14, 14, 14], 'tex': {'side': 'coil', 'z': 'hub', 'top': 'coil'}, 'fit': True},
            {'box': [3, 0, 5, 13, 2, 13], 'tex': 'iron'},
            {'box': [6, 14, 8, 10, 15, 12], 'tex': 'lamp'},
            *kit.contacts({'back': 'in'}, reach=3),
        ],
    )


SPEED = dict(
    texture={'top': GAUGE, 'side': IRON, 'gauge': GAUGE, **PORTS},
    parts=[
        *kit.pin('out'),
        {'box': [2, 0, 2, 14, 1, 14], 'tex': 'side'},
        {'box': [3, 0, 3, 13, 2, 13], 'tex': 'side'},
        {'box': [4, 2, 6, 12, 12, 10], 'tex': {'side': 'side', 'z': 'gauge', 'top': 'side'}, 'fit': True},
    ],
)
LIFT = dict(
    texture={'top': PLATE_TOP, 'side': IRON, 'steel': STEEL, 'stripe': PLATE_SIDE, **PORTS},
    parts=[
        {'box': [0, 0, 0, 16, 4, 16], 'tex': {'side': 'stripe', 'top': 'top'}},
        {'box': [4, 4, 4, 12, 10, 12], 'tex': 'side'},
        {'box': [6, 10, 6, 10, 16, 10], 'tex': 'steel'},
        *kit.contacts({'back': 'in'}, reach=2),
    ],
)


def call(on):
    return dict(
        texture={'top': arrows(on), 'side': STEEL, 'face': arrows(on), 'iron': IRON, **PORTS},
        parts=[
            {'box': [2, 0, 2, 14, 1, 14], 'tex': 'iron'},
            *kit.pin('out'),
            {'box': [6, 0, 6, 10, 9, 10], 'tex': 'iron'},
            {'box': [3, 8, 5, 13, 16, 11], 'tex': {'side': 'side', 'z': 'face', 'top': 'side'}, 'fit': True},
        ],
    )


FLOOR = dict(
    texture={'top': lamp(False), 'side': STEEL, 'eye': lamp(True), 'iron': IRON, **PORTS},
    parts=[
        {'box': [2, 0, 2, 14, 1, 14], 'tex': 'iron'},
        *kit.pin('out'),
        {'box': [5, 0, 5, 11, 6, 11], 'tex': 'iron'},
        {'box': [4, 6, 4, 12, 12, 12], 'tex': {'side': 'eye', 'top': 'side'}, 'fit': True},
    ],
)
SEAT = dict(
    texture={'top': LEATHER, 'side': LEATHER, 'wood': DARK, 'iron': IRON, 'brass': BRASS},
    parts=[
        {'box': [2, 0, 4, 14, 5, 15], 'tex': 'wood'},
        {'box': [2, 5, 4, 14, 7, 15], 'tex': 'side'},
        {'box': [2, 7, 13, 14, 16, 15], 'tex': 'side'},
        {'box': [7, 0, 1, 9, 9, 3], 'tex': 'iron'},
        {'box': [4, 9, 1, 12, 11, 3], 'tex': 'brass'},
    ],
)
WHEEL = dict(
    texture={'top': HUB, 'side': RUBBER, 'hub': HUB},
    parts=[
        {'box': [5, 0, 3, 11, 16, 13], 'tex': {'side': 'side', 'x': 'hub', 'top': 'side'}},
        {'box': [5, 3, 0, 11, 13, 16], 'tex': {'side': 'side', 'x': 'hub', 'top': 'side'}},
    ],
)

# The pulley hangs from a beam, its wheel (drawn by client.js) between two cheeks; the crank stands on its own frame.
PULLEY_ICON = (
    Grid('.')
    .rect(2, 0, 13, 1, 'd')
    .rect(7, 2, 8, 4, 'd')
    .disc(5.6, 'o', 3.6)
    .disc(3.6, 'l')
    .disc(1.6, 'b')
    .rect(13, 8, 13, 15, 'r')
    .tex(o='#a9814a', l='#bb9359', d='#5f4630', b='#b8913a', r='#d6bf8c')
)
CRANK_ICON = (
    Grid('.')
    .rect(2, 7, 4, 14, 'd')
    .rect(11, 7, 13, 14, 'd')
    .rect(1, 14, 14, 15, 'd')
    .rect(4, 6, 11, 10, 'r')
    .rect(12, 3, 13, 8, 'i')
    .rect(13, 2, 15, 3, 'o')
    .tex(o='#a9814a', d='#5f4630', r='#d6bf8c', i='#8d949e')
)
GEN_ICON = Grid('k').disc(7, 'c').disc(4.6, 'k').disc(3.6, 's')
for _a, _b in (
    (9, 2),
    (8, 3),
    (8, 4),
    (7, 5),
    (7, 6),
    (6, 7),
    (7, 7),
    (8, 7),
    (9, 7),
    (8, 8),
    (8, 9),
    (7, 10),
    (7, 11),
    (6, 12),
):
    GEN_ICON.rect(_a, _b, _a, _b, 'y')
GEN_ICON = GEN_ICON.tex(k='#2a2c31', c='#b0683e', s='#4c525b', y='#ffd75a')


def generator(on):
    return dict(
        texture={'top': GEN_ICON, 'side': IRON, 'coil': COIL, 'steel': STEEL, 'lamp': bulb(on), 'hub': HUB},
        parts=[
            {'box': [1, 0, 2, 15, 2, 14], 'tex': 'side'},
            {'box': [3, 2, 3, 13, 13, 13], 'tex': {'side': 'coil', 'z': 'hub', 'top': 'coil'}, 'fit': True},
            {'box': [2, 2, 4, 14, 14, 5], 'tex': 'steel'},
            {'box': [2, 2, 11, 14, 14, 12], 'tex': 'steel'},
            {'box': [6, 13, 6, 10, 16, 10], 'tex': 'lamp'},
        ],
    )


def trough(wet):
    g = (
        Grid('.')
        .rect(0, 5, 15, 13, 'o')
        .rect(0, 5, 15, 5, 'l')
        .rect(0, 13, 15, 13, 'd')
        .rect(2, 6, 13, 8, 'w' if wet else 'd')
        .rect(5, 9, 5, 13, 'd')
        .rect(10, 9, 10, 13, 'd')
    )
    w = Grid('a')
    for y in range(16):
        for x in range(16):
            if (x + 2 * y) % 9 < 2:
                w.rect(x, y, x, y, 'l')
    return dict(
        texture={
            'top': OAK if wet else OAK,
            'side': OAK,
            'bottom': OAK,
            'icon': g.tex(o='#a9814a', l='#bb9359', d='#5f4630', w='#3b76c8'),
            **({'water': w.tex(a='#3b76c8', l='#6fa6e6')} if wet else {}),
        }
    )


PULLEY = dict(
    texture={'top': PULLEY_ICON, 'side': DARK, 'iron': IRON, **PORTS},
    parts=[
        *kit.contacts({'back': 'in'}, reach=5),
        {'box': [4, 14, 0, 12, 16, 12], 'tex': 'side'},
        {'box': [5, 5, 2, 6, 14, 6], 'tex': 'iron'},
        {'box': [10, 5, 2, 11, 14, 6], 'tex': 'iron'},
        {'box': [4, 7, 3, 12, 9, 5], 'tex': 'iron'},
    ],
)
CRANK = dict(
    texture={'top': CRANK_ICON, 'side': DARK, 'iron': IRON, **PORTS},
    parts=[
        *kit.contacts({'back': 'in'}, reach=3),
        {'box': [1, 0, 3, 3, 12, 13], 'tex': 'side'},
        {'box': [13, 0, 3, 15, 12, 13], 'tex': 'side'},
        {'box': [3, 0, 3, 13, 2, 5], 'tex': 'side'},
        {'box': [3, 0, 11, 13, 2, 13], 'tex': 'side'},
        {'box': [0, 8, 7, 16, 10, 9], 'tex': 'iron'},
    ],
)

# Wheels and gears: the block itself is only the little core; client.js draws the round part, turning, around it.
CORE = dict(texture={'top': OAK, 'side': OAK, 'hub': HUB}, parts=[{'box': [6, 6, 0, 10, 10, 16], 'tex': 'side'}])
CORE_UP = dict(texture={'top': OAK, 'side': OAK, 'hub': HUB}, parts=[{'box': [6, 0, 6, 10, 16, 10], 'tex': 'side'}])
STONE = metal('#9a978f', '#aeaba3', '#827f78')
MILLSTONE = dict(
    texture={'top': STONE, 'side': STONE, 'wood': OAK},
    parts=[{'box': [1, 0, 1, 15, 6, 15], 'tex': 'side'}, {'box': [0, 0, 0, 16, 2, 16], 'tex': 'wood'}],
)


def picture(kind):
    """The inventory picture (the top texture) of a wheel, a gear, sails..."""
    g = Grid('.')
    if kind == 'sails':
        for i in range(16):
            g.rect(i, i, i, i, 'd')
            g.rect(i, 15 - i, i, 15 - i, 'd')
        for i in range(1, 6):
            g.rect(i, i + 1, i, i + 2, 'w').rect(15 - i, 13 - i, 15 - i, 14 - i, 'w').rect(
                i + 1, 15 - i, i + 2, 15 - i, 'w'
            ).rect(13 - i, i, 14 - i, i, 'w')
    elif kind == 'shaft':
        g.rect(6, 0, 9, 15, 'o').rect(6, 0, 6, 15, 'l').rect(9, 0, 9, 15, 'd')
    else:
        g.disc(8, 'o', 5.6 if kind != 'cog' else 4.4)
        if kind == 'cog':
            for a, b in ((7, 0), (7, 14), (0, 7), (14, 7), (2, 2), (12, 2), (2, 12), (12, 12)):
                g.rect(a, b, a + 1, b + 1, 'd')
        else:
            for a, b in ((7, 0), (7, 13), (0, 7), (13, 7), (2, 2), (11, 2), (2, 11), (11, 11)):
                g.rect(a, b, a + 2, b + 2, 'd')
        g.rect(7, 2, 8, 13, 'd').rect(2, 7, 13, 8, 'd').disc(2.2, 'b')
    return g.tex(o='#a9814a', d='#5f4630', l='#bb9359', w='#f0ece0', b='#b8913a')


def wheelish(kind, up=False):
    base = CORE_UP if up else CORE
    return dict(
        texture={**base['texture'], 'top': picture(kind), 'end': OAK},
        parts=[{**p, 'tex': {'side': 'side', 'top': 'end'}} for p in base['parts']],
    )


# ----- belts, hoppers, sorters (belts.py) -----
def _belt():
    """The top of a belt, lying along x: a pattern that repeats every 8 pixels, so that it can run."""
    g = Grid('a')
    for x0 in (0, 8):
        for y in range(2, 14):
            x = x0 + 5 - abs(y - 7.5).__floor__() // 2
            g.rect(x, y, x + 1, y, 'l').rect(x - 1, y, x - 1, y, 'd')
    g.rect(0, 0, 15, 1, 'm').rect(0, 14, 15, 15, 'm').rect(0, 0, 15, 0, 'h').rect(0, 15, 15, 15, 'n')
    return g.tex(a='#33363d', l='#4d525c', d='#24262b', m=kit.STEEL, h=kit.STEEL_HI, n=kit.STEEL_LO)


def _roller_side():
    g = Grid('s').rect(0, 0, 15, 1, 'k').rect(0, 2, 15, 2, 'h').rect(0, 8, 15, 8, 'n').rect(0, 9, 15, 15, '.')
    for x in (1, 6, 11):
        g.rect(x, 3, x + 3, 6, 'k').rect(x + 1, 4, x + 2, 5, 'h')
    g.rect(0, 9, 15, 15, 'w')
    for y in (9, 12, 15):
        g.rect(0, y, 15, y, 'v')
    return g.tex(s=kit.STEEL, k='#24262b', h=kit.STEEL_HI, n=kit.STEEL_LO, w='#a9814a', v='#8a6637')


BELT = {'top': _belt(), 'side': _roller_side(), 'bottom': OAK}


def _sorter_top():
    g = Grid('a').frame('m')
    g.rect(7, 2, 8, 13, 'y')
    for i in range(3):
        g.rect(7 - i, 2 + i, 8 + i, 2 + i, 'y')
    g.rect(2, 7, 13, 8, 'y')
    for i in range(3):
        g.rect(2 + i, 7 - i, 2 + i, 8 + i, 'y').rect(13 - i, 7 - i, 13 - i, 8 + i, 'y')
    return g.tex(a='#33363d', m=kit.STEEL, y=kit.AMBER)


SORTER = {'top': _sorter_top(), 'side': _roller_side(), 'bottom': OAK}

HOPPER = dict(
    texture={'top': IRON, 'side': STEEL, 'iron': IRON, 'dark': metal('#24262b', '#2f3238', '#1b1d21')},
    parts=[
        {'box': [0, 10, 0, 16, 16, 2], 'tex': 'side'},
        {'box': [0, 10, 14, 16, 16, 16], 'tex': 'side'},
        {'box': [0, 10, 2, 2, 16, 14], 'tex': 'side'},
        {'box': [14, 10, 2, 16, 16, 14], 'tex': 'side'},
        {'box': [2, 10, 2, 14, 11, 14], 'tex': 'dark'},
        {'box': [2, 7, 2, 14, 10, 14], 'tex': 'iron'},
        {'box': [4, 5, 4, 12, 7, 12], 'tex': 'iron'},
        {'box': [0, 0, 0, 2, 10, 2], 'tex': 'iron'},
        {'box': [14, 0, 0, 16, 10, 2], 'tex': 'iron'},
        {'box': [0, 0, 14, 2, 10, 16], 'tex': 'iron'},
        {'box': [14, 0, 14, 16, 10, 16], 'tex': 'iron'},
    ],
)
HOPPER['texture']['top'] = (
    Grid('.').rect(1, 1, 14, 6, 'a').rect(1, 1, 14, 1, 'h').rect(3, 3, 12, 4, 'k').rect(3, 7, 12, 9, 'd').rect(5, 10, 10, 12, 'd').rect(6, 13, 9, 14, 'k')
    .rect(1, 7, 1, 14, 'd').rect(14, 7, 14, 14, 'd').tex(a=kit.STEEL, h=kit.STEEL_HI, d=kit.STEEL_LO, k='#24262b')
)
_eye = Grid('k').disc(6.6, 'm').disc(5, 'b').disc(2.4, 'w').tex(k=kit.SLATE, m=kit.STEEL, b='#2f6fb0', w='#dff0ff')
EYE = dict(
    texture={'top': _eye, 'side': STEEL, 'eye': _eye, 'iron': IRON, **PORTS},
    parts=[
        {'box': [3, 0, 3, 13, 1, 13], 'tex': 'iron'},
        *kit.contacts({'back': 'out'}, reach=3),
        {'box': [6, 1, 6, 10, 7, 10], 'tex': 'iron'},
        {'box': [4, 6, 3, 12, 14, 11], 'tex': {'side': 'side', 'z': 'eye', 'top': 'side'}, 'fit': True},
    ],
)


# ----- the piston (piston.py) -----
STONES = metal('#8a8c93', '#9ea0a7', '#74767d')
HEADWOOD = wood('#a9814a', '#bb9359', '#8a6637')
_front = Grid('w').frame('d').rect(3, 3, 12, 12, 'l').rect(7, 7, 8, 8, 'd').tex(w='#a9814a', l='#bb9359', d='#6f5230')


def _turned(box, up):
    """A box of one that points north, for one that points up."""
    x0, y0, z0, x1, y1, z1 = box
    return [x0, 16 - z1, y0, x1, 16 - z0, y1] if up else box


def piston(up, out):
    parts = [([0, 0, 4, 16, 16, 16], 'stone'), ([1, 1, 3, 15, 15, 4], 'iron')]
    if out:
        parts += [([6, 6, 0, 10, 10, 3], 'steel')]
    else:
        parts += [([0, 0, 0, 16, 16, 3], 'wood')]
    face = {'side': 'wood', 'z': 'face', 'top': 'wood'} if not up else {'side': 'wood', 'top': 'face'}
    return dict(
        texture={'top': _front, 'side': STONES, 'stone': STONES, 'iron': IRON, 'steel': STEEL, 'wood': HEADWOOD, 'face': _front},
        parts=[{'box': _turned(b, up), 'tex': face if t == 'wood' else t} for b, t in parts],
    )


def piston_head(up):
    face = {'side': 'wood', 'z': 'face', 'top': 'wood'} if not up else {'side': 'wood', 'top': 'face'}
    return dict(
        texture={'top': _front, 'side': HEADWOOD, 'steel': STEEL, 'wood': HEADWOOD, 'face': _front},
        parts=[{'box': _turned([0, 0, 0, 16, 16, 3], up), 'tex': face}, {'box': _turned([6, 6, 3, 10, 10, 16], up), 'tex': 'steel'}],
    )


# ----- rowing boats: one long hull, cut into blocks, since that's what a machine is made of -----
def _cut(boxes):
    """Boxes in sixteenths, as far out from the middle block as they like: {(x, z): parts} for each block they reach."""
    cells = {}
    for x0, y0, z0, x1, y1, z1, tex in boxes:
        for cx in range(x0 // 16, (x1 - 1) // 16 + 1):
            for cz in range(z0 // 16, (z1 - 1) // 16 + 1):
                box = [max(0, x0 - 16 * cx), y0, max(0, z0 - 16 * cz), min(16, x1 - 16 * cx), y1, min(16, z1 - 16 * cz)]
                cells.setdefault((cx, cz), []).append({'box': box, 'tex': tex})
    return cells


_HULL = [
    (-5, 3, -18, 21, 5, 35, 'side'), (-2, 3, -25, 18, 5, -18, 'side'),  # the floor
    (-7, 0, -16, -5, 12, 35, 'side'), (21, 0, -16, 23, 12, 35, 'side'),
    (-5, 0, -21, -2, 12, -16, 'side'), (18, 0, -21, 21, 12, -16, 'side'),
    (-2, 0, -25, 3, 13, -20, 'side'), (13, 0, -25, 18, 13, -20, 'side'),
    (3, 1, -28, 13, 14, -24, 'side'),
    (-5, 0, 35, 21, 12, 37, 'side'),
    # the rail round the top
    (-8, 12, -16, -5, 13, 37, 'wood'), (21, 12, -16, 24, 13, 37, 'wood'), (-5, 12, 35, 21, 13, 38, 'wood'),
    (2, 14, -29, 14, 15, -24, 'wood'),
    (-5, 7, -5, 21, 9, 2, 'wood'),  # the first bench
]
_BENCH = [(-5, 7, 16, 21, 9, 23, 'wood')]
_HOLD = [
    (-3, 5, 15, 19, 14, 32, 'chest'), (-3, 14, 15, 19, 15, 32, 'wood'),
    (-4, 9, 14, 20, 10, 33, 'iron'), (7, 10, 13, 9, 13, 14, 'brass'),
]
_OAR = [(0, 7, 7, 16, 9, 9, 'side'), (16, 7, 7, 25, 9, 9, 'side'), (25, 7, 5, 32, 8, 11, 'wood')]
BOAT_TEX = {'top': OAK, 'side': OAK, 'wood': DARK, 'chest': OAK, 'iron': IRON, 'brass': BRASS}


def boat_blocks():
    """(name, x, z, parts) of everything that boats are made of: the hull, a second bench or the hold, and an oar."""
    for n, boxes in (('hull', _HULL), ('bench', _BENCH), ('hold', _HOLD), ('oar', _OAR)):
        for i, ((x, z), parts) in enumerate(sorted(_cut(boxes).items())):
            yield f'boat_{n}_{i}', x, z, parts


def _boat_icon(hold):
    g = Grid('.').rect(1, 6, 14, 6, 'd').rect(1, 7, 14, 8, 'a').rect(2, 9, 13, 10, 'b').rect(3, 11, 12, 11, 'd')
    g.rect(0, 5, 1, 6, 'd').rect(14, 5, 15, 6, 'd')
    for k in range(7):  # an oar over the side
        g.rect(4 + k, 5 + k, 4 + k, 5 + k, 's')
    g.rect(10, 11, 12, 13, 's')
    if hold:
        g.rect(8, 2, 13, 5, 'c').rect(8, 3, 13, 3, 'd').rect(10, 3, 11, 4, 'y')
    return {
        'pal': {'a': '#b58d66', 'b': '#9a7450', 'c': '#c49a5e', 'd': '#5d4128', 's': '#d8b98a', 'y': '#ffd75a'},
        'rows': [''.join(r) for r in g.g],
    }


BOAT_ICON, CARGO_ICON = _boat_icon(False), _boat_icon(True)
