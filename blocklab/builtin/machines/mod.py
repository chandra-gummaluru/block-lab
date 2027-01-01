"""Machines: groups of blocks that move. Water wheels and windmills on an axle, motors, lifts, ropes, carts and boats.

How it works. A machine at rest is ordinary blocks. When it starts, its blocks are lifted out of the world into a
record in api.data (so they are saved with it) and every browser is told to draw them as one moving body; when it
stops, they are put back. This file decides what moves, how fast and where; client.js draws it, carries whoever
stands on it, and steers for the driver.

  wheel    {'at': axle, 'model': a ready-made wheel or None, 'axis': 'x'|'z', 'centre', 'blocks', 'angle', 'speed', 'target'}   turns about its centre
  lift     {'at': base, 'off': blocks above its lowest floor, 'to', 'dir', 'blocks' or None when it's parked as blocks}
  rope     {'at': pulley, 'dir4': the way it faces, 'crank': its crank or None, 'off': how far down, 'to', 'dir': 1 down, -1 up,
            'blocks' or None when the load is ordinary blocks (or nothing hangs there)}
  vehicle  {'pos', 'yaw', 'blocks', 'seats', 'land'}, or for a ready-made boat 'model' for the blocks and seats; riders are not saved

Shafts, gears and millstones stay blocks. The ones joined to a wheel turn with it (see gearing below).

With circuits, motors and lifts read wires, and the speed gauge, call buttons and floor sensors drive them.
"""

import math
import re
import belts
import looks
import piston
from blocklab import kit
import builds

SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))
# what the ground is made of: a machine never takes these with it
GROUND = {
    'air',
    'water',
    'grass',
    'dirt',
    'stone',
    'sand',
    'red_sand',
    'gravel',
    'clay',
    'bedrock',
    'snow',
    'snow_block',
    'ice',
    'farmland',
    'farmland_wet',
    'leaves',
    'spruce_leaves',
    'jungle_leaves',
    'vine',
    'cactus',
    'lily_pad',
}
# walls and dams: a wheel can brush past these, but they're never part of it
MASONRY = re.compile(
    r'cobblestone|brick|rubble|concrete|polished|terracotta|(^|_)(granite|diorite|andesite|basalt|limestone|sandstone|slate|marble|shale)(_|$)'
)
WHEEL_RADIUS, WHEEL_BLOCKS, VEHICLE_BLOCKS, VEHICLE_SIZE = 12, 500, 160, 11
RIM_SPEED = 2.0  # blocks per second at the rim of a wheel in a good stream
MOTOR_SPEED = 1.2  # radians per second
LIFT_SPEED, LIFT_HEIGHT = 2.5, 80
ROPE_SPEED, ROPE_LENGTH, ROPE_BLOCKS = 1.5, 40, 27  # blocks per second; the longest rope; the most blocks it can lift
# the usual wind in each weather; it rises and drops around that
WIND = {'clear': 0.5, 'cloudy': 0.6, 'windy': 1.2, 'fog': 0.2, 'drizzle': 0.7, 'rain': 0.85, 'storm': 1.4}
ENOUGH_WIND = 0.3  # sails stand still in less
POWER_SPEED = 0.05  # radians per second a generator needs
MODELS = {'water_wheel': 3.5, 'water_wheel_big': 5.0, 'sails': 7.5}  # ready-made wheels, and how far out they reach
# name -> its axis (None: the way it faces)
GEARS = {'shaft': None, 'shaft_up': 'y', 'cog': None, 'cog_flat': 'y', 'millstone': 'y', 'generator': None}
TROUGHS = 200  # the most troughs one wheel can keep full
SYNC = 40  # ticks between corrections sent to browsers


# Ready-made boats: how many they seat, and how many things the hold takes. They're vehicles that never turn into
# blocks: 'model' says which, and client.js knows how each is put together
BOATS = {'rowboat': (4, 0), 'cargo_boat': (2, 27)}


def define_boats(api):
    """Rowing boats: the things in your hand, their recipes, and the pieces they're drawn with. The tutorial has them
    too (mods.tutorial_parts).
    """
    api.items.define('rowboat', display='Rowing boat (put it on water; holds four)', stack=1, icon=looks.BOAT_ICON)
    api.items.define(
        'cargo_boat', display='Cargo boat (holds two, and as much as a chest)', stack=1, icon=looks.CARGO_ICON
    )
    for n, _, _, parts in looks.boat_blocks():
        api.blocks.define(n, display='Boat', shape='model', parts=parts, texture=looks.BOAT_TEX, listed=False)
    api.recipes.add(('rowboat', 1), ['s s', 'p p', 'ppp'], {'p': 'planks', 's': 'stick'})
    api.recipes.add(('cargo_boat', 1), ['c', 'b'], {'c': 'oak_chest', 'b': 'rowboat'})


