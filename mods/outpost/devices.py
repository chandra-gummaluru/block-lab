"""The outpost's devices for Labs 3 to 6, and the parts of the world they act on.

Lab 3, the weather station: three thermometers (5 bits, two's complement), the dial that
  chooses which one to show (sel: 2 bits, 3 positions), and 7-segment displays. A display faces you when you place
  it, and reads one 7-bit value from a wire behind it: bit i lights segment i. The sign display lights only the minus (segment 6) and the tens display only a
  1 (segments 1 and 2): each reads a single bit.
Lab 4, heating: the house, greenhouse and drift dials, the furnace, the greenhouse heater, the vents and the frost
  light. The house and the greenhouse warm and cool toward the temperature outside; the furnace and the heater warm
  them, the sun warms the greenhouse by day, and open vents let outside air in.
Lab 5, SOS: the daylight sensor (day). The beacon is Lab 1's, the clock and switch are circuit parts. Lab 6,
fishing: the bait box, fish store, line sensors, float sensor and hook sensor,
  and the casting arm, reel, chute and line cutter. The machine by the lake is simulated: the line flies
  out while the arm swings, fish nibble or bite at random, reeling brings the line in (unless it's snagged), and the
  chute drops a hooked fish into the store.

Every device is a circuit part (see the circuits mod): sensors and dials put a value on any wire touching them;
displays and machines read the wires touching them.
"""

import math
import random

from blocklab import kit
import appliances

SEG_ON, SEG_OFF, PANEL = '#ff5a3c', '#33262b', kit.FACE
# where each segment sits on the display's face, as you look at it: (x0, y0, x1, y1) in sixteenths, x to the right, y
# up
SEGMENTS = [(5, 13, 11, 15), (11, 9, 13, 13), (11, 3, 13, 7), (5, 1, 11, 3), (3, 3, 5, 7), (3, 9, 5, 13), (5, 7, 11, 9)]
DIGITS = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]
LABELS = {'o': 0x5C, 'i': 0x10, 'G': 0x3D}

HOUSE_TAU, GREEN_TAU = 240.0, 70.0  # seconds for the gap to the outside temperature to shrink by about 63%
FURNACE_RATE, HEATER_RATE = 0.12, 0.2  # notches per second
SUN_RATE = 0.06  # notches per second at noon, in the greenhouse
VENT_FACTOR = 5.0  # open vents let outside air in this many times faster

LINE_LEN = 6  # how far out the line goes, in units the reel winds in one per second
BAIT_MAX, STORE_MAX = 12, 24


def seg_texture(tx, bits):
    t = tx.Grid('p')
    t.frame('e')
    t.frame('e', 1)
    for i, (x0, y0, x1, y1) in enumerate(SEGMENTS):
        t.rect(x0, 16 - y1, x1 - 1, 15 - y0, 'n' if bits >> i & 1 else 'f')  # a texture's rows run top to bottom
    return t.tex({'p': PANEL, 'e': kit.SLATE_HI, 'n': SEG_ON, 'f': SEG_OFF})


def seg_parts(bits):
    """A display as a model: a dark panel at the block's front (-z when it faces north), and its segments standing out
    toward the back, where you read it. The wire comes in at the front, behind the panel."""
    parts = [
        {'box': [1, 0, 1, 15, 16, 3], 'tex': {'side': 'slate', 'z': 'panel'}},
        {'box': [0, 0, 1, 1, 16, 4], 'tex': 'steel'},
        {'box': [15, 0, 1, 16, 16, 4], 'tex': 'steel'},
        {'box': [2, 0, 3, 14, 1, 6], 'tex': 'steel'},
        *kit.contacts({'front': 'in'}, reach=1),
    ]
    for i, (x0, y0, x1, y1) in enumerate(SEGMENTS):
        # seen from the back (+z) looking toward -z, the viewer's right is +x
        parts.append({'box': [x0, y0, 3, x1, y1, 4], 'tex': 'on' if bits >> i & 1 else 'off'})
    return parts


