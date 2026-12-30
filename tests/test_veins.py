"""Ore: enough of it for all the labs within reach of the cave, the rare kinds scarcer, and it grows back."""

import tempfile, unittest
from pathlib import Path

from blocklab.room import Room

ROOT = Path(__file__).resolve().parent.parent


class VeinsTest(unittest.TestCase):
    def setUp(self):
        self.r = Room(Path(tempfile.mkdtemp()), ROOT / 'mods', log=lambda *a: None)
        self.r.open('v', create={'seed': 5, 'mode': 'survival', 'mods': [], 'settings': {'worldType': 'flat'}})
        self.w = self.r.world
        self.w.chunk(0, 0)
        self.B = self.r.registry.B
        for x in range(1, 12):
            for z in range(1, 12):
                for y in range(6, 14):
                    self.w.set_block(x, y, z, 0 if 8 <= y <= 10 and 4 <= x <= 8 else self.B['stone'])
        self.w.set_block(3, 9, 6, self.B['copper_ore'])
        self.w.set_block(3, 9, 7, self.B['gold_ore'])

    def count(self, n):
        return sum(self.w.block_name(x, y, z) == n for x in range(1, 12) for y in range(4, 16) for z in range(1, 12))

    def later(self, minutes):
        self.w.tick_count += minutes * 1200 - self.w.tick_count % 100
        self.r.veins.tick()

    def test_it_grows_back_in_the_rock(self):
        """Not in the hole, not while somebody's near, and the gold after the copper."""
        self.w.set_block(3, 9, 6, 0)
        self.w.set_block(3, 9, 7, 0)
        self.assertEqual(len(self.w.mined), 2)
        air = self.count('air')
        self.later(10)
        self.assertEqual((self.count('copper_ore'), self.count('gold_ore')), (0, 0))
        someone = type('P', (), {'pos': [5, 8, 5]})()
        self.r.players['x'] = someone
        self.later(30)
        self.assertEqual(self.count('copper_ore'), 0)
        self.r.players.clear()
        self.later(1)
        self.assertEqual((self.count('copper_ore'), self.count('gold_ore'), self.count('air')), (1, 0, air))
        self.later(80)
        self.assertEqual((self.count('gold_ore'), self.count('air'), self.w.mined), (1, air, []))

    def test_it_is_remembered_and_can_be_turned_off(self):
        self.w.set_block(3, 9, 6, 0)
        again = type(self.w).from_json(self.r.registry, self.w.to_json())
        self.assertEqual(again.mined, self.w.mined)
        self.w.settings['oreGrowth'] = False
        self.w.set_block(3, 9, 7, 0)
        self.assertEqual(len(self.w.mined), 1)
        self.later(100)
        self.assertEqual(self.count('copper_ore'), 0)

    def test_a_full_load_saves_coal(self):
        both = [r for r in self.r.registry.recipes if r.get('station') == 'furnace' and r['out'][0] == 'copper_ingot']
        self.assertEqual(sorted((r['in'][0][1], r['in'][1][1], r['out'][1]) for r in both), [(1, 1, 1), (8, 1, 8)])


if __name__ == '__main__':
    unittest.main()
