"""Work for two: the long saw, heavy things, and getting somebody back on their feet."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41


class TogetherTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.r.open('w', create={'seed': 3, 'settings': {'worldType': 'flat', 'weather': False}})
        self.a, self.b = [], []
        self.ada, self.bob = self.r.join('Ada', self.a.append), self.r.join('Bob', self.b.append)
        self.at(self.ada, 3.5, 1.5)
        self.at(self.bob, 3.5, 5.5)
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def at(self, p, x, z, **o):
        self.r.handle(p, {'t': 'move', 'p': [x, Y, z], **o})

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def name(self, *p):
        return self.r.world.block_name(*p)

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    def send(self, p, type, data):
        self.r.handle(p, {'t': 'mod', 'mod': 'together', 'type': type, 'data': data})

    def use(self, p, *at):
        self.r.handle(p, {'t': 'use', 'at': list(at)})

    def toasts(self, out):
        return [m['message'] for m in out if isinstance(m, dict) and m.get('t') == 'toast']

    def lying(self):
        return sorted((d['item'], d['count']) for d in self.r.drops.all.values())

    # ----- the saw -----
    def saw(self):
        self.put(3, Y, 3, 'together:saw')
        self.send(self.ada, 'log', {'at': [3, Y, 3], 'log': 'birch_log'})
        self.assertEqual(self.name(3, Y, 3), 'together:saw_a')

    def test_two_in_turn_saw_a_log(self):
        self.saw()
        for i in range(10):
            self.use((self.ada, self.bob)[i % 2], 3, Y, 3)
            self.tick(15)
        self.use(self.ada, 3, Y, 3)
        self.assertEqual((self.name(3, Y, 3), self.lying()), ('together:saw', [('birch_planks', 10)]))

    def test_it_jams_when_both_pull_at_once(self):
        self.saw()
        self.use(self.ada, 3, Y, 3)
        self.use(self.bob, 3, Y, 3)
        self.assertIn('It jams. One pulls, then the other', self.toasts(self.b))

    def test_alone_it_takes_much_longer(self):
        self.saw()
        n = 0
        while self.name(3, Y, 3) != 'together:saw':
            self.use(self.ada, 3, Y, 3)
            self.tick(21)
            n += 1
        self.assertGreater(n, 20)
        self.assertEqual(self.lying(), [('birch_planks', 10)])

    def test_breaking_it_gives_the_log_back(self):
        self.saw()
        self.put(3, Y, 3, 'air')
        self.assertEqual(self.lying(), [('birch_log', 1)])

    # ----- heavy things -----
    def crate(self):
        self.put(3, Y, 3, 'together:heavy_crate', 1)
        self.r.world.boxes[f'3,{Y},3'] = [{'item': 'coal', 'count': 9}] + [None] * 35

    def test_two_carry_a_crate_with_everything_in_it(self):
        self.crate()
        self.send(self.ada, 'grab', {'at': [3, Y, 3]})
        self.assertTrue(any('needs a hand' in t for t in self.toasts(self.b)))
        self.send(self.bob, 'grab', {'at': [3, Y, 3]})
        self.assertEqual(self.name(3, Y, 3), 'air')
        for x in range(4, 12):
            self.at(self.ada, x + 0.5, 1.5)
            self.at(self.bob, x + 0.5, 5)
            self.tick(4)
        self.send(self.bob, 'grab', {'at': None})
        self.assertEqual(self.name(11, Y, 3), 'together:heavy_crate')
        self.assertEqual(self.r.world.boxes[f'11,{Y},3'][0], {'item': 'coal', 'count': 9})

    def test_they_let_go_when_they_walk_apart_and_it_is_never_lost(self):
        self.crate()
        for p in (self.ada, self.bob):
            self.send(p, 'grab', {'at': [3, Y, 3]})
        self.at(self.bob, 3.5, 9.5)
        self.tick(4)
        self.assertEqual(self.name(3, Y, 5), 'together:heavy_crate')
        for p, z in ((self.ada, 4), (self.bob, 7)):
            self.at(p, 3.5, z)
            self.send(p, 'grab', {'at': [3, Y, 5]})
        self.assertEqual(self.name(3, Y, 5), 'air')
        self.r.save()
        self.r.open('w')
        self.r.world.chunk(0, 0)
        there = [(z, self.name(3, Y, z)) for z in range(10) if self.name(3, Y, z) == 'together:heavy_crate']
        self.assertEqual(len(there), 1, 'closed while it was carried: it stands there again')
        self.assertEqual(self.r.world.boxes[f'3,{Y},{there[0][0]}'][0], {'item': 'coal', 'count': 9})

    def test_one_can_only_shove(self):
        self.put(3, Y, 3, 'together:boulder')
        self.send(self.ada, 'grab', {'at': [3, Y, 3]})
        self.tick(30)
        self.send(self.ada, 'grab', {'at': [3, Y, 3]})
        self.assertEqual((self.name(3, Y, 3), self.name(3, Y, 4)), ('air', 'together:boulder'))

    # ----- getting up again -----
    def test_a_bandage_gets_somebody_up(self):
        self.at(self.bob, 3.5, 3.5, down=True)
        self.assertTrue(any(isinstance(m, dict) and 'needs a bandage' in str(m.get('text')) for m in self.a))
        self.tick(2)
        self.assertEqual([m for m in self.a if isinstance(m, dict) and m.get('t') == 'poses'][-1]['list'][-1][8], 1)
        self.r.handle(self.ada, {'t': 'help', 'id': self.bob.id})
        self.assertIn({'t': 'helped', 'by': 'Ada'}, self.b)
        self.r.handle(self.ada, {'t': 'help', 'id': self.bob.id})
        self.assertIn({'t': 'give', 'item': 'bandage', 'count': 1}, self.a, 'too late: it comes back')


if __name__ == '__main__':
    unittest.main()
