"""Blocks that whoever builds a world has locked (locks.py)."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.server import ROOT

Y = 41
RULES = {'build': True, 'chat': True, 'commands': ['who']}


class LocksTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.log = []
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: self.log.append(a))
        self.r.open('w', create={'seed': 3, 'mode': 'creative', 'settings': {'worldType': 'flat', 'weather': False}})
        self.a, self.s = [], []
        self.ada = self.r.join('Ada', self.a.append)
        self.stu = self.r.join('Stu', self.s.append, rules=RULES)
        for cx in range(-1, 2):
            for cz in range(-1, 2):
                self.r.world.chunk(cx, cz)
        for p in (self.ada, self.stu):
            self.r.handle(p, {'t': 'move', 'p': [1.5, Y, 2.5], 'yaw': 0})

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def put(self, x, y, z, n, m=0):
        self.r.world.set_block(x, y, z, self.r.registry.B[n], m)

    def at(self, *p):
        return self.r.world.block_name(*p)

    def set(self, p, *cell):
        self.r.handle(p, {'t': 'set', 'list': [[*cell]]})

    def lock(self, p, at, to=None):
        self.r.handle(p, {'t': 'lock', 'at': list(at), **({'to': list(to)} if to else {})})

    def test_a_locked_block_stays_for_everybody_until_it_is_unlocked(self):
        self.put(1, Y, 0, 'stone_bricks')
        self.lock(self.ada, (1, Y, 0))
        for p, heard in ((self.stu, self.s), (self.ada, self.a)):
            heard.clear()
            self.set(p, 1, Y, 0, 'air', 0)
            self.assertEqual(self.at(1, Y, 0), 'stone_bricks')
            self.assertIn({'t': 'blocks', 'list': [[1, Y, 0, 'stone_bricks', 0]]}, heard, 'it comes back on their screen')
        self.lock(self.ada, (1, Y, 0))
        self.set(self.stu, 1, Y, 0, 'air', 0)
        self.assertEqual(self.at(1, Y, 0), 'air')

    def test_who_can_lock(self):
        self.put(1, Y, 0, 'stone')
        self.lock(self.stu, (1, Y, 0))
        self.r.handle(self.stu, {'t': 'chat', 'text': '/lock parts'})
        self.r.mode = 'survival'
        self.lock(self.ada, (1, Y, 0))
        self.assertEqual(self.r.world.locks, {})

    def test_corner_to_corner(self):
        for x in range(3):
            self.put(x, Y, 0, 'planks')
        self.lock(self.ada, (0, Y, 0), (2, Y + 3, 0))
        self.assertEqual(len(self.r.world.locks), 3, 'not the air')
        self.lock(self.ada, (1, Y, 0))
        self.lock(self.ada, (0, Y, 0), (2, Y, 0))
        self.assertEqual(len(self.r.world.locks), 3, 'some were not locked, so now all are')
        self.lock(self.ada, (0, Y, 0), (2, Y, 0))
        self.assertEqual(len(self.r.world.locks), 0)

    def test_a_cable_and_its_plate_stay_in(self):
        self.put(1, Y, 0, 'stone')
        for op, side in (('open', 0), ('plate', 0)):
            self.r.handle(self.ada, {'t': 'fit', 'at': [1, Y, 0], 'side': side, 'op': op})
        was = json.dumps(self.r.world.conduits[1, Y, 0])
        self.r.handle(self.ada, {'t': 'chat', 'text': '/lock parts'})
        for op in ('out', 'open', 'plate', 'name'):
            self.r.handle(self.stu, {'t': 'fit', 'at': [1, Y, 0], 'side': 0, 'op': op, 'name': 'x'})
        self.assertEqual(json.dumps(self.r.world.conduits[1, Y, 0]), was)

    def test_it_still_works(self):
        self.put(1, Y, 0, 'circuits:switch')
        self.lock(self.ada, (1, Y, 0))
        self.r.handle(self.stu, {'t': 'use', 'at': [1, Y, 0]})
        self.assertEqual(self.at(1, Y, 0), 'circuits:switch_on')
        self.set(self.stu, 1, Y, 0, 'air', 0)
        self.assertEqual(self.at(1, Y, 0), 'circuits:switch_on')

    def test_nothing_else_moves_it(self):
        self.put(0, Y, 0, 'machines:piston', 1)
        self.put(1, Y, 0, 'stone')
        self.put(4, Y, 0, 'together:boulder')
        self.put(6, Y + 1, 0, 'stone')
        self.put(6, Y + 2, 0, 'sand')
        for c in ((1, Y, 0), (4, Y, 0), (6, Y + 2, 0)):
            self.lock(self.ada, c)
        self.r.handle(self.stu, {'t': 'use', 'at': [0, Y, 0]})
        for p in (self.ada, self.stu):
            self.r.handle(p, {'t': 'mod', 'mod': 'together', 'type': 'grab', 'data': {'at': [4, Y, 0]}})
        self.set(self.stu, 6, Y + 1, 0, 'air', 0)
        for _ in range(20):
            self.r.tick()
        self.assertEqual([self.at(x, Y, 0) for x in range(5)], ['machines:piston', 'stone', 'air', 'air', 'together:boulder'])
        self.assertEqual((self.at(6, Y + 2, 0), self.at(6, Y + 1, 0), self.at(6, Y, 0)), ('sand', 'air', 'air'))

    def test_placing_locked_blocks(self):
        self.lock_mode(self.stu, True)
        self.assertFalse(self.stu.locking, 'not for students')
        self.set(self.ada, 0, Y, 0, 'stone', 0)
        self.lock_mode(self.ada, True)
        self.set(self.ada, 1, Y, 0, 'stone', 0)
        self.set(self.ada, 2, Y, 0, 'stone', 0)
        self.set(self.ada, 2, Y, 0, 'air', 0)  # a mistake: in this mode it comes out again
        self.r.handle(self.ada, {'t': 'fit', 'at': [0, Y, 0], 'side': 0, 'op': 'plate'})
        self.lock_mode(self.ada, False)
        self.set(self.ada, 3, Y, 0, 'stone', 0)
        self.assertEqual(set(self.r.world.locks), {(1, Y, 0), (0, Y, 0)})
        for x in range(4):
            for p in (self.stu, self.ada):
                self.set(p, x, Y, 0, 'air', 0)
        self.assertEqual([self.at(x, Y, 0) for x in range(4)], ['stone', 'stone', 'air', 'air'])
        # using something in this mode locks nothing, and out of creative mode it's off
        self.put(5, Y, 0, 'circuits:switch')
        self.lock_mode(self.ada, True)
        self.r.handle(self.ada, {'t': 'use', 'at': [5, Y, 0]})
        self.assertNotIn((5, Y, 0), self.r.world.locks)
        self.r.mode = 'survival'
        for _ in range(20):
            self.r.tick()
        self.assertFalse(self.ada.locking)

    def lock_mode(self, p, on):
        self.r.handle(p, {'t': 'lock', 'mode': on})

    def test_saved_with_the_world(self):
        self.put(1, Y, 0, 'stone')
        self.lock(self.ada, (1, Y, 0))
        self.r.save()
        r = Room(self.dir, ROOT / 'mods', log=lambda *a: None)
        r.open('w')
        self.assertEqual(r.world.locks, {(1, Y, 0): 'stone'})

    def test_in_a_group_staff_can_change_it_and_lock_nothing(self):
        self.put(1, Y, 0, 'stone')
        self.r.locks.replace({f'1,{Y},0': 'stone', f'2,{Y},0': 'stone'})
        self.r.group = 'g01'
        self.lock(self.ada, (1, Y, 0))
        self.assertEqual(len(self.r.world.locks), 2)
        self.set(self.ada, 1, Y, 0, 'air', 0)
        self.assertEqual(self.at(1, Y, 0), 'air')
        # what a group has somewhere else than the template is its own
        self.set(self.stu, 1, Y, 0, 'planks', 0)
        self.set(self.stu, 1, Y, 0, 'air', 0)
        self.assertEqual(self.at(1, Y, 0), 'air')
        # and the block that belongs there is locked again once it's back
        self.set(self.ada, 1, Y, 0, 'stone', 0)
        self.set(self.stu, 1, Y, 0, 'air', 0)
        self.assertEqual(self.at(1, Y, 0), 'stone')


class HutTest(unittest.TestCase):
    def test_everything_the_labs_count_on_is_locked(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        shutil.copy(ROOT / 'sites' / 'wired-to-survive-hut.json', d / 'w.json')
        r = Room(d, ROOT / 'mods', log=lambda *a: None)
        r.open('w')
        w = r.world
        parts = r.locks.parts()
        self.assertEqual(set(w.locks), parts)
        self.assertTrue(all(w.locked(c) for c in parts))
        self.assertTrue(set(w.conduits) <= parts)
        for _ in range(200):
            r.tick()
        for c in parts:
            self.assertFalse(w.set_block(*c, 0), w.block_name(*c))


if __name__ == '__main__':
    unittest.main()
