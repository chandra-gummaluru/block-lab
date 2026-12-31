"""A bow, snares, and a rack to dry or smoke meat and fish on, so that it keeps.

A snare catches a rabbit now and then while nobody's near, sooner with bait. The bow is the browser's (web/js/bow.js).
"""

import math
import random

CATCH = 0.1  # how likely every half minute
BAIT = {'carrot', 'berries', 'raspberries', 'blueberries', 'apple', 'nuts', 'lettuce', 'cabbage'}
NEAR, FAR = 7, 60  # blocks: closer than this to somebody nothing comes, and farther off nothing happens
HOMES = {'rabbit': 'raw_meat', 'chicken': 'raw_meat', 'meerkat': None}


def add(c):
    """Blocks, items and recipes. c: the Content that's being built (content.py)."""
    c.item('arrow', 'Arrow')
    c.reg.items['arrow']['icon'] = {
        'pal': {'s': '#8a6440', 'i': '#c8ced6', 'f': '#e8e4da', 'r': '#b8433a'},
        'rows': ['', '............iii.', '............iii.', '...........siii.', '..........s.....', '.........s......', '........s.......', '.......s........', '......s.........', '.....s..........', '..f.s...........', '..fs............', '.frsff..........', '.rr.............', '..r.............', ''],
    }
    c.item('bow', 'Bow', stack=1, maxDur=120)
    c.reg.items['bow']['icon'] = {
        'pal': {'w': '#8a6440', 'l': '#a9814a', 'c': '#e8e4da', 'g': '#5f3921'},
        'rows': ['', '....wwwww.......', '...cllllww......', '...c....llw.....', '...c......lw....', '...c.......lw...', '...c........lw..', '...c........gg..', '...c........gg..', '...c........lw..', '...c.......lw...', '...c......lw....', '...c....llw.....', '...cllllww......', '....wwwww.......', ''],
    }
    c.shaped([' SF', 'S F', ' SF'], {'S': 'stick', 'F': 'plant_fiber'}, 'bow')
    c.shaped(['T', 'S', 'S'], {'T': 'flint', 'S': 'stick'}, 'arrow', 4)
    c.shaped(['T', 'S', 'S'], {'T': 'iron_rod', 'S': 'stick'}, 'arrow', 8)
    wood = 'tile:log_side'
    part = lambda *b, t='wood': {'box': list(b), 'tex': t}

    def block(name, disp, parts, tex, **o):
        data = {'top': '#8a6440', 'side': wood, 'bottom': wood, 'wood': wood, **tex}
        c.reg.define_block(
            name, display=disp, tex={f: f'{name}#{f}' for f in data}, tex_data=data, hardness=0.5, tool='axe', transparent=True, solid=False, facing=True, form='parts', height=16, group=None, parts=parts, **o
        )

    loop = [part(3, 0, 7, 4, 12, 8), part(12, 0, 7, 13, 12, 8), part(3, 11, 7, 13, 12, 8)]
    cord = [part(7, 7, 7, 8, 11, 8, t='cord'), part(5, 2, 7, 6, 7, 8, t='cord'), part(10, 2, 7, 11, 7, 8, t='cord'), part(5, 7, 7, 11, 8, 8, t='cord'), part(5, 1, 7, 11, 2, 8, t='cord')]
    fur = {'cord': '#d8d2bd', 'fur': '#9a8064', 'pale': '#cdbb9f'}
    block('snare', 'Snare', loop + cord, fur)
    block('snare_baited', 'Snare', loop + cord + [part(7, 0, 9, 9, 2, 11, t='bait')], {**fur, 'bait': '#e8802a'}, drops=[['snare', 1, 1, 1]])
    hare = [part(5, 0, 5, 11, 5, 12, t='fur'), part(6, 1, 1, 10, 5, 5, t='fur'), part(6, 5, 3, 7, 8, 4, t='fur'), part(9, 5, 3, 10, 8, 4, t='fur'), part(7, 1, 12, 9, 3, 14, t='pale')]
    block('snare_full', 'Snare', loop + hare, fur, drops=[['snare', 1, 1, 1], ['raw_meat', 1, 1, 1]])
    for n in ('snare_baited', 'snare_full'):
        c.reg.items[n]['state'] = 'snare'
    c.reg.items['snare']['icon'] = {
        'pal': {'w': '#8a6440', 'c': '#d8d2bd'},
        'rows': ['', '.wwwwwwwwwwwwww.', '.w.....cc.....w.', '.w.....cc.....w.', '.w...cccccc...w.', '.w..cc....cc..w.', '.w..c......c..w.', '.w..c......c..w.', '.w..c......c..w.', '.w..cc....cc..w.', '.w...cccccc...w.', '.w............w.', '.w............w.', '.w............w.', '.w............w.', ''],
    }
    c.shaped(['SFS', 'F F'], {'S': 'stick', 'F': 'plant_fiber'}, 'snare')
    c.item('smoked_meat', 'Smoked Meat', food={'food': 7, 'spoil': 40})
    c.item('smoked_fish', 'Smoked Fish', food={'food': 5, 'spoil': 40})
    c.reg.items['smoked_meat']['iconSpec'] = {'pattern': 'meat', 'color': '#6a3322'}
    c.reg.items['smoked_fish']['iconSpec'] = {'pattern': 'cooked_fish', 'color': '#8a5a30'}
    rack = [part(1, 0, 1, 2, 15, 2), part(14, 0, 1, 15, 15, 2), part(1, 0, 14, 2, 15, 15), part(14, 0, 14, 15, 15, 15)]
    rack += [part(1, 14, 2, 2, 15, 14), part(14, 14, 2, 15, 15, 14), *(part(1, 15, z, 15, 16, z + 1) for z in (3, 7, 11))]
    rack += [part(x, 9, z, x + 3, 15, z + 1, t='meat') for x, z in ((3, 3), (9, 3), (6, 7), (3, 11), (10, 11))]
    block(
        'drying_rack',
        'Drying Rack',
        rack,
        {'meat': '#8a4030'},
        container=6,
        layout=[{'slots': 3, 'cols': 3}, 'arrow', {'slots': 3, 'cols': 3, 'out': True}],
        cooker={'station': 'drying_rack', 'on': 'drying_rack', 'off': 'drying_rack', 'melts': True, 'auto': True, 'smoke': True},
    )
    c.reg.items['drying_rack']['icon'] = {
        'pal': {'w': '#8a6440', 'm': '#8a4030', 'd': '#6a3022'},
        'rows': ['', 'wwwwwwwwwwwwwwww', '.w.mm..mm..mm.w.', '.w.mm..mm..mm.w.', '.w.md..md..mm.w.', '.w.mm..mm..md.w.', '.w.mm..md..mm.w.', '.w.md......mm.w.', '.w.........md.w.', '.w............w.', '.w............w.', '.w............w.', '.w............w.', '.w............w.', '.w............w.', ''],
    }
    c.recipe('drying_rack', [('raw_meat', 1)], 'smoked_meat', 1, time=60)
    c.recipe('drying_rack', [('raw_fish', 1)], 'smoked_fish', 1, time=60)
    c.shaped(['SSS', 'SFS', 'S S'], {'S': 'stick', 'F': 'plant_fiber'}, 'drying_rack')


