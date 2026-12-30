"""The Survival Guide says what the game does: its numbers are checked against the game's own."""

import re
import unittest
from pathlib import Path

from blocklab import fires, wildlife
from blocklab.registry import Registry

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'blocklab' / 'guide' / 'guide.md').read_text(encoding='utf-8')
# on one line, so that its layout doesn't matter
js = lambda name: ' '.join((ROOT / 'web' / 'js' / f'{name}.js').read_text(encoding='utf-8').split())


class GuideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Registry.load()

    def says(self, *words):
        for w in words:
            self.assertIn(w, TEXT)

    def block(self, n):
        return self.g.blocks[self.g.B[n]]

    def makes(self, out, station=None):
        return [r for r in self.g.recipes if r['out'][0] == out and r.get('station') == station]

    def test_its_pictures_are_there(self):
        for f in re.findall(r'!\[[^\]]*\]\(([^)]+)\)', TEXT):
            self.assertTrue((ROOT / 'blocklab' / 'guide' / f).is_file(), f)

    def test_needs(self):
        s = js('survival')
        self.assertIn('p.hunger >= 16) && (!settings.thirst || p.thirst >= 12)', s)
        self.says('80% or more', '60% or more')
        self.assertIn('p.bodyTemp < 34) hurt', s)
        self.assertIn('p.bodyTemp > 39.5) hurt', s)
        self.says('Below 34°C or above 39.5°C')
        self.assertIn('p.energy < 5 ? 0.85', s)
        self.says('Below 25% you walk slower')
        self.assertIn('d > 3.5) hurt', js('player'))
        self.says('A fall of more than 3 blocks hurts')
        self.assertIn('player.energy < 12', js('interaction'))
        self.says('when your energy is below 60%')

    def test_what_kills_you_first(self):
        # 1 of 20 every 4 seconds
        s = js('survival')
        self.assertIn('if (G.starveT >= 4) {', s)
        self.assertIn("p.thirst < 0.5) hurt(1,", s)
        self.says('80 seconds, once')
        self.assertIn('p.hunger === 0 && p.health > 1) hurt(1', s)
        self.says("Hunger alone won't quite kill you")
        self.assertIn('Math.min(10, p.air', s)
        self.assertIn('G.drownT += dt) >= 1) { G.drownT = 0; hurt(2', s)
        self.says('10 seconds of air, then 10 more')
        self.assertIn('player.bleed = Math.max(player.bleed, 40)', js('animals'))
        self.says('half your health in 40 seconds')
        self.assertTrue(
            all(
                any(i[0] == 'iron_nails' for i in r['in'])
                for r in self.g.recipes
                if r['out'][0].endswith('_door') and r['out'][0] != 'iron_door'
            )
        )
        self.says('A door takes iron nails')

    def test_mining(self):
        for n, tier in (('stone', 1), ('coal_ore', 1), ('copper_ore', 2), ('iron_ore', 2), ('gold_ore', 3)):
            self.assertEqual((self.block(n).tool, self.block(n).tier), ('pickaxe', tier), n)
        uses = dict(
            zip((1, 2, 3, 4), re.search(r'TOOL_DUR = \{ 1: (\d+), 2: (\d+), 3: (\d+), 4: (\d+)', js('engine')).groups())
        )
        for name, word in (
            ('wooden', 'Wood'),
            ('stone', 'Stone'),
            ('copper', 'Copper'),
            ('bronze', 'Bronze'),
            ('iron', 'Iron'),
            ('steel', 'Steel'),
        ):
            t = self.g.items[name + '_pickaxe']['tool']
            self.assertRegex(TEXT, rf"\| {word} \| {t.get('dur') or uses[t['tier']]} \| {t['speed']} times")

    def test_making(self):
        self.assertEqual(
            [
                len(self.makes(n))
                for n in (
                    'stick',
                    'torch',
                    'furnace',
                    'kiln',
                    'quern',
                    'oven',
                    'kitchen_counter',
                    'carpenters_bench',
                    'flint_and_steel',
                    'fishing_rod',
                    'bandage',
                )
            ],
            [1, 2, *[1] * 9],
        )
        for what in ('pickaxe', 'axe', 'shovel', 'hoe'):
            self.assertTrue(self.makes('stone_' + what))
            self.assertTrue(self.makes('iron_' + what, 'anvil'))
        self.assertEqual([r['out'][1] for r in self.makes('torch')], [4, 4])
        self.assertEqual(self.makes('bandage')[0]['shapeless'], ['plant_fiber'] * 3)
        self.assertEqual([r['in'][0] for r in self.makes('iron_ingot', 'furnace')], [['raw_iron', 1], ['raw_iron', 8]])
        self.assertEqual(self.makes('charcoal', 'kiln')[0]['in'][0], ['log', 2])

    def test_fire_and_food(self):
        self.assertEqual(
            (fires.burns(self.g, 'log'), fires.burns(self.g, 'coal'), fires.MOST),
            (2 * fires.MINUTE, 3 * fires.MINUTE, 10 * fires.MINUTE),
        )
        self.says('A log burns for 2 minutes and coal for 3. It holds 10 minutes')
        for n, word in (
            ('meat_stew', 'Meat stew'),
            ('vegetable_soup', 'Vegetable soup'),
            ('cooked_meat', 'Cooked meat'),
            ('bread', 'Bread'),
            ('salad', 'Salad'),
        ):
            self.assertIn(f"| {word} | {self.g.items[n]['food']['food'] * 5}% |", TEXT)
        self.assertEqual(self.g.items['mushroom_red']['food']['poison'][0], 1)
        for n in ('flask_dirty', 'raw_meat', 'raw_fish', 'potato', 'egg'):
            self.assertTrue(self.g.items[n]['food'].get('cook'), n)

    def test_animals(self):
        parts = re.split(r'(\w+): (?:\{|recoloured\( SPECIES\.\w+, .*?\}, \{) name: ', js('species'))
        bites = {}
        for k, text in zip(parts[1::2], parts[2::2]):
            if 'predator: {' in text:
                bites[k] = re.search(r'damage: (\d+)', text)[1]
        self.assertEqual(set(bites), {'wolf', 'bear', 'crocodile', 'snake', 'polar_bear', 'lion'})
        row = {
            m[0].lower().replace(' ', '_'): m
            for m in re.findall(r'\| ([\w ]+) \| ([^|]+) \| (\d+)% of your health', TEXT)
        }
        for k, hurt in bites.items():
            self.assertEqual(int(row[k][2]), int(hurt) * 5, k)
        near = {
            'plains': 'plains',
            'forests': 'forest',
            'mountains': 'mountains',
            'snow': 'tundra',
            'frozen sea': 'frozen_ocean',
            'rivers': 'river',
            'swamps': 'swamp',
            'jungle': 'jungle',
            'deserts': 'desert',
            'savanna': 'savanna',
        }
        lives = {b['key']: b.get('predators') or () for b in self.g.biomes}
        for k in bites:
            for word, biome in near.items():
                self.assertEqual(word in re.split(r', | and ', row[k][1]), k in lives[biome], (k, word))
        self.assertIn('(p.sprinting ? 5.6 : 4.3)', js('player'))
        self.assertTrue(
            all(float(v) < 5.6 for v in re.findall(r'chase: ([\d.]+)', js('species')))
            and all(4.3 < wildlife.HUNT[k][4] < 5.6 for k in ('wolf', 'bear'))
        )
        for k in ('cow', 'sheep', 'goat', 'deer', 'rabbit'):
            words = re.search(rf'\| {k.capitalize()} \| ([^|]+) \|', TEXT).group(1).split(', ')
            self.assertEqual(
                [
                    w.replace('plant fibre', 'plant_fiber').replace('apples', 'apple').replace('carrots', 'carrot')
                    for w in words
                ],
                list(wildlife.LIKES[k]),
                k,
            )

    def test_carrying_and_keeping_warm(self):
        self.assertEqual((self.g.items['fibre_pouch']['slots'], self.g.items['backpack']['slots']), (9, 27))
        self.says('| Fibre pouch | 9 | 8 plant fibres |', '| Backpack | 27 |')
        warm = {n: i['warmth'] for n, i in self.g.items.items() if i.get('warmth')}
        self.assertEqual(max(warm, key=warm.get), 'wool_cloak')
        self.assertEqual(len(warm), 4)

    def test_it_is_about_every_world(self):
        """Nothing in it is about one world in particular."""
        for w in (
            'valley',
            'outpost',
            'greenhouse',
            'cellar',
            'loft',
            'Fabricator',
            'Lab ',
            'sol ',
            'sols',
            'ration',
            'generator',
        ):
            self.assertNotIn(w, TEXT)


if __name__ == '__main__':
    unittest.main()
