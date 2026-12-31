"""What the things for two look like: small box models and 16x16 textures."""

from blocklab import kit


def plain(a, l, d, step=4):
    rows = [['a'] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            k = (x * 7 + y * 13 + x * y) % 17
            rows[y][x] = 'l' if k < 3 else 'd' if k > 13 else 'a'
    return {'pal': {'a': a, 'l': l, 'd': d}, 'rows': [''.join(r) for r in rows]}


def boards(a, l, d, bands=()):
    rows = [['a'] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            rows[y][x] = 'd' if y % 4 == 3 else 'l' if y % 4 == 0 else 'a'
            if x in bands:
                rows[y][x] = 'i' if x % 2 else 'k'
    return {'pal': {'a': a, 'l': l, 'd': d, 'i': '#8d97a5', 'k': '#69727f'}, 'rows': [''.join(r) for r in rows]}


OAK, DARK = boards('#a9814a', '#bb9359', '#8a6637'), boards('#5f4630', '#6d523a', '#4c3725')
BARK, RINGS = boards('#6b4a2c', '#7a5736', '#543920'), plain('#b8935c', '#caa66d', '#9a7743')
BLADE = plain(kit.STEEL_HI, '#d8dfe7', kit.STEEL)
STONE = plain('#7d7f86', '#94969d', '#66686f')

SAW_ICON = {
    'pal': {'s': '#b3bcc8', 'd': '#69727f', 'o': '#a9814a', 'k': '#5f4630'},
    'rows': [
        '................',
        '................',
        '.oo..........oo.',
        '.oo..........oo.',
        '.oo..........oo.',
        '.ossssssssssssо.'.replace('о', 'o'),
        '.osssssssssssso.',
        '.osssssssssssso.',
        '..s.s.s.s.s.s...',
        '................',
        '..k..........k..',
        '..kkkkkkkkkkkk..',
        '...k........k...',
        '..k..........k..',
        '.k............k.',
        '................',
    ],
}


def saw(pulled):
    """The trestle; with a log on it when pulled is 0 or 1, which end the saw is at."""
    parts = [
        {'box': [1, 0, 3, 3, 8, 5], 'tex': 'wood'},
        {'box': [1, 0, 11, 3, 8, 13], 'tex': 'wood'},
        {'box': [13, 0, 3, 15, 8, 5], 'tex': 'wood'},
        {'box': [13, 0, 11, 15, 8, 13], 'tex': 'wood'},
        {'box': [1, 4, 3, 15, 6, 5], 'tex': 'wood'},
        {'box': [1, 4, 11, 15, 6, 13], 'tex': 'wood'},
    ]
    if pulled is not None:
        x = 1 if pulled else 0
        parts += [
            {'box': [0, 7, 5, 16, 13, 11], 'tex': {'side': 'bark', 'x': 'rings', 'top': 'bark'}},
            {'box': [7, 10, x, 9, 15, x + 15], 'tex': 'blade'},
            {'box': [6, 11, x, 10, 16, x + 1], 'tex': 'wood'},
            {'box': [6, 11, x + 14, 10, 16, x + 15], 'tex': 'wood'},
        ]
    else:
        parts += [{'box': [7, 6, 1, 9, 10, 15], 'tex': 'blade'}]
    return dict(texture={'top': SAW_ICON, 'side': DARK, 'wood': DARK, 'bark': BARK, 'rings': RINGS, 'blade': BLADE}, parts=parts)


BOULDER = dict(
    texture={'top': STONE, 'side': STONE},
    parts=[
        {'box': [1, 0, 2, 15, 9, 14], 'tex': 'side'},
        {'box': [2, 0, 1, 14, 11, 15], 'tex': 'side'},
        {'box': [3, 9, 3, 13, 14, 13], 'tex': 'side'},
        {'box': [5, 13, 5, 11, 15, 10], 'tex': 'side'},
        {'box': [0, 1, 4, 16, 7, 11], 'tex': 'side'},
    ],
)
CRATE = {'top': boards('#8a6a42', '#9a784d', '#6e5232', (1, 2, 13, 14)), 'side': boards('#8a6a42', '#9a784d', '#6e5232', (1, 2, 13, 14)), 'bottom': DARK}


# ----- more jobs (jobs.py) -----
b = lambda *box, t='wood': {'box': list(box), 'tex': t}
BRICK = {
    'pal': {'a': '#8f4a3a', 'l': '#a35a48', 'm': '#b9a898'},
    'rows': [''.join('m' if y % 4 == 3 or (x + (8 if y // 4 % 2 else 0)) % 16 in (7, 15) and y % 4 != 3 else 'l' if (x * 5 + y * 3) % 11 < 3 else 'a' for x in range(16)) for y in range(16)],
}
IRON, LEATHER = plain('#4a505a', '#59606b', '#3b4048'), boards('#7a4b2e', '#8c5a39', '#5f3921')
COALS = [plain('#33302f', '#47423f', '#242221'), plain('#7a2f1c', '#b8461f', '#33302f'), plain('#e4702a', '#ffd166', '#b8461f')]


WINCH_ICON = {'pal': {'w': '#a9814a', 'd': '#5f4630', 'r': '#b59a6a', 'R': '#8a7148', 'i': '#4a505a'}, 'rows': [r.ljust(16, '.') for r in ('', '.wwwwwwwwwwwww', '.w...........w', '.w...........w', '.w.rRrRrRrRr.w', '.wdRrRrRrRrRdwii', '.wdrRrRrRrRrdw.i', '.wdRrRrRrRrRdw.i', '.w.rRrRrRrRr.wii', '.w.......r...w', '.w.......r...w', '.w.......r...w', '.w.......r...w', '.ww......r..ww', 'www.....rrr.www', '')]}
BELLOWS_ICON = {'pal': {'w': '#a9814a', 'd': '#8a6637', 'l': '#7a4b2e', 'L': '#5f3921', 'i': '#4a505a'}, 'rows': [r.ljust(16, '.') for r in ('', '..wwwwwwwwwwwww', '..ddddddddddddd', '...lllllllllll', '...LLLLLLLLLLL', '...lllllllllll', '...LLLLLLLLLLL', '...lllllllllll', '...LLLLLLLLLLL', 'iiwwwwwwwwwwwww', 'iiddddddddddddd', '...d.........d', '...d.........d', '...d.........d', '', '')]}
FORGE_ICON = {'pal': {'b': '#8f4a3a', 'm': '#b9a898', 'o': '#e4702a', 'y': '#ffd166', 'i': '#4a505a'}, 'rows': [r.ljust(16, '.') for r in ('', '.bbbbbbbbbbbbbb', '.bmbbbmbbbmbbbb', '.b..oyo..oyo..b', '.b.oyyyooyyyo.b', '.biiiiiiiiiiiib', '.bbbbbbbbbbbbbb', '.mmmmmmmmmmmmmm', '.bbbmbbbbmbbbbm', '.bbbmbbbbmbbbbm', '.mmmmmmmmmmmmmm', '.bmbbbbmbbbbmbb', '.bmbbbbmbbbbmbb', '.mmmmmmmmmmmmmm', '.bbbmbbbbmbbbbm', '')]}
KEY_ICON = {'pal': {'g': '#d4ae48', 'i': '#4a505a', 'k': '#3b4048', 'r': '#5a2f2a'}, 'rows': [r.ljust(16, '.') for r in ('', '...gggggggggg', '...gggggggggg', '.......gg', '.......gg', '....iiiiiiii', '....iiiiiiii', '....iirrrrii', '....iirrrrii', '....iiiiiiii', '....iiiiiiii', '....iiiiiiii', '....iiiiiiii', '..kkkkkkkkkkkk', '..kkkkkkkkkkkk', '')]}


def forge(k):
    return dict(
        texture={'top': FORGE_ICON, 'side': BRICK, 'brick': BRICK, 'coal': COALS[k], 'iron': IRON},
        parts=[
            b(0, 0, 0, 16, 9, 16, t='brick'),
            b(0, 9, 13, 16, 14, 16, t='brick'),
            b(0, 9, 5, 3, 12, 13, t='brick'),
            b(13, 9, 5, 16, 12, 13, t='brick'),
            b(3, 9, 5, 13, 11, 13, t='coal'),
            b(2, 9, 0, 14, 11, 4, t='iron'),
        ],
    )


def bellows(pressed):
    h = 7 if pressed else 12
    return dict(
        texture={'top': BELLOWS_ICON, 'side': OAK, 'wood': OAK, 'skin': LEATHER, 'iron': IRON},
        parts=[
            b(2, 0, 2, 4, 4, 4), b(12, 0, 2, 14, 4, 4), b(2, 0, 12, 4, 4, 14), b(12, 0, 12, 14, 4, 14),
            b(1, 4, 1, 15, 5, 15),
            b(2, 5, 2, 14, h, 14, t='skin'),
            b(1, h, 1, 15, h + 1, 15),
            b(7, h + 1, 9, 9, h + 2, 16),
            b(6, 5, 0, 10, 8, 2, t='iron'),
        ],
    )


HAMMER_ICON = {
    'pal': {'i': '#8d97a5', 'h': '#b9c2cd', 'k': '#5a626e', 'w': '#8a6637', 'l': '#a9814a'},
    'rows': ['', '....hhhhhh......', '...hiiiiiih.....', '...iiiiiiiii....', '...iiiiiiiii....', '...kkkkkkkkk....', '......wl........', '......wl........', '......wl........', '......wl........', '......wl........', '......wl........', '......wl........', '......wl........', '......ww........', ''],
}
NET_ICON = {
    'pal': {'w': '#8a6637', 'n': '#d8d2bd', 'r': '#a9814a'},
    'rows': ['', '........rrrrr...', '.......rnnnnnr..', '......rn.n.n.nr.', '......rnnnnnnnr.', '......rn.n.n.nr.', '......rnnnnnnnr.', '......rn.n.n.nr.', '.......rnnnnnr..', '......wwrrrrr...', '.....ww.........', '....ww..........', '...ww...........', '..ww............', '.ww.............', ''],
}
FISH_ICON = {
    'pal': {'a': '#6d8798', 'l': '#b9cbd4', 'd': '#4a6070', 'k': '#1c2126', 'r': '#c0564a'},
    'rows': ['', '', '.......dd.......', '......dddd......', 'd...aaaaaaaa....', 'dd.aaaaaaaaaaa..', 'dddaaaaaaaaraka.', '.ddaaaaaaaaraaaa', '.ddlllllllllaaaa', 'dddllllllllllll.', 'dd..lllllllll...', 'd.....dd.dd.....', '......d...d.....', '', '', ''],
}
ROPE_TEX = {'pal': {'a': '#b59a6a', 'd': '#8a7148'}, 'rows': [''.join('d' if (x + y) % 4 == 0 else 'a' for x in range(16)) for y in range(16)]}
WINCH = dict(
    texture={'top': WINCH_ICON, 'side': OAK, 'wood': OAK, 'dark': DARK, 'iron': IRON, 'rope': ROPE_TEX},
    parts=[
        b(1, 0, 0, 3, 16, 3), b(12, 0, 0, 14, 16, 3), b(1, 0, 11, 3, 3, 14), b(12, 0, 11, 14, 3, 14),
        b(1, 0, 3, 3, 2, 14, t='dark'), b(12, 0, 3, 14, 2, 14, t='dark'), b(3, 13, 0, 12, 15, 2),
        b(4, 6, 1, 11, 11, 6, t='rope'), b(3, 7, 2, 12, 10, 5, t='dark'),
        b(14, 8, 3, 15, 9, 4, t='iron'), b(15, 4, 3, 16, 9, 4, t='iron'), b(14, 3, 3, 16, 5, 4, t='dark'),
    ],
)
# over the hole in front of it, drawn by client.js
ARM = dict(
    texture={'top': OAK, 'side': OAK, 'wood': OAK, 'iron': IRON, 'rope': ROPE_TEX},
    parts=[b(2, 13, 6, 4, 15, 16), b(12, 13, 6, 14, 15, 16), b(2, 13, 6, 14, 15, 8), b(6, 12, 7, 10, 16, 9, t='iron'), b(7.5, 14, 9, 8.5, 15, 16, t='rope')],
)
ROPE = dict(texture={'top': ROPE_TEX, 'side': ROPE_TEX, 'rope': ROPE_TEX}, parts=[b(7.5, 0, 7.5, 8.5, 16, 8.5, t='rope')])
LOOP = dict(
    texture={'top': DARK, 'side': DARK, 'rope': ROPE_TEX, 'wood': DARK},
    parts=[b(7.5, 6, 7.5, 8.5, 16, 8.5, t='rope'), b(4, 0, 6, 12, 1, 10), b(4, 1, 7.5, 5, 6, 8.5, t='rope'), b(11, 1, 7.5, 12, 6, 8.5, t='rope'), b(4, 6, 7.5, 12, 7, 8.5, t='rope')],
)


def key_switch(on):
    lamp = kit.GREEN if on else '#5a2f2a'
    handle = [b(7, 14, 4, 9, 16, 12, t='brass')] if on else [b(4, 14, 7, 12, 16, 9, t='brass')]
    return dict(
        texture={'top': KEY_ICON, 'side': IRON, 'brass': plain('#d4ae48', '#e6c56a', '#a88530'), 'lamp': lamp, **kit.TERMINALS},
        parts=[b(4, 0, 4, 12, 2, 12, t='side'), b(5, 2, 5, 11, 12, 11, t='side'), b(7, 12, 7, 9, 14, 9, t='brass'), *handle, b(7, 8, 4, 9, 10, 5, t='lamp'), *kit.contacts({'left': 'out', 'right': 'out', 'back': 'out'}, reach=4)],
    )


def gate(is_open):
    if is_open:
        parts = [b(0, 0, 6, 1, 16, 10, t='iron'), b(15, 0, 6, 16, 16, 10, t='iron')]
    else:
        parts = [b(x, 0, 7, x + 2, 16, 9, t='bar') for x in (1, 5, 9, 13)] + [b(0, 3, 6, 16, 5, 10, t='iron'), b(0, 11, 6, 16, 13, 10, t='iron')]
    g = [['.'] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if y in (3, 4, 11, 12):
                g[y][x] = 'i'
            elif x % 4 in (1, 2):
                g[y][x] = 's'
    return dict(texture={'top': {'pal': {'i': '#4a505a', 's': kit.STEEL_HI}, 'rows': [''.join(r) for r in g]}, 'side': IRON, 'iron': IRON, 'bar': BLADE}, parts=parts)
