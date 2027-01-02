"""The labs as something to work out (mods/csc258/clues.py, labs.py): the world they're in, the notes, the cases, and every goal, played through."""

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from blocklab.room import Room
from blocklab.server import ROOT
from tests import solved, test_hut
from tests.test_hut import BY_HAND, ROWS, SUPPLY

SITE = ROOT / 'sites' / 'wired-to-survive-clues.json'


class SameHut(test_hut.HutTest):
    """Nothing of the hut's is in the way, or missing, with the notes and the cases in it."""

    SITE = SITE

    @classmethod
    def electricity(cls):
        super().electricity()
        clues = cls.r.mods.mods['csc258'].clues
        clues['progress']()['labs'] = list(range(1, 8))
        clues['set_out']()
        w = cls.r.world
        w.reg.blocks[w.reg.B['power:breaker']].on_use(w, 6, 50, -28)

    def test_the_workshop(self):
        """(The computer says less here: see CluesTest.)"""


del test_hut  # (or its tests run twice)


class CluesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copyfile(SITE, self.tmp / 'w.json')
        self.start()

    def start(self, group=None):
        self.r = Room(self.tmp, ROOT / 'mods', log=lambda *a: None)
        self.r.group = group
        self.r.open('w')
        self.got = []
        self.p = self.r.join('Ada', self.got.append)
        self.mod = self.r.mods.mods['csc258']
        self.c = self.mod.clues
        self.board = self.r.mods.mods['circuits'].circuits
        self.labs = sys.modules['blocklab_mod_csc258.labs']
        self.load()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def load(self):
        for cx in range(-7, 7):
            for cz in range(-5, 5):
                self.r.world.chunk(cx, cz)

    def tick(self, n=30):
        for _ in range(n):
            self.r.tick()

    def put(self, p, name, meta=0):
        b = self.r.registry.blocks[self.r.world.get_block(*p)]
        self.assertTrue(b.id == 0 or b.cross, (p, b.name))
        self.set(p, name, meta)

    def set(self, p, name, meta=0):
        w = self.r.world
        if 'chip' not in name:  # (a chip put down by hand is asked for its name)
            w.cause, w.actor = 'player', self.p
        w.set_block(*p, self.r.registry.B[name], meta)
        w.cause, w.actor = 'script', None

    def use(self, p):
        self.p.pos = tuple(c + 0.5 for c in p)
        self.r.handle(self.p, {'t': 'use', 'at': list(p)})

    def said(self, type):
        return [m['data'] for m in self.got if isinstance(m, dict) and m.get('t') == 'mod' and m.get('type') == type]

    def msg(self, type, **data):
        self.r.handle(self.p, {'t': 'mod', 'mod': 'csc258', 'type': type, 'data': data})

    def done(self):
        return set(self.c['progress']()['done'])

    def goals(self):
        return [g['id'] for g in self.c['list']()['goals'] if not g['done']]

    def switch_on(self):
        """Coal in the generator, and the breaker's lever up."""
        self.r.set_box((5, 50, -28), [{'item': 'coal', 'count': 24}])
        self.use((6, 50, -28))
        self.tick(60)

    def where(self, table, id):
        return next(tuple(map(int, k.split(','))) for k, v in self.mod.data[table].items() if v == id)

    def open_case(self, n, code=None):
        at = self.where('cases', f'case{n}')
        self.p.pos = tuple(c + 0.5 for c in at)
        self.msg('try', at=list(at), code=code or self.labs.CASES[f'case{n}']['code'])
        return at

    # ----- what's written -----
    def every_lab(self):
        self.c['progress']()['labs'] = list(range(1, 8))
        self.c['set_out']()

    def test_notes_come_out_with_their_lab(self):
        name = lambda id: self.r.world.block_name(*self.where('notes', id))
        self.assertEqual((name('materials'), name('morse')), ('csc258:note', 'air'))
        at = self.where('notes', 'timing')
        self.set(at, 'stone')
        self.every_lab()
        self.assertEqual((name('materials'), name('morse')), ('csc258:note', 'csc258:note'))
        self.assertTrue(self.r.world.locked(self.where('notes', 'morse')))
        self.assertIn('timing', self.c['progress']()['found'], 'somebody has built there')
        self.r.handle(self.p, {'t': 'chat', 'text': '/clues reset'})
        self.assertEqual((name('materials'), name('morse')), ('csc258:note', 'air'))

    def test_every_note_can_be_found_and_read(self):
        self.every_lab()
        for k, id in self.mod.data['notes'].items():
            self.use(tuple(map(int, k.split(','))))
            page = self.said('page')[-1]
            self.assertEqual(page['id'], id)
            self.assertEqual(set(page['pictures']), set(re.findall(r'\]\(([^)]+)\)', page['text'])), id)
        self.assertEqual(set(self.c['progress']()['found']), set(self.c['notes']))
        self.msg('notebook?')
        self.assertEqual([l['lab'] for l in self.said('notebook')[-1]['book']], list(range(1, 8)))
        self.msg('page?', id='basics')
        text = self.said('page')[-1]['text']
        self.assertTrue(all(f'Lab {n}, {t}.' in text for n, t in self.labs.LABS.items()))

    def test_things_say_what_they_are(self):
        def ask(at, **more):
            self.p.pos = tuple(c + 0.5 for c in at)
            self.got.clear()
            self.msg('about', x=at[0], y=at[1], z=at[2], **more)
            return (self.said('page') or [{}])[-1].get('title'), (self.said('what') or [{}])[-1].get('text')

        self.assertEqual(ask((5, 50, -28)), ('Coal generator', None))
        self.assertEqual(ask((6, 50, -28)), ('Breaker', None))
        self.assertEqual(ask((4, 59, -23))[0], 'Fabricator')
        # a plug point: N has a line of its own for it, and the glass tells all
        up, low = (5, 61, -29), (5, 59, -29)
        self.assertEqual(ask(up), (None, None))
        self.assertEqual((ask(up, glass=True)[0], ask(low, glass=True)[0]), ('Plug point bcn3', 'Plug point swt1'))
        self.tick()
        line = self.board.describe(up)
        self.assertIn('Roof deck', line[1])
        self.assertIn('switch', self.board.describe(low)[1])
        # anything at all
        self.assertEqual(ask((0, 57, -25)), (None, None))
        self.assertTrue(ask((0, 57, -25), glass=True)[1])

    def test_every_word_is_about_something_there_is(self):
        mod = sys.modules['blocklab_mod_csc258.clues']
        blocks = [b.name for b in self.r.registry.blocks if b]
        for (block, _), text in mod.sections('machines.md'):
            self.assertTrue([b for b in blocks if b.startswith(block)], block)
            self.assertTrue(text)
        have = {n for v in self.r.world.conduits.values() for n, _ in v['p'].values() if n}
        self.assertEqual(set(mod.read_plugs()), have)

    def test_the_breaker_box_lists_the_plug_points_of_the_labs_they_have(self):
        self.use(self.where('notes', 'box'))
        text = self.said('page')[-1]['text']
        self.assertTrue('`bcn3`' in text and '`lvl1`' not in text, text)
        self.every_lab()
        self.use(self.where('notes', 'plugs'))
        self.assertIn('`lvl1`', self.said('page')[-1]['text'])

    def test_a_world_from_before_puts_itself_right(self):
        """Papers that aren't used any more go, and what's new comes out."""
        old = json.loads((self.tmp / 'w.json').read_text())
        d = old['modData']['csc258']
        box = self.where('notes', 'box')
        d['notes'] = {'-2,59,-21': 'keys', ','.join(map(str, self.where('notes', 'materials'))): 'materials'}
        (self.tmp / 'w.json').write_text(json.dumps(old))
        self.start()
        w = self.r.world
        for at, name in (((-2, 59, -21), 'note'), (box, 'label')):
            w.locks.pop(at, None)
            w.set_block(*at, self.r.registry.B[f'csc258:{name}'], 1 << 2)
            self.r.locks.put([at], True)
        self.mod.data['notes'] = {'-2,59,-21': 'keys', ','.join(map(str, box)): 'breaker'}
        self.r.save()
        self.start()
        w = self.r.world
        self.assertEqual(w.block_name(-2, 59, -21), 'air')
        self.assertEqual(w.block_name(*box), 'csc258:breaker_box')
        self.assertTrue(w.locked(box))

    def test_playing_alone_they_get_the_first_book_too(self):
        r, got = Room(self.tmp, ROOT / 'mods', log=lambda *a: None, single=True), []
        r.join('You', got.append, welcome=False)
        r.open('w')
        kinds = [m.get('item') or m['t'] for m in got if isinstance(m, dict)]
        self.assertLess(kinds.index('welcome'), kinds.index('csc258:glass'))
        self.assertIn('book.csc258:labs.lab1', kinds)

    def test_everybody_gets_a_magnifying_glass_once(self):
        given = lambda: [m for m in self.got if isinstance(m, dict) and m.get('item') == 'csc258:glass']
        self.assertEqual(len(given()), 1)
        self.r.leave(self.p)
        self.got.clear()
        self.p = self.r.join('Ada', self.got.append)
        self.assertEqual(given(), [])

    def test_what_nobody_found_is_not_sent(self):
        self.msg('page?', id='materials')
        self.assertEqual(self.said('page'), [])
        self.msg('notebook?')
        self.assertEqual(self.said('notebook')[-1]['book'], [])
        self.assertNotIn('0010', json.dumps(self.said('goals')))

    def test_notes_and_cases_cannot_be_broken(self):
        self.every_lab()
        for k in (*self.mod.data['notes'], *self.mod.data['cases']):
            at = tuple(map(int, k.split(',')))
            self.assertTrue(self.r.world.locked(at), at)

    def test_every_case_opens_to_what_the_lab_works_out(self):
        """The codes, worked out the way the notes put it."""
        code = {n: self.labs.CASES[f'case{n}']['code'] for n in range(1, 8)}
        light = lambda s, d: s and not d
        self.assertEqual(code[1], ''.join(str(int(light(s, d))) for s in (0, 1) for d in (0, 1)))
        b = self.r.mods.benches
        calm = {'mud4': 0, 'clg4': 0, 'ice4': 0, 'wet3': 0}
        rows = [b['lab2_waterctl']['model']({**calm, 'lvl3': r, 'lvl1': h, 'lvl2': g}) for r, h, g in ((5, 12, 2), (0, 6, 6))]
        self.assertEqual(code[2], ''.join(str(r[f'vlv{i}']) for r in rows for i in (1, 2, 3, 4)))
        self.assertEqual(code[3], f'{solved.DIGITS[3]:07b}')  # 10011 is -13
        self.assertEqual(code[4], f'{(-15 - 15) & 63:06b}')
        self.assertEqual((code[5], len(solved.CALL)), (solved.CALL[16:24], 40))
        n = {'bai5': 1, 'ful5': 0, 'ice4': 0, 'out5': 0, 'lin5': 0, 'flt5': 0, 'fsh5': 0, 'n': 0}
        s, path = 0, ''
        for now in ({}, {'out5': 1}, {'flt5': 1}, {}, {'flt5': 1}, {'flt5': 1, 'n': 2}, {'n': 11}):
            s = b['lab6_next']['model']({**n, **now, 's': s})['next']
            path += str(s)
        self.assertEqual(code[6], path)
        self.assertEqual(int(code[7], 2), 7 * 16 + 7)
        self.every_lab()
        for n in range(1, 8):
            at = self.open_case(n)
            self.assertEqual(self.r.world.block_name(*at), 'csc258:case_open')
            holds = [(s['item'], s['count']) for s in self.r.world.boxes[','.join(map(str, at))] if s]
            self.assertEqual(holds, self.labs.CASES[f'case{n}']['holds'])
            self.assertLessEqual({i for i, _ in holds}, set(self.r.registry.items))

    def test_a_wrong_code_jams_it(self):
        at = self.open_case(1, '0001')
        self.assertEqual(self.said('tried')[-1], {'ok': False, 'wait': 60})
        self.open_case(1)
        self.assertFalse(self.said('tried')[-1]['ok'])
        self.assertEqual(self.r.world.block_name(*at), 'csc258:case')
        self.tick(1201)
        self.open_case(1)
        self.assertTrue(self.said('tried')[-1]['ok'])

    def test_the_computer_explains_its_devices(self):
        self.switch_on()
        self.use((4, 58, -25))

        def say(text):
            self.got.clear()
            self.r.handle(self.p, {'t': 'mod', 'mod': 'outpost', 'type': 'pcCmd', 'data': {'pos': '4,58,-25', 'text': text}})
            return '\n'.join(t for m in self.said('pcLog') for t, _ in m['lines'][1:] or m['lines'])

        said = say('help')
        self.assertIn('help -# N', said)
        self.assertNotIn('run', said)
        self.assertIn('1  Fabricator', '\n'.join(t for m in (say('dev'), ) for t in [m]) + '\n'.join(t for m in self.said('pcLog') for t, _ in m['lines']))
        say('help -# 1')
        said = '\n'.join(t for m in self.said('pcLog') for t, _ in m['lines'])
        self.assertIn('dev -# 1 run', said)
        self.assertIn('0011  no schematic', said)
        say('dev -# 1 run')
        self.assertIn('0011', '\n'.join(t for m in self.said('pcLog') for t, _ in m['lines']))
        say('help -# 99')
        self.assertIn('nothing about', '\n'.join(t for m in self.said('pcLog') for t, _ in m['lines']))
        self.assertEqual(self.r.topics, {})
        self.every_lab()
        say('help programs')
        self.assertIn('0xFFFF0000', '\n'.join(t for m in self.said('pcLog') for t, _ in m['lines']))

    def test_a_groups_copy_starts_from_nothing(self):
        """Whatever staff found and opened in the template."""
        self.use(self.where('notes', 'materials'))
        at = self.open_case(1)
        self.r.save()
        self.start(group='A')
        self.assertEqual(self.c['progress']()['found'], {})
        self.assertEqual(self.r.world.block_name(*at), 'csc258:case')
        self.use(self.where('notes', 'materials'))
        self.r.save()
        self.start(group='A')
        self.assertEqual(set(self.c['progress']()['found']), {'materials'})
        self.r.group = 'B'  # new teams, and this world goes with them
        self.assertEqual(set(self.c['progress']()['found']), {'materials'})

    def test_a_course_gives_out_the_labs(self):
        self.r.books.course, self.r.group = True, 'A'
        self.r.books.data['printed'].clear()
        self.assertEqual(self.c['given'](), [])
        said = []
        self.r.books.give(['everyone', 'lab', '2'], said.append)
        self.assertEqual((self.c['given'](), said), ([2], [said[0]]), said)
        self.assertIn('Collecting Water', said[0])

    # ----- playing them -----
    def test_lab_1(self):
        self.assertIn('book.csc258:labs.lab1', [m.get('item') for m in self.got if isinstance(m, dict)])
        self.tick()
        self.assertEqual(self.goals(), ['power'])
        note = lambda id: next(g['note'] for g in self.c['list']()['goals'] if g['id'] == id)
        self.assertEqual(note('power'), 'The generator is cold.')
        self.r.set_box((5, 50, -28), [{'item': 'coal', 'count': 24}])
        self.tick(80)
        self.assertEqual(self.done(), set(), 'the breaker is off')
        self.assertIn('has coal', note('power'))
        self.use((6, 50, -28))
        self.tick(80)
        self.assertEqual(self.done(), {'power'})
        self.assertEqual(self.goals(), ['quiet', 'beacon', 'sensor', 'case1'])
        pw = self.r.mods.mods['power'].power
        pw['stored']()['7,50,-28'] = pw['BATTERY']
        self.use((6, 50, -28))
        self.tick(160)
        self.assertIn('quiet', self.done())
        self.use((6, 50, -28))
        # the beacon
        self.assertIn('no light on the roof deck', note('beacon'))
        self.load()
        for y in (60, 61):
            self.put((4, y, -29), 'power:wire', 1 << 2)
        self.put((4, 59, -29), 'circuits:switch', 2 << 2)
        self.put((7, 62, -23), 'outpost:beacon')
        self.tick(60)
        self.assertNotIn('beacon', self.done())
        self.set((4, 59, -29), 'circuits:switch_on', 2 << 2)
        self.tick(60)
        self.assertIn('beacon', self.done())
        # the sensor
        self.msg('answer', id='sensor', values={'day': '1', 'night': '1'})
        self.assertNotIn('sensor', self.done())
        self.assertNotIn('light', self.goals())
        self.msg('answer', id='sensor', values={'day': '1', 'night': '0'})
        self.assertIn('light', self.goals())
        self.open_case(1)
        # the light: first one that forgets about the switch, then the right one
        self.load()
        self.put((4, 60, -31), 'power:light', 1 << 2)
        self.put((3, 58, -30), 'power:and')
        self.put((3, 58, -29), 'power:not')
        self.put((3, 58, -28), 'power:daylight')
        self.put((4, 58, -29), 'circuits:switch')
        for p in ((3, 58, -31), (4, 58, -31)):
            self.put(p, 'power:wire')
        for p in ((2, 58, -31), (2, 58, -30), (2, 58, -29)):
            self.put(p, 'power:cable')
        for day, on in ((0.2, 0), (0.2, 1), (0.7, 1)):
            self.r.day_time = day
            self.set((4, 58, -29), 'circuits:switch_on' if on else 'circuits:switch')
            self.tick(60)
            self.assertNotIn('light', self.done())
        self.assertIn('3 of 4', next(g['note'] for g in self.c['list']()['goals'] if g['id'] == 'light'))
        self.set((4, 58, -29), 'circuits:switch')
        self.tick(60)
        self.assertIn('light', self.done())
        self.msg('answer', id='coal', values={'all': 15, 'night': 10})
        self.assertEqual(self.done(), {g['id'] for g in self.labs.GOALS if g['lab'] == 1})
        self.assertEqual(self.c['given'](), [1, 2])
        self.assertIn('book.csc258:labs.lab2', [m.get('item') for m in self.got if isinstance(m, dict)])

    def test_a_light_that_ignores_its_switch_does_not_count(self):
        self.switch_on()
        self.msg('answer', id='sensor', values={'day': '1', 'night': '0'})
        self.load()
        self.put((4, 60, -31), 'power:light', 1 << 2)
        self.put((3, 58, -30), 'power:not')
        self.put((3, 58, -29), 'power:daylight')
        self.put((1, 58, -29), 'circuits:switch')
        for p in ((3, 58, -31), (4, 58, -31)):
            self.put(p, 'power:wire')
        for p in ((2, 58, -31), (2, 58, -30)):
            self.put(p, 'power:cable')
        for day in (0.2, 0.7, 0.2, 0.7):
            for on in ('circuits:switch', 'circuits:switch_on'):
                self.r.day_time = day
                self.set((1, 58, -29), on)
                self.tick(100)
        self.assertNotIn('light', self.done())

    def install(self, chip, benches):
        """Cable to the place if there's none, chips that pass these tests, and the last of them wired to its plates."""
        data = self.r.mods.mods['circuits'].data
        tb = sys.modules['blocklab_mod_circuits.testbenches']
        make = sys.modules['blocklab_mod_circuits.sim'].ChipInstance
        for b in benches:
            name, net = solved.chip(b, self.r.mods.benches[b])
            ok, lines = tb.run(self.r.mods.benches[b], lambda: make(net, None))
            self.assertTrue(ok, (b, lines))
            data.setdefault('chips', {})[name] = {'netlist': net}
            data.setdefault('benchResults', {})[f'{name}:{b}'] = {'ok': ok, 'tick': 0, 'by': 'Ada'}
        self.load()
        y, zi, zo, x0, ins, outs = ROWS[chip]
        ins, outs = ins.split(), outs.split()
        n, mid = max(len(ins), len(outs)), (zi + zo) // 2
        data.setdefault('chipAt', {})[f'{x0},{y},{mid}'] = {'name': chip, 'f': 2, 'n': n}
        for i in range(n):
            self.put((x0 - i, y, mid), 'circuits:chip', 2 | i << 2)
        for pins, zs in ((ins, range(zi + 1, mid)), (outs, range(mid + 1, zo))):
            for i, p in enumerate(pins):
                if p not in BY_HAND:
                    for z in zs:
                        self.put((x0 - i, y, z), 'power:wire')
        for z in range(zi + 1, mid + 1):
            self.put((x0 + 1, y, z), 'power:cable')
        if chip in SUPPLY:
            test = SameHut()
            test.r = self.r
            for p in test.way(*SUPPLY[chip]):
                self.put(p, 'power:cable')
        self.board.dirty = True
        self.load()
        self.tick(20)

    def finish(self, n, but=()):
        self.assertEqual({g['id'] for g in self.labs.GOALS if g['lab'] == n} - self.done(), set(but), self.c['list']())

    def open(self, n):
        self.switch_on()
        self.r.handle(self.p, {'t': 'chat', 'text': f'/clues open {n}'})
        self.assertEqual(self.c['list']()['lab'], n)
        self.tick(20)
        self.open_case(n)
        self.load()

    def benches(self, n, but=()):
        return [b for b in self.r.mods.benches if b.startswith(f'lab{n}_') and b not in but]

    def test_lab_2(self):
        self.open(2)
        self.put((-10, 51, -27), 'circuits:lamp', 1 << 2)
        self.install('waterctl', self.benches(2))
        data = self.r.mods.mods['circuits'].data
        mid = (-29 - 19) // 2
        data['chipAt'][f'-6,50,{mid}'] = {'name': 'powerctl', 'f': 2, 'n': 1}
        self.put((-6, 50, mid), 'circuits:chip', 2)
        for z in (*range(-28, mid), *range(mid + 1, -19)):
            self.put((-6, 50, z), 'power:wire')
        self.board.dirty = True
        self.tick(400)
        self.finish(2)

    def test_lab_3(self):
        self.open(3)
        for x, part in zip(range(-1, 4), ('dial', 'display', 'display_sign', 'display_tens', 'display')):
            self.put((x, 59, -31), f'outpost:{part}', 1 << 2)
        self.board.set_params((-1, 59, -31), max=2)
        self.tick()
        self.assertIn('board', self.done())
        self.install('station', self.benches(3))
        self.tick(100)
        self.assertIn('1 of 3', next(g['note'] for g in self.c['list']()['goals'] if g['id'] == 'weather'))
        for _ in range(2):
            self.use((-1, 59, -31))
            self.tick(100)
        self.finish(3)

    def test_lab_4(self):
        self.open(4)
        self.put((-4, 59, -31), 'outpost:dial', 1 << 2)
        self.put((18, 59, -21), 'outpost:dial', 2 << 2)
        self.put((18, 59, -19), 'outpost:dial', 2 << 2)
        self.put((10, 59, -21), 'circuits:lamp', 2 << 2)
        self.board.set_params((18, 59, -19), max=3)
        self.install('heatctl', self.benches(4))
        self.tick(300)
        self.finish(4)

    def test_lab_5(self):
        self.open(5)
        self.put((4, 59, -29), 'circuits:switch_on', 2 << 2)
        self.put((7, 62, -23), 'outpost:beacon')
        for y in (60, 61):
            self.put((4, y, -29), 'power:wire', 1 << 2)
        self.r.day_time = 0.6
        self.tick(40)
        self.assertNotIn('apart', self.done())
        self.set((4, 60, -29), 'air')
        self.install('sos', self.benches(5))
        y, zi, zo, x0, *_ = ROWS['sos']
        self.put((x0, y, (zi + zo) // 2 - 1), 'circuits:clock', 2)
        self.board.set_params((x0, y, (zi + zo) // 2 - 1), period=4)
        # off and on again: it gets ready to start from the beginning while it's off
        for on in ('switch', 'switch_on'):
            self.set((4, 59, -29), f'circuits:{on}', 2 << 2)
            self.tick(40)
        self.tick(900)
        self.finish(5)

    def test_lab_6(self):
        self.open(6)
        self.r.handle(self.p, {'t': 'chat', 'text': '/outpost bait'})
        self.r.handle(self.p, {'t': 'chat', 'text': '/outpost force frozen 0'})
        self.install('fisher', self.benches(6))
        y, zi, zo, x0, ins, _ = ROWS['fisher']
        mid = (zi + zo) // 2
        self.put((x0 - ins.split().index('clk'), y, mid - 1), 'circuits:clock', 2)
        for _ in range(80):
            self.tick(200)
            if 'fish' in self.done():
                break
        self.finish(6)

    def test_lab_7(self):
        self.open(7)
        d = self.r.mods.mods['outpost'].data
        d.setdefault('radios', {})['4,59,-21'] = d['robot']['link']
        self.put((4, 59, -21), 'outpost:radio', 3)
        d['benchResults7'] = {b: {'ok': True} for b in self.r.mods.language['tests']}
        self.tick(60)
        d['robot']['coal'] += 1
        self.tick(60)
        self.finish(7)


if __name__ == '__main__':
    unittest.main()
