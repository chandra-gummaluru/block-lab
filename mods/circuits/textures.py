"""Pixel textures for the circuits mod, drawn in code: 16x16 grids of palette letters.

Conventions students learn in Lab 1: inputs are silver, outputs copper, and the top of a part that
faces a direction has a small arrow pointing to its front.
"""

from blocklab import kit
from blocklab.kit import FONT, Grid, mix  # noqa: F401 (other mods use them from here)


def dim(hex_colour, f=0.55):
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % (int(r * f), int(g * f), int(b * f))


# ===================== design pass: cables, LEDs and machine icons =====================
COPPER_OFF, COPPER_ON = '#b06a35', '#ffb257'  # every wire is copper; carrying a 1, it glows
BAND = {  # the tape that tells separate wires apart (off, on); the plain one has none
    'red': ('#c23a32', '#ff6a5c'),
    'blue': ('#2f6fd0', '#6fb8ff'),
    'green': ('#2f9a4f', '#6df090'),
    'yellow': ('#d9b52a', '#fff07a'),
    'purple': ('#7d4fc4', '#c39bff'),
}


def crossing(ns, ew):
    """The crossover's textures: the wire along each axis, and its picture in the inventory (one wire hopping over the
    other).
    """

    def strip(on, horizontal):
        t = Grid('m')
        for a in range(16):
            for r, c in zip((6, 7, 8, 9), 'mhde'):
                t.px(*((a, r) if horizontal else (r, a)), 'mhde'['mhde'.index(c) + (a % 4 == r - 6 and c != 'e')])
        return t.tex(_copper(on))

    t = Grid('.')
    for a in range(16):
        for r, c in zip((6, 7, 8, 9), 'mhde'):
            t.px(a, r, c)
    t.rect(5, 0, 10, 15, '.')  # a gap either side of the wire on top
    for a in range(16):
        for r, c in zip((6, 7, 8, 9), 'mhde'):
            t.px(r, a, c)
    return {
        'ns': strip(ns, False),
        'ew': strip(ew, True),
        'top': t.tex(_copper(False)),
        'side': strip(False, True),
        'bottom': strip(False, True),
    }


def terminal():
    """A steel box: a strip for its name along the top, and under it a copper contact, where a wire or a part plugs
    in.
    """
    t = Grid('s')
    t.frame('d')
    t.rect(1, 1, 14, 1, 'h')
    t.rect(1, 1, 14, 4, 'w')
    t.rect(1, 4, 14, 4, 'v')
    t.rect(4, 6, 11, 13, 'k')
    t.rect(5, 7, 10, 12, 'm')
    t.rect(5, 7, 10, 7, 'c')
    t.rect(5, 12, 10, 12, 'e')
    t.rect(7, 9, 8, 10, 'e')
    for x in (2, 13):
        for y in (6, 13):
            t.px(x, y, 'b')
    p = Grid('s')
    p.frame('d')
    p.rect(1, 1, 14, 1, 'h')
    q = Grid('s')
    q.frame('d')
    q.rect(4, 6, 11, 13, 'k')
    q.rect(5, 7, 10, 12, 'm')
    pal = {
        's': '#7d8590',
        'h': '#9aa2ad',
        'd': '#525963',
        'b': '#434a54',
        'w': '#ece2c8',
        'v': '#cfc3a4',
        'k': '#2a2f37',
        'm': COPPER_OFF,
        'c': _copper(False)['h'],
        'e': _copper(False)['e'],
    }
    return {
        'back': t.tex(pal),
        'front': q.tex(pal),
        'left': p.tex(pal),
        'right': p.tex(pal),
        'top': p.tex(pal),
        'bottom': p.tex(pal),
    }


def _copper(on):
    cu = COPPER_ON if on else COPPER_OFF
    return {'h': mix(cu, '#ffffff', 0.45 if on else 0.22), 'm': cu, 'd': dim(cu, 0.85), 'e': dim(cu, 0.66)}


