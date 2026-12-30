"""The Outpost: the survival story CSC258's labs are set in.

Your plane came down in a remote valley. Each lab automates one part of the outpost so it looks after itself: Lab 1
the beacon, Lab 2 the water. (Later labs add the weather station, heating, SOS, fishing and the drone.)

Time: one sol is a whole day and night. Sols follow real time (by default 20 minutes each), counted from the start
date staff set with /outpost start, so the outpost keeps using water while nobody is online. When a world opens
again, the sols that passed are caught up. The sun has its own time, saved with the world: it never jumps to match.

Devices are circuit parts (see circuits): sensors are sources that put a value on any wire touching them;
the pump, valves and lights read any wire touching them.
"""

import math
import time
from fabricator import setup_fabricator, STARTING
from devices import setup_devices
from computer import setup_computer
from irrigation import setup_irrigation
from recipes import setup_recipes
from sensors import models as sensor_models
import plumbing as pl
from datetime import datetime
from blocklab import kit, seasons
import appliances

SOL_SECONDS = 1200
CUP = 1
BUCKET = 8  # cups
TANK = 8 * BUCKET  # what one block of a tank holds
RATION_WATER_SOLS = 1296  # the plane's water lasts until Lab 2 is due
RATION_FOOD_SOLS = 3816  # and its food until Lab 4 is due
FILTER_CUPS_PER_SOL = 2
CLOG_AT = 100
PUMP_CUPS_PER_SECOND = 2  # from the rain barrel


