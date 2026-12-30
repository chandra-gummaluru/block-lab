"""Switches and Lamps: levers, wire and lamps.

Shows: blocks made of boxes (textures.py), wire that joins up, block rules (on_update), right-click (on_use),
recipes, events, saved data, chat commands, and messages to a panel in the browser (see client.js).
"""

from textures import lamp, lever, wire

MAX = 15  # signal strength next to an on lever; each wire block carries it one weaker
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def setup(api):
    # ----- blocks -----
    # With the circuits mod in the same world, its switch, wire and lamp are the ones on the list, so there aren't two
    # of each
    listed = False if 'circuits' in api._host.mods else None

    # its meta says which way it faces and what it's fixed to
    def flip(to):
        return lambda x, y, z, w: w.set_block(x, y, z, to, w.get_meta(x, y, z))

    for on in (False, True):
        api.blocks.define(
            'lever_on' if on else 'lever',
            display='Lever (on)' if on else 'Lever',
            hardness=0.5,
            drops='lever',
            on_use=flip('lever' if on else 'lever_on'),
            shape='model',
            facing=True,
            mount=True,
            connects=True,
            listed=False if on else listed,
            **lever(on),
        )

    def signal_at(x, y, z, w):
        """Signal strength arriving at a block from its 6 neighbours."""
        best = 0
        for dx, dy, dz in SIDES:
            n = w.get_block(x + dx, y + dy, z + dz)
            if n == 'switches:lever_on':
                best = MAX
            elif n == 'switches:wire_on':
                best = max(best, w.get_meta(x + dx, y + dy, z + dz) - 1)
        return best

    def update_wire(x, y, z, w):  # wire keeps its signal strength in the block's meta value (0-15)
        s = signal_at(x, y, z, w)
        if s > 0:
            w.set_block(x, y, z, 'wire_on', s)
        else:
            w.set_block(x, y, z, 'wire', 0)  # no change = nothing happens

    def update_lamp(x, y, z, w):
        w.set_block(x, y, z, 'lamp_on' if signal_at(x, y, z, w) > 0 else 'lamp', w.get_meta(x, y, z))

    for on in (False, True):
        n = '_on' if on else ''
        api.blocks.define(
            'wire' + n,
            display='Signal wire (carrying a signal)' if on else 'Signal wire',
            hardness=0.2,
            drops='wire',
            on_update=update_wire,
            shape='wire',
            group='signal',
            listed=False if on else listed,
            texture=wire(on),
        )
        api.blocks.define(
            'lamp' + n,
            display='Light bulb (lit)' if on else 'Light bulb',
            hardness=0.3,
            drops='lamp',
            light=15 if on else 0,
            on_update=update_lamp,
            shape='model',
            mount=True,
            connects=True,
            listed=False if on else listed,
            **lamp(on),
        )

    # ----- crafting -----
    api.recipes.add(('lever', 1), shape=['s', 'c'], key={'s': 'stick', 'c': 'cobblestone'})
    api.recipes.add(('wire', 8), shapeless=['coal', 'iron_ingot'])
    api.recipes.add(('lamp', 2), shape=['g', 'c', 'g'], key={'g': 'glass', 'c': 'coal'})

    # ----- counting (api.data is saved with the world) -----
    @api.on('block_change')
    def count(e):
        d = api.data
        if e['to'] == 'switches:lever_on':
            d['flips'] = d.get('flips', 0) + 1
        if e['to'] == 'switches:lamp_on' and e['from'] != 'switches:lamp_on':
            d['lit'] = d.get('lit', 0) + 1
        if e['from'] == 'switches:lamp_on' and e['to'] != 'switches:lamp_on':
            d['lit'] = max(0, d.get('lit', 0) - 1)

    def stats():
        return {'flips': api.data.get('flips', 0), 'lit': api.data.get('lit', 0)}

    @api.command('circuit', 'Lever flips and lamps lit in this world')
    def circuit(args, ctx):
        s = stats()
        return f"Levers flipped {s['flips']} times; {s['lit']} lamps lit right now."

    # the panel in the browser (client.js) asks for the numbers
    @api.net.on('stats?')
    def answer(data, player):
        api.net.send('stats', stats(), to=player)
