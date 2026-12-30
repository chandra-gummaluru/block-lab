"""Where animals live: burrows, hollow logs, dens under boulders, beaver lodges, nests and wild bees' hives.

The land has them where they'd be (build), and in bad weather the animals go there (wildlife.py). To add one: a block in
add(), who lives in it in LIVES, and where it's found in build().
"""

import numpy as np

from .noise import hash3

SEA = 40
LIVES = {
    'burrow': {'rabbit', 'fox', 'arctic_fox', 'hedgehog', 'meerkat', 'lizard'},
    'hollow_log': {'raccoon', 'squirrel', 'hedgehog'},
    'den': {'fox', 'wolf', 'bear', 'boar'},
    'beaver_door': {'beaver'},
    'nest': {'bird', 'squirrel'},
    'wild_hive': {'bee'},
}
HOME_OF = {k: {h for h, who in LIVES.items() if k in who} for who in LIVES.values() for k in who}
WOODS = {'forest', 'birch_forest', 'taiga', 'snowy_taiga', 'jungle', 'swamp'}
OPEN = {'plains', 'savanna', 'tundra', 'desert', 'badlands', 'mountains'}
WET = {'river', 'forest', 'birch_forest', 'taiga', 'swamp', 'plains', 'beach'}

DARK = {'pattern': 'polished', 'color': '#120d0a'}
EARTH = 'tile:dirt'
BARK = {'pattern': 'bark', 'color': '#5d4630'}
TWIGS = {  # a heap of gnawed sticks and mud
    'pal': {'a': '#6b4f33', 'b': '#8a6a44', 'c': '#a88758', 'd': '#4a3624', 'e': '#d2b283'},
    'graded': True,
    'rows': [
        'abbbbbaddcccccae',
        'daaadbbbbadaaabb',
        'ccccadaaabbbadda',
        'aabbcccadaaabbbb',
        'ddaaabbcccaddaaa',
        'ebbbadaaabbccccd',
        'aaabbbbadaaaabbb',
        'cccaaaabbbbdaada',
        'dabbccccaaabbbba',
        'bbdaaabbcccdaaab',
        'aabbbdaaaabbccca',
        'cccaabbbdaaddabb',
        'addccccaabbbbada',
        'bbbbaddcccaaabbe',
        'aaabbbbbaddccccd',
        'dcccaaaabbbbaaaa',
    ],
}