def smoky(world, at):
    """Whether a fire burns under the rack or beside it: then it goes four times as fast."""
    x, y, z = at
    return any(world.block_name(x + a, y - b, z + d) == 'campfire' for a in (-1, 0, 1) for d in (-1, 0, 1) for b in (0, 1, 2))


class Hunting:
    def __init__(self, room):
        self.room, self.rng, self.snares = room, random.Random(), set()

    def clear(self):
        self.snares = set()

    def load(self, d):
        self.snares = {tuple(p) for p in d or [] if isinstance(p, list) and len(p) == 3}

    def to_json(self):
        return [list(p) for p in self.snares]

    def changed(self, x, y, z, old, new):
        if new in ('snare', 'snare_baited'):
            self.snares.add((x, y, z))
        else:
            self.snares.discard((x, y, z))

    def message(self, p, m):
        """Somebody baits a snare, or takes out what's in it."""
        w, at, B = self.room.world, m.get('at'), self.room.registry.B
        if m.get('op') == 'arrow':
            if all(isinstance(m.get(k), list) and len(m[k]) == 3 and all(isinstance(v, (int, float)) for v in m[k]) for k in ('from', 'vel')):
                for q in self.room.players.values():
                    if q.id != p.id:
                        q.send({'t': 'arrow', 'from': m['from'], 'vel': m['vel']})
            return
        if not (isinstance(at, list) and len(at) == 3 and all(isinstance(v, int) for v in at)) or math.dist(p.pos, at) > 9:
            return
        name = w.block_name(*at)
        if name == 'snare_full':
            w.set_block(*at, B['snare'], w.get_meta(*at))
            self.room.drops.put('raw_meat', 1, (at[0] + 0.5, at[1] + 0.4, at[2] + 0.5))
        elif name == 'snare' and m.get('item') in BAIT:
            w.set_block(*at, B['snare_baited'], w.get_meta(*at))
            p.send({'t': 'baited', 'item': m['item']})
        elif name == 'snare':
            p.send({'t': 'toast', 'message': 'Nothing in it yet. Something comes when you\'re away, sooner with a carrot or berries'})

    def lives(self, x, z):
        ch = self.room.world.chunks[(x >> 4, z >> 4)]
        return 'rabbit' in self.room.registry.biomes[ch.biome[(x & 15) + (z & 15) * 16]]['animals']

    def tick(self):
        w = self.room.world
        if w.tick_count % 600 or not self.room.players:
            return
        for x, y, z in list(self.snares):
            if (x >> 4, z >> 4) not in w.chunks or not self.lives(x, z):
                continue
            d = min(math.dist(p.pos, (x, y, z)) for p in self.room.players.values())
            baited = w.block_name(x, y, z) == 'snare_baited'
            if NEAR < d < FAR and self.rng.random() < CATCH * (3 if baited else 1):
                w.set_block(x, y, z, self.room.registry.B['snare_full'], w.get_meta(x, y, z))
