"""Dogs, horses, snares, arrows and the drying rack (pets.py, hunting.py)."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41


class HuntingTest(unittest.TestCase):
    single = False

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.new(create={'seed': 3, 'settings': {'worldType': 'flat', 'weather': False}})

    def new(self, **kw):
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', **kw)
        self.a, self.b = [], []
        self.ada, self.bob = self.r.join('Ada', self.a.append), self.r.join('Bob', self.b.append)
        for cx in range(-3, 4):
            for cz in range(-3, 4):
                self.r.world.chunk(cx, cz)
        self.move(self.ada, 1.5, 2.5)
        self.move(self.bob, 9.5, 2.5)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def move(self, p, x, z, y=Y):
        self.r.handle(p, {'t': 'move', 'p': [x, y, z], 'yaw': 0})

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    def win(self, kind, p=None):
        w = self.r.wildlife
        c = w.add(kind, 2.5, Y, 4.5)
        item = 'raw_meat' if kind == 'dog' else 'apple'
        for _ in range(3):
            self.assertEqual(c.group, 'land')
            self.r.handle(p or self.ada, {'t': 'wild', 'op': 'feed', 'id': c.id, 'item': item})
        self.assertEqual(c.group, 'pet')
        return c

    def test_three_meals_win_a_dog_that_comes_along(self):
        c = self.win('dog')
        self.move(self.ada, 14.5, 4.5)
        self.tick(200)
        self.assertLess(self.r.wildlife.closest(*self.r.wildlife.at(c)[::2])[0], 6)
        self.assertLess(abs(self.r.wildlife.at(c)[0] - 14.5), 6)
        self.r.handle(self.ada, {'t': 'pet', 'op': 'use', 'id': c.id})
        self.assertTrue(c.stay)
        at = self.r.wildlife.at(c)
        self.move(self.ada, 0.5, 4.5)
        self.tick(100)
        self.assertEqual(self.r.wildlife.at(c), at)

    def test_only_its_owner_tells_a_dog_what_to_do(self):
        c = self.win('dog')
        self.move(self.bob, 3.5, 2.5)
        self.r.handle(self.bob, {'t': 'pet', 'op': 'use', 'id': c.id})
        self.assertFalse(c.stay)

    def test_a_horse_goes_where_its_rider_goes(self):
        c = self.win('horse')
        self.r.handle(self.ada, {'t': 'pet', 'op': 'use', 'id': c.id})
        self.assertEqual(c.rider, self.ada.id)
        self.r.handle(self.bob, {'t': 'pet', 'op': 'use', 'id': c.id})
        self.assertEqual(c.rider, self.ada.id)
        self.move(self.ada, 20.5, 2.5)
        self.tick(4)
        self.r.handle(self.ada, {'t': 'pet', 'op': 'off'})
        self.assertIsNone(c.rider)
        self.assertEqual(self.r.wildlife.at(c), (20.5, Y, 2.5))

    def test_they_are_saved_with_the_world(self):
        self.win('dog')
        self.win('horse')
        self.r.save()
        self.r.close()
        self.new()
        self.assertEqual(sorted((c.kind, c.named) for c in self.r.pets.all()), [('dog', 'Ada'), ('horse', 'Ada')])
        self.tick(30)
        self.assertEqual(len(self.r.pets.all()), 2, 'they stay, even with animals off in this kind of world')

    def test_nobody_hurts_a_pet(self):
        c = self.win('horse')
        for _ in range(9):
            self.r.handle(self.bob, {'t': 'wild', 'op': 'hit', 'id': c.id, 'n': 12})
        self.assertIn(c.id, self.r.wildlife.all)

    def test_a_snare_catches_something_when_nobody_is_near(self):
        for ch in self.r.world.chunks.values():
            ch.biome = bytes([next(i for i, b in enumerate(self.r.registry.biomes) if 'rabbit' in b['animals'])]) * 256
        self.put(1, Y, 4, 'snare')
        self.r.handle(self.ada, {'t': 'hunt', 'at': [1, Y, 4], 'item': 'carrot'})
        self.assertEqual(self.r.world.block_name(1, Y, 4), 'snare_baited')
        self.assertTrue(any(m.get('t') == 'baited' for m in self.a if isinstance(m, dict)))
        self.r.hunting.rng.random = lambda: 0
        self.r.world.tick_count = 1199
        self.tick(2)
        self.assertEqual(self.r.world.block_name(1, Y, 4), 'snare_baited', 'somebody is near')
        self.move(self.ada, 20.5, 4.5)
        self.move(self.bob, 20.5, 4.5)
        self.r.world.tick_count = 1799
        self.tick(2)
        self.assertEqual(self.r.world.block_name(1, Y, 4), 'snare_full')
        self.move(self.ada, 1.5, 2.5)
        self.r.handle(self.ada, {'t': 'hunt', 'at': [1, Y, 4]})
        self.assertEqual([d['item'] for d in self.r.drops.all.values()], ['raw_meat'])

    def test_smoke_is_faster_than_air(self):
        took = []
        for x, fire in ((1, False), (5, True)):
            self.put(x, Y + 1, 4, 'drying_rack')
            if fire:
                self.put(x, Y, 4, 'campfire')
            self.r.set_box((x, Y + 1, 4), slots=[{'item': 'raw_meat', 'count': 1}] + [None] * 5)
            self.r.kitchen.changed((x, Y + 1, 4))
            n = 0
            while not any(s and s['item'] == 'smoked_meat' for s in self.r.world.boxes[f'{x},{Y + 1},4']) and n < 3000:
                self.tick(5)
                n += 5
            took.append(n)
        self.assertAlmostEqual(took[0], 1200, delta=20)
        self.assertAlmostEqual(took[1], 300, delta=20)


if __name__ == '__main__':
    unittest.main()
