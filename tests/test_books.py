"""Books: students get a chapter's text and pictures only once it's open to them, by date and by section; staff read
and write them all.
"""

import base64
import json
import re
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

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
        # (the guide, open to everybody, has tests of its own)
        self.msg(self.prof, t='worldSet', world='lab', hidden=False, books={'game:guide': {'off': True}})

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

    def opens(self, book=MANUAL, **chapters):
        return self.msg(self.prof, t='worldSet', world='lab', books={book: {'chapters': chapters}})

    def chats(self, conn):
        return [m['text'] for m in conn['out'] if m.get('t') == 'chat']

    def test_a_closed_chapter_is_never_sent(self):
        self.opens(
            lab1={'how': 'open'}, lab2={'how': 'date', 'at': self.at(-1)}, lab3={'how': 'date', 'at': self.at(90)}
        )
        ann = self.student('ann')
        self.assertIn('The books for Lab 1 and Lab 2 are in your inventory. Press B to read them.', self.chats(ann))
        self.assertEqual(
            [m['title'] for m in ann['out'] if m.get('t') == 'bookGive'],
            ['Lab 1: Off Course', 'Lab 2: Collecting Water'],
        )
        got = self.read(ann)
        self.assertEqual(
            (got['chapter'], got['text'][:7], [c['open'] for c in got['chapters']]),
            ('lab2', '# Lab 2', [True, True] + [False] * 5),
        )
        self.assertTrue(
            got['pictures'] and all(v.startswith('data:image/png;base64,') for v in got['pictures'].values())
        )
        for lab in ('lab3', 'lab7'):
            got = self.read(ann, book=MANUAL, chapter=lab)
            self.assertEqual(got['chapter'], lab)
            self.assertNotIn('text', got)
            self.assertNotIn('pictures', got)
            self.assertNotIn('Monitoring', json.dumps(got))
            self.assertNotIn('Robot', json.dumps(got))
        when = {c['id']: c['when'] for c in got['chapters']}
        self.assertRegex(when['lab3'], r'^\w+day, \w+ \d+ at \d+:\d\d [AP]M$')
        self.assertEqual(when['lab7'], '')
        # nor can it be had any other way
        self.msg(ann, t='leave')
        ann['room'] = ann['player'] = None
        for t in ('chapterGet', 'chapterSave', 'bookSave', 'bookRemove', 'worldSet'):
            self.assertIn(
                'Only course staff',
                self.msg(
                    ann,
                    t=t,
                    world='lab',
                    book=MANUAL,
                    chapter='lab7',
                    books={MANUAL: {'chapters': {'lab7': {'how': 'open'}}}},
                ),
            )
        self.assertEqual(
            list((ROOT / 'blocklab' / 'builtin' / 'outpost').glob('assets/*')),
            [],
            'anyone can fetch what is in assets/',
        )

    def test_by_section_and_opening_while_they_play(self):
        self.opens(lab1={'how': 'sections', 'sections': {'PRA0101': self.at(-1), 'PRA0102': self.at(60)}})
        ann, bob, cat = map(self.student, ('ann', 'bob', 'cat'))
        self.assertEqual([self.read(x).get('text', '')[:7] for x in (ann, bob, cat)], ['# Lab 1', '', ''])
        self.assertEqual(self.read(cat)['books'], [])  # no section, so no date
        self.assertFalse([m for m in bob['out'] if m.get('t') == 'bookGive'])
        bob['out'].clear()
        self.opens(lab1={'how': 'open'})
        self.assertEqual({m['t'] for m in bob['out']} & {'bookGive', 'bookChanged'}, {'bookGive', 'bookChanged'})
        self.assertIn('The book for Lab 1 is in your inventory. Press B to read it.', self.chats(bob))
        self.assertEqual(self.read(bob)['text'][:7], '# Lab 1')
        # said once, given once
        ann['out'].clear()
        ann['room'].books.check()
        self.assertEqual(ann['out'], [])
        self.msg(
            self.prof, t='worldSet', world='lab', books={MANUAL: {'off': True, 'chapters': {'lab1': {'how': 'open'}}}}
        )
        self.assertEqual(self.read(ann)['books'], [])

    def test_one_group_early(self):
        ann, bob = self.student('ann'), self.student('bob')
        ta = self.conn()
        self.msg(ta, t='staffSignIn', email='prof@utoronto.ca', password='correct horse')
        self.msg(ta, t='join', world='lab', group='g01')
        room = ann['room']
        room.handle(ta['player'], {'t': 'chat', 'text': '/book open 4'})
        self.assertIn('Lab 4: Heating is open here.', self.chats(ta))
        self.assertEqual(self.read(ann)['chapter'], 'lab4')
        self.assertEqual(self.read(bob)['books'], [])
        got = self.read(ta, book=MANUAL, chapter='lab6')
        self.assertEqual((got['text'][:7], got['staff']), ('# Lab 6', True))
        self.opens(lab1={'how': 'open'}, lab4={'how': 'open'})
        room.handle(ta['player'], {'t': 'chat', 'text': '/book close lab4'})
        self.assertNotIn('text', self.read(ann, book=MANUAL, chapter='lab4'))
        self.assertIn('text', self.read(bob, book=MANUAL, chapter='lab4'))
        room.handle(ta['player'], {'t': 'chat', 'text': '/book auto 4'})
        self.assertIn('text', self.read(ann, book=MANUAL, chapter='lab4'))
        room.handle(ann['player'], {'t': 'chat', 'text': '/book open 7'})
        self.assertNotIn('text', self.read(ann, book=MANUAL, chapter='lab7'))
        self.assertEqual(
            json.loads(json.dumps(room.to_json()))['books']['given'],
            {ann['player'].key: [f'book.{MANUAL}.lab4', f'book.{MANUAL}.lab1']},
        )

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
        self.opens(bid, **{'week-1-hello': {'how': 'open'}})
        ann = self.student('ann')
        got = self.read(ann)
        self.assertEqual((got['title'], list(got['pictures'])), ('Course Syllabus', ['my-dot.png']))
        self.msg(self.prof, t='chapterMove', world='lab', book=bid, chapter='week-2', by=-1)
        self.assertEqual([c['id'] for c in self.read(ann)['chapters']], ['week-2', 'week-1-hello'])
        self.msg(self.prof, t='bookRemove', world='lab', book=bid, chapter='week-2')
        self.assertEqual(len(self.read(ann)['chapters']), 1)
        self.msg(self.prof, t='bookRemove', world='lab', book=bid)
        self.assertEqual(self.read(ann)['books'], [])
        # as it was: still open
        self.msg(self.prof, t='bookRestore', world='lab', book=bid)
        self.assertIn('text', self.read(ann))
        self.assertEqual(len(list((self.c.world_dir('lab') / 'removed-chapters').iterdir())), 1)

    def test_deleting_the_manual(self):
        """A mod's book can go as well, and comes back with its dates."""
        self.opens(lab1={'how': 'open'})
        ann = self.student('ann')
        self.msg(self.prof, t='bookRemove', world='lab', book=MANUAL)
        self.assertEqual(self.read(ann, book=MANUAL, chapter='lab1')['books'], [])
        self.msg(self.prof, t='bookRestore', world='lab', book=MANUAL)
        self.assertIn('text', self.read(ann))
        self.assertIsInstance(self.msg(self.prof, t='bookRemove', world='lab', book='nope'), str)

    def test_checking_and_worlds_from_before(self):
        for bad in (
            {'b': {'chapters': {'a': {'how': 'date', 'at': ''}}}},
            {'b': {'chapters': {'a': {'how': 'soon'}}}},
            {'b': 3},
            [],
        ):
            with self.assertRaises(CourseError):
                clean_books(bad)
        # it was on Lab 2
        w = self.c.world('lab')
        w.pop('books', None)
        w.setdefault('rules', {})['lab'] = 2
        self.c.save_world('lab', w)
        self.assertEqual(
            [k for k, (o, _) in self.c.book_rules('lab', '', self.srv.room.mods_on_disk())[MANUAL].items() if o],
            ['lab1', 'lab2'],
        )

    def shelves(self, room, *at):
        for x, y, z in at:
            room.world.chunk(x >> 4, z >> 4)
            room.world.set_block(x, y, z, room.registry.B['bookshelf'], 0)
        room.books.check()

    def on(self, room, *at):
        return [s and s['item'] for a in at for s in room.world.boxes[','.join(map(str, a))]]

    def test_the_bookshelf(self):
        A, B = (1, 41, 1), (1, 42, 1)
        G, L = 'book.game:guide', 'book.outpost:manual.lab%d'
        self.msg(self.prof, t='worldSet', world='lab', books={'game:guide': {}})
        self.opens(lab1={'how': 'open'})
        ann = self.student('ann')
        room = ann['room']
        ann['out'].clear()
        self.shelves(room, A, B)
        full = lambda *n: [G, *[L % i if i in n else None for i in range(1, 9)]]
        self.assertEqual((self.on(room, A), self.on(room, B)), (full(1), full(1)), 'each shelf has a set of its own')
        self.assertEqual(room.registry.items[L % 1]['display'], 'Lab 1: Off Course')
        self.assertNotIn(L % 2, room.registry.items)
        self.assertNotIn('Lab 2', json.dumps([m for m in ann['out'] if m.get('t') == 'items']))
        # one that opens later goes in the place that was waiting for it
        self.opens(lab1={'how': 'open'}, lab3={'how': 'open'})
        self.assertIn('The book for Lab 3 is on the bookshelf.', self.chats(ann))
        self.assertEqual((self.on(room, A), self.on(room, B)), (full(1, 3), full(1, 3)))
        self.assertFalse([m for m in ann['out'] if m.get('t') == 'bookGive'])
        # one that's been taken isn't replaced while somebody has it, even after they've left
        put = room.world.boxes['1,42,1']
        room.set_box(B, slots=[None, *put[1:]])
        room.players_saved[ann['player'].key] = {'inv': [{'item': G, 'count': 1}, None]}
        for _ in range(2):
            room.world.tick_count += 10**6
            room.books.check()
        self.assertEqual(self.on(room, B), [None, *full(1, 3)[1:]])
        # one that's nowhere to be found is, after a while
        room.players_saved[ann['player'].key]['inv'][0] = None
        room.books.check()
        self.assertIsNone(self.on(room, B)[0])
        room.world.tick_count += 6001
        room.books.check()
        self.assertEqual(self.on(room, B), full(1, 3))
        # another shelf: another set
        C = (1, 43, 1)
        self.shelves(room, C)
        self.assertEqual(self.on(room, C), full(1, 3))
        # B with no book on them, and what a volume shows
        self.assertEqual(
            self.read(ann, key=True)['message'], 'You don\'t have a book with you. Take one from the bookshelf.'
        )
        got = self.read(ann, book=MANUAL, chapter='lab1')
        self.assertTrue(got['apart'] and got['volumes'])
        # closing one takes it off the shelf, and out of people's hands when the world is next opened
        room.players_saved[ann['player'].key]['inv'][1] = {'item': L % 1, 'count': 1}
        room.books.command(['close', 'lab1'], lambda t: None)
        self.assertEqual(self.on(room, A), full(3))
        room.save()
        d = json.loads(json.dumps(room.to_json()))
        d['boxes']['1,41,1'] = [d['boxes']['1,41,1'][3], None, d['boxes']['1,41,1'][0], *[None] * 6]
        again = Room(self.tmp / 'again', ROOT / 'mods', log=lambda *a: None)
        (self.tmp / 'again').mkdir(exist_ok=True)
        (self.tmp / 'again' / 'x.json').write_text(json.dumps(d))
        again.books.rules = room.books.rules
        again.open('x')
        self.assertIn(L % 3, again.registry.items)
        self.assertNotIn(L % 1, again.registry.items)
        self.assertEqual(again.players_saved[ann['player'].key]['inv'], [None, None])
        # and whoever comes in first sees them at once, back in their places, though that part of the world wasn't
        # needed yet
        out = []
        again.join('Bob', out.append)
        seen = {tuple(m['at']): [s and s[0] for s in m['has']] for m in out if m.get('t') == 'shown' and 'at' in m}
        self.assertEqual([v or None for v in seen[A]], full(3))

    def test_by_hand_or_from_the_shelf(self):
        L = 'book.outpost:manual.lab%d'
        self.opens(lab1={'how': 'open'}, lab2={'how': 'open', 'give': 'hand'})
        ann = self.student('ann')
        room = ann['room']
        A = (1, 41, 1)
        self.shelves(room, A)
        self.assertEqual([s for s in self.on(room, A) if s], [L % 1])
        # theirs is read wherever it is
        got = self.read(ann, key=True)
        self.assertEqual((got['book'], got['chapter']), (MANUAL, 'lab2'))
        # one they've lost they have again when they come back; one they've put in a chest they haven't
        gave = lambda: [m['item'] for m in ann['out'] if m.get('t') == 'bookGive']
        self.assertNotIn(L % 1, gave()[2:])
        p = ann['player']
        room.players_saved[p.key] = {'inv': [None]}
        ann['out'].clear()
        room.books.joined(p)
        room.books.check()
        self.assertIn(L % 2, gave())
        room.world.boxes['5,41,5'] = [{'item': L % 2, 'count': 1}]
        ann['out'].clear()
        room.books.joined(p)
        room.books.check()
        self.assertNotIn(L % 2, gave())
        # staff change their minds
        self.opens(lab1={'how': 'open'}, lab2={'how': 'open', 'give': 'shelf'})
        room.world.boxes.pop('5,41,5')
        room.world.tick_count += 10**6
        room.books.check()
        room.world.tick_count += 10**6
        room.books.check()
        self.assertEqual([s for s in self.on(room, A) if s], [L % 1, L % 2])

    def test_the_guide_is_open_from_the_start(self):
        self.msg(self.prof, t='worldSet', world='lab', books={'game:guide': {}})
        ann = self.student('ann')
        self.assertEqual(self.read(ann)['text'][:16], '# Survival Guide')
        self.assertFalse(self.chats(ann))
        self.assertEqual([m['title'] for m in ann['out'] if m.get('t') == 'bookGive'], [])
        # unless staff say otherwise
        self.opens('game:guide', guide={'how': 'closed'})
        self.assertEqual(self.read(ann)['books'], [])

    def test_staff_read_without_a_book(self):
        self.opens(lab1={'how': 'open'})
        self.student('ann')
        room = [r for (w, g), r in self.srv.rooms.items() if g][0]
        self.shelves(room, (1, 41, 1))
        self.msg(self.prof, t='join', world='lab', group='g01')
        self.prof['room'] = room
        got = self.read(self.prof, key=True)
        self.assertFalse(got['apart'])
        self.assertEqual(len(got['chapters']), 7)

    def test_a_new_template_keeps_its_own_shelves(self):
        self.opens(lab1={'how': 'open'})
        f = self.c.world_dir('lab') / 'template.json'
        d = json.loads(f.read_text())
        d['books'] = {'open': {MANUAL: ['lab2']}, 'cases': [[9, 9, 9]]}
        f.write_text(json.dumps(d))
        self.c.replace_template('lab', 'wired-to-survive-hut')
        got = json.loads(f.read_text())['books']
        self.assertEqual(got['open'], {MANUAL: ['lab2']})
        self.assertEqual(sorted(got['cases']), [[-5, 60, -23], [-5, 60, -22], [-5, 60, -21]])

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
        self.assertEqual((got['chapter'], all(c['open'] for c in got['chapters'])), ('lab1', True))

    def test_every_world_has_the_guide(self):
        out = []
        r = Room(self.tmp / 'solo', ROOT / 'mods', log=lambda *a: None)
        r.open('w', create={'seed': 7, 'settings': {'worldType': 'flat'}, 'mods': []})
        p = r.join('Ada', out.append)
        r.handle(p, {'t': 'book?', 'key': True})
        got = [m for m in out if m.get('t') == 'book'][-1]
        self.assertEqual(
            (got['title'], got['text'][:16], len(got['pictures'])),
            ('Survival Guide', '# Survival Guide', len(list((ROOT / 'blocklab' / 'guide').glob('*.png')))),
        )


if __name__ == '__main__':
    unittest.main()
