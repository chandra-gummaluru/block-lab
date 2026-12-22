"""Machines: groups of blocks that move. Water wheels and windmills on an axle, motors, lifts, carts and boats.

How it works. A machine at rest is ordinary blocks. When it starts, its blocks are lifted out of the world into a
record in api.data (so they are saved with it) and every browser is told to draw them as one moving body; when it
stops, they are put back. This file decides what moves, how fast and where; client.js draws it, carries whoever
stands on it, and steers for the driver.

  wheel    {'at': axle, 'model': a ready-made wheel or None, 'axis': 'x'|'z', 'centre', 'blocks', 'angle', 'speed', 'target'}   turns about its centre
  lift     {'at': base, 'off': blocks above its lowest floor, 'to', 'dir', 'blocks' or None when it's parked as blocks}
  vehicle  {'pos', 'yaw', 'blocks', 'seats', 'land'}                                        riders are not saved

Shafts, gears and millstones stay blocks. The ones joined to a wheel turn with it (see gearing below).

With the circuits mod, motors and lifts read wires, and the speed gauge, call buttons and floor sensors drive them.
"""
import math
import re
import looks

SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))
# what the ground is made of: a machine never takes these with it
GROUND = {'air', 'water', 'grass', 'dirt', 'stone', 'sand', 'red_sand', 'gravel', 'clay', 'bedrock', 'snow', 'snow_block', 'ice', 'farmland',
          'farmland_wet', 'leaves', 'spruce_leaves', 'jungle_leaves', 'vine', 'cactus', 'lily_pad'}
# walls and dams: a wheel can brush past these, but they're never part of it
MASONRY = re.compile(r'cobblestone|brick|rubble|concrete|polished|terracotta|(^|_)(granite|diorite|andesite|basalt|limestone|sandstone|slate|marble|shale)(_|$)')
WHEEL_RADIUS, WHEEL_BLOCKS, VEHICLE_BLOCKS, VEHICLE_SIZE = 12, 500, 160, 11
RIM_SPEED = 2.0           # blocks per second at the rim of a wheel in a good stream
MOTOR_SPEED = 1.2         # radians per second
LIFT_SPEED, LIFT_HEIGHT = 2.5, 80
WIND = {'clear': 0.45, 'rain': 0.8, 'storm': 1.3}
MODELS = {'water_wheel': 3.5, 'water_wheel_big': 5.0, 'sails': 7.5}      # ready-made wheels, and how far out they reach
GEARS = {'shaft': None, 'shaft_up': 'y', 'cog': None, 'cog_flat': 'y', 'millstone': 'y'}   # name -> its axis (None: the way it faces)
SYNC = 40                 # ticks between corrections sent to browsers


