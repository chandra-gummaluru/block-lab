"""Copper wire that joins only what it was laid or soldered to.

  - As you lay wire, each piece joins the one you laid just before it, and any line that ends pointing straight at it. It always joins the pin of a part it
    runs up to. So a line needs no solder, however many corners it has.
  - Lines side by side stay apart, and a line laid across another (use wire on it) goes over it.
  - A soldering iron joins two wires where they meet, or takes a join apart. Where three or more meet there's a blob of solder, like the dot in a diagram.

What a piece is joined to is in its meta (LAID in mods/circuits/board.py), the same on both sides of a join.
"""

from blocklab import kit

ON, OFF = 'power:wire_on', 'power:wire'
WIRE = (OFF, ON)
IRON = {
    'pal': {
        's': '#c9d0d8',
        'S': '#eef2f6',
        'd': '#7d8792',
        'r': '#d8452f',
        'R': '#9c2d1d',
        'k': '#2a2f37',
        'g': '#ffb257',
    },
    'rows': [
        '................',
        '.g..............',
        '..S.............',
        '...s............',
        '....Ss..........',
        '.....sd.........',
        '......sd........',
        '.......kk.......',
        '........rR......',
        '.........rR.....',
        '..........rR....',
        '...........rR...',
        '............k...',
        '............kkk.',
        '..............kk',
        '................',
    ],
}


