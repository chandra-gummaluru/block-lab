"""The lab books: one per stage of the project, read at the book stand in the house or with the B key.

Students can read the book for the lab their world is on: staff choose that lab in the world's settings (Lab book),
and it applies to every group's copy of the world at once. Staff can also hand out a lab's book with /outpost givebook N
(usually as a scheduled change, at the date and time the lab starts): everyone in the world gets that book in their
inventory, now or when they next join, and can read it from then on (right-click while holding it). Staff can read
every book. Outside a course (one person playing on their own computer) every book can be read.

The books are Markdown files in books/ (lab1.md ... lab7.md), with pictures in assets/. The first line is the title.
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOKS = HERE / 'books'


def available():
    """{lab number: path} for every book on disk."""
    out = {}
    for f in BOOKS.glob('lab*.md'):
        m = re.fullmatch(r'lab(\d+)\.md', f.name)
        if m: out[int(m.group(1))] = f
    return dict(sorted(out.items()))


def title_of(text):
    first = text.lstrip().split('\n', 1)[0]
    return first.lstrip('#').strip()


def setup_books(api, tx):
    room = api._host.room

    def current_lab():
        """The lab students can read in this world: a number, 0 for none yet, or None outside a course."""
        r = getattr(room, 'world_rules', None)
        if r is None: return None
        try: return int(r.get('lab') or 0)
        except (TypeError, ValueError): return 0

    def player_obj(ref):
        return room.players.get(getattr(ref, 'id', None))

    def is_staff(ref):
        p = player_obj(ref)
        return p is None or p.rules is None

    def given():
        return sorted(api.data.setdefault('booksGiven', []))

    def allowed(ref):
        """The labs this player may read."""
        books = available()
        lab = current_lab()
        if lab is None or is_staff(ref): return list(books)
        return [n for n in books if n == lab or n in given()]

    def send_book(ref, want=None):
        labs = allowed(ref)
        lab = current_lab()
        if not labs:
            msg = ('No lab book is open yet. Your TA will open the next one when its lab starts.' if not lab
                   else f'The book for Lab {lab} is not ready yet.')
            api.net.send('book', {'labs': [], 'message': msg}, to=ref); return
        n = want if want in labs else (lab if lab in labs else labs[-1])
        text = available()[n].read_text(encoding='utf-8')
        api.net.send('book', {'lab': n, 'labs': labs, 'current': lab, 'staff': is_staff(ref) and lab is not None,
                              'title': title_of(text), 'text': text}, to=ref)

    @api.net.on('book?')
    def book_request(data, player):
        want = None
        try: want = int((data or {}).get('lab'))
        except (TypeError, ValueError, AttributeError): pass
        send_book(player, want)

    # the book stand in the house: right-click it to read
    def use_stand(x, y, z, w):
        p = api.actor()
        if p is not None: send_book(p)
        return True

    G = tx.Grid
    t = G('w'); t.frame('e')
    for y in range(3, 13, 2): t.rect(3, y, 12, y, 'l')
    t.rect(7, 2, 8, 13, 'b')
    page = t.tex({'w': '#efe6cf', 'e': '#8a6a3c', 'l': '#9c8c70', 'b': '#6b4a26'})
    wood = '#8a6235'
    dark = '#5f4123'
    api.blocks.define('book_stand', display='Book stand (lab book)', hardness=1.0, facing=True, shape='model', on_use=use_stand,
                      texture={'top': page, 'side': wood, 'page': page, 'wood': wood, 'dark': dark},
                      parts=[{'box': [3, 0, 3, 13, 2, 13], 'tex': 'dark'},
                             {'box': [6, 2, 6, 10, 11, 10], 'tex': 'wood'},
                             {'box': [2, 11, 3, 14, 13, 13], 'tex': {'top': 'page', 'side': 'wood', 'bottom': 'wood'}, 'fit': True}])

    # ----- books to hold: handed out by staff -----
    def book_icon(n):
        t = G('c'); t.rect(2, 1, 13, 14, 'c'); t.rect(2, 1, 3, 14, 'd'); t.rect(12, 2, 13, 13, 'p'); t.text(str(n), 5, 'w')
        return t.tex({'c': ['#3f76e4', '#c0503f', '#4fbf6a', '#d9a441', '#8a5bd0', '#3fa7b0', '#7a818b'][(n - 1) % 7],
                      'd': '#2b2f37', 'p': '#efe6cf', 'w': '#ffffff'})
    for n in range(1, 10):
        api.items.define(f'book_{n}', display=f'Lab {n} book', stack=1, icon=book_icon(n))

    def give_book(n, ref):
        """Put Lab n's book in this player's inventory, once."""
        got = api.data.setdefault('bookGifts', {}).setdefault(str(n), [])
        if ref.name in got: return False
        got.append(ref.name)
        api.net.send('give', {'item': f'outpost:book_{n}', 'count': 1}, to=ref)
        api.chat(f'You have the book for Lab {n}. Hold it and right-click to read it, or press B.', to=ref)
        return True

    @api.on('player_join')
    def joined(ref):
        p = player_obj(ref)
        if p is None or p.rules is None: return   # staff don't need copies
        for n in given(): give_book(n, ref)

    @api.command('givebook', 'Staff: /givebook N gives everyone in this world the book for Lab N (now, or when they next join)', shared=True, staff=True)
    def givebook(args, ctx):
        try: n = int(args[0])
        except (IndexError, ValueError): return 'Try: /givebook 3'
        if n not in available(): return f'There is no book for Lab {n}.'
        g = api.data.setdefault('booksGiven', [])
        if n not in g: g.append(n)
        handed = sum(give_book(n, ref) for ref in api.players() if (player_obj(ref) and player_obj(ref).rules is not None))
        return f'The book for Lab {n} is handed out: {handed} player{"" if handed == 1 else "s"} got it now, the rest get it when they join.'

    @api.on('world_rules')
    def rules_changed(rules):
        lab = int((rules or {}).get('lab') or 0)
        api.net.send('bookChanged', {'current': lab})
        if lab: api.chat(f'The book for Lab {lab} is open: read it at the book stand in the house, or press B.')

    return {'current_lab': current_lab, 'send_book': send_book}
