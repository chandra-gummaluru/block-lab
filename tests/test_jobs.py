"""The forge, the winch, key switches with a gate, and the big fish (builtin/together/jobs.py)."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41


class JobsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', create={'seed': 3, 'settings': {'worldType': 'flat', 'weather': False}})
        self.a, self.b = [], []
        self.ada, self.bob = self.r.join('Ada', self.a.append), self.r.join('Bob', self.b.append)
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)
        self.move(self.ada, 1.5, 2.5)
        self.move(self.bob, 3.5, 2.5)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def move(self, p, x, z, y=Y):
        self.r.handle(p, {'t': 'move', 'p': [x, y, z], 'yaw': 0})

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def at(self, *p):
        return self.r.world.block_name(*p)

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    def send(self, p, type, data=None):
        self.r.handle(p, {'t': 'mod', 'mod': 'together', 'type': type, 'data': data})

    def use(self, p, *at):
        self.r.handle(p, {'t': 'use', 'at': list(at)})

    def data(self, k):
        return self.r.mods.data['together'][k]

    @property
    def ground(self):
        return [(d['item'], d['count']) for d in self.r.drops.all.values()]

    # ----- the forge -----
    def forge(self, item, count=1, **kw):
        self.put(2, Y, 1, 'together:forge')
        self.put(3, Y, 1, 'together:bellows')
        self.send(self.ada, 'forge', {'at': [2, Y, 1], 'item': item, 'count': count, 'coal': True, **kw})

    def work(self, most=400):
        """Bob blows, Ada strikes when it's hot. Returns how many ticks it took."""
        f = lambda: self.data('forges')[f'2,{Y},1']
        for n in range(0, most, 10):
            if not f()['piece']:
                return n
            if f()['heat'] < 85:
                self.use(self.bob, 3, Y, 1)
            if f()['heat'] > 58:
                self.send(self.ada, 'strike', {'at': [2, Y, 1]})
            self.tick(10)
        self.fail('never done')

    def test_two_make_steel_with_one_coal(self):
        self.forge('iron_ingot', 4)
        self.assertLess(self.work(), 300)
        self.assertEqual(self.ground, [('steel_ingot', 4)])

    def test_cold_iron_does_not_give_and_too_hot_spoils(self):
        self.forge('iron_ingot')
        for _ in range(5):
            self.send(self.ada, 'strike', {'at': [2, Y, 1]})
            self.tick(10)
        f = self.data('forges')[f'2,{Y},1']
        self.assertEqual(f['blows'], 0)
        f.update(heat=110, blows=3)
        self.send(self.ada, 'strike', {'at': [2, Y, 1]})
        self.assertEqual(f['blows'], 2)

    def test_a_worn_tool_comes_out_as_new(self):
        self.forge('iron_pickaxe', dur=3)
        self.work()
        self.assertEqual(self.ground, [('iron_pickaxe', 1)])
        self.assertNotIn('dur', next(iter(self.r.drops.all.values())).get('keep') or {})

    def test_breaking_the_forge_gives_the_piece_back(self):
        self.forge('iron_ingot', 3)
        self.put(2, Y, 1, 'air')
        self.assertEqual(self.ground, [('iron_ingot', 3)])

    # ----- the winch -----
    def shaft(self):
        for y in range(Y - 12, Y):
            self.put(2, y, 0, 'air')
        self.put(2, Y, 1, 'together:winch', 0)  # its rope over (2, 0)
        self.move(self.ada, 2.5, -0.8)

    def test_one_turns_the_other_goes_down_and_up(self):
        self.shaft()
        self.send(self.ada, 'winch', {'at': [2, Y, 1], 'op': 'hang'})
        for _ in range(12):
            self.send(self.bob, 'winch', {'at': [2, Y, 1], 'op': 'turn', 'way': -1})
            self.tick(8)
        self.assertEqual(self.data('winches')[f'2,{Y},1']['len'], 12)
        for _ in range(12):
            self.send(self.bob, 'winch', {'at': [2, Y, 1], 'op': 'turn', 'way': 1})
            self.tick(8)
        self.assertEqual(self.data('winches')[f'2,{Y},1']['len'], 0)

    def test_alone_it_is_a_slow_climb(self):
        self.shaft()
        self.send(self.ada, 'winch', {'at': [2, Y, 1], 'op': 'hang'})
        self.data('winches')[f'2,{Y},1']['len'] = 6
        for _ in range(10):
            self.send(self.ada, 'winch', {'at': [2, Y, 1], 'op': 'climb', 'way': 1})
            self.tick(4)
        self.assertAlmostEqual(self.data('winches')[f'2,{Y},1']['len'], 4.8, delta=0.3)

    # ----- keys and the gate -----
    def test_a_key_is_a_one_only_while_it_is_held_and_nobody_holds_two(self):
        self.put(0, Y, 1, 'together:key_switch')
        self.put(4, Y, 1, 'together:key_switch')
        self.use(self.ada, 0, Y, 1)
        self.use(self.bob, 4, Y, 1)
        self.assertEqual([self.at(x, Y, 1) for x in (0, 4)], ['together:key_switch_on'] * 2)
        self.use(self.ada, 4, Y, 1)
        self.assertEqual(self.at(0, Y, 1), 'together:key_switch')
        self.tick(14)
        self.assertEqual(self.at(4, Y, 1), 'together:key_switch')

    def test_a_wire_opens_the_gate_and_all_of_it(self):
        self.put(0, Y, 1, 'together:key_switch', 1)  # looks east: its back is west, its sides north and south
        self.put(0, Y, 0, 'circuits:wire')
        self.put(1, Y, 0, 'circuits:wire')
        for y in (Y, Y + 1):
            self.put(2, y, 0, 'together:strong_gate', 1)
        self.tick(8)
        self.assertEqual(self.at(2, Y + 1, 0), 'together:strong_gate')
        self.use(self.ada, 0, Y, 1)
        self.tick(8)
        self.assertEqual([self.at(2, y, 0) for y in (Y, Y + 1)], ['together:strong_gate_open'] * 2)
        self.tick(20)
        self.assertEqual(self.at(2, Y, 0), 'together:strong_gate')

    # ----- the big fish -----
    def test_somebody_with_a_net_lands_it(self):
        self.send(self.ada, 'fish', {'op': 'bite', 'at': [1, Y, 9]})
        self.send(self.bob, 'net')
        self.assertEqual(self.ground, [('together:big_fish', 1)])

    def test_alone_it_is_a_long_fight(self):
        self.send(self.ada, 'fish', {'op': 'bite', 'at': [1, Y, 9]})
        fights = lambda: [m for m in self.a if isinstance(m, dict) and m.get('t') == 'toast']
        pulls, n = False, 0
        while not self.ground and n < 1500:
            pulls = {'It pulls! Wait': True, 'Now reel': False}.get(next((m['message'] for m in reversed(fights()) if m['message'] in ('It pulls! Wait', 'Now reel')), ''), False)
            if not pulls:
                self.send(self.ada, 'fish', {'op': 'reel'})
            self.tick(12)
            n += 12
        self.assertEqual(self.ground, [('together:big_fish', 1)])
        self.assertGreater(n, 140)
        self.send(self.ada, 'fish', {'op': 'bite', 'at': [1, Y, 9]})
        for _ in range(100):
            self.send(self.ada, 'fish', {'op': 'reel'})
            self.tick(20)
            if any(isinstance(m, dict) and m.get('message') == 'The line snapped' for m in self.a):
                break
        self.assertEqual(len(self.ground), 1, 'pulling all the time snaps the line')


if __name__ == '__main__':
    unittest.main()
