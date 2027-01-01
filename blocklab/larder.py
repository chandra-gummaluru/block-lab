"""Food goes bad, wherever it is. What a player carries ages in their browser (web/js/survival.js); what's in a chest, a barrel or a
cooler ages here, and a cooler makes it slower. How old it is is the slot's 'age', in seconds of being carried.

An ice box needs ice and no electricity: a piece lasts a while, and when the last has melted it's only a box. A refrigerator
(builtin/power) needs electricity instead, and makes a little ice as well. Nothing ages while nobody is in the world, nor in
a course's template.
"""

SPAN = 600  # seconds to one of a food's 'spoil'
EVERY = 100  # ticks between looks
BOX = 1 / 2  # how fast it ages in a chest, next to being carried
COLD = {'ice_box_on': 1 / 6, 'power:fridge_on': 1 / 15}
COOLS = {'ice_chunk': 1200, 'snow_block': 300}  # seconds one of them lasts in an ice box
ICE, ICY = 12, '^(ice_chunk|snow_block)$'  # the ice box's slot for it
FREEZES, TRAY = 300, 18  # seconds a refrigerator takes to make a piece of ice, and the slot that's in
FULL = 8


def add(c):
    """Ice, and the ice box. c: the Content that's being built (content.py)."""
    c.item('ice_chunk', 'Ice')
    c.reg.items['ice_chunk']['icon'] = {
        'pal': {'a': '#a9d4ee', 'l': '#e6f6ff', 'd': '#7fb4d6', 'e': '#5f97bd'},
        'rows': ['', '', '.....aaaaaa.....', '...aalllllaaa...', '..allllllaaaad..', '..alllaaaaaadd..', '..allaaaalaadd..', '..alaaaallaadd..', '..aaaaaalaaddd..', '..aaalaaaaaddd..', '..daallaaaddde..', '..ddaaaaadddee..', '...dddddddee....', '.....eeeee......', '', ''],
    }
    c.reg.blocks[c.reg.B['ice']].drops = [['ice_chunk', 2, 2, 1]]
    wood = 'tile:planks'
    part = lambda *b, t='wood': {'box': list(b), 'tex': t}
    for on in (False, True):
        n = 'ice_box_on' if on else 'ice_box'
        data = {'top': wood, 'side': wood, 'bottom': wood, 'wood': wood, 'zinc': '#b9c2cd', 'dark': '#3a2c1c', 'ice': '#a9d4ee' if on else '#4a4f57'}
        c.reg.define_block(
            n,
            display='Ice Box',
            tex={f: f'{n}#{f}' for f in data},
            tex_data=data,
            hardness=1.5,
            tool='axe',
            transparent=True,
            solid=True,
            facing=True,
            form='parts',
            height=16,
            group=None,
            drops=[['ice_box', 1, 1, 1]],
            container=13,
            layout=[{'slots': 12, 'cols': 6}, 'row', {'slots': 1, 'only': ICY, 'ghost': 'ice_chunk', 'meter': True}],
            parts=[
                part(0, 1, 1, 16, 16, 16), part(1, 0, 2, 3, 1, 4, t='dark'), part(13, 0, 2, 15, 1, 4, t='dark'), part(1, 0, 13, 3, 1, 15, t='dark'), part(13, 0, 13, 15, 1, 15, t='dark'),
                part(1, 2, 0, 15, 9, 1), part(1, 10, 0, 15, 15, 1), part(4, 11, -0.2, 12, 14, 0.2, t='ice'),
                part(12, 5, -0.6, 14, 6, 0, t='zinc'), part(13, 12, -0.6, 14, 13, 0, t='zinc'), part(1, 3, -0.3, 3, 4, 0, t='zinc'), part(1, 7, -0.3, 3, 8, 0, t='zinc'),
            ],
        )
    c.reg.items['ice_box_on']['state'] = 'ice_box'
    c.reg.items['ice_box']['icon'] = {
        'pal': {'w': '#a9814a', 'd': '#7c5c34', 'l': '#c49a5c', 'z': '#b9c2cd', 'i': '#a9d4ee', 'I': '#e6f6ff', 'k': '#3a2c1c'},
        'rows': ['', '.llllllllllllll.', '.wwwwwwwwwwwwwd.', '.wdddddddddddwd.', '.wdwiIiiiiiwzwd.', '.wdwiiiiIiiwzwd.', '.wdwwwwwwwwwwwd.', '.wdddddddddddwd.', '.wzwwwwwwwwwwwd.', '.wdwwwwwwwwwwwd.', '.wdwwwwwwwwzzwd.', '.wzwwwwwwwwwwwd.', '.wdddddddddddwd.', '.dddddddddddddd.', '..kk........kk..', ''],
    }
    c.shaped(['PPP', 'PIP', 'PPP'], {'P': 'planks', 'I': 'iron_plate'}, 'ice_box')


