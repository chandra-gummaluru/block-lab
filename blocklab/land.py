"""Lands: whole landscapes that can be laid over a world's ordinary terrain (the world setting 'land').

'valley' closes the middle of the world in with mountains and puts a large cave system under it: named caverns
joined by walkable tunnels, thinner cracks between them, underground lakes, and ore of every kind in the walls.
It's part of the terrain, not of the saved changes, so it costs nothing in a world's file and every group's copy
shares it. What people built stays: saved blocks always win over terrain.

'wilds' is the valley grown over: thick forest from the lake to the mountains, with one ragged clearing for a camp
(clearing()).

The ground around the middle of the valley (about 80 blocks north and 100 the other ways) keeps its shape exactly.
"""

import numpy as np

from . import caves
from .noise import fbm2_v, hash3_v, noise2_v, noise3_v, smooth_v

LANDS = {'valley': 'Mountains and caves', 'wilds': 'Mountains, caves and thick forest'}

# name: centre (x, y, z), half sizes (across x, up, across z), and what is special about it
CAVERNS = {
    'great': ((0, 25, -104), (38, 17, 30), None),
    'lake': ((-62, 18, -58), (32, 12, 25), 'water'),
    'crystal': ((52, 17, -66), (24, 12, 21), 'quartz'),
    'deep': ((26, 12, -156), (28, 9, 22), 'gold'),
    'upper': ((-44, 38, -128), (21, 10, 18), None),
    'village': ((-8, 19, -14), (42, 12, 26), None),
    'east': ((78, 21, 2), (28, 13, 31), 'copper'),
    'south': ((12, 17, 54), (36, 12, 24), 'iron'),
    'west': ((-84, 23, 14), (29, 14, 27), None),
    'pools': ((-34, 23, 76), (25, 9, 19), 'water'),
    'far': ((100, 20, -100), (27, 12, 22), None),
    'north': ((-112, 23, -108), (28, 14, 24), 'gold'),
}
# more of them, further out, in worlds with a warren (caves.py)
OUTER = {
    'hall': ((158, 21, 66), (30, 14, 26), None),
    'hollow': ((-158, 20, 58), (29, 13, 26), 'iron'),
    'geode': ((-166, 22, -52), (25, 13, 24), 'quartz'),
    'mere': ((158, 17, -34), (30, 11, 27), 'water'),
    'cellar': ((66, 15, 118), (31, 12, 25), 'gold'),
    'drain': ((-96, 16, 134), (29, 11, 23), 'water'),
    'shelf': ((-6, 24, 128), (27, 11, 21), 'copper'),
}
TUNNELS = [
    ('great', 'lake'),
    ('great', 'crystal'),
    ('great', 'deep'),
    ('great', 'upper'),
    ('great', 'village'),
    ('lake', 'village'),
    ('village', 'crystal'),
    ('village', 'east'),
    ('village', 'south'),
    ('south', 'east'),
    ('south', 'west'),
    ('west', 'lake'),
    ('crystal', 'far'),
    ('crystal', 'east'),
    ('upper', 'north'),
    ('lake', 'north'),
    ('south', 'pools'),
    ('west', 'pools'),
    ('deep', 'far'),
    ('deep', 'upper'),
]
OUTER_TUNNELS = [
    ('east', 'hall'),
    ('east', 'mere'),
    ('far', 'mere'),
    ('west', 'hollow'),
    ('north', 'geode'),
    ('lake', 'geode'),
    ('south', 'cellar'),
    ('hall', 'cellar'),
    ('south', 'shelf'),
    ('cellar', 'shelf'),
    ('pools', 'drain'),
    ('hollow', 'drain'),
]
# ways in from outside, on foot: from a cavern up to the open air. (The mine's shaft is built by hand.)
MOUTHS = [
    [(-44, 34, -128), (-62, 40, -118), (-72, 47, -106), (-76, 54, -96), (-77, 58, -86)],
    [(100, 16, -100), (116, 24, -88), (124, 33, -74), (122, 42, -60), (116, 50, -50), (111, 56, -44)],
]
# the biggest mountains: (x, z), how high they stand above the ground, and how wide they are. The mine goes in under
# the first.
PEAKS = [((-14, -152), 50, 46), ((74, -146), 38, 40), ((-150, -20), 40, 44), ((178, 30), 44, 42), ((30, 158), 44, 46)]
# what the veins hold, and how often. Circuits need copper, clay, iron, quartz, glass (sand) and gold.
ORES = [
    ('copper_ore', 24),
    ('iron_ore', 16),
    ('clay', 20),
    ('outpost:quartz_ore', 9),
    ('sand', 6),
    ('gold_ore', 5),
    ('coal_ore', 17),
    ('tin_ore', 4),
    ('zinc_ore', 4),
    ('silver_ore', 3),
    ('lead_ore', 4),
]
# the rarer ones are only below a certain height, with a commoner one above it
DEEP = {'gold_ore': (22, 'coal_ore'), 'silver_ore': (30, 'copper_ore'), 'outpost:quartz_ore': (40, 'clay')}
FAVOURITE = {'quartz': 'outpost:quartz_ore', 'gold': 'gold_ore', 'copper': 'copper_ore', 'iron': 'iron_ore'}
ROCKS = (
    ('granite', 0.0, 0.2),
    ('andesite', 0.29, 0.36),
    ('limestone', 0.6, 0.68),
    ('slate', 0.72, 0.79),
    ('marble', 0.86, 0.94),
)


