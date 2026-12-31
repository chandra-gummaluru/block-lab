"""Fruit trees, beehives, field maps and ruins (orchard.py, maps.py, ruins.py)."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab import ruins
from blocklab.orchard import shape
from blocklab.registry import Registry
from blocklab.room import Room
from blocklab.worldgen import Generator

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41
AT = (1, Y, 4)


class OrchardTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.new(create={'seed': 3, 'settings': {'worldType': 'flat', 'weather': False, 'season': 'summer'}})

    def new(self, **kw):
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', **kw)
        self.a = []
        self.ada = self.r.join('Ada', self.a.append)
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)
        self.r.handle(self.ada, {'t': 'move', 'p': [1.5, Y, 1.5], 'yaw': 0})

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def put(self, p, n, m=0):
        self.r.world.set_block(*p, self.r.registry.B[n], m)

    def at(self, p):
        return self.r.world.block_name(*p)

    def turn(self):
        """What happens next to the tree, now."""
        self.r.orchard.turn(AT, self.r.orchard.trees[AT])

    def crown(self):
        return [self.at(q) for q in shape(*AT)[1]]

    def test_a_tree_grows_blooms_bears_and_rests(self):
        self.put(AT, 'pear_sapling')
        t = self.r.orchard.trees[AT]
        t['due'] = 0
        self.r.world.tick_count = 19
        self.r.tick()
        self.assertEqual(self.at(AT), 'log')
        self.assertEqual(set(self.crown()), {'pear_leaves'})
        self.turn()
        self.assertEqual(set(self.crown()), {'pear_leaves_bloom'})
        self.turn()
        self.assertEqual(self.crown().count('pear_leaves_ripe'), 9)
        for q in shape(*AT)[1]:
            if self.at(q) == 'pear_leaves_ripe':
                self.r.handle(self.ada, {'t': 'use', 'at': list(q)})
        self.assertEqual((t['stage'], set(self.crown())), ('rest', {'pear_leaves'}))
        self.assertGreaterEqual(sum(d['count'] for d in self.r.drops.all.values()), 9)

    def test_bees_double_the_fruit(self):
        self.put((5, Y, 4), 'beehive')
        self.put(AT, 'apple_sapling')
        for _ in range(3):
            self.turn()
        self.assertEqual(self.crown().count('apple_leaves_ripe'), 18)

    def test_compost_halves_the_wait_and_a_felled_tree_is_gone(self):
        self.put(AT, 'cherry_sapling')
        due = self.r.orchard.trees[AT]['due']
        self.assertTrue(self.r.farm.compost(*AT))
        self.assertAlmostEqual(self.r.orchard.trees[AT]['due'], due / 2, delta=due * 0.02)
        self.turn()
        self.put(AT, 'air')
        self.assertEqual(self.r.orchard.trees, {})

    def test_honey_and_stings(self):
        hive = (1, Y, 3)
        self.put(hive, 'beehive')
        for x in range(12):
            self.put((x - 6, Y, 6), 'daisy')
        self.r.day_time = 0.25
        self.r.orchard.hives[hive] = 0.999
        self.r.world.tick_count = 199
        self.r.tick()
        self.r.tick()
        self.assertEqual(self.at(hive), 'beehive_full')
        self.r.handle(self.ada, {'t': 'use', 'at': list(hive)})
        self.assertTrue(any(m.get('t') == 'stung' for m in self.a if isinstance(m, dict)))
        self.assertEqual([(d['item'], d['count']) for d in self.r.drops.all.values()], [('honey', 3)])
        self.a.clear()
        self.put(hive, 'beehive_full')
        self.put((2, Y, 3), 'campfire')
        self.r.handle(self.ada, {'t': 'use', 'at': list(hive)})
        self.assertFalse(any(m.get('t') == 'stung' for m in self.a if isinstance(m, dict)))

    def test_trees_and_marks_are_saved(self):
        self.put(AT, 'pear_sapling')
        self.put((5, Y, 4), 'beehive')
        self.r.handle(self.ada, {'t': 'chart', 'op': 'walk'})
        self.r.handle(self.ada, {'t': 'chart', 'op': 'mark', 'name': 'Camp'})
        self.r.save()
        self.r.close()
        self.new()
        self.assertEqual(list(self.r.orchard.trees), [AT])
        self.assertEqual(list(self.r.orchard.hives), [(5, Y, 4)])
        self.a.clear()
        self.r.handle(self.ada, {'t': 'chart', 'op': 'open'})
        for _ in range(60):
            self.r.tick()
        m = next(m for m in self.a if isinstance(m, dict) and m.get('t') == 'chart')
        self.assertEqual(m['places'], [['Camp', 1, 1]])
        import base64

        import numpy as np

        ids = np.frombuffer(base64.b64decode(m['ids']), '<u2').reshape(m['h'], m['w'])
        self.assertTrue(ids[1 - m['z'], 1 - m['x']])
        self.assertFalse(ids[0, 0], 'where nobody has been the paper is empty')
        self.assertEqual((ids > 0).any(axis=0).sum(), 80, 'five chunks across')

    def test_an_old_chest_has_something_in_it_once(self):
        self.put((1, Y, 3), 'old_chest')
        self.r.handle(self.ada, {'t': 'boxGet', 'at': [1, Y, 3]})
        got = [s for s in self.r.world.boxes[f'1,{Y},3'] if s]
        self.assertTrue(any(s['item'].startswith('old_note_') for s in got))
        for item, *_ in ruins.LOOT:
            self.assertIn(item, self.r.registry.items)
        self.r.world.boxes[f'1,{Y},3'] = [None] * 9
        self.r.handle(self.ada, {'t': 'boxGet', 'at': [1, Y, 3]})
        self.assertFalse(any(self.r.world.boxes[f'1,{Y},3']))


class RuinsTest(unittest.TestCase):
    def test_some_chunks_have_one_and_old_worlds_none(self):
        reg = Registry.load()
        new, before = (Generator(reg, 11, geology=True, trees='natural', old=o) for o in (True, False))
        chest, n = reg.B['old_chest'], 0
        for cx in range(-14, 14):
            for cz in range(-14, 14):
                a = new.generate(cx, cz)[0]
                if (a == chest).any():
                    n += 1
                    self.assertFalse((before.generate(cx, cz)[0] == chest).any())
        self.assertGreater(n, 2)
        self.assertLess(n, 40)


if __name__ == '__main__':
    unittest.main()