def cable(colour, on, junction=False):
    """Bare copper wire, twisted strands with a shine along it. Wires that mustn't join are the same copper with a
    thin band of coloured tape in the middle of each block. The stripe runs along the wire (the wire turns it for
    each arm); the junction piece is a plus.
    """
    pal = _copper(on)
    t = Grid('m')

    def bar(horizontal):
        for a in range(16):
            for r, c in zip((6, 7, 8, 9), 'mhde'):
                # the twist
                if a % 4 == r - 6:
                    c = {'m': 'd', 'h': 'm', 'd': 'e', 'e': 'e'}[c]
                t.px(*((a, r) if horizontal else (r, a)), c)

    bar(True)
    if junction:
        bar(False)
        t.rect(6, 6, 9, 9, 'm')
        t.rect(7, 7, 8, 8, 'h')
    if colour in BAND:
        b = BAND[colour][on]
        pal.update(t=b, T=dim(b, 0.75))
        if junction:
            t.rect(7, 7, 8, 8, 't')
        else:
            t.rect(7, 0, 8, 15, 't')
            t.rect(7, 9, 8, 9, 'T')
    return t.tex(pal)


MACHINE = {
    'S': kit.SLATE_HI,
    'k': kit.FACE,
    'w': kit.INK,
    'b': '#4f9be8',
    'B': '#2b5c9e',
    'l': '#9fd3ff',
    'c': kit.COPPER,
    'y': kit.AMBER,
    'g': kit.GREEN,
    'r': kit.RED,
    'R': '#8e2f2f',
    'm': '#8a6440',
    'M': '#a9814f',
    'i': '#dff4ff',
    'G': kit.STEEL_LO,
    's': kit.STEEL_HI,
}


def _machine(draw, label=None):
    t = Grid('S')
    t.rect(2, 2, 13, 13, 'k')
    draw(t)
    # which one it is, for things that come in several
    if label:
        t.rect(2, 8, 13, 13, 'k')
        t.text(label, 9, 'y')
    return t.tex(MACHINE)


def _disc(t, cx, cy, r, c, r0=0.0):
    for y in range(16):
        for x in range(16):
            d = ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5
            if r0 <= d <= r:
                t.px(x, y, c)


def icon(kind, label=None):
    """Pictures for the outpost's machines and sensors."""

    def tank(t, water='b'):
        t.rect(4, 3, 11, 12, 's')
        t.rect(5, 4, 10, 11, 'k')
        t.rect(5, 8, 10, 11, water)
        t.rect(5, 8, 10, 8, 'l')
        t.rect(4, 13, 11, 13, 'G')

    def pump(t):
        _disc(t, 8, 8, 5, 's', 4)
        _disc(t, 8, 8, 1.6, 's')
        for x, y in (
            (8, 4),
            (8, 5),
            (11, 8),
            (10, 8),
            (8, 11),
            (8, 10),
            (4, 8),
            (5, 8),
            (6, 6),
            (10, 6),
            (6, 10),
            (10, 10),
        ):
            t.px(x, y, 'c')

    def valve(t):
        _disc(t, 8, 8, 4.6, 'r', 3.4)
        t.rect(7, 3, 8, 12, 'r')
        t.rect(3, 7, 12, 8, 'r')
        _disc(t, 8, 8, 1.3, 's')

    def gauge(t):
        _disc(t, 8, 8, 5, 'w', 0)
        _disc(t, 8, 8, 5.2, 'G', 4.6)
        for x, y in ((8, 8), (9, 7), (10, 6), (11, 5)):
            t.px(x, y, 'r')
        t.rect(4, 11, 11, 11, 'k')

    def rain(t):
        t.rect(4, 4, 11, 6, 'w')
        t.rect(5, 3, 9, 3, 'w')
        for x, y in ((5, 8), (8, 9), (11, 8), (6, 11), (9, 12)):
            t.px(x, y, 'b')
            t.px(x, y + 1, 'l')

    def ice(t):
        t.rect(7, 3, 8, 12, 'i')
        t.rect(3, 7, 12, 8, 'i')
        for i in range(-3, 4):
            t.px(8 + i, 8 + i, 'i')
            t.px(8 + i, 8 - i, 'i')

    def mud(t):
        _disc(t, 8, 9.5, 3.5, 'm')
        t.px(8, 4, 'm')
        t.rect(7, 5, 8, 6, 'm')
        t.px(7, 8, 'M')
        t.px(6, 9, 'M')

    def filt(t):
        t.rect(3, 3, 12, 12, 'G')
        for x in range(4, 12, 2):
            for y in range(4, 12, 2):
                t.px(x, y, 's')

    def warn(t):
        for y in range(4, 13):
            hw = (y - 4) * 0.55
            for x in range(16):
                if abs(x + 0.5 - 8) <= hw:
                    t.px(x, y, 'y')
        t.rect(7, 6, 8, 9, 'k')
        t.rect(7, 11, 8, 11, 'k')

    def fab(t):
        t.rect(3, 3, 12, 8, 's')
        t.rect(4, 4, 11, 7, 'g')
        t.rect(3, 10, 12, 12, 'G')
        t.rect(6, 9, 9, 9, 'c')

    draw = {
        'house_tank': tank,
        'garden_tank': lambda t: tank(t, 'g'),
        'rain_barrel': lambda t: (tank(t), t.rect(4, 3, 11, 3, 'M')),
        'pump': pump,
        'valve': valve,
        'gauge': gauge,
        'rain': rain,
        'ice': ice,
        'mud': mud,
        'filter': filt,
        'warning': warn,
        'fabricator': fab,
    }[kind]
    return _machine(draw, label)


