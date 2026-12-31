"""More work for two: the forge, the deep shaft, keys that are turned together, and the big fish.

  the forge   one works the bellows, the other hammers while the iron is hot: steel from less coal, and worn tools as new
  the winch   one hangs on the rope in the shaft, the other turns the crank
  the keys    a key switch is only a 1 while somebody holds it, so two of them far apart take two people
  big fish    now and then one bites that takes a second person with a net, or a long fight alone
"""

import math
import random

import looks

GOOD = (55, 95)  # how hot the iron has to be to hammer it, out of 100
BLOW, COOL, STRIKE = 9, 0.15, 5  # heat: a push of the bellows, lost in a tick, taken by a blow
SHAFT = 60  # blocks of rope


def setup(api, say, by):
    room = api._host.room
    circuits = api._host.mods.get('circuits')
    board = circuits.circuits if circuits else None
    W = lambda: room.world
    names = lambda n: f'together:{n}'
    name = lambda p: W().block_name(*p)
    key = lambda p: ','.join(map(str, p))
    at = lambda k: tuple(map(int, k.split(',')))
    loaded = lambda p: (p[0] >> 4, p[2] >> 4) in W().chunks
    B, R = api.blocks, api.recipes.add
    AROUND = [(1, 0), (-1, 0), (0, 1), (0, -1)]

    def swap(p, n):
        if name(p) != names(n):
            W().set_block(*p, W().reg.B[names(n)], W().get_meta(*p))

    # ===================== the forge =====================
    FORGES = [names(n) for n in ('forge', 'forge_warm', 'forge_hot')]

    def forges():
        """What's in each: {'heat', 'piece': {'item', 'count', 'dur'}, 'blows', 'who': [the last to blow, the last to strike]}"""
        return api.data.setdefault('forges', {})

    def forge(p):
        return forges().setdefault(key(p), {'heat': 0, 'piece': None, 'blows': 0, 'who': [None, None]})

    def mendable(item):
        """Metal tools, which come out as new."""
        return any(item.startswith(m) for m in ('iron_', 'steel_', 'bronze_', 'copper_')) and bool(W().reg.items[item].get('tool'))

    def needs(piece):
        return 6 if mendable(piece['item']) else 4 + 2 * piece['count']

    def show(f):
        h = int(f['heat'])
        word = 'too cold' if h < GOOD[0] else 'too hot' if h > GOOD[1] else 'right for the hammer'
        return f'Heat {h}: {word}. Hammered {int(f["blows"] / needs(f["piece"]) * 100)}%' if f['piece'] else f'Heat {h}. Nothing in the fire'

    @api.net.on('forge')
    def put_in(data, player):
        """What was in their hand goes in the fire (their browser has taken it)."""
        p, item = tuple(map(int, data['at'])), str(data['item'])
        n = max(1, min(4, int(data.get('count', 1))))
        coal = bool(data.get('coal'))
        keep = {'dur': data['dur']} if isinstance(data.get('dur'), (int, float)) else {}
        ok = name(p) in FORGES and by(player.id, p, 7) and item in W().reg.items and (item == 'iron_ingot' or mendable(item))
        if not ok or forge(p)['piece'] or not coal:
            room.drops.put(item, n, player.pos, keep=keep)
            if coal:
                room.drops.put('coal', 1, player.pos)
            say(player.id, 'There\'s something in the fire already' if ok and forge(p)['piece'] else 'The forge needs a piece of coal too')
            return
        forge(p).update(piece={'item': item, 'count': 1 if keep or mendable(item) else n, **keep}, blows=0)
        say(player.id, 'Work the bellows until it\'s hot, and then hammer it')

    @api.net.on('strike')
    def strike(data, player):
        p = tuple(map(int, data['at']))
        if name(p) not in FORGES or not by(player.id, p, 7):
            return
        f = forge(p)
        if not f['piece']:
            say(player.id, 'Put iron ingots or a worn metal tool in the fire first')
            return
        if W().tick_count - f.get('struck', 0) < 8:
            return
        f['struck'] = W().tick_count
        api.sound('clang', *p)
        f['who'][1] = player.id
        if f['heat'] > GOOD[1]:
            f['blows'] = max(0, f['blows'] - 1)
        elif f['heat'] >= GOOD[0]:
            f['blows'] += 1
        f['heat'] = max(0, f['heat'] - STRIKE)
        if f['blows'] < needs(f['piece']):
            say(player.id, show(f))
            if f['who'][0] not in (None, player.id):
                say(f['who'][0], show(f))
            return
        piece = f['piece']
        out = piece['item'] if mendable(piece['item']) else 'steel_ingot'
        room.drops.put(out, piece['count'], (p[0] + 0.5, p[1] + 1.1, p[2] + 0.5))
        f.update(piece=None, blows=0)
        say(player.id, 'As good as new' if out == piece['item'] else f'{piece["count"]} steel')

    def blow(x, y, z, w):
        who, now = api.actor(), W().tick_count
        near = [(x + a, y, z + b) for a, b in AROUND if name((x + a, y, z + b)) in FORGES]
        if not near:
            say(who.id, 'Bellows have to stand beside a forge')
            return True
        f = forge(near[0])
        if now - f.get('blown', 0) < 9:
            return True
        f['blown'] = now
        f['who'][0] = who.id
        f['heat'] = min(120, f['heat'] + BLOW)
        api.sound('whoosh', x, y, z)
        swap((x, y, z), 'bellows_in' if name((x, y, z)) == names('bellows') else 'bellows')
        say(who.id, show(f))
        return True

    def look_forge(x, y, z, w):
        f = forge((x, y, z))
        say(api.actor().id, show(f) if f['piece'] else 'Right-click it with iron ingots or a worn metal tool. It takes a piece of coal')
        return True

    for i, n in enumerate(('forge', 'forge_warm', 'forge_hot')):
        B.define(n, display='Forge (makes steel, mends metal tools)', hardness=2.5, tool='pickaxe', facing=True, shape='model', solid=True, light=(0, 6, 12)[i], on_use=look_forge, drops='forge' if i else None, **looks.forge(i))
    for i, n in enumerate(('bellows', 'bellows_in')):
        B.define(n, display='Bellows (beside a forge)', hardness=1, tool='axe', facing=True, shape='model', solid=True, on_use=blow, drops='bellows' if i else None, **looks.bellows(i))
    api.items.define('hammer', display='Hammer (for the forge)', stack=1, icon=looks.HAMMER_ICON)
    R(('forge', 1), ['b b', 'bcb', 'bbb'], {'b': 'bricks', 'c': 'coal'})
    R(('bellows', 1), ['ppp', 'fff', 'ppi'], {'p': 'planks', 'f': 'plant_fiber', 'i': 'iron_rod'})
    R(('hammer', 1), ['iii', 'isi', ' s '], {'i': 'iron_ingot', 's': 'stick'})

    # ===================== the winch =====================
    hung = {}  # winch -> who hangs on it
    turning = {}  # winch -> (which way: 1 up, -1 down; until which tick; whether by the one who hangs there)

    def winches():
        return api.data.setdefault('winches', {})

    def hole(p):
        """The column its rope hangs in: the one in front of it."""
        dx, dz = ((0, -1), (1, 0), (0, 1), (-1, 0))[W().get_meta(*p) & 3]
        return p[0] + dx, p[2] + dz

    def bottom(p):
        """How much rope reaches the ground of the shaft."""
        x, z = hole(p)
        for k in range(1, SHAFT):
            b = W().reg.blocks[W().get_block(x, p[1] - k, z)]
            if p[1] - k <= 0 or W().reg.solid[b.id]:
                return k - 1
        return SHAFT

    def tell(p, to=None):
        k = key(p)
        x, z = hole(p)
        w = winches().get(k)
        api.net.send('winch', {'id': k, 'len': w and round(w['len'], 3), 'top': [x + 0.5, p[1], z + 0.5], 'who': hung.get(k), 'go': turning.get(k, (0,))[0], 'dir': W().get_meta(*p) & 3}, to=to)

    @api.net.on('winch')
    def winch(data, player):
        """{'at', 'op': 'turn', 'way'} by the crank, {'op': 'hang'} on the rope, {'op': 'climb', 'way'} by the one who hangs, {'op': 'off'}."""
        p, op = tuple(map(int, data['at'])), data.get('op')
        k = key(p)
        if name(p) != names('winch') or k not in winches():
            return
        way = 1 if data.get('way') == 1 else -1
        now = W().tick_count
        if op == 'turn' and by(player.id, p, 6) and hung.get(k) != player.id:
            if turning.get(k, (0,))[0] == 0 or turning[k][1] - now < 1:
                api.sound('creak', *p)
            turning[k] = (way, now + 9, False)
        elif op == 'hang' and k not in hung and player.id not in hung.values():
            x, z = hole(p)
            y = p[1] - winches()[k]['len']
            if math.dist((player.pos[0], player.pos[2]), (x + 0.5, z + 0.5)) < 5 and y - 3 < player.pos[1] < p[1] + 3:
                hung[k] = player.id
                # the rope comes to them
                winches()[k]['len'] = max(0, min(bottom(p), p[1] - player.pos[1]))
                say(player.id, 'Somebody turns the crank and you go down. Alone: S down, W up. Shift lets go')
        elif op == 'climb' and hung.get(k) == player.id and not (k in turning and not turning[k][2]):
            turning[k] = (way, now + 5, True)
        elif op == 'off' and hung.get(k) == player.id:
            hung.pop(k)
            if winches()[k]['len'] < 0.6:
                api.net.send('stand', [p[0] + 0.5, p[1] + 1.05, p[2] + 0.5], to=player)
        tell(p)

    def run_winches(n):
        for k in list(turning):
            way, until, alone = turning[k]
            p = at(k)
            w = winches().get(k)
            if not w or n > until:
                turning.pop(k)
                if w:
                    tell(p)
                continue
            speed = (0.6 if way > 0 else 1.6) if alone else 3.2
            w['len'] = max(0, min(bottom(p), w['len'] - way * speed / 20))
            room.dirty = True
            if n % 3 == 0:
                tell(p)
            if n % 24 == 0:
                api.sound('creak', *p)

    def crank_help(x, y, z, w):
        return True

    B.define('winch', display='Winch (its rope hangs down the shaft in front of it)', hardness=1.5, tool='axe', facing=True, shape='model', solid=True, on_use=crank_help, **looks.WINCH)
    B.define('winch_arm', display='Winch', shape='model', facing=True, listed=False, drops='planks', **looks.ARM)
    B.define('rope_piece', display='Rope', shape='model', listed=False, drops='plant_fiber', **looks.ROPE)
    B.define('rope_loop', display='Rope', shape='model', listed=False, drops='plant_fiber', **looks.LOOP)
    R(('winch', 1), ['prp', 'fff', 'p p'], {'p': 'planks', 'r': 'iron_rod', 'f': 'plant_fiber'})

    # ===================== keys, and a gate that needs a wire =====================
    keys = {}  # a key switch -> (who turns it, until which tick)
    GATES = {names('strong_gate'), names('strong_gate_open')}

    def turn_key(x, y, z, w):
        who, p = api.actor(), (x, y, z)
        for q in [q for q, (pid, _) in keys.items() if pid == who.id and q != p]:
            keys.pop(q)  # nobody holds two
            swap(q, 'key_switch')
        if p not in keys:
            api.sound('click', *p)
        keys[p] = (who.id, W().tick_count + 12)
        swap(p, 'key_switch_on')
        return True

    for on in (False, True):
        B.define(
            'key_switch_on' if on else 'key_switch',
            display='Key switch (1 while you hold right-click)',
            hardness=1,
            facing=True,
            shape='model',
            connects=['left', 'right', 'back', 'down'],
            pliers=False,
            on_use=turn_key,
            drops='key_switch' if on else None,
            **looks.key_switch(on),
        )
    for o in (False, True):
        B.define(
            'strong_gate_open' if o else 'strong_gate',
            display='Strong gate (wire 1 opens it, and those joined to it)',
            hardness=12,
            tool='pickaxe',
            facing=True,
            shape='model',
            solid=not o,
            connects=['left', 'right', 'up', 'down', 'back', 'front'],
            pliers=False,
            drops='strong_gate' if o else None,
            **looks.gate(o),
        )
    R(('key_switch', 1), [' r ', 'iwi', ' i '], {'r': 'iron_rod', 'i': 'iron_plate', 'w': 'iron_wire'})
    R(('strong_gate', 2), ['rrr', 'pwp', 'rrr'], {'r': 'iron_rod', 'p': 'steel_ingot', 'w': 'iron_wire'})
    if board:
        cat = board.cat
        cat.add(
            'together:key_switch',
            {
                'kind': 'src',
                'display': 'Key switch (1 while somebody holds it)',
                'ports': [(('left', 'right', 'back', 'down'), 'out', 'y')],
                'in_chips': False,
                'read': lambda b, c: (int(tuple(c['pos']) in keys), 1),
            },
            [names('key_switch'), names('key_switch_on')],
        )
        cat.variants.pop('together:key_switch', None)
        cat.add(
            'together:strong_gate',
            {'kind': 'sink', 'display': 'Strong gate (1 opens it)', 'ports': [(('left', 'right', 'back', 'front', 'up', 'down'), 'in', 'a')], 'in_chips': False},
            list(GATES),
        )
        cat.variants.pop('together:strong_gate', None)

    def gates():
        return api.data.setdefault('gates', {})

    def run_gates():
        done = set()
        for k in list(gates()):
            p = at(k)
            if p in done or not loaded(p):
                continue
            if name(p) not in GATES:
                gates().pop(k)
                continue
            group, todo = {p}, [p]
            while todo and len(group) < 64:
                x, y, z = todo.pop()
                for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    q = (x + d[0], y + d[1], z + d[2])
                    if q not in group and name(q) in GATES:
                        group.add(q)
                        todo.append(q)
            done |= group
            told = [board.wire_at(q) for q in group] if board else []
            opened = any(told)
            if not opened and any(g in group for q in room.players.values() for g in [tuple(map(math.floor, (q.pos[0], q.pos[1] + h, q.pos[2]))) for h in (0.1, 1.1)]):
                continue  # not on somebody who's standing in it
            want = 'strong_gate_open' if opened else 'strong_gate'
            if any(name(q) != names(want) for q in group):
                api.sound('thud', *p)
                for q in group:
                    swap(q, want)

    # ===================== the big fish =====================
    fights = {}  # who has it on the line -> {'at', 'in': how far in, 'slack', 'pulls', 'turn'}
    FULL = 12

    @api.net.on('fish')
    def fish(data, player):
        op = data.get('op')
        f = fights.get(player.id)
        if op == 'bite':
            fights[player.id] = {'at': [float(v) for v in data['at']], 'in': 0, 'slack': 0, 'pulls': False, 'turn': W().tick_count + 40, 'last': 0}
            say(player.id, 'It\'s huge! Somebody with a landing net can help. Alone: right-click to reel, and stop when it pulls')
            for q in room.players.values():
                if q.id != player.id and math.dist(q.pos, player.pos) < 40:
                    say(q.id, f'{player.name} has a big fish on the line. Right-click beside them with a landing net')
        elif op == 'lost':
            fights.pop(player.id, None)
        elif op == 'reel' and f:
            now = W().tick_count
            if now - f['last'] < 10:
                return
            f['last'] = now
            if f['pulls']:
                f['slack'] += 1
                if f['slack'] >= 3:
                    end(player.id)
                    say(player.id, 'The line snapped')
                else:
                    say(player.id, 'Careful, the line nearly snapped. Wait until it stops pulling')
                return
            f['in'] += 1
            if f['in'] >= FULL:
                land(player.id, player)
            else:
                say(player.id, f'Reeling it in: {int(f["in"] / FULL * 100)}%')

    def end(pid):
        fights.pop(pid, None)
        api.net.send('fish_off', to=pid)

    def land(pid, catcher):
        end(pid)
        room.drops.put(names('big_fish'), 1, (catcher.pos[0], catcher.pos[1] + 0.5, catcher.pos[2]))
        for q in {pid, catcher.id}:
            say(q, 'You landed it!')

    @api.net.on('net')
    def scoop(data, player):
        for pid in list(fights):
            q = room.players.get(pid)
            if q and pid != player.id and math.dist(q.pos, player.pos) < 6:
                land(pid, player)
                return
        say(player.id, 'For a big fish on somebody else\'s line: stand beside them and right-click')

    api.items.define('landing_net', display='Landing net', stack=1, icon=looks.NET_ICON)
    api.items.define('big_fish', display='Big fish (cut it up)', stack=4, icon=looks.FISH_ICON)
    R(('landing_net', 1), [' ff', ' ff', 's  '], {'f': 'plant_fiber', 's': 'stick'})
    R(('raw_fish', 6), shapeless=['big_fish'])

    # ===================== all of it =====================
    @api.on('tick')
    def tick(n):
        run_winches(n)
        for p, (pid, until) in list(keys.items()):
            if n > until or not by(pid, p, 7):
                keys.pop(p)
                if name(p) == names('key_switch_on'):
                    swap(p, 'key_switch')
        if n % 4 == 0:
            run_gates()
        for pid, f in list(fights.items()):
            if n >= f['turn']:
                f['pulls'] = not f['pulls']
                f['turn'] = n + random.randint(30, 60)
                say(pid, 'It pulls! Wait' if f['pulls'] else 'Now reel')
        if n % 5 == 0:
            for k, f in list(forges().items()):
                p = at(k)
                if not loaded(p):
                    continue
                if name(p) not in FORGES:
                    forges().pop(k)
                    continue
                f['heat'] = max(0, f['heat'] - COOL * 5)
                swap(p, 'forge_hot' if f['heat'] >= GOOD[0] else 'forge_warm' if f['heat'] > 15 else 'forge')

    @api.on('block_change')
    def changed(e):
        p = (e['x'], e['y'], e['z'])
        k = key(p)
        if e['to'] == names('winch'):
            winches().setdefault(k, {'len': 0})
            tell(p)
        elif e['from'] == names('winch'):
            winches().pop(k, None)
            turning.pop(k, None)
            hung.pop(k, None)
            api.net.send('winch', {'id': k, 'len': None})
        if e['to'] in GATES:
            gates()[k] = 1
        if e['from'] in FORGES and e['to'] not in FORGES:
            f = forges().pop(k, None)
            if f and f['piece']:
                s = f['piece']
                room.drops.put(s['item'], s['count'], (p[0] + 0.5, p[1] + 0.5, p[2] + 0.5), keep={a: b for a, b in s.items() if a not in ('item', 'count')})
        if e['from'] in (names('key_switch'), names('key_switch_on')) and not e['to'].startswith(names('key_switch')):
            keys.pop(p, None)

    @api.on('player_leave')
    def left(player):
        for k in [k for k, w in hung.items() if w == player.id]:
            hung.pop(k)
        fights.pop(player.id, None)

    @api.on('world_start')
    def start():
        for d in (hung, turning, keys, fights):
            d.clear()

    def hello(player):
        for k in winches():
            if loaded(at(k)):
                tell(at(k), to=player)

    return hello
