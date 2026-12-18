"""Switches and Lamps: levers, wire and lamps.

Shows: blocks with pixel textures, block rules (on_update), right-click (on_use), recipes, events, saved data,
chat commands, and messages to a panel in the browser (see client.js).
"""
from textures import LAMP_OFF, LAMP_ON, LEVER_OFF, LEVER_ON, WIRE, WIRE_ON

MAX = 15   # signal strength next to an on lever; each wire block carries it one weaker
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def setup(api):
    # ----- blocks -----
    api.blocks.define('lever', display='Lever', texture={'top': LEVER_OFF, 'side': LEVER_OFF, 'bottom': '#6f7680'}, hardness=0.5,
                      on_use=lambda x, y, z, w: w.set_block(x, y, z, 'lever_on'))
    api.blocks.define('lever_on', display='Lever (on)', texture={'top': LEVER_ON, 'side': LEVER_ON, 'bottom': '#6f7680'}, hardness=0.5,
                      drops='lever', on_use=lambda x, y, z, w: w.set_block(x, y, z, 'lever'))

    def signal_at(x, y, z, w):
        """Signal strength arriving at a block from its 6 neighbours."""
        best = 0
        for dx, dy, dz in SIDES:
            n = w.get_block(x + dx, y + dy, z + dz)
            if n == 'switches:lever_on': best = MAX
            elif n == 'switches:wire_on': best = max(best, w.get_meta(x + dx, y + dy, z + dz) - 1)
        return best

    def update_wire(x, y, z, w):   # wire keeps its signal strength in the block's meta value (0-15)
        s = signal_at(x, y, z, w)
        if s > 0: w.set_block(x, y, z, 'wire_on', s)
        else: w.set_block(x, y, z, 'wire', 0)   # no change = nothing happens

    def update_lamp(x, y, z, w):
        w.set_block(x, y, z, 'lamp_on' if signal_at(x, y, z, w) > 0 else 'lamp')

    api.blocks.define('wire', display='Wire', texture=WIRE, hardness=0.2, on_update=update_wire)
    api.blocks.define('wire_on', display='Wire (carrying a signal)', texture=WIRE_ON, hardness=0.2, drops='wire', light=4, on_update=update_wire)
    api.blocks.define('lamp', display='Lamp', texture=LAMP_OFF, hardness=0.3, on_update=update_lamp)
    api.blocks.define('lamp_on', display='Lamp (lit)', texture=LAMP_ON, hardness=0.3, drops='lamp', light=15, on_update=update_lamp)

    # ----- crafting -----
    api.recipes.add(('lever', 1), shape=['s', 'c'], key={'s': 'stick', 'c': 'cobblestone'})
    api.recipes.add(('wire', 8), shapeless=['coal', 'iron_ingot'])
    api.recipes.add(('lamp', 2), shape=['g', 'c', 'g'], key={'g': 'glass', 'c': 'coal'})

    # ----- counting (api.data is saved with the world) -----
    @api.on('block_change')
    def count(e):
        d = api.data
        if e['to'] == 'switches:lever_on': d['flips'] = d.get('flips', 0) + 1
        if e['to'] == 'switches:lamp_on' and e['from'] != 'switches:lamp_on': d['lit'] = d.get('lit', 0) + 1
        if e['from'] == 'switches:lamp_on' and e['to'] != 'switches:lamp_on': d['lit'] = max(0, d.get('lit', 0) - 1)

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
