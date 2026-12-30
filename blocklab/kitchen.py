"""The kitchen: the counter, the stove and the brick oven. Each is a machine with slots: a recipe card says what to
make, the ingredients go beside it, and what's made comes out on the other side. The counter makes it as you press
its button. The stove and the oven need fuel too, and a turn of their dial: they cook as many as there are
ingredients for, whether anyone's watching or not, and turn themselves off when that's done or the fuel is gone.

The slots are the block's box in the world (see Room.box_msg); how far it has got is in world.jobs: on, fuel (ticks
left of the piece that's burning), done (ticks of cooking so far) and what (the dish that is for).
"""

CARD, PREP, OUT, FUEL = 0, range(1, 7), range(7, 13), 13  # which slot is for what
BURN = 40 * 20  # a piece of coal or charcoal cooks for 40 seconds
STEP = 5  # ticks between looks at what's on
FUELS = ('coal', 'charcoal')


def layout(card, fuel):
    """Its window, for blocks.define: the card, the ingredients, an arrow and the dishes; under them the fuel and the
    dial, or a button.
    """
    return [
        {'slots': 1, 'only': '^recipe_', 'big': True, 'ghost': card},
        {'slots': 6, 'cols': 3, 'only': f'^(?!recipe_|({"|".join(FUELS)})$)'},
        'arrow',
        {'slots': 6, 'cols': 3, 'out': True},
        'row',
        *(
            [{'slots': 1, 'only': f'^({"|".join(FUELS)})$', 'ghost': 'coal', 'meter': True}, 'dial']
            if fuel
            else [{'act': 'Make'}]
        ),
    ]


