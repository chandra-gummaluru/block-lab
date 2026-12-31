"""World generation: terrain height, climate and biome per column, caves, ores, trees and plants.

A chunk is 16 x 16 columns and 128 blocks high. Cell i = x + z * 16 + y * 256 (x, z within the chunk).
Generation is a pure function of the seed and position, and gives exactly the blocks the original JavaScript
version did, so existing seeds keep their worlds.
"""

import math
import queue
import random
import threading
from functools import lru_cache
import numpy as np
from collections import OrderedDict

SHARING = threading.Lock()
SHARED_CHUNKS, SHARED_MAX = OrderedDict(), 1500  # about 60 MB of recently made terrain
from .noise import (
    hash3,
    hash3_v,
    noise2,
    noise2_v,
    noise3,
    noise3_v,
    fbm2,
    fbm2_v,
    smooth,
    smooth_v,
    clamp01,
    lerp,
    js_round,
)

from . import caves, forest, homes, ruins
from .land import make_land
from .trees import REACH, grow

CHUNK, HEIGHT, SEA = 16, 128, 40
LAYER = CHUNK * CHUNK
FLAT_H = 40
FLAT4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
BAND = [
    'terracotta',
    'terracotta_red',
    'terracotta',
    'terracotta_light',
    'terracotta_red',
    'terracotta',
    'terracotta_light',
]

# [tree, bush/berry, flower, grass, dead bush] chances per column
DECOR = {
    'plains': [0.005, 0.006, 0.04, 0.3, 0],
    'forest': [0.04, 0.004, 0.01, 0.14, 0],
    'birch_forest': [0.04, 0, 0.05, 0.16, 0],
    'taiga': [0.04, 0.008, 0, 0.16, 0],
    'snowy_taiga': [0.032, 0, 0, 0, 0],
    'tundra': [0.002, 0, 0, 0, 0],
    'jungle': [0.05, 0, 0.01, 0.3, 0],
    'savanna': [0.008, 0, 0.005, 0.4, 0],
    'swamp': [0.014, 0, 0.03, 0.12, 0],
    'desert': [0.006, 0, 0, 0, 0.012],
    'badlands': [0.002, 0, 0, 0, 0.025],
    'mountains': [0.004, 0, 0.005, 0.06, 0],
}
UNDER = {
    'plains': [0.004, 0.01],
    'forest': [0.06, 0.04],
    'birch_forest': [0.05, 0.02],
    'taiga': [0.12, 0.02],
    'snowy_taiga': [0.02, 0],
    # [fern, shrub]
    'jungle': [0.1, 0.16],
    'savanna': [0, 0.03],
    'swamp': [0.05, 0.03],
    'mountains': [0.02, 0.01],
}
REEDY = {
    'plains': 0.25,
    'forest': 0.2,
    'birch_forest': 0.2,
    'swamp': 0.45,
    'jungle': 0.3,
    'savanna': 0.1,
    'river': 0.3,
    'beach': 0.05,
}
FLOWERS = {'swamp': ['flower_blue'], 'birch_forest': ['flower_yellow', 'flower_red', 'flower_blue']}
FORAGE = {  # [brown mushroom, red mushroom, fallen fruit or nuts, wild carrot/potato]
    'plains': [0, 0, 0.002, 0.006],
    'forest': [0.008, 0.004, 0.01, 0.002],
    'birch_forest': [0.006, 0.003, 0.008, 0.002],
    'taiga': [0.01, 0.005, 0.006, 0],
    'snowy_taiga': [0.004, 0.002, 0.004, 0],
    'jungle': [0.004, 0.003, 0.012, 0.002],
    'swamp': [0.012, 0.008, 0, 0],
    'savanna': [0, 0, 0.002, 0.004],
    'mountains': [0.002, 0.001, 0, 0.002],
}
# What grows where, for worlds with natural trees: [share, shape (trees.py), wood, leaves, room it keeps around it]
_L, _N, _J = 'leaves', 'spruce_leaves', 'jungle_leaves'
_FIRS = [
    [0.5, 'fir', 'spruce_log', _N, 3],
    [0.18, 'pine', 'pine_log', _N, 3],
    [0.14, 'old fir', 'spruce_log', _N, 5],
    [0.12, 'young fir', 'spruce_log', _N, 2],
    [0.07, 'bush', 'spruce_log', _N, 1],
]
GROVES = {
    'plains': [
        [0.45, 'oak', 'log', _L, 5],
        [0.2, 'old oak', 'log', _L, 7],
        [0.15, 'young oak', 'log', _L, 3],
        [0.21, 'bush', 'log', _L, 1],
    ],
    'forest': [
        [0.42, 'oak', 'log', _L, 4],
        [0.16, 'birch', 'birch_log', _L, 3],
        [0.13, 'old oak', 'log', _L, 6],
        [0.17, 'young oak', 'log', _L, 2],
        [0.13, 'bush', 'log', _L, 1],
    ],
    'birch_forest': [
        [0.75, 'birch', 'birch_log', _L, 3],
        [0.12, 'oak', 'log', _L, 4],
        [0.14, 'bush', 'log', _L, 1],
    ],
    'taiga': _FIRS,
    'snowy_taiga': _FIRS,
    'tundra': _FIRS,
    'mountains': _FIRS,
    'jungle': [
        [0.46, 'jungle', 'jungle_log', _J, 4],
        [0.14, 'jungle giant', 'jungle_log', _J, 7],
        [0.41, 'bush', 'jungle_log', _J, 1],
    ],
    'savanna': [[0.62, 'acacia', 'acacia_log', _L, 5], [0.39, 'bush', 'acacia_log', _L, 1]],
    'swamp': [[0.8, 'swamp', 'log', _L, 5], [0.21, 'bush', 'log', _L, 1]],
    'desert': [[1.01, 'cactus', 'cactus', _L, 2]],
    'badlands': [[1.01, 'cactus', 'cactus', _L, 2]],
}
# how many try to grow, against the most there can be. (Those without room don't.)
CROWDED = {
    k: min(1, DECOR[k][0] / 0.05 * n) for k, n in {**dict.fromkeys(GROVES, 1.6), 'desert': 1, 'badlands': 1}.items()
}
FRUIT = {'birch_forest': 'nut_pile', 'taiga': 'nut_pile', 'snowy_taiga': 'nut_pile'}
SANDY = ('ocean', 'river', 'frozen_river', 'frozen_ocean', 'beach', 'snowy_beach')


