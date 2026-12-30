"""Maps on the wall: the country from above, sent to whoever comes near one."""

import base64
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

ROOT = Path(__file__).resolve().parent.parent


class MapsTest(unittest.TestCase):
    def setUp(self):
        self.r = Room(Path(tempfile.mkdtemp()), ROOT / 'mods', log=lambda *a: None)
        self.out = []

    def open(self, **settings):
        self.r.open(
            'w', create={'seed': 7, 'settings': {'worldType': 'flat', 'animals': False, **settings}, 'mods': []}
        )
        self.p = self.r.join('Ada', self.out.append)
        w = self.r.world
        w.chunk(0, 0)
        self.B = self.r.registry.B
        w.set_block(2, 60, 2, self.B['wall_map'], 0)

    def ask(self, at=(2, 60, 2), ticks=400):
        self.out.clear()
        self.r.handle(self.p, {'t': 'map?', 'at': list(at)})
        for _ in range(ticks):
            self.r.tick()
            got = [m for m in self.out if m['t'] == 'map']
            if got:
                m = got[0]
                m['ids'] = memoryview(base64.b64decode(m['ids'])).cast('H')
                m['high'] = base64.b64decode(m['high'])
                return m

    def at(self, m, x, z):
        i = (z - m['z']) * m['w'] + x - m['x']
        return self.r.registry.blocks[m['ids'][i]].name, m['high'][i]

    def test_what_the_world_says_is_on_it(self):
        self.open(map={'area': [-20, -10, 40, 30], 'places': [['Hut', 3, 4]]})
        w = self.r.world
        w.set_block(5, 70, 6, self.B['cobblestone'], 0)
        w.set_block(5, 71, 6, self.B['torch'], 0)
        m = self.ask()
        self.assertEqual((m['x'], m['z'], m['w'], m['h'], m['places']), (-20, -10, 60, 40, [['Hut', 3, 4]]))
        self.assertEqual(len(m['ids']), 60 * 40)
        # little things don't count; and it reaches where nobody has been
        self.assertEqual(self.at(m, 5, 6), ('cobblestone', 70))
        self.assertEqual(self.at(m, 39, 29)[0], 'grass')
        w.set_block(5, 72, 6, self.B['sand'], 0)
        self.assertEqual(self.at(self.ask(), 5, 6), ('sand', 72), 'as it is now')

    def test_a_world_that_says_nothing(self):
        self.open()
        m = self.ask()
        self.assertEqual((m['x'], m['z'], m['w'], m['h'], m['places']), (-64, -42, 132, 88, []))

    def test_only_from_a_map(self):
        self.open()
        self.assertIsNone(self.ask(at=(3, 60, 2), ticks=5))


if __name__ == '__main__':
    unittest.main()