def add(g):
    plain = lambda color: {'pattern': 'polished', 'color': color}
    model = lambda name, disp, tex, boxes, paint, **o: g.block(
        name, disp, tex, shape='model', model={'boxes': boxes, 'paint': paint}, **{'hardness': 0.6, **o}
    )
    model(
        'burrow',
        'Burrow',
        {'top': EARTH, 'side': EARTH, 'dark': DARK, 'turf': 'tile:moss'},
        [
            [0, 0, 0, 16, 1.5, 16],
            [1.5, 1.5, 3, 14.5, 6, 15.5],
            [3, 6, 5, 13, 8, 14.5],
            [4.5, 1, 2.6, 11.5, 5.4, 3],
            [2, 8, 6, 11, 8.7, 13],
        ],
        ['side', 'side', 'side', 'dark', 'turf'],
        facing=True,
        solid=False,
        tool='shovel',
        drops='dirt',
    )
    model(
        'hollow_log',
        'Hollow Log',
        {'top': BARK, 'side': BARK, 'dark': DARK, 'moss': 'tile:moss'},
        [
            [0, 0, 2, 16, 2.5, 14],
            [0, 2.5, 1, 16, 11, 3.5],
            [0, 2.5, 12.5, 16, 11, 15],
            [0, 11, 2.5, 16, 13.5, 13.5],
            [7, 2.5, 3.5, 9, 11, 12.5],
            [3, 13.5, 4, 12, 14.2, 11],
        ],
        ['side', 'side', 'side', 'side', 'dark', 'moss'],
        facing=True,
        solid=True,
        tool='axe',
        hardness=1.5,
        drops=[['stick', 2, 4, 1]],
    )
    model(
        'den',
        'Den',
        {
            'top': {'pattern': 'wool', 'color': '#9c8350'},
            'side': {'pattern': 'wool', 'color': '#9c8350'},
            'bone': plain('#e4dcc6'),
        },
        [[1, 0, 1, 15, 1.5, 15], [2.5, 1.5, 2.5, 13.5, 2.5, 13.5], [9, 2.5, 4, 14, 3.4, 5]],
        ['side', 'side', 'bone'],
        solid=False,
        drops=[['plant_fiber', 1, 2, 1]],
    )
    g.block(
        'beaver_sticks',
        'Beaver Sticks',
        {'top': TWIGS, 'side': TWIGS},
        hardness=1.2,
        tool='axe',
        drops=[['stick', 2, 4, 1]],
    )
    model(
        'beaver_door',
        'Beaver Lodge',
        {'top': TWIGS, 'side': TWIGS, 'dark': DARK},
        [[0, 0, 0.2, 16, 16, 16], [4, 0, 0, 12, 8, 0.2], [5.5, 8, 0, 10.5, 10, 0.2]],
        ['side', 'dark', 'dark'],
        facing=True,
        solid=True,
        tool='axe',
        hardness=1.2,
        drops=[['stick', 2, 4, 1]],
    )
    twig, straw = {'pattern': 'bark', 'color': '#77593a'}, {'pattern': 'wool', 'color': '#a88b52'}
    model(
        'nest',
        'Bird Nest',
        {'top': twig, 'side': twig, 'straw': straw, 'egg': plain('#bcd6dc')},
        [
            [3, 0, 3, 13, 2, 13],
            [1.5, 2, 1.5, 14.5, 5.5, 4],
            [1.5, 2, 12, 14.5, 5.5, 14.5],
            [1.5, 2, 4, 4, 5.5, 12],
            [12, 2, 4, 14.5, 5.5, 12],
            [4, 2, 4, 12, 3, 12],
            [5.5, 3, 6, 7.5, 5, 8],
            [8.5, 3, 7.5, 10.5, 5, 9.5],
        ],
        ['side'] * 5 + ['straw', 'egg', 'egg'],
        solid=False,
        drops=[['stick', 1, 2, 1]],
    )
    wax = {'pattern': 'wool', 'color': '#c8953c'}
    model(
        'wild_hive',
        'Wild Hive',
        {'top': wax, 'side': wax, 'dark': DARK, 'pale': {'pattern': 'wool', 'color': '#dcb060'}},
        [
            [5.5, 14, 5.5, 10.5, 16, 10.5],
            [3.5, 11, 3.5, 12.5, 14, 12.5],
            [2.5, 6, 2.5, 13.5, 11, 13.5],
            [4, 3, 4, 12, 6, 12],
            [6, 1, 6, 10, 3, 10],
            [6.5, 7, 2.2, 9.5, 9.5, 2.5],
        ],
        ['side', 'pale', 'side', 'pale', 'side', 'dark'],
        solid=False,
        drops=[['plant_fiber', 1, 2, 1]],
    )
    stone = {'pattern': 'rock', 'color': '#a59a88'}
    point = lambda up: (
        [
            [4.5, 0, 4.5, 11.5, 4, 11.5],
            [5.5, 4, 5.5, 10.5, 9, 10.5],
            [6.6, 9, 6.6, 9.4, 13, 9.4],
            [7.4, 13, 7.4, 8.6, 16, 8.6],
        ]
        if up
        else [[a, 16 - e, c, d, 16 - b, f] for a, b, c, d, e, f in point(True)]
    )
    for name, up in (('stalactite', False), ('stalagmite', True)):
        g.block(
            name,
            name.capitalize(),
            {'top': stone, 'side': stone},
            shape='model',
            model={'boxes': point(up)},
            hardness=1.2,
            tool='pickaxe',
            solid=False,
        )


FACE = ((0, -1), (1, 0), (0, 1), (-1, 0))


def lodge(get, put, f, bed, rough):
    """A beaver's: a dome of sticks in shallow water, its door toward the land (f), and a dam to each side of it, till it
    meets the bank. get and put take places from the middle of it at the water's top layer; bed is the lowest it goes;
    rough(i, q, j) is 0 to 1.
    """
    open_ = lambda i, q, j: get(i, q, j) in ('air', 'water', 'cattail', 'lily_pad')
    for i in range(-3, 4):
        for j in range(-3, 4):
            for q in range(bed, 4):
                if i * i + j * j + (max(0, q) * 1.35) ** 2 + (rough(i, q, j) - 0.5) * 1.6 < 6.6 and open_(i, q, j):
                    put(i, q, j, 'beaver_sticks')
    fx, fz = FACE[f]
    for side in (1, -1):
        for n in range(3, 11):
            back = round(((n - 2) / 5) ** 2 * 1.4)  # it bends with the water behind it
            i, j = fz * side * n + fx * back, fx * side * n + fz * back
            if not get(i, 0, j) or get(i, 0, j) != 'water':
                break
            low = 0
            while get(i, low - 1, j) == 'water' and low > -5:
                low -= 1
            for q in range(low, 1 if rough(i, 9, j) < 0.35 else 2):
                if open_(i, q, j):
                    put(i, q, j, 'beaver_sticks')
    for n in (3, 2, 1):  # the door is in the outermost of them, just above the water
        if get(fx * n, 1, fz * n) == 'beaver_sticks':
            put(fx * n, 1, fz * n, 'beaver_door', f)
            break


