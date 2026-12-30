"""The Lab 3 to 7 devices. (The lab manual itself: test_books.py.)"""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'


class Inbox:
    def __init__(self):
        self.got = []

    def __call__(self, m):
        self.got.append(m)

    def mod(self, type):
        return [m['data'] for m in self.got if isinstance(m, dict) and m.get('t') == 'mod' and m.get('type') == type]


class LabBooksTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir)

    def room(self):
        r = Room(self.dir, MODS, log=lambda *a: None)
        r.open(
            'w',
            create={'seed': 7, 'mode': 'creative', 'settings': {'worldType': 'flat'}, 'mods': ['circuits', 'outpost']},
        )
        return r

    def test_a_display_shows_its_wire(self):
        r = self.room()
        p = r.join('Ada', Inbox())
        for cx in range(-1, 2):
            r.world.chunk(cx, 0)
        r.handle(
            p,
            {
                't': 'set',
                'list': [
                    [0, 41, 0, 'circuits:const', 2],
                    [0, 41, 1, 'circuits:wire', 0],
                    [0, 41, 2, 'outpost:display', 0],
                ],
            },
        )
        for _ in range(3):
            r.tick()
        r.mods.mods['circuits'].circuits.set_params((0, 41, 0), v=0x5B, w=7)
        for _ in range(3):
            r.tick()
        self.assertEqual(r.world.block_name(0, 41, 2), 'outpost:display_91')


if __name__ == '__main__':
    unittest.main()
