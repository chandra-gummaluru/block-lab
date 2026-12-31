"""Animals that belong to somebody: a dog that comes along, and horses to ride. A stray dog or a wild horse is won over
by feeding it a few times. From then on it's one of the server's animals (wildlife.py) in every world, and saved with it.
"""

import math

TRUST = 3  # times it has to be fed
TAME = {'dog', 'horse'}
CLOSE, LOST = 4.5, 26  # blocks: how near a dog stays, and from where it catches up out of sight


class Pets:
    def __init__(self, room):
        self.room = room

    @property
    def wild(self):
        return self.room.wildlife

    def all(self):
        return [c for c in self.wild.all.values() if c.group == 'pet']

    def load(self, d):
        for e in d if isinstance(d, list) else []:
            try:
                c = self.wild.add(e['kind'], *map(float, e['at']))
            except (KeyError, TypeError, ValueError):
                continue
            c.seed, c.yaw = int(e.get('seed', c.seed)), float(e.get('yaw', 0))
            self.adopt(c, e.get('owner'), e.get('name'), bool(e.get('stay')))

    def to_json(self):
        return [
            {'kind': c.kind, 'seed': c.seed, 'at': [round(v, 2) for v in self.wild.at(c)], 'yaw': round(c.yaw, 2), 'owner': c.owner, 'name': c.named, 'stay': c.stay}
            for c in self.all()
        ]

    def adopt(self, c, owner, name, stay=False):
        c.group, c.shy, c.owner, c.named, c.stay, c.rider = 'pet', 0, owner, name, stay, None
        self.room.dirty = True
        self.tell([c])

    def tell(self, cs=None, to=None):
        for p in [to] if to else self.room.players.values():
            p.send({'t': 'pets', 'list': [[c.id, c.owner == p.key, c.named, c.stay, c.rider] for c in (self.all() if cs is None else cs)]})

    def won(self, c, p):
        """Fed often enough."""
        # (its browser may still think it's shy)
        self.adopt(c, p.key, p.name, c.kind == 'horse')
        self.wild.news.add(c.id)
        self.room.broadcast({'t': 'wild', 'born': c.id})
        p.send(
            {
                't': 'toast',
                'message': 'The dog is yours. Right-click it: stay, or come along'
                if c.kind == 'dog'
                else 'The horse is yours. Right-click it to ride, Shift to get off',
            }
        )

    def message(self, p, m):
        op, num = m.get('op'), lambda v: isinstance(v, (int, float)) and math.isfinite(v)
        if op == 'tame':  # one from the browser of somebody who plays alone (animals.js)
            at = m.get('at')
            if self.room.single and m.get('kind') in TAME and isinstance(at, list) and len(at) == 3 and all(map(num, at)) and math.dist(at, p.pos) < 9:
                c = self.wild.add(m['kind'], at[0], math.floor(at[1] + 0.1), at[2])
                if isinstance(m.get('seed'), int):
                    c.seed = m['seed'] & 0xFFFF
                self.won(c, p)
            return
        if op == 'off':
            self.get_off(p)
            return
        c = self.wild.all.get(m.get('id'))
        if op != 'use' or not c or c.group != 'pet' or c.born is not None or math.dist(self.wild.at(c), p.pos) > 9:
            return
        if c.kind == 'horse':
            if c.rider is None and not p.down:
                self.get_off(p)
                c.rider = p.id
                self.tell([c])
        elif c.owner == p.key:
            c.stay = not c.stay
            p.send({'t': 'toast', 'message': 'It stays here' if c.stay else 'It comes with you'})
            self.wild.go(c, 'rest', [self.wild.at(c)], 0, stay=1)
            self.tell([c])
        else:
            p.send({'t': 'toast', 'message': f'{c.named}\'s dog'})

    def get_off(self, p):
        for c in self.all():
            if c.rider == p.id:
                c.rider = None
                self.wild.go(c, 'rest', [tuple(p.pos)], 0, stay=3)
                self.tell([c])

    def owner(self, c):
        return next((p for p in self.room.players.values() if p.key == c.owner), None)

    def think(self, c):
        """What it does next (wildlife.py asks)."""
        w = self.wild
        at = x, y, z = w.at(c)
        cx, cz = math.floor(x), math.floor(z)
        if c.rider is not None or not w.loaded(cx, cz):
            w.go(c, 'rest', [at], 0, stay=2)
            return
        ny = w.step(cx, round(y), cz, 1)
        if ny is None:
            ny = w.ground(cx, cz)
        if ny is not None and abs(ny - y) > 0.05:
            w.go(c, 'rest', [(x, ny, z)], 0, stay=0.5)
            return
        mate = w.mate(c)
        if mate:
            q = w.at(mate)
            w.wander(c, math.atan2(x - q[0], z - q[2]), 0.3, max(1, min(8, math.dist(at, q))))
        elif c.stay and c.kind == 'dog' or w.rng.random() < 0.6:
            w.go(c, 'rest', [at], 0, stay=w.rng.uniform(2, 6))
        else:
            home = c.home
            far = math.hypot(home[0] - x, home[2] - z)
            # (a horse grazes round where it was left)
            w.wander(c, math.atan2(x - home[0], z - home[2]) if far > 5 else None, 0.5 if far > 5 else math.pi, w.rng.uniform(1.5, 3.5))

    def tick(self):
        w = self.wild
        n = self.room.world.tick_count
        for c in self.all():
            if c.rider is not None:
                p = self.room.players.get(c.rider)
                if not p or p.down:
                    c.rider = None
                    c.home = w.at(c)
                    self.tell([c])
                    w.go(c, 'rest', [w.at(c)], 0, stay=2)
                    continue
                c.mode, c.path, c.yaw, c.until, c.home = 'rest', [tuple(p.pos)], p.yaw, w.now + 1, tuple(p.pos)
                continue
            if n % 8 or c.kind != 'dog' or c.stay:
                continue
            p = self.owner(c)
            if not p:
                continue
            x, y, z = w.at(c)
            c.home = tuple(p.pos)
            d = math.dist((x, y, z), p.pos)
            if d > LOST:
                a, b = math.floor(p.pos[0] + math.sin(p.yaw) * 3), math.floor(p.pos[2] + math.cos(p.yaw) * 3)
                h = w.step(a, round(p.pos[1]), b, 1) if w.loaded(a, b) else None
                if h is not None:
                    w.go(c, 'rest', [(a + 0.5, h, b + 0.5)], 0, stay=0.5)
            elif d > CLOSE and w.loaded(math.floor(x), math.floor(z)):
                w.wander(c, math.atan2(x - p.pos[0], z - p.pos[2]), 0.2, min(8, d - 2), 2.6 if d > 7 else 1.6)
