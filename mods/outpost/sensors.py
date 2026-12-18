"""The outpost's sensors as small models that look like the real instruments: a rain gauge, a pressure gauge on the
filter line, sight-glass level gauges for the tanks, a turbidity probe and a freeze sensor.

models(tx) gives, per sensor, the texture dict (materials) and the parts for api.blocks.define(shape='model')."""


def models(tx):
    G = tx.Grid

    def metal(base, light, dark, streaks=True):
        t = G('a')
        if streaks:
            for y in range(0, 16, 3):
                for x in range((y * 5) % 7, 16, 7): t.px(x, y, 'l')
            for y in range(1, 16, 4):
                for x in range((y * 3) % 5, 16, 9): t.px(x, y, 'd')
        return t.tex({'a': base, 'l': light, 'd': dark})

    base = metal('#4c525b', '#59606a', '#40454d')
    pole = metal('#8d949e', '#a3aab3', '#7a818b')
    brass = metal('#b8913a', '#d3ad55', '#987530')
    steel = metal('#b9c0c9', '#d5dbe2', '#9ea6b0')
    black = metal('#25282d', '#30343a', '#1d2024')

    # rain gauge: a clear graduated cylinder with water in the bottom, and a funnel on top
    t = G('g')
    t.rect(0, 10, 15, 15, 'w'); t.rect(0, 10, 15, 10, 'W')
    for y in range(2, 16, 2): t.rect(12, y, 14 if y % 4 == 0 else 13, y, 'k')
    t.rect(2, 0, 3, 15, 'h'); t.frame('e')
    glass = t.tex({'g': '#cfe3ee', 'w': '#4f8fd8', 'W': '#8cc0f2', 'k': '#5b6b78', 'h': '#f4fbff', 'e': '#9fb4c2'})
    t = G('r')
    for y in range(16):
        for x in range(16):
            d = ((x + 0.5 - 8) ** 2 + (y + 0.5 - 8) ** 2) ** 0.5
            if d < 6.2: t.px(x, y, 'i')
            if d < 3.6: t.px(x, y, 'j')
            if d < 1.5: t.px(x, y, 'k')
    t.frame('e')
    funnel = t.tex({'r': '#c3c9d1', 'i': '#8d959f', 'j': '#5f6670', 'k': '#1d2024', 'e': '#9aa1ab'})

    # pressure gauge: black bezel, white face, green and red bands, a needle in the red when the filter clogs
    t = G('k')
    for y in range(16):
        for x in range(16):
            dx, dy = x + 0.5 - 8, y + 0.5 - 8
            d = (dx * dx + dy * dy) ** 0.5
            if d < 6.6: t.px(x, y, 'w')
            if 4.6 < d < 6.0 and dy < 1.5: t.px(x, y, 'g' if dx < 1 else 'r')
    for (x, y) in ((8, 8), (7, 8), (6, 7), (5, 6), (4, 5)): t.px(x, y, 'n')
    t.px(7, 7, 'n'); t.rect(7, 7, 8, 8, 'c'); t.rect(6, 11, 9, 11, 'm')
    dial = t.tex({'k': '#1f2328', 'w': '#f3f2ec', 'g': '#4fbf6a', 'r': '#d9534f', 'n': '#c22f2f', 'c': '#333840', 'm': '#9aa0a8'})

    # sight glass level gauge: a white scale board, and a glass tube with water and a red float
    t = G('w'); t.frame('e')
    for y in range(2, 15):
        t.rect(2, y, 4 if y % 4 == 2 else 3, y, 'k') if y % 2 == 0 else None
        if y % 2 == 0: t.rect(11, y, 13 if y % 4 == 2 else 12, y, 'k')
    scale = t.tex({'w': '#eeece4', 'e': '#8d949e', 'k': '#2b2f37'})
    t = G('g'); t.rect(0, 7, 15, 15, 'w'); t.rect(0, 6, 15, 6, 'r'); t.rect(4, 0, 5, 15, 'h'); t.rect(0, 0, 0, 15, 'e'); t.rect(15, 0, 15, 15, 'e')
    sight = t.tex({'g': '#d6e8f1', 'w': '#3f7fd0', 'r': '#e04a3f', 'h': '#f6fcff', 'e': '#9fb4c2'})

    # turbidity probe: a black cylinder with a band of optical windows near its tip, and a cable out the top
    t = G('b'); t.rect(0, 11, 15, 13, 'o'); t.rect(3, 11, 4, 13, 'O'); t.rect(10, 11, 11, 13, 'O'); t.rect(0, 3, 15, 3, 'y'); t.rect(2, 0, 2, 15, 'h')
    probe = t.tex({'b': '#262a30', 'o': '#2f6fa8', 'O': '#9fd3ff', 'y': '#e0c64a', 'h': '#3a3f47'})
    t = G('b'); t.frame('e')
    probe_top = t.tex({'b': '#30343a', 'e': '#1d2024'})

    # freeze sensor: a white weatherproof box with a snowflake label, a steel probe rod, and a frosted tip
    t = G('w'); t.frame('e'); t.rect(3, 3, 12, 12, 'l')
    t.rect(7, 4, 8, 11, 's'); t.rect(4, 7, 11, 8, 's')
    for i in (-2, -1, 1, 2): t.px(7 + i, 7 + i, 's'); t.px(8 - i, 7 + i, 's')
    box = t.tex({'w': '#eef0f2', 'e': '#a9afb7', 'l': '#2f6fa8', 's': '#dff4ff'})
    t = G('w'); t.frame('e'); t.rect(6, 6, 9, 9, 'e')
    box_top = t.tex({'w': '#e4e7ea', 'e': '#a9afb7'})
    t = G('f')
    for (x, y) in ((2, 3), (7, 1), (12, 5), (4, 10), (10, 12), (14, 9), (1, 14)): t.px(x, y, 'w')
    frost = t.tex({'f': '#bfe4f7', 'w': '#ffffff'})

    mats = {'base': base, 'pole': pole, 'brass': brass, 'steel': steel, 'black': black}

    rain = ({**mats, 'top': tx.icon('rain'), 'glass': glass, 'funnel': funnel},
            [{'box': [5, 0, 5, 11, 1, 11], 'tex': 'base'},
             {'box': [7, 1, 7, 9, 6, 9], 'tex': 'pole'},
             {'box': [5, 6, 5, 11, 15, 11], 'tex': {'side': 'glass', 'top': 'funnel'}, 'fit': True},
             {'box': [4, 15, 4, 12, 16, 12], 'tex': {'side': 'steel', 'top': 'funnel'}, 'fit': True}])

    pressure = ({**mats, 'top': tx.icon('gauge'), 'dial': dial},
                [{'box': [2, 0, 5, 14, 4, 11], 'tex': 'pole'},
                 {'box': [1, 0, 4, 3, 5, 12], 'tex': 'steel'},
                 {'box': [13, 0, 4, 15, 5, 12], 'tex': 'steel'},
                 {'box': [7, 4, 7, 9, 7, 9], 'tex': 'brass'},
                 {'box': [4, 7, 7, 12, 15, 9], 'tex': {'z': 'dial', 'side': 'black'}, 'fit': True}])

    level = ({**mats, 'top': tx.icon('gauge'), 'scale': scale, 'sight': sight},
             [{'box': [4, 0, 5, 12, 1, 11], 'tex': 'base'},
              {'box': [3, 1, 9, 13, 16, 11], 'tex': {'z': 'scale', 'side': 'pole'}, 'fit': True},
              {'box': [6, 1, 5, 10, 3, 9], 'tex': 'brass'},
              {'box': [6, 14, 5, 10, 16, 9], 'tex': 'brass'},
              {'box': [7, 3, 6, 9, 14, 8], 'tex': {'side': 'sight', 'top': 'sight'}, 'fit': True}])

    turbidity = ({**mats, 'top': tx.icon('mud'), 'probe': probe, 'probe_top': probe_top},
                 [{'box': [4, 0, 4, 14, 1, 12], 'tex': 'base'},
                  {'box': [12, 1, 7, 14, 12, 9], 'tex': 'pole'},
                  {'box': [10, 9, 7, 12, 11, 9], 'tex': 'pole'},
                  {'box': [6, 2, 6, 10, 12, 10], 'tex': {'side': 'probe', 'top': 'probe_top', 'bottom': 'probe_top'}, 'fit': True},
                  {'box': [7, 12, 7, 9, 16, 9], 'tex': 'black'}])

    ice = ({**mats, 'top': tx.icon('ice'), 'box': box, 'box_top': box_top, 'frost': frost},
           [{'box': [4, 0, 4, 12, 7, 12], 'tex': {'side': 'box', 'top': 'box_top'}, 'fit': True},
            {'box': [7, 7, 7, 9, 13, 9], 'tex': 'steel'},
            {'box': [6, 13, 6, 10, 16, 10], 'tex': 'frost'}])

    return {'rain': rain, 'pressure': pressure, 'level': level, 'turbidity': turbidity, 'ice': ice}
