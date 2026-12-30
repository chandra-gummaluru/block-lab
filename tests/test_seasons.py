"""Spring, summer, fall and winter: how the year goes, and what it does to the weather and the animals."""

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab import seasons
from blocklab.room import Room
from blocklab.wildlife import HUNT, LAND

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / 'sites' / 'wired-to-survive-hut.json'


class SeasonsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        shutil.copy(SITE, self.dir / 'hut.json')
        self.r = Room(self.dir, ROOT / 'mods', log=lambda *a: None)
        self.r.open('hut')
        self.got = []
        self.p = self.r.join('Ada', self.got.append)
        self.s = self.r.seasons

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_the_year_goes_round(self):
        self.assertEqual(self.s.name, 'fall')  # Lab 1 starts late in the fall
        days = self.r.world.settings['seasonDays']
        seen = []
        for _ in range(4):
            self.s.tick(days * seasons.DAY_SECONDS)
            seen.append(self.s.name)
        self.assertEqual(seen, ['winter', 'spring', 'summer', 'fall'])
        self.assertAlmostEqual(self.s.now, 0.64, 1)

    def test_it_is_saved(self):
        self.s.go_to('winter')
        d = json.loads(json.dumps(self.r.to_json()))
        self.assertAlmostEqual(d['year'], seasons.MIDDLE['winter'], 2)
        self.s.load(d['year'])
        self.assertEqual(self.s.name, 'winter')
        self.s.load(None)  # a world from before there were any
        self.assertEqual(self.s.name, 'spring')

    def test_a_world_can_stay_at_one_or_have_none(self):
        now = self.r.world.settings
        now['season'] = 'summer'
        self.s.tick(1e6)
        self.assertEqual(self.s.name, 'summer')
        now['season'] = 'none'
        self.assertIsNone(self.s.now)
        self.assertEqual(self.s.weather({'rain': 2}), {'rain': 2})
        self.assertEqual(self.s.about('bear', 0.5), 1)
        now['season'] = 'nonsense'
        self.assertEqual(self.s.setting, 'cycle')

    def test_command(self):
        self.r.handle(self.p, {'t': 'chat', 'text': '/season winter'})
        self.assertEqual(self.s.name, 'winter')
        self.r.handle(self.p, {'t': 'chat', 'text': '/season autumn'})
        self.assertEqual(self.s.name, 'fall')
        years = [m['year'] for m in self.got if isinstance(m, dict) and 'year' in m]
        self.assertAlmostEqual(years[-1], seasons.MIDDLE['fall'], 2)

    def test_a_forest_changes_and_a_jungle_does_not(self):
        t = {b['key']: b for b in self.r.registry.biomes}
        self.assertIn('polar_bear', t['tundra']['predators'])
        self.assertEqual(seasons.change(0.5), 1)
        self.assertEqual(seasons.change(0.9), 0.12)
        self.s.go_to('winter')
        self.assertEqual(self.s.about('bear', 0.5), 0)
        self.assertEqual(self.s.about('polar_bear', 0.1), 1)
        self.assertGreater(self.s.about('lion', 0.9), 0.9)
        self.assertLess(self.s.about('deer', 0.5), 0.5)
        self.assertTrue(self.s.snows(0.5) and not self.s.snows(0.9))
        self.s.go_to('summer')
        self.assertGreater(self.s.about('deer', 0.5), 1)
        self.assertFalse(self.s.snows(0.5))

    def test_weather(self):
        odds = dict.fromkeys(('clear', 'rain', 'fog', 'windy'), 1)
        for season, most in (('spring', 'rain'), ('summer', 'clear'), ('fall', 'windy')):
            self.s.go_to(season)
            o = self.s.weather(odds)
            self.assertEqual(max(o, key=o.get), most)

    def test_young_ones_in_spring(self):
        self.r.world.settings.update(daylight=False, weather=False)
        self.r.day_time = 0.2
        self.r.handle(self.p, {'t': 'move', 'p': [-20, 60, 12], 'yaw': 0, 'pitch': 0})
        self.r.wildlife.rng.seed(3)
        for season, some in (('spring', True), ('summer', False)):
            self.s.go_to(season)
            self.r.wildlife.clear()
            for _ in range(1200):
                self.r.tick()
            born = [c.kind for c in self.r.wildlife.all.values() if c.born is not None]
            self.assertEqual(bool(born), some, (season, born))

    def test_mushrooms_come_up_after_rain_and_go_again(self):
        w = self.r.world
        w.settings.update(weather=False, animals=False)
        B = w.reg.B
        self.r.handle(self.p, {'t': 'move', 'p': [-20, 60, 12], 'yaw': 0, 'pitch': 0})
        for _ in range(100):
            self.r.tick()
        spots = [
            (x, y, z)
            for x in range(-60, 20)
            for z in range(-50, 30)
            if (y := w.top_at(x, z)) and w.get_block(x, y, z) == B['grass'] and 'forest' in w.biome_at(x, z)['key']
        ]
        self.assertGreater(len(spots), 50)
        up = lambda: sum(
            w.get_block(x, y + 1, z) in (B['mushroom_brown'], B['mushroom_red']) and w.get_meta(x, y + 1, z) == 1
            for x, y, z in spots
        )
        grass, mushroom = w.reg.blocks[B['grass']], w.reg.blocks[B['mushroom_brown']]
        self.r.set_weather('rain')
        self.r.tick()
        self.assertTrue(w.damp)
        for _ in range(20):
            for at in spots:
                grass.on_random_tick(w, *at)
        self.assertGreater(up(), 0)
        x, y, z = spots[0]
        w.set_block(x, y + 1, z, B['mushroom_brown'])  # one somebody put there stays
        self.r.set_weather('clear')
        self.r.damp = 0
        self.r.tick()
        self.assertFalse(w.damp)
        for _ in range(60):
            for a, b, c in spots:
                if w.get_block(a, b + 1, c) in (B['mushroom_brown'], B['mushroom_red']):
                    mushroom.on_random_tick(w, a, b + 1, c)
        self.assertEqual(up(), 0)
        self.assertEqual(w.get_block(x, y + 1, z), B['mushroom_brown'])

    def test_outside_it_is_colder_in_winter(self):
        temp = self.r.mods.mods['outpost'].outpost['temp']
        self.r.day_time, self.r.weather = 0.25, 'clear'
        got = {}
        for n in seasons.NAMES:
            self.s.go_to(n)
            got[n] = temp()
        self.assertGreater(got['summer'], got['spring'])
        self.assertGreater(got['spring'], got['winter'])
        self.assertTrue(all(-15 <= t <= 15 for t in got.values()), got)  # what the sensors can say


class AnimalsTest(unittest.TestCase):
    def test_every_animal_of_a_biome_exists_on_both_sides(self):
        text = (ROOT / 'web' / 'js' / 'species.js').read_text(encoding='utf-8')
        looks = set(re.findall(r'^  (\w+): (?:\{|recoloured)', text, re.M))
        for b in json.loads((ROOT / 'blocklab' / 'data' / 'biomes.json').read_text(encoding='utf-8'))['biomes']:
            for k in b.get('animals') or ():
                self.assertIn(k, looks, b['key'])
                self.assertTrue(k == 'fish' or k in LAND, k)
            for k in b.get('predators') or ():
                self.assertIn(k, looks, b['key'])
                self.assertTrue(k == 'crocodile' or k in HUNT, k)

    def test_the_same_ones_sleep_in_the_browser(self):
        text = (ROOT / 'web' / 'js' / 'seasons.js').read_text(encoding='utf-8')
        gone = set(re.findall(r"'(\w+)'", re.search(r'GONE = new Set\(\[(.*?)\]', text, re.S)[1]))
        self.assertEqual(gone, (seasons.ASLEEP | seasons.AWAY) - {'duck', 'goose', 'bee', 'butterfly'})


if __name__ == '__main__':
    unittest.main()
