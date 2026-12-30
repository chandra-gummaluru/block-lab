"""Books: each world can have some, made of chapters that open to students when staff say.

A book is a folder of Markdown files, one for each chapter (its first line is the title), with the pictures they
use beside them. A mod brings books by listing them in its mod.json ("books": [{"id", "title", "folder", "color",
"volumes", "open"}]; open: it's for everybody from the start, unless staff say otherwise); staff add their own to a
course's world, and those are kept in the world's folder (books/<id>/, with a book.json for the title, the colour
and the order of the chapters).

In the game a book is a thing. Some are one volume for each chapter ("volumes": true in mod.json: a book for every
lab), and the rest one volume for all of it. When one opens, students get it in one of two ways, which staff choose:
on the shelf (one of each stands on every one of the world's bookshelves, to take down, carry, read and put back) or
by hand (everybody has a copy of their own in their inventory, another if it's gone when they next come in, and the B
key reads it wherever it is). In a world with no bookshelf, it's by hand.

What keeps a chapter closed is that it isn't sent: students' browsers get the text and pictures of a chapter only
once it's open to them. Staff can read everything, and so can everyone in a world that isn't part of a course.
"""

import base64
import json
import re
from pathlib import Path

PICTURES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
}
COLORS = ('#6e2b2d', '#34503a', '#33435e', '#8a6a35', '#573a52', '#3d5a5c', '#4a4540')
NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 _.-]{0,80}$')
# how to stay alive in any world: it says nothing about one world in particular
GUIDE = Path(__file__).resolve().parent / 'guide'
LOST = 5 * 60 * 20  # how long a copy can be nowhere to be found before there's another on the shelf
CHECK_TICKS = 100  # how often to see whether a chapter's time has come: every 5 seconds


def natural(s):
    """Sorts lab2 before lab10."""
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', s)]


def title_of(text):
    """The first line, without its #."""
    return text.lstrip('\ufeff \n\r\t').split('\n', 1)[0].lstrip('#').strip()[:120]


def short(title, n):
    """What a chapter's tab says: "Lab 3" for "Lab 3: Monitoring the Weather", or its number."""
    m = re.match(r'^(\w+ \d+)\b', title)
    return m.group(1) if m else str(n)


class Book:
    """One book on disk."""

    def __init__(self, id, title, folder, color=None, own=False, order=(), volumes=False, always=False):
        self.volumes, self.always = bool(volumes), bool(always)
        self.id, self.title, self.dir, self.own = id, title, Path(folder), own
        self.color = color if re.fullmatch(r'#[0-9a-fA-F]{6}', str(color or '')) else COLORS[0]
        found = {f.stem: f for f in self.dir.glob('*.md') if f.is_file()}
        self.files = {
            k: found[k]
            for k in [*(k for k in order if k in found), *sorted((k for k in found if k not in order), key=natural)]
        }

    def text(self, chapter):
        f = self.files.get(chapter)
        return f.read_text(encoding='utf-8', errors='replace') if f else None

    def chapters(self):
        """[{id, title, short}], in order."""
        out = []
        for n, (k, f) in enumerate(self.files.items(), 1):
            t = heading(f) or k
            out.append({'id': k, 'title': t, 'short': t if len(self.files) == 1 else short(t, n)})
        return out

    def pictures(self, text):
        """The pictures a chapter shows, as data: URLs, so that they're only ever sent with it."""
        out = {}
        for name in set(re.findall(r'!\[[^\]]*\]\(([^)\s]+)\)', text)):
            f = self.dir / name
            if NAME_RE.match(name) and '..' not in name and f.suffix.lower() in PICTURES and f.is_file():
                out[name] = f'data:{PICTURES[f.suffix.lower()]};base64,{base64.b64encode(f.read_bytes()).decode()}'
        return out


_headings = {}


def heading(f):
    """A file's title, read again only when the file changes."""
    when = f.stat().st_mtime_ns
    got = _headings.get(f)
    if not got or got[0] != when:
        with open(f, encoding='utf-8', errors='replace') as h:
            got = _headings[f] = (when, title_of(h.read(2000)))
    return got[1]


