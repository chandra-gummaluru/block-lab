"""The outpost's machines and gadgets, each built to look like the real thing: a wood stove for the furnace, an
electric heater with glowing bars, louvres that swing open, a 3D printer...

Every function returns the texture and parts for api.blocks.define(shape='model'). Boxes are in sixteenths of a
block, and every texture is drawn where it sits in the block, so one pixel is the same size on everything. The
front is -z. Pictures of a front are as you see them: the left column is x = 15.
"""

from blocklab import kit
from blocklab.kit import Grid, MATERIALS, metal, mix

BLACK = metal('#2c2f35', '#3b3f47', '#212429')  # cast iron
WHITE = metal('#d9dde1', '#eceff1', '#c3c8ce')  # painted metal
CHROME = metal('#aab2bc', '#d3d9df', '#8d959f')
YELLOW = metal('#d9a531', '#ecc257', '#b38420')
BEIGE = metal('#cbc5b4', '#dad5c6', '#b5af9e')
WOOD = metal('#96703f', '#a9814a', '#7d5b32')
BLADE = metal('#cfd6dd', '#f1f4f6', '#aab2bc')


def B(x0, y0, z0, x1, y1, z1, tex):
    return {'box': [x0, y0, z0, x1, y1, z1], 'tex': tex}


def flat(colour):
    return Grid('a').tex({'a': colour})


def lit(colour, on):
    return flat(colour if on else mix(colour, '#12161c', 0.68))


def look(parts, ports=None, view='front', **tex):
    """The definition: these parts, their terminals, and a picture of the front (or the top) for the inventory."""
    tex = {
        **{k: MATERIALS[k] for k in ('steel', 'slate', 'dark', 'copper', 'brass')},
        'black': BLACK,
        'white': WHITE,
        'chrome': CHROME,
        **tex,
    }
    used = set()
    for p in parts:
        used.update([p['tex']] if isinstance(p['tex'], str) else p['tex'].values())
    tex = {k: v for k, v in tex.items() if k in used}
    if ports:
        tex.update(kit.TERMINALS)
    first = next(iter(tex))
    return dict(
        texture={**tex, 'side': tex.get('side', tex[first]), 'top': kit.portrait(parts, tex, view)},
        parts=[*parts, *(kit.pin(ports, parts) if ports else ())],
    )


# ===================== Lab 4: heating =====================
def furnace(on):
    """A cast-iron stove on four feet: a firebox with bars across it, an ash drawer, a lid and a flue."""
    f = Grid('k')  # the back of the firebox: flames, or cold ash and a log
    if on:
        for y, r in enumerate(
            [
                '....r.....',
                '..r.rr..r.',
                '..rrorr.r.',
                '.rroorrrr.',
                '.rooooror.',
                'rooyyoooor',
                'royyyyoyor',
                'ooyyyyyyoo',
            ],
            start=4,
        ):
            for x, c in enumerate(r):
                if c != '.':
                    f.px(3 + x, y, c)
    else:
        f.rect(4, 10, 11, 11, 'l')
        f.rect(5, 10, 10, 10, 'L')
    d = Grid('b')
    d.rect(3, 12, 12, 12, 'e')
    d.rect(3, 13, 12, 13, 'b')
    d.rect(6, 13, 9, 13, 'q')
    return look(
        [
            *[B(x, 0, z, x + 2, 2, z + 2, 'black') for x in (2, 12) for z in (4, 12)],
            # drawer, sides
            B(1, 2, 3, 15, 4, 15, {'side': 'black', 'z': 'drawer'}),
            B(1, 4, 3, 3, 13, 15, 'black'),
            B(13, 4, 3, 15, 13, 15, 'black'),
            # firebox, and over it
            B(3, 4, 8, 13, 13, 15, {'side': 'black', 'z': 'fire'}),
            B(3, 11, 3, 13, 13, 8, 'black'),
            B(3, 10, 3, 4, 11, 4, 'black'),
            B(12, 10, 3, 13, 11, 4, 'black'),  # an arch
            *[B(x, 4, 3, x + 1, 11, 4, 'chrome') for x in (5, 10)],
            B(3, 6, 3, 13, 7, 4, 'chrome'),  # bars
            B(4, 4, 5, 12, 5, 8, 'coals'),
            B(13, 11, 2, 14, 12, 3, 'led'),
            B(0, 13, 2, 16, 14, 16, 'steel'),
            B(5, 14, 9, 11, 15, 15, 'black'),
            B(6, 15, 10, 10, 16, 14, 'black'),
        ],
        'in',
        fire=f.tex(
            {
                'k': '#14100f' if not on else '#3a1410',
                'r': '#e0431f',
                'o': '#ff8a2a',
                'y': '#ffe27a',
                'l': '#4a3626',
                'L': '#6a4a2c',
            }
        ),
        led=kit.power_light(on),
        drawer=d.tex({'b': '#2c2f35', 'e': '#17191d', 'q': kit.BRASS}),
        coals=metal('#ff7a22', '#ffd35a', '#c23a18') if on else metal('#4b4744', '#625d59', '#353230'),
    )


