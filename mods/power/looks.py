"""How the parts that need electricity look. They're drawn from blocklab/kit.py like every other part, with a brass power socket on their left and right.

A gate is one package across two blocks: an input at the back of each, and the output at the front of the left one. Its symbol is printed in the
middle, with a line from each socket to where it goes."""
from blocklab import kit
from blocklab.kit import AMBER, GREEN, Grid, INK, MATERIALS, PAL, metal, mix

VOLT = '#e8b84a'
BUBBLE = ['....ww....', '...wkkw...']
AND = ['...wwww...', '.wwffffww.', '.wffffffw.', 'wffffffffw', 'wffffffffw', 'wffffffffw', 'wffffffffw', 'wwwwwwwwww']
OR = ['....ww....', '...wffw...', '..wffffw..', '.wffffffw.', 'wffffffffw', 'wffffffffw', 'wffwwwwffw', 'www....www']
XOR = ['....ww....', '...wffw...', '..wffffw..', '.wffffffw.', 'wffwwwwffw', 'www....www', '...wwww...', 'www....www']
SHAPES = {'and': AND, 'or': OR, 'xor': XOR, 'nand': BUBBLE + AND, 'nor': BUBBLE + OR, 'xnor': BUBBLE + XOR,
          'dff': ['wwwwwwwwww', 'wfyyyffffw', 'wfyffyfffw', 'wfyffyfffw', 'wfyffyfwfw', 'wfyyyfwfww', 'wffffwfffw', 'wwwwwwwwww']}
SHAPES['dff'][4:7] = ['wfyffyffww', 'wfyyyffwfw', 'wfffffffww']      # its clock's mark


def socket():
    """Where power goes in and out: brass, with a dark slot."""
    t = Grid('a'); t.rect(0, 0, 15, 2, 'l'); t.rect(0, 13, 15, 15, 'd'); t.rect(4, 5, 11, 11, 'h'); t.rect(6, 5, 9, 11, 'y')
    return t.tex({'a': kit.BRASS, 'l': '#d9bd82', 'd': '#7d6231', 'h': '#14181e', 'y': VOLT})


POWER = {'power': socket(), 'brass': MATERIALS['brass']}


def sockets(*sides, reach=2, z=6, y=0):
    box = {'left': [0, y, z, reach, y + 3, z + 4], 'right': [16 - reach, y, z, 16, y + 3, z + 4]}
    return [{'box': box[s], 'tex': {'side': 'power', 'top': 'brass'}, 'fit': True} for s in sides]


def eye(x, z, y, on):
    """A tiny light that's on while the part has electricity."""
    return {'box': [x, y, z, x + 2, y + 1, z + 2], 'tex': 'eye', 'fit': True}


def eyes(on): return {'eye': kit.lens(GREEN, on)}


def gate(kind, half, on):
    """One of the two blocks of a gate or a flip-flop: half 0 the left one, 1 the right one."""
    g = [['k'] * 32 for _ in range(16)]
    def rect(x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): g[y][x] = c
    rows = SHAPES[kind]; top = 4 if len(rows) == 8 else 2
    rect(7, 2, 8, 2, 'o'); rect(8, 2 if top == 2 else 3, 14, 2 if top == 2 else 3, 'o'); rect(7, 2, 8, 3 if top == 4 else 2, 'o'); rect(15, 3, 16, 3, 'o' if top == 4 else 'k')      # the output's line
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != '.': g[top + y][11 + x] = c
    rect(7, 13, 13, 13, 'i'); rect(13, 12, 13, 13, 'i'); rect(18, 13, 24, 13, 'i'); rect(18, 12, 18, 13, 'i')      # and the inputs'
    face = {'pal': PAL, 'rows': [''.join(r[16 * half:16 * half + 16]) for r in g]}
    left = half == 0; a, b = (2, 16) if left else (0, 14)
    parts = [{'box': [a - 1 if left else 0, 0, 1, b if left else 15, 1, 15], 'tex': 'pcb'}, {'box': [a, 1, 2, b, 4, 14], 'tex': {'side': 'epoxy', 'top': 'face'}},
             *kit.contacts({'back': 'in', 'front': 'out'} if left else {'back': 'in'}), *sockets('left' if left else 'right')]
    if not left: parts.append(eye(11, 3, 4, on))
    return dict(texture={**MATERIALS, **POWER, **eyes(on), 'side': MATERIALS['pcb'], 'bottom': MATERIALS['pcb'], 'top': icon(kind), 'face': face}, parts=parts)


def icon(kind):
    """The picture in the inventory: the symbol, with two inputs at its back and its output in front."""
    t = Grid('S'); t.rect(1, 1, 14, 14, 'k'); rows = SHAPES[kind]; top = 4 if len(rows) == 8 else 2
    t.rect(7, 1, 8, top - 1, 'o')
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != '.': t.px(3 + x, top + y, c)
    for x in (5, 10): t.rect(x, 12, x, 14, 'i')
    return t.tex(PAL)


