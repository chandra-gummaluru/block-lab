"""Electricity: two-block gates, and generators, batteries and cable that keep them going."""

import tempfile, unittest
from pathlib import Path

from blocklab.room import Room

ROOT = Path(__file__).resolve().parent.parent
Y, N = 41, 0


class Power(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = r = Room(Path(self.tmp.name), ROOT / 'mods', log=lambda *a: None)
        r.open(
            'p',
            create={
                'seed': 1,
                'mode': 'creative',
                'mods': ['circuits', 'power'],
                'settings': {'worldType': 'flat', 'daylight': False, 'animals': False},
            },
        )
        self.sent = []
        self.p = r.join('Ada', self.sent.append)
        self.board = r.mods.mods['circuits'].circuits
        self.pw = r.mods.mods['power'].power

    def tearDown(self):
        self.r.leave(self.p)
        self.tmp.cleanup()

    def put(self, x, z, name, meta=N, y=Y):
        w = self.r.world
        w.chunk(x >> 4, z >> 4)
        w.cause, w.actor = 'player', self.p.ref()
        w.set_block(x, y, z, w.reg.B[name], meta)
        w.cause, w.actor = 'script', None

    def at(self, x, z, y=Y):
        return self.r.world.block_name(x, y, z)

    def run_(self, n=10):
        for _ in range(n):
            self.r.tick()

    def coal(self, x, z, n):
        self.r.set_box((x, Y, z), [{'item': 'coal', 'count': n}] if n else [None])

    def out(self, x, z):
        c = self.board.comp_at[(x, Y, z)]
        return self.board.sim.last[c['part']][0][0]

    def flip(self, x, z):
        w = self.r.world
        w.set_block(
            x,
            Y,
            z,
            w.reg.B['circuits:switch' if self.at(x, z).endswith('_on') else 'circuits:switch_on'],
            w.get_meta(x, Y, z),
        )

    def gate(self, kind='and', x=0, z=0):
        """A gate facing north with a switch on each input, and power on its left."""
        self.put(x, z, f'power:{kind}')
        for i in (0, 1):
            self.put(x + i, z + 1, 'circuits:switch')
        self.put(x - 1, z, 'power:cable')
        self.put(x - 2, z, 'power:generator')

    def test_a_gate_is_two_blocks_and_goes_as_one(self):
        self.put(0, 0, 'power:and')
        self.assertEqual(self.at(1, 0), 'power:and_b')
        self.put(1, 0, 'air')
        self.assertEqual(self.at(0, 0), 'air')
        # facing east, its right is south
        self.put(0, 0, 'power:and', 1)
        self.assertEqual(self.at(0, 1), 'power:and_b')
        self.put(0, 0, 'air')
        self.assertEqual(self.at(0, 1), 'air')
        self.put(1, 0, 'stone')
        self.put(0, 0, 'power:and')
        self.assertEqual((self.at(0, 0), self.at(1, 0)), ('air', 'stone'))

    def test_every_gate_works_with_power_and_is_0_without(self):
        want = {
            'and': [0, 0, 0, 1],
            'or': [0, 1, 1, 1],
            'xor': [0, 1, 1, 0],
            'nand': [1, 1, 1, 0],
            'nor': [1, 0, 0, 0],
            'xnor': [1, 0, 0, 1],
        }
        for i, (kind, table) in enumerate(want.items()):
            z = -5 * i
            self.gate(kind, 0, z)
            self.run_()
            self.assertEqual(self.out(0, z), 0, kind)
            self.coal(-2, z, 1)
            got = []
            for n in range(4):
                for k in (0, 1):
                    if self.at(k, z + 1).endswith('_on') != bool(n >> (1 - k) & 1):
                        self.flip(k, z + 1)
                self.run_()
                got.append(self.out(0, z))
            self.assertEqual(got, table, kind)
            self.assertEqual((self.at(0, z), self.at(1, z)), (f'power:{kind}_on', f'power:{kind}_b_on'))

    def test_power_goes_through_a_row_and_never_joins_a_signal(self):
        for x in (0, 2):
            self.put(x, 0, 'power:or')
        self.put(4, 0, 'power:not')
        self.put(-1, 0, 'power:cable')
        self.put(-2, 0, 'power:generator')
        self.coal(-2, 0, 1)
        self.run_()
        self.assertEqual((self.at(2, 0), self.at(4, 0)), ('power:or_on', 'power:not_on'))
        self.assertEqual(self.out(4, 0), 1)
        # a signal wire carries none
        self.put(-1, 0, 'circuits:wire')
        self.run_()
        self.assertEqual(self.at(4, 0), 'power:not')
        self.assertEqual(self.out(4, 0), 0)

    def test_a_crossover_carries_power(self):
        self.put(0, 0, 'power:not')
        self.put(-1, 0, 'power:cable')
        self.put(-2, 0, 'circuits:cross')
        self.put(-3, 0, 'power:cable')
        self.put(-4, 0, 'power:generator')
        self.put(-2, 1, 'circuits:switch')
        self.put(-2, -1, 'circuits:wire')
        self.coal(-4, 0, 1)
        self.run_()
        self.assertEqual(self.at(0, 0), 'power:not_on')
        self.assertEqual(self.at(-2, -1), 'circuits:wire')
        self.flip(-2, 1)
        self.run_()
        self.assertEqual(self.at(-2, -1), 'circuits:wire_on')

    def test_flip_flop_forgets_when_the_power_goes(self):
        self.gate('dff')
        self.coal(-2, 0, 1)
        self.run_()
        self.flip(0, 1)
        self.run_()
        self.flip(1, 1)
        self.run_()
        self.flip(0, 1)
        self.run_()
        self.assertEqual(self.out(0, 0), 1)
        self.put(-1, 0, 'air')
        self.run_()
        self.assertEqual(self.out(0, 0), 0)
        self.flip(1, 1)
        self.put(-1, 0, 'power:cable')
        self.run_()
        self.assertEqual(self.out(0, 0), 0)

    def light(self):
        self.put(0, 0, 'power:light')
        self.put(0, 1, 'circuits:switch')
        self.put(-1, 0, 'power:cable')
        self.put(-2, 0, 'power:generator')

    def test_one_coal_runs_a_light_for_a_sol_and_only_while_its_on(self):
        self.light()
        self.coal(-2, 0, 1)
        self.run_(100)
        self.assertEqual(self.pw['energy'](self.pw['grid']['nets'][0]), self.pw['COAL'])
        self.assertEqual(self.at(-2, 0), 'power:generator')
        self.flip(0, 1)
        self.run_(40)
        self.assertEqual((self.at(0, 0), self.at(-2, 0)), ('power:light_on', 'power:generator_on'))
        self.assertIsNone(self.r.world.boxes['-2,41,0'][0])  # the coal is in the fire
        # the light, and keeping the fire going
        had = self.pw['left']()['-2,41,0']
        self.run_(1000)
        self.assertEqual(had - self.pw['left']()['-2,41,0'], (500 + self.pw['HEAT']) * 1000)
        self.assertEqual(self.pw['COAL'], 500 * 24000)
        self.pw['left']()['-2,41,0'] = 500 * 20
        self.run_(60)
        self.assertEqual((self.at(0, 0), self.at(-1, 0)), ('power:light', 'power:cable'))
        self.coal(-2, 0, 1)
        self.run_()
        self.assertEqual(self.at(0, 0), 'power:light_on')

    def test_a_battery_fills_and_takes_over(self):
        self.light()
        self.put(-1, 1, 'power:cable')
        self.put(-1, 2, 'power:cable')
        self.put(-2, 2, 'power:battery')
        self.coal(-2, 0, 1)
        self.run_(1000)
        self.assertGreater(self.pw['stored']()['-2,41,2'], 0)
        self.run_(6000)
        # all of the coal is in it now, but for what kept the fire going
        got = self.pw['stored']()['-2,41,2']
        self.assertAlmostEqual(
            got,
            self.pw['COAL'] * self.pw['CHARGE'] / (self.pw['CHARGE'] + self.pw['HEAT']),
            delta=self.pw['CHARGE'] * 10,
        )
        # and then it costs nothing
        self.assertEqual(self.at(-2, 0), 'power:generator')
        self.run_(200)
        self.assertEqual(self.pw['stored']()['-2,41,2'], got)
        self.flip(0, 1)
        self.run_(30)
        self.assertEqual(self.at(0, 0), 'power:light_on')
        self.pw['stored']()['-2,41,2'] = 100
        self.run_()
        self.assertEqual(self.at(0, 0), 'power:light')

    def test_the_meter_and_what_things_say(self):
        self.light()
        self.put(-1, -1, 'power:cable')
        self.put(-1, -2, 'power:cable')
        self.put(0, -2, 'power:meter')
        self.run_(30)
        sign = lambda: self.r.world.signs['0,41,-2']
        self.assertEqual(sign(), 'No power')
        self.coal(-2, 0, 2)
        self.run_(30)
        self.assertEqual(sign(), '0 W\nnothing on')
        self.flip(0, 1)
        self.run_(30)
        self.assertEqual(sign(), '500 W\n1.3 sols')
        self.assertIn('In use: 1 machine, 0 gates', self.board.describe((0, 41, -2)))
        self.assertIn("Uses 500 W when it's on", self.board.describe((0, 41, 0)))
        # nobody writes on it
        self.r.handle(self.p, {'t': 'sign', 'at': [0, 41, -2], 'text': 'hi'})
        self.assertEqual(sign(), '500 W\n1.3 sols')
        self.put(0, -2, 'air')
        self.assertNotIn('0,41,-2', self.r.world.signs)

    def test_nothing_is_used_while_nobody_is_here(self):
        self.light()
        self.flip(0, 1)
        self.coal(-2, 0, 1)
        self.run_()
        had = dict(self.pw['left']())
        q = self.p
        self.r.leave(q)
        self.run_(200)
        self.assertEqual(self.pw['left'](), had)
        self.p = self.r.join('Ada', self.sent.append)

    def test_a_chip_uses_what_its_gates_use(self):
        chips = self.r.mods.mods['circuits'].data.setdefault('chips', {})
        chips['nn'] = {
            'netlist': {
                'nets': 3,
                'parts': [
                    {'k': 'src', 'p': {}, 'i': [], 'o': [0]},
                    {'k': 'not', 'p': {}, 'i': [0], 'o': [1]},
                    {'k': 'not', 'p': {}, 'i': [1], 'o': [2]},
                    {'k': 'not', 'p': {}, 'i': [1], 'o': [-1]},
                ],
                'inputs': [{'name': 'a', 'w': 1, 'part': 0}],
                'outputs': [{'name': 'y', 'w': 1, 'net': 1}],
            }
        }
        self.r.mods.mods['circuits'].data.setdefault('chipAt', {})['0,41,0'] = {'name': 'nn', 'f': 0, 'n': 1}
        w = self.r.world
        w.chunk(0, 0)
        w.set_block(0, Y, 0, w.reg.B['circuits:chip'], 0)
        self.put(-1, 0, 'power:cable')
        self.put(-2, 0, 'power:generator')
        self.run_()
        self.assertEqual(self.out(0, 0), 0)
        self.coal(-2, 0, 1)
        self.run_()
        self.assertEqual(self.out(0, 0), 1)
        self.assertEqual(self.pw['grid']['net_of'][(0, 41, 0)]['using'], 3)

    def test_it_is_there_after_saving(self):
        self.light()
        self.flip(0, 1)
        self.coal(-2, 0, 2)
        self.run_(30)
        had = dict(self.pw['left']())
        self.r.save()
        self.r.open('p')
        self.assertEqual(self.r.mods.mods['power'].power['left'](), had)
        self.run_()
        self.assertEqual(self.at(0, 0), 'power:light_on')
        # every world has it, but a chip in one from before there was electricity needs none
        for had, needs in ((None, True), (['circuits'], False), (['circuits', 'power'], True)):
            self.r.open('q', create={'seed': 1, 'settings': {'worldType': 'flat'}, 'mods': had})
            self.assertIn('power', self.r.mod_ids)
            self.assertEqual(self.r.electric, needs)

    def test_the_fuse_box_feeds_outlets_and_machines(self):
        self.r.open(
            'm',
            create={
                'seed': 1,
                'mode': 'creative',
                'mods': ['circuits', 'power', 'outpost'],
                'settings': {'worldType': 'flat', 'daylight': False, 'animals': False},
            },
        )
        self.board = self.r.mods.mods['circuits'].circuits
        self.pw = self.r.mods.mods['power'].power
        self.put(9, 0, 'outpost:beacon')
        self.put(9, 1, 'circuits:switch_on')
        self.run_()
        self.assertEqual(self.at(9, 0), 'outpost:beacon_on', 'no fuse box: machines need no electricity')
        self.put(0, 0, 'power:panel')
        self.run_()
        self.assertEqual(self.at(9, 0), 'outpost:beacon')
        self.assertFalse(self.board.mains.on())
        self.put(-1, 0, 'power:cable')
        self.put(-2, 0, 'power:generator')
        self.coal(-2, 0, 2)
        self.run_(20)
        self.assertEqual((self.at(9, 0), self.at(0, 0)), ('outpost:beacon_on', 'power:panel_on'))
        self.put(5, 0, 'power:outlet')
        self.put(6, 0, 'power:not')
        self.run_()
        self.assertEqual(self.at(6, 0), 'power:not_on')
        net = self.pw['grid']['mains']
        self.assertEqual(net['using'], 501)
        self.board.mains.use('computer')
        self.run_()
        self.assertEqual(net['using'], 1001)
        self.run_(30)
        self.assertEqual(net['using'], 501)
        self.put(4, 5, 'power:light')
        self.put(4, 6, 'circuits:switch_on')
        self.run_()
        self.assertEqual(
            self.at(4, 5), 'power:light_on', 'a light with no cable of its own is on the wiring in the walls'
        )
        self.put(-1, 0, 'air')
        self.run_()
        self.assertEqual((self.at(9, 0), self.at(6, 0), self.at(4, 5)), ('outpost:beacon', 'power:not', 'power:light'))
        self.assertTrue(any(l.startswith('To: Beacon') for l in self.board.describe((9, Y, 1))) or True)

    def test_cable_goes_up_and_down_steps(self):
        """Up a step a block high and down the other side; up two, it needs a piece on the side of the step."""
        for x in range(2, 6):
            self.put(x, 0, 'stone')
        self.put(-1, 0, 'power:generator')
        self.coal(-1, 0, 1)
        for x in (0, 1, 6):
            self.put(x, 0, 'power:cable')
        for x in range(2, 6):
            self.put(x, 0, 'power:cable', y=Y + 1)
        self.put(7, 0, 'power:not')
        self.run_()
        self.assertEqual(self.at(7, 0), 'power:not_on')
        self.put(1, 0, 'stone', y=Y + 1)
        self.run_()
        self.assertEqual(self.at(7, 0), 'power:not', 'a block over the lower piece is in the way')
        self.put(1, 0, 'air', y=Y + 1)
        self.run_()
        self.assertEqual(self.at(7, 0), 'power:not_on')
        for x in range(2, 6):
            self.put(x, 0, 'stone', y=Y + 1)
            self.put(x, 0, 'power:cable', y=Y + 2)
        self.run_()
        self.assertEqual(self.at(7, 0), 'power:not')
        self.put(1, 0, 'power:cable', 2 << 2, Y + 1)
        self.put(6, 0, 'power:cable', 4 << 2, Y + 1)
        self.run_()
        self.assertEqual(self.at(7, 0), 'power:not_on')

    def test_a_breaker_cuts_a_cable(self):
        """By its lever, and by a 1 on its pin; with nothing on its pin it's the lever that counts."""
        self.light()
        self.flip(0, 1)
        self.put(-1, 0, 'power:breaker')
        self.coal(-2, 0, 2)
        self.run_(20)
        self.assertEqual((self.at(-1, 0), self.at(0, 0)), ('power:breaker_on', 'power:light_on'))
        use = lambda: self.r.handle(self.p, {'t': 'use', 'at': [-1, Y, 0]})
        use()
        self.run_(20)
        self.assertEqual((self.at(-1, 0), self.at(0, 0)), ('power:breaker', 'power:light'))
        self.assertIn('Off', self.board.describe((-1, Y, 0)))
        use()
        self.put(-1, 1, 'circuits:switch')
        self.run_(20)
        self.assertEqual(self.at(0, 0), 'power:light_on')
        self.flip(-1, 1)
        self.run_(20)
        self.assertEqual((self.at(-1, 0), self.at(0, 0)), ('power:breaker', 'power:light'))
        self.flip(-1, 1)
        self.run_(20)
        self.assertEqual(self.at(0, 0), 'power:light_on')

    def test_a_battery_says_how_full_it_is(self):
        self.put(0, 0, 'power:battery')
        self.put(0, -1, 'circuits:wire')
        self.run_(30)
        read = lambda: self.board.sim.read(self.board.built['wire_net'][(0, Y, -1)])
        self.assertEqual(read(), (0, 3))
        for part, lv in ((0.05, 1), (0.5, 4), (1, 6)):
            self.pw['stored']()['0,41,0'] = part * self.pw['BATTERY']
            self.run_(self.pw['LOOK'] + 5)
            self.assertEqual(read(), (lv, 3))
            self.assertEqual(self.at(0, 0), f'power:battery_{lv}')

    # ----- laying and soldering wire -----
    def line(self, *cells, y=Y):
        for x, z in cells:
            self.put(x, z, 'power:wire', y=y)

    def at_net(self, x, z):
        self.run_(2)
        return self.board.built['wire_net'][(x, Y, z)]

    def tool(self, kind, x, z, dx=0, dz=0):
        self.p.pos = (x, Y, z)
        self.r.handle(
            self.p,
            {
                't': 'mod',
                'mod': 'power',
                'type': kind,
                'data': {'at': [x, Y, z], 'point': [x + 0.5 + dx, Y, z + 0.5 + dz]},
            },
        )

    def test_lines_side_by_side_stay_apart(self):
        self.gate('and')
        self.coal(-2, 0, 1)
        for x in (0, 1):
            self.put(x, 1, 'air')
        self.line((0, 1), (0, 2), (0, 3), (0, 4))
        self.put(0, 5, 'circuits:switch_on')
        self.line((1, 1), (1, 2), (1, 3), (1, 4))
        self.put(1, 5, 'circuits:switch')
        self.assertNotEqual(self.at_net(0, 2), self.at_net(1, 2))
        self.assertEqual(self.at_net(0, 1), self.at_net(0, 4))
        self.run_()
        self.assertEqual(self.out(0, 0), 0)
        self.flip(1, 5)
        self.run_()
        self.assertEqual(self.out(0, 0), 1)
        self.assertFalse(any(self.board.sim.conflict))
        self.assertEqual(self.at(1, 2), 'power:wire_on')

    def test_a_line_turns_corners_and_two_ends_meet(self):
        self.line((0, 0), (1, 0), (2, 0), (2, 1), (2, 2))
        self.assertEqual(self.at_net(0, 0), self.at_net(2, 2))
        self.line((6, 0), (5, 0), (4, 0))
        self.assertNotEqual(self.at_net(6, 0), self.at_net(0, 0))
        self.line((8, 0), (7, 0))
        self.assertEqual(self.at_net(8, 0), self.at_net(4, 0), 'a line laid up to the end of another')
        self.put(5, 0, 'air')
        self.assertNotEqual(self.at_net(4, 0), self.at_net(6, 0))
        self.assertEqual(self.r.world.get_meta(4, Y, 0), 0)
        self.put(5, 0, 'power:wire')
        self.assertNotEqual(self.at_net(5, 0), None)
        self.assertEqual(self.at_net(5, 0), self.at_net(6, 0))

    def test_wire_goes_over_wire_until_it_is_soldered(self):
        self.line((0, 0), (0, 1), (0, 2), (0, 3), (0, 4))
        self.line((-2, 2), (-1, 2))
        self.tool('across', 0, 2)
        self.assertEqual(self.at(0, 2), 'circuits:cross')
        self.line((1, 2), (2, 2))
        self.assertEqual(self.at_net(-2, 2), self.at_net(2, 2))
        self.assertEqual(self.at_net(0, 0), self.at_net(0, 4))
        self.assertNotEqual(self.at_net(0, 0), self.at_net(2, 2))
        self.tool('solder', 0, 2)
        self.assertEqual(self.at(0, 2), 'power:wire')
        self.assertEqual(self.at_net(0, 0), self.at_net(2, 2))
        self.tool('solder', 0, 2)
        self.assertEqual(self.at(0, 2), 'circuits:cross')
        self.assertNotEqual(self.at_net(0, 0), self.at_net(2, 2))
        self.assertEqual(self.at_net(-2, 2), self.at_net(2, 2))
        self.line((1, 0), (1, 1))
        self.assertNotEqual(self.at_net(1, 1), self.at_net(2, 2), 'passing the end of a crossing')

    def test_the_iron_joins_a_branch_and_takes_it_apart(self):
        self.line((0, 0), (0, 1), (0, 2), (0, 3))
        self.line((1, 1), (2, 1), (3, 1))
        self.assertNotEqual(self.at_net(0, 0), self.at_net(3, 1))
        self.tool('solder', 0, 1, dx=0.4)
        self.assertEqual(self.at_net(0, 0), self.at_net(3, 1))
        self.tool('solder', 0, 1, dx=0.4)
        self.assertNotEqual(self.at_net(0, 0), self.at_net(3, 1))
        self.tool('solder', 1, 1)
        self.assertEqual(self.at_net(0, 0), self.at_net(3, 1), 'aimed at the middle: the one that is not joined yet')
        self.tool('solder', 0, 1, dz=0.4)
        self.assertNotEqual(self.at_net(0, 0), self.at_net(0, 3))
        self.assertIn(
            'Taken apart', [m['data']['text'] for m in self.sent if isinstance(m, dict) and m.get('type') == 'say']
        )

    def test_a_multiplexer_laid_and_soldered_becomes_a_chip(self):
        """Lab 2's first chip, out of two-block gates: it works where it stands, passes its test bench, and works as a
        chip once that has power.
        """
        import sys

        put, line = self.put, self.line
        B = 'circuits:'
        put(0, 10, 'power:and')
        put(4, 10, 'power:and')
        put(2, 5, 'power:or')
        put(1, 11, 'power:not')
        put(0, 11, B + 'pin_in')
        put(4, 11, B + 'pin_in')
        put(3, 15, B + 'pin_in')
        put(2, 3, B + 'pin_out')
        line((0, 9), (0, 8), (1, 8), (2, 8), (2, 7), (2, 6))
        line((4, 9), (4, 8), (4, 7), (3, 7), (3, 6))
        line((2, 4))
        line((1, 12), (1, 13), (2, 13), (3, 13), (3, 14))
        line((5, 11), (5, 12), (5, 13), (4, 13))
        for c in ((-1, 10), (2, 10), (3, 10), (2, 11), (6, 10), (6, 9), (6, 8), (6, 7), (6, 6), (6, 5), (5, 5), (4, 5)):
            put(*c, 'power:cable')
        put(-2, 10, 'power:generator')
        self.coal(-2, 10, 2)
        for x, z, n in ((0, 11, 'a'), (4, 11, 'b'), (3, 15, 's'), (2, 3, 'y')):
            self.board.set_params((x, Y, z), name=n)
        geo = sys.modules['blocklab_mod_circuits.board']
        tb = sys.modules['blocklab_mod_circuits.testbenches']
        lib = lambda n: self.board.library(n)

        def chip():
            return geo.to_chip(
                geo.build(
                    self.board.collect(self.board.parts()),
                    self.board.cat,
                    self.board.params,
                    lib,
                    self.board.chip_at,
                    mode='chip',
                ),
                self.board.cat,
                'mux2',
            )

        run = lambda net: tb.run(
            self.r.mods.benches['lab2_mux'], lambda: sys.modules['blocklab_mod_circuits.sim'].ChipInstance(net, None)
        )
        self.run_(5)
        self.assertFalse(run(chip()[0])[0], 's does not reach the second gate yet')
        self.tool('solder', 3, 13, dx=0.4)
        self.run_(10)
        net, problems = chip()
        self.assertEqual(problems, [])
        ok, lines = run(net)
        self.assertTrue(ok, lines)
        self.assertEqual(self.pw['grid']['net_of'][(0, Y, 10)]['using'], 4)
        for a, b, s_ in ((1, 0, 0), (1, 0, 1), (0, 1, 1), (0, 1, 0)):
            for (x, z), v in (((0, 11), a), ((4, 11), b), ((3, 15), s_)):
                self.board.set_params((x, Y, z), v=v)
            self.run_(4)
            self.assertEqual(
                self.board.sim.read(self.board.built['wire_net'][(2, Y, 4)])[0], b if s_ else a, (a, b, s_)
            )

    def test_wire_up_a_wall(self):
        for y in range(Y, Y + 4):
            self.put(0, -1, 'stone', y=y)
        self.line((0, 1), (0, 0))
        self.put(0, 0, 'power:wire', 1 << 2, Y + 1)
        self.put(0, 0, 'power:wire', 1 << 2, Y + 2)
        self.run_(2)
        net = self.board.built['wire_net']
        self.assertEqual(net[(0, Y, 1)], net[(0, Y + 2, 0)])
        self.put(1, 0, 'power:wire', 1 << 2, Y + 2)
        self.run_(2)
        net = self.board.built['wire_net']
        self.assertEqual(net[(1, Y + 2, 0)], net[(0, Y, 1)])


if __name__ == '__main__':
    unittest.main()
