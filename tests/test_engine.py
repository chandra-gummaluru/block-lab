"""The engine: same worlds as the original JavaScript version, block rules, saving."""

import hashlib
import numpy as np
from blocklab.worldgen import HEIGHT
import unittest

from blocklab.registry import Registry
from blocklab.world import World, make_world
from blocklab.worldgen import Generator
from blocklab.noise import Rng, hash3

REG = Registry.load()
B = REG.B


class TestWorldgen(unittest.TestCase):
    def test_chunks_stay_the_same(self):
        # fingerprints of a few chunks: a change to these changes the land in everybody's worlds. (Last changed when
        # more wild plants came.)
        for seed, cx, cz, md5 in [
            (99, 0, 0, 'e5d269d8d003f3cfca7446c94eb0e77e'),
            (1234, 0, 0, 'c735c24c80f9865fd60b44c2afb0a1e4'),
            (-5, 0, 0, '476b0b83efbc5d12da7185dd054758ea'),
            (1234, 5, 10, '774f77fa376a5e4a777350a4ca2353b5'),
        ]:
            data, *_ = Generator(REG, seed).generate(cx, cz)
            self.assertEqual(
                hashlib.md5(data.astype('uint8').tobytes()).hexdigest(), md5, f'seed {seed} chunk {cx},{cz}'
            )

    def test_scalar_and_array_column_info_agree(self):
        g = Generator(REG, 4242)
        import numpy as np

        xs, zs = np.arange(-300, 300, 7), np.arange(-200, 400, 7)[: len(np.arange(-300, 300, 7))]
        v = g.column_info_v(xs, zs)
        for i, (x, z) in enumerate(zip(xs.tolist(), zs.tolist())):
            s = g.column_info(x, z)
            self.assertEqual((s[0], s[7]), (int(v['h'][i]), int(v['biome'][i])))

    def test_flat_and_empty_worlds(self):
        data, *_ = Generator(REG, 1, 'flat').generate(3, -2)
        self.assertEqual(
            [data[y * 256] for y in (0, 1, 37, 40, 41)], [B['bedrock'], B['stone'], B['dirt'], B['grass'], 0]
        )
        data, *_ = Generator(REG, 1, 'empty').generate(0, 0)
        self.assertEqual(data[40 * 256], B['stone'])
        data, *_ = Generator(REG, 1, 'empty').generate(3, 3)
        self.assertFalse(data.any())

    def test_random_numbers_repeat(self):
        a, b = Rng(5), Rng(5)
        self.assertEqual([a() for _ in range(5)], [b() for _ in range(5)])
        self.assertEqual(hash3(1, 2, 3, 4), hash3(1, 2, 3, 4))


class TestRules(unittest.TestCase):
    def setUp(self):
        self.w = make_world(REG, 5, {'worldType': 'flat'})
        for cx in range(-2, 3):
            for cz in range(-2, 3):
                self.w.chunk(cx, cz)

    def run_ticks(self, n):
        for _ in range(n):
            self.w.tick()

    def test_water_spreads_from_a_source_and_drains_when_removed(self):
        w = self.w
        w.set_block(0, 41, 0, B['water'])
        self.run_ticks(80)
        self.assertEqual(w.get_block(5, 41, 0), B['water'])
        self.assertEqual(w.get_meta(5, 41, 0), 5)
        self.assertEqual(w.get_block(8, 41, 0), 0, 'flows 7 blocks at most')
        w.set_block(0, 41, 0, 0)
        self.run_ticks(120)
        self.assertEqual(sum(1 for x in range(-8, 9) for z in range(-8, 9) if w.get_block(x, 41, z) == B['water']), 0)

    def test_sand_falls_and_plants_need_ground(self):
        w = self.w
        w.set_block(3, 45, 3, B['sand'])
        w.set_block(6, 41, 6, B['flower_red'])
        w.set_block(6, 40, 6, 0)
        self.run_ticks(30)
        self.assertEqual(w.get_block(3, 41, 3), B['sand'])
        self.assertEqual(w.get_block(6, 41, 6), 0)

    def test_saving_keeps_changes_and_translates_block_ids(self):
        w = self.w
        w.set_block(1, 41, 1, B['glass'])
        w.set_block(2, 41, 1, B['torch'])
        d = w.to_json()
        d['blockNames'] = list(reversed(d['blockNames']))  # pretend the file was made with another block order
        n = len(d['blockNames'])
        d['edits'] = {k: [[i, (n - 1 - (v & 255)) | (v & ~255)] for i, v in lst] for k, lst in d['edits'].items()}
        w2 = World.from_json(REG, d)
        w2.chunk(0, 0)
        self.assertEqual(w2.get_block(1, 41, 1), B['glass'])
        self.assertEqual(w2.get_block(2, 41, 1), B['torch'])

    def test_recipes(self):
        g = [None] * 9
        g[4] = 'log'
        self.assertEqual(REG.match_recipe(g, 3)['out'], ['planks', 4])
        g = [None, 'planks', None, None, 'planks', None, None, None, None]
        self.assertEqual(REG.match_recipe(g, 3)['out'], ['stick', 4])


