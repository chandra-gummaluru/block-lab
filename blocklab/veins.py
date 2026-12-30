"""Ore grows back. When somebody mines ore, new ore of the same kind comes up in the rock nearby some while later,
when nobody's there to see it: not in the hole they left, so tunnels stay open. The rarer kinds take longer.
"""

import random

MINUTE = 60 * 20
# how long it takes, in ticks; or for some, in minutes
SOON = 25 * MINUTE
SLOW = {'iron_ore': 30, 'outpost:quartz_ore': 35, 'silver_ore': 60, 'gold_ore': 75}
ROCK = {'stone', 'granite', 'andesite', 'limestone', 'slate', 'marble', 'basalt', 'diorite', 'gneiss', 'sandstone'}
# only below this height; how far away everybody has to be; how often it's looked at, in ticks; and how many are
# remembered
DEEP, AWAY, EVERY, MOST = 50, 14, 100, 6000
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


class Veins:
    def __init__(self, room):
        self.room, self.rng = room, random.Random()

    def changed(self, x, y, z, old, new):
        w = self.room.world
        if (
            y < DEEP
            and (old.endswith('_ore') or old == 'clay')
            and not self.room.registry.blocks[self.room.registry.B[new]].solid
            and w.settings.get('oreGrowth', True)
        ):
            if any(w.block_name(x + a, y + b, z + c) in ROCK for a, b, c in SIX) and len(w.mined) < MOST:
                w.mined.append(
                    [
                        x,
                        y,
                        z,
                        old,
                        w.tick_count + int((SLOW[old] * MINUTE if old in SLOW else SOON) * self.rng.uniform(0.8, 1.4)),
                    ]
                )

    def tick(self):
        w = self.room.world
        if not w.mined or w.tick_count % EVERY or not w.settings.get('oreGrowth', True):
            return
        left = []
        for m in w.mined:
            x, y, z, ore, due = m
            if (
                due > w.tick_count
                or (x >> 4, z >> 4) not in w.chunks
                or any(
                    abs(p.pos[0] - x) < AWAY and abs(p.pos[2] - z) < AWAY and abs(p.pos[1] - y) < AWAY
                    for p in self.room.players.values()
                )
            ):
                left.append(m)
                continue
            if ore not in self.room.registry.B:
                continue
            near = [(x + a, y + b, z + c) for a in range(-3, 4) for b in range(-2, 4) for c in range(-3, 4)]
            free = [q for q in near if 0 < q[1] < DEEP and w.block_name(*q) in ROCK]
            # in the wall, where you'll see it
            bare = [
                q
                for q in free
                if any(
                    (q[0] + a >> 4, q[2] + c >> 4) in w.chunks and w.get_block(q[0] + a, q[1] + b, q[2] + c) == 0
                    for a, b, c in SIX
                )
            ]
            # and in a vein that's there already, if there is one
            beside = [q for q in bare if any(w.block_name(q[0] + a, q[1] + b, q[2] + c) == ore for a, b, c in SIX)]
            pick = beside or bare or free
            if pick:
                w.set_block(*self.rng.choice(pick), self.room.registry.B[ore])
        w.mined = left