def heater(on):
    """An electric heater: three bars in front of a polished reflector, behind a wire guard."""
    r = Grid('m')
    for y in (4, 7, 10):
        r.rect(3, y - 1, 12, y - 1, 'M')
        r.rect(3, y, 12, y, 'g')
        r.rect(3, y + 1, 12, y + 1, 'h')
    c = Grid('w')
    c.rect(3, 13, 12, 13, 'w')
    c.px(12, 13, 'l')
    c.rect(3, 13, 4, 13, 'k')
    refl = (
        {'m': '#aab2bc', 'M': '#c9d0d7', 'g': '#aab2bc', 'h': '#8d959f'}
        if not on
        else {'m': '#d89a78', 'M': '#ffb27a', 'g': '#ff9a5a', 'h': '#e8743a'}
    )
    return look(
        [
            B(2, 0, 3, 4, 1, 14, 'black'),
            B(12, 0, 3, 14, 1, 14, 'black'),
            B(1, 1, 9, 15, 14, 12, {'side': 'white', 'z': 'white'}),
            B(3, 4, 8, 13, 13, 9, {'side': 'reflector', 'z': 'reflector'}),
            B(1, 1, 5, 15, 4, 9, {'side': 'white', 'z': 'controls'}),
            B(1, 13, 5, 15, 14, 9, 'white'),
            B(1, 4, 5, 3, 13, 9, 'white'),
            B(13, 4, 5, 15, 13, 9, 'white'),
            *[B(3, y, 7, 13, y + 1, 8, 'bar') for y in (5, 8, 11)],
            *[B(x, 4, 5, x + 1, 13, 6, 'chrome') for x in (5, 8, 11)],
            B(5, 14, 8, 6, 16, 9, 'black'),
            B(10, 14, 8, 11, 16, 9, 'black'),
            B(5, 15, 8, 11, 16, 9, 'black'),
        ],
        'in',
        reflector=r.tex(refl),
        bar=metal('#ff6a2d', '#ffe08a', '#ff8a3a') if on else metal('#6b5a52', '#7d6a60', '#57483f'),
        controls=c.tex({'w': '#d9dde1', 'l': kit.GREEN if on else kit.AMBER, 'k': '#2a2f37'}, {'l': '#5b5348'}),
    )


def vents(on):
    """A louvred window: slats that close flat, or swing level to let the air through, and the little motor that moves
    them.
    """
    slats = (
        [B(2, y, 3, 14, y + 1, 13, 'slat') for y in (3, 7, 11)]
        if on
        else [p for y in (2, 6, 10) for p in (B(2, y, 7, 14, y + 3, 8, 'slat'), B(2, y + 3, 8, 14, y + 4, 9, 'shade'))]
    )
    return look(
        [
            B(0, 0, 5, 16, 2, 11, 'white'),
            B(0, 14, 5, 16, 16, 11, 'white'),
            B(0, 2, 5, 2, 14, 11, 'white'),
            B(14, 2, 5, 16, 14, 11, 'white'),
            *slats,
            B(13, 2, 5, 14, 14, 6, 'chrome'),
            B(11, 0, 3, 15, 3, 5, 'black'),
            B(12, 1, 2, 13, 2, 3, 'led'),
        ],
        'in',
        slat=metal('#b3bac3', '#c3c9d1', '#a2a9b3'),
        shade=metal('#8d959f', '#9ea6b0', '#7d858f'),
        led=kit.power_light(on),
    )


# ===================== Lab 2: water =====================
def pump(on):
    """An electric pump: a round casing in front, where the water goes in and out, and a finned motor behind it. An
    arrow shows the way it flows.
    """
    fins, top = Grid('a'), Grid('a')
    for z in range(0, 16, 2):
        fins.rect(z, 0, z, 15, 'd')
        top.rect(0, z, 15, z, 'd')
    a = Grid('c')
    a.arrow('w', 2)
    a.rect(7, 5, 8, 6, 'w')
    cap = {'side': 'casing', 'top': 'arrow'}
    return [
        B(3, 0, 3, 13, 1, 14, 'black'),
        B(4, 2, 2, 12, 12, 7, cap),
        B(3, 3, 2, 13, 11, 7, cap),
        B(5, 1, 3, 11, 2, 6, 'casing'),
        B(4, 3, 7, 12, 11, 14, {'side': 'fins', 'z': 'casing', 'top': 'ribs'}),
        B(5, 1, 9, 11, 3, 13, 'black'),
        B(6, 11, 9, 10, 13, 13, 'black'),
        B(7, 13, 10, 9, 14, 12, 'led'),
        B(6, 6, 1, 10, 10, 2, 'steel'),
        B(6, 6, 14, 10, 10, 15, 'steel'),
        *flanges('front', 'back'),
    ], dict(
        black=BLACK,
        steel=MATERIALS['steel'],
        port=port(),
        casing=metal('#2f6f9e', '#4287b8', '#255a82'),
        arrow=a.tex({'c': '#2f6f9e', 'w': '#f0f4f8'}),
        fins=fins.tex({'a': '#59616d', 'd': '#3c434d'}),
        ribs=top.tex({'a': '#59616d', 'd': '#3c434d'}),
        led=kit.power_light(on),
    )