def setup_devices(api, board, cat, tx, ctx):
    S = ctx['S']
    outdoor_temp = ctx['temp']
    frozen = ctx['frozen']
    note = ctx['note']
    place_of = ctx['place']
    room = api._host.room
    rng = random.Random()

    def st():
        s = S()
        s.setdefault('houseTemp', None)
        s.setdefault('greenTemp', None)
        s.setdefault('bait', 6)
        s.setdefault('fish', 0)
        s.setdefault('fishMeals', 0)
        s.setdefault('line', {'pos': 0, 'snag': False, 'hooked': False, 'bite': 0, 'nibble': 0, 'next': 0})
        return s

    def comps(fam):
        b = board.built
        return [c for c in (b['comps'] if b else []) if c['family'] == fam]

    def device_on(fam, place=None, usual=None):
        """Is one of these getting a 1? place: only count the ones in that place. usual: where they all are in a world
        with no places marked out.
        """
        s = board.sim
        if not s:
            return False
        here = lambda c: place is None or (place_of(c['pos']) if S()['places'] else usual) == place
        return any(any(s.read(n)[0] for n in s.ins[c['part']]) for c in comps(fam) if here(c))

    def src(name, display, width, read, look, **kw):
        api.blocks.define(
            name,
            display=display,
            hardness=0.6,
            connects=kit.JOINS['out'],
            facing=True,
            mount=True,
            shape='model',
            **look,
            **kw,
        )
        cat.add(
            name,
            {
                'kind': 'src',
                'display': display,
                'ports': kit.PORT['out'],
                'in_chips': False,
                'read': lambda b, c: (read(c) & ((1 << width) - 1), width),
            },
            [f'outpost:{name}'],
        )

    def turn(x, y, z, w):  # right-click: a quarter turn, so its front can face the room
        m = w.get_meta(x, y, z)
        w.set_block(x, y, z, w.get_block(x, y, z), (m & ~3) | ((m + 1) & 3))
        return True

    def machine(name, display, model, light=8):
        for on in (False, True):
            api.blocks.define(
                f'{name}_on' if on else name,
                display=f'{display} (on)' if on else display,
                hardness=0.6,
                drops=name if on else None,
                light=light if on else 0,
                connects=kit.JOINS['in'],
                shape='model',
                solid=True,
                facing=True,
                on_use=turn,
                **model(on),
            )
        cat.add(
            name,
            {'kind': 'sink', 'display': display, 'ports': kit.PORT['in'], 'in_chips': False},
            [f'outpost:{name}', f'outpost:{name}_on'],
        )

    def light(name, display, colour):
        for on in (False, True):
            api.blocks.define(
                f'{name}_on' if on else name,
                listed=False,
                display=display,
                hardness=0.6,
                drops=name if on else None,
                light=12 if on else 0,
                connects=kit.JOINS['in'],
                shape='model',
                facing=True,
                mount=True,
                **kit.light(colour, on),
            )
        cat.add(
            name,
            {'kind': 'sink', 'display': display, 'ports': kit.PORT['in'], 'in_chips': False},
            [f'outpost:{name}', f'outpost:{name}_on'],
        )

    # ===================== Lab 3: thermometers, the dial, displays =====================
    def thermo_tex(colour):
        """A temperature sensor: a white housing with slots for the air, a small chip's worth of label and a light
        that says it's on. No scale: what it reads comes out as bits.
        """
        # it's 8 wide and 13 high
        t = tx.Grid('w')
        t.rect(4, 1, 11, 1, 'l')
        t.rect(4, 13, 11, 13, 'd')
        t.rect(11, 2, 11, 13, 'd')
        for y in (3, 5, 7):
            t.rect(5, y, 10, y, 'k')
            t.rect(5, y + 1, 10, y + 1, 's')
        t.rect(5, 10, 7, 11, 'c')
        t.px(10, 10, 'g')
        t.px(10, 11, 'd')
        return t.tex(
            {
                'w': '#e9e7df',
                'l': '#ffffff',
                'd': '#b9b6aa',
                'k': '#3a3e46',
                's': '#cfccc0',
                'c': colour,
                'g': '#58e07a',
            }
        )

    def thermo_parts(face):  # on its foot, with the probe sticking up out of the top
        return [
            kit.FOOT,
            {'box': [3, 1, 8, 13, 13, 10], 'tex': 'slate'},
            {'box': [4, 2, 6, 12, 13, 12], 'tex': {'z': face, 'side': 'steel', 'top': 'steel'}},
            {'box': [7, 13, 8, 9, 14, 10], 'tex': 'brass'},
            {'box': [7.5, 14, 8.5, 8.5, 16, 9.5], 'tex': 'steel'},
            *kit.pin('out', [kit.FOOT]),
        ]

    # flat against a wall
    thermo_hung = [
        {'box': [2, 0, 1, 14, 1, 15], 'tex': 'slate'},
        {'box': [4, 1, 2, 12, 5, 15], 'tex': {'top': 'face', 'side': 'steel'}},
        {'box': [7, 2, 0, 9, 4, 2], 'tex': 'brass'},
    ]

    def temp_bits(t):
        return int(round(t)) & 31

    # one thermometer: it reads the place it's in (outside, unless it's in the house or the greenhouse). The other
    # three each read one place, wherever they are; they're from before.
    for name, disp, colour, which in (
        ('thermometer', 'Temperature sensor (the place it\'s in, 5 bits)', '#c8372d', None),
        ('thermo_out', 'Outdoor temperature sensor (5 bits)', '#3f76e4', 'out'),
        ('thermo_house', 'Indoor temperature sensor (5 bits)', '#c07a45', 'house'),
        ('thermo_green', 'Greenhouse temperature sensor (5 bits)', '#4fbf6a', 'green'),
    ):
        face = thermo_tex(colour)
        src(
            name,
            disp,
            5,
            (lambda w: lambda c: temp_bits(temps()[w or place_of(c['pos']) or 'out']))(which),
            dict(
                texture={
                    **kit.MATERIALS,
                    'top': kit.portrait(thermo_parts('face')[:4], {**kit.MATERIALS, 'face': face}),
                    'side': kit.MATERIALS['slate'],
                    'face': face,
                },
                parts=thermo_parts('face'),
                hung=thermo_hung,
            ),
            listed=None if which is None else False,
        )

    # dials: each position is its own block, so the pointer shows where it's set
    DIALS = {}  # block name -> (dial name, position)

    def dial(name, display, width, n, colour, says, listed=False):
        names = []
        for k in range(n):
            bn = name if k == 0 else f'{name}_{k}'
            names.append(f'outpost:{bn}')
            DIALS[f'outpost:{bn}'] = (name, k)

            def turn(x, y, z, w, k=k):
                nk = (k + 1) % (n if name != 'dial' else min(n, int(board.params((x, y, z)).get('max', n - 1)) + 1))
                api.world.set_block(x, y, z, names[nk], api.world.get_meta(x, y, z))
                p = api.actor()
                if p is not None:
                    api.chat(f'{board.params((x, y, z)).get("name") or display.split(" (")[0]}: {says(nk)}', to=p)
                return True

            api.blocks.define(
                bn,
                display=display,
                hardness=0.4,
                drops=name,
                listed=listed if k == 0 else None,
                connects=kit.JOINS['out'],
                facing=True,
                mount=True,
                shape='model',
                on_use=turn,
                **kit.dial(colour, k, n),
            )
        cat.add(
            name,
            {
                'kind': 'src',
                'display': display,
                'ports': kit.PORT['out'],
                'in_chips': False,
                'read': lambda b, c: (
                    DIALS.get(b.block(c['pos'])[0], (name, 0))[1],
                    width if name != 'dial' else int(b.params(c['pos']).get('max', n - 1)).bit_length(),
                ),
            },
            names,
        )
        cat.variants.pop(name, None)  # a two-position dial is not an off/on pair

    # one dial, from 0 up to as many as you set it to (press R). The four below, for one job each, are from before.
    dial('dial', 'Dial (right-click to turn it, R to set how far it goes)', 4, 16, kit.AMBER, str, listed=None)
    cat.specs['dial'].update(
        display='Dial',
        fields=lambda p: [{'name': 'max', 'label': 'Goes up to', 'value': p.get('max', 15), 'type': 'number'}],
        save=lambda v: {'max': max(1, min(15, int(float(v.get('max') or 15))))},
        about='A dial counts from 0 up to the number you choose (15 at most), and its pin has as many bits as that needs.',
    )
    sel_names = ['outside (00)', 'inside (01)', 'the greenhouse (10)']
    dial('dial_sel', 'Weather dial (2 bits)', 2, 3, kit.ICE, lambda k: f'showing {sel_names[k]}')
    dial('dial_house', 'House dial (4 bits)', 4, 16, '#ff9a4d', lambda k: f'keep the house at {k} notches')
    dial('dial_green', 'Greenhouse dial (4 bits)', 4, 16, kit.GREEN, lambda k: f'keep the greenhouse at {k} notches')
    dial(
        'dial_drift',
        'Drift dial (2 bits)',
        2,
        4,
        kit.AMBER,
        lambda k: f'the greenhouse may drift {k} notch{"" if k == 1 else "es"} either way',
    )

    # 7-segment displays: one block per pattern. Right-clicking one makes it light just its minus, or just its 1, for
    # a single bit: those are blocks of their own (display_sign and display_tens), but not on any list.
    def next_display(x, y, z, w):
        name = w.get_block(x, y, z).replace('_on', '')
        w.set_block(
            x,
            y,
            z,
            {'outpost:display_sign': 'outpost:display_tens', 'outpost:display_tens': 'outpost:display'}.get(
                name, 'outpost:display_sign'
            ),
            w.get_meta(x, y, z),
        )
        p = api.actor()
        if p is not None:
            api.chat(
                {
                    'outpost:display_sign': 'This display shows a 1 when its bit is 1.',
                    'outpost:display_tens': 'This display shows all seven segments, one for each bit.',
                }.get(name, 'This display shows a minus when its bit is 1.'),
                to=p,
            )
        return True

    DISPLAY = {}  # block name -> pattern
    disp_names = []
    for v in range(128):
        bn = 'display' if v == 0 else f'display_{v}'
        DISPLAY[f'outpost:{bn}'] = v
        disp_names.append(f'outpost:{bn}')
        api.blocks.define(
            bn,
            display='7-segment display (7 bits; right-click for a plain minus or 1)' if v == 0 else '7-segment display',
            hardness=0.4,
            drops='display',
            facing=True,
            on_use=next_display,
            shape='model',
            connects=['front', 'down'],
            light=6 if v else 0,
            texture={
                **kit.MATERIALS,
                'top': seg_texture(tx, 0x7F),
                'side': kit.MATERIALS['slate'],
                'panel': PANEL,
                'on': SEG_ON,
                'off': SEG_OFF,
            },
            parts=seg_parts(v),
        )
    cat.add(
        'display',
        {
            'kind': 'sink',
            'display': '7-segment display',
            'ports': [(('front', 'down'), 'in', 'seg')],
            'in_chips': False,
        },
        disp_names,
    )

    for name, display, bits in (
        ('display_sign', 'Display (a minus, 1 bit)', 0x40),
        ('display_tens', 'Display (a 1, 1 bit)', 0x06),
    ):
        for on in (False, True):
            bn = f'{name}_on' if on else name
            api.blocks.define(
                bn,
                display=display,
                hardness=0.4,
                drops='display',
                listed=False,
                on_use=next_display,
                facing=True,
                shape='model',
                connects=['front', 'down'],
                light=6 if on else 0,
                texture={
                    **kit.MATERIALS,
                    'top': seg_texture(tx, bits),
                    'side': kit.MATERIALS['slate'],
                    'panel': PANEL,
                    'on': SEG_ON,
                    'off': SEG_OFF,
                },
                parts=seg_parts(bits if on else 0),
            )
        cat.add(
            name,
            {'kind': 'sink', 'display': display, 'ports': [(('front', 'down'), 'in', 'a')], 'in_chips': False},
            [f'outpost:{name}', f'outpost:{name}_on'],
        )

    def show_displays():
        s = board.sim
        if not s:
            return
        reg = board.world.reg.B
        for c in comps('display'):
            v = s.read(s.ins[c['part']][0])[0] & 127 if s.ins[c['part']] else 0
            name, meta = board.block(c['pos'])
            want = disp_names[v]
            if name != want and name in DISPLAY:
                board.world.set_block(*c['pos'], reg[want], meta)

    # ===================== Lab 4: heating =====================
    machine('furnace', 'Heating stove', appliances.furnace)
    machine('heater', 'Heater', appliances.heater)
    machine('vents', 'Vents', appliances.vents, light=0)
    light('frost', 'Lamp (blue)', kit.ICE)

    def temps():
        """The temperatures now, in notches (floats): outside, in the house, in the greenhouse."""
        s = st()
        out = s['forced'].get('otemp', outdoor_temp())
        if s['houseTemp'] is None:
            s['houseTemp'] = float(max(out, 8))
        if s['greenTemp'] is None:
            s['greenTemp'] = float(max(out, 10))
        h, g = s['houseTemp'], s['greenTemp']
        return {'out': out, 'house': s['forced'].get('itemp', h), 'green': s['forced'].get('gtemp', g)}

    def heat_step(dt):
        s = st()
        t = temps()
        out = t['out']
        day = room.day_time
        # morning to evening
        sun = max(0.0, math.sin(2 * math.pi * day)) if room.weather not in ('drizzle', 'rain', 'storm', 'snow') else 0.0
        h, g = s['houseTemp'], s['greenTemp']
        h += (out - h) * (
            1 - math.exp(-dt * (VENT_FACTOR if device_on('vents', 'house', 'green') else 1.0) / HOUSE_TAU)
        )
        if device_on('furnace', 'house', 'house') or device_on('heater', 'house', 'green'):
            h += FURNACE_RATE * dt
        vent = VENT_FACTOR if device_on('vents', 'green', 'green') else 1.0
        g += (out - g) * (1 - math.exp(-dt * vent / GREEN_TAU))
        g += SUN_RATE * sun * dt
        if device_on('heater', 'green', 'green') or device_on('furnace', 'green', 'house'):
            g += HEATER_RATE * dt
        s['houseTemp'] = max(-15.0, min(15.0, h))
        s['greenTemp'] = max(-15.0, min(15.0, g))

    # ===================== Lab 5: daylight =====================
    src(
        'daylight',
        'Daylight sensor (1 bit)',
        1,
        lambda c: int(room.day_time < 0.5 if 'day' not in st()['forced'] else st()['forced']['day']),
        kit.photocell(),
    )

    # ===================== Lab 6: fishing =====================
    def line():
        return st()['line']

    src(
        'bait_box',
        'Bait box (1 bit)',
        1,
        lambda c: int(st()['bait'] > 0),
        appliances.bait_box(),
        on_use=lambda x, y, z, w: refill_bait(),
    )
    src(
        'fish_store',
        'Fish store (1 bit)',
        1,
        lambda c: int(st()['fish'] >= STORE_MAX),
        appliances.fish_store(),
        on_use=lambda x, y, z, w: take_fish(),
    )

    def swap_line(x, y, z, w):
        out = w.get_block(x, y, z) == 'outpost:line_out'
        p = api.actor()
        w.set_block(x, y, z, 'outpost:line_in' if out else 'outpost:line_out', w.get_meta(x, y, z))
        if p:
            api.chat(
                'This sensor says 1 when the line is all the way in.'
                if out
                else 'This sensor says 1 when the line is all the way out.',
                to=p,
            )
        return True

    src(
        'line_out',
        'Line sensor (1 when it\'s out; right-click for when it\'s in)',
        1,
        lambda c: int(line()['pos'] >= LINE_LEN),
        appliances.line_sensor(True),
        on_use=swap_line,
    )
    src(
        'line_in',
        'Line sensor (1 when it\'s in)',
        1,
        lambda c: int(line()['pos'] <= 0),
        appliances.line_sensor(False),
        on_use=swap_line,
        drops='line_out',
        listed=False,
    )
    src(
        'float_sensor',
        'Float sensor (1 bit)',
        1,
        lambda c: int(line()['pos'] >= LINE_LEN and (line()['bite'] > 0 or line()['nibble'] > 0)),
        appliances.float_sensor(),
    )
    src('hook_sensor', 'Hook sensor (1 bit)', 1, lambda c: int(line()['hooked']), appliances.hook_sensor())
    machine('arm', 'Casting arm', appliances.arm)
    machine('reel', 'Reel', appliances.reel)
    machine('chute', 'Store chute', appliances.chute)
    machine('cutter', 'Line cutter', appliances.cutter)

    def refill_bait():
        s = st()
        p = api.actor()
        if s['bait'] >= BAIT_MAX:
            if p:
                api.chat('The bait box is full.', to=p)
            return True
        s['bait'] = BAIT_MAX
        if p:
            api.chat(f'You dig up worms by the shore and fill the bait box ({BAIT_MAX} baits).', to=p)
        return True

    def take_fish():
        s = st()
        p = api.actor()
        n = s['fish']
        s['fish'] = 0
        s['fishMeals'] += n
        if p:
            api.chat(
                f'You clean {n} fish and put {n} meal{"" if n == 1 else "s"} in the food store.'
                if n
                else 'The fish store is empty.',
                to=p,
            )
        return True

    def fish_step():
        """One second of the fishing machine."""
        s = st()
        L = line()
        cast = device_on('arm')
        reel = device_on('reel')
        chute = device_on('chute')
        cut = device_on('cutter')
        if cut and L['pos'] > 0:
            L.update(pos=0, snag=False, hooked=False, bite=0, nibble=0)
            s['bait'] = max(0, s['bait'] - 1)
            note('The line cutter cut a snagged line free. A new hook and bait went on.')
            return
        if cast and L['pos'] < LINE_LEN and not reel:
            if frozen():
                return  # the line just bounces off the ice
            L['pos'] = LINE_LEN if L['pos'] >= LINE_LEN - 3 else L['pos'] + 3
            if L['pos'] >= LINE_LEN:
                L.update(snag=rng.random() < 0.12, hooked=False, bite=0, nibble=0, next=rng.randint(3, 14))
            return
        if reel and L['pos'] > 0:
            if L['pos'] >= LINE_LEN and L['bite'] > 0:
                L['hooked'] = True
            L['bite'] = L['nibble'] = 0
            if not L['snag']:
                L['pos'] -= 1
            return
        if chute and L['pos'] <= 0 and L['hooked']:
            if s['fish'] < STORE_MAX:
                s['fish'] += 1
            L['hooked'] = False
            s['bait'] = max(0, s['bait'] - 1)
            return
        if L['pos'] >= LINE_LEN:  # waiting in the water
            if L['bite'] > 0:
                L['bite'] -= 1
                # the fish took the bait and swam off
                if L['bite'] == 0:
                    L['next'] = rng.randint(4, 14)
            elif L['nibble'] > 0:
                L['nibble'] -= 1
            else:
                L['next'] -= 1
                if L['next'] <= 0:
                    if rng.random() < 0.55:
                        L['bite'] = 8
                    else:
                        L['nibble'] = rng.randint(1, 2)
                        L['next'] = rng.randint(2, 8)

    # ===================== running =====================
    def tick(b):
        t = room.world.tick_count
        show_displays()
        if t % 20 == 0:
            heat_step(1.0)
            fish_step()

    board.devices.append(tick)

    def status_lines():
        s = st()
        t = temps()
        L = line()
        where = 'in' if L['pos'] <= 0 else 'out' if L['pos'] >= LINE_LEN else 'part way'
        return [
            f'Temperatures: outside {round(t["out"])} · house {round(t["house"])} · greenhouse {round(t["green"])} notches',
            f'Fishing: bait {s["bait"]}/{BAIT_MAX} · fish store {s["fish"]}/{STORE_MAX} · line {where}'
            + (' (snagged)' if L['snag'] and L['pos'] > 0 else '')
            + (' · fish on the hook' if L['hooked'] else ''),
        ]

    def set_temp(which, v):
        s = st()
        if which == 'house':
            s['houseTemp'] = float(max(-15, min(15, v)))
        elif which == 'green':
            s['greenTemp'] = float(max(-15, min(15, v)))

    return {
        'status': status_lines,
        'temps': temps,
        'set_temp': set_temp,
        'refill_bait': refill_bait,
        'fish_meals': lambda: st()['fishMeals'],
    }
