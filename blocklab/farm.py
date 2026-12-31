"""What a field needs besides water: soil gets tired when the same crop is grown on it over and over, compost makes it
good again, crows come for what's in it unless a scarecrow stands there, and squirrels bury nuts that come up as trees.

What's known of each piece of soil is in Farm.soil, saved with the world: how tired it is, and what grew there last.
"""

import math
import random

TIRED = 3  # harvests of the same crop in a row until the soil is poor
RESTS = {'peas', 'beans', 'clover'}  # these do it good
KEEPS = 9  # blocks from a scarecrow that crows stay away from
CROWS = 45  # seconds between crows, about, near somebody with a field
PECK = 7  # seconds a crow takes
SEES = 6  # how near somebody gets before it flies off
MINUTE = 60 * 20


def add(c):
    """Blocks, items and recipes. c: the Content that's being built (content.py)."""
    from . import kitchen

    for name, disp, col in (('farmland_poor', 'Tired Soil', '#a08c70'), ('farmland_poor_wet', 'Wet Tired Soil', '#6f5d49')):
        c.block(
            name,
            disp,
            {'top': {'pattern': 'farmland', 'color': col}, 'side': 'tile:dirt', 'bottom': 'tile:dirt'},
            hardness=0.6,
            tool='shovel',
            drops=[['dirt', 1, 1, 1]],
            farmland=True,
        )
        c.reg.items[name]['state'] = 'farmland'
    c.item('compost', 'Compost')
    c.reg.items['compost']['iconSpec'] = {'pattern': 'flint', 'color': '#4a3424'}
    greens = [n for n, it in c.reg.items.items() if it.get('plant') or n.endswith('_seeds')]
    greens += ['rotten_food', 'burnt_food', 'plant_fiber', 'apple', 'berries', 'raspberries', 'blueberries', 'nuts', 'egg']
    greens += ['tall_grass', 'fern', 'clover', 'moss', 'vine', 'cabbage', 'lettuce', 'tomato', 'wheat', 'barley', 'oats', 'rye', 'maize', 'pumpkin', 'sugar_beet', 'peas']
    for n in dict.fromkeys(greens):
        if n in c.reg.items:
            c.tag(n, 'scraps')
    c.block(
        'compost_bin',
        'Compost Bin',
        {'top': {'pattern': 'farmland', 'color': '#4a3424'}, 'side': {'pattern': 'vat_side', 'color': '#8a6440'}, 'bottom': 'tile:planks'},
        hardness=1.5,
        tool='axe',
        container=6,
        layout=[{'slots': 3, 'cols': 3}, 'arrow', {'slots': 3, 'cols': 3, 'out': True}],
        cooker={'station': 'compost_bin', 'on': 'compost_bin', 'off': 'compost_bin', 'melts': True, 'auto': True},
    )
    c.recipe('compost_bin', [('scraps', 4)], 'compost', 1, time=20)
    c.shaped(['P P', 'P P', 'SPS'], {'P': 'planks', 'S': 'stick'}, 'compost_bin')
    wood, straw, cloth = 'tile:log_side', {'pattern': 'sheaf', 'color': '#d8b24a'}, '#8c3a28'
    part = lambda *b, t='wood': {'box': list(b), 'tex': t}
    c.reg.define_block(
        'scarecrow',
        display='Scarecrow',
        tex={f: f'scarecrow#{f}' for f in ('top', 'side', 'bottom', 'wood', 'straw', 'cloth', 'head', 'hat')},
        tex_data={'top': '#d8b24a', 'side': '#d8b24a', 'bottom': wood, 'wood': wood, 'straw': '#d8b24a', 'cloth': cloth, 'head': '#c98a3a', 'hat': '#5a4632'},
        hardness=0.6,
        tool='axe',
        transparent=True,
        solid=False,
        facing=True,
        form='parts',
        height=16,
        group=None,
        parts=[
            part(7, 0, 7, 9, 10, 9),
            part(0, 7, 7, 16, 9, 9),
            part(4, 4, 6, 12, 10, 10, t='cloth'),
            part(0, 6, 6, 2, 8, 10, t='straw'),
            part(14, 6, 6, 16, 8, 10, t='straw'),
            part(5, 3, 6, 11, 4, 10, t='straw'),
            part(5, 10, 5, 11, 14, 11, t='head'),
            part(4, 14, 4, 12, 15, 12, t='hat'),
            part(6, 15, 6, 10, 16, 10, t='hat'),
        ],
    )
    c.reg.items['scarecrow']['icon'] = {
        'pal': {'h': '#5a4632', 'f': '#c98a3a', 'k': '#2a1f14', 'c': '#8c3a28', 'C': '#a84a34', 's': '#d8b24a', 'w': '#8a6440'},
        'rows': [
            '......hhhh',
            '......hhhh',
            '....hhhhhhhh',
            '.....ffffff',
            '.....fkffkf',
            '.....ffffff',
            '.....ffkkff',
            '.s..cccccccc..s',
            'sswwccCcccCcwwss',
            '.s..cCcccccc..s',
            '....cccccCcc',
            '....sCccccss',
            '.....s.ww.s',
            '.......ww',
            '.......ww',
            '.......ww',
        ],
    }
    c.shaped([' H ', 'SPS', ' S '], {'H': 'wool', 'S': 'stick', 'P': 'plant_fiber'}, 'scarecrow')


