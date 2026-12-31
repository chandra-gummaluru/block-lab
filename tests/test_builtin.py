"""What's part of every world though it's built like a mod, and the one real mod: what CSC258's labs add."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab import mods
from blocklab.hardware import Devices, Fault
from blocklab.room import Room
from blocklab.server import ROOT


class BuiltIn(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: None)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def new(self, name='w', **kw):
        self.r.open(name, create={'seed': 3, 'settings': {'worldType': 'flat'}, **kw})
        return self.r

    def saved(self, name='w'):
        self.r.save()
        return json.loads((self.dir / f'{name}.json').read_text())

    def test_every_world_has_it(self):
        self.assertEqual(sorted(mods.find_mods(ROOT / 'mods')), ['csc258'])
        r = self.new(mods=[])
        for b in ('circuits:lamp', 'power:generator', 'outpost:pump', 'outpost:computer', 'machines:water_wheel'):
            self.assertIn(b, r.registry.B)
        self.assertEqual(self.saved()['mods'], [], 'nothing to list: they come with the game')
        # turning everything off doesn't take them away
        r = Room(self.dir, ROOT / 'mods', mod_ids=[], log=lambda *a: None)
        r.open('v', create={'seed': 1, 'settings': {'worldType': 'flat'}})
        self.assertEqual(r.mod_ids, list(mods.ORDER))

    def test_the_story_is_only_in_worlds_that_tell_it(self):
        r = self.new()
        self.assertEqual((r.story, r.cold), (None, None))
        self.assertNotIn('outpost', r.mods.commands)
        self.assertEqual([b.id for b in r.books.shelf()], ['game:guide'])
        made = {x['out'][0] for x in r.registry.recipes if isinstance(x.get('out'), list)}
        for item in ('outpost:fabricator', 'outpost:computer', 'power:generator'):
            self.assertIn(item, made, 'no plane brought one, so you can make one')
        for _ in range(25):
            r.tick()
        self.assertFalse(r.world.settings['dayLength'])
        r = self.new('s', settings={'worldType': 'flat', 'story': mods.STORY})
        self.assertIn('outpost', r.mods.commands)
        self.assertIn('outpost:manual', [b.id for b in r.books.shelf()])

    def test_what_cant_be_crafted_is_a_setting(self):
        r = self.new()
        got = []
        p = r.join('Ada', got.append)
        last = lambda t: [m for m in got if isinstance(m, dict) and m['t'] == t][-1]
        self.assertEqual(last('welcome')['world']['settings']['uncraftable'], [])
        r.single = True
        r.handle(p, {'t': 'admin', 'op': 'settings', 'value': {'uncraftable': ['glass']}})
        self.assertEqual(last('clock')['settings']['uncraftable'], ['glass'], 'everybody hears of it')
        self.assertEqual(self.saved()['settings']['uncraftable'], ['glass'])
        # a furnace is the server's
        r.world.chunk(0, 0)
        r.handle(p, {'t': 'set', 'list': [[2, 41, 2, 'furnace', 0]]})
        slots = [{'item': 'sand', 'count': 2}, *[None] * 5, {'item': 'coal', 'count': 1}]
        r.handle(p, {'t': 'boxSet', 'at': [2, 41, 2], 'slots': slots})
        r.handle(p, {'t': 'boxTurn', 'at': [2, 41, 2]})
        self.assertFalse(r.world.jobs['2,41,2']['on'])
        # staff's list for a course's world comes before the world's own
        r.uncraftable_here = []
        r.handle(p, {'t': 'boxTurn', 'at': [2, 41, 2]})
        self.assertTrue(r.world.jobs['2,41,2']['on'])
        # the world of the labs has one: what the plane brought
        d = json.loads((ROOT / 'sites' / 'wired-to-survive-hut.json').read_text())
        for item in ('outpost:fabricator', 'power:generator', 'lantern'):
            self.assertIn(item, d['settings']['uncraftable'])
            self.assertIn(item, r.registry.items)

    def test_every_recipe_can_be_made(self):
        reg = self.new().registry
        tags = {t for i in reg.items.values() for t in i.get('tags', [])}
        for r in reg.recipes:
            wants = [i for row in r.get('pattern', []) for i in row if i] + list(r.get('shapeless', []))
            wants += [i for i, _ in r.get('in', [])]
            for i in wants:
                self.assertTrue(i in reg.items or i in tags, (i, r['out']))

    def test_every_bench_recipe_has_a_shape(self):
        """A grid of three by three, with as many of each thing in it as the recipe says; and nothing's shape is another's,
        but for what's made of one plank, one ingot or one rod.
        """
        from collections import Counter

        from blocklab.benches import BENCHES

        shapes = {}
        for r in self.new().registry.recipes:
            if r.get('station') not in BENCHES:
                continue
            rows = r['pattern']
            self.assertTrue(len(rows) <= 3 and all(len(row) <= 3 for row in rows), r)
            self.assertEqual(Counter(x for row in rows for x in row if x), Counter(dict(map(tuple, r['in']))), r)
            shapes.setdefault((r['station'], str(rows)), set()).add(r['out'][0])
        for (_, rows), outs in shapes.items():
            if len(outs) > 1:
                self.assertRegex(rows, r"^\[\['(planks|\w+_ingot|\w+_rod)'\]\]$")

    def test_worlds_from_before(self):
        """They asked for each of these by name."""
        self.new()
        f = self.dir / 'w.json'
        d = self.saved()
        for k in ('story', 'electricity'):
            d['settings'].pop(k, None)
        d['mods'] = [{'id': m, 'version': '0'} for m in ('circuits', 'machines', 'outpost')]
        f.write_text(json.dumps(d))
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: None)
        self.r.open('w')
        self.assertEqual((self.r.story, self.r.electric), (mods.STORY, False))
        self.assertEqual(self.r.added_mods(), ['csc258'])
        d = self.saved()
        self.assertEqual([m['id'] for m in d['mods']], ['csc258'])
        # and it stays that way once it's saved the new way
        self.r.open('w')
        self.assertEqual((self.r.story, self.r.electric), (mods.STORY, False))

    def test_the_computer_without_a_language(self):
        for has, want in (([], 'needs a mod'), (['csc258'], 'no label "main"')):
            r = self.new(mode='creative', mods=has)
            got = []
            p = r.join('Ada', got.append)
            put = [
                [0, 41, 0, 'outpost:computer', 0],
                [1, 41, 0, 'outpost:serial_bus', 1],
                [1, 41, -1, 'outpost:disk_drive', 0],
            ]
            r.world.chunk(0, 0), r.world.chunk(0, -1)
            r.handle(p, {'t': 'set', 'list': put})
            r.handle(p, {'t': 'boxSet', 'at': [1, 41, -1], 'slots': [{'item': 'outpost:disk', 'count': 1}]})
            r.handle(p, {'t': 'use', 'at': [0, 41, 0]})
            msg = lambda type, **d: r.handle(
                p, {'t': 'mod', 'mod': 'outpost', 'type': type, 'data': {'pos': '0,41,0', **d}}
            )
            msg('pcCmd', text='dev -# 0 open')
            msg('pcBuf', source='nop')
            msg('pcCmd', text='dev -# 0 save hello')
            msg('pcCmd', text='dev -# 0 run')
            msg('pcCmd', text='help')
            said = '\n'.join(
                t for m in got if isinstance(m, dict) and m.get('type') == 'pcLog' for t, _ in m['data']['lines']
            )
            self.assertIn('Saved hello', said)
            self.assertIn(want, said)
            self.assertEqual('run it (Ctrl+C' in said, bool(has))
            self.assertEqual('lab7_colour' in said, bool(has))

    def test_benches_come_with_the_mod(self):
        for has, n in ((['csc258'], 30), ([], 0)):
            r = self.new(mods=has)
            self.assertGreaterEqual(len(r.mods.benches), n)
            said = r.mods.commands['benches'][2]([], None)
            self.assertIn('lab2_mux' if n else 'no test benches', said)
        # a world saved while the mod was called something else
        for had in (['assembly'], ['circuits'], ['csc258']):
            self.assertEqual(mods.settle(had, {})[0], ['csc258'])

    def test_programs(self):
        start = self.new(mods=['csc258']).mods.language['start']
        cpu = start('main: li $t0, 5\n li $v0, 10\n syscall', Devices())
        cpu.run(10)
        self.assertTrue(cpu.halted)
        with self.assertRaises(Fault):
            start('main: frobnicate $t0', Devices())


if __name__ == '__main__':
    unittest.main()