if __name__ == '__main__':
    unittest.main()


class TestSaveFormats(unittest.TestCase):
    def test_old_one_byte_saves_still_load(self):
        # version 3 packed id | meta << 8; version 4 packs id | meta << 16 (block ids are 16-bit now)
        names = REG.names()
        old = {
            'format': 'blocklab-world',
            'version': 3,
            'seed': 5,
            'tick': 0,
            'blockNames': names,
            'edits': {'0,0': [[100, B['glass'] | (7 << 8)], [101, B['stone']]]},
        }
        w = World.from_json(REG, old)
        ch = w.chunk(0, 0)
        self.assertEqual((ch.data[100], ch.meta[100], ch.data[101]), (B['glass'], 7, B['stone']))
        again = World.from_json(REG, w.to_json())
        ch2 = again.chunk(0, 0)
        self.assertEqual(again.to_json()['version'], 4)
        self.assertEqual((ch2.data[100], ch2.meta[100], ch2.data[101]), (B['glass'], 7, B['stone']))

    def test_ids_past_255(self):
        from blocklab.registry import Registry

        r = Registry.load()
        for i in range(300):
            r.define_block(f'test_block_{i}', tex='stone')
        w = World(r, 3)
        w.chunk(0, 0)
        hi = r.B['test_block_299']
        self.assertGreater(hi, 255)
        w.set_block(1, 70, 1, hi, 9)
        again = World.from_json(r, w.to_json())
        ch = again.chunk(0, 0)
        i = 1 + 1 * 16 + 70 * 256
        self.assertEqual((ch.data[i], ch.meta[i]), (hi, 9))


