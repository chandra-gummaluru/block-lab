"""Campfires burn wood. Each has so much of it left (world.jobs: {'wood': ticks}), and goes out when that's gone or
when somebody puts it out. A new one isn't burning yet: a torch or flint and steel lights it.

Three things can cook on it at once. They lie on the fire for everybody to see (they're the block's box in the world),
and how long each has been there is in the job too ('cook': ticks). What's done has to be taken off in time: food left on
burns, and water boils away.
"""

MINUTE = 60 * 20
# what a new one has, the most it holds, and how often it's looked at
START, MOST, EVERY = 3 * MINUTE, 10 * MINUTE, 20
LIT, OUT = 'campfire', 'campfire_out'
PLACES, COOK, BOIL, LEFT = 3, 8 * 20, 6 * 20, 30 * 20  # how many at once; how long food takes, and water; how long it keeps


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
            jobs.setdefault(key, {'wood': START})
        elif old in (LIT, OUT):
            jobs.pop(key, None)
            # what was on it falls off
            slots = [s for s in self.room.world.boxes.pop(key, None) or [] if s]
            if slots:
                self.room.spill((x, y, z), slots)

    # ----- cooking -----
    def cooks(self, item):
        """What this turns into on a fire, or None."""
        out = (self.room.registry.items.get(item, {}).get('food') or {}).get('cook')
        return out if out in self.room.registry.items else None

    def on(self, at):
        """What's on it, and how long each has been there."""
        key = ','.join(map(str, at))
        slots = list(self.room.world.boxes.get(key) or [None] * PLACES)
        j = self.room.world.jobs[key]
        return slots, j.setdefault('cook', [0] * PLACES)

    def cook(self, p, at, item):
        """Put one of these on. True if there was a place for it."""
        slots, t = self.on(at)
        i = next((i for i, s in enumerate(slots) if not s), None)
        if i is None:
            p.send({'t': 'toast', 'message': "There's no more room on the fire"})
            return False
        slots[i], t[i] = {'item': item, 'count': 1}, 0
        self.room.set_box(at, slots=slots)
        return True

    def take(self, at):
        """Take something off: what's done first. Returns the item, or None."""
        slots, t = self.on(at)
        there = [i for i, s in enumerate(slots) if s]
        if not there:
            return None
        i = min(there, key=lambda i: (bool(self.cooks(slots[i]['item'])), -t[i]))
        item, slots[i], t[i] = slots[i]['item'], None, 0
        self.room.set_box(at, slots=slots)
        return item

    def heat(self, at):
        """A second on the fire."""
        slots, t = self.on(at)
        items, changed = self.room.registry.items, False
        for i, s in enumerate(slots):
            if not s:
                continue
            t[i] += EVERY
            out, name = self.cooks(s['item']), items[s['item']]['display']
            wet = (items[s['item']].get('food') or {}).get('empty')
            if out and t[i] >= (BOIL if wet else COOK):
                slots[i], t[i], changed = {'item': out, 'count': 1}, 0, True
                self.say(at, f'{items[out]["display"]}: done. Take it off the fire' if not wet else 'The water has boiled. Take it off the fire')
            elif not out and t[i] >= LEFT and s['item'] != 'burnt_food' and s['item'] != wet:
                gone = wet or ('burnt_food' if items[s['item']].get('food') else None)
                if gone:
                    slots[i], t[i], changed = {'item': gone, 'count': 1}, 0, True
                    self.say(at, 'The water has all boiled away' if wet else f'{name}: burnt')
        if changed:
            self.room.set_box(at, slots=slots)

    def say(self, at, text):
        """To whoever is near."""
        for p in self.room.players.values():
            if p.pos and sum((a + 0.5 - b) ** 2 for a, b in zip(at, p.pos)) < 14**2:
                p.send({'t': 'toast', 'message': text})
                p.send({'t': 'sizzle', 'at': list(at)})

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
        elif op == 'cook' and name == LIT:
            ok = bool(self.cooks(str(m.get('item')))) and self.cook(p, at, m['item'])
        elif op == 'take':
            got = self.take(at)
            p.send({'t': 'fire', 'op': op, 'item': got, 'ok': got is not None})
            return
        elif op == 'out' and name == LIT:
            self.put(at, OUT)
            ok = True
            say('The fire is out. Right-click it with wood to add some, or with a torch or flint and steel to light it')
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
            if any(w.boxes.get(key) or ()):
                self.heat(at)
            self.put(at, LIT if j['wood'] else OUT)
