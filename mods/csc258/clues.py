"""The labs as something to work out: each book says only what's wrong, and what's needed to put it right is in the world.

The things in the house explain themselves. N says what a machine is and how it behaves, or what a plug point on a wall is for; the
breaker box in the cellar has a list of all the plug points; and the computer's help says what its devices understand. The rest is in
a few manuals, each where it's used: one on power by the breaker, one on the computer over the computer, and one at each place where
a controller is built, with its drawings. A chapter is there once they have its lab. A locked case opens to what the lab has them work
out, and holds some of the parts it needs, which they can also print. The goals say what should happen, never how, and the game sees
for itself when it does.

Only in worlds whose story is STORY. The words are in clues/: manuals/*.md, each with '# its title | its colour' and then its chapters
under '=== lab | title', where '@block' stands for what machines.md says of that block;
machines.md is what N says, under '=== block | its name'; plugs.md is the breaker box's list; computer.md is what help says about
programs. Where the manuals hang, what opens the cases and the goals are in labs.py. tools/build_clues.py puts them all in the hut. A
world that was made before they last changed puts itself right when it opens.
"""

import json
import re
from pathlib import Path

import labs
from blocklab import kit

STORY = 'wired-to-survive-clues'
HERE = Path(__file__).resolve().parent
PICTURES = (HERE / 'books', HERE.parent.parent / 'blocklab' / 'builtin' / 'outpost' / 'books')
JAM = 60  # seconds a case is stuck for after a wrong try
BOOK = 'book.csc258:labs.lab{}'


def read_manuals():
    """{id: {'title', 'colour', 'chapters': [(lab, title, text)]}}, in the order of their first labs."""
    machines = {block: (name, text) for (block, name), text in sections('machines.md')}
    fill = lambda m: '### {}\n\n{}\n'.format(*machines[m[1]])
    out = {}
    for f in (HERE / 'clues' / 'manuals').glob('*.md'):
        title, colour = (s.strip() for s in f.read_text(encoding='utf-8').split('\n', 1)[0].lstrip('# ').split('|'))
        chapters = [(int(lab), name, re.sub(r'^@(\S+)$', fill, text, flags=re.M)) for (lab, name), text in sections(f'manuals/{f.name}')]
        out[f.stem] = {'title': title, 'colour': colour, 'chapters': chapters, 'lab': min(c[0] for c in chapters)}
    return dict(sorted(out.items(), key=lambda m: (m[1]['lab'], m[0])))


def sections(name):
    """[(what's on a '===' line, the text under it)] of a file in clues/."""
    text = (HERE / 'clues' / name).read_text(encoding='utf-8')
    for part in re.split(r'^=== ', text, flags=re.M)[1:]:
        head, text = part.split('\n', 1)
        yield [s.strip() for s in head.split('|')], text.strip()


def read_plugs():
    """{name: (lab, where it is, what it's for)}, in order."""
    lines = (HERE / 'clues' / 'plugs.md').read_text(encoding='utf-8').split('\n')
    rows = [[c.strip() for c in l.split('|')] for l in lines if l[:1].isdigit()]
    return {name: (int(lab), where, what) for lab, name, where, what in rows}


def pictures(text):
    """The pictures a note shows, as data: URLs."""
    import base64

    out = {}
    for name in re.findall(r'!\[[^\]]*\]\(([\w.-]+)\)', text):
        f = next((d / name for d in PICTURES if (d / name).is_file()), None)
        if f:
            out[name] = 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode()
    return out