class ChunkMaker:
    """Makes terrain ahead of time on a thread of its own, so that the worlds keep ticking while somebody flies over new
    land. What it has made is in SHARED_CHUNKS, where the worlds find it.
    """

    AHEAD = 6  # pieces asked for and not there yet: few, because by then somebody may have flown on

    def __init__(self):
        self.asked, self.todo = set(), queue.SimpleQueue()
        threading.Thread(target=self._run, name='terrain', daemon=True).start()

    def ask(self, gen, cx, cz):
        """Asks for one, unless enough of them are on their way."""
        k = gen._key(cx, cz)
        if k not in self.asked and len(self.asked) < self.AHEAD:
            self.asked.add(k)
            self.todo.put((k, gen, cx, cz))

    def _run(self):
        while True:
            k, gen, cx, cz = self.todo.get()
            try:
                gen.generate(cx, cz)
            except Exception as e:
                print('[error] terrain:', repr(e))
            finally:
                self.asked.discard(k)


class Generator:
    """Generates chunks for one seed and world type."""

    def __init__(self, registry, seed, world_type='normal', geology=False, land=None, trees=None, old=False):
        """geology: real rock types underground, clay by water, sandstone under deserts (worlds made before it existed
        keep plain stone, so their unchanged terrain stays the same). land: a landscape laid over it (see land.py). trees: 'natural' for the ones that
        grow (trees.py); worlds made before those keep the shapes they had, further down here."""
        self.reg, self.seed, self.world_type, self.geology = registry, int(seed), world_type, bool(geology)
        self.BI = {b['key']: i for i, b in enumerate(registry.biomes)}
        self.keys = [b['key'] for b in registry.biomes]
        self.natural = trees == 'natural'
        self.ruins = bool(old) and not land and world_type == 'normal'
        self.land = make_land(land, self)
        self.column_info = lru_cache(maxsize=65536)(self._column_info)
        self.tree_at = lru_cache(maxsize=4096)(self._tree_at)

    # ----- climate, height and biome of a column -----
    def _column_info(self, x, z):
        """(h, t, m, mnt, swamp, river, bad, biome) for one column."""
        S = self.seed
        if self.world_type != 'normal':
            return (FLAT_H, 0.55, 0.4, 0, 0, 0, 0, self.BI['plains'])
        t = clamp01((fbm2(x / 640, z / 640, 3, S + 11) - 0.5) * 2.1 + 0.5)
        m = clamp01((fbm2(x / 520 + 50, z / 520 + 50, 3, S + 23) - 0.5) * 2.2 + 0.5)
        cont = fbm2(x / 380, z / 380, 4, S + 1)
        detail = fbm2(x / 40, z / 40, 3, S + 2)
        rough = fbm2(x / 220, z / 220, 2, S + 6)
        mnt = clamp01((noise2(x / 460, z / 460, S + 3) - 0.6) / 0.22)
        ridge = 1 - abs(fbm2(x / 90, z / 90, 4, S + 4) * 2 - 1)
        h = SEA + (cont - 0.46) * 90 + (detail - 0.5) * (4 + 14 * rough) + mnt * mnt * ridge * 56
        swamp = smooth(0.66, 0.78, m) * smooth(0.36, 0.46, t) * (1 - smooth(0.62, 0.72, t)) * (1 - mnt)
        if h > SEA - 2:
            h = lerp(h, SEA + 0.6 + (detail - 0.5) * 2.5, swamp * 0.9)
        rv = abs(fbm2(x / 280, z / 280, 3, S + 8) - 0.5)
        river = (1 - smooth(0.005, 0.013, rv)) * (1 - mnt * 0.85)
        if h > SEA - 3:
            h = lerp(h, SEA - 3, river)
        bad = (
            smooth(0.64, 0.74, t)
            * (1 - smooth(0.32, 0.42, m))
            * smooth(0.54, 0.66, noise2(x / 300, z / 300, S + 41))
            * (1 - mnt)
        )
        if bad > 0 and h > SEA + 1:
            mesa = fbm2(x / 70, z / 70, 3, S + 50)
            if mesa > 0.5:
                h += math.floor((mesa - 0.5) * 90 * bad / 4) * 4
        if self.land:
            h, mnt = (
                float(v[0])
                for v in self.land.heights(np.array([float(x)]), np.array([float(z)]), np.array([h]), np.array([mnt]))
            )
        h = max(4, min(HEIGHT - 20, js_round(h)))
        jt = (noise2(x / 6, z / 6, S + 90) - 0.5) * 0.09 + (hash3(x, 0, z, S + 91) - 0.5) * 0.012
        jm = (noise2(x / 6, z / 6, S + 92) - 0.5) * 0.09 + (hash3(x, 0, z, S + 93) - 0.5) * 0.012
        biome = self._pick_biome(x, z, h, t + jt, m + jm, mnt + jt, swamp + jm * 3, river, bad + jt * 3)
        if self.land and self.land.woods:
            biome = int(self.land.biomes(np.array([float(x)]), np.array([float(z)]), np.array([biome]))[0])
        return (h, t, m, mnt, swamp, river, bad, biome)

    def _pick_biome(self, x, z, h, t, m, mnt, swamp, river, bad):
        BI, cold = self.BI, t < 0.2
        if river > 0.5 and h <= SEA:
            return BI['frozen_river'] if cold else BI['river']
        if h < SEA - 1:
            return BI['frozen_ocean'] if cold else BI['deep_ocean'] if h < SEA - 14 else BI['ocean']
        if h <= SEA + 1 and swamp < 0.5:
            return BI['snowy_beach'] if cold else BI['beach']
        if mnt > 0.5 and h > SEA + 30:
            return BI['peaks'] if h > SEA + 50 else BI['mountains']
        if swamp > 0.5:
            return BI['swamp']
        if bad > 0.5:
            return BI['badlands']
        if cold:
            return BI['snowy_taiga'] if m > 0.5 else BI['tundra']
        if t < 0.32:
            return BI['taiga']
        if t > 0.68:
            if m < 0.38:
                return BI['desert']
            return BI['jungle'] if m > 0.6 else BI['savanna']
        if m < 0.46:
            return BI['plains']
        return BI['birch_forest'] if noise2(x / 260, z / 260, self.seed + 43) > 0.6 else BI['forest']

    def column_info_v(self, x, z):
        """column_info for arrays of columns at once. Returns a dict of arrays."""
        S, n = self.seed, np.shape(x)
        x = np.asarray(x, dtype=np.float64)
        z = np.asarray(z, dtype=np.float64)
        if self.world_type != 'normal':
            f = lambda v: np.full(n, v, dtype=np.float64)
            return {
                'h': np.full(n, FLAT_H, dtype=np.int64),
                't': f(0.55),
                'm': f(0.4),
                'mnt': f(0),
                'swamp': f(0),
                'river': f(0),
                'bad': f(0),
                'biome': np.full(n, self.BI['plains'], dtype=np.int64),
            }
        t = np.clip((fbm2_v(x / 640, z / 640, 3, S + 11) - 0.5) * 2.1 + 0.5, 0, 1)
        m = np.clip((fbm2_v(x / 520 + 50, z / 520 + 50, 3, S + 23) - 0.5) * 2.2 + 0.5, 0, 1)
        cont = fbm2_v(x / 380, z / 380, 4, S + 1)
        detail = fbm2_v(x / 40, z / 40, 3, S + 2)
        rough = fbm2_v(x / 220, z / 220, 2, S + 6)
        mnt = np.clip((noise2_v(x / 460, z / 460, S + 3) - 0.6) / 0.22, 0, 1)
        ridge = 1 - np.abs(fbm2_v(x / 90, z / 90, 4, S + 4) * 2 - 1)
        h = SEA + (cont - 0.46) * 90 + (detail - 0.5) * (4 + 14 * rough) + mnt * mnt * ridge * 56
        swamp = smooth_v(0.66, 0.78, m) * smooth_v(0.36, 0.46, t) * (1 - smooth_v(0.62, 0.72, t)) * (1 - mnt)
        h = np.where(h > SEA - 2, lerp(h, SEA + 0.6 + (detail - 0.5) * 2.5, swamp * 0.9), h)
        rv = np.abs(fbm2_v(x / 280, z / 280, 3, S + 8) - 0.5)
        river = (1 - smooth_v(0.005, 0.013, rv)) * (1 - mnt * 0.85)
        h = np.where(h > SEA - 3, lerp(h, SEA - 3, river), h)
        bad = (
            smooth_v(0.64, 0.74, t)
            * (1 - smooth_v(0.32, 0.42, m))
            * smooth_v(0.54, 0.66, noise2_v(x / 300, z / 300, S + 41))
            * (1 - mnt)
        )
        mesa = fbm2_v(x / 70, z / 70, 3, S + 50)
        h = np.where((bad > 0) & (h > SEA + 1) & (mesa > 0.5), h + np.floor((mesa - 0.5) * 90 * bad / 4) * 4, h)
        if self.land:
            h, mnt = self.land.heights(x, z, h, mnt)
        h = np.maximum(4, np.minimum(HEIGHT - 20, np.floor(h + 0.5))).astype(np.int64)
        xi, zi = x.astype(np.int64), z.astype(np.int64)
        jt = (noise2_v(x / 6, z / 6, S + 90) - 0.5) * 0.09 + (hash3_v(xi, 0, zi, S + 91) - 0.5) * 0.012
        jm = (noise2_v(x / 6, z / 6, S + 92) - 0.5) * 0.09 + (hash3_v(xi, 0, zi, S + 93) - 0.5) * 0.012
        T, Mo, MN, SW, BD = t + jt, m + jm, mnt + jt, swamp + jm * 3, bad + jt * 3
        BI, cold = self.BI, T < 0.2
        birch = noise2_v(x / 260, z / 260, S + 43) > 0.6
        conds = [
            (river > 0.5) & (h <= SEA),
            h < SEA - 1,
            (h <= SEA + 1) & (SW < 0.5),
            (MN > 0.5) & (h > SEA + 30),
            SW > 0.5,
            BD > 0.5,
            cold,
            T < 0.32,
            (T > 0.68) & (Mo < 0.38),
            T > 0.68,
            Mo < 0.46,
        ]
        choices = [
            np.where(cold, BI['frozen_river'], BI['river']),
            np.where(cold, BI['frozen_ocean'], np.where(h < SEA - 14, BI['deep_ocean'], BI['ocean'])),
            np.where(cold, BI['snowy_beach'], BI['beach']),
            np.where(h > SEA + 50, BI['peaks'], BI['mountains']),
            BI['swamp'],
            BI['badlands'],
            np.where(Mo > 0.5, BI['snowy_taiga'], BI['tundra']),
            BI['taiga'],
            BI['desert'],
            np.where(Mo > 0.6, BI['jungle'], BI['savanna']),
            BI['plains'],
        ]
        biome = np.select(conds, choices, np.where(birch, BI['birch_forest'], BI['forest'])).astype(np.int64)
        if self.land and self.land.woods:
            biome = self.land.biomes(x, z, biome).astype(np.int64)
        return {'h': h, 't': t, 'm': m, 'mnt': mnt, 'swamp': swamp, 'river': river, 'bad': bad, 'biome': biome}

    def is_cave(self, x, y, z):
        a = noise3(x / 28, y / 18, z / 28, self.seed + 31)
        if abs(a - 0.5) > 0.05:
            return False
        return abs(noise3(x / 28, y / 18, z / 28, self.seed + 47) - 0.5) < 0.05

    # ----- colours: grass, foliage and water per column, from climate -----
    @staticmethod
    def tints(t, m, swamp, h):
        """sRGB colours per column (n, 9): grass rgb, foliage rgb, water rgb. The browser converts them to linear."""
        n = len(t)
        out = np.zeros((n, 9))
        cd, cw, hd, hw, sw = [
            np.array(v)
            for v in ([0.34, 0.7, 0.5], [0.24, 0.62, 0.48], [0.6, 0.72, 0.36], [0.2, 0.72, 0.36], [0.42, 0.48, 0.26])
        ]
        t_, m_, s_ = t[:, None], m[:, None], swamp[:, None]
        g = lerp(lerp(cd, cw, m_), lerp(hd, hw, m_), t_)
        g = lerp(g, sw, s_)
        out[:, 0:3] = g
        out[:, 3:6] = g * np.array([0.8, 0.9, 0.86])
        deep = (1 - 0.35 * smooth_v(SEA - 4, SEA - 24, h.astype(np.float64)))[:, None]
        cold = np.array([0.2, 0.34, 0.78])
        mid = np.array([0.24, 0.46, 0.92])
        warm = np.array([0.18, 0.6, 0.78])
        v = np.where(t_ < 0.5, lerp(cold, mid, smooth_v(0.1, 0.5, t_)), lerp(mid, warm, smooth_v(0.5, 0.9, t_)))
        out[:, 6:9] = lerp(v, np.array([0.32, 0.4, 0.26]), smooth_v(0.2, 0.7, s_)) * deep
        return out

    # ----- a whole chunk -----
    def _key(self, cx, cz):
        return (self.seed, self.world_type, self.geology, self.land and self.land.key, self.natural, self.ruins, cx, cz)

    def made(self, cx, cz):
        """Whether this piece is there already, so that generate only has to hand it over."""
        return self._key(cx, cz) in SHARED_CHUNKS

    def generate(self, cx, cz):
        """Like _generate, but chunks are shared between worlds with the same seed and type: a course's group copies of
        one world all start the same, so each piece of terrain is made once. (Chunk copies what it keeps.)"""
        key = self._key(cx, cz)
        hit = SHARED_CHUNKS.get(key)
        if hit is not None:
            with SHARING:
                if key in SHARED_CHUNKS:
                    SHARED_CHUNKS.move_to_end(key)
            return hit
        out = self._generate(cx, cz)
        with SHARING:  # (terrain is made on a thread of its own: see ChunkMaker)
            SHARED_CHUNKS[key] = out
            if len(SHARED_CHUNKS) > SHARED_MAX:
                SHARED_CHUNKS.popitem(last=False)
        return out

    # Real rock: big underground bodies of granite, diorite, andesite, limestone, slate, shale and marble in the grey
    # stone, basalt deep down, sandstone under deserts and beaches, clay under shallow water.
    ROCKS = (
        ('granite', 0.0, 0.15),
        ('diorite', 0.21, 0.26),
        ('andesite', 0.31, 0.37),
        ('limestone', 0.63, 0.70),
        ('slate', 0.74, 0.80),
        ('shale', 0.83, 0.87),
        ('marble', 0.90, 0.93),
    )

    def _geology(self, out, y, h, depth, WX, Y, WZ, keys, surface):
        B, S = self.reg.B, self.seed
        if not all(n in B for n in ('granite', 'clay', 'sandstone', 'basalt')):
            return out
        out = out.copy()
        stone = out == B['stone']
        if stone.any():
            fx, fy, fz = WX[stone] / 44, Y[stone] / 22, WZ[stone] / 44
            r = noise3_v(fx, fy, fz, S + 61)
            kind = np.full(r.shape, B['stone'])
            for name, lo, hi in self.ROCKS:
                kind = np.where((r >= lo) & (r < hi), B[name], kind)
            deep = Y[stone] < 14
            kind = np.where(deep & (noise3_v(fx * 1.6, fy, fz * 1.6, S + 67) < 0.36), B['basalt'], kind)
            out[stone] = kind
        # ore veins: small blobs, each kind at its real depth, more of one kind in some regions than others
        veins = [(B[n], lo, hi, rarity) for n, lo, hi, rarity in getattr(self.reg, 'ore_veins', []) if n in B]
        if veins:
            rocky = (
                (out != 0)
                & (out != B['water'])
                & (depth >= 3)
                & np.isin(out, [B['stone']] + [B[n] for n, *_ in self.ROCKS if n in B] + [B['basalt']])
            )
            if rocky.any():
                vx, vy, vz = WX[rocky], Y[rocky], WZ[rocky]
                blob = noise3_v(vx / 3.2, vy / 3.2, vz / 3.2, S + 83)
                # one kind per region, evenly
                region = hash3_v(np.floor_divide(vx, 40), np.floor_divide(vy, 24), np.floor_divide(vz, 40), S + 89)
                pick = np.minimum((region * len(veins)).astype(np.int64), len(veins) - 1)
                kinds = np.array([v[0] for v in veins])
                lo = np.array([v[1] for v in veins])
                hi = np.array([v[2] for v in veins])
                thr = np.array([v[3] for v in veins])
                ok = (blob > thr[pick]) & (vy >= lo[pick]) & (vy <= hi[pick])
                vals = out[rocky]
                vals[ok] = kinds[pick][ok]
                out[rocky] = vals
        # sandstone: the sand of deserts and beaches turns to rock a few blocks down
        sandy = np.isin(keys, ('desert', 'beach'))[None, :]
        out = np.where(sandy & (depth >= 4) & (depth <= 9) & (out != 0) & (out != B['water']), B['sandstone'], out)
        bad = (keys == 'badlands')[None, :]
        out = np.where(bad & (depth >= 3) & (depth <= 6) & (out == B['red_sand']), B['red_sandstone'], out)
        # clay: in patches under shallow water and on low banks, just under the surface
        patch = noise2_v(WX[0] / 9, WZ[0] / 9, S + 71) < 0.42
        wet = (
            (h <= SEA + 1) & (h >= SEA - 6) & patch & np.isin(surface, (B['sand'], B['gravel'], B['dirt'], B['grass']))
        )
        out = np.where(wet[None, :] & (depth >= 0) & (depth <= 2) & (out != 0) & (out != B['water']), B['clay'], out)
        return out

    def _generate(self, cx, cz):
        """Returns (data, biome, tint, temp) for chunk (cx, cz): data is 32768 block ids, biome 256 indexes, tint
        (256, 9) colours, temp 256 temperatures (0..1, used for how warm the player feels).
        """
        B = self.reg.B
        x0, z0 = cx * CHUNK, cz * CHUNK
        lz, lx = np.divmod(np.arange(LAYER), CHUNK)
        wx, wz = x0 + lx, z0 + lz
        info = self.column_info_v(wx, wz)
        h, bio = info['h'], info['biome']
        tint = self.tints(info['t'], info['m'], info['swamp'], h)
        data = np.zeros((HEIGHT, LAYER), dtype=np.uint16)
        if self.world_type != 'normal':
            if self.world_type == 'flat':
                data[0] = B['bedrock']
                data[1 : FLAT_H - 3] = B['stone']
                data[FLAT_H - 3 : FLAT_H] = B['dirt']
                data[FLAT_H] = B['grass']
            else:  # empty: a small stone platform to stand on
                data[FLAT_H, (np.abs(wx) <= 4) & (np.abs(wz) <= 4)] = B['stone']
            return data.reshape(-1), bio.astype(np.uint8), tint, info['t']

        keys = np.array(self.keys)[bio]
        S = self.seed
        surface = np.full(LAYER, B['grass'])
        sub = np.full(LAYER, B['dirt'])
        sandy = np.isin(keys, SANDY)
        surface = np.where(
            sandy, np.where((hash3_v(wx, 1, wz, S) < 0.25) & (h < SEA - 1), B['gravel'], B['sand']), surface
        )
        sub = np.where(sandy, B['sand'], sub)
        deep = keys == 'deep_ocean'
        surface = np.where(deep, B['gravel'], surface)
        sub = np.where(deep, B['gravel'], sub)
        desert = keys == 'desert'
        surface = np.where(desert, B['sand'], surface)
        sub = np.where(desert, B['sand'], sub)
        bad = keys == 'badlands'
        surface = np.where(bad, B['red_sand'], surface)
        sub = np.where(bad, -1, sub)
        surface = np.where((keys == 'tundra') | (keys == 'snowy_taiga'), B['snow'], surface)
        peaks = keys == 'peaks'
        snow_line = SEA + 52 + (noise2_v(wx / 8, wz / 8, S + 5) - 0.5) * 10
        surface = np.where(peaks, np.where(h > snow_line, B['snow_block'], B['stone']), surface)
        sub = np.where(peaks, np.where(h > snow_line + 2, B['snow_block'], B['stone']), sub)
        mts = keys == 'mountains'
        g = hash3_v(wx, 2, wz, S + 1)
        rock_line = SEA + 40 + (noise2_v(wx / 7, wz / 7, S + 6) - 0.5) * 10
        surface = np.where(
            mts, np.where(h > rock_line, np.where(g < 0.3, B['gravel'], B['stone']), B['grass']), surface
        )
        sub = np.where(mts, np.where(h > rock_line, B['stone'], B['dirt']), sub)
        freeze = np.array([b['precip'] == 'snow' for b in self.reg.biomes])[bio]
        top = np.maximum(h, SEA)

        y = np.arange(HEIGHT)[:, None]  # (128, 1) against columns (1, 256)
        depth = h[None, :] - y
        Y, WX, WZ = np.broadcast_arrays(y, wx[None, :], wz[None, :])
        ore = hash3_v(WX, Y, WZ, S + 7)
        stone = np.where(ore < 0.012, B['coal_ore'], np.where((Y < SEA) & (ore < 0.019), B['iron_ore'], B['stone']))
        band_ids = np.array([B[n] for n in BAND])
        band = band_ids[(y + np.floor(noise2_v(wx / 24, wz / 24, S + 9) * 4).astype(np.int64)[None, :]) % len(BAND)]
        solid = np.where(
            depth == 0,
            surface[None, :],
            np.where(
                (sub[None, :] == -1) & (depth < 16),
                band,
                np.where((depth <= 3) & (sub[None, :] != -1), sub[None, :], stone),
            ),
        )
        # caves: only under the surface, not right under shallow water
        maybe = (y <= h[None, :]) & (y > 1) & ~((h[None, :] <= SEA + 2) & (y > h[None, :] - 6))
        cave = np.zeros_like(maybe)
        if maybe.any():
            fx, fy, fz = WX[maybe] / 28, Y[maybe] / 18, WZ[maybe] / 28
            a = noise3_v(fx, fy, fz, S + 31)
            c = np.abs(a - 0.5) <= 0.05
            c[c] = np.abs(noise3_v(fx[c], fy[c], fz[c], S + 47) - 0.5) < 0.05
            cave[maybe] = c
        water = np.where((y == SEA) & freeze[None, :], B['ice'], B['water'])
        out = np.where(y == 0, B['bedrock'], np.where(y <= h[None, :], np.where(cave, 0, solid), water))
        out = np.where(y <= top[None, :], out, 0)
        if self.geology:
            out = self._geology(out, y, h, depth, WX, Y, WZ, keys, surface)
        if self.land:
            out = self.land.under(out, WX, Y, WZ, h)
        data[:] = out
        flat = data.reshape(-1)

        if self.natural and self.geology or self.land and self.natural:
            caves.drips(flat, x0, z0, S, B, h - 6)
        lying = self._grow(flat, x0, z0) if self.natural else self._trees(flat, x0, z0)
        # the ground under a trunk is dirt: grass there would die a block at a time as you walk about, each one a
        # change to send, draw and save (Worlds from before there was geology keep exactly the ground they had.)
        if self.geology or (self.land and self.land.woods):
            grass = np.flatnonzero(flat[:-LAYER] == B['grass'])
            flat[grass[np.asarray(self.reg.opaque, dtype=bool)[flat[grass + LAYER]]]] = B['dirt']
        self._plants(flat, x0, z0, h, bio, keys)
        if self.natural:
            homes.build(self, flat, lying, x0, z0, h, keys)
            forest.strew(self, flat, lying, x0, z0, h, keys)
            if self.ruins:
                ruins.build(self, flat.reshape(HEIGHT, CHUNK, CHUNK), lying.reshape(HEIGHT, CHUNK, CHUNK), x0, z0, h.reshape(CHUNK, CHUNK), bio.reshape(CHUNK, CHUNK), B)
        return flat, bio.astype(np.uint8), tint, info['t'], lying

    def _trees(self, data, x0, z0):
        """Trees from a 10-block margin around the chunk, so trees crossing borders come out whole."""
        cross = self.reg.cross

        def put(wx, y, wz, id, only_air=False):
            lx, lz = wx - x0, wz - z0
            if lx < 0 or lz < 0 or lx >= CHUNK or lz >= CHUNK or y < 0 or y >= HEIGHT:
                return
            i = lx + lz * CHUNK + y * LAYER
            if only_air and data[i] != 0 and not cross[data[i]]:
                return
            data[i] = id

        zs, xs = np.mgrid[z0 - 10 : z0 + CHUNK + 10, x0 - 10 : x0 + CHUNK + 10]
        r = hash3_v(xs, 999, zs, self.seed + 5)
        # same order as the original
        for wz, wx, rr in zip(zs[r <= 0.05].tolist(), xs[r <= 0.05].tolist(), r[r <= 0.05].tolist()):
            info = self.column_info(wx, wz)
            d = DECOR.get(self.keys[info[7]])
            wild = self.land and self.land.woods
            if (
                not d
                or rr >= (0.05 if wild and d[0] > 0.03 else d[0])
                or info[0] <= SEA
                or self.is_cave(wx, info[0], wz)
            ):
                continue
            if wild and self.land.treeless(wx, wz):
                continue
            Trees(self, put).place(info[7], wx, info[0] + 1, wz, hash3(wx, 7, wz, self.seed + 9))

    # ----- natural trees -----
    def tree_kind(self, key, roll, x, z):
        """What grows in a biome: (its shape, its wood, its leaves, how much room it keeps around it)."""
        for share, *tree in GROVES.get(key, ()):
            if roll < share:
                return tree
            roll -= share
        return None

    def _tree_at(self, x, z, h, biome):
        """The tree that stands at a place, as arrays: where its wood is, its limbs, its leaves and its vines, and the
        blocks they're made of. The same one whichever chunk asks.
        """
        B = self.reg.B
        r = random.Random(hash3(x, 7, z, self.seed + 9))
        shape, wood, leaf, _ = self.tree_kind(self.keys[biome], hash3(x, 11, z, self.seed + 9), x, z)
        t = grow(shape, r)
        wood = Trees(self, None).species(x, z).get(B[wood], B[wood]) if self.geology else B[wood]
        at = lambda cells: np.array(sorted(cells), dtype=np.int64).reshape(-1, 3) + (x, h + 1, z)
        vines = [(a, b - i, c) for a, b, c, n in t.vines for i in range(n) if b - i > 1]
        return (
            wood,
            B[leaf],
            at(c for c, limb in t.wood.items() if not limb),
            at(c for c, limb in t.wood.items() if limb),
            at(t.leaves),
            at(vines),
        )

    def trees_near(self, x0, z0, x1, z1):
        """Every natural tree with its foot in there: [(x, z, height of the ground, biome)]."""
        m = 7  # none of them has more room around it than this
        zs, xs = np.mgrid[z0 - m : z1 + m, x0 - m : x1 + m]
        roll = hash3_v(xs, 999, zs, self.seed + 5)
        out = []
        wild = self.land and self.land.woods
        inside = np.zeros_like(roll, dtype=bool)
        inside[m:-m, m:-m] = True
        for j, i in zip(*np.nonzero((roll < 0.05) & inside)):
            x, z = int(xs[j, i]), int(zs[j, i])
            h, *_, biome = self.column_info(x, z)
            key = self.keys[biome]
            share = CROWDED.get(key, 0)
            if roll[j, i] >= 0.05 * (max(share, 0.75) if wild and share > 0.5 else share) or h <= SEA:
                continue
            tree = self.tree_kind(key, hash3(x, 11, z, self.seed + 9), x, z)
            # it has room around it: of two that are too close, the one with the lower number stands
            room = tree[3]
            near = roll[j - room : j + room + 1, i - room : i + room + 1]
            if near.min() < roll[j, i] or self.is_cave(x, h, z) or wild and self.land.treeless(x, z):
                continue
            out.append((x, z, h, biome))
        return out

    def _grow(self, data, x0, z0):
        """The trees of a chunk, and the parts that reach into it of those that stand outside. Returns the blocks' meta,
        which says which logs have bark all round.
        """
        B = self.reg.B
        lying = np.zeros(len(data), dtype=np.uint8)
        soft = np.asarray(self.reg.cross, dtype=bool).copy()
        soft[0] = True
        leafy = soft.copy()
        leafy[[B['leaves'], B['spruce_leaves'], B['jungle_leaves']]] = True

        def put(cells, id, over, meta=0):
            if not len(cells):
                return
            x, y, z = cells[:, 0] - x0, cells[:, 1], cells[:, 2] - z0
            ok = (x >= 0) & (x < CHUNK) & (z >= 0) & (z < CHUNK) & (y > 0) & (y < HEIGHT)
            i = (x + z * CHUNK + y * LAYER)[ok]
            i = i[over[data[i]]]
            data[i] = id
            lying[i] = meta

        m = REACH
        here = self.trees_near(x0 - m, z0 - m, x0 + CHUNK + m, z0 + CHUNK + m)
        grown = [self.tree_at(*t) for t in here]
        for _, leaf, _, _, leaves, _ in grown:
            put(leaves, leaf, soft)
        for wood, _, trunk, limbs, _, _ in grown:
            put(limbs, wood, leafy, 12)
            put(trunk, wood, leafy)
        for *_, vines in grown:
            put(vines, B['vine'], soft)
        return lying

    def _plants(self, data, x0, z0, heights, bio, keys):
        B, S = self.reg.B, self.seed
        grass = B['grass']
        snow = B['snow']
        sand = B['sand']
        red_sand = B['red_sand']
        dirt = B['dirt']
        water = B['water']
        for col in range(LAYER):
            lx, lz = col & 15, col >> 4
            h, bk = int(heights[col]), str(keys[col])
            wx, wz = x0 + lx, z0 + lz
            d = DECOR.get(bk)
            # lily pads on shallow, still water
            if SEA - 3 <= h < SEA and data[col + SEA * LAYER] == water and data[col + (SEA + 1) * LAYER] == 0:
                p = (
                    0.22
                    if bk == 'swamp'
                    else 0.05
                    if bk == 'jungle'
                    else 0.025
                    if bk == 'river'
                    else 0.015
                    if bk in ('forest', 'plains')
                    else 0
                )
                if hash3(wx, 53, wz, S + 29) < p:
                    data[col + (SEA + 1) * LAYER] = B['lily_pad']
            ground, above = data[col + h * LAYER], col + (h + 1) * LAYER
            if (
                REEDY.get(bk)
                and SEA <= h <= SEA + 1
                and data[above] == 0
                and ground in (grass, sand, dirt)
                and hash3(wx, 41, wz, S + 19) < REEDY[bk]
                and any(self.column_info(wx + dx, wz + dz)[0] < SEA for dx, dz in FLAT4)
            ):
                data[above] = B['cattail']
                if hash3(wx, 43, wz, S) < 0.5:
                    data[above + LAYER] = B['cattail']
                continue
            if not d or h <= SEA or h >= HEIGHT - 2 or data[above] != 0:
                continue
            un, r3 = UNDER.get(bk), hash3(wx, 47, wz, S + 23)
            if un and self.land and self.land.woods:
                un = [un[0] * 1.6 + 0.04, un[1] * 2]
            if un and ground in (grass, snow):
                if r3 < un[0]:
                    data[above] = B[self.flora(bk, 'fern', wx, wz)]
                    continue
                if r3 < un[0] + un[1]:
                    data[above] = B[self.flora(bk, 'shrub', wx, wz)]
                    continue
            r, fo, r2 = hash3(wx, 31, wz, S + 13), FORAGE.get(bk), hash3(wx, 37, wz, S + 17)
            if fo and ground in (grass, snow):
                if r2 < fo[0]:
                    data[above] = B['mushroom_brown']
                    continue
                if r2 < fo[0] + fo[1]:
                    data[above] = B['mushroom_red']
                    continue
                if r2 < fo[0] + fo[1] + fo[2]:
                    data[above] = B[FRUIT.get(bk, 'fallen_apple')]
                    continue
                if r2 < fo[0] + fo[1] + fo[2] + fo[3] and ground == grass:
                    data[above] = B['wild_carrot'] if r2 * 1000 % 1 < 0.5 else B['wild_potato']
                    continue
            if ground in (grass, snow):
                if r < d[1]:
                    data[above] = B[self.flora(bk, 'berry_bush', wx, wz)]
                elif r < d[1] + d[2]:
                    f = FLOWERS.get(bk, ['flower_red', 'flower_yellow'])
                    data[above] = B[self.flora(bk, f[int(hash3(wx, 3, wz, S) * len(f))], wx, wz)]
                elif r < d[1] + d[2] + d[3] and ground == grass:
                    data[above] = B[self.flora(bk, 'tall_grass', wx, wz)]
            elif ground in (sand, red_sand) and r < d[4]:
                data[above] = B['dead_bush']

    def flora(self, bk, plant, x, z):
        """Which plant it is, where one of the first few would grow. Flowers of a kind keep together: each patch of 8
        by 8 blocks has its own.
        """
        r, patch = hash3(x, 59, z, self.seed + 31), hash3(x >> 3, 61, z >> 3, self.seed + 37)
        if plant.startswith('flower'):
            kinds = BLOOM.get(bk)
            return kinds[int(patch * len(kinds))] if kinds and r < 0.8 else plant
        for share, other in MIX.get(bk, MIX['forest']).get(plant, ()):
            if r < share:
                return other
            r -= share
        return plant


