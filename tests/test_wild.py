"""Woods that live, caves that drip, and somewhere for the animals to go (forest.py, caves.py, homes.py)."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from blocklab.homes import HOME_OF
from blocklab.registry import Registry
from blocklab.room import Room
from blocklab.worldgen import Generator

ROOT = Path(__file__).resolve().parent.parent


class ForestTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: None)
        self.r.open('w', create={'seed': 77, 'settings': {'animals': False}})
        self.w = self.r.world
        self.p = self.r.join('Ada', lambda m: self.heard.append(m) if m.get('t') == 'sound' else None)
        self.heard = []

    def tearDown(self):
        shutil.rmtree(self.dir)

    def stand(self, x, z):
        self.p.pos = (x, 60, z)
        for a in range(-3, 4):
            for b in range(-3, 4):
                self.w.chunk((int(x) >> 4) + a, (int(z) >> 4) + b)

    def fall(self):
        """A tree that's fallen: (its place, what's under way about it)."""
        gen = self.w.gen
        for x in range(0, 3000, 48):
            for t in gen.trees_near(x, 0, x + 48, 48):
                self.stand(t[0] - 20, t[1])
                if self.r.forest.fell(t):
                    return t, self.w.woods[-1]
        self.fail('no tree could fall')

    def on(self, n=60):
        """The next step of everything that's under way."""
        for d in self.w.woods:
            d['due'] = 0
        for _ in range(n):
            self.w.tick_count = (self.w.tick_count // 20 + 1) * 20
            self.r.forest.tick()

    def name(self, *at):
        return self.w.block_name(*at)

    def test_one_falls_rots_and_grows_back(self):
        t, d = self.fall()
        x, z, h, _ = t
        self.r.forest.quiet = True
        logs = [tuple(c) for c in d['logs']]
        self.assertGreaterEqual(len(logs), 4)
        self.assertTrue(all(self.name(*c) == d['wood'] and self.w.get_meta(*c) in (4, 8) for c in logs))
        self.assertTrue(all(self.w.reg.blocks[self.w.get_block(a, b - 1, c)].solid for a, b, c in logs))
        self.assertEqual(self.name(x, h + 1, z), d['wood'], 'a stump is left')
        self.assertEqual({m['kind'] for m in self.heard}, {'crack', 'crash'})
        json.dumps(self.w.woods)
        self.r.forest.quiet = False
        self.on(1)
        self.assertFalse(any(self.name(*c) == d['leaf'] for c in d.get('tops', [])))
        self.on(1)
        self.assertTrue(all(self.name(*c) == 'rotten_log' for c in logs))
        self.on(1)
        self.assertFalse(any(self.name(*c) == 'rotten_log' for c in logs))
        self.assertIn(self.name(x, h + 1, z), ('sapling', 'young_fir'))
        self.on(1)
        self.assertEqual(self.name(x, h + 1, z), d['wood'])
        self.on(60)
        self.assertEqual(self.w.woods, [])
        # as it was, and next to nothing to save
        _, wood, leaf, cells, leaves, _ = self.r.forest.tree(t)
        self.assertTrue(all(self.name(*c) == wood for c in cells if c[1] > h))
        self.assertGreater(sum(self.name(*c) == leaf for c in leaves), 0.9 * len(leaves))
        self.assertLess(sum(map(len, self.w.edits.values())), 30)

    def test_only_wild_trees_fall_and_never_onto_what_people_built(self):
        t, d = self.fall()
        self.on(4)
        self.on(60)
        x, z, h, _ = t
        # somebody has been at it
        cells = [c for c in self.r.forest.tree(t)[3] if c[1] > h]
        for c in cells[: len(cells) // 3]:
            self.w.set_block(*c, 0)
        self.assertFalse(self.r.forest.fell(t))
        for u in self.w.gen.trees_near(x - 30, z - 30, x + 30, z + 30):
            if u[:2] == t[:2]:
                continue
            # a floor of planks all round
            for a in range(-14, 15):
                for b in range(-14, 15):
                    if abs(a) + abs(b) > 1 and self.w.get_block(u[0] + a, u[2] + 1, u[1] + b) == 0:
                        self.w.set_block(u[0] + a, u[2] + 1, u[1] + b, self.w.reg.B['planks'])
            planks = sum(v & 65535 == self.w.reg.B['planks'] for m in self.w.edits.values() for v in m.values())
            self.r.forest.fell(u)
            self.assertEqual(
                planks, sum(v & 65535 == self.w.reg.B['planks'] for m in self.w.edits.values() for v in m.values())
            )
            break

    def test_a_planted_one_grows_and_sap_runs_again(self):
        self.stand(8, 8)
        B = self.w.reg.B
        y = 100
        for a in range(-1, 2):
            for b in range(-1, 2):
                self.w.set_block(8 + a, y, 8 + b, B['grass'])
        self.p.pos = (30, 60, 8)
        self.w.set_block(8, y + 1, 8, B['sapling'])
        self.assertEqual(self.w.woods[-1]['k'], 'grow')
        self.on(1)
        self.assertRegex(self.name(8, y + 1, 8), 'log$')
        self.on(1)
        self.assertFalse(self.w.woods)
        self.w.set_block(8, y + 2, 9, B['sap'], 0)
        self.r.tick()
        self.assertEqual(self.name(8, y + 2, 9), 'sap')
        self.w.set_block(8, y + 2, 9, 0)
        self.assertEqual(self.w.woods[-1]['k'], 'sap')
        self.on(1)
        self.assertEqual((self.name(8, y + 2, 9), self.w.woods), ('sap', []))

    def test_it_can_be_turned_off_and_old_worlds_are_left_alone(self):
        self.assertTrue(self.r.forest.on())
        self.w.settings['treesFall'] = False
        self.assertFalse(self.r.forest.on())
        self.w.settings['treesFall'] = True
        self.w.gen.natural = False
        self.assertFalse(self.r.forest.on())


class LandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = Registry.load()
        cls.gen = Generator(cls.reg, 5, geology=True, trees='natural')
        cls.old = Generator(cls.reg, 5, geology=True)

    def data(self, gen, x, z):
        g = gen.generate(x, z)
        return np.asarray(g[0]).reshape(128, 16, 16), None if g[4] is None else np.asarray(g[4]).reshape(128, 16, 16)

    def test_what_is_in_it(self):
        B, blocks = self.reg.B, self.reg.blocks
        new = {
            B[n]
            for n in (
                'stalactite',
                'stalagmite',
                'sap',
                'rotten_log',
                'hollow_log',
                'burrow',
                'den',
                'nest',
                'wild_hive',
            )
        }
        seen, solid = set(), np.array([b.opaque for b in blocks])
        for x in range(-9, 9):
            for z in range(-9, 9):
                d, m = self.data(self.gen, x, z)
                here = new & set(np.unique(d).tolist())
                seen |= here
                for y, c, a in np.argwhere(d == B['stalactite']).tolist():
                    self.assertTrue(solid[d[y + 1, c, a]] or d[y + 1, c, a] == B['stalactite'])
                for y, c, a in np.argwhere(d == B['stalagmite']).tolist():
                    self.assertTrue(solid[d[y - 1, c, a]] or d[y - 1, c, a] == B['stalagmite'])
                for y, c, a in np.argwhere(d == B['sap']).tolist():
                    i, j = ((0, -1), (1, 0), (0, 1), (-1, 0))[m[y, c, a] & 3]
                    self.assertTrue(blocks[d[y, c + j, a + i]].name.endswith('log'))
        self.assertLessEqual({B[n] for n in ('stalactite', 'stalagmite', 'burrow', 'nest', 'hollow_log')}, seen)
        for x in range(-3, 3):
            self.assertFalse(
                new & set(np.unique(self.data(self.old, x, 0)[0]).tolist()), 'old worlds stay as they were'
            )

    def test_everybody_with_a_home_lives_somewhere(self):
        known = {k for b in self.reg.biomes for k in b['animals']} | {
            k for b in self.reg.biomes for k in b.get('predators') or []
        }
        self.assertLess(3, len(known & set(HOME_OF)))


class ShelterTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        shutil.copy(ROOT / 'sites' / 'wired-to-survive-hut.json', self.dir / 'w.json')
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: None)
        self.r.open('w')
        self.r._unload_far = lambda: None
        self.w, self.wild = self.r.world, self.r.wildlife
        self.w.settings.update(weather=False, daylight=False, animals=True)
        self.p = self.r.join('Ada', lambda m: None)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_home_when_it_rains(self):
        self.p.pos = (-20, 60, 24)
        for x in range(-6, 5):
            for z in range(-5, 5):
                self.w.chunk(x, z)
        homes = [h for h in self.wild.homes(-20, 0, 60) if h[0] == 'burrow']
        self.assertGreater(len(homes), 2)
        self.assertTrue(
            [h for h in self.wild.homes(-6, 21, 12) if h[0] == 'beaver_door'], 'the beavers are by the lake'
        )
        made = []
        for _, x, y, z in homes:
            for a, b in ((3, 0), (0, 3), (-3, 0), (0, -3)):
                g = self.wild.ground(x + a, z + b)
                if g is not None and abs(g - y) <= 1:
                    made.append(self.wild.add('rabbit', x + a + 0.5, g, z + b + 0.5))
                    break
        self.assertGreater(len(made), 2)
        self.wild.turn_up = lambda *a: None
        self.r.weather = 'rain'
        for _ in range(20 * 60):
            self.r.tick()
        left = [c for c in made if c.id in self.wild.all]
        dry = [c for c in left if self.wild.covered(*self.wild.at(c)[:3])]
        self.assertLess(len(left) - len(dry), len(made) / 2, 'most are home, or under a tree')
        self.assertLess(len(left), len(made), 'and some went in')

    def test_bats_are_only_in_caves(self):
        self.p.pos = (-24.5, 19, -32.5)
        for x in range(-5, 3):
            for z in range(-6, 2):
                self.w.chunk(x, z)
        self.w.settings['predators'] = False
        self.r.weather = 'clear'
        for _ in range(20 * 40):
            self.r.tick()
        bats = [c for c in self.wild.all.values() if c.kind == 'bat']
        self.assertTrue(bats)
        for c in bats:
            x, y, z = self.wild.at(c)[:3]
            self.assertLess(y, self.wild.top(int(np.floor(x)), int(np.floor(z))) - 4)


if __name__ == '__main__':
    unittest.main()
