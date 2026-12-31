"""Maps on the wall. A map shows the country as it is, from above: the server says what the top of every column is,
and the browser draws it (web/js/maps.js).

What's on it is the world's own setting 'map': {'area': [x0, z0, x1, z1], 'places': [[name, x, z, kind], ...]},
kind being 'place', or 'water' for a name that lies on the lake. In a world that has none, a map shows the country
round where it hangs.

A field map is drawn as you walk: it shows only the country you've been in with one in your bag, and the places you mark on it.
Each player has their own, kept with the world.
"""

import base64
import math

import numpy as np
from .worldgen import CHUNK, HEIGHT, LAYER

ROUND = (66, 44)  # how far a map with no area of its own reaches, each way
MOST = 256


ACROSS = (88, 56)  # how much of the country a field map shows round you, each way
SIGHT = 2  # chunks round you that go on it
MARKS = 24


def add(c):
    """The field map and the compass. c: the Content that's being built (content.py)."""
    c.item('field_map', 'Field Map', stack=1)
    c.reg.items['field_map']['icon'] = {
        'pal': {'p': '#d9c79a', 'l': '#eadbb4', 'd': '#b8a270', 'g': '#7f9a5a', 'w': '#6fa0b4', 'r': '#a5301f'},
        'rows': ['', '.dd....dd....dd.', '.pldppldlppdllp.', '.pggpplwwppdllp.', '.gggglpwwwpdlgp.', '.ggggppdwwwpggp.', '.pggppldlwwwggp.', '.plpppldlpwwllp.', '.pldppldrpwwllp.', '.pldpprrrrpwwlp.', '.pldppldrppwwlp.', '.pggppldlppdwwp.', '.gggpplglppdlwp.', '.pldpggglppdllp.', '.dd....dd....dd.', ''],
    }
    c.item('compass', 'Compass', stack=1)
    c.reg.items['compass']['icon'] = {
        'pal': {'b': '#d4ae48', 'd': '#a88530', 'f': '#f0ead8', 'r': '#c0402c', 'k': '#3b4048'},
        'rows': ['', '.....bbbbbb.....', '...bbffffffbb...', '..bffffkffffbb..', '..bfffffffrfbb..', '.bffffffffrrffb.', '.bfffffffrrfffb.', '.bfffffbrrffffb.', '.bffffkkbfffffb.', '.bfffkkfffffffb.', '.bffkkffffffffd.', '..bfkffffffffd..', '..bbfffffffffd..', '...ddffffffdd...', '.....dddddd.....', ''],
    }
    c.shaped(['FFF', 'FCF', 'FFF'], {'F': 'plant_fiber', 'C': 'charcoal'}, 'field_map')
    c.shaped([' B ', 'BIB', ' B '], {'B': 'copper_ingot', 'I': 'iron_ingot'}, 'compass')