# what each place's valve and
PLACES = {
    'house': metal('#c8372d', '#e5594e', '#9c2820'),
    'garden': metal('#3f9a4c', '#5cbb69', '#2f7539'),
    # gauge are painted
    'barrel': metal('#dba02c', '#f2c052', '#b07e1c'),
    'lake': metal('#2f74c0', '#4f93dc', '#245a96'),
}


def flanges(*sides):
    """Where a pipe bolts on: a steel ring round a hole, in the middle of a side."""
    at = {'front': (4, 4, 0, 12, 12, 1), 'back': (4, 4, 15, 12, 12, 16)}
    return [B(*at[s], {'side': 'steel', 'z': 'port'}) for s in sides]


def port():
    t = Grid('a')
    t.rect(4, 3, 11, 3, 'l')
    t.rect(4, 4, 11, 4, 'l')
    t.rect(4, 11, 11, 11, 'd')
    t.rect(6, 6, 9, 9, 'k')
    t.rect(6, 6, 9, 6, 'K')
    for x in (4, 11):
        for y in (4, 11):
            t.px(x, y, 'b')
    return t.tex({'a': kit.STEEL, 'l': kit.STEEL_HI, 'd': kit.STEEL_LO, 'k': '#14181e', 'K': '#07090c', 'b': '#59616d'})


def round_(r, y0, y1, tex, **kw):
    """A round block of radius r, stepped at the corners."""
    a, b = 8 - r, 8 + r
    return [
        {**B(a, y0, a + 2, b, y1, b - 2, tex), **kw},
        {**B(a + 1, y0, a + 1, b - 1, y1, b - 1, tex), **kw},
        {**B(a + 2, y0, a, b - 2, y1, b, tex), **kw},
    ]


def barrel():
    """A rain barrel, open at the top, with a pipe's flange near its foot for the water to go out."""
    return [
        *round_(6, 0, 2, 'wood'),
        *round_(7, 2, 13, {'side': 'wall', 'top': 'wood'}),
        *round_(6, 13, 15, {'side': 'wood', 'top': 'water'}),
        B(5, 5, 1, 11, 11, 2, 'steel'),
        *flanges('front'),
    ]


def tank():
    """A glass tank in a steel frame, with a flange at the front and at the back. Stacked, they make one tall tank."""
    return [
        *round_(7, 0, 16, {'side': 'wall', 'top': 'lid'}),
        *round_(8, 0, 2, 'black', only='bottom'),
        *round_(8, 14, 16, {'side': 'steel', 'top': 'lid'}, only='top'),
        *[{**p, 'only': 'bottom'} for p in flanges('front', 'back')],
    ]


def valve(place, on):
    """A gate valve: a brass body between flanges, and a handwheel painted for the place the pipe goes to. Opening it
    winds the wheel up its screw.
    """
    y = 15 if on else 12
    wheel = [
        B(5, y, 2, 11, y + 1, 3, 'wheel'),
        B(5, y, 13, 11, y + 1, 14, 'wheel'),
        B(2, y, 5, 3, y + 1, 11, 'wheel'),
        B(13, y, 5, 14, y + 1, 11, 'wheel'),
        *[B(x, y, z, x + 2, y + 1, z + 2, 'wheel') for x in (3, 11) for z in (3, 11)],
        B(7, y, 3, 9, y + 1, 13, 'wheel'),
        B(3, y, 7, 7, y + 1, 9, 'wheel'),
        B(9, y, 7, 13, y + 1, 9, 'wheel'),
    ]
    screw = Grid('a')
    for r in range(0, 16, 2):
        screw.rect(0, r, 15, r, 'b')
    return [
        {**kit.FOOT, 'tex': 'black'},
        B(6, 1, 6, 10, 4, 10, 'black'),
        B(4, 5, 5, 12, 10, 11, 'brass'),
        B(5, 5, 4, 11, 10, 12, 'brass'),
        B(5, 4, 5, 11, 11, 11, 'brass'),
        B(6, 6, 1, 10, 10, 15, 'brass'),
        *flanges('front', 'back'),  # the pipe goes straight through
        B(6, 11, 6, 10, 12, 10, 'brass'),
        *([B(7, 12, 7, 9, 15, 9, 'screw')] if on else []),
        *wheel,
        *([] if on else [B(7, 13, 7, 9, 14, 9, 'chrome')]),
        B(3, 1, 3, 5, 3, 5, 'led'),
        B(11, 1, 11, 13, 3, 13, 'led'),
    ], dict(
        black=BLACK,
        chrome=CHROME,
        port=port(),
        steel=MATERIALS['steel'],
        brass=MATERIALS['brass'],
        wheel=PLACES[place],
        screw=screw.tex({'a': '#d3d9df', 'b': '#8d959f'}),
        led=lit(kit.GREEN, True) if on else lit(kit.RED, True),
    )


