"""The Outpost: the survival story CSC258's labs are set in.

Your plane came down in a remote valley. Each lab automates one part of the outpost so it looks after itself:
Lab 1 the beacon, Lab 2 the water. (Later labs add the weather station, heating, SOS, fishing and the drone.)

Time: one sol is a whole day and night. Sols follow real time (by default 20 minutes each), counted from the
start date staff set with /outpost start, so the outpost keeps using water while nobody is online. When a world
opens again, the sols that passed are caught up.

Devices are circuit parts (see the circuits mod): sensors are sources that put a value on any wire touching them;
the pump, valves and lights read any wire touching them.
"""
import math
import time
from fabricator import setup_fabricator, STARTING
from books import setup_books
from devices import setup_devices
from computer import setup_computer
from sensors import models as sensor_models
import plumbing as pl
from datetime import datetime

SOL_SECONDS = 1200
CUP = 1
BUCKET = 8                      # cups
HOUSE_MAX, GARDEN_MAX, BARREL_MAX = 16 * BUCKET, 8 * BUCKET, 8 * BUCKET
RATION_WATER_SOLS = 1296        # the plane's water lasts until Lab 2 is due
RATION_FOOD_SOLS = 3816         # and its food until Lab 4 is due
FILTER_CUPS_PER_SOL = 2
CLOG_AT = 100
PUMP_CUPS_PER_SECOND = 2        # from the rain barrel


