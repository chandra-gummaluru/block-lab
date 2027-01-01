"""The course server: sign-in, groups, and each group's own copy of a world."""

import json
import time
import shutil
import smtplib
from unittest import mock
import re
import tempfile
import unittest
from pathlib import Path

from blocklab.course import Course, CourseError, clean_rules, setup
from blocklab.server import Server, ROOT


class CourseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / 'roster.csv').write_text(
            'utorid,email,name\nann1,Ann.Lee@mail.utoronto.ca,Ann\nbob2,bob.ng@mail.utoronto.ca,Bob\ncat3,cat.wu@mail.utoronto.ca,Cat\n'
        )
        (self.tmp / 'groups.json').write_text(
            json.dumps({'ann.lee@mail.utoronto.ca': 'g01', 'bob.ng@mail.utoronto.ca': 'g01'})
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
            mod_ids=[],
            course=self.course,
            log=lambda *a: None,
        )

    def code_for(self, email):
        """The code from the (console) email."""
        sent = [m for m in self.mail if m.startswith(f'[email to {email}]')]
        return re.search(r'(\d{6}) is your', sent[-1]).group(1)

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

    def test_what_students_can_never_do(self):
        """Whatever their browser sends, a student makes, changes and deletes no worlds, and gets none of the staff's
        pages. A member of staff who isn't an owner makes none either.
        """
        c = self.course
        boss = self.conn()
        self.msg(boss, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(boss, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        before = [w['id'] for w in c.worlds()], json.dumps(c.cfg, sort_keys=True)
        ann = self.sign_in_student('ann.lee@mail.utoronto.ca')
        for m in (
            {'t': 'worldCreate', 'title': 'Mine'},
            {'t': 'create', 'name': 'Mine'},
            {'t': 'import', 'data': {}},
            {'t': 'open', 'name': 'x'},
            {'t': 'delete', 'name': 'lab-1'},
            {'t': 'worldSet', 'world': 'lab-1', 'title': 'Mine', 'rules': {}},
            {'t': 'worldDelete', 'world': 'lab-1', 'name': 'Lab 1'},
            {'t': 'worldMods', 'world': 'lab-1', 'mods': ['outpost']},
            {'t': 'courseSet', 'name': 'Mine', 'students': {'worlds': True}},
            {'t': 'groupSet', 'world': 'lab-1', 'email': 'ann.lee@mail.utoronto.ca', 'group': 'g9'},
            {'t': 'emailSet', 'settings': {}},
        ):
            self.assertIn('Only course staff', self.msg(ann, **m), m)
        self.assertEqual((([w['id'] for w in c.worlds()]), json.dumps(c.cfg, sort_keys=True)), before)
        with mock.patch.object(c, 'session', return_value={'email': 'ta@utoronto.ca', 'name': 'TA', 'role': 'staff'}):
            ta = self.conn()
            self.msg(ta, t='hello', session='x')
            self.assertIn('Only the server owner', self.msg(ta, t='worldCreate', title='Mine'))

    def test_what_the_whole_server_lets_students_do(self):
        c = self.course
        boss = self.conn()
        self.msg(boss, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(boss, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        wid = 'lab-1'
        c.set_group(wid, 'ann.lee@mail.utoronto.ca', 'g01')
        self.msg(
            boss,
            t='worldSet',
            world=wid,
            hidden=False,
            rules={**c.rules(wid), 'build': False, 'console': True, 'commands': ['who', 'time']},
        )
        ann = self.sign_in_student('ann.lee@mail.utoronto.ca')
        lobby = lambda: self.msg(ann, t='worlds')[-1]['course']
        self.assertTrue(lobby()['tutorial'])
        self.assertNotIn('students', lobby())
        self.assertIsInstance(self.msg(ann, t='join', world=wid), list)
        p = ann['player']
        self.assertEqual(
            (p.rules['chat'], p.rules['console'], sorted(p.rules['commands'])), (True, False, ['time', 'who'])
        )
        self.assertTrue(p.rules['build'], 'students can always build')
        # the rest is the world's to say, whatever was turned off before there were fewer of these
        c.cfg['students'] = {'chat': False, 'commands': False}
        self.assertEqual(c.student_settings(), {'worlds': False, 'tutorial': True, 'groups': False})
        self.assertEqual((c.student_rules(wid)['chat'], len(c.student_rules(wid)['commands'])), (True, 2))
        got = self.msg(boss, t='courseSet', students={'tutorial': False, 'chat': False})
        self.assertEqual(got[-1]['course']['students'], {'worlds': False, 'tutorial': False, 'groups': False})
        self.msg(ann, t='leave')
        self.assertFalse(lobby()['tutorial'])
        self.assertFalse(Course(self.tmp / 'course').student_settings()['tutorial'])

    def test_students_make_worlds_of_their_own(self):
        c = self.course
        ann, bob, cat = (f'{n}@mail.utoronto.ca' for n in ('ann.lee', 'bob.ng', 'cat.wu'))
        boss = self.conn()
        self.msg(boss, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(boss, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        a, b, k = (self.sign_in_student(e) for e in (ann, bob, cat))
        make = lambda who, **m: self.msg(who, t='worldCreate', title='Ours', settings={'worldType': 'flat'}, **m)
        self.assertIn('Only course staff', make(a))
        self.msg(boss, t='courseSet', students={'worlds': True})
        lobby = lambda who: {w['id']: w for w in self.msg(who, t='worlds')[-1]['course']['worlds']}
        make(a, data={'format': 'blocklab-world'}, hidden=True)
        self.assertEqual((lobby(a)['ours']['mine'], lobby(a)['ours']['group'], lobby(b)), (True, 'g01', {}))
        self.assertIsInstance(self.msg(a, t='join', world='ours'), list)
        self.assertFalse(a['player'].rules['console'], 'still a student in it')
        self.assertIn('playing', self.msg(boss, t='worldDelete', world='ours', name='Ours'))
        self.msg(a, t='leave')
        # who's in it: only if that's on too, only people who are here already, and only in their own
        put = lambda who, w, e: self.msg(who, t='groupSet', world=w, email=e, group='g01')
        self.assertIn('Only course staff', put(a, 'ours', bob))
        self.msg(boss, t='courseSet', students={'groups': True})
        self.assertIn('student here', put(a, 'ours', 'stranger@gmail.com'))
        self.assertFalse(c.may_sign_in('stranger@gmail.com'))
        for w in ('lab-1', 'nope'):
            self.assertIsInstance(put(a, w, ann), str)
        self.assertIn('Only course staff', put(b, 'ours', bob))
        self.assertIsInstance(put(a, 'ours', bob), list)
        self.assertEqual(('mine' in lobby(b)['ours'], 'groups' in lobby(b)['ours'], lobby(k)), (False, False, {}))
        self.assertIn('stay in it', self.msg(a, t='groupRemove', world='ours', email=ann))
        for m in ({'t': 'worldSet', 'rules': {}}, {'t': 'worldMods', 'mods': []}, {'t': 'groups'}, {'t': 'copyReset'}):
            self.assertIn('Only course staff', self.msg(a, world='ours', **m))
        self.assertIsInstance(self.msg(a, t='groupRemove', world='ours', email=bob), list)
        self.assertEqual(lobby(b), {})
        # a few each, and theirs to delete
        make(a), make(a)
        self.assertIn('3 worlds', make(a))
        self.assertIn('Only course staff', self.msg(b, t='worldDelete', world='ours'))
        self.assertIn('Only course staff', self.msg(a, t='worldDelete', world='lab-1'))
        self.assertIsInstance(self.msg(a, t='worldDelete', world='ours'), list)
        self.assertEqual(len(lobby(a)), 2)

    def test_a_world_file_replaces_the_template(self):
        c = self.course
        wid = 'lab-1'
        boss = self.conn()
        self.msg(boss, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(boss, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        d = c.world_dir(wid)
        made = lambda: self.msg(boss, t='worlds')[-1]['course']['worlds'][0]['made']
        self.assertFalse(made(), 'only bare land so far')
        self.msg(boss, t='join', world=wid, group='__template__')
        self.msg(boss, t='leave')
        self.assertTrue(made())
        for r in self.srv.rooms.values():
            r.close()
        self.srv.rooms.clear()
        self.assertTrue(made(), 'and once it is saved')
        hut = json.loads((ROOT / 'sites' / 'wired-to-survive-hut.json').read_text(encoding='utf-8'))
        old = {
            'format': 'blocklab-world',
            'version': 1,
            'title': 'Village',
            'modData': {'outpost': {'epoch': 123.0, 'people': 7, 'robot': 'old'}},
            'eventsDone': ['e1'],
            'edits': {},
        }
        (d / 'template.json').write_text(json.dumps(old))
        read = lambda: json.loads((d / 'template.json').read_text())
        # only the owner, never while someone is in it
        ta = self.sign_in_student('ann.lee@mail.utoronto.ca')
        self.assertIsInstance(self.msg(ta, t='templateReplace', world=wid, data=hut), str)
        self.assertEqual(read(), old)
        self.srv.rooms[(wid, '')] = mock.Mock(players={1: {}})
        self.assertIn('right now', self.msg(boss, t='templateReplace', world=wid, data=hut))
        self.assertEqual(read(), old)
        self.srv.rooms.clear()
        for bad in (None, 'x', {'format': 'other'}):
            self.assertIn('not a BlockLab world', self.msg(boss, t='templateReplace', world=wid, data=bad))
        self.assertEqual(read(), old)
        self.assertIsInstance(self.msg(boss, t='templateReplace', world=wid, data=hut), list)
        self.assertTrue(made())
        new = read()
        o = new['modData']['outpost']
        self.assertEqual(
            (o['epoch'], o['people'], new['eventsDone'], new['settings']['land']), (123.0, 7, ['e1'], 'wilds')
        )
        self.assertNotEqual(o.get('robot'), 'old')
        kept = list((d / 'old-templates').iterdir())
        self.assertEqual([json.loads(f.read_text()) for f in kept], [old])

    def test_roster_and_codes(self):
        c = self.course
        self.assertEqual(
            set(c.roster()), {'ann.lee@mail.utoronto.ca', 'bob.ng@mail.utoronto.ca', 'cat.wu@mail.utoronto.ca'}
        )
        c.send_code('ANN.lee@mail.utoronto.ca')
        code = self.code_for('ann.lee@mail.utoronto.ca')
        with self.assertRaises(CourseError):
            c.check_code('ann.lee@mail.utoronto.ca', '000000' if code != '000000' else '111111')
        token, s = c.check_code('ann.lee@mail.utoronto.ca', code)
        self.assertEqual(s['role'], 'student')
        self.assertEqual(c.session(token)['email'], 'ann.lee@mail.utoronto.ca')
        # used up
        with self.assertRaises(CourseError):
            c.check_code('ann.lee@mail.utoronto.ca', code)
        # not on the roster: no email is sent, and the reply does not say so
        n = len(self.mail)
        c.send_code('stranger@gmail.com')
        self.assertFalse(any(m.startswith('[email to stranger') for m in self.mail[n:]))
        # too many tries
        c.send_code('bob.ng@mail.utoronto.ca')
        for _ in range(5):
            with self.assertRaises(CourseError):
                c.check_code('bob.ng@mail.utoronto.ca', 'nope')
        with self.assertRaisesRegex(CourseError, 'Too many'):
            c.check_code('bob.ng@mail.utoronto.ca', self.code_for('bob.ng@mail.utoronto.ca'))

    def test_staff_and_invites(self):
        c = self.course
        with self.assertRaises(CourseError):
            c.staff_sign_in('prof@utoronto.ca', 'wrong password')
        token, s = c.staff_sign_in('PROF@utoronto.ca', 'correct horse')
        self.assertEqual(s['role'], 'owner')
        link = c.invite('ta@utoronto.ca', 'Prof')
        inv = link.split('invite=')[1]
        self.assertEqual(c.invite_info(inv)['email'], 'ta@utoronto.ca')
        token, s = c.accept_invite(inv, 'Tess', 'ta password!')
        self.assertEqual((s['role'], s['name']), ('staff', 'Tess'))
        # used
        with self.assertRaises(CourseError):
            c.invite_info(inv)
        c.remove_staff('ta@utoronto.ca')
        self.assertIsNone(c.session(token))
        self.assertIn('scrypt$', (self.tmp / 'course' / 'staff.json').read_text())
        self.assertNotIn('ta password', (self.tmp / 'course' / 'staff.json').read_text())

    def test_students(self):
        from blocklab.course import parse_students

        self.assertEqual(
            parse_students('Ann Lee, Ann.Lee@u.ca\n"Ng, Bob" <bob@u.ca>\ncat@u.ca\n\nnot an email'),
            {'ann.lee@u.ca': 'Ann Lee', 'bob@u.ca': 'Ng, Bob', 'cat@u.ca': ''},
        )
        self.assertEqual(
            parse_students('\ufeffUTORid,First Name,Last Name,Email\nleeann1,Ann,Lee,ann@u.ca\n'),
            {'ann@u.ca': 'Ann Lee'},
        )
        c = self.course
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        rows = lambda: {s['email']: s for s in c.students()}
        self.assertEqual(
            {e: s['name'] for e, s in rows().items()},
            {'ann.lee@mail.utoronto.ca': 'Ann', 'bob.ng@mail.utoronto.ca': 'Bob', 'cat.wu@mail.utoronto.ca': 'Cat'},
        )
        out = self.msg(owner, t='studentsAdd', text='Dee Fox, dee@mail.utoronto.ca\nann.lee@mail.utoronto.ca')
        self.assertEqual(out[0]['message'], 'Added 1 student.')
        self.assertEqual(len(out[1]['students']), 4)
        self.assertEqual(rows()['ann.lee@mail.utoronto.ca']['name'], 'Ann')  # her name from the file is kept
        self.assertIn('no email', self.msg(owner, t='studentsAdd', text='Dee Fox'))
        dee = self.sign_in_student('dee@mail.utoronto.ca')  # added here, so she can sign in
        self.msg(owner, t='studentsAdd', text='Dee F., dee@mail.utoronto.ca')
        self.assertEqual(rows()['dee@mail.utoronto.ca']['name'], 'Dee F.')
        self.msg(owner, t='groupSet', world='lab-1', email='dee@mail.utoronto.ca', group='g01')
        self.assertEqual(rows()['dee@mail.utoronto.ca']['groups'], {'lab-1': 'g01'})
        # one added here, one from the file
        for e in ('dee@mail.utoronto.ca', 'bob.ng@mail.utoronto.ca'):
            self.msg(owner, t='studentRemove', email=e)
        self.assertEqual(set(rows()), {'ann.lee@mail.utoronto.ca', 'cat.wu@mail.utoronto.ca'})
        self.assertEqual(c.groups('lab-1'), {})
        self.assertIn('Sign in first', self.msg(dee, t='students'))
        self.assertFalse(c.may_sign_in('bob.ng@mail.utoronto.ca'))
        # put back by hand
        self.msg(owner, t='groupSet', world='lab-1', email='bob.ng@mail.utoronto.ca', group='g02')
        self.assertTrue(c.may_sign_in('bob.ng@mail.utoronto.ca'))
        ann = self.sign_in_student('ann.lee@mail.utoronto.ca')
        self.assertIn('Only course staff', self.msg(ann, t='students'))

    def test_course_settings(self):
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='courseSet', name=' CSC258  Winter 2027 ', timezone='Europe/Paris')
        again = Course(self.tmp / 'course', log=lambda *a: None)
        self.assertEqual((again.name, again.tz_name()), ('CSC258 Winter 2027', 'Europe/Paris'))
        self.assertIn('Give the course a name', self.msg(owner, t='courseSet', name=' '))
        self.assertIn('time zone', self.msg(owner, t='courseSet', timezone='Mars/Base'))

    def test_the_commands_students_can_be_given(self):
        srv = Server(
            single=False,
            world=None,
            worlds_dir=self.tmp / 'unused2',
            mods_dir=ROOT / 'mods',
            course=self.course,
            log=lambda *a: None,
        )
        cmds = {c['name']: c for c in srv.mod_commands()}  # no world has been open yet
        self.assertEqual({cmds[c]['mod'] for c in ('chips', 'benches', 'outpost')}, {None}, 'no mod: part of the game')
        self.assertNotIn('Staff', cmds['outpost']['help'])
        self.assertFalse({'givebook', 'ores'} & set(cmds))

    def test_roles(self):
        c = self.course
        accept = lambda link, name: c.accept_invite(link.split('invite=')[1], name, 'a password!')
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        accept(c.invite('ta@utoronto.ca', 'Prof'), 'Tess')
        ta = self.conn()
        self.msg(ta, t='staffSignIn', email='ta@utoronto.ca', password='a password!')
        # staff can't promote themselves
        self.assertIn('owner', self.msg(ta, t='staffRole', email='ta@utoronto.ca', role='owner'))
        # there's always an owner left
        self.assertIn('own role', self.msg(owner, t='staffRole', email='Prof@utoronto.ca', role='staff'))
        self.assertIn('no such role', self.msg(owner, t='staffRole', email='ta@utoronto.ca', role='king'))
        self.assertIsInstance(self.msg(owner, t='staffRole', email='ta@utoronto.ca', role='owner'), list)
        # without signing in again
        self.assertIsInstance(self.msg(ta, t='worldCreate', title='Mine', settings={'worldType': 'flat'}), list)
        self.assertIn('your own account', self.msg(owner, t='removeStaff', email='prof@utoronto.ca'))
        self.msg(owner, t='staffRole', email='ta@utoronto.ca', role='staff')
        self.assertIsInstance(self.msg(ta, t='worldCreate', title='Again', settings={'worldType': 'flat'}), str)
        # an invite can carry a role, and can be called off
        self.assertEqual(accept(c.invite('co@utoronto.ca', 'Prof', 'owner'), 'Cole')[1]['role'], 'owner')
        self.msg(owner, t='invite', email='late@utoronto.ca')
        self.assertEqual([i['email'] for i in c.staff_list()['invites']], ['late@utoronto.ca'])
        self.msg(owner, t='staffRole', email='late@utoronto.ca', role='owner')
        self.assertEqual(c.staff_list()['invites'][0]['role'], 'owner')
        self.msg(owner, t='removeStaff', email='late@utoronto.ca')
        self.assertEqual(c.staff_list()['invites'], [])

    def test_staff_edit_groups(self):
        c, wid = self.course, 'lab-1-circuits'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1: Circuits', settings={'worldType': 'flat'})
        self.assertEqual(c.groups(wid), {})
        # upload, in either format; adds to what's there unless replace is set
        out = self.msg(
            owner,
            t='groupsUpload',
            world=wid,
            data={'ann.lee@mail.utoronto.ca': 'g01', 'bob.ng@mail.utoronto.ca': 'g01'},
        )
        self.assertIn('Added 2', out[0]['message'])
        self.assertEqual(out[1]['t'], 'groups')
        self.msg(owner, t='groupsUpload', world=wid, data={'g02': ['Cat.Wu@mail.utoronto.ca', 'not an email']})
        self.assertEqual(
            c.groups(wid),
            {'ann.lee@mail.utoronto.ca': 'g01', 'bob.ng@mail.utoronto.ca': 'g01', 'cat.wu@mail.utoronto.ca': 'g02'},
        )
        self.msg(owner, t='groupsUpload', world=wid, data={'g03': ['ann.lee@mail.utoronto.ca']}, replace=True)
        self.assertEqual(c.groups(wid), {'ann.lee@mail.utoronto.ca': 'g03'})
        self.assertIsInstance(self.msg(owner, t='groupsUpload', world=wid, data=['nope']), str)
        # one at a time: add, move, remove
        self.assertIn(
            'is in group g01',
            self.msg(owner, t='groupSet', world=wid, email='Bob.Ng@mail.utoronto.ca', group='g01')[0]['message'],
        )
        self.assertIn(
            'Moved',
            self.msg(owner, t='groupSet', world=wid, email='bob.ng@mail.utoronto.ca', group='g03')[0]['message'],
        )
        self.assertIsInstance(self.msg(owner, t='groupSet', world=wid, email='bob', group='g01'), str)
        self.assertIsInstance(self.msg(owner, t='groupSet', world=wid, email='a@b.ca', group='bad group!'), str)
        self.msg(owner, t='groupRemove', world=wid, email='ann.lee@mail.utoronto.ca')
        self.assertEqual(c.groups(wid), {'bob.ng@mail.utoronto.ca': 'g03'})
        self.assertEqual(json.loads((c.world_dir(wid) / 'groups.json').read_text()), {'bob.ng@mail.utoronto.ca': 'g03'})
        # a student added by hand can sign in without being on the roster file
        self.msg(owner, t='groupSet', world=wid, email='dee.new@mail.utoronto.ca', group='g04')
        self.sign_in_student('dee.new@mail.utoronto.ca')

    def test_older_worlds_with_a_groups_file(self):
        c = self.course
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        w = c.world('lab-1')
        w['groups'] = str(self.tmp / 'groups.json')
        c.save_world('lab-1', w)
        self.assertEqual(c.groups('lab-1'), {'ann.lee@mail.utoronto.ca': 'g01', 'bob.ng@mail.utoronto.ca': 'g01'})
        # editing copies it into the world
        self.msg(owner, t='groupSet', world='lab-1', email='cat.wu@mail.utoronto.ca', group='g02')
        self.assertEqual(len(c.groups('lab-1')), 3)
        self.assertNotIn('groups', c.world('lab-1'))

    def sign_in_student(self, email):
        conn = self.conn()
        self.msg(conn, t='codeRequest', email=email)
        out = self.msg(conn, t='codeVerify', email=email, code=self.code_for(email))
        self.assertEqual(out[0]['t'], 'session')
        return conn

    def test_one_place_at_a_time(self):
        """Joining again from another tab, or after the connection dropped, takes over: the same person, with their
        things.
        """
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        ann = 'ann.lee@mail.utoronto.ca'
        self.msg(owner, t='studentsAdd', text='"Lee, Ann" <ann.lee@mail.utoronto.ca>')
        self.msg(owner, t='groupSet', world='lab-1', email=ann, group='g01')
        self.msg(owner, t='worldSet', world='lab-1', hidden=False)
        a = self.sign_in_student(ann)
        self.msg(a, t='join', world='lab-1')
        r = a['room']
        self.assertEqual(a['player'].name, 'Ann Lee')
        r.handle(a['player'], {'t': 'state', 'data': {'pos': [1, 70, 1], 'inv': ['x']}})
        self.assertIn('annlee', r.players_saved)
        self.course.codes.clear()
        b = self.sign_in_student(ann)
        self.msg(b, t='join', world='lab-1')
        self.assertIsNone(a['player'])
        self.assertEqual([p.name for p in r.players.values()], ['Ann Lee'])
        self.assertEqual(b['player'].key, 'annlee')
        self.assertTrue(any(m.get('t') == 'kicked' for m in a['out']))
        self.assertEqual(next(m for m in b['out'] if m.get('t') == 'welcome')['you']['inv'], ['x'])

    def test_what_is_locked_in_the_template_is_locked_for_groups_that_have_started(self):
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        wid = 'lab-1'
        t, g = self.srv.course_room(wid, None), self.srv.course_room(wid, 'g01')
        self.assertEqual(g.world.locks, {})
        for r in (t, g):
            r.world.chunk(0, 0)
            r.world.set_block(1, 90, 1, r.registry.B['stone'])
        t.locks.put([(1, 90, 1)], True)
        for _ in range(20):
            t.tick()
        self.assertFalse(g.world.set_block(1, 90, 1, 0), 'one that is open hears of it at once')
        t.save()
        late = self.srv.course_room(wid, 'g02')
        late.world.chunk(0, 0)
        late.world.set_block(1, 90, 1, late.registry.B['stone'])
        self.assertFalse(late.world.set_block(1, 90, 1, 0))
        # and from the file, when nobody is in the template
        self.srv.rooms.clear()
        again = self.srv.course_room(wid, 'g01')
        self.assertEqual(again.world.locks, {(1, 90, 1): 'stone'})

    def test_copies(self):
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        self.msg(owner, t='groupsUpload', world='lab-1', data=json.loads((self.tmp / 'groups.json').read_text()))
        wd = self.tmp / 'course' / 'worlds' / 'lab-1'
        self.assertTrue((wd / 'template.json').exists())

        ann = self.sign_in_student('ann.lee@mail.utoronto.ca')
        lobby = ann['out'][-1]
        self.assertEqual(lobby['course']['worlds'], [])  # new worlds start hidden from students
        self.assertIn('not open yet', self.msg(ann, t='join', world='lab-1'))
        self.msg(owner, t='worldSet', world='lab-1', hidden=False)
        self.msg(ann, t='worlds')
        self.assertEqual(
            ann['out'][-1]['course']['worlds'],
            [{'id': 'lab-1', 'title': 'Lab 1', 'group': 'g01', 'section': '', 'open': True, 'when': ''}],
        )

        out = self.msg(ann, t='join', world='lab-1')
        self.assertEqual(out[0]['t'], 'welcome')
        self.assertTrue((wd / 'copies' / 'g01.json').exists())
        ann_room = ann['room']
        # a stone block in group g01's copy
        ann_room.handle(ann['player'], {'t': 'set', 'x': 3, 'y': 5, 'z': 3, 'id': 1})

        bob = self.sign_in_student('bob.ng@mail.utoronto.ca')
        self.msg(bob, t='join', world='lab-1')
        self.assertIs(bob['room'], ann_room)  # same group, same copy

        cat = self.sign_in_student('cat.wu@mail.utoronto.ca')
        # on the roster, not in the groups file
        self.assertIn('not in a group', self.msg(cat, t='join', world='lab-1'))
        self.assertIn('staff', self.msg(cat, t='groups', world='lab-1'))

        ta = self.conn()
        self.msg(ta, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        groups = self.msg(ta, t='groups', world='lab-1')[0]
        self.assertEqual(
            groups['groups'],
            [
                {
                    'id': 'g01',
                    'section': '',
                    'own': '',
                    'members': ['ann.lee@mail.utoronto.ca', 'bob.ng@mail.utoronto.ca'],
                    'started': True,
                    'online': 2,
                }
            ],
        )
        self.assertIn('No group', self.msg(ta, t='join', world='lab-1', group='g99'))
        self.msg(ta, t='join', world='lab-1', group='g01')
        self.assertIs(ta['room'], ann_room)
        self.assertTrue(ta['player'].local)  # staff get admin powers in the copy
        self.msg(ta, t='leave')
        self.msg(ta, t='join', world='lab-1', group='__template__')
        self.assertIsNot(ta['room'], ann_room)  # the template is its own world
        self.msg(ta, t='leave')

        # reset: not while the group is playing; afterwards the copy starts again from the template
        self.assertIn('playing', self.msg(owner, t='copyReset', world='lab-1', group='g01'))
        self.msg(ann, t='leave')
        self.msg(bob, t='leave')
        self.msg(owner, t='copyReset', world='lab-1', group='g01')
        self.assertFalse((wd / 'copies' / 'g01.json').exists())

    def test_students_cannot_do_staff_things(self):
        ann = self.sign_in_student('ann.lee@mail.utoronto.ca')
        for m in (
            {'t': 'worldCreate', 'title': 'x'},
            {'t': 'invite', 'email': 'a@b.ca'},
            {'t': 'copyReset', 'world': 'x', 'group': 'g'},
            {'t': 'groupSet', 'world': 'x', 'email': 'ann.lee@mail.utoronto.ca', 'group': 'g9'},
            {'t': 'groupsUpload', 'world': 'x', 'data': {}},
        ):
            self.assertIsInstance(self.msg(ann, **m), str)
        ta_link = self.course.invite('ta@utoronto.ca', 'Prof')
        ta = self.conn()
        self.msg(ta, t='inviteAccept', token=ta_link.split('invite=')[1], name='Tess', password='12345678')
        self.assertIn('owner', self.msg(ta, t='invite', email='x@y.ca'))

    def test_deleting_a_world_and_putting_it_back(self):
        c = self.course
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        wid = 'lab-1'
        ann = 'ann.lee@mail.utoronto.ca'
        self.msg(owner, t='groupsUpload', world=wid, data={'g01': [ann, 'only.here@mail.utoronto.ca']})
        self.msg(owner, t='worldSet', world=wid, hidden=False)
        (c.world_dir(wid) / 'copies').mkdir(exist_ok=True)
        (c.world_dir(wid) / 'copies' / 'g01.json').write_text('{"their": "work"}')
        c.add_staff('ta@utoronto.ca', 'TA', 'a password!')
        ta = self.conn()
        self.msg(ta, t='staffSignIn', email='ta@utoronto.ca', password='a password!')
        self.assertIsInstance(self.msg(ta, t='worldDelete', world=wid, name='Lab 1'), str)  # owners only,
        self.assertIsInstance(self.msg(self.sign_in_student(ann), t='worldDelete', world=wid, name='Lab 1'), str)
        self.assertIn('Type the world', self.msg(owner, t='worldDelete', world=wid, name='Lab 2'))  # by name,
        # and not while someone's in it
        self.srv.rooms[(wid, 'g01')] = mock.Mock(players={1: {}})
        self.assertIn('right now', self.msg(owner, t='worldDelete', world=wid, name='Lab 1'))
        room = self.srv.rooms[(wid, 'g01')] = mock.Mock(players={})
        self.assertEqual(len(c.worlds()), 1)
        out = self.msg(owner, t='worldDelete', world=wid, name=' lab 1 ')
        self.assertIsInstance(out, list)
        room.close.assert_called_once()
        self.assertEqual(self.srv.rooms, {})
        self.assertEqual((c.worlds(), out[-1]['course']['worlds']), ([], []))
        self.assertIn('only.here@mail.utoronto.ca', {s['email'] for s in c.students()})
        self.assertIsInstance(self.msg(owner, t='groups', world=wid), str)
        # a new one can have its name, and the old one's folder has everything it had
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        (gone,) = (c.dir / 'deleted-worlds').iterdir()
        self.assertEqual((gone / 'copies' / 'g01.json').read_text(), '{"their": "work"}')
        shutil.move(gone, c.world_dir('old-lab'))
        self.assertEqual((len(c.worlds()), c.groups('old-lab')[ann]), (2, 'g01'))

    def test_the_course_sections_and_each_students(self):
        c = self.course
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'})
        wid = 'lab-1'
        ann = 'ann.lee@mail.utoronto.ca'
        bob = 'bob.ng@mail.utoronto.ca'
        cat = 'cat.wu@mail.utoronto.ca'
        self.msg(owner, t='groupsUpload', world=wid, data={'g01': [ann, bob], 'g02': [cat]})
        self.assertIn('Settings first', self.msg(owner, t='studentSection', email=ann, section='PRA0101'))
        self.msg(
            owner, t='courseSet', name='CSC258', timezone='UTC', sections=['PRA0101', 'pra0101', ' PRA0201 ', 'PRA0301']
        )
        self.assertEqual(
            (c.course_sections(), owner['out'][-1]['course']['sections']), (['PRA0101', 'PRA0201', 'PRA0301'],) * 2
        )
        self.assertIsInstance(self.msg(owner, t='courseSet', name='CSC258', sections=['<b>']), str)
        self.assertEqual(len(c.course_sections()), 3)
        for e in (ann, bob, cat):
            self.msg(owner, t='studentSection', email=e, section='PRA0201')
        self.assertEqual({s['email']: s['section'] for s in c.students()}, dict.fromkeys((ann, bob, cat), 'PRA0201'))
        # a group is in the section its students are all in, unless it was given one itself
        self.assertEqual(c.sections(wid), {'g01': 'PRA0201', 'g02': 'PRA0201'})
        self.msg(owner, t='studentSection', email=bob, section='PRA0301')
        self.assertEqual(c.sections(wid), {'g02': 'PRA0201'})
        self.msg(owner, t='groupSection', world=wid, group='g01', section='PRA0101')
        self.assertEqual(c.sections(wid)['g01'], 'PRA0101')
        self.assertEqual(
            [(g['section'], g['own']) for g in c.group_list(wid)], [('PRA0101', 'PRA0101'), ('PRA0201', '')]
        )
        # from a class list, a new section joins the course's; and one that's taken away takes its students out
        self.msg(owner, t='studentsAdd', text='Dee Fox, dee@mail.utoronto.ca, PRA0401')
        self.assertEqual(c.course_sections()[-1], 'PRA0401')
        self.msg(owner, t='courseSet', sections=['PRA0201', 'PRA0301'])
        self.assertEqual(c.course_sections(), ['PRA0201', 'PRA0301'])
        self.assertEqual(
            (c.own_sections(wid), {s['email']: s['section'] for s in c.students()}['dee@mail.utoronto.ca']), ({}, '')
        )
        student = self.sign_in_student(ann)
        self.assertNotIn('sections', student['out'][-1]['course'])
        self.assertIsInstance(self.msg(student, t='studentSection', email=ann, section='PRA0301'), str)
        self.assertEqual({s['email']: s['section'] for s in c.students()}[ann], 'PRA0201')

    def test_sections_and_time_zone(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo

        c, wid = self.course, 'lab-1'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', settings={'worldType': 'flat'}, timezone='Europe/Paris')
        self.assertEqual(c.tz_name(wid), 'Europe/Paris')  # a new world starts in its maker's time zone
        self.msg(
            owner,
            t='groupsUpload',
            world=wid,
            data={
                'g01': {'section': 'PRA0101', 'members': ['ann.lee@mail.utoronto.ca']},
                'g02': ['bob.ng@mail.utoronto.ca'],
                'g03': ['cat.wu@mail.utoronto.ca'],
            },
        )
        self.msg(owner, t='groupSection', world=wid, group='g02', section='PRA0201')
        self.assertEqual(c.sections(wid), {'g01': 'PRA0101', 'g02': 'PRA0201'})
        self.assertIsInstance(self.msg(owner, t='groupSection', world=wid, group='g09', section='PRA0101'), str)
        self.assertIsInstance(self.msg(owner, t='groupSection', world=wid, group='g01', section='<b>'), str)
        self.assertIsInstance(self.msg(owner, t='worldSet', world=wid, timezone='Mars/Base'), str)
        rules = {
            'schedule': {
                'limit': True,
                'sessions': [
                    {'days': [1], 'start': '14:00', 'end': '16:00', 'section': 'pra0101'},
                    {'days': [3], 'start': '14:00', 'end': '16:00', 'section': 'PRA0201'},
                ],
            }
        }
        self.msg(owner, t='worldSet', world=wid, hidden=False, timezone='America/Vancouver', rules=rules)
        at = lambda s: datetime.fromisoformat(s).replace(tzinfo=ZoneInfo('America/Vancouver')).timestamp()
        tue = at('2027-01-12 15:00')
        self.assertTrue(c.access(wid, tue, 'PRA0101')['open'])
        self.assertEqual(c.access(wid, tue, 'PRA0201')['text'], 'Opens Thu Jan 14, 2:00 PM')
        self.assertEqual(
            c.access(wid, tue, ''), {'open': False, 'closes': None, 'text': 'Your group has no section yet'}
        )
        # 3 PM in Toronto, but only noon here
        self.assertFalse(c.access(wid, at('2027-01-12 12:00'), 'PRA0101')['open'])
        self.assertIn('no section yet', self.msg(self.sign_in_student('cat.wu@mail.utoronto.ca'), t='join', world=wid))
        # students playing: only the section whose session is over is sent out
        with mock.patch('blocklab.server.time.time', return_value=tue):
            ann = self.conn()
            bob = self.conn()
            for cn, g in ((ann, 'g01'), (bob, 'g02')):
                cn['room'] = self.srv.course_room(wid, g)
                cn['player'] = cn['room'].join(g, cn['send'], rules=c.rules(wid))
                cn['player'].conn = cn
            self.srv.enforce_schedules()
        self.assertTrue(ann['player'])
        self.assertIsNone(bob['player'])
        # a group that carries on under a new name stays in its section, unless the new teams say otherwise
        c.switch_groups(
            wid,
            {'ann.lee@mail.utoronto.ca': 'lab2-g01', 'bob.ng@mail.utoronto.ca': 'lab2-g02'},
            {'lab2-g02': 'PRA0301'},
        )
        self.assertEqual(c.sections(wid), {'lab2-g01': 'PRA0101', 'lab2-g02': 'PRA0301'})

    def test_rules_and_schedule(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo

        c, wid = self.course, 'lab-1'
        owner = self.conn()
        self.msg(owner, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(owner, t='worldCreate', title='Lab 1', mode='creative', settings={'worldType': 'flat'})
        self.msg(owner, t='groupsUpload', world=wid, data={'ann.lee@mail.utoronto.ca': 'g01'})
        self.assertEqual(c.rules(wid)['mode'], 'creative')
        # bad settings are refused with a reason
        for bad in (
            {'schedule': {'limit': True, 'sessions': []}},
            {'schedule': {'limit': True, 'sessions': [{'days': [1], 'start': '16:00', 'end': '14:00'}]}},
            {'schedule': {'limit': True, 'sessions': [{'days': [], 'start': '14:00', 'end': '16:00'}]}},
            {'commands': ['rm -rf']},
            {'mode': 'god'},
        ):
            self.assertIsInstance(self.msg(owner, t='worldSet', world=wid, rules=bad), str)
        rules = {
            'mode': 'survival',
            'commands': ['who'],
            'schedule': {
                'limit': True,
                'sessions': [{'days': [1, 3], 'start': '14:00', 'end': '16:00'}],
                'from': '2027-01-11',
                'until': '2027-04-09',
            },
        }
        self.msg(owner, t='worldSet', world=wid, hidden=False, rules=rules)
        tz = ZoneInfo('America/Toronto')
        at = lambda s: datetime.fromisoformat(s).replace(tzinfo=tz).timestamp()
        self.assertEqual(c.access(wid, at('2027-01-12 15:30'))['text'], 'Open until 4:00 PM')
        self.assertEqual(c.access(wid, at('2027-01-12 16:00'))['text'], 'Opens Thu Jan 14, 2:00 PM')
        self.assertFalse(c.access(wid, at('2027-04-13 15:00'))['open'])  # after the term
        self.assertEqual(c.schedule_text(wid), 'Tue, Thu 14:00–16:00 · Jan 11 – Apr 9')
        # closed: students can't join; staff still can
        open_now = {'open': True, 'closes': time.time() + 30, 'text': 'Open until 4:00 PM'}
        with mock.patch.object(
            Course, 'access', return_value={'open': False, 'closes': None, 'text': 'Opens Thu Jan 14, 2:00 PM'}
        ):
            ann = self.sign_in_student('ann.lee@mail.utoronto.ca')
            self.assertIn('closed right now. Opens Thu', self.msg(ann, t='join', world=wid))
        with mock.patch.object(Course, 'access', return_value=open_now):
            self.msg(ann, t='join', world=wid)
            welcome = next(m for m in ann['out'] if m.get('t') == 'welcome')
            self.assertEqual((welcome['world']['mode'], welcome['rules']['build']), ('survival', True))
            r = ann['room']
            p = ann['player']
            # the server holds students to the rules
            r.world.chunk(0, 0)
            ann['out'].clear()
            r.handle(p, {'t': 'chat', 'text': '/time night'})
            self.assertIn('/time is turned off', ann['out'][-1]['text'])
            r.handle(p, {'t': 'chat', 'text': '/who'})
            self.assertIn('Here:', ann['out'][-1]['text'])
            # a 30-second-left session: warned, then sent out when it closes
            self.srv.enforce_schedules()
            self.assertTrue(any(m.get('t') == 'toast' and '1 minute' in m['message'] for m in ann['out']))
        # staff change the rules while she plays: she gets them straight away
        with mock.patch.object(Course, 'access', return_value=open_now):
            self.msg(owner, t='worldSet', world=wid, rules={'mode': 'creative'})
            self.assertEqual([m for m in ann['out'] if m.get('t') == 'rules'][-1]['mode'], 'creative')
            # what can't be made, too, and back to what the world itself says
            for items, now in ((['torch', 'no such "thing"'], ['torch']), (None, [])):
                self.msg(owner, t='worldSet', world=wid, rules={'uncraftable': items})
                heard = [m for m in ann['out'] if m.get('t') == 'clock'][-1]
                self.assertEqual(heard['settings']['uncraftable'], now)
            # and how fast food, water and energy go down
            for rate, now in ((0.25, 0.25), (None, 1)):
                self.msg(owner, t='worldSet', world=wid, rules={'needs': rate})
                heard = [m for m in ann['out'] if m.get('t') == 'clock'][-1]
                self.assertEqual(heard['settings']['needs'], now)
            for bad in (0, 99, 'fast', True):
                with self.assertRaises(CourseError):
                    clean_rules({'needs': bad})
        with mock.patch.object(
            Course, 'access', return_value={'open': False, 'closes': None, 'text': 'Opens Thu Jan 14, 2:00 PM'}
        ):
            self.srv.enforce_schedules()
        self.assertTrue(any(m.get('t') == 'kicked' for m in ann['out']))
        self.assertIsNone(ann.get('player'))


class EmailSettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        setup(
            self.tmp / 'course',
            name='CSC258 Test',
            owner_email='prof@utoronto.ca',
            owner_name='Prof',
            password='correct horse',
            roster='',
        )
        self.course = Course(self.tmp / 'course', log=lambda *a: None)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_settings_saved_and_password_private(self):
        c = self.course
        self.assertEqual(c.email_settings()['method'], 'console')
        # console sends nothing
        with self.assertRaises(CourseError):
            c.test_email('prof@utoronto.ca')
        with self.assertRaises(CourseError):
            c.set_email({'method': 'smtp', 'host': ''})
        with self.assertRaises(CourseError):
            c.set_email({'method': 'smtp', 'host': 'smtp.x.ca', 'port': 'abc'})
        c.set_email(
            {
                'method': 'smtp',
                'host': 'smtp.x.ca',
                'port': '465',
                'security': 'ssl',
                'user': 'me@x.ca',
                'password': 'pw1',
                'from': 'Lab <me@x.ca>',
            }
        )
        e = c.email_settings()
        self.assertEqual(
            (e['method'], e['host'], e['port'], e['security'], e['user'], e['passwordSaved']),
            ('smtp', 'smtp.x.ca', 465, 'ssl', 'me@x.ca', True),
        )
        self.assertNotIn('pw1', json.dumps(e))
        self.assertNotIn('pw1', (self.tmp / 'course' / 'course.json').read_text())
        pwfile = self.tmp / 'course' / 'email-password'
        self.assertEqual(pwfile.read_text(), 'pw1')
        self.assertEqual(pwfile.stat().st_mode & 0o777, 0o600)
        c.set_email({'method': 'smtp', 'security': 'starttls', 'port': 587})  # blank password keeps the saved one
        self.assertEqual(c.mailer.password(), 'pw1')
        self.assertEqual(Course(self.tmp / 'course').email_settings()['security'], 'starttls')  # survives a restart
        c.set_email({'method': 'smtp', 'clearPassword': True})
        self.assertFalse(pwfile.exists())

    def test_smtp_delivery(self):
        sent = []

        class FakeSMTP:
            def __init__(self, host, port, timeout=None):
                sent.append(('connect', host, port))

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass

            def starttls(self):
                sent.append(('starttls',))

            def login(self, u, p):
                if p != 'right':
                    raise smtplib.SMTPAuthenticationError(535, b'bad')
                sent.append(('login', u))

            def send_message(self, m):
                sent.append(('send', m['To'], m['From']))

        c = self.course
        c.set_email(
            {
                'method': 'smtp',
                'host': 'smtp.x.ca',
                'port': 587,
                'security': 'starttls',
                'user': 'me@x.ca',
                'password': 'wrong',
                'from': 'Lab <me@x.ca>',
            }
        )
        with mock.patch('smtplib.SMTP', FakeSMTP):
            with self.assertRaisesRegex(CourseError, 'username or password'):
                c.test_email('prof@utoronto.ca')
            c.set_email({'method': 'smtp', 'password': 'right'})
            c.test_email('prof@utoronto.ca')
        self.assertEqual(
            sent[-4:],
            [
                ('connect', 'smtp.x.ca', 587),
                ('starttls',),
                ('login', 'me@x.ca'),
                ('send', 'prof@utoronto.ca', 'Lab <me@x.ca>'),
            ],
        )


class SectionsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def test_sections_come_from_the_class_list(self):
        from blocklab.course import parse_student_sections as p

        self.assertEqual(p('Name,Email,Section\nAnn Lee,ann@x.ca,PRA0101\nBob Ng,bob@x.ca,\n'), {'ann@x.ca': 'PRA0101'})
        self.assertEqual(
            p('Ann Lee, ann@x.ca, TUT 0201\nBob Ng, bob@x.ca\nCat Wu, cat@x.ca, evening', known=['Evening']),
            {'ann@x.ca': 'TUT 0201', 'cat@x.ca': 'Evening'},
        )


if __name__ == '__main__':
    unittest.main()
