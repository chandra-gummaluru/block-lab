"""The counter, the stove and the oven: a recipe card, what it asks for, and a dial."""

import shutil
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room

MODS = Path(__file__).resolve().parent.parent / 'mods'
AT = (3, 45, 3)


class KitchenTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.got = []
        self.r = Room(self.dir, MODS, log=lambda *a: None)
        self.r.open('w', create={'seed': 7, 'mode': 'survival', 'settings': {'worldType': 'flat'}})
        self.p = self.r.join('Ada', self.got.append)
        self.tick(5)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def tick(self, n):
        for _ in range(n):
            self.r.tick()

    def seconds(self, n):
        self.tick(int(n * 20))

    def place(self, name, **slots):
        self.r.world.set_block(*AT, self.r.registry.B[name], 1)
        self.send('boxGet')
        self.fill(**slots)

    def fill(self, card=None, fuel=0, **what):
        s = self.slots()
        s[0] = {'item': 'recipe_' + card, 'count': 1} if card else s[0]
        for i, (k, n) in enumerate(what.items()):
            s[1 + i] = {'item': k, 'count': n}
        if fuel:
            s[13] = {'item': 'coal', 'count': fuel}
        self.send('boxSet', slots=s)

    def send(self, t, **o):
        self.r.handle(self.p, {'t': t, 'at': list(AT), **o})

    def slots(self):
        n = 13 if self.name() == 'kitchen_counter' else 14
        b = self.r.world.boxes.get('3,45,3') or []
        return [dict(s) if s else None for s in b] + [None] * (n - len(b))

    def out(self):
        return {s['item']: s['count'] for s in self.slots()[7:13] if s}

    def name(self):
        return self.r.world.block_name(*AT)

    def note(self):
        return self.r.box_notes[AT]

    def test_soup(self):
        self.place('stove')
        self.assertEqual((self.note()['text'], self.note()['dial']), ('No recipe in it', False))
        self.fill('vegetable_soup', carrot=2, potato=2, onion=1, flask_clean=1, wooden_bowl=2)
        self.assertEqual(self.note()['text'], 'No fuel')
        self.send('boxTurn')
        self.assertEqual(self.name(), 'stove', 'it doesn\'t turn on without')
        self.fill(fuel=2)
        self.assertEqual(self.note()['text'], 'Ready')
        self.send('boxTurn')
        self.assertEqual((self.name(), self.note()['dial']), ('stove_on', True))
        self.assertEqual(self.r.world.get_meta(*AT), 1, 'facing the same way')
        self.r.handle(self.p, {'t': 'boxShut'})
        self.seconds(14)
        self.assertEqual(self.out(), {})
        self.seconds(2)
        self.assertEqual(self.out(), {'vegetable_soup': 1, 'flask_empty': 1})
        self.assertEqual((self.name(), self.note()['text']), ('stove', 'Done'), 'and off again')
        self.assertEqual(self.slots()[13]['count'], 1)
        self.assertEqual(self.slots()[1]['count'], 1)

    def test_it_makes_as_many_as_it_can_and_stops_when_the_fuel_runs_out(self):
        self.place('oven', card='baked_potato', potato=9, fuel=1)
        self.send('boxTurn')
        self.seconds(11)
        self.assertEqual(self.out(), {'baked_potato': 1})
        self.assertEqual(self.name(), 'oven_on')
        # 40 seconds a piece
        self.seconds(31)
        self.assertEqual(self.out(), {'baked_potato': 4})
        self.assertEqual((self.name(), self.note()['text']), ('oven', 'Done'))
        self.assertEqual(self.slots()[1]['count'], 5)
        self.fill(fuel=1)
        self.send('boxTurn')
        self.seconds(3)
        self.send('boxTurn')
        self.assertEqual(self.name(), 'oven')
        self.seconds(20)
        self.assertEqual(self.out(), {'baked_potato': 4}, 'turned off by hand')
        self.send('boxTurn')
        self.seconds(8)
        self.assertEqual(self.out(), {'baked_potato': 5}, 'it carries on where it was')

    def test_it_goes_on_after_the_world_is_opened_again(self):
        self.place('stove', card='tomato_soup', tomato=2, onion=1, flask_clean=1, wooden_bowl=1, fuel=1)
        self.send('boxTurn')
        self.seconds(6)
        self.r.save()
        self.r.open('w')
        self.p = self.r.join('Ada', self.got.append)
        self.seconds(7)
        self.assertEqual(self.out(), {'tomato_soup': 1, 'flask_empty': 1})
        self.assertEqual(self.name(), 'stove')

    def test_counter(self):
        self.place('kitchen_counter', card='dough', flour=7, flask_clean=1)
        self.assertIn('Making', self.note()['text'], 'it gets on with it by itself')
        self.assertEqual(self.out(), {})
        self.seconds(4.5)
        self.assertEqual(self.out(), {'dough': 1, 'flask_empty': 1})
        self.seconds(9)
        self.assertEqual(self.out(), {'dough': 1, 'flask_empty': 1})
        self.assertEqual(self.slots()[1]['count'], 4)
        self.fill('vegetable_soup')
        self.assertEqual(self.note()['text'], 'That recipe isn\'t made here')

    def test_there_is_a_card_for_every_dish(self):
        reg = self.r.registry
        dishes = {r['out'][0] for r in reg.recipes if r.get('station') in ('kitchen_counter', 'oven', 'stove')}
        for d in dishes:
            self.assertEqual(reg.items[f'recipe_{d}']['dish'], d)
            self.assertTrue(any(r['out'][0] == f'recipe_{d}' for r in reg.recipes))
        for r in reg.recipes:
            if r.get('station') in ('kitchen_counter', 'oven', 'stove'):
                self.assertLessEqual(len([i for i in r['in'] if i[0] != 'fuel']), 6)

    def test_breaking_one_drops_what_is_in_it(self):
        self.place('stove', card='sugar', sugar_beet=3, flask_clean=1, fuel=1)
        self.send('boxTurn')
        self.seconds(1)
        self.r.handle(self.p, {'t': 'set', 'list': [[*AT, 'air', 0]]})
        self.assertEqual(
            {s['item'] for s in next(m for m in self.got if isinstance(m, dict) and m['t'] == 'spill')['slots']},
            {'recipe_sugar', 'sugar_beet', 'flask_clean'},
        )
        self.seconds(1)
        self.assertEqual(self.r.world.jobs, {})


