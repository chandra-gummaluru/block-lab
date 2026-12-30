"""Signs: what's written is kept with the world, everyone sees it, and it goes when the sign does."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.server import ROOT


class SignsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.out = []
        self.r = Room(self.tmp, ROOT / 'mods', log=lambda *a: None)
        self.r.open('w', create={'seed': 7, 'mode': 'survival', 'settings': {'worldType': 'flat'}, 'mods': []})
        self.p = self.r.join('Ada', self.out.append)
        self.r.world.chunk(0, 0)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, text, at=(1, 41, 1)):
        self.r.handle(self.p, {'t': 'sign', 'at': list(at), 'text': text})

    def put(self, name, at=(1, 41, 1), meta=0):
        self.r.handle(self.p, {'t': 'set', 'list': [[*at, name, meta]]})

    def test_writing(self):
        self.write('nothing here')
        self.assertEqual(self.r.world.signs, {})
        self.put('sign', meta=8)
        self.write('  House   tank \n\u25bc lvl1  ')
        self.assertEqual(self.r.world.signs, {'1,41,1': 'House tank\n\u25bc lvl1'})
        self.assertIn({'t': 'sign', 'at': [1, 41, 1], 'text': 'House tank\n\u25bc lvl1'}, self.out)
        later = []
        self.r.join('Bo', later.append)
        self.assertEqual(next(m for m in later if m['t'] == 'welcome')['signs'], self.r.world.signs)
        self.assertEqual(type(self.r.world).from_json(self.r.registry, self.r.to_json()).signs, self.r.world.signs)
        self.put('sign', meta=9)
        self.assertTrue(self.r.world.signs, 'turning it keeps the words')
        self.write('x' * 500)
        self.assertEqual(len(self.r.world.signs['1,41,1']), 120)
        self.put('air')
        self.assertEqual(self.r.world.signs, {})
        for bad in (None, [1], ['a', 2, 3], [1, 999, 1]):
            self.r.handle(self.p, {'t': 'sign', 'at': bad, 'text': 'x'})
        self.assertEqual(self.r.world.signs, {})

    def test_a_name_plate_takes_a_name(self):
        self.put('name_plate')
        self.write('Frost')
        self.assertEqual(self.r.world.signs, {'1,41,1': 'Frost'})

    def test_students_who_cannot_build_cannot_write(self):
        self.put('sign')
        self.p.rules = {'build': False}
        self.write('hi')
        self.assertEqual(self.r.world.signs, {})


if __name__ == '__main__':
    unittest.main()
