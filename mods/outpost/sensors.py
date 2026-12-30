"""The outpost's sensors as small models that look like the real instruments: a rain gauge, a pressure gauge on the
filter line, sight-glass level gauges for the tanks, a turbidity probe and a freeze sensor.

models(tx) gives, per sensor, the texture dict (materials) and the parts for api.blocks.define(shape='model')."""

from blocklab import kit


def models(tx):
    G = tx.Grid

    base, pole, brass, steel, black = (kit.MATERIALS[k] for k in ('slate', 'steel', 'brass', 'steel', 'dark'))

    # rain gauge: a clear graduated cylinder with water in the bottom, and a funnel on top
    t = G('g')
    t.rect(0, 10, 15, 15, 'w')
    t.rect(0, 10, 15, 10, 'W')
    for y in range(2, 16, 2):
        t.rect(12, y, 14 if y % 4 == 0 else 13, y, 'k')
    t.rect(2, 0, 3, 15, 'h')
    t.frame('e')
    glass = t.tex({'g': '#cfe3ee', 'w': '#4f8fd8', 'W': '#8cc0f2', 'k': '#5b6b78', 'h': '#f4fbff', 'e': '#9fb4c2'})
    t = G('r')
    for y in range(16):
        for x in range(16):
            d = ((x + 0.5 - 8) ** 2 + (y + 0.5 - 8) ** 2) ** 0.5
            if d < 6.2:
                t.px(x, y, 'i')
            if d < 3.6:
                t.px(x, y, 'j')
            if d < 1.5:
                t.px(x, y, 'k')
    t.frame('e')
    funnel = t.tex({'r': '#c3c9d1', 'i': '#8d959f', 'j': '#5f6670', 'k': '#1d2024', 'e': '#9aa1ab'})

    # pressure gauge: black bezel, white face, green and red bands, a needle in the red when the filter clogs
    t = G('k')  # 8 x 8, where it sits
    for y, r in enumerate(
        ['.gggrrr.', 'gwwwwwwr', 'gnwwwwwr', 'wwnwwwww', 'wwwncwww', 'wwwccwww', 'wwwwwwww', '.wmmmmw.'], start=1
    ):
        for x, c in enumerate(r):
            if c != '.':
                t.px(4 + x, y, c)
    dial = t.tex(
        {'k': '#1f2328', 'w': '#f3f2ec', 'g': '#4fbf6a', 'r': '#d9534f', 'n': '#c22f2f', 'c': '#333840', 'm': '#9aa0a8'}
    )

    # sight glass level gauge: a white scale board, and a glass tube with water and a red float
    t = G('w')
    for y in range(2, 14, 2):
        long = y % 4 == 2
        t.rect(4, y, 5 if long else 4, y, 'k')
        t.rect(10 if long else 11, y, 11, y, 'k')
    scale = t.tex({'w': '#eeece4', 'k': '#2b2f37'})
    t = G('g')
    t.rect(0, 7, 15, 15, 'w')
    t.rect(0, 6, 15, 6, 'r')
    t.rect(7, 0, 7, 5, 'h')
    sight = t.tex({'g': '#c4dcea', 'w': '#3f7fd0', 'r': '#e04a3f', 'h': '#f6fcff'})

    # turbidity probe: a black cylinder with a band of optical windows near its tip, and a cable out the top
    t = G('b')
    t.rect(0, 11, 15, 13, 'o')
    t.rect(3, 11, 4, 13, 'O')
    t.rect(10, 11, 11, 13, 'O')
    t.rect(0, 3, 15, 3, 'y')
    t.rect(2, 0, 2, 15, 'h')
    probe = t.tex({'b': '#262a30', 'o': '#2f6fa8', 'O': '#9fd3ff', 'y': '#e0c64a', 'h': '#3a3f47'})
    t = G('b')
    t.frame('e')
    probe_top = t.tex({'b': '#30343a', 'e': '#1d2024'})

    # freeze sensor: a white weatherproof box with a snowflake label, a steel probe rod, and a frosted tip
    t = G('w')
    t.frame('e')
    t.rect(3, 3, 12, 12, 'l')
    t.rect(7, 4, 8, 11, 's')
    t.rect(4, 7, 11, 8, 's')
    for i in (-2, -1, 1, 2):
        t.px(7 + i, 7 + i, 's')
        t.px(8 - i, 7 + i, 's')
    box = t.tex({'w': '#eef0f2', 'e': '#a9afb7', 'l': '#2f6fa8', 's': '#dff4ff'})
    t = G('w')
    t.frame('e')
    t.rect(6, 6, 9, 9, 'e')
    box_top = t.tex({'w': '#e4e7ea', 'e': '#a9afb7'})
    t = G('f')
    for x, y in ((2, 3), (7, 1), (12, 5), (4, 10), (10, 12), (14, 9), (1, 14)):
        t.px(x, y, 'w')
    frost = t.tex({'f': '#bfe4f7', 'w': '#ffffff'})

    mats = {'base': base, 'pole': pole, 'brass': brass, 'steel': steel, 'black': black}

    rain = (
        {**mats, 'top': tx.icon('rain'), 'glass': glass, 'funnel': funnel},
        [
            {'box': [5, 0, 5, 11, 1, 11], 'tex': 'base'},
            {'box': [7, 1, 7, 9, 6, 9], 'tex': 'pole'},
            {'box': [5, 6, 5, 11, 15, 11], 'tex': {'side': 'glass', 'top': 'funnel'}, 'fit': True},
            {'box': [4, 15, 4, 12, 16, 12], 'tex': {'side': 'steel', 'top': 'funnel'}, 'fit': True},
        ],
    )

    pressure = (
        {**mats, 'top': tx.icon('gauge'), 'dial': dial},
        [
            {'box': [2, 0, 5, 14, 4, 11], 'tex': 'pole'},
            {'box': [1, 0, 4, 3, 5, 12], 'tex': 'steel'},
            {'box': [13, 0, 4, 15, 5, 12], 'tex': 'steel'},
            {'box': [7, 4, 7, 9, 7, 9], 'tex': 'brass'},
            {'box': [4, 7, 7, 12, 15, 9], 'tex': {'z': 'dial', 'side': 'black'}},
        ],
    )

    def level(paint):  # in the colour of its tank's valve
        return (
            {**mats, 'scale': scale, 'sight': sight, 'paint': paint},
            [
                {'box': [4, 0, 4, 12, 1, 12], 'tex': 'base'},
                {'box': [4, 1, 7, 12, 15, 9], 'tex': 'scale'},
                {'box': [3, 1, 6, 4, 15, 10], 'tex': 'paint'},
                {'box': [12, 1, 6, 13, 15, 10], 'tex': 'paint'},
                {'box': [3, 15, 6, 13, 16, 10], 'tex': 'paint'},
                *[{'box': [6, y, z, 10, y + 2, z + 2], 'tex': 'brass'} for y in (1, 13) for z in (5, 9)],
                *[{'box': [7, 3, z, 9, 13, z + 1], 'tex': 'sight'} for z in (5, 10)],
                *[{'box': [7, 3, z, 9, 13, z + 1], 'tex': 'sight'} for z in (6, 9)],
            ],
        )

    turbidity = (
        {**mats, 'top': tx.icon('mud'), 'probe': probe, 'probe_top': probe_top},
        [
            {'box': [4, 0, 4, 14, 1, 12], 'tex': 'base'},
            {'box': [12, 1, 7, 14, 12, 9], 'tex': 'pole'},
            {'box': [10, 9, 7, 12, 11, 9], 'tex': 'pole'},
            {
                'box': [6, 2, 6, 10, 12, 10],
                'tex': {'side': 'probe', 'top': 'probe_top', 'bottom': 'probe_top'},
                'fit': True,
            },
            {'box': [7, 12, 7, 9, 16, 9], 'tex': 'black'},
        ],
    )

    ice = (
        {**mats, 'top': tx.icon('ice'), 'box': box, 'box_top': box_top, 'frost': frost},
        [
            {'box': [4, 0, 4, 12, 7, 12], 'tex': {'side': 'box', 'top': 'box_top'}, 'fit': True},
            {'box': [7, 7, 7, 9, 13, 9], 'tex': 'steel'},
            {'box': [6, 13, 6, 10, 16, 10], 'tex': 'frost'},
        ],
    )

    # their pictures in the inventory
    for look, parts in (rain, pressure, turbidity, ice):
        look['top'] = kit.portrait(parts, look)
    return {'rain': rain, 'pressure': pressure, 'level': level, 'turbidity': turbidity, 'ice': ice}
