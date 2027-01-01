"""A world: its chunks, the changes made to it, and the rules that run on it.

Everything that changes the world goes through World.set_block, which records the change (so it is saved),
queues updates for the block and its neighbours, and tells listeners (the server sends changes to players).
The world advances in ticks (20 per second): world.tick() runs due scheduled ticks and queued updates.
"""

import re
from collections import deque
from array import array

import numpy as np
from .noise import Rng
from .worldgen import Generator, CHUNK, HEIGHT, LAYER, SEA, FLAT_H
from . import rules

DEFAULT_SETTINGS = {
    'worldType': 'normal',
    'weather': True,
    'animals': True,
    'predators': True,
    'hunger': True,
    'thirst': True,
    'temperature': True,
    'fatigue': True,
    'needs': 1,  # how fast food, water and energy go down: 1 as usual, 0.5 half as fast
    'spoilage': True,
    'injuries': True,
    'durability': True,
    'daylight': True,
    'fallDamage': True,
    'geology': True,
    'oreGrowth': True,
    'treesFall': True,
    'trees': 'natural',  # worlds made before there were any keep the ones they have
    'ruins': True,  # (not in worlds from before there were any)
    'season': 'cycle',  # or one it stays at, or 'none' (seasons.py)
    # how long a torch burns in somebody's hand (0: for ever, and you can leave it standing)
    'torchMinutes': 0,
    'dayLength': 0,  # how many seconds a day and a night take (0: as long as usual)
    'electricity': True,  # gates, chips and lights only work on a power cable (not in worlds from before there was one)
    'uncraftable': [],  # what can't be made here, by name: for things there should be only so many of
    'story': None,  # which story its labs tell (mods.py: STORY)
}
MAX_UPDATES_PER_TICK = 4096
DIRS6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


class Chunk:
    __slots__ = ('cx', 'cz', 'data', 'meta', 'biome', 'tint', 'temp', 'top', 'max_y')

    def __init__(self, cx, cz, data, biome, tint, temp, meta=None):
        self.cx, self.cz = cx, cz
        # block id per cell (x + z*16 + y*256), 16-bit
        self.data = array('H', np.ascontiguousarray(data, dtype='<u2').tobytes())
        self.meta = (
            bytearray(len(self.data)) if meta is None else bytearray(meta.tobytes())
        )  # a 0-255 state number per cell (water level, custom state)
        self.biome = bytes(biome.tobytes())  # biome index per column
        # sRGB grass/foliage/water per column
        self.tint = np.clip(np.round(tint * 255), 0, 255).astype(np.uint8).tobytes()
        self.temp = np.clip(np.round(temp * 255), 0, 255).astype(np.uint8).tobytes()  # temperature per column, 0..255
        self.top = bytearray(LAYER)  # highest non-air y per column
        self.max_y = 0

    def refresh_tops(self):
        a = np.frombuffer(self.data, dtype=np.uint16).reshape(HEIGHT, LAYER)
        filled = a != 0
        tops = np.where(filled.any(axis=0), HEIGHT - 1 - np.argmax(filled[::-1], axis=0), 0)
        self.top = bytearray(tops.astype(np.uint8).tobytes())
        self.max_y = int(tops.max())


# the end of a block's name that only says how it's doing now
STATE = re.compile(r'(_(on|off|lit|wet|out|up|in|warm|hot|full|empty|open|down|\d+))+$')
# blocks that go by another name than in worlds saved before (mods add theirs: api.blocks.renamed)
RENAMED = {'outpost:book_stand': 'book_stand'}


