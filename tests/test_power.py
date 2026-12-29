"""The power mod (a trial): two-block gates, and generators, batteries and cable that keep them going."""
import tempfile, unittest
from pathlib import Path

from blocklab.room import Room

ROOT = Path(__file__).resolve().parent.parent
Y, N = 41, 0


class Power(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = r = Room(Path(self.tmp.name), ROOT / 'mods', log=lambda *a: None)
        r.open('p', create={'seed': 1, 'mode': 'creative', 'mods': ['circuits', 'power'], 'settings': {'worldType': 'flat', 'daylight': False, 'animals': False}})
        self.sent = []; self.p = r.join('Ada', self.sent.append)
        self.board = r.mods.mods['circuits'].circuits; self.pw = r.mods.mods['power'].power

    def tearDown(self): self.r.leave(self.p); self.tmp.cleanup()

    def put(self, x, z, name, meta=N, y=Y):
        w = self.r.world; w.chunk(x >> 4, z >> 4); w.cause, w.actor = 'player', self.p.ref()
        w.set_block(x, y, z, w.reg.B[name], meta); w.cause, w.actor = 'script', None

    def at(self, x, z, y=Y): return self.r.world.block_name(x, y, z)
    def run_(self, n=10):
        for _ in range(n): self.r.tick()
    def coal(self, x, z, n): self.r.set_box((x, Y, z), [{'item': 'coal', 'count': n}] if n else [None])
    def out(self, x, z):
        c = self.board.comp_at[(x, Y, z)]; return self.board.sim.last[c['part']][0][0]
    def flip(self, x, z): w = self.r.world; w.set_block(x, Y, z, w.reg.B['circuits:switch' if self.at(x, z).endswith('_on') else 'circuits:switch_on'], w.get_meta(x, Y, z))

    def gate(self, kind='and', x=0, z=0):
        """A gate facing north with a switch on each input, and power on its left."""
        self.put(x, z, f'power:{kind}')
        for i in (0, 1): self.put(x + i, z + 1, 'circuits:switch')
        self.put(x - 1, z, 'power:cable'); self.put(x - 2, z, 'power:generator')

    def test_a_gate_is_two_blocks_and_goes_as_one(self):
        self.put(0, 0, 'power:and'); self.assertEqual(self.at(1, 0), 'power:and_b')
        self.put(1, 0, 'air'); self.assertEqual(self.at(0, 0), 'air')
        self.put(0, 0, 'power:and', 1); self.assertEqual(self.at(0, 1), 'power:and_b')      # facing east, its right is south
        self.put(0, 0, 'air'); self.assertEqual(self.at(0, 1), 'air')
        self.put(1, 0, 'stone'); self.put(0, 0, 'power:and'); self.assertEqual((self.at(0, 0), self.at(1, 0)), ('air', 'stone'))

    def test_every_gate_works_with_power_and_is_0_without(self):
        want = {'and': [0, 0, 0, 1], 'or': [0, 1, 1, 1], 'xor': [0, 1, 1, 0], 'nand': [1, 1, 1, 0], 'nor': [1, 0, 0, 0], 'xnor': [1, 0, 0, 1]}
        for i, (kind, table) in enumerate(want.items()):
            z = -5 * i; self.gate(kind, 0, z); self.run_(); self.assertEqual(self.out(0, z), 0, kind)
            self.coal(-2, z, 1); got = []
            for n in range(4):
                for k in (0, 1):
                    if self.at(k, z + 1).endswith('_on') != bool(n >> (1 - k) & 1): self.flip(k, z + 1)
                self.run_(); got.append(self.out(0, z))
            self.assertEqual(got, table, kind); self.assertEqual((self.at(0, z), self.at(1, z)), (f'power:{kind}_on', f'power:{kind}_b_on'))

    def test_power_goes_through_a_row_and_never_joins_a_signal(self):
        for x in (0, 2): self.put(x, 0, 'power:or')
        self.put(4, 0, 'power:not'); self.put(-1, 0, 'power:cable'); self.put(-2, 0, 'power:generator'); self.coal(-2, 0, 1); self.run_()
        self.assertEqual((self.at(2, 0), self.at(4, 0)), ('power:or_on', 'power:not_on')); self.assertEqual(self.out(4, 0), 1)
        self.put(-1, 0, 'circuits:wire'); self.run_(); self.assertEqual(self.at(4, 0), 'power:not')      # a signal wire carries none
        self.assertEqual(self.out(4, 0), 0)

    def test_a_crossover_carries_power(self):
        self.put(0, 0, 'power:not'); self.put(-1, 0, 'power:cable'); self.put(-2, 0, 'circuits:cross'); self.put(-3, 0, 'power:cable'); self.put(-4, 0, 'power:generator')
        self.put(-2, 1, 'circuits:switch'); self.put(-2, -1, 'circuits:wire'); self.coal(-4, 0, 1); self.run_()
        self.assertEqual(self.at(0, 0), 'power:not_on'); self.assertEqual(self.at(-2, -1), 'circuits:wire'); self.flip(-2, 1); self.run_(); self.assertEqual(self.at(-2, -1), 'circuits:wire_on')

    def test_flip_flop_forgets_when_the_power_goes(self):
        self.gate('dff'); self.coal(-2, 0, 1); self.run_(); self.flip(0, 1); self.run_(); self.flip(1, 1); self.run_(); self.flip(0, 1); self.run_(); self.assertEqual(self.out(0, 0), 1)
        self.put(-1, 0, 'air'); self.run_(); self.assertEqual(self.out(0, 0), 0)
        self.flip(1, 1); self.put(-1, 0, 'power:cable'); self.run_(); self.assertEqual(self.out(0, 0), 0)

    def light(self):
        self.put(0, 0, 'power:light'); self.put(0, 1, 'circuits:switch'); self.put(-1, 0, 'power:cable'); self.put(-2, 0, 'power:generator')

    def test_one_coal_runs_a_light_for_a_sol_and_only_while_its_on(self):
        self.light(); self.coal(-2, 0, 1); self.run_(100); self.assertEqual(self.pw['energy'](self.pw['grid']['nets'][0]), self.pw['COAL']); self.assertEqual(self.at(-2, 0), 'power:generator')
        self.flip(0, 1); self.run_(40); self.assertEqual((self.at(0, 0), self.at(-2, 0)), ('power:light_on', 'power:generator_on'))
        self.assertIsNone(self.r.world.boxes['-2,41,0'][0])                        # the coal is in the fire
        had = self.pw['left']()['-2,41,0']; self.run_(1000); self.assertEqual(had - self.pw['left']()['-2,41,0'], 500 * 1000)
        self.assertEqual(self.pw['COAL'], 500 * 24000)
        self.pw['left']()['-2,41,0'] = 500 * 20; self.run_(60); self.assertEqual((self.at(0, 0), self.at(-1, 0)), ('power:light', 'power:cable'))
        self.coal(-2, 0, 1); self.run_(); self.assertEqual(self.at(0, 0), 'power:light_on')

    def test_a_battery_fills_and_takes_over(self):
        self.light(); self.put(-1, 1, 'power:cable'); self.put(-1, 2, 'power:cable'); self.put(-2, 2, 'power:battery'); self.coal(-2, 0, 1)
        self.run_(1000); self.assertGreater(self.pw['stored']()['-2,41,2'], 0); self.run_(6000)
        self.assertAlmostEqual(self.pw['stored']()['-2,41,2'], self.pw['COAL'], delta=1); self.assertEqual(self.at(-2, 2), 'power:battery_3')      # all of the coal is in it now
        self.flip(0, 1); self.run_(30); self.assertEqual(self.at(0, 0), 'power:light_on'); self.pw['stored']()['-2,41,2'] = 100; self.run_(); self.assertEqual(self.at(0, 0), 'power:light')

    def test_the_meter_and_what_things_say(self):
        self.light(); self.put(-1, -1, 'power:cable'); self.put(-1, -2, 'power:cable'); self.put(0, -2, 'power:meter'); self.run_(30); sign = lambda: self.r.world.signs['0,41,-2']
        self.assertEqual(sign(), 'No power'); self.coal(-2, 0, 2); self.run_(30); self.assertEqual(sign(), '0 W\nnothing on'); self.flip(0, 1); self.run_(30); self.assertEqual(sign(), '500 W\n2 sols')
        self.assertIn('In use: 500 W (1 device, 0 gates)', self.board.describe((0, 41, -2))); self.assertIn("Uses 500 W when it's on", self.board.describe((0, 41, 0)))
        self.r.handle(self.p, {'t': 'sign', 'at': [0, 41, -2], 'text': 'hi'}); self.assertEqual(sign(), '500 W\n2 sols')      # nobody writes on it
        self.put(0, -2, 'air'); self.assertNotIn('0,41,-2', self.r.world.signs)

    def test_nothing_is_used_while_nobody_is_here(self):
        self.light(); self.flip(0, 1); self.coal(-2, 0, 1); self.run_(); had = dict(self.pw['left']()); q = self.p; self.r.leave(q); self.run_(200); self.assertEqual(self.pw['left'](), had)
        self.p = self.r.join('Ada', self.sent.append)

    def test_a_chip_uses_what_its_gates_use(self):
        chips = self.r.mods.mods['circuits'].data.setdefault('chips', {})
        chips['nn'] = {'netlist': {'nets': 3, 'parts': [{'k': 'src', 'p': {}, 'i': [], 'o': [0]}, {'k': 'not', 'p': {}, 'i': [0], 'o': [1]}, {'k': 'not', 'p': {}, 'i': [1], 'o': [2]}, {'k': 'not', 'p': {}, 'i': [1], 'o': [-1]}],
                                   'inputs': [{'name': 'a', 'w': 1, 'part': 0}], 'outputs': [{'name': 'y', 'w': 1, 'net': 1}]}}
        self.r.mods.mods['circuits'].data.setdefault('chipAt', {})['0,41,0'] = {'name': 'nn', 'f': 0, 'n': 1}
        w = self.r.world; w.chunk(0, 0); w.set_block(0, Y, 0, w.reg.B['circuits:chip'], 0); self.put(-1, 0, 'power:cable'); self.put(-2, 0, 'power:generator'); self.run_(); self.assertEqual(self.out(0, 0), 0)
        self.coal(-2, 0, 1); self.run_(); self.assertEqual(self.out(0, 0), 1); self.assertEqual(self.pw['grid']['net_of'][(0, 41, 0)]['using'], 3)

    def test_it_is_there_after_saving_and_only_in_worlds_that_ask(self):
        self.light(); self.flip(0, 1); self.coal(-2, 0, 2); self.run_(30); had = dict(self.pw['left']()); self.r.save(); self.r.open('p'); self.assertEqual(self.r.mods.mods['power'].power['left'](), had)
        self.run_(); self.assertEqual(self.at(0, 0), 'power:light_on')
        self.r.open('q', create={'seed': 1, 'settings': {'worldType': 'flat'}}); self.assertNotIn('power', self.r.mod_ids)


if __name__ == '__main__': unittest.main()