def crop_of(name):
    """('wheat', 3) for wheat_crop_3, or (None, 0)."""
    crop, _, stage = name.partition('_crop_')
    return (crop, int(stage)) if stage.isdigit() else (None, 0)


class Farm:
    def __init__(self, room):
        self.room, self.rng = room, random.Random()
        self.clear()

    def clear(self):
        self.soil, self.buried = {}, []  # 'x,y,z' -> [how tired, the last crop]; [x, y, z, the tick it comes up]

    def load(self, d):
        d = d if isinstance(d, dict) else {}
        self.soil = {k: v for k, v in (d.get('soil') or {}).items() if isinstance(v, list) and len(v) == 2}
        self.buried = [b for b in d.get('buried') or [] if isinstance(b, list) and len(b) == 4]

    def to_json(self):
        return {'soil': self.soil, 'buried': self.buried}

    @property
    def w(self):
        return self.room.world

    def put(self, x, y, z, name):
        self.w.set_block(x, y, z, self.room.registry.B[name])

    # ----- soil -----
    def changed(self, x, y, z, old, new, cause):
        crop, stage = crop_of(old)
        if crop and stage == 3 and not crop_of(new)[0] and cause == 'player':
            k = f'{x},{y - 1},{z}'
            tired, last = self.soil.get(k, [0, None])
            tired = 0 if crop in RESTS else tired + 1 if crop == last or last is None else max(1, tired - 1)
            self.soil[k] = [tired, crop]
            self.look(x, y - 1, z)
        elif old.startswith('farmland') and not new.startswith('farmland'):
            self.soil.pop(f'{x},{y},{z}', None)

    def look(self, x, y, z):
        """Tired soil looks it."""
        name = self.w.block_name(x, y, z)
        if name.startswith('farmland'):
            poor = self.soil.get(f'{x},{y},{z}', [0])[0] >= TIRED
            want = 'farmland' + '_poor' * poor + '_wet' * name.endswith('_wet')
            if want != name:
                self.put(x, y, z, want)

    def compost(self, x, y, z):
        """Somebody spreads compost on soil, on what grows there or round a young tree. Whether it did anything."""
        name = self.w.block_name(x, y, z)
        if self.room.orchard.compost((x, y, z)):
            return True
        if name in ('sapling', 'young_fir'):
            for t in self.w.woods:
                if t.get('k') == 'grow' and t.get('at') == [x, y, z]:
                    t['due'] = self.w.tick_count + (t['due'] - self.w.tick_count) // 2
                    return True
            return False
        crop, stage = crop_of(name)
        soil = (x, y - 1, z) if crop else (x, y, z)
        if not self.w.block_name(*soil).startswith('farmland'):
            return False
        k = ','.join(map(str, soil))
        had = self.soil.get(k, [0, None])
        poor = '_poor' in self.w.block_name(*soil)
        if had[0] <= 0 and not poor and (not crop or stage == 3):
            return False
        self.soil[k] = [0, None]
        self.look(*soil)
        if crop and stage < 3:
            self.put(x, y, z, f'{crop}_crop_{stage + 1}')
        return True

    def message(self, p, m):
        at = m.get('at')
        if not (isinstance(at, list) and len(at) == 3 and all(isinstance(v, int) for v in at)):
            return
        if math.dist(p.pos, at) < 9 and self.compost(*at):
            p.send({'t': 'farm', 'ok': True, 'at': at})
        else:
            p.send({'t': 'toast', 'message': 'Compost goes on tired soil, on growing crops and round young trees'})

    # ----- crows -----
    def scared(self, x, z, y):
        """Whether a scarecrow keeps them off there."""
        want = self.room.registry.B['scarecrow']
        for a in range(x - KEEPS, x + KEEPS + 1):
            for c in range(z - KEEPS, z + KEEPS + 1):
                if any(self.w.get_block(a, b, c) == want for b in range(y - 2, y + 4)):
                    return True
        return False

    def fields(self, p, r=22):
        """Some of the crops round somebody."""
        x, y, z = (int(math.floor(v)) for v in p.pos)
        got = []
        for _ in range(160):
            a, c = x + self.rng.randint(-r, r), z + self.rng.randint(-r, r)
            if (a >> 4, c >> 4) not in self.w.chunks:
                continue
            b = self.w.top_at(a, c)
            if crop_of(self.w.block_name(a, b, c))[0] and self.w.block_name(a, b - 1, c).startswith('farmland'):
                got.append((a, b, c))
        return got

    def send_crow(self, p):
        wild = self.room.wildlife
        for x, y, z in self.fields(p):
            if wild.closest(x + 0.5, z + 0.5)[0] < SEES + 2 or self.scared(x, z, y):
                continue
            t = self.rng.uniform(0, math.tau)
            c = wild.add('crow', x + 0.5 + math.cos(t) * 26, y + 14, z + 0.5 + math.sin(t) * 26)
            c.task = (x, y, z)
            wild.fly(c, (x + 0.5, y + 0.1, z + 0.5))
            return c

    def crow(self, c):
        """What a crow does next (wildlife.py asks)."""
        wild = self.room.wildlife
        at = wild.at(c)
        if not c.task:
            wild.remove(c)
            return
        x, y, z = c.task
        if c.mode == 'fly':
            wild.go(c, 'rest', [at], 0, stay=PECK)
            return
        crop, stage = crop_of(self.w.block_name(x, y, z))
        if crop:
            self.put(x, y, z, 'air')
        self.off(c)

    def off(self, c):
        """Away it flies, for good."""
        x, y, z = self.room.wildlife.at(c)
        c.task, t = None, self.rng.uniform(0, math.tau)
        self.room.wildlife.fly(c, (x + math.cos(t) * 34, y + 16, z + math.sin(t) * 34))

    # ----- squirrels -----
    def nuts(self, x, y, z):
        """A pile of nuts, now and then: a squirrel comes, takes them and buries them somewhere else."""
        wild = self.room.wildlife
        if len(self.buried) >= 40 or not wild.on() or wild.closest(x, z)[0] > 40 or wild.closest(x, z)[0] < 5:
            return
        spots = [(x + dx, z + dz) for dx in range(-6, 7) for dz in range(-6, 7) if 3 < math.hypot(dx, dz) < 7]
        self.rng.shuffle(spots)
        there = next(((a, h, b) for a, b in spots if (h := wild.ground(a, b)) is not None and abs(h - y) < 3 and self.clear_at(a, h, b)), None)
        start = next(((a, h, b) for a, b in spots if (h := wild.step(a, y, b, 1)) is not None), None)
        if not there or not start:
            return
        c = wild.add('squirrel', start[0] + 0.5, start[1], start[2] + 0.5)
        c.errand = [((x, y, z), 2, self.take_nuts), (there, 4, self.bury)]

    def clear_at(self, x, y, z):
        b = self.room.registry.blocks[self.w.get_block(x, y, z)]
        return (b.name == 'air' or b.name == 'tall_grass') and self.w.block_name(x, y - 1, z) == 'grass'

    def take_nuts(self, x, y, z):
        if self.w.block_name(x, y, z) != 'nut_pile':
            return False
        self.put(x, y, z, 'air')
        return True

    def bury(self, x, y, z):
        # (it forgets about half of them, and those come up)
        if self.rng.random() < 0.5:
            self.buried.append([x, y, z, self.w.tick_count + int(self.rng.uniform(3, 8) * MINUTE)])
            self.room.dirty = True
        return True

    # ----- -----
    def tick(self):
        w = self.w
        n = w.tick_count
        if n % 20 == 0 and self.room.wildlife.on() and not self.room.wildlife.dark():
            for p in self.room.players.values():
                if self.rng.random() < 1 / CROWS and not any(c.kind == 'crow' for c in self.room.wildlife.all.values()):
                    self.send_crow(p)
        if n % 100 == 0:
            for b in list(self.buried):
                x, y, z, due = b
                if due <= n and (x >> 4, z >> 4) in w.chunks:
                    self.buried.remove(b)
                    if self.clear_at(x, y, z):
                        self.put(x, y, z, 'sapling')
