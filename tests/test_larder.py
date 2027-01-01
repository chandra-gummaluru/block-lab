"""Food goes bad in boxes too, slower in the cold (larder.py)."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.larder import mix
from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41


class LarderTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.new(create={'seed': 3, 'mode': 'survival', 'settings': {'worldType': 'flat', 'weather': False, 'animals': False}})

    def new(self, **kw):
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', **kw)
        self.a = []
        self.ada = self.r.join('Ada', self.a.append)
        self.load()
        self.r.handle(self.ada, {'t': 'move', 'p': [1.5, Y, 2.5], 'yaw': 0})

    def load(self):
        for cx in range(-1, 2):
            for cz in range(-1, 2):
                self.r.world.chunk(cx, cz)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def put(self, p, n, slots=()):
        w = self.r.world
        w.set_block(*p, self.r.registry.B[n])
        if slots:
            size = self.r.registry.blocks[w.get_block(*p)].extra['container']
            w.boxes[','.join(map(str, p))] = [dict(s) if s else None for s in slots] + [None] * (size - len(slots))

    def box(self, p):
        return self.r.world.boxes[','.join(map(str, p))]

    def tick(self, seconds):
        for _ in range(int(seconds * 20)):
            self.r.tick()

    def larder(self, seconds):
        """The same, but only what's done for food, and so much faster."""
        w = self.r.world
        for _ in range(int(seconds / 5)):
            w.tick_count += 100 - w.tick_count % 100
            self.r.larder.tick()

    MEAT = {'item': 'raw_meat', 'count': 3}

    def test_meat_in_a_chest_lasts_twice_as_long_as_carried_and_then_rots(self):
        c = (1, Y, 0)
        self.put(c, 'oak_chest', [self.MEAT, {'item': 'stone', 'count': 2}])
        self.larder(2390)
        self.assertEqual(self.box(c)[0]['item'], 'raw_meat')
        self.larder(15)
        self.assertEqual(self.box(c)[:2], [{'item': 'rotten_food', 'count': 3}, {'item': 'stone', 'count': 2}])

    def test_it_really_runs_with_the_world(self):
        c = (1, Y, 0)
        self.put(c, 'oak_chest', [self.MEAT])
        self.tick(20)
        self.assertAlmostEqual(self.box(c)[0]['age'], 10, delta=2.5)

    def test_when_it_does_not(self):
        c = (1, Y, 0)
        for how in ('creative', 'off', 'empty'):
            self.put(c, 'oak_chest', [self.MEAT])
            self.r.mode = 'creative' if how == 'creative' else 'survival'
            self.r.world.settings['spoilage'] = how != 'off'
            if how == 'empty':
                self.r.leave(self.ada)
            self.larder(100)
            self.assertNotIn('age', self.box(c)[0], how)

    def test_an_ice_box_is_cold_while_there_is_ice(self):
        c = (1, Y, 0)
        self.put(c, 'ice_box', [self.MEAT, *[None] * 11, {'item': 'ice_chunk', 'count': 1}])
        self.r.larder.changed(c)
        self.assertEqual(self.r.world.block_name(*c), 'ice_box_on')
        self.assertIsNone(self.box(c)[12])
        self.larder(1195)
        self.assertAlmostEqual(self.box(c)[0]['age'], 200, delta=3)
        self.larder(10)
        self.assertEqual(self.r.world.block_name(*c), 'ice_box')
        was = self.box(c)[0]['age']
        self.larder(100)
        self.assertAlmostEqual(self.box(c)[0]['age'] - was, 50, delta=3)

    def power(self):
        """A fridge with a generator beside it."""
        self.put((1, Y, 0), 'power:fridge', [self.MEAT])
        self.put((2, Y, 0), 'power:generator', [{'item': 'coal', 'count': 2}])
        self.tick(3)

    def test_a_refrigerator_needs_power(self):
        c = (1, Y, 0)
        self.power()
        self.assertEqual(self.r.world.block_name(*c), 'power:fridge_on')
        self.box(c)[0].pop('age', None)
        self.larder(300)
        self.assertAlmostEqual(self.box(c)[0]['age'], 20, delta=1)
        self.assertEqual(self.box(c)[18], {'item': 'ice_chunk', 'count': 1}, 'and it makes ice')
        self.put((2, Y, 0), 'air')
        self.tick(3)
        self.assertEqual(self.r.world.block_name(*c), 'power:fridge')

    def test_it_uses_a_fifth_of_what_a_light_does(self):
        self.power()
        left = lambda: self.r.mods.data['power']['left'][f'2,{Y},0']
        self.tick(1)
        was = left()
        self.tick(10)
        # (100 W for itself and 250 for the generator's fire)
        self.assertAlmostEqual((was - left()) / 200, 350, delta=10)

    def test_a_chest_far_away_goes_on_by_its_own_rule(self):
        c = (1, Y, 0)
        self.put(c, 'oak_chest', [self.MEAT])
        self.put((3, Y, 0), 'ice_box', [self.MEAT, *[None] * 11, {'item': 'ice_chunk', 'count': 1}])
        self.r.larder.changed((3, Y, 0))
        self.r.world.chunks.clear()
        self.larder(600)
        self.assertAlmostEqual(self.box(c)[0]['age'], 300, delta=3)
        self.assertAlmostEqual(self.box((3, Y, 0))[0]['age'], 100, delta=3)

    def test_stacks_that_come_together(self):
        s = {'item': 'apple', 'count': 1, 'age': 100}
        mix(s, 3, 0)
        self.assertEqual(s, {'item': 'apple', 'count': 4, 'age': 25})
        # old food on the ground stays as old as it is, and still makes one stack
        for age in (100, 300):
            self.r.drops.put('apple', 2, (1.5, Y, 1.5), vel=(0, 0, 0), keep={'age': age})
        self.tick(4)
        self.assertEqual([(d['count'], d['keep']) for d in self.r.drops.all.values()], [(4, {'age': 200})])

    def test_what_is_cooked_does_not_make_what_is_done_fresh(self):
        slots = [None, None, None, {'item': 'smoked_meat', 'count': 1, 'age': 500}, None, None]
        self.r.kitchen.put(slots, 'smoked_meat', 1, range(3, 6))
        self.assertEqual(slots[3], {'item': 'smoked_meat', 'count': 2, 'age': 250})

    def test_ice_left_is_saved(self):
        c = (1, Y, 0)
        self.put(c, 'ice_box', [*[None] * 12, {'item': 'snow_block', 'count': 1}])
        self.r.larder.changed(c)
        self.larder(100)
        left = self.r.larder.melt[f'1,{Y},0']
        self.assertAlmostEqual(left, 200, delta=6)
        self.r.save()
        self.r.close()
        self.new()
        self.assertEqual(self.r.larder.melt, {f'1,{Y},0': left})


if __name__ == '__main__':
    unittest.main()