def water_filter():
    """A water filter: a clear bowl with a pleated cartridge in it, screwed into a blue head."""
    c = Grid('g')
    for x in range(6, 10):
        c.rect(x, 4, x, 12, 'w' if x % 2 else 'W')
    c.rect(5, 11, 10, 13, 'm')
    c.rect(6, 9, 9, 10, 'n')
    c.rect(5, 4, 5, 13, 'h')
    return [
        B(4, 0, 4, 12, 1, 12, 'black'),
        B(5, 1, 5, 11, 12, 11, {'side': 'bowl', 'top': 'blue'}),
        B(4, 12, 4, 12, 15, 12, 'blue'),
        B(3, 11, 3, 13, 13, 13, 'blue'),
        B(7, 15, 7, 9, 16, 9, 'brass'),
        B(6, 6, 1, 10, 10, 15, 'steel'),
        *flanges('front', 'back'),
    ], dict(
        black=BLACK,
        brass=MATERIALS['brass'],
        steel=MATERIALS['steel'],
        port=port(),
        blue=metal('#2f5fa8', '#4478c4', '#254c88'),
        bowl=c.tex({'g': '#a9cfe2', 'w': '#f4f1e6', 'W': '#d6d0bd', 'm': '#8a6440', 'n': '#c2a880', 'h': '#e6f5fc'}),
    )


# ===================== Lab 6: fishing =====================
def arm(on):
    """A small robot arm: a turntable, a shoulder and an elbow. It swings its rod forward to cast."""
    if on:
        boom = [B(7, 9, 4, 9, 11, 7, 'yellow'), B(6, 10, 2, 10, 13, 5, 'black'), B(7, 11, 0, 9, 12, 2, 'chrome')]
    else:
        boom = [B(7, 10, 7, 9, 13, 9, 'yellow'), B(6, 12, 8, 10, 15, 11, 'black'), B(7, 14, 11, 9, 15, 16, 'chrome')]
    return look(
        [
            B(2, 0, 2, 14, 2, 14, 'black'),
            B(4, 2, 4, 12, 4, 12, 'yellow'),
            B(5, 4, 6, 7, 10, 10, 'yellow'),
            B(9, 4, 6, 11, 10, 10, 'yellow'),
            B(4, 7, 7, 12, 9, 9, 'chrome'),
            B(7, 5, 7, 9, 10, 9, 'black'),
            *boom,
            B(11, 4, 11, 12, 5, 12, 'led'),
        ],
        'in',
        yellow=YELLOW,
        led=kit.power_light(on),
    )


def reel(on):
    """A winch: a drum of line between two round cheeks, with a crank and a motor."""
    line = Grid('a')
    for x in range(0, 16, 2):
        line.rect(x, 0, x, 15, 'b')
    cheek = lambda x: [
        B(x, 3, 5, x + 1, 13, 11, 'chrome'),
        B(x, 5, 3, x + 1, 11, 13, 'chrome'),
        B(x, 4, 4, x + 1, 12, 12, 'chrome'),
    ]
    return look(
        [
            B(1, 0, 3, 15, 1, 13, 'black'),
            B(1, 1, 6, 2, 9, 10, 'black'),
            B(12, 1, 6, 13, 9, 10, 'black'),
            *cheek(2),
            *cheek(11),
            B(3, 5, 6, 11, 11, 10, 'line'),
            B(3, 6, 5, 11, 10, 11, 'line'),
            B(13, 7, 7, 15, 9, 9, 'brass'),
            B(14, 9 if on else 3, 7, 15, 13 if on else 7, 9, 'brass'),
            B(4, 1, 11, 10, 4, 15, 'motor'),
            B(8, 4, 13, 9, 5, 14, 'led'),
        ],
        'in',
        line=line.tex({'a': '#e8e2cf' if on else '#c9c2ad', 'b': '#bdb59d' if on else '#a39c87'}),
        motor=metal('#2b4f8a', '#3a64a8', '#20406f'),
        led=kit.power_light(on),
    )


