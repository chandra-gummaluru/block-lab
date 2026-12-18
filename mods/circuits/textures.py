"""Pixel textures for the circuits mod, drawn in code: 16x16 grids of palette letters.

Conventions students learn in Lab 1: inputs are marked in blue, outputs in orange, and the top of a part that
faces a direction has a small arrow pointing to its front.
"""

FONT = {   # 3x5 letters and digits
    'A': ['###', '#.#', '###', '#.#', '#.#'], 'B': ['##.', '#.#', '##.', '#.#', '##.'], 'C': ['###', '#..', '#..', '#..', '###'],
    'D': ['##.', '#.#', '#.#', '#.#', '##.'], 'E': ['###', '#..', '##.', '#..', '###'], 'F': ['###', '#..', '##.', '#..', '#..'],
    'G': ['###', '#..', '#.#', '#.#', '###'], 'H': ['#.#', '#.#', '###', '#.#', '#.#'], 'I': ['###', '.#.', '.#.', '.#.', '###'],
    'J': ['..#', '..#', '..#', '#.#', '###'], 'K': ['#.#', '#.#', '##.', '#.#', '#.#'], 'L': ['#..', '#..', '#..', '#..', '###'], 'M': ['#.#', '###', '###', '#.#', '#.#'],
    'N': ['##.', '#.#', '#.#', '#.#', '#.#'], 'O': ['###', '#.#', '#.#', '#.#', '###'], 'P': ['###', '#.#', '###', '#..', '#..'],
    'Q': ['###', '#.#', '#.#', '###', '..#'], 'R': ['##.', '#.#', '##.', '#.#', '#.#'], 'S': ['###', '#..', '###', '..#', '###'],
    'T': ['###', '.#.', '.#.', '.#.', '.#.'], 'U': ['#.#', '#.#', '#.#', '#.#', '###'], 'V': ['#.#', '#.#', '#.#', '#.#', '.#.'],
    'W': ['#.#', '#.#', '###', '###', '#.#'], 'X': ['#.#', '#.#', '.#.', '#.#', '#.#'], 'Y': ['#.#', '#.#', '.#.', '.#.', '.#.'],
    'Z': ['###', '..#', '.#.', '#..', '###'],
    '0': ['###', '#.#', '#.#', '#.#', '###'], '1': ['.#.', '##.', '.#.', '.#.', '###'], '2': ['###', '..#', '###', '#..', '###'],
    '3': ['###', '..#', '.##', '..#', '###'], '4': ['#.#', '#.#', '###', '..#', '..#'], '5': ['###', '#..', '###', '..#', '###'],
    '6': ['###', '#..', '###', '#.#', '###'], '7': ['###', '..#', '..#', '..#', '..#'], '8': ['###', '#.#', '###', '#.#', '###'],
    '9': ['###', '#.#', '###', '..#', '###'], '?': ['###', '..#', '.##', '...', '.#.'], '+': ['...', '.#.', '###', '.#.', '...'],
    '-': ['...', '...', '###', '...', '...'], '~': ['...', '.#.', '#.#', '...', '...'],
}


class Grid:
    def __init__(self, fill='a'):
        self.g = [[fill] * 16 for _ in range(16)]

    def px(self, x, y, c):
        if 0 <= x < 16 and 0 <= y < 16: self.g[y][x] = c

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): self.px(x, y, c)

    def frame(self, c, inset=0):
        for i in range(inset, 16 - inset):
            self.px(i, inset, c); self.px(i, 15 - inset, c); self.px(inset, i, c); self.px(15 - inset, i, c)

    def text(self, s, y, c):
        w = len(s) * 4 - 1
        x = (16 - w) // 2
        for ch in s:
            for dy, row in enumerate(FONT.get(ch, FONT['?'])):
                for dx, b in enumerate(row):
                    if b == '#': self.px(x + dx, y + dy, c)
            x += 4

    def arrow(self, c, y=1):   # a small arrow pointing up (to the front, on a facing block's top)
        self.px(7, y, c); self.px(8, y, c)
        self.rect(6, y + 1, 9, y + 1, c)
        self.rect(5, y + 2, 10, y + 2, c)

    def tex(self, pal):
        return {'pal': pal, 'rows': [''.join(r) for r in self.g]}


