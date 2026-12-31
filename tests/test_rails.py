"""Rails, carts and what they do together with circuits and hoppers; and pistons."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41


class RailsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', create={'seed': 3, 'settings': {'worldType': 'flat', 'weather': False}})
        self.a, self.b = [], []
        self.ada, self.bob = self.r.join('Ada', self.a.append), self.r.join('Bob', self.b.append)
        for p in (self.ada, self.bob):
            self.r.handle(p, {'t': 'move', 'p': [1.5, Y, 2.5], 'yaw': -1.5708})  # looking east
        for cx in range(-2, 4):
            for cz in range(-2, 4):
                self.r.world.chunk(cx, cz)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def at(self, *p):
        return self.r.world.block_name(*p), self.r.world.get_meta(*p) & 3

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    def send(self, p, type, data=None, mod='rails'):
        self.r.handle(p, {'t': 'mod', 'mod': mod, 'type': type, 'data': data})

    @property
    def carts(self):
        return self.r.mods.data['rails'].get('carts', {})

    def track(self, *cells):
        for x, z in cells:
            self.put(x, Y, z, 'rails:rail')

    def cart(self, x, z, kind='cart'):
        self.send(self.ada, 'put', {'at': [x, Y, z], 'kind': kind})
        return max(self.carts, key=int)

    # ----- the track -----
    def test_rails_bend_by_themselves(self):
        self.track((0, 0), (1, 0), (2, 0), (2, 1), (2, 2))
        self.assertEqual(self.at(1, Y, 0), ('rails:rail', 1))
        self.assertEqual(self.at(2, Y, 0), ('rails:rail_curve', 2), 'from the south round to the west')
        self.assertEqual(self.at(2, Y, 1), ('rails:rail', 0))

    def test_a_cart_goes_round_a_loop_and_over_a_step(self):
        ring = [(x, 0) for x in range(5)] + [(4, z) for z in range(1, 4)] + [(x, 3) for x in range(3, -1, -1)] + [(0, 2), (0, 1)]
        self.track(*ring)
        i = self.cart(2, 0)
        self.send(self.ada, 'use', {'id': i, 'shove': True})
        seen = set()
        for _ in range(140):
            self.tick()
            seen.add(tuple(self.carts[i]['at']))
        self.assertEqual({(x, z) for x, _, z in seen}, set(ring))
        self.put(6, Y - 1, 8, 'stone')
        self.track((4, 8), (5, 8))
        self.put(6, Y, 8, 'stone')
        for x in (6, 7, 8):
            self.put(x, Y, 8, 'stone')
            self.put(x, Y + 1, 8, 'rails:rail')
        self.r.handle(self.ada, {'t': 'move', 'p': [3, Y, 8.5], 'yaw': -1.5708})
        i = self.cart(4, 8)
        self.carts[i]['v'] = 5
        self.tick(60)
        self.assertEqual(self.carts[i]['at'][1], Y + 1)

    def test_breaking_the_rail_leaves_the_cart_as_an_item(self):
        self.track((0, 0), (1, 0))
        self.cart(0, 0)
        self.put(0, Y, 0, 'air')
        self.assertEqual(([d['item'] for d in self.r.drops.all.values()], self.carts), (['rails:cart'], {}))

    # ----- switches and stations -----
    def fork(self):
        self.track((0, 0), (1, 0))
        self.put(2, Y, 0, 'rails:points', 1)
        self.track((3, 0), (4, 0), (2, 1), (2, 2), (2, 3))
        return self.cart(0, 0)

    def test_a_switch_sends_it_one_way_or_the_other(self):
        i = self.fork()
        self.carts[i]['v'] = 4
        self.tick(30)
        self.assertEqual(self.carts[i]['at'][0], 4)
        del self.carts[i]
        self.r.handle(self.ada, {'t': 'use', 'at': [2, Y, 0]})
        self.assertEqual(self.at(2, Y, 0), ('rails:points_on', 1))
        i = self.cart(0, 0)
        self.carts[i]['v'] = 4
        self.tick(30)
        self.assertEqual(self.carts[i]['at'], [2, Y, 3])

    def test_a_station_stops_it_until_it_is_sent_on(self):
        self.track((0, 0), (1, 0), (2, 0))
        self.put(3, Y, 0, 'rails:station', 1)
        self.track((4, 0), (5, 0), (6, 0))
        i = self.cart(0, 0)
        self.carts[i]['v'] = 5
        self.tick(60)
        self.assertEqual((self.carts[i]['at'][0], self.carts[i]['v'], self.carts[i]['f']), (3, 0, 0.5))
        self.put(3, Y, -1, 'rails:eye', 2)
        self.tick(8)
        self.assertEqual(self.at(3, Y, -1)[0], 'rails:eye_on')
        self.r.handle(self.ada, {'t': 'use', 'at': [3, Y, 0]})
        self.tick(30)
        self.assertGreater(self.carts[i]['at'][0], 4)
        self.assertEqual(self.at(3, Y, -1)[0], 'rails:eye')

    def test_carts_do_not_pass_through_each_other(self):
        self.track(*((x, 0) for x in range(10)))
        a, b = self.cart(0, 0), self.cart(5, 0)
        self.carts[a]['v'] = 5
        self.tick(20)
        self.tick(100)
        self.assertGreater(self.carts[b]['at'][0], 5, 'it gets a push')
        self.assertLess(self.carts[a]['at'][0], self.carts[b]['at'][0])

    # ----- riding -----
    def test_two_pump_faster_than_one(self):
        self.track(*((x, 0) for x in range(40)))
        i = self.cart(0, 0, 'handcar')
        for p in (self.ada, self.bob):
            self.send(p, 'use', {'id': i})
        best = 0
        for k in range(12):
            self.send((self.ada, self.bob)[k % 2], 'pump')
            self.tick(8)
            best = max(best, self.carts[i]['v'])
        self.assertGreater(best, 6)
        self.assertGreater(self.carts[i]['at'][0], 10)
        self.send(self.bob, 'out')
        self.carts[i].update(at=[0, Y, 0], v=0.0)
        for k in range(20):
            self.send(self.ada, 'pump')
            self.tick(16)
        self.assertLess(self.carts[i]['v'], 3.3)

    # ----- hoppers -----
    def test_hoppers_fill_and_empty_a_cart(self):
        self.put(0, Y, 0, 'machines:hopper')
        self.put(0, Y - 1, 0, 'oak_chest')
        self.put(0, Y + 1, 0, 'rails:rail')
        self.put(1, Y, 0, 'stone')
        self.put(1, Y + 1, 0, 'rails:rail')
        self.put(1, Y + 2, 0, 'machines:hopper')
        self.r.world.boxes[f'1,{Y + 2},0'] = [{'item': 'coal', 'count': 5}] + [None] * 4
        self.send(self.ada, 'put', {'at': [1, Y + 1, 0], 'kind': 'cart'})
        i = max(self.carts, key=int)
        self.tick(120)
        self.assertEqual(self.carts[i]['load'], [{'item': 'coal', 'count': 5}])
        self.carts[i].update(at=[0, Y + 1, 0], f=0.5)
        self.tick(200)
        self.assertEqual(self.carts[i]['load'], [])
        self.assertEqual([s for s in self.r.world.boxes[f'0,{Y - 1},0'] if s], [{'item': 'coal', 'count': 5}])


class PistonTest(RailsTest):
    test_rails_bend_by_themselves = test_a_cart_goes_round_a_loop_and_over_a_step = None
    test_breaking_the_rail_leaves_the_cart_as_an_item = test_a_switch_sends_it_one_way_or_the_other = None
    test_a_station_stops_it_until_it_is_sent_on = test_carts_do_not_pass_through_each_other = None
    test_two_pump_faster_than_one = test_hoppers_fill_and_empty_a_cart = None

    def use(self, *p):
        self.r.handle(self.ada, {'t': 'use', 'at': list(p)})

    def test_it_pushes_and_draws_back(self):
        self.put(0, Y, 0, 'machines:piston', 1)
        for x in (1, 2, 3):
            self.put(x, Y, 0, 'stone' if x < 3 else 'planks')
        self.use(0, Y, 0)
        self.assertEqual([self.at(x, Y, 0)[0] for x in range(5)], ['machines:piston_out', 'machines:piston_head', 'stone', 'stone', 'planks'])
        self.use(0, Y, 0)
        self.assertEqual([self.at(x, Y, 0)[0] for x in range(5)], ['machines:piston', 'stone', 'air', 'stone', 'planks'])

    def test_what_it_cannot_push(self):
        self.put(0, Y, 0, 'machines:piston', 1)
        self.put(1, Y, 0, 'oak_chest')
        self.use(0, Y, 0)
        self.assertEqual(self.at(0, Y, 0)[0], 'machines:piston')
        self.put(1, Y, 0, 'air')
        for x in range(1, 10):
            self.put(x, Y, 0, 'stone')
        self.use(0, Y, 0)
        self.assertEqual(self.at(0, Y, 0)[0], 'machines:piston', 'nine are too many')

    def test_up_with_somebody_on_it_and_by_wire(self):
        self.put(1, Y, 2, 'machines:piston_up')
        self.put(1, Y + 1, 2, 'stone')
        self.r.handle(self.ada, {'t': 'move', 'p': [1.5, Y + 2, 2.5]})
        self.use(1, Y, 2)
        self.assertEqual(self.at(1, Y + 2, 2)[0], 'stone')
        self.assertTrue(any(isinstance(m, dict) and m.get('type') == 'shoved' and m['data'] == [0, 1, 0] for m in self.a))
        self.put(0, Y, 2, 'circuits:wire')
        self.tick(8)
        self.assertEqual(self.at(1, Y, 2)[0], 'machines:piston_up', 'a wire that says 0 draws it back')
        self.assertEqual(self.at(1, Y + 1, 2)[0], 'stone')

    def test_breaking_either_half_takes_both(self):
        self.put(0, Y, 0, 'machines:piston', 1)
        self.use(0, Y, 0)
        self.r.handle(self.ada, {'t': 'set', 'list': [[1, Y, 0, 'air', 0]]})
        self.assertEqual(self.at(0, Y, 0)[0], 'air')


if __name__ == '__main__':
    unittest.main()
