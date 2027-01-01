"""What a field needs: soil that tires, compost, scarecrows against crows, and squirrels that bury nuts."""

import random
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

Y = 41


class Fields:
    world = 'flat'

    def setUp(self):
        random.seed(5)
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.r = Room(self.dir, self.dir / 'mods', log=lambda *a: self.log.append(a))
        self.r.open('w', create={'seed': 3, 'settings': {'worldType': self.world, 'weather': False, 'daylight': False}})
        self.r.day_time = 0.25
        self.out = []
        self.p = self.r.join('Ada', self.out.append)
        self.r.handle(self.p, {'t': 'move', 'p': [3.5, Y, 3.5]})
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def name(self, *p):
        return self.r.world.block_name(*p)

    def harvest(self, crop):
        """Somebody grows this and digs it up."""
        self.put(3, Y, 3, f'{crop}_crop_3')
        self.r.handle(self.p, {'t': 'set', 'list': [[3, Y, 3, 'air', 0]]})

    def spread(self, x, y, z):
        self.out.clear()
        self.r.handle(self.p, {'t': 'farm', 'at': [x, y, z]})
        return any(isinstance(m, dict) and m.get('t') == 'farm' for m in self.out)


class FarmTest(Fields, unittest.TestCase):
    def test_the_same_crop_tires_the_soil_and_another_rests_it(self):
        self.put(3, Y - 1, 3, 'farmland')
        self.harvest('wheat')
        self.harvest('wheat')
        self.assertEqual(self.name(3, Y - 1, 3), 'farmland')
        self.harvest('wheat')
        self.assertEqual(self.name(3, Y - 1, 3), 'farmland_poor')
        self.r.save()
        self.r.open('w')
        for cx in (-1, 0):
            for cz in (-1, 0):
                self.r.world.chunk(cx, cz)
        self.harvest('potato')
        self.assertEqual(self.name(3, Y - 1, 3), 'farmland')
        for crop in ('wheat', 'potato') * 5:
            self.harvest(crop)
        self.assertEqual(self.name(3, Y - 1, 3), 'farmland', 'two in turn never tire it')

    def test_peas_do_it_good(self):
        self.put(3, Y - 1, 3, 'farmland')
        for _ in range(6):
            self.harvest('peas')
        self.assertEqual(self.name(3, Y - 1, 3), 'farmland')

    def test_compost(self):
        self.put(3, Y - 1, 3, 'farmland')
        self.assertFalse(self.spread(3, Y - 1, 3), 'nothing wrong with it')
        for _ in range(3):
            self.harvest('wheat')
        self.assertTrue(self.spread(3, Y - 1, 3))
        self.assertEqual(self.name(3, Y - 1, 3), 'farmland')
        self.put(3, Y, 3, 'wheat_crop_1')
        self.assertTrue(self.spread(3, Y, 3))
        self.assertEqual(self.name(3, Y, 3), 'wheat_crop_2')
        self.put(5, Y, 3, 'sapling')
        due = self.r.world.woods[-1]['due']
        self.assertTrue(self.spread(5, Y, 3))
        self.assertLess(self.r.world.woods[-1]['due'], due)
        self.assertFalse(self.spread(8, Y - 1, 8))

    def test_the_bin_makes_it_from_scraps(self):
        self.put(3, Y, 3, 'compost_bin')
        slots = [{'item': 'rotten_food', 'count': 2}, {'item': 'wheat_seeds', 'count': 5}, None, None, None, None]
        self.r.handle(self.p, {'t': 'boxSet', 'at': [3, Y, 3], 'slots': slots})
        for _ in range(21 * 20):
            self.r.tick()
        got = [s and (s['item'], s['count']) for s in self.r.world.boxes[f'3,{Y},3']]
        self.assertEqual(got[3], ('compost', 1))
        self.assertEqual(sum(s[1] for s in got[:3] if s), 3)
        self.r.handle(self.p, {'t': 'boxSet', 'at': [3, Y, 3], 'slots': [{'item': 'stone', 'count': 9}] + [None] * 5})
        for _ in range(21 * 20):
            self.r.tick()
        self.assertFalse(any(s and s['item'] == 'compost' for s in self.r.world.boxes[f'3,{Y},3']))


class CrowTest(Fields, unittest.TestCase):
    world = 'normal'

    def setUp(self):
        super().setUp()
        w = self.r.world
        # a field on level ground, and somebody not far off
        for x in range(-6, 30):
            for z in range(-6, 30):
                for y in range(60, 75):
                    w.set_block(x, y, z, self.r.registry.B['grass' if y == 60 else 'air'])
                for y in range(75, 110):
                    if w.get_block(x, y, z):
                        w.set_block(x, y, z, 0)
        self.r.handle(self.p, {'t': 'move', 'p': [2.5, 61, 2.5]})
        self.put(15, 60, 15, 'farmland')
        self.put(15, 61, 15, 'wheat_crop_1')

    def tick(self, s):
        for _ in range(int(s * 20)):
            self.r.tick()

    def crow(self):
        for _ in range(200):
            c = self.r.farm.send_crow(self.p)
            if c:
                return c

    def test_a_crow_eats_the_crop(self):
        c = self.crow()
        self.assertEqual(c.task, (15, 61, 15))
        self.tick(16)
        self.assertEqual(self.name(15, 61, 15), 'air')
        self.tick(20)
        self.assertFalse(any(o.kind == 'crow' for o in self.r.wildlife.all.values()))

    def test_somebody_close_scares_it_off(self):
        self.crow()
        self.tick(5)
        self.r.handle(self.p, {'t': 'move', 'p': [13.5, 61, 13.5]})
        self.tick(12)
        # (it may have grown in the meantime)
        self.assertTrue(self.name(15, 61, 15).startswith('wheat_crop'))

    def test_a_scarecrow_keeps_them_away(self):
        self.put(18, 61, 18, 'scarecrow')
        self.assertIsNone(self.crow())

    def test_a_squirrel_takes_nuts_and_buries_them(self):
        self.put(12, 61, 12, 'nut_pile')
        self.r.farm.rng.random = lambda: 0.1
        self.r.farm.nuts(12, 61, 12)
        self.assertTrue(any(c.errand for c in self.r.wildlife.all.values()))
        for _ in range(90):
            self.tick(1)
            if self.r.farm.buried:
                break
        self.assertEqual(self.name(12, 61, 12), 'air')
        x, y, z, _ = self.r.farm.buried[0]
        self.r.farm.buried[0][3] = 0
        self.tick(6)
        self.assertEqual(self.name(x, y, z), 'sapling')


if __name__ == '__main__':
    unittest.main()