def setup(api):
    host = api._host
    board = host.mods['circuits'].circuits
    cat, tx = board.cat, board.textures
    room = host.room

    def S():
        s = api.data
        s.setdefault('epoch', time.time())
        s.setdefault('people', 3)
        s.setdefault('water', {})  # cell of a tank -> cups in it
        # 'house' and 'green' -> [x0, y0, z0, x1, y1, z1]: whatever's in there works on that place
        s.setdefault('places', {})
        s.setdefault('grit', 0)
        s.setdefault('mudUntil', 0.0)
        s.setdefault('lakeCups', 0.0)
        s.setdefault('forced', {})  # staff overrides: name -> value, for demos
        s.setdefault('lastSol', None)
        s.setdefault('log', [])
        # what the plane carried: in a chest by the Fabricator, from the first time it's opened
        if room.story and not s.get('unpacked'):
            s.setdefault('materials', {m: n * s['people'] for m, n in STARTING.items()})
        return s

    # ===================== time and weather =====================
    def sol_now():
        """The current sol as a number: 1.0 at the start date, 1.5 half way through the first sol."""
        return 1 + (time.time() - S()['epoch']) / SOL_SECONDS

    def outdoor_temp(sol=None):
        """Notches: colder in winter, at night and in rain or snow. Always -15 to 15."""
        if sol is None and 'otemp' in S()['forced']:
            return S()['forced']['otemp']
        phase = room.day_time if sol is None else sol % 1
        sol = sol_now() if sol is None else sol
        # from +9 in the middle of summer to -6 in the middle of winter; where there are no seasons, it gets colder from
        # one to the other over the ten weeks of a course
        now = room.seasons.now
        season = 9 - 15 * min(1.0, sol / 5000) if now is None else 1.5 + 7.5 * seasons.warmth(now)
        day = 5 * math.cos(2 * math.pi * (phase - 0.25))  # warmest at noon (a quarter of the way through)
        wet = (
            -2 if room.weather in ('drizzle', 'rain') else -2 - round(2 * room.force) if room.weather == 'storm' else 0
        )
        return max(-15, min(15, round(season + day + wet)))

    def forced(name, value):
        f = S()['forced']
        return f[name] if name in f else value

    def raining():
        return int(forced('raining', room.weather in ('drizzle', 'rain', 'storm')))

    def frozen():
        return int(forced('frozen', outdoor_temp() < 0))

    if room.story:
        room.cold = lambda: outdoor_temp() < 0  # then it snows, and doesn't rain

    def muddy():
        return int(forced('muddy', room.weather == 'storm' or sol_now() < S()['mudUntil']))

    def clogged():
        return int(forced('clogged', S()['grit'] >= CLOG_AT))

    def place_of(p):
        """Which place a block is in, 'house' or 'green' (the greenhouse), or None out in the open. What a thermometer
        reads and what a heater warms go by where they are.
        """
        for name, (x0, y0, z0, x1, y1, z1) in S()['places'].items():
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and z0 <= p[2] <= z1:
                return name
        return None

    pumping = {}  # pump -> what it's doing, or why it isn't

    def reading(p, words=False):
        """What a tank's pin says: how many whole buckets are in it, with as many bits as its size needs (a full one
        reads all 1s).
        """
        if words:
            return pumping.get(tuple(p), '')
        if p is None:
            return clogged(), 1
        t = tanks.at(p)
        if not t:
            return 0, 3
        width = (tanks.cap(t) // BUCKET - 1).bit_length()
        return min((1 << width) - 1, tanks.level(t) // BUCKET), width

    def tank_in(place):
        """The tank people mean by a place's: the one in there. The house's is what you drink from: with no house
        marked out, the biggest there is.
        """
        ts = [t for t in tanks.all() if t['kind'] == 'tank']
        here = [t for t in ts if any(place_of(c) == place for c in t['cells'])]
        return max(
            here or (ts if place == 'house' and not S()['places'] else []), key=lambda t: len(t['cells']), default=None
        )

    # ===================== blocks =====================
    MODELS = sensor_models(tx)

    def sensor(name, display, width, read, pic='level', listed=None):
        texture, parts = MODELS['level'](appliances.PLACES[name[6:]]) if pic == 'level' else MODELS[pic]
        texture['top'] = kit.portrait(parts, texture)
        api.blocks.define(
            name,
            display=display,
            listed=listed,
            hardness=0.6,
            connects=kit.JOINS['out'],
            facing=True,
            mount=True,
            shape='model',
            texture={**kit.MATERIALS, **texture},
            parts=[kit.FOOT, *parts, *kit.pin('out', [kit.FOOT])],
        )
        cat.add(
            name,
            {
                'kind': 'src',
                'display': display,
                'ports': kit.PORT['out'],
                'in_chips': False,
                'read': lambda b, c: (read(), width),
            },
            [f'outpost:{name}'],
        )

    # Lab 1: the plane's beacon
    for on in (False, True):
        api.blocks.define(
            'beacon_on' if on else 'beacon',
            display='Beacon light (on)' if on else 'Beacon light',
            hardness=0.6,
            connects=kit.JOINS['in'],
            facing=True,
            mount=True,
            drops='beacon' if on else None,
            light=15 if on else 0,
            shape='model',
            solid=True,
            **kit.beacon(on),
        )
    cat.add(
        'beacon',
        {'kind': 'sink', 'display': 'Beacon light', 'ports': kit.PORT['in'], 'in_chips': False},
        ['outpost:beacon', 'outpost:beacon_on'],
    )

    # Lab 2: the water system
    def clean_filter(x, y, z, w):
        S()['grit'] = 0
        p = api.actor()
        if p:
            api.chat('You cleaned the filter by hand. It runs at full speed again.', to=p)
        return True

    pl.define(api, tx, cat, board, reading, clean_filter)

    # Gauges that stood on their own. Tanks, barrels and the filter have their own pins now; these are for circuits
    # built before that.
    def gauge(kind, place=None):
        def read():
            t = tank_in(place) if place else next((t for t in tanks.all() if t['kind'] == kind), None)
            return reading(t['cells'][0])[0] if t else 0

        return read

    sensor('gauge_house', 'House tank level gauge (4 bits)', 4, gauge('tank', 'house'), listed=False)
    sensor('gauge_garden', 'Garden tank level gauge (3 bits)', 3, gauge('tank', 'green'), listed=False)
    sensor('gauge_barrel', 'Rain barrel level gauge (3 bits)', 3, gauge('barrel'), listed=False)
    sensor('sensor_filter', 'Filter gauge', 1, clogged, 'pressure', listed=False)
    sensor('sensor_mud', 'Turbidity sensor', 1, muddy, 'turbidity')
    sensor('sensor_ice', 'Ice sensor', 1, frozen, 'ice')
    sensor('sensor_rain', 'Rain sensor', 1, raining, 'rain')

    for on in (False, True):
        api.blocks.define(
            'warning_on' if on else 'warning',
            display='Lamp (red)',
            listed=False,
            hardness=0.6,
            connects=kit.JOINS['in'],
            facing=True,
            mount=True,
            drops='warning' if on else None,
            light=12 if on else 0,
            shape='model',
            **kit.light(kit.RED, on),
        )
    cat.add(
        'warning',
        {'kind': 'sink', 'display': 'Lamp (red)', 'ports': kit.PORT['in'], 'in_chips': False},
        ['outpost:warning', 'outpost:warning_on'],
    )

    # ===================== running the outpost =====================
    def device_on(fam):
        """Is any device of this kind getting a 1?"""
        s, b = board.sim, board.built
        if not s or not b:
            return False
        return any(any(s.read(n)[0] for n in s.ins[c['part']]) for c in b['comps'] if c['family'] == fam)

    flows = {'text': ''}

    # ----- plumbing -----
    KINDS = {
        'outpost:pipe': ('pipe', pl.ALL, False),
        'outpost:pipe_wet': ('pipe', pl.ALL, False),
        'outpost:filter': ('filter', ('front', 'back'), True),
        'outpost:intake': ('intake', ('front',), True),
        'outpost:pump': ('pump', ('front', 'back'), True),
        'outpost:pump_on': ('pump', ('front', 'back'), True),
    }
    for v in ('valve', 'valve_house', 'valve_garden', 'valve_barrel', 'valve_lake'):
        KINDS[f'outpost:{v}'] = ('valve', ('front', 'back'), True)
        KINDS[f'outpost:{v}_on'] = ('valve_open', ('front', 'back'), True)
    TANK_OF, BASE = {}, {}  # block -> 'tank' or 'barrel'; block -> the same one, empty
    for name, kind in (('tank', 'tank'), ('house_tank', 'tank'), ('garden_tank', 'tank'), ('rain_barrel', 'barrel')):
        for q in range(pl.LEVELS + 1):
            n = f'outpost:{name}' if q == 0 else f'outpost:{name}_{q}'
            KINDS[n] = (kind, ('front',) if kind == 'barrel' else ('front', 'back'), True)
            TANK_OF[n] = kind
            BASE[n] = f'outpost:{name}'

    def tank_cells():
        """Every tank's block: 'x,y,z' -> 'tank' or 'barrel'. Kept here, and not read from the world, because land
        nobody's near isn't loaded.
        """
        t = S().setdefault('tanks', {})
        if isinstance(t, list):
            t = S()['tanks'] = {'%d,%d,%d' % tuple(p): TANK_OF.get(api.world.get_block(*p), 'tank') for p in t}
        return t

    tanks = pl.Tanks(tank_cells, lambda: S()['water'], TANK)
    pipes = pl.Plumbing(api.world, KINDS)

    def wet(p):
        reg, w = room.registry, room.world
        # beside it, or beside and below (on the shore)
        near = list(pl.DIRS6) + [(1, -1, 0), (-1, -1, 0), (0, -1, 1), (0, -1, -1)]
        return any(reg.blocks[w.get_block(p[0] + d[0], p[1] + d[1], p[2] + d[2])].liquid for d in near)

    def called(t):
        """What to call a tank."""
        c = next((board.params(c)['name'] for c in t['cells'] if board.params(c).get('name')), None)
        return 'the ' + (
            c.split(' (')[0].lower()
            if c
            else 'barrel'
            if t['kind'] == 'barrel'
            else {'house': 'house tank', 'green': 'greenhouse tank'}.get(place_of(t['cells'][0]), 'tank')
        )

    def pump_water(s):
        """Move water for every pump that's on, along its pipes. Returns what's happening, for the status board, and
        the pipes that have water running through them: cell -> (the side it comes in, the side it leaves), as
        numbers into DIRS6.
        """
        msg, running, spills = [], {}, {}
        pumping.clear()

        def free(q):
            b = api._host.room.registry.block(api._host.room.world.get_block(*q))
            return b.id == 0 or b.cross or b.name == 'outpost:spill'

        def follow(steps, pulled):
            for p, came, out in steps:
                running[p] = (side(out), side(back(came))) if pulled else (side(back(came)), side(out))

        b = board.built
        side = pl.DIRS6.index
        back = lambda d: (-d[0], -d[1], -d[2])

        def show(pos, way, goal, pulled):
            follow(pipes.path(pos, way, goal), pulled)

        def apart(found, kinds):  # the tanks among what the pipes reach, each once
            cells = {p for (k, _), ps in found.items() if k in kinds for p in ps}
            return [t for t in tanks.all() if cells & set(t['cells'])]

        for c in b['comps'] if b else []:
            if c['family'] != 'pump':
                continue
            if api.world.get_block(*c['pos']) != 'outpost:pump_on':
                pumping[c['pos']] = 'It runs when its pin gets a 1'
                continue
            said = len(msg)
            pos, f = c['pos'], api.world.get_meta(*c['pos']) & 3
            fx, fz = pl.FACING[f]
            pull, push = (-fx, 0, -fz), (fx, 0, fz)
            ins, outs = pipes.reach(pos, pull), pipes.reach(pos, push)
            raw = [p for p in ins.get(('intake', False), []) if wet(p)]
            filtered = [p for p in ins.get(('intake', True), []) if wet(p)]
            dsts = apart(outs, ('tank',))
            srcs = [t for t in apart(ins, ('tank', 'barrel')) if t not in dsts]
            if srcs and (raw or filtered):
                for t in srcs:
                    tanks.fill(t, tanks.level(t) - PUMP_CUPS_PER_SECOND)
                msg.append(
                    f'{called(srcs[0]).capitalize()} and the lake are both open to the pump: {called(srcs[0])} is draining into the lake!'
                )
            elif not (srcs or raw or filtered):
                msg.append(
                    'The pump runs dry: its intake (back) side does not reach a barrel, a tank or a lake intake. Is a valve shut?'
                )
            elif len(dsts) > 1:
                msg.append(
                    f'The pump\'s outlet reaches {" and ".join(called(t) for t in dsts)}: the water goes nowhere useful.'
                )
            elif not dsts:
                out = pipes.spill(pos, push, free)
                if not out:
                    msg.append('The pump runs, but its outlet (front) side does not reach a tank. Is a valve shut?')
                elif not srcs and frozen():
                    msg.append('The lake intake is frozen: nothing comes through.')
                elif not srcs and not raw and clogged():
                    msg.append('The filter is clogged: nothing comes through. Clean it by hand.')
                elif srcs and not max(tanks.level(t) for t in srcs):
                    msg.append(f'The pump runs, but {called(srcs[0])} is empty.')
                else:  # an open end: it all runs out onto the ground
                    steps, cell, way = out
                    src = max(srcs, key=tanks.level) if srcs else None
                    if src:
                        tanks.fill(src, tanks.level(src) - PUMP_CUPS_PER_SECOND)
                    show(pos, pull, src['kind'] if src else 'intake', True)
                    follow(steps, False)
                    spills[cell] = side(way)
                    msg.append(
                        f'Water from {called(src) if src else "the lake"} is running out of the open end of the pipe: the outlet (front) side does not reach a tank.'
                    )
            else:
                to = dsts[0]
                room_left = tanks.cap(to) - tanks.level(to)
                if srcs:
                    src = max(srcs, key=tanks.level)
                    n = min(PUMP_CUPS_PER_SECOND, tanks.level(src), room_left)
                    tanks.fill(src, tanks.level(src) - n)
                    tanks.fill(to, tanks.level(to) + n)
                    if n:
                        show(pos, pull, src['kind'], True)
                        show(pos, push, 'tank', False)
                    msg.append(
                        f'Pumping from {called(src)} to {called(to)}.' if n else 'The pump runs, but nothing is moving.'
                    )
                elif raw:
                    msg.append(
                        'Lake water would reach the pump without going through the filter. Nobody should drink that: put the filter in the line.'
                    )
                elif frozen():
                    msg.append('The lake intake is frozen: nothing comes through.')
                elif clogged():
                    msg.append('The filter is clogged: nothing comes through. Clean it by hand.')
                else:
                    s['lakeCups'] += FILTER_CUPS_PER_SOL / SOL_SECONDS * (0.5 if s['grit'] > CLOG_AT / 2 else 1)
                    s['grit'] += 0.05 * (5 if muddy() else 1)
                    whole = int(s['lakeCups'])
                    if whole:
                        s['lakeCups'] -= whole
                        tanks.fill(to, tanks.level(to) + whole)
                    if room_left:
                        show(pos, pull, 'intake', True)
                        show(pos, push, 'tank', False)
                    msg.append(f'Filtering lake water into {called(to)} (slowly).')
            pumping[pos] = ' '.join(msg[said:])
        return msg, running, spills

    def show_water(running, spills):
        """Water in the glass pipes it's running through, and none in the rest."""
        old = S().get('running', [])
        for p in old:
            if tuple(p) not in running and api.world.get_block(*p) == 'outpost:pipe_wet':
                api.world.set_block(*p, 'outpost:pipe')
        for p, (a, b) in running.items():
            if api.world.get_block(*p) in ('outpost:pipe', 'outpost:pipe_wet') and (
                api.world.get_block(*p),
                api.world.get_meta(*p),
            ) != ('outpost:pipe_wet', a * 6 + b):
                api.world.set_block(*p, 'outpost:pipe_wet', a * 6 + b)
        S()['running'] = [list(p) for p in running]
        for p in S().get('spills', []):
            if tuple(p) not in spills and api.world.get_block(*p) == 'outpost:spill':
                api.world.set_block(*p, 'air')
        for p, d in spills.items():
            if (api.world.get_block(*p), api.world.get_meta(*p)) != ('outpost:spill', d):
                api.world.set_block(*p, 'outpost:spill', d)
        S()['spills'] = [list(p) for p in spills]

    def show_levels(s):
        """Swap each tank block for the one showing its water."""
        for k in tank_cells():
            p = tuple(int(v) for v in k.split(','))
            name = api.world.get_block(*p)
            if name not in TANK_OF:
                continue
            cups = s['water'].get(k, 0)
            q = min(pl.LEVELS, -(-cups * pl.LEVELS // TANK))
            want = BASE[name] + (f'_{q}' if q else '')
            if name != want:
                api.world.set_block(*p, want, api.world.get_meta(*p))

    def open_sky(p):
        w = api._host.room.world
        reg = room.registry
        return not any(reg.opaque[w.get_block(p[0], y, p[2])] for y in range(p[1] + 1, 128))

    @api.on('block_change')
    def track_tanks(e):
        k = f"{e['x']},{e['y']},{e['z']}"
        if e['to'] in TANK_OF:
            tank_cells()[k] = TANK_OF[e['to']]
        elif e['from'] in TANK_OF:
            tank_cells().pop(k, None)
            S()['water'].pop(k, None)

    # By hand: a pail or a flask on a tank or a barrel. What it does to the water, in cups, and what the item becomes.
    DIPS = {
        'water_pail': (BUCKET, 'wooden_pail'),
        'wooden_pail': (-BUCKET, 'water_pail'),
        'flask_empty': (-2, 'flask_clean'),
    }

    @api.net.on('dip')
    def dip(data, player):
        try:
            p = tuple(int(data['at'][i]) for i in range(3))
            item = data['item']
            cups, becomes = DIPS[item]
        except (TypeError, KeyError, ValueError, IndexError):
            return
        t = tanks.at(p)
        if not t or api.world.get_block(*p) not in TANK_OF:
            return
        have = tanks.level(t)
        what = called(t)
        if cups > 0 and have >= tanks.cap(t):
            api.net.send('dipped', {'text': f'{what.capitalize()} is full'}, to=player)
            return
        if have + cups < 0:
            api.net.send('dipped', {'text': f'There isn\'t enough water in {what}'}, to=player)
            return
        tanks.fill(t, have + cups)
        show_levels(S())
        api.net.send(
            'dipped',
            {
                'item': item,
                'becomes': becomes,
                'text': f'{what[4:].capitalize()}: {tanks.level(t) / BUCKET:g} of {tanks.cap(t) // BUCKET} buckets',
            },
            to=player,
        )

    def catch_up():
        s = S()
        now = int(sol_now())
        if s['lastSol'] is None:
            s['lastSol'] = now
            return
        for sol in range(s['lastSol'] + 1, now + 1):
            if sol > RATION_WATER_SOLS:
                need = s['people'] * CUP
                t = tank_in('house')
                took = min(need, tanks.level(t)) if t else 0
                if took:
                    tanks.fill(t, tanks.level(t) - took)
                if took < need:
                    note(f'Sol {sol}: the house tank ran dry. You went thirsty.')
        s['lastSol'] = now

    irrigate = setup_irrigation(api, S, tanks)

    def note(text):
        log = S()['log']
        log.append(text)
        del log[:-20]

    def outpost_tick(b):
        w = room.world
        s = S()
        t = w.tick_count
        if room.story and w.settings.get('dayLength') != SOL_SECONDS:
            w.settings['dayLength'] = SOL_SECONDS
            room.clock()
        # keep the browsers' sun in step with the server's. The sky has its own time: it carries on from where it was,
        # and you can sleep through a night. Only the count of sols follows the calendar.
        if t % 600 == 0:
            room.clock()
        if room.story and t % 20 == 0:
            catch_up()
        if t % 10:
            return
        # rain fills the barrel quickly; once it stops the lake stays muddy for a while
        if raining():
            for b in tanks.all():
                if b['kind'] == 'barrel':
                    tanks.fill(
                        b,
                        tanks.level(b)
                        + sum(open_sky(c) for c in b['cells'] if (c[0], c[1] + 1, c[2]) not in b['cells']),
                    )
            s['mudUntil'] = max(s['mudUntil'], sol_now() + 0.25)
        if t % 20:
            return
        # it settles: a tank joined on shares the water
        for g in tanks.all():
            tanks.fill(g, tanks.level(g))
        irrigate(t)
        msg, running, spills = pump_water(s)
        show_levels(s)
        show_water(running, spills)
        flows['text'] = ' '.join(msg)

    board.devices.append(outpost_tick)
    fab = setup_fabricator(api, board, S, tx, room)
    dev = setup_devices(
        api,
        board,
        cat,
        tx,
        {'S': S, 'sol': sol_now, 'temp': outdoor_temp, 'frozen': frozen, 'place': place_of, 'note': lambda t: note(t)},
    )
    pc = setup_computer(api, board, tx, {'note': lambda t: note(t), 'fab': fab})
    fab['no_drops']()  # now that every device exists
    setup_recipes(api)

    # ===================== what the players see =====================
    def status_lines():
        s = S()
        sol = sol_now()
        water_left = max(0, RATION_WATER_SOLS - int(sol))
        food_left = max(0, RATION_FOOD_SOLS - int(sol))
        lake = []
        if frozen():
            lake.append('frozen')
        if muddy():
            lake.append('muddy')
        lines = [
            f'Sol {int(sol)}, {"day" if room.day_time < 0.5 else "night"} · outside {outdoor_temp()} notches · {room.weather}',
            f'Plane\'s water: {water_left} sols left'
            if water_left
            else 'Plane\'s water: gone. You drink from the house tank.',
            f'Plane\'s food: {food_left} sols left' if food_left else 'Plane\'s food: gone.',
            ' · '.join(
                f'{called(t)[4:].capitalize()} {tanks.level(t) / BUCKET:.1f}/{tanks.cap(t) // BUCKET} buckets'
                for t in tanks.all()
            )
            or 'No tanks yet',
            f'Lake: {", ".join(lake) or "clear"} · filter: {"clogged" if clogged() else "needs cleaning soon" if s["grit"] > CLOG_AT / 2 else "clean"}',
        ]
        lines += dev['status']() + pc['status']()
        if flows['text']:
            lines.append(flows['text'])
        if s['forced']:
            lines.append('Staff overrides: ' + ', '.join(f'{k}={v}' for k, v in s['forced'].items()))
        return lines + s['log'][-3:]

    @api.net.on('status?')
    def status(data, player):
        api.net.send('status', {'lines': status_lines()}, to=player)

    HELP = (
        'Try: /outpost · staff: /outpost set house|garden|barrel BUCKETS · /outpost force raining|frozen|muddy|clogged|day 0|1|off · '
        '/outpost force otemp N|off · /outpost temp house|green N · /outpost bait · /outpost robot glitch|fix · /outpost start YYYY-MM-DD · /outpost people N'
    )

    # (a command only where the labs' story is on)
    command = api.command if room.story else lambda *a, **k: lambda f: f

    @command(
        'outpost',
        'The outpost: its tanks, food and weather. Staff: /outpost help',
        staff=lambda args: bool(args),
        shared=lambda args: bool(args) and args[0] in ('set', 'force', 'temp', 'robot', 'bait', 'start', 'people'),
    )
    def outpost(args, ctx):
        s = S()
        if not args:
            return '\n'.join(status_lines())
        cmd = args[0]
        if cmd == 'help':
            return HELP
        if cmd == 'set' and len(args) == 3 and args[1] in ('house', 'garden', 'barrel', 'grit'):
            if args[1] == 'grit':
                s['grit'] = max(0, min(1000, float(args[2])))
                return 'grit set.'
            ts = (
                [t for t in tanks.all() if t['kind'] == 'barrel']
                if args[1] == 'barrel'
                else [t for t in [tank_in('green' if args[1] == 'garden' else 'house')] if t]
            )
            for t in ts:
                tanks.fill(t, float(args[2]) * BUCKET)
            show_levels(s)
            return (
                f'{args[1]} set.'
                if ts
                else f'There is no {args[1]} tank.'
                if args[1] != 'barrel'
                else 'There is no barrel.'
            )
        if cmd == 'force' and len(args) == 3 and args[1] in ('raining', 'frozen', 'muddy', 'clogged', 'day', 'otemp'):
            if args[2] == 'off':
                s['forced'].pop(args[1], None)
                return f'{args[1]} follows the weather again.'
            v = int(args[2])
            if args[1] == 'otemp':
                v = max(-15, min(15, v))
            s['forced'][args[1]] = v
            return f'{args[1]} forced to {v}.'
        if cmd == 'temp' and len(args) == 3 and args[1] in ('house', 'green'):
            dev['set_temp'](args[1], int(args[2]))
            return f'The {"greenhouse" if args[1] == "green" else "house"} is now at {int(args[2])} notches (it keeps changing from there).'
        if cmd == 'robot' and len(args) == 2 and args[1] in ('glitch', 'fix'):
            (pc['glitch'] if args[1] == 'glitch' else pc['fix_robot'])()
            return (
                'The next picture from the robot will be cut short.'
                if args[1] == 'glitch'
                else 'The robot is working again.'
            )
        if cmd == 'bait':
            dev['refill_bait']()
            return 'Bait box filled.'
        if cmd == 'start' and len(args) == 2:
            # midnight in the world's time zone
            d = datetime.strptime(args[1], '%Y-%m-%d').replace(tzinfo=api._host.room.tz)
            s['epoch'] = d.timestamp()
            s['lastSol'] = None
            return f'Sol 1 began on {args[1]}. It is now sol {int(sol_now())}.'
        if cmd == 'people' and len(args) == 2:
            s['people'] = max(1, int(args[1]))
            return f'{s["people"]} people at the outpost.'
        return HELP

    api.outpost = {'sol': sol_now, 'temp': outdoor_temp, 'state': S, 'flows': lambda: flows['text'], 'tanks': tanks}
