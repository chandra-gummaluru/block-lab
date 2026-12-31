"""Scheduled changes: commands, and opening and closing a world, at a date and time."""

import re
import shutil
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from blocklab.course import Course, CourseError, setup, clean_events
from blocklab.server import Server, ROOT


class ScheduledTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / 'roster.csv').write_text(
            'utorid,email,name\nann1,ann.lee@mail.utoronto.ca,Ann\nbob2,bob.ng@mail.utoronto.ca,Bob\n'
        )
        self.mail = []
        setup(
            self.tmp / 'course',
            name='CSC258 Test',
            owner_email='prof@utoronto.ca',
            owner_name='Prof',
            password='correct horse',
            roster=str(self.tmp / 'roster.csv'),
        )
        self.course = Course(self.tmp / 'course', log=self.mail.append)
        self.srv = Server(
            single=False,
            world=None,
            worlds_dir=self.tmp / 'unused',
            mods_dir=ROOT / 'mods',
            mod_ids=['circuits', 'outpost'],
            course=self.course,
            log=lambda *a: None,
        )

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def conn(self):
        out = []
        return {'send': out.append, 'local': False, 'out': out}

    def msg(self, conn, **m):
        conn['out'].clear()
        try:
            self.srv.course_message(conn, m)
        except CourseError as e:
            return str(e)
        return conn['out']

    def student(self, email):
        conn = self.conn()
        self.msg(conn, t='codeRequest', email=email)
        code = re.search(r'(\d{6}) is your', [m for m in self.mail if m.startswith(f'[email to {email}]')][-1]).group(1)
        self.msg(conn, t='codeVerify', email=email, code=code)
        return conn

    def at(self, minutes):
        """A time that many minutes from now, in the course's time zone, as the settings form sends it."""
        return (datetime.now(self.course.tz()) + timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M')

    def test_checking(self):
        with self.assertRaises(CourseError):
            clean_events([{'at': '2027-13-40T09:00', 'action': 'open'}])
        with self.assertRaises(CourseError):
            clean_events([{'at': '2027-01-11T09:00', 'action': 'commands', 'commands': ['!!!']}])
        ev = clean_events(
            [{'at': '2027-01-11T09:00', 'action': 'commands', 'commands': 'weather rain\n\n/give everyone lab2'}]
        )[0]
        self.assertEqual(ev['commands'], ['/weather rain', '/give everyone lab2'])
        # the same change keeps whether it's done; a changed one is new, and runs again
        old = [{**ev, 'done': 123}]
        self.assertEqual(clean_events([ev], old)[0]['done'], 123)
        self.assertNotIn('done', clean_events([{**ev, 'at': '2027-01-12T09:00'}], old)[0])
        # giving it a name isn't a change
        self.assertEqual(clean_events([{**ev, 'note': 'Rain'}], old)[0]['done'], 123)

    def test_open_close_lab_and_commands(self):
        c, wid = self.course, 'lab'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab', settings={'worldType': 'flat'}, mods=['circuits', 'outpost'])
        self.msg(
            owner,
            t='groupsUpload',
            world=wid,
            data={'g01': ['ann.lee@mail.utoronto.ca'], 'g02': ['bob.ng@mail.utoronto.ca']},
        )
        events = [
            {'at': self.at(-10), 'action': 'open'},
            {'at': self.at(-5), 'action': 'commands', 'commands': ['/weather storm']},
            {'at': self.at(-5), 'action': 'lab', 'lab': 2},
            {'at': self.at(120), 'action': 'close'},
        ]
        self.msg(owner, t='worldSet', world=wid, events=events)  # times already passed happen now
        w = c.world(wid)
        self.assertFalse(w.get('hidden'))
        self.assertEqual([bool(e.get('done')) for e in w['events']], [True, True, True, False])
        # a group's copy made later gets the commands when it's opened, once
        ann = self.student('ann.lee@mail.utoronto.ca')
        out = self.msg(ann, t='join', world=wid)
        self.assertEqual(out[0]['t'], 'welcome')
        room = ann['room']
        self.assertEqual(room.weather, 'storm')
        self.assertEqual(len(room.events_done), 2)
        # (a lab's book, the way it was put on the Schedule before)
        self.assertIn('book.outpost:manual.lab2', [m['item'] for m in ann['out'] if m['t'] == 'give'])
        # some commands stay with staff, whatever students are allowed
        self.srv.push_rules(wid, c.set_rules(wid, {'commands': ['outpost', 'ores', 'give']}))
        for text, said in (
            ('/outpost', 'ol'),
            ('/outpost set house 16', 'Only course staff'),
            ('/ores', 'Only course staff'),
        ):
            self.assertIn(said, str(self.msg(ann, t='chat', text=text)), text)
        room.set_weather('clear')
        self.srv.run_events()
        self.assertEqual(room.weather, 'clear', 'a change runs once in each copy')
        # the close in two hours: pretend it's later
        self.srv.run_events(now=time.time() + 3 * 3600)
        self.assertTrue(c.world(wid).get('hidden'))
        self.assertIn('not open', self.msg(self.student('bob.ng@mail.utoronto.ca'), t='join', world=wid))

    def test_template_commands_reach_every_copy(self):
        c, wid = self.course, 'lab'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(
            owner,
            t='worldCreate',
            title='Lab',
            settings={'worldType': 'flat', 'weather': False},
            mods=['circuits', 'outpost'],
        )
        self.msg(owner, t='worldSet', world=wid, hidden=False)
        self.msg(
            owner,
            t='groupsUpload',
            world=wid,
            data={'g01': ['ann.lee@mail.utoronto.ca'], 'g02': ['bob.ng@mail.utoronto.ca']},
        )
        g1, g2 = self.srv.course_room(wid, 'g01'), self.srv.course_room(wid, 'g02')
        # g02 has started, but isn't open now
        g2.close()
        self.srv.rooms.pop((wid, 'g02'))
        self.msg(owner, t='join', world=wid, group='__template__')
        out = self.msg(owner, t='chat', text='/weather storm')
        self.assertIn('1 open now; the other 1 get it', out[-1]['text'])
        self.msg(owner, t='chat', text='/outpost force otemp -10')
        self.assertEqual((g1.weather, g1.mods.data['outpost']['forced']['otemp']), ('storm', -10))
        # ones that only tell you something stay in the template
        for text in ('/who', '/outpost', '/weather', '/chips', 'hello'):
            self.msg(owner, t='chat', text=text)
        self.assertEqual(len(c.template_commands(wid)), 2)
        # the same command again counts again; a copy that was closed catches up in order, once
        self.msg(owner, t='chat', text='/weather clear')
        self.msg(owner, t='chat', text='/weather storm')
        g2 = self.srv.course_room(wid, 'g02')
        self.assertEqual(
            (g2.weather, g2.mods.data['outpost']['forced']['otemp'], len(g2.events_done)), ('storm', -10, 4)
        )
        g2.set_weather('clear')
        self.srv.run_events()
        self.assertEqual(g2.weather, 'clear')
        # a command in one group's copy stays there
        self.msg(owner, t='leave')
        self.msg(owner, t='join', world=wid, group='g02')
        self.msg(owner, t='chat', text='/time night')
        self.assertEqual((g2.day_time, len(c.template_commands(wid))), (0.75, 4))
        self.assertNotEqual(g1.day_time, 0.75)

    def test_turning_mods_on(self):
        c, wid = self.course, 'lab'
        self.srv.mod_ids = self.srv.room.allowed_mods = None
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab', settings={'worldType': 'flat'}, mods=[])
        self.msg(owner, t='worldSet', world=wid, hidden=False)
        self.msg(owner, t='groupsUpload', world=wid, data={'g01': ['ann.lee@mail.utoronto.ca']})
        ann = self.student('ann.lee@mail.utoronto.ca')
        self.assertIsInstance(self.msg(ann, t='worldMods', world=wid, mods=['csc258']), str)  # the owner's to do
        self.msg(ann, t='join', world=wid)
        ann['room'].world.chunk(0, 0)
        ann['room'].world.set_block(1, 41, 1, ann['room'].registry.B['planks'])
        self.assertIn('Someone is in', self.msg(owner, t='worldMods', world=wid, mods=['csc258']))
        self.msg(ann, t='leave')
        out = self.msg(owner, t='worldMods', world=wid, mods=['outpost', 'csc258', 'nonsense'])
        self.assertIn('Added CSC258', out[0]['message'])
        self.assertEqual(c.world_mods(wid), ['csc258'], 'the outpost is in every world')
        self.assertIn('already has', self.msg(owner, t='worldMods', world=wid, mods=['csc258']))
        self.msg(ann, t='join', world=wid)
        r = ann['room']
        r.world.chunk(0, 0)
        self.assertIn('machines:water_wheel', r.registry.B)
        self.assertIn('outpost:pump', r.registry.B)
        self.assertEqual(r.mods.language['name'], 'MIPS assembly')
        self.assertEqual(r.world.block_name(1, 41, 1), 'planks', 'their work is kept')
        # and off again
        self.assertIn('Someone is in', self.msg(owner, t='worldMods', world=wid, off=['csc258']))
        self.msg(ann, t='leave')
        out = self.msg(owner, t='worldMods', world=wid, mods=[], off=['csc258', 'outpost'])
        self.assertIn('Removed CSC258', out[0]['message'])
        self.assertEqual(c.world_mods(wid), [])
        self.assertIn('isn\'t in this world', self.msg(owner, t='worldMods', world=wid, mods=[], off=['csc258']))
        kept = sorted(f.name for f in (c.world_dir(wid) / 'before-mods').rglob('*.json'))
        self.assertEqual(kept, ['g01.json', 'template.json'], 'the files are kept as they were')
        self.msg(ann, t='join', world=wid)
        r = ann['room']
        r.world.chunk(0, 0)
        self.assertNotEqual((r.mods.language or {}).get('name'), 'MIPS assembly')
        self.assertIn('outpost:pump', r.registry.B)
        self.assertEqual(r.world.block_name(1, 41, 1), 'planks', 'their work is kept')

    def test_adding_mountains_and_caves(self):
        c, wid = self.course, 'lab'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab', settings={'worldType': 'normal'})
        self.msg(owner, t='worldSet', world=wid, hidden=False)
        self.msg(owner, t='groupsUpload', world=wid, data={'g01': ['ann.lee@mail.utoronto.ca']})
        ann = self.student('ann.lee@mail.utoronto.ca')
        self.assertIsInstance(self.msg(ann, t='worldLand', world=wid, land='valley'), str)  # the owner's to do
        self.msg(ann, t='join', world=wid)
        r = ann['room']
        r.world.chunk(0, 0)
        r.world.set_block(1, 90, 1, r.registry.B['planks'])
        self.assertIn('Someone is in', self.msg(owner, t='worldLand', world=wid, land='valley', copies=True))
        self.assertIn('no such', self.msg(owner, t='worldLand', world=wid, land='moon'))
        self.assertIsNone(c.world_land(wid))
        prof = self.conn()
        self.msg(prof, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(prof, t='join', world=wid)
        # someone is building in the template
        self.assertIn('template right now', self.msg(owner, t='worldLand', world=wid, land='valley'))
        self.msg(prof, t='leave')  # it stays loaded for a while, and must not be saved over this
        self.assertIn('added', self.msg(owner, t='worldLand', world=wid, land='valley')[0]['message'])
        self.srv.course_room(wid, None).save()
        self.assertEqual(c.world_land(wid), 'valley')
        self.assertIn('already', self.msg(owner, t='worldLand', world=wid, land='valley'))
        self.assertIs(ann['room'], r)  # the group playing isn't touched
        self.msg(ann, t='leave')
        self.msg(ann, t='join', world=wid)
        r = ann['room']
        r.world.chunk(0, 0)
        self.assertIsNone(r.world.gen.land, 'a group that has started keeps its land')
        self.msg(ann, t='leave')
        self.assertIn(
            'every group', self.msg(owner, t='worldLand', world=wid, land='valley', copies=True)[0]['message']
        )
        self.assertIn('already', self.msg(owner, t='worldLand', world=wid, land='valley', copies=True))
        self.msg(ann, t='join', world=wid)
        r = ann['room']
        r.world.chunk(0, 0)
        self.assertIsNotNone(r.world.gen.land)
        self.assertEqual(r.world.block_name(1, 90, 1), 'planks', 'their work is kept')

    def test_teams_file(self):
        c, wid = self.course, 'lab'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab', settings={'worldType': 'flat'})
        self.msg(owner, t='worldSet', world=wid, hidden=False)
        export = {
            'format': 'blocklab-teams',
            'version': 1,
            'course': 'CSC258',
            'term': '2027 Winter',
            'evaluations': [
                {
                    'id': 'lab1',
                    'title': 'Lab 1',
                    'starts': self.at(-60 * 24),
                    'teams': [
                        {
                            'id': 'lab1-g01',
                            'members': [
                                'ann.lee@mail.utoronto.ca',
                                {'email': 'Bob.Ng@mail.utoronto.ca', 'name': 'Bob'},
                            ],
                        }
                    ],
                },
                {
                    'id': 'lab2',
                    'title': 'Lab 2',
                    'starts': self.at(60),
                    'teams': [{'id': 'lab2-g01', 'members': ['ann.lee@mail.utoronto.ca', 'bob.ng@mail.utoronto.ca']}],
                },
            ],
        }
        out = self.msg(owner, t='groupsUpload', world=wid, data=export)
        self.assertIn('teams for Lab 1', out[0]['message'])
        self.assertEqual(c.groups(wid), {'ann.lee@mail.utoronto.ca': 'lab1-g01', 'bob.ng@mail.utoronto.ca': 'lab1-g01'})
        self.assertEqual([e['action'] for e in c.events(wid)], ['groups'])
        ann = self.student('ann.lee@mail.utoronto.ca')
        self.msg(ann, t='join', world=wid)
        room = ann['room']
        # Lab 2 starts: the same team, under its new name, carries on in the same copy (still open, not opened twice)
        self.srv.run_events(now=time.time() + 2 * 3600)
        self.assertEqual(c.groups(wid)['bob.ng@mail.utoronto.ca'], 'lab2-g01')
        self.assertEqual(c.copy_name(wid, 'lab2-g01'), 'lab1-g01')
        bob = self.student('bob.ng@mail.utoronto.ca')
        self.msg(bob, t='join', world=wid)
        self.assertIs(bob['room'], room)
        self.assertEqual([g['started'] for g in c.group_list(wid)], [True])


if __name__ == '__main__':
    unittest.main()