class World:
    def __init__(self, registry, seed=1337, settings=None):
        self.reg = registry
        self.seed = int(seed)
        self.settings = {**DEFAULT_SETTINGS, **(settings or {})}
        self.signs = {}  # 'x,y,z' -> what's written on the sign there
        # (x, y, z) -> {'o': the sides of that block a wire comes out of, a bit for each of DIRS6, 'p': {side: [name,
        # turn]}, its cover plates, 'w': True if it's power cable}
        self.conduits = {}
        self.locks = {}  # (x, y, z) -> what can't be taken out there, by its base (locks.py)
        self.unlocked = False  # while staff change something in a group's copy
        self.lit = set()  # the ones of those that carry a 1 now (see circuits)
        self.on_conduit = lambda at, v: None
        # 'x,y,z' -> what a chest, barrel or shelves there holds: a list of slots, None or {item, count}
        self.boxes = {}
        self.on_nuts = None  # fn(x, y, z): a pile of nuts had its turn (farm.py)
        self.jobs = {}  # 'x,y,z' -> what a furnace or kiln there is making: {out: [item, n], start: tick, dur: ticks}
        # ore that was mined, and when some comes up again nearby: [x, y, z, name, tick] (see veins.py)
        self.mined = []
        self.woods = []  # trees that are down, or growing (see forest.py)
        self.gen = Generator(
            registry,
            self.seed,
            self.settings['worldType'],
            self.settings.get('geology', True),
            self.settings.get('land'),
            self.settings.get('trees'),
            self.settings.get('ruins'),
        )
        self.chunks = {}  # (cx, cz) -> Chunk
        self.edits = {}  # (cx, cz) -> {cell index: id | meta << 16}; the changes, saved with the world
        self.tick_count = 0
        self.damp = False  # it's raining, or has just rained (the room says so)
        self.rng = Rng(self.seed ^ 0x5BD1E995)
        self.updates = deque()
        self.scheduled = {}  # tick -> (set of positions, list of positions)
        self.cause = 'script'  # who is changing blocks right now: 'player', 'update', 'script'
        self.actor = None  # the player (a PlayerRef) whose action is being handled, if any
        self.listeners = []  # fn(x, y, z, old_id, new_id, meta, cause)
        self.on_error = lambda msg: print('[rule]', msg)

    # ----- reading -----
    def random(self):
        """Seeded random number in [0, 1). Rules use this, never Python's random module, so runs repeat exactly."""
        return self.rng()

    def chunk(self, cx, cz, generate=True):
        ch = self.chunks.get((cx, cz))
        if ch is None and generate:
            ch = Chunk(cx, cz, *self.gen.generate(cx, cz))
            for i, v in self.edits.get((cx, cz), {}).items():
                ch.data[i] = v & 0xFFFF
                ch.meta[i] = v >> 16
            ch.refresh_tops()
            self.chunks[(cx, cz)] = ch
        return ch

    def get_block(self, x, y, z):
        if y < 0:
            return self.reg.B['bedrock']
        if y >= HEIGHT:
            return 0
        ch = self.chunks.get((x >> 4, z >> 4))
        return ch.data[(x & 15) + (z & 15) * CHUNK + y * LAYER] if ch else 0

    def get_meta(self, x, y, z):
        if y < 0 or y >= HEIGHT:
            return 0
        ch = self.chunks.get((x >> 4, z >> 4))
        return ch.meta[(x & 15) + (z & 15) * CHUNK + y * LAYER] if ch else 0

    def block_name(self, x, y, z):
        return self.reg.blocks[self.get_block(x, y, z)].name

    def top_at(self, x, z):
        ch = self.chunk(x >> 4, z >> 4)
        return ch.top[(x & 15) + (z & 15) * CHUNK]

    def biome_at(self, x, z):
        return self.reg.biomes[self.gen.column_info(int(x), int(z))[7]]

    # ----- locks -----
    def base(self, id):
        """A block by the name it has however it's doing: on or off, wet or dry, full or empty."""
        b = self.reg.blocks[id]
        got = b.extra.get('base')
        if got is None:
            n = b.name
            drop = b.drops[0][0] if b.drops and len(b.drops) == 1 else None
            if n in ('grass', 'dirt'):
                n = 'dirt'  # (grass dies under something solid, and comes back)
            elif 'state' in self.reg.items.get(n, {}):
                n = self.reg.items[n]['state']
            elif ':' in n and isinstance(drop, str) and ':' in drop:
                n = drop
            elif ':' not in n or b.drops is not None:
                n = STATE.sub('', n)
            got = b.extra['base'] = n
        return got

    def locked(self, at):
        """Whether the block here can't be taken out."""
        want = self.locks.get(at)
        return want is not None and want == self.base(self.get_block(*at))

    @staticmethod
    def read_locks(d):
        return {tuple(map(int, k.split(','))): str(n) for k, n in (d or {}).items()}

    # ----- changing -----
    def set_block(self, x, y, z, id, meta=0):
        """Change a block. Returns False if it is outside the world or in a chunk that isn't loaded."""
        if not (0 <= y < HEIGHT) or not (0 <= id < len(self.reg.blocks)):
            return False
        x, y, z, meta = int(x), int(y), int(z), int(meta) & 255
        ch = self.chunks.get((x >> 4, z >> 4))
        if ch is None:
            return False
        col = (x & 15) + (z & 15) * CHUNK
        i = col + y * LAYER
        old = ch.data[i]
        if old == id and ch.meta[i] == meta:
            return True
        if old != id and self.locks and not self.unlocked and self.locked((x, y, z)) and self.base(id) != self.base(old):
            return False
        ch.data[i] = id
        ch.meta[i] = meta
        if y > ch.max_y:
            ch.max_y = y
        if id and y > ch.top[col]:
            ch.top[col] = y
        elif not id and y == ch.top[col]:
            t = y
            while t > 0 and not ch.data[col + t * LAYER]:
                t -= 1
            ch.top[col] = t
        self.edits.setdefault((x >> 4, z >> 4), {})[i] = id | (meta << 16)
        self.updates.append((x, y, z))
        for dx, dy, dz in DIRS6:
            self.updates.append((x + dx, y + dy, z + dz))
        if self.signs and old != id:
            self.signs.pop(f'{x},{y},{z}', None)
        if self.conduits and (x, y, z) in self.conduits and not self.takes_conduit(id):
            self.set_conduit((x, y, z), None)
        for fn in self.listeners:
            fn(x, y, z, old, id, meta, self.cause)
        return True

    # ----- conduits and cover plates: a wire through a block, and a named plug point on a side of it. The block
    # itself stays what it is -----
    def takes_conduit(self, id):
        """Whether a wire can go through this kind of block: a full, solid one that does nothing of its own."""
        b = self.reg.blocks[id]
        return bool(
            id
            and b.opaque
            and b.solid
            and not b.on_use
            and not b.station
            and not b.extra.get('container')
            and b.name not in ('crafting_table', 'bedrock')
        )

    def set_conduit(self, at, v):
        """v: {'o': open sides, 'p': plates}, or None. With nothing open and no plate there's nothing left of it."""
        at = tuple(at)
        v = (
            {'o': int(v.get('o', 0)) & 63, 'p': dict(v.get('p') or {}), **({'w': True} if v.get('w') else {})}
            if v and (v.get('o') or v.get('p'))
            else None
        )
        if v:
            self.conduits[at] = v
        elif self.conduits.pop(at, None) is None:
            return
        if not v:
            self.lit.discard(at)
        self.on_conduit(at, v)

    def fit(self, at, side, op, name='', turn=0):
        """What a player does to one side of a block: 'open' (with a conduit in hand: the side opens and so does the
        one across from it, or on one that has a wire already the side opens or closes), 'plate', 'name' or 'out'
        (with pliers). As fitted() in web/js/engine.js.
        """
        old = self.conduits.get(at)
        v = {**old, 'p': dict(old['p'])} if old else {'o': 0, 'p': {}}
        if op == 'open':
            v['o'] = v['o'] ^ 1 << side if v['o'] else 1 << side | 1 << (side ^ 1)
        elif op == 'plate':
            v['p'].setdefault(side, ['', turn & 3])
        elif op == 'name' and side in v['p']:
            v['p'][side] = [' '.join(str(name).split())[:24], v['p'][side][1]]
        elif op == 'out':
            if side in v['p']:
                del v['p'][side]
            elif v['o'] >> side & 1:
                v['o'] ^= 1 << side
            else:
                v['o'] = 0
        self.set_conduit(at, v)

    @staticmethod
    def conduit_json(v):
        return [
            v['o'],
            *([{str(k): p for k, p in v['p'].items()}] if v['p'] or v.get('w') else []),
            *([1] if v.get('w') else []),
        ]

    def schedule_tick(self, x, y, z, delay=1):
        t = self.tick_count + max(1, int(delay))
        seen, lst = self.scheduled.setdefault(t, (set(), []))
        if (x, y, z) not in seen:
            seen.add((x, y, z))
            lst.append((x, y, z))

    def clear_updates(self):
        self.updates.clear()
        self.scheduled.clear()

    # ----- time -----
    def _run(self, b, hook, x, y, z):
        fn = getattr(b, hook)
        try:
            fn(self, x, y, z)
        except Exception as e:
            self.on_error(f'{b.name}.{hook} at {x} {y} {z}: {e!r}')
            # a broken mod rule is switched off rather than failing every tick
            if b.mod:
                setattr(b, hook, None)

    def process_updates(self):
        """Scheduled ticks that are due, then up to MAX_UPDATES_PER_TICK queued updates."""
        prev, self.cause = self.cause, 'update'
        due = self.scheduled.pop(self.tick_count, None)
        if due:
            for x, y, z in due[1]:
                b = self.reg.blocks[self.get_block(x, y, z)]
                if b.on_tick:
                    self._run(b, 'on_tick', x, y, z)
        budget = MAX_UPDATES_PER_TICK
        while self.updates and budget > 0:
            budget -= 1
            x, y, z = self.updates.popleft()
            b = self.reg.blocks[self.get_block(x, y, z)]
            if b.on_update:
                self._run(b, 'on_update', x, y, z)
        self.cause = prev

    def random_ticks(self, cx, cz, radius):
        """A few random blocks in the chunks around (cx, cz) get a chance to grow or decay."""
        prev, self.cause = self.cause, 'update'
        for dz in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                ch = self.chunks.get((cx + dx, cz + dz))
                if ch is None:
                    continue
                n = LAYER * (ch.max_y + 1)
                for _ in range(12):
                    i = int(self.rng() * n)
                    id = ch.data[i]
                    if not id:
                        continue
                    b = self.reg.blocks[id]
                    if not b.on_random_tick:
                        continue
                    col = i % LAYER
                    self._run(b, 'on_random_tick', ch.cx * CHUNK + (col & 15), i // LAYER, ch.cz * CHUNK + (col >> 4))
        self.cause = prev

    def tick(self):
        """Advance one tick: block rules. (The server adds time of day, weather and players around this.)"""
        self.process_updates()
        self.tick_count += 1

    # ----- saving -----
    def edits_to_json(self):
        return {f'{cx},{cz}': [[i, v] for i, v in m.items()] for (cx, cz), m in self.edits.items()}

    def edits_from_json(self, obj, block_names=None, version=4):
        """Load saved changes. If the file lists block names, ids are translated to this registry's ids.
        Files before version 4 packed id | meta << 8 (one-byte ids); now it's id | meta << 16."""
        mp = [self.reg.B.get(RENAMED.get(n, n), 0) for n in block_names] if block_names else None
        shift = 16 if version >= 4 else 8
        mask = (1 << shift) - 1
        self.edits = {}
        for k, lst in (obj or {}).items():
            cx, cz = map(int, k.split(','))
            m = {}
            for i, v in lst:
                bid, meta = v & mask, v >> shift
                if mp:
                    bid = mp[bid] if bid < len(mp) else 0
                m[int(i)] = bid | (meta << 16)
            self.edits[(cx, cz)] = m

    def to_json(self):
        return {
            'format': 'blocklab-world',
            'version': 4,
            'seed': self.seed,
            'settings': self.settings,
            'tick': self.tick_count,
            'rng': self.rng.get_state(),
            'edits': self.edits_to_json(),
            'blockNames': self.reg.names(),
            'jobs': self.jobs,
            'boxes': self.boxes,
            'signs': self.signs,
            'mined': self.mined,
            'woods': self.woods,
            'conduits': {','.join(map(str, at)): self.conduit_json(v) for at, v in self.conduits.items()},
            'locks': {','.join(map(str, at)): n for at, n in self.locks.items()},
        }

    @classmethod
    def from_json(cls, registry, d):
        settings = dict(d.get('settings') or {})
        settings.setdefault('trees', None)
        settings.setdefault('ruins', False)
        settings.setdefault('geology', False)  # worlds saved before real rock existed keep their plain stone
        w = cls(registry, d.get('seed', 1337), settings)
        w.tick_count = int(d.get('tick', 0))
        if 'rng' in d:
            w.rng.set_state(d['rng'])
        w.edits_from_json(d.get('edits'), d.get('blockNames'), int(d.get('version', 3)))
        w.boxes = {k: v for k, v in (d.get('boxes') or {}).items() if isinstance(v, list)}
        w.signs = {k: v for k, v in (d.get('signs') or {}).items() if isinstance(v, str)}
        for k, v in (d.get('conduits') or {}).items():
            w.conduits[tuple(map(int, k.split(',')))] = {
                'o': int(v[0]),
                'p': {int(s): [str(p[0]), int(p[1])] for s, p in (v[1] if len(v) > 1 else {}).items()},
                **({'w': True} if len(v) > 2 else {}),
            }
        w.locks = cls.read_locks(d.get('locks'))
        w.jobs = {
            k: j
            for k, j in (d.get('jobs') or {}).items()
            if isinstance(j, dict) and ('out' in j or 'done' in j or 'wood' in j)
        }
        w.woods = [t for t in d.get('woods') or [] if isinstance(t, dict) and 'due' in t]
        w.mined = [
            [int(m[0]), int(m[1]), int(m[2]), str(m[3]), int(m[4])]
            for m in d.get('mined') or []
            if isinstance(m, list) and len(m) == 5
        ]
        return w

    # ----- finding places -----
    def spawn_point(self):
        """Where to start: the world's own spot (the setting 'spawn'), or a dry place near the middle."""
        at = self.settings.get('spawn')
        if isinstance(at, (list, tuple)) and len(at) == 3:
            return tuple(float(v) for v in at)
        if self.settings['worldType'] != 'normal':
            return (0.5, FLAT_H + 1, 0.5)
        for r in range(0, 400, 8):
            for k in range(max(1, r // 4)):
                import math

                a = k / max(1, r // 4) * math.pi * 2
                x, z = round(math.cos(a) * r), round(math.sin(a) * r)
                h = self.gen.column_info(x, z)[0]
                if h > SEA + 1:
                    return (x + 0.5, h + 1, z + 0.5)
        return (0.5, SEA + 2, 0.5)


def make_world(registry, seed=1337, settings=None):
    w = World(registry, seed, settings)
    rules.install(registry)
    return w