# Flowers by the kind of land, and what grows now and then in place of a commoner plant: (share, which)
BLOOM = {
    'plains': ['daisy', 'lupine', 'flower_red', 'flower_yellow', 'daisy', 'flower_blue'],
    'forest': ['bluebell', 'foxglove', 'flower_yellow', 'daisy', 'bluebell'],
    'birch_forest': ['bluebell', 'daisy', 'foxglove', 'flower_yellow', 'lupine'],
    'mountains': ['heather', 'lupine', 'daisy'],
    'swamp': ['flower_blue'],
}
MIX = {
    'forest': {
        'fern': ((0.35, 'bracken'),),
        'shrub': ((0.16, 'raspberry_bush'), (0.1, 'blueberry_bush'), (0.1, 'young_fir')),
        'berry_bush': ((0.35, 'raspberry_bush'), (0.2, 'blueberry_bush')),
        'tall_grass': ((0.06, 'clover'),),
    },
    'plains': {'berry_bush': ((0.4, 'raspberry_bush'),), 'tall_grass': ((0.05, 'clover'), (0.03, 'daisy'))},
    'taiga': {
        'fern': ((0.2, 'bracken'),),
        'shrub': ((0.3, 'young_fir'), (0.25, 'blueberry_bush')),
        'berry_bush': ((0.6, 'blueberry_bush'),),
        'tall_grass': ((0.16, 'heather'),),
    },
    'mountains': {
        'shrub': ((0.3, 'young_fir'), (0.25, 'blueberry_bush')),
        'tall_grass': ((0.25, 'heather'), (0.05, 'clover')),
    },
    'snowy_taiga': {'fern': ((0.3, 'young_fir'),)},
    'jungle': {},
    'savanna': {},
    'swamp': {},
    'tundra': {},
}