def inverter(on):
    face = kit.sprite(kit.SYMBOLS['not'])
    return kit.module(face, {'back': 'in', 'front': 'out'}, parts=[*sockets('left', 'right'), eye(11, 3, 4, on)], **POWER, **eyes(on))


def cable(on, junction=False):
    """Thick black cable with a yellow stripe, which is bright while there's electricity in it."""
    t = Grid('k'); stripe = 'y'
    def bar(horizontal):
        for a in range(16):
            for r, c in zip((6, 7, 8, 9), 'gyyd'): t.px(*((a, r) if horizontal else (r, a)), 'k' if c == 'y' and a % 8 in (3, 4) else c)
    bar(True)
    if junction: bar(False); t.rect(6, 6, 9, 9, 'g'); t.rect(7, 7, 8, 8, stripe)
    return t.tex({'k': '#1c1f24', 'g': '#353a42', 'd': '#101216', 'y': '#ffd75a' if on else '#7a6428'})


def house_light(on):
    """A glass globe in a brass holder. It hangs from a ceiling, or goes on a wall or a floor."""
    glass = kit.lens('#ffe2a0', on)
    parts = [{'box': [3, 0, 3, 13, 2, 13], 'tex': 'brass'}, {'box': [5, 2, 5, 11, 4, 11], 'tex': 'steel'}, {'box': [4, 4, 4, 12, 11, 12], 'tex': 'glass', 'fit': True},
             {'box': [5, 11, 5, 11, 12, 11], 'tex': 'glass', 'fit': True}, *kit.contacts({'back': 'in'}, reach=3), *sockets('left', 'right', reach=3)]
    tex = {**MATERIALS, **POWER, 'glass': glass, 'side': MATERIALS['brass'], 'bottom': MATERIALS['brass']}
    tex['top'] = kit.portrait(parts, tex); return dict(texture=tex, parts=parts)


IRON = metal('#4a4f57', '#5c626c', '#3a3e45')


def generator(on):
    """A coal generator: a firebox with a grate in its door, a chimney, and a drum of copper windings on top."""
    d = Grid('m'); d.frame('n'); d.rect(2, 3, 13, 12, 'k')
    fire = ['............', '............', '.....a......', '..a..aa..a..', '..aa.aaa.aa.', '.aabaabbaaba', '.abbbbbbbbba', '.bbbbbbbbbbb'] if on else ['............'] * 5 + ['...c...c....', '..ccc.ccccc.', '.ccccccccccc']
    for y, r in enumerate(fire):
        for x, c in enumerate(r):
            if c != '.': d.px(2 + x, 4 + y, c)
    for x in (4, 7, 10): d.rect(x, 3, x, 12, 'n')
    d.rect(13, 6, 14, 9, 'q')
    door = d.tex({'m': '#5c626c', 'n': '#2a2d33', 'k': '#14161a', 'a': '#ff8a2a', 'b': '#ffd65a', 'c': '#2f3238', 'q': kit.BRASS})
    w = Grid('c')
    for x in range(0, 16, 2): w.rect(x, 0, x, 15, 'd')
    wind = w.tex({'c': '#c47a45', 'd': '#8a5230'})
    parts = [{'box': [1, 0, 2, 15, 10, 15], 'tex': 'iron'}, {'box': [0, 0, 1, 16, 1, 16], 'tex': 'steel'}, {'box': [3, 2, 15, 13, 9, 16], 'tex': 'door', 'fit': True},
             {'box': [2, 10, 5, 10, 15, 12], 'tex': 'wind'}, {'box': [1, 10, 6, 2, 14, 11], 'tex': 'steel'}, {'box': [10, 10, 6, 11, 14, 11], 'tex': 'steel'}, {'box': [12, 10, 3, 15, 16, 6], 'tex': 'iron'}, {'box': [11, 14, 2, 16, 15, 7], 'tex': 'steel'},
             *sockets('left', 'right', reach=1)]
    tex = {**MATERIALS, **POWER, 'iron': IRON, 'door': door, 'wind': wind, 'side': IRON, 'bottom': IRON}
    tex['top'] = view(parts, tex); return dict(texture=tex, parts=parts)


