"""The animals of a shared world: the server's, and the same for everybody."""
import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.wildlife import LAND, MOST

ROOT = Path(__file__).resolve().parent.parent


class WildlifeTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()); shutil.copy(ROOT / 'sites' / 'wired-to-survive-hut.json', self.dir / 'hut.json')
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: None); self.r.open('hut'); self.w = self.r.wildlife; self.w.rng.seed(5); self.r.day_time = .2; self.r.world.settings.update(weather=False, daylight=False)
        self.a, self.b = [], []; self.p = self.r.join('Ada', self.a.append); self.q = self.r.join('Bo', self.b.append)
        for p in (self.p, self.q): self.move(p, -4, 57, -12)
        self.r.world.chunks.clear()
        for cx in range(-4, 4):
            for cz in range(-5, 4): self.r.world.chunk(cx, cz)
        self.r._unload_far = lambda: None

    def tearDown(self): shutil.rmtree(self.dir)
    def move(self, p, x, y, z): self.r.handle(p, {'t': 'move', 'p': [x, y, z], 'yaw': 0, 'pitch': 0})
    def tick(self, n):
        for _ in range(n): self.r.tick()
    def seen(self, got):
        """What a browser knows from the messages it got."""
        out = {}
        for m in got:
            if isinstance(m, dict) and m['t'] == 'wild':
                for i in m.get('gone', []): out.pop(i, None)
                for e in m.get('list', []): out[e[0]] = e
        return out

    def test_everybody_has_the_same_ones(self):
        self.tick(1200); kinds = {c.kind for c in self.w.all.values()}; self.assertTrue({'deer', 'bird', 'duck'} <= kinds, kinds); self.assertGreater(len(self.w.all), 20)
        a, b = self.seen(self.a), self.seen(self.b); self.assertEqual(a, b); self.assertEqual(set(a), set(self.w.all))
        got = []; self.r.join('Cy', got.append); c = self.seen(got); self.assertEqual({k: v[1:3] for k, v in c.items()}, {k: v[1:3] for k, v in a.items()}, 'someone who comes later too')
        self.assertLess(sum(len(json.dumps(m)) for m in self.a if isinstance(m, dict) and m['t'] == 'wild') / 60, 6000, 'bytes a second')

    def test_they_stay_on_the_ground_and_out_of_the_house(self):
        for _ in range(150):
            self.tick(10)
            for c in self.w.all.values():
                x, y, z = self.w.at(c); cx, cz = math.floor(x), math.floor(z)
                if c.group == 'land':
                    self.assertFalse(-5 <= x <= 6 and -32 <= z <= -20 and y > 56, (c.kind, x, y, z))
                    if c.mode == 'rest': self.assertTrue(self.w.stands(cx, round(y), cz, c.tall), (c.kind, x, y, z))
                    else:
                        for p, q in zip(c.path, c.path[1:]): self.assertLessEqual(abs(p[1] - q[1]), 2); self.assertLess(math.hypot(p[0] - q[0], p[2] - q[2]), 1.5 if p != c.path[0] else 2.3)
                elif c.kind in ('duck', 'fish'): self.assertTrue(self.w.wet(cx, math.floor(y - .1), cz), (c.kind, x, y, z))

    def add(self, kind, dx, dz):
        x, z = math.floor(self.p.pos[0]) + dx, math.floor(self.p.pos[2]) + dz; tall = LAND[kind][2]
        x, y, z = min(((i, y, j) for i in range(x - 8, x + 9) for j in range(z - 3, z + 9) if (y := self.w.ground(i, j)) and self.w.stands(i, y, j, tall)), key=lambda q: math.hypot(q[0] - x, q[2] - z)); return self.w.add(kind, x + .5, y, z + .5)

    def test_hitting_one(self):
        self.w.manage = lambda: None; d = self.add('deer', 2, 1); self.tick(1); self.move(self.p, *self.w.at(d)); self.r.handle(self.p, {'t': 'wild', 'op': 'hit', 'id': d.id, 'n': 3}); self.assertEqual(d.hp, 5); self.assertEqual(self.b[-1], {'t': 'wild', 'hurt': d.id})
        self.r.handle(self.p, {'t': 'wild', 'op': 'hit', 'id': d.id, 'n': 99}); self.tick(1); self.assertNotIn(d.id, self.w.all); self.assertNotIn(d.id, self.seen(self.b))
        self.assertEqual([m['drops'][0][0] for m in self.a if isinstance(m, dict) and 'drops' in m], ['raw_meat']); self.assertFalse([m for m in self.b if isinstance(m, dict) and 'drops' in m], 'it\'s theirs, not everybody\'s')
        far = self.add('fox', 2, 1); self.move(self.q, 60, 57, 40); self.r.handle(self.q, {'t': 'wild', 'op': 'hit', 'id': far.id, 'n': 3}); self.assertEqual(far.hp, 6)

    def test_two_that_are_fed_have_a_baby(self):
        self.w.manage = lambda: None; self.w.look_out = lambda: None; a, b = self.add('rabbit', 1, 1), self.add('rabbit', 3, 1); self.tick(1)
        for c in (a, b): self.r.handle(self.p, {'t': 'wild', 'op': 'feed', 'id': c.id, 'item': 'carrot'})
        self.assertEqual(sum(1 for m in self.a if isinstance(m, dict) and m.get('ok')), 2)
        for _ in range(60):
            self.tick(10)
            if len(self.w.all) == 3: break
        self.assertEqual(len(self.w.all), 3); baby = next(c for c in self.w.all.values() if c.born is not None); self.assertLess(self.w.entry(baby)[9], .2)
        self.r.handle(self.p, {'t': 'wild', 'op': 'feed', 'id': a.id, 'item': 'carrot'}); self.assertFalse(self.a[-1]['ok'], 'not again so soon')

    def test_only_where_they_belong(self):
        self.tick(400); self.assertTrue(self.w.all); self.r.world.settings['animals'] = False; self.tick(1); self.assertEqual((self.w.all, self.seen(self.a)), ({}, {}))
        self.r.world.settings['animals'] = True; self.r.day_time = .75; self.tick(400); self.assertFalse({'bee', 'butterfly', 'bird'} & {c.kind for c in self.w.all.values()}, 'they sleep at night')
        self.r.leave(self.p); self.r.leave(self.q); self.tick(1); self.assertEqual(self.w.all, {})

    def test_it_costs_little(self):
        import time
        self.tick(1000); t = time.perf_counter()
        for _ in range(400): self.w.tick(); self.r.world.tick_count += 1
        self.assertLess((time.perf_counter() - t) / 400, .003); self.assertLessEqual(len([c for c in self.w.all.values() if c.kind in LAND]), MOST['land'] + 4)
