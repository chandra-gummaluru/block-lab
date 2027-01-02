"""The tutorial's meadow (web/js/meadow.js) is a piece of the country behind the title screen: the ground there has to
stay as the tutorial says it is.
"""

import json, re, subprocess, shutil, unittest
from pathlib import Path

from blocklab.registry import Registry
from blocklab.worldgen import Generator

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which('node'), 'needs node, to read the places from meadow.js')
class MeadowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        js = (
            "import('%s').then(m => console.log(JSON.stringify({ START: m.START, SPOTS: m.SPOTS, CAMP: m.CAMP, AREAS: m.AREAS, out: m.within(m.AREAS.walk, 270, 50), in: m.within(m.AREAS.walk, 250.5, 50) })))"
            % (ROOT / 'web/js/meadow.js').as_uri()
        )
        cls.m = json.loads(
            subprocess.run(['node', '--input-type=module', '-e', js], capture_output=True, text=True, check=True).stdout
        )
        text = (ROOT / 'blocklab/server.py').read_text(encoding='utf-8')
        seed = int(
            re.search(
                r'preview_gen = Generator\(self\.preview_reg, (\d+), geology=True, trees=.natural.\)', text
            ).group(1)
        )
        cls.reg = Registry.load()
        cls.gen = Generator(cls.reg, seed, geology=True, trees='natural')
        cls.put = {tuple(c[:3]): c[3] for c in cls.m['CAMP']}

    def at(self, x, y, z):
        if (x, y, z) in self.put:
            return self.put[x, y, z]
        data = self.gen.generate(x >> 4, z >> 4)[0]
        return self.reg.blocks[int(data[(x & 15) + (z & 15) * 16 + y * 256])].name

    def open(self, x, y, z):
        b = self.reg.B[self.at(x, y, z)]
        return not self.reg.solid[b] and self.at(x, y, z) != 'water'

    def stand(self, x, y, z):
        return not self.open(x, y - 1, z) and self.open(x, y, z) and self.open(x, y + 1, z)

    def test_the_places(self):
        s = self.m['SPOTS']
        x, y, z = self.m['START']
        self.assertTrue(self.stand(int(x), int(y), int(z)))
        # level all the way to the first arrow: they can't jump yet
        for z_ in range(47, 57):
            self.assertTrue(self.stand(250, 51, z_), z_)
        up = lambda p: (p[0], p[1] + 1, p[2])
        self.assertTrue(self.stand(*up(s['walk'])))
        self.assertTrue(self.stand(*up(s['step'])))
        self.assertEqual(s['step'][1], s['walk'][1] + 1)
        for p in s['run']:
            self.assertTrue(self.stand(*up(p)), p)
        self.assertEqual(self.at(*s['dirt']), 'grass')
        self.assertTrue(self.stand(*up(s['dirt'])))
        self.assertTrue(self.stand(*s['put']))
        self.assertEqual(self.at(*up(s['put'])), 'air')
        self.assertEqual(self.at(*s['put']), 'air')
        for k in range(4):
            self.assertEqual(self.at(s['tree'][0], s['tree'][1] + k, s['tree'][2]), 'log')
        self.assertEqual({self.at(*p) for p in s['rock2']}, {'stone'})
        self.assertTrue(self.stand(*up(s['look'])))
        self.assertEqual(self.at(*s['chest']), 'air')
        self.assertFalse(self.open(s['chest'][0], s['chest'][1] - 1, s['chest'][2]))
        self.assertEqual(self.at(*s['window']), 'glass')
        for x, z in s['pack']:
            self.assertTrue(self.stand(x, 52, z))
        for x, y, z in s['rock']:
            self.assertIn(self.at(x, y, z), ('stone', 'diorite'))
            self.assertTrue(self.open(x, y, z + 1), 'it shows')
        self.assertEqual(self.at(s['table'][0], s['table'][1], s['table'][2]), 'crafting_table')
        self.assertFalse(self.open(s['table'][0], s['table'][1] - 1, s['table'][2]))
        for k in range(5):
            self.assertEqual(self.at(s['tree2'][0], s['tree2'][1] + k, s['tree2'][2]), 'walnut_log')
        for p, b in (*((p, 'coal_ore') for p in s['coal']), (s['iron'], 'iron_ore')):
            self.assertEqual(self.at(*p), b)
            self.assertTrue(self.open(p[0], p[1], p[2] + 1), 'it shows')
        for k, b in (('furnace', 'furnace'), ('bench', 'carpenters_bench'), ('anvil', 'anvil')):
            self.assertEqual(self.at(*s[k]), b)
            self.assertFalse(self.open(s[k][0], s[k][1] - 1, s[k][2]), k)
            self.assertTrue(self.open(s[k][0], s[k][1], s[k][2] + 1), k)
        # the fire goes on the ground
        self.assertEqual(self.at(*s['fire']), 'air')
        self.assertFalse(self.open(s['fire'][0], s['fire'][1] - 1, s['fire'][2]))
        self.assertFalse(self.open(s['wild'][0], s['wild'][1] - 1, s['wild'][2]))
        self.assertTrue(self.stand(s['furnace'][0], s['furnace'][1], s['furnace'][2] + 1) or self.stand(s['furnace'][0], s['furnace'][1] - 1, s['furnace'][2] + 1))

    def test_the_lake(self):
        s = self.m['SPOTS']
        lake = {p for p, b in self.put.items() if b == 'water' and p[0] >= 249}
        for x, y, z in lake:
            for q in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y - 1, z)):
                self.assertTrue(q in lake or not self.open(*q), q)
        # out of their depth where they swim to, and room for the boat
        for y in (48, 49, 50):
            self.assertIn((s['swim'][0], y, s['swim'][2]), lake)
        for p in (s['launch'], s['row']):
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    self.assertIn((p[0] + dx, 50, p[2] + dz), lake)
        # out of the water onto level ground
        for z in (35, 36, 37):
            self.assertTrue(self.stand(248, 51, z), z)

    def test_the_meadow_and_the_hut(self):
        s = self.m['SPOTS']
        up = lambda p: (p[0], p[1] + 1, p[2])
        # the pond holds its water
        pond = [p for p, b in self.put.items() if b == 'water' and p[0] < 249]
        for x, y, z in pond:
            for q in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y - 1, z)):
                self.assertTrue(q in pond or not self.open(*q), q)
        # soil for the field, beside it
        self.assertEqual(self.at(*s['plot']), 'grass')
        self.assertTrue(self.open(*up(s['plot'])))
        self.assertTrue(any(abs(x - s['plot'][0]) + abs(z - s['plot'][2]) <= 4 for x, _, z in pond))
        for p in (s['bush'], *s['grass']):
            self.assertFalse(self.open(p[0], p[1] - 1, p[2]), p)
        for p in (s['hen'], s['sheep']):
            self.assertTrue(self.stand(*p), p)
        # the hut: a floor, a roof, and walls with nothing missing but what they fill
        x0, y0, z0 = s['door'][0][0], s['door'][0][1], s['door'][0][2] - 2
        holes = {tuple(p) for p in (*s['gaps'], *s['door'])}
        for i in range(5):
            for k in range(5):
                self.assertFalse(self.open(x0 + i, y0 - 1, z0 + k), 'the floor')
                self.assertFalse(self.open(x0 + i, y0 + 2, z0 + k), 'the roof')
                for y in (y0, y0 + 1):
                    p = (x0 + i, y, z0 + k)
                    if i in (0, 4) or k in (0, 4):
                        self.assertEqual(self.open(*p), p in holes, p)
        self.assertTrue(self.open(*s['light']))
        self.assertEqual(self.at(*s['bed']), 'bedroll')

    def test_the_yard_behind_the_hut(self):
        """Level ground for everything they wire up there, and no two parts in one place."""
        s = self.m['SPOTS']
        one = [s[k] for k in 'generator light2 switch branch lamp and andLamp chipper dial number flipflop data clock held chip chipLamp'.split()]
        for k in 'mains wire toNot toAnd both bits bitLamps toFlipflop chipSwitches toChip'.split():
            one += s[k]
        x, y, z = s['and']
        one.append([x + 1, y, z])
        x, y, z = s['flipflop']
        one.append([x, y, z - 1])
        x, y, z = s['chip']
        one.append([x + 1, y, z])
        self.assertEqual(len({tuple(p) for p in one}), len(one))
        for x, y, z in one:
            self.assertEqual(self.at(x, y, z), 'air', (x, y, z))
            self.assertEqual(self.at(x, y - 1, z), 'grass', (x, y, z))

    def test_it_has_the_parts_it_uses(self):
        from blocklab.mods import TUTORIAL, tutorial_parts

        reg = tutorial_parts(Registry.load())
        self.assertLessEqual({*TUTORIAL, 'machines:rowboat', 'power:soldering_iron'}, set(reg.items))
        for n in TUTORIAL:
            self.assertEqual(reg.blocks[reg.B[n]].name, n)
            self.assertEqual(reg.items[n]['block'], reg.B[n])
        text = ''.join((ROOT / 'web/js' / f).read_text(encoding='utf-8') for f in ('tutorial.js', 'wiring.js'))
        used = set(re.findall(r"'((?:power|circuits|outpost):\w+)'", text))
        self.assertEqual({n for n in used if n not in reg.items}, set())

    def test_every_place_is_within_where_they_can_go(self):
        s, a = self.m['SPOTS'], self.m['AREAS']

        def near(area, p, reach=0):
            r = area[-1]
            pts = area[:-1]
            best = 99
            for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                for i in range(41):
                    best = min(
                        best, ((ax + (bx - ax) * i / 40 - p[0]) ** 2 + (az + (bz - az) * i / 40 - p[2]) ** 2) ** 0.5
                    )
            return best <= r + reach

        for area, p, reach in (
            ('walk', s['walk'], 0),
            ('step', s['step'], 0),
            ('run', s['run'][0], 0),
            ('run', s['run'][1], 0),
            ('build', s['dirt'], 1),
            ('build', s['put'], 1),
            ('camp', s['tree'], 1),
            ('camp', s['table'], 1),
            ('rock', s['rock'][0], 1),
            ('rock', s['coal'][0], 1),
            ('rock', s['coal'][1], 1),
            *(('rock', s[k], 1) for k in ('iron', 'table', 'furnace', 'bench', 'anvil')),
            *(('home', s[k], 0) for k in (
                'fire', 'pond', 'bush', 'plot', 'hen', 'sheep', 'light', 'bed', 'table', 'bench', 'anvil', 'tree', 'tree2', 'wild'
            )),
            ('hut', s['light'], 1),
            *(('yard', s[k], 0) for k in ('yard', 'switch', 'lamp', 'and', 'dial', 'flipflop', 'chip')),
            *(('lake', s[k], 0) for k in ('swim', 'shore', 'launch', 'row', 'table', 'fire')),
        ):
            self.assertTrue(near(a[area], p, reach), area)
        x, z = self.m['out']
        self.assertAlmostEqual(x, 254)
        self.assertEqual(self.m['in'], [250.5, 50])

    def test_they_can_walk_it(self):
        """From each place to the next on foot, a block up at a time, without leaving where they can go."""
        a, s = self.m['AREAS'], self.m['SPOTS']

        def go(start, goal, *areas):
            pts = [
                ((ax + (bx - ax) * i / 20, az + (bz - az) * i / 20), ar[-1])
                for ar in areas
                for (ax, az), (bx, bz) in zip(ar[:-1], ar[1:-1])
                for i in range(21)
            ]
            ok = lambda x, z: any((x - p) ** 2 + (z - q) ** 2 < (r - 0.4) ** 2 for (p, q), r in pts)
            todo, seen = [start], {start}
            while todo:
                x, y, z = todo.pop()
                if abs(x - goal[0]) + abs(z - goal[2]) <= goal[3]:
                    return True
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    for dy in (1, 0, -1, -2, -3):
                        q = (x + dx, y + dy, z + dz)
                        if q not in seen and ok(q[0], q[2]) and self.stand(*q):
                            seen.add(q)
                            todo.append(q)
                            break
            return False

        self.assertTrue(go((250, 51, 48), (253, 0, 44, 0), a['step']))
        self.assertTrue(go((253, 52, 44), (244, 0, 25, 0), a['run']))
        self.assertTrue(go((244, 51, 25), (244, 0, 21, 0), a['run'], a['build']))
        self.assertTrue(go((244, 52, 21), (s['tree'][0], 0, s['tree'][2], 1), a['camp']))
        self.assertTrue(go((237, 52, 23), (s['rock'][0][0], 0, s['rock'][0][2] + 1, 0), a['camp'], a['rock']))
        # and back up out of the rocks, to all there is in the meadow
        self.assertTrue(go((s['rock'][0][0], 49, s['rock'][0][2] + 1), (243, 0, 21, 0), a['rock'], a['home']))
        for k in ('fire', 'pond', 'bush', 'plot', 'hen', 'sheep', 'tree', 'tree2', 'wild', 'bench', 'anvil'):
            self.assertTrue(go((243, 52, 21), (s[k][0], 0, s[k][2], 2), a['home']), k)
        self.assertTrue(go((243, 52, 21), (252, 0, 24, 0), a['home']), 'into the hut')


    def test_nobody_falls_in_where_they_cant_get_out(self):
        """From wherever they can walk, drop or swim to, they can get back to the camp."""
        for name in ('home', 'lake', 'yard'):
            area = self.m['AREAS'][name]
            r = area[-1]
            pts = [
                (ax + (bx - ax) * i / 20, az + (bz - az) * i / 20)
                for (ax, az), (bx, bz) in zip(area[:-1], area[1:-1])
                for i in range(21)
            ]
            inside = {
                (x, z)
                for x in range(225, 275)
                for z in range(5, 55)
                if any((x - p) ** 2 + (z - q) ** 2 <= (r + 0.5) ** 2 for p, q in pts)
            }
            wet = lambda x, y, z: self.at(x, y, z) == 'water'
            free = lambda x, y, z: self.open(x, y, z) or wet(x, y, z)
            ok = lambda x, y, z: free(x, y, z) and free(x, y + 1, z) and (wet(x, y, z) or not free(x, y - 1, z))

            def ways(p):
                x, y, z = p
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if (x + dx, z + dz) not in inside:
                        continue
                    for dy in (1, 0, -1, -2, -3, -4, -5, -6, -7, -8):
                        q = (x + dx, y + dy, z + dz)
                        # a step up needs room over their head; out of water it's no higher than the bank
                        if dy == 1 and not free(x, y + 2, z):
                            continue
                        if dy < 0 and not all(free(x + dx, y + k, z + dz) for k in range(dy, 2)):
                            break
                        if ok(*q):
                            yield q
                            break
                if wet(x, y, z):
                    for q in ((x, y + 1, z), (x, y - 1, z)):
                        if ok(*q):
                            yield q

            start = (249, 52, 24) if name == 'yard' else (243, 52, 21)
            seen, todo, back = {start}, [start], {}
            while todo:
                p = todo.pop()
                for q in ways(p):
                    back.setdefault(q, []).append(p)
                    if q not in seen:
                        seen.add(q)
                        todo.append(q)
            home, todo = {start}, [start]
            while todo:
                for q in back.get(todo.pop(), ()):
                    if q not in home:
                        home.add(q)
                        todo.append(q)
            self.assertGreater(len(seen), 200)
            self.assertEqual(sorted(seen - home), [], name)


if __name__ == '__main__':
    unittest.main()
