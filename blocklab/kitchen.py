"""The kitchen: the counter, the stove and the brick oven. Each is a machine with slots: a recipe card says what to
make, the ingredients go beside it, and what's made comes out on the other side. The counter gets on with it by itself
and takes a few seconds for each. The stove and the oven need fuel too, and a turn of their dial: they cook as many as there are
ingredients for, whether anyone's watching or not, and turn themselves off when that's done or the fuel is gone.
The furnace and the kiln are the same kind of thing without a card: what's put in them says what they make, as much of
it at once as one of their recipes takes (8 ore, or 1), and each batch burns a piece of fuel of its own.

The slots are the block's box in the world (see Room.box_msg); how far it has got is in world.jobs: on, fuel (ticks
left of the piece that's burning), done (ticks of cooking so far) and what (the dish that is for).
"""

from .hunting import smoky
from .larder import mix

CARD, PREP, OUT, FUEL = 0, range(1, 7), range(7, 13), 13  # which slot is for what
MELT = (None, range(0, 3), range(3, 6), 6)  # and in a furnace or a kiln
PREPARE = 4  # seconds the counter takes for something
BURN = 40 * 20  # a piece of coal or charcoal cooks for 40 seconds
STEP = 5  # ticks between looks at what's on
WAIT = 5 * 20  # how long a furnace a hopper feeds waits for more
FUELS = ('coal', 'charcoal')


def layout(card, fuel):
    """Its window, for blocks.define: the card, the ingredients, an arrow and the dishes; under them the fuel and the
    dial, if it has them.
    """
    return [
        {'slots': 1, 'only': '^recipe_', 'big': True, 'ghost': card},
        {'slots': 6, 'cols': 3, 'only': f'^(?!recipe_|({"|".join(FUELS)})$)'},
        'arrow',
        {'slots': 6, 'cols': 3, 'out': True},
        *(['row', {'slots': 1, 'only': f'^({"|".join(FUELS)})$', 'ghost': 'coal', 'meter': True}, 'dial'] if fuel else []),
    ]


def melting():
    """The window of a furnace or a kiln: what goes in, an arrow and what comes out; under them the fuel and the dial."""
    fuel = f'^({"|".join(FUELS)})$'
    return [
        {'slots': 3, 'cols': 3},
        'arrow',
        {'slots': 3, 'cols': 3, 'out': True},
        'row',
        {'slots': 1, 'only': fuel, 'ghost': 'coal', 'meter': True, 'first': True},
        'dial',
    ]


