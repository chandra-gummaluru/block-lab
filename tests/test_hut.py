"""The hut: the ready-made starting world for CSC258. Every cable goes where the lab books say, and nothing touches."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.server import ROOT

SITE = ROOT / 'sites' / 'wired-to-survive-hut.json'
N, E, S = -29, 9, -19
# cable: (the part it comes from or goes to, its ends: a terminal each)
CABLES = {
    'htlvl': ('tank', [(-6, 52, N)]), 'gtlvl': ('tank', [(-4, 52, N)]), 'rblvl': ('rain_barrel', [(-2, 52, N)]), 'clogged': ('filter', [(-6, 50, N)]),
    'muddy': ('sensor_mud', [(-4, 50, N)]), 'frozen': ('sensor_ice', [(-2, 50, N), (-26, 56, -7)]), 'raining': ('sensor_rain', [(0, 50, N)]),
    'pump': ('pump', [(2, 52, N)]), 'housevalve': ('valve', [(4, 52, N)]), 'gardenvalve': ('valve', [(6, 52, N)]), 'barrelvalve': ('valve', [(2, 50, N)]),
    'lakevalve': ('valve', [(4, 50, N)]), 'warning': (None, [(6, 50, N), (-5, 59, -27)]),
    'itemp': ('thermometer', [(E, 52, -28), (-6, 50, S)]), 'gtemp': ('thermometer', [(E, 52, -26), (-4, 52, S)]), 'otemp': ('thermometer', [(E, 50, -26), (-6, 52, S)]),
    'htarget': (None, [(E, 50, -28), (5, 59, -25)]), 'gtarget': (None, [(E, 52, -24), (5, 59, -23)]), 'gtol': (None, [(E, 50, -24), (5, 59, -21)]),
    'furnace': ('furnace', [(E, 52, -22)]), 'gheater': ('heater', [(E, 50, -22)]), 'vents': ('vents', [(E, 52, -20)]), 'frost': (None, [(E, 50, -20), (-5, 59, -23)]),
    'sel': (None, [(-4, 50, S), (-1, 59, -28)]), 'shown': (None, [(-2, 52, S), (-1, 60, -28)]), 'sign': (None, [(0, 52, S)]), 'tens': (None, [(0, 50, S)]), 'ones': (None, [(-2, 50, S)]),
    'day': ('daylight', [(3, 52, S)]), 'on': (None, [(3, 50, S), (-3, 59, -28)]), 'light': (None, [(5, 52, S), (-3, 60, -28)]),
    'bait': ('bait_box', [(-26, 56, -3)]), 'full': ('fish_store', [(-26, 56, -5)]), 'out': ('line_out', [(-25, 56, -10)]), 'linein': ('line_in', [(-23, 56, -10)]),
    'bite': ('float_sensor', [(-21, 56, -10)]), 'fish': ('hook_sensor', [(-19, 56, -10)]), 'arm': ('arm', [(-14, 56, -7)]), 'reel': ('reel', [(-14, 56, -5)]),
    'chute': ('chute', [(-14, 56, -3)]), 'cutter': ('cutter', [(-17, 56, -10)])}


class HutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()); shutil.copyfile(SITE, cls.tmp / 'hut.json')
        cls.r = Room(cls.tmp, ROOT / 'mods', log=lambda *a: None); cls.r.open('hut')
        cls.load()
        cls.board = cls.r.mods.mods['circuits'].circuits
        cls.tick()

    @classmethod
    def load(cls):
        for cx in range(-7, 7):
            for cz in range(-5, 5): cls.r.world.chunk(cx, cz)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp)

    @classmethod
    def tick(cls, n=30):
        for _ in range(n): cls.r.tick()

    def name(self, *p): return self.r.world.block_name(*p)

    def net(self, p): return self.board.built['cross_net'][p, 'ew' if self.r.world.get_meta(*p) & 1 else 'ns']

    def top(self, x, z): return next(y for y in range(70, 40, -1) if self.name(x, y, z) in ('grass', 'dirt', 'gravel', 'cobblestone'))

    def put(self, p, name, meta=0): self.r.world.set_block(*p, self.r.registry.B[name], meta)

    def test_cables(self):
        b = self.board.built; seen = {}
        self.assertEqual([c['pos'] for c in b['comps'] if c['family'] == 'chip'], [])
        parts = {}
        for c in b['comps']:
            s = self.board.sim; ports = {n for n in (*s.ins[c['part']], *s.outs[c['part']]) if n >= 0}
            parts.setdefault(c['family'], set()).update(ports)
        for cable, (part, ends) in CABLES.items():
            for p in ends: self.assertEqual(self.name(*p), 'circuits:terminal', (cable, p))
            ids = {self.net(p) for p in ends}
            self.assertEqual(len(ids), 1, f'{cable} is in pieces')
            if part: self.assertLessEqual(ids, parts.get(part, set()), f'{cable} does not reach its {part}')
            self.assertNotIn(ids.copy().pop(), seen, f'{cable} touches {seen.get(min(ids))}'); seen[ids.pop()] = cable
        self.assertFalse(any(self.board.sim.conflict))
        # the three digits come out of the display board one beside the other
        for cable, x in (('sign', 1), ('tens', 2), ('ones', 3)): self.assertEqual(self.net((x, 60, -28)), self.net(CABLES[cable][1][0]), cable)

    def test_wiring_one_end_never_touches_another(self):
        """In front of every end in the cellar and the yard there's room for a wire of its own."""
        front = {}
        for cable, (_, ends) in CABLES.items():
            for x, y, z in ends:
                if y > 56: continue
                d = (0, 1) if z in (N, -10) else (0, -1) if z == S else (-1, 0) if x in (E, -14) else (1, 0)
                c = (x + d[0], y, z + d[1]); self.assertNotIn(c, front, (cable, front.get(c))); self.assertIn(self.name(*c), ('air', 'tall_grass'), (cable, c)); front[c] = cable
        for (x, y, z), cable in front.items():
            for a, b, c in ((1, 0, 0), (0, 1, 0), (0, 0, 1)): self.assertNotIn((x + a, y + b, z + c), front, (cable, front.get((x + a, y + b, z + c))))

    def test_every_terminal_has_its_name(self):
        """In the cellar and the yard: the pin it goes to, on the terminal itself. Up in the house what plugs in is in rows, with a name plate over it."""
        signs = self.r.world.signs; pins = {'shown': 'l', 'ones': 'd', 'sign': 'minus', 'tens': 'ten', 'arm': 'cast', 'chute': 'store', 'cutter': 'cut'}
        for k, t in signs.items(): self.assertIn(self.name(*map(int, k.split(','))), ('sign', 'name_plate', 'circuits:terminal'), k); self.assertNotRegex(t, '[\u25b2\u25bc]')
        for cable, (_, ends) in CABLES.items():
            for p in ends:
                if p[1] < 57: self.assertEqual(signs.get(','.join(map(str, p))), pins.get(cable, cable))
                else: self.assertIn(p[1], (59, 60))
        for x, y, z, what in ((4, 60, -25, 'House'), (4, 60, -23, 'Greenhouse'), (4, 60, -21, 'Drift'), (-4, 60, -27, 'Low water'), (-4, 60, -23, 'Frost')): self.assertEqual(signs[f'{x},{y},{z}'], what)

    def test_a_bare_end_says_what_it_is_for(self):
        self.assertIn('From: House tank (htlvl, 4 bits)', self.board.describe((-6, 52, N)))
        self.assertTrue(any(l.startswith('To: Pump') for l in self.board.describe((2, 52, N))))

    def test_water(self):
        out = self.r.mods.mods['outpost'].outpost; s = out['state'](); t = out['tanks']; house, garden, barrel = (lambda p=p: t.at(p) for p in ((-9, 50, -26), (16, 59, -22), (3, 58, -18)))
        self.assertEqual((t.cap(house()), t.cap(garden()), t.cap(barrel()), t.level(house()), t.level(garden())), (128, 64, 64, 40, 16))
        drive = lambda cable, v: self.put(next((x, y, z + 1) for x, y, z in CABLES[cable][1]), 'circuits:switch_on' if v else 'air', 4)      # a switch on the wall, over the cable's end
        t.fill(house(), 0); t.fill(garden(), 0); t.fill(barrel(), 24); s['grit'] = 0; s['forced'].update(frozen=0, muddy=0, clogged=0, raining=0)
        try:
            for c in ('pump', 'barrelvalve', 'housevalve'): drive(c, 1)
            self.tick(60); self.assertEqual(self.name(-10, 50, -24), 'outpost:pipe_wet'); self.assertEqual(self.name(4, 58, -18), 'outpost:pipe_wet')
            self.load(); self.tick(100); self.assertGreater(t.level(house()), 0, out['flows']()); self.assertEqual(t.level(garden()), 0)
            t.fill(barrel(), 24); drive('housevalve', 0); drive('gardenvalve', 1); self.load(); self.tick(100); self.assertGreater(t.level(garden()), 0, out['flows']())
            drive('barrelvalve', 0); drive("lakevalve", 1); self.load(); self.tick(80)
            self.assertIn('Filtering lake water into the garden tank', out['flows']())
        finally:
            for c in ('pump', 'barrelvalve', 'housevalve', 'gardenvalve', 'lakevalve'): drive(c, 0)
            self.tick(10)

    def test_beds_and_places(self):
        for x in (-3, 1, 3): self.assertEqual((self.name(x, 62, -21), self.r.world.get_meta(x, 62, -21), self.r.world.get_meta(x, 62, -22)), (self.name(x, 62, -22), 10, 2))
        s = self.r.mods.mods['outpost'].outpost['state'](); s['forced']['otemp'] = -7; self.tick(5); sim = self.board.sim
        read = lambda c: sim.read(self.net(CABLES[c][1][0]))[0]
        self.assertEqual(read('otemp'), -7 & 31); self.assertNotEqual(read('itemp'), -7 & 31); s['forced'].pop('otemp')

    def test_you_can_walk_from_the_door_to_the_jetty_and_down_to_the_robot(self):
        self.load(); w = self.r.world; reg = w.reg
        def open_(x, y, z):
            b = reg.blocks[w.get_block(x, y, z)]
            return not w.get_block(x, y, z) or b.name in ('torch', 'lantern') or reg.cross[w.get_block(x, y, z)] or 'carpet' in b.name
        solid = lambda x, y, z: w.get_block(x, y, z) and not open_(x, y, z) and self.name(x, y, z) != 'water'
        start = (0, 58, -19); todo, seen = [start], {start}
        while todo:
            x, y, z = todo.pop()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (0, 1, -1, -2, -3):
                    q = (x + dx, y + dy, z + dz)
                    if q in seen or not (-70 < q[0] < 70 and -60 < q[2] < 40): continue
                    if not (open_(*q) and open_(q[0], q[1] + 1, q[2]) and solid(q[0], q[1] - 1, q[2])): continue
                    if dy == 1 and not open_(x, y + 2, z) or dy < 0 and not all(open_(q[0], h, q[2]) for h in range(q[1], y + 2)): continue
                    seen.add(q); todo.append(q)
        self.assertTrue((-20, 56, -7) in seen, 'the yard'); self.assertTrue((-19, 56, 11) in seen, 'the jetty'); self.assertTrue((21, self.top(21, -12) + 1, -12) in seen, 'the way to the cave'); self.assertTrue((-4, 58, -18) in seen, 'the furnace'); self.assertEqual(self.name(-4, 58, -19), 'furnace')
        r = self.r.mods.data['outpost']['robot']['pos']; self.assertTrue(any((r[0] + a, r[1], r[2] + b) in seen for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))), 'the robot')

    def test_what_the_labs_need_is_there(self):
        self.load(); w = self.r.world; found = {}
        for (cx, cz), ch in w.chunks.items():
            for y in range(4, 80):
                for i in range(256):
                    b = ch.data[i + y * 256]
                    if b: found[w.reg.blocks[b].name] = found.get(w.reg.blocks[b].name, 0) + 1
        for n in ('fabricator', 'computer', 'screen', 'keyboard', 'robot', 'intake', 'filter', 'pump'): self.assertEqual(found.get(f'outpost:{n}'), 1, n)
        self.assertEqual(found.get('book_stand'), 1)
        self.assertEqual({w.reg.blocks[w.get_block(*p)].name for p in ((4, y, -26) for y in range(50, 58))}, {'ladder'})
        self.assertGreater(sum(v for k, v in found.items() if k.endswith('leaves')), 15000)
        chest = {i['item'] for i in w.boxes['2,58,-19']}; self.assertEqual(self.name(2, 58, -19), 'spruce_chest')
        self.assertLessEqual({'outpost:beacon', 'iron_axe', 'iron_pickaxe', 'iron_shovel', 'pliers', 'ration', 'flask_clean'}, chest); self.assertLessEqual(len(w.boxes['2,58,-19']), 27)
        self.assertLessEqual({i for i in chest if ':' not in i}, set(w.reg.items))
        x, y, z = (int(v // 1) for v in w.spawn_point()); self.assertEqual((self.name(x, y, z) in ('air', 'tall_grass', 'fern', 'shrub'), self.name(x, y + 1, z), self.name(x, y - 1, z) != 'air'), (True, 'air', True), (x, y, z))
        self.assertEqual(w.settings['land'], 'wilds')
        self.assertGreater(sum(w.get_block(-8 + i, 19, -14 + k) == 0 for i in range(-6, 7) for k in range(-6, 7)), 150, 'the big cave is still under it')


if __name__ == '__main__': unittest.main()