class Valley:
    woods = False

    def __init__(self, gen):
        self.reg, self.B, self.S = gen.reg, gen.reg.B, gen.seed
        self.ores = [(self.B[n], w) for n, w in ORES if n in self.B]
        total = sum(w for _, w in self.ores)
        self.ore_ids = np.array([i for i, _ in self.ores])
        self.ore_at = np.cumsum([w / total for _, w in self.ores])
        self.caverns, tunnels = CAVERNS, TUNNELS
        self.pieces = None  # of the warren
        if gen.natural:
            self.caverns, tunnels = {**CAVERNS, **OUTER}, TUNNELS + OUTER_TUNNELS
            self.pieces = caves.warren(self.S, self.out, 1.95)
        # what the terrain depends on, besides the seed
        self.key = ('valley', tuple(i for i, _ in self.ores), gen.natural)
        self.paths = [
            (self._wander(self.caverns[a][0], self.caverns[b][0], i), False) for i, (a, b) in enumerate(tunnels)
        ] + [([np.array(p, float) for p in m], True) for m in MOUTHS]
        self.segments = [(p[i], p[i + 1], mouth) for p, mouth in self.paths for i in range(len(p) - 1)]

    def _wander(self, a, b, k):
        """A bending line of points from one cavern to another."""
        a, b = np.array(a, float), np.array(b, float)
        a[1] -= 5
        b[1] -= 5
        d = b - a
        n = max(2, int(np.hypot(d[0], d[2]) // 16))
        side = np.array([-d[2], 0, d[0]]) / (np.hypot(d[0], d[2]) or 1)
        out = [a]
        for i in range(1, n):
            r = [float(hash3_v(i, k, j, self.S + 301)) - 0.5 for j in range(2)]
            out.append(a + d * (i / n) + side * r[0] * 18 + np.array([0, r[1] * 5, 0]))
        return out + [b]

    # ----- the shape of the ground -----
    @staticmethod
    def out(x, z):
        """How far out of the valley a column is: under 1 inside it, where the ground isn't touched."""
        u, v = x - 6, z + 6
        return np.sqrt((u / np.where(u > 0, 132, 112)) ** 2 + (v / np.where(v < 0, 80, 104)) ** 2)

    def heights(self, x, z, h, mnt):
        """The ground with its mountains: new heights (not rounded), and how mountainous each column is (0 to 1)."""
        S, s = self.S, self.out(x, z)
        rise = (
            smooth_v(1.0, 1.14, s)
            * smooth_v(1.0, 1.62, s + (noise2_v(x / 44, z / 44, S + 311) - 0.5) * 0.5)
            * (1 - smooth_v(2.3, 3.1, s))
        )
        ridge = 1 - np.abs(fbm2_v(x / 74, z / 74, 4, S + 313) * 2 - 1)
        crag = fbm2_v(x / 17, z / 17, 3, S + 317) - 0.5
        up = rise * (10 + 46 * np.clip(ridge, 0, 1) ** 2.2 + 16 * crag)
        for (px, pz), tall, wide in PEAKS:
            d = np.hypot(x - px, z - pz) / wide + (ridge - 0.75) * -0.35 + crag * 0.25
            up = np.maximum(up, smooth_v(1.0, 1.14, s) * tall * np.exp(-1.6 * np.maximum(0, d) ** 2) + crag * 6 * rise)
        h = h + np.maximum(0, up)
        h = np.where(h > 92, 92 + 15 * (1 - np.exp(-(h - 92) / 15)), h)  # peaks stay under the sky's top
        return h, np.maximum(mnt, np.clip(rise * 1.15, 0, 1))

    # ----- what is under it -----
    def under(self, out, X, Y, Z, h):
        """Hollow out a chunk's blocks (128, 256) and fill its rock with ore. X, Y, Z are the blocks' places, h the
        columns' heights.
        """
        B, S = self.B, self.S
        s = self.out(X[0], Z[0])
        if s.min() > 2.4:
            return out
        out = out.copy()
        # stay well under the village, and don't break through the slopes
        roof = np.where(s < 1.05, np.minimum(42, h - 9), h - 7)
        roof = np.where(h <= 42, np.minimum(roof, h - 10), roof)  # nor under lakes and the sea
        ok = (Y >= 3) & (Y <= roof[None, :]) & (s[None, :] < 2.4)
        air = np.zeros(out.shape, bool)
        wet = np.zeros(out.shape, bool)
        gem = np.zeros(out.shape, np.int64)
        x0, x1, z0, z1 = X.min(), X.max(), Z.min(), Z.max()
        warp = None
        for (cx, cy, cz), (a, b, c), kind in self.caverns.values():
            if cx + a * 1.4 < x0 or cx - a * 1.4 > x1 or cz + c * 1.4 < z0 or cz - c * 1.4 > z1:
                continue
            if warp is None:
                warp = (noise3_v(X / 15, Y / 9, Z / 15, S + 331) - 0.5) * 0.9 + (
                    noise3_v(X / 5, Y / 5, Z / 5, S + 337) - 0.5
                ) * 0.28
            q = ((X - cx) / a) ** 2 + ((Y - cy) / b) ** 2 + ((Z - cz) / c) ** 2 + warp
            # a floor to walk on, with low rises
            floor = cy - b * 0.6 + (noise2_v(X[0] / 12, Z[0] / 12, S + 341) - 0.5) * 5
            here = (q < 1) & (Y > floor[None, :])
            # stone columns, stalactites and stalagmites, on a loose grid
            gx, gz = np.floor_divide(X[0], 9), np.floor_divide(Z[0], 9)
            px = gx * 9 + 2 + 5 * hash3_v(gx, 1, gz, S + 347)
            pz = gz * 9 + 2 + 5 * hash3_v(gx, 2, gz, S + 347)
            kindp, far = hash3_v(gx, 3, gz, S + 347), np.hypot(X[0] - px, Z[0] - pz)
            t = (Y - floor[None, :]) / np.maximum(1, (cy + b * 0.8) - floor)[None, :]  # 0 at the floor, 1 at the roof
            thick = np.where(
                kindp < 0.16,
                0.9 + 6 * (t - 0.5) ** 2,
                np.where(kindp < 0.42, 2.1 * (t - 0.55) / 0.45, np.where(kindp < 0.62, 1.9 * (0.4 - t) / 0.4, -1)),
            )
            here &= ~(far[None, :] < thick)
            air |= here
            near = q < 1.45
            if kind in FAVOURITE and FAVOURITE[kind] in B:
                gem = np.where(near, B[FAVOURITE[kind]], gem)
            if kind == 'water':
                wet |= (q < 1.0) & (Y <= int(cy - b * 0.6) + 1)
        for p, r, mouth in self.segments:
            lo, hi = np.minimum(p, r) - 6, np.maximum(p, r) + 6
            if hi[0] < x0 or lo[0] > x1 or hi[2] < z0 or lo[2] > z1:
                continue
            ys = slice(max(1, int(lo[1])), min(127, int(hi[1]) + 1))
            px, py, pz = X[ys], Y[ys], Z[ys]
            d = r - p
            t = np.clip(((px - p[0]) * d[0] + (py - p[1]) * d[1] + (pz - p[2]) * d[2]) / (d @ d), 0, 1)
            ex, ey, ez = px - p[0] - t * d[0], py - p[1] - t * d[1], pz - p[2] - t * d[2]
            wide = (3.0 if mouth else 2.5) + 1.9 * (noise3_v(px / 9, py / 9, pz / 9, S + 353) - 0.3)
            tube = (ex * ex + ez * ez + np.where(ey < 0, 2.2, 0.8) * ey * ey < wide * wide) & (ey > -2)
            if mouth:
                ok[ys] |= tube & (py > 3)
            air[ys] |= tube
        if self.pieces:
            air |= caves.dig_warren(self.pieces, X, Y, Z, S)
        cracks = (Y < 40) & (s[None, :] < 1.9) & ok
        if cracks.any():
            fx, fy, fz = X[cracks] / 26, Y[cracks] / 15, Z[cracks] / 26
            c = np.abs(noise3_v(fx, fy, fz, S + 359) - 0.5) < 0.062
            c[c] = np.abs(noise3_v(fx[c], fy[c], fz[c], S + 367) - 0.5) < 0.062
            air[cracks] |= c
        air &= ok
        solid = (out != 0) & (out != B['water'])
        rock = (
            solid
            & np.isin(out, [B['stone'], B['coal_ore'], B['iron_ore']])
            & (Y >= 1)
            & (s[None, :] < 2.4)
            & (Y <= np.where(s < 1.05, np.minimum(44, h - 4), h - 4)[None, :])
        )
        if rock.any():
            rx, ry, rz = X[rock], Y[rock], Z[rock]
            val = np.full(rx.shape, B['stone'])
            if all(n in B for n, *_ in ROCKS):
                k = noise3_v(rx / 38, ry / 16, rz / 38, S + 373)
                deep = ry < 48
                for n, a, b in ROCKS:
                    val[deep & (k >= a) & (k < b)] = B[n]
                val[(ry < 10) & (noise3_v(rx / 22, ry / 9, rz / 22, S + 379) < 0.4)] = B['basalt']
            # veins: one kind to a small region, thicker round the caves so that they show in the walls
            close = air.copy()
            for i in (1, 2):
                close[i:] |= air[:-i]
                close[:-i] |= air[i:]
            g = air.reshape(128, 16, 16)
            c3 = close.reshape(128, 16, 16)
            for i in (1, 2):
                c3[:, i:] |= g[:, :-i]
                c3[:, :-i] |= g[:, i:]
                c3[:, :, i:] |= g[:, :, :-i]
                c3[:, :, :-i] |= g[:, :, i:]
            u = hash3_v(np.floor_divide(rx, 11), np.floor_divide(ry, 8), np.floor_divide(rz, 11), S + 383)
            kind = self.ore_ids[np.minimum(np.searchsorted(self.ore_at, u), len(self.ore_ids) - 1)]
            for n, (top, other) in DEEP.items():
                if n in B:
                    kind = np.where((kind == B[n]) & (ry > top), B[other], kind)
            fav = gem[rock]
            kind = np.where(
                (fav > 0)
                & (hash3_v(np.floor_divide(rx, 6), np.floor_divide(ry, 6), np.floor_divide(rz, 6), S + 389) < 0.6),
                fav,
                kind,
            )
            blob = noise3_v(rx / 3.1, ry / 3.1, rz / 3.1, S + 397)
            vein = blob > np.where(close[rock], 0.70, 0.79)
            val[vein] = kind[vein]
            out[rock] = val
        out[air] = 0
        pool = air & wet
        out[pool] = B['water']
        if 'mushroom_brown' in B:  # a little life on the floors
            floor = (
                air[1:]
                & ~air[:-1]
                & ~pool[1:]
                & (Y[1:] < 46)
                & np.isin(
                    out[:-1], [B['stone'], B['limestone'] if 'limestone' in B else -1, B['clay'] if 'clay' in B else -1]
                )
            )
            grow = floor & (hash3_v(X[1:], Y[1:], Z[1:], S + 401) < 0.012)
            out[1:][grow] = np.where(
                hash3_v(X[1:][grow], 5, Z[1:][grow], S + 401) < 0.7, B['mushroom_brown'], B['mushroom_red']
            )
        return out


# the camp's clearing in the wilds, as rough ovals: centre (x, z) and half sizes. The hut, the lake, and the way to
# the caves
CLEARING = (((3, -21), (20, 12)), ((1, 7), (30, 20)), ((28, -29), (13, 4)), ((40, -34), (6, 6)))


def clearing(x, z, seed=0):
    """How far out of the clearing a column is: under 1 inside it. The edge is ragged."""
    s = np.minimum.reduce([np.sqrt(((x - cx) / a) ** 2 + ((z - cz) / b) ** 2) for (cx, cz), (a, b) in CLEARING])
    return s + (noise2_v(x / 7, z / 7, seed + 419) - 0.5) * 0.45


class Wilds(Valley):
    """The valley with thick forest all over it, but for the clearing."""

    woods = True

    # round the hut the trees are planted one at a time (tools/build_hut.py)
    PLANTED = (-46, -62, 52, 34)

    def __init__(self, gen):
        super().__init__(gen)
        self.key = ('wilds', *self.key[1:])
        self.planted = gen.natural

    def biomes(self, x, z, bio):
        """Grassland becomes forest: broad-leaved in some places, pine and spruce in others."""
        BI = (
            self.reg.biome_index
            if hasattr(self.reg, 'biome_index')
            else {b['key']: i for i, b in enumerate(self.reg.biomes)}
        )
        n = (
            noise2_v(np.asarray(x) / 34, np.asarray(z) / 34, self.S + 421)
            + (hash3_v(np.asarray(x), 3, np.asarray(z), self.S + 431) - 0.5) * 0.7
        )
        return np.where(
            np.isin(bio, [BI['plains'], BI['birch_forest'], BI['savanna']]),
            np.where(n < 0.52, BI['taiga'], BI['forest']),
            bio,
        )

    def treeless(self, x, z):
        x0, z0, x1, z1 = self.PLANTED
        if self.planted and x0 <= x < x1 and z0 <= z < z1:
            return True
        return clearing(np.asarray(x, float), np.asarray(z, float), self.S) < 1.12


def make_land(name, gen):
    kind = {'valley': Valley, 'wilds': Wilds}.get(name)
    return kind(gen) if kind and gen.world_type == 'normal' else None
