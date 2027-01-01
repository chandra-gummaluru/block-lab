"""Work for two people. Each of these can be done alone too, only slower.

  the long saw    a log on a trestle, and somebody at each end: they pull in turn, and it jams when they don't
  heavy things    a boulder, or a crate with everything in it: two lift it (G), one can only shove it along

The forge, the winch, the key switches and the big fish are in jobs.py.
"""

import math

import jobs
import looks

FAR = 3.6  # blocks: how near to a heavy thing they have to be to take hold of it
APART = 6  # and how far apart the two who carry it can be


def setup(api):
    room = api._host.room
    W = lambda: room.world
    names = lambda n: f'together:{n}'
    name = lambda p: W().block_name(*p)
    key = lambda p: ','.join(map(str, p))

    def say(pid, text):
        p = room.players.get(pid)
        if p:
            p.send({'t': 'toast', 'message': text})

    def by(pid, p, far=FAR):
        """Whether that player is near this place."""
        q = room.players.get(pid)
        return bool(q) and not q.down and math.dist(q.pos, (p[0] + 0.5, p[1], p[2] + 0.5)) < far

    # ===================== the long saw =====================
    PULLS = 10
    SAWS = (names('saw_a'), names('saw_b'))

    def planks_of(log):
        """What this log is sawn into."""
        for r in W().reg.recipes:
            if r.get('shapeless') == [log]:
                return r['out'][0]

    def pull(x, y, z, w):
        p, who = (x, y, z), api.actor()
        s = api.data.setdefault('saws', {}).get(key(p))
        if not who or not s:
            return True
        now, last = W().tick_count, s.get('last')
        gone = now - last[1] if last else 99
        two = bool(last) and last[0] != who.id
        if last and not two and gone < 20:
            return True  # (holding the button down isn't pulling)
        if two and gone < 5:
            s['done'] = max(0, s['done'] - 1)
            for pid in (who.id, last[0]):
                say(pid, 'It jams. One pulls, then the other')
        else:
            s['done'] += 1 if two and gone <= 40 else 0.4
            s['two'] = s.get('two', 0) + two
        s['last'] = [who.id, now]
        api.sound('saw', *p)
        a = SAWS[name(p) == SAWS[0]]
        W().set_block(*p, W().reg.B[a], W().get_meta(*p))
        if s['done'] < PULLS:
            text = f'Sawing: {int(s["done"] / PULLS * 100)}%'
            say(who.id, text if two or not last else f'{text}. It goes faster with somebody at the other end')
            if two:
                say(last[0], f'{text}. Your turn')
            return True
        api.data['saws'].pop(key(p))
        W().set_block(*p, W().reg.B[names('saw')], W().get_meta(*p))
        room.drops.put(planks_of(s['log']), 10, (x + 0.5, y + 1, z + 0.5))
        return True

    @api.net.on('log')
    def log(data, player):
        """A log goes on the trestle (their browser has taken it out of their hand)."""
        p, item = tuple(map(int, data['at'])), str(data['log'])
        if name(p) != names('saw') or not planks_of(item) or not by(player.id, p, 7):
            room.drops.put(item, 1, player.pos)
            return
        api.data.setdefault('saws', {})[key(p)] = {'log': item, 'done': 0}
        W().set_block(*p, W().reg.B[SAWS[0]], W().get_meta(*p))
        say(player.id, 'Right-click to pull. Somebody at the other end pulls next')

    @api.on('block_change')
    def changed(e):
        if e['from'] in SAWS and e['to'] not in SAWS and not e['to'].startswith(names('saw')):
            s = api.data.get('saws', {}).pop(key((e['x'], e['y'], e['z'])), None)
            if s:
                room.drops.put(s['log'], 1, (e['x'] + 0.5, e['y'] + 0.5, e['z'] + 0.5))

    B, R = api.blocks, api.recipes.add
    B.define(
        'saw',
        display='Long saw (put a log on it; two people pull)',
        hardness=1,
        tool='axe',
        facing=True,
        shape='model',
        solid=True,
        on_use=lambda x, y, z, w: say(api.actor().id, 'Put a log on it: right-click it with a log in your hand') or True,
        **looks.saw(None),
    )
    for k, n in enumerate(('saw_a', 'saw_b')):
        B.define(n, display='Long saw', hardness=1, tool='axe', facing=True, shape='model', solid=True, on_use=pull, drops='saw', **looks.saw(k))
    R(('saw', 1), ['s s', 'iii', 'p p'], {'s': 'stick', 'i': 'iron_plate', 'p': 'planks'})

    # ===================== heavy things =====================
    HEAVY = {names('boulder'): 'a boulder', names('heavy_crate'): 'a heavy crate'}
    waiting = {}  # position -> (player, tick): somebody has a hold of it and waits for a second

    def loads():
        """What's being carried: {id: {'block', 'meta', 'slots', 'who': [a, b], 'at'}}"""
        return api.data.setdefault('loads', {})

    def free(p):
        b = W().reg.blocks[W().get_block(*p)]
        return b.id == 0 or b.liquid or b.cross

    def stands(p):
        return free(p) and W().reg.solid[W().get_block(p[0], p[1] - 1, p[2])]

    def somewhere(at):
        """The nearest place to here where it can stand."""
        x, y, z = map(math.floor, at)
        for dx in (-1, 1):
            for dz in (-1, 1):
                W().chunk((x + dx) >> 4, (z + dz) >> 4)
        spots = [(x + dx, y + dy, z + dz) for dy in (0, -1, 1, -2, 2, -3) for dx in (0, -1, 1) for dz in (0, -1, 1)]
        spots.sort(key=lambda p: math.dist((p[0] + 0.5, p[1], p[2] + 0.5), at))
        return next((p for p in spots if stands(p)), None)

    def take_up(p):
        """Out of the world, with what's in it."""
        slots = W().boxes.pop(key(p), None)
        load = {'block': name(p), 'meta': W().get_meta(*p), 'slots': slots}
        W().set_block(*p, 0)
        return load

    def set_down(load, p):
        W().set_block(*p, W().reg.B[load['block']], load['meta'])
        if load.get('slots'):
            room.set_box(p, slots=load['slots'])
        api.sound('thud', *p)

    def tell(i, to=None):
        m = loads().get(i)
        api.net.send('load', {'id': i, 'block': m and m['block'], 'who': m['who'] if m else []}, to=to)

    def middle(m):
        a, b = (room.players[i].pos for i in m['who'])
        return [(u + v) / 2 for u, v in zip(a, b)]

    def put_down(i):
        m = loads()[i]
        p = somewhere(m['at'])
        if not p:
            for pid in m['who']:
                say(pid, 'There\'s no room for it here')
            return False
        del loads()[i]
        set_down(m, p)
        tell(i)
        return True

    @api.net.on('grab')
    def grab(data, player):
        for i, m in list(loads().items()):
            if player.id in m['who']:
                put_down(i)
                return
        at = data.get('at')
        if not isinstance(at, list) or len(at) != 3:
            return
        p = tuple(map(int, at))
        n = name(p)
        if n not in HEAVY:
            say(player.id, 'That isn\'t something you lift')
            return
        if W().locked(p):
            say(player.id, 'It\'s fixed in place')
            return
        if not by(player.id, p) or any(q.box == p for q in room.players.values()):
            return
        first = waiting.pop(p, None)
        if first and first[0] != player.id and by(first[0], p) and W().tick_count - first[1] < 15 * 20:
            i = str(max([0, *map(int, loads())]) + 1)
            loads()[i] = {**take_up(p), 'who': [first[0], player.id], 'at': [p[0] + 0.5, p[1], p[2] + 0.5]}
            for pid in loads()[i]['who']:
                say(pid, 'Walk together. G puts it down')
            tell(i)
            return
        if first and first[0] == player.id:
            waiting[p] = first
            shove(p, player, first)
            return
        waiting[p] = (player.id, W().tick_count)
        say(player.id, f'You have hold of {HEAVY[n]}. Somebody else has to take the other side (G), or press G again to shove it')
        for q in room.players.values():
            if q.id != player.id and by(q.id, p, 16):
                say(q.id, f'{player.name} needs a hand with {HEAVY[n]}: look at it and press G')

    def shove(p, player, first):
        """One person alone: a block at a time, away from them."""
        now = W().tick_count
        if now - first[1] < 25:
            return
        dx, dz = p[0] + 0.5 - player.pos[0], p[2] + 0.5 - player.pos[2]
        q = (p[0] + (1 if dx > 0 else -1), p[1], p[2]) if abs(dx) > abs(dz) else (p[0], p[1], p[2] + (1 if dz > 0 else -1))
        if not free(q):
            say(player.id, 'Something\'s in the way')
            return
        while q[1] > 1 and free((q[0], q[1] - 1, q[2])):
            q = (q[0], q[1] - 1, q[2])
        waiting.pop(p, None)
        set_down(take_up(p), q)
        waiting[q] = (player.id, now)

    @api.on('tick')
    def tick(n):
        if n % 4:
            return
        for i, m in list(loads().items()):
            here = [room.players.get(w) for w in m['who']]
            if all(here) and not any(q.down for q in here):
                m['at'] = middle(m)
                if math.dist(*(q.pos for q in here)) < APART:
                    continue
                for q in here:
                    say(q.id, 'You let go of it. Stay close together')
            if not put_down(i) and not all(here):
                # nobody has it any more: it goes where it can
                m['at'][1] = W().top_at(math.floor(m['at'][0]), math.floor(m['at'][2])) + 1
        for p, (pid, since) in list(waiting.items()):
            if n - since > 15 * 20 or not by(pid, p, 6):
                waiting.pop(p, None)

    @api.on('world_start')
    def start():
        # what was being carried when the world was closed
        for m in list(loads().values()):
            p = somewhere(m['at'])
            if p:
                set_down(m, p)
        loads().clear()

    more = jobs.setup(api, say, by)

    @api.net.on('hello')
    def hello(data, player):
        more(player)
        for i in loads():
            tell(i, to=player)

    B.define(
        'boulder',
        display='Boulder',
        hardness=9,
        tool='pickaxe',
        shape='model',
        solid=True,
        drops=[('cobblestone', 6)],
        listed=True,
        on_use=lambda x, y, z, w: say(api.actor().id, 'It\'s too heavy for one. Press G, and have somebody press G at the other side') or True,
        **looks.BOULDER,
    )
    B.define('heavy_crate', display='Heavy crate (two people can carry it full: G)', hardness=2, tool='axe', container=36, facing=True, texture=looks.CRATE)
    R(('boulder', 1), ['sss', 'sss', 'sss'], {'s': 'stone'})
    R(('heavy_crate', 1), ['ipi', 'p p', 'ipi'], {'i': 'iron_plate', 'p': 'planks'})