def setup(api):
    host = api._host
    if 'circuits' not in host.mods:
        from blocklab.mods import ModError
        raise ModError('The outpost mod needs the circuits mod')
    board = host.mods['circuits'].circuits
    cat, tx = board.cat, board.textures
    room = host.room

    def S():
        s = api.data
        s.setdefault('epoch', time.time())
        s.setdefault('people', 3)
        s.setdefault('house', 5 * BUCKET); s.setdefault('garden', 2 * BUCKET); s.setdefault('barrel', 0)
        s.setdefault('grit', 0); s.setdefault('mudUntil', 0.0); s.setdefault('lakeCups', 0.0)
        s.setdefault('forced', {})          # staff overrides: name -> value, for demos
        s.setdefault('lastSol', None); s.setdefault('log', [])
        s.setdefault('materials', {m: n * s['people'] for m, n in STARTING.items()})   # what the plane carried
        return s

    # ===================== time and weather =====================
    def sol_now():
        """The current sol as a number: 1.0 at the start date, 1.5 half way through the first sol."""
        return 1 + (time.time() - S()['epoch']) / SOL_SECONDS

    def outdoor_temp(sol=None):
        """Notches: colder as winter comes on, colder at night and in rain or snow. Always -15 to 15."""
        if sol is None and 'otemp' in S()['forced']: return S()['forced']['otemp']
        sol = sol_now() if sol is None else sol
        season = 9 - 15 * min(1.0, sol / 5000)                     # +9 in early January to -6 by mid March
        day = 5 * math.cos(2 * math.pi * ((sol % 1) - 0.25))       # warmest at noon (a quarter of the way through)
        wet = -2 if room.weather in ('rain', 'storm') else 0
        return max(-15, min(15, round(season + day + wet)))

    def forced(name, value):
        f = S()['forced']
        return f[name] if name in f else value

    def raining(): return int(forced('raining', room.weather in ('rain', 'storm')))
    def frozen(): return int(forced('frozen', outdoor_temp() < 0))
    def muddy(): return int(forced('muddy', room.weather == 'storm' or sol_now() < S()['mudUntil']))
    def clogged(): return int(forced('clogged', S()['grit'] >= CLOG_AT))

    def buckets(cups, cap):
        return min(cap - 1, cups // BUCKET)

    # ===================== blocks =====================
    def labelled(name, display, label, fill, **kw):
        api.blocks.define(name, display=display, texture={'top': tx.labelled(label, fill), 'side': tx.labelled(label, fill)}, hardness=0.6, **kw)

    MODELS = sensor_models(tx)

    def sensor(name, display, label, width, read, pic='level'):
        texture, parts = MODELS[pic]
        api.blocks.define(name, display=display, hardness=0.6, connects=True, shape='model', texture=texture, parts=parts)
        cat.add(name, {'kind': 'src', 'display': display, 'ports': [('all', 'out', 'y')], 'in_chips': False,
                       'read': lambda b, c: (read(), width)}, [f'outpost:{name}'])

    def actuator(name, display, label, colour, light=0, pic='valve'):
        api.blocks.define(name, display=display, hardness=0.6, connects=True,
                          texture={'top': tx.icon(pic), 'side': tx.machine_side(label), 'bottom': tx.plate_bottom()})
        api.blocks.define(f'{name}_on', display=f'{display} (on)', hardness=0.6, drops=name, light=light, connects=True,
                          texture={'top': tx.icon(pic), 'side': tx.machine_side(label, colour), 'bottom': tx.plate_bottom()})
        cat.add(name, {'kind': 'sink', 'display': display, 'ports': [('all', 'in', 'a')], 'in_chips': False}, [f'outpost:{name}', f'outpost:{name}_on'])

    # Lab 1: the plane's beacon
    api.blocks.define('beacon', display='Beacon light', hardness=0.6, connects=True,
                      texture={'top': tx.led_top(False, '#ff5040'), 'side': tx.led_top(False, '#ff5040'), 'bottom': tx.plate_bottom()})
    api.blocks.define('beacon_on', display='Beacon light (on)', hardness=0.6, drops='beacon', light=15, connects=True,
                      texture={'top': tx.led_top(True, '#ff5040'), 'side': tx.led_top(True, '#ff5040'), 'bottom': tx.plate_bottom()})
    cat.add('beacon', {'kind': 'sink', 'display': 'Beacon light', 'ports': [('all', 'in', 'a')], 'in_chips': False}, ['outpost:beacon', 'outpost:beacon_on'])

    # Lab 2: the water system
    def clean_filter(x, y, z, w):
        S()['grit'] = 0
        p = api.actor()
        if p: api.chat('You cleaned the filter by hand. It runs at full speed again.', to=p)
        return True
    pl.define(api, tx, cat, S, None, clean_filter)

    sensor('gauge_house', 'House tank level gauge (htlvl, 4 bits)', 'HTL', 4, lambda: buckets(S()['house'], 16))
    sensor('gauge_garden', 'Garden tank level gauge (gtlvl, 3 bits)', 'GTL', 3, lambda: buckets(S()['garden'], 8))
    sensor('gauge_barrel', 'Rain barrel level gauge (rblvl, 3 bits)', 'RBL', 3, lambda: buckets(S()['barrel'], 8))
    sensor('sensor_filter', 'Filter gauge (clogged)', 'CLG', 1, clogged, 'pressure')
    sensor('sensor_mud', 'Turbidity sensor (muddy)', 'MUD', 1, muddy, 'turbidity')
    sensor('sensor_ice', 'Ice sensor (frozen)', 'ICE', 1, frozen, 'ice')
    sensor('sensor_rain', 'Rain sensor (raining)', 'RAN', 1, raining, 'rain')

    api.blocks.define('warning', display='Warning light', hardness=0.6, connects=True, shape='plate', height=4,
                      texture={'top': tx.led_top(False), 'side': tx.plate_side('in'), 'bottom': tx.plate_bottom()})
    api.blocks.define('warning_on', display='Warning light (on)', hardness=0.6, drops='warning', light=12, connects=True, shape='plate', height=4,
                      texture={'top': tx.led_top(True), 'side': tx.plate_side('in'), 'bottom': tx.plate_bottom()})
    cat.add('warning', {'kind': 'sink', 'display': 'Warning light', 'ports': [('all', 'in', 'a')], 'in_chips': False}, ['outpost:warning', 'outpost:warning_on'])

    # ===================== running the outpost =====================
    def device_on(fam):
        """Is any device of this kind getting a 1?"""
        s, b = board.sim, board.built
        if not s or not b: return False
        return any(any(s.read(n)[0] for n in s.ins[c['part']]) for c in b['comps'] if c['family'] == fam)

    flows = {'text': ''}

    # ----- plumbing -----
    TANKS = {'house': ('house_tank', HOUSE_MAX), 'garden': ('garden_tank', GARDEN_MAX), 'barrel': ('rain_barrel', BARREL_MAX)}
    KINDS = {'outpost:pipe': ('pipe', pl.ALL, False), 'outpost:filter': ('filter', pl.ALL, False), 'outpost:intake': ('intake', pl.ALL, False),
             'outpost:pump': ('pump', ('front', 'back'), True), 'outpost:pump_on': ('pump', ('front', 'back'), True)}
    for v in ('house', 'garden', 'barrel', 'lake'):
        KINDS[f'outpost:valve_{v}'] = ('valve', pl.ALL, False); KINDS[f'outpost:valve_{v}_on'] = ('valve_open', pl.ALL, False)
    TANK_OF = {}
    for key, (name, cap) in TANKS.items():
        for q in range(pl.LEVELS + 1):
            n = f'outpost:{name}' if q == 0 else f'outpost:{name}_{q}'
            KINDS[n] = (key, pl.ALL, False); TANK_OF[n] = key
    pipes = pl.Plumbing(api.world, KINDS)

    def wet(p):
        reg, w = room.registry, room.world
        near = list(pl.DIRS6) + [(1, -1, 0), (-1, -1, 0), (0, -1, 1), (0, -1, -1)]   # beside it, or beside and below (on the shore)
        return any(reg.blocks[w.get_block(p[0] + d[0], p[1] + d[1], p[2] + d[2])].liquid for d in near)

    def pump_water(s):
        """Move water for every pump that's on, along its pipes. Returns what's happening, for the status board."""
        msg = []
        b = board.built
        for c in (b['comps'] if b else []):
            if c['family'] != 'pump' or api.world.get_block(*c['pos']) != 'outpost:pump_on': continue
            pos, f = c['pos'], api.world.get_meta(*c['pos']) & 3
            fx, fz = pl.FACING[f]
            ins, outs = pipes.reach(pos, (-fx, 0, -fz)), pipes.reach(pos, (fx, 0, fz))
            raw = [p for p in ins.get(('intake', False), []) if wet(p)]
            filtered = [p for p in ins.get(('intake', True), []) if wet(p)]
            barrel = ins.get(('barrel', False), []) + ins.get(('barrel', True), [])
            dsts = sorted({k for (k, _) in outs if k in TANKS})
            if barrel and (raw or filtered):
                s['barrel'] = max(0, s['barrel'] - PUMP_CUPS_PER_SECOND)
                msg.append('The barrel and the lake are both open to the pump: the barrel is draining into the lake!')
            elif not (barrel or raw or filtered):
                msg.append('The pump runs dry: its intake (back) side does not reach the barrel or a lake intake. Is a valve shut?')
            elif len(dsts) > 1:
                msg.append(f'The pump\'s outlet reaches the {" and the ".join(dsts)} tanks: the water goes nowhere useful.')
            elif not dsts:
                msg.append('The pump runs, but its outlet (front) side does not reach a tank. Is a valve shut?')
            else:
                tank, cap = dsts[0], TANKS[dsts[0]][1]
                if barrel:
                    n = min(PUMP_CUPS_PER_SECOND, s['barrel'], cap - s[tank])
                    s['barrel'] -= n; s[tank] += n
                    msg.append(f'Pumping from the barrel to the {tank} tank.' if n else 'The pump runs, but nothing is moving.')
                elif raw:
                    msg.append('Lake water would reach the pump without going through the filter. Nobody should drink that: put the filter in the line.')
                elif frozen():
                    msg.append('The lake intake is frozen: nothing comes through.')
                elif clogged():
                    msg.append('The filter is clogged: nothing comes through. Clean it by hand.')
                else:
                    s['lakeCups'] += FILTER_CUPS_PER_SOL / SOL_SECONDS * (0.5 if s['grit'] > CLOG_AT / 2 else 1)
                    s['grit'] += 0.05 * (5 if muddy() else 1)
                    whole = int(s['lakeCups'])
                    if whole:
                        s['lakeCups'] -= whole; s[tank] = min(cap, s[tank] + whole)
                    msg.append(f'Filtering lake water into the {tank} tank (slowly).')
        return msg

    def show_levels(s):
        """Swap each tank block for the one showing its water."""
        keep = []
        for p in S().setdefault('tanks', []):
            name = api.world.get_block(*p)
            key = TANK_OF.get(name)
            if not key: continue
            keep.append(p)
            base, cap = TANKS[key]
            q = min(pl.LEVELS, -(-s[key] * pl.LEVELS // cap)) if s[key] > 0 else 0
            want = f'outpost:{base}' if q == 0 else f'outpost:{base}_{q}'
            if name != want: api.world.set_block(*p, want)
        S()['tanks'] = keep

    @api.on('block_change')
    def track_tanks(e):
        if e['to'] in TANK_OF and TANK_OF.get(e['from']) != TANK_OF[e['to']]:
            t = S().setdefault('tanks', [])
            if [e['x'], e['y'], e['z']] not in t: t.append([e['x'], e['y'], e['z']])

    def catch_up():
        s = S()
        now = int(sol_now())
        if s['lastSol'] is None: s['lastSol'] = now; return
        for sol in range(s['lastSol'] + 1, now + 1):
            if sol > RATION_WATER_SOLS:
                need = s['people'] * CUP
                took = min(need, s['house']); s['house'] -= took
                if took < need: note(f'Sol {sol}: the house tank ran dry. You went thirsty.')
        s['lastSol'] = now

    def note(text):
        log = S()['log']; log.append(text); del log[:-20]

    def outpost_tick(b):
        w = room.world
        s = S()
        t = w.tick_count
        if w.settings.get('dayLength') != SOL_SECONDS:
            w.settings['dayLength'] = SOL_SECONDS
        if t % 600 == 0:   # keep the sun in step with the sol, and the browsers with the server
            room.day_time = sol_now() % 1; room.clock()
        if t % 20 == 0: catch_up()
        if t % 10: return
        # rain fills the barrel quickly; once it stops the lake stays muddy for a while
        if raining():
            s['barrel'] = min(BARREL_MAX, s['barrel'] + 1)
            s['mudUntil'] = max(s['mudUntil'], sol_now() + 0.25)
        if t % 20: return
        msg = pump_water(s)
        show_levels(s)
        flows['text'] = ' '.join(msg)

    board.devices.append(outpost_tick)
    fab = setup_fabricator(api, board, S, tx, room)
    setup_books(api, tx)
    dev = setup_devices(api, board, cat, tx, {'S': S, 'sol': sol_now, 'temp': outdoor_temp, 'frozen': frozen, 'note': lambda t: note(t)})
    pc = setup_computer(api, board, tx, {'note': lambda t: note(t), 'ask': fab['ask']})
    fab['no_drops']()   # now that every device exists

    # ===================== what the players see =====================
    def status_lines():
        s = S()
        sol = sol_now()
        water_left = max(0, RATION_WATER_SOLS - int(sol))
        food_left = max(0, RATION_FOOD_SOLS - int(sol))
        lake = []
        if frozen(): lake.append('frozen')
        if muddy(): lake.append('muddy')
        lines = [f'Sol {int(sol)}, {"day" if (sol % 1) < 0.5 else "night"} · outside {outdoor_temp()} notches · {room.weather}',
                 f'Plane\'s water: {water_left} sols left' if water_left else 'Plane\'s water: gone. You drink from the house tank.',
                 f'Plane\'s food: {food_left} sols left' if food_left else 'Plane\'s food: gone.',
                 f'House tank {s["house"] / BUCKET:.1f}/16 buckets · garden {s["garden"] / BUCKET:.1f}/8 · barrel {s["barrel"] / BUCKET:.1f}/8',
                 f'Lake: {", ".join(lake) or "clear"} · filter: {"clogged" if clogged() else "needs cleaning soon" if s["grit"] > CLOG_AT / 2 else "clean"}']
        lines += dev['status']() + pc['status']()
        lines.append('Fabricator: ' + fab['materials_line']())
        if flows['text']: lines.append(flows['text'])
        if s['forced']: lines.append('Staff overrides: ' + ', '.join(f'{k}={v}' for k, v in s['forced'].items()))
        return lines + s['log'][-3:]

    @api.net.on('status?')
    def status(data, player):
        api.net.send('status', {'lines': status_lines()}, to=player)

    HELP = ('Try: /outpost · staff: /outpost set house|garden|barrel BUCKETS · /outpost force raining|frozen|muddy|clogged|day 0|1|off · '
            '/outpost force otemp N|off · /outpost temp house|green N · /outpost bait · /outpost robot glitch|fix · /outpost start YYYY-MM-DD · /outpost people N')

    @api.command('outpost', 'The outpost: /outpost for its status. Staff: /outpost help',
                 shared=lambda args: bool(args) and args[0] in ('set', 'force', 'temp', 'robot', 'bait', 'start', 'people'))
    def outpost(args, ctx):
        s = S()
        if not args: return '\n'.join(status_lines())
        cmd = args[0]
        if cmd == 'help': return HELP
        if cmd == 'set' and len(args) == 3 and args[1] in ('house', 'garden', 'barrel', 'grit'):
            cap = {'house': HOUSE_MAX, 'garden': GARDEN_MAX, 'barrel': BARREL_MAX, 'grit': 1000}[args[1]]
            v = float(args[2]) * (1 if args[1] == 'grit' else BUCKET)
            s[args[1]] = max(0, min(cap, int(v)))
            return f'{args[1]} set.'
        if cmd == 'force' and len(args) == 3 and args[1] in ('raining', 'frozen', 'muddy', 'clogged', 'day', 'otemp'):
            if args[2] == 'off': s['forced'].pop(args[1], None); return f'{args[1]} follows the weather again.'
            v = int(args[2])
            if args[1] == 'otemp': v = max(-15, min(15, v))
            s['forced'][args[1]] = v; return f'{args[1]} forced to {v}.'
        if cmd == 'temp' and len(args) == 3 and args[1] in ('house', 'green'):
            dev['set_temp'](args[1], int(args[2])); return f'The {"greenhouse" if args[1] == "green" else "house"} is now at {int(args[2])} notches (it keeps changing from there).'
        if cmd == 'robot' and len(args) == 2 and args[1] in ('glitch', 'fix'):
            (pc['glitch'] if args[1] == 'glitch' else pc['fix_robot'])()
            return 'The next picture from the robot will be cut short.' if args[1] == 'glitch' else 'The robot is working again.'
        if cmd == 'bait':
            dev['refill_bait'](); return 'Bait box filled.'
        if cmd == 'start' and len(args) == 2:
            d = datetime.strptime(args[1], '%Y-%m-%d').replace(tzinfo=api._host.room.tz)   # midnight in the world's time zone
            s['epoch'] = d.timestamp(); s['lastSol'] = None
            return f'Sol 1 began on {args[1]}. It is now sol {int(sol_now())}.'
        if cmd == 'people' and len(args) == 2:
            s['people'] = max(1, int(args[1])); return f'{s["people"]} people at the outpost.'
        return HELP

    api.outpost = {'sol': sol_now, 'temp': outdoor_temp, 'state': S, 'flows': lambda: flows['text']}