class Kitchen:
    def __init__(self, room):
        self.room = room

    def cooker(self, at):
        """What kind of thing is there: {'station', 'on', 'off'}, or None."""
        return self.room.registry.blocks[self.room.world.get_block(*at)].extra.get('cooker')

    def slots(self, at):
        got = self.room.world.boxes.get(','.join(map(str, at))) or []
        n = self.room.registry.blocks[self.room.world.get_block(*at)].extra['container']
        return [dict(s) if s else None for s in got] + [None] * (n - len(got))

    def job(self, at, slots=None):
        jobs, key = self.room.world.jobs, ','.join(map(str, at))
        j = jobs.get(key)
        if j and 'out' in j:  # from before it had slots: what it was making is done
            if slots is not None:
                self.put(slots, *j['out'])
                self.room.set_box(at, slots=slots)
            j = None
        if j is None:
            j = jobs[key] = {'on': False, 'fuel': 0, 'done': 0, 'what': None}
        return j

    def fits(self, name, item):
        return item == name or name in self.room.registry.items.get(item, {}).get('tags', ())

    def put(self, slots, item, n):
        """Into the dishes that are done, as far as there's room. Returns how many didn't fit."""
        most = self.room.registry.items[item].get('stack', 64)
        for i in OUT:
            s = slots[i]
            if n and (s is None or s['item'] == item and s['count'] < most):
                k = min(n, most - (s['count'] if s else 0))
                slots[i] = {'item': item, 'count': (s['count'] if s else 0) + k}
                n -= k
        return n

    def recipe(self, slots, station):
        card = slots[CARD] and slots[CARD]['item']
        if card and card.removeprefix('recipe_') in self.room.uncraftable():
            return None
        return next(
            (r for r in self.room.registry.recipes if r.get('station') == station and f'recipe_{r["out"][0]}' == card),
            None,
        )

    def needs(self, r, slots):
        """[(what goes in, how many, whether there's too little of it)]"""
        return [
            (it, n, sum(slots[i]['count'] for i in PREP if slots[i] and self.fits(it, slots[i]['item'])) < n)
            for it, n in r['in']
            if it != 'fuel'
        ]

    def made(self, r, slots):
        """The slots after making one, or None if there's no room for it."""
        slots = [dict(s) if s else None for s in slots]
        for it, n in r['in']:
            for i in PREP if it != 'fuel' else ():
                s = slots[i]
                if n and s and self.fits(it, s['item']):
                    k = min(n, s['count'])
                    s['count'] -= k
                    n -= k
                    slots[i] = s if s['count'] else None
        return None if any(self.put(slots, *x) for x in (r['out'], r.get('back')) if x) else slots

    def trouble(self, c, slots, j):
        """Why it can't make anything now, or None."""
        r = self.recipe(slots, c['station'])
        if not r:
            return 'No recipe in it' if not slots[CARD] else 'That recipe isn\'t made here'
        if any(short for *_, short in self.needs(r, slots)):
            return 'Ingredients missing'
        if self.made(r, slots) is None:
            return 'Take out what\'s done first'
        if 'on' in c and j['fuel'] <= 0 and not slots[FUEL]:
            return 'No fuel'

    def show(self, at, slots=None):
        """What its window says."""
        c = self.cooker(at)
        slots = slots or self.slots(at)
        r = self.recipe(slots, c['station'])
        note = {'need': [list(x) for x in self.needs(r, slots)] if r else []}
        if 'on' not in c:
            why = self.trouble(c, slots, None)
            note.update(text=why or 'Ready', light='' if why else 'green', act=not why)
        else:
            j = self.job(at, slots)
            note.update(dial=j['on'], meter=round(max(0, j['fuel']) / BURN, 2))
            if j['on'] and r:
                note.update(
                    text=f'Cooking: {max(1, -(-(r["time"] * 20 - j["done"]) // 20))} s',
                    light='yellow',
                    bar=round(j['done'] / (r['time'] * 20), 2),
                )
            else:
                why = self.trouble(c, slots, j)
                done = why and r and any(slots[i] and slots[i]['item'] == r['out'][0] for i in OUT)
                note.update(text='Done' if done else why or 'Ready', light='' if why and not done else 'green')
        self.room.set_box(at, note=note)

    def changed(self, at):
        """Someone opened it, or moved something in it."""
        if not self.cooker(at):
            return
        slots = self.slots(at)
        if 'on' in self.cooker(at):
            j = self.job(at, slots)
            what = slots[CARD] and slots[CARD]['item']
            if what != j['what']:
                j['what'], j['done'] = what, 0
        self.show(at, slots)

    def turn(self, p, at):
        """The dial, or the counter's button."""
        c = self.cooker(at)
        if not c:
            return
        slots = self.slots(at)
        if 'on' in c:
            j = self.job(at, slots)
            if not j['on'] and self.trouble(c, slots, j):
                self.show(at, slots)
                return
            self.switch(at, c, j, not j['on'])
        elif not self.trouble(c, slots, None):
            slots = self.made(self.recipe(slots, c['station']), slots)
            self.room.set_box(at, slots=slots)
        self.show(at, slots)
        self.room.dirty = True

    def switch(self, at, c, j, on):
        w = self.room.world
        j['on'] = on
        want = self.room.registry.B[c['on' if on else 'off']]
        if w.get_block(*at) != want:
            w.set_block(*at, want, w.get_meta(*at))

    def tick(self):
        w = self.room.world
        if w.tick_count % STEP:
            return
        for key, j in list(w.jobs.items()):
            if not j.get('on'):
                continue
            at = tuple(map(int, key.split(',')))
            w.chunk(at[0] >> 4, at[2] >> 4)
            c = self.cooker(at)
            if not c:
                w.jobs.pop(key, None)
                continue
            slots = self.slots(at)
            r = self.recipe(slots, c['station'])
            if self.trouble(c, slots, j):
                if not r or any(short for *_, short in self.needs(r, slots)):
                    j['done'] = 0
                self.switch(at, c, j, False)
                self.show(at, slots)
                continue
            new = None
            if j['fuel'] <= 0:
                j['fuel'] += BURN
                s = slots[FUEL]
                s['count'] -= 1
                slots[FUEL] = s if s['count'] else None
                new = slots
            j['fuel'] -= STEP
            j['done'] += STEP
            self.room.dirty = True
            if j['done'] >= r['time'] * 20:
                j['done'] = 0
                new = slots = self.made(r, slots)
                if self.trouble(c, slots, j):
                    self.switch(at, c, j, False)
            if new:
                self.room.set_box(at, slots=new)
            if new or w.tick_count % 10 == 0:
                self.show(at, slots)
