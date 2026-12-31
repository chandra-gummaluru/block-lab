"""What rails and what runs on them look like."""

from blocklab import kit


def grain(a, l, d):
    rows = [''.join('l' if (x * 7 + y * 13 + x * y) % 17 < 3 else 'd' if (x * 7 + y * 13 + x * y) % 17 > 13 else 'a' for x in range(16)) for y in range(16)]
    return {'pal': {'a': a, 'l': l, 'd': d}, 'rows': rows}


WOOD, STEEL, IRON = grain('#6b4a2c', '#7a5736', '#543920'), grain(kit.STEEL_HI, '#d0d7df', kit.STEEL), grain('#4a505a', '#59606b', '#3b4048')
AMBER, GREEN, RED = kit.AMBER, kit.GREEN, kit.RED
b = lambda *box, t='steel', **o: {'box': list(box), 'tex': t, **o}
TIES = [b(1, 0, z, 15, 1, z + 2, t='wood') for z in (1, 5, 9, 13)]
STRAIGHT = [*TIES, b(3, 1, 0, 5, 3, 16), b(11, 1, 0, 13, 3, 16)]


def picture(extra=()):
    g = [['.'] * 16 for _ in range(16)]
    for y in (1, 5, 9, 13):
        for x in range(1, 15):
            g[y][x] = g[y + 1][x] = 'w'
    for y in range(16):
        for x in (3, 4, 11, 12):
            g[y][x] = 's' if x % 2 else 'S'
    for x, y, c in extra:
        g[y][x] = c
    return {'pal': {'w': '#6b4a2c', 's': kit.STEEL_HI, 'S': kit.STEEL, 'y': AMBER, 'g': GREEN, 'r': RED, 'k': '#24262b'}, 'rows': [''.join(r) for r in g]}


TEX = {'top': picture(), 'side': STEEL, 'steel': STEEL, 'wood': WOOD, 'iron': IRON}
RAIL = dict(texture=TEX, parts=STRAIGHT)
# from the front (north) round to the right (east), in short straight pieces
CURVE = dict(
    texture=TEX,
    parts=[
        b(1, 0, 1, 15, 1, 3, t='wood'),
        b(1, 0, 5, 14, 1, 7, t='wood'),
        b(3, 0, 9, 13, 1, 11, t='wood'),
        b(9, 0, 1, 11, 1, 13, t='wood'),
        b(13, 0, 1, 15, 1, 15, t='wood'),
        b(3, 1, 0, 5, 3, 5), b(4, 1, 5, 6, 3, 8), b(5, 1, 8, 8, 3, 10), b(7, 1, 10, 11, 3, 12), b(11, 1, 11, 16, 3, 13),
        b(11, 1, 0, 13, 3, 3), b(12, 1, 3, 16, 3, 5),
    ],
)


def points(on, right=True):
    """A switch: straight on, or off to one side."""
    x0, x1 = (13, 16) if right else (0, 3)
    side = [b(x0, 1, 3, x1, 3, 5), b(x0, 1, 11, x1, 3, 13)]
    lever = [b(14 if not right else 1, 0, 7, 15 if not right else 2, 6, 9, t='iron'), b(13 if not right else 0, 6, 6, 16 if not right else 3, 9, 10, t='lamp')]
    blades = [b(5, 1, 4, 11, 2, 5), b(5, 1, 11, 11, 2, 12)] if on else [b(5, 1, 7, 6, 3, 16), b(10, 1, 7, 11, 3, 16)]
    return dict(
        texture={**TEX, 'top': picture([(x, y, 'y') for x in (7, 8) for y in range(2, 14)] + [(9, 3, 'y'), (10, 4, 'y'), (6, 3, 'y')]), 'lamp': AMBER if on else GREEN},
        parts=[*STRAIGHT, *side, *lever, *blades],
    )


def station(go):
    return dict(
        texture={**TEX, 'top': picture([(x, y, 'r') for x in (6, 7, 8, 9) for y in (6, 7, 8, 9)]), 'lamp': GREEN if go else RED},
        parts=[*STRAIGHT, b(5, 1, 6, 11, 2, 10, t='iron'), b(6, 2, 7, 10, 3, 9, t='lamp')],
    )