def chute(on):
    """A hopper: wide at the top, narrow at the bottom, on four legs, with a flap that drops open."""
    ring = lambda a, b, y0, y1, t: [
        B(a, y0, a, b, y1, a + 1, t),
        B(a, y0, b - 1, b, y1, b, t),
        B(a, y0, a + 1, a + 1, y1, b - 1, t),
        B(b - 1, y0, a + 1, b, y1, b - 1, t),
    ]
    flap = [B(6, 4, 2, 10, 5, 6, 'flap')] if on else [B(6, 4, 5, 10, 8, 6, 'flap')]
    return look(
        [
            *[B(x, 0, z, x + 1, 10, z + 1, 'dark') for x in (2, 13) for z in (2, 13)],
            *ring(1, 15, 13, 16, 'chrome'),
            *ring(2, 14, 10, 13, 'chrome'),
            *ring(4, 12, 8, 10, 'chrome'),
            B(5, 4, 6, 6, 8, 11, 'chrome'),
            B(10, 4, 6, 11, 8, 11, 'chrome'),
            B(5, 4, 10, 11, 8, 11, 'chrome'),
            B(6, 3, 6, 10, 4, 11, 'chrome'),
            B(6, 4, 8, 10, 8, 10, 'hole'),
            *flap,
            B(11, 5, 6, 13, 8, 9, 'black'),
            B(12, 6, 5, 13, 7, 6, 'led'),
        ],
        'in',
        flap=YELLOW,
        hole=flat('#14181e'),
        led=kit.power_light(on),
    )


def cutter(on):
    """A guillotine for the line: a blade that drops between two posts onto a block."""
    y = 4 if on else 9
    return look(
        [
            B(2, 0, 4, 14, 2, 12, 'black'),
            B(3, 2, 6, 5, 15, 10, 'steel'),
            B(11, 2, 6, 13, 15, 10, 'steel'),
            B(3, 14, 5, 13, 16, 11, 'red'),
            B(5, 2, 6, 11, 4, 10, 'wood'),
            B(5, y, 7, 11, y + 3, 9, 'blade'),
            B(5, y - 1, 7, 9, y, 9, 'edge') if not on else B(5, y, 7, 11, y + 1, 9, 'edge'),
            B(5, y + 3, 7, 11, y + 4, 9, 'red'),
            B(7, y + 4, 7, 9, 14, 9, 'chrome'),
            B(13, 2, 7, 15, 5, 9, 'black'),
            B(14, 5, 7, 15, 6, 8, 'led'),
        ],
        'in',
        red=metal('#b3352c', '#cf5046', '#8a2620'),
        wood=WOOD,
        blade=BLADE,
        edge=flat('#f7fafc'),
        led=kit.power_light(on, kit.RED),
    )


def bait_box():
    """A tackle box with its lid up, and worms in it."""
    soil = Grid('u')
    for x, y in ((4, 6), (9, 10), (12, 7), (6, 11), (10, 5)):
        soil.px(x, y, 'U')
    for pts in (
        ((4, 8), (5, 8), (6, 7), (7, 7), (8, 8)),
        ((9, 6), (10, 6), (11, 7), (11, 8)),
        ((8, 10), (9, 9), (10, 9), (11, 10), (12, 10)),
    ):
        for x, y in pts:
            soil.px(x, y, 'p')
    return look(
        [
            B(2, 0, 4, 14, 5, 5, 'green'),
            B(2, 0, 11, 14, 5, 12, 'green'),
            B(2, 0, 5, 3, 5, 11, 'green'),
            B(13, 0, 5, 14, 5, 11, 'green'),
            B(3, 0, 5, 13, 4, 11, 'soil'),
            B(2, 5, 12, 14, 11, 13, 'green'),
            B(3, 4, 12, 5, 6, 14, 'chrome'),
            B(11, 4, 12, 13, 6, 14, 'chrome'),
            B(7, 3, 3, 9, 5, 4, 'brass'),
        ],
        'out',
        view='top',
        green=metal('#3f7a4a', '#549360', '#2f5f39'),
        soil=soil.tex({'u': '#5a3d26', 'U': '#7a5636', 'p': '#f08aa8'}),
    )


def fish_store():
    """A cool box full of ice, with a fish on top."""
    ice = Grid('a')
    for x, y in ((3, 4), (6, 11), (11, 5), (12, 10), (8, 4), (4, 9)):
        ice.rect(x, y, x + 1, y, 'w')
    for y, r in enumerate(['..bbbb...b', '.bbbbbb.bb', 'bkbbbbbbb.', '.BBBBBB.bb', '..BBBB...b'], start=6):
        for x, c in enumerate(r):
            if c != '.':
                ice.px(3 + x, y, c)
    return look(
        [
            B(1, 0, 2, 15, 8, 3, 'blue'),
            B(1, 0, 13, 15, 8, 14, 'blue'),
            B(1, 0, 3, 2, 8, 13, 'blue'),
            B(14, 0, 3, 15, 8, 13, 'blue'),
            B(2, 0, 3, 14, 7, 13, 'ice'),
            B(1, 8, 2, 15, 9, 3, 'white'),
            B(1, 8, 13, 15, 9, 14, 'white'),
            B(1, 8, 3, 2, 9, 13, 'white'),
            B(14, 8, 3, 15, 9, 13, 'white'),
        ],
        'out',
        view='top',
        blue=metal('#2f6fb0', '#4a88c6', '#255a90'),
        ice=ice.tex({'a': '#bfe0ef', 'w': '#ffffff', 'b': '#7f95a8', 'B': '#c9d6df', 'k': '#14181e'}),
    )


