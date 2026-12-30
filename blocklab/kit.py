"""The electrical kit: how every circuit part, sensor, display and machine is drawn, so they all look like one family.

Circuit parts are drawn after the real ones, each on a square of green circuit board: gates and flip-flops are
black chips with metal legs and their symbol printed on top, a lamp is a round LED, a switch is a toggle, a clock
is a crystal in its metal can, a constant is a row of tiny switches, a dial is a knob. Wires screw into metal
terminals: silver takes a value in, copper puts one out, as the lab books teach. Machines are slate cabinets in a
steel frame, with a picture and a status light that's lit when they're getting a 1. Mods use the functions below
for a block's `texture` and `parts` (shape='model'):

    api.blocks.define('buzzer', shape='model', connects=True, **kit.module(kit.sprite(ROWS), 'all in'))
    api.blocks.define('oven', shape='model', solid=True, connects=True, **kit.cabinet(kit.FLAME, kit.AMBER, on=False))
"""

import math

SLATE, SLATE_HI, SLATE_LO = '#3b4452', '#4b5667', '#2a313c'
STEEL, STEEL_HI, STEEL_LO = '#8d97a5', '#b3bcc8', '#69727f'
FACE, INK, FILL = '#1b2028', '#eef2f6', '#30363f'
PCB, PCB_HI, PCB_LO, GOLD = '#1f7a4d', '#2f9a63', '#165a39', '#d8b24a'
IN, OUT, COPPER, BRASS = '#a9b3be', '#cc7440', '#b4703f', '#b08d4c'
GREEN, RED, AMBER, ICE = '#5fe08a', '#ff5b4d', '#ffc94a', '#7fd0ff'
SIDES = ('front', 'right', 'back', 'left')


