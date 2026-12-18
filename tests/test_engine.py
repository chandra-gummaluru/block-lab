"""The engine: same worlds as the original JavaScript version, block rules, saving."""
import hashlib
import unittest

from blocklab.registry import Registry
from blocklab.world import World, make_world
from blocklab.worldgen import Generator
from blocklab.noise import Rng, hash3

REG = Registry.load()
B = REG.B


class TestWorldgen(unittest.TestCase):
    def test_same_chunks_as_the_javascript_version(self):
        # fingerprints of chunks made by the original JavaScript engine
        for seed, cx, cz, md5 in [(99, 0, 0, 'b7c0a5457333ba9c79cc219149c1fd4f'), (1234, 0, 0, 'c735c24c80f9865fd60b44c2afb0a1e4'),
                                  (-5, 0, 0, '476b0b83efbc5d12da7185dd054758ea'), (1234, 5, 10, '48f01fad444346f3d85b3c80061163e2')]:
            data, *_ = Generator(REG, seed).generate(cx, cz)
            self.assertEqual(hashlib.md5(data.tobytes()).hexdigest(), md5, f'seed {seed} chunk {cx},{cz}')

    def test_scalar_and_array_column_info_agree(self):
        g = Generator(REG, 4242)
        import numpy as np
        xs, zs = np.arange(-300, 300, 7), np.arange(-200, 400, 7)[:len(np.arange(-300, 300, 7))]
        v = g.column_info_v(xs, zs)
        for i, (x, z) in enumerate(zip(xs.tolist(), zs.tolist())):
            s = g.column_info(x, z)
            self.assertEqual((s[0], s[7]), (int(v['h'][i]), int(v['biome'][i])))

    def test_flat_and_empty_worlds(self):
        data, *_ = Generator(REG, 1, 'flat').generate(3, -2)
        self.assertEqual([data[y * 256] for y in (0, 1, 37, 40, 41)], [B['bedrock'], B['stone'], B['dirt'], B['grass'], 0])
        data, *_ = Generator(REG, 1, 'empty').generate(0, 0)
        self.assertEqual(data[40 * 256], B['stone'])
        data, *_ = Generator(REG, 1, 'empty').generate(3, 3)
        self.assertFalse(data.any())

    def test_random_numbers_repeat(self):
        a, b = Rng(5), Rng(5)
        self.assertEqual([a() for _ in range(5)], [b() for _ in range(5)])
        self.assertEqual(hash3(1, 2, 3, 4), hash3(1, 2, 3, 4))


class TestRules(unittest.TestCase):
    def setUp(self):
        self.w = make_world(REG, 5, {'worldType': 'flat'})
        for cx in range(-2, 3):
            for cz in range(-2, 3): self.w.chunk(cx, cz)

    def run_ticks(self, n):
        for _ in range(n): self.w.tick()

    def test_water_spreads_from_a_source_and_drains_when_removed(self):
        w = self.w
        w.set_block(0, 41, 0, B['water'])
        self.run_ticks(80)
        self.assertEqual(w.get_block(5, 41, 0), B['water'])
        self.assertEqual(w.get_meta(5, 41, 0), 5)
        self.assertEqual(w.get_block(8, 41, 0), 0, 'flows 7 blocks at most')
        w.set_block(0, 41, 0, 0)
        self.run_ticks(120)
        self.assertEqual(sum(1 for x in range(-8, 9) for z in range(-8, 9) if w.get_block(x, 41, z) == B['water']), 0)

    def test_sand_falls_and_plants_need_ground(self):
        w = self.w
        w.set_block(3, 45, 3, B['sand']); w.set_block(6, 41, 6, B['flower_red'])
        w.set_block(6, 40, 6, 0)
        self.run_ticks(30)
        self.assertEqual(w.get_block(3, 41, 3), B['sand'])
        self.assertEqual(w.get_block(6, 41, 6), 0)

    def test_saving_keeps_changes_and_translates_block_ids(self):
        w = self.w
        w.set_block(1, 41, 1, B['glass']); w.set_block(2, 41, 1, B['torch'])
        d = w.to_json()
        d['blockNames'] = list(reversed(d['blockNames']))   # pretend the file was made with another block order
        n = len(d['blockNames'])
        d['edits'] = {k: [[i, (n - 1 - (v & 255)) | (v & ~255)] for i, v in lst] for k, lst in d['edits'].items()}
        w2 = World.from_json(REG, d)
        w2.chunk(0, 0)
        self.assertEqual(w2.get_block(1, 41, 1), B['glass'])
        self.assertEqual(w2.get_block(2, 41, 1), B['torch'])

    def test_recipes(self):
        g = [None] * 9
        g[4] = 'log'
        self.assertEqual(REG.match_recipe(g, 3)['out'], ['planks', 4])
        g = [None, 'planks', None, None, 'planks', None, None, None, None]
        self.assertEqual(REG.match_recipe(g, 3)['out'], ['stick', 4])


if __name__ == '__main__':
    unittest.main()
