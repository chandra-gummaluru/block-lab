"""The greenhouse's irrigation: channels that stand on the ground between the beds. Those joined to a tank with water
in it fill up, one after another, and the soil near them stays wet (channel_wet has water in it: see `wet` in
blocks.define). They drink from the tank, a little at a time; when it's empty they run dry, and so do the beds.
"""

from blocklab.kit import Grid

FLAT = ((1, 0), (-1, 0), (0, 1), (0, -1))
SIP = 600 * 20  # ticks that one cup of water lasts
DRY, WET = 'outpost:channel', 'outpost:channel_wet'


def look(wet):
    side = Grid('a')
    for y in (5, 11):
        side.rect(0, y, 15, y, 'd')
    for x in (4, 12):
        side.rect(x, 0, x, 15, 'd')
    icon = Grid('.')
    icon.rect(0, 5, 15, 13, 'a')
    icon.rect(0, 5, 15, 5, 'l')
    icon.rect(0, 13, 15, 13, 'd')
    icon.rect(2, 6, 13, 8, 'w')
    water = Grid('w')
    for y in range(16):
        for x in range(16):
            if (x + 2 * y) % 9 < 2:
                water.rect(x, y, x, y, 'l')
    pal = {'a': '#8f9aa6', 'l': '#b6c0ca', 'd': '#6c7682', 'w': '#3b76c8'}
    return dict(
        texture={k: side.tex(pal) for k in ('top', 'side', 'bottom')}
        | {'icon': icon.tex(pal)}
        | ({'water': water.tex({'w': '#3b76c8', 'l': '#6fa6e6'})} if wet else {})
    )


def setup_irrigation(api, state, tanks):
    cells = lambda: state().setdefault('channels', {})
    for wet in (False, True):
        api.blocks.define(
            'channel_wet' if wet else 'channel',
            display='Irrigation channel',
            hardness=0.6,
            tool='pickaxe',
            shape='trough',
            group='channel',
            drops='channel' if wet else None,
            wet=wet,
            **look(wet),
        )
    api.recipes.add(('outpost:channel', 4), ['p p', 'ppp'], {'p': 'iron_plate'})

    @api.on('block_change')
    def track(e):
        k = f"{e['x']},{e['y']},{e['z']}"
        if e['to'] in (DRY, WET):
            cells()[k] = 1
        elif e['from'] in (DRY, WET):
            cells().pop(k, None)

    def flow(tick):
        """Every second the water gets one channel further, or one dries up."""
        here = {tuple(map(int, k.split(','))) for k in cells()}
        if not here:
            return
        fed, todo, drunk = set(), [], []
        for t in tanks.all():
            if t['kind'] != 'tank' or tanks.level(t) <= 0:
                continue
            mine = [(x + dx, y, z + dz) for x, y, z in t['cells'] for dx, dz in FLAT if (x + dx, y, z + dz) in here]
            if mine:
                drunk.append(t)
                todo += mine
        while todo:
            c = todo.pop()
            if c in fed:
                continue
            fed.add(c)
            x, y, z = c
            todo += [q for dx, dz in FLAT for dy in (0, -1) if (q := (x + dx, y + dy, z + dz)) in here and q not in fed]
        if tick % SIP < 20:
            for t in drunk:
                tanks.fill(t, tanks.level(t) - 1)
        near = lambda c: any(
            api.world.get_block(c[0] + dx, c[1] + dy, c[2] + dz) in (WET, 'outpost:tank')
            for dx, dz in FLAT
            for dy in (0, 1)
        )
        change = [(c, WET) for c in here if c in fed and api.world.get_block(*c) == DRY and near(c)] or [
            (c, DRY) for c in here if c not in fed and api.world.get_block(*c) == WET
        ][:3]
        for c, to in change:
            api.world.set_block(*c, to)

    return flow