class FireTest(KitchenTest):
    """Campfires: wood, flint and steel, and a click to put them out."""

    for n in [n for n in dir(KitchenTest) if n.startswith('test')]:
        locals()[n] = None

    def do(self, op, **o):
        self.got.clear()
        self.r.handle(self.p, {'t': 'fire', 'op': op, 'at': list(AT), **o})
        return next(m['ok'] for m in self.got if isinstance(m, dict) and m['t'] == 'fire')

    def test_the_pile_shows_how_much_wood_is_on_it(self):
        w = self.r.world
        w.set_block(3, 44, 3, self.r.registry.B['stone'])
        w.set_block(*AT, self.r.registry.B['campfire'])
        stage = lambda: w.get_meta(*AT) >> 2
        self.seconds(2)
        self.assertEqual(stage(), 0)
        self.assertTrue(self.do('add', item='log'))
        self.assertEqual(stage(), 2)
        self.assertTrue(self.do('add', item='spruce_log'))
        self.assertTrue(self.do('add', item='planks'))
        self.assertEqual(stage(), 3)
        self.do('out')
        self.assertEqual((self.name(), stage()), ('campfire_out', 3))
        self.do('light')
        self.seconds(420)
        self.assertEqual((self.name(), stage()), ('campfire', 1))
        self.seconds(70)
        self.assertEqual((self.name(), stage()), ('campfire_out', 1))

    def test_a_new_one_has_to_be_lit(self):
        self.r.world.set_block(3, 44, 3, self.r.registry.B['stone'])
        self.assertEqual(self.r.registry.items['campfire']['block'], self.r.registry.B['campfire_out'])
        self.r.world.set_block(*AT, self.r.registry.B['campfire_out'])
        self.seconds(300)
        self.assertEqual(self.name(), 'campfire_out')
        self.assertTrue(self.do('light'))
        self.seconds(170)
        self.assertEqual(self.name(), 'campfire')
        self.seconds(12)
        self.assertEqual(self.name(), 'campfire_out')

    def test_it_burns_wood(self):
        self.r.world.set_block(3, 44, 3, self.r.registry.B['stone'])
        self.r.world.set_block(*AT, self.r.registry.B['campfire'])
        self.seconds(170)
        self.assertEqual(self.name(), 'campfire')
        self.seconds(12)
        self.assertEqual(self.name(), 'campfire_out')
        self.assertFalse(self.do('light'), 'no wood in it')
        self.assertTrue(self.do('add', item='stick'))
        self.assertTrue(self.do('light'))
        self.assertEqual(self.name(), 'campfire')
        self.seconds(17)
        self.assertEqual(self.name(), 'campfire_out')

    def test_putting_it_out_keeps_the_wood(self):
        self.r.world.set_block(3, 44, 3, self.r.registry.B['stone'])
        self.r.world.set_block(*AT, self.r.registry.B['campfire'])
        self.seconds(60)
        self.assertTrue(self.do('out'))
        self.assertEqual(self.name(), 'campfire_out')
        self.seconds(300)
        self.assertTrue(self.do('light'))
        self.seconds(100)
        self.assertEqual(self.name(), 'campfire')
        for _ in range(9):
            self.do('add', item='birch_log')
        self.assertFalse(self.do('add', item='birch_log'), 'it only holds so much')
        self.assertFalse(self.do('add', item='stone'))
        self.r.save()
        self.r.open('w')
        self.p = self.r.join('Ada', self.got.append)
        self.seconds(500)
        self.assertEqual(self.name(), 'campfire')
        self.seconds(110)
        self.assertEqual(self.name(), 'campfire_out')

    def test_what_is_on_show(self):
        self.place('oak_shelves' if 'oak_shelves' in self.r.registry.B else 'spruce_shelves')
        self.got.clear()
        q = self.r.join('Bo', (b := []).append)
        self.send('boxSet', slots=[None, {'item': 'stone', 'count': 3}])
        self.assertEqual(
            [m['has'][:3] for m in b if isinstance(m, dict) and m['t'] == 'shown' and 'has' in m],
            [[0, ['stone', 3], 0]],
        )
        self.r.join('Cy', (c := []).append)
        self.assertIn('3,45,3', next(m for m in c if isinstance(m, dict) and m['t'] == 'shown')['all'])
        self.r.world.set_block(*AT, self.r.registry.B['spruce_chest'])
        b.clear()
        self.send('boxGet')
        self.r.handle(q, {'t': 'boxGet', 'at': list(AT)})
        self.send('boxShut')
        self.r.leave(q)
        q = None
        self.assertEqual(
            [m['open'] for m in self.got if isinstance(m, dict) and m['t'] == 'lid'],
            [True, True, True, False],
            'up as long as anybody has it open',
        )

    def on_it(self):
        return [s and s['item'] for s in self.r.world.boxes.get('3,45,3') or [None] * 3]

    def test_cooking(self):
        self.r.world.set_block(3, 44, 3, self.r.registry.B['stone'])
        self.r.world.set_block(*AT, self.r.registry.B['campfire'])
        self.assertTrue(self.do('cook', item='raw_meat'))
        self.assertTrue(self.do('cook', item='flask_dirty'))
        self.assertFalse(self.do('cook', item='stone'))
        self.assertEqual(self.on_it(), ['raw_meat', 'flask_dirty', None])
        self.seconds(7)
        self.assertEqual(self.on_it(), ['raw_meat', 'flask_clean', None], 'water is quicker')
        self.seconds(2)
        self.assertEqual(self.on_it(), ['cooked_meat', 'flask_clean', None])
        self.got.clear()
        self.assertTrue(self.do('take'))
        self.assertEqual(next(m for m in self.got if m['t'] == 'fire')['item'], 'flask_clean')
        self.seconds(32)
        self.assertEqual(self.on_it(), ['burnt_food', None, None], 'nobody took it off')
        self.do('take')
        self.assertFalse(self.do('take'), 'nothing left on it')
        # water boils away, and a flask is a flask still
        self.do('cook', item='flask_salt')
        self.seconds(40)
        self.assertEqual(self.on_it(), ['flask_empty', None, None])
        self.seconds(40)
        self.assertEqual(self.on_it(), ['flask_empty', None, None])
        # only so much room; and out, it cooks nothing
        self.do('cook', item='potato')
        self.do('cook', item='potato')
        self.assertFalse(self.do('cook', item='potato'))
        self.do('out')
        self.assertFalse(self.do('cook', item='potato'))
        self.seconds(20)
        self.assertEqual(self.on_it(), ['flask_empty', 'potato', 'potato'])
        self.r.handle(self.p, {'t': 'set', 'list': [[*AT, 'air', 0]]})
        self.assertEqual(len(next(m for m in self.got if m.get('t') == 'spill')['slots']), 3)
        self.assertNotIn('3,45,3', self.r.world.boxes)