def mix(a, b, f):
    a, b = [int(a[i : i + 2], 16) for i in (1, 3, 5)], [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(round(x + (y - x) * f) for x, y in zip(a, b))


PAL = {
    'k': FACE,
    's': SLATE,
    'S': SLATE_HI,
    'd': SLATE_LO,
    'm': STEEL,
    'M': STEEL_HI,
    'n': STEEL_LO,
    'w': INK,
    'f': FILL,
    'i': IN,
    'o': OUT,
    'c': COPPER,
    'q': BRASS,
    'g': GREEN,
    'r': RED,
    'y': AMBER,
    'b': '#4f9be8',
    'B': '#2b5c9e',
    'p': '#f08aa8',
    'u': '#8a6440',
    'U': '#6a4a2c',
    'e': '#55606f',
}

FONT = {  # 3x5 letters and digits
    'A': ['###', '#.#', '###', '#.#', '#.#'],
    'B': ['##.', '#.#', '##.', '#.#', '##.'],
    'C': ['###', '#..', '#..', '#..', '###'],
    'D': ['##.', '#.#', '#.#', '#.#', '##.'],
    'E': ['###', '#..', '##.', '#..', '###'],
    'F': ['###', '#..', '##.', '#..', '#..'],
    'G': ['###', '#..', '#.#', '#.#', '###'],
    'H': ['#.#', '#.#', '###', '#.#', '#.#'],
    'I': ['###', '.#.', '.#.', '.#.', '###'],
    'J': ['..#', '..#', '..#', '#.#', '###'],
    'K': ['#.#', '#.#', '##.', '#.#', '#.#'],
    'L': ['#..', '#..', '#..', '#..', '###'],
    'M': ['#.#', '###', '###', '#.#', '#.#'],
    'N': ['##.', '#.#', '#.#', '#.#', '#.#'],
    'O': ['###', '#.#', '#.#', '#.#', '###'],
    'P': ['###', '#.#', '###', '#..', '#..'],
    'Q': ['###', '#.#', '#.#', '###', '..#'],
    'R': ['##.', '#.#', '##.', '#.#', '#.#'],
    'S': ['###', '#..', '###', '..#', '###'],
    'T': ['###', '.#.', '.#.', '.#.', '.#.'],
    'U': ['#.#', '#.#', '#.#', '#.#', '###'],
    'V': ['#.#', '#.#', '#.#', '.#.', '.#.'],
    'W': ['#.#', '#.#', '###', '###', '#.#'],
    'X': ['#.#', '#.#', '.#.', '#.#', '#.#'],
    'Y': ['#.#', '#.#', '.#.', '.#.', '.#.'],
    'Z': ['###', '..#', '.#.', '#..', '###'],
    '0': ['###', '#.#', '#.#', '#.#', '###'],
    '1': ['.#.', '##.', '.#.', '.#.', '###'],
    '2': ['###', '..#', '###', '#..', '###'],
    '3': ['###', '..#', '.##', '..#', '###'],
    '4': ['#.#', '#.#', '###', '..#', '..#'],
    '5': ['###', '#..', '###', '..#', '###'],
    '6': ['###', '#..', '###', '#.#', '###'],
    '7': ['###', '..#', '..#', '..#', '..#'],
    '8': ['###', '#.#', '###', '#.#', '###'],
    '9': ['###', '#.#', '###', '..#', '###'],
    '?': ['###', '..#', '.##', '...', '.#.'],
    '+': ['...', '.#.', '###', '.#.', '...'],
    '/': ['..#', '..#', '.#.', '#..', '#..'],
    '-': ['...', '...', '###', '...', '...'],
    '~': ['...', '.#.', '#.#', '...', '...'],
}


class Grid:
    def __init__(self, fill='a'):
        self.g = [[fill] * 16 for _ in range(16)]

    def px(self, x, y, c):
        if 0 <= x < 16 and 0 <= y < 16:
            self.g[y][x] = c

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.px(x, y, c)

    def frame(self, c, inset=0):
        for i in range(inset, 16 - inset):
            self.px(i, inset, c)
            self.px(i, 15 - inset, c)
            self.px(inset, i, c)
            self.px(15 - inset, i, c)

    def text(self, s, y, c):
        w = len(s) * 4 - 1
        x = (16 - w) // 2
        for ch in s:
            for dy, row in enumerate(FONT.get(ch, FONT['?'])):
                for dx, b in enumerate(row):
                    if b == '#':
                        self.px(x + dx, y + dy, c)
            x += 4

    def arrow(self, c, y=1):  # a small arrow pointing up (to the front, on a facing block's top)
        self.px(7, y, c)
        self.px(8, y, c)
        self.rect(6, y + 1, 9, y + 1, c)
        self.rect(5, y + 2, 10, y + 2, c)

    def tex(self, pal, dead=None):
        """dead: the colours that are different while the machines have no electricity (a screen, a light), by letter."""
        return {'pal': pal, 'rows': [''.join(r) for r in self.g], **({'dead': dead} if dead else {})}


# ===================== materials =====================
def metal(base, light, dark):
    """Brushed metal, or painted metal: a few lighter and darker specks."""
    t = Grid('a')
    for y in range(0, 16, 3):
        for x in range((y * 5) % 7, 16, 7):
            t.px(x, y, 'l')
    for y in range(1, 16, 4):
        for x in range((y * 3) % 5, 16, 9):
            t.px(x, y, 'd')
    return t.tex({'a': base, 'l': light, 'd': dark})


def contact(kind):
    """The side of a screw terminal: silver for an input, copper for an output, and the hole the wire goes in."""
    c = IN if kind == 'in' else OUT
    t = Grid('a')
    t.rect(0, 0, 15, 2, 'l')
    t.rect(0, 13, 15, 15, 'd')
    t.rect(4, 6, 11, 12, 'h')
    t.rect(4, 11, 11, 12, 'm')
    return t.tex({'a': c, 'l': mix(c, '#ffffff', 0.35), 'd': mix(c, '#000000', 0.3), 'h': '#14181e', 'm': STEEL})


def screw(kind):
    """The top of a screw terminal."""
    c = IN if kind == 'in' else OUT
    t = Grid('a')
    t.rect(0, 0, 15, 1, 'l')
    t.rect(4, 3, 11, 12, 'm')
    t.rect(4, 3, 11, 4, 'M')
    t.rect(4, 7, 11, 8, 'k')
    return t.tex({'a': c, 'l': mix(c, '#ffffff', 0.35), 'm': STEEL, 'M': STEEL_HI, 'k': '#2a2f37'})


def board():
    """Green circuit board: traces, and a gold hole in each corner."""
    t = Grid('a')
    for x, y0, y1 in ((3, 2, 6), (12, 9, 13), (5, 11, 14), (10, 1, 4)):
        t.rect(x, y0, x, y1, 'l')
    for y, x0, x1 in ((6, 1, 3), (9, 12, 14), (11, 2, 5), (4, 10, 13)):
        t.rect(x0, y, x1, y, 'l')
    for x in (1, 14):
        for y in (1, 14):
            t.px(x, y, 'g')
    t.rect(0, 0, 15, 0, 'l')
    t.rect(0, 15, 15, 15, 'd')
    t.rect(0, 0, 0, 15, 'l')
    t.rect(15, 0, 15, 15, 'd')
    return t.tex({'a': PCB, 'l': PCB_HI, 'd': PCB_LO, 'g': GOLD})


MATERIALS = {
    'slate': metal(SLATE, SLATE_HI, SLATE_LO),
    'dark': metal(SLATE_LO, SLATE, '#1f252e'),
    'steel': metal(STEEL, STEEL_HI, STEEL_LO),
    'copper': metal(COPPER, '#cf8d5a', '#8a5230'),
    'brass': metal(BRASS, '#c9a868', '#8c6e38'),
    'in': contact('in'),
    'out': contact('out'),
    'in_top': screw('in'),
    'out_top': screw('out'),
    'pcb': board(),
    'epoxy': metal('#1d2126', '#272c33', '#171a1f'),
    'silver': metal('#c3c9d1', '#e4e8ed', '#9ea6b0'),
    'lead': metal('#5f6873', '#77818d', '#4a525c'),
    'gold': metal(GOLD, '#efd17c', '#a98630'),
}


def power_light(on=False, colour=GREEN):
    """A machine's little light: amber while it's ready, its own colour while it's at work, and dark without
    electricity.
    """
    return Grid('a').tex({'a': colour if on else AMBER}, {'a': '#33291c'})


TERMINALS = {k: MATERIALS[k] for k in ('in', 'out', 'in_top', 'out_top')}


def pin(kind, parts=()):
    """The one terminal of a device: at the front for an output, at the back for an input, so a value always runs the
    way you look when you place the parts. However many bits the value has, it's one pin and one wire. parts: the
    device, so that the terminal reaches it.
    """
    side = 'front' if kind == 'out' else 'back'
    low = [p['box'] for p in parts if p['box'][1] < 3 and p['box'][0] < 10 and p['box'][3] > 6]
    gap = (min(b[2] for b in low) if side == 'front' else 16 - max(b[5] for b in low)) if low else 2
    return contacts({side: kind}, reach=max(2, min(7, gap)))


# For a device with one pin: what blocks.define's connects= and the catalogue's 'ports' should be. A cable can also
# come up to the pin through the floor.
JOINS = {'out': ['front', 'down'], 'in': ['back', 'down']}
PORT = {'out': [(('front', 'down'), 'out', 'y')], 'in': [(('back', 'down'), 'in', 'a')]}


def contacts(ports, reach=2, far=16):
    """The contacts where wires join. ports: {side: 'in' or 'out'}, or 'all in' / 'all out'. reach: how far in from
    the block's edge they go.
    """
    if isinstance(ports, str):
        ports = {s: ports.split()[1] for s in SIDES}
    box = {
        'front': [6, 0, 0, 10, 3, reach],
        'back': [6, 0, 16 - reach, 10, 3, 16],
        'left': [0, 0, 6, reach, 3, 10],
        'right': [16 - reach, 0, 6, 16, 3, 10],
    }
    return [{'box': box[s], 'tex': {'side': k, 'top': f'{k}_top'}, 'fit': True} for s, k in (ports or {}).items()]


FOOT = {'box': [2, 0, 2, 14, 1, 14], 'tex': 'slate'}  # what an instrument stands on


# ===================== pictures =====================
BOARD = {'box': [1, 0, 1, 15, 1, 15], 'tex': 'pcb'}
LEGS = [{'box': [x, 1, z, x + 1, 3, z + 1], 'tex': 'lead'} for x in (1, 14) for z in (3, 5, 10, 12)]


def sprite(rows, pal=None, text=None):
    """A 12x12 picture (letters of PAL, or your own) on a part's dark face, with its housing around it. text: (word,
    row, colour letter).
    """
    t = Grid('S')
    t.rect(2, 2, 13, 13, 'k')
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != '.':
                t.px(2 + x, 2 + y, c)
    for word, y, c in text or ():
        t.text(word, 2 + y, c)
    return t.tex({**PAL, **(pal or {})})


def lens(colour, on):
    """Coloured glass, lit or not."""
    t = Grid('a')
    t.rect(0, 0, 15, 1, 'l')
    t.rect(0, 0, 1, 15, 'l')
    t.rect(0, 14, 15, 15, 'd')
    t.rect(14, 0, 15, 15, 'd')
    t.rect(4, 4, 11, 11, 'c')
    t.rect(3, 3, 6, 5, 'h')
    dim = lambda f: mix(colour, '#12161c', f)
    return t.tex(
        {
            'a': colour,
            'l': mix(colour, '#ffffff', 0.35),
            'd': mix(colour, '#000000', 0.18),
            'c': mix(colour, '#ffffff', 0.6),
            'h': '#ffffff',
        }
        if on
        else {'a': dim(0.5), 'l': dim(0.36), 'd': dim(0.62), 'c': dim(0.42), 'h': dim(0.15)}
    )


def portrait(parts, texture, view='front'):
    """The inventory picture of a model: what you see from its front (or from above), a little darker further back."""
    import string

    rows, pal, letters = [], {}, {}
    for r in range(16):
        row = ''
        for c in range(16):
            x, best = 15 - c if view == 'front' else c, None
            for p in parts:
                x0, y0, z0, x1, y1, z1 = p['box']
                if not x0 <= x < x1 or not (y0 <= 15 - r < y1 if view == 'front' else z0 <= r < z1):
                    continue
                depth = z0 if view == 'front' else 16 - y1
                if best is None or depth < best[0]:
                    best = depth, p
            if best is None:
                row += '.'
                continue
            (depth, p), tex = best, best[1]['tex']
            x0, y0, z0, x1, y1, z1 = p['box']
            if not isinstance(tex, str):
                tex = tex.get('z' if view == 'front' else 'top', tex.get('side'))
            t, i, j = texture[tex], c, r
            if p.get('fit'):  # all of its texture, over this face
                i = int((c - (16 - x1 if view == 'front' else x0) + 0.5) * 16 / (x1 - x0))
                j = int((r - (16 - y1) + 0.5) * 16 / (y1 - y0) if view == 'front' else (r - z0 + 0.5) * 16 / (z1 - z0))
            ch = t['rows'][j][i]
            if ch == '.':
                row += '.'
                continue
            col = mix(t['pal'][ch], '#000000', min(0.35, depth * 0.03))
            if col not in letters:
                letters[col] = (string.ascii_letters + string.digits + '!$%&()*+,-/:;<=>?@[]^_{|}~')[len(letters)]
                pal[letters[col]] = col
            row += letters[col]
        rows.append(row)
    return {'pal': pal, 'rows': rows}


# ===================== whole parts =====================
def base(ports, parts=(), top=None, **textures):
    """A square of circuit board with its terminals, and the parts standing on it. top: its picture in the inventory."""
    return dict(
        texture={
            **MATERIALS,
            'side': MATERIALS['pcb'],
            'bottom': MATERIALS['pcb'],
            'top': top or MATERIALS['pcb'],
            **textures,
        },
        parts=[BOARD, *contacts(ports), *parts],
    )


def module(top, ports, height=4, parts=(), **textures):
    """A chip on a board: a black package with metal legs and a symbol printed on it. top: a 16x16 face (see sprite).
    parts: anything else.
    """
    return base(
        ports,
        [{'box': [2, 1, 2, 14, height, 14], 'tex': {'side': 'epoxy', 'top': 'top'}}, *LEGS, *parts],
        top,
        **textures,
    )


def crystal(top, ports):
    """A crystal oscillator: a polished metal can."""
    return base(
        ports,
        [
            {'box': [2, 1, 3, 14, 2, 13], 'tex': 'silver'},
            {'box': [3, 2, 3, 13, 6, 13], 'tex': {'side': 'silver', 'top': 'top'}},
        ],
        top,
    )


def pins(top, ports, side):
    """A pin header: black plastic with gold pins, by the edge the wire's on, and an arrow printed on the board for
    the way the value goes.
    """
    z = 3 if side == 'front' else 10
    return base(
        ports,
        [
            {'box': [3, 1, 3, 13, 2, 13], 'tex': {'side': 'pcb', 'top': 'top'}},
            {'box': [3, 2, z, 13, 4, z + 3], 'tex': 'epoxy'},
            *[{'box': [x, 3, z + 1, x + 1, 5, z + 2], 'tex': 'gold'} for x in (4, 6, 9, 11)],
        ],
        top,
    )


def dip_switch(top, ports):
    """A row of tiny switches in a red block: a value that's set by hand and stays."""
    return base(
        ports,
        [
            {'box': [2, 1, 3, 14, 4, 13], 'tex': {'side': 'red', 'top': 'top'}},
            *[{'box': [x, 4, z, x + 1, 5, z + 2], 'tex': 'silver'} for x, z in ((4, 5), (6, 9), (9, 5), (11, 5))],
        ],
        top,
        red=metal('#b3352c', '#cf4d42', '#8a251e'),
    )


def knob(face, ports):
    """A rotary knob on a panel; face shows the marks round it and, on the knob, its pointer."""
    return base(
        ports,
        [
            {'box': [2, 1, 2, 14, 3, 14], 'tex': {'side': 'epoxy', 'top': 'top'}},
            {'box': [6, 3, 5, 10, 6, 11], 'tex': {'side': 'steel', 'top': 'top'}},
            {'box': [5, 3, 6, 11, 6, 10], 'tex': {'side': 'steel', 'top': 'top'}},
        ],
        face,
    )


def light(colour, on):
    """An LED: a round lens with a rim, on two legs, and the little resistor every LED needs."""
    icon = Grid('.')
    for y, r in enumerate(
        [
            '....aaaaaa......'[:16],
            '...aAHHAAAa.....',
            '..aAHHAAAADa....',
            '..aAHAAAAADa....',
            '..aAAAAAAADa....',
            '..aAAAAAAADa....',
            '..aAAAAAAADa....',
            '..aAAAAAADDa....',
            '.aaaaaaaaaaaa...',
            '.aAAAAAADDDDa...',
            '.aaaaaaaaaaaa...',
            '....m....m......',
            '....m....m......',
            '....m....m......',
            '....m....m......',
            '.........m......',
        ]
    ):
        for x, c in enumerate(r):
            if c != '.':
                icon.px(x + 1, y, c)
    f = 0 if on else 0.5
    face = icon.tex(
        {
            'a': mix(mix(colour, '#000000', 0.35), '#12161c', f),
            'A': mix(colour, '#12161c', f),
            'D': mix(mix(colour, '#000000', 0.18), '#12161c', f),
            'H': '#ffffff' if on else mix(colour, '#ffffff', 0.25),
            'm': STEEL_HI,
        }
    )
    r = Grid('b')
    for x, c in ((2, 'n'), (5, 'v'), (8, 'r'), (12, 'q')):
        r.rect(x, 0, x + 1, 15, c)
    res = r.tex({'b': '#d9c190', 'n': '#7a4a22', 'v': '#6a3fa0', 'r': '#c0392b', 'q': GOLD})
    glass = [
        {'box': [4, 3, 4, 12, 4, 12], 'tex': 'lens', 'fit': True},
        {'box': [6, 4, 5, 10, 10, 11], 'tex': 'lens', 'fit': True},
        {'box': [5, 4, 6, 11, 10, 10], 'tex': 'lens', 'fit': True},
        {'box': [6, 10, 6, 10, 11, 10], 'tex': 'lens', 'fit': True},
    ]
    return base(
        {'back': 'in'},
        [
            {'box': [6, 1, 7, 7, 3, 8], 'tex': 'silver'},
            {'box': [9, 1, 7, 10, 3, 8], 'tex': 'silver'},
            {'box': [3, 1, 13, 5, 2, 14], 'tex': 'silver'},
            {'box': [2, 1, 2, 5, 3, 4], 'tex': 'resistor', 'fit': True},
            *glass,
        ],
        face,
        lens=lens(colour, on),
        resistor=res,
    )


def beacon(on):
    """The plane's beacon: a big red lamp in a steel cage."""
    posts = [{'box': [x, 2, z, x + 2, 14, z + 2], 'tex': 'steel'} for x in (1, 13) for z in (1, 13)]  # its cage
    t = Grid('S')
    t.rect(2, 2, 13, 13, 'k')
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5)
            if d < 5.6:
                t.px(x, y, 'm')
            if d < 4.6:
                t.px(x, y, 'r')
    t.rect(7, 2, 8, 13, 'm')
    t.rect(2, 7, 13, 8, 'm')
    t.rect(5, 5, 6, 5, 'w')
    return dict(
        texture={
            **MATERIALS,
            'side': MATERIALS['slate'],
            'bottom': MATERIALS['steel'],
            'top': t.tex(PAL),
            'lens': lens(RED, on),
            'led': power_light(on),
        },
        parts=[
            {'box': [1, 0, 1, 15, 2, 15], 'tex': 'steel'},
            {'box': [2, 2, 2, 14, 4, 14], 'tex': 'slate'},
            {'box': [3, 4, 3, 13, 13, 13], 'tex': 'lens', 'fit': True},
            *posts,
            {'box': [1, 14, 1, 15, 16, 15], 'tex': 'steel'},
            {'box': [2, 13, 2, 14, 14, 14], 'tex': 'slate'},
            {'box': [11, 2, 1, 13, 4, 2], 'tex': 'led'},
            *contacts({'back': 'in'}, reach=1),
        ],
    )