def setup(api):
    room = api._host.room
    circuits = api._host.mods.get('circuits')
    board = circuits.circuits if circuits else None
    names = lambda n: f'machines:{n}'
    riders = {}            # vehicle id -> {seat index: player id}
    checks = {}            # wheel id -> (when, player): tell them if nothing is turning it by then
    todo = []              # work left for the next tick (stopping a machine whose axle broke)

    def machines(): return api.data.setdefault('machines', {})
    def new_id():
        api.data['next'] = api.data.get('next', 0) + 1
        return str(api.data['next'])
    def W(): return room.world
    def name(p): return W().block_name(*p)
    def tell(player, text):
        if player: api.chat(text, to=player)
    def loaded(x, z): return (int(x) >> 4, int(z) >> 4) in W().chunks
    def ground(n):
        b = W().reg.blocks[W().reg.B[n]]
        return n in GROUND or b.liquid or b.cross or n.endswith('_ore')
    def room_for(p):       # a block can be put back here
        b = W().reg.blocks[W().get_block(*p)]
        return b.id == 0 or b.liquid or b.cross

    # ===================== lifting blocks out and putting them back =====================
    def lift_out(cells, origin):
        """Take these blocks out of the world. Returns [[dx, dy, dz, name, meta]] around origin. Cells beside standing water fill with it."""
        w, out = W(), []
        cells = sorted(cells)
        inside = set(cells)
        for p in cells: out.append([p[0] - origin[0], p[1] - origin[1], p[2] - origin[2], w.block_name(*p), w.get_meta(*p)])
        def wet(p):        # standing water beside it
            return any(w.block_name(*q) == 'water' and w.get_meta(*q) == 0
                       for q in ((p[0] + dx, p[1] + dy, p[2] + dz) for dx, dy, dz in SIX if not dy) if q not in inside)
        flood = {p for p in cells if wet(p)}
        grown = True
        while grown:       # and on through the machine, level by level (a boat's hull)
            more = {p for p in inside - flood if any((p[0] + dx, p[1], p[2] + dz) in flood for dx, _, dz in SIX if dx or dz)}
            grown = bool(more); flood |= more
        for p in reversed(cells): w.set_block(*p, w.reg.B['water' if p in flood else 'air'])
        return out

    def put_back(blocks, origin, turns=0, force=False):
        """Blocks back into the world, turned clockwise (seen from above). None if it worked, or the first place that's taken."""
        w, reg, cells = W(), W().reg, []
        for dx, dy, dz, n, m in blocks:
            for _ in range(turns): dx, dz = -dz, dx
            b = reg.blocks[reg.B[n]] if n in reg.B else None
            if b is None: continue
            if turns and (b.facing or b.shape in ('stairs', 'model')): m = ((m & 3) + turns & 3) | (m & ~3)
            p = (origin[0] + dx, origin[1] + dy, origin[2] + dz)
            w.chunk(p[0] >> 4, p[2] >> 4)
            if not room_for(p) or not 0 < p[1] < 127:
                if not force: return p
                continue
            cells.append((p, b.id, m))
        for p, bid, m in sorted(cells, key=lambda c: c[0][1]): w.set_block(*p, bid, m)
        room.dirty = True
        return None

    def blocks_first():
        """Browsers get the blocks that came back before the moving body goes, so nobody falls through a lift that has just stopped."""
        if room.pending: room.broadcast({'t': 'blocks', 'list': room.pending}); room.pending = []

    def send(mid, to=None):
        m = machines().get(mid)
        if m and m.get('blocks') is None: blocks_first()
        if not m: api.net.send('gone', mid, to=to); return
        api.net.send('machine', {'id': mid, **{k: v for k, v in m.items()}, 'riders': riders.get(mid, {})}, to=to)

    def gone(mid):
        machines().pop(mid, None); riders.pop(mid, None); room.dirty = True; regear()
        blocks_first()
        api.net.send('gone', mid)

    def at(kind, p):
        return next((i for i, m in machines().items() if m['kind'] == kind and m.get('at') == list(p)), None)

    # ===================== wheels: water, wind and motors =====================
    def plane(centre, axis):
        """The blocks of a wheel: joined (corners count) in the flat sheet across the axle, through its centre."""
        fixed = lambda n: ground(n) or bool(MASONRY.search(n))
        if fixed(name(centre)): return None
        seen, todo_ = {centre}, [centre]
        while todo_:
            p = todo_.pop()
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = (p[0], p[1] + a, p[2] + b) if axis == 'x' else (p[0] + b, p[1] + a, p[2])
                    if q in seen or not loaded(q[0], q[2]) or fixed(name(q)): continue
                    if max(abs(q[i] - centre[i]) for i in range(3)) > WHEEL_RADIUS or len(seen) >= WHEEL_BLOCKS: return 'big'
                    seen.add(q); todo_.append(q)
        return seen

    def find_wheel(p):
        """The wheel on an axle: on its front or its back. With blocks on both sides, it's the side that stands free: a wall
        has other blocks behind it, a wheel doesn't."""
        fx, fz = FACING[W().get_meta(*p) & 3]; axis = 'x' if fx else 'z'
        got = [(c, plane(c, axis)) for c in ((p[0] + fx, p[1], p[2] + fz), (p[0] - fx, p[1], p[2] - fz))]
        good = [(c, s) for c, s in got if isinstance(s, set) and len(s) >= 5]
        def held(cells):   # how much of it has something solid against its face (other than the axle)
            faces = [(c[0] + s * abs(fx), c[1], c[2] + s * abs(fz)) for c in cells for s in (1, -1)]
            return sum(q != p and not ground(name(q)) for q in faces) / len(cells)
        if good: return axis, *min(good, key=lambda g: held(g[1]))
        return axis, None, ('big' if any(s == 'big' for _, s in got) else None)

    def start_wheel(p, player=None):
        axis, centre, cells = find_wheel(p)
        if not centre:
            tell(player, 'Everything this axle touches is joined to something bigger. Leave a gap around the wheel.' if cells == 'big'
                 else 'Build a wheel against the end of the axle first: flat, one block thick, with the axle at its middle.')
            return
        if any(names(n) == name(c) for c in cells for n in ('axle', 'motor')): tell(player, 'There\'s another axle in the wheel.'); return
        mid = new_id()
        r = max(math.dist(c, centre) for c in cells)
        machines()[mid] = {'kind': 'wheel', 'at': list(p), 'axis': axis, 'centre': list(centre), 'radius': round(r, 2),
                           'blocks': lift_out(cells, centre), 'angle': 0.0, 'speed': 0.0, 'target': 0.0}
        room.dirty = True; regear()
        drive_wheel(mid); send(mid)
        if player and name(p) == names('axle'): checks[mid] = (W().tick_count + 60, player)      # (water needs a moment to reach it)

    def check_wheel(mid, player):
        m = machines().get(mid)
        if m and m.get('model'):
            bad = in_the_way(m)
            if bad: tell(player, f'It can\'t turn: there\'s a block in its way at {bad[0]}, {bad[1]}, {bad[2]}.'); return
            if not m['target'] and not m.get('brake'):
                tell(player, 'Nothing is turning it. ' + ('Sails need open sky above them.' if m['model'] == 'sails' else 'It needs falling or flowing water at its rim.'))
            return
        if m and not m['target'] and player.id in room.players:
            tell(player, 'The wheel is free to turn, but nothing is pushing it. It needs moving water on its rim, or wool sails high in the open.')

    def stop_wheel(mid, force=False, player=None):
        m = machines()[mid]
        if m.get('model'): m['brake'] = True; drive_wheel(mid); return
        bad = put_back(m['blocks'], m['centre'], force=force)
        if bad: tell(player, f'Something is in the wheel\'s way at {bad[0]}, {bad[1]}, {bad[2]}.'); return
        gone(mid)

    def flow(p):
        """The push of the water at p: (x, y, z), or None if it's still."""
        w = W()
        if w.block_name(*p) != 'water': return None
        m = w.get_meta(*p)
        if m == 0: return None
        level = 0 if m == 8 else m
        fx = fz = 0
        for dx, dz in FACING:
            q = (p[0] + dx, p[1], p[2] + dz)
            if w.block_name(*q) != 'water': continue
            lm = w.get_meta(*q); l = 0 if lm in (0, 8) else lm
            if m != 8 and l < level: fx -= dx; fz -= dz
            elif l > level: fx += dx; fz += dz
        falling = m == 8 or w.block_name(p[0], p[1] - 1, p[2]) in ('air', 'water') and w.get_meta(p[0], p[1] - 1, p[2]) == 8
        n = math.hypot(fx, fz) or 1
        return (0 if falling else .6 * fx / n, -1.0 if falling else 0, 0 if falling else .6 * fz / n)

    def water_torque(m):
        cx, cy, cz = m['centre']; R = m['radius']; t = 0.0
        for a in range(-int(R) - 2, int(R) + 3):
            for b in range(-int(R) - 2, int(R) + 3):
                if not max(.5, R * .5) <= math.hypot(a, b) <= R + 1.1: continue
                p = (cx, cy + a, cz + b) if m['axis'] == 'x' else (cx + b, cy + a, cz)
                f = flow(p)
                if not f: continue
                t += a * f[2] - b * f[1] if m['axis'] == 'x' else b * f[1] - a * f[0]
        return t

    def wind_torque(m):
        sails = [b for b in m['blocks'] if b[3] == 'wool' or b[3].endswith('_wool')]
        if len(sails) < 4: return 0.0
        cx, cy, cz = m['centre']; d = (1, 0) if m['axis'] == 'x' else (0, 1); open_ = 0
        for x, y, z, *_ in sails:
            p = (cx + x, cy + y, cz + z)
            open_ += any(all(name((p[0] + s * k * d[0], p[1], p[2] + s * k * d[1])) == 'air' for k in (1, 2, 3)) for s in (1, -1)) and W().top_at(p[0], p[2]) <= cy + m['radius'] + 1
        if open_ < len(sails) * .6: return 0.0
        gust = 1 + .2 * math.sin(W().tick_count / 170) + .1 * math.sin(W().tick_count / 53)
        return WIND.get(room.weather, .5) * gust * min(1.0, open_ / 12)

    def drive_wheel(mid):
        """How fast the wheel wants to turn now."""
        m = machines()[mid]; R = max(1.0, m['radius'])
        if not loaded(m['at'][0], m['at'][2]): return
        old = m['target']; model = m.get('model')
        if model: m['target'] = 0.0 if m.get('brake') or in_the_way(m) else model_speed(m)
        elif name(m['at']).startswith(names('motor')): m['target'] = MOTOR_SPEED * motor_dir(tuple(m['at']))
        else:
            t = water_torque(m) / R
            m['target'] = max(-1.0, min(1.0, t)) * RIM_SPEED / R if abs(t) > .15 else wind_torque(m) * RIM_SPEED / R
        m['target'] = round(m['target'], 3)
        if abs(m['target'] - old) > .02 or (m['target'] == 0) != (old == 0):
            room.dirty = True; api.net.send('turn', [mid, m['angle'], m['speed'], m['target']])

    # ----- ready-made wheels: one block, drawn round -----
    def in_the_way(m):
        """The first solid block inside a ready-made wheel, if there is one."""
        x, y, z = m['at']; R = m['radius'] - .45
        for a in range(-int(R) - 1, int(R) + 2):
            for b in range(-int(R) - 1, int(R) + 2):
                if not a and not b or math.hypot(a, b) > R: continue
                p = (x, y + a, z + b) if m['axis'] == 'x' else (x + b, y + a, z)
                if not room_for(p) and not name(p).startswith('machines:'): return p
        return None

    def model_speed(m):
        R = m['radius']
        if m['model'] != 'sails':
            t = water_torque(m) / R
            return max(-1.0, min(1.0, t)) * RIM_SPEED / R if abs(t) > .15 else 0.0
        x, y, z = m['at']; tips = [(round(math.cos(a) * R * .7), round(math.sin(a) * R * .7)) for a in (k * math.pi / 4 for k in range(8))]
        if sum(W().top_at(*((x, z + b) if m['axis'] == 'x' else (x + b, z))) <= y + R + 1 for b, _ in tips) < 6: return 0.0
        return WIND.get(room.weather, .5) * (1 + .2 * math.sin(W().tick_count / 170) + .1 * math.sin(W().tick_count / 53)) * 1.6 * RIM_SPEED / R

    def add_model(p, kind):
        mid = new_id(); f = FACING[W().get_meta(*p) & 3]
        machines()[mid] = {'kind': 'wheel', 'model': kind, 'at': list(p), 'axis': 'x' if f[0] else 'z', 'centre': list(p), 'radius': MODELS[kind], 'blocks': [],
                           'angle': 0.0, 'speed': 0.0, 'target': 0.0, 'brake': False}
        regear(); send(mid)
        who = api.actor()
        if who: checks[mid] = (W().tick_count + 60, who)

    def use_model(x, y, z, w):
        mid = at('wheel', (x, y, z)); who = api.actor()
        if not mid: add_model((x, y, z), name((x, y, z)).split(':')[1]); return True
        m = machines()[mid]; m['brake'] = not m.get('brake'); drive_wheel(mid); room.dirty = True
        tell(who, 'The brake is on.' if m['brake'] else 'The brake is off.')
        if not m['brake'] and who: checks[mid] = (W().tick_count + 60, who)
        return True

    # ----- gearing: shafts, gears and millstones that turn with a wheel -----
    def gears(): return api.data.setdefault('gears', {})       # 'x,y,z' -> [name, axis]
    net = {'list': [], 'dirty': True}

    def regear(): net['dirty'] = True

    def work_out_gears():
        """Which way each gear turns, going out from every wheel. Ends join end to end along one axis. Gears are two blocks
        across: two on parallel shafts mesh two blocks apart, two at right angles mesh one along each other's shaft."""
        net['dirty'] = False
        AX = {'x': 0, 'y': 1, 'z': 2}; at_ = {tuple(map(int, k.split(','))): (n, AX[a]) for k, (n, a) in gears().items()}
        turn = {}
        for mid, m in machines().items():
            if m['kind'] != 'wheel': continue
            todo_ = [(tuple(m['at']), AX[m['axis']], 1, 'axle')]; seen = {tuple(m['at'])}
            while todo_:
                p, ax, s, nm = todo_.pop()
                def reach(q, s2):
                    if q in at_ and q not in seen and q not in turn: seen.add(q); turn[q] = (mid, s2); todo_.append((q, at_[q][1], s2, at_[q][0]))
                for d in (1, -1):
                    q = tuple(p[i] + (d if i == ax else 0) for i in range(3))
                    if q in at_ and at_[q][1] == ax: reach(q, s)
                if not nm.startswith('cog'): continue
                for o in range(3):
                    if o == ax: continue
                    for d in (2, -2):          # parallel shafts
                        q = tuple(p[i] + (d if i == o else 0) for i in range(3))
                        if q in at_ and at_[q][0].startswith('cog') and at_[q][1] == ax: reach(q, -s)
                    for sa in (1, -1):         # at right angles: across by one along each shaft
                        for so in (1, -1):
                            q = tuple(p[i] + (sa if i == ax else so if i == o else 0) for i in range(3))
                            if q in at_ and at_[q][0].startswith('cog') and at_[q][1] == o: reach(q, s * sa * so)
        net['list'] = [[*p, n, 'xyz'[a], *turn.get(p, (None, 0))] for p, (n, a) in at_.items()]
        api.net.send('gears', net['list'])

    def use_axle(x, y, z, w):
        mid = at('wheel', (x, y, z)); who = api.actor()
        if mid: stop_wheel(mid, player=who)
        else: start_wheel((x, y, z), who)
        return True

    def rpm(p):
        """Turns a minute of the wheel whose axle touches p."""
        for d in SIX:
            mid = at('wheel', (p[0] + d[0], p[1] + d[1], p[2] + d[2]))
            if mid: return abs(machines()[mid]['speed']) * 60 / math.tau
        return 0.0

    # ===================== wires =====================
    def wires(p):
        """What a wire is telling the block at p: a number, or None with no wire touching it."""
        s, b = (board.sim, board.built) if board else (None, None)
        if not s or not b: return None
        nets = [b['wire_net'][q] for q in ((p[0] + d[0], p[1] + d[1], p[2] + d[2]) for d in SIX) if q in b['wire_net']]
        return max(s.read(n)[0] for n in nets) if nets else None      # only wires: a speed gauge beside a motor isn't steering it

    def motor_dir(p):
        v = wires(p)
        return {None: 1, 0: 0, 1: 1, 2: -1}.get(v, 0)

    # ===================== lifts =====================
    PLATFORM = names('platform')

    def platform(base, off):
        """The lift's platform where it's parked now: the plates in its layer, and what stands on them (up to 3 high)."""
        x, y, z = base[0], base[1] + 1 + off, base[2]
        if name((x, y, z)) != PLATFORM: return None
        plates, todo_ = {(x, y, z)}, [(x, y, z)]
        while todo_ and len(plates) < 81:
            p = todo_.pop()
            for dx, dz in FACING:
                q = (p[0] + dx, y, p[2] + dz)
                if q not in plates and name(q) == PLATFORM: plates.add(q); todo_.append(q)
        cells = set(plates)
        for px, _, pz in plates:
            for h in (1, 2, 3):
                q = (px, y + h, pz)
                if ground(name(q)): break
                cells.add(q)
        return cells

    def lift_at(p):
        """(id, record) of the lift with its base at p, making the record the first time."""
        mid = at('lift', p)
        if not mid:
            mid = new_id(); machines()[mid] = {'kind': 'lift', 'at': list(p), 'off': 0.0, 'to': 0, 'dir': 0, 'blocks': None}
        return mid, machines()[mid]

    def lift_go(mid, to, player=None):
        """Send a lift to a floor (whole blocks above its lowest)."""
        m = machines()[mid]; to = max(0, min(LIFT_HEIGHT, to))
        if m['blocks'] is None:
            if to == m['off']: return True
            cells = platform(m['at'], int(m['off']))
            if not cells: tell(player, 'This lift has no platform. Put lift platform plates right above its base.'); return False
            m['blocks'] = lift_out(cells, (m['at'][0], m['at'][1] + 1 + int(m['off']), m['at'][2]))
        m['to'], m['dir'] = to, (to > m['off']) - (to < m['off'])
        room.dirty = True; send(mid)
        return True

    def lift_free(m, level):
        """Is there room for the platform at this whole-block height?"""
        x, y, z = m['at'][0], m['at'][1] + 1 + level, m['at'][2]
        return all(0 < y + b[1] < 127 and room_for((x + b[0], y + b[1], z + b[2])) for b in m['blocks'])

    def someone_under(m):
        y = m['at'][1] + 1 + m['off']
        spots = {(m['at'][0] + b[0], m['at'][2] + b[2]) for b in m['blocks'] if b[1] == 0}
        return any((math.floor(p.pos[0]), math.floor(p.pos[2])) in spots and p.pos[1] + 1 < y < p.pos[1] + 2.1 for p in api.players())

    def lift_stop(mid):
        m = machines()[mid]; m['off'] = float(round(m['off']))
        put_back(m['blocks'], (m['at'][0], m['at'][1] + 1 + int(m['off']), m['at'][2]), force=True)
        m['blocks'], m['dir'], m['to'] = None, 0, int(m['off'])
        room.dirty = True; send(mid)

    def tick_lift(mid):
        m = machines()[mid]; v = wires(m['at'])
        if v is not None:                       # a circuit is in charge: 01 up, 10 down, anything else stop at the next whole block
            want = {1: 1, 2: -1}.get(v, 0)
            if want and want != m['dir']: lift_go(mid, LIFT_HEIGHT if want > 0 else 0)
            elif not want and m['dir']:
                near = round(m['off'])
                m['to'] = near if abs(m['off'] - near) < .3 else math.ceil(m['off']) if m['dir'] > 0 else math.floor(m['off'])
                m['dir'] = (m['to'] > m['off']) - (m['to'] < m['off'])
                if m['blocks'] is not None and not m['dir']: lift_stop(mid); return
        if m['blocks'] is None or not m['dir']: return
        if m['dir'] < 0 and someone_under(m): 
            if not m.get('held'): m['held'] = True; send(mid)
            return
        if m.pop('held', None): send(mid)
        nxt = m['off'] + m['dir'] * LIFT_SPEED / 20
        edge = math.ceil(nxt) if m['dir'] > 0 else math.floor(nxt)
        if edge != (math.ceil(m['off']) if m['dir'] > 0 else math.floor(m['off'])) and not lift_free(m, edge):
            m['off'] = float(edge - m['dir']); lift_stop(mid); return      # something is in the shaft
        m['off'] = nxt
        if (m['to'] - m['off']) * m['dir'] <= 1e-6: m['off'] = float(m['to']); lift_stop(mid)
        elif W().tick_count % SYNC == 0: api.net.send('lift', [mid, m['off'], m['to'], m['dir']])

    def floor_of(p):
        """(lift id, its floor) for a call button or floor sensor at p: the nearest lift whose shaft is within 5 blocks."""
        best = None
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                for y in range(p[1], max(0, p[1] - LIFT_HEIGHT), -1):
                    if name((p[0] + dx, y, p[2] + dz)) == names('lift'):
                        d = abs(dx) + abs(dz)
                        if best is None or d < best[0]: best = (d, (p[0] + dx, y, p[2] + dz))
                        break
        if not best: return None, None
        mid, m = lift_at(best[1])
        return mid, max(0, p[1] - 1 - (m['at'][1] + 1))

    def floors():          # {position: (lift id, floor)} of every call button and floor sensor, worked out once
        return api.data.setdefault('floors', {})

    def floor_at(p):
        k = ','.join(map(str, p)); f = floors().get(k)
        if not f or f[0] not in machines():
            f = floors()[k] = list(floor_of(p))
        return f

    def set_calling(p, on):
        w = W(); n = names('call_on' if on else 'call')
        if name(p) != n: w.set_block(*p, w.reg.B[n], w.get_meta(*p))

    def use_call(x, y, z, w):
        p = (x, y, z); mid, fl = floor_at(p)
        if mid is None: tell(api.actor(), 'There\'s no lift near here. Put a lift base at the bottom of a shaft, within 5 blocks.'); return True
        set_calling(p, True)
        if wires(machines()[mid]['at']) is None: lift_go(mid, fl, api.actor())
        return True

    def here(p):
        mid, fl = floor_at(p)
        return mid is not None and abs(machines()[mid]['off'] - fl) < .1

    def ride_lift(mid, player):
        """Right-clicking the platform: on to the next floor with a call button, up and then down again."""
        m = machines()[mid]
        if wires(m['at']) is not None: tell(player, 'A circuit runs this lift. Use the call buttons.'); return
        scan_calls(mid)
        stops = sorted({0} | {f for k, (i, f) in floors().items() if i == mid and f is not None and name(tuple(map(int, k.split(',')))) in (names('call'), names('call_on'))})
        up = [f for f in stops if f > round(m['off'])]
        if len(stops) < 2: tell(player, 'This lift has only one floor. Put a call button on the ground beside the shaft at each floor.'); return
        lift_go(mid, up[0] if up else stops[0], player)

    def use_platform(x, y, z, w):
        for mid, m in list(machines().items()):
            if m['kind'] != 'lift' or m['blocks'] is not None: continue
            if (x, y, z) in (platform(m['at'], int(m['off'])) or ()): ride_lift(mid, api.actor()); return True
        for yy in range(y - 1, max(0, y - LIFT_HEIGHT), -1):       # a lift nobody has used yet
            if name((x, yy, z)) == names('lift'): mid, _ = lift_at((x, yy, z)); ride_lift(mid, api.actor()); return True
        for dx in range(-4, 5):
            for dz in range(-4, 5):
                if name((x + dx, y - 1, z + dz)) == names('lift') and (x, y, z) in (platform((x + dx, y - 1, z + dz), 0) or ()):
                    mid, _ = lift_at((x + dx, y - 1, z + dz)); ride_lift(mid, api.actor()); return True
        tell(api.actor(), 'These plates aren\'t on a lift: there\'s no lift base under them.')
        return True

    def scan_calls(mid):
        """Find the call buttons beside a lift's shaft."""
        x, y, z = machines()[mid]['at']
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                for yy in range(y, min(127, y + LIFT_HEIGHT)):
                    if name((x + dx, yy, z + dz)) in (names('call'), names('call_on')): floor_at((x + dx, yy, z + dz))

    # ===================== carts and boats =====================
    def body_of(p):
        """Everything joined to a seat, except the ground. A set of cells, or a reason it can't move."""
        seen, todo_ = {p}, [p]
        while todo_:
            q = todo_.pop()
            for d in SIX:
                n = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                if n in seen or not loaded(n[0], n[2]) or ground(name(n)): continue
                seen.add(n); todo_.append(n)
                if len(seen) > VEHICLE_BLOCKS or any(max(c[i] for c in seen) - min(c[i] for c in seen) >= VEHICLE_SIZE for i in (0, 1, 2)):
                    return 'It\'s joined to something too big to move. Leave a gap between it and any buildings.'
        return seen

    def start_vehicle(p, player):
        cells = body_of(p)
        if isinstance(cells, str): tell(player, cells); return None
        w = W(); land = sum(name(c) == names('wheel') for c in cells) >= 2
        lo = [min(c[i] for c in cells) for i in (0, 1, 2)]; hi = [max(c[i] for c in cells) for i in (0, 1, 2)]
        afloat = any(w.block_name(c[0] + d[0], c[1] + d[1], c[2] + d[2]) == 'water' for c in cells for d in SIX if d[1] <= 0)
        if not land and not afloat: tell(player, 'Add at least two wheels to drive on land, or build it on water to sail it.'); return None
        ox, oz = (lo[0] + hi[0]) // 2, (lo[2] + hi[2]) // 2
        seats = sorted((c for c in cells if name(c) == names('seat')), key=lambda c: c != p)
        rec = {'kind': 'vehicle', 'pos': [ox + .5, float(lo[1]), oz + .5], 'yaw': 0.0, 'land': land, 'dir': w.get_meta(*p) & 3,
               'half': [round((hi[0] - lo[0] + 1) / 2, 2), round((hi[2] - lo[2] + 1) / 2, 2)], 'tall': hi[1] - lo[1] + 1,
               'seats': [[s[0] - ox, s[1] - lo[1], s[2] - oz] for s in seats]}
        rec['blocks'] = lift_out(cells, (ox, lo[1], oz))
        mid = new_id(); machines()[mid] = rec; room.dirty = True
        return mid

    def park(mid):
        """Turn a vehicle nobody is in back into blocks, on the grid. It stays as it is if there's no room."""
        m = machines()[mid]; turns = round(-m['yaw'] / (math.pi / 2)) % 4
        x, y, z = math.floor(m['pos'][0]), math.floor(m['pos'][1] + .5), math.floor(m['pos'][2])
        if put_back(m['blocks'], (x, y, z), turns) is None: gone(mid)
        else: send(mid)

    def sit(mid, seat, player):
        rs = riders.setdefault(mid, {})
        for i, r in riders.items():
            for s in [s for s, pid in r.items() if pid == player.id]: del r[s]
        seats = machines()[mid]['seats']
        if seat in rs or not 0 <= seat < len(seats): seat = next((i for i in range(len(seats)) if i not in rs), None)
        if seat is None: tell(player, 'Every seat is taken.'); return
        rs[seat] = player.id; send(mid)
        if seat == 0: tell(player, 'You\'re driving: W and S for speed, A and D to turn, Shift to get out.')

    def use_seat(x, y, z, w):
        who = api.actor()
        if who is None: return True
        mid = start_vehicle((x, y, z), who)
        if mid: sit(mid, 0, who)
        return True

    def get_out(player):
        for mid, rs in list(riders.items()):
            mine = [s for s, pid in rs.items() if pid == player.id]
            for s in mine: del rs[s]
            if mine and mid in machines():
                if rs and 0 in mine: rs[0] = rs.pop(min(rs))       # the next rider takes the wheel
                if rs: send(mid)
                else: riders.pop(mid, None); park(mid)

    # ===================== blocks =====================
    B = api.blocks
    B.define('axle', display='Axle (right-click to let its wheel turn)', hardness=1, facing=True, shape='model', on_use=use_axle, connects=False, **looks.AXLE)
    for on in (False, True):
        B.define('motor_on' if on else 'motor', display='Motor (on)' if on else 'Motor (turns a wheel; wire 1 or 2 for each way)', hardness=1, facing=True, shape='model',
                 on_use=use_axle, connects=True, drops='motor', light=3 if on else 0, **looks.motor(on))
        B.define('call_on' if on else 'call', display='Lift call button (lit)' if on else 'Lift call button (stand it on each floor)', hardness=.5, facing=True, shape='model',
                 on_use=use_call, connects=True, drops='call', light=5 if on else 0, **looks.call(on))
    B.define('speed', display='Speed gauge (next to an axle: turns a minute, 4 bits)', hardness=.5, shape='model', connects=True, **looks.SPEED)
    B.define('lift', display='Lift base (bottom of the shaft; wire 1 up, 2 down)', hardness=1.5, shape='model', connects=True, **looks.LIFT)
    B.define('platform', display='Lift platform (right-click to ride)', hardness=1, shape='slab', on_use=use_platform,
             texture={'top': looks.PLATE_TOP, 'side': looks.PLATE_SIDE, 'bottom': looks.IRON})
    B.define('floor', display='Lift floor sensor (1 when the platform is level with it)', hardness=.5, shape='model', connects=True, **looks.FLOOR)
    B.define('seat', display='Driver\'s seat (right-click to drive)', hardness=.8, facing=True, shape='model', on_use=use_seat, **looks.SEAT)
    B.define('wheel', display='Cart wheel', hardness=.8, facing=True, shape='model', **looks.WHEEL)

    for kind, disp in (('water_wheel', 'Water wheel (7 blocks across; right-click for its brake)'), ('water_wheel_big', 'Large water wheel (10 blocks across)'),
                       ('sails', 'Windmill sails (15 blocks across; right-click for the brake)')):
        B.define(kind, display=disp, hardness=1, facing=True, shape='model', on_use=use_model, **looks.wheelish('sails' if kind == 'sails' else 'wheel'))
    for kind, disp in (('shaft', 'Shaft (carries a wheel\'s turning along)'), ('shaft_up', 'Upright shaft'), ('cog', 'Gear (upright, two blocks across)'), ('cog_flat', 'Gear (lying flat)')):
        B.define(kind, display=disp, hardness=.8, facing=GEARS[kind] is None, shape='model', **looks.wheelish(kind.split('_')[0], up=GEARS[kind] == 'y'))
    B.define('millstone', display='Millstone (turns on an upright shaft; right-click to grind)', hardness=2, shape='model', **looks.MILLSTONE)
    W_quern = room.registry.block(names('millstone')); W_quern.station = 'quern'      # grinds what a quern does

    R = api.recipes.add
    R(('water_wheel', 1), ['ppp', 'pap', 'ppp'], {'p': 'planks', 'a': 'axle'})
    R(('water_wheel_big', 1), ['lpl', 'pwp', 'lpl'], {'l': 'log', 'p': 'planks', 'w': 'water_wheel'})
    R(('sails', 1), ['w w', ' a ', 'w w'], {'w': 'wool', 'a': 'axle'})
    R(('shaft', 4), ['l', 'l'], {'l': 'log'})
    R(('shaft_up', 1), shapeless=['shaft'])
    R(('cog', 1), [' p ', 'psp', ' p '], {'p': 'planks', 's': 'shaft'})
    R(('cog_flat', 1), shapeless=['cog'])
    R(('millstone', 1), ['s', 'u'], {'s': 'stone', 'u': 'shaft_up'})
    R(('axle', 1), ['i', 'l', 'i'], {'i': 'iron_plate', 'l': 'log'})
    R(('motor', 1), ['pwp', 'waw', 'pwp'], {'p': 'iron_plate', 'w': 'iron_wire', 'a': 'axle'})
    R(('speed', 1), ['g', 'p'], {'g': 'glass_pane', 'p': 'iron_plate'})
    R(('lift', 1), ['ppp', 'rmr', 'ppp'], {'p': 'iron_plate', 'r': 'iron_rod', 'm': 'motor'})
    R(('platform', 6), ['ppp', 'nnn'], {'p': 'iron_plate', 'n': 'planks'})
    R(('call', 1), ['w', 'r'], {'w': 'iron_wire', 'r': 'iron_rod'})
    R(('floor', 1), ['g', 'w', 'r'], {'g': 'glass_pane', 'w': 'iron_wire', 'r': 'iron_rod'})
    R(('seat', 1), ['p  ', 'ppr'], {'p': 'planks', 'r': 'iron_rod'})
    R(('wheel', 2), [' n ', 'nrn', ' n '], {'n': 'planks', 'r': 'iron_rod'})

    if board:
        cat = board.cat
        cat.add('machines:motor', {'kind': 'sink', 'display': 'Motor (0 stop, 1 forward, 2 back)', 'ports': [('all', 'in', 'a')], 'in_chips': False}, [names('motor'), names('motor_on')])
        cat.add('machines:lift', {'kind': 'sink', 'display': 'Lift base (0 stop, 1 up, 2 down)', 'ports': [('all', 'in', 'a')], 'in_chips': False}, [names('lift')])
        src = lambda fam, display, read, blocks: cat.add(f'machines:{fam}', {'kind': 'src', 'display': display, 'ports': [('all', 'out', 'y')], 'in_chips': False,
                                                                             'read': lambda b, c: read(c['pos'])}, blocks)
        src('speed', 'Speed gauge (turns a minute)', lambda p: (min(15, round(rpm(p))), 4), [names('speed')])
        src('call', 'Call button (1 until the lift comes)', lambda p: (int(name(p) == names('call_on')), 1), [names('call'), names('call_on')])
        src('floor', 'Floor sensor (1: the platform is here)', lambda p: (int(here(p)), 1), [names('floor')])
        def motor_lit(b, c): return motor_dir(c['pos']) != 0 and at('wheel', c['pos']) is not None
        cat.specs['machines:motor']['lit'] = motor_lit

    # ===================== running =====================
    @api.on('tick')
    def tick(n):
        while todo: todo.pop()()
        for mid in [i for i, c in checks.items() if c[0] <= n]: check_wheel(mid, checks.pop(mid)[1])
        if net['dirty']: work_out_gears()
        for mid in list(machines()):
            m = machines().get(mid)
            if not m: continue
            if m['kind'] == 'wheel':
                if n % 20 == int(mid) % 20 or name(m['at']).startswith(names('motor')) and n % 4 == 0: drive_wheel(mid)
                m['speed'] += (m['target'] - m['speed']) * .04
                if abs(m['speed']) < .002 and not m['target']: m['speed'] = 0.0
                m['angle'] = (m['angle'] + m['speed'] / 20) % math.tau
                if m['speed'] and n % (SYNC * 3) == 0: api.net.send('turn', [mid, m['angle'], m['speed'], m['target']])
            elif m['kind'] == 'lift': tick_lift(mid)
        if n % 10 == 0:
            for k, (mid, fl) in list(floors().items()):       # a call button goes out when the lift is there
                p = tuple(map(int, k.split(',')))
                if not loaded(p[0], p[2]): continue
                nm = name(p)
                if nm not in (names('call'), names('call_on'), names('floor')): del floors()[k]; continue
                if nm == names('call_on') and mid in machines() and here(p) and machines()[mid]['blocks'] is None: set_calling(p, False)

    @api.on('block_change')
    def changed(e):
        p = (e['x'], e['y'], e['z'])
        if e['to'].split('_on')[0] == e['from'].split('_on')[0]: return
        a, b = (n.split(':')[1] if n.startswith('machines:') else '' for n in (e['from'], e['to']))
        if a in GEARS: gears().pop(','.join(map(str, p)), None); regear()
        if b in GEARS: f = FACING[e['meta'] & 3]; gears()[','.join(map(str, p))] = [b, GEARS[b] or ('x' if f[0] else 'z')]; regear()
        if a in MODELS and at('wheel', p): gone(at('wheel', p))
        if b in MODELS and not at('wheel', p): add_model(p, b)
        if e['from'] in (names('axle'), names('motor'), names('motor_on')) and at('wheel', p):
            todo.append(lambda: at('wheel', p) and stop_wheel(at('wheel', p), force=True))
        elif e['from'] == names('lift') and at('lift', p):
            def drop():
                mid = at('lift', p)
                if not mid: return
                if machines()[mid]['blocks'] is not None: lift_stop(mid)
                gone(mid)
            todo.append(drop)
        elif e['to'] == names('lift'): floors().clear()

    @api.net.on('hello')
    def hello(data, player):
        for mid in machines(): send(mid, to=player)
        api.net.send('gears', net['list'], to=player)

    @api.net.on('use')
    def use(data, player):
        """Right-click on a moving machine: ride a lift on, or take a seat."""
        m = machines().get(str((data or {}).get('id')))
        if not m: return
        if m['kind'] == 'lift': ride_lift(str(data['id']), player)
        elif m['kind'] == 'vehicle': sit(str(data['id']), int(data.get('seat') or 0), player)

    @api.net.on('drive')
    def drive(data, player):
        """The driver's browser says where the vehicle is now."""
        mid = str(data.get('id')); m = machines().get(mid)
        if not m or m['kind'] != 'vehicle' or riders.get(mid, {}).get(0) != player.id: return
        pos, yaw = [float(v) for v in data['pos']], float(data['yaw'])
        if len(pos) != 3 or not all(math.isfinite(v) for v in (*pos, yaw)) or math.dist(pos, m['pos']) > 8: send(mid, to=player); return
        m['pos'], m['yaw'] = pos, yaw % math.tau; room.dirty = True
        for p in api.players():
            if p.id != player.id: api.net.send('vehicle', [mid, *pos, m['yaw']], to=p)

    @api.net.on('out')
    def out(data, player): get_out(player)

    @api.on('player_leave')
    def left(player): get_out(player)

    @api.command('machines', 'The machines moving in this world. Staff: /machines stop puts them all back as blocks')
    def command(args, ctx):
        if args[:1] == ['stop'] and ctx.player.staff:
            n = 0
            for mid, m in list(machines().items()):
                if m.get('blocks') is None or m.get('brake'): continue
                n += 1
                if m['kind'] == 'wheel': stop_wheel(mid, force=True)
                elif m['kind'] == 'lift': lift_stop(mid)
                else: riders.pop(mid, None); park(mid)
            return f'{n} machine{"" if n == 1 else "s"} stopped.'
        moving = [m for m in machines().values() if m.get('blocks') is not None]
        about = {'wheel': lambda m: f'wheel at {m["at"][0]}, {m["at"][1]}, {m["at"][2]}: {abs(m["speed"]) * 60 / math.tau:.1f} turns a minute',
                 'lift': lambda m: f'lift at {m["at"][0]}, {m["at"][2]}: {m["off"]:.1f} up', 'vehicle': lambda m: f'{"cart" if m["land"] else "boat"} at {m["pos"][0]:.0f}, {m["pos"][2]:.0f}'}
        return '\n'.join(about[m['kind']](m) for m in moving) or 'Nothing is moving.'

    api.machines = {'all': machines, 'start_wheel': start_wheel, 'rpm': rpm}