class TestContent(unittest.TestCase):
    def test_metals(self):
        r = Registry.load()
        for m in ('copper', 'tin', 'zinc', 'lead', 'silver', 'gold', 'bronze', 'brass', 'steel'):
            self.assertIn(f'{m}_ingot', r.items)
            self.assertIn(f'{m}_block', r.B)
        self.assertEqual(r.items['steel_pickaxe']['tool']['tier'], 4)
        self.assertEqual(r.items['bronze_pickaxe']['tool']['tier'], 3)
        self.assertEqual(r.blocks[r.B['gold_ore']].tier, 3)
        self.assertIn('fuel', r.items['charcoal']['tags'])
        bronze = next(x for x in r.recipes if x.get('out', [None])[0] == 'bronze_ingot')
        self.assertEqual((bronze['station'], bronze['out'][1], bronze['time'] > 0), ('furnace', 4, True))
        self.assertTrue(any(x.get('station') == 'anvil' and x['out'][0] == 'iron_pickaxe' for x in r.recipes))
        self.assertFalse(
            any(x.get('pattern') and x['out'][0] == 'iron_pickaxe' for x in r.recipes), 'iron tools are forged now'
        )

    def test_furniture(self):
        r = Registry.load()
        c = {b['name']: b for b in r.to_client()['blocks']}
        for w in ('oak', 'walnut', 'teak'):
            for f in ('door', 'trapdoor', 'fence', 'fence_gate', 'table', 'chair', 'bench', 'shelves', 'chest'):
                self.assertIn(f'{w}_{f}', c)
        self.assertTrue(c['oak_door']['model']['door'] and c['oak_door']['toggle'])
        self.assertEqual(
            (c['oak_chest']['container'], c['barrel']['container'], c['oak_shelves']['container']), (27, 27, 9)
        )
        self.assertTrue(c['ladder']['climb'] and c['red_bed']['sleep'])
        self.assertEqual(c['lantern']['light'], 14)
        self.assertTrue(
            any(x.get('station') == 'carpenters_bench' and x['out'][0] == 'cherry_chair' for x in r.recipes)
        )

    def test_farming_and_food(self):
        r = Registry.load()
        from blocklab import rules

        rules.install(r)
        w = World(r, 5, {'worldType': 'flat'})
        w.chunk(0, 0)
        w.chunk(-1, 0)
        w.chunk(0, -1)
        w.chunk(-1, -1)
        B = r.B
        y = 39
        while w.get_block(4, y + 1, 4):
            y += 1
        w.set_block(4, y, 4, B['farmland'])
        w.process_updates()
        self.assertEqual(w.get_block(4, y, 4), B['farmland'], 'no water: dry')
        w.set_block(7, y, 4, B['water'])
        r.blocks[B['farmland']].on_random_tick(w, 4, y, 4)
        self.assertEqual(w.get_block(4, y, 4), B['farmland_wet'], 'water 3 blocks away: wet')
        w.set_block(4, y + 1, 4, B['wheat_crop_0'])
        w.process_updates()
        crop = r.blocks[B['wheat_crop_0']]
        for _ in range(3):
            crop = r.blocks[w.get_block(4, y + 1, 4)]
            crop.on_random_tick(w, 4, y + 1, 4)
        self.assertEqual(w.block_name(4, y + 1, 4), 'wheat_crop_3', 'grows every chance on wet soil')
        w.set_block(4, y, 4, B['stone'])
        w.process_updates()
        self.assertEqual(w.get_block(4, y + 1, 4), 0, 'no soil: the crop goes')
        self.assertEqual(r.items['potato']['plant'], 'potato_crop_0')
        self.assertEqual(r.items['wheat_seeds']['plant'], 'wheat_crop_0')
        self.assertEqual(r.items['tomato_soup']['food']['empty'], 'wooden_bowl')
        dough = next(x for x in r.recipes if x['out'][0] == 'dough')
        self.assertEqual((dough['station'], dough['back']), ('kitchen_counter', ['flask_empty', 1]))
        bread = next(x for x in r.recipes if x['out'][0] == 'bread')
        self.assertEqual((bread['station'], bread['time'] > 0, ['fuel', 1] in bread['in']), ('oven', True, True))
        self.assertTrue(any('wheat_crop_3' in v for v in r.wild_crops.values()))

    def test_ores_and_trees_grow_in_new_worlds(self):
        r = Registry.load()
        names = {b.id: b.name for b in r.blocks}
        g = Generator(r, 1234, geology=True)
        seen = {}
        for cx in range(-30, 31, 6):
            for cz in range(-30, 31, 6):
                d = g.generate(cx, cz)[0].reshape(HEIGHT, 16 * 16)
                for b in np.unique(d):
                    seen.setdefault(names[int(b)], []).append(int(np.nonzero((d == b).any(axis=1))[0].max()))
        for ore in ('copper_ore', 'tin_ore', 'gold_ore', 'silver_ore'):
            self.assertIn(ore, seen)
        self.assertLessEqual(max(seen['gold_ore']), 30, 'gold lies deep')
        self.assertGreaterEqual(
            len(
                {
                    'maple_log',
                    'ash_log',
                    'beech_log',
                    'walnut_log',
                    'cherry_log',
                    'pine_log',
                    'cedar_log',
                    'larch_log',
                    'teak_log',
                }
                & set(seen)
            ),
            6,
        )

    def test_families_are_complete_and_consistent(self):
        r = Registry.load()
        self.assertGreater(len(r.blocks), 300)
        for rec in r.recipes:  # every recipe names things that exist
            ins = rec.get('in') or [
                [i, 1] for i in (rec.get('shapeless') or [x for row in rec.get('pattern', []) for x in row]) if i
            ]
            tags = {t for i in r.items.values() for t in i.get('tags', ())}
            for it, _ in ins:
                self.assertTrue(it in r.items or it in tags, f'{rec}')
            self.assertIn(rec['out'][0], r.items)
        c = r.to_client()
        self.assertEqual(
            {k for k in c['stations']},
            {
                'sawbench',
                'masons_bench',
                'kiln',
                'furnace',
                'dye_vat',
                'anvil',
                'carpenters_bench',
                'quern',
                'kitchen_counter',
                'oven',
                'stove',
            },
        )
        shaped = {b['name']: b.get('shape') for b in c['blocks'] if b.get('shape')}
        self.assertEqual(shaped['granite_brick_stairs'], 'stairs')
        self.assertEqual(shaped['glass_pane'], 'pane')
        self.assertFalse(r.opaque[r.B['oak_slab']])
        self.assertTrue(r.solid[r.B['oak_slab']])
        # glass and iron are made in the furnace now, not on the crafting grid
        self.assertIsNone(r.match_recipe(['sand', 'coal'] + [None] * 7, 3))
        self.assertTrue(any(x.get('station') == 'furnace' and x['out'][0] == 'glass' for x in r.recipes))
        # any planks work where the crafting table asks for planks; a log makes its own planks
        self.assertEqual(
            r.match_recipe(['cherry_planks', None, None, 'walnut_planks', None, None, None, None, None], 3)['out'][0],
            'stick',
        )
        self.assertEqual(r.match_recipe(['walnut_log'] + [None] * 8, 3)['out'][0], 'walnut_planks')

    def test_geology_only_in_new_worlds(self):
        old = World.from_json(
            REG,
            {'format': 'blocklab-world', 'version': 3, 'seed': 1234, 'settings': {'worldType': 'normal'}, 'edits': {}},
        )
        new = World(REG, 1234)
        self.assertFalse(old.gen.geology)
        self.assertTrue(new.gen.geology)
        plain, *_ = Generator(REG, 1234).generate(0, 0)
        # unchanged terrain in old worlds
        self.assertEqual(bytes(old.chunk(0, 0).data), plain.astype('<u2').tobytes())
        rocks = {
            REG.B[n] for n in ('granite', 'diorite', 'andesite', 'limestone', 'slate', 'shale', 'marble', 'basalt')
        }
        found = set()
        for cx in range(-3, 3):
            d, *_ = new.gen.generate(cx * 5, 0)
            found |= rocks & set(int(v) for v in set(d.tolist()))
        self.assertGreaterEqual(len(found), 4)