class View:
    """What there is to see in the world: for the goals."""

    def __init__(self, room):
        self.room = room
        self.ends = None
        self.when = -999

    mod = lambda self, id: self.room.mods.mods[id]

    @property
    def board(self):
        return self.mod('circuits').circuits

    @property
    def power(self):
        return bool(self.board.mains and self.board.mains.on())

    @property
    def day(self):
        return self.room.day_time < 0.5

    def net(self, name):
        """The wire inside the cable with this name, or None."""
        w, b = self.room.world, self.board
        if self.ends is None or w.tick_count - self.when > 200:
            self.ends, self.when = {}, w.tick_count
            for p, v in w.conduits.items():
                for word, _ in v['p'].values():
                    if word:
                        self.ends.setdefault(word, []).append(p)
        if not b.built or not b.sim:
            return None
        return next((n for p in self.ends.get(name, ()) if (n := b.built['conduit_net'].get(p)) is not None), None)

    def value(self, name):
        n = self.net(name)
        return None if n is None else self.board.sim.read(n)[0]

    def driven(self, name):
        """Whether something puts a value on this cable."""
        n = self.net(name)
        return n is not None and bool(self.board.sim.drivers[n])

    def parts(self, *families):
        b = self.board
        return [c for c in b.built['comps'] if c['family'] in families] if b.built and b.sim else []

    def on(self, name, *families):
        """Whether one of these is on this cable."""
        n, s = self.net(name), self.board.sim
        return n is not None and any(n in s.ins[c['part']] or n in s.outs[c['part']] for c in self.parts(*families))

    def in_house(self, c):
        x0, y0, z0, x1, y1, z1 = self.mod('outpost').outpost['state']()['places'].get('house', (0, 0, 0, -1, -1, -1))
        x, y, z = c['pos']
        return x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1

    def lit(self, c):
        return self.room.world.block_name(*c['pos']).endswith('_on')

    def outlet(self, at):
        return tuple(at) in self.room.world.lit

    def passed(self, *benches):
        """Which of these test benches a chip, or the program, has passed."""
        got = {k.split(':', 1)[1] for k, r in self.mod('circuits').data.get('benchResults', {}).items() if r['ok']}
        got |= {k for k, r in self.mod('outpost').data.get('benchResults7', {}).items() if r['ok']}
        return [b for b in benches if b in got]

    def follows(self, bench):
        """Whether the cables carry what this bench says they should, for what's on them now."""
        b = self.room.mods.benches[bench]
        ins = {n: self.value(n) for n in b['in']}
        if None in ins.values() or not all(self.driven(n) for n in (*ins, *b['out'])):
            return False
        want = b['model'](ins)
        return all(want.get(n) is None or self.value(n) == want[n] for n in b['out'])


def sheet(ink, edge='#a8966a', paper='#efe4c4', lines=(4, 6, 8, 10)):
    """The look of a page: 16 x 16, with the lines of writing on it."""
    g = kit.Grid('p')
    g.frame('e')
    for i, y in enumerate(lines):
        g.rect(3, y, 12 - (i * 5) % 4, y, 'i')
    return g.tex({'p': paper, 'e': edge, 'i': ink})


# what's on the cover of each manual, 8 x 8
SIGNS = {
    'power': ['....##..', '...##...', '..##....', '.######.', '....##..', '...##...', '..##....', '..#.....'],
    'computer': ['########', '#......#', '#.##...#', '#......#', '########', '...##...', '.######.', '........'],
    'workshop': ['.##..##.', '.#....#.', '.##..##.', '..####..', '...##...', '...##...', '...##...', '...##...'],
    'water': ['...#....', '...##...', '..####..', '.######.', '.######.', '.######.', '..####..', '........'],
    'weather': ['..###...', '..#.#...', '..#.#...', '..###...', '..###...', '.#####..', '.#####..', '..###...'],
    'heating': ['...#....', '..##.#..', '..####..', '.######.', '.##.###.', '.#...##.', '..#.##..', '........'],
    'beacon': ['#..##..#', '.#.##.#.', '..####..', '########', '########', '..####..', '.#.##.#.', '#..##..#'],
    'fishing': ['........', '..###..#', '.#####.#', '########', '########', '.#####.#', '..###..#', '........'],
    'robot': ['...##...', '.######.', '.#.##.#.', '.######.', '..####..', '########', '#.####.#', '..#..#..'],
}


def cover(colour, sign):
    """The front of a manual: a frame, a spine down the left, and the sign."""
    g = kit.Grid('c')
    g.frame('e')
    g.rect(1, 1, 2, 14, 'd')
    g.rect(4, 2, 13, 11, 'p')
    for y, row in enumerate(sign):
        for x, on in enumerate(row):
            if on == '#':
                g.rect(5 + x, 3 + y, 5 + x, 3 + y, 'd')
    g.rect(5, 13, 12, 13, 'p')
    dark = '#' + ''.join(f'{int(int(colour[i : i + 2], 16) * 0.55):02x}' for i in (1, 3, 5))
    return g.tex({'c': colour, 'e': dark, 'd': dark, 'p': '#efe4c4'})


