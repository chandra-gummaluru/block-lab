"""Books: each world can have some, made of chapters that open to students when staff say.

A book is a folder of Markdown files, one for each chapter (its first line is the title), with the pictures they use beside them. A mod brings
books by listing them in its mod.json ("books": [{"id", "title", "folder", "color"}]); staff add their own to a course's world, and
those are kept in the world's folder (books/<id>/, with a book.json for the title, the colour and the order of the chapters).

What keeps a chapter closed is that it isn't sent: students' browsers get the text and pictures of a chapter only once it's open to them.
Staff can read everything, and so can everyone in a world that isn't part of a course.
"""
import base64
import json
import re
from pathlib import Path

PICTURES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp'}
COLORS = ('#3f76e4', '#c0503f', '#3f9a55', '#b98a2c', '#8a5bd0', '#33909a', '#6b727c')
NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 _.-]{0,80}$')
CHECK_TICKS = 100          # how often to see whether a chapter's time has come: every 5 seconds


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
    def __init__(self, id, title, folder, color=None, own=False, order=()):
        self.id, self.title, self.dir, self.own = id, title, Path(folder), own
        self.color = color if re.fullmatch(r'#[0-9a-fA-F]{6}', str(color or '')) else COLORS[0]
        found = {f.stem: f for f in self.dir.glob('*.md') if f.is_file()}
        self.files = {k: found[k] for k in [*(k for k in order if k in found), *sorted((k for k in found if k not in order), key=natural)]}

    def text(self, chapter):
        f = self.files.get(chapter)
        return f.read_text(encoding='utf-8', errors='replace') if f else None

    def chapters(self):
        """[{id, title, short}], in order."""
        out = []
        for n, (k, f) in enumerate(self.files.items(), 1):
            t = heading(f) or k; out.append({'id': k, 'title': t, 'short': short(t, n)})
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
    when = f.stat().st_mtime_ns; got = _headings.get(f)
    if not got or got[0] != when:
        with open(f, encoding='utf-8', errors='replace') as h: got = _headings[f] = (when, title_of(h.read(2000)))
    return got[1]


def shelf(mods, on, own=None):
    """A world's books: the ones its mods bring (mods: {id: (folder, manifest)}, on: the ids that are turned on), then its own."""
    out = []
    for mid in on:
        folder, manifest = mods.get(mid, (None, {}))
        for b in manifest.get('books') or []:
            try: out.append(Book(f'{mid}:{b["id"]}', str(b.get('title') or b['id']), folder / str(b.get('folder', 'books')), b.get('color')))
            except (KeyError, TypeError): continue
    if own and Path(own).is_dir():
        for f in sorted(Path(own).glob('*/book.json')):
            if f.parent.name.startswith('.'): continue
            try: d = json.loads(f.read_text(encoding='utf-8'))
            except ValueError: d = {}
            out.append(Book(f.parent.name, str(d.get('title') or f.parent.name), f.parent, d.get('color'), own=True, order=d.get('order') or ()))
    return out