BODY = {'a': '#4b5563', 'b': '#353c47', 'c': '#e8ecf1', 'd': '#9aa3ae', 'i': '#3d8ee8', 'o': '#ff8a3d', 'g': '#5fe08a', 'r': '#ff5b5b',
        'y': '#ffe27a', 'k': '#1f242c', 'p': '#2f6b4a', 'q': '#d9b24a', 'w': '#ffffff'}


def part_top(label, arrow=True, fill='a'):
    t = Grid(fill); t.frame('b')
    if arrow: t.arrow('d', 1)
    t.text(label, 7 if arrow else 6, 'c')
    return t.tex(BODY)


def port_face(kind, fill='a'):
    """A side with a port: a blue square for an input, orange for an output; 'plain' for none."""
    t = Grid(fill); t.frame('b')
    if kind == 'in': t.rect(5, 5, 10, 10, 'i'); t.frame('b', 0)
    elif kind == 'out': t.rect(5, 5, 10, 10, 'o')
    return t.tex(BODY)


def plain(fill='a'):
    t = Grid(fill); t.frame('b'); return t.tex(BODY)


def wire(colour, on):
    pal = {'a': '#2a2f38', 'b': '#1d2128', 'w': colour, 'h': '#ffffff' if on else colour, 'd': '#000000'}
    t = Grid('a')
    t.rect(0, 6, 15, 9, 'w'); t.rect(6, 0, 9, 15, 'w')   # a plus-shaped trace on every face
    if on: t.rect(7, 7, 8, 8, 'h')
    t.frame('b')
    return t.tex(pal)


def dim(hex_colour, f=0.55):
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % (int(r * f), int(g * f), int(b * f))


def lamp(on, colour='#ffe27a'):
    pal = {'a': '#3a3f48', 'b': '#2a2e35', 'l': colour if on else dim(colour, 0.35), 'h': '#ffffff' if on else dim(colour, 0.5)}
    t = Grid('a'); t.frame('b'); t.rect(3, 3, 12, 12, 'l'); t.rect(5, 5, 6, 6, 'h')
    return t.tex(pal)


def switch(on, top=True):
    pal = {'a': '#5a6270', 'b': '#3a404a', 'k': '#1f242c', 'g': '#5fe08a', 'r': '#c0392b', 'c': '#e8ecf1', 'o': '#ff8a3d'}
    t = Grid('a'); t.frame('b')
    if top:
        t.rect(4, 3, 11, 12, 'k')
        if on: t.rect(5, 4, 10, 7, 'g')
        else: t.rect(5, 8, 10, 11, 'r')
        t.text('1' if on else '0', 13, 'c') if False else None
    else:
        t.rect(6, 6, 9, 9, 'o')
    return t.tex(pal)


def chip_face(face):
    pal = {'a': '#245a3c', 'b': '#173a27', 'q': '#d9b24a', 'i': '#3d8ee8', 'o': '#ff8a3d', 'k': '#111111', 'c': '#e8ecf1'}
    t = Grid('a'); t.frame('b')
    if face == 'top':
        t.rect(3, 4, 12, 13, 'k'); t.arrow('q', 0)
        for x in (4, 7, 10): t.px(x, 4, 'q'); t.px(x, 13, 'q')
    elif face == 'front':
        t.rect(5, 5, 10, 10, 'o')
    elif face == 'back':
        t.rect(5, 5, 10, 10, 'i')
    else:
        for y in (3, 7, 11): t.rect(0, y, 2, y + 1, 'q'); t.rect(13, y, 15, y + 1, 'q')
    return t.tex(pal)