class Trees:
    """Tree shapes. put(x, y, z, id, only_air). hv(...) is a fixed random number for a position."""

    def __init__(self, gen, put):
        self.g, self._put, self.B, self.S = gen, put, gen.reg.B, gen.seed
        self.swap = None  # log id -> the real species' log for the tree being built (worlds with geology)

    def put(self, x, y, z, b, soft=False):
        if self.swap:
            b = self.swap.get(b, b)
        return self._put(x, y, z, b, soft)

    # Which real species a tree is: groves of the same kind, with the world's first five trees most common.
    SPECIES = {
        'log': ['log', 'log', 'log', 'maple_log', 'ash_log', 'beech_log', 'walnut_log', 'cherry_log'],
        'spruce_log': ['spruce_log', 'spruce_log', 'pine_log', 'cedar_log', 'larch_log'],
        'jungle_log': ['jungle_log', 'jungle_log', 'teak_log'],
    }

    def species(self, x, z):
        B = self.B
        gx, gz = x // 24, z // 24  # groves about 24 blocks across: neighbouring trees tend to be the same kind
        grove = hash3(gx, 0, gz, self.S + 131) if self.hv(x, 9, z, 5) < 0.8 else self.hv(x, 10, z, 5)
        pick = lambda names: B.get(names[min(len(names) - 1, int(grove * len(names)))], 0)
        return {B[base]: pick(names) for base, names in self.SPECIES.items() if all(n in B for n in names)}

    def hv(self, x, y, z, k=0):
        return hash3(x, y, z, self.S + 101 + k)

    def hang_vines(self, x, y, z, max_len):
        ground = self.g.column_info(x, z)[0]
        for i in range(min(max_len, y - ground - 2)):
            self.put(x, y - i, z, self.B['vine'], True)

    def leaf_ball(self, cx, cy, cz, r, leaf, vines=0, vine_len=4):
        for dy in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    d = dx * dx + dy * dy * 1.3 + dz * dz
                    # a slightly ragged edge
                    if d > r * r + 0.8 or (d > r * r - 1.2 and self.hv(cx + dx, cy + dy, cz + dz, 1) < 0.18):
                        continue
                    self.put(cx + dx, cy + dy, cz + dz, leaf, True)
                    if (
                        vines
                        and dy == -r + 1
                        and (abs(dx) == r or abs(dz) == r)
                        and self.hv(cx + dx, cy, cz + dz, 2) < vines
                    ):
                        self.hang_vines(cx + dx, cy + dy - 1, cz + dz, 1 + int(self.hv(cx + dx, 3, cz + dz) * vine_len))

    def blob(self, x, y, z, log, th, rad):  # the classic small round tree
        top, B = y + th - 1, self.B
        for dy in range(-2, 2):
            r = rad if dy <= -1 else rad - 1
            for dz in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if (
                        abs(dx) == r
                        and abs(dz) == r
                        and (r > 1 or dy == 1)
                        and hash3(x + dx, top + dy, z + dz, self.S) < 0.65
                    ):
                        continue
                    if dy == 1 and abs(dx) + abs(dz) > max(1, r):
                        continue
                    self.put(x + dx, top + dy, z + dz, B['leaves'], True)
        for i in range(th):
            self.put(x, y + i, z, log)

    def big_oak(self, x, y, z, th):  # a tall oak with two or three branches, each ending in its own crown
        B = self.B
        for i in range(th):
            self.put(x, y + i, z, B['log'])
        self.leaf_ball(x, y + th, z, 3, B['leaves'])
        n = 2 + int(self.hv(x, 1, z) * 2)
        for k in range(n):
            a = (k / n + self.hv(x, 2, z)) * math.pi * 2
            dx, dz, by = js_round(math.cos(a) * 3), js_round(math.sin(a) * 3), y + th - 3 - (k % 2)
            self.put(x + sign(dx), by, z + sign(dz), B['log'])
            self.put(x + js_round(dx * 0.7), by + 1, z + js_round(dz * 0.7), B['log'])
            self.leaf_ball(x + dx, by + 2, z + dz, 2, B['leaves'])

    def bush(self, x, y, z, leaf=None, log=None):  # a low leafy bush around a stub of trunk
        leaf, log = leaf or self.B['leaves'], log or self.B['log']
        self.put(x, y, z, log)
        for dy in range(0, 2):
            for dz in range(-1, 2):
                for dx in range(-1, 2):
                    if dy == 1 and abs(dx) + abs(dz) > 1:
                        continue
                    if abs(dx) == 1 and abs(dz) == 1 and self.hv(x + dx, y, z + dz, 4) < 0.5:
                        continue
                    self.put(x + dx, y + dy, z + dz, leaf, True)

    def spruce(self, x, y, z, th):  # a layered cone of needles
        top, n = y + th, self.B['spruce_leaves']
        self.put(x, top, z, n, True)
        self.put(x, top + 1, z, n, True)
        for ly in range(y + 2, top):
            from_top = top - ly
            rad = max(1, min(3, from_top // 2)) if from_top % 2 == 0 else 1
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if dx * dx + dz * dz <= rad * rad + 1:
                        self.put(x + dx, ly, z + dz, n, True)
        for i in range(th):
            self.put(x, y + i, z, self.B['spruce_log'])

    def pine(self, x, y, z, th):  # tall and bare, with a small tuft of needles at the top
        n = self.B['spruce_leaves']
        for i in range(th):
            self.put(x, y + i, z, self.B['spruce_log'])
        for ly in range(y + th - 4, y + th + 1):
            r = 1 if ly >= y + th - 1 else 2
            for dz in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dz * dz <= r * r:
                        self.put(x + dx, ly, z + dz, n, True)
        self.put(x, y + th + 1, z, n, True)

    def jungle(self, x, y, z, th):  # tall trunk with vines, a broad crown and a side branch
        B, top = self.B, y + th
        self.leaf_ball(x, top, z, 4, B['jungle_leaves'], 0.55, 7)
        for i in range(th):
            self.put(x, y + i, z, B['jungle_log'])
        for dx, dz in FLAT4:
            for i in range(2, th - 1):
                if self.hv(x + dx, y + i, z + dz, 5) < 0.3:
                    self.put(x + dx, y + i, z + dz, B['vine'], True)
        d = 1 if self.hv(x, y, z, 3) < 0.5 else -1
        by = y + math.floor(th * 0.55)
        self.put(x + d, by, z, B['jungle_log'])
        self.put(x + 2 * d, by + 1, z, B['jungle_log'])
        self.leaf_ball(x + 2 * d, by + 2, z, 2, B['jungle_leaves'], 0.5, 4)

    def jungle_giant(self, x, y, z, th):  # a 2x2 trunk towering over the rest of the canopy
        B = self.B
        for i in range(th):
            for dx, dz in ((0, 0), (1, 0), (0, 1), (1, 1)):
                self.put(x + dx, y + i, z + dz, B['jungle_log'])
        for dx, dz in ((-1, 0), (-1, 1), (2, 0), (2, 1), (0, -1), (1, -1), (0, 2), (1, 2)):
            for i in range(1, th - 2):
                if self.hv(x + dx, y + i, z + dz, 6) < 0.4:
                    self.put(x + dx, y + i, z + dz, B['vine'], True)
        self.leaf_ball(x, y + th, z, 5, B['jungle_leaves'], 0.6, 9)
        for k in range(3):
            a = (k / 3 + self.hv(x, 7, z)) * math.pi * 2
            dx = js_round(math.cos(a) * 4)
            dz = js_round(math.sin(a) * 4)
            by = y + math.floor(th * (0.55 + k * 0.1))
            self.put(x + js_round(dx / 2), by, z + js_round(dz / 2), B['jungle_log'])
            self.put(x + dx, by + 1, z + dz, B['jungle_log'])
            self.leaf_ball(x + dx, by + 2, z + dz, 3, B['jungle_leaves'], 0.5, 6)

    def acacia(self, x, y, z, th):  # a leaning trunk and a wide, flat crown
        B = self.B
        dx0, dz0 = ((1, 0), (-1, 0), (0, 1), (0, -1))[int(hash3(x, 5, z, self.S) * 4)]
        cx, cz, cy = x, z, y
        for i in range(th):
            self.put(cx, cy, cz, B['acacia_log'])
            if i >= th - 3:
                cx += dx0
                cz += dz0
            cy += 1
        for dz in range(-3, 4):
            for dx in range(-3, 4):
                if abs(dx) + abs(dz) <= 4:
                    self.put(cx + dx, cy, cz + dz, B['leaves'], True)
        for dz in range(-1, 2):
            for dx in range(-1, 2):
                self.put(cx + dx, cy + 1, cz + dz, B['leaves'], True)
        bx, bz, by = x - dx0 * 2, z - dz0 * 2, y + th - 2  # a second, smaller crown on a branch the other way
        self.put(x - dx0, y + th - 3, z - dz0, B['acacia_log'])
        self.put(bx, by - 1, bz, B['acacia_log'])
        for dz in range(-2, 3):
            for dx in range(-2, 3):
                if abs(dx) + abs(dz) <= 3:
                    self.put(bx + dx, by, bz + dz, B['leaves'], True)

    def swamp(self, x, y, z, th):  # a wide, droopy crown hung with vines
        B, top = self.B, y + th - 1
        for dy in range(-1, 2):
            r = 2 if dy == 1 else 3
            for dz in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dz * dz <= r * r + 1:
                        self.put(x + dx, top + dy, z + dz, B['leaves'], True)
        for dz in range(-4, 5):
            for dx in range(-4, 5):
                d = dx * dx + dz * dz
                if 9 <= d <= 13 and self.hv(x + dx, 3, z + dz) < 0.7:
                    self.hang_vines(x + dx, top - 2, z + dz, 2 + int(self.hv(x + dx, 4, z + dz) * 4))
        for i in range(th):
            self.put(x, y + i, z, B['log'])

    def place(self, bio, x, y, z, r2):
        B, k = self.B, self.g.keys[bio]
        if self.g.geology:
            self.swap = self.species(x, z)
            if k in ('taiga', 'snowy_taiga', 'tundra', 'mountains') and 'pine_log' in B and r2 < 0.4:
                self.swap[B['spruce_log']] = B['pine_log']
        if k == 'plains':
            if r2 < 0.3:
                self.big_oak(x, y, z, 6 + int(r2 * 6))
            elif r2 < 0.55:
                self.bush(x, y, z)
            else:
                self.blob(x, y, z, B['log'], 4 + int(r2 * 2), 2)
        elif k == 'forest':
            if r2 < 0.2:
                self.blob(x, y, z, B['birch_log'], 5 + int(r2 * 5), 2)
            elif r2 < 0.45:
                self.big_oak(x, y, z, 6 + int(r2 * 4))
            elif r2 < 0.6:
                self.bush(x, y, z)
            else:
                self.blob(x, y, z, B['log'], 4 + int(r2 * 3), 2)
        elif k == 'birch_forest':
            if r2 < 0.15:
                self.bush(x, y, z)
            else:
                self.blob(x, y, z, B['birch_log'], 5 + int(r2 * 4), 2)
        elif k in ('taiga', 'snowy_taiga'):
            if r2 < 0.25:
                self.pine(x, y, z, 9 + int(r2 * 16))
            elif r2 < 0.32:
                self.bush(x, y, z, B['spruce_leaves'], B['spruce_log'])
            else:
                self.spruce(x, y, z, 6 + int(r2 * 6))
        elif k in ('tundra', 'mountains'):
            if r2 < 0.4:
                self.pine(x, y, z, 7 + int(r2 * 10))
            else:
                self.spruce(x, y, z, 5 + int(r2 * 5))
        elif k == 'jungle':
            if r2 < 0.12:
                self.jungle_giant(x, y, z, 16 + int(r2 * 80) % 11)
            elif r2 < 0.5:
                self.bush(x, y, z, B['jungle_leaves'], B['jungle_log'])
            else:
                self.jungle(x, y, z, 9 + int(r2 * 7))
        elif k == 'savanna':
            if r2 < 0.35:
                self.bush(x, y, z, B['leaves'], B['acacia_log'])
            else:
                self.acacia(x, y, z, 5 + int(r2 * 2))
        elif k == 'swamp':
            self.swamp(x, y, z, 4 + int(r2 * 2))
        elif k in ('desert', 'badlands'):
            for i in range(1 + int(r2 * 3)):
                self.put(x, y + i, z, B['cactus'])


def sign(v):
    return (v > 0) - (v < 0)