class Books:
    """The books in one open world (a Room), and who has been given what."""
    def __init__(self, room):
        self.room = room
        self.own = None       # the folder with the world's own books, if it has any
        self.rules = None     # fn() -> {book: {chapter: (open?, when it opens)}}, without the books that are turned off. None: everything is open
        self.data = {}

    def load(self, d, given=None):
        """What was saved with the world: 'open' and 'shut' are the chapters staff opened or closed in this copy alone, 'told' the ones
        players have heard about, and 'given' who has which book."""
        self.data = d if isinstance(d, dict) else {}
        if not d and given: self.data['open'] = {'outpost:manual': [f'lab{n}' for n in given]}       # lab books that were handed out one by one
        for k in ('open', 'shut', 'told', 'given'): self.data.setdefault(k, {})

    def define(self, reg):
        """The things books are read with: the stand, and a book to hold."""
        from .kit import Grid
        from .mods import _faces, _fit
        t = Grid('w'); t.frame('e')
        for y in range(3, 13, 2): t.rect(3, y, 12, y, 'l')
        t.rect(7, 2, 8, 13, 'b')
        page = t.tex({'w': '#efe6cf', 'e': '#8a6a3c', 'l': '#9c8c70', 'b': '#6b4a26'})
        tex, parts = _fit({'top': page, 'side': '#8a6235', 'page': page, 'wood': '#8a6235', 'dark': '#5f4123'},
                          [{'box': [3, 0, 3, 13, 2, 13], 'tex': 'dark'}, {'box': [6, 2, 6, 10, 11, 10], 'tex': 'wood'},
                           {'box': [2, 11, 3, 14, 13, 13], 'tex': {'top': 'page', 'side': 'wood', 'bottom': 'wood'}, 'fit': True}])
        faces = _faces(tex, 'book_stand', True, extra=True)
        def use(w, x, y, z):
            p = self.room.players.get(getattr(w.actor, 'id', None))
            if p: self.send(p)
        reg.define_block('book_stand', display='Book Stand', tex={f: f'book_stand#{f}' for f in faces}, tex_data=faces, hardness=1, tool='axe',
                         transparent=True, solid=False, facing=True, form='parts', parts=parts, height=16, group=None).on_use = use
        reg.recipes.append({'station': 'carpenters_bench', 'in': [['planks', 2], ['stick', 2]], 'out': ['book_stand', 1]})
        t = Grid('.'); t.rect(2, 1, 13, 14, 'c'); t.rect(2, 1, 3, 14, 'd'); t.rect(4, 12, 13, 13, 'p'); t.rect(6, 4, 11, 4, 'g'); t.rect(6, 6, 11, 6, 'g')
        t.px(2, 1, '.'); t.px(2, 14, '.')
        rgb = {k: [int(v[i:i + 2], 16) for i in (1, 3, 5)] for k, v in {'c': '#8c3a28', 'd': '#5c2015', 'p': '#efe6cf', 'g': '#e3b448'}.items()}
        reg.define_item('book', display='Book', stack=1, icon={'rows': [''.join(r) for r in t.g], 'pal': rgb})

    def shelf(self):
        return shelf(self.room.available_mods, self.room.mod_ids, self.own)

    def state(self):
        """[(book, {chapter: (open?, when)})] for students, as things are now."""
        rules, out = self.rules() if self.rules else None, []
        for b in self.shelf():
            if rules is not None and b.id not in rules: continue
            now = {}
            for c in b.files:
                is_open, when = (True, '') if rules is None else rules[b.id].get(c, (False, ''))
                if c in self.data['shut'].get(b.id, ()): is_open, when = False, ''
                elif c in self.data['open'].get(b.id, ()): is_open = True
                now[c] = (is_open, when)
            out.append((b, now))
        return out

    @staticmethod
    def reads_all(p): return p is None or p.rules is None

    def send(self, p, book=None, chapter=None):
        """Show a player a book: the one asked for, or the first with something to read, at the chapter asked for or the newest open one."""
        everything = self.reads_all(p)
        state = [(b, now) for b, now in self.state() if b.files and (everything or any(o for o, _ in now.values()) or any(w for _, w in now.values()))]
        if not state:
            p.send({'t': 'book', 'books': [], 'message': 'There are no books in this world yet.' if everything else 'No books are open yet.'}); return
        b, now = next(((b, n) for b, n in state if b.id == book), None) or next(((b, n) for b, n in state if any(o for o, _ in n.values())), state[0])
        can = lambda c: everything or now[c][0]
        opened = [c for c in now if now[c][0]]
        c = chapter if chapter in now else opened[-1] if opened and self.rules else next(iter(now))
        about = {x['id']: x for x in b.chapters()}
        msg = {'t': 'book', 'books': [{'id': x.id, 'title': x.title, 'color': x.color} for x, _ in state], 'book': b.id, 'title': b.title, 'color': b.color,
               'chapters': [{'id': k, 'short': about[k]['short'], 'title': about[k]['title'] if can(k) else '', 'open': now[k][0], 'when': now[k][1]} for k in now],
               'chapter': c, 'staff': everything and self.rules is not None}
        if can(c):
            text = b.text(c); msg['text'] = text; msg['pictures'] = b.pictures(text)
        p.send(msg)

    # ----- opening on time -----
    def check(self, quiet=False):
        """Tell the students who are here about chapters that have opened, and hand them books they don't have yet.
        Returns whether what they can read has changed (their browsers have been told)."""
        students = [p for p in self.room.players.values() if p.rules is not None]
        if self.rules is None or not students: return False
        news = []
        for b, now in self.state():
            told = self.data['told'].setdefault(b.id, [])
            fresh = [c for c, (o, _) in now.items() if o and c not in told]
            if fresh:
                told += fresh; self.room.dirty = True
                about = {x['id']: x for x in b.chapters()}; names = [about[c]['short'] if not about[c]['short'].isdigit() else about[c]['title'] for c in fresh]
                news.append(f'{" and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)} {"are" if len(names) > 1 else "is"} open in the {b.title}. Press B to read {"them" if len(names) > 1 else "it"}.')
            if any(o for o, _ in now.values()):
                for p in students: self.give(p, b)
        if news and not quiet:
            for p in students:
                for n in news: p.send({'t': 'chat', 'from': '', 'text': n})
        now = {b.id: [c for c, (o, _) in n.items() if o] for b, n in self.state()}
        changed = now != getattr(self, 'was', now); self.was = now
        if changed: self.room.broadcast({'t': 'bookChanged'})
        return changed

    def give(self, p, b):
        """Put a book in a student's inventory, once. (The B key reads it wherever it is.)"""
        got = self.data['given'].setdefault(p.key, [])
        if b.id in got: return
        got.append(b.id); self.room.dirty = True
        p.send({'t': 'bookGive', 'book': b.id, 'title': b.title})

    # ----- /book, for one group or (typed in the template) all of them -----
    def command(self, args, reply):
        usage = 'Try: /book open 3, /book close 3, or /book auto 3 (to follow the dates again)'
        if len(args) < 2 or args[0] not in ('open', 'close', 'auto'): reply(usage); return
        want, which = args[1].lower(), ' '.join(args[2:]).lower()
        for b in self.shelf():
            if which and which not in b.title.lower() and which != b.id: continue
            c = next((x for n, x in enumerate(b.chapters(), 1) if want in (x['id'].lower(), str(n), x['short'].lower().replace(' ', ''))), None)
            if not c: continue
            for k in ('open', 'shut'):
                here = self.data[k].setdefault(b.id, [])
                if c['id'] in here: here.remove(c['id'])
            if args[0] == 'close':
                self.data['shut'][b.id].append(c['id']); told = self.data['told'].get(b.id, [])
                if c['id'] in told: told.remove(c['id'])
            elif args[0] == 'open': self.data['open'][b.id].append(c['id'])
            self.room.dirty = True; self.check()
            reply(f'{c["title"]} {"is open here" if args[0] == "open" else "is closed here" if args[0] == "close" else "follows its date again"}.'); return
        reply(f'There is no chapter {args[1]}' + (f' in "{which}"' if which else '') + '.')