# ----- where they are in the land -----
def build(gen, data, meta, x0, z0, h, keys):
    """The homes of a chunk, each wholly inside it. data, meta: by x + z*16 + y*256."""
    B, S = gen.reg.B, gen.seed + 761
    if 'burrow' not in B:
        return
    r = lambda n: hash3(x0, n, z0, S)
    d, m = data.reshape(128, 16, 16), meta.reshape(128, 16, 16)
    top = h.reshape(16, 16)
    bio = np.asarray(keys).reshape(16, 16)
    soft = np.asarray(gen.reg.cross, dtype=bool)
    free = lambda v: v == 0 or soft[v]
    earth = {B[n] for n in ('grass', 'dirt', 'sand', 'red_sand', 'snow', 'snow_block', 'gravel') if n in B}
    bare = lambda x, z: gen.land and gen.land.woods and gen.land.treeless(x0 + x, z0 + z)

    def put(x, y, z, name, face=0):
        d[y, z, x], m[y, z, x] = B[name], face

    inside = lambda x, z: 0 <= x < 16 and 0 <= z < 16

    def level(x, z, dx=0, dz=0):
        """The height to stand something at, or None if it isn't open, natural and flat there."""
        y = int(top[z, x])
        ok = y > SEA and int(top[z + dz, x + dx]) == y
        ok = ok and all(
            d[y, b, a] in earth and free(d[y + 1, b, a]) and free(d[y + 2, b, a]) for a, b in ((x, z), (x + dx, z + dz))
        )
        return y + 1 if ok else None

    for n in range(2):  # on the ground
        x, z, what = 3 + int(r(10 * n + 1) * 10), 3 + int(r(10 * n + 2) * 10), r(10 * n + 3)
        k, face = str(bio[z, x]), int(r(10 * n + 4) * 4)
        if bare(x, z) or k not in WOODS | OPEN:
            continue
        if what < (0.3 if k in WOODS else 0.22):
            y = level(x, z)
            if y:
                put(x, y, z, 'burrow', face)
        elif k in WOODS and what < 0.48:
            dx, dz = ((1, 0), (0, 1))[face & 1]
            y = level(x, z, dx, dz)
            if y:
                put(x, y, z, 'hollow_log', face & 1)
                put(x + dx, y, z + dz, 'hollow_log', face & 1)
        elif k in WOODS | {'mountains'} and what < 0.56:
            y = level(x, z)
            if y and all(abs(int(top[z + j, x + i]) - y + 1) <= 1 for i in (-1, 0, 1) for j in (-1, 0, 1)):
                fx, fz = ((0, -1), (1, 0), (0, 1), (-1, 0))[face]
                rock = lambda i, j, q: ('cobblestone', 'andesite', 'stone')[
                    int(hash3(x0 + x + i, q, z0 + z + j, S + 1) * 3)
                ]
                for i in (-1, 0, 1):
                    for j in (-1, 0, 1):
                        for q in (-1, 0, 1, 2):
                            c = (x + i, y + q, z + j)
                            hollow = q == 0 and ((i, j) == (0, 0) or (i, j) == (fx, fz))
                            corner = abs(i) + abs(j) == 2 and q == 1 and hash3(x0 + x + i, 7, z0 + z + j, S) < 0.6
                            if hollow:
                                put(*c, 'air')
                            elif q == 2 and (abs(i) + abs(j) > 1 or (i, j) == (fx, fz)) or corner:
                                continue
                            elif q >= 0 or free(d[c[1], c[2], c[0]]):
                                put(*c, rock(i, j, q))
                put(x, y, z, 'den')
    # a beaver lodge: a dome of sticks in shallow water, close to the bank, its door toward the land
    if r(41) < 0.55:
        spots = [
            (x, z)
            for z in range(4, 12)
            for x in range(4, 12)
            if SEA - 2 <= top[z, x] < SEA and str(bio[z, x]) in WET and d[SEA, z, x] == B['water']
        ]
        for x, z in spots[int(r(42) * len(spots)) :][:1]:
            bank = [
                (i, f)
                for f, (fx, fz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0)))
                for i in (2, 3)
                if SEA <= top[z + fz * i, x + fx * i] <= SEA + 1
            ]
            if not bank or bare(x, z):
                continue
            f = min(bank)[1]
            get = lambda i, q, j: gen.reg.blocks[d[SEA + q, z + j, x + i]].name if inside(x + i, z + j) else ''
            lodge(
                get,
                lambda i, q, j, name, face=0: put(x + i, SEA + q, z + j, name, face),
                f,
                int(top[z, x]) + 1 - SEA,
                lambda i, q, j: hash3(x0 + x + i, q, z0 + z + j, S + 3),
            )
    # up in the trees: under the lowest leaves
    leaf = np.isin(d, [B['leaves'], B['spruce_leaves'], B['jungle_leaves']])
    under = leaf[1:] & (d[:-1] == 0)
    y, z, x = np.nonzero(under)
    high = y - top[z, x]
    ok = (high >= 3) & (high <= 13) & (x > 0) & (x < 15) & (z > 0) & (z < 15)
    y, z, x = y[ok], z[ok], x[ok]
    if len(y):
        k = str(bio[z[0], x[0]])
        for n, name, often in ((51, 'wild_hive', 0.22), (53, 'nest', 0.6), (55, 'nest', 0.3)):
            if r(n) < often and k in WOODS and not (name == 'wild_hive' and k in ('taiga', 'snowy_taiga')):
                i = int(r(n + 1) * len(y))
                # the hive hangs from the leaves, and a nest is among them
                put(int(x[i]), int(y[i]) + (name == 'nest'), int(z[i]), name, int(r(n + 5) * 4))
