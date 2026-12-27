"""The hut: the ready-made starting world for CSC258. Every cable goes where the lab books say, and nothing touches."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.server import ROOT

SITE = ROOT / 'sites' / 'wired-to-survive-hut.json'
N, S = -29, -19
# where each lab's controller goes: how high, the walls its inputs come from and its outputs go to, where its first pin is, and its pins, in order. A chip facing south has its first pin furthest east
ROWS = {
    'waterctl': (50, N, S, 1, 'clogged frozen gtlvl htlvl muddy raining rblvl', 'barrelvalve gardenvalve housevalve lakevalve pump warning'),
    'station': (59, -46, -38, 3, 'gtemp itemp otemp sel', 'd l minus ten'),
    'heatctl': (61, -25, -17, 25, 'gtarget gtemp gtol htarget itemp otemp', 'frost furnace gheater vents'),
    'sos': (62, -43, -37, -19, 'clk day on', 'light'),
    'fisher': (56, -12, -4, -18, 'bait bite clk fish frozen full linein out', 'cast cut reel state store')}
PIN = {'shown': 'l', 'ones': 'd', 'sign': 'minus', 'tens': 'ten', 'arm': 'cast', 'chute': 'store', 'cutter': 'cut'}      # a cable's name -> the chip's, where they differ
BY_HAND = ('clk', 'state')      # no cable
# cable: the part it comes from or goes to
PARTS = {'htlvl': 'tank', 'gtlvl': 'tank', 'rblvl': 'rain_barrel', 'clogged': 'filter', 'muddy': 'sensor_mud', 'frozen': 'sensor_ice', 'raining': 'sensor_rain', 'pump': 'pump', 'housevalve': 'valve', 'gardenvalve': 'valve',
         'barrelvalve': 'valve', 'lakevalve': 'valve', 'warning': None, 'itemp': 'thermometer', 'gtemp': 'thermometer', 'otemp': 'thermometer', 'htarget': None, 'gtarget': None, 'gtol': None, 'furnace': 'furnace', 'gheater': 'heater',
         'vents': 'vents', 'frost': None, 'sel': None, 'shown': None, 'sign': None, 'tens': None, 'ones': None, 'day': 'daylight', 'on': None, 'light': None, 'bait': 'bait_box', 'full': 'fish_store', 'out': 'line_out', 'linein': 'line_in',
         'bite': 'float_sensor', 'fish': 'hook_sensor', 'arm': 'arm', 'reel': 'reel', 'chute': 'chute', 'cutter': 'cutter'}
UPSTAIRS = {'warning': (-5, 59, -27), 'frost': (-5, 59, -23), 'htarget': (5, 59, -25), 'gtarget': (5, 59, -23), 'gtol': (5, 59, -21), 'sel': (-1, 59, -28), 'shown': (-1, 60, -28), 'on': (-3, 59, -28), 'light': (-3, 61, -28)}
def ends(cable):
    pin = PIN.get(cable, cable)
    return [(x0 - row.split().index(pin), y, z) for y, zi, zo, x0, a, b in ROWS.values() for row, z in ((a, zi), (b, zo)) if pin in row.split()] + ([UPSTAIRS[cable]] if cable in UPSTAIRS else [])
CABLES = {c: (part, ends(c)) for c, part in PARTS.items()}      # and its ends: a terminal each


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

    def test_every_controller_can_be_wired(self):
        """Each lab's chip in the middle of its place, and a straight line of crossovers from every terminal to its pin: there's room, and every pin gets its own cable."""
        w, B = self.r.world, self.r.registry.B; data = self.r.mods.mods['circuits'].data; placed = []
        def lay(p, name, meta=0):
            self.assertIn(self.name(*p), ('air', 'tall_grass'), p); w.set_block(*p, B[name], meta); placed.append(p)
        for chip, (y, zi, zo, x0, ins, outs) in ROWS.items():
            ins, outs = ins.split(), outs.split(); n = max(len(ins), len(outs)); mid = (zi + zo) // 2
            data.setdefault('chips', {})[chip] = {'netlist': {'nets': 1, 'parts': [{'k': 'src', 'o': [0], 'p': {'w': 1}}] * len(ins), 'inputs': [{'name': p, 'w': 1, 'part': i} for i, p in enumerate(ins)], 'outputs': [{'name': p, 'w': 1, 'net': 0} for p in outs]}}
            data.setdefault('chipAt', {})[f'{x0},{y},{mid}'] = {'name': chip, 'f': 2, 'n': n}
            for i in range(n): lay((x0 - i, y, mid), 'circuits:chip', 2 | i << 2)
            for pins, zs in ((ins, range(zi + 1, mid)), (outs, range(mid + 1, zo))):
                for i, p in enumerate(pins):
                    if p not in BY_HAND:
                        for z in zs: lay((x0 - i, y, z), 'circuits:cross')
        self.board.dirty = True; self.tick(4); b = self.board.built; found = {c['p']['name']: c for c in b['comps'] if c['family'] == 'chip'}; self.assertEqual(set(found), set(ROWS), b['problems'])
        for chip, (y, zi, zo, x0, ins, outs) in ROWS.items():
            part = b['parts'][found[chip]['part']]
            for pins, nets, z in ((ins.split(), part['i'], zi), (outs.split(), part['o'], zo)):
                for i, p in enumerate(pins):
                    if p not in BY_HAND: self.assertEqual(nets[i], self.net((x0 - i, y, z)), (chip, p))
        for p in placed: w.set_block(*p, 0, 0)
        data['chips'].clear(); data['chipAt'].clear(); self.board.dirty = True; self.tick(4)

    def test_the_beacon_on_the_roof(self):
        """Lab 1: a wire straight down through the smoke hole to a switch. Lab 5: one piece of it out, and each has its own terminal."""
        w, B = self.r.world, self.r.registry.B; hole = [(-3, y, -27) for y in range(59, 66)]
        for p in hole: self.assertEqual(self.name(*p), 'air', p)
        for p in hole[1:-1]: w.set_block(*p, B['circuits:wire'], 1 << 2)
        w.set_block(*hole[-1], B['outpost:beacon'], 0); w.set_block(*hole[0], B['circuits:switch_on'], 1 << 2)
        def tick():
            for _ in range(3): self.r.tick()
        tick(); self.assertEqual(self.name(*hole[-1]), 'outpost:beacon_on')
        w.set_block(*hole[1], 0, 0); tick(); self.assertEqual(self.name(*hole[-1]), 'outpost:beacon')
        net = self.board.built['wire_net']; self.assertEqual(net[hole[2]], self.net(CABLES['light'][1][0])); self.assertNotEqual(self.net((-3, 59, -28)), net[hole[2]])
        self.assertEqual(self.board.sim.read(self.net(CABLES['on'][1][0]))[0], 1, 'the switch, down in the cellar')
        for p in hole: w.set_block(*p, 0, 0)
        tick()

    def test_every_terminal_has_its_name(self):
        """Where the controllers go: the pin it goes to, on the terminal itself. Up in the house what plugs in is in rows, with a name plate over it."""
        signs = self.r.world.signs
        for k, t in signs.items(): self.assertIn(self.name(*map(int, k.split(','))), ('sign', 'name_plate', 'circuits:terminal'), k); self.assertNotRegex(t, '[\u25b2\u25bc]')
        for cable, (_, ends) in CABLES.items():
            for p in ends:
                if p not in UPSTAIRS.values(): self.assertEqual(signs.get(','.join(map(str, p))), PIN.get(cable, cable))
                else: self.assertIn(p[1], (59, 60, 61))
        for x, y, z, what in ((4, 60, -25, 'House'), (4, 60, -23, 'Greenhouse'), (4, 60, -21, 'Drift'), (-4, 60, -27, 'Low water'), (-4, 60, -23, 'Frost')): self.assertEqual(signs[f'{x},{y},{z}'], what)

    def test_a_bare_end_says_what_it_is_for(self):
        self.assertIn('From: House tank (htlvl, 4 bits)', self.board.describe(CABLES['htlvl'][1][0]))
        self.assertTrue(any(l.startswith('To: Pump') for l in self.board.describe(CABLES['pump'][1][0])))

    def test_water(self):
        out = self.r.mods.mods['outpost'].outpost; s = out['state'](); t = out['tanks']; house, garden, barrel = (lambda p=p: t.at(p) for p in ((-9, 50, -26), (16, 59, -22), (3, 58, -18)))
        self.assertEqual((t.cap(house()), t.cap(garden()), t.cap(barrel()), t.level(house()), t.level(garden())), (128, 64, 64, 40, 16))
        drive = lambda cable, v: self.put(next((x, y, z - 1) for x, y, z in CABLES[cable][1]), 'circuits:switch_on' if v else 'air', 12)      # a switch on the wall, over the cable's end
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
        self.assertEqual((self.name(4, 58, -21), self.name(3, 58, -21)), ('spruce_chest', 'outpost:fabricator')); self.assertTrue({'outpost:schematic_and', 'outpost:schematic_chipper', 'outpost:schematic_wire'} <= {i['item'] for i in w.boxes['4,58,-21']})
        x, y, z = (int(v // 1) for v in w.spawn_point()); self.assertEqual((self.name(x, y, z) in ('air', 'tall_grass', 'fern', 'shrub'), self.name(x, y + 1, z), self.name(x, y - 1, z) != 'air'), (True, 'air', True), (x, y, z))
        self.assertEqual(w.settings['land'], 'wilds')
        self.assertGreater(sum(w.get_block(-8 + i, 19, -14 + k) == 0 for i in range(-6, 7) for k in range(-6, 7)), 150, 'the big cave is still under it')


if __name__ == '__main__': unittest.main()
