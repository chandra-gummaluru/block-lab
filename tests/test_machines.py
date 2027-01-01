"""Machines: wheels, motors, lifts, carts and boats in a real world, with and without circuits."""

import math
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
Y = 41  # just above a flat world's ground


class Inbox(list):
    __call__ = list.append

    def mods(self, type):
        return [m['data'] for m in self if isinstance(m, dict) and m.get('t') == 'mod' and m.get('type') == type]

    def chats(self):
        return [m['text'] for m in self if isinstance(m, dict) and m.get('t') == 'chat']


class MachinesTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.r = Room(self.dir, MODS, log=lambda *a: self.log.append(a))
        self.log = []
        self.r.open(
            'w',
            create={
                'seed': 3,
                'mode': 'creative',
                'settings': {'worldType': 'flat', 'weather': False},
                'mods': ['circuits', 'machines'],
            },
        )
        self.in_ = Inbox()
        self.p = self.r.join('Ada', self.in_)
        self.load()

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual([a for a in self.log if '[error]' in str(a)], [])

    def load(self):
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.r.world.chunk(cx, cz)

    def put(self, x, y, z, n, m=0):
        self.assertTrue(self.r.world.set_block(x, y, z, self.r.registry.B[n], m))

    def name(self, x, y, z):
        return self.r.world.block_name(x, y, z)

    def use(self, x, y, z, p=None):
        self.r.handle(p or self.p, {'t': 'use', 'at': [x, y, z]})

    def send(self, type, data, p=None):
        self.r.handle(p or self.p, {'t': 'mod', 'mod': 'machines', 'type': type, 'data': data})

    def tick(self, n=1):
        for _ in range(n):
            self.r.tick()

    @property
    def all(self):
        return self.r.mods.data.get('machines', {}).get('machines', {})

    def one(self):
        self.assertEqual(len(self.all), 1)
        return next(iter(self.all.values()))

    def snap(self, x0, y0, z0, x1, y1, z1):
        w = self.r.world
        return {
            (x, y, z): (w.block_name(x, y, z), w.get_meta(x, y, z))
            for x in range(x0, x1)
            for y in range(y0, y1)
            for z in range(z0, z1)
            if w.get_block(x, y, z)
        }

    # ----- wheels -----
    def wheel(self, r=3, n='planks', at=(0, Y + 6, 0)):
        """A disc in the y-z plane at x=0 with the axle on its east side (facing west, into the wheel)."""
        x, y, z = at
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if math.hypot(a, b) < r + 0.3:
                    self.put(x, y + a, z + b, n)
        self.put(x + 1, y, z, 'machines:axle', 3)
        return x + 1, y, z

    def test_wheel_turns_in_falling_water_and_goes_back_exactly(self):
        ax = self.wheel()
        before = self.snap(-3, Y, -8, 3, Y + 14, 8)
        self.use(*ax)
        m = self.one()
        self.assertEqual(self.name(0, Y + 6, 0), 'air')
        self.assertEqual(len(m['blocks']), 37)
        self.tick(70)
        self.assertIn('nothing is pushing it', self.in_.chats()[-1])
        self.assertEqual(m['speed'], 0)
        # water falling past its +z side turns that side down; the other side turns it the other way
        for y in range(Y, Y + 9):
            self.put(0, y, 4, 'water', 8)
        # (the column has no source: hold it still for the test)
        self.r.world.clear_updates()
        self.r.mods.emit
        for f in (4, -4):
            for y in range(Y, Y + 9):
                self.put(0, y, -f, 'air')
                self.put(0, y, f, 'water', 8)
            self.r.world.clear_updates()
            for _ in range(30):
                self.r.mods.emit('tick', self.r.world.tick_count)
                self.r.world.tick_count += 1
            self.assertGreater(m['target'] * f, 0.5, 'the side the water falls on goes down')
        for y in range(Y, Y + 9):
            self.put(0, y, -4, 'air')
        self.use(*ax)
        self.assertEqual(self.all, {})
        self.assertEqual(self.snap(-3, Y, -8, 3, Y + 14, 8), before)

    def test_wind_needs_sails_high_in_the_open(self):
        ax = self.wheel(n='white_wool' if 'white_wool' in self.r.registry.B else 'wool')
        self.use(*ax)
        self.tick(40)
        calm = self.one()['target']
        self.assertGreater(calm, 0)
        self.r.weather = 'storm'
        self.tick(40)
        self.assertGreater(self.one()['target'], calm)
        for x in range(-5, 5):
            # a roof over it
            for z in range(-5, 6):
                self.put(x, Y + 14, z, 'planks')
        self.tick(40)
        self.assertEqual(self.one()['target'], 0)

    def test_wheel_refuses_a_building_and_survives_a_broken_axle(self):
        for y in range(Y, Y + 15):
            for z in range(-14, 15):
                self.put(0, y, z, 'planks')
        self.put(1, Y + 5, 0, 'machines:axle', 3)
        self.use(1, Y + 5, 0)
        self.assertEqual(self.all, {})
        self.assertIn('bigger', self.in_.chats()[-1])
        for y in range(Y, Y + 15):
            for z in range(-14, 15):
                self.put(0, y, z, 'air')
        ax = self.wheel()
        self.use(*ax)
        self.one()
        self.put(*ax, 'air')
        self.tick(2)
        self.assertEqual(self.all, {})
        self.assertEqual(self.name(0, Y + 6, 0), 'planks')

    def test_wheel_leaves_the_dam_and_its_pond_alone(self):
        ax = self.wheel()
        # touching the rim
        for y in range(Y, Y + 9):
            self.put(0, y, 4, 'stone_bricks')
        self.put(0, Y + 9, 4, 'water')
        self.use(*ax)
        self.assertEqual(len(self.one()['blocks']), 37)
        self.assertEqual(self.name(0, Y + 6, 4), 'stone_bricks')
        self.assertEqual([p for p in self.snap(-2, Y, -4, 2, Y + 9, 4) if self.name(*p) == 'water'], [])

    def test_wheel_on_a_wall_is_the_side_that_stands_free(self):
        ax = self.wheel(r=4)
        for y in range(Y + 4, Y + 9):  # a small plank wall behind the axle, part of a building
            for z in range(-2, 3):
                self.put(2, y, z, 'planks')
            for x in range(3, 6):
                self.put(x, y, -2, 'planks')
                self.put(x, y, 2, 'planks')
        self.use(*ax)
        self.assertEqual(self.one()['centre'], [0, Y + 6, 0])
        self.assertEqual(self.name(2, Y + 6, 0), 'planks')

    def test_motor_and_speed_gauge_with_wires(self):
        x, y, z = self.wheel(at=(0, Y + 4, 0))
        self.put(x, y, z, 'machines:motor', 3)
        self.put(x, y - 1, z, 'circuits:wire')
        self.put(x + 1, y - 1, z, 'circuits:switch', 3)
        self.put(x, y, z + 1, 'machines:speed', 2)
        self.put(x, y, z + 2, 'circuits:wire')
        self.put(x, y, z + 3, 'circuits:lamp', 2)
        self.tick(3)
        self.use(x, y, z)
        self.tick(40)
        self.assertEqual(self.one()['speed'], 0, 'its wire says 0')
        self.use(x + 1, y - 1, z)
        self.tick(120)
        self.assertGreater(self.one()['speed'], 1)
        self.assertEqual(self.name(x, y, z), 'machines:motor_on')
        self.assertEqual(self.name(x, y, z + 3), 'circuits:lamp_on', 'the gauge reads more than 0')

    def test_ready_made_wheel_gears_and_brake(self):
        self.put(0, Y + 5, 0, 'machines:water_wheel', 1)  # faces east: its axle runs along x
        for y in range(Y + 1, Y + 9):
            self.put(0, y, 4, 'water', 8)
        self.put(1, Y + 5, 0, 'machines:shaft', 1)
        self.put(2, Y + 5, 0, 'machines:cog', 1)
        self.put(3, Y + 6, 0, 'machines:cog_flat')
        self.put(3, Y + 7, 0, 'machines:shaft_up')
        self.put(3, Y + 8, 0, 'machines:millstone')
        self.put(2, Y + 5, 2, 'machines:cog', 1)
        self.put(9, Y + 5, 0, 'machines:cog', 1)
        self.r.world.clear_updates()
        em = lambda n: [self.r.mods.emit('tick', self.r.world.tick_count + i) for i in range(n)]
        em(41)
        m = self.one()
        self.assertGreater(m['target'], 0.5)
        mid = next(iter(self.all))
        g = {(x, y - Y, z): (w, s) for x, y, z, _, _, w, s in self.in_.mods('gears')[-1]}
        self.assertEqual(g[1, 5, 0], (mid, 1))
        self.assertEqual(g[2, 5, 0], (mid, 1))
        self.assertEqual(g[2, 5, 2], (mid, -1), 'meshed on a parallel shaft: the other way')
        self.assertEqual(
            {g[p] for p in ((3, 6, 0), (3, 7, 0), (3, 8, 0))}, {(mid, 1)}, 'round the corner and up to the millstone'
        )
        self.assertEqual(g[9, 5, 0], (None, 0))
        self.use(0, Y + 5, 0)
        self.assertEqual(m['target'], 0)
        self.use(0, Y + 5, 0)
        self.assertGreater(m['target'], 0.5)
        self.put(0, Y + 3, 1, 'stone')
        em(21)
        self.assertEqual(m['target'], 0, 'blocked')
        self.put(0, Y + 5, 0, 'air')
        self.assertEqual(self.all, {})
        em(1)
        self.assertEqual({x[5] for x in self.in_.mods('gears')[-1]}, {None})

    # ----- moving water, and electricity -----
    def noria(self):
        """A water wheel driven by water falling past its far side, its rim in a pool, and troughs beside its top:
        along, down a step, to a pail.
        """
        self.put(0, Y + 5, 0, 'machines:water_wheel', 1)
        for z in (-1, 0, 1):
            self.put(0, Y + 1, z, 'water')
        for z in range(-1, 5):
            self.put(2, Y + 8, z, 'machines:trough')
        self.put(2, Y + 7, 5, 'machines:trough')
        self.put(3, Y + 6, 5, 'wooden_pail')
        self.put(6, Y + 8, 0, 'machines:trough')

    def stream(self, on):
        for y in range(Y + 2, Y + 9):
            self.put(0, y, 4, 'water' if on else 'air', 8 if on else 0)

    def beat(self, n):  # the mods' ticks alone: the test's water stays where it was put
        for _ in range(n):
            self.r.world.clear_updates()
            self.r.mods.emit('tick', self.r.world.tick_count)
            self.r.world.tick_count += 1

    def test_water_wheel_lifts_water_only_while_it_turns(self):
        self.noria()
        run = lambda: [self.name(2, Y + 8, z).split(':')[1] for z in range(-1, 5)]
        self.beat(120)
        self.assertEqual(set(run()), {'trough'}, 'standing still')
        self.stream(True)
        self.use(0, Y + 5, 0)
        self.beat(200)
        self.assertEqual(set(run()), {'trough'}, 'its brake is on')
        self.use(0, Y + 5, 0)
        self.beat(300)
        self.assertEqual(set(run()), {'trough_wet'})
        self.assertEqual(
            (self.name(2, Y + 7, 5), self.name(3, Y + 6, 5), self.name(6, Y + 8, 0)),
            ('machines:trough_wet', 'water_pail', 'machines:trough'),
        )
        self.put(0, Y + 3, 1, 'stone')
        self.beat(300)
        self.assertEqual(set(run()), {'trough'}, 'something is jammed in it')
        self.put(0, Y + 3, 1, 'air')
        self.beat(300)
        self.assertEqual(set(run()), {'trough_wet'})
        for z in (-1, 0, 1):
            self.put(0, Y + 1, z, 'air')
        for y in (Y + 1, Y + 2, Y + 3):
            self.put(0, y, 4, 'air')
        self.beat(60)
        self.assertEqual(set(run()), {'trough'}, 'turning, but with nothing to lift')

    def test_trough_waters_a_field(self):
        self.put(0, Y - 1, 0, 'farmland')
        self.r.world.reg.block('farmland').on_random_tick(self.r.world, 0, Y - 1, 0)
        self.assertEqual(self.name(0, Y - 1, 0).split('_')[0], 'farmland')
        self.put(3, Y, 0, 'machines:trough_wet')
        self.r.world.reg.block('farmland').on_update(self.r.world, 0, Y - 1, 0)
        self.assertEqual(self.name(0, Y - 1, 0), 'farmland_wet')

    def test_circuits_run_on_the_windmill_when_the_world_says_so(self):
        self.put(5, Y, 5, 'circuits:switch_on', 1)
        self.put(6, Y, 5, 'circuits:wire')
        self.put(7, Y, 5, 'circuits:lamp', 1)
        lit = lambda: self.name(7, Y, 5) == 'circuits:lamp_on'
        self.tick(5)
        self.assertTrue(lit(), 'no generator needed until staff say so')
        self.r.handle(self.p, {'t': 'chat', 'text': '/machines power on'})
        self.tick(15)
        self.assertFalse(lit())
        self.put(0, Y + 10, 0, 'machines:sails', 1)
        self.put(1, Y + 10, 0, 'machines:shaft', 1)
        self.put(2, Y + 10, 0, 'machines:generator', 1)
        self.r.weather = 'storm'
        self.tick(120)
        self.assertTrue(lit())
        self.assertEqual(self.name(2, Y + 10, 0), 'machines:generator_on')
        self.use(0, Y + 10, 0)
        self.tick(200)
        self.assertFalse(lit(), 'the brake is on')
        self.assertEqual(self.name(5, Y, 5), 'circuits:switch_on')
        self.use(0, Y + 10, 0)
        self.tick(120)
        self.assertTrue(lit())
        self.put(2, Y + 10, 0, 'air')
        self.tick(15)
        self.assertFalse(lit())
        self.r.handle(self.p, {'t': 'chat', 'text': '/machines power off'})
        self.tick(5)
        self.assertTrue(lit())

    def test_the_wind_drops_now_and_then_but_not_in_rain(self):
        self.put(0, Y + 10, 0, 'machines:sails', 1)
        m = self.one()
        w = self.r.world
        share = {}
        for weather in ('clear', 'rain', 'storm'):
            self.r.weather = weather
            got = []
            for t in range(0, 40000, 200):
                w.tick_count = t + int(next(iter(self.all))) % 20
                self.r.mods.emit('tick', w.tick_count)
                got.append(m['target'] > 0)
            share[weather] = sum(got) / len(got)
        self.assertTrue(0.6 < share['clear'] < 0.9, share)
        self.assertEqual((share['rain'], share['storm']), (1, 1))

    # ----- lifts -----
    def lift(self, wired=False):
        """A 3x3 platform over a base at (0, Y, 0), with call buttons for floors 0, 5 and 9."""
        self.put(0, Y, 0, 'machines:lift')
        for x in (-1, 0, 1):
            for z in (-1, 0, 1):
                self.put(x, Y + 1, z, 'machines:platform', 1)
        self.put(-1, Y + 2, -1, 'oak_fence')
        for f in (0, 5, 9):
            self.put(3, Y + 1 + f, 0, 'planks')
            self.put(3, Y + 2 + f, 0, 'machines:call', 1)

    def test_lift_calls_rides_and_parks(self):
        self.p.pos = (9, Y, 9)
        self.lift()
        self.use(3, Y + 7, 0)
        m = self.one()
        self.assertEqual((m['to'], len(m['blocks'])), (5, 10))
        self.assertEqual(self.name(3, Y + 7, 0), 'machines:call_on')
        self.tick(20)
        self.assertAlmostEqual(m['off'], 2.5, delta=0.2)
        self.tick(40)
        self.assertEqual((m['off'], m['blocks']), (5, None))
        self.assertEqual(
            (self.name(0, Y + 6, 0), self.name(-1, Y + 7, -1), self.name(0, Y + 1, 0)),
            ('machines:platform', 'oak_fence', 'air'),
        )
        self.assertEqual(self.r.world.get_meta(0, Y + 6, 0), 1)
        self.assertEqual(self.name(3, Y + 7, 0), 'machines:call')
        parked = max(i for i, m2 in enumerate(self.in_) if isinstance(m2, dict) and m2.get('type') == 'machine')
        self.assertTrue(
            any(
                b[:3] == [0, Y + 6, 0] and b[3] == 'machines:platform'
                for m2 in self.in_[:parked]
                if isinstance(m2, dict) and m2.get('t') == 'blocks'
                for b in m2['list']
            ),
            'the blocks come back before the moving platform goes',
        )
        for f in (0, 9):
            self.use(3, Y + 2 + f, 0)
            self.tick(120)
        self.assertEqual(m['off'], 9)
        self.use(1, Y + 10, 1)
        self.tick(120)
        self.assertEqual(m['off'], 0, 'right-clicking the platform at the top goes back down')

    def test_riding_an_unused_lift_finds_its_floors(self):
        self.lift()
        self.p.pos = (9, Y, 9)
        for want in (5, 9, 0):
            off = next((m['off'] for m in self.all.values()), 0)
            self.use(0, Y + 1 + int(off), 0)
            self.tick(150)
            self.assertEqual(self.one()['off'], want)

    def test_lift_stops_for_blocks_and_people(self):
        self.lift()
        self.put(1, Y + 8, 1, 'stone')
        self.use(3, Y + 11, 0)
        self.tick(200)
        m = self.one()
        self.assertEqual((m['off'], m['blocks']), (6, None))
        self.assertEqual(self.name(1, Y + 8, 1), 'stone')
        self.p.pos = (0.5, Y + 1.0, 0.5)
        self.use(3, Y + 2, 0)
        self.tick(200)
        self.assertGreater(m['off'], 0.5, 'it waits for someone underneath')
        self.p.pos = (9, Y, 9)
        self.tick(200)
        self.assertEqual(m['off'], 0)

    def test_lift_run_by_a_circuit(self):
        self.lift()
        self.put(0, Y, 1, 'circuits:wire')
        self.put(0, Y, 2, 'circuits:switch', 0)
        # for floor 3
        self.put(2, Y + 5, 0, 'machines:floor', 2)
        self.put(2, Y + 5, 1, 'circuits:wire')
        self.put(2, Y + 5, 2, 'circuits:lamp', 2)
        self.tick(3)
        self.use(3, Y + 7, 0)
        self.tick(60)
        self.assertEqual(self.name(3, Y + 7, 0), 'machines:call_on')
        self.assertEqual(self.r.mods.data['machines']['machines'] and [m['off'] for m in self.all.values()], [0])
        self.use(0, Y, 2)
        seen = 0
        for _ in range(60):
            self.tick()
            seen |= self.name(2, Y + 5, 2) == 'circuits:lamp_on'
        self.assertTrue(seen, 'the floor sensor lights as the platform goes by')
        self.use(0, Y, 2)
        self.tick(20)
        m = next(iter(self.all.values()))
        self.assertIsNone(m['blocks'])
        self.assertEqual(m['off'], int(m['off']))
        self.assertGreater(m['off'], 5)

    # ----- ropes -----
    def pool(self, x=0, z=0, y=Y - 1):
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                self.put(x + dx, y, z + dz, 'water')

    def test_pail_fills_when_it_is_let_down_into_water(self):
        self.p.pos = (9, Y, 9)
        self.pool()
        self.put(0, Y + 6, 0, 'machines:pulley', 1)
        self.put(0, Y + 5, 0, 'wooden_pail')
        self.put(2, Y + 4, 0, 'machines:crank', 3)
        self.tick(2)
        m = self.one()
        self.assertEqual(m['crank'], [2, Y + 4, 0])
        self.use(2, Y + 4, 0)
        self.assertEqual((m['to'], m['dir']), (6, 1))
        self.assertEqual(self.name(0, Y + 5, 0), 'air')
        self.tick(100)
        self.assertEqual((m['off'], m['dir'], m['blocks'][0][3]), (6, 0, 'water_pail'))
        self.assertEqual(self.name(0, Y - 1, 0), 'water', 'the water is still there')
        self.assertEqual(self.r.world.get_meta(0, Y - 1, 0), 0)
        # saved while it's down there
        self.r.close()
        self.r.open('w')
        self.load()
        m = self.one()
        self.use(2, Y + 4, 0)
        self.tick(100)
        self.assertEqual((m['off'], m['blocks']), (0, None))
        self.assertEqual(self.name(0, Y + 5, 0), 'water_pail')
        # stopped part way: ordinary blocks again
        self.use(0, Y + 6, 0)
        self.tick(20)
        self.use(0, Y + 6, 0)
        self.tick(20)
        self.assertEqual((m['off'], m['blocks'], self.name(0, Y + 3, 0)), (2, None, 'water_pail'))
        self.put(0, Y + 6, 0, 'air')
        self.tick(2)
        self.assertEqual(self.all, {})
        self.assertEqual(self.name(0, Y + 3, 0), 'water_pail')

    def test_pail_fills_by_itself_beside_water_and_on_a_lift(self):
        self.pool()
        self.put(0, Y - 1, 0, 'wooden_pail')
        self.put(4, Y, 0, 'wooden_pail')
        self.tick(3)
        self.assertEqual((self.name(0, Y - 1, 0), self.name(4, Y, 0)), ('water_pail', 'wooden_pail'))
        self.lift()
        self.put(1, Y + 2, 0, 'wooden_pail')
        self.p.pos = (9, Y, 9)
        self.use(3, Y + 7, 0)
        self.put(1, Y + 5, 0, 'water')
        self.r.world.clear_updates()
        self.tick(60)
        self.assertEqual(self.name(1, Y + 7, 0), 'water_pail')

    def test_rope_lifts_anything_loose(self):
        self.put(0, Y + 8, 0, 'machines:pulley')
        self.put(0, Y, 0, 'planks')
        self.put(1, Y, 0, 'planks')
        self.p.pos = (9, Y, 9)
        self.use(0, Y + 8, 0)
        self.tick(140)
        m = self.one()
        self.assertEqual((m['off'], m['blocks']), (6, None), 'an empty hook comes to rest on the load')
        self.use(0, Y + 8, 0)
        self.use(0, Y + 8, 0)
        self.assertEqual((len(m['blocks']), m['to']), (2, 0), 'holding the button is one turn, not two')
        self.tick(160)
        self.assertEqual(
            (self.name(0, Y + 7, 0), self.name(1, Y + 7, 0), self.name(0, Y, 0)), ('planks', 'planks', 'air')
        )
        self.p.pos = (0.5, Y, 0.5)
        self.use(0, Y + 8, 0)
        self.tick(200)
        self.assertGreater(m['off'], 3)
        self.assertLess(m['off'], 6, 'it waits above someone')
        self.p.pos = (9, Y, 9)
        self.tick(60)
        self.assertEqual(m['off'], 7)
        for x in range(2, 40):
            self.put(x, Y, 0, 'planks')
        self.use(0, Y + 8, 0)
        self.assertIsNone(m['blocks'])
        self.assertIn('lifted', self.in_.chats()[-1])

    def test_rope_run_by_a_circuit(self):
        self.pool()
        self.put(0, Y + 6, 0, 'machines:pulley', 1)
        self.put(0, Y + 5, 0, 'wooden_pail')
        self.put(0, Y + 6, 1, 'circuits:wire')
        self.put(0, Y + 6, 2, 'circuits:switch')
        self.tick(20)
        m = self.one()
        self.assertEqual(m['off'], 0)
        self.use(0, Y + 6, 0)
        self.assertEqual(m['dir'], 0)
        self.assertIn('circuit', self.in_.chats()[-1])
        m.update(off=3.0)
        self.put(0, Y + 5, 0, 'air')
        self.put(0, Y + 2, 0, 'wooden_pail')
        self.use(0, Y + 6, 2)
        self.tick(80)
        self.assertEqual((m['off'], self.name(0, Y + 5, 0)), (0, 'wooden_pail'), '1 winds it up')

    def test_well_is_built_works_and_can_be_taken_away(self):
        for x in range(-7, 8):
            for z in range(-7, 8):
                for y in range(Y, Y + 6):
                    self.put(x, y, z, 'dirt' if y < Y + 5 else 'grass')
        self.put(3, Y + 6, 2, 'tall_grass')
        box = (-7, Y - 14, -7, 8, Y + 16, 8)
        before = self.snap(*box)
        self.r.handle(self.p, {'t': 'chat', 'text': f'/machines well 0 {Y + 5} 0'})
        self.tick(40)
        self.assertEqual(self.name(0, Y + 8, 0), 'wooden_pail')
        self.assertEqual(self.name(0, Y - 3, 0), 'water')
        dry = {p for p, (n, _) in self.snap(-1, Y - 5, -1, 2, Y + 6, 2).items() if n == 'water'}
        self.assertEqual(len(dry), 15, 'the water stays where it is')
        self.p.pos = (6, Y + 6, 6)
        self.use(2, Y + 7, 0)
        self.tick(220)
        self.assertEqual(self.one()['blocks'][0][3], 'water_pail')
        self.use(2, Y + 7, 0)
        self.tick(220)
        self.assertEqual(self.name(0, Y + 8, 0), 'water_pail')
        self.r.handle(self.p, {'t': 'chat', 'text': '/machines well undo'})
        self.tick(3)
        # (buried grass turns to dirt by itself)
        self.assertEqual(self.all, {})
        after = self.snap(*box)
        soil = lambda d: {k: ('dirt', 0) if v[0] == 'grass' else v for k, v in d.items()}
        self.assertEqual({k: v for k, v in soil(after).items() if soil(before).get(k) != v}, {})
        self.assertEqual(set(before) - set(after), set())

    # ----- carts and boats -----
    def cart(self, x=0, z=0):
        for dx, dz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            self.put(x + dx, Y, z + dz, 'machines:wheel')
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                self.put(x + dx, Y + 1, z + dz, 'oak_slab')
        self.put(x, Y + 2, z, 'machines:seat', 0)
        self.put(x + 1, Y + 2, z + 1, 'machines:seat', 0)
        self.put(x - 1, Y + 2, z - 1, 'oak_stairs', 1)

    def test_cart_drives_turns_and_parks_as_blocks(self):
        self.cart()
        self.use(0, Y + 2, 0)
        m = self.one()
        mid = next(iter(self.all))
        self.assertTrue(m['land'])
        self.assertEqual(m['pos'], [0.5, Y, 0.5])
        self.assertEqual(self.name(0, Y + 1, 0), 'air')
        bo_in = Inbox()
        bo = self.r.join('Bo', bo_in)
        self.send('hello', None, bo)
        self.assertEqual(bo_in.mods('machine')[-1]['riders'], {0: self.p.id})
        self.send('drive', {'id': mid, 'pos': [3.5, Y, 0.5], 'yaw': 0}, bo)
        self.assertEqual(m['pos'][0], 0.5, 'only the driver drives')
        self.send('use', {'id': mid, 'seat': 0}, bo)
        self.assertEqual(bo_in.mods('machine')[-1]['riders'], {0: self.p.id, 1: bo.id})
        self.send('drive', {'id': mid, 'pos': [90, Y, 0.5], 'yaw': 0})
        self.assertEqual(m['pos'][0], 0.5, 'no jumping across the map')
        self.send('drive', {'id': mid, 'pos': [6.4, Y, 3.6], 'yaw': -math.pi / 2 + 0.1})
        self.assertEqual(bo_in.mods('vehicle')[-1][1:4], [6.4, Y, 3.6])
        self.send('out', None)
        self.assertIn(mid, self.all, 'Bo is still in it, and drives now')
        self.assertEqual(bo_in.mods('machine')[-1]['riders'], {0: bo.id})
        self.r.leave(bo)
        self.assertEqual(self.all, {})
        self.assertEqual(
            (self.name(6, Y + 2, 3), self.r.world.get_meta(6, Y + 2, 3)), ('machines:seat', 1), 'facing east now'
        )
        self.assertEqual((self.name(7, Y + 2, 2), self.r.world.get_meta(7, Y + 2, 2)), ('oak_stairs', 2))

    def test_cart_needs_wheels_and_a_gap(self):
        self.put(0, Y, 0, 'planks')
        self.put(0, Y + 1, 0, 'machines:seat')
        self.use(0, Y + 1, 0)
        self.assertEqual(self.all, {})
        self.assertIn('two wheels', self.in_.chats()[-1])
        self.cart(8, 0)
        for z in range(-8, 9):
            self.put(10, Y + 1, z, 'stone_bricks')
        self.use(8, Y + 2, 0)
        self.assertEqual(self.all, {})
        self.assertIn('too big', self.in_.chats()[-1])

    def test_cart_with_no_room_to_park_waits(self):
        self.cart()
        self.use(0, Y + 2, 0)
        mid = next(iter(self.all))
        self.put(9, Y + 1, 0, 'stone_bricks')
        self.send('drive', {'id': mid, 'pos': [8.5, Y, 0.5], 'yaw': 0})
        self.send('out', None)
        self.assertIn(mid, self.all)
        self.assertEqual(self.name(9, Y + 1, 0), 'stone_bricks')
        self.send('use', {'id': mid, 'seat': 0})
        self.send('drive', {'id': mid, 'pos': [4.5, Y, 0.5], 'yaw': 0})
        self.send('out', None)
        self.assertEqual(self.all, {})
        self.assertEqual(self.name(4, Y + 2, 0), 'machines:seat')

    def pond(self):
        for x in range(-8, 9):
            for z in range(-4, 5):
                self.put(x, Y - 1, z, 'water')
        self.r.world.clear_updates()

    def test_a_rowing_boat(self):
        self.pond()
        self.send('launch', {'model': 'rowboat', 'at': [0.5, Y - 1, 0.5], 'yaw': 1})
        mid = next(iter(self.all))
        ps = [self.p, *(self.r.join(n, Inbox()) for n in ('Bo', 'Cy', 'Di', 'Ed'))]
        for p in ps:
            self.r.handle(p, {'t': 'mod', 'mod': 'machines', 'type': 'use', 'data': {'id': mid}})
        said = self.in_.mods('machine')[-1]['riders']
        self.assertEqual(said, {i: p.id for i, p in enumerate(ps[:4])}, 'four, and no more')
        self.send('drive', {'id': mid, 'pos': [3.2, Y - 1, 0.7], 'yaw': 2})
        self.send('take', {'id': mid})
        self.assertIn(mid, self.all, 'not with people in it')
        for p in ps:
            self.r.handle(p, {'t': 'mod', 'mod': 'machines', 'type': 'out', 'data': None})
        self.assertEqual(self.all[mid]['pos'], [3.2, Y - 1, 0.7], 'it stays where it is')
        self.send('take', {'id': mid})
        self.assertEqual(self.all, {})
        self.assertIn('machines:rowboat', [d['item'] for d in self.r.drops.all.values()])

    def test_a_cargo_boat_keeps_its_cargo(self):
        self.pond()
        self.send('launch', {'model': 'cargo_boat', 'at': [0.5, Y - 1, 0.5], 'yaw': 0})
        mid = next(iter(self.all))
        at = [int(mid), -1, 0]
        self.r.handle(self.p, {'t': 'boxSet', 'at': at, 'slots': [{'item': 'apple', 'count': 3}]})
        self.r.handle(self.p, {'t': 'boxSet', 'at': [99, -1, 0], 'slots': [{'item': 'apple', 'count': 3}]})
        self.assertEqual([k for k in self.r.world.boxes], [f'{mid},-1,0'], 'and there are no others')
        self.tick(210)
        self.r.close()
        self.r.open('w')
        self.load()
        self.send('hello', None)
        self.r.handle(self.p, {'t': 'boxGet', 'at': at})
        got = [m for m in self.in_ if isinstance(m, dict) and m.get('t') == 'box'][-1]['slots']
        self.assertEqual((got[0]['item'], got[0]['count'], len(got)), ('apple', 3, 27))
        self.send('take', {'id': mid})
        self.assertEqual(self.r.world.boxes, {})
        self.assertEqual({d['item'] for d in self.r.drops.all.values()}, {'machines:cargo_boat', 'apple'})

    def test_a_chest_goes_with_the_boat(self):
        for x in range(-8, 9):
            for z in range(-4, 5):
                self.put(x, Y - 1, z, 'water')
        for x in (-1, 0, 1):
            self.put(x, Y - 1, 0, 'planks')
        self.put(0, Y, 0, 'machines:seat')
        self.put(1, Y, 0, 'oak_chest')
        self.r.world.boxes[f'1,{Y},0'] = [None, {'item': 'apple', 'count': 3}]
        self.r.world.clear_updates()
        self.use(0, Y, 0)
        mid = next(iter(self.all))
        self.assertEqual(self.r.world.boxes, {})
        self.send('drive', {'id': mid, 'pos': [4.5, Y - 1, 0.5], 'yaw': 0})
        self.send('out', None)
        self.assertEqual(self.name(5, Y, 0), 'oak_chest')
        self.assertEqual(self.r.world.boxes, {f'5,{Y},0': [None, {'item': 'apple', 'count': 3}]})

    def test_boat_leaves_water_behind(self):
        for x in range(-6, 7):
            for z in range(-6, 7):
                self.put(x, Y - 1, z, 'water')
        for x in (-1, 0, 1):
            for z in (-2, -1, 0, 1, 2):
                self.put(x, Y - 1, z, 'planks')
        self.put(0, Y, 1, 'machines:seat')
        self.r.world.clear_updates()
        self.use(0, Y, 1)
        self.assertFalse(self.one()['land'])
        self.assertEqual(
            {(self.name(x, Y - 1, z), self.r.world.get_meta(x, Y - 1, z)) for x in (-1, 0, 1) for z in range(-2, 3)},
            {('water', 0)},
        )
        self.send('out', None)
        self.assertEqual(self.name(0, Y - 1, 0), 'planks')

    # ----- saving -----
    def test_machines_are_saved_as_they_are(self):
        self.lift()
        self.use(3, Y + 11, 0)
        self.tick(20)
        ax = self.wheel(at=(-10, Y + 6, 0))
        self.use(*ax)
        self.r.close()
        self.r.open('w')
        self.load()
        self.p.wanted, self.p.sent = [], set()
        self.assertEqual(sorted(m['kind'] for m in self.all.values()), ['lift', 'wheel'])
        self.tick(100)
        lift = next(m for m in self.all.values() if m['kind'] == 'lift')
        self.assertEqual((lift['off'], lift['blocks']), (9, None))
        self.r.handle(self.p, {'t': 'chat', 'text': '/machines stop'})
        self.assertEqual([m['kind'] for m in self.all.values()], ['lift'])
        self.assertEqual(self.name(-10, Y + 6, 0), 'planks')


if __name__ == '__main__':
    unittest.main()