def blocks(api, use_note, use_case):
    page, tag = sheet('#6a5a3e'), sheet('#e9edf2', '#7d8794', '#3f4a58', (5, 8, 11))
    api.items.define(
        'glass',
        display='Magnifying glass (click something to see what it is)',
        stack=1,
        icon={
            'pal': {'r': '#c9a24a', 'd': '#8a6a24', 'g': '#bfe3ee', 'w': '#ffffff', 'h': '#6b4526', 'k': '#4a2f19'},
            'rows': [
                '                ',
                '     rrrr       ',
                '   rrggggrr     ',
                '   rgwwgggr     ',
                '  rgwwgggggr    ',
                '  rgwggggggr    ',
                '  rggggggggd    ',
                '  rggggggggd    ',
                '   rggggggd     ',
                '   rdggggdd     ',
                '     ddddhh     ',
                '          hhk   ',
                '           hhk  ',
                '            hhk ',
                '             kk ',
                '                ',
            ],
        },
    )
    flat = lambda tex: dict(
        shape='model', mount=True, facing=True, solid=False, hardness=0.3, on_use=use_note,
        texture={'top': tex, 'side': tex, 'page': tex},
    )  # fmt: skip
    api.blocks.define('note', display='Note (click to read it)', parts=[{'box': [3, 0, 2, 13, 1, 14], 'tex': 'page', 'fit': True}], **flat(page))
    api.blocks.define('label', display='Label (click to read it)', parts=[{'box': [3, 0, 4, 13, 1, 12], 'tex': 'page', 'fit': True}], **flat(tag))
    for id, m in read_manuals().items():
        api.blocks.define(
            f'manual_{id}',
            display=f'{m["title"]} (click to read it)',
            shape='model',
            mount=True,
            facing=True,
            solid=False,
            hardness=0.3,
            on_use=use_note,
            texture={'top': '#efe4c4', 'side': '#e2d5b0', 'front': cover(m['colour'], SIGNS[id]), 'body': m['colour']},
            parts=[
                {'box': [2, 0, 1, 14, 1, 15], 'tex': 'body'},
                {'box': [3, 1, 2, 14, 2, 14], 'tex': 'side'},
                {'box': [2, 2, 1, 14, 3, 15], 'tex': 'front', 'fit': True},
            ],
        )
    g = kit.Grid('g')
    g.frame('d')
    g.rect(2, 2, 13, 13, 'l')
    for y in range(3, 13, 2):  # two rows of breakers, and a label by each
        for x in (4, 9):
            g.rect(x, y, x + 1, y, 'k')
            g.rect(x + 2, y, x + 3, y, 'w')
    front = g.tex({'g': '#8b949e', 'd': '#555d66', 'l': '#a9b1ba', 'k': '#22262c', 'w': '#f1ead2'})
    api.blocks.define(
        'breaker_box',
        display='Breaker box (click to read the list)',
        shape='model',
        mount=True,
        facing=True,
        solid=False,
        hardness=3,
        on_use=use_note,
        texture={'top': '#8b949e', 'side': '#6d757e', 'front': front},
        parts=[{'box': [1, 0, 0, 15, 4, 16], 'tex': 'front', 'fit': True}],
    )
    for opened in (False, True):
        g = kit.Grid('b')
        g.frame('d')
        g.rect(2, 2, 13, 13, 'm')
        if opened:
            g.rect(3, 3, 12, 12, 'k')
        else:
            # switches down one side, all of them off, and the handle down the other
            for i in range(4):
                g.rect(3, 3 + i * 3, 7, 4 + i * 3, 'k')
                g.rect(3, 3 + i * 3, 4, 4 + i * 3, 'y')
            g.rect(11, 3, 12, 12, 'd')
            g.rect(11, 5, 12, 10, 'y')
        front = g.tex({'b': '#b5542f', 'd': '#5f2a18', 'm': '#c9683f', 'k': '#2b2f36', 'y': '#e8c14a'})
        api.blocks.define(
            'case_open' if opened else 'case',
            display='Equipment case' if opened else 'Equipment case (locked)',
            shape='model',
            facing=True,
            solid=True,
            hardness=3,
            drops='case' if opened else None,
            texture={'top': '#b5542f', 'side': '#a34a29', 'front': front, 'body': '#b5542f', 'dark': '#5f2a18'},
            parts=[
                {'box': [1, 0, 3, 15, 12, 15], 'tex': 'body'},
                {'box': [1, 0, 2, 15, 12, 3], 'tex': 'front', 'fit': True},
                {'box': [6, 12, 8, 10, 14, 9], 'tex': 'dark'},
                {'box': [0, 0, 3, 1, 13, 16], 'tex': 'dark'},
                {'box': [15, 0, 3, 16, 13, 16], 'tex': 'dark'},
            ],
            **({'container': 18} if opened else {'on_use': use_case}),
        )


