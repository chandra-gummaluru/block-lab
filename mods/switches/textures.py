"""What a lever and a lamp look like: boxes in sixteenths of a block, and the materials they're made of (see kit.py
for the materials).
"""

from blocklab.kit import Grid, metal, portrait, MATERIALS

STONE = Grid('a')
for x, y, w in ((0, 0, 6), (7, 0, 8), (0, 5, 9), (10, 5, 5), (0, 10, 4), (5, 10, 10)):
    STONE.rect(x, y, x + w - 1, y + 3, 'b')
    STONE.rect(x, y, x + w - 1, y, 'c')
STONE = STONE.tex({'a': '#5a5c60', 'b': '#7d7f84', 'c': '#95979c'})
WOOD = Grid('a')
for x in (2, 6, 7, 11, 14):
    WOOD.rect(x, 0, x, 15, 'b')
WOOD = WOOD.tex({'a': '#8a6238', 'b': '#744f2b'})
GRIP = metal('#a5774a', '#bb8d5e', '#8a6238')


def lever(on):
    """A wooden handle in a slot in a stone plate. It leans forward when it's on, and back when it's off."""
    z = (lambda a, b: (a, b)) if on else (lambda a, b: (16 - b, 16 - a))
    box = lambda x0, y0, a, x1, y1, b, tex: {'box': [x0, y0, z(a, b)[0], x1, y1, z(a, b)[1]], 'tex': tex}
    parts = [
        {'box': [4, 0, 2, 12, 3, 14], 'tex': 'stone'},
        {'box': [6, 3, 4, 7, 4, 12], 'tex': 'iron'},
        {'box': [9, 3, 4, 10, 4, 12], 'tex': 'iron'},
        {'box': [5, 3, 7, 11, 5, 9], 'tex': 'iron'},
        box(7, 5, 7, 9, 6, 9, 'wood'),
        box(7, 6, 6, 9, 8, 8, 'wood'),
        box(7, 8, 5, 9, 10, 7, 'wood'),
        box(7, 10, 4, 9, 12, 6, 'wood'),
        box(6, 11, 2, 10, 15, 5, 'grip'),
    ]
    tex = {'stone': STONE, 'iron': MATERIALS['dark'], 'wood': WOOD, 'grip': GRIP}
    return dict(
        parts=parts,
        texture={
            **tex,
            'side': STONE,
            'top': portrait(
                [
                    {**p, 'box': [p['box'][2], p['box'][1], p['box'][0], p['box'][5], p['box'][4], p['box'][3]]}
                    for p in parts
                ],
                tex,
            ),
        },
    )


def lamp(on):
    """A light bulb in a brass socket on a wooden block: round glass with a neck, and a filament you can see until it
    glows.
    """
    glass = Grid('g')
    glass.rect(4, 2, 5, 6, 'h')
    if not on:
        glass.rect(6, 7, 6, 15, 'w')
        glass.rect(9, 7, 9, 15, 'w')
        glass.rect(6, 6, 9, 6, 'f')
        glass.px(7, 5, 'f')
        glass.px(8, 7, 'f')
    else:
        glass.rect(5, 3, 10, 9, 'c')
        glass.rect(6, 5, 9, 7, 'h')
    glass = glass.tex(
        {'g': '#ffd766', 'c': '#fff0b0', 'h': '#ffffff', 'w': '#c98a2a', 'f': '#ffffff'}
        if on
        else {'g': '#cfdde2', 'h': '#f4fbfd', 'w': '#a3adb3', 'f': '#b98a4a', 'c': '#cfdde2'}
    )
    parts = [
        {'box': [3, 0, 3, 13, 2, 13], 'tex': 'wood'},
        {'box': [5, 2, 5, 11, 3, 11], 'tex': 'brass'},
        {'box': [6, 3, 6, 10, 6, 10], 'tex': 'thread'},
        {'box': [6, 6, 6, 10, 8, 10], 'tex': {'side': 'glass', 'top': 'cap'}},
        {'box': [5, 8, 4, 11, 14, 12], 'tex': {'side': 'glass', 'top': 'cap'}},
        {'box': [4, 8, 5, 12, 14, 11], 'tex': {'side': 'glass', 'top': 'cap'}},
        {'box': [5, 7, 5, 11, 15, 11], 'tex': {'side': 'glass', 'top': 'cap'}},
        {'box': [6, 15, 6, 10, 16, 10], 'tex': {'side': 'glass', 'top': 'cap'}},
    ]
    thread = Grid('a')
    for y in range(0, 16, 2):
        thread.rect(0, y, 15, y, 'b')
    tex = {
        'wood': WOOD,
        'brass': MATERIALS['brass'],
        'thread': thread.tex({'a': '#c9a24e', 'b': '#8a6a2c'}),
        'glass': glass,
        'cap': metal('#ffe08a', '#fff0b0', '#ffd766') if on else metal('#cfdde2', '#e6f0f3', '#bccdd3'),
    }
    return dict(parts=parts, texture={**tex, 'side': WOOD, 'top': portrait(parts, tex)})


def wire(on):
    """A thin red wire: dull, or glowing."""
    a, b = ('#ff5a3c', '#ffb09a') if on else ('#7a1f16', '#94342a')
    line = Grid('a')
    line.rect(0, 7, 15, 8, 'b')
    plus = Grid('a')
    plus.rect(0, 7, 15, 8, 'b')
    plus.rect(7, 0, 8, 15, 'b')
    return {'top': line.tex({'a': a, 'b': b}), 'side': line.tex({'a': a, 'b': b}), 'bottom': plus.tex({'a': a, 'b': b})}
