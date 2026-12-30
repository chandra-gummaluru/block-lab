"""Maps on the wall. A map shows the country as it is, from above: the server says what the top of every column is,
and the browser draws it (web/js/maps.js).

What's on it is the world's own setting 'map': {'area': [x0, z0, x1, z1], 'places': [[name, x, z, kind], ...]},
kind being 'place', or 'water' for a name that lies on the lake. In a world that has none, a map shows the country
round where it hangs.
"""

import base64

import numpy as np
from .worldgen import CHUNK, HEIGHT, LAYER

ROUND = (66, 44)  # how far a map with no area of its own reaches, each way
MOST = 256


class Maps:
    def __init__(self, room):
        self.room = room
        self.clear()

    # the tops of the chunks there have been maps of; who is waiting for one
    def clear(self):
        self.seen, self.waiting, self.drawn = {}, [], None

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
        x0, z0, x1, z1 = self.area(at)
        need = [(cx, cz) for cz in range(z0 >> 4, (z1 - 1 >> 4) + 1) for cx in range(x0 >> 4, (x1 - 1 >> 4) + 1)]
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
                't': 'map',
                'at': list(at),
                'x': x0,
                'z': z0,
                'w': x1 - x0,
                'h': z1 - z0,
                'ids': pack(ids.astype('<u2')),
                'high': pack(high),
                'places': (self.room.world.settings.get('map') or {}).get('places') or [],
            }
        )