EYE_ICON = {
    'pal': {'i': '#4a505a', 'g': GREEN, 's': kit.STEEL_HI, 'k': '#24262b'},
    'rows': [r.ljust(16, '.') for r in ('', '...iiiiiiiiii', '...ikkkkkkkki', '...ikggggggki', '...ikggggggki', '...ikkkkkkkki', '...iiiiiiiiii', '.......ss', '.......ss', '.......ss', '.......ss', '.......ss', '.....iiiiii', '....iiiiiiii', '....iiiiiiii', '')],
}


def eye(on):
    return dict(
        texture={'top': EYE_ICON, 'side': IRON, 'steel': STEEL, 'lamp': GREEN if on else '#2c4a38', **kit.TERMINALS},
        parts=[b(4, 0, 4, 12, 1, 12, t='side'), b(7, 1, 7, 9, 9, 9), b(5, 9, 5, 11, 14, 11, t='side'), b(6, 10, 4, 10, 13, 5, t='lamp'), *kit.contacts({'back': 'out'}, reach=4)],
    )


WHEELS = [b(1, 0, 2, 3, 4, 6, t='iron'), b(13, 0, 2, 15, 4, 6, t='iron'), b(1, 0, 10, 3, 4, 14, t='iron'), b(13, 0, 10, 15, 4, 14, t='iron')]
CART = dict(
    texture={'top': IRON, 'side': IRON, 'iron': IRON, 'steel': STEEL, 'wood': WOOD},
    parts=[
        *WHEELS,
        b(2, 3, 1, 14, 5, 15, t='side'),
        b(1, 5, 0, 15, 12, 2, t='side'),
        b(1, 5, 14, 15, 12, 16, t='side'),
        b(1, 5, 2, 3, 12, 14, t='side'),
        b(13, 5, 2, 15, 12, 14, t='side'),
        b(1, 12, 0, 15, 13, 1), b(1, 12, 15, 15, 13, 16), b(0, 12, 0, 1, 13, 16), b(15, 12, 0, 16, 13, 16),
    ],
)
HANDCAR = dict(
    texture={'top': WOOD, 'side': WOOD, 'iron': IRON, 'steel': STEEL, 'wood': WOOD},
    parts=[*WHEELS, b(1, 4, 0, 15, 6, 16, t='wood'), b(7, 6, 6, 9, 13, 10, t='iron')],
)
LEVER = dict(texture={'top': STEEL, 'side': STEEL, 'wood': WOOD, 'steel': STEEL}, parts=[b(7, 7, 0, 9, 9, 16), b(3, 7, 0, 13, 9, 1, t='wood'), b(3, 7, 15, 13, 9, 16, t='wood')])
LOAD = dict(texture={'top': WOOD, 'side': WOOD, 'wood': WOOD}, parts=[b(3, 5, 2, 13, 11, 14, t='wood')])


def icon(rows, pal):
    return {'pal': pal, 'rows': rows}


CART_ICON = icon(
    ['', '', '', '.hhhhhhhhhhhhhh.', '.aaaaaaaaaaaaaa.', '..a.aaaaaaaa.a..'.replace('.a', 'aa'), '..aaaaaaaaaaaa..', '..aabaabaabaaa..', '..aaaaaaaaaaaa..', '...aaaaaaaaaa...', '...aaaaaaaaaa...', '....kk....kk....', '...kssk..kssk...', '...kssk..kssk...', '....kk....kk....', ''],
    {'h': kit.STEEL_HI, 'a': '#5a616c', 'b': '#454b55', 'k': '#24262b', 's': kit.STEEL},
)
HANDCAR_ICON = icon(
    ['', 'ww............ww', 'wwss........ssww', '..ssss....ssss..', '.....ssssss.....', '.......ii.......', '.......ii.......', '.......ii.......', '.......ii.......', '.wwwwwwwwwwwwww.', '.dddddddddddddd.', '....kk....kk....', '...kssk..kssk...', '...kssk..kssk...', '....kk....kk....', ''],
    {'w': '#a9814a', 'd': '#6b4a2c', 'i': '#5a616c', 'k': '#24262b', 's': kit.STEEL_HI},
)
