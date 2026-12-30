"""Circuits in a real world: wiring, gates, pins, saving and placing chips, and the chip tester."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / 'mods'
BUILTIN = ROOT / 'blocklab' / 'builtin'
sys.path.insert(0, str(BUILTIN / 'circuits'))
import sim as csim  # noqa: E402
import board as cboard  # noqa: E402

sys.path.insert(0, str(BUILTIN / 'outpost'))
sys.path.insert(0, str(MODS / 'assembly'))

# what worlds had from before all of it was part of the game: they tell the labs' story, and need no electricity
OLD = ['circuits', 'machines', 'outpost']
N, E, S, W = 0, 1, 2, 3
Y = 41  # just above a flat world's ground


class Inbox:
    def __init__(self):
        self.got = []

    def __call__(self, m):
        self.got.append(m)

    def mods(self, type):
        return [m['data'] for m in self.got if isinstance(m, dict) and m.get('t') == 'mod' and m.get('type') == type]

    def last(self, t):
        return [m for m in self.got if isinstance(m, dict) and m.get('t') == t][-1]

    def chats(self):
        return [m['text'] for m in self.got if isinstance(m, dict) and m.get('t') == 'chat']


def quiet(*a):
    pass


class BooksTest(unittest.TestCase):
    def test_every_picture_in_the_lab_books_is_there(self):
        """tools/book_pictures.py draws them, and none are left over."""
        import re

        out = BUILTIN / 'outpost'
        used = {
            n
            for f in (out / 'books').glob('*.md')
            for n in re.findall(r'!\[[^\]]+\]\(([^)]+)\)', f.read_text(encoding='utf-8'))
        }
        self.assertEqual(used, {f.name for f in (out / 'books').glob('*.png')})


class PliersTest(unittest.TestCase):
    def test_what_only_pliers_take_out(self):
        """Wires, parts, machines with pins and the computer's things. Nothing else: a pipe isn't electrical."""
        d = Path(tempfile.mkdtemp())
        try:
            r = Room(d, MODS, log=quiet)
            r.open(
                'w', create={'seed': 7, 'settings': {'worldType': 'flat'}, 'mods': ['circuits', 'outpost', 'machines']}
            )
            only = {b['name'] for b in r.registry.to_client()['blocks'] if b.get('only') == 'pliers'}
            for n in (
                'circuits:wire',
                'circuits:wire_red_on',
                'circuits:and',
                'circuits:chip',
                'circuits:tester',
                'outpost:pump',
                'outpost:tank',
                'outpost:sensor_rain',
                'outpost:display_7',
                'outpost:bus',
                'outpost:computer',
                'outpost:fabricator',
                'machines:motor',
            ):
                self.assertIn(n, only)
            for n in (
                'grass',
                'spruce_planks',
                'spruce_chest',
                'sign',
                'outpost:quartz_ore',
                'outpost:pipe',
                'outpost:pipe_wet',
                'outpost:intake',
                'machines:seat',
                'machines:trough',
            ):
                self.assertNotIn(n, only)
            self.assertEqual(r.registry.items['pliers']['tool']['type'], 'pliers')
            self.assertTrue(any(x.get('out') == ['pliers', 1] for x in r.registry.recipes))
        finally:
            shutil.rmtree(d)


class CircuitsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.r = Room(self.dir, MODS, log=quiet)
        self.r.open(
            'w',
            create={'seed': 3, 'mode': 'creative', 'settings': {'worldType': 'flat', 'weather': False}, 'mods': OLD},
        )
        self.inbox = Inbox()
        self.p = self.r.join('Ada', self.inbox)
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)
        self.board = self.r.mods.mods['circuits'].circuits

    def tearDown(self):
        shutil.rmtree(self.dir)

    def put(self, *blocks):
        """blocks: (x, z, name, facing) at height Y, placed as the player would."""
        self.r.handle(
            self.p, {'t': 'set', 'list': [[x, Y, z, n if ':' in n else f'circuits:{n}', f] for x, z, n, f in blocks]}
        )

    def tick(self, n=3):
        for _ in range(n):
            self.r.tick()

    def name(self, x, z):
        return self.r.world.block_name(x, Y, z)

    def use(self, x, z, y=Y):
        self.r.handle(self.p, {'t': 'use', 'at': [x, y, z]})

    def answer_last(self, values=None, button=None):
        spec = self.inbox.mods('ask')[-1]
        self.r.handle(
            self.p,
            {
                't': 'mod',
                'mod': 'circuits',
                'type': 'answer',
                'data': {'id': spec['id'], 'button': button or spec['buttons'][0], 'values': values or {}},
            },
        )
        return spec

    def pin(self, x, z, kind, facing, name, w=1):
        self.put((x, z, kind, facing))
        self.answer_last({'name': name, 'w': w, 'v': '0'})

    def chipper(self, at, name, button='Make a chip'):
        self.r.handle(self.p, {'t': 'set', 'list': [[*at, 'circuits:chipper', 0]]})
        self.tick()
        self.r.handle(self.p, {'t': 'use', 'at': list(at)})
        return self.answer_last({'name': name}, button)

    # ------------------------------------------------------------------
    def test_switch_wire_lamp(self):
        self.put((0, 0, 'switch', E), (1, 0, 'wire', 0), (2, 0, 'wire', 0), (3, 0, 'lamp', E))
        self.tick()
        self.assertEqual(self.name(3, 0), 'circuits:lamp')
        self.use(0, 0)
        self.tick()
        self.assertEqual(self.name(0, 0), 'circuits:switch_on')
        self.assertEqual(self.name(1, 0), 'circuits:wire_on')
        self.assertEqual(self.name(3, 0), 'circuits:lamp_on')
        self.use(0, 0)
        self.tick()
        self.assertEqual(self.name(3, 0), 'circuits:lamp')

    def test_crossover_keeps_two_wires_apart(self):
        # west to east through (2, 0), north to south through it too
        self.put((0, 0, 'switch', E), (1, 0, 'wire', 0), (2, 0, 'cross', 0), (3, 0, 'wire', 0), (4, 0, 'lamp', E))
        self.put((2, -2, 'switch', S), (2, -1, 'wire', 0), (2, 1, 'wire', 0), (2, 2, 'lamp', S))

        def lamps():
            self.tick()
            return self.name(4, 0) == 'circuits:lamp_on', self.name(2, 2) == 'circuits:lamp_on', self.name(2, 0)

        self.assertEqual(lamps(), (False, False, 'circuits:cross'))
        self.use(0, 0)
        self.assertEqual(lamps(), (True, False, 'circuits:cross_ew'))
        self.use(2, -2)
        self.assertEqual(lamps(), (True, True, 'circuits:cross_on'))
        self.use(0, 0)
        self.assertEqual(lamps(), (False, True, 'circuits:cross_ns'))
        self.assertIn('North-south wire: 1', self.board.describe((2, Y, 0)))
        self.assertIn('East-west wire: 0', self.board.describe((2, Y, 0)))

    def test_a_terminal_carries_one_wire_through_a_wall(self):
        """Front to back and down, but not to its sides, so that two can stand side by side. A part on the wall plugs
        straight into it.
        """
        self.put(
            (0, 0, 'switch', E),
            (1, 0, 'terminal', E),
            (2, 0, 'wire', 0),
            (3, 0, 'lamp', E),
            (1, 1, 'terminal', E),
            (2, 2, 'lamp', E),
        )
        self.r.handle(self.p, {'t': 'sign', 'at': [1, Y, 0], 'text': 'lvl1'})
        self.use(0, 0)
        self.tick()
        self.assertEqual((self.name(3, 0), self.name(1, 0)), ('circuits:lamp_on', 'circuits:terminal'))
        nets = self.board.built['cross_net']
        self.assertNotEqual(nets[(1, Y, 0), 'ew'], nets[(1, Y, 1), 'ew'], 'side by side they stay apart')
        said = self.board.describe((1, Y, 0))
        self.assertEqual(said[:2], ['Terminal: lvl1', 'Value: 1'])
        self.assertTrue(any(l.startswith('To: Lamp') for l in said), said)
        self.r.handle(
            self.p,
            {
                't': 'set',
                'list': [
                    [1, Y - 1, 1, 'circuits:wire', 0],
                    [0, Y - 1, 1, 'circuits:switch_on', E],
                    [2, Y, 1, 'circuits:lamp', 4 << 2],
                ],
            },
        )
        self.tick()
        self.assertEqual(self.name(2, 1), 'circuits:lamp_on', 'up from under it, to a lamp on the wall')
        self.assertEqual(self.r.world.signs['1,41,0'], 'lvl1')

    def fit(self, x, y, z, side, op, **kw):
        self.r.handle(self.p, {'t': 'fit', 'at': [x, Y + y, z], 'side': side, 'op': op, **kw})

    def test_a_conduit_goes_through_a_block(self):
        """In on the side you click and out across from it; more sides open and close. Two can go through blocks side
        by side, and the blocks stay what they are.
        """
        w = self.r.world
        blocks = [[1, Y, z, 'spruce_planks', 0] for z in (0, 1)] + [[1, Y + 1, 0, 'stone', 0]]
        self.r.handle(self.p, {'t': 'set', 'list': blocks})
        self.put((0, 0, 'switch_on', E), (2, 0, 'lamp', E), (0, 1, 'switch', E), (2, 1, 'lamp', E))
        for z in (0, 1):
            self.fit(1, 0, z, 1, 'open')
        self.tick()
        self.assertEqual(w.conduits[1, Y, 0], {'o': 3, 'p': {}})
        self.assertEqual(
            (self.name(1, 0), self.name(2, 0), self.name(2, 1)), ('spruce_planks', 'circuits:lamp_on', 'circuits:lamp')
        )
        self.assertEqual(w.lit, {(1, Y, 0)})
        self.fit(1, 0, 0, 2, 'open')
        self.fit(1, 1, 0, 3, 'open')
        self.r.handle(self.p, {'t': 'set', 'list': [[1, Y + 2, 0, 'circuits:lamp', 0]]})
        self.tick()
        self.assertEqual(w.block_name(1, Y + 2, 0), 'circuits:lamp_on', 'and up through the block on top')
        self.fit(1, 0, 0, 0, 'open')
        self.tick()
        self.assertEqual(self.name(2, 0), 'circuits:lamp', 'closed again')
        # a plate, with a name
        self.fit(1, 0, 0, 1, 'plate', turn=2)
        self.fit(1, 0, 0, 1, 'name', name='  lvl1 ')
        self.tick()
        self.assertEqual(w.conduits[1, Y, 0]['p'], {1: ['lvl1', 2]})
        said = self.board.describe((1, Y, 0))
        self.assertEqual(said[:2], ['lvl1', 'Value: 1'])
        self.assertTrue(any(l.startswith('To: Lamp') for l in said), said)
        again = type(w).from_json(self.r.registry, json.loads(json.dumps(w.to_json())))
        self.assertEqual(again.conduits, w.conduits)
        # pliers take off the plate, close an open side, and take out what's left from any other; a block that's gone
        # takes its conduit with it
        self.fit(1, 0, 0, 1, 'out')
        self.assertEqual(w.conduits[1, Y, 0], {'o': 6, 'p': {}})
        self.fit(1, 0, 0, 1, 'out')
        self.assertEqual(w.conduits[1, Y, 0]['o'], 4)
        self.fit(1, 0, 0, 5, 'out')
        self.assertNotIn((1, Y, 0), w.conduits)
        self.r.handle(self.p, {'t': 'set', 'list': [[1, Y, 1, 'air', 0]]})
        self.assertNotIn((1, Y, 1), w.conduits)
        self.fit(0, 0, 0, 1, 'open')
        self.assertNotIn((0, Y, 0), w.conduits, 'not in a part')
        self.assertEqual(set(w.conduits), {(1, Y + 1, 0)})

    def test_a_circuit_can_go_through_a_conduit_into_a_chip(self):
        self.r.handle(self.p, {'t': 'set', 'list': [[1, Y, 0, 'stone', 0]]})
        self.put((0, 0, 'pin_in', E), (2, 0, 'pin_out', E), (3, 0, 'chipper', 0))
        self.fit(1, 0, 0, 0, 'open')
        self.board.set_params((0, Y, 0), name='a', w=1)
        self.board.set_params((2, Y, 0), name='y', w=1)
        self.use(3, 0)
        asked = self.inbox.mods('ask')[-1]
        self.assertIn('Inputs: a', asked['lines'])

    def test_crossovers_side_by_side_and_against_parts(self):
        # two switches next door to each other, each straight down its own lane of crossovers to a lamp; a NOT gate's
        # output goes into one too
        self.put(
            *[(x, z, 'cross', 0) for x in (0, 1) for z in (1, 2, 3)],
            (0, 0, 'const', S),
            (1, 0, 'const', S),
            (0, 4, 'not', S),
            (1, 4, 'not', S),
            (0, 5, 'cross', 0),
            (1, 5, 'cross', 0),
            (0, 6, 'pin_out', S),
            (1, 6, 'pin_out', S),
        )
        self.board.set_params((0, Y, 0), v=1, w=1)
        self.board.set_params((1, Y, 0), v=0, w=1)
        self.tick(5)
        net = self.board.built['cross_net']
        read = lambda x, z: self.board.sim.read(net[((x, Y, z), 'ns')])[0]
        self.assertEqual([read(0, 3), read(1, 3), read(0, 5), read(1, 5)], [1, 0, 0, 1])
        self.assertFalse(any(self.board.sim.conflict))

    def test_crossover_inside_a_saved_chip(self):
        # a and b swap sides: a goes east through the crossover, b south through it
        self.pin(0, 0, 'pin_in', E, 'a')
        self.pin(1, -1, 'pin_in', S, 'b')
        self.put((1, 0, 'cross', 0))
        self.pin(2, 0, 'pin_out', E, 'x')
        self.pin(1, 1, 'pin_out', S, 'y')
        blocks = self.board.collect(list(self.board.parts()))
        built = cboard.build(
            blocks, self.board.cat, self.board.params, self.board.library, self.board.chip_at, mode='chip'
        )
        net, problems = cboard.to_chip(built, self.board.cat, 'swap')
        self.assertEqual(problems, [])
        csim.ChipInstance(net, lambda n: None)
        src = {p['name']: net['parts'][p['part']]['o'][0] for p in net['inputs']}
        out = {p['name']: p['net'] for p in net['outputs']}
        self.assertEqual((src['a'], src['b']), (out['x'], out['y']))
        self.assertNotEqual(out['x'], out['y'])

    def test_right_click_turns_a_machine_and_it_keeps_its_direction(self):
        self.put((8, 20, 'outpost:furnace', 0), (8, 19, 'switch', S))
        self.tick()
        self.use(8, 20)
        self.assertEqual(self.r.world.get_meta(8, Y, 20) & 3, 1)
        # it faces east now, so its pin is on its west side
        self.r.handle(self.p, {'t': 'set', 'list': [[8, Y, 19, 'air', 0]]})
        self.put((7, 20, 'switch', E))
        self.use(7, 20)
        self.tick()
        self.assertEqual((self.name(8, 20), self.r.world.get_meta(8, Y, 20) & 3), ('outpost:furnace_on', 1))

    def test_wire_colours_dont_touch(self):
        self.put((0, 0, 'switch', E), (1, 0, 'wire', 0), (1, 1, 'wire_blue', 0), (1, 2, 'lamp', S))
        self.use(0, 0)
        self.tick()
        self.assertEqual(self.name(1, 0), 'circuits:wire_on')
        self.assertEqual(self.name(1, 1), 'circuits:wire_blue')  # a different colour next to it stays separate
        self.assertEqual(self.name(1, 2), 'circuits:lamp')

    def test_and_gate_facing(self):
        # an AND gate facing east at (2, 0): inputs on its left (north, z-1) and right (south, z+1), output east (x+1)
        self.put((2, 0, 'and', E), (2, -1, 'switch', S), (2, 1, 'switch', N), (3, 0, 'wire', 0), (4, 0, 'lamp', E))
        self.tick()
        for a, b, lit in ((0, 0, 0), (1, 0, 0), (1, 1, 1), (0, 1, 0)):
            if (self.name(2, -1) == 'circuits:switch_on') != bool(a):
                self.use(2, -1)
            if (self.name(2, 1) == 'circuits:switch_on') != bool(b):
                self.use(2, 1)
            self.tick()
            self.assertEqual(self.name(4, 0), 'circuits:lamp_on' if lit else 'circuits:lamp', (a, b))

    def test_inverter_loop_doesnt_hang(self):
        self.put(
            (0, 0, 'not', E),
            (1, 0, 'wire', 0),
            (1, 1, 'wire', 0),
            (0, 1, 'wire', 0),
            (-1, 1, 'wire', 0),
            (-1, 0, 'wire', 0),
        )
        self.tick(10)  # an inverter feeding itself never settles; the server carries on regardless
        self.assertTrue(self.board.sim.unsettled)

    def test_save_place_and_test_a_chip(self):
        # A 2-to-1 mux with gates facing east, laid out so every connection is a direct neighbour or a short wire.
        #   z:  8   a (pin) ----------copper------> [AND1 left]
        #       9                          [NOT] -> [AND1 right] ... (see the coordinates below)
        # AND1 at (4, 9), facing east: left = (4, 8), right = (4, 10), out = (5, 9)
        # AND2 at (4, 12), facing east: left = (4, 11), right = (4, 13), out = (5, 12)
        # OR   at (6, 10)... wait: OR facing east has left (6, 9) and right (6, 11), out (7, 10)
        # a -> (4, 8): AND1's left
        self.pin(0, 8, 'pin_in', E, 'a')
        self.put(*[(x, 8, 'wire', 0) for x in range(1, 5)])
        # b -> (4, 13): AND2's right
        self.pin(0, 13, 'pin_in', E, 'b')
        self.put(*[(x, 13, 'wire_blue', 0) for x in range(1, 5)])
        # s -> (4, 11): AND2's left
        self.pin(0, 11, 'pin_in', E, 's')
        self.put(*[(x, 11, 'wire_red', 0) for x in range(1, 5)])
        self.put((2, 10, 'wire_red', 0))  # s also turns north at x=2 ...
        self.put((3, 10, 'not', E))  # ... into a NOT's back? NOT faces east: back = (2, 10)
        self.put((4, 10, 'wire_green', 0))  # NOT out (4, 10) = AND1's right
        self.put((4, 9, 'and', E), (4, 12, 'and', E))
        self.put((5, 9, 'wire_yellow', 0), (6, 9, 'wire_yellow', 0))  # AND1 out -> OR's left (6, 9)
        # AND2 out -> OR's right (6, 11)
        self.put((5, 12, 'wire_purple', 0), (6, 12, 'wire_purple', 0), (6, 11, 'wire_purple', 0))
        self.put((6, 10, 'or', E))
        self.pin(7, 10, 'pin_out', E, 'y')  # OR out (7, 10) is the pin's back? pin faces east: back = (6, 10)
        self.tick()
        # try it in the world first: pins drive the circuit
        for a in (0, 1):
            for b in (0, 1):
                for s in (0, 1):
                    self.board.set_params((0, Y, 8), v=a)
                    self.board.set_params((0, Y, 13), v=b)
                    self.board.set_params((0, Y, 11), v=s)
                    self.tick()
                    c = self.board.comp_at[(7, Y, 10)]
                    got = self.board.sim.read(self.board.sim.ins[c['part']][0])[0]
                    self.assertEqual(got, b if s else a, (a, b, s, self.board.problems))
        # a Circuit Chipper beside it makes it into a chip
        spec = self.chipper((7, Y, 11), 'mux2')
        self.assertIn('Inputs: a, b, s', spec['lines'])
        self.assertEqual(self.inbox.mods('chip')[-1], 'circuits:schematic.mux2')
        self.assertIn('circuits:schematic.mux2', self.r.registry.items)
        chip = self.r.mods.mods['circuits'].data['chips']['mux2']['netlist']
        self.assertEqual([p['name'] for p in chip['inputs']], ['a', 'b', 's'])
        self.assertEqual([p['name'] for p in chip['outputs']], ['y'])
        # choose it and place it facing east at (0, 30): 3 blocks long, going right (south)
        self.r.handle(self.p, {'t': 'set', 'list': [[0, Y, 30, 'circuits:chip', E, 'circuits:chip.mux2']]})
        self.tick()
        self.assertEqual([self.name(0, z) for z in (30, 31, 32)], ['circuits:chip'] * 3)
        # its inputs go into its back (west side): a at (−1, 30), b at (−1, 31), s at (−1, 32); output y out its front
        # (1, 30)
        self.put((-1, 30, 'switch', E), (-1, 31, 'switch', E), (-1, 32, 'switch', E), (1, 30, 'lamp', E))
        self.tick()
        # b = 1, s = 0: y = a = 0
        self.use(-1, 31)
        self.tick()
        self.assertEqual(self.name(1, 30), 'circuits:lamp')
        # s = 1: y = b = 1
        self.use(-1, 32)
        self.tick()
        self.assertEqual(self.name(1, 30), 'circuits:lamp_on')
        # the chip tester: put a tester under a copy and run lab2_mux
        self.put((10, 40, 'tester', 0))
        self.r.handle(self.p, {'t': 'set', 'list': [[10, Y + 1, 40, 'circuits:chip', E, 'circuits:chip.mux2']]})
        self.tick()
        self.use(10, 40)
        self.answer_last({'bench': 'lab2_mux'})
        res = self.inbox.mods('ask')[-1]
        self.assertIn('PASS', res['title'], res)
        self.assertEqual(self.name(10, 40), 'circuits:tester_pass')
        # a bench it should fail
        self.use(10, 40)
        self.answer_last({'bench': 'lab2_demux'})
        self.assertIn('FAIL', self.inbox.mods('ask')[-1]['title'])
        # breaking one block of the placed chip removes all of it
        self.r.handle(self.p, {'t': 'set', 'list': [[0, Y, 31, 'air', 0]]})
        self.tick()
        # and gives it back
        self.assertEqual([self.name(0, z) for z in (30, 31, 32)], ['air'] * 3)
        self.assertEqual(self.inbox.mods('back')[-1], {'item': 'circuits:chip.mux2'})
        # still there when the world opens again
        self.r.save()
        r2 = Room(self.dir, MODS, log=quiet)
        r2.open('w')
        self.assertEqual(r2.registry.items['circuits:chip.mux2']['label'], 'mux2')
        # a blank one is nothing, and a changed circuit under the same name asks first
        self.put((0, 50, 'chip', E))
        self.assertEqual(self.name(0, 50), 'air')
        self.put((6, 10, 'and', E))
        self.tick()
        self.chipper((7, Y, 11), 'mux2', 'Make a schematic')
        self.assertIn('Replace it?', self.inbox.mods('ask')[-1]['text'])
        n = len(self.inbox.mods('give'))
        self.answer_last(button='Replace')
        self.assertIn('and', [p['k'] for p in self.r.mods.mods['circuits'].data['chips']['mux2']['netlist']['parts']])
        self.assertEqual(len(self.inbox.mods('give')), n)

    def bus(self, x, z):
        return self.board.sim.read(self.board.built['wire_net'][(x, Y, z)])

    def names(self, places):
        return [self.name(*p).removeprefix('circuits:') for p in places]

    def test_splitter(self):
        # a 4-bit constant into the back of a splitter facing north: its bits come out in front, the highest on the
        # left. It's four blocks, put down in any order, whichever way you face for the later ones
        self.put((0, 2, 'const', N))
        self.board.set_params((0, Y, 2), v=0b1010, w=4)
        self.put((0, 1, 'wire', 0))
        self.put((1, 0, 'splitter', N))
        self.assertEqual(self.names([(1, 0)]), ['splitter_1'])
        self.put((3, 0, 'splitter', N))
        self.put((0, 0, 'splitter', S), (2, 0, 'splitter', E))
        line = [(x, 0) for x in range(5)]
        self.assertEqual(self.names(line), ['splitter_4', 'splitter_bit2', 'splitter_bit1', 'splitter_bit0', 'air'])
        self.put(*[(x, -1, 'cross', 0) for x in range(4)], *[(x, -2, 'lamp', N) for x in range(4)])
        self.tick()
        lit = lambda: [self.name(x, -2) == 'circuits:lamp_on' for x in range(4)]
        self.assertEqual(lit(), [True, False, True, False])
        self.assertEqual(
            self.board.describe((2, Y, 0))[:3],
            ['Splitter: 1 pin of 4 bits in, 4 pins of 1 bit out', 'Bit 1: 1', 'In: 1010 (= 10, 0xA) · 4 bits'],
        )
        self.board.set_params((0, Y, 2), v=0b0111)
        self.tick()
        self.assertEqual(lit(), [False, True, True, True])
        # one taken off the end: the rest is a 3-bit one
        self.r.handle(self.p, {'t': 'set', 'list': [[3, Y, 0, 'air', 0]]})
        self.tick()
        self.assertEqual(self.names(line), ['splitter_3', 'splitter_bit1', 'splitter_bit0', 'air', 'air'])
        self.assertIn('not 3', self.board.describe((0, Y, 0))[-1])
        # and one out of the middle leaves two
        self.r.handle(self.p, {'t': 'set', 'list': [[1, Y, 0, 'air', 0]]})
        self.assertEqual(self.names(line), ['splitter_1', 'air', 'splitter_1', 'air', 'air'])

    def test_a_row_has_an_end(self):
        self.put(*[(x, 0, 'splitter', N) for x in range(17)])
        self.assertEqual(self.names([(0, 0), (15, 0), (16, 0)]), ['splitter_16', 'splitter_bit0', 'air'])
        self.assertEqual(self.inbox.mods('back')[-1], {'item': 'circuits:splitter'})

    def test_worlds_with_one_for_each_size(self):
        w = self.r.world
        w.edits_from_json(
            {'0,0': [[5, 1 | N << 16], [6, 2 | N << 16]]}, ['air', 'circuits:splitter_3', 'circuits:splitter_3_1']
        )
        self.assertEqual(
            [w.reg.blocks[v & 0xFFFF].name for v in w.edits[0, 0].values()],
            ['circuits:splitter_3', 'circuits:splitter_bit1'],
        )

    def test_combiner(self):
        self.put(*[(x, 0, 'combiner', N) for x in range(3)])
        self.put(*[(x, 1, 'switch', N) for x in range(3)], (0, -1, 'wire', 0))
        self.tick()
        self.assertEqual(self.bus(0, -1), (0, 3))
        self.use(0, 1)
        self.use(2, 1)
        self.tick()
        self.assertEqual(self.bus(0, -1), (0b101, 3))

    def test_splitter_and_combiner_up_a_wall_and_in_a_chip(self):
        m = E | 1 << 2  # on the wall to the north, turned so its front points right: the row goes down
        self.r.handle(self.p, {'t': 'set', 'list': [[0, Y + 5 - i, 0, 'circuits:splitter', m] for i in range(3)]})
        self.assertEqual(
            [self.r.world.block_name(0, Y + 5 - i, 0) for i in range(3)],
            ['circuits:splitter_3', 'circuits:splitter_bit1', 'circuits:splitter_bit0'],
        )
        # x[1:0] swapped, as a chip
        self.pin(0, 12, 'pin_in', N, 'x', 2)
        self.put((0, 11, 'splitter', N), (1, 11, 'splitter', N))
        self.put((0, 10, 'not', N), (1, 10, 'cross', 0), (0, 9, 'combiner', N), (1, 9, 'combiner', N))
        self.pin(0, 8, 'pin_out', N, 'y', 2)
        self.tick()
        self.chipper((0, Y, 7), 'flip')
        chip = csim.ChipInstance(self.r.mods.mods['circuits'].data['chips']['flip']['netlist'], lambda n: None)
        self.assertEqual([chip.step([(v, 2)])[0] for v in range(4)], [(v ^ 2, 2) for v in range(4)])

    def test_chip_needs_room(self):
        self.r.mods.mods['circuits'].data['chips'] = {
            'k3': {
                'netlist': {
                    'nets': 1,
                    'parts': [{'k': 'src', 'o': [0], 'p': {'w': 1}}] * 3,
                    'inputs': [{'name': n, 'w': 1, 'part': i} for i, n in enumerate('abc')],
                    'outputs': [],
                }
            }
        }
        self.put((0, 21, 'wire', 0))  # in the way (east-facing chip grows south: z 20, 21, 22)
        self.r.handle(self.p, {'t': 'set', 'list': [[0, Y, 20, 'circuits:chip', E, 'circuits:chip.k3']]})
        self.tick()
        self.assertEqual(self.name(0, 20), 'air')
        self.assertTrue(any('needs 2 empty blocks' in c for c in self.inbox.chats()))


if __name__ == '__main__':
    unittest.main()


class WirelessTest(CircuitsTest):
    def test_wireless(self):
        """A transmitter's value comes out of every receiver on its channel, whatever its width, and a channel has one
        transmitter.
        """
        c = self.r.mods.mods['circuits']
        ch = lambda x, z: c.circuits.params((x, Y, z)).get('ch')
        self.put((0, 60, 'switch', E), (1, 60, 'transmitter', E), (0, 64, 'const', E), (1, 64, 'transmitter', E))
        self.assertEqual((ch(1, 60), ch(1, 64)), (1, 2), 'each starts on a free channel')
        self.answer_last({'ch': 1})
        self.assertIn('already has a transmitter', self.inbox.mods('ask')[-1]['lines'][0])
        self.assertEqual(ch(1, 64), 2)
        c.circuits.set_params((0, Y, 64), w=5, v=19)
        self.put((20, 60, 'receiver', E), (21, 60, 'wire', 0), (20, 64, 'receiver', E), (21, 64, 'lamp', E))
        self.assertEqual(ch(20, 64), 2)
        for z in (60, 64):
            self.use(20, z)
            self.answer_last({'ch': 1})
        # both hear it
        self.tick(3)
        self.assertEqual(self.name(21, 64), 'circuits:lamp')
        self.use(0, 60)
        self.tick(3)
        self.assertEqual((self.name(21, 64), self.name(21, 60)), ('circuits:lamp_on', 'circuits:wire_on'))
        self.use(20, 60)
        self.answer_last({'ch': 2})
        self.tick(3)
        self.assertEqual(c.circuits.sim.read(c.circuits.built['wire_net'][21, Y, 60]), (19, 5))
        self.r.handle(self.p, {'t': 'set', 'list': [[1, Y, 64, 'air', 0]]})
        self.tick(3)
        self.assertEqual(self.name(21, 60), 'circuits:wire')
        self.assertIn('Channel 2', c.circuits.describe((20, Y, 60)))


class OutpostTest(CircuitsTest):
    def plumb_barrel_to_house(self, z=60):
        """barrel - valve - pipe - pump (facing east) - pipe - valve - tank, along x; a rain sensor wired to the pump,
        and a switch wired to both valves. Returns the outpost, and functions to read and set the water in the tank
        at some x.
        """
        self.put(
            (0, z, 'outpost:rain_barrel', E),
            (1, z, 'outpost:valve', E),
            (2, z, 'outpost:pipe', 0),
            (3, z, 'outpost:pump', E),
            (4, z, 'outpost:pipe', 0),
            (5, z, 'outpost:valve', E),
            (6, z, 'outpost:tank', E),
            (2, z + 1, 'outpost:sensor_rain', E),
            (3, z + 1, 'wire', 0),
            (0, z + 2, 'switch', E),
            (1, z + 1, 'wire_blue', 0),
            (1, z + 2, 'wire_blue', 0),
            (2, z + 2, 'wire_blue', 0),
            (3, z + 2, 'wire_blue', 0),
            (4, z + 2, 'wire_blue', 0),
            (5, z + 2, 'wire_blue', 0),
            (5, z + 1, 'wire_blue', 0),
        )
        o = self.r.mods.mods['outpost']
        t = o.outpost['tanks']
        return o, lambda x: t.level(t.at((x, Y, z))), lambda x, cups: t.fill(t.at((x, Y, z)), cups)

    def say(self, text):
        self.r.handle(self.p, {'t': 'chat', 'text': text})

    def test_rain_pump_and_valves(self):
        o, level, fill = self.plumb_barrel_to_house()
        fill(6, 8)
        fill(0, 40)
        self.tick(25)
        self.assertEqual(self.name(3, 60), 'outpost:pump')
        self.assertEqual(self.name(4, 60), 'outpost:pipe')
        self.say('/outpost force raining 1')
        self.use(0, 62)
        self.tick(5)
        self.assertEqual(self.name(3, 60), 'outpost:pump_on')
        self.assertEqual(self.name(1, 60), 'outpost:valve_on')
        self.tick(60)
        self.assertGreater(level(6), 8)
        self.assertTrue(self.name(6, 60).startswith('outpost:tank_'))  # the tank shows its water
        # you can see it run through both pipes, from the west side to the east (sides count north, east, south, west)
        self.assertEqual(
            [(self.name(x, 60), self.r.world.get_meta(x, Y, 60)) for x in (2, 4)], [('outpost:pipe_wet', 3 * 6 + 1)] * 2
        )
        # the tank's one pin, on its right, says how many buckets are in it
        self.put((6, 61, 'wire', 0))
        self.tick(3)
        self.assertEqual(self.board.sim.read(self.board.built['wire_net'][(6, Y, 61)]), (level(6) // 8, 3))
        self.use(0, 62)
        self.tick(25)
        self.assertEqual((self.name(2, 60), self.name(4, 60)), ('outpost:pipe', 'outpost:pipe'))

    def test_two_tanks_together_are_one_bigger_tank(self):
        o, level, fill = self.plumb_barrel_to_house()
        fill(6, 64)
        self.put((7, 60, 'outpost:tank', E), (6, 61, 'wire', 0))
        self.tick(40)
        # the same water, level in both
        self.assertEqual((level(6), level(7)), (64, 64))
        self.assertEqual(self.name(6, 60), self.name(7, 60))
        self.assertEqual(
            self.board.sim.read(self.board.built['wire_net'][(6, Y, 61)]), (8, 4), '16 buckets need 4 bits'
        )
        self.r.handle(self.p, {'t': 'set', 'list': [[7, Y, 60, 'air', 0], [6, Y + 1, 60, 'outpost:tank', E]]})
        self.tick(40)
        self.assertEqual(level(6), 32, 'half the water went with the other tank')
        self.assertEqual(
            (self.name(6, 60), self.r.world.block_name(6, Y + 1, 60)),
            ('outpost:tank_2', 'outpost:tank'),
            'stacked, the bottom one fills first',
        )

    def test_water_by_hand_with_a_pail(self):
        o, level, fill = self.plumb_barrel_to_house()
        fill(6, 60)
        dip = lambda x, item: self.r.handle(
            self.p, {'t': 'mod', 'mod': 'outpost', 'type': 'dip', 'data': {'at': [x, Y, 60], 'item': item}}
        )
        said = lambda: self.inbox.mods('dipped')[-1]
        dip(6, 'water_pail')
        self.assertEqual((level(6), said()['becomes'], said()['text']), (64, 'wooden_pail', 'Tank: 8 of 8 buckets'))
        dip(6, 'water_pail')
        self.assertNotIn('item', said())
        self.assertIn('full', said()['text'])
        dip(6, 'wooden_pail')
        self.assertEqual((level(6), said()['becomes']), (56, 'water_pail'))
        dip(0, 'wooden_pail')
        self.assertEqual(level(0), 0)
        self.assertNotIn('item', said())
        # the pump isn't a tank
        dip(3, 'water_pail')
        self.assertEqual(level(6), 56)

    def test_the_sun_never_jumps(self):
        # by the calendar it's the middle of the night
        s = self.r.mods.mods['outpost'].outpost['state']()
        s['epoch'] -= 0.7 * 1200
        self.r.day_time = 0.05
        self.tick(700)
        self.assertAlmostEqual(self.r.day_time, 0.05 + 700 / 20 / 1200, delta=0.01)
        self.r.day_time = 0.8
        self.r.handle(self.p, {'t': 'sleep'})
        self.assertEqual(self.r.day_time, 0.02)
        self.r.day_time = 0.3
        self.r.handle(self.p, {'t': 'sleep'})
        self.assertEqual(self.r.day_time, 0.3)

    def test_a_valve_turned_by_hand(self):
        o, level, fill = self.plumb_barrel_to_house()
        fill(0, 40)
        fill(6, 0)
        self.say('/outpost force raining 1')
        self.tick(5)
        self.use(1, 60)
        self.use(5, 60)
        self.tick(5)
        self.assertEqual(
            (self.name(1, 60), self.name(5, 60)), ('outpost:valve_on',) * 2, 'it stays open though its wire says 0'
        )
        self.tick(60)
        self.assertGreater(level(6), 0)
        self.use(0, 62)
        self.tick(3)
        self.assertEqual(self.name(1, 60), 'outpost:valve_on')
        self.use(0, 62)
        self.tick(3)
        self.assertEqual(self.name(1, 60), 'outpost:valve', 'when the wire changes, the circuit has it back')

    def test_water_runs_out_of_an_open_end(self):
        o, level, fill = self.plumb_barrel_to_house()
        fill(6, 8)
        fill(0, 40)
        # no rain in the barrel, and a gap in the pipe, straight after the pump
        self.r.handle(self.p, {'t': 'set', 'list': [[4, Y, 60, 'air', 0], [0, Y + 1, 60, 'stone', 0]]})
        self.tick(25)
        self.assertIn('It runs when its pin gets a 1', self.board.describe((3, Y, 60)))
        self.say('/outpost force raining 1')
        self.use(0, 62)
        self.say('/outpost set barrel 5')
        self.tick(60)
        self.assertEqual(level(6), 8)
        self.assertLess(level(0), 40)
        self.assertEqual(
            (self.name(4, 60), self.r.world.get_meta(4, Y, 60), self.name(2, 60)),
            ('outpost:spill', 1, 'outpost:pipe_wet'),
        )
        self.assertTrue(any('open end' in l for l in self.board.describe((3, Y, 60))))
        # a pipe there, and it reaches the tank
        self.put((4, 60, 'outpost:pipe', 0))
        self.tick(60)
        self.assertGreater(level(6), 8)
        self.assertEqual(self.name(4, 60), 'outpost:pipe_wet')
        # nothing after the valve: out of the end of the pipe, round a corner, through the grass; and it stops when
        # the pump does
        self.r.handle(
            self.p,
            {
                't': 'set',
                'list': [[6, Y, 60, 'outpost:pipe', 0], [6, Y, 59, 'outpost:pipe', 0], [6, Y, 58, 'tall_grass', 0]],
            },
        )
        self.tick(25)
        self.assertEqual(
            (self.name(6, 58), self.name(6, 59), self.r.world.get_meta(6, Y, 60)),
            ('outpost:spill', 'outpost:pipe_wet', 3 * 6 + 0),
        )
        self.r.handle(
            self.p,
            {
                't': 'set',
                'list': [
                    [6, Y, 58, 'stone', 0],
                    [6, Y + 1, 59, 'stone', 0],
                    [5, Y, 59, 'stone', 0],
                    [7, Y, 59, 'stone', 0],
                ],
            },
        )
        self.tick(25)
        self.assertEqual((self.name(6, 58), self.name(6, 59)), ('stone', 'outpost:pipe'))
        self.assertIn('outlet', o.outpost['flows']())

    def test_lake_water_goes_through_the_filter(self):
        o, level, fill = self.plumb_barrel_to_house()
        fill(6, 8)
        # the lake instead of the barrel: water, an intake, and no filter yet
        self.r.handle(self.p, {'t': 'set', 'list': [[-1, Y, 60, 'water', 0]]})
        self.put((0, 60, 'outpost:intake', E))
        for f in ('raining 1', 'frozen 0', 'clogged 0'):
            self.say('/outpost force ' + f)
        self.use(0, 62)
        self.tick(30)
        self.assertIn('filter', o.outpost['flows']())
        self.put((2, 60, 'outpost:filter', E))
        self.tick(30)
        self.assertIn('Filtering lake water', o.outpost['flows']())

    def test_parts_on_a_wall(self):
        # a wall along z = -1: a switch on it with its front up, a wire above it, and a lamp above that; and a wire on
        # the ground up to a wire on the wall
        wall = 1 << 2
        at = lambda x, y, n, m: [x, y, 0, f'circuits:{n}', m]
        self.r.handle(
            self.p,
            {
                't': 'set',
                'list': [
                    *([x, y, -1, 'stone', 0] for x in range(4) for y in range(Y, Y + 4)),
                    at(0, Y, 'switch', N | wall),
                    at(0, Y + 1, 'wire', wall),
                    at(0, Y + 2, 'lamp', N | wall),
                    at(2, Y, 'wire', 0),
                    at(2, Y + 1, 'wire', wall),
                    at(2, Y + 2, 'lamp', N | wall),
                    at(3, Y, 'switch', W),
                ],
            },
        )
        self.use(0, 0)
        self.use(3, 0)
        self.tick()
        self.assertEqual([self.r.world.block_name(x, Y + 2, 0) for x in (0, 2)], ['circuits:lamp_on'] * 2)
        self.assertEqual(self.r.world.get_meta(0, Y + 2, 0), N | wall)
        # a cable in the wall behind a lamp reaches its pin too
        self.r.handle(
            self.p,
            {'t': 'set', 'list': [[5, Y + 1, -1, 'circuits:switch_on', S], [5, Y + 1, 0, 'circuits:lamp', N | wall]]},
        )
        self.tick()
        self.assertEqual(self.r.world.block_name(5, Y + 1, 0), 'circuits:lamp_on')

    def test_a_thermometer_reads_the_place_it_is_in(self):
        o = self.r.mods.mods['outpost']
        s = o.outpost['state']()
        s['places'] = {'house': [0, Y, 0, 3, Y + 3, 3]}
        self.say('/outpost force otemp -4')
        self.say('/outpost temp house 9')
        self.put(
            (1, 1, 'outpost:thermometer', N), (1, 0, 'wire', 0), (8, 8, 'outpost:thermometer', N), (8, 7, 'wire', 0)
        )
        self.tick(3)
        read = lambda x, z: self.board.sim.read(self.board.built['wire_net'][(x, Y, z)])
        self.assertEqual((read(1, 0), read(8, 7)), ((9, 5), (-4 & 31, 5)))

    def test_a_name_goes_with_the_part(self):
        self.put((0, 0, 'outpost:dial', E), (1, 0, 'wire', 0))
        self.board.set_params((0, Y, 0), name='House dial', max=3)
        self.tick()
        for _ in range(3):
            self.use(0, 0)
        self.tick()
        self.assertEqual(self.board.sim.read(self.board.built['wire_net'][(1, Y, 0)]), (3, 2))
        self.assertIn('From: House dial', self.board.describe((1, Y, 0)))
        self.use(0, 0)
        self.assertEqual(self.name(0, 0), 'outpost:dial')
        self.r.handle(self.p, {'t': 'set', 'list': [[0, Y, 0, 'air', 0]]})
        self.assertEqual(self.board.params((0, Y, 0)), {})

    def test_sols_catch_up(self):
        o = self.r.mods.mods['outpost']
        st = o.outpost['state']()
        t = o.outpost['tanks']
        self.put((0, 0, 'outpost:tank', 0), (1, 0, 'outpost:tank', 0))
        self.tick(25)
        t.fill(t.at((0, Y, 0)), 100)
        st['epoch'] -= 1300 * 1200  # it's now past the plane's water (sol 1296)
        st['lastSol'] = 1296
        self.tick(25)
        self.assertEqual(t.level(t.at((0, Y, 0))), 100 - 3 * (int(o.outpost['sol']()) - 1296))


class FabricatorTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.r = Room(self.dir, MODS, log=quiet)
        self.r.open(
            'w',
            create={'seed': 3, 'mode': 'survival', 'settings': {'worldType': 'flat', 'weather': False}, 'mods': OLD},
        )
        self.inbox = Inbox()
        self.p = self.r.join('Ada', self.inbox)
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)
        self.o = self.r.mods.mods['outpost']
        # a computer at (0, 0), its bus going east from it, and a disk drive, a Fabricator, a tester and (round a
        # corner, by cable) a radio on the north side of it
        self.place(
            (0, 0, 'outpost:computer', 0),
            *[(x, 0, 'outpost:serial_bus', 1) for x in range(1, 6)],
            (1, -1, 'outpost:disk_drive', 0),
            (2, -1, 'outpost:fabricator', 0),
            (3, -1, 'circuits:tester', 0),
            (5, -1, 'outpost:bus', 0),
            (5, -2, 'outpost:bus', 0),
            (6, -2, 'outpost:radio', 0),
            (0, 1, 'outpost:keyboard', 0),
            (-1, 0, 'outpost:screen', 0),
        )
        self.r.tick()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def place(self, *blocks):
        self.r.handle(self.p, {'t': 'set', 'list': [[x, Y, z, b, m] for x, z, b, m in blocks]})

    def box(self, x, z, slots=None):
        if slots is not None:
            self.r.handle(self.p, {'t': 'boxSet', 'at': [x, Y, z], 'slots': slots})
        return self.r.world.boxes.get(f'{x},{Y},{z}')

    def open(self, x, z):
        self.r.handle(self.p, {'t': 'boxGet', 'at': [x, Y, z]})
        return self.inbox.last('box')

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    def msg(self, type, **data):
        self.r.handle(self.p, {'t': 'mod', 'mod': 'outpost', 'type': type, 'data': {'pos': f'0,{Y},0', **data}})

    def type(self, text):
        """Type a command, and return the lines it answers with."""
        n = len(self.lines())
        self.msg('pcCmd', text=text)
        return self.lines()[n:]

    def lines(self):
        return [t for m in self.inbox.mods('pcLog') for t, _ in m['lines']]

    def sit(self):
        self.r.handle(self.p, {'t': 'use', 'at': [0, Y, 0]})

    def gives(self):
        return [
            m['data'] for m in self.inbox.got if isinstance(m, dict) and m.get('t') == 'mod' and m.get('type') == 'give'
        ]

    def fill(self):
        """The scrapped parts, out of the chest that turns up near the Fabricator and into its slots."""
        self.open(2, -1)
        chest = next(b for b in self.r.world.boxes.values() if any(s and s['item'] == 'copper_ingot' for s in b))
        return self.box(2, -1, [None] + [dict(s) for s in chest] + [None] * (10 - len(chest)))

    def stock(self):
        out = {}
        for s in self.box(2, -1)[1:10]:
            if s:
                out[s['item']] = out.get(s['item'], 0) + s['count']
        return out

    def test_devices_are_numbered_by_socket(self):
        self.sit()
        self.assertEqual(
            self.type('dev'), ['> dev', '0  Disk drive', '1  Fabricator', '2  Chip tester', '3  empty', '4  Radio']
        )
        name = lambda x: self.r.world.block_name(x, Y, 0).split(':')[1]
        self.assertEqual([name(x) for x in range(1, 6)], ['serial_bus_on'] * 3 + ['serial_bus', 'serial_bus_on'])
        self.assertEqual(self.r.world.get_meta(1, Y, 0) & 1, 0, 'it turns to run along its row')
        self.assertIn('Nothing is plugged in at 3', self.type('dev -# 3 run')[1])
        self.assertIn('Nothing is plugged in at 12', self.type('dev -# 12')[1])
        self.assertIn("I don't know", self.type('fab run')[1])
        self.assertIn("The Fabricator doesn't know \"dance\"", self.type('dev -# 1 dance')[1])
        self.place((2, -1, 'air', 0))
        self.assertEqual(self.type('dev')[2], '1  empty')
        self.assertIn('dev -# 4 link 42', '\n'.join(self.type('help')))

    def test_printing(self):
        # what the plane carried, for 3 people
        self.sit()
        self.assertEqual(self.open(2, -1)['slots'], [None] * 11, 'it starts out empty')
        got = self.fill()
        self.assertEqual(
            self.stock(), {'copper_ingot': 96, 'clay': 48, 'iron_ingot': 24, 'outpost:quartz': 12, 'glass': 6}
        )
        self.assertEqual(
            self.type('dev -# 1 run')[1:], ['to   dev 1  0001  start printing', 'from dev 1  0011  no schematic in it']
        )
        got[0] = {'item': 'outpost:schematic_and', 'count': 4}
        self.box(2, -1, got)
        self.assertEqual(self.type('dev -# 1')[1], 'from dev 1  0000  ready')
        self.assertEqual(
            self.type('dev -# 1 run 2')[1:], ['to   dev 1  0001  start printing', 'from dev 1  0001  printing 1 of 2']
        )
        self.assertIn('already printing', self.type('dev -# 1 run')[1])
        n = len(self.lines())
        self.tick(85)
        self.assertEqual(self.lines()[n:], ['from dev 1  0001  printing 2 of 2', 'from dev 1  0010  done'])
        box = self.box(2, -1)
        self.assertEqual(
            (box[10], box[0]['count']), ({'item': 'power:and', 'count': 2}, 4), 'the schematic isn\'t used up'
        )
        self.assertEqual((self.stock()['copper_ingot'], self.stock()['clay']), (90, 44))
        # something else in the way of what it makes: it waits for room, and carries on
        box = [dict(s) if s else None for s in box]
        box[0] = {'item': 'outpost:schematic_xor', 'count': 1}
        self.box(2, -1, box)
        self.assertEqual(self.type('dev -# 1 run 13')[2], 'from dev 1  0101  no room for what it made')
        # there's quartz for 12
        box[10] = None
        self.box(2, -1, box)
        self.type('dev -# 1 run 13')
        n = len(self.lines())
        self.tick(41 * 14)
        self.assertEqual(self.lines()[-1], 'from dev 1  0100  not enough material')
        self.assertEqual(self.box(2, -1)[10], {'item': 'power:xor', 'count': 12})
        self.assertNotIn('outpost:quartz', self.stock())
        # stop, and unplugged
        box = self.box(2, -1)
        box[0] = {'item': 'outpost:schematic_wire', 'count': 1}
        box[10] = None
        self.box(2, -1, box)
        self.type('dev -# 1 run 9')
        self.tick(41)
        self.assertEqual(self.type('dev -# 1 stop')[1:], ['to   dev 1  0010  stop', 'from dev 1  0000  ready'])
        self.tick(100)
        self.assertEqual(self.box(2, -1)[10], {'item': 'power:wire', 'count': 8})
        self.place((1, 0, 'air', 0))
        self.assertEqual(self.open(2, -1)['note']['text'], 'Not plugged into a computer')
        self.assertIn('no serial bus', self.type('dev')[1])

    def test_a_part_taken_out_gives_back_half(self):
        self.place((12, 2, 'circuits:and', 1))
        self.r.tick()
        self.place((12, 2, 'air', 0))
        self.r.tick()
        self.assertEqual(self.gives()[-2:], [{'item': 'copper_ingot', 'count': 1}, {'item': 'clay', 'count': 1}])

    def test_its_schematics_are_in_a_chest_beside_it(self):
        import fabricator

        self.place((20, 0, 'outpost:fabricator', 0))
        for _ in range(2):
            self.open(20, 0)
        chests = [k for k in self.r.world.boxes if self.r.world.block_name(*map(int, k.split(','))) == 'spruce_chest']
        self.assertEqual(chests, [f'21,{Y},0', f'19,{Y},0'], 'one of schematics and one of materials, once')
        plans = [x['item'] for x in self.r.world.boxes[chests[0]]]
        self.assertLessEqual(len(plans), 27)
        self.assertEqual(
            set(fabricator.PLANS) - set(plans),
            {
                'outpost:schematic_terminal',
                'outpost:schematic_tester',
                'outpost:schematic_disk',
                'outpost:schematic_transmitter',
                'outpost:schematic_receiver',
                'outpost:schematic_battery',
                'outpost:schematic_daylight',
                'outpost:schematic_radio',
                'outpost:schematic_soldering_iron',
            },
        )
        for plan, item in fabricator.PLANS.items():
            self.assertEqual(self.r.registry.items[plan]['plan'], item)
            self.assertIn(item, self.r.registry.items)

    def chip(self):
        P = lambda k, i=(), o=(), **p: {'k': k, 'i': list(i), 'o': list(o), 'p': p}
        self.r.mods.mods['circuits'].data['chips'] = {
            'nand2': {
                'netlist': {
                    'nets': 3,
                    'parts': [P('src', o=[0]), P('src', o=[1]), P('nand', [0, 1], [2])],
                    'inputs': [{'name': 'a', 'w': 1, 'part': 0}, {'name': 'b', 'w': 1, 'part': 1}],
                    'outputs': [{'name': 'y', 'w': 1, 'net': 2}],
                }
            }
        }
        for n in ('chip', 'schematic'):
            self.r.new_item(f'circuits:{n}.nand2', display='nand2', stack=16)

    def test_chips_cost_their_parts(self):
        self.chip()
        self.sit()
        self.fill()
        for plan in ('circuits:schematic.nand2', 'circuits:chip.nand2'):  # copies, from a schematic or a chip
            box = self.box(2, -1)
            box[0] = {'item': plan, 'count': 1}
            self.box(2, -1, box)
            self.type('dev -# 1 run')
            self.tick(41)
        self.assertEqual(self.box(2, -1)[10], {'item': 'circuits:chip.nand2', 'count': 2})
        self.assertEqual((self.stock()['copper_ingot'], self.stock()['clay']), (92, 46))
        # placing one costs nothing more, and it comes out whole
        self.r.handle(self.p, {'t': 'set', 'list': [[12, Y, 5, 'circuits:chip', 1, 'circuits:chip.nand2']]})
        self.r.tick()
        self.assertEqual(self.r.world.block_name(12, Y, 6), 'circuits:chip')
        self.place((12, 5, 'air', 0))
        self.r.tick()
        self.assertEqual(self.gives(), [])
        self.assertEqual(self.inbox.mods('back')[-1], {'item': 'circuits:chip.nand2'})
        # the Circuit Chipper makes one from the pack, or hands over the schematic
        self.msg('make', plan='circuits:schematic.nand2', mine={'copper_ingot': 5, 'clay': 1})
        self.assertEqual(
            self.gives()[-1], {'item': 'circuits:chip.nand2', 'count': 1, 'take': {'copper_ingot': 2, 'clay': 1}}
        )
        self.msg('make', plan='circuits:schematic.nand2', mine={'copper_ingot': 1})
        self.assertEqual(self.gives()[-1]['item'], 'circuits:schematic.nand2')

    def test_a_chip_in_the_tester(self):
        self.chip()
        self.sit()
        self.assertIn('no chip', self.type('dev -# 2 test lab2_mux')[1])
        self.box(3, -1, [{'item': 'circuits:chip.nand2', 'count': 1}])
        self.assertEqual(self.type('dev -# 2')[1], 'The chip in it is nand2.')
        self.assertTrue(any('no input named s' in t for t in self.type('dev -# 2 test lab2_mux')))
        self.assertEqual(self.r.world.block_name(3, Y, -1), 'circuits:tester_fail')
        self.assertEqual(self.box(3, -1)[0]['item'], 'circuits:chip.nand2', 'it stays in')
        self.assertTrue(any(t.startswith('lab4_adder5') for t in self.type('dev -# 2 test')))
        self.assertEqual(len(self.type('dev -# 2 test lab4')), 7)
        self.assertIn('no test bench', self.type('dev -# 2 test lab9')[1])
        self.box(3, -1, [None])
        self.assertEqual(self.r.world.block_name(3, Y, -1), 'circuits:tester')

    def test_disks(self):
        self.sit()
        self.assertIn('no disk', self.type('dev -# 0 open')[1])
        self.box(1, -1, [{'item': 'outpost:disk', 'count': 1}])
        self.assertEqual(self.r.world.block_name(1, Y, -1), 'outpost:disk_drive_in')
        self.assertIn('blank', self.type('dev -# 0 run')[1])
        self.assertIn('nothing to save', self.type('dev -# 0 save x')[1])
        self.type('dev -# 0 open')
        self.assertEqual(
            self.inbox.mods('pcEdit')[-1], {'pos': f'0,{Y},0', 'source': '', 'name': '', 'save': 'dev -# 0 save'}
        )
        src = 'main: li $t0, 0xFFFF8000\n li $t1, 0xFF0000\n sw $t1, 0($t0)\nloop: j loop\n'
        self.msg('pcBuf', source=src)
        self.assertIn("aren't saved", self.type('dev -# 0 eject')[1])
        self.assertIn('Give it a name', self.type('dev -# 0 save')[1])
        self.assertEqual(self.type('dev -# 0 save red')[1], 'Saved red: 4 lines.')
        self.assertEqual(self.box(1, -1)[0]['item'], 'outpost:disk.red')
        self.type('dev -# 0 run')
        self.tick(4)
        now = self.inbox.mods('pc')[-1]
        self.assertEqual((now['running'], now['name']), (True, 'red'))
        self.assertIn('Ctrl+C', self.type('dev')[1])
        shown = [m for m in self.inbox.mods('pc') if m.get('screen')][-1]
        self.assertEqual(__import__('base64').b64decode(shown['screen'])[:3], b'\xff\0\0')
        self.msg('pcStop')
        self.assertEqual((self.lines()[-1], self.inbox.mods('pc')[-1]['running']), ('Stopped.', False))
        self.assertIn('no label "colour"', '\n'.join(self.type('dev -# 0 test lab7_colour')))
        self.type('dev -# 0 eject')
        self.assertEqual(self.gives()[-1], {'item': 'outpost:disk.red', 'count': 1})
        self.assertEqual(self.r.world.block_name(1, Y, -1), 'outpost:disk_drive')
        self.box(1, -1, [{'item': 'outpost:disk', 'count': 1}])
        self.type('dev -# 0 open')
        self.assertEqual(self.inbox.mods('pcEdit')[-1]['source'], '')
        self.msg('pcBuf', source='main: bad')
        self.assertIn('another disk called red', self.type('dev -# 0 save red')[1])
        self.type('dev -# 0 save b')
        self.assertIn("doesn't assemble", self.type('dev -# 0 run')[1])
        self.r.save()
        r2 = Room(self.dir, MODS, log=quiet)
        r2.open('w')
        self.assertEqual(r2.registry.items['outpost:disk.red']['label'], 'red')
        self.assertEqual(r2.mods.mods['outpost'].data['programs']['red'], src)

    def test_radio(self):
        self.sit()
        self.place((10, 10, 'outpost:robot', 0))
        link = self.o.data['robot']['link']
        self.assertEqual(self.type('dev -# 4')[1], 'The radio is on link 0. It hears nothing.')
        self.assertEqual(self.type(f'dev -# 4 link {link}')[1], f'The radio is on link {link}. It can hear the robot.')
        self.type('dev -# 4 send 4')
        self.assertEqual(self.r.world.get_meta(10, Y, 10) & 3, 1)
        got = self.type('dev -# 4 read')
        self.assertEqual((got[1], len(got)), ('FF', 18))
        self.assertIn('07', got[2 + 8].split())
        self.assertIn('0 to 255', self.type('dev -# 4 link 300')[1])