def mix(s, n, age):
    """n more of the same, this old, go onto the stack s: its age is what they come to together."""
    was = s.get('age', 0)
    if was or age:
        s['age'] = round((was * s['count'] + age * n) / (s['count'] + n), 1)
    s['count'] += n


def plain(s):
    """Whether a slot holds nothing special: only how old it is may differ."""
    return not set(s) - {'item', 'count', 'age'}


class Larder:
    def __init__(self, room):
        self.room = room
        self.melt = {}  # a cooler -> seconds its ice, or the ice it's making, has left: saved with the world

    def load(self, d):
        self.melt = {k: float(v) for k, v in (d or {}).items()}

    def name(self, key):
        """The block a box is, also in a part of the world that isn't loaded."""
        w = self.room.world
        x, y, z = map(int, key.split(','))
        if (x >> 4, z >> 4) in w.chunks:
            return w.block_name(x, y, z)
        v = w.edits.get((x >> 4, z >> 4), {}).get((x & 15) + (z & 15) * 16 + y * 256)
        return w.reg.blocks[v & 0xFFFF].name if v is not None else ''

    def paused(self):
        r = self.room
        return not r.players or r.mode != 'survival' or not r.world.settings.get('spoilage') or r.books.course and r.group is None

    def tick(self):
        w = self.room.world
        if w.tick_count % EVERY:
            return
        dt = EVERY / 20
        still = self.paused()
        for key, slots in list(w.boxes.items()):
            name = self.name(key)
            at = tuple(map(int, key.split(',')))
            if not still:
                if name.startswith('ice_box'):
                    self.cool(at, key, name, slots, dt)
                elif name == 'power:fridge_on':
                    self.freeze(at, key, slots, dt)
                self.age(at, w.boxes[key], dt * COLD.get(self.name(key), BOX))
            if name.startswith(('ice_box', 'power:fridge')) and any(p.box == at for p in self.room.players.values()):
                self.show(at)
        for key in [k for k in self.melt if k not in w.boxes]:
            del self.melt[key]

    def age(self, at, slots, dt):
        items, gone = self.room.registry.items, False
        for i, s in enumerate(slots):
            last = s and (items.get(s['item'], {}).get('food') or {}).get('spoil')
            if not last:
                continue
            s['age'] = round(s.get('age', 0) + dt, 2)
            if s['age'] >= last * SPAN:
                slots[i], gone = {'item': 'rotten_food', 'count': s['count']}, True
        if gone:
            self.room.set_box(at, slots=slots)
            self.room.kitchen.changed(at)

    def cool(self, at, key, name, slots, dt):
        """An ice box: its ice melts, and then the next piece."""
        left = self.melt.get(key, 0) - dt
        s = slots[ICE] if len(slots) > ICE else None
        if left <= 0 and s and s['item'] in COOLS:
            left = COOLS[s['item']]
            s['count'] -= 1
            slots[ICE] = s if s['count'] else None
            self.room.set_box(at, slots=slots)
        self.melt[key] = max(0, left)
        self.look(at, name, 'ice_box_on' if left > 0 else 'ice_box')

    def look(self, at, name, want):
        w = self.room.world
        if name != want and (at[0] >> 4, at[2] >> 4) in w.chunks:
            w.set_block(*at, w.reg.B[want], w.get_meta(*at))

    def freeze(self, at, key, slots, dt):
        """A refrigerator makes ice, a piece at a time."""
        slots += [None] * (TRAY + 1 - len(slots))
        s = slots[TRAY]
        if s and (s['item'] != 'ice_chunk' or s['count'] >= FULL):
            return
        left = self.melt.get(key, FREEZES) - dt
        if left <= 0:
            left = FREEZES
            slots[TRAY] = {'item': 'ice_chunk', 'count': (s['count'] if s else 0) + 1}
            self.room.set_box(at, slots=slots)
        self.melt[key] = left

    def show(self, at):
        """What a cooler's window says."""
        key = ','.join(map(str, at))
        name = self.name(key)
        slow = round(1 / COLD.get(name + '_on' * (not name.endswith('_on')), 1))
        if name.startswith('ice_box'):
            left = self.melt.get(key, 0)
            on = left > 0
            text = f'Cold: food keeps {slow} times as long' if on else 'Put ice or snow in it'
            note = {'text': text, 'light': 'green' if on else '', 'meter': round(min(1, left / COOLS['ice_chunk']), 2)}
        else:
            on = name.endswith('_on')
            note = {'text': f'Cold: food keeps {slow} times as long' if on else 'No power', 'light': 'green' if on else ''}
        self.room.set_box(at, note=note)

    def changed(self, at):
        """Somebody opened a cooler, or put something in it."""
        key = ','.join(map(str, at))
        name = self.name(key)
        if not name.startswith(('ice_box', 'power:fridge')):
            return
        slots = self.room.world.boxes.get(key)
        if slots and name.startswith('ice_box') and self.melt.get(key, 0) <= 0:
            self.cool(at, key, name, slots, 0)
        self.show(at)
