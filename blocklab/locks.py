"""Blocks that can't be broken: whoever builds a world locks them with a padlock, and then nothing takes them out, neither a player nor a
piston. Or they press K, and everything they
place from then on is locked as it goes down. They still work as usual: a locked valve turns, a locked chest opens, and a wire goes onto a locked cover plate.

World.locks says which ({(x, y, z): the block that was locked there}), and World.set_block keeps to it. In a course they belong to the
template: every group's copy, also one that has started, goes by the template's. Where a copy has something else in that place by now, nothing is
locked.
"""

MOST = 40_000  # blocks looked at for one corner-to-corner lock
PARTS = ('circuits:', 'power:', 'outpost:', 'machines:', 'rails:')
# what moves by itself, or comes and goes
LOOSE = {'outpost:robot', 'outpost:spill', 'outpost:quartz_ore'}


def add(c):
    """The padlock. c: the Content that's being built (content.py)."""
    c.item('padlock', 'Padlock (makes blocks unbreakable, for whoever builds the world)', stack=1)
    c.reg.items['padlock']['icon'] = {
        'pal': {'s': '#b9c2cd', 'S': '#8d97a5', 'g': '#e0b040', 'G': '#b8862a', 'k': '#3a2c12'},
        'rows': ['', '.....ssssss.....', '....ssSSSSss....', '....sS....Ss....', '....sS....Ss....', '....sS....Ss....', '..gggggggggggg..', '..gggggggggggG..', '..ggggkkkkgggG..', '..ggggkkkkgggG..', '..gggggkkggggG..', '..gggggkkggggG..', '..gggggggggggG..', '..gGGGGGGGGGGG..', '', ''],
    }


class Locks:
    def __init__(self, room):
        self.room = room
        self.template = lambda: None  # in a group's copy: the template's locks as saved (server.py)
        self.on_change = lambda: None  # in a template: tell the copies that are open
        self.news = False  # they haven't been told yet
        self.by = None  # who is placing something right now, with their blocks being locked as they go

    @property
    def w(self):
        return self.room.world

    def to_json(self):
        return {','.join(map(str, p)): n for p, n in self.w.locks.items()}

    def message_all(self):
        """Everything that's locked, for a browser: {'x,y,z': the block's base}."""
        return {'t': 'locks', 'all': self.to_json()}

    def replace(self, d):
        """All of them at once: a copy goes by its template's."""
        self.w.locks = self.w.read_locks(d)
        self.room.dirty = True
        self.room.broadcast(self.message_all())

    def may(self, p):
        """Why this player can't lock and unlock here, or None."""
        if p.rules is not None:
            return 'Only staff can lock blocks.'
        if self.room.group is not None:
            return 'Lock blocks in the template. Every group gets it from there.'
        if not self.room.books.course and self.room.mode != 'creative':
            return 'Blocks can only be locked in creative mode.'

    def free(self, p):
        """Who can change what's locked: staff helping out in a group's copy, and whoever is placing locked blocks."""
        return p.rules is None and self.room.group is not None or p.locking and not self.may(p)

    def put(self, cells, on):
        w, new = self.w, {}
        for c in cells:
            if on:
                b = w.reg.blocks[w.get_block(*c)]
                if b.id and not b.liquid and w.locks.get(c) != w.base(b.id):
                    w.locks[c] = new[c] = w.base(b.id)
            elif w.locks.pop(c, None):
                new[c] = None
        if new:
            self.room.dirty = True
            self.room.broadcast({'t': 'locks', 'some': {','.join(map(str, c)): n for c, n in new.items()}})
            self.news = True
        return len(new)

    def tell(self):
        """(Once a second: whoever builds places a lot of them.)"""
        for p in self.room.players.values():
            if p.locking and self.may(p):  # (the world isn't in creative mode any more)
                p.locking = False
                p.send({'t': 'locking', 'on': False})
        if self.news:
            self.news = False
            self.on_change()

    def placed(self, x, y, z, old, new):
        """A block changed. In the mode that locks what you place, it's locked; what you take out isn't any more."""
        if self.by and self.w.base(old) != self.w.base(new):
            self.put([(x, y, z)], new != 0)

    def message(self, p, m):
        """{'at', 'to'}: a block, or everything from one corner to the other. What's locked is unlocked, if all of it was."""
        say = lambda text: p.send({'t': 'toast', 'message': text})
        why = self.may(p)
        if why:
            if p.locking:
                p.locking = False
                p.send({'t': 'locking', 'on': False})
            say(why)
            return
        if 'mode' in m:
            p.locking = bool(m['mode'])
            p.send({'t': 'locking', 'on': p.locking})
            return
        a, b = m.get('at'), m.get('to') or m.get('at')
        if not all(isinstance(q, list) and len(q) == 3 and all(type(v) is int for v in q) for q in (a, b)):
            return
        lo, hi = [min(u, v) for u, v in zip(a, b)], [max(u, v) for u, v in zip(a, b)]
        n = 1
        for u, v in zip(lo, hi):
            n *= v - u + 1
        if n > MOST:
            say('That\'s too big. Lock it in smaller pieces')
            return
        w = self.w
        cells = [(x, y, z) for x in range(lo[0], hi[0] + 1) for y in range(lo[1], hi[1] + 1) for z in range(lo[2], hi[2] + 1)]
        cells = [c for c in cells if (i := w.get_block(*c)) and not w.reg.blocks[i].liquid]
        on = not all(w.locked(c) for c in cells)
        k = self.put(cells, on)
        if k:
            what = 'Locked' if on else 'Unlocked'
            say(f'{what} {k} blocks' if k > 1 else f'{what}')

    def parts(self):
        """Every cable, cover plate, device and pipe that somebody has put in this world."""
        w = self.w
        cells = set(w.conduits)
        ids = {b.id for b in w.reg.blocks if b.name.startswith(PARTS) and b.name not in LOOSE}
        for (cx, cz), m in w.edits.items():
            for i, v in m.items():
                if v & 0xFFFF in ids:
                    cells.add((cx * 16 + (i & 15), i >> 8, cz * 16 + (i >> 4 & 15)))
        for x, _, z in cells:
            w.chunk(x >> 4, z >> 4)
        return cells

    def command(self, p, cmd, arg):
        """/lock parts, /unlock parts, /unlock all. Returns what to answer."""
        why = self.may(p)
        if why:
            return why
        if arg == 'parts':
            n = self.put(self.parts(), cmd == 'lock')
        elif arg == 'all' and cmd == 'unlock':
            n = self.put(list(self.w.locks), False)
        else:
            return '/lock parts locks every cable, pipe and device that is in this world now. /unlock parts and /unlock all undo it. For single blocks, use the padlock.'
        return f'{"Locked" if cmd == "lock" else "Unlocked"} {n} blocks.'