def ribbon():
    """The bus: a flat ribbon of thin wires."""
    t = Grid('B')
    t.rect(0, 6, 15, 6, 'e')
    t.rect(0, 7, 15, 7, 'M')
    t.rect(0, 8, 15, 8, 'e')
    t.rect(0, 9, 15, 9, 'M')
    j = Grid('B')
    j.rect(0, 6, 15, 9, 'e')
    j.rect(6, 0, 9, 15, 'e')
    j.rect(7, 7, 8, 8, 'M')
    pal = {'B': '#2f7f86', 'e': '#2f7f86', 'M': '#7fd0cf'}
    return {'top': t.tex(pal), 'side': t.tex(pal), 'bottom': j.tex(pal)}


def switch(on):
    """A toggle switch: its lever leans to the front, by the I, when it's on, and to the back, by the O, when it's
    off. A small light shows it too.
    """
    icon = Grid('.')
    icon.rect(2, 9, 13, 14, 'k')
    icon.rect(2, 9, 13, 9, 'M')
    icon.rect(6, 7, 9, 8, 'm')
    for i in range(6):
        icon.rect(*((8 + i // 2, 6 - i, 9 + i // 2, 6 - i) if on else (6 - i // 2, 6 - i, 7 - i // 2, 6 - i)), 'M')
    icon.rect(11, 11, 12, 12, 'g' if on else 'r')
    # I and O
    t = Grid('m')
    t.rect(7, 3, 8, 3, 'k')
    t.rect(7, 4, 8, 4, 'k')
    t.rect(7, 11, 8, 11, 'k')
    t.rect(6, 12, 6, 12, 'k')
    t.rect(9, 12, 9, 12, 'k')
    t.rect(7, 13, 8, 13, 'k')
    lean = (lambda z0, z1: (z0, z1)) if on else (lambda z0, z1: (16 - z1, 16 - z0))
    lever = [
        {'box': [7, y0, lean(z0, z1)[0], 9, y1, lean(z0, z1)[1]], 'tex': 'silver'}
        for y0, y1, z0, z1 in ((8, 9, 6, 9), (9, 11, 5, 8), (11, 13, 4, 6))
    ]
    ball = {'box': [6, 12, lean(2, 5)[0], 10, 15, lean(2, 5)[1]], 'tex': 'silver'}
    return base(
        {'front': 'out'},
        [
            {'box': [4, 1, 3, 12, 5, 13], 'tex': 'body'},
            {'box': [4, 5, 3, 12, 6, 13], 'tex': {'side': 'silver', 'top': 'plate'}},
            {'box': [6, 6, 6, 10, 8, 10], 'tex': 'steel'},
            *lever,
            ball,
            {'box': [12, 1, 12, 14, 3, 14], 'tex': 'lens', 'fit': True},
        ],
        icon.tex(PAL),
        plate=t.tex({'m': '#c3c9d1', 'k': '#2a2f37'}),
        body=metal('#2b4f8a', '#3a64a8', '#20406f'),
        lens=lens(GREEN if on else RED, on),
    )


def dial(colour, pos, n):
    """A dial with n positions: the ones up to where it's set are lit, and a pointer shows which it is."""
    t = Grid('S')
    t.rect(2, 2, 13, 13, 'k')
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5)
            if d < 4.3:
                t.px(x, y, 'e')
            if d < 3.5:
                t.px(x, y, 's')
    at = lambda k, r: (
        int(8 + r * math.cos(math.radians(225 - 270 * k / max(1, n - 1)))),
        int(8 - r * math.sin(math.radians(225 - 270 * k / max(1, n - 1)))),
    )
    for k in sorted(range(n), key=lambda k: k <= pos):
        t.px(*at(k, 5.6), 'L' if k <= pos else 'x')
    for r in (1.2, 2.2, 3.2, 4.0):
        t.px(*at(pos, r), 'w')
    t.rect(7, 7, 8, 8, 'L')
    return knob(t.tex({**PAL, 'L': colour, 'x': mix(colour, '#12161c', 0.7)}), {'front': 'out'})


def chip():
    """One block of a chip: they join side by side into one long black package, with metal legs down both long sides."""
    t = Grid('k')
    for x in (1, 5, 9, 13):
        t.rect(x, 0, x + 1, 2, 'M')
        t.rect(x, 13, x + 1, 15, 'M')
    t.rect(0, 3, 15, 12, 'd')
    t.rect(0, 3, 15, 3, 's')
    t.rect(0, 12, 15, 12, 'k')
    # its printed markings
    for x0, x1, y in ((2, 4, 6), (6, 9, 6), (11, 13, 6), (2, 6, 9), (8, 10, 9), (12, 13, 9)):
        t.rect(x0, y, x1, y, 'e')
    legs = [
        p
        for x in (1, 12)
        for p in (
            {'box': [x, 0, 1, x + 2, 3, 2], 'tex': 'lead'},
            {'box': [x, 2, 2, x + 2, 3, 3], 'tex': 'lead'},
            {'box': [x, 0, 14, x + 2, 3, 15], 'tex': 'lead'},
            {'box': [x, 2, 13, x + 2, 3, 14], 'tex': 'lead'},
        )
    ]
    return dict(
        texture={
            **MATERIALS,
            'side': MATERIALS['epoxy'],
            'bottom': MATERIALS['epoxy'],
            'top': t.tex({**PAL, 'd': '#1d2126', 's': '#343a43', 'e': '#8b939e'}),
        },
        parts=[
            {'box': [0, 1, 3, 16, 5, 13], 'tex': {'side': 'epoxy', 'top': 'top'}},
            *legs,
            *contacts({'front': 'out', 'back': 'in'}, reach=3),
        ],
    )


def bits(kind, bit, n):
    """One block of a splitter ('split') or a combiner ('merge'): a row of them makes one long chip, one leg for each
    single bit. Bars etched on top say which end is which: they climb from the lowest bit to the highest, and the
    notch is at the low end, where a chip's first pin is. The first block has the connector for the whole value, a
    row of leads side by side. n: how many bits.
    """
    split = kind == 'split'
    one, bus = ('front', 'back') if split else ('back', 'front')
    t = Grid('d')
    t.rect(0, 2, 15, 2, 's')
    t.rect(0, 13, 15, 13, 'k')
    first, k = bit == n - 1, 1 + round(9 * bit / (n - 1))
    t.rect(7, 13 - k, 9, 12, 'w')
    if bit == 0:
        t.rect(14, 6, 14, 9, 'k')
        t.rect(15, 5, 15, 10, 'k')
        t.px(13, 7, 'k')
        t.px(13, 8, 'k')
    pin1, pinn = ('out', 'in') if split else ('in', 'out')

    def leg(side, x0, x1, tex):  # bent like a chip's: a foot on the board, and up to the package
        z = (lambda a, b: (a, b)) if side == 'front' else (lambda a, b: (16 - b, 16 - a))
        return [
            {'box': [x0, 0, z(0, 1)[0], x1, 3, z(0, 1)[1]], 'tex': {'side': tex, 'top': f'{tex}_top'}, 'fit': True},
            {'box': [x0, 2, z(1, 3)[0], x1, 3, z(1, 3)[1]], 'tex': f'{tex}_lead'},
        ]

    parts = [{'box': [0, 1, 3, 16, 5, 13], 'tex': {'side': 'epoxy', 'top': 'face'}}, *leg(one, 6, 10, pin1)]
    if first:
        parts += [p for x in (2, 5, 8, 11) for p in leg(bus, x, x + 3 if x == 11 else x + 2, pinn)]
    return dict(
        texture={
            **MATERIALS,
            'in_lead': MATERIALS['silver'],
            'out_lead': MATERIALS['copper'],
            'side': MATERIALS['epoxy'],
            'bottom': MATERIALS['epoxy'],
            'top': sprite(SYMBOLS[kind]),
            'face': t.tex(
                {'d': '#1d2126', 's': '#343a43', 'k': '#0b0d10', 'w': mix('#7d8792', '#f4f7f9', (k - 1) / 9)}
            ),
        },
        parts=parts,
    )


def tester(state):
    """The chip tester: an instrument with a socket on top for the chip, and its answer on its screen."""
    m = cabinet(SCOPE[state], {'idle': AMBER, 'pass': GREEN, 'fail': RED}[state], on=True, ports=None)
    m['texture']['face']['dead'] = {k: '#20262f' for k in 'AEL'}
    t = Grid('m')
    t.frame('M')
    t.rect(2, 2, 13, 13, 'p')
    for y in (4, 11):
        t.rect(3, y - 1, 12, y + 1, 'k')
        for x in range(3, 13, 2):
            t.px(x, y, 'q')
    m['texture']['top'] = t.tex({**PAL, 'p': PCB, 'q': GOLD})
    return m


def aerial(kind):
    """A wireless transmitter ('out') or receiver ('in'): a small white box on a board, with a mast that sends or a
    dish of rods that listens.
    """
    colour = '#e0744a' if kind == 'out' else '#4c9ad6'
    f = Grid('w')
    f.rect(3, 6, 12, 11, 'k')
    f.px(4, 7, 'g')
    for i, h in enumerate((1, 2, 3, 2, 1, 2, 3)):
        f.rect(5 + i, 11 - h, 5 + i, 10, 'c')
    top = (
        [{'box': [7, 7, 8, 9, 14, 9], 'tex': 'silver'}, {'box': [6, 13, 7, 10, 16, 10], 'tex': 'wave'}]
        if kind == 'out'
        else [
            {'box': [7, 7, 8, 9, 15, 9], 'tex': 'silver'},
            {'box': [3, 10, 8, 13, 11, 9], 'tex': 'wave'},
            {'box': [4, 13, 8, 12, 14, 9], 'tex': 'wave'},
        ]
    )
    parts = [{'box': [2, 1, 5, 14, 7, 12], 'tex': {'side': 'case', 'z': 'face'}}, *top]
    tex = {
        **MATERIALS,
        'case': metal('#d9dde1', '#eceff1', '#c3c8ce'),
        'face': f.tex({'w': '#d9dde1', 'k': '#12281f', 'g': GREEN, 'c': colour}),
        'wave': Grid('a').tex({'a': colour}),
    }
    return base(
        {'back': 'in'} if kind == 'out' else {'front': 'out'},
        parts,
        portrait(parts, tex),
        **{k: tex[k] for k in ('case', 'face', 'wave')},
    )


def photocell():
    """A light sensor: a round cell with a dark track winding across it."""
    t = Grid('.')
    for y in range(16):
        for x in range(16):
            if math.hypot(x - 7.5, y - 7.5) < 6.4:
                t.px(x, y, 'c')
    for i, y in enumerate((4, 6, 8, 10)):
        t.rect(4, y, 11, y, 'k')
        t.rect(11 if i % 2 else 4, y, 11 if i % 2 else 4, min(y + 2, 11), 'k')
    face = t.tex({'c': '#e0a35a', 'k': '#7a2f22'})
    cell = [
        {'box': b, 'tex': {'side': 'silver', 'top': 'top'}}
        for b in ([2, 4, 5, 14, 6, 11], [5, 4, 2, 11, 6, 14], [3, 4, 3, 13, 6, 13])
    ]
    return base(
        {'front': 'out'},
        [{'box': [5, 1, 7, 6, 4, 8], 'tex': 'silver'}, {'box': [10, 1, 7, 11, 4, 8], 'tex': 'silver'}, *cell],
        face,
    )


def cabinet_face(rows, colour, on, second=None, screen=False):
    t = Grid('s')
    for x, y in ((3, 1), (12, 1)):
        t.px(x, y, 'M')
    if screen:
        t.rect(2, 1, 13, 14, 'n')
        t.rect(3, 2, 12, 11, 'k')
    else:
        t.rect(2, 1, 13, 14, 's')
        t.rect(2, 1, 13, 11, 'k')
        t.rect(2, 12, 13, 12, 'S')
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != '.':
                t.px(3 + x, 2 + y, {'a': 'A', 'b': 'E'}.get(c, c))
    t.rect(5, 13, 10, 13, 'L')
    lit = lambda c: c if on else mix(c, FACE, 0.55)
    return t.tex(
        {**PAL, 'A': lit(colour), 'E': lit(second or mix(colour, '#ffffff', 0.55)), 'L': colour if on else '#20262f'}
    )


def cabinet_top(rows, colour, second=None):
    t = Grid('m')
    t.frame('M')
    t.rect(2, 2, 13, 13, 'k')
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != '.':
                t.px(3 + x, 3 + y, {'a': 'A', 'b': 'E'}.get(c, c))
    return t.tex({**PAL, 'A': colour, 'E': second or mix(colour, '#ffffff', 0.55)})


def cabinet(rows, colour, on=False, ports='all in', second=None, screen=False):
    """A machine: a full block, a slate cabinet in a steel frame, with a 10x10 picture on each side ('a' and 'b' are
    its colours, lit when it's on) and a status light under it.
    """
    posts = [{'box': [x, 0, z, x + 2, 15, z + 2], 'tex': 'steel'} for x in (0, 14) for z in (0, 14)]
    return dict(
        texture={
            **MATERIALS,
            'side': MATERIALS['slate'],
            'bottom': MATERIALS['steel'],
            'top': cabinet_top(rows, colour, second),
            'face': cabinet_face(rows, colour, on, second, screen),
        },
        parts=[
            {'box': [1, 0, 1, 15, 15, 15], 'tex': {'side': 'face', 'top': 'steel', 'bottom': 'steel'}},
            {'box': [0, 15, 0, 16, 16, 16], 'tex': {'side': 'steel', 'top': 'top'}},
            *posts,
            *contacts(ports, reach=1),
        ],
    )


# ----- circuit symbols: 12 x 12, the front (the output) at the top -----
_BUBBLE = ['.....ww.....', '....wkkw....', '.....ww.....']
_BACK = ['............', '....wwww....', '.www....www.']
SYMBOLS = {
    'and': [
        '.....oo.....',
        '...wwwwww...',
        '..wffffffw..',
        '.wffffffffw.',
        '.wffffffffw.',
        'iwffffffffwi',
        'iwffffffffwi',
        '.wffffffffw.',
        '.wffffffffw.',
        '.wwwwwwwwww.',
    ],
    'nand': _BUBBLE
    + [
        '...wwwwww...',
        '..wffffffw..',
        'iwffffffffwi',
        'iwffffffffwi',
        '.wffffffffw.',
        '.wffffffffw.',
        '.wffffffffw.',
        '.wwwwwwwwww.',
    ],
    'or': [
        '.....oo.....',
        '....wwww....',
        '...wffffw...',
        '..wffffffw..',
        '.wffffffffw.',
        'iwffffffffwi',
        'iwffffffffwi',
        '.wffffffffw.',
        '.wffwwwwffw.',
        '.www....www.',
    ],
    'nor': _BUBBLE
    + [
        '....wwww....',
        '..wwffffww..',
        'iwffffffffwi',
        'iwffffffffwi',
        '.wffffffffw.',
        '.wffffffffw.',
        '.wffwwwwffw.',
        '.www....www.',
    ],
    'xor': [
        '.....oo.....',
        '....wwww....',
        '...wffffw...',
        '..wffffffw..',
        '.wffffffffw.',
        'iwffffffffwi',
        'iwffffffffwi',
        '.wffwwwwffw.',
        '.www....www.',
    ]
    + _BACK,
    'xnor': _BUBBLE + ['....wwww....', '..wwffffww..', 'iwffffffffwi', 'iwffwwwwffwi', '.www....www.'] + _BACK,
    'not': _BUBBLE
    + [
        '.....ww.....',
        '....wffw....',
        '....wffw....',
        '...wffffw...',
        '...wffffw...',
        '..wffffffw..',
        '..wffffffw..',
        '.wwwwwwwwww.',
        '.....ii.....',
    ],
    'tap': [
        '.....oo.....',
        '.....oo.....',
        '.....ww.....',
        '.....ww.....',
        '.m.m.ww.m.m.',
        '.m.m.ww.m.m.',
        '.m.m.ww.m.m.',
        '.wwwwwwwwww.',
        '.wwwwwwwwww.',
        '....wwww....',
        '....iiii....',
        '....iiii....',
    ],
    'join': [
        '....oooo....',
        '....oooo....',
        '....wwww....',
        '....wwww....',
        '..wwwwwwww..',
        'iiww.ww.wwii',
        'iiww....wwii',
        '..w......w..',
        '..w......w..',
    ],
    'split': [
        'oo.oo.oo.oo.',
        'oo.oo.oo.oo.',
        '.w..w..w..w.',
        '.w..w..w..w.',
        '.wwwwwwwwww.',
        '.....ww.....',
        '.....ww.....',
        '.....ww.....',
        '...iiiiii...',
        '...iiiiii...',
    ],
    'merge': [
        '...oooooo...',
        '...oooooo...',
        '.....ww.....',
        '.....ww.....',
        '.....ww.....',
        '.wwwwwwwwww.',
        '.w..w..w..w.',
        '.w..w..w..w.',
        'ii.ii.ii.ii.',
        'ii.ii.ii.ii.',
    ],
    'dff': [
        '.....oo.....',
        '.wwwwwwwwww.',
        '.wffffffffw.',
        '.wffyyyfffw.',
        '.wwfyffyffw.',
        'iwfwyffyffw.',
        'iwfwyffyffw.',
        '.wwfyyyfffw.',
        '.wffffffffw.',
        '.wffffffffw.',
        '.wwwwwwwwww.',
        '.....ii.....',
    ],
    'clock': [
        '............',
        '............',
        '............',
        '.wwww..wwww.',
        '.w..w..w..w.',
        '.w..w..w..w.',
        '.w..w..w..w.',
        '.w..w..w..w.',
        '.w..wwww..w.',
    ],
}


def part(kind, ports):
    """A circuit part by name, looking like the real thing."""
    face = sprite(SYMBOLS.get(kind, ()))
    if kind == 'clock':
        t = Grid('m')
        for y, r in enumerate(SYMBOLS['clock']):
            for x, c in enumerate(r):
                if c != '.':
                    t.px(2 + x, 2 + y, 'k')
        t.rect(0, 0, 15, 1, '.')
        t.rect(0, 14, 15, 15, '.')
        t.rect(3, 3, 12, 3, 'M')
        return crystal(t.tex({'m': '#c3c9d1', 'M': '#e4e8ed', 'k': '#2a2f37'}), ports)
    if kind in ('pin_in', 'pin_out'):
        t = Grid('p')
        front = kind == 'pin_in'
        # which way the value goes
        a = 8 if front else 3
        t.rect(7, a, 8, a, 'w')
        t.rect(6, a + 1, 9, a + 1, 'w')
        t.rect(5, a + 2, 10, a + 2, 'w')
        t.rect(7, a + 3, 8, a + 5, 'w')
        for x in (4, 6, 9, 11):
            t.rect(x, 4 if front else 11, x, 5 if front else 12, 'q')
        return pins(t.tex({**PAL, 'p': PCB, 'q': GOLD}), ports, 'front' if front else 'back')
    if kind == 'const':
        t = Grid('.')
        t.rect(2, 3, 13, 12, 'r')
        for x, up in ((4, 1), (6, 0), (9, 1), (11, 1)):
            t.rect(x, 5, x, 10, 'k')
            t.rect(x, 5 if up else 9, x, 6 if up else 10, 'w')
        return dip_switch(t.tex({**PAL, 'r': '#b3352c'}), ports)
    return module(face, ports)


# ----- sensors' pictures: 12 x 12 -----
FISH = [
    '............',
    '............',
    '............',
    '.b....bbb...',
    '.bb.bbbbbbb.',
    '.bbbbbbbbwbb',
    '.bbbbbbbbbbb',
    '.bb.bbbbbbb.',
    '.b....bbb...',
]
KEYS = [
    '............',
    '.m.m.m.m.m..',
    '............',
    '..m.m.m.m.m.',
    '............',
    '.m.m.m.m.m..',
    '............',
    '..mmmmmmm.g.',
]

# ----- machines' pictures: 10 x 10; 'a' and 'b' are lit when it's on -----
FLAME = [
    '....a.....',
    '....aa....',
    '..a.aaa...',
    '..aaaaaa..',
    '.aaaaaaa..',
    '.aaabaaaa.',
    '.aabbbaaa.',
    '.aabbbbaa.',
    '..abbbba..',
    '...aaaa...',
]
REEL = [
    '..mmmmmm..',
    '.m......m.',
    'm..aaaa..m',
    'm.a....a.m',
    'm.a.bb.a.m',
    'm.a.bb.a.m',
    'm.a....a.m',
    'm..aaaa..m',
    '.m......m.',
    '..mmmmmm..',
]
CPU = [
    '..m.mm.m..',
    '.aaaaaaaa.',
    'ma......am',
    '.a.bbbb.a.',
    'ma.b..b.am',
    'ma.b..b.am',
    '.a.bbbb.a.',
    'ma......am',
    '.aaaaaaaa.',
    '..m.mm.m..',
]
SCOPE = {
    'idle': [
        '..........',
        '..........',
        'aaa...aa..',
        '..a...a.a.',
        '..a...a.a.',
        '..a...a.a.',
        '..a...a.a.',
        '..aaaaa.aa',
        '..........',
        '..........',
    ],
    'pass': [
        '..........',
        '.........a',
        '........aa',
        '.......aa.',
        'a.....aa..',
        'aa...aa...',
        '.aa.aa....',
        '..aaa.....',
        '...a......',
        '..........',
    ],
    'fail': [
        'aa......aa',
        'aaa....aaa',
        '.aaa..aaa.',
        '..aaaaaa..',
        '...aaaa...',
        '...aaaa...',
        '..aaaaaa..',
        '.aaa..aaa.',
        'aaa....aaa',
        'aa......aa',
    ],
}
