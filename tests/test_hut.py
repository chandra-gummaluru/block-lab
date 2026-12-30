"""The hut: the ready-made starting world for CSC258. Every cable goes where the lab books say, inside the walls and
the ground, and nothing touches.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.server import ROOT

SITE = ROOT / 'sites' / 'wired-to-survive-hut.json'
N, S = -29, -19
# where each lab's controller goes: how high, the walls its inputs come from and its outputs go to, where its first
# pin is, and its pins, in order. A chip facing south has its first pin furthest east
ROWS = {
    'waterctl': (50, N, S, 1, 'clg4 ice4 lvl1 lvl2 lvl3 mud4 wet3', 'low1 pmp1 vlv1 vlv2 vlv3 vlv4'),
    'station': (59, -57, -38, 3, 'sel1 tmp1 tmp2 tmp3', 'lbl1 one1 sgn1 ten1'),
    'heatctl': (61, -33, -21, 31, 'dft2 set1 set2 tmp1 tmp2 tmp3', 'frs2 fur1 htr2 vnt2'),
    'sos': (62, -53, -37, -19, 'clk day3 swt1', 'bcn3'),
    'fisher': (56, -23, -4, -18, 'bai5 clk flt5 fsh5 ful5 ice4 lin5 out5', 'arm5 cht5 cut5 rel5 state'),
}
# where the cable to each place outdoors starts, by an outlet on the house, and where it ends, by the outlet at the
# near side of the place
SUPPLY = {
    'station': ((-5, 58, -33), (-8, 59, -38)),
    'heatctl': ((5, 58, -19), (21, 61, -22)),
    'sos': ((-5, 58, -33), (-14, 62, -38)),
    'fisher': ((-5, 58, -33), (-13, 56, -19)),
}
BY_HAND = ('clk', 'state')  # no cable
# cable: the part it comes from or goes to
PARTS = {
    'lvl1': 'tank',
    'lvl2': 'tank',
    'lvl3': 'rain_barrel',
    'clg4': 'filter',
    'mud4': 'sensor_mud',
    'ice4': 'sensor_ice',
    'wet3': 'sensor_rain',
    'pmp1': 'pump',
    'vlv1': 'valve',
    'vlv2': 'valve',
    'vlv3': 'valve',
    'vlv4': 'valve',
    'low1': None,
    'tmp1': 'thermometer',
    'tmp2': 'thermometer',
    'tmp3': 'thermometer',
    'set1': None,
    'set2': None,
    'dft2': None,
    'fur1': 'furnace',
    'htr2': 'heater',
    'vnt2': 'vents',
    'frs2': None,
    'sel1': None,
    'lbl1': None,
    'sgn1': None,
    'ten1': None,
    'one1': None,
    'day3': 'daylight',
    'swt1': None,
    'bcn3': None,
    'bai5': 'bait_box',
    'ful5': 'fish_store',
    'out5': 'line_out',
    'lin5': 'line_in',
    'flt5': 'float_sensor',
    'fsh5': 'hook_sensor',
    'arm5': 'arm',
    'rel5': 'reel',
    'cht5': 'chute',
    'cut5': 'cutter',
    'lgt1': None,
    'bat1': 'power:battery',
    'brk1': 'power:breaker',
}
# where people use them
BY_USE = {
    'low1': (-10, 51, -28),
    'frs2': (11, 59, -21),
    'set1': (-4, 59, -32),
    'set2': (19, 59, -21),
    'dft2': (19, 59, -19),
    'swt1': (5, 59, -29),
    'bcn3': (5, 61, -29),
    'bat1': (-6, 50, -29),
    'brk1': (-6, 50, -19),
    **{net: (x, 59, -32) for x, net in zip(range(-1, 4), ('sel1', 'lbl1', 'sgn1', 'ten1', 'one1'))},
}


def ends(cable):
    pin = cable
    return [
        (x0 - row.split().index(pin), y, z)
        for y, zi, zo, x0, a, b in ROWS.values()
        for row, z in ((a, zi), (b, zo))
        if pin in row.split()
    ] + ([BY_USE[cable]] if cable in BY_USE else [])


CABLES = {c: (part, ends(c)) for c, part in PARTS.items()}  # and its ends: a cover plate each
CABLES['lgt1'][1].extend([(4, 58, -32), (4, 60, -32)])  # the house light's, both on the back wall
CABLES['bcn3'][1].append((7, 61, -23))  # the one in the deck, for the light itself


class HutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        shutil.copyfile(SITE, cls.tmp / 'hut.json')
        cls.r = Room(cls.tmp, ROOT / 'mods', log=lambda *a: None)
        cls.r.open('hut')
        cls.load()
        cls.board = cls.r.mods.mods['circuits'].circuits
        cls.pw = cls.r.mods.mods['power'].power
        cls.tick()
        cls.dead = not cls.board.mains.on()
        cls.electricity()
        cls.tick()

    @classmethod
    def electricity(cls):
        """What Lab 1 starts with: coal in the generator."""
        cls.r.set_box((5, 50, -28), [{'item': 'coal', 'count': 24}])

    @classmethod
    def load(cls):
        for cx in range(-7, 7):
            for cz in range(-5, 5):
                cls.r.world.chunk(cx, cz)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    @classmethod
    def tick(cls, n=30):
        for _ in range(n):
            cls.r.tick()
            # with nobody there, the world has just been put away
            if cls.r.world.tick_count % 200 == 0:
                cls.load()

    def name(self, *p):
        return self.r.world.block_name(*p)

    def net(self, p):
        return self.board.built['conduit_net'][p]

    def plates(self, p):
        return {side: name for side, (name, _) in self.r.world.conduits[p]['p'].items()}

    def top(self, x, z):
        return next(y for y in range(70, 40, -1) if self.name(x, y, z) in ('grass', 'dirt', 'gravel', 'cobblestone'))

    def put(self, p, name, meta=0):
        self.r.world.set_block(*p, self.r.registry.B[name], meta)

    def lay(self, cells, name='power:wire', meta=0):
        """Put blocks down one after another, as a player does."""
        w = self.r.world

        class P:
            id = 99
            name = 'Ada'

        w.cause, w.actor = 'player', P
        for p in cells:
            self.assertIn(self.name(*p), ('air', 'tall_grass', 'clover', 'daisy'), p)
            w.set_block(*p, self.r.registry.B[name], meta)
        w.cause, w.actor = 'script', None

    def way(self, a, b):
        """The shortest way for cable over the ground from a to b, both on it: a step at most a block high at a time."""
        name = self.name
        reg = self.r.registry
        blk = lambda p: reg.blocks[self.r.world.get_block(*p)]
        lies = lambda p: (
            (name(*p) == 'air' or name(*p).startswith('power:cable') or blk(p).cross)
            and blk((p[0], p[1] - 1, p[2])).opaque
        )
        back, todo = {a: None}, [a]
        self.assertTrue(lies(a) and lies(b), (a, b, name(*a), name(*b)))
        for p in todo:
            if p == b:
                break
            x, y, z = p
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (0, 1, -1):
                    q = (x + dx, y + dy, z + dz)
                    if (
                        q in back
                        or not lies(q)
                        or dy == 1
                        and blk((x, y + 1, z)).opaque
                        or dy == -1
                        and blk((x + dx, y, z + dz)).opaque
                    ):
                        continue
                    back[q] = p
                    todo.append(q)
        path = [b]
        while back[path[-1]]:
            path.append(back[path[-1]])
        return path[::-1]

    def cable(self, lab):
        """What each of the outdoor labs starts with: cable from the outlet on the house to the one at the place to
        build in. Returns the way it goes.
        """
        self.load()
        out, post = SUPPLY[lab]
        path = self.way(out, post)
        for p in path:
            self.put(p, 'power:cable')
        return path

    def test_the_electricity(self):
        """All that's missing is coal. Then the house has power, with an outlet outside at the front and one at the
        back; the places outdoors have it once there's cable to them.
        """
        self.assertTrue(self.dead)
        self.assertTrue(self.board.mains.on())
        net = self.pw['grid']['mains']
        self.assertEqual([len(net[k]) for k in ('generator', 'battery', 'breaker', 'panel')], [1, 1, 1, 0])
        outlets = {p for p, v in self.r.world.conduits.items() if v.get('w') and v['p']}
        self.assertEqual(len(outlets), 15)
        mine = outlets & set(net['inside'])
        self.assertEqual(
            mine, {(2, 50, -29), (2, 58, -32), (-5, 58, -30), (3, 58, -20), (-2, 62, -20), (-5, 58, -32), (5, 58, -20)}
        )
        self.assertLessEqual(mine, self.r.world.lit)
        self.assertIn((5, 58, -25), net['inside'], 'and the computer')
        chest = [i for i in self.r.world.boxes['8,50,-26'] if i]
        self.assertLessEqual({'coal', 'power:cable'}, {i['item'] for i in chest})
        self.assertGreater(sum(i['count'] for i in chest if i['item'] == 'power:cable'), 150)
        for lab, (y, zi, _, x0, _, _) in ROWS.items():
            at = (x0 + 1, y, zi)
            self.assertIn(at, outlets, lab)
            if lab == 'waterctl':
                continue
            self.assertNotIn(at, self.r.world.lit)
            path = self.cable(lab)
            self.tick(12)
            self.assertIn(at, self.r.world.lit, lab)
            self.assertIs(self.pw['grid']['net_of'][at], self.pw['grid']['mains'])
            self.assertLess(len(path), 34, (lab, len(path)))
            self.load()
            for p in path:
                self.put(p, 'air')
            self.tick(12)
            self.assertNotIn(at, self.r.world.lit)

    def test_the_breaker_and_the_battery(self):
        """The lever cuts the generator off, and the house goes on with the battery; so does a 1 on brk1. bat1 says
        how full the battery is.
        """
        w, pw = self.r.world, self.pw
        brk = 6, 50, -28
        names = lambda: (self.name(*brk), len(pw['grid']['mains']['generator']))
        use = w.reg.blocks[w.reg.B['power:breaker']].on_use
        self.assertEqual(names(), ('power:breaker_on', 1))
        use(w, *brk)
        self.tick(12)
        self.assertEqual(names(), ('power:breaker', 0))
        had = pw['stored']().get('7,50,-28', 0)
        pw['stored']()['7,50,-28'] = pw['BATTERY'] / 2
        self.tick(pw['LOOK'])
        self.assertTrue(self.board.mains.on())
        level = lambda: self.board.sim.read(self.net((-6, 50, -29)))[0]
        self.assertEqual(level(), 4)
        pw['stored']()['7,50,-28'] = 0
        self.tick(pw['LOOK'])
        self.assertEqual(level(), 0)
        self.assertFalse(self.board.mains.on())
        use(w, *brk)
        self.tick(12)
        self.assertEqual(names(), ('power:breaker_on', 1))
        self.put((-6, 50, -20), 'circuits:switch_on', 2)
        self.tick(12)
        self.assertEqual(names(), ('power:breaker', 0))
        self.put((-6, 50, -20), 'air')
        self.tick(12)
        self.assertEqual(names(), ('power:breaker_on', 1))
        pw['stored']()['7,50,-28'] = had

    def test_the_battery_controller(self):
        """Lab 2: powerctl beside waterctl, in line with its plates, with power through waterctl. It cuts the
        generator off while the battery has 3 bars or more, and that saves coal.
        """
        import sys

        w, B, pw = self.r.world, self.r.registry.B, self.pw
        data = self.r.mods.mods['circuits'].data
        placed = []
        mid = (N + S) // 2
        box = [dict(s) if s else None for s in w.boxes['5,50,-28']]
        had = dict(pw['stored']()), dict(pw['left']())
        parts = [
            {'k': 'src', 'o': [0], 'p': {'w': 3}},
            {'k': 'split', 'i': [0], 'o': [1, 2, 3], 'p': {'n': 3}},
            {'k': 'and', 'i': [2, 3], 'o': [4]},
            {'k': 'or', 'i': [1, 4], 'o': [5]},
        ]
        net = {
            'nets': 6,
            'parts': parts,
            'inputs': [{'name': 'bat1', 'w': 3, 'part': 0}],
            'outputs': [{'name': 'brk1', 'w': 1, 'net': 5}],
        }
        tb = sys.modules['blocklab_mod_circuits.testbenches']
        ok, said = tb.run(
            self.r.mods.benches['lab2_power'], lambda: sys.modules['blocklab_mod_circuits.sim'].ChipInstance(net, None)
        )
        self.assertTrue(ok, said)
        ins, outs = ROWS['waterctl'][4].split(), ROWS['waterctl'][5].split()
        water = {
            'nets': 1,
            'parts': [{'k': 'src', 'o': [0], 'p': {'w': 1}}] * len(ins) + [{'k': 'not', 'i': [0], 'o': [-1]}],
            'inputs': [{'name': p, 'w': 1, 'part': i} for i, p in enumerate(ins)],
            'outputs': [{'name': p, 'w': 1, 'net': 0} for p in outs],
        }

        def lay(p, name, meta):
            self.assertEqual(self.name(*p), 'air', p)
            w.set_block(*p, B[name], meta)
            placed.append(p)

        data.setdefault('chips', {}).update(waterctl={'netlist': water}, powerctl={'netlist': net})
        data.setdefault('chipAt', {}).update(
            {f'1,50,{mid}': {'name': 'waterctl', 'f': 2, 'n': 7}, f'-6,50,{mid}': {'name': 'powerctl', 'f': 2, 'n': 1}}
        )
        for i in range(7):
            lay((1 - i, 50, mid), 'circuits:chip', 2 | i << 2)
        lay((-6, 50, mid), 'circuits:chip', 2)
        for line, what in (
            ([(-6, 50, z) for z in [*range(N + 1, mid), *range(mid + 1, S)]], None),
            ([(2, 50, z) for z in range(N + 1, mid + 1)], 'power:cable'),
        ):
            self.lay(line, *([what] if what else []))
            placed.extend(line)
        self.board.dirty = True
        self.tick(12)
        try:
            closed = lambda: self.name(6, 50, -28) == 'power:breaker_on'
            bat = '7,50,-28'
            for f, joined in ((0.2, True), (0.5, False), (0.3, True), (1, False), (0, True)):
                pw['stored']()[bat] = f * pw['BATTERY']
                self.tick(pw['LOOK'] + 5)
                self.assertEqual(closed(), joined, f)
            coal = lambda: pw['energy_at']((5, 50, -28))
            w.boxes['5,50,-28'][:] = [{'item': 'coal', 'count': 20}]
            pw['left']()['5,50,-28'] = 0
            p = self.r.join('Ada', lambda m: None)
            pw['stored']()[bat] = 0.34 * pw['BATTERY']
            on = 0
            for _ in range(200):
                self.tick(20)
                on += self.name(5, 50, -28) == 'power:generator_on'
            # the fire is out most of the time
            self.r.leave(p)
            self.assertGreater(pw['stored']()[bat], 0.3 * pw['BATTERY'])
            self.assertLess(on, 40)
        finally:
            for q in placed:
                w.set_block(*q, 0, 0)
            data['chips'].clear()
            data['chipAt'].clear()
            w.boxes['5,50,-28'][:] = box
            pw['stored']().update(had[0])
            pw['left']().update(had[1])
            self.board.dirty = True
            self.tick(pw['LOOK'] + 5)

    def test_the_machines_go_dark_without_power(self):
        """The browser is told when the house's electricity comes and goes, and whoever arrives is told how it is."""
        got = []
        p = self.r.join('Ada', got.append)
        said = lambda: [m['data'] for m in got if isinstance(m, dict) and m.get('type') == 'mains']
        try:
            self.assertEqual(said(), [True])
            box = self.r.world.boxes['5,50,-28']
            self.pw['stored']()['7,50,-28'] = 0
            self.pw['left']()['5,50,-28'] = 0
            self.r.set_box((5, 50, -28), [None])
            self.tick(10)
            self.assertEqual(said(), [True, False])
            self.r.set_box((5, 50, -28), box)
            self.tick(10)
            self.assertEqual(said(), [True, False, True])
        finally:
            self.r.set_box((5, 50, -28), box)
            self.r.leave(p)
            self.tick(10)

    def test_the_house_light(self):
        """Lab 1: the light on its plate comes on when its switch is on and it's dark; with nobody turning it on, it
        uses nothing.
        """
        w = self.r.world
        was = self.r.day_time
        put = lambda p, n, m=0: self.lay([p], n, m)
        spots = [
            (4, 60, -31),
            (3, 58, -31),
            (4, 58, -31),
            (3, 58, -30),
            (4, 58, -30),
            (3, 58, -29),
            (3, 58, -28),
            (4, 58, -29),
            (2, 58, -31),
            (2, 58, -30),
            (2, 58, -29),
        ]
        for p in spots:
            self.assertEqual(self.name(*p), 'air', p)
        put((4, 60, -31), 'power:light', 1 << 2)
        put((3, 58, -30), 'power:and')
        put((3, 58, -29), 'power:not')
        put((3, 58, -28), 'power:daylight')
        put((4, 58, -29), 'circuits:switch_on')
        self.lay([(3, 58, -31), (4, 58, -31)])
        self.lay([(2, 58, -31), (2, 58, -30), (2, 58, -29)], 'power:cable')
        try:
            for day, on in ((0.2, False), (0.7, True)):
                self.r.day_time = day
                self.tick(12)
                self.assertEqual(self.name(4, 60, -31), 'power:light_on' if on else 'power:light')
                self.assertEqual(self.pw['grid']['mains']['users'] != [], True)
            w.set_block(4, 58, -29, self.r.registry.B['circuits:switch'], 0)
            self.tick(12)
            self.assertEqual(self.name(4, 60, -31), 'power:light')
        finally:
            self.r.day_time = was
            for p in spots:
                w.set_block(*p, 0, 0)
            self.tick(12)

    def test_cables(self):
        b = self.board.built
        seen = {}
        self.assertEqual([c['pos'] for c in b['comps'] if c['family'] == 'chip'], [])
        parts = {}
        for c in b['comps']:
            s = self.board.sim
            ports = {n for n in (*s.ins[c['part']], *s.outs[c['part']]) if n >= 0}
            parts.setdefault(c['family'], set()).update(ports)
        for cable, (part, ends) in CABLES.items():
            for p in ends:
                self.assertEqual(list(self.plates(p).values()), [cable], p)
                side = next(iter(self.plates(p)))
                self.assertTrue(self.r.world.conduits[p]['o'] >> side & 1, (cable, p))
            ids = {self.net(p) for p in ends}
            self.assertEqual(len(ids), 1, f'{cable} is in pieces')
            if part:
                self.assertLessEqual(ids, parts.get(part, set()), f'{cable} does not reach its {part}')
            self.assertNotIn(ids.copy().pop(), seen, f'{cable} touches {seen.get(min(ids))}')
            seen[ids.pop()] = cable
        self.assertFalse(any(self.board.sim.conflict))

    def test_the_weather_goes_on_its_own_way(self):
        """Every kind of weather leads to another; whatever falls counts as rain; and it falls as snow while it's
        below zero outside.
        """
        from blocklab.room import WEATHER_NEXT, WEATHER_TIMES

        self.assertEqual(
            (set(WEATHER_NEXT), {k for n in WEATHER_NEXT.values() for k in n}), (set(WEATHER_TIMES), set(WEATHER_TIMES))
        )
        o = self.r.mods.mods['outpost'].outpost
        forced = o['state']()['forced']
        for t, cold in ((-3, True), (4, False)):
            forced['otemp'] = t
            self.assertEqual(self.r.is_cold(), cold)
        forced.pop('otemp')
        before = self.r.weather
        for w in WEATHER_TIMES:
            self.r.set_weather(w)
            self.assertEqual(self.r.weather, w)
        self.r.weather_left = 0
        self.r.world.settings['weather'] = True
        self.tick(1)
        self.assertIn(self.r.weather, WEATHER_NEXT['storm'])
        self.r.set_weather(before)

    def test_there_is_room_to_build(self):
        """The floor between the plates is clear and level, wall to wall: big enough for the gates themselves, and not
        only for the finished chip.
        """
        for lab, xs in (
            ('waterctl', range(-6, 3)),
            ('station', range(-7, 10)),
            ('heatctl', range(23, 35)),
            ('sos', range(-26, -14)),
            ('fisher', range(-29, -14)),
        ):
            y, zi, zo = ROWS[lab][:3]
            for x in xs:
                for z in range(zi + 1, zo):
                    # the ladder's foot, past the end of what drives anything
                    if lab == 'waterctl' and x == 2 and z >= -21:
                        continue
                    self.assertTrue(
                        (self.name(x, y, z) == 'air' or self.r.registry.cross[self.r.world.get_block(x, y, z)])
                        and self.name(x, y - 1, z) != 'air',
                        (lab, x, y, z, self.name(x, y, z)),
                    )

    def test_every_controller_can_be_wired(self):
        """Each lab's chip in the middle of its place, and a straight line of wire from every plate to its pin, side
        by side, and power from the outlet: there's room, and every pin gets its own cable.
        """
        w, B = self.r.world, self.r.registry.B
        data = self.r.mods.mods['circuits'].data
        placed = []

        def lay(p, name, meta=0):
            self.assertIn(self.name(*p), ('air', 'tall_grass', 'clover', 'daisy'), p)
            w.set_block(*p, B[name], meta)
            placed.append(p)

        for chip, (y, zi, zo, x0, ins, outs) in ROWS.items():
            ins, outs = ins.split(), outs.split()
            n = max(len(ins), len(outs))
            mid = (zi + zo) // 2
            data.setdefault('chips', {})[chip] = {
                'netlist': {
                    'nets': 1,
                    'parts': [{'k': 'src', 'o': [0], 'p': {'w': 1}}] * len(ins) + [{'k': 'not', 'i': [0], 'o': [-1]}],
                    'inputs': [{'name': p, 'w': 1, 'part': i} for i, p in enumerate(ins)],
                    'outputs': [{'name': p, 'w': 1, 'net': 0} for p in outs],
                }
            }
            data.setdefault('chipAt', {})[f'{x0},{y},{mid}'] = {'name': chip, 'f': 2, 'n': n}
            for i in range(n):
                lay((x0 - i, y, mid), 'circuits:chip', 2 | i << 2)
            for pins, zs in ((ins, range(zi + 1, mid)), (outs, range(mid + 1, zo))):
                for i, p in enumerate(pins):
                    if p not in BY_HAND:
                        self.lay([(x0 - i, y, z) for z in zs])
                        placed.extend((x0 - i, y, z) for z in zs)
            line = [(x0 + 1, y, z) for z in range(zi + 1, mid + 1)]
            self.lay(line, 'power:cable')
            placed.extend(line)
            if chip in SUPPLY:
                placed.extend(self.cable(chip))
        self.board.dirty = True
        self.tick(12)
        b = self.board.built
        found = {c['p']['name']: c for c in b['comps'] if c['family'] == 'chip'}
        self.assertEqual(set(found), set(ROWS), b['problems'])
        for chip, (y, zi, zo, x0, ins, outs) in ROWS.items():
            part = b['parts'][found[chip]['part']]
            self.assertNotIn(found[chip]['part'], self.board.sim.dead, chip)
            self.assertIs(self.pw['grid']['net_of'][(x0, y, (zi + zo) // 2)], self.pw['grid']['mains'])
            for pins, nets, z in ((ins.split(), part['i'], zi), (outs.split(), part['o'], zo)):
                for i, p in enumerate(pins):
                    if p not in BY_HAND:
                        self.assertEqual(nets[i], self.net((x0 - i, y, z)), (chip, p))
        self.load()
        for p in placed:
            w.set_block(*p, 0, 0)
        data['chips'].clear()
        data['chipAt'].clear()
        self.board.dirty = True
        self.tick(4)

    def test_the_beacon_on_the_deck(self):
        """Lab 1: the switch on its plate, a wire from it up to the light's, and the light on the plate in the deck.
        Lab 5: that wire out, and each is on its own cable.
        """
        w, B = self.r.world, self.r.registry.B
        hole = [(4, 59, -29), (4, 60, -29), (4, 61, -29), (7, 62, -23)]
        for p in hole:
            self.assertEqual(self.name(*p), 'air', p)
        self.lay(hole[1:-1], meta=1 << 2)
        w.set_block(*hole[-1], B['outpost:beacon'], 0)
        w.set_block(*hole[0], B['circuits:switch_on'], 2 << 2)

        def tick():
            for _ in range(8):
                self.r.tick()

        tick()
        self.assertEqual(self.name(*hole[-1]), 'outpost:beacon_on')
        w.set_block(*hole[1], 0, 0)
        tick()
        self.assertEqual(self.name(*hole[-1]), 'outpost:beacon')
        net = self.board.built['wire_net']
        self.assertEqual(net[hole[2]], self.net(CABLES['bcn3'][1][0]))
        self.assertNotEqual(self.net((5, 59, -29)), net[hole[2]])
        self.assertEqual(self.board.sim.read(self.net(CABLES['swt1'][1][0]))[0], 1, 'the switch, at the lookout')
        for p in hole:
            w.set_block(*p, 0, 0)
        tick()

    def test_every_plate_has_its_name(self):
        """The same name at every end of its cable: three letters, and a number for where it is."""
        signs = self.r.world.signs
        for k, t in signs.items():
            self.assertIn(self.name(*map(int, k.split(','))), ('sign', 'name_plate', 'power:meter'), k)
        for cable, (_, ends) in CABLES.items():
            self.assertRegex(cable, '^[a-z]{3}[1-5]$')
        world = self.r.world
        self.assertEqual(
            sum(len(v['p']) for v in world.conduits.values() if not v.get('w')), sum(len(e) for _, e in CABLES.values())
        )
        for p, v in world.conduits.items():
            world.chunk(p[0] >> 4, p[2] >> 4)
            self.assertTrue(world.takes_conduit(world.get_block(*p)), (p, self.name(*p)))
        # inside, all of it: every side that's open leads on, or is where something plugs in
        for (x, y, z), v in world.conduits.items():
            for i, (a, b, c) in enumerate(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
                if v['o'] >> i & 1 and i not in v['p']:
                    q = (x + a, y + b, z + c)
                    self.assertTrue(
                        world.conduits.get(q, {'o': 0})['o'] >> (i ^ 1) & 1
                        or self.name(*q).startswith(('outpost:', 'circuits:', 'power:')),
                        ((x, y, z), i, self.name(*q)),
                    )
        for y, zi, zo, x0, ins, outs in ROWS.values():
            for pins in (ins.split(), outs.split()):
                self.assertEqual(pins, sorted(pins), "a chip's pins are in alphabetical order")

    def test_a_bare_end_says_what_it_is_for(self):
        self.assertIn('From: House tank (lvl1, 4 bits)', self.board.describe(CABLES['lvl1'][1][0]))
        self.assertTrue(any(l.startswith('To: Pump') for l in self.board.describe(CABLES['pmp1'][1][0])))

    def test_water(self):
        out = self.r.mods.mods['outpost'].outpost
        s = out['state']()
        t = out['tanks']
        house, garden, barrel = (lambda p=p: t.at(p) for p in ((-9, 50, -26), (15, 59, -31), (3, 58, -18)))
        self.assertEqual(
            (t.cap(house()), t.cap(garden()), t.cap(barrel()), t.level(house()), t.level(garden())),
            (128, 64, 64, 40, 16),
        )
        # a switch on the wall, on the cable's plate
        drive = lambda cable, v: self.put(
            next((x, y, z - 1) for x, y, z in CABLES[cable][1]), 'circuits:switch_on' if v else 'air', 12
        )
        t.fill(house(), 0)
        t.fill(garden(), 0)
        t.fill(barrel(), 24)
        s['grit'] = 0
        s['forced'].update(frozen=0, muddy=0, clogged=0, raining=0)
        try:
            for c in ('pmp1', 'vlv3', 'vlv1'):
                drive(c, 1)
            self.tick(60)
            self.assertEqual(self.name(-10, 50, -24), 'outpost:pipe_wet')
            self.assertEqual(self.name(4, 58, -18), 'outpost:pipe_wet')
            self.load()
            self.tick(100)
            self.assertGreater(t.level(house()), 0, out['flows']())
            self.assertEqual(t.level(garden()), 0)
            t.fill(barrel(), 24)
            drive('vlv1', 0)
            drive('vlv2', 1)
            self.load()
            self.tick(100)
            self.assertGreater(t.level(garden()), 0, out['flows']())
            drive('vlv3', 0)
            drive("vlv4", 1)
            [(self.load(), self.tick(20)) for _ in range(4)]
            self.load()
            self.tick(5)
            self.assertIn('Filtering lake water into the garden tank', out['flows']())
        finally:
            for c in ('pmp1', 'vlv3', 'vlv1', 'vlv2', 'vlv4'):
                drive(c, 0)
            self.tick(10)

    def test_beds_and_places(self):
        for x in (-3, -1, 1):
            self.assertEqual(
                (self.name(x, 62, -21), self.r.world.get_meta(x, 62, -21), self.r.world.get_meta(x, 62, -22)),
                (self.name(x, 62, -22), 10, 2),
            )
        s = self.r.mods.mods['outpost'].outpost['state']()
        s['forced']['otemp'] = -7
        self.tick(5)
        sim = self.board.sim
        read = lambda c: sim.read(self.net(CABLES[c][1][0]))[0]
        self.assertEqual(read('tmp3'), -7 & 31)
        self.assertNotEqual(read('tmp1'), -7 & 31)
        s['forced'].pop('otemp')

    def test_you_can_walk_from_the_door_to_the_jetty_and_down_to_the_robot(self):
        self.load()
        w = self.r.world
        reg = w.reg

        def open_(x, y, z):
            b = reg.blocks[w.get_block(x, y, z)]
            return (
                not w.get_block(x, y, z)
                or b.name in ('torch', 'lantern')
                or reg.cross[w.get_block(x, y, z)]
                or 'carpet' in b.name
            )

        solid = lambda x, y, z: w.get_block(x, y, z) and not open_(x, y, z) and self.name(x, y, z) != 'water'
        start = (0, 58, -19)
        todo, seen = [start], {start}
        while todo:
            x, y, z = todo.pop()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (0, 1, -1, -2, -3):
                    q = (x + dx, y + dy, z + dz)
                    if q in seen or not (-70 < q[0] < 70 and -60 < q[2] < 40):
                        continue
                    if not (open_(*q) and open_(q[0], q[1] + 1, q[2]) and solid(q[0], q[1] - 1, q[2])):
                        continue
                    if (
                        dy == 1
                        and not open_(x, y + 2, z)
                        or dy < 0
                        and not all(open_(q[0], h, q[2]) for h in range(q[1], y + 2))
                    ):
                        continue
                    seen.add(q)
                    todo.append(q)
        self.assertTrue((-20, 56, -7) in seen, 'the yard')
        self.assertTrue((25, 61, -26) in seen, 'the terrace')
        self.assertTrue((0, 59, -44) in seen, 'the weather station')
        self.assertTrue((-20, 62, -42) in seen, 'the lookout')
        self.assertTrue((9, 59, -20) in seen, 'the greenhouse door')
        self.assertTrue((27, next(y for y in range(60, 45, -1) if (27, y, -12) in seen), -12) in seen, 'into the cave')
        self.assertTrue((-19, 56, 11) in seen, 'the jetty')
        self.assertTrue((21, self.top(21, -12) + 1, -12) in seen, 'the way to the cave')
        self.assertEqual([self.name(8, 50, z) for z in (-25, -23)], ['furnace'] * 2)
        self.assertEqual((self.name(-4, 58, -26), self.name(6, 50, -20)), ('stove', 'crafting_table'))
        r = self.r.mods.data['outpost']['robot']['pos']
        self.assertTrue(
            any((r[0] + a, r[1], r[2] + b) in seen for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))), 'the robot'
        )

    def test_it_is_a_hut_to_get_through_a_winter_in(self):
        """Nothing soft but the beds, and shutters made as shutters."""
        w = self.r.world
        inside = [self.name(x, y, z) for x in range(-5, 6) for y in range(57, 66) for z in range(-33, -19)]
        for soft in ('carpet', 'armchair', 'picture', 'potted'):
            self.assertEqual([n for n in inside if soft in n], [])
        self.assertEqual(sum(n == 'log_stool' for n in inside), 2)
        shutters = [(self.name(x, y, -19), w.get_meta(x, y, -19)) for x in (-5, -2, 2, 5) for y in (59, 60)]
        self.assertEqual(shutters, [('mahogany_shutter', 0)] * 8)

    def test_the_roof_is_wood_with_ivy_on_part_of_it(self):
        w = self.r.world
        name = lambda x, y, z: w.reg.blocks[w.get_block(x, y, z)].name
        roof = [name(x, 67 - abs(x), z) for x in range(-9, 0) for z in range(-32, -19)]
        ivy = sum('_ivy' in n for n in roof)
        self.assertGreater(sum(n.startswith('walnut_stairs') for n in roof), 0.85 * len(roof))
        self.assertTrue(0.15 < ivy / len(roof) < 0.6, ivy)
        # and it comes off as shingles
        self.assertEqual(w.reg.blocks[w.reg.B['walnut_stairs_ivy']].drops[0][0], 'walnut_stairs')

    def test_the_way_out_to_the_deck_on_the_roof(self):
        """Along the loft, through the dormer's door and out: room to stand all the way, and something to stand on."""
        for x in range(-2, 8):
            for y in (62, 63):
                self.assertTrue(self.name(x, y, -23).endswith(('air', 'carpet', 'door')), (x, y))
            self.assertTrue(self.name(x, 61, -23).endswith(('planks', 'ladder')), x)

    def test_the_workshop(self):
        """Lab 1's printing and Lab 7's radio, as the books tell it: by number, on the bench as it stands."""
        got = []
        p = self.r.join('Ada', got.append)
        say = lambda text: self.r.handle(
            p, {'t': 'mod', 'mod': 'outpost', 'type': 'pcCmd', 'data': {'pos': '4,58,-25', 'text': text}}
        )
        lines = lambda: [
            t for m in got if isinstance(m, dict) and m.get('type') == 'pcLog' for t, _ in m['data']['lines']
        ]
        self.r.handle(p, {'t': 'use', 'at': [4, 58, -25]})
        say('dev')
        self.assertEqual(lines()[-4:], ['0  Disk drive', '1  Fabricator', '2  Chip tester', '3  empty'])
        self.r.handle(p, {'t': 'boxGet', 'at': [4, 59, -23]})
        self.assertFalse(any(self.r.world.boxes.get('4,59,-23') or []))
        shelf = self.r.world.boxes['5,60,-24']
        self.assertEqual(
            [(i['item'], i['count']) for i in shelf if i],
            [
                ('copper_ingot', 64),
                ('copper_ingot', 32),
                ('clay', 48),
                ('iron_ingot', 24),
                ('outpost:quartz', 12),
                ('glass', 6),
            ],
        )
        slots = [None] * 11
        slots[1] = dict(shelf[0])
        slots[0] = {'item': 'outpost:schematic_wire', 'count': 1}
        self.r.handle(p, {'t': 'boxSet', 'at': [4, 59, -23], 'slots': slots})
        say('dev -# 1 run')
        self.tick(42)
        self.assertEqual(lines()[-1], 'from dev 1  0010  done')
        self.assertEqual(self.r.world.boxes['4,59,-23'][10], {'item': 'power:wire', 'count': 8})
        self.r.handle(p, {'t': 'set', 'list': [[4, 59, -21, 'outpost:radio', 3]]})
        self.tick(25)
        self.assertEqual(self.name(4, 58, -21), 'outpost:serial_bus_on')
        link = self.r.mods.mods['outpost'].data['robot']['link']
        say(f'dev -# 3 link {link}')
        self.assertEqual(lines()[-1], f'The radio is on link {link}. It can hear the robot.')
        self.r.handle(p, {'t': 'set', 'list': [[4, 59, -21, 'air', 0]]})
        self.tick(25)
        self.r.leave(p)

    def test_the_front_door_opens_by_itself(self):
        got = []
        p = self.r.join('Ada', got.append)
        at = lambda z: (self.r.handle(p, {'t': 'move', 'p': [0.5, 58, z], 'yaw': 0, 'pitch': 0}), self.tick(2))
        open_ = lambda: [bool(self.r.world.get_meta(0, y, -20) & 4) for y in (58, 59)]
        at(-24)
        self.assertEqual(open_(), [False, False])
        for z in (-20.5, -19.5, -18.5):
            at(z)
            self.assertEqual(open_(), [True, True], z)
        at(-16)
        self.assertEqual(open_(), [True, True], 'it takes a moment')
        self.tick(20)
        self.assertEqual(open_(), [False, False])
        self.assertEqual(self.r.world.get_meta(0, 58, -19) & 4, 0)
        at(-18.5)
        self.assertEqual(open_(), [True, True])
        self.r.leave(p)
        self.assertEqual(open_(), [False, False], 'nobody left to stand on it')

    def test_the_greenhouse_waters_itself(self):
        """The channels fill from the garden tank and keep the beds wet; with the tank empty they run dry, and a pail
        in it starts them again.
        """
        rows = [(x, 59, z) for x in (13, 17) for z in range(-31, -21)] + [(14, 59, -31), (16, 59, -31)]
        o = self.r.mods.mods['outpost'].outpost
        look = lambda: {self.name(*p) for p in rows}
        self.tick(200)
        self.assertEqual(look(), {'outpost:channel_wet'})
        water = o['state']()['water']
        had = water['15,59,-31']
        self.assertGreater(had, 0)
        water['15,59,-31'] = 0
        self.tick(400)
        self.assertEqual(look(), {'outpost:channel'})
        water['15,59,-31'] = had
        self.tick(400)
        self.assertEqual(look(), {'outpost:channel_wet'})
        water['15,59,-31'] = 16
        self.assertEqual(
            sum(self.name(x, 58, z).startswith('farmland') for x in (12, 14, 16, 18) for z in range(-31, -21)), 36
        )

    def test_the_map(self):
        """A map in the house says where everything is, so there are no signs outside."""
        self.assertEqual({self.name(4, y, z) for y in (59, 60) for z in (-28, -27, -26)}, {'wall_map'})
        self.assertFalse(self.r.world.signs)
        # as wide for its height as the space on the wall
        m = self.r.world.settings['map']
        x0, z0, x1, z1 = m['area']
        self.assertEqual((x1 - x0) * 2, (z1 - z0) * 3)
        for name, x, z, *_ in m['places']:
            self.assertTrue(x0 < x < x1 and z0 < z < z1, name)
        self.assertTrue(
            {'House', 'Greenhouse', 'Weather Station', 'Terrace', 'Lookout', 'Yard', 'Cave', 'Lake'}
            <= {p[0] for p in m['places']}
        )

    def test_nothing_hangs_in_the_air(self):
        """Every tree stands on the ground, and every leaf is joined, side by side, to a tree or a bush. Clearing the
        land used to leave bits behind.
        """
        w = self.r.world
        kind = {
            b.id: 'leaf'
            if b.name.endswith('leaves')
            else 'log'
            if b.name.endswith('_log') or b.name == 'log'
            else 'plant'
            if b.cross and b.name not in ('vine', 'lily_pad', 'cattail')
            else 'solid'
            if w.reg.solid[b.id]
            else ''
            for b in w.reg.blocks
            if b
        }
        cells = {}
        for cx in range(-4, 4):
            for cz in range(-4, 3):
                d = w.chunk(cx, cz).data
                for i in range(40 * 256, 120 * 256):
                    k = kind.get(int(d[i]), '')
                    if k:
                        cells[cx * 16 + (i & 15), i >> 8, cz * 16 + (i >> 4 & 15)] = k
        six = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
        near = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if a or b or c]
        at = lambda c, d: cells.get((c[0] + d[0], c[1] + d[1], c[2] + d[2]))
        todo = [
            c
            for c, k in cells.items()
            if k in ('log', 'leaf')
            and (
                c[0] in (-64, 63)
                or c[2] in (-64, 47)
                or (any(at(c, d) == 'solid' for d in six) if k == 'log' else at(c, (0, -1, 0)) == 'solid')
            )
        ]
        held = set(todo)
        while todo:
            c = todo.pop()
            for d in near:
                q = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
                if (
                    q not in held
                    and cells.get(q) in ('log', 'leaf')
                    and (sum(map(abs, d)) == 1 or cells[c] == cells[q] == 'log')
                ):
                    held.add(q)
                    todo.append(q)
        self.assertEqual([c for c, k in cells.items() if k in ('log', 'leaf') and c not in held], [])
        self.assertEqual([c for c, k in cells.items() if k == 'plant' and not at(c, (0, -1, 0))], [])
        self.assertEqual(
            [c for c, k in cells.items() if k == 'log' and at(c, (0, 1, 0)) == 'log' and at(c, (0, -1, 0)) == 'plant'],
            [],
            'no trunk stands on a plant',
        )

    def test_what_the_labs_need_is_there(self):
        self.load()
        w = self.r.world
        found = {}
        for (cx, cz), ch in w.chunks.items():
            for y in range(4, 80):
                for i in range(256):
                    b = ch.data[i + y * 256]
                    if b:
                        found[w.reg.blocks[b].name] = found.get(w.reg.blocks[b].name, 0) + 1
        for n in ('fabricator', 'computer', 'screen', 'keyboard', 'robot', 'intake', 'filter', 'pump'):
            self.assertEqual(found.get(f'outpost:{n}'), 1, n)
        self.assertEqual([self.name(-5, 60, z) for z in (-23, -22, -21)], ['bookshelf'] * 3)
        self.assertEqual(sorted(self.r.books.data['cases']), [[-5, 60, z] for z in (-23, -22, -21)])
        self.assertEqual(
            [n for n in found if n == 'torch' or n.endswith('lantern')], [], 'light is something you carry here'
        )
        self.assertEqual(w.settings['torchMinutes'], 5)
        self.assertEqual(
            [self.name(2, y, -21) for y in range(50, 62)], ['ladder'] * 7 + ['mahogany_trapdoor'] + ['ladder'] * 4
        )
        self.assertEqual(w.get_meta(2, 57, -21) & 12, 8, 'shut, level with the floor')
        self.assertEqual(found.get('name_plate', 0), 0)
        self.assertEqual((found.get('sign', 0), w.signs), (0, {}))
        self.assertGreater(sum(v for k, v in found.items() if k.endswith('leaves')), 15000)
        chest = {i['item'] for i in w.boxes['2,58,-19']}
        self.assertEqual(self.name(2, 58, -19), 'spruce_chest')
        self.assertLessEqual({'outpost:beacon', 'iron_axe', 'iron_pickaxe', 'iron_shovel', 'pliers', 'torch'}, chest)
        self.assertLessEqual({'ration', 'flask_clean'}, {i['item'] for i in w.boxes['-4,58,-28']})
        self.assertLessEqual(len(w.boxes['2,58,-19']), 27)
        self.assertIn('torch', chest)
        self.assertLessEqual({i for i in chest if ':' not in i}, set(w.reg.items))
        self.assertEqual(
            [self.name(4, 59, z) for z in (-24, -23, -22, -21)],
            ['outpost:disk_drive', 'outpost:fabricator', 'circuits:tester', 'air'],
        )
        self.assertEqual(
            [self.name(4, 58, z) for z in (-25, -24, -21)],
            ['outpost:computer', 'outpost:serial_bus_on', 'outpost:serial_bus'],
        )
        self.assertEqual(self.name(3, 59, -25), 'outpost:keyboard')
        self.assertEqual(
            [
                self.name(*p)
                for p in (
                    (4, 58, -25),
                    (4, 59, -25),
                    (-4, 58, -27),
                    (-4, 58, -26),
                    (-4, 58, -24),
                    (0, 58, -21),
                    (0, 58, -19),
                )
            ],
            [
                'outpost:computer',
                'outpost:screen',
                'kitchen_counter',
                'stove',
                'oven',
                'pressure_plate',
                'pressure_plate',
            ],
        )
        plans = {i['item'] for z in (-23, -22, -21) for i in w.boxes[f'5,60,{z}']}
        self.assertEqual([s['item'] for s in w.boxes['5,60,-25']].count('outpost:disk'), 4)
        self.assertTrue({'outpost:schematic_and', 'outpost:schematic_chipper', 'outpost:schematic_wire'} <= plans)
        self.assertLessEqual({i['item'] for i in w.boxes['-5,60,-27']}, set(w.reg.items))
        x, y, z = (int(v // 1) for v in w.spawn_point())
        self.assertEqual(
            (
                self.name(x, y, z) in ('air', 'tall_grass', 'fern', 'shrub'),
                self.name(x, y + 1, z),
                self.name(x, y - 1, z) != 'air',
            ),
            (True, 'air', True),
            (x, y, z),
        )
        self.assertEqual(w.settings['land'], 'wilds')
        self.assertGreater(
            sum(w.get_block(-8 + i, 19, -14 + k) == 0 for i in range(-6, 7) for k in range(-6, 7)),
            150,
            'the big cave is still under it',
        )


if __name__ == '__main__':
    unittest.main()
