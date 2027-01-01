"""Conveyor belts, hoppers, sorters and the item sensor: what carries things on the ground (blocklab/drops.py) about, and
in and out of chests and furnaces.

A belt is a cube. What lies on it goes the way its front points, and up onto a belt one block higher. Belts that lead
into each other are one line, and a wire that touches any of them runs them all: 1 forward, 2 back, 0 stop.
A hopper takes in what falls on it or is brought to it, and whatever is in the box over it, and passes it on underneath,
one thing at a time.
"""

import math
import re

from blocklab.larder import mix, plain
import looks
from blocklab import kit

FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))
SPEED = 1.5  # blocks a second
GAP = 0.45  # how close together things ride
BEAT = 8  # ticks between things a hopper moves
STATES = {1: 'belt', 0: 'belt_off', -1: 'belt_back'}


def setup(api, board, wires, loaded):
    room = api._host.room
    names = lambda n: f'machines:{n}'
    W = lambda: room.world
    name = lambda p: W().block_name(*p)
    BELTS = {names(n): way for way, n in STATES.items()}
    HOPPER, SORTER, EYE = names('hopper'), names('sorter'), names('eye')
    lines = {'dirty': True, 'of': {}, 'all': []}  # the belts that run together: {position: line}, [line]
    key = lambda p: ','.join(map(str, p))
    at = lambda k: tuple(map(int, k.split(',')))

    def known(kind):
        """The belts or hoppers there are: {position: meta}."""
        return api.data.setdefault(kind, {})

    # ----- boxes: putting things in and taking them out -----
    def box_at(p):
        """The block there if things can be put in it or taken out: a chest, a barrel, a furnace..."""
        b = W().reg.blocks[W().get_block(*p)]
        if b.extra.get('container') and b.name != SORTER and (not b.mod or b.name == HOPPER):
            return b
        return None

    def rules(b):
        out = [r for r in b.extra.get('layout') or () if isinstance(r, dict) for _ in range(r.get('slots', 0))]
        return out or [{}] * b.extra['container']

    # somebody's looking in it: it waits, so that nothing they move is lost
    busy = lambda p: any(q.box == tuple(p) for q in room.players.values())

    def stash(p, item, count, keep=None):
        """Put something in the box at p. Returns how many didn't fit."""
        b = box_at(p)
        if not b or busy(p):
            return count
        slots, most = api.boxes.get(p), W().reg.items[item].get('stack', 64)
        each = rules(b)
        fits = [i for i, r in enumerate(each) if not r.get('out') and (not r.get('only') or re.search(r['only'], item))]
        fits.sort(key=lambda i: not each[i].get('first'))
        there = [i for i in fits if slots[i] and slots[i]['item'] == item and not set(keep or ()) - {'age'} and plain(slots[i])]
        left = count
        for i in there:
            n = min(left, most - slots[i]['count'])
            if n > 0:
                mix(slots[i], n, (keep or {}).get('age', 0))
                left -= n
        # (a machine's squares are for different things: one kind doesn't fill them all)
        if not there or not b.extra.get('layout'):
            for i in fits:
                if left and not slots[i]:
                    n = min(left, most)
                    slots[i] = {'item': item, 'count': n, **(keep or {})}
                    left -= n
                    if b.extra.get('layout'):
                        break
        if left < count:
            room.set_box(p, slots=slots)
            room.kitchen.fed(p)
        return left

    def pull(p):
        """Take one thing out of the box at p: (item, keep), or None. Out of a machine, only what it has made."""
        b = box_at(p)
        if not b or busy(p):
            return None
        slots, each = api.boxes.get(p), rules(b)
        only = any(r.get('out') for r in each)
        for i, s in enumerate(slots):
            if s and (each[i].get('out') or not only):
                item, keep = s['item'], {k: v for k, v in s.items() if k not in ('item', 'count')}
                s['count'] -= 1
                slots[i] = s if s['count'] else None
                return item, keep, lambda: room.set_box(p, slots=slots)
        return None

    # ----- things on a belt -----
    def blocked(d, way):
        """Whether something else is in the way, just ahead."""
        x, y, z = d['p']
        for o in room.drops.near(tuple(map(math.floor, d['p']))):
            if o is d or not o['g'] or o['id'] not in room.drops.all or abs(o['p'][1] - y) > 0.5:
                continue
            dx, dz = o['p'][0] - x, o['p'][2] - z
            ahead, aside = dx * way[0] + dz * way[1], abs(dx * way[1]) + abs(dz * way[0])
            if (0.001 < ahead < GAP or abs(ahead) <= 0.001 and o['id'] < d['id']) and aside < 0.3 and o.get('waits') != d['id']:
                d['waits'] = o['id']
                return True
        d.pop('waits', None)
        return False

    def carry(d, c, way):
        """One step along `way`, a unit (x, z), keeping to the middle. Returns how fast it goes, or None: it's gone."""
        p = d['p']
        dx, dz = p[0] - c[0] - 0.5, p[2] - c[2] - 0.5
        along, off = dx * way[0] + dz * way[1], dx * abs(way[1]) + dz * abs(way[0])
        step = SPEED / 20
        if along + step >= 0.5:  # into the next block
            n = (c[0] + way[0], c[1] + 1, c[2] + way[1])
            b = W().get_block(*n)
            if box_at(n):
                left = stash(n, d['item'], d['count'], d['keep'])
                if left < d['count']:
                    room.drops.take(d, d['count'] - left)
                return None if d['id'] not in room.drops.all else (0.0, 0.0)
            if name(n) in BELTS and not W().reg.solid[W().get_block(n[0], n[1] + 1, n[2])]:
                p[0] += way[0] * (0.52 - along)
                p[2] += way[1] * (0.52 - along)
                p[1] += 1
                return 0.0, 0.0
            if W().reg.solid[b]:
                return 0.0, 0.0
        if blocked(d, way):
            return 0.0, 0.0
        aside = 0.0
        if abs(off) > step:
            aside = -math.copysign(SPEED, off)
        elif off:  # right in the middle
            p[0 if way[1] else 2] -= off
        return way[0] * SPEED + abs(way[1]) * aside, way[1] * SPEED + abs(way[0]) * aside

    def on_belt(d, c, meta):
        way = BELTS[name(c)]
        f = FACING[meta & 3]
        return carry(d, c, (f[0] * way, f[1] * way)) if way else (0.0, 0.0)

    def on_sorter(d, c, meta):
        turn = d.get('turn')
        p = d['p']
        if not turn or turn[0] != c:
            f = FACING[meta & 3]
            dx, dz = p[0] - c[0] - 0.5, p[2] - c[2] - 0.5
            if dx * f[0] + dz * f[1] < -SPEED / 20:  # on its way to the middle
                return carry(d, c, f)
            v = wires(c)
            if v is None:  # by what's shown in its squares: the left three go left, the right three go right
                slots = api.boxes.get(c)
                has = lambda some: any(s and s['item'] == d['item'] for s in some)
                v = 1 if has(slots[:3]) else 2 if has(slots[3:]) else 0
            turn = d['turn'] = (c, FACING[((meta & 3) + {1: 3, 2: 1}.get(v, 0)) & 3])
        return carry(d, c, turn[1])

    def on_hopper(d, c, meta):
        if wires(c) == 0:
            return 0.0, 0.0
        left = stash(c, d['item'], d['count'], d['keep'])
        if left < d['count']:
            room.drops.take(d, d['count'] - left)
        return (0.0, 0.0) if d['id'] in room.drops.all else None

    # (for carts under or over a hopper: rails)
    room.hoppers = {'in': stash, 'out': pull}
    for n in BELTS:
        room.drops.tops[n] = on_belt
    room.drops.tops[SORTER] = on_sorter
    room.drops.tops[HOPPER] = on_hopper

    # ----- lines of belts, and what their wires say -----
    def work_out():
        belts, of, all_ = known('belts'), {}, []
        lines['dirty'] = False
        joins = {}
        for k, m in belts.items():
            p, f = at(k), FACING[m & 3]
            for up in (0, 1, -1):
                q = key((p[0] + f[0], p[1] + up, p[2] + f[1]))
                if q in belts:
                    joins.setdefault(k, []).append(q)
                    joins.setdefault(q, []).append(k)
        for k in belts:
            if k in of:
                continue
            line, todo = {'cells': []}, [k]
            of[k] = line
            while todo:
                a = todo.pop()
                line['cells'].append(at(a))
                for b in joins.get(a, ()):
                    if b not in of:
                        of[b] = line
                        todo.append(b)
            all_.append(line)
        lines.update(of=of, all=all_)

    def run_lines():
        w = W()
        for line in lines['all']:
            here = [p for p in line['cells'] if loaded(p[0], p[2])]
            if not here:
                continue
            said = [v for v in map(wires, here) if v is not None] if board else []
            way = {0: 0, 1: 1, 2: -1}.get(max(said), 0) if said else 1
            want = names(STATES[way])
            for p in here:
                n = name(p)
                if n != want and n in BELTS:
                    w.set_block(*p, w.reg.B[want], w.get_meta(*p))

    def run_hopper(p):
        if wires(p) == 0 or busy(p):
            return
        over = (p[0], p[1] + 1, p[2])
        got = pull(over) if name(over) != HOPPER else None
        if got and not stash(p, got[0], 1, got[1]):
            got[2]()
        got = pull(p)
        if not got:
            return
        item, keep, done = got
        under = (p[0], p[1] - 1, p[2])
        if box_at(under):
            if not stash(under, item, 1, keep):
                done()
            return
        b = W().get_block(*under)
        # over a track it waits for a cart
        if name(under).startswith('rails:') or not b and name((p[0], p[1] - 2, p[2])).startswith('rails:'):
            return
        middle = (p[0] + 0.5, p[2] + 0.5)
        # onto a belt right under it, or down through the open
        if name(under) in BELTS or name(under) == SORTER:
            y = p[1] + 0.21
        elif not W().reg.solid[b]:
            y = p[1] - 0.2
        else:
            return
        if any(math.dist((o['p'][0], o['p'][2]), middle) < GAP and abs(o['p'][1] - y) < 0.6 for o in room.drops.all.values()):
            return
        done()
        d = room.drops.put(item, 1, (middle[0], y, middle[1]), (0, 0, 0), 0.2, keep)
        d['g'] = y > p[1]

    # ----- the item sensor -----
    def sees(p):
        """Whether what it's looking for (or, with nothing in it, anything) lies in front of it, or on the belt there."""
        f = FACING[W().get_meta(*p) & 3]
        want = (api.boxes.get(p) or [None])[0]
        x, z = p[0] + f[0], p[2] + f[1]
        return any(
            math.floor(d['p'][0]) == x
            and math.floor(d['p'][2]) == z
            and p[1] <= math.floor(d['p'][1]) <= p[1] + 1
            and (not want or d['item'] == want['item'])
            for d in room.drops.all.values()
        )

    # ----- blocks -----
    B, R = api.blocks, api.recipes.add
    sides = ['left', 'right', 'back', 'down']
    for way, n in STATES.items():
        B.define(
            n,
            display='Conveyor belt' if way == 1 else 'Conveyor belt (stopped)' if not way else 'Conveyor belt (running back)',
            hardness=0.8,
            facing=True,
            runs=way or 2,
            pliers=False,
            connects=sides,
            drops=None if way == 1 else 'belt',
            texture=looks.BELT,
        )
    B.define(
        'hopper',
        display='Hopper (wire 0 stops it)',
        hardness=1.2,
        shape='model',
        solid=True,
        pliers=False,
        connects=True,
        container=5,
        **looks.HOPPER,
    )
    B.define(
        'sorter',
        display='Sorter (wire: 0 straight on, 1 left, 2 right)',
        hardness=1.2,
        facing=True,
        pliers=False,
        connects=['left', 'right', 'back', 'down'],
        container=6,
        layout=[{'slots': 3, 'cols': 1}, {'slots': 3, 'cols': 1}],
        texture=looks.SORTER,
    )
    B.define(
        'eye',
        display='Item sensor (1 when it sees something on the belt in front of it)',
        hardness=0.5,
        facing=True,
        shape='model',
        connects=['back', 'down'],
        container=1,
        layout=[{'slots': 1, 'big': True}],
        **looks.EYE,
    )
    R(('belt', 6), ['www', 'rpr'], {'w': 'wool', 'r': 'iron_rod', 'p': 'planks'})
    R(('hopper', 1), ['i i', 'ipi', ' i '], {'i': 'iron_plate', 'p': 'planks'})
    R(('sorter', 1), [' b ', 'bib', ' b '], {'b': 'belt', 'i': 'iron_plate'})
    R(('eye', 1), ['g', 'w', 'i'], {'g': 'glass_pane', 'w': 'iron_wire', 'i': 'iron_plate'})

    if board:
        cat = board.cat
        port = [(tuple(sides), 'in', 'a')]
        cat.add('machines:belt', {'kind': 'sink', 'display': 'Conveyor belt (0 stop, 1 forward, 2 back)', 'ports': port, 'in_chips': False}, sorted(BELTS))
        cat.add('machines:hopper', {'kind': 'sink', 'display': 'Hopper (0 stop)', 'ports': port, 'in_chips': False}, [HOPPER])
        cat.add('machines:sorter', {'kind': 'sink', 'display': 'Sorter (0 straight on, 1 left, 2 right)', 'ports': port, 'in_chips': False}, [SORTER])
        cat.add(
            'machines:eye',
            {
                'kind': 'src',
                'display': 'Item sensor (1: it sees it)',
                'ports': [(('back', 'down'), 'out', 'y')],
                'in_chips': False,
                'read': lambda b, c: (int(sees(c['pos'])), 1),
            },
            [EYE],
        )

    # ----- running -----
    @api.on('tick')
    def tick(n):
        if lines['dirty']:
            work_out()
        if n % 4 == 0:
            run_lines()
        for i, k in enumerate(list(known('hoppers'))):
            p = at(k)
            if n % BEAT == i % BEAT and loaded(p[0], p[2]):
                if name(p) != HOPPER:
                    known('hoppers').pop(k, None)
                else:
                    run_hopper(p)

    @api.on('block_change')
    def changed(e):
        k = key((e['x'], e['y'], e['z']))
        was, now = e['from'], e['to']
        if now in BELTS:
            if known('belts').get(k) != e['meta']:
                known('belts')[k] = e['meta']
                lines['dirty'] = True
        elif was in BELTS:
            known('belts').pop(k, None)
            lines['dirty'] = True
        if now == HOPPER:
            known('hoppers')[k] = 1
        elif was == HOPPER:
            known('hoppers').pop(k, None)

    @api.on('world_start')
    def start():
        lines['dirty'] = True

    @api.on('box_open')
    def opened(e):
        p = (e['x'], e['y'], e['z'])
        if name(p) == SORTER:
            api.boxes.note(p, text='What\'s on the left goes left, what\'s on the right goes right, the rest straight on')
        elif name(p) == EYE:
            api.boxes.note(p, text='What to look for. Empty: anything')