class Maps:
    def __init__(self, room):
        self.room = room
        self.charts = {}  # player's key -> {'seen': {(cx, cz)}, 'marks': [[name, x, z]]}
        self.clear()

    # the tops of the chunks there have been maps of; who is waiting for one
    def clear(self):
        self.seen, self.waiting, self.drawn = {}, [], None

    # ----- field maps -----
    def load(self, d):
        self.charts = {k: {'seen': {tuple(c) for c in v['seen']}, 'marks': v['marks']} for k, v in (d or {}).items()}

    def to_json(self):
        return {k: {'seen': sorted(map(list, v['seen'])), 'marks': v['marks']} for k, v in self.charts.items()}

    def message(self, p, m):
        op = m.get('op')
        c = self.charts.setdefault(p.key, {'seen': set(), 'marks': []})
        x, z = int(p.pos[0]) >> 4, int(p.pos[2]) >> 4
        if op == 'walk':
            c['seen'] |= {(x + a, z + b) for a in range(-SIGHT, SIGHT + 1) for b in range(-SIGHT, SIGHT + 1)}
            self.room.dirty = True
            return
        if op == 'mark' and isinstance(m.get('name'), str) and m['name'].strip() and len(c['marks']) < MARKS:
            c['marks'].append([m['name'].strip()[:24], int(math.floor(p.pos[0])), int(math.floor(p.pos[2]))])
            self.room.dirty = True
        elif op == 'rub' and isinstance(m.get('n'), int) and 0 <= m['n'] < len(c['marks']):
            c['marks'].pop(m['n'])
            self.room.dirty = True
        if (p, None) not in self.waiting:
            self.waiting.append((p, None))

    def area(self, at):
        got = (self.room.world.settings.get('map') or {}).get('area')
        x0, z0, x1, z1 = got or (at[0] - ROUND[0], at[2] - ROUND[1], at[0] + ROUND[0], at[2] + ROUND[1])
        return x0, z0, min(x1, x0 + MOST), min(z1, z0 + MOST)

    def ask(self, p, at):
        """Somebody is near a map. The answer comes when all of the country on it has been made (tick)."""
        b = self.room.registry.blocks[self.room.world.get_block(*at)]
        if b.name == 'wall_map' and (p, at) not in self.waiting:
            self.waiting.append((p, at))

    def top(self, cx, cz, make):
        """The block on top of each of a chunk's columns, and how high it is; plants and little things don't count."""
        w = self.room.world
        ch = w.chunk(cx, cz, generate=make)
        if ch is None:
            return self.seen.get((cx, cz))
        if self.drawn is None:
            self.drawn = np.array(
                [
                    bool(b)
                    and bool(i)
                    and not b.cross
                    and not b.flat
                    and b.shape not in ('model', 'pane', 'fence', 'carpet')
                    for i, b in enumerate(self.room.registry.blocks)
                ]
            )
        ids = np.frombuffer(ch.data, dtype=np.uint16).reshape(HEIGHT, LAYER)
        there = self.drawn[ids]
        y = np.where(there.any(axis=0), HEIGHT - 1 - np.argmax(there[::-1], axis=0), 0)
        self.seen[(cx, cz)] = got = (
            ids[y, np.arange(LAYER)].reshape(CHUNK, CHUNK),
            y.astype(np.uint8).reshape(CHUNK, CHUNK),
        )
        return got

    def tick(self):
        """One more chunk, if somebody is waiting for a map; and the map, when it's all there."""
        if not self.waiting:
            return
        p, at = self.waiting[0]
        if p.id not in self.room.players:
            self.waiting.pop(0)
            return
        chart = self.charts.get(p.key) if at is None else None
        mid = (int(p.pos[0]), 0, int(p.pos[2]))
        x0, z0, x1, z1 = self.area(at) if at else (mid[0] - ACROSS[0], mid[2] - ACROSS[1], mid[0] + ACROSS[0], mid[2] + ACROSS[1])
        need = [(cx, cz) for cz in range(z0 >> 4, (z1 - 1 >> 4) + 1) for cx in range(x0 >> 4, (x1 - 1 >> 4) + 1)]
        if chart:
            need = [c for c in need if c in chart['seen']]
        missing = next((c for c in need if c not in self.seen and c not in self.room.world.chunks), None)
        if missing:
            self.top(*missing, make=True)
            return
        self.waiting.pop(0)
        ids = np.zeros((z1 - z0, x1 - x0), np.uint16)
        high = np.zeros((z1 - z0, x1 - x0), np.uint8)
        for cx, cz in need:
            a, b = self.top(cx, cz, make=False)
            X, Z = cx * CHUNK, cz * CHUNK
            u0, u1, v0, v1 = max(x0, X), min(x1, X + CHUNK), max(z0, Z), min(z1, Z + CHUNK)
            for to, from_ in ((ids, a), (high, b)):
                to[v0 - z0 : v1 - z0, u0 - x0 : u1 - x0] = from_[v0 - Z : v1 - Z, u0 - X : u1 - X]
        pack = lambda a: base64.b64encode(a.tobytes()).decode()
        p.send(
            {
                't': 'map' if at else 'chart',
                'at': list(at or ()),
                'x': x0,
                'z': z0,
                'w': x1 - x0,
                'h': z1 - z0,
                'ids': pack(ids.astype('<u2')),
                'high': pack(high),
                'places': chart['marks'] if chart else (self.room.world.settings.get('map') or {}).get('places') or [],
            }
        )