def setup(api):
    room = api._host.room
    circuits = api._host.mods.get('circuits')
    board = circuits.circuits if circuits else None
    names = lambda n: f'machines:{n}'
    riders = {}  # vehicle id -> {seat index: player id}
    checks = {}  # wheel id -> (when, player): tell them if nothing is turning it by then
    todo = []  # work left for the next tick (stopping a machine whose axle broke)

    def machines():
        return api.data.setdefault('machines', {})

    def new_id():
        api.data['next'] = api.data.get('next', 0) + 1
        return str(api.data['next'])

    def W():
        return room.world

    def name(p):
        return W().block_name(*p)

    def tell(player, text):
        if player:
            api.chat(text, to=player)

    def loaded(x, z):
        return (int(x) >> 4, int(z) >> 4) in W().chunks

    def ground(n):
        b = W().reg.blocks[W().reg.B[n]]
        return n in GROUND or b.liquid or b.cross or n.endswith('_ore')

    def room_for(p):  # a block can be put back here
        b = W().reg.blocks[W().get_block(*p)]
        return b.id == 0 or b.liquid or b.cross

    def stuck(cells, player):
        """Something in it can't be taken out of its place (locks.py)."""
        if any(W().locked(c) for c in cells):
            tell(player, 'Part of it is locked in place.')
            return True
        return False

    # ===================== lifting blocks out and putting them back =====================
    def lift_out(cells, origin):
        """Take these blocks out of the world. Returns [[dx, dy, dz, name, meta]] around origin, and for a box its slots. Cells beside standing
        water fill with it.
        """
        w, out = W(), []
        cells = sorted(cells)
        inside = set(cells)
        for p in cells:
            out.append([p[0] - origin[0], p[1] - origin[1], p[2] - origin[2], w.block_name(*p), w.get_meta(*p)])
            # what's in a chest goes with it
            slots = w.boxes.pop(','.join(map(str, p)), None)
            if slots and any(slots):
                out[-1].append(slots)

        def wet(p):  # standing water beside it
            return any(
                w.block_name(*q) == 'water' and w.get_meta(*q) == 0
                for q in ((p[0] + dx, p[1] + dy, p[2] + dz) for dx, dy, dz in SIX if not dy)
                if q not in inside
            )

        flood = {p for p in cells if wet(p)}
        grown = True
        while grown:  # and on through the machine, level by level (a boat's hull)
            more = {
                p for p in inside - flood if any((p[0] + dx, p[1], p[2] + dz) in flood for dx, _, dz in SIX if dx or dz)
            }
            grown = bool(more)
            flood |= more
        for p in reversed(cells):
            w.set_block(*p, w.reg.B['water' if p in flood else 'air'])
        return out

    def put_back(blocks, origin, turns=0, force=False):
        """Blocks back into the world, turned clockwise (seen from above). None if it worked, or the first place
        that's taken.
        """
        w, reg, cells = W(), W().reg, []
        for dx, dy, dz, n, m, *box in blocks:
            for _ in range(turns):
                dx, dz = -dz, dx
            b = reg.blocks[reg.B[n]] if n in reg.B else None
            if b is None:
                continue
            if turns and (b.facing or b.shape in ('stairs', 'model')):
                m = ((m & 3) + turns & 3) | (m & ~3)
            p = (origin[0] + dx, origin[1] + dy, origin[2] + dz)
            w.chunk(p[0] >> 4, p[2] >> 4)
            if not room_for(p) or not 0 < p[1] < 127:
                if not force:
                    return p
                if box:
                    room.spill(p, [s for s in box[0] if s])
                continue
            cells.append((p, b.id, m, box))
        for p, bid, m, box in sorted(cells, key=lambda c: c[0][1]):
            w.set_block(*p, bid, m)
            if box:
                api.boxes.set(p, box[0])
        room.dirty = True
        return None

    def dip(mid, origin):
        """Whatever holds water (a pail, or any block with `fills`) fills when a machine carries it into water. True
        if something did.
        """
        m, w, got = machines()[mid], W(), False
        for b in m['blocks'] or ():
            full = w.reg.block(b[3]).extra.get('fills')
            if (
                full
                and w.block_name(
                    math.floor(origin[0] + b[0]), math.floor(origin[1] + b[1] + 0.4), math.floor(origin[2] + b[2])
                )
                == 'water'
            ):
                b[3] = full
                got = True
        # rev: browsers draw it again
        if got:
            m['rev'] = m.get('rev', 0) + 1
            room.dirty = True
            send(mid)
        return got

    def blocks_first():
        """Browsers get the blocks that came back before the moving body goes, so nobody falls through a lift that has
        just stopped.
        """
        if room.pending:
            room.broadcast({'t': 'blocks', 'list': room.pending})
            room.pending = []

    def send(mid, to=None):
        m = machines().get(mid)
        if m and m.get('blocks') is None:
            blocks_first()
        if not m:
            api.net.send('gone', mid, to=to)
            return
        api.net.send('machine', {'id': mid, **{k: v for k, v in m.items()}, 'riders': riders.get(mid, {})}, to=to)

    def gone(mid):
        machines().pop(mid, None)
        riders.pop(mid, None)
        room.dirty = True
        regear()
        blocks_first()
        api.net.send('gone', mid)

    def at(kind, p):
        return next((i for i, m in machines().items() if m['kind'] == kind and m.get('at') == list(p)), None)

    # ===================== wheels: water, wind and motors =====================
    def plane(centre, axis):
        """The blocks of a wheel: joined (corners count) in the flat sheet across the axle, through its centre."""
        fixed = lambda n: ground(n) or bool(MASONRY.search(n))
        if fixed(name(centre)):
            return None
        seen, todo_ = {centre}, [centre]
        while todo_:
            p = todo_.pop()
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = (p[0], p[1] + a, p[2] + b) if axis == 'x' else (p[0] + b, p[1] + a, p[2])
                    if q in seen or not loaded(q[0], q[2]) or fixed(name(q)):
                        continue
                    if max(abs(q[i] - centre[i]) for i in range(3)) > WHEEL_RADIUS or len(seen) >= WHEEL_BLOCKS:
                        return 'big'
                    seen.add(q)
                    todo_.append(q)
        return seen

    def find_wheel(p):
        """The wheel on an axle: on its front or its back. With blocks on both sides, it's the side that stands free:
        a wall has other blocks behind it, a wheel doesn't.
        """
        fx, fz = FACING[W().get_meta(*p) & 3]
        axis = 'x' if fx else 'z'
        got = [(c, plane(c, axis)) for c in ((p[0] + fx, p[1], p[2] + fz), (p[0] - fx, p[1], p[2] - fz))]
        good = [(c, s) for c, s in got if isinstance(s, set) and len(s) >= 5]

        def held(cells):  # how much of it has something solid against its face (other than the axle)
            faces = [(c[0] + s * abs(fx), c[1], c[2] + s * abs(fz)) for c in cells for s in (1, -1)]
            return sum(q != p and not ground(name(q)) for q in faces) / len(cells)

        if good:
            return axis, *min(good, key=lambda g: held(g[1]))
        return axis, None, ('big' if any(s == 'big' for _, s in got) else None)

    def start_wheel(p, player=None):
        axis, centre, cells = find_wheel(p)
        if not centre:
            tell(
                player,
                'Everything this axle touches is joined to something bigger. Leave a gap around the wheel.'
                if cells == 'big'
                else 'Build a wheel against the end of the axle first: flat, one block thick, with the axle at its middle.',
            )
            return
        if any(names(n) == name(c) for c in cells for n in ('axle', 'motor')):
            tell(player, 'There\'s another axle in the wheel.')
            return
        if stuck(cells, player):
            return
        mid = new_id()
        r = max(math.dist(c, centre) for c in cells)
        machines()[mid] = {
            'kind': 'wheel',
            'at': list(p),
            'axis': axis,
            'centre': list(centre),
            'radius': round(r, 2),
            'blocks': lift_out(cells, centre),
            'angle': 0.0,
            'speed': 0.0,
            'target': 0.0,
        }
        room.dirty = True
        regear()
        drive_wheel(mid)
        send(mid)
        # (water needs a moment to reach it)
        if player and name(p) == names('axle'):
            checks[mid] = (W().tick_count + 60, player)

    def check_wheel(mid, player):
        m = machines().get(mid)
        if m and m.get('model'):
            bad = in_the_way(m)
            if bad:
                tell(player, f'It can\'t turn: there\'s a block in its way at {bad[0]}, {bad[1]}, {bad[2]}.')
                return
            if not m['target'] and not m.get('brake'):
                tell(
                    player,
                    'Nothing is turning it. '
                    + (
                        'Sails need open sky above them.'
                        if m['model'] == 'sails'
                        else 'It needs falling or flowing water at its rim.'
                    ),
                )
            return
        if m and not m['target'] and player.id in room.players:
            tell(
                player,
                'The wheel is free to turn, but nothing is pushing it. It needs moving water on its rim, or wool sails high in the open.',
            )

    def stop_wheel(mid, force=False, player=None):
        m = machines()[mid]
        if m.get('model'):
            m['brake'] = True
            drive_wheel(mid)
            return
        bad = put_back(m['blocks'], m['centre'], force=force)
        if bad:
            tell(player, f'Something is in the wheel\'s way at {bad[0]}, {bad[1]}, {bad[2]}.')
            return
        gone(mid)

    def flow(p):
        """The push of the water at p: (x, y, z), or None if it's still."""
        w = W()
        if w.block_name(*p) != 'water':
            return None
        m = w.get_meta(*p)
        if m == 0:
            return None
        level = 0 if m == 8 else m
        fx = fz = 0
        for dx, dz in FACING:
            q = (p[0] + dx, p[1], p[2] + dz)
            if w.block_name(*q) != 'water':
                continue
            lm = w.get_meta(*q)
            l = 0 if lm in (0, 8) else lm
            if m != 8 and l < level:
                fx -= dx
                fz -= dz
            elif l > level:
                fx += dx
                fz += dz
        falling = (
            m == 8 or w.block_name(p[0], p[1] - 1, p[2]) in ('air', 'water') and w.get_meta(p[0], p[1] - 1, p[2]) == 8
        )
        n = math.hypot(fx, fz) or 1
        return (0 if falling else 0.6 * fx / n, -1.0 if falling else 0, 0 if falling else 0.6 * fz / n)

    def water_torque(m):
        cx, cy, cz = m['centre']
        R = m['radius']
        t = 0.0
        for a in range(-int(R) - 2, int(R) + 3):
            for b in range(-int(R) - 2, int(R) + 3):
                if not max(0.5, R * 0.5) <= math.hypot(a, b) <= R + 1.1:
                    continue
                p = (cx, cy + a, cz + b) if m['axis'] == 'x' else (cx + b, cy + a, cz)
                f = flow(p)
                if not f:
                    continue
                t += a * f[2] - b * f[1] if m['axis'] == 'x' else b * f[1] - a * f[0]
        return t

    def wind():
        """How hard it's blowing. In clear weather there's a lull of a minute or two every few minutes; rain and
        storms always have enough.
        """
        t = W().tick_count
        w = room.weather if room.weather in WIND else 'clear'
        slow, gust = (0.34, 0.1) if w == 'clear' else (0.15, 0.12)
        return WIND[w] + slow * math.sin(t / 1100 + 1) + gust * math.sin(t / 170 + 0.5)

    def blowing():  # what the sails feel
        v = wind()
        return v if v >= ENOUGH_WIND else 0.0

    def wind_torque(m):
        sails = [b for b in m['blocks'] if b[3] == 'wool' or b[3].endswith('_wool')]
        if len(sails) < 4:
            return 0.0
        cx, cy, cz = m['centre']
        d = (1, 0) if m['axis'] == 'x' else (0, 1)
        open_ = 0
        for x, y, z, *_ in sails:
            p = (cx + x, cy + y, cz + z)
            open_ += (
                any(
                    all(name((p[0] + s * k * d[0], p[1], p[2] + s * k * d[1])) == 'air' for k in (1, 2, 3))
                    for s in (1, -1)
                )
                and W().top_at(p[0], p[2]) <= cy + m['radius'] + 1
            )
        if open_ < len(sails) * 0.6:
            return 0.0
        return blowing() * min(1.0, open_ / 12)

    def drive_wheel(mid):
        """How fast the wheel wants to turn now."""
        m = machines()[mid]
        R = max(1.0, m['radius'])
        if not loaded(m['at'][0], m['at'][2]):
            return
        old = m['target']
        model = m.get('model')
        if model:
            m['target'] = 0.0 if m.get('brake') or in_the_way(m) else model_speed(m)
        elif name(m['at']).startswith(names('motor')):
            m['target'] = MOTOR_SPEED * motor_dir(tuple(m['at']))
        else:
            t = water_torque(m) / R
            m['target'] = max(-1.0, min(1.0, t)) * RIM_SPEED / R if abs(t) > 0.15 else wind_torque(m) * RIM_SPEED / R
        m['target'] = round(m['target'], 3)
        if abs(m['target'] - old) > 0.02 or (m['target'] == 0) != (old == 0):
            room.dirty = True
            api.net.send('turn', [mid, m['angle'], m['speed'], m['target']])

    # ----- ready-made wheels: one block, drawn round -----
    def in_the_way(m):
        """The first solid block inside a ready-made wheel, if there is one."""
        x, y, z = m['at']
        R = m['radius'] - 0.45
        for a in range(-int(R) - 1, int(R) + 2):
            for b in range(-int(R) - 1, int(R) + 2):
                if not a and not b or math.hypot(a, b) > R:
                    continue
                p = (x, y + a, z + b) if m['axis'] == 'x' else (x + b, y + a, z)
                if not room_for(p) and not name(p).startswith('machines:'):
                    return p
        return None

    def model_speed(m):
        R = m['radius']
        if m['model'] != 'sails':
            t = water_torque(m) / R
            return max(-1.0, min(1.0, t)) * RIM_SPEED / R if abs(t) > 0.15 else 0.0
        x, y, z = m['at']
        tips = [
            (round(math.cos(a) * R * 0.7), round(math.sin(a) * R * 0.7)) for a in (k * math.pi / 4 for k in range(8))
        ]
        if sum(W().top_at(*((x, z + b) if m['axis'] == 'x' else (x + b, z))) <= y + R + 1 for b, _ in tips) < 6:
            return 0.0
        return blowing() * 1.6 * RIM_SPEED / R

    def add_model(p, kind):
        mid = new_id()
        f = FACING[W().get_meta(*p) & 3]
        machines()[mid] = {
            'kind': 'wheel',
            'model': kind,
            'at': list(p),
            'axis': 'x' if f[0] else 'z',
            'centre': list(p),
            'radius': MODELS[kind],
            'blocks': [],
            'angle': 0.0,
            'speed': 0.0,
            'target': 0.0,
            'brake': False,
        }
        regear()
        send(mid)
        who = api.actor()
        if who:
            checks[mid] = (W().tick_count + 60, who)

    def use_model(x, y, z, w):
        mid = at('wheel', (x, y, z))
        who = api.actor()
        if not mid:
            add_model((x, y, z), name((x, y, z)).split(':')[1])
            return True
        m = machines()[mid]
        m['brake'] = not m.get('brake')
        drive_wheel(mid)
        room.dirty = True
        tell(who, 'The brake is on.' if m['brake'] else 'The brake is off.')
        if not m['brake'] and who:
            checks[mid] = (W().tick_count + 60, who)
        return True

    # ----- lifting water: a turning wheel with buckets dips them in water and tips them into a trough beside its top
    # -----
    TROUGH, TROUGH_WET = names('trough'), names('trough_wet')

    def scoops(m):
        """Is this wheel lifting water now? It has to be turning, have buckets (a ready-made water wheel does; a built
        one needs pails on it), and reach water at the bottom.
        """
        if abs(m['speed']) < 0.05 or m.get('model') == 'sails':
            return False
        if not m.get('model') and not any(
            W().reg.block(b[3]).extra.get(k) for b in m['blocks'] for k in ('fills', 'empties')
        ):
            return False
        cx, cy, cz = m['centre']
        R = m['radius']
        r = round(R)
        for a in range(-r - 1, -max(1, r - 2)):
            for b in range(-(r // 2), r // 2 + 1):
                if (
                    math.hypot(a, b) <= R + 0.6
                    and name((cx, cy + a, cz + b) if m['axis'] == 'x' else (cx + b, cy + a, cz)) == 'water'
                ):
                    return True
        return False

    def spill_troughs(m):
        """The troughs its buckets empty into: one or two blocks to either side of it, near the top."""
        cx, cy, cz = m['centre']
        r = round(m['radius'])
        out = set()
        for a in range(max(1, r - 2), r + 1):
            for b in range(-(r // 2) - 1, r // 2 + 2):
                for s in (-2, -1, 1, 2):
                    p = (cx + s, cy + a, cz + b) if m['axis'] == 'x' else (cx + b, cy + a, cz + s)
                    if name(p) in (TROUGH, TROUGH_WET):
                        out.add(p)
        return out

    def runs_to(p):
        """Where the water in a trough goes next: troughs beside it, and troughs and pails beside it one lower."""
        for dx, dz in FACING:
            q = (p[0] + dx, p[1], p[2] + dz)
            if name(q) in (TROUGH, TROUGH_WET):
                yield q
            elif name(q) == 'air':
                q = (q[0], q[1] - 1, q[2])
                if name(q) in (TROUGH, TROUGH_WET) or W().reg.block(name(q)).extra.get('fills'):
                    yield q

    def run_troughs():
        """Every few ticks the water gets one trough further, or dries up behind a wheel that stopped."""
        w, wet = W(), {tuple(p) for p in api.data.get('wet', [])}
        starts = set()
        for m in machines().values():
            if m['kind'] == 'wheel' and loaded(m['at'][0], m['at'][2]):
                on = scoops(m)
                into = spill_troughs(m) if on else ()
                if bool(into) != bool(m.get('pours')):
                    m['pours'] = bool(into)
                    api.net.send('pours', [next(i for i, x in machines().items() if x is m), sorted(into)[:3]])
                starts |= set(into)
        if not starts and not wet:
            return
        fed, todo_ = set(), sorted(starts)
        while todo_ and len(fed) < TROUGHS:  # everything it can reach, going out from the wheels
            p = todo_.pop(0)
            if p in fed:
                continue
            fed.add(p)
            if p in starts or p in wet:
                todo_ += [q for q in runs_to(p) if q not in fed]
        for p in fed - wet:
            b = w.reg.block(name(p))
            if name(p) == TROUGH:
                w.set_block(*p, w.reg.B[TROUGH_WET])
                wet.add(p)
            elif b.extra.get('fills'):
                w.set_block(*p, w.reg.B[b.extra['fills']])
        dry = {p for p in wet if p not in fed and loaded(p[0], p[2])}
        for p in dry:
            if name(p) == TROUGH_WET:
                w.set_block(*p, w.reg.B[TROUGH])
        api.data['wet'] = [list(p) for p in sorted(wet - dry) if not loaded(p[0], p[2]) or name(p) == TROUGH_WET]

    # ----- gearing: shafts, gears and millstones that turn with a wheel -----
    # 'x,y,z' -> [name, axis]
    def gears():
        return api.data.setdefault('gears', {})

    net = {'list': [], 'dirty': True}

    def regear():
        net['dirty'] = True

    def work_out_gears():
        """Which way each gear turns, going out from every wheel. Ends join end to end along one axis. Gears are two
        blocks across: two on parallel shafts mesh two blocks apart, two at right angles mesh one along each
        other's shaft.
        """
        net['dirty'] = False
        AX = {'x': 0, 'y': 1, 'z': 2}
        at_ = {tuple(map(int, k.split(','))): (n, AX[a]) for k, (n, a) in gears().items()}
        turn = {}
        for mid, m in machines().items():
            if m['kind'] != 'wheel':
                continue
            todo_ = [(tuple(m['at']), AX[m['axis']], 1, 'axle')]
            seen = {tuple(m['at'])}
            while todo_:
                p, ax, s, nm = todo_.pop()

                def reach(q, s2):
                    if q in at_ and q not in seen and q not in turn:
                        seen.add(q)
                        turn[q] = (mid, s2)
                        todo_.append((q, at_[q][1], s2, at_[q][0]))

                for d in (1, -1):
                    q = tuple(p[i] + (d if i == ax else 0) for i in range(3))
                    if q in at_ and at_[q][1] == ax:
                        reach(q, s)
                if not nm.startswith('cog'):
                    continue
                for o in range(3):
                    if o == ax:
                        continue
                    for d in (2, -2):  # parallel shafts
                        q = tuple(p[i] + (d if i == o else 0) for i in range(3))
                        if q in at_ and at_[q][0].startswith('cog') and at_[q][1] == ax:
                            reach(q, -s)
                    for sa in (1, -1):  # at right angles: across by one along each shaft
                        for so in (1, -1):
                            q = tuple(p[i] + (sa if i == ax else so if i == o else 0) for i in range(3))
                            if q in at_ and at_[q][0].startswith('cog') and at_[q][1] == o:
                                reach(q, s * sa * so)
        net['list'] = [[*p, n, 'xyz'[a], *turn.get(p, (None, 0))] for p, (n, a) in at_.items()]
        api.net.send('gears', net['list'])

    def turning(p):
        """Is the generator at p being turned? By wind or water: a motor can't make its own electricity."""
        g = next((g for g in net['list'] if tuple(g[:3]) == p), None)
        m = g and machines().get(g[5])
        return bool(m) and abs(m['speed']) >= POWER_SPEED and not name(m['at']).startswith(names('motor'))

    def run_generators():
        w, on = W(), False
        for k, (n, _) in list(gears().items()):
            if n != 'generator':
                continue
            p = tuple(map(int, k.split(',')))
            # far from everyone: as it was
            if not loaded(p[0], p[2]):
                on |= bool(api.data.get('power'))
                continue
            t = turning(p)
            on |= t
            want = names('generator_on' if t else 'generator')
            if name(p) != want and name(p).startswith(names('generator')):
                w.set_block(*p, w.reg.B[want], w.get_meta(*p))
        if api.data.get('needs_power') and on != api.data.get('power'):
            api.net.send('power', on)
        api.data['power'] = on

    def use_axle(x, y, z, w):
        mid = at('wheel', (x, y, z))
        who = api.actor()
        if mid:
            stop_wheel(mid, player=who)
        else:
            start_wheel((x, y, z), who)
        return True

    def rpm(p):
        """Turns a minute of the wheel whose axle touches p."""
        for d in SIX:
            mid = at('wheel', (p[0] + d[0], p[1] + d[1], p[2] + d[2]))
            if mid:
                return abs(machines()[mid]['speed']) * 60 / math.tau
        return 0.0

    # ===================== wires =====================
    def wires(p):
        """What a wire is telling the block at p: a number, or None with no wire touching it."""
        return board.wire_at(p) if board else None

    def motor_dir(p):
        v = wires(p)
        return {None: 1, 0: 0, 1: 1, 2: -1}.get(v, 0)

    # ===================== lifts =====================
    PLATFORM = names('platform')

    def platform(base, off):
        """The lift's platform where it's parked now: the plates in its layer, and what stands on them (up to 3 high)."""
        x, y, z = base[0], base[1] + 1 + off, base[2]
        if name((x, y, z)) != PLATFORM:
            return None
        plates, todo_ = {(x, y, z)}, [(x, y, z)]
        while todo_ and len(plates) < 81:
            p = todo_.pop()
            for dx, dz in FACING:
                q = (p[0] + dx, y, p[2] + dz)
                if q not in plates and name(q) == PLATFORM:
                    plates.add(q)
                    todo_.append(q)
        cells = set(plates)
        for px, _, pz in plates:
            for h in (1, 2, 3):
                q = (px, y + h, pz)
                if ground(name(q)):
                    break
                cells.add(q)
        return cells

    def lift_at(p):
        """(id, record) of the lift with its base at p, making the record the first time."""
        mid = at('lift', p)
        if not mid:
            mid = new_id()
            machines()[mid] = {'kind': 'lift', 'at': list(p), 'off': 0.0, 'to': 0, 'dir': 0, 'blocks': None}
        return mid, machines()[mid]

    def lift_go(mid, to, player=None):
        """Send a lift to a floor (whole blocks above its lowest)."""
        m = machines()[mid]
        to = max(0, min(LIFT_HEIGHT, to))
        if m['blocks'] is None:
            if to == m['off']:
                return True
            cells = platform(m['at'], int(m['off']))
            if not cells:
                tell(player, 'This lift has no platform. Put lift platform plates right above its base.')
                return False
            if stuck(cells, player):
                return False
            m['blocks'] = lift_out(cells, (m['at'][0], m['at'][1] + 1 + int(m['off']), m['at'][2]))
        m['to'], m['dir'] = to, (to > m['off']) - (to < m['off'])
        room.dirty = True
        send(mid)
        return True

    def lift_free(m, level):
        """Is there room for the platform at this whole-block height?"""
        x, y, z = m['at'][0], m['at'][1] + 1 + level, m['at'][2]
        return all(0 < y + b[1] < 127 and room_for((x + b[0], y + b[1], z + b[2])) for b in m['blocks'])

    def someone_under(m):
        y = m['at'][1] + 1 + m['off']
        spots = {(m['at'][0] + b[0], m['at'][2] + b[2]) for b in m['blocks'] if b[1] == 0}
        return any(
            (math.floor(p.pos[0]), math.floor(p.pos[2])) in spots and p.pos[1] + 1 < y < p.pos[1] + 2.1
            for p in api.players()
        )

    def lift_stop(mid):
        m = machines()[mid]
        m['off'] = float(round(m['off']))
        put_back(m['blocks'], (m['at'][0], m['at'][1] + 1 + int(m['off']), m['at'][2]), force=True)
        m['blocks'], m['dir'], m['to'] = None, 0, int(m['off'])
        room.dirty = True
        send(mid)

    def tick_lift(mid):
        m = machines()[mid]
        v = wires(m['at'])
        if v is not None:  # a circuit is in charge: 01 up, 10 down, anything else stop at the next whole block
            want = {1: 1, 2: -1}.get(v, 0)
            if want and want != m['dir']:
                lift_go(mid, LIFT_HEIGHT if want > 0 else 0)
            elif not want and m['dir']:
                near = round(m['off'])
                m['to'] = (
                    near
                    if abs(m['off'] - near) < 0.3
                    else math.ceil(m['off'])
                    if m['dir'] > 0
                    else math.floor(m['off'])
                )
                m['dir'] = (m['to'] > m['off']) - (m['to'] < m['off'])
                if m['blocks'] is not None and not m['dir']:
                    lift_stop(mid)
                    return
        if m['blocks'] is None or not m['dir']:
            return
        if m['dir'] < 0 and someone_under(m):
            if not m.get('held'):
                m['held'] = True
                send(mid)
            return
        if m.pop('held', None):
            send(mid)
        nxt = m['off'] + m['dir'] * LIFT_SPEED / 20
        edge = math.ceil(nxt) if m['dir'] > 0 else math.floor(nxt)
        if edge != (math.ceil(m['off']) if m['dir'] > 0 else math.floor(m['off'])) and not lift_free(m, edge):
            # something is in the shaft
            m['off'] = float(edge - m['dir'])
            lift_stop(mid)
            return
        m['off'] = nxt
        dip(mid, (m['at'][0], m['at'][1] + 1 + nxt, m['at'][2]))
        if (m['to'] - m['off']) * m['dir'] <= 1e-6:
            m['off'] = float(m['to'])
            lift_stop(mid)
        elif W().tick_count % SYNC == 0:
            api.net.send('lift', [mid, m['off'], m['to'], m['dir']])

    def floor_of(p):
        """(lift id, its floor) for a call button or floor sensor at p: the nearest lift whose shaft is within 5
        blocks.
        """
        best = None
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                for y in range(p[1], max(0, p[1] - LIFT_HEIGHT), -1):
                    if name((p[0] + dx, y, p[2] + dz)) == names('lift'):
                        d = abs(dx) + abs(dz)
                        if best is None or d < best[0]:
                            best = (d, (p[0] + dx, y, p[2] + dz))
                        break
        if not best:
            return None, None
        mid, m = lift_at(best[1])
        return mid, max(0, p[1] - 1 - (m['at'][1] + 1))

    def floors():  # {position: (lift id, floor)} of every call button and floor sensor, worked out once
        return api.data.setdefault('floors', {})

    def floor_at(p):
        k = ','.join(map(str, p))
        f = floors().get(k)
        if not f or f[0] not in machines():
            f = floors()[k] = list(floor_of(p))
        return f

    def set_calling(p, on):
        w = W()
        n = names('call_on' if on else 'call')
        if name(p) != n:
            w.set_block(*p, w.reg.B[n], w.get_meta(*p))

    def use_call(x, y, z, w):
        p = (x, y, z)
        mid, fl = floor_at(p)
        if mid is None:
            tell(api.actor(), 'There\'s no lift near here. Put a lift base at the bottom of a shaft, within 5 blocks.')
            return True
        set_calling(p, True)
        if wires(machines()[mid]['at']) is None:
            lift_go(mid, fl, api.actor())
        return True

    def here(p):
        mid, fl = floor_at(p)
        return mid is not None and abs(machines()[mid]['off'] - fl) < 0.1

    def ride_lift(mid, player):
        """Right-clicking the platform: on to the next floor with a call button, up and then down again."""
        m = machines()[mid]
        if wires(m['at']) is not None:
            tell(player, 'A circuit runs this lift. Use the call buttons.')
            return
        scan_calls(mid)
        stops = sorted(
            {0}
            | {
                f
                for k, (i, f) in floors().items()
                if i == mid
                and f is not None
                and name(tuple(map(int, k.split(',')))) in (names('call'), names('call_on'))
            }
        )
        up = [f for f in stops if f > round(m['off'])]
        if len(stops) < 2:
            tell(
                player, 'This lift has only one floor. Put a call button on the ground beside the shaft at each floor.'
            )
            return
        lift_go(mid, up[0] if up else stops[0], player)

    def use_platform(x, y, z, w):
        for mid, m in list(machines().items()):
            if m['kind'] != 'lift' or m['blocks'] is not None:
                continue
            if (x, y, z) in (platform(m['at'], int(m['off'])) or ()):
                ride_lift(mid, api.actor())
                return True
        for yy in range(y - 1, max(0, y - LIFT_HEIGHT), -1):  # a lift nobody has used yet
            if name((x, yy, z)) == names('lift'):
                mid, _ = lift_at((x, yy, z))
                ride_lift(mid, api.actor())
                return True
        for dx in range(-4, 5):
            for dz in range(-4, 5):
                if name((x + dx, y - 1, z + dz)) == names('lift') and (x, y, z) in (
                    platform((x + dx, y - 1, z + dz), 0) or ()
                ):
                    mid, _ = lift_at((x + dx, y - 1, z + dz))
                    ride_lift(mid, api.actor())
                    return True
        tell(api.actor(), 'These plates aren\'t on a lift: there\'s no lift base under them.')
        return True

    def scan_calls(mid):
        """Find the call buttons beside a lift's shaft."""
        x, y, z = machines()[mid]['at']
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                for yy in range(y, min(127, y + LIFT_HEIGHT)):
                    if name((x + dx, yy, z + dz)) in (names('call'), names('call_on')):
                        floor_at((x + dx, yy, z + dz))

    # ===================== ropes: a pulley, a crank, and whatever hangs under it =====================
    PULLEY, CRANK = names('pulley'), names('crank')

    def rope_at(p):
        mid = at('rope', p)
        if not mid:
            mid = new_id()
            machines()[mid] = {
                'kind': 'rope',
                'at': list(p),
                'dir4': W().get_meta(*p) & 3,
                'crank': None,
                'off': 0.0,
                'to': 0,
                'dir': 0,
                'last': -1,
                'blocks': None,
                'rev': 0,
            }
        return mid, machines()[mid]

    def link_cranks():
        """Each crank works the nearest pulley that has none yet: within 6 blocks to the side and 12 up."""
        ropes = [m for m in machines().values() if m['kind'] == 'rope']
        for m in ropes:
            if m['crank'] and name(m['crank']) != CRANK:
                m['crank'] = None
        taken = {tuple(m['crank']) for m in ropes if m['crank']}
        for c in [tuple(map(int, k.split(','))) for k in cranks()]:
            if c in taken:
                continue
            near = [
                m
                for m in ropes
                if not m['crank']
                and max(abs(m['at'][0] - c[0]), abs(m['at'][2] - c[2])) <= 6
                and -2 <= m['at'][1] - c[1] <= 12
            ]
            if near:
                min(near, key=lambda m: math.dist(m['at'], c))['crank'] = list(c)
        for mid, m in list(machines().items()):
            if m['kind'] == 'rope':
                send(mid)

    turned = {}  # rope id -> when its crank was last used

    # 'x,y,z' of every crank
    def cranks():
        return api.data.setdefault('cranks', {})

    def hook(m, off=None):
        return (m['at'][0], m['at'][1] - 1 - int(m['off'] if off is None else off), m['at'][2])

    def hanging(top):
        """What a rope tied to this block would lift: a pail on its own, otherwise everything joined to it. None if
        that's too much.
        """
        w = W()
        fixed = lambda n: ground(n) or bool(MASONRY.search(n)) or n in (PULLEY, CRANK)
        if fixed(name(top)):
            return set()
        x = w.reg.block(name(top)).extra
        if x.get('fills') or x.get('empties'):
            return {top}
        seen, todo_ = {top}, [top]
        while todo_:
            q = todo_.pop()
            # what's in a chest is kept by its place
            if w.reg.block(name(q)).extra.get('container'):
                return None
            for d in SIX:
                n = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                if n in seen or fixed(name(n)):
                    continue
                seen.add(n)
                todo_.append(n)
                if len(seen) > ROPE_BLOCKS:
                    return None
        return seen

    def rope_reach(cells, top, way):
        """How many whole blocks these cells can go down (way 1) or up (-1) from here. Going down, a load stops once
        its top is in water.
        """
        cells = cells or {top}
        n = 0
        while n < ROPE_LENGTH:
            if way > 0 and name((top[0], top[1] - n, top[2])) == 'water':
                break
            nxt = [(c[0], c[1] - way * (n + 1), c[2]) for c in cells]
            if not all(0 < q[1] < 127 and (q in cells or room_for(q)) for q in nxt):
                break
            n += 1
        return n

    def rope_go(mid, way, player=None):
        """Let the rope out (1) or wind it in (-1), picking up what's on its end. True if it moves."""
        m = machines()[mid]
        top = hook(m)
        cells = None
        if way < 0 and m['off'] <= 0 or way > 0 and m['off'] >= ROPE_LENGTH:
            return False
        if m['blocks'] is None:
            cells = hanging(top)
            if cells is None:
                tell(
                    player,
                    f'That can\'t be lifted: it\'s a chest, or joined to more than {ROPE_BLOCKS} blocks. Leave a gap around the load.',
                )
                return False
            under = (top[0], top[1] - 1, top[2])
            if not cells and way < 0 and m['off'] < ROPE_LENGTH:
                cells = hanging(under) or set()  # an empty hook picks up what it's resting on
                if cells:
                    top = under
            n = rope_reach(cells, top, way)
        else:
            cells = {(top[0] + b[0], top[1] + b[1], top[2] + b[2]) for b in m['blocks']}
            n = rope_reach(cells, top, way)
        off = float(m['at'][1] - 1 - top[1])
        n = min(n, off if way < 0 else ROPE_LENGTH - off)
        if n <= 0:
            return False
        m['off'] = off
        if m['blocks'] is None:
            if stuck(cells, None):
                return False
            m['blocks'] = lift_out(cells, top) if cells else []
        m['to'], m['dir'], m['last'] = int(off + way * n), way, way
        room.dirty = True
        send(mid)
        return True

    def rope_stop(mid):
        """The load goes back to being blocks, unless it's hanging in water (it would push the water away) or there's
        no room.
        """
        m = machines()[mid]
        m['off'] = float(round(m['off']))
        m['dir'], m['to'] = 0, int(m['off'])
        m.pop('held', None)
        top = hook(m)
        if not m['blocks']:
            m['blocks'] = None
        elif (
            not any(name((top[0] + b[0], top[1] + b[1], top[2] + b[2])) == 'water' for b in m['blocks'])
            and put_back(m['blocks'], top) is None
        ):
            m['blocks'] = None
        room.dirty = True
        send(mid)

    def rope_halt(m):  # stop at the next whole block
        m['to'] = math.ceil(m['off']) if m['dir'] > 0 else math.floor(m['off'])

    def rope_wires(m):
        v = wires(m['at'])
        return wires(m['crank']) if v is None and m['crank'] else v

    def tick_rope(mid):
        m = machines()[mid]
        if not loaded(m['at'][0], m['at'][2]):
            return
        v = rope_wires(m)
        if v is not None:  # a circuit winds it: 01 up, 10 down, anything else stop at the next whole block
            want = {1: -1, 2: 1}.get(v, 0)
            if m['dir'] and want != m['dir']:
                old = m['to']
                rope_halt(m)
                if m['to'] != old:
                    send(mid)
            elif want and not m['dir'] and W().tick_count % 5 == 0:
                rope_go(mid, want)
        if not m['dir']:
            return
        x, y, z = m['at'][0], m['at'][1] - 1, m['at'][2]
        nxt = m['off'] + m['dir'] * ROPE_SPEED / 20
        if m['dir'] > 0 and any(
            abs(p.pos[0] - (x + b[0] + 0.5)) < 0.8
            and abs(p.pos[2] - (z + b[2] + 0.5)) < 0.8
            and p.pos[1] < y - m['off'] + b[1] < p.pos[1] + 1.9 + 0.2
            for p in api.players()
            for b in m['blocks']
        ):  # never onto someone's head
            if not m.get('held'):
                m['held'] = True
                send(mid)
            return
        if m.pop('held', None):
            send(mid)
        edge, was = (math.ceil(nxt), math.ceil(m['off'])) if m['dir'] > 0 else (math.floor(nxt), math.floor(m['off']))
        if edge != was and not all(room_for((x + b[0], y - edge + b[1], z + b[2])) for b in m['blocks'] or [[0, 0, 0]]):
            # something was put in its way
            m['off'] = float(edge - m['dir'])
            rope_stop(mid)
            return
        m['off'] = nxt
        dip(mid, (x, y - nxt, z))
        if (m['to'] - m['off']) * m['dir'] <= 1e-6:
            m['off'] = float(m['to'])
            rope_stop(mid)
        elif W().tick_count % SYNC == 0:
            api.net.send('lift', [mid, m['off'], m['to'], m['dir']])

    def work_rope(mid, player):
        """Turning the crank: down and up again, and stop if it's moving."""
        m = machines()[mid]
        now = W().tick_count
        held = now - turned.get(mid, -99) < 8
        turned[mid] = now
        # the mouse button is still down from last time
        if held:
            return
        if rope_wires(m) is not None:
            tell(player, 'A circuit works this pulley.')
            return
        if m['dir']:
            rope_halt(m)
            room.dirty = True
            send(mid)
            return
        way = 1 if m['off'] <= 0 else -m['last']
        if not rope_go(mid, way, player) and m['off'] > 0:
            rope_go(mid, -way, player)

    def use_pulley(x, y, z, w):
        work_rope(rope_at((x, y, z))[0], api.actor())
        return True

    def use_crank(x, y, z, w):
        mid = next((i for i, m in machines().items() if m['kind'] == 'rope' and m['crank'] == [x, y, z]), None)
        if mid:
            work_rope(mid, api.actor())
        else:
            tell(api.actor(), 'There\'s no pulley for this crank. Put one within 6 blocks, higher up.')
        return True

    def drop_rope(p):  # its pulley was broken: the load stays where it is
        mid = at('rope', p)
        if not mid:
            return
        m = machines()[mid]
        if m['blocks']:
            put_back(m['blocks'], hook(m, round(m['off'])), force=True)
        gone(mid)

    # ===================== carts and boats =====================
    def body_of(p):
        """Everything joined to a seat, except the ground. A set of cells, or a reason it can't move."""
        seen, todo_ = {p}, [p]
        while todo_:
            q = todo_.pop()
            for d in SIX:
                n = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                if n in seen or not loaded(n[0], n[2]) or ground(name(n)):
                    continue
                seen.add(n)
                todo_.append(n)
                if len(seen) > VEHICLE_BLOCKS or any(
                    max(c[i] for c in seen) - min(c[i] for c in seen) >= VEHICLE_SIZE for i in (0, 1, 2)
                ):
                    return 'It\'s joined to something too big to move. Leave a gap between it and any buildings.'
        return seen

    def start_vehicle(p, player):
        cells = body_of(p)
        if isinstance(cells, str):
            tell(player, cells)
            return None
        w = W()
        land = sum(name(c) == names('wheel') for c in cells) >= 2
        lo = [min(c[i] for c in cells) for i in (0, 1, 2)]
        hi = [max(c[i] for c in cells) for i in (0, 1, 2)]
        afloat = any(
            w.block_name(c[0] + d[0], c[1] + d[1], c[2] + d[2]) == 'water' for c in cells for d in SIX if d[1] <= 0
        )
        if not land and not afloat:
            tell(player, 'Add at least two wheels to drive on land, or build it on water to sail it.')
            return None
        if stuck(cells, player):
            return None
        ox, oz = (lo[0] + hi[0]) // 2, (lo[2] + hi[2]) // 2
        seats = sorted((c for c in cells if name(c) == names('seat')), key=lambda c: c != p)
        rec = {
            'kind': 'vehicle',
            'pos': [ox + 0.5, float(lo[1]), oz + 0.5],
            'yaw': 0.0,
            'land': land,
            'dir': w.get_meta(*p) & 3,
            'half': [round((hi[0] - lo[0] + 1) / 2, 2), round((hi[2] - lo[2] + 1) / 2, 2)],
            'tall': hi[1] - lo[1] + 1,
            'seats': [[s[0] - ox, s[1] - lo[1], s[2] - oz] for s in seats],
        }
        rec['blocks'] = lift_out(cells, (ox, lo[1], oz))
        mid = new_id()
        machines()[mid] = rec
        room.dirty = True
        return mid

    def park(mid):
        """Turn a vehicle nobody is in back into blocks, on the grid. It stays as it is if there's no room."""
        m = machines()[mid]
        if m.get('model'):
            send(mid)
            return
        turns = round(-m['yaw'] / (math.pi / 2)) % 4
        x, y, z = math.floor(m['pos'][0]), math.floor(m['pos'][1] + 0.5), math.floor(m['pos'][2])
        if put_back(m['blocks'], (x, y, z), turns) is None:
            gone(mid)
        else:
            send(mid)

    def sit(mid, seat, player):
        rs = riders.setdefault(mid, {})
        for i, r in riders.items():
            for s in [s for s, pid in r.items() if pid == player.id]:
                del r[s]
        m = machines()[mid]
        seats = BOATS[m['model']][0] if m.get('model') else len(m['seats'])
        if seat in rs or not 0 <= seat < seats:
            seat = next((i for i in range(seats) if i not in rs), None)
        if seat is None:
            tell(player, 'Every seat is taken.')
            return
        rs[seat] = player.id
        send(mid)
        if seat == 0:
            tell(player, 'You\'re driving: W and S for speed, A and D to turn, Shift to get out.')

    def use_seat(x, y, z, w):
        who = api.actor()
        if who is None:
            return True
        mid = start_vehicle((x, y, z), who)
        if mid:
            sit(mid, 0, who)
        return True

    def get_out(player):
        for mid, rs in list(riders.items()):
            mine = [s for s, pid in rs.items() if pid == player.id]
            for s in mine:
                del rs[s]
            if mine and mid in machines():
                # the next rider takes the wheel
                if rs and 0 in mine:
                    rs[0] = rs.pop(min(rs))
                if rs:
                    send(mid)
                else:
                    riders.pop(mid, None)
                    park(mid)

    def hold_at(mid):
        """Where the things in a cargo boat are kept: under the world, where no block can be."""
        return int(mid), -1, 0

    @api.net.on('launch')
    def launch(data, player):
        """A boat out of somebody's hand, onto the water."""
        model, pos, yaw = data.get('model'), [float(v) for v in data['at']], float(data['yaw'])
        if model not in BOATS:
            return
        if (
            len(pos) != 3
            or not all(math.isfinite(v) for v in (*pos, yaw))
            or math.dist(pos, player.pos) > 9
            or name(tuple(math.floor(v) for v in pos)) != 'water'
        ):
            room.drops.put(names(model), 1, player.pos)
            return
        mid = new_id()
        machines()[mid] = {'kind': 'vehicle', 'model': model, 'pos': pos, 'yaw': yaw % math.tau, 'land': False, 'dir': 0}
        if BOATS[model][1]:
            api.boxes.hold(hold_at(mid), BOATS[model][1])
        room.dirty = True
        send(mid)

    @api.net.on('take')
    def take(data, player):
        """A boat is hit: it's a thing to pick up again, and so is what was in it."""
        mid = str(data.get('id'))
        m = machines().get(mid)
        if not m or not m.get('model') or riders.get(mid) or math.dist(m['pos'], player.pos) > 9:
            return
        at_ = [m['pos'][0], m['pos'][1] + 1.2, m['pos'][2]]
        for s in api.boxes.hold(hold_at(mid), None):
            room.drops.put(s['item'], s['count'], at_, keep=s)
        room.drops.put(names(m['model']), 1, at_)
        gone(mid)

    # ===================== blocks =====================
    B = api.blocks
    B.define(
        'axle',
        display='Axle (right-click to let its wheel turn)',
        hardness=1,
        facing=True,
        shape='model',
        on_use=use_axle,
        connects=False,
        **looks.AXLE,
    )
    for on in (False, True):
        B.define(
            'motor_on' if on else 'motor',
            display='Motor (on)' if on else 'Motor (turns a wheel; wire 1 or 2 for each way)',
            hardness=1,
            facing=True,
            shape='model',
            on_use=use_axle,
            connects=kit.JOINS['in'],
            drops='motor',
            light=3 if on else 0,
            **looks.motor(on),
        )
        B.define(
            'call_on' if on else 'call',
            display='Lift call button (lit)' if on else 'Lift call button (stand it on each floor)',
            hardness=0.5,
            facing=True,
            shape='model',
            on_use=use_call,
            connects=kit.JOINS['out'],
            drops='call',
            light=5 if on else 0,
            **looks.call(on),
        )
    B.define(
        'speed',
        display='Speed gauge (next to an axle: turns a minute, 4 bits)',
        hardness=0.5,
        shape='model',
        facing=True,
        connects=kit.JOINS['out'],
        **looks.SPEED,
    )
    B.define(
        'lift',
        display='Lift base (bottom of the shaft; wire 1 up, 2 down)',
        hardness=1.5,
        shape='model',
        facing=True,
        connects=kit.JOINS['in'],
        **looks.LIFT,
    )
    B.define(
        'platform',
        display='Lift platform (right-click to ride)',
        hardness=1,
        shape='slab',
        on_use=use_platform,
        texture={'top': looks.PLATE_TOP, 'side': looks.PLATE_SIDE, 'bottom': looks.IRON},
    )
    B.define(
        'floor',
        display='Lift floor sensor (1 when the platform is level with it)',
        hardness=0.5,
        shape='model',
        facing=True,
        connects=kit.JOINS['out'],
        **looks.FLOOR,
    )
    B.define(
        'seat',
        display='Driver\'s seat (right-click to drive)',
        hardness=0.8,
        facing=True,
        shape='model',
        on_use=use_seat,
        **looks.SEAT,
    )
    define_boats(api)
    B.define('wheel', display='Cart wheel', hardness=0.8, facing=True, shape='model', **looks.WHEEL)

    for wet in (False, True):
        B.define(
            'trough_wet' if wet else 'trough',
            display='Trough (water running)' if wet else 'Trough (a turning water wheel fills it)',
            hardness=0.6,
            tool='axe',
            shape='trough',
            group='trough',
            drops='trough' if wet else None,
            wet=wet,
            **looks.trough(wet),
        )
    B.define(
        'pulley',
        display='Pulley (raises and lowers what hangs under it; wire 1 up, 2 down)',
        hardness=0.8,
        facing=True,
        shape='model',
        connects=['back', 'up'],
        on_use=use_pulley,
        **looks.PULLEY,
    )
    B.define(
        'crank',
        display='Crank (right-click to work the nearest pulley)',
        hardness=0.8,
        facing=True,
        shape='model',
        connects=kit.JOINS['in'],
        on_use=use_crank,
        **looks.CRANK,
    )

    for kind, disp in (
        ('water_wheel', 'Water wheel (7 blocks across; right-click for its brake)'),
        ('water_wheel_big', 'Large water wheel (10 blocks across)'),
        ('sails', 'Windmill sails (15 blocks across; right-click for the brake)'),
    ):
        B.define(
            kind,
            display=disp,
            hardness=1,
            facing=True,
            shape='model',
            on_use=use_model,
            **looks.wheelish('sails' if kind == 'sails' else 'wheel'),
        )
    for kind, disp in (
        ('shaft', 'Shaft (carries a wheel\'s turning along)'),
        ('shaft_up', 'Shaft (upright)'),
        ('cog', 'Gear (two blocks across)'),
        ('cog_flat', 'Gear (lying flat)'),
    ):
        # put on a floor or a ceiling, it stands or lies the other way: the same item
        up = {'shaft': 'shaft_up', 'cog': 'cog_flat'}.get(kind)
        B.define(
            kind,
            display=disp,
            hardness=0.8,
            drops=None if up else {'shaft_up': 'shaft', 'cog_flat': 'cog'}[kind],
            upright=up and names(up),
            facing=GEARS[kind] is None,
            shape='model',
            **looks.wheelish(kind.split('_')[0], up=GEARS[kind] == 'y'),
        )
    for on in (False, True):
        B.define(
            'generator_on' if on else 'generator',
            display='Generator (running)' if on else 'Generator (a windmill or water wheel turns it, through shafts)',
            hardness=1.5,
            facing=True,
            shape='model',
            drops='generator',
            light=6 if on else 0,
            **looks.generator(on),
        )
    B.define(
        'millstone',
        display='Millstone (turns on an upright shaft; right-click to grind)',
        hardness=2,
        shape='model',
        **looks.MILLSTONE,
    )
    # grinds what a quern does
    W_quern = room.registry.block(names('millstone'))
    W_quern.station = 'quern'

    R = api.recipes.add
    R(('water_wheel', 1), ['ppp', 'pap', 'ppp'], {'p': 'planks', 'a': 'axle'})
    R(('water_wheel_big', 1), ['lpl', 'pwp', 'lpl'], {'l': 'log', 'p': 'planks', 'w': 'water_wheel'})
    R(('sails', 1), ['w w', ' a ', 'w w'], {'w': 'wool', 'a': 'axle'})
    R(('shaft', 4), ['l', 'l'], {'l': 'log'})
    R(('cog', 1), [' p ', 'psp', ' p '], {'p': 'planks', 's': 'shaft'})
    R(('millstone', 1), ['s', 'u'], {'s': 'stone', 'u': 'shaft'})
    R(('axle', 1), ['i', 'l', 'i'], {'i': 'iron_plate', 'l': 'log'})
    R(('motor', 1), ['pwp', 'waw', 'pwp'], {'p': 'iron_plate', 'w': 'iron_wire', 'a': 'axle'})
    R(('speed', 1), ['g', 'p'], {'g': 'glass_pane', 'p': 'iron_plate'})
    R(('lift', 1), ['ppp', 'rmr', 'ppp'], {'p': 'iron_plate', 'r': 'iron_rod', 'm': 'motor'})
    R(('platform', 6), ['ppp', 'nnn'], {'p': 'iron_plate', 'n': 'planks'})
    R(('call', 1), ['w', 'r'], {'w': 'iron_wire', 'r': 'iron_rod'})
    R(('floor', 1), ['g', 'w', 'r'], {'g': 'glass_pane', 'w': 'iron_wire', 'r': 'iron_rod'})
    R(
        ('generator', 1),
        ['pwp', 'wsw', 'pwp'],
        {'p': 'iron_plate', 'w': 'circuits:wire' if board else 'copper_wire', 's': 'shaft'},
    )
    R(('trough', 3), ['p p', 'ppp'], {'p': 'planks'})
    R(('pulley', 1), ['ppp', ' a ', ' f '], {'p': 'planks', 'a': 'axle', 'f': 'plant_fiber'})
    R(('crank', 1), ['s  ', 'fas', 'p p'], {'s': 'stick', 'a': 'axle', 'f': 'plant_fiber', 'p': 'planks'})
    R(('seat', 1), ['p  ', 'ppr'], {'p': 'planks', 'r': 'iron_rod'})
    R(('wheel', 2), [' n ', 'nrn', ' n '], {'n': 'planks', 'r': 'iron_rod'})

    if board:
        board.power = lambda: not api.data.get('needs_power') or api.data.get('power', False)
        cat = board.cat
        cat.add(
            'machines:motor',
            {
                'kind': 'sink',
                'display': 'Motor (0 stop, 1 forward, 2 back)',
                'ports': kit.PORT['in'],
                'in_chips': False,
            },
            [names('motor'), names('motor_on')],
        )
        for b, disp, port in ((PULLEY, 'Pulley', [(('back', 'up'), 'in', 'a')]), (CRANK, 'Crank', kit.PORT['in'])):
            cat.add(
                b, {'kind': 'sink', 'display': f'{disp} (0 stop, 1 up, 2 down)', 'ports': port, 'in_chips': False}, [b]
            )
        cat.add(
            'machines:lift',
            {'kind': 'sink', 'display': 'Lift base (0 stop, 1 up, 2 down)', 'ports': kit.PORT['in'], 'in_chips': False},
            [names('lift')],
        )
        src = lambda fam, display, read, blocks: cat.add(
            f'machines:{fam}',
            {
                'kind': 'src',
                'display': display,
                'ports': kit.PORT['out'],
                'in_chips': False,
                'read': lambda b, c: read(c['pos']),
            },
            blocks,
        )
        src('speed', 'Speed gauge (turns a minute)', lambda p: (min(15, round(rpm(p))), 4), [names('speed')])
        src(
            'call',
            'Call button (1 until the lift comes)',
            lambda p: (int(name(p) == names('call_on')), 1),
            [names('call'), names('call_on')],
        )
        src('floor', 'Floor sensor (1: the platform is here)', lambda p: (int(here(p)), 1), [names('floor')])

        def motor_lit(b, c):
            return motor_dir(c['pos']) != 0 and at('wheel', c['pos']) is not None

        cat.specs['machines:motor']['lit'] = motor_lit

    belts.setup(api, board, wires, loaded)
    piston.setup(api, board, wires, loaded)

    # ===================== running =====================
    @api.on('tick')
    def tick(n):
        while todo:
            todo.pop()()
        for mid in [i for i, c in checks.items() if c[0] <= n]:
            check_wheel(mid, checks.pop(mid)[1])
        if net['dirty']:
            work_out_gears()
        if n % 5 == 0:
            run_troughs()
        if n % 10 == 0:
            run_generators()
        for mid in list(machines()):
            m = machines().get(mid)
            if not m:
                continue
            if m['kind'] == 'wheel':
                if n % 20 == int(mid) % 20 or name(m['at']).startswith(names('motor')) and n % 4 == 0:
                    drive_wheel(mid)
                m['speed'] += (m['target'] - m['speed']) * 0.04
                if abs(m['speed']) < 0.002 and not m['target']:
                    m['speed'] = 0.0
                m['angle'] = (m['angle'] + m['speed'] / 20) % math.tau
                if m['speed'] and n % (SYNC * 3) == 0:
                    api.net.send('turn', [mid, m['angle'], m['speed'], m['target']])
            elif m['kind'] == 'lift':
                tick_lift(mid)
            elif m['kind'] == 'rope':
                tick_rope(mid)
        if n % 10 == 0:
            for k, (mid, fl) in list(floors().items()):  # a call button goes out when the lift is there
                p = tuple(map(int, k.split(',')))
                if not loaded(p[0], p[2]):
                    continue
                nm = name(p)
                if nm not in (names('call'), names('call_on'), names('floor')):
                    del floors()[k]
                    continue
                if nm == names('call_on') and mid in machines() and here(p) and machines()[mid]['blocks'] is None:
                    set_calling(p, False)

    @api.on('block_change')
    def changed(e):
        p = (e['x'], e['y'], e['z'])
        if e['to'].split('_on')[0] == e['from'].split('_on')[0]:
            return
        a, b = (n.split(':')[1].split('_on')[0] if n.startswith('machines:') else '' for n in (e['from'], e['to']))
        # one placed full dries up unless a wheel feeds it
        if e['to'] == TROUGH_WET and e['cause'] == 'player':
            api.data.setdefault('wet', []).append(list(p))
        if a in GEARS:
            gears().pop(','.join(map(str, p)), None)
            regear()
        if b in GEARS:
            f = FACING[e['meta'] & 3]
            gears()[','.join(map(str, p))] = [b, GEARS[b] or ('x' if f[0] else 'z')]
            regear()
        if e['from'] == CRANK:
            cranks().pop(','.join(map(str, p)), None)
            todo.append(link_cranks)
        if e['to'] == CRANK:
            cranks()[','.join(map(str, p))] = 1
            todo.append(link_cranks)
        if e['to'] == PULLEY:
            rope_at(p)[1]['dir4'] = e['meta'] & 3
            todo.append(link_cranks)
        if e['from'] == PULLEY != e['to']:
            todo.append(lambda: name(p) == PULLEY or drop_rope(p))
        if a in MODELS and at('wheel', p):
            gone(at('wheel', p))
        if b in MODELS and not at('wheel', p):
            add_model(p, b)
        if e['from'] in (names('axle'), names('motor'), names('motor_on')) and at('wheel', p):
            todo.append(lambda: at('wheel', p) and stop_wheel(at('wheel', p), force=True))
        elif e['from'] == names('lift') and at('lift', p):

            def drop():
                mid = at('lift', p)
                if not mid:
                    return
                if machines()[mid]['blocks'] is not None:
                    lift_stop(mid)
                gone(mid)

            todo.append(drop)
        elif e['to'] == names('lift'):
            floors().clear()

    @api.net.on('hello')
    def hello(data, player):
        for mid, m in machines().items():
            if m.get('model') in BOATS and BOATS[m['model']][1]:
                api.boxes.hold(hold_at(mid), BOATS[m['model']][1])
        for mid in machines():
            send(mid, to=player)
        api.net.send('gears', net['list'], to=player)

    @api.net.on('use')
    def use(data, player):
        """Right-click on a moving machine: ride a lift on, or take a seat."""
        m = machines().get(str((data or {}).get('id')))
        if not m:
            return
        if m['kind'] == 'lift':
            ride_lift(str(data['id']), player)
        elif m['kind'] == 'rope':
            work_rope(str(data['id']), player)
        elif m['kind'] == 'vehicle':
            sit(str(data['id']), int(data.get('seat') or 0), player)

    @api.net.on('drive')
    def drive(data, player):
        """The driver's browser says where the vehicle is now."""
        mid = str(data.get('id'))
        m = machines().get(mid)
        if not m or m['kind'] != 'vehicle' or riders.get(mid, {}).get(0) != player.id:
            return
        pos, yaw = [float(v) for v in data['pos']], float(data['yaw'])
        if len(pos) != 3 or not all(math.isfinite(v) for v in (*pos, yaw)) or math.dist(pos, m['pos']) > 8:
            send(mid, to=player)
            return
        m['pos'], m['yaw'] = pos, yaw % math.tau
        room.dirty = True
        for p in api.players():
            if p.id != player.id:
                api.net.send('vehicle', [mid, *pos, m['yaw']], to=p)

    @api.net.on('out')
    def out(data, player):
        get_out(player)

    @api.on('player_leave')
    def left(player):
        get_out(player)

    def well(args, player):
        """Build a well in front of the player, or with its middle on the ground block X Y Z. `undo` puts back what
        was there.
        """
        w = W()
        if args[:1] == ['undo']:
            was = api.data.pop('well_undo', None)
            if not was:
                return 'There\'s no well to take away.'
            for x, y, z, n, m, *_ in was:
                w.chunk(x >> 4, z >> 4)
                w.set_block(x, y, z, w.reg.B.get(n, 0), m)
            return 'The last well is gone, and everything is as it was.'
        try:
            at_ = [int(a) for a in args[:3]]
        except ValueError:
            at_ = [0]
        if len(at_) == 3:
            cx, g, cz = at_
        elif at_:
            return (
                'Try: /machines well, or /machines well X Y Z (the ground block in its middle), or /machines well undo'
            )
        else:
            fx, fz = -math.sin(player.yaw), -math.cos(player.yaw)
            cx, g, cz = (
                math.floor(player.pos[0] + fx * 6),
                math.floor(player.pos[1] - 0.01),
                math.floor(player.pos[2] + fz * 6),
            )
        if not builds.DEPTH + 3 < g < 115:
            return 'It has to be higher up than that: there\'s no room for the shaft.'
        for ax in (-5, 5):
            for az in (-5, 5):
                w.chunk(cx + ax >> 4, cz + az >> 4)
        was = []
        for (dx, dy, dz), (n, m) in builds.well(lambda x, y, z: name((cx + x, g + y, cz + z))).items():
            p = (cx + dx, g + dy, cz + dz)
            if name(p) == n and w.get_meta(*p) == m:
                continue
            was.append([*p, name(p), w.get_meta(*p)])
            w.set_block(*p, w.reg.B[n], m)
        api.data['well_undo'] = was[::-1]
        room.dirty = True
        return f'Built a well at {cx}, {g}, {cz}. Right-click its crank. /machines well undo takes it away again.'

    @api.command(
        'machines',
        'The machines moving in this world. Staff: /machines stop puts them all back as blocks, /machines well [X Y Z] builds a well, /machines well undo takes it away, /machines power on makes circuits need a generator',
        shared=lambda args: args[:1] == ['power'] and len(args) == 2,
    )
    def command(args, ctx):
        if args[:1] == ['well'] and ctx.player.staff:
            return well(args[1:], ctx.player)
        if args[:1] == ['power'] and ctx.player.staff:
            if args[1:] not in (['on'], ['off']):
                return f'Circuits {"need" if api.data.get("needs_power") else "don" + chr(39) + "t need"} a generator here. Try: /machines power on, or /machines power off'
            api.data['needs_power'] = args[1] == 'on'
            room.dirty = True
            return (
                'Circuits work only while a generator is turning now.'
                if args[1] == 'on'
                else 'Circuits work without a generator now.'
            )
        if args[:1] == ['stop'] and ctx.player.staff:
            n = 0
            for mid, m in list(machines().items()):
                if m.get('blocks') is None and not m.get('model') or m.get('brake'):
                    continue
                n += 1
                if m['kind'] == 'wheel':
                    stop_wheel(mid, force=True)
                elif m['kind'] == 'lift':
                    lift_stop(mid)
                elif m['kind'] == 'rope':
                    rope_stop(mid)
                else:
                    riders.pop(mid, None)
                    park(mid)
            return f'{n} machine{"" if n == 1 else "s"} stopped.'
        moving = [m for m in machines().values() if m.get('blocks') is not None and (m['kind'] != 'rope' or m['dir'])]
        about = {
            'wheel': lambda m: (
                f'wheel at {m["at"][0]}, {m["at"][1]}, {m["at"][2]}: {abs(m["speed"]) * 60 / math.tau:.1f} turns a minute'
            ),
            'rope': lambda m: f'pulley at {m["at"][0]}, {m["at"][1]}, {m["at"][2]}: {m["off"]:.1f} down',
            'lift': lambda m: f'lift at {m["at"][0]}, {m["at"][2]}: {m["off"]:.1f} up',
            'vehicle': lambda m: f'{"cart" if m["land"] else "boat"} at {m["pos"][0]:.0f}, {m["pos"][2]:.0f}',
        }
        v = wind()
        air = f'Wind: {"a storm" if v > 1.1 else "strong" if v > 0.75 else "enough to turn sails" if v >= ENOUGH_WIND else "too light to turn sails"}.'
        return '\n'.join([about[m['kind']](m) for m in moving] or ['Nothing is moving.']) + '\n' + air

    api.machines = {'all': machines, 'start_wheel': start_wheel, 'rpm': rpm}
