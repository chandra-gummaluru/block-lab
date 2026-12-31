"""Things on the ground, which everybody sees and anybody can pick up; and belts, hoppers and sorters that move them."""

import math
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41


class BeltsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', create={'seed': 3, 'settings': {'worldType': 'flat', 'weather': False}, 'mods': ['circuits', 'machines']})
        self.a, self.b = [], []
        self.ada, self.bob = self.r.join('Ada', self.a.append), self.r.join('Bob', self.b.append)
        for p in (self.ada, self.bob):
            self.r.handle(p, {'t': 'move', 'p': [3.5, Y, 3.5]})
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    def drop(self, item, x, z, n=1, y=Y + 1.3):
        return self.r.drops.put(item, n, (x, y, z), (0, 0, 0), 0)

    def where(self, d):
        return tuple(math.floor(v) for v in d['p'])

    def box(self, *p):
        return [(s['item'], s['count']) for s in self.r.world.boxes.get(','.join(map(str, p))) or [] if s]

    def last(self, out, t):
        return next((m for m in reversed(out) if isinstance(m, dict) and m.get('t') == t), None)

    def line(self, n, z=0, m=1):
        for x in range(n):
            self.put(x, Y, z, 'machines:belt', m)

    # ----- drops -----
    def test_one_throws_and_the_other_picks_up(self):
        self.r.handle(self.ada, {'t': 'drop', 'item': 'stone_pickaxe', 'count': 1, 'at': [3.5, 43, 3.5], 'vel': [0, 0, 0], 'wait': 0.4, 'keep': {'dur': 7, 'x': 1}})
        self.tick()
        new = self.last(self.b, 'drops')['new'][0]
        self.assertEqual(new[1:3], ['stone_pickaxe', 1])
        self.r.handle(self.bob, {'t': 'pick', 'id': new[0], 'n': 1})
        self.assertIsNone(self.last(self.b, 'got'), 'too soon')
        self.tick(20)
        self.r.handle(self.bob, {'t': 'pick', 'id': new[0], 'n': 1})
        self.r.handle(self.ada, {'t': 'pick', 'id': new[0], 'n': 1})
        self.assertEqual(self.last(self.b, 'got'), {'t': 'got', 'item': 'stone_pickaxe', 'count': 1, 'keep': {'dur': 7}})
        self.assertIsNone(self.last(self.a, 'got'), 'only one gets it')
        self.tick()
        self.assertEqual(self.last(self.a, 'drops')['gone'], [new[0]])

    def test_only_what_fits_and_from_near(self):
        d = self.drop('dirt', 3.5, 3.5, 10)
        self.tick(20)
        self.r.handle(self.ada, {'t': 'pick', 'id': d['id'], 'n': 4})
        self.assertEqual((self.last(self.a, 'got')['count'], d['count']), (4, 6))
        self.r.handle(self.ada, {'t': 'move', 'p': [13, Y, 3]})
        self.r.handle(self.ada, {'t': 'pick', 'id': d['id'], 'n': 4})
        self.assertEqual(d['count'], 6)
        for bad in ({'item': 'nothing', 'count': 1, 'at': [3, 43, 3]}, {'item': 'dirt', 'count': 0, 'at': [3, 43, 3]}, {'item': 'dirt', 'count': 1, 'at': [3, 'a', 3]}):
            self.r.handle(self.ada, {'t': 'drop', **bad})
        self.assertEqual(len(self.r.drops.all), 1)

    def test_they_join_up_are_saved_and_go_in_time(self):
        self.drop('dirt', 3.4, 3.5, 3)
        self.drop('dirt', 3.6, 3.5, 4)
        self.drop('stone', 3.6, 3.5)
        self.tick(45)
        self.assertEqual(sorted(d['count'] for d in self.r.drops.all.values()), [1, 7])
        self.r.save()
        self.r.open('w')
        self.assertEqual(sorted((d['item'], d['count']) for d in self.r.drops.all.values()), [('dirt', 7), ('stone', 1)])
        self.assertEqual(len([m for m in self.a if isinstance(m, dict) and m.get('all') is True][-1]['new']), 2)
        for cx in range(-1, 2):
            for cz in range(-1, 2):
                self.r.world.chunk(cx, cz)
        self.tick(301 * 20)
        self.assertEqual(self.r.drops.all, {})

    # ----- belts -----
    def test_a_belt_carries_round_a_corner_and_up_a_step(self):
        self.line(4)
        self.put(4, Y, 0, 'machines:belt', 2)
        self.put(4, Y, 1, 'machines:belt', 2)
        self.put(4, Y + 1, 2, 'machines:belt', 2)
        d = self.drop('stone', 0.5, 0.2)
        self.tick(20)
        self.assertAlmostEqual(d['v'][0], 1.5)
        self.tick(130)
        self.assertEqual(self.where(d), (4, Y, 3), 'off the end, onto the ground')
        # what the browsers were told is enough to know where it is
        self.assertAlmostEqual(d['p'][0], 4.5, 1)

    def test_things_wait_in_line(self):
        self.line(4)
        self.put(4, Y + 1, 0, 'stone')
        ds = [self.drop('stone', x + 0.5, 0.5) for x in range(3)]
        self.tick(100)
        xs = sorted(d['p'][0] for d in ds)
        self.assertGreater(xs[2], 3.8)
        self.assertTrue(all(b - a > 0.35 for a, b in zip(xs, xs[1:])), xs)

    def test_a_wire_runs_the_whole_line(self):
        self.line(5)
        self.put(0, Y, 1, 'circuits:const')
        self.put(0, Y, 1, 'air')
        self.assertTrue(any('switch' in n for n in self.r.registry.B))
        self.put(2, Y, 1, 'circuits:wire')
        self.tick(12)
        self.assertEqual({self.r.world.block_name(x, Y, 0) for x in range(5)}, {'machines:belt_off'})
        d = self.drop('stone', 1.5, 0.5)
        self.tick(30)
        self.assertEqual(self.where(d)[0], 1)
        self.put(2, Y, 1, 'air')
        self.tick(12)
        self.assertEqual({self.r.world.block_name(x, Y, 0) for x in range(5)}, {'machines:belt'})

    # ----- hoppers -----
    def test_chest_to_belt_to_furnace(self):
        self.put(0, Y + 2, 0, 'oak_chest')
        self.put(0, Y + 1, 0, 'machines:hopper')
        self.line(3)
        self.put(3, Y + 1, 0, 'furnace')
        self.put(3, Y, 0, 'machines:hopper')
        self.put(3, Y - 1, 0, 'oak_chest')
        self.r.world.boxes[f'0,{Y + 2},0'] = [{'item': 'coal', 'count': 1}, {'item': 'raw_iron', 'count': 8}] + [None] * 25
        self.tick(400)
        self.assertEqual(self.box(0, Y + 2, 0), [])
        self.assertTrue(self.r.world.block_name(3, Y + 1, 0).startswith('furnace'))
        self.tick(400)
        self.assertEqual(self.box(3, Y - 1, 0), [('iron_ingot', 8)], 'one piece of coal, all eight at once')

    def test_a_hopper_waits_while_somebody_looks(self):
        self.put(0, Y, 0, 'machines:hopper')
        self.put(0, Y + 1, 0, 'oak_chest')
        self.r.world.boxes[f'0,{Y + 1},0'] = [{'item': 'coal', 'count': 3}] + [None] * 26
        self.r.handle(self.ada, {'t': 'boxGet', 'at': [0, Y + 1, 0]})
        self.tick(60)
        self.assertEqual(self.box(0, Y + 1, 0), [('coal', 3)])
        self.r.handle(self.ada, {'t': 'boxShut', 'at': [0, Y + 1, 0]})
        self.tick(60)
        self.assertEqual((self.box(0, Y + 1, 0), self.box(0, Y, 0)), ([], [('coal', 3)]))
        d = self.drop('dirt', 0.5, 0.5, 5)
        self.put(0, Y + 1, 0, 'air')
        self.tick(20)
        self.assertNotIn(d['id'], self.r.drops.all, 'what falls on it goes in')
        self.assertIn(('dirt', 5), self.box(0, Y, 0))

    # ----- sorting -----
    def test_the_sorter_by_what_is_shown_in_it(self):
        self.line(2)
        self.put(2, Y, 0, 'machines:sorter', 1)
        for z, m in ((-1, 0), (1, 2)):
            self.put(2, Y, z, 'machines:belt', m)
        self.put(3, Y, 0, 'machines:belt', 1)
        self.r.world.boxes[f'2,{Y},0'] = [{'item': 'coal', 'count': 1}, None, None, {'item': 'dirt', 'count': 1}, None, None]
        got = {}
        for n in ('coal', 'dirt', 'stone'):
            d = self.drop(n, 0.5, 0.5)
            self.tick(75)
            got[n] = self.where(d)
        self.assertEqual((got['coal'][2] < -0, got['dirt'][2] > 0, got['stone'][0] > 3), (True, True, True), got)

    def test_the_sensor_sees_what_it_looks_for(self):
        self.put(0, Y, 0, 'machines:belt_off', 1)
        self.put(0, Y, 1, 'machines:eye', 0)
        self.put(0, Y, 2, 'circuits:wire')
        cat = self.r.mods.mods['circuits'].circuits.cat if hasattr(self.r.mods, 'mods') else None
        read = lambda: cat.specs['machines:eye']['read'](None, {'pos': (0, Y, 1)})
        self.assertEqual(read(), (0, 1))
        self.r.drops.put('coal', 1, (0.5, Y + 1.3, 0.5), (0, 0, 0), 0)
        self.r.drops.tick()
        self.assertEqual(read(), (1, 1))
        self.r.world.boxes[f'0,{Y},1'] = [{'item': 'dirt', 'count': 1}]
        self.assertEqual(read(), (0, 1))


if __name__ == '__main__':
    unittest.main()