def line_sensor(out):
    """A rod guide: the line runs through its ring, and a counter wheel underneath feels it. The sleeve is copper for
    the line being out, silver for in.
    """
    ring = [
        B(5, 13, 7, 11, 14, 9, 'chrome'),
        B(5, 8, 7, 11, 9, 9, 'chrome'),
        B(4, 9, 7, 5, 13, 9, 'chrome'),
        B(11, 9, 7, 12, 13, 9, 'chrome'),
    ]
    return look(
        [
            kit.FOOT,
            B(4, 1, 5, 12, 4, 11, 'black'),
            B(7, 4, 7, 9, 8, 9, 'sleeve'),
            *ring,
            B(8, 11, 0 if out else 6, 9, 12, 16, 'line'),
            B(9, 4, 6, 11, 5, 8, 'brass'),
        ],
        'out',
        sleeve=flat(kit.OUT if out else kit.IN),
        line=flat('#f3ecd8'),
    )


def float_sensor():
    """A red and white float bobbing in a dish of water."""
    return look(
        [
            B(2, 0, 2, 14, 2, 14, 'slate'),
            B(3, 2, 3, 13, 3, 13, 'water'),
            B(6, 3, 6, 10, 5, 10, 'white'),
            B(5, 4, 6, 11, 6, 10, 'white'),
            B(6, 4, 5, 10, 6, 11, 'white'),
            B(5, 6, 6, 11, 8, 10, 'red'),
            B(6, 6, 5, 10, 8, 11, 'red'),
            B(6, 8, 6, 10, 9, 10, 'red'),
            B(7, 9, 7, 9, 12, 9, 'black'),
        ],
        'out',
        water=metal('#3b76c8', '#6fa6e6', '#3267b2'),
        red=metal('#d2453b', '#ec6e62', '#a9342c'),
    )


def hook_sensor():
    """A fish hook hanging from a small gallows with a spring scale."""
    return look(
        [
            kit.FOOT,
            B(3, 1, 7, 5, 16, 9, 'steel'),
            B(5, 14, 7, 11, 16, 9, 'steel'),
            B(8, 11, 6, 11, 14, 10, 'white'),
            B(9, 9, 7, 10, 11, 8, 'chrome'),
            B(9, 4, 7, 10, 9, 8, 'hook'),
            B(7, 3, 7, 10, 4, 8, 'hook'),
            B(6, 4, 7, 7, 6, 8, 'hook'),
            B(7, 5, 7, 8, 6, 8, 'hook'),
        ],
        'out',
        hook=flat('#e6ebf0'),
    )


# ===================== the computer, the radio and the Fabricator =====================
def computer():
    """A desktop computer: a drive, a power button, and slots for the air."""
    f = Grid('a')
    f.rect(3, 3, 12, 5, 'k')
    f.rect(4, 4, 9, 4, 'd')
    f.px(11, 4, 'g')
    f.rect(3, 7, 12, 7, 'l')
    f.rect(11, 8, 12, 9, 'w')
    f.px(11, 11, 'g')
    f.px(9, 11, 'y')
    for y in (9, 11, 13):
        f.rect(3, y, 7, y, 'k')
    s = Grid('a')
    for z in (4, 6, 8, 10):
        s.rect(z, 6, z, 11, 'd')
    b = Grid('a')
    b.rect(3, 3, 6, 6, 'k')
    b.rect(4, 4, 5, 5, 'm')
    b.rect(9, 3, 12, 4, 'm')
    b.rect(9, 6, 12, 7, 'm')
    for y in (9, 11, 13):
        b.rect(3, y, 12, y, 'd')
    pal = {
        'a': '#cbc5b4',
        'l': '#dad5c6',
        'd': '#8f8a7b',
        'k': '#2a2f37',
        'g': kit.GREEN,
        'y': kit.AMBER,
        'w': '#eceff1',
        'm': kit.STEEL,
    }
    return look(
        [
            B(2, 0, 2, 14, 1, 15, 'black'),
            B(2, 1, 1, 14, 15, 14, {'side': 'vents', 'z': 'front', 'top': 'beige'}),
            B(3, 2, 14, 13, 14, 15, {'side': 'beige', 'z': 'sockets'}),
        ],
        front=f.tex(pal, {'g': '#4d6b58', 'y': '#7a6a3f'}),
        vents=s.tex(pal),
        sockets=b.tex(pal),
        beige=BEIGE,
    )


