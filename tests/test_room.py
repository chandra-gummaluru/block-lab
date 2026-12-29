"""The room: players, chunks, block changes, commands, mods, saving, and choosing worlds when playing alone."""
import json
import shutil
import tempfile
import unittest
import zlib
from pathlib import Path

from blocklab.room import Room
from blocklab.server import Server
from blocklab.mods import ModError

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / 'mods'


class Inbox:
    """A pretend browser: collects what the server sends."""
    def __init__(self): self.got = []
    def __call__(self, m): self.got.append(m)
    def last(self, t): return next((m for m in reversed(self.got) if isinstance(m, dict) and m.get('t') == t), None)
    def chats(self): return [m['text'] for m in self.got if isinstance(m, dict) and m.get('t') == 'chat']
    def chunks(self): return [m for m in self.got if isinstance(m, bytes)]


def quiet(*a): pass


class RoomTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir)

    def room(self, **kw):
        return Room(self.dir, MODS, log=quiet, **kw)

    def settle(self, room, n=40):
        for _ in range(n): room.tick()

    def test_torches_you_carry(self):
        r = self.room(); r.open('w', create={'seed': 7, 'mode': 'survival', 'settings': {'worldType': 'flat', 'torchMinutes': 5}})
        a, b, c = Inbox(), Inbox(), Inbox(); pa = r.join('Ada', a); r.join('Ben', b)
        self.assertEqual([x for x in a.last('welcome')['registry']['recipes'] if x['out'][0].endswith('lantern')], [])
        r.handle(pa, {'t': 'move', 'p': [1, 41, 1], 'yaw': 0, 'pitch': 0, 'torch': True}); self.settle(r, 2)
        self.assertEqual(b.last('poses')['list'][0][6], 1)
        r.join('Cy', c); self.assertEqual(c.last('welcome')['players'][0]['pose'][6], 1)      # somebody who comes later sees it too
        r.handle(pa, {'t': 'move', 'p': [1, 41, 1], 'yaw': 0, 'pitch': 0, 'torch': False}); self.settle(r, 2)
        self.assertEqual(b.last('poses')['list'][0][6], 0)
        r.world.set_block(3, 41, 3, r.registry.B['spruce_chest'])      # one put away keeps burning
        r.handle(pa, {'t': 'boxSet', 'at': [3, 41, 3], 'slots': [{'item': 'torch', 'count': 2, 'out': 6000}]}); self.assertEqual(r.world.boxes['3,41,3'][0]['out'], 6000)

    def test_welcome_chunks_and_block_changes(self):
        r = self.room(); r.open('w', create={'seed': 7, 'mode': 'creative', 'settings': {'worldType': 'flat'}})
        a, b = Inbox(), Inbox()
        pa, pb = r.join('Ada', a), r.join('Ben', b)
        w = a.last('welcome')
        self.assertEqual(w['world']['seed'], 7)
        self.assertIn('switches:lamp_on', [x['name'] for x in w['registry']['blocks']])
        self.assertEqual([m['id'] for m in w['mods']], ['circuits', 'hello', 'machines', 'outpost', 'switches'])
        self.assertEqual(w['mods'][4]['client'], 'mods/switches/client.js')
        # chunks come compressed: 'C', cx, cz, then zlib of 32768 ids + 32768 meta + 256 biomes + 2304 colours + 256 temperatures
        r.handle(pa, {'t': 'chunks', 'want': [[0, 0], [1, 0]]}); r.tick()
        c = a.chunks()
        self.assertEqual(len(c), 2)
        body = zlib.decompress(c[0][9:])
        self.assertEqual(len(body), 32768 * 3 + 256 + 2304 + 256)   # 16-bit ids, then 8-bit meta
        self.assertEqual(int.from_bytes(body[2 * 40 * 256:2 * 40 * 256 + 2], 'little'), r.registry.B['grass'])
        # a block change reaches the other player by name
        r.handle(pa, {'t': 'set', 'list': [[1, 41, 1, 'glass', 0]]}); r.tick()
        self.assertTrue(any(m.get('t') == 'blocks' and [1, 41, 1, 'glass', 0] in m['list'] for m in b.got if isinstance(m, dict)))

    def test_the_tutorial_is_for_who_is_new_here(self):
        """Until it's done, and again when the world was started over; not for staff who drop in on a group."""
        def due(r, name, **kw): b = Inbox(); p = r.join(name, b, **kw); r.leave(p); return p, b.last('welcome')['tutorial']
        r = self.room(); r.open('w', create={'seed': 7, 'mode': 'survival', 'settings': {'worldType': 'flat'}})
        a = Inbox(); p = r.join('Ada', a); self.assertTrue(a.last('welcome')['tutorial'])
        r.handle(p, {'t': 'state', 'data': {'pos': [0, 41, 0], 'tutorial': 'jump'}}); r.leave(p); self.assertTrue(due(r, 'Ada')[1], 'left halfway')
        p = r.join('Ada', a); r.handle(p, {'t': 'state', 'data': {'pos': [0, 41, 0], 'tutorial': 'done'}}); r.leave(p); self.assertFalse(due(r, 'Ada')[1]); self.assertTrue(due(r, 'Ben')[1])
        r.group = 'g01'; self.assertFalse(due(r, 'Staff', local=True)[1]); self.assertTrue(due(r, 'Cat', local=False)[1])
        r.players_saved = {}; self.assertTrue(due(r, 'Ada', local=False)[1], 'the world was started over')

    def test_others_see_what_you_hold(self):
        r = self.room(); r.open('w', create={'seed': 7, 'settings': {'worldType': 'flat'}}); a, b = Inbox(), Inbox(); p = r.join('Ada', a); r.join('Ben', b)
        for held, want in (('torch', 'torch'), ('no such thing', ''), (7, '')):
            r.handle(p, {'t': 'move', 'p': [1, 41, 1], 'yaw': 0, 'pitch': 0, 'torch': held == 'torch', 'held': held}); r.tick(); r.tick()
            self.assertEqual(b.last('poses')['list'][0][6:], [int(held == 'torch'), want])

    def test_back_from_the_tutorials_island(self):
        """The island is only in the browser. Coming back, the server welcomes them once more, as they were, and sends the chunks again."""
        r = self.room(); r.open('w', create={'seed': 7, 'mode': 'survival', 'settings': {'worldType': 'flat'}})
        a, b = Inbox(), Inbox(); p = r.join('Ada', a); r.join('Ben', b)
        r.handle(p, {'t': 'chunks', 'want': [[0, 0]]}); r.tick(); self.assertEqual(len(a.chunks()), 1)
        r.handle(p, {'t': 'state', 'data': {'pos': [3, 41, 4], 'tutorial': 'done', 'inv': [{'item': 'planks', 'count': 5}]}}); r.handle(p, {'t': 'again'})
        w = a.last('welcome'); self.assertEqual((w['spawn'], w['you']['inv'][0]['count'], w['tutorial'], w['id']), ([3, 41, 4], 5, False, p.id)); self.assertEqual(len(r.players), 2)
        r.handle(p, {'t': 'chunks', 'want': [[0, 0]]}); r.tick(); self.assertEqual(len(a.chunks()), 2, 'the chunk comes again')

    def test_switches_mod_circuit_commands_messages_and_saving(self):
        r = self.room(); r.open('w', create={'seed': 7, 'settings': {'worldType': 'flat'}})
        a = Inbox(); pa = r.join('Ada', a)
        self.assertTrue(any('Hello mod says hi to Ada' in t for t in a.chats()), 'player_join event reached the mod')
        for cx in range(0, 2): r.world.chunk(cx, 0)
        row = [[0, 45, 0, 'switches:lever', 0], [1, 45, 0, 'switches:lamp', 0]]
        row += [[x, 45, 1, 'switches:wire', 0] for x in range(1, 22)] + [[22, 45, 1, 'switches:lamp', 0], [5, 46, 1, 'switches:lamp', 0]]
        r.handle(pa, {'t': 'set', 'list': row}); self.settle(r)
        r.handle(pa, {'t': 'set', 'list': [[0, 45, 1, 'switches:lever', 0]]}); self.settle(r)
        r.handle(pa, {'t': 'use', 'at': [0, 45, 1]}); self.settle(r)   # right-click the lever: the mod's on_use runs here
        w = r.world
        self.assertEqual(w.block_name(0, 45, 1), 'switches:lever_on')
        self.assertEqual((w.block_name(1, 45, 1), w.get_meta(1, 45, 1)), ('switches:wire_on', 15))
        self.assertEqual(w.get_meta(10, 45, 1), 6, 'one weaker per block')
        self.assertEqual(w.block_name(5, 46, 1), 'switches:lamp_on')
        self.assertEqual(w.block_name(22, 45, 1), 'switches:lamp', 'too far: stays dark')
        r.handle(pa, {'t': 'use', 'at': [0, 45, 1]}); self.settle(r)
        self.assertTrue(all(w.block_name(x, 45, 1) == 'switches:wire' for x in range(1, 22)), 'switching off clears the wire')
        for text in ('/hello', '/hello', '/circuit'): r.handle(pa, {'t': 'chat', 'text': text})
        self.assertIn('Hello, Ada! (said 2 times in this world)', a.chats())
        self.assertEqual(a.chats()[-1], 'Levers flipped 1 times; 0 lamps lit right now.')
        r.handle(pa, {'t': 'mod', 'mod': 'switches', 'type': 'stats?', 'data': None})
        self.assertEqual(a.last('mod'), {'t': 'mod', 'mod': 'switches', 'type': 'stats', 'data': {'flips': 1, 'lit': 0}})
        r.handle(pa, {'t': 'chat', 'text': '/nope'})
        self.assertIn('/circuit: Lever flips', a.chats()[-1])
        r.handle(pa, {'t': 'state', 'data': {'pos': [3.5, 46, 3.5], 'inv': [{'item': 'switches:lever', 'count': 2}]}})
        r.save()
        d = json.loads((self.dir / 'w.json').read_text())
        self.assertEqual([m['id'] for m in d['mods']], ['circuits', 'hello', 'machines', 'outpost', 'switches'])
        self.assertEqual(d['modData']['hello']['count'], 2)
        # reopen: blocks, mod data and the player's own things come back
        r2 = self.room(); r2.open('w')
        r2.world.chunk(0, 0)
        self.assertEqual(r2.world.block_name(0, 45, 1), 'switches:lever')
        b = Inbox(); pb = r2.join('Ada', b)
        self.assertEqual(b.last('welcome')['you']['inv'][0]['item'], 'switches:lever')
        self.assertEqual(b.last('welcome')['spawn'], [3.5, 46, 3.5])
        r2.handle(pb, {'t': 'chat', 'text': '/hello'})
        self.assertIn('Hello, Ada! (said 3 times in this world)', b.chats())

    def test_worlds_without_mods_and_unknown_mods(self):
        r = self.room(); r.open('plain', create={'seed': 1, 'mods': []})
        self.assertNotIn('switches:lamp', r.registry.B)
        r.open('other', create={'seed': 1})
        self.assertIn('switches:lamp', r.registry.B)
        r.open('plain')
        self.assertNotIn('switches:lamp', r.registry.B, 'each world gets its own mods')
        with self.assertRaises(ModError): self.room(mod_ids=['nope']).open('x', create={})

    def test_time_weather_and_admin(self):
        r = self.room(single=True); r.open('w', create={'seed': 1})
        a = Inbox(); pa = r.join('You', a)
        r.handle(pa, {'t': 'chat', 'text': '/time night'}); self.assertEqual(r.day_time, 0.75)
        r.handle(pa, {'t': 'admin', 'op': 'weather', 'value': 'storm'}); self.assertEqual(r.weather, 'storm')
        r.handle(pa, {'t': 'admin', 'op': 'find', 'value': 'desert', 'id': 3})
        self.assertIsNotNone(a.last('found')['at'])

    def test_lobby_create_open_import_export_delete(self):
        s = Server(single=True, world='default', worlds_dir=self.dir, mods_dir=MODS, log=quiet)
        out = Inbox()
        s.lobby_message({'t': 'create', 'name': 'Alpha', 'seed': 5, 'mode': 'creative', 'mods': ['hello']}, out)
        self.assertEqual(s.room.name, 'Alpha'); self.assertEqual(s.room.mod_ids, ['hello'])
        s.lobby_message({'t': 'export'}, out)
        f = out.last('worldFile')['data']
        s.lobby_message({'t': 'import', 'name': 'Alpha', 'data': f}, out)
        self.assertEqual(s.room.name, 'Alpha 2')
        s.lobby_message({'t': 'delete', 'name': 'Alpha'}, out)
        self.assertEqual([w['name'] for w in out.last('lobby')['worlds']], ['Alpha 2'])
        s.lobby_message({'t': 'open', 'name': 'Nope'}, out)
        self.assertIn('No world called', out.last('error')['message'])

    def test_title_backdrop_and_closing_a_world(self):
        s = Server(single=True, world='default', worlds_dir=self.dir, mods_dir=MODS, log=quiet)
        out = Inbox()
        s.send_preview([[0, 0], [1, 0]], out)
        self.assertEqual([m[:1] for m in out.chunks()], [b'P', b'P'])   # 'P': drawn only on the title screen
        lobby = s.lobby()
        self.assertTrue(lobby['single']); self.assertEqual([m['id'] for m in lobby['mods']], ['circuits', 'hello', 'machines', 'outpost', 'power', 'switches'])
        self.assertNotIn('switches:lamp', [b['name'] for b in lobby['registry']['blocks']], 'the backdrop has no mods')
        s.lobby_message({'t': 'create', 'name': 'A'}, out)
        p = s.room.join('You', out, welcome=False)
        s.lobby_message({'t': 'close'}, out)
        self.assertIsNone(s.room.world)
        s.room.tick()   # nothing open: nothing happens
        self.assertTrue((self.dir / 'A.json').exists())


    def test_furnace_jobs_take_time_and_are_saved(self):
        r = self.room(); r.open('w', create={'seed': 7, 'settings': {'worldType': 'flat'}})
        a = Inbox(); pa = r.join('Ada', a); r.world.chunk(0, 0)
        r.handle(pa, {'t': 'set', 'list': [[2, 41, 2, 'furnace', 0], [4, 41, 2, 'anvil', 0]]})
        ins = [['raw_copper', 1], ['fuel', 1]]
        r.handle(pa, {'t': 'stationStart', 'at': [4, 41, 2], 'out': 'copper_ingot', 'in': ins, 'batches': 1})
        self.assertNotIn('4,41,2', r.world.jobs, 'the anvil is instant: no jobs')
        r.handle(pa, {'t': 'stationStart', 'at': [2, 41, 2], 'out': 'copper_ingot', 'in': [['raw_copper', 1]], 'batches': 1})
        self.assertFalse(r.world.jobs, 'not a real recipe')
        r.handle(pa, {'t': 'stationStart', 'at': [2, 41, 2], 'out': 'copper_ingot', 'in': ins, 'batches': 3})
        job = r.world.jobs['2,41,2']
        self.assertEqual((job['out'], job['dur']), (['copper_ingot', 3], 3 * 10 * 20))
        r.handle(pa, {'t': 'stationTake', 'at': [2, 41, 2]})
        self.assertIsNone(a.last('stationTaken'), 'not ready yet')
        self.assertEqual(a.last('station')['job']['out'], ['copper_ingot', 3])
        r.save(); r2 = self.room(); r2.open('w')
        self.assertEqual(r2.world.jobs['2,41,2']['out'], ['copper_ingot', 3], 'kept with the world')
        b = Inbox(); pb = r2.join('Ada', b)
        r2.world.tick_count += 600
        r2.handle(pb, {'t': 'stationTake', 'at': [2, 41, 2]})
        self.assertEqual(b.last('stationTaken')['out'], ['copper_ingot', 3])
        self.assertFalse(r2.world.jobs)
        # breaking a furnace loses what was in it
        r2.handle(pb, {'t': 'stationStart', 'at': [2, 41, 2], 'out': 'glass', 'in': [['sand', 2], ['fuel', 1]], 'batches': 1})
        self.assertTrue(r2.world.jobs)
        r2.world.chunk(0, 0); r2.handle(pb, {'t': 'set', 'list': [[2, 41, 2, 'air', 0]]})
        self.assertFalse(r2.world.jobs)


    def test_chests_keep_things_and_spill_when_broken(self):
        r = self.room(); r.open('w', create={'seed': 7, 'settings': {'worldType': 'flat'}})
        a, b = Inbox(), Inbox(); pa, pb = r.join('Ada', a), r.join('Ben', b); r.world.chunk(0, 0)
        r.handle(pa, {'t': 'set', 'list': [[3, 41, 3, 'oak_chest', 0], [5, 41, 3, 'oak_table', 0]]})
        r.handle(pa, {'t': 'boxGet', 'at': [3, 41, 3]})
        self.assertEqual(a.last('box')['slots'], [None] * 27)
        r.handle(pa, {'t': 'boxSet', 'at': [3, 41, 3], 'slots': [{'item': 'copper_ingot', 'count': 5}, None, {'item': 'no_such_thing', 'count': 1}]})
        self.assertEqual(b.last('box')['slots'][:3], [{'item': 'copper_ingot', 'count': 5}, None, None], 'others see it; unknown items are dropped')
        r.handle(pa, {'t': 'boxSet', 'at': [5, 41, 3], 'slots': [{'item': 'stick', 'count': 1}]})
        self.assertNotIn('5,41,3', r.world.boxes, 'a table holds nothing')
        r.save(); r2 = self.room(); r2.open('w')
        c = Inbox(); pc = r2.join('Ada', c)
        r2.handle(pc, {'t': 'boxGet', 'at': [3, 41, 3]})
        self.assertEqual(c.last('box')['slots'][0], {'item': 'copper_ingot', 'count': 5}, 'kept with the world')
        r2.world.chunk(0, 0); r2.handle(pc, {'t': 'set', 'list': [[3, 41, 3, 'air', 0]]})
        self.assertEqual(c.last('spill')['slots'], [{'item': 'copper_ingot', 'count': 5}])
        self.assertFalse(r2.world.boxes)


if __name__ == '__main__':
    unittest.main()
