"""The piston: with a 1 on its wire it pushes what's in front of it a block along, up to eight in a row, and without one it
draws the nearest back again. One that's put on a floor pushes up, and lifts whoever stands there.
"""

import looks

FACING = ((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0))
MOST = 8


def setup(api, board, wires, loaded):
    room = api._host.room
    names = lambda n: f'machines:{n}'
    W = lambda: room.world
    name = lambda p: W().block_name(*p)
    key = lambda p: ','.join(map(str, p))
    KINDS = [names(n) for n in ('piston', 'piston_out', 'piston_up', 'piston_up_out')]
    HEADS = {names('piston_head'), names('piston_head_up')}

    def known():
        return api.data.setdefault('pistons', {})

    def way(p):
        return (0, 1, 0) if '_up' in name(p) else FACING[W().get_meta(*p) & 3]

    step = lambda p, d, k=1: (p[0] + d[0] * k, p[1] + d[1] * k, p[2] + d[2] * k)

    def free(p):
        b = W().reg.blocks[W().get_block(*p)]
        return b.id == 0 or b.liquid or b.cross and not b.extra.get('crop')

    def heavy(p):
        """What it can't move: bedrock, anything with things in it, a machine at work, a door."""
        b = W().reg.blocks[W().get_block(*p)]
        e = b.extra
        return W().locked(p) or b.hardness < 0 or e.get('container') or e.get('only') or e.get('toggle') or e.get('sleep') or b.name in HEADS or b.name.endswith('_out') or not (p[1] < 127)

    def shift(cells, d):
        """Move these blocks a step that way, the farthest first, with whoever and whatever is there."""
        w = W()
        for c in cells:
            q = step(c, d)
            b, m = w.get_block(*c), w.get_meta(*c)
            w.set_block(*c, 0)
            w.set_block(*q, b, m)
        push([step(c, d) for c in cells], d)

    def push(cells, d):
        for x, y, z in cells:
            for q in room.players.values():
                a = q.pos
                if x - 0.3 < a[0] < x + 1.3 and z - 0.3 < a[2] < z + 1.3 and y - 1.8 < a[1] < y + 1:
                    api.net.send('shoved', list(d), to=q.id)
            for o in list(room.drops.all.values()):
                if x <= o['p'][0] < x + 1 and z <= o['p'][2] < z + 1 and y <= o['p'][1] < y + 1:
                    for k in range(3):
                        o['p'][k] += d[k]
                    room.drops.moved[o['id']] = o

    def out(p):
        d, w = way(p), W()
        line, q = [], step(p, d)
        while not free(q):
            if heavy(q) or len(line) >= MOST:
                return False
            line.append(q)
            q = step(q, d)
        up = '_up' in name(p)
        shift(line[::-1], d)
        m = w.get_meta(*p)
        w.set_block(*step(p, d), w.reg.B[names('piston_head_up' if up else 'piston_head')], m)
        push([step(p, d)], d)
        w.set_block(*p, w.reg.B[names('piston_up_out' if up else 'piston_out')], m)
        api.sound('thud', *p)
        return True

    def back(p):
        d, w = way(p), W()
        up = '_up' in name(p)
        m = w.get_meta(*p)
        w.set_block(*p, w.reg.B[names('piston_up' if up else 'piston')], m)
        head = step(p, d)
        if name(head) in HEADS:
            w.set_block(*head, 0)
        held = step(p, d, 2)
        if not free(held) and not heavy(held):
            shift([held], tuple(-v for v in d))
        api.sound('thud', *p)
        return True

    def use(x, y, z, w):
        p = (x, y, z)
        if wires(p) is None:
            (back if name(p).endswith('_out') else out)(p)
        return True

    B = api.blocks
    for up in (False, True):
        for o in (False, True):
            n = 'piston' + '_up' * up + '_out' * o
            B.define(
                n,
                display='Piston (wire 1 pushes, 0 draws back)',
                hardness=1.5,
                facing=True,
                shape='model',
                solid=True,
                pliers=False,
                on_use=use,
                connects=['left', 'right', 'back', 'down'],
                upright=None if up or o else names('piston_up'),
                drops=None if n == 'piston' else 'piston',
                **looks.piston(up, o),
            )
        B.define('piston_head' + '_up' * up, display='Piston', hardness=1.5, facing=True, shape='model', solid=True, listed=False, drops='piston', **looks.piston_head(up))
    api.recipes.add(('piston', 1), ['www', 'srs', 'sis'], {'w': 'planks', 's': 'cobblestone', 'r': 'iron_rod', 'i': 'iron_plate'})
    if board:
        port = [(('left', 'right', 'back', 'down'), 'in', 'a')]
        board.cat.add('machines:piston', {'kind': 'sink', 'display': 'Piston (1 pushes)', 'ports': port, 'in_chips': False}, KINDS)

    busy = [False]

    @api.on('tick')
    def tick(n):
        if n % 2:
            return
        for k in list(known()):
            p = tuple(map(int, k.split(',')))
            if not loaded(p[0], p[2]):
                continue
            nm = name(p)
            if nm not in KINDS:
                known().pop(k, None)
                continue
            v = wires(p)
            if v is None:
                continue
            is_out = nm.endswith('_out')
            if bool(v) != is_out:
                (out if v else back)(p)

    @api.on('block_change')
    def changed(e):
        p = (e['x'], e['y'], e['z'])
        if e['to'] in KINDS:
            known()[key(p)] = 1
            return
        if busy[0] or e['cause'] != 'player':
            return
        # one half was broken: the other goes too
        busy[0] = True
        try:
            if e['from'] in KINDS and e['from'].endswith('_out'):
                for d in (*FACING, (0, 1, 0)):
                    q = step(p, d)
                    if name(q) in HEADS and ('_up' in e['from']) == (d[1] == 1):
                        W().set_block(*q, 0)
            elif e['from'] in HEADS:
                for d in (*FACING, (0, 1, 0)):
                    q = step(p, d, -1)
                    if name(q).endswith('_out') and name(q) in KINDS and way(q) == d:
                        W().set_block(*q, 0)
        finally:
            busy[0] = False
