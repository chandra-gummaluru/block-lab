"""Books: each world can have some, made of chapters. Students read the ones they've been given.

A book is a folder of Markdown files, one for each chapter (its first line is the title), with the pictures they
use beside them. A mod brings books by listing them in its mod.json ("books": [{"id", "title", "folder", "color",
"volumes", "open"}]; open: everybody gets it when they first come in, unless staff say otherwise); staff add their own
to a course's world, and those are kept in the world's folder (books/<id>/, with a book.json for the title, the colour
and the order of the chapters).

In the game a book is a thing, to carry, read, and put away on a bookshelf. Some are one volume for each chapter
("volumes": true in mod.json: a book for every lab), and the rest one volume for all of it. /give hands them out: staff
type it, or the Schedule runs it on its date. What's given to everyone is also for those who come in later.

Staff can change the books that come with a world too. The world keeps its own version of each chapter they change (and
the pictures they add) in book-edits/<book>/, with an edits.json that says which volumes were deleted ("gone").

What nobody in a world has been given isn't sent: a student's browser gets the text and pictures of a book only once
there is one in their group's world. Staff can read everything, and so can everyone in a world that isn't part of a
course.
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
EVERYONE = ('everyone', 'all')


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

    def __init__(self, id, title, folder, color=None, own=False, order=(), volumes=False, always=False, edits=None):
        self.volumes, self.always = bool(volumes), bool(always)
        self.id, self.title, self.dir, self.own = id, title, Path(folder), own
        self.color = color if re.fullmatch(r'#[0-9a-fA-F]{6}', str(color or '')) else COLORS[0]
        found = {f.stem: f for f in self.dir.glob('*.md') if f.is_file()}
        # this world's version of it, where staff changed something
        self.edits = Path(edits) if edits and Path(edits).is_dir() else None
        gone = ()
        if self.edits:
            mine = {k: self.edits / f'{k}.md' for k in found if (self.edits / f'{k}.md').is_file()}
            found.update(mine)
            try:
                gone = json.loads((self.edits / 'edits.json').read_text(encoding='utf-8')).get('gone') or ()
            except (OSError, ValueError, AttributeError):
                pass
        files = {
            k: found[k]
            for k in [*(k for k in order if k in found), *sorted((k for k in found if k not in order), key=natural)]
        }
        self.gone = {k: f for k, f in files.items() if k in gone}
        self.files = {k: f for k, f in files.items() if k not in gone}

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
            if not NAME_RE.match(name) or '..' in name:
                continue
            f = self.dir / name
            if self.edits and (self.edits / name).is_file():
                f = self.edits / name
            if f.suffix.lower() in PICTURES and f.is_file():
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


def edits_of(folder, bid):
    """Where a world keeps its version of a book that came with it."""
    return Path(folder) / bid.replace(':', '--') if folder else None


def shelf(mods, on, own=None, story=None, edits=None):
    """A world's books: the ones its mods bring (mods: {id: (folder, manifest)}, on: the ids that are turned on), its
    own, and the Survival Guide, which every world has. A book that belongs to a story is only in worlds that tell it.
    edits: the folder with what staff changed in the ones that aren't its own.
    """
    out = [Book('game:guide', 'Survival Guide', GUIDE, '#6a4a2e', always=True, edits=edits_of(edits, 'game:guide'))]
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
                        edits=edits_of(edits, f'{mid}:{b["id"]}'),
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


def guide_alone():
    """The Survival Guide for the end of the tutorial, which no world has a copy of: the item, and all there is to read."""
    b = shelf({}, ())[0]
    (c, text) = next((c, b.text(c)) for c in b.files)
    return {
        't': 'guide',
        'item': {
            'name': f'book.{b.id}',
            'display': b.title,
            'stack': 1,
            'iconSpec': {'pattern': 'book', 'color': b.color},
            'read': [b.id, None],
            'color': b.color,
        },
        'book': {
            'books': [{'id': b.id, 'title': b.title, 'color': b.color}],
            'book': b.id,
            'title': b.title,
            'color': b.color,
            'chapters': b.chapters(),
            'chapter': c,
            'n': 0,
            'apart': False,
            'volumes': False,
            'text': text,
            'pictures': b.pictures(text),
        },
    }


def plain(text):
    """A name as people type it: no capitals, spaces or signs."""
    return re.sub(r'[^a-z0-9]', '', str(text).lower())


class Books:
    """The books in one open world (a Room), and what has been given to whom."""

    def __init__(self, room):
        self.room = room
        self.own = None  # the folder with the world's own books, if it has any
        self.edits = None  # and the one with what staff changed in the others
        self.course = False  # part of a course: students read what they've been given
        # fn() -> {book: {'off': it isn't in this world, 'first': whether everybody gets it when they first come in}}
        self.settings = None
        self.data = {}

    def load(self, d):
        """What was saved with the world: 'printed' are the volumes there are in it, 'everyone' what was given to
        everybody ([number, item, how many]), 'got' what each has had of that, 'owed' what's waiting for someone who
        was away, and 'names' who they are.
        """
        d = d if isinstance(d, dict) else {}
        self.data = {k: d.get(k) or {} for k in ('printed', 'got', 'owed', 'names')}
        self.data['everyone'] = d.get('everyone') or []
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

    # ----- volumes -----
    def shelf(self):
        """The books of this world."""
        set_ = self.settings() if self.settings else {}
        all_ = shelf(self.room.available_mods, self.room.mod_ids, self.own, self.room.story, self.edits)
        return [b for b in all_ if b.files and not (set_.get(b.id) or {}).get('off')]

    def volumes(self):
        """Every volume there could be: [(item, {title, color, read: [book, chapter or None]}, what it's also called)]."""
        out = []
        for b in self.shelf():
            if b.volumes:
                for i, c in enumerate(b.chapters()):
                    v = {'title': c['title'], 'color': COLORS[i % len(COLORS)], 'read': [b.id, c['id']]}
                    out.append((f'book.{b.id}.{c["id"]}', v, (c['id'], c['short'])))
            else:
                v = {'title': b.title, 'color': b.color, 'read': [b.id, None]}
                out.append((f'book.{b.id}', v, (b.id, b.id.split(':')[-1])))
        return out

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

    # ----- giving things -----
    def staff(self, p):
        return self.course and p.rules is None

    def joined(self, p):
        """Somebody came in: they get what everybody has been given, and what was waiting for them."""
        if self.staff(p):
            return
        self.data['names'][p.key] = p.name
        got = self.data['got'].setdefault(p.key, [])
        set_ = self.settings() if self.settings else {}
        about = {b.id: b.always for b in self.shelf()}
        for name, v, _ in self.volumes():
            bid = v['read'][0]
            if (set_.get(bid) or {}).get('first', about[bid]) and name not in got:
                got.append(name)
                self.hand(p, name, 1, quiet=True)
        for n, item, count in self.data['everyone']:
            if n not in got:
                got.append(n)
                self.hand(p, item, count)
        for item, count in self.data['owed'].pop(p.key, []):
            self.hand(p, item, count)

    def hand(self, p, item, count, quiet=False):
        """Put something in a player's inventory (their browser does)."""
        v = next((v for n, v, _ in self.volumes() if n == item), None) or self.data['printed'].get(item)
        if v:
            self.data['printed'][item] = v
            self.volume(item, v)
        it = self.room.registry.items.get(item)
        if not it:
            return
        self.room.dirty = True
        p.send({'t': 'give', 'item': item, 'count': count, **({'once': True} if quiet else {})})
        if not quiet:
            name = it.get('display', item).split(' (')[0]
            text = f'You have a new book, {name}. Hold it in your hand and click to read it.' if v else f'You were given {name} x{count}.'
            p.send({'t': 'chat', 'from': '', 'text': text})

    def find(self, what):
        """The things somebody could mean by that: [(item, its name)], one if it's clear."""
        w = plain(what)
        if not w:
            return []
        things = [(n, v['title'], [plain(x) for x in (v['title'], *also)]) for n, v, also in self.volumes()]
        for n, it in self.room.registry.items.items():
            if not n.startswith('book.') and it.get('listed', True):
                name = it.get('display', n).split(' (')[0]
                things.append((n, name, [plain(name), plain(n), plain(n.split(':')[-1])]))
        for fits in (lambda x: x == w, lambda x: x.startswith(w), lambda x: w in x):
            hits = [(n, name) for n, name, called in things if any(map(fits, called))]
            if hits:
                # (a book before a thing that happens to have the same name)
                return hits[:1] if fits(w) and any(plain(name) == w for _, name in hits[:1]) else hits
        return []

    def who(self, words):
        """Who the first of these words are, and the words after: (a player, the key of one who's away or None, rest)."""
        here = {p.key: p for p in self.room.players.values() if not self.staff(p)}
        names = {**self.data['names'], **{k: p.name for k, p in here.items()}}
        for n in range(min(4, len(words) - 1), 0, -1):
            w = plain(' '.join(words[:n]))
            hits = [k for k, name in names.items() if plain(name) == w or plain(k) == w]
            hits = hits or [k for k, name in names.items() if w and plain(name.split()[0] if name.split() else '') == w]
            if len(hits) == 1:
                return here.get(hits[0]), hits[0], words[n:]
        return None, None, words

    def give(self, args, reply, by=None):
        """/give WHO WHAT [HOW MANY]: to everyone (whoever comes in later too), or to one person."""
        usage = 'Try: /give everyone lab 1, or /give Ann torch 5'
        args = [a.strip('"') for a in args if a.strip('"')]
        if len(args) < 2:
            return reply(usage)
        to_all = args[0].lower() in EVERYONE
        p, key, rest = (None, None, args[1:]) if to_all else self.who(args)
        if not to_all and args[0].lower() == 'me' and by is not None and by.id:
            p, key, rest = by, by.key, args[1:]
        if not to_all and key is None:
            names = sorted({*self.data['names'].values(), *(q.name for q in self.room.players.values())})
            return reply(f'Nobody here goes by that name. There\'s {", ".join(names) or "nobody yet"}, or everyone.')
        count, what = 1, ' '.join(rest)
        hits = self.find(what)
        if len(hits) != 1 and len(rest) > 1 and rest[-1].isdigit():
            fewer = self.find(' '.join(rest[:-1]))
            if fewer and not hits or len(fewer) == 1:
                hits, count = fewer, max(1, min(999, int(rest[-1])))
        if not hits:
            return reply(f'There\'s nothing called {what}. {usage}')
        if len(hits) > 1:
            some = ', '.join(name for _, name in hits[:8])
            return reply(f'Which one? {some}{" and more" if len(hits) > 8 else ""}')
        item, name = hits[0]
        if item.startswith('book.'):
            count = 1
            self.data['printed'][item] = next(v for n, v, _ in self.volumes() if n == item)
        much = f'{name} x{count}' if count > 1 else name
        self.room.dirty = True
        if to_all:
            n = 1 + max([0, *(e[0] for e in self.data['everyone'])])
            self.data['everyone'].append([n, item, count])
            for q in self.room.players.values():
                if not self.staff(q):
                    self.joined(q)
            return reply(f'Gave everyone {much}. Anyone who isn\'t here gets it when they come in.')
        who = p.name if p else self.data['names'].get(key, key)
        if p:
            self.hand(p, item, count)
            return reply(f'Gave {who} {much}.')
        self.data['owed'].setdefault(key, []).append([item, count])
        return reply(f'{who} isn\'t here now, and gets {much} on coming in.')

    # ----- reading -----
    def send(self, p, book=None, chapter=None):
        """Show a player a book: the one asked for, at the chapter asked for."""
        everything = not self.course or p.rules is None
        mine = set(self.data['printed'])
        books = []
        for b in self.shelf():
            cs = [c for c in b.files if everything or f'book.{b.id}.{c}' in mine] if b.volumes else list(b.files)
            if cs and (everything or b.volumes or f'book.{b.id}' in mine):
                books.append((b, cs))
        if not books:
            p.send({'t': 'book', 'books': [], 'message': 'There are no books here yet.'})
            return
        # (the guide isn't what they're after when there's another)
        b, cs = next((x for x in books if x[0].id == book), None) or min(books, key=lambda x: x[0].always)
        c = chapter if chapter in cs else cs[0]
        about = {x['id']: x for x in b.chapters()}
        text = b.text(c)
        p.send(
            {
                't': 'book',
                'books': [{'id': x.id, 'title': x.title, 'color': x.color} for x, _ in books],
                'book': b.id,
                'title': b.title,
                'color': b.color,
                'chapters': [about[k] for k in (cs if everything or not b.volumes else [c])],
                'chapter': c,
                'n': list(b.files).index(c),
                'apart': not everything,
                'volumes': b.volumes,
                'text': text,
                'pictures': b.pictures(text),
            }
        )