def fittings():
    """A cover plate (its contact off, on, and none), its edge, and the hole a bare conduit leaves, off and on."""
    pal = {
        's': '#7d8590',
        'h': '#9aa2ad',
        'd': '#525963',
        'b': '#434a54',
        'w': '#ece2c8',
        'v': '#cfc3a4',
        'k': '#2a2f37',
        'x': '#17120f',
    }

    def plate(on):
        t = Grid('s')
        t.frame('d')
        t.rect(1, 1, 14, 1, 'h')
        t.rect(2, 2, 13, 5, 'w')
        t.rect(2, 5, 13, 5, 'v')
        for x in (2, 13):
            t.px(x, 13, 'b')
        if on is None:
            t.rect(5, 10, 10, 10, 'd')
            return t.tex(pal)
        t.rect(5, 7, 10, 12, 'k')
        t.rect(6, 8, 9, 11, 'm')
        t.rect(6, 8, 9, 8, 'c')
        t.rect(6, 11, 9, 11, 'e')
        return t.tex({**pal, 'm': _copper(on)['m'], 'c': _copper(on)['h'], 'e': _copper(on)['e']})

    def hole(on):
        t = Grid('x')
        t.rect(6, 6, 9, 9, 'm')
        t.rect(6, 6, 9, 6, 'c')
        t.rect(6, 9, 9, 9, 'e')
        return t.tex({**pal, 'm': _copper(on)['m'], 'c': _copper(on)['h'], 'e': _copper(on)['e']})

    return {
        'top': plate(False),
        'bottom': plate(True),
        'back': plate(None),
        'front': Grid('s').tex(pal),
        'left': hole(False),
        'right': hole(True),
    }


def _icon(pal, draw):
    t = Grid('.')
    draw(t)
    return {'pal': pal, 'rows': [''.join(r) for r in t.g]}


def _conduit(t):
    t.rect(0, 6, 15, 9, 'a')
    t.rect(0, 6, 15, 6, 'b')
    t.rect(0, 9, 15, 9, 'c')
    t.rect(4, 2, 11, 13, 'd')
    t.rect(4, 2, 11, 2, 'e')
    t.rect(4, 13, 11, 13, 'f')
    t.rect(5, 3, 5, 12, 'e')
    t.rect(10, 3, 10, 12, 'f')


def _plate(t):
    t.rect(2, 2, 13, 13, 'd')
    t.rect(2, 2, 13, 2, 'e')
    t.rect(2, 13, 13, 13, 'f')
    t.rect(3, 3, 12, 5, 'w')
    t.rect(4, 4, 9, 4, 'i')
    t.rect(6, 7, 10, 11, 'k')
    t.rect(7, 8, 9, 10, 'a')


CONDUIT_ICON = _icon(
    {'a': '#c9743b', 'b': '#eda36b', 'c': '#8a4a22', 'd': '#8d96a0', 'e': '#c4ccd4', 'f': '#646c76'}, _conduit
)
PLATE_ICON = _icon(
    {'a': '#c9743b', 'd': '#8d96a0', 'e': '#c4ccd4', 'f': '#525963', 'w': '#ece2c8', 'i': '#6a5a44', 'k': '#2a2f37'},
    _plate,
)