def shelf(mods, on, own=None, story=None):
    """A world's books: the ones its mods bring (mods: {id: (folder, manifest)}, on: the ids that are turned on), its
    own, and the Survival Guide, which every world has. A book that belongs to a story is only in worlds that tell it.
    """
    out = [Book('game:guide', 'Survival Guide', GUIDE, '#6a4a2e', always=True)]
    for mid in on:
        folder, manifest = mods.get(mid, (None, {}))
        for b in manifest.get('books') or []:
            if b.get('story') not in (None, story):
                continue
            try:
                out.append(
                    Book(
                        f'{mid}:{b["id"]}',
                        str(b.get('title') or b['id']),
                        folder / str(b.get('folder', 'books')),
                        b.get('color'),
                        volumes=b.get('volumes'),
                        always=b.get('open'),
                    )
                )
            except (KeyError, TypeError):
                continue
    if own and Path(own).is_dir():
        for f in sorted(Path(own).glob('*/book.json')):
            if f.parent.name.startswith('.'):
                continue
            try:
                d = json.loads(f.read_text(encoding='utf-8'))
            except ValueError:
                d = {}
            out.append(
                Book(
                    f.parent.name,
                    str(d.get('title') or f.parent.name),
                    f.parent,
                    d.get('color'),
                    own=True,
                    order=d.get('order') or (),
                )
            )
    return out


