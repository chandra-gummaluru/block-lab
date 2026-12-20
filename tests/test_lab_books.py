"""The outpost's lab books: students read only the open lab's book, staff read them all; and the Lab 3 to 7 devices."""
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.course import clean_rules, CourseError

MODS = Path(__file__).resolve().parent.parent / 'mods'


class Inbox:
    def __init__(self): self.got = []
    def __call__(self, m): self.got.append(m)
    def mod(self, type): return [m['data'] for m in self.got if isinstance(m, dict) and m.get('t') == 'mod' and m.get('type') == type]


class LabBooksTest(unittest.TestCase):
    def setUp(self): self.dir = Path(tempfile.mkdtemp())
    def tearDown(self): shutil.rmtree(self.dir)

    def room(self, rules):
        r = Room(self.dir, MODS, log=lambda *a: None)
        r.world_rules = rules
        r.open('w', create={'seed': 7, 'mode': 'creative', 'settings': {'worldType': 'flat'}, 'mods': ['circuits', 'outpost']})
        return r

    def test_rules_keep_the_lab(self):
        self.assertEqual(clean_rules({'lab': 3})['lab'], 3)
        self.assertEqual(clean_rules({})['lab'], 0)
        with self.assertRaises(CourseError): clean_rules({'lab': 'x'})

    def test_students_read_only_the_open_book(self):
        r = self.room({'lab': 3})
        a, b = Inbox(), Inbox()
        student = r.join('Ann', a, rules={'mode': 'survival', 'commands': []})
        staff = r.join('Chandra', b)
        r.handle(student, {'t': 'mod', 'mod': 'outpost', 'type': 'book?', 'data': {'lab': 5}})
        r.handle(staff, {'t': 'mod', 'mod': 'outpost', 'type': 'book?', 'data': {'lab': 5}})
        self.assertEqual((a.mod('book')[-1]['lab'], a.mod('book')[-1]['labs']), (3, [3]))
        self.assertEqual(b.mod('book')[-1]['lab'], 5)
        self.assertEqual(b.mod('book')[-1]['labs'], [1, 2, 3, 4, 5, 6, 7])
        r.world_rules = {'lab': 0}
        r.handle(student, {'t': 'mod', 'mod': 'outpost', 'type': 'book?', 'data': {}})
        self.assertEqual(a.mod('book')[-1]['labs'], [])

    def test_a_display_shows_its_wire(self):
        r = self.room(None)
        p = r.join('Ada', Inbox())
        for cx in range(-1, 2): r.world.chunk(cx, 0)
        r.handle(p, {'t': 'set', 'list': [[0, 41, 0, 'circuits:const', 2], [0, 41, 1, 'circuits:wire', 0], [0, 41, 2, 'outpost:display', 0]]})
        for _ in range(3): r.tick()
        r.mods.mods['circuits'].circuits.set_params((0, 41, 0), v=0x5B, w=7)
        for _ in range(3): r.tick()
        self.assertEqual(r.world.block_name(0, 41, 2), 'outpost:display_91')


if __name__ == '__main__':
    unittest.main()
