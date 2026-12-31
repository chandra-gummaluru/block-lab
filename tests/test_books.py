"""Books: students read the ones they've been given (/give, on the Schedule or typed by staff); staff read and write
them all.
"""

import base64
import json
import re
import shutil
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from blocklab.books import guide_alone
from blocklab.course import Course, CourseError, clean_books, setup
from blocklab.room import Room
from blocklab.server import Server, ROOT

DOT = base64.b64encode(
    bytes.fromhex(
        '89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082'
    )
).decode()
MANUAL = 'outpost:manual'


class BooksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.mail = []
        (self.tmp / 'roster.csv').write_text(
            'utorid,email,name\nann1,ann.lee@mail.utoronto.ca,Ann\nbob2,bob.ng@mail.utoronto.ca,Bob\ncat3,cat.wu@mail.utoronto.ca,Cat\n'
        )
        setup(
            self.tmp / 'course',
            name='Test',
            owner_email='prof@utoronto.ca',
            owner_name='Prof',
            password='correct horse',
            roster=str(self.tmp / 'roster.csv'),
        )
        self.c = Course(self.tmp / 'course', log=self.mail.append)
        self.srv = Server(
            single=False,
            world=None,
            worlds_dir=self.tmp / 'unused',
            mods_dir=ROOT / 'mods',
            mod_ids=['circuits', 'outpost'],
            course=self.c,
            log=lambda *a: None,
        )
        self.prof = self.conn()
        self.msg(self.prof, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(self.prof, t='worldCreate', title='Lab', settings={'worldType': 'flat'}, mods=['circuits', 'outpost'])
        self.msg(
            self.prof,
            t='groupsUpload',
            world='lab',
            data={
                'g01': {'section': 'PRA0101', 'members': ['ann.lee@mail.utoronto.ca']},
                'g02': {'section': 'PRA0102', 'members': ['bob.ng@mail.utoronto.ca']},
                'g03': ['cat.wu@mail.utoronto.ca'],
            },
        )
        # (the guide, which everybody has from the start, has tests of its own)
        self.msg(self.prof, t='worldSet', world='lab', hidden=False, books={'game:guide': {'first': False}})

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

    def student(self, name):
        email = {'ann': 'ann.lee', 'bob': 'bob.ng', 'cat': 'cat.wu'}[name] + '@mail.utoronto.ca'
        conn = self.conn()
        self.msg(conn, t='codeRequest', email=email)
        code = re.search(r'(\d{6}) is your', [m for m in self.mail if m.startswith(f'[email to {email}]')][-1]).group(1)
        self.msg(conn, t='codeVerify', email=email, code=code)
        self.msg(conn, t='join', world='lab')
        return conn

    def read(self, conn, **m):
        conn['out'].clear()
        conn['room'].handle(conn['player'], {'t': 'book?', **m})
        return [x for x in conn['out'] if x.get('t') == 'book'][-1]

    def at(self, minutes):
        return (datetime.now(self.c.tz('lab')) + timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M')

    def gives(self, *what):
        """On the Schedule: (when, what[, section])."""
        events = [
            {'at': self.at(at), 'action': 'commands', 'commands': [f'/give everyone {b}'], 'section': ''.join(sec)}
            for at, b, *sec in what
        ]
        return self.msg(self.prof, t='worldSet', world='lab', events=events)

    def chats(self, conn):
        return [m['text'] for m in conn['out'] if m.get('t') == 'chat']

    def got(self, conn):
        return [m['item'].removeprefix('book.').removeprefix(f'{MANUAL}.') for m in conn['out'] if m.get('t') == 'give']

    def test_the_guide_after_the_tutorial(self):
        d = guide_alone()
        self.assertEqual(d['item']['read'], [d['book']['book'], None])
        self.assertTrue(d['book']['text'].startswith('# Survival Guide'))
        self.assertTrue(all(p.startswith('data:') for p in d['book']['pictures'].values()))

    def test_what_nobody_has_been_given_is_never_sent(self):
        self.gives((-5, 'lab1'), (-1, 'lab2'), (90, 'lab3'))
        ann = self.student('ann')
        self.assertEqual(self.got(ann), ['lab1', 'lab2'])
        self.assertIn('You have a new book, Lab 2: Collecting Water. Hold it in your hand and click to read it.', self.chats(ann))
        got = self.read(ann, book=MANUAL, chapter='lab2')
        self.assertEqual((got['chapter'], got['text'][:7]), ('lab2', '# Lab 2'))
        self.assertEqual([c['id'] for c in got['chapters']], ['lab2'])
        self.assertTrue(
            got['pictures'] and all(v.startswith('data:image/png;base64,') for v in got['pictures'].values())
        )
        for lab in ('lab3', 'lab7'):
            got = json.dumps(self.read(ann, book=MANUAL, chapter=lab))
            self.assertNotIn('Monitoring', got)
            self.assertNotIn('Robot', got)
        self.assertNotIn('Lab 3', json.dumps(ann['room'].registry.to_client()))
        # nor can it be had any other way
        room, p = ann['room'], ann['player']
        ann['out'].clear()
        room.handle(p, {'t': 'chat', 'text': '/give everyone lab 7'})
        self.assertFalse(self.got(ann))
        self.msg(ann, t='leave')
        ann['room'] = ann['player'] = None
        for t in ('chapterGet', 'chapterSave', 'bookSave', 'bookRemove', 'worldSet'):
            self.assertIn(
                'Only course staff',
                self.msg(ann, t=t, world='lab', book=MANUAL, chapter='lab7', books={}),
            )
        self.assertEqual(
            list((ROOT / 'blocklab' / 'builtin' / 'outpost').glob('assets/*')),
            [],
            'anyone can fetch what is in assets/',
        )

    def test_on_its_date_by_section_and_once(self):
        ann, bob, cat = map(self.student, ('ann', 'bob', 'cat'))
        self.assertEqual([self.got(x) for x in (ann, bob, cat)], [[]] * 3)
        self.assertEqual(self.read(ann)['message'], 'There are no books here yet.')
        for x in (ann, bob, cat):
            x['out'].clear()
        # while they play
        self.gives((-1, 'lab1', 'PRA0101'), (60, 'lab1', 'PRA0102'))
        self.assertEqual([self.got(x) for x in (ann, bob, cat)], [['lab1'], [], []])
        self.srv.run_events(now=time.time() + 2 * 3600)
        self.assertEqual([self.got(x) for x in (ann, bob, cat)], [['lab1'], ['lab1'], []])
        self.assertIn('Lab 1', self.read(bob, book=MANUAL, chapter='lab1')['text'])
        # nobody gets it twice, whenever they come and go
        room, p = ann['room'], ann['player']
        out = []
        room.leave(p)
        again = room.join(p.name, out.append, rules=p.rules, key=p.key)
        self.assertFalse([m for m in out if m.get('t') == 'give'])
        # the world is saved and opened again
        room.save()
        d = json.loads(json.dumps(room.to_json()))
        other = Room(self.tmp / 'again', ROOT / 'mods', log=lambda *a: None)
        (self.tmp / 'again').mkdir(exist_ok=True)
        (self.tmp / 'again' / 'x.json').write_text(json.dumps(d))
        other.books.course, other.books.settings = True, room.books.settings
        other.open('x')
        self.assertIn(f'book.{MANUAL}.lab1', other.registry.items)
        other.join(p.name, out.append, rules=p.rules, key=p.key)
        self.assertFalse([m for m in out if m.get('t') == 'give'])
        # someone who joins the group later gets it too
        other.join('Dee', out.append, rules=p.rules, key='dee')
        self.assertEqual([m['item'] for m in out if m.get('t') == 'give'], [f'book.{MANUAL}.lab1'])
        self.assertIsNotNone(again)

    def test_staff_give_one_again(self):
        self.gives((-1, 'lab1'))
        ann, bob = self.student('ann'), self.student('bob')
        ta = self.conn()
        self.msg(ta, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(ta, t='join', world='lab', group='g01')
        room = ann['room']
        self.assertFalse(self.got(ta), 'staff who drop in are given nothing')

        def say(text):
            for x in (ann, bob, ta):
                x['out'].clear()
            room.handle(ta['player'], {'t': 'chat', 'text': text})
            return self.chats(ta)[-1]

        self.assertEqual(say('/give Ann lab 1'), 'Gave Ann Lab 1: Off Course.')
        self.assertEqual((self.got(ann), self.got(bob)), (['lab1'], []))
        self.assertEqual(say('/give ann torch 5'), 'Gave Ann Torch x5.')
        self.assertEqual([m for m in ann['out'] if m['t'] == 'give'], [{'t': 'give', 'item': 'torch', 'count': 5}])
        say('/give everyone lab 4')  # in this group's world alone
        self.assertEqual((self.got(ann), self.got(bob)), (['lab4'], []))
        self.assertTrue(self.read(ann, book=MANUAL, chapter='lab4')['text'].startswith('# Lab 4'))
        self.assertIn('There\'s Ann', say('/give Zed lab 1'))
        self.assertIn('nothing called blorp', say('/give Ann blorp'))
        self.assertIn('Which one?', say('/give Ann oak'))
        self.assertIn('Try:', say('/give Ann'))
        # someone who's away gets it on coming in
        self.msg(ann, t='leave')
        self.assertEqual(say('/give Ann lab 6'), 'Ann isn\'t here now, and gets Lab 6: Fishing on coming in.')
        self.assertEqual(self.got(self.student('ann')), ['lab6'])

    def test_given_in_the_template_is_given_in_every_group(self):
        ann = self.student('ann')
        ta = self.conn()
        self.msg(ta, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(ta, t='join', world='lab', group='__template__')
        ann['out'].clear()
        self.msg(ta, t='chat', text='/give everyone lab 2')
        self.assertEqual(self.got(ann), ['lab2'])
        # a group that starts after that, too, and once
        self.msg(ta, t='leave')
        self.assertEqual(self.got(self.student('bob')), ['lab2'])

    def test_staff_write_their_own(self):
        self.msg(self.prof, t='bookSave', world='lab', title='Course Syllabus')
        bid = 'course-syllabus'
        self.assertIn(
            'first line', self.msg(self.prof, t='chapterSave', world='lab', book=bid, chapter=None, text='  ')
        )
        name = self.msg(self.prof, t='bookPicture', world='lab', book=bid, name='../my dot.png', data=DOT)[0]['name']
        self.assertEqual(name, 'my-dot.png')
        for bad in ('book.json', 'x.md', 'evil.svg'):
            self.assertIn(
                "isn't a picture", self.msg(self.prof, t='bookPicture', world='lab', book=bid, name=bad, data=DOT)
            )
        for text in ('# Week 1: Hello\n\n![A dot](my-dot.png)\n![](../../world.json)\n', '# Week 2'):
            self.msg(self.prof, t='chapterSave', world='lab', book=bid, chapter=None, text=text)
        for wrong in ('../..', 'nope', None):
            self.assertIsInstance(
                self.msg(self.prof, t='chapterSave', world='lab', book=wrong, chapter='week-2', text='x'), str
            )
        books = self.srv.course_lobby(self.prof)['course']['worlds'][0]['books']
        self.assertEqual(
            [(b['title'], [c['short'] for c in b['chapters']][:2]) for b in books],
            [
                ('Survival Guide', ['Survival Guide']),
                ('Lab Manual', ['Lab 1', 'Lab 2']),
                ('Course Syllabus', ['Week 1', 'Week 2']),
            ],
        )
        ann = self.student('ann')
        self.assertEqual(self.read(ann)['books'], [], 'written, but not given to anybody')
        ann['out'].clear()
        self.gives((-1, bid))
        self.assertEqual(self.got(ann), [bid])
        got = self.read(ann)
        self.assertEqual((got['title'], list(got['pictures'])), ('Course Syllabus', ['my-dot.png']))
        self.msg(self.prof, t='chapterMove', world='lab', book=bid, chapter='week-2', by=-1)
        self.assertEqual([c['id'] for c in self.read(ann)['chapters']], ['week-2', 'week-1-hello'])
        self.msg(self.prof, t='bookRemove', world='lab', book=bid, chapter='week-2')
        self.assertEqual(len(self.read(ann)['chapters']), 1)
        self.msg(self.prof, t='bookRemove', world='lab', book=bid)
        self.assertEqual(self.read(ann)['books'], [])
        # as it was: they still have it
        self.msg(self.prof, t='bookRestore', world='lab', book=bid)
        self.assertIn('text', self.read(ann))
        self.assertEqual(len(list((self.c.world_dir('lab') / 'removed-chapters').iterdir())), 1)

    def test_deleting_the_manual(self):
        """A mod's book can go as well, and comes back."""
        self.gives((-1, 'lab1'))
        ann = self.student('ann')
        self.msg(self.prof, t='bookRemove', world='lab', book=MANUAL)
        self.assertEqual(self.read(ann, book=MANUAL, chapter='lab1')['books'], [])
        self.msg(self.prof, t='bookRestore', world='lab', book=MANUAL)
        self.assertIn('text', self.read(ann))
        self.assertIsInstance(self.msg(self.prof, t='bookRemove', world='lab', book='nope'), str)

    def test_checking_and_worlds_from_before(self):
        for bad in ({'b': 3}, []):
            with self.assertRaises(CourseError):
                clean_books(bad)
        # when each chapter had a date to open on
        w = self.c.world('lab')
        w['books'] = {
            'game:guide': {'chapters': {'guide': {'how': 'closed'}}},
            MANUAL: {
                'chapters': {
                    'lab1': {'how': 'open'},
                    'lab2': {'how': 'date', 'at': '2027-02-01T09:00'},
                    'lab3': {'how': 'sections', 'sections': {'PRA0101': '2027-02-08T09:00'}},
                    'lab4': {'how': 'closed'},
                }
            },
        }
        w['events'] = [{'at': '2027-03-01T09:00', 'action': 'lab', 'lab': 5, 'note': ''}]
        self.c.save_world('lab', w)
        for _ in range(2):
            self.c.settle_books('lab', self.srv.room.mods_on_disk())
        self.assertEqual(self.c.book_settings('lab'), {'game:guide': {'first': False}})
        self.assertEqual(
            [(e['at'][:10], e['commands'], e.get('section')) for e in self.c.events('lab')][1:],
            [
                ('2027-02-01', ['/give everyone lab2'], None),
                ('2027-02-08', ['/give everyone lab3'], 'PRA0101'),
                ('2027-03-01', ['/give everyone lab5'], None),
            ],
        )
        self.assertEqual(self.c.events('lab')[0]['commands'], ['/give everyone lab1'])

    def test_the_guide_from_the_start(self):
        self.msg(self.prof, t='worldSet', world='lab', books={'game:guide': {}})
        ann = self.student('ann')
        self.assertEqual(
            [m for m in ann['out'] if m.get('t') == 'give'],
            [{'t': 'give', 'item': 'book.game:guide', 'count': 1, 'once': True}],
        )
        self.assertFalse(self.chats(ann)[1:], 'without a word about it')
        self.assertEqual(self.read(ann)['text'][:16], '# Survival Guide')
        self.msg(ann, t='leave')
        self.assertFalse(self.got(self.student('ann')), 'the first time only')

    def test_staff_change_the_books_that_come_with_a_world(self):
        do = lambda **m: self.msg(self.prof, world='lab', book=MANUAL, **m)
        get = lambda ch='lab1': do(t='chapterGet', chapter=ch)
        listed = lambda: next(
            b for b in self.srv.course_lobby(self.prof)['course']['worlds'][0]['books'] if b['id'] == MANUAL
        )
        ann = self.student('ann')
        self.gives((-1, 'lab1'))
        name = do(t='bookPicture', name='dot.png', data=DOT)[0]['name']
        do(t='chapterSave', chapter='lab1', text=f'# Lab 1: Ours\n\n![A dot]({name})')
        self.assertEqual(listed()['chapters'][0]['title'], 'Lab 1: Ours')
        self.assertEqual(get()[0]['text'][:14], '# Lab 1: Ours\n')
        got = self.read(ann)
        self.assertEqual((got['text'][:14], list(got['pictures'])), ('# Lab 1: Ours\n', ['dot.png']))
        for ch in ('../../world', 'nope', None):
            self.assertIn('any more', do(t='chapterSave', chapter=ch, text='x'))
        self.assertIn('any more', do(t='bookRemove', chapter='nope'))
        # one of the set can go, and come back
        do(t='bookRemove', chapter='lab2')
        self.assertNotIn('lab2', [c['id'] for c in listed()['chapters']])
        self.assertEqual([c['id'] for c in listed()['gone']], ['lab2'])
        self.assertIsInstance(get('lab2'), str)
        do(t='bookRestore', chapter='lab2')
        self.assertEqual(([c['id'] for c in listed()['chapters']][:3], listed()['gone']), (['lab1', 'lab2', 'lab3'], []))

    def test_a_new_template_keeps_what_was_given(self):
        f = self.c.world_dir('lab') / 'template.json'
        d = json.loads(f.read_text())
        d['books'] = {'everyone': [[1, f'book.{MANUAL}.lab2', 1]]}
        f.write_text(json.dumps(d))
        self.c.replace_template('lab', {'format': 'blocklab-world', 'edits': {}})
        self.assertEqual(json.loads(f.read_text())['books'], d['books'])

    def test_on_your_own_everything_is_open(self):
        out = []
        r = Room(self.tmp / 'solo', ROOT / 'mods', log=lambda *a: None)
        r.open(
            'w',
            create={'seed': 7, 'mode': 'survival', 'settings': {'worldType': 'flat'}, 'mods': ['circuits', 'outpost']},
        )
        p = r.join('Ada', out.append)
        r.world.chunk(0, 0)
        out.clear()
        r.handle(p, {'t': 'set', 'list': [[1, 41, 1, 'book_stand', 0]]})
        r.handle(p, {'t': 'use', 'at': [1, 41, 1]})
        got = [m for m in out if m.get('t') == 'book'][-1]
        self.assertEqual((got['chapter'], len(got['chapters'])), ('lab1', 7))

    def test_every_world_has_the_guide(self):
        out = []
        r = Room(self.tmp / 'solo', ROOT / 'mods', log=lambda *a: None)
        r.open('w', create={'seed': 7, 'settings': {'worldType': 'flat'}, 'mods': []})
        p = r.join('Ada', out.append)
        self.assertEqual([m['item'] for m in out if m.get('t') == 'give'], ['book.game:guide'])
        # on your own you can give yourself things too
        r.handle(p, {'t': 'chat', 'text': '/give me iron ingot 3'})
        self.assertEqual([m for m in out if m.get('t') == 'give'][-1]['item'], 'iron_ingot')
        r.handle(p, {'t': 'book?'})
        got = [m for m in out if m.get('t') == 'book'][-1]
        self.assertEqual(
            (got['title'], got['text'][:16], len(got['pictures'])),
            ('Survival Guide', '# Survival Guide', len(list((ROOT / 'blocklab' / 'guide').glob('*.png')))),
        )


if __name__ == '__main__':
    unittest.main()