def tester(state):
    pal = {'a': '#6b7280', 'b': '#3f4652', 'k': '#1f242c', 'g': '#5fe08a', 'r': '#ff5b5b', 'c': '#e8ecf1', 'y': '#ffe27a'}
    light = {'idle': 'y', 'pass': 'g', 'fail': 'r'}[state]
    top = Grid('a'); top.frame('b'); top.rect(2, 2, 13, 13, 'k'); top.rect(4, 4, 11, 11, 'b')
    side = Grid('a'); side.frame('b'); side.text('TEST', 3, 'c'); side.rect(5, 10, 10, 12, light)
    return {'top': top.tex(pal), 'side': side.tex(pal), 'bottom': plain()}


def labelled(label, fill='#4b5563', ink='#e8ecf1', light=None):
    pal = {'a': fill, 'b': dim(fill, 0.7), 'c': ink, 'l': light or fill}
    t = Grid('a'); t.frame('b'); t.text(label[:4], 5, 'c')
    if light: t.rect(6, 12, 9, 13, 'l')
    return t.tex(pal)


# ===================== the look of the Minecraft mod: low plates with symbols =====================
PLATE = {'f': '#a9adb3', 'F': '#7c8088', 'k': '#2b2f37', 'K': '#22252c', 'w': '#f2f2ee', 'c': '#c07a45', 'C': '#e09a60',
         'i': '#4a8be0', 'o': '#ff8a3d', 'y': '#ffe27a', 'g': '#5fe08a', 'r': '#e05555', 's': '#cfd3d8', 'd': '#5b616b'}


def _plate_base(t):
    t.frame('F', 0); t.frame('f', 1)
    t.rect(2, 2, 13, 13, 'k')


def _outline(t, inside, colour='w'):
    """Draw the outline of a shape given by inside(x, y) (pixel centres), clipped to the face."""
    cells = {(x, y) for x in range(2, 14) for y in range(2, 14) if inside(x + 0.5, y + 0.5)}
    for (x, y) in cells:
        if any((x + dx, y + dy) not in cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))): t.px(x, y, colour)


def _and(x, y, top=4.0):
    body = 4.0 <= x <= 12.0 and top + 3.5 <= y <= 12.5
    dome = (x - 8) ** 2 + (y - (top + 3.5)) ** 2 <= 4.0 ** 2 and y <= top + 3.5
    return body or dome


def _or_back(x, bottom=13.0):
    return bottom - 3.0 * (1 - min(1.0, ((x - 8) / 4.6) ** 2))


def _or(x, y, top=3.5):
    if not (top <= y <= 13.0): return False
    half = 4.6 * ((y - top) / (13.0 - top)) ** 0.5
    return abs(x - 8) <= half and y <= _or_back(x)


def gate_top(kind):
    t = Grid('k'); _plate_base(t)
    bubble = kind in ('nand', 'nor', 'xnor', 'not')
    shift = 2.0 if bubble else 0.0
    # leads: output up to the front edge, inputs out to the left and right edges
    t.rect(7, 0, 8, 3 if not bubble else 2, 'c')
    if kind == 'not':
        t.rect(7, 12, 8, 15, 'c')
        _outline(t, lambda x, y: 6.0 <= y <= 12.5 and abs(x - 8) <= (y - 6.0) * 0.62)
    else:
        t.rect(0, 10, 4, 10, 'c'); t.rect(11, 10, 15, 10, 'c')
        if kind in ('and', 'nand'): _outline(t, lambda x, y: _and(x, y, 4.0 + shift))
        else: _outline(t, lambda x, y: _or(x, y - (shift * 0.6), 3.5 + shift))
        if kind in ('xor', 'xnor'):   # the extra curve behind an XOR
            for x in range(4, 12):
                t.px(x, int(_or_back(x + 0.5) + 1.6 + shift * 0.6), 'w')
    if bubble:
        cy = 4.6 if kind == 'not' else 4.2
        for x in range(5, 11):
            for y in range(2, 8):
                d = (x + 0.5 - 8) ** 2 + (y + 0.5 - cy) ** 2
                if 1.0 <= d <= 3.4: t.px(x, y, 'w')
    # port marks on the frame: blue in, orange out
    t.rect(7, 0, 8, 0, 'o')
    if kind == 'not': t.rect(7, 15, 8, 15, 'i')
    else: t.rect(0, 9, 0, 11, 'i'); t.rect(15, 9, 15, 11, 'i')
    return t.tex(PLATE)