def places(c):
    """Which slot is for what in a machine: the card, the ingredients, the dishes, the fuel."""
    return MELT if c.get('melts') else (CARD, PREP, OUT, FUEL)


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
                self.put(slots, *j['out'], places(self.cooker(at))[2])
                self.room.set_box(at, slots=slots)
            j = None
        if j is None:
            j = jobs[key] = {'on': False, 'fuel': 0, 'done': 0, 'what': None}
        return j

    def fits(self, name, item):
        return item == name or name in self.room.registry.items.get(item, {}).get('tags', ())

    def put(self, slots, item, n, out=OUT):
        """Into the dishes that are done, as far as there's room. Returns how many didn't fit."""
        most = self.room.registry.items[item].get('stack', 64)
        for i in out:
            s = slots[i]
            if n and (s is None or s['item'] == item and s['count'] < most):
                k = min(n, most - (s['count'] if s else 0))
                slots[i] = s = dict(s) if s else {'item': item, 'count': 0}
                mix(s, k, 0)
                n -= k
        return n

    def melts(self, slots, station):
        """What a furnace or a kiln makes of what's in it: the most at once that there's enough for, or if there isn't
        enough for any, the one that needs least.
        """
        kinds = {slots[i]['item'] for i in MELT[1] if slots[i]}
        found = []
        for r in self.room.registry.recipes if kinds else ():
            ins = [it for it, _ in r.get('in', ()) if it != 'fuel']
            if (
                r.get('station') == station
                and r['out'][0] not in self.room.uncraftable()
                and all(any(self.fits(it, k) for it in ins) for k in kinds)
                and all(any(self.fits(it, k) for k in kinds) for it in ins)
            ):
                found.append(r)
        found.sort(key=lambda r: sum(n for _, n in r['in']))
        enough = [r for r in found if not any(short for *_, short in self.needs(r, slots, MELT[1]))]
        return enough[-1] if enough else found[0] if found else None

    def recipe(self, slots, c):
        station = c['station']
        if c.get('melts'):
            return self.melts(slots, station)
        card = slots[CARD] and slots[CARD]['item']
        if card and card.removeprefix('recipe_') in self.room.uncraftable():
            return None
        return next(
            (r for r in self.room.registry.recipes if r.get('station') == station and f'recipe_{r["out"][0]}' == card),
            None,
        )

    def needs(self, r, slots, prep=PREP):
        """[(what goes in, how many, whether there's too little of it)]"""
        return [
            (it, n, sum(slots[i]['count'] for i in prep if slots[i] and self.fits(it, slots[i]['item'])) < n)
            for it, n in r['in']
            if it != 'fuel'
        ]

    def made(self, r, slots, c):
        """The slots after making one, or None if there's no room for it."""
        _, prep, out, _ = places(c)
        slots = [dict(s) if s else None for s in slots]
        for it, n in r['in']:
            for i in prep if it != 'fuel' else ():
                s = slots[i]
                if n and s and self.fits(it, s['item']):
                    k = min(n, s['count'])
                    s['count'] -= k
                    n -= k
                    slots[i] = s if s['count'] else None
        return None if any(self.put(slots, *x, out) for x in (r['out'], r.get('back')) if x) else slots

    def trouble(self, c, slots, j):
        """Why it can't make anything now, or None."""
        card, prep, _, fuel = places(c)
        r = self.recipe(slots, c)
        if not r and card is None:
            return 'That doesn\'t make anything here' if any(slots[i] for i in prep) else 'Nothing in it'
        if not r:
            return 'No recipe in it' if not slots[card] else 'That recipe isn\'t made here'
        if any(short for *_, short in self.needs(r, slots, prep)):
            return 'Ingredients missing' if card is not None else 'Not enough in it'
        if self.made(r, slots, c) is None:
            return 'Take out what\'s done first'
        if self.burns(c, r) and j['fuel'] <= 0 and not slots[fuel]:
            return 'No fuel'

    def burns(self, c, r):
        """How many ticks of this a piece of fuel is good for (0: it takes none)."""
        if c.get('auto'):
            return 0
        if not c.get('melts'):
            return BURN
        return r['time'] * 20 if any(it == 'fuel' for it, _ in r['in']) else 0

    def takes(self, r):
        """How many ticks one of these takes."""
        return (r.get('time') or PREPARE) * 20

    def what(self, c, slots, r=None):
        """What it's set to make: when that changes, it begins again."""
        if not c.get('melts'):
            return slots[CARD] and slots[CARD]['item']
        r = r or self.recipe(slots, c)
        return r and f'{r["out"][0]} {r["out"][1]}'

    def show(self, at, slots=None):
        """What its window says."""
        c = self.cooker(at)
        slots = slots or self.slots(at)
        r = self.recipe(slots, c)
        _, prep, out, _ = places(c)
        need = [list(x) for x in self.needs(r, slots, prep)] if r else []
        # (a furnace says what goes in it only when there's too little)
        note = {'need': need if not c.get('melts') or any(x[2] for x in need) else []}
        of = ''
        if r and c.get('melts'):
            name, n = r['out']
            of = self.room.registry.items[name]['display'] + (f' ×{n}' if n > 1 else '')
        j = self.job(at, slots)
        burn = (r and self.burns(c, r)) or BURN
        if not c.get('auto'):
            note['dial'] = j['on']
        note.update(meter=round(min(1, max(0, j['fuel']) / burn), 2))
        if j['on'] and r:
            note.update(
                text=f'{of or ("Making" if c.get("auto") else "Cooking")}: {max(1, -(-(self.takes(r) - j["done"]) // 20))} s',
                light='yellow',
                bar=round(j['done'] / self.takes(r), 2),
            )
        else:
            why = self.trouble(c, slots, j)
            done = why and r and any(slots[i] and slots[i]['item'] == r['out'][0] for i in out)
            if c.get('melts') and why == 'Nothing in it' and any(slots[i] for i in out):
                done = True
            ready = f'Ready to make {of}: turn the dial' if of else 'Ready'
            note.update(text='Done' if done else why or ready, light='' if why and not done else 'green')
        self.room.set_box(at, note=note)

    def changed(self, at):
        """Someone opened it, or moved something in it."""
        c = self.cooker(at)
        if not c:
            return
        slots = self.slots(at)
        j = self.job(at, slots)
        what = self.what(c, slots)
        if what != j['what']:
            j['what'], j['done'] = what, 0
        if c.get('auto') and not j['on'] and not self.trouble(c, slots, j):
            self.switch(at, c, j, True)
        self.show(at, slots)

    def fed(self, at):
        """A hopper put something in: it starts by itself, a furnace once it has a full batch or no more comes."""
        self.changed(at)
        c = self.cooker(at)
        if c and not c.get('auto'):
            self.job(at)['fed'] = self.room.world.tick_count

    def begin(self, at, c, j):
        """Something a hopper feeds that isn't on: is it time?"""
        slots = self.slots(at)
        if self.trouble(c, slots, j):
            return
        full = not c.get('melts') or sum(slots[i]['count'] for i in places(c)[1] if slots[i]) >= 8
        if full or self.room.world.tick_count - j['fed'] > WAIT:
            self.switch(at, c, j, True)
            self.show(at, slots)

    def turn(self, p, at):
        """The dial."""
        c = self.cooker(at)
        if not c or c.get('auto'):
            return
        slots = self.slots(at)
        j = self.job(at, slots)
        j.pop('fed', None)
        if j['on'] or not self.trouble(c, slots, j):
            self.switch(at, c, j, not j['on'])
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
            if not j.get('on') and 'fed' not in j:
                continue
            at = tuple(map(int, key.split(',')))
            if not j.get('on') and (at[0] >> 4, at[2] >> 4) not in w.chunks:
                continue
            w.chunk(at[0] >> 4, at[2] >> 4)
            c = self.cooker(at)
            if not c:
                w.jobs.pop(key, None)
                continue
            if not j.get('on'):
                self.begin(at, c, j)
                continue
            slots = self.slots(at)
            r = self.recipe(slots, c)
            _, prep, _, fuel = places(c)
            if c.get('melts') and self.what(c, slots, r) != j['what']:
                j['what'], j['done'] = self.what(c, slots, r), 0
            if self.trouble(c, slots, j):
                if not r or any(short for *_, short in self.needs(r, slots, prep)):
                    j['done'] = 0
                self.switch(at, c, j, False)
                self.show(at, slots)
                continue
            new = None
            burn = self.burns(c, r)
            if burn and j['fuel'] <= 0:
                j['fuel'] += burn
                s = slots[fuel]
                s['count'] -= 1
                slots[fuel] = s if s['count'] else None
                new = slots
            if burn:
                j['fuel'] -= STEP
            j['done'] += STEP * (4 if c.get('smoke') and smoky(w, at) else 1)
            self.room.dirty = True
            if j['done'] >= self.takes(r):
                j['done'] = 0
                new = slots = self.made(r, slots, c)
                # (a furnace that a hopper feeds waits for the next batch)
                few = 'fed' in j and c.get('melts') and sum(slots[i]['count'] for i in prep if slots[i]) < 8
                if few or self.trouble(c, slots, j):
                    self.switch(at, c, j, False)
            if new:
                self.room.set_box(at, slots=new)
            if new or w.tick_count % 10 == 0:
                self.show(at, slots)
