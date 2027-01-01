"""Rails, and carts that run on them.

A rail joins the ones beside it, also a block higher or lower, and bends by itself. A switch goes straight on or off to one
side; a station stops a cart and sends it on; a rail sensor sees one go by. Each takes or gives a wire.

A cart is where it is along one rail: {'at': the rail, 'in' and 'out': the sides it goes from and to, 'f': how far between
them, 0 to 1, 'v': blocks a second}. It's saved with the world; who sits in it isn't. This file moves it and client.js draws it.
"""

import math

import looks
from blocklab import kit
from blocklab.larder import mix, plain

WAYS = ((0, -1), (1, 0), (0, 1), (-1, 0))  # north, east, south, west
SLOW, HILL = 0.12, 2.2  # blocks a second lost every second on the level, and on a slope
SHOVE, LAUNCH, TOP = 3.0, 5.0, 10.0
ALONE = 3.2  # the fastest one person pumps a handcar; two reach TOP
ROOM = 1.15  # how close two carts get
SLOTS = 9  # stacks a cart carries


def setup(api):
    room = api._host.room
    circuits = api._host.mods.get('circuits')
    board = circuits.circuits if circuits else None
    names = lambda n: f'rails:{n}'
    W = lambda: room.world
    name = lambda p: W().block_name(*p)
    wire = lambda p: board.wire_at(p) if board else None
    riders = {}  # cart -> {seat: player id}
    pumps = {}  # cart -> (who pumped last, when)
    told = {}  # cart -> where the browsers think it is

    def carts():
        return api.data.setdefault('carts', {})

    def loaded(p):
        return (p[0] >> 4, p[2] >> 4) in W().chunks

    def say(pid, text):
        q = room.players.get(pid)
        if q:
            q.send({'t': 'toast', 'message': text})

    # ===================== the track =====================
    def ends(p):
        """The two sides a cart can go between on this rail, or None if there's none."""
        n = name(p)
        if not n.startswith('rails:'):
            return None
        m = W().get_meta(*p) & 3
        n = n[6:]
        if n == 'rail' or n.startswith('station'):
            return (m, (m + 2) & 3)
        if n == 'rail_curve':
            return (m, (m + 1) & 3)
        if n.startswith('points'):
            off = (m + (3 if '_left' in n else 1)) & 3
            return ((m + 2) & 3, off if n.endswith('_on') else m)
        return None

    def sides(p):
        """Every side a cart can come in from: a switch has three."""
        e = ends(p)
        if e and '_left' in name(p) or e and name(p).startswith(names('points')):
            m = W().get_meta(*p) & 3
            return ((m + 2) & 3, m, (m + (3 if '_left' in name(p) else 1)) & 3)
        return e or ()

    def beside(p, d):
        """The rail on that side of this one, level with it or a block up or down, or None."""
        x, z = p[0] + WAYS[d][0], p[2] + WAYS[d][1]
        for y in (p[1], p[1] + 1, p[1] - 1):
            if ends((x, y, z)):
                return (x, y, z)

    def joined(p, d):
        q = beside(p, d)
        return q if q and (d + 2) & 3 in sides(q) else None

    bending = [False]

    def bend(p):
        """A plain rail lies the way its neighbours need it to."""
        if name(p) not in (names('rail'), names('rail_curve')):
            return
        has = [d for d in range(4) if beside(p, d)]
        firm = [d for d in has if joined(p, d)]
        # those that lead here, then those that could still turn this way
        want = firm + [d for d in has if d not in firm and name(beside(p, d)) in (names('rail'), names('rail_curve')) and sum(bool(joined(beside(p, d), e)) for e in sides(beside(p, d))) < 2]
        if len(want) >= 2 and not (len(firm) == 2 and set(firm) == set(ends(p))):
            pair = next(((d, d + 2) for d in (0, 1) if d in want and d + 2 in want), None) or tuple(want[:2])
        elif len(want) == 1:
            pair = (want[0], (want[0] + 2) & 3)
        else:
            return
        a, b = sorted(pair)
        n, m = ('rail', a & 1) if b - a == 2 else ('rail_curve', a if b - a == 1 else 3)
        if (name(p), W().get_meta(*p) & 3) != (names(n), m):
            W().set_block(*p, W().reg.B[names(n)], m)

    @api.on('block_change')
    def changed(e):
        if bending[0]:
            return
        p = (e['x'], e['y'], e['z'])
        a, b = e['from'].startswith('rails:'), e['to'].startswith('rails:')
        if not (a or b):
            return
        bending[0] = True
        try:
            if b:
                bend(p)
            for d in range(4):
                for y in (-1, 0, 1):
                    bend((p[0] + WAYS[d][0], p[1] + y, p[2] + WAYS[d][1]))
        finally:
            bending[0] = False
        for i, c in list(carts().items()):
            if tuple(c['at']) == p and not ends(p):
                scrap(i)

    # ===================== carts =====================
    def place(c):
        """Where it is: [x, y, z], and which way it points."""
        x, y, z = c['at']
        a, b, f = WAYS[c['in']], WAYS[c['out']], c['f']
        # from the middle of one side to the middle of the other, round by the middle of the block
        k0, k2 = (1 - f) ** 2, f**2
        px, pz = 0.5 * (a[0] * k0 + b[0] * k2), 0.5 * (a[1] * k0 + b[1] * k2)
        dx, dz = -a[0] * (1 - f) + b[0] * f, -a[1] * (1 - f) + b[1] * f
        up = lambda d: ((beside(c['at'], d) or c['at'])[1] - y) / 2
        h = up(c['in']) * max(0, 1 - 2 * f) + up(c['out']) * max(0, 2 * f - 1)
        return [x + 0.5 + px, y + h, z + 0.5 + pz], math.atan2(-dx, -dz)

    def turn(c):
        c['in'], c['out'], c['f'] = c['out'], c['in'], 1 - c['f']

    def slope(c):
        d = c['in'] if c['f'] < 0.5 else c['out']
        q = beside(c['at'], d)
        return 0 if not q else (q[1] - c['at'][1]) * (1 if d == c['out'] else -1)

    def in_the_way(i, c):
        a = place(c)[0]
        dx, dz = WAYS[c['out']] if c['f'] >= 0.5 else (-WAYS[c['in']][0], -WAYS[c['in']][1])
        for j, o in carts().items():
            if j != i:
                b = place(o)[0]
                if math.dist(a, b) < ROOM and (b[0] - a[0]) * dx + (b[2] - a[2]) * dz > 0:
                    return o
        return None

    def roll(i, c):
        """A twentieth of a second."""
        p = tuple(c['at'])
        here = name(p)
        if here.startswith(names('station')):
            v = wire(p)
            go = v == 1 if v is not None else c.get('left') == list(p)
            if go and not c['v'] and v == 1:
                c['v'] = LAUNCH
            elif not go and c['v'] and c['f'] < 0.5 <= c['f'] + c['v'] / 20:
                c['f'], c['v'] = 0.5, 0.0
                api.sound('click', *p)
                return
        c['v'] = max(0.0, c['v'] - SLOW / 20)
        s = slope(c)
        if s:
            c['v'] -= s * HILL / 20
            if c['v'] < 0:
                c['v'] = -c['v']
                turn(c)
        if not c['v']:
            return
        o = in_the_way(i, c)
        if o:
            # it gives the other some of its speed
            if c['v'] > 1:
                api.sound('click', *p)
                if not o['v'] and not name(o['at']).startswith(names('station')):
                    a, b = place(c)[0], place(o)[0]
                    d = WAYS[o['out']]
                    if (b[0] - a[0]) * d[0] + (b[2] - a[2]) * d[1] < 0:
                        turn(o)
                    o['v'] = c['v'] * 0.6
            c['v'] = 0.0
            return
        c['f'] += c['v'] / 20
        while c['f'] >= 1:
            q = joined(p, c['out'])
            if not q or not loaded(q):
                c['f'], c['v'] = 1.0 - 1e-6, 0.0
                return
            came = (c['out'] + 2) & 3
            e = ends(q)
            # onto a switch from the side that isn't set: it runs through, to its foot
            out = e[1] if came == e[0] else e[0]
            c.update({'at': list(q), 'in': came, 'out': out, 'f': c['f'] - 1})
            c.pop('left', None)
            p = q

    def scrap(i, by=None):
        c = carts().pop(i, None)
        if not c:
            return
        for pid in riders.pop(i, {}).values():
            api.net.send('off', to=pid)
        at = place(c)[0] if ends(c['at']) else [v + 0.5 for v in c['at']]
        room.drops.put(names(c['kind']), 1, (at[0], at[1] + 0.4, at[2]))
        for s in c.get('load') or []:
            room.drops.put(s['item'], s['count'], (at[0], at[1] + 0.4, at[2]), keep=s)
        told.pop(i, None)
        api.net.send('cart', {'id': i})

    def tell(i, to=None):
        c = carts()[i]
        at, yaw = place(c)
        api.net.send(
            'cart',
            {'id': i, 'kind': c['kind'], 'at': [round(v, 3) for v in at], 'yaw': round(yaw, 3), 'v': round(c['v'], 2), 'load': bool(c.get('load')), 'pump': c.get('pump', 0), 'who': riders.get(i, {})},
            to=to,
        )

    @api.net.on('put')
    def put(data, player):
        """A cart from somebody's hand onto a rail."""
        p, kind = tuple(map(int, data['at'])), data.get('kind')
        if kind not in ('cart', 'handcar'):
            return
        e = ends(p)
        if not e or math.dist(player.pos, p) > 8 or any(tuple(c['at']) == p for c in carts().values()):
            room.drops.put(names(kind), 1, player.pos)
            return
        f = (-math.sin(player.yaw), -math.cos(player.yaw))
        a, b = e if f[0] * WAYS[e[1]][0] + f[1] * WAYS[e[1]][1] >= f[0] * WAYS[e[0]][0] + f[1] * WAYS[e[0]][1] else e[::-1]
        i = str(max([0, *map(int, carts())]) + 1)
        carts()[i] = {'kind': kind, 'at': list(p), 'in': a, 'out': b, 'f': 0.5, 'v': 0.0, 'load': []}
        tell(i)

    def seat_of(pid):
        return next(((i, s) for i, who in riders.items() for s, q in who.items() if q == pid), (None, None))

    @api.net.on('use')
    def use(data, player):
        """Right-click: get in, or if it's full give it a shove."""
        i = str(data.get('id'))
        c = carts().get(i)
        if not c or math.dist(place(c)[0], player.pos) > 7:
            return
        seats = 1 if c['kind'] == 'cart' else 2
        who = riders.setdefault(i, {})
        free = next((s for s in range(seats) if s not in who), None)
        if free is not None and not data.get('shove') and not c.get('load'):
            who[free] = player.id
            say(player.id, 'Press Space in turn to pump. Shift to get off' if c['kind'] == 'handcar' else 'Shift to get out')
            tell(i)
            return
        shove(c, player)

    def shove(c, player):
        a = place(c)[0]
        dx, dz = a[0] - player.pos[0], a[2] - player.pos[2]
        d = WAYS[c['out']]
        if dx * d[0] + dz * d[1] < 0:
            turn(c)
        c['v'] = max(c['v'], SHOVE)
        c['left'] = list(c['at'])

    @api.net.on('hit')
    def hit(data, player):
        i = str(data.get('id'))
        c = carts().get(i)
        if c and math.dist(place(c)[0], player.pos) < 7 and not riders.get(i):
            scrap(i)

    @api.net.on('out')
    def out(data, player):
        i, s = seat_of(player.id)
        if i:
            del riders[i][s]
            api.net.send('off', to=player)
            tell(i)

    @api.net.on('pump')
    def pump(data, player):
        """Somebody on a handcar pushes the lever down: two in turn go fast."""
        i, s = seat_of(player.id)
        c = carts().get(i) if i else None
        if not c:
            return
        if c['kind'] == 'cart':
            return
        now, last = W().tick_count, pumps.get(i)
        gone = now - last[1] if last else 99
        if gone < 5 or last and last[0] == player.id and gone < 14:
            return
        two = bool(last) and last[0] != player.id and gone < 40
        pumps[i] = (player.id, now)
        if not c['v']:
            # off the way they're looking
            d = WAYS[c['out']]
            if -math.sin(player.yaw) * d[0] - math.cos(player.yaw) * d[1] < 0:
                turn(c)
        c['v'] = min(max(c['v'], TOP if two else ALONE), c['v'] + (1.3 if two else 0.7))
        c['left'] = list(c['at'])
        c['pump'] = 1 - c.get('pump', 0)
        api.sound('creak', *map(int, place(c)[0]))
        tell(i)

    # ----- loading and unloading: a hopper over the track fills a cart that stands there, one under it empties it -----
    def cargo(c):
        x, y, z = c['at']
        if W().tick_count % 8:
            return False
        load = c.setdefault('load', [])
        give = room.hoppers
        if not give:
            return False
        for h in (y + 1, y + 2):
            got = give['out']((x, h, z)) if name((x, h, z)) == 'machines:hopper' else None
            if got:
                item, keep, done = got
                most = W().reg.items[item].get('stack', 64)
                s = None if set(keep) - {'age'} else next((s for s in load if s['item'] == item and plain(s) and s['count'] < most), None)
                if s:
                    mix(s, 1, keep.get('age', 0))
                elif len(load) < SLOTS:
                    load.append({'item': item, 'count': 1, **keep})
                else:
                    return False
                done()
                return True
        if load and name((x, y - 1, z)) == 'machines:hopper':
            s = load[-1]
            if not give['in']((x, y - 1, z), s['item'], 1, {k: v for k, v in s.items() if k not in ('item', 'count')}):
                s['count'] -= 1
                if not s['count']:
                    load.pop()
                return True
        return False

    @api.on('tick')
    def tick(n):
        for i, c in list(carts().items()):
            if not loaded(c['at']):
                continue
            if not ends(c['at']):
                scrap(i)
                continue
            was = (bool(c.get('load')), c['v'])
            roll(i, c)
            moved = not c['v'] and cargo(c)
            if (bool(c.get('load')), bool(c['v'])) != (was[0], bool(was[1])) or c['v'] and n % 3 == 0 or moved and not was[0]:
                tell(i)
            if c['v'] or moved:
                room.dirty = True
        if n % 4 == 0:
            for k in list(marks()):
                p = tuple(map(int, k.split(',')))
                if loaded(p):
                    look(p)

    @api.on('player_leave')
    def left(player):
        out(None, player)

    @api.on('world_start')
    def start():
        riders.clear()
        pumps.clear()

    @api.net.on('hello')
    def hello(data, player):
        for i in carts():
            tell(i, to=player)

    # ===================== switches, stations and sensors: what their wires say =====================
    def marks():
        return api.data.setdefault('marks', {})

    def seen(p):
        """Whether a cart is on the rail this sensor looks at."""
        f = WAYS[W().get_meta(*p) & 3]
        spot = (p[0] + f[0], p[2] + f[1])
        return any((c['at'][0], c['at'][2]) == spot and abs(c['at'][1] - p[1]) < 2 for c in carts().values())

    def look(p):
        n, v = name(p)[6:], wire(p)
        base = n.split('_on')[0]
        if not name(p).startswith('rails:') or base not in ('points', 'points_left', 'station', 'eye'):
            marks().pop(','.join(map(str, p)), None)
            return
        if base == 'eye':
            on = seen(p)
        elif v is None:
            return
        else:
            on = v == 1
        want = base + '_on' * on
        if want != n:
            W().set_block(*p, W().reg.B[names(want)], W().get_meta(*p))

    @api.on('block_change')
    def noted(e):
        n = e['to']
        if n.startswith((names('points'), names('station'), names('eye'))):
            marks()[f'{e["x"]},{e["y"]},{e["z"]}'] = 1

    def flip(x, y, z, w):
        p, who = (x, y, z), api.actor()
        if wire(p) is not None:
            say(who.id, 'A wire works this switch')
            return True
        n = name(p)[6:]
        # straight on, right, left, and round again
        nxt = {'points': 'points_on', 'points_on': 'points_left_on', 'points_left_on': 'points', 'points_left': 'points_on'}[n]
        W().set_block(*p, W().reg.B[names(nxt)], W().get_meta(*p))
        api.sound('click', *p)
        return True

    def send_on(x, y, z, w):
        p = (x, y, z)
        for c in carts().values():
            if tuple(c['at']) == p and not c['v']:
                f = api.actor().yaw
                d = WAYS[c['out']]
                if -math.sin(f) * d[0] - math.cos(f) * d[1] < 0:
                    turn(c)
                c['v'], c['left'] = LAUNCH, list(p)
        return True

    # ===================== blocks =====================
    B, R = api.blocks, api.recipes.add
    rail = dict(shape='model', facing=True, hardness=0.5, tool='pickaxe', pliers=False)
    B.define('rail', display='Rail', **rail, **looks.RAIL)
    B.define('rail_curve', display='Rail', drops='rail', **rail, **looks.CURVE)
    for left in (False, True):
        for on in (False, True):
            n = 'points' + '_left' * left + '_on' * on
            B.define(
                n,
                display='Rail switch (right-click: straight on, right, left; wire 1 turns off)',
                drops=None if n == 'points' else 'points',
                on_use=flip,
                connects=['left', 'right', 'down'],
                **rail,
                **looks.points(on, not left),
            )
    for go in (False, True):
        B.define(
            'station_on' if go else 'station',
            display='Rail station (stops a cart; wire 1 or a right-click sends it on)',
            drops='station' if go else None,
            on_use=send_on,
            connects=['left', 'right', 'down'],
            **rail,
            **looks.station(go),
        )
    for on in (False, True):
        B.define(
            'eye_on' if on else 'eye',
            display='Rail sensor (1 when a cart is on the rail in front of it)',
            shape='model',
            facing=True,
            hardness=0.5,
            drops='eye' if on else None,
            connects=['back', 'down'],
            **looks.eye(on),
        )
    for n, look_ in (('cart_body', looks.CART), ('handcar_body', looks.HANDCAR), ('lever', looks.LEVER), ('load', looks.LOAD)):
        B.define(n, display='Cart', shape='model', listed=False, drops='rail', **look_)
    api.items.define('cart', display='Rail cart', stack=1, icon=looks.CART_ICON)
    api.items.define('handcar', display='Handcar (two pump it in turn)', stack=1, icon=looks.HANDCAR_ICON)
    R(('rail', 12), ['r r', 'rsr', 'r r'], {'r': 'iron_rod', 's': 'planks'})
    R(('points', 1), ['r ', 'rr', 'r '], {'r': 'rail'})
    R(('station', 1), ['r', 'p', 'r'], {'r': 'rail', 'p': 'iron_plate'})
    R(('eye', 1), ['g', 'w', 'r'], {'g': 'glass_pane', 'w': 'iron_wire', 'r': 'rail'})
    R(('cart', 1), ['p p', 'ppp', 'r r'], {'p': 'iron_plate', 'r': 'iron_rod'})
    R(('handcar', 1), [' r ', 'www', 'p p'], {'r': 'iron_rod', 'w': 'planks', 'p': 'iron_plate'})

    if board:
        port = [(('left', 'right', 'down'), 'in', 'a')]
        cat = board.cat
        four = [names(n) for n in ('points', 'points_on', 'points_left', 'points_left_on')]
        cat.add('rails:points', {'kind': 'sink', 'display': 'Rail switch (0 straight on, 1 off to the side)', 'ports': port, 'in_chips': False}, four)
        cat.add('rails:station', {'kind': 'sink', 'display': 'Rail station (1 sends a cart on)', 'ports': port, 'in_chips': False}, [names('station'), names('station_on')])
        cat.variants.pop('rails:station', None)
        cat.add(
            'rails:eye',
            {
                'kind': 'src',
                'display': 'Rail sensor (1: a cart is there)',
                'ports': [(('back', 'down'), 'out', 'y')],
                'in_chips': False,
                'read': lambda b, c: (int(seen(c['pos'])), 1),
            },
            [names('eye'), names('eye_on')],
        )
        cat.variants.pop('rails:eye', None)