def screen():
    """A monitor on a stand."""
    f = Grid('B')
    for y, r in enumerate(
        [
            'g..........g',
            '.gg.gggg....',
            '............',
            '.gggg.gg.gg.',
            '.gg.ggg.....',
            '............',
            '.g..........',
        ],
        start=3,
    ):
        for x, c in enumerate(r):
            if c == 'g' and y > 3:
                f.px(2 + x, y, 'g')
    f.rect(2, 2, 4, 2, 'h')
    f.px(2, 3, 'h')
    b = Grid('a')
    for y in (4, 6, 8):
        b.rect(5, y, 10, y, 'k')
    return look(
        [
            B(3, 0, 5, 13, 1, 13, 'black'),
            B(7, 1, 8, 9, 5, 10, 'black'),
            B(1, 5, 6, 15, 14, 8, 'glass'),
            B(0, 4, 5, 16, 6, 9, 'black'),
            B(0, 14, 5, 16, 16, 9, 'black'),
            B(0, 6, 5, 1, 14, 9, 'black'),
            B(15, 6, 5, 16, 14, 9, 'black'),
            B(1, 5, 8, 15, 15, 11, {'side': 'black', 'z': 'back'}),
            B(2, 5, 4, 3, 6, 5, 'led'),
        ],
        glass=f.tex({'B': '#12281f', 'g': '#5fe08a', 'h': '#2f5a47'}, {'B': '#0d1013', 'g': '#0d1013', 'h': '#2b3138'}),
        back=b.tex({'a': '#2c2f35', 'k': '#17191d'}),
        led=Grid('a').tex({'a': kit.GREEN}, {'a': '#26302a'}),
    )


def keyboard():
    """A keyboard, with rows of keys and a long space bar."""
    k = Grid('b')
    for i, y in enumerate((5, 7, 9)):
        for x in range(2 + i % 2, 14, 2):
            k.px(x, y, 'w')
    k.rect(5, 11, 10, 11, 'w')
    k.rect(2, 11, 3, 11, 'g')
    k.rect(12, 11, 13, 11, 'r')
    return look(
        [B(1, 0, 4, 15, 1, 13, 'black'), B(1, 1, 4, 15, 2, 13, {'side': 'black', 'top': 'keys'})],
        view='top',
        keys=k.tex({'b': '#2c2f35', 'w': '#dfe3e7', 'g': '#7d858f', 'r': '#cf5046'}),
    )


def radio():
    """A portable radio: a speaker, a tuning window, two knobs, a handle and an aerial."""
    f = Grid('o')
    for y in range(8, 14):
        for x in range(2, 8):
            f.px(x, y, 'k' if (x + y) % 2 else 'K')
    f.rect(9, 8, 13, 9, 'w')
    f.rect(9, 8, 13, 8, 'W')
    f.rect(11, 8, 11, 9, 'r')
    return look(
        [
            B(1, 1, 5, 15, 9, 11, {'side': 'body', 'z': 'front'}),
            B(2, 0, 6, 4, 1, 10, 'black'),
            B(12, 0, 6, 14, 1, 10, 'black'),
            B(1, 9, 5, 15, 10, 11, 'chrome'),
            B(3, 3, 4, 4, 5, 5, 'chrome'),
            B(5, 3, 4, 6, 5, 5, 'chrome'),
            B(5, 10, 7, 6, 12, 9, 'black'),
            B(12, 10, 7, 13, 12, 9, 'black'),
            B(5, 12, 7, 13, 13, 9, 'black'),
            B(2, 10, 9, 3, 16, 10, 'chrome'),
        ],
        body=metal('#a8472f', '#bf5c42', '#8a3824'),
        front=f.tex({'o': '#a8472f', 'k': '#2a2f37', 'K': '#59616d', 'w': '#f0dca0', 'W': '#fff1c4', 'r': '#c22f2f'}),
    )