def setup_wires(api, board, geo, tx):
    room = api._host.room
    cat = board.cat
    SIX, laid, joined, mounted = geo.SIX, geo.laid, geo.joined, geo.mounted
    solder = kit.metal('#cfd6dd', '#f4f7fa', '#a4adb7')
    for on in (False, True):
        api.blocks.define(
            'wire_on' if on else 'wire',
            display='Copper wire',
            shape='wire',
            group='laid',
            laid=True,
            mount=True,
            hardness=0.1,
            drops='wire' if on else None,
            texture={
                'top': tx.cable('copper', on),
                'side': tx.cable('copper', on),
                'bottom': tx.cable('copper', on, True),
                'water': solder,
            },
        )
    cat.add('wire:laid', {'kind': 'wire', 'display': 'Copper wire', 'ports': [], 'laid': True}, [OFF, ON])
    api.items.define('soldering_iron', display='Soldering iron', stack=1, icon=IRON)

    last, busy = {}, []  # player -> the piece they laid last; are we changing blocks ourselves
    step = lambda p, d: (p[0] + d[0], p[1] + d[1], p[2] + d[2])
    back = lambda d: (-d[0], -d[1], -d[2])
    is_wire = lambda p: board.block(p)[0] in WIRE
    is_over = lambda p: board.block(p)[0].startswith('circuits:cross')

    def put(p, name, meta):
        w = board.world
        was = w.cause
        w.cause = 'script'
        busy.append(1)
        try:
            w.set_block(*p, w.reg.B[name], meta)
        finally:
            w.cause = was
            busy.pop()
            board.dirty = True

    def turn(p, d, on):
        """Join the piece at p to what's on one side of it, or not. A crossing's ends are always open."""
        name, meta = board.block(p)
        if name not in WIRE:
            return
        b = laid(meta).get(d)
        if b and bool(meta & b) != on:
            put(p, name, meta ^ b)

    def join(p, d, on=True):
        turn(p, d, on)
        turn(step(p, d), back(d), on)

    def pins(p):
        """Which sides of p have a part's pin, or the end of a conduit."""
        if board.dirty:
            board.rebuild()
        at = (board.built or {}).get('pins', ())
        return [d for d in SIX if (step(p, d), back(d)) in at]

    def ways(p):
        """Which ways the wire at p goes on: to another wire, or into a pin."""
        return set(joined(board.block(p)[1])) | set(pins(p))

    def over_ends(p):
        """The two ways each wire of a crossing goes."""
        m = board.block(p)[1] >> 2 & 7
        return [{mounted(m, (dx, 0, dz)), mounted(m, (-dx, 0, -dz))} for dx, dz in geo.AXES.values()]

    def goes_on(p, d):
        """Does the wire at p end by pointing in this direction, with nothing there yet?"""
        if is_wire(p):
            return ways(p) == {back(d)}
        if is_over(p):
            return any(d in e for e in over_ends(p)) and links(p, back(d))
        return False

    def links(p, d):
        """Is the end of a crossing on this side joined to something?"""
        q = step(p, d)
        return (
            is_wire(q)
            and back(d) in joined(board.block(q)[1])
            or is_over(q)
            and any(back(d) in e for e in over_ends(q))
            or d in pins(p)
        )

    def lay(pos, who):
        before = last.get(who)
        d0 = next((d for d in SIX if before and step(pos, d) == before), None)
        if d0 and (len(ways(before)) < 2 if is_wire(before) else is_over(before) and goes_on(before, back(d0))):
            join(pos, d0)
        else:
            d0 = None
        ahead = [back(d0)] if d0 else list(laid(board.block(pos)[1]))
        for d in ahead:
            if len(joined(board.block(pos)[1])) < 2 and goes_on(step(pos, d), back(d)):
                join(pos, d)
        last[who] = pos

    @api.on('block_change')
    def changed(e):
        if busy:
            return
        pos = (e['x'], e['y'], e['z'])
        was, now = e['from'], e['to']
        if now in WIRE and was not in WIRE and e['cause'] == 'player' and e.get('player'):
            lay(pos, e['player'].id)
        elif (
            now not in WIRE
            and not now.startswith('circuits:cross')
            and (was in WIRE or was.startswith('circuits:cross'))
        ):
            for d in SIX:
                turn(step(pos, d), back(d), False)

    def allowed(player):
        p = room.players.get(player.id)
        return not (p and p.rules and not p.rules.get('build', True))

    def where(data, player):
        try:
            at = tuple(int(v) for v in data['at'])
        except (TypeError, KeyError, ValueError):
            return None
        p = room.players.get(player.id)
        return (
            at
            if len(at) == 3
            and 0 <= at[1] < 128
            and p
            and allowed(player)
            and all(abs(a - b) < 9 for a, b in zip(at, p.pos))
            else None
        )

    say = lambda text, player: api.net.send('say', {'text': text}, to=player)

    def axis_of(p):
        """If the wire at p runs straight, the axis it's on ('ns' or 'ew', as it lies on what it's fixed to)."""
        meta = board.block(p)[1]
        m = meta >> 2 & 7
        go = ways(p)
        for a, (dx, dz) in geo.AXES.items():
            if go and go <= {mounted(m, (dx, 0, dz)), mounted(m, (-dx, 0, -dz))}:
                return a

    @api.net.on('across')
    def across(data, player):
        """Wire used on wire: carry on from its end, or go over it."""
        p = where(data, player)
        if not p or not is_wire(p):
            return
        before = last.get(player.id)
        d0 = next((d for d in SIX if before and step(p, d) == before), None)
        axis = axis_of(p)
        m = board.block(p)[1] >> 2 & 7
        sides = {a: {mounted(m, (dx, 0, dz)), mounted(m, (-dx, 0, -dz))} for a, (dx, dz) in geo.AXES.items()}
        # two ends that meet
        if d0 and goes_on(before, back(d0)) and goes_on(p, d0):
            join(p, d0)
            last[player.id] = p
            return
        if len(ways(p)) < 2 and not (d0 and axis and d0 not in sides[axis]):
            last[player.id] = p
            say('Carry on from here', player)
            return
        if not axis:
            say('Wire goes over a straight piece, not a corner', player)
            return
        put(p, 'circuits:cross', m << 2)
        other = sides['ew' if axis == 'ns' else 'ns']
        api.net.send('used', {'item': OFF}, to=player)
        for d in other:
            q = step(p, d)
            if (q == before and is_wire(q) and len(ways(q)) < 2) or goes_on(q, back(d)):
                turn(q, back(d), True)
        last[player.id] = p

    @api.net.on('solder')
    def iron(data, player):
        p = where(data, player)
        if not p:
            return
        name, meta = board.block(p)
        m = meta >> 2 & 7
        if is_over(p):  # the two wires of a crossing become one
            ends = [d for e in over_ends(p) for d in e if links(p, d)]
            put(p, OFF, m << 2)
            for d in ends:
                turn(p, d, True)
            say('Soldered', player)
            return
        if not is_wire(p):
            return
        sides = laid(meta)
        near = {
            d: b
            for d, b in sides.items()
            if is_wire(step(p, d)) or is_over(step(p, d)) and any(back(d) in e for e in over_ends(step(p, d)))
        }
        got = set(joined(meta))
        flat = {mounted(m, d) for d in ((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0))}
        if got >= flat:
            put(p, 'circuits:cross', m << 2)
            say('Taken apart: one goes over the other', player)
            return
        if not near:
            say('No other wire touches it', player)
            return
        try:
            hit = [float(h) - c - 0.5 for h, c in zip(data['point'], p)]
        except (TypeError, KeyError, ValueError):
            hit = [0, 0, 0]
        aim = lambda d: sum(a * b for a, b in zip(hit, d))
        best = max(near, key=aim)
        apart = [d for d in near if d not in got]
        # not on any side of it: the one that isn't joined yet
        if aim(best) < 0.15 and len(apart) == 1:
            best = apart[0]
        on = best not in got
        join(p, best, on)
        say('Soldered' if on else 'Taken apart', player)

    api.wires = {'lay': lay, 'joined': lambda p: joined(board.block(p)[1]), 'join': join, 'last': last}
