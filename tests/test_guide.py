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
        self.assertTrue(self.g.blocks[self.g.B['campfire']].extra['burns'])
        self.assertNotIn('burns', self.g.blocks[self.g.B['campfire_out']].extra)
        self.assertIn('const BURN = 20', s)
        self.says('the burn goes on hurting for 20 seconds')
        self.assertIn('fireT = 0.5;', s)
        self.assertIn("hurt(2, 'You burned", s)
        self.says('10% of your health every half second')
        self.says('**Standing in a fire** | 5 seconds')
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
        self.assertEqual((fires.PLACES, fires.COOK, fires.BOIL, fires.LEFT), (3, 8 * 20, 6 * 20, 30 * 20))
        self.says('three things at once. Food takes about eight seconds and water six', 'half a minute more')
        self.assertEqual(self.g.items['burnt_food']['food']['food'] * 5, 5)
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

    def rows(self, head):
        """The rows of every table that starts with this line, as lists of cells."""
        out = []
        for part in f'\n{TEXT}'.split(f'\n{head}\n')[1:]:
            for l in part.split('\n')[1:]:
                if not l.startswith('|'):
                    break
                out.append([c.strip() for c in l[1:-1].split('|')])
        self.assertTrue(out, head)
        return out

    def test_every_food(self):
        said = {r[0].lower(): r[1:] for r in self.rows('| | Fills | Water | Keeps for |')}
        told = {'flask_dirty', 'flask_salt', 'flask_clean', 'mushroom_red', 'rotten_food', 'burnt_food', 'beans'}  # elsewhere in it
        for n, i in self.g.items.items():
            f = i.get('food')
            if not f or n in told or n == 'ration':
                continue
            keeps = f'{f["spoil"] * 10:g} minutes' if f.get('spoil') else 'for good'
            drink = f'{f["drink"] * 5}%' if f.get('drink') else ''
            self.assertEqual(said.pop(i['display'].lower()), [f'{f.get("food", 0) * 5}%', drink, keeps], n)
        self.assertEqual(said, {})
        self.assertIn('DAY_LENGTH = 600', js('engine'))
        drinks = [self.g.items[n]['food']['drink'] * 5 for n in ('flask_dirty', 'flask_clean', 'milk_pail')]
        self.assertEqual(drinks, [35, 45, 30])
        self.says('| 35% | **From a flask', '| 45% | **Boiled', '| 15% | **By hand', 'a pail of milk gives 30%')

    def test_every_dish(self):
        """Each thing the kitchen makes is there, with as many ingredients as it takes."""
        for head, station in (
            ('On the counter', 'kitchen_counter'),
            ('On the stove', 'stove'),
            ('In the oven', 'oven'),
        ):
            part = TEXT.split(f'### {head}\n')[1].split('\n#')[0]
            for r in self.g.recipes:
                if r.get('station') != station or r['out'][0] in ('cooked_meat', 'cooked_fish', 'baked_potato', 'flask_clean'):
                    continue
                name = self.g.items[r['out'][0]]['display'].lower().rstrip('y')
                row = next((l for l in part.split('\n') if re.match(rf'\| (\d+ )?{name}', l.lower())), None)
                self.assertTrue(row, r['out'])
                self.assertEqual(len(row.split('|')[2].split(',')), len([i for i in r['in'] if i[0] != 'fuel']), row)

    def test_where_ore_lies(self):
        said = {r[0].lower(): r[1:3] for r in self.rows('| Ore | Height | Each block gives | Good for |')}
        for ore, lo, hi, _ in self.g.ore_veins:
            k = ore.removesuffix('_ore')
            self.assertEqual(said[k][0], f'{lo} to {hi}')
            _, least, most, _ = self.block(ore).drops[0]
            self.assertEqual(re.findall(r'\d+', said[k][1]), [str(least), str(most)][: 1 + (least != most)], k)
        self.assertIn('const SEA = 40', js('engine'))
        self.says('the sea is at 40', '| Iron | below 40 |')

    def test_what_grows_wild(self):
        said = {r[0]: r[1] for r in self.rows('| Where you are | What grows wild there |')}
        for place, biome in (
            ('Plains', 'plains'),
            ('Forests', 'forest'),
            ('Cold forests', 'taiga'),
            ('Savanna', 'savanna'),
            ('Jungle', 'jungle'),
        ):
            for c in self.g.wild_crops[biome]:
                self.assertIn(c.removesuffix('_crop_3').replace('_', ' ')[:6], said[place], (place, c))
            self.assertEqual(len(said[place].split(', ')), len(self.g.wild_crops[biome]), place)

    def test_fighting_and_clothes(self):
        self.assertIn("tool.type === 'axe' ? 3 + tool.tier", js('animals'))
        hit = 3 + self.g.items['stone_axe']['tool']['tier']
        hp = {
            k: int(re.search(rf'\b{k}: (?:\{{|recoloured\( SPECIES\.\w+, .*?\}}, \{{) name: .*?hp: (\d+)', js('species'))[1])
            for k in ('wolf', 'bear', 'crocodile', 'snake', 'lion', 'polar_bear')
        }
        for r in self.rows('| Animal | Where it lives | A bite costs | Hits with a stone axe |'):
            self.assertEqual(int(r[3]), -(-hp[r[0].lower().replace(' ', '_')] // hit), r[0])
        total = 0
        for r in self.rows('| | Warmth | Wool |'):
            n = r[0].lower().replace(' ', '_')
            wool = sum(x == 'wool' for row in self.makes(n)[0]['pattern'] for x in row)
            self.assertEqual((r[1], r[2]), (f'{self.g.items[n]["warmth"]}°C', str(wool)))
            total += wool
        self.says(f'You need {total} wool for all four')

    def test_first_iron(self):
        n = lambda out, station=None: self.makes(out, station)[0]
        self.assertEqual(sum(x == 'iron_ingot' for row in n('anvil')['pattern'] for x in row), 7)
        self.assertEqual(n('iron_pickaxe', 'anvil')['in'][0], ['iron_ingot', 3])
        self.assertEqual((n('iron_rod', 'anvil')['out'][1], n('iron_nails', 'anvil')['out'][1]), (2, 8))
        self.assertIn(['iron_nails', 2], n('oak_door', 'carpenters_bench')['in'])
        self.says('sixteen nails, which is eight doors')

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
