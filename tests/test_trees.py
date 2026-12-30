"""Trees that grow by themselves: whole, with room round them, and the same however the land is come upon."""

import random
import time
import unittest

import numpy as np

from blocklab import trees
from blocklab.registry import Registry
from blocklab.worldgen import SHARED_CHUNKS, ChunkMaker, Generator

SEED = 4711
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


class TreesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = Registry.load()
        cls.gen = Generator(cls.reg, SEED, trees='natural')

    def test_each_kind_is_in_one_piece(self):
        for kind in trees.KINDS:
            for n in range(25):
                t = trees.grow(kind, random.Random(n))
                cells = {*t.wood, *t.leaves}
                self.assertTrue(cells, kind)
                self.assertLessEqual(max(max(abs(x), abs(z)) for x, _, z in cells), trees.REACH, kind)
                foot = [c for c in t.wood if c[1] == min(y for _, y, _ in t.wood)]
                todo, seen = foot[:1], set(foot[:1])
                near = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
                while todo:  # limbs may run on the slant; every leaf hangs on something
                    x, y, z = todo.pop()
                    for a, b, c in near:
                        q = (x + a, y + b, z + c)
                        if q in cells and q not in seen:
                            seen.add(q)
                            todo.append(q)
                self.assertEqual(seen, cells, (kind, n))

    def test_none_is_cut_off_where_chunks_meet(self):
        """Everything a tree is made of is there, whichever chunk it's in."""
        got = {}

        def at(x, y, z):
            c = (x >> 4, z >> 4)
            if c not in got:
                got[c] = np.asarray(self.gen.generate(*c)[0])
            return self.reg.blocks[int(got[c][(x & 15) + (z & 15) * 16 + y * 256])].name

        found = [(x0, z0) for x0 in range(-480, 480, 96) for z0 in range(-480, 480, 96)]
        some = [t for x0, z0 in found for t in self.gen.trees_near(x0, z0, x0 + 32, z0 + 32)][:40]
        self.assertGreater(len(some), 15)
        for t in some:
            _, leaf, trunk, _, leaves, _ = self.gen.tree_at(*t)
            leafy = self.reg.blocks[leaf].name
            # (the foot of a wide one can be inside a slope)
            missing = [tuple(c) for c in trunk.tolist() if t[2] < c[1] < 128 and at(*c) in ('air', leafy)]
            self.assertEqual(missing, [], t)
            bare = sum(at(*c) == 'air' for c in leaves.tolist() if c[1] < 128)
            self.assertEqual(bare, 0, t)

    def test_worlds_from_before_keep_theirs(self):
        old, new = Generator(self.reg, SEED), self.gen
        self.assertFalse(old.natural)
        self.assertNotEqual(old._key(0, 0), new._key(0, 0))

    def test_terrain_is_made_ahead(self):
        gen, maker = Generator(self.reg, 99, trees='natural'), ChunkMaker()
        for cx in range(20):
            maker.ask(gen, cx, 0)
        self.assertLessEqual(len(maker.asked), maker.AHEAD)
        end = time.time() + 20
        while maker.asked and time.time() < end:
            time.sleep(0.02)
        self.assertTrue(gen.made(0, 0))
        self.assertFalse(gen.made(19, 0), 'it asks again when it gets there')
        self.assertIn(gen._key(0, 0), SHARED_CHUNKS)


if __name__ == '__main__':
    unittest.main()