class Books:
    """The books in one open world (a Room), and who has been given what."""

    def __init__(self, room):
        self.room = room
        self.own = None  # the folder with the world's own books, if it has any
        # fn() -> {book: {chapter: (open?, when it opens)}}, without the books that are turned off. None: everything
        # is open
        self.rules = None
        # fn() -> {book or (book, chapter): 'shelf' or 'hand'}: how students get each, where staff have said
        self.ways, self.was_ways = None, None
        # gone: when a copy was first missed; fresh: the world has just been opened
        self.data, self.gone, self.fresh = {}, {}, True

    def load(self, d, given=None):
        """What was saved with the world: 'open' and 'shut' are the chapters staff opened or closed in this copy
        alone, 'told' the ones players have heard about, 'given' who has which book, 'cases' where the bookshelves
        are, and 'printed' the volumes there have been.
        """
        self.data = d if isinstance(d, dict) else {}
        # lab books that were handed out one by one
        if not d and given:
            self.data['open'] = {'outpost:manual': [f'lab{n}' for n in given]}
        for k in ('open', 'shut', 'told', 'given', 'printed'):
            self.data.setdefault(k, {})
        self.data.setdefault('cases', [])
        self.gone, self.fresh = {}, True
        # closed since, or gone
        now = {name for name, _, o in self.volumes() if o}
        shut = lambda s: isinstance(s, dict) and str(s.get('item', '')).startswith('book.') and s['item'] not in now
        places = [*self.room.world.boxes.values(), *((d.get('inv') or []) for d in self.room.players_saved.values())]
        for slots in places:
            slots[:] = [None if shut(s) else s for s in slots]
        for d in self.room.players_saved.values():
            if isinstance(d.get('equip'), dict):
                d['equip'] = {k: None if shut(s) else s for k, s in d['equip'].items()}
        self.data['printed'] = {name: v for name, v, o in self.volumes() if o and name in self.data['printed']}
        for name, v in self.data['printed'].items():
            self.volume(name, v)

    def define(self, reg):
        """The things books are read with: the stand, and a book to hold."""
        from .kit import Grid
        from .mods import _faces, _fit

        t = Grid('w')
        t.frame('e')
        for y in range(3, 13, 2):
            t.rect(3, y, 12, y, 'l')
        t.rect(7, 2, 8, 13, 'b')
        page = t.tex({'w': '#efe6cf', 'e': '#8a6a3c', 'l': '#9c8c70', 'b': '#6b4a26'})
        tex, parts = _fit(
            {'top': page, 'side': '#8a6235', 'page': page, 'wood': '#8a6235', 'dark': '#5f4123'},
            [
                {'box': [3, 0, 3, 13, 2, 13], 'tex': 'dark'},
                {'box': [6, 2, 6, 10, 11, 10], 'tex': 'wood'},
                {'box': [2, 11, 3, 14, 13, 13], 'tex': {'top': 'page', 'side': 'wood', 'bottom': 'wood'}, 'fit': True},
            ],
        )
        faces = _faces(tex, 'book_stand', True, extra=True)

        def use(w, x, y, z):
            p = self.room.players.get(getattr(w.actor, 'id', None))
            if p:
                self.send(p)

        reg.define_block(
            'book_stand',
            display='Book Stand',
            tex={f: f'book_stand#{f}' for f in faces},
            tex_data=faces,
            hardness=1,
            tool='axe',
            # (from before there were bookshelves)
            transparent=True,
            solid=False,
            facing=True,
            form='parts',
            parts=parts,
            height=16,
            group=None,
        ).on_use = use
        reg.define_item('book', display='Book', stack=1, iconSpec={'pattern': 'book', 'color': '#8c3a28'})

    # ----- volumes, and the shelves they stand on -----
    def volumes(self):
        """Every volume there could be, in the order they stand in: [(item, {title, color, read: [book, chapter or
        None]}, open?)]. Books for everybody come first.
        """
        out = []
        for b, now in sorted(self.state(), key=lambda s: not s[0].always):
            if b.volumes:
                about = {c['id']: c['title'] for c in b.chapters()}
                out += [
                    (
                        f'book.{b.id}.{c}',
                        {'title': about[c], 'color': COLORS[i % len(COLORS)], 'read': [b.id, c]},
                        now[c][0],
                    )
                    for i, c in enumerate(now)
                ]
            elif now:
                out.append(
                    (
                        f'book.{b.id}',
                        {'title': b.title, 'color': b.color, 'read': [b.id, None]},
                        any(o for o, _ in now.values()),
                    )
                )
        return out

    def by_hand(self, book, chapter=None):
        """Whether students get it in their inventory, and not from a bookshelf."""
        ways = self.ways() if self.ways else {}
        way = ways.get((book, chapter)) or ways.get(book)
        return way == 'hand' or not self.data['cases']

    def volume(self, name, v):
        """The thing itself: an item of its own, so it stays the same book wherever it's put."""
        if name not in self.room.registry.items:
            self.room.new_item(
                name,
                display=v['title'],
                stack=1,
                iconSpec={'pattern': 'book', 'color': v['color']},
                read=v['read'],
                color=v['color'],
            )

    def moved(self, at, there):
        """A bookshelf was put up, or taken down."""
        at, cases = list(at), self.data['cases']
        if there and at not in cases:
            cases.append(at)
            self.fresh = True
            self.room.world.boxes.setdefault(','.join(map(str, at)), [None] * 9)
        elif not there and at in cases:
            cases.remove(at)

    def stock(self):
        """Put on the shelves what has opened, take off what has closed, and make up for copies that are lost. Each
        bookshelf has one of every book, so that there's a shelf for each person: put up another, and there's
        another set.
        """
        if not self.data['cases'] or self.room.world is None:
            return
        w = self.room.world
        cases = [tuple(c) for c in sorted(self.data['cases'], key=lambda c: (-c[1], c[0], c[2]))]
        boxes = {c: [*(w.boxes.get(','.join(map(str, c))) or []), *[None] * 9][:9] for c in cases}
        # (more than 9 books take two shelves)
        was = {c: list(v) for c, v in boxes.items()}
        every = [e for e in self.volumes() if not self.by_hand(*e[1]['read'])]
        is_open = {name for name, _, o in self.volumes() if o}
        have = {}
        each = max(1, -(-len(every) // 9))
        sets = max(1, len(cases) // each)
        for slots in boxes.values():
            for i, s in enumerate(slots):
                # when the world is opened they're all put back in their places
                if s and str(s['item']).startswith('book.') and (self.fresh or s['item'] not in is_open):
                    slots[i] = None
        mine = {','.join(map(str, c)) for c in boxes}
        things = [s for slots in boxes.values() for s in slots] + [
            s for k, slots in w.boxes.items() if k not in mine for s in slots
        ]
        for d in self.room.players_saved.values():
            things += [*(d.get('inv') or []), *(d.get('equip') or {}).values(), d.get('cursor')]
        for s in things:
            if isinstance(s, dict) and str(s.get('item', '')).startswith('book.'):
                have[s['item']] = have.get(s['item'], 0) + (s.get('count') or 1)
        for n, (name, v, o) in enumerate(every):
            short_ = sets - have.get(name, 0)
            if not o or short_ <= 0:
                self.gone.pop(name, None)
                continue
            new = name not in self.data['printed']
            if new or self.data['printed'][name] != v:
                self.data['printed'][name] = v
                self.room.dirty = True
            self.volume(name, v)
            # somebody has it in their hands, or it's lying about
            if not new and not self.fresh and w.tick_count - self.gone.setdefault(name, w.tick_count) < LOST:
                continue
            spots = [(cases[k * each + n // 9], n % 9) for k in range(sets) if k * each + n // 9 < len(cases)]
            spots += [(c, i) for c in cases for i in range(len(every) % 9, 9) if (c, i) not in spots]
            for at, i in spots:
                if short_ > 0 and boxes[at][i] is None:
                    boxes[at][i] = {'item': name, 'count': 1}
                    short_ -= 1
            self.gone.pop(name, None)
        self.fresh = False
        for at in cases:
            if boxes[at] != was[at]:
                self.room.set_box(at, slots=boxes[at])

    def shelf(self):
        return shelf(self.room.available_mods, self.room.mod_ids, self.own, self.room.story)

    def state(self):
        """[(book, {chapter: (open?, when)})] for students, as things are now."""
        rules, out = self.rules() if self.rules else None, []
        for b in self.shelf():
            if rules is not None and b.id not in rules:
                continue
            now = {}
            for c in b.files:
                is_open, when = (True, '') if rules is None else rules[b.id].get(c, (False, ''))
                if c in self.data['shut'].get(b.id, ()):
                    is_open, when = False, ''
                elif c in self.data['open'].get(b.id, ()):
                    is_open = True
                now[c] = (is_open, when)
            out.append((b, now))
        return out

    @staticmethod
    def reads_all(p):
        return p is None or p.rules is None

    def send(self, p, book=None, chapter=None, key=False):
        """Show a player a book: the one asked for, or the first with something to read, at the chapter asked for or
        the newest open one. key: they pressed B with no book on them, which is enough only for staff, or where
        there are no bookshelves.
        """
        everything = self.reads_all(p)
        apart = bool(self.data['cases']) and not (everything and self.rules is not None)
        state = [
            (b, now)
            for b, now in self.state()
            if b.files and (everything or any(o for o, _ in now.values()) or any(w for _, w in now.values()))
        ]
        if apart and key:
            # the ones that are theirs, wherever they've put them
            mine = [(b, [c for c, (o, _) in now.items() if o and self.by_hand(b.id, c)]) for b, now in state]
            mine = [(b, cs) for b, cs in mine if cs]
            if not mine:
                text = 'You don\'t have a book with you. Take one from the bookshelf.'
                p.send({'t': 'book', 'books': [], 'message': text})
                return
            b, cs = next(((b, cs) for b, cs in mine if b.id == book), mine[0])
            book, chapter = b.id, chapter if chapter in cs else cs[-1] if b.volumes else cs[0]
        state.sort(key=lambda s: s[0].always)  # (the guide isn't what they're after when there's another)
        if not state:
            p.send(
                {
                    't': 'book',
                    'books': [],
                    'message': 'There are no books in this world yet.' if everything else 'No books are open yet.',
                }
            )
            return
        b, now = next(((b, n) for b, n in state if b.id == book), None) or next(
            ((b, n) for b, n in state if any(o for o, _ in n.values())), state[0]
        )
        can = lambda c: everything or now[c][0]
        opened = [c for c in now if now[c][0]]
        c = chapter if chapter in now else opened[-1] if opened and self.rules else next(iter(now))
        about = {x['id']: x for x in b.chapters()}
        msg = {
            't': 'book',
            'books': [{'id': x.id, 'title': x.title, 'color': x.color} for x, _ in state],
            'book': b.id,
            'title': b.title,
            'color': b.color,
            'chapters': [
                {
                    'id': k,
                    'short': about[k]['short'],
                    'title': about[k]['title'] if can(k) else '',
                    'open': now[k][0],
                    'when': now[k][1],
                }
                for k in now
            ],
            'chapter': c,
            'staff': everything and self.rules is not None,
            'apart': apart,
            'volumes': b.volumes,
        }
        if can(c):
            text = b.text(c)
            msg['text'] = text
            msg['pictures'] = b.pictures(text)
        p.send(msg)

    # ----- opening on time -----
    def check(self, quiet=False):
        """Tell the students who are here about chapters that have opened, and hand them books they don't have yet.
        Returns whether what they can read has changed (their browsers have been told)."""
        ways = self.ways() if self.ways else None
        if ways != self.was_ways:
            self.was_ways, self.fresh = ways, True  # some go to the shelves, or come off them
        self.stock()
        students = [p for p in self.room.players.values() if p.rules is not None]
        if self.rules is None or not students:
            return False
        news = []
        for b, now in self.state():
            told = self.data['told'].setdefault(b.id, [])
            fresh = [c for c, (o, _) in now.items() if o and c not in told]
            if fresh:
                told += fresh
                self.room.dirty = True
            for hand in (False, True):
                out = [c for c in fresh if self.by_hand(b.id, c if b.volumes else None) == hand]
                if out and not b.always:
                    news.append(self.news(b, out, hand))
        for name, v, o in self.volumes():
            if o and self.by_hand(*v['read']):
                self.volume(name, v)
                for p in students:
                    self.give(p, name, v)
        if news and not quiet:
            for p in students:
                for n in news:
                    p.send({'t': 'chat', 'from': '', 'text': n})
        now = {b.id: [c for c, (o, _) in n.items() if o] for b, n in self.state()}
        changed = now != getattr(self, 'was', now)
        self.was = now
        if changed:
            self.room.broadcast({'t': 'bookChanged'})
        return changed

    @staticmethod
    def news(b, out, hand):
        """What's said when these chapters of a book open."""
        about = {x['id']: x for x in b.chapters()}
        names = [about[c]['short'] if not about[c]['short'].isdigit() else about[c]['title'] for c in out]
        names = ' and '.join([', '.join(names[:-1]), names[-1]] if len(names) > 1 else names)
        are, them = ('are', 'them') if len(out) > 1 else ('is', 'it')
        read = f'Press B to read {them}.'
        if b.volumes:
            where = f'in your inventory. {read}' if hand else 'on the bookshelf.'
            return f'The {"books" if len(out) > 1 else "book"} for {names} {are} {where}'
        where = read if hand else "It's on the bookshelf."
        return f'{names} {are} open in the {b.title}. {where}'

    def give(self, p, name, v):
        """Put a book in a student's inventory, once for every time they come in. (The B key reads it wherever it is.)"""
        got = self.data['given'].setdefault(p.key, [])
        if name in got:
            return
        got.append(name)
        self.data['printed'].setdefault(name, v)
        self.room.dirty = True
        p.send({'t': 'bookGive', 'item': name, 'title': v['title']})

    def joined(self, p):
        """Somebody came in: the books of theirs that they've lost, they get again."""
        d = self.room.players_saved.get(p.key) or {}
        things = [*(d.get('inv') or []), *(d.get('equip') or {}).values()]
        things += [s for slots in self.room.world.boxes.values() for s in slots]
        have = {s.get('item') for s in things if isinstance(s, dict)}
        if p.key in self.data['given']:
            self.data['given'][p.key] = [n for n in self.data['given'][p.key] if n in have]

    # ----- /book, for one group or (typed in the template) all of them -----
    def command(self, args, reply):
        usage = 'Try: /book open 3, /book close 3, or /book auto 3 (to follow the dates again)'
        if len(args) < 2 or args[0] not in ('open', 'close', 'auto'):
            reply(usage)
            return
        want, which = args[1].lower(), ' '.join(args[2:]).lower()
        for b in self.shelf():
            if which and which not in b.title.lower() and which != b.id:
                continue
            c = next(
                (
                    x
                    for n, x in enumerate(b.chapters(), 1)
                    if want in (x['id'].lower(), str(n), x['short'].lower().replace(' ', ''))
                ),
                None,
            )
            if not c:
                continue
            for k in ('open', 'shut'):
                here = self.data[k].setdefault(b.id, [])
                if c['id'] in here:
                    here.remove(c['id'])
            if args[0] == 'close':
                self.data['shut'][b.id].append(c['id'])
                told = self.data['told'].get(b.id, [])
                if c['id'] in told:
                    told.remove(c['id'])
            elif args[0] == 'open':
                self.data['open'][b.id].append(c['id'])
            self.room.dirty = True
            self.check()
            reply(
                f'{c["title"]} {"is open here" if args[0] == "open" else "is closed here" if args[0] == "close" else "follows its date again"}.'
            )
            return
        reply(f'There is no chapter {args[1]}' + (f' in "{which}"' if which else '') + '.')