def setup_clues(api):
    host = api._host
    room = host.room
    NOTES, GOALS, CASES, PLUGS = read_manuals(), labs.GOALS, labs.CASES, read_plugs()
    MACHINES = {block: (name, text) for (block, name), text in sections('machines.md')}
    for id in ('box', 'plugs'):
        NOTES[id] = {'lab': 1, 'of': 'Breaker box', 'title': 'What the plug points are for'}
    topics = {word: (about, text) for (word, about), text in sections('computer.md')}
    k_ = lambda *p: ','.join(map(str, p))
    unk = lambda k: tuple(int(v) for v in k.split(','))
    view = View(room)

    def P():
        """How far they are. A group's copy of a world doesn't start with what staff did in the template."""
        who = str(room.group or '')
        p = api.data.get('progress')
        if p and p.get('for'):
            p['for'] = who or p['for']  # (a copy that goes on with a new team)
        elif not p or who:
            p = api.data['progress'] = {
                'for': who, 'done': {}, 'mem': {}, 'open': [], 'labs': [], 'got': {}, 'lab': 0
            }  # fmt: skip
            for at in api.data.get('cases', {}):
                shut(unk(at))
        return p

    def shut(at):
        w = room.world
        w.chunk(at[0] >> 4, at[2] >> 4)
        if room.world.block_name(*at) == 'csc258:case_open':
            api.boxes.set(at, [None] * 18)
            w.set_block(*at, room.registry.B['csc258:case'], w.get_meta(*at))

    def given():
        """The labs they have: the ones whose book has been given out or, outside a course, one after another."""
        p = P()
        if room.books.course and room.group is not None:
            return [n for n in labs.LABS if BOOK.format(n) in room.books.data['printed']]
        last = next((n for n in labs.LABS if not finished(n)), max(labs.LABS))
        return [n for n in labs.LABS if n <= last or n in p['labs']]

    finished = lambda n: all(g['id'] in P()['done'] for g in GOALS if g['lab'] == n)

    def current():
        """The lab on the screen: the newest they have, or the one staff opened."""
        have = given()
        return P()['lab'] if P()['lab'] in have else have[-1] if have else 0

    def shown(n):
        """The goals of a lab they know of by now."""
        done = P()['done']
        return [g for g in GOALS if g['lab'] == n and (g['id'] in done or all(a in done for a in g['after']))]

    said = {}  # goal -> how far it is, in words

    def list_of():
        n, done = current(), P()['done']
        if not n:
            return {'lab': 0, 'labs': [], 'goals': []}
        return {
            'lab': n,
            'title': labs.LABS[n],
            'labs': given(),
            'more': len([g for g in GOALS if g['lab'] == n]) - len(shown(n)),
            'goals': [
                {
                    'id': g['id'],
                    'text': g['text'],
                    'done': g['id'] in done,
                    'note': '' if g['id'] in done else said.get(g['id'], ''),
                }
                for g in shown(n)
            ],
        }

    def page(id):
        """What somebody who clicks it reads: a manual with the chapters of the labs they have, or the list of plug points."""
        m = NOTES[id]
        if 'chapters' in m:
            have = given()
            text = '\n\n'.join([f'# {m["title"]}', *(f'## {title}\n\n{text}' for lab, title, text in m['chapters'] if lab in have)])
            return {'id': id, 'manual': m['colour'], 'text': text, 'pictures': pictures(text)}
        return {**m, 'id': id, 'text': list_of_plugs(), 'pictures': {}}

    def list_of_plugs():
        """What's written beside the breaker box: the plug points of the labs they have."""
        rows = [f'| `{n}` | {where} | {what} |' for n, (lab, where, what) in PLUGS.items() if lab in given()]
        return '\n'.join(
            [
                'What goes in at one end of a cable comes out at the other, and both ends have its name on them.',
                '',
                '| Name | Where | What it\'s for |',
                '|---|---|---|',
                *rows,
                '',
                'Power is separate: it comes from the outlets, and a green light on one means it has power.',
            ]
        )

    def tell(to=None):
        api.net.send('goals', list_of(), to=to)

    def finish(g, by=''):
        p = P()
        p['done'][g['id']] = by or True
        p['mem'].pop(g['id'], None)
        said.pop(g['id'], None)
        room.dirty = True
        api.net.send('ticked', {'text': g['text'], 'lab': g['lab']})
        if finished(g['lab']):
            api.net.send('finished', {'lab': g['lab'], 'title': labs.LABS[g['lab']], 'text': labs.ENDS.get(g['lab'], '')})
            hand_all()
        tell()

    def clear(at):
        """Take away a note or a case, which nobody else can."""
        w = room.world
        w.chunk(at[0] >> 4, at[2] >> 4)
        if w.block_name(*at).startswith('csc258:'):
            w.locks.pop(at, None)
            w.set_block(*at, 0, 0)

    def place(id, have):
        """Where a manual hangs: in its own place or, if somebody has built there, on the nearest free bit of the same wall."""
        _, at, side = labs.PLACES[id]
        w = room.world
        w.chunk(at[0] >> 4, at[2] >> 4)

        def block(p):
            return w.reg.blocks[w.get_block(*p)]

        free = lambda p: block(p).id == 0 or block(p).cross or block(p).name.startswith('csc258:')
        if NOTES[id]['lab'] not in have or free(at):
            return at
        was = next((unk(k) for k, i in api.data['notes'].items() if i == id), at)
        if was != at and block(was).name.startswith('csc258:'):
            return was
        dx, dz = {1: (0, -1), 2: (1, 0), 3: (0, 1), 4: (-1, 0)}[side]  # towards the wall
        taken = {labs.PLACES[i][1] for i in NOTES} | {unk(k) for t in ('notes', 'cases') for k in api.data[t]}
        for a, up in sorted(((a, up) for a in range(-3, 4) for up in range(-1, 2)), key=lambda s: abs(s[0]) + abs(s[1])):
            p = (at[0] + a * dz, at[1] + up, at[2] + a * dx)
            behind = (p[0] + dx, p[1], p[2] + dz)
            if p not in taken and block(p).id == 0 and block(behind).solid and behind not in w.conduits:
                return p
        return at

    def set_out():
        """The manual and the case of a lab are there once they have that lab, so that there's no more to read than they need."""
        have, w, B = given(), room.world, room.registry.B
        if 'notes' not in api.data:  # not a world that was built for them
            return
        # where they hang now: a world made before that changed has others, in other places
        now = {k_(*place(id, have)): id for id in NOTES}
        for k, id in api.data['notes'].items():
            if now.get(k) != id:
                clear(unk(k))
        api.data['notes'] = now
        if have != out['labs'] and (out['labs'] is not None or room.group is not None):
            P()['lab'] = 0  # a new one: that's what's on the screen
        for table in ('notes', 'cases'):
            for k, id in api.data[table].items():
                at = unk(k)
                if table == 'notes':
                    lab, name, meta = NOTES[id]['lab'], labs.PLACES[id][0], labs.PLACES[id][2] << 2
                else:
                    lab, name, meta = CASES[id]['lab'], 'case', labs.CASE_AT[CASES[id]['lab']][1]
                w.chunk(at[0] >> 4, at[2] >> 4)
                there = w.reg.blocks[w.get_block(*at)]
                if (lab in have) == there.name.startswith('csc258:'):
                    continue
                if lab not in have:
                    clear(at)
                elif there.id == 0 or there.cross:
                    w.locks.pop(at, None)
                    w.set_block(*at, B[f'csc258:{name}'], meta)
                    room.locks.put([at], True)
        room.topics = topics if 7 in have else {}
        out['labs'] = have

    out = {'labs': None}  # the labs whose manuals are out

    # ----- the manuals -----
    def use_note(x, y, z, w):
        who, id = api.actor(), api.data.get('notes', {}).get(k_(x, y, z))
        if who is None:
            return True
        if room.story != STORY or id not in NOTES:
            api.chat('There\'s nothing written on it.', to=who)
            return True
        api.net.send('page', page(id), to=who)
        return True

    # ----- what things are (N) -----
    @api.net.on('about')
    def about(data, player):
        try:
            at = tuple(int((data or {})[c]) for c in 'xyz')
        except (KeyError, TypeError, ValueError):
            return
        if sum((a - b) ** 2 for a, b in zip(at, player.pos)) > 150:
            return
        name = room.world.block_name(*at)
        v = room.world.conduits.get(at)
        plug = next((n for n, _ in v['p'].values() if n in PLUGS), '') if v else ''
        m = max((b for b in MACHINES if name.startswith(b)), key=len, default=None)
        of = lambda title, text: api.net.send(
            'page', {'of': '', 'title': title, 'text': text, 'id': '', 'pictures': pictures(text)}, to=player
        )
        if m:
            of(*MACHINES[m])
        elif plug and data.get('glass'):  # (N says it in a line of its own)
            _, where, what = PLUGS[plug]
            now = [f'- {l}' for l in (view.board.describe(at) or [])[2:]]
            of(f'Plug point {plug}', '\n'.join([f'{what}.'.replace('..', '.'), '', f'**Where it comes out:** {where}', '', *now]))
        elif data.get('glass'):
            display = room.world.reg.blocks[room.world.get_block(*at)].display
            lines = [] if v else [l for l in view.board.describe(at) or [] if not l.startswith(('Inputs,', 'Outputs,'))]
            text = f'{display}, with a cable running inside it' if v else ' · '.join(lines[:3]) or display
            api.net.send('what', {'text': text}, to=player)

    def purposes(before):
        """What a plug point is for goes under its name, wherever the game says what it is."""

        def about_plug(pos, lines):
            lines = before(pos, lines) if before else lines
            v = room.world.conduits.get(tuple(pos))
            name = next((n for n, _ in v['p'].values() if n), '') if v else ''
            return [lines[0], f'{PLUGS[name][2]} ({PLUGS[name][1].rstrip(".")})', *lines[1:]] if lines and name in PLUGS else lines

        return about_plug

    # ----- the cases -----
    jammed = {}  # case -> the tick it can be tried again
    case_at = lambda at: CASES.get(api.data.get('cases', {}).get(k_(*at), ''))

    def use_case(x, y, z, w):
        who, c = api.actor(), case_at((x, y, z))
        if who is not None and room.story == STORY and c:
            api.net.send('case', {'at': [x, y, z], **{k: c[k] for k in ('title', 'card', 'kind', 'size')}, 'wait': wait((x, y, z))}, to=who)
        return True

    wait = lambda at: max(0, round((jammed.get(at, 0) - room.world.tick_count) / 20))

    @api.net.on('try')
    def attempt(data, player):
        at, said_ = (data or {}).get('at'), str((data or {}).get('code', ''))
        if not isinstance(at, list) or len(at) != 3 or not all(type(v) is int for v in at):
            return
        at = tuple(at)
        c, w = case_at(at), room.world
        if not c or w.block_name(*at) != 'csc258:case' or wait(at) or sum((a - b) ** 2 for a, b in zip(at, player.pos)) > 100:
            return api.net.send('tried', {'ok': False, 'wait': wait(at)}, to=player)
        if said_ != c['code']:
            jammed[at] = w.tick_count + JAM * 20
            api.sound('print', *at)
            return api.net.send('tried', {'ok': False, 'wait': JAM}, to=player)
        w.set_block(*at, room.registry.B['csc258:case_open'], w.get_meta(*at))
        api.boxes.set(at, [{'item': i, 'count': n} for i, n in c['holds']] + [None] * (18 - len(c['holds'])))
        P()['open'].append(c['id'])
        room.dirty = True
        api.sound('ding', *at)
        api.net.send('tried', {'ok': True}, to=player)

    # ----- who comes in, and what goes on -----
    def hand_all():
        """Outside a course nobody gives out the books: each comes when the lab before it is done."""
        p = P()
        for q in room.players.values():
            if given() and 'glass' not in p['got'].setdefault(q.key, []):
                p['got'][q.key].append('glass')
                room.books.hand(q, 'csc258:glass', 1)
        if room.books.course:
            return
        for q in room.players.values():
            got = p['got'].setdefault(q.key, [])
            for n in given():
                if n not in got:
                    got.append(n)
                    room.books.hand(q, BOOK.format(n), 1)

    if room.story != STORY:
        blocks(api, use_note, use_case)
        return
    room.terse = True  # the computer says what there is to ask it, and leaves the asking to them
    blocks(api, use_note, use_case)

    @api.on('world_start')
    def begin():
        P()
        board = view.board
        board.about = purposes(board.about)
        set_out()

    @api.on('player_join')
    def joined(player):
        hand_all()
        tell(player)

    trace = {'was': {}, 'log': []}  # what has changed on the cables that flash and pulse: (name, tick, value)
    view.trace = trace['log']
    last = {'list': None}

    @api.on('tick')
    def watch(t):
        if t % 2 == 0 and room.players and current() in (5, 6):
            for n in ('bcn3', 'arm5', 'rel5', 'cht5', 'cut5'):
                v = view.value(n)
                if v != trace['was'].get(n):
                    trace['was'][n] = v
                    trace['log'].append((n, t, v))
            del trace['log'][:-400]
        if t % 20 or not room.players or not view.board.built or view.board.dirty:
            return
        have, p = given(), P()
        if have != out['labs']:
            set_out()
            hand_all()
        for g in GOALS:
            if g['lab'] not in have or g['id'] in p['done'] or not all(a in p['done'] for a in g['after']):
                continue
            if g['id'] not in said:
                said[g['id']] = ''
            ok = g['check'](view, p['mem'].setdefault(g['id'], {}), p)
            if isinstance(ok, str):  # not yet, and how far it is
                said[g['id']] = ok
            elif ok:
                finish(g)
            else:
                said[g['id']] = ''
        now = json.dumps(list_of())
        if now != last['list']:
            last['list'] = now
            tell()

    @api.command('clues', 'Staff: /clues open 3 opens a lab, /clues list shows its goals, /clues done ID ticks one off, /clues reset starts them all over', staff=True)
    def command(args, ctx):
        if args[:1] == ['reset']:
            api.data.pop('progress', None)
            P()
            set_out()
            tell()
            return 'The labs start over: no goals done, and the cases are locked.'
        if args[:1] == ['open'] and len(args) == 2 and args[1].isdigit() and int(args[1]) in labs.LABS:
            n = int(args[1])
            P()['labs'] = sorted({*P()['labs'], n})
            set_out()
            P()['lab'] = n
            hand_all()
            tell()
            return f'Lab {n}, {labs.LABS[n]}, is open.'
        g = next((g for g in GOALS if args[1:] == [g['id']]), None)
        if args[:1] == ['done'] and g:
            finish(g, ctx.player.name)
            return f'Done: {g["text"]}'
        return '\n'.join(f'{"✓" if g["id"] in P()["done"] else "·"} {g["id"]}: {g["text"]}' for g in GOALS if g['lab'] == current()) or 'No lab has been given out yet.'

    api.clues = {'progress': P, 'view': view, 'notes': NOTES, 'list': list_of, 'set_out': set_out, 'given': given, 'shown': shown}
