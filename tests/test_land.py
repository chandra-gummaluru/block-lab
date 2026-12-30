"""Mountains and caves laid over a world's terrain."""

import unittest

import numpy as np

from blocklab import rules
from blocklab.land import CAVERNS, ORES
from blocklab.registry import Registry
from blocklab.world import World
from blocklab.worldgen import Generator


class LandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = Registry.load()
        rules.install(cls.reg)
        cls.plain, cls.valley = Generator(cls.reg, 1825156137), Generator(cls.reg, 1825156137, land='valley')

    def blocks(self, g, cx, cz):
        return np.asarray(g.generate(cx, cz)[0]).reshape(128, 256)

    def test_no_grass_under_anything_solid(self):
        """It would die there a block at a time, and every one is a change to send, draw and save."""
        opaque = np.asarray(self.reg.opaque, dtype=bool)
        # (the last is what Wired to Survive is)
        for kind in ({}, {'land': 'wilds'}, {'land': 'wilds', 'geology': False}):
            g = World(self.reg, 1825156137, kind).gen
            for cx, cz in ((-1, -2), (3, -3), (2, 2)):
                d = self.blocks(g, cx, cz)
                self.assertFalse((opaque[d[1:]] & (d[:-1] == self.reg.B["grass"])).any())

    def test_the_middle_keeps_its_ground(self):
        for c in ((0, 0), (-3, -3), (5, 1), (2, 3), (-5, 2)):
            a, b = self.blocks(self.plain, *c), self.blocks(self.valley, *c)
            self.assertTrue((a[45:] == b[45:]).all(), f'{c}: the ground people built on is the same')
            self.assertFalse((a == b).all(), 'but not what is deep under it')

    def test_mountains_all_round(self):
        high = lambda x, z, r=26: max(
            self.valley.column_info(x + i, z + j)[0] for i in range(-r, r + 1, 6) for j in range(-r, r + 1, 6)
        )
        for x, z in ((-14, -152), (178, 30), (30, 158), (-150, -20)):
            self.assertGreater(high(x, z), 80)
        i = np.arange(-240, 240, 7)
        X, Z = (v.ravel() for v in np.meshgrid(i, i))
        info = self.valley.column_info_v(X, Z)
        self.assertLessEqual(info['h'].max(), 108)
        # the one-column version agrees
        one = [self.valley.column_info(int(x), int(z)) for x, z in zip(X[::97], Z[::97])]
        self.assertEqual([o[0] for o in one], info['h'][::97].tolist())
        self.assertEqual([o[7] for o in one], info['biome'][::97].tolist())

    def test_caverns_and_ores(self):
        B, seen = self.reg.B, set()
        for (x, y, z), (a, b, c), _ in CAVERNS.values():
            d = self.blocks(self.valley, x >> 4, z >> 4)
            seen |= set(np.unique(d[1:44]).tolist())
            self.assertGreater((d[max(3, y - b) : y + b] == 0).mean(), 0.2, 'an open cavern')
        for n, _ in ORES:
            if n in B:
                self.assertIn(B[n], seen, n)
        self.assertTrue((self.blocks(self.valley, 0, 0)[0] == B['bedrock']).all())

    def test_a_world_with_the_setting(self):
        w = World(self.reg, 1825156137, {'land': 'valley'})
        w.chunk(0, -7)
        w.chunk(0, 0)
        w.set_block(3, 20, -104, self.reg.B['planks'])
        w2 = World.from_json(self.reg, w.to_json())
        w2.chunk(0, -7)
        self.assertEqual(w2.settings['land'], 'valley')
        self.assertEqual(w2.block_name(3, 20, -104), 'planks')
        self.assertIsNone(World(self.reg, 5).gen.land)
        self.assertIsNone(World(self.reg, 5, {'worldType': 'flat', 'land': 'valley'}).gen.land)


if __name__ == '__main__':
    unittest.main()
