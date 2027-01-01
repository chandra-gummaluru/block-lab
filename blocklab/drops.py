"""Things lying on the ground. There's one lot of them for everybody: where each is, who gets it and what carries it along
is worked out here, and the browsers draw them moving in between (web/js/interaction.js). They're saved with the world.

A block can do something with what lies on top of it (Drops.tops): a conveyor belt or a hopper does.
"""

import math
import random

from .larder import mix

TICK = 1 / 20
GRAVITY, REST = 20, 0.21  # blocks a second a second; how high over the ground its middle is
LAST, MOST = 300, 500  # seconds it lies there, and how many there can be
REACH = 4.5  # blocks from a player who picks it up
KEEP = {'dur': (int, float), 'age': (int, float), 'out': (int, float), 'book': str, 'title': str}


class Drops:
    def __init__(self, room):
        self.room = room
        self.clear()

    def clear(self):
        self.all = {}
        self.next = 1
        # block name -> fn(drop, cell, meta): the way it's carried, (vx, vz), or None when there's nothing left of it
        self.tops = {}
        self.fresh, self.moved, self.gone, self.cells = {}, {}, [], {}

    def load(self, saved):
        for s in saved or []:
            try:
                x, y, z = map(float, s['at'])
                d = self.put(s['item'], int(s['count']), (x, y, z), (0, 0, 0), 0, s.get('keep'))
                if d:
                    d['age'] = float(s.get('age', 0))
            except (KeyError, TypeError, ValueError):
                continue

    def to_json(self):
        return [
            {
                'item': d['item'],
                'count': d['count'],
                'at': [round(v, 2) for v in d['p']],
                'age': round(d['age']),
                **({'keep': d['keep']} if d['keep'] else {}),
            }
            for d in self.all.values()
        ]

    # ----- putting them down and picking them up -----
    def put(self, item, count, at, vel=None, wait=0.4, keep=None):
        """Something falls at a place. vel: which way it's thrown (None: it pops up a little). wait: seconds until it
        can be picked up. keep: what's particular about it (how worn it is...). Returns it: a dict.
        """
        reg = self.room.registry
        if item not in reg.items or count < 1:
            return None
        if vel is None:
            vel = ((random.random() - 0.5) * 2.2, 3.2, (random.random() - 0.5) * 2.2)
        keep = {k: v[:80] if isinstance(v, str) else v for k, v in (keep or {}).items() if isinstance(v, KEEP.get(k, ()))}
        d = {
            'id': self.next,
            'item': item,
            'count': int(count),
            'keep': keep,
            'p': [float(v) for v in at],
            'v': [float(v) for v in vel],
            'g': False,  # on the ground, or on something that carries it
            'age': 0.0,
            'wait': wait,
        }
        self.next += 1
        self.all[d['id']] = d
        self.fresh[d['id']] = d
        if len(self.all) > MOST:
            self.remove(next(iter(self.all.values())))
        self.room.dirty = True
        return d

    def remove(self, d):
        if self.all.pop(d['id'], None):
            self.fresh.pop(d['id'], None)
            self.moved.pop(d['id'], None)
            self.gone.append(d['id'])
            self.room.dirty = True

    def take(self, d, n):
        """Take n of them away from it."""
        d['count'] -= n
        if d['count'] <= 0:
            self.remove(d)
        elif n:
            self.fresh[d['id']] = d

    def message(self, p, m):
        num = lambda v: isinstance(v, (int, float)) and math.isfinite(v)
        if m['t'] == 'pick':
            d, n = self.all.get(m.get('id')), m.get('n')
            if not d or not isinstance(n, int) or n < 1 or d['age'] < d['wait'] or math.dist(d['p'], p.pos) > REACH:
                return
            n = min(n, d['count'])
            p.send({'t': 'got', 'item': d['item'], 'count': n, 'keep': d['keep']})
            if d['keep']:
                d['keep'] = {}
            self.take(d, n)
            return
        at, vel, n = m.get('at'), m.get('vel'), m.get('count')
        ok = lambda v: isinstance(v, list) and len(v) == 3 and all(map(num, v))
        if not ok(at) or not isinstance(n, int) or not 0 < n <= 999 or math.dist(at, p.pos) > 64:
            return
        if vel is not None:
            if not ok(vel):
                return
            vel = [max(-12, min(12, v)) for v in vel]
        wait = m.get('wait')
        keep = m.get('keep')
        self.put(m.get('item'), n, at, vel, min(5, max(0, wait)) if num(wait) else 0.4, keep if isinstance(keep, dict) else None)

    # ----- moving -----
    def near(self, cell):
        """What's in this block and the four beside it."""
        x, y, z = cell
        for c in (cell, (x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1)):
            yield from self.cells.get(c, ())

    def step(self, d):
        w = self.room.world
        solid, p, v = self.room.registry.solid, d['p'], d['v']
        block = lambda x, y, z: w.get_block(math.floor(x), math.floor(y), math.floor(z))
        if d['g']:
            under = (math.floor(p[0]), math.floor(p[1] - 0.25), math.floor(p[2]))
            b = w.get_block(*under)
            top = self.tops.get(self.room.registry.blocks[b].name)
            if top:
                go = top(d, under, w.get_meta(*under))
                if go is None or d['id'] not in self.all:
                    return
                v[:] = go[0], 0.0, go[1]
                p[0] += v[0] * TICK
                p[2] += v[2] * TICK
            elif not solid[b]:
                d['g'] = False
            else:
                v[:] = 0.0, 0.0, 0.0
        else:
            v[1] -= GRAVITY * TICK
            x, y, z = (a + s * TICK for a, s in zip(p, v))
            if solid[block(x, p[1], p[2])]:
                v[0] = 0.0
            else:
                p[0] = x
            if solid[block(p[0], p[1], z)]:
                v[2] = 0.0
            else:
                p[2] = z
            if v[1] < 0 and solid[block(p[0], y - REST, p[2])]:
                p[1] = math.floor(y - REST) + 1 + REST
                v[:] = 0.0, 0.0, 0.0
                d['g'] = True
            else:
                p[1] = y

    def tick(self):
        w = self.room.world
        self.cells = {}
        for d in self.all.values():
            self.cells.setdefault(tuple(map(math.floor, d['p'])), []).append(d)
        for d in list(self.all.values()):
            if d['id'] not in self.all or (int(d['p'][0] // 16), int(d['p'][2] // 16)) not in w.chunks:
                continue
            d['age'] += TICK
            if d['age'] > LAST or d['p'][1] < -10:
                self.remove(d)
                continue
            was = (*d['v'], d['g']) if d['g'] else d['g']
            hop = d['p'][1]
            self.step(d)
            now = (*d['v'], d['g']) if d['g'] else d['g']
            # (while it falls, the browsers know where it goes)
            if d['id'] in self.all and (now != was or d['g'] and hop != d['p'][1]):
                self.moved[d['id']] = d
        if w.tick_count % 20 == 0:
            self.gather()
        self.tell()

    def gather(self):
        """The same things lying together become one stack."""
        items = self.room.registry.items
        for here in self.cells.values():
            first = {}
            for d in here:
                if d['id'] not in self.all or not d['g'] or any(d['v']) or set(d['keep']) - {'age'} or self.carried(d):
                    continue
                o = first.setdefault(d['item'], d)
                if o is not d and o['count'] + d['count'] <= items[d['item']].get('stack', 64):
                    s = {'count': o['count'], **o['keep']}
                    mix(s, d['count'], d['keep'].get('age', 0))
                    o['count'] = s.pop('count')
                    o['keep'] = s
                    o['age'] = min(o['age'], d['age'])
                    self.fresh[o['id']] = o
                    self.remove(d)

    def carried(self, d):
        """Whether it's on something that may carry it."""
        x, y, z = d['p']
        b = self.room.world.get_block(math.floor(x), math.floor(y - 0.25), math.floor(z))
        return self.room.registry.blocks[b].name in self.tops

    # ----- telling the browsers -----
    @staticmethod
    def entry(d):
        return [
            d['id'],
            d['item'],
            d['count'],
            *(round(a, 3) for a in (*d['p'], *d['v'])),
            int(d['g']),
            round(max(0, d['wait'] - d['age']), 2),
        ]

    def tell(self):
        if not (self.fresh or self.moved or self.gone):
            return
        self.room.broadcast(
            {
                't': 'drops',
                'new': [self.entry(d) for d in self.fresh.values()],
                'at': [
                    [i, *(round(a, 3) for a in (*d['p'], *d['v'])), int(d['g'])]
                    for i, d in self.moved.items()
                    if i not in self.fresh
                ],
                'gone': self.gone,
            }
        )
        self.fresh, self.moved, self.gone = {}, {}, []

    def welcome(self, p):
        """Somebody came in: all there is."""
        p.send({'t': 'drops', 'all': True, 'new': [self.entry(d) for d in self.all.values()], 'at': [], 'gone': []})