def fabricator():
    """A 3D printer: a bed, where what it made lies (shows, in fabricator.py), a print head on its rail, a reel of
    filament on top and a control panel.
    """
    p = Grid('k')
    p.rect(3, 13, 8, 14, 's')
    p.rect(4, 13, 6, 13, 'g')
    p.px(11, 13, 'y')
    p.px(12, 13, 'r')
    bed = Grid('m')
    for i in range(0, 16, 3):
        bed.rect(i, 0, i, 15, 'l')
        bed.rect(0, i, 15, i, 'l')
    return look(
        [
            B(0, 0, 0, 16, 4, 16, {'side': 'black', 'z': 'panel'}),
            *[B(x, 4, z, x + 2, 14, z + 2, 'chrome') for x in (0, 14) for z in (0, 14)],
            B(0, 14, 0, 16, 16, 2, 'black'),
            B(0, 14, 14, 16, 16, 16, 'black'),
            B(0, 14, 2, 2, 16, 14, 'black'),
            B(14, 14, 2, 16, 16, 14, 'black'),
            B(2, 4, 2, 14, 5, 14, {'side': 'black', 'top': 'bed'}),
            B(2, 11, 8, 14, 12, 9, 'chrome'),
            B(6, 10, 6, 10, 13, 10, 'head'),
            B(7, 9, 7, 9, 10, 9, 'brass'),
            B(5, 13, 6, 6, 16, 10, 'reel'),
            B(10, 13, 6, 11, 16, 10, 'reel'),
            B(6, 13, 7, 10, 15, 9, 'part'),
        ],
        panel=p.tex(
            {'k': '#2c2f35', 's': '#12281f', 'g': '#5fe08a', 'y': kit.AMBER, 'r': kit.RED},
            {'s': '#14171b', 'g': '#14171b', 'y': '#5b4a24', 'r': '#5a2a26'},
        ),
        bed=bed.tex({'m': '#3a4a5a', 'l': '#5a6d80'}),
        part=metal('#e08a3a', '#f5ab62', '#c06f26'),
        head=metal('#b3352c', '#cf5046', '#8a2620'),
        reel=WHITE,
    )


def serial_bus(on):
    """One block of the bus: a black chip on silver legs, half a block high, with a socket on top for the device that
    stands on it (or one in front or behind plugs into its side) and a light that's on when there's one. Blocks
    side by side make one long chip.
    """
    f = Grid('k')
    f.rect(0, 8, 15, 8, 'l')
    f.rect(5, 10, 10, 12, 's')
    f.rect(6, 11, 9, 11, 'd')
    for x in (6, 8):
        f.px(x, 11, 'g')
    t = Grid('k')
    t.rect(0, 2, 15, 2, 'l')
    t.rect(0, 13, 15, 13, 'l')
    t.rect(3, 5, 12, 10, 's')
    t.rect(4, 6, 11, 9, 'd')
    for x in (5, 7, 9):
        t.rect(x, 7, x, 8, 'g')
    pal = {'k': '#2c2f35', 'l': '#3b3f47', 's': '#aab2bc', 'd': '#12161c', 'g': '#e3b448'}
    legs = [
        b
        for x in (1, 5, 9, 13)
        for z, o in ((1, 0), (14, 15))
        for b in (B(x, 3, z, x + 2, 5, z + 1, 'chrome'), B(x, 0, o, x + 2, 5, o + 1, 'chrome'))
    ]
    return {
        **look(
            [
                B(0, 2, 2, 16, 8, 14, {'side': 'black', 'z': 'sock', 'top': 'lid'}),
                *legs,
                *[B(2, 6, z, 4, 7, z + 1, 'led') for z in (1, 14)],
            ],
            sock=f.tex(pal),
            lid=t.tex(pal),
            led=Grid('a').tex({'a': kit.GREEN}, {'a': '#26302a'}) if on else lit(kit.GREEN, False),
        ),
        'half': True,
    }


def disk_drive(full):
    """A floppy disk drive: a slot, with a disk half in it when there is one, an eject button and a light."""
    f = Grid('a')
    f.rect(2, 9, 13, 10, 'k')
    f.rect(3, 9, 12, 9, 'b')
    f.rect(11, 12, 13, 13, 'd')
    f.px(3, 12, 'g')
    return look(
        [B(1, 0, 2, 15, 9, 15, {'side': 'beige', 'z': 'front'}), *([B(4, 6, 0, 12, 7, 2, 'disk')] if full else [])],
        front=f.tex(
            {'a': '#cbc5b4', 'k': '#2a2f37', 'b': '#12161c', 'd': '#8f8a7b', 'g': kit.GREEN if full else kit.AMBER},
            {'g': '#2f3a33'},
        ),
        beige=BEIGE,
        disk=metal('#2f5fa8', '#4c7cc6', '#234a86'),
    )


def disk():
    """A floppy disk: a blue case, a metal shutter and a paper label."""
    t = Grid('.')
    t.rect(2, 1, 13, 14, 'k')
    t.rect(3, 2, 12, 13, 'b')
    t.rect(5, 2, 10, 6, 's')
    t.rect(8, 3, 9, 5, 'k')
    t.rect(4, 9, 11, 13, 'w')
    t.rect(5, 10, 10, 10, 'l')
    t.rect(5, 12, 8, 12, 'l')
    return {
        'pal': {'k': '#12161c', 'b': '#2f5fa8', 's': '#aab2bc', 'w': '#eceff1', 'l': '#8d959f'},
        'rows': [''.join(r) for r in t.g],
    }
