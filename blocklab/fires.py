"""Campfires burn wood. Each has so much of it left (world.jobs: {'wood': ticks}), and goes out when that's gone or
when somebody puts it out. Flint and steel lights it again.
"""

MINUTE = 60 * 20
# what a new one has, the most it holds, and how often it's looked at
START, MOST, EVERY = 3 * MINUTE, 10 * MINUTE, 20
LIT, OUT = 'campfire', 'campfire_out'


def burns(registry, item):
    """How long a piece of it burns, in ticks, or 0."""
    tags = registry.items.get(item, {}).get('tags', ())
    return (
        180 * 20
        if item in ('coal', 'charcoal')
        else 120 * 20
        if 'log' in tags or item == 'log' or item.endswith('_log')
        else 40 * 20
        if 'planks' in tags or item == 'planks' or item.endswith('_planks')
        else 15 * 20
        if item == 'stick'
        else 0
    )


class Fires:
    def __init__(self, room):
        self.room = room

    def changed(self, x, y, z, old, new):
        """A block changed: a new campfire has some wood in it, and one that's gone has none."""
        jobs, key = self.room.world.jobs, f'{x},{y},{z}'
        if new in (LIT, OUT):
            jobs.setdefault(key, {'wood': START if new == LIT and old != OUT else 0})
        elif old in (LIT, OUT):
            jobs.pop(key, None)

    def put(self, at, name=None):
        """It looks like as much wood as it has: the pile grows and shrinks (the stages of FIRE in content.py)."""
        w = self.room.world
        left = w.jobs.get(','.join(map(str, at)), {}).get('wood', START) / MINUTE
        stage = 1 if left <= 1 else 0 if left < 4 else 2 if left < 7.5 else 3
        meta = w.get_meta(*at) & 3 | stage << 2
        name = name or w.block_name(*at)
        if name != w.block_name(*at) or meta != w.get_meta(*at):
            w.set_block(*at, self.room.registry.B[name], meta)
            self.room.dirty = True

    def message(self, p, m):
        try:
            at = tuple(int(v) for v in m.get('at'))
            assert len(at) == 3
        except (TypeError, ValueError, AssertionError):
            return
        w, op = self.room.world, m.get('op')
        name = w.block_name(*at)
        if name not in (LIT, OUT):
            return
        j = w.jobs.setdefault(','.join(map(str, at)), {'wood': START if name == LIT else 0})
        say = lambda s: p.send({'t': 'toast', 'message': s})
        ok = False
        if op == 'add':
            n = burns(self.room.registry, str(m.get('item')))
            ok = n > 0 and j['wood'] < MOST - 100
            if ok:
                j['wood'] = min(MOST, j['wood'] + n)
                left = round(j['wood'] / MINUTE, 1)
                self.put(at)
                say(f'Enough wood for {left:g} minute{"" if left == 1 else "s"}')
                self.room.dirty = True
            elif n:
                say('It has all the wood it can take')
        elif op == 'light' and name == OUT:
            ok = j['wood'] > 0
            if ok:
                self.put(at, LIT)
            else:
                say('It needs some wood first')
        elif op == 'out' and name == LIT:
            self.put(at, OUT)
            ok = True
            say('The fire is out. Right-click it with wood to add some, or with flint and steel to light it')
        p.send({'t': 'fire', 'op': op, 'item': m.get('item'), 'ok': ok})

    def tick(self):
        w = self.room.world
        if w.tick_count % EVERY:
            return
        for key, j in list(w.jobs.items()):
            if 'wood' not in j:
                continue
            at = tuple(map(int, key.split(',')))
            # nobody's near: it waits
            if (at[0] >> 4, at[2] >> 4) not in w.chunks or w.block_name(*at) != LIT:
                continue
            j['wood'] -= EVERY
            if j['wood'] <= 0:
                j['wood'] = 0
            self.put(at, LIT if j['wood'] else OUT)