def plate_side(mark=None):
    """A plate's side: only its bottom rows show, so the port mark sits low."""
    t = Grid('F'); t.rect(0, 12, 15, 15, 'f'); t.rect(0, 15, 15, 15, 'F')
    if mark: t.rect(6, 13, 9, 14, 'i' if mark == 'in' else 'o')
    return t.tex(PLATE)


def plate_bottom():
    t = Grid('F'); return t.tex(PLATE)


def symbol_top(label, out='front', ins=(), arrow=True, colour='w'):
    """A plate with a short label, an arrow to the front and copper leads to its ports."""
    t = Grid('k'); _plate_base(t)
    leads = {'front': lambda: t.rect(7, 0, 8, 3, 'c'), 'back': lambda: t.rect(7, 12, 8, 15, 'c'),
             'left': lambda: t.rect(0, 7, 3, 8, 'c'), 'right': lambda: t.rect(12, 7, 15, 8, 'c')}
    if out: leads[out]()
    for s in ins: leads[s]()
    if arrow: t.px(7, 3, 's'); t.px(8, 3, 's'); t.rect(6, 4, 9, 4, 's')
    t.text(label, 7 if arrow else 6, colour)
    marks = {'front': (7, 0, 8, 0), 'back': (7, 15, 8, 15), 'left': (0, 7, 0, 8), 'right': (15, 7, 15, 8)}
    if out: t.rect(*marks[out], 'o')
    for s in ins: t.rect(*marks[s], 'i')
    return t.tex(PLATE)


def chip_top(first=False):
    t = Grid('K')
    t.rect(0, 0, 15, 15, 'K')
    for x in (3, 7, 11):
        t.rect(x, 0, x + 1, 2, 's'); t.rect(x, 13, x + 1, 15, 's')     # legs front and back
    t.rect(1, 3, 14, 12, 'k')
    t.rect(1, 3, 14, 3, 'd'); t.rect(1, 12, 14, 12, 'd')
    t.rect(7, 0, 8, 0, 'o'); t.rect(7, 15, 8, 15, 'i')
    if first: t.px(3, 5, 's'); t.px(4, 5, 's'); t.px(3, 6, 's')   # the notch: block 1
    return t.tex(PLATE)


def switch_top(on):
    t = Grid('k'); _plate_base(t)
    t.rect(5, 4, 10, 11, 'K'); t.frame('F', 0)
    if on: t.rect(7, 3, 8, 7, 's'); t.rect(6, 2, 9, 3, 'g')
    else: t.rect(7, 8, 8, 12, 's'); t.rect(6, 12, 9, 13, 'r')
    for s in ((0, 7, 0, 8), (15, 7, 15, 8), (7, 0, 8, 0), (7, 15, 8, 15)): t.rect(*s, 'o')
    return t.tex(PLATE)


def clock_top():
    t = Grid('k'); _plate_base(t)
    wave = [(3, 10), (3, 5), (6, 5), (6, 10), (9, 10), (9, 5), (12, 5), (12, 10)]
    for (x0, y0), (x1, y1) in zip(wave, wave[1:]):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1): t.px(x, y, 'w')
    for s in ((0, 7, 0, 8), (15, 7, 15, 8), (7, 0, 8, 0), (7, 15, 8, 15)): t.rect(*s, 'o')
    return t.tex(PLATE)


def dff_top():
    t = Grid('k'); _plate_base(t)
    t.rect(7, 0, 8, 2, 'c'); t.rect(7, 13, 8, 15, 'c'); t.rect(0, 10, 2, 11, 'c')
    t.text('D', 5, 'w')
    for i in range(3): t.px(3, 9 + i, 'w'); t.px(3 + i, 10 - i if i < 2 else 9, 'w')
    t.px(3, 9, 'w'); t.px(4, 10, 'w'); t.px(3, 11, 'w')     # the clock triangle on the left
    t.rect(7, 0, 8, 0, 'o'); t.rect(7, 15, 8, 15, 'i'); t.rect(0, 10, 0, 11, 'i')
    return t.tex(PLATE)