class FurnaceTest(unittest.TestCase):
    """The furnace and the kiln: no card, what's put in them says what they make."""

    setUp, tearDown, tick, seconds = KitchenTest.setUp, KitchenTest.tearDown, KitchenTest.tick, KitchenTest.seconds
    place, send = KitchenTest.place, KitchenTest.send

    def fill(self, fuel=0, item='coal', **what):
        s = [{'item': k, 'count': n} for k, n in what.items()]
        s += [None] * (6 - len(s))
        self.send('boxSet', slots=[*s, {'item': item, 'count': fuel} if fuel else None])

    def slots(self):
        return [dict(s) if s else None for s in self.r.world.boxes.get('3,45,3') or [None] * 7]

    def out(self):
        return {s['item']: s['count'] for s in self.slots()[3:6] if s}

    def left(self):
        s = self.slots()
        return {x['item']: x['count'] for x in (*s[:3], s[6]) if x}

    def text(self):
        return self.r.box_notes[AT]['text']

    def test_eight_at_once_and_then_one(self):
        self.place('furnace', fuel=3, raw_iron=9)
        self.assertEqual(self.text(), 'Ready to make Iron Ingot ×8: turn the dial')
        self.send('boxTurn')
        self.seconds(8)
        self.assertEqual((self.out(), self.left()), ({}, {'raw_iron': 9, 'coal': 2}))
        self.assertIn('Iron Ingot ×8: ', self.text())
        self.seconds(8.5)
        self.assertEqual(self.out(), {'iron_ingot': 8})
        self.seconds(10.5)
        self.assertEqual((self.out(), self.left()), ({'iron_ingot': 9}, {'coal': 1}), 'a piece of coal for each load')
        self.assertFalse(self.r.world.jobs['3,45,3']['on'], 'it turns itself off')
        self.assertEqual(self.text(), 'Done')

    def test_what_it_makes_is_what_is_in_it(self):
        self.place('furnace', fuel=1, copper_ingot=3)
        self.assertEqual(self.text(), 'That doesn\'t make anything here')
        self.fill(fuel=1, copper_ingot=2, tin_ingot=1)
        self.assertEqual(self.text(), 'Not enough in it')
        self.fill(copper_ingot=3, tin_ingot=1)
        self.assertEqual(self.text(), 'No fuel')
        self.send('boxTurn')
        self.assertFalse(self.r.world.jobs['3,45,3']['on'])
        self.fill(fuel=1, item='charcoal', tin_ingot=1, copper_ingot=3)
        self.send('boxTurn')
        self.seconds(14.5)
        self.assertEqual(self.out(), {'bronze_ingot': 4})
        self.fill(fuel=1, iron_ingot=1, coal=1)
        self.send('boxTurn')
        self.seconds(14.5)
        self.assertEqual((self.out(), self.left()), ({'steel_ingot': 1}, {}))

    def test_a_kiln_makes_charcoal_without_fuel(self):
        self.place('kiln', birch_log=3, log=1)
        self.send('boxTurn')
        self.seconds(41)
        self.assertEqual((self.out(), self.left()), ({'charcoal': 4}, {}))

    def test_nothing_in_a_furnace_or_a_kiln_makes_two_things(self):
        for station in ('furnace', 'kiln'):
            made = {}
            for r in self.r.registry.recipes:
                if r.get('station') == station:
                    self.assertLessEqual(len(r['in']), 3)
                    made.setdefault(tuple(sorted(i for i, _ in r['in'] if i != 'fuel')), set()).add(r['out'][0])
            for ins, outs in made.items():
                self.assertEqual(len(outs), 1, ins)

    def test_it_is_kept_and_lost(self):
        self.place('furnace', fuel=1, sand=2)
        self.send('boxTurn')
        self.seconds(4)
        self.r.save()
        r = Room(self.dir, MODS, log=lambda *a: None)
        r.open('w')
        self.assertTrue(r.world.jobs['3,45,3']['on'])
        self.r.world.set_block(*AT, 0, 0)
        self.assertEqual(self.r.world.jobs, {}, 'broken')