def battery(level):
    """A battery with two posts, and a window with five cells that fill up."""
    d = Grid('m')
    for i in range(5): d.rect(4, 14 - 2 * i, 11, 14 - 2 * i, 'g' if i < level else 'k')
    cells = d.tex({'m': '#2a2f37', 'g': GREEN if level > 1 else AMBER, 'k': '#0c0f13'})
    parts = [{'box': [1, 1, 2, 15, 9, 15], 'tex': 'case'}, {'box': [0, 0, 1, 16, 1, 16], 'tex': 'steel'}, {'box': [1, 9, 2, 15, 12, 15], 'tex': 'lid'}, {'box': [3, 1, 15, 13, 11, 16], 'tex': {'side': 'lid', 'z': 'cells'}},
             {'box': [3, 12, 6, 6, 14, 9], 'tex': 'copper'}, {'box': [10, 12, 6, 13, 14, 9], 'tex': 'silver'}, *sockets('left', 'right', reach=1)]
    tex = {**MATERIALS, **POWER, 'case': metal('#3b5a7a', '#4a6d92', '#2c455e'), 'lid': metal('#2a2f37', '#363c46', '#1f242b'), 'cells': cells, 'side': MATERIALS['slate'], 'bottom': MATERIALS['slate']}
    tex['top'] = view(parts, tex); return dict(texture=tex, parts=parts)


def meter():
    """A box on the wall with a lit screen, where the numbers go."""
    parts = [{'box': [1, 2, 0, 15, 14, 2], 'tex': 'steel'}, {'box': [2, 4, 2, 14, 12, 3], 'tex': 'screen'}, {'box': [0, 6, 0, 1, 10, 2], 'tex': 'brass'}, {'box': [15, 6, 0, 16, 10, 2], 'tex': 'brass'}, {'box': [6, 0, 0, 10, 2, 2], 'tex': 'brass'}]
    tex = {**MATERIALS, **POWER, 'screen': metal('#141a20', '#18202a', '#10151a'), 'side': MATERIALS['steel'], 'bottom': MATERIALS['steel']}
    t = Grid('.'); t.rect(1, 2, 14, 13, 'm'); t.rect(2, 4, 13, 11, 'k')
    for x in (4, 7, 10): t.rect(x, 6, x + 1, 9, 'y')
    tex['top'] = t.tex({'m': kit.STEEL, 'k': '#141a20', 'y': AMBER}); return dict(texture=tex, parts=parts)


def view(parts, tex):
    """The inventory picture: what you see from its back, which is the side toward you when you put it down."""
    turned = [{**p, 'box': [16 - p['box'][3], p['box'][1], 16 - p['box'][5], 16 - p['box'][0], p['box'][4], 16 - p['box'][2]]} for p in parts]
    return kit.portrait(turned, tex)


def panel(on):
    """The fuse box: a steel box on the wall with two rows of switches, and a light that says there's power."""
    f = Grid('m'); f.rect(2, 2, 13, 13, 'k')
    for y in (4, 8):
        for x in (3, 5, 7, 9, 11): f.rect(x, y, x + 1, y + 2, 'w' if (x + y) % 4 else 'g'); f.px(x, y + 2 if on else y, 'r' if not on else 'c'); f.px(x + 1, y + 2 if on else y, 'r' if not on else 'c')
    face = f.tex({'m': kit.STEEL, 'k': '#232830', 'w': '#c3c9d1', 'g': '#aab2bc', 'r': '#ff5b4d', 'c': GREEN})
    parts = [{'box': [1, 2, 0, 15, 15, 3], 'tex': 'steel'}, {'box': [2, 3, 3, 14, 14, 4], 'tex': {'side': 'steel', 'z': 'face'}}, {'box': [0, 6, 0, 1, 10, 2], 'tex': 'brass'}, {'box': [15, 6, 0, 16, 10, 2], 'tex': 'brass'}, {'box': [6, 0, 0, 10, 2, 2], 'tex': 'brass'}]
    tex = {**MATERIALS, **POWER, 'face': face, 'side': MATERIALS['steel'], 'bottom': MATERIALS['steel']}
    tex['top'] = view(parts, tex); return dict(texture=tex, parts=parts)


def outlet(on):
    """A power outlet: a post on the floor with a brass socket on each side, and a light on top."""
    t = Grid('m'); t.frame('n'); t.rect(5, 5, 10, 10, 'n'); t.rect(6, 6, 9, 9, 'g')
    top = t.tex({'m': kit.STEEL, 'n': kit.STEEL_LO, 'g': GREEN if on else '#2a4a36'})
    side = [{'box': b, 'tex': {'side': 'power', 'top': 'brass'}, 'fit': True} for b in ([6, 0, 0, 10, 3, 4], [6, 0, 12, 10, 3, 16], [0, 0, 6, 4, 3, 10], [12, 0, 6, 16, 3, 10])]
    parts = [{'box': [3, 0, 3, 13, 1, 13], 'tex': 'slate'}, {'box': [4, 1, 4, 12, 7, 12], 'tex': {'side': 'steel', 'top': 'lid'}}, *side]
    tex = {**MATERIALS, **POWER, 'lid': top, 'side': MATERIALS['steel'], 'bottom': MATERIALS['steel']}
    tex['top'] = view(parts, tex); return dict(texture=tex, parts=parts)