def wire_flat(colour, on):
    base = colour if on else dim(colour, 0.7)
    pal = {'a': base, 'b': dim(base, 0.8), 'h': '#ffffff' if on else base}
    t = Grid('a')
    for y in range(16):
        for x in range(16):
            if (x * 7 + y * 3) % 11 == 0: t.px(x, y, 'b')
    if on:
        for y in range(16):
            for x in range(16):
                if (x * 5 + y * 9) % 23 == 0: t.px(x, y, 'h')
    return t.tex(pal)


# ===================== design pass: cables, LEDs and machine icons =====================
CABLE = {   # insulation colour (off), and the colour it glows (on)
    'copper': ('#8a5a34', '#ffb060'), 'red': ('#8e3a34', '#ff6f5e'), 'blue': ('#34558a', '#6fb0ff'),
    'green': ('#36704a', '#6fe08c'), 'yellow': ('#8a7634', '#ffe070'), 'purple': ('#5e4a8a', '#b48cff'),
}


def mix(a, b, f):
    a, b = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def cable(colour, on, junction=False):
    """Every wire is the same polished metal bar; its colour is only a thin band along each edge. Carrying a 1,
    the bar glows in its colour. The stripe runs along the wire (the wire turns it for each arm); the junction
    piece is a plus."""
    ins, glow = CABLE[colour]
    if on:
        pal = {'e': dim(glow, 0.7), 'h': mix(glow, '#ffffff', 0.45), 'm': glow, 'd': dim(glow, 0.85)}
    else:
        pal = {'e': dim(glow, 0.5), 'h': '#8a9099', 'm': '#5f656e', 'd': '#3c4148'}
    t = Grid('m')
    def bar(horizontal):
        r = (lambda y, c: t.rect(0, y, 15, y, c)) if horizontal else (lambda x, c: t.rect(x, 0, x, 15, c))
        r(6, 'e'); r(7, 'h'); r(8, 'd'); r(9, 'e')
    bar(True)
    if junction:
        bar(False); t.rect(7, 7, 8, 8, 'h' if on else 'm')
    for i in range(0, 16, 4):            # a little brushed-metal sheen
        t.px(i + 1, 7, 'm')
    return t.tex(pal)


def led_top(on, colour='#ff5b5b'):
    pal = {'f': '#a9adb3', 'F': '#7c8088', 'k': '#2b2f37', 'r': '#4a4f58', 'l': colour if on else dim(colour, 0.32),
           'L': dim(colour, 0.75) if on else dim(colour, 0.22), 'h': '#ffffff' if on else dim(colour, 0.5), 'g': '#fff3d6' if on else dim(colour, 0.28)}
    t = Grid('k'); t.frame('F', 0); t.frame('f', 1)
    for y in range(16):
        for x in range(16):
            d = (x + 0.5 - 8) ** 2 + (y + 0.5 - 8) ** 2
            if d <= 30: t.px(x, y, 'r')
            if d <= 20: t.px(x, y, 'L')
            if d <= 12: t.px(x, y, 'l')
            if d <= 3.5 and on: t.px(x, y, 'g')
    t.px(6, 5, 'h'); t.px(5, 6, 'h'); t.px(6, 6, 'h')
    for s in ((0, 7, 0, 8), (15, 7, 15, 8), (7, 0, 8, 0), (7, 15, 8, 15)): t.rect(*s, 'i' if False else 'r')
    return t.tex(pal)


MACHINE = {'f': '#9aa0a8', 'F': '#6c727b', 'k': '#2b2f37', 'w': '#f2f2ee', 'b': '#3f76e4', 'B': '#2a4f9a', 'l': '#9fd3ff',
           'c': '#c07a45', 'y': '#ffe27a', 'g': '#5fe08a', 'r': '#e05555', 'R': '#8e2f2f', 'm': '#7a5a36', 'M': '#a07850',
           'i': '#dff4ff', 'G': '#5b616b', 's': '#cfd3d8'}


def _machine(draw):
    t = Grid('k'); t.frame('F', 0); t.frame('f', 1); t.rect(2, 2, 13, 13, 'k')
    draw(t)
    return t.tex(MACHINE)


def _disc(t, cx, cy, r, c, r0=0.0):
    for y in range(16):
        for x in range(16):
            d = ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5
            if r0 <= d <= r: t.px(x, y, c)


def icon(kind, level=None):
    """Pictures for the outpost's machines and sensors."""
    def tank(t, water='b'):
        t.rect(4, 3, 11, 12, 's'); t.rect(5, 4, 10, 11, 'k'); t.rect(5, 8, 10, 11, water); t.rect(5, 8, 10, 8, 'l')
        t.rect(4, 13, 11, 13, 'G')
    def pump(t):
        _disc(t, 8, 8, 5, 's', 4); _disc(t, 8, 8, 1.6, 's')
        for (x, y) in ((8, 4), (8, 5), (11, 8), (10, 8), (8, 11), (8, 10), (4, 8), (5, 8), (6, 6), (10, 6), (6, 10), (10, 10)): t.px(x, y, 'c')
    def valve(t):
        _disc(t, 8, 8, 4.6, 'r', 3.4); t.rect(7, 3, 8, 12, 'r'); t.rect(3, 7, 12, 8, 'r'); _disc(t, 8, 8, 1.3, 's')
    def gauge(t):
        _disc(t, 8, 8, 5, 'w', 0); _disc(t, 8, 8, 5.2, 'G', 4.6)
        for (x, y) in ((8, 8), (9, 7), (10, 6), (11, 5)): t.px(x, y, 'r')
        t.rect(4, 11, 11, 11, 'k')
    def rain(t):
        t.rect(4, 4, 11, 6, 'w'); t.rect(5, 3, 9, 3, 'w')
        for (x, y) in ((5, 8), (8, 9), (11, 8), (6, 11), (9, 12)): t.px(x, y, 'b'); t.px(x, y + 1, 'l')
    def ice(t):
        t.rect(7, 3, 8, 12, 'i'); t.rect(3, 7, 12, 8, 'i')
        for i in range(-3, 4): t.px(8 + i, 8 + i, 'i'); t.px(8 + i, 8 - i, 'i')
    def mud(t):
        _disc(t, 8, 9.5, 3.5, 'm'); t.px(8, 4, 'm'); t.rect(7, 5, 8, 6, 'm'); t.px(7, 8, 'M'); t.px(6, 9, 'M')
    def filt(t):
        t.rect(3, 3, 12, 12, 'G')
        for x in range(4, 12, 2):
            for y in range(4, 12, 2): t.px(x, y, 's')
    def warn(t):
        for y in range(4, 13):
            hw = (y - 4) * 0.55
            for x in range(16):
                if abs(x + 0.5 - 8) <= hw: t.px(x, y, 'y')
        t.rect(7, 6, 8, 9, 'k'); t.rect(7, 11, 8, 11, 'k')
    def fab(t):
        t.rect(3, 3, 12, 8, 's'); t.rect(4, 4, 11, 7, 'g'); t.rect(3, 10, 12, 12, 'G'); t.rect(6, 9, 9, 9, 'c')
    draw = {'house_tank': tank, 'garden_tank': lambda t: tank(t, 'g'), 'rain_barrel': lambda t: (tank(t), t.rect(4, 3, 11, 3, 'M')),
            'pump': pump, 'valve': valve, 'gauge': gauge, 'rain': rain, 'ice': ice, 'mud': mud, 'filter': filt, 'warning': warn, 'fabricator': fab}[kind]
    return _machine(draw)


def machine_side(label, light=None):
    """A machine's side: its short name on a plate, and a status light."""
    pal = dict(MACHINE); pal['L'] = light or '#3a3f48'
    t = Grid('f'); t.frame('F', 0); t.rect(2, 3, 13, 9, 'k'); t.text(label[:3], 4, 'w'); t.rect(6, 11, 9, 13, 'L'); t.frame('F', 0)
    return t.tex(pal)
