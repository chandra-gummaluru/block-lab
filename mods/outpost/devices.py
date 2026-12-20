"""The outpost's devices for Labs 3 to 6, and the parts of the world they act on.

Lab 3, the weather station: three thermometers (otemp, itemp, gtemp: 5 bits, two's complement), the dial that
  chooses which one to show (sel: 2 bits, 3 positions), and 7-segment displays. A display faces you when you place
  it, and reads one 7-bit value from a wire behind it: bit i lights segment i. The sign display lights only the minus (segment 6) and the tens display only a
  1 (segments 1 and 2): each reads a single bit.
Lab 4, heating: the house, greenhouse and drift dials, the furnace, the greenhouse heater, the vents and the frost
  light. The house and the greenhouse warm and cool toward the temperature outside; the furnace and the heater warm
  them, the sun warms the greenhouse by day, and open vents let outside air in.
Lab 5, SOS: the daylight sensor (day). The beacon is Lab 1's, the clock and switch are circuit parts.
Lab 6, fishing: the bait box, fish store, line sensors (out, linein), float sensor (bite) and hook sensor (fish),
  and the casting arm, reel, chute and line cutter. The machine at the end of the dock is simulated: the line flies
  out while the arm swings, fish nibble or bite at random, reeling brings the line in (unless it's snagged), and the
  chute drops a hooked fish into the store.

Every device is a circuit part (see the circuits mod): sensors and dials put a value on any wire touching them;
displays and machines read the wires touching them.
"""
import math
import random

SEG_ON, SEG_OFF, PANEL = '#ff5a3c', '#2a1d1d', '#16181b'
# where each segment sits on the display's face, as you look at it: (x0, y0, x1, y1) in sixteenths, x to the right, y up
SEGMENTS = [(5, 13, 11, 15), (11, 9, 13, 13), (11, 3, 13, 7), (5, 1, 11, 3), (3, 3, 5, 7), (3, 9, 5, 13), (5, 7, 11, 9)]
DIGITS = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]
LABELS = {'o': 0x5C, 'i': 0x10, 'G': 0x3D}

HOUSE_TAU, GREEN_TAU = 240.0, 70.0     # seconds for the gap to the outside temperature to shrink by about 63%
FURNACE_RATE, HEATER_RATE = 0.12, 0.2  # notches per second
SUN_RATE = 0.06                        # notches per second at noon, in the greenhouse
VENT_FACTOR = 5.0                      # open vents let outside air in this many times faster

LINE_LEN = 6                # how far out the line goes, in units the reel winds in one per second
BAIT_MAX, STORE_MAX = 12, 24


def seg_texture(tx, bits):
    t = tx.Grid('p'); t.frame('e')
    for i, (x0, y0, x1, y1) in enumerate(SEGMENTS):
        t.rect(x0, 16 - y1, x1 - 1, 15 - y0, 'n' if bits >> i & 1 else 'f')   # a texture's rows run top to bottom
    return t.tex({'p': PANEL, 'e': '#3a3d44', 'n': SEG_ON, 'f': SEG_OFF})


def seg_parts(bits):
    """A display as a model: a dark panel at the block's front (-z when it faces north), and its segments standing out
    toward the back, where you read it. The wire comes in at the front, behind the panel."""
    parts = [{'box': [1, 0, 0, 15, 16, 3], 'tex': 'panel'}]
    for i, (x0, y0, x1, y1) in enumerate(SEGMENTS):
        # seen from the back (+z) looking toward -z, the viewer's right is +x
        parts.append({'box': [x0, y0, 3, x1, y1, 4], 'tex': 'on' if bits >> i & 1 else 'off'})
    return parts


def setup_devices(api, board, cat, tx, ctx):
    S, sol_now, outdoor_temp, frozen, note = ctx['S'], ctx['sol'], ctx['temp'], ctx['frozen'], ctx['note']
    room = api._host.room
    rng = random.Random()

    def st():
        s = S()
        s.setdefault('houseTemp', None); s.setdefault('greenTemp', None)
        s.setdefault('bait', 6); s.setdefault('fish', 0); s.setdefault('fishMeals', 0)
        s.setdefault('line', {'pos': 0, 'snag': False, 'hooked': False, 'bite': 0, 'nibble': 0, 'next': 0})
        return s

    def comps(fam):
        b = board.built
        return [c for c in (b['comps'] if b else []) if c['family'] == fam]

    def device_on(fam):
        s = board.sim
        if not s: return False
        return any(any(s.read(n)[0] for n in s.ins[c['part']]) for c in comps(fam))

    def src(name, display, width, read, texture, parts=None, **kw):
        if parts: api.blocks.define(name, display=display, hardness=0.6, connects=True, shape='model', texture=texture, parts=parts, **kw)
        else: api.blocks.define(name, display=display, hardness=0.6, connects=True, shape='plate', height=4, texture=texture, **kw)
        cat.add(name, {'kind': 'src', 'display': display, 'ports': [('all', 'out', 'y')], 'in_chips': False,
                       'read': lambda b, c: (read(c) & ((1 << width) - 1), width)}, [f'outpost:{name}'])

    def machine(name, display, label, colour, pic_top, light=8):
        api.blocks.define(name, display=display, hardness=0.6, connects=True,
                          texture={'top': pic_top, 'side': tx.machine_side(label), 'bottom': tx.plate_bottom()})
        api.blocks.define(f'{name}_on', display=f'{display} (on)', hardness=0.6, drops=name, light=light, connects=True,
                          texture={'top': pic_top, 'side': tx.machine_side(label, colour), 'bottom': tx.plate_bottom()})
        cat.add(name, {'kind': 'sink', 'display': display, 'ports': [('all', 'in', 'a')], 'in_chips': False}, [f'outpost:{name}', f'outpost:{name}_on'])

    def light(name, display, colour):
        api.blocks.define(name, display=display, hardness=0.6, connects=True, shape='plate', height=4,
                          texture={'top': tx.led_top(False, colour), 'side': tx.plate_side('in'), 'bottom': tx.plate_bottom()})
        api.blocks.define(f'{name}_on', display=f'{display} (on)', hardness=0.6, drops=name, light=12, connects=True, shape='plate', height=4,
                          texture={'top': tx.led_top(True, colour), 'side': tx.plate_side('in'), 'bottom': tx.plate_bottom()})
        cat.add(name, {'kind': 'sink', 'display': display, 'ports': [('all', 'in', 'a')], 'in_chips': False}, [f'outpost:{name}', f'outpost:{name}_on'])

    def pic(draw, pal):
        t = tx.Grid('k'); t.frame('F', 0); t.frame('f', 1); t.rect(2, 2, 13, 13, 'k'); draw(t)
        return t.tex({'f': '#9aa0a8', 'F': '#6c727b', 'k': '#2b2f37', **pal})

    # ===================== Lab 3: thermometers, the dial, displays =====================
    def thermo_tex(colour):
        t = tx.Grid('w'); t.frame('e')
        for y in range(2, 14, 2): t.rect(10, y, 12 if y % 4 == 2 else 11, y, 'k')
        t.rect(6, 2, 8, 11, 'g'); t.rect(7, 6, 7, 11, 'r'); t.rect(5, 11, 9, 14, 'r'); t.rect(6, 12, 8, 13, 'R')
        return t.tex({'w': '#eeece4', 'e': colour, 'k': '#2b2f37', 'g': '#d6e8f1', 'r': '#e04a3f', 'R': '#ff8a7a'})

    def thermo_parts(face):
        return [{'box': [4, 0, 6, 12, 1, 10], 'tex': 'base'},
                {'box': [4, 1, 8, 12, 15, 9], 'tex': {'z': face, 'side': 'base', 'top': 'base'}, 'fit': True}]

    def temp_bits(t):
        return int(round(t)) & 31

    for name, disp, colour, which in (('thermo_out', 'Outdoor thermometer (otemp, 5 bits)', '#3f76e4', 'out'),
                                      ('thermo_house', 'Indoor thermometer (itemp, 5 bits)', '#c07a45', 'house'),
                                      ('thermo_green', 'Greenhouse thermometer (gtemp, 5 bits)', '#4fbf6a', 'green')):
        face = thermo_tex(colour)
        src(name, disp, 5, (lambda w: lambda c: temp_bits(temps()[w]))(which),
            {'top': face, 'side': '#4c525b', 'base': '#4c525b', 'face': face}, thermo_parts('face'))

    # dials: each position is its own block, so the pointer shows where it's set
    def dial_tex(pos, n, colour):
        t = tx.Grid('k'); t.frame('F', 0); t.frame('f', 1)
        for y in range(16):
            for x in range(16):
                d = ((x + 7.5 - 15) ** 2 + (y + 7.5 - 15) ** 2) ** 0.5
                if d < 6.2: t.px(x, y, 'w')
                if d < 3.0: t.px(x, y, 'c')
        for k in range(n):   # tick marks round the dial, from lower left (first) clockwise to lower right (last)
            a = math.radians(225 - 270 * k / max(1, n - 1))
            t.px(int(8 + 6.8 * math.cos(a)), int(8 - 6.8 * math.sin(a)), 'm')
        a = math.radians(225 - 270 * pos / max(1, n - 1))
        for r in (1.5, 2.5, 3.5, 4.5, 5.2): t.px(int(8 + r * math.cos(a)), int(8 - r * math.sin(a)), 'r')
        return t.tex({'k': '#2b2f37', 'f': '#a9adb3', 'F': '#7c8088', 'w': '#eeece4', 'c': colour, 'm': '#2b2f37', 'r': '#d22f2f'})

    DIALS = {}   # block name -> (dial name, position)

    def dial(name, display, width, n, colour, says):
        names = []
        for k in range(n):
            bn = name if k == 0 else f'{name}_{k}'
            names.append(f'outpost:{bn}')
            DIALS[f'outpost:{bn}'] = (name, k)
            def turn(x, y, z, w, k=k):
                nk = (k + 1) % n
                api.world.set_block(x, y, z, names[nk], api.world.get_meta(x, y, z))
                p = api.actor()
                if p is not None: api.chat(f'{display.split(" (")[0]}: {says(nk)}', to=p)
                return True
            api.blocks.define(bn, display=display, hardness=0.4, drops=name, connects=True, shape='plate', height=3, on_use=turn,
                              texture={'top': dial_tex(k, n, colour), 'side': tx.plate_side('out'), 'bottom': tx.plate_bottom()})
        cat.add(name, {'kind': 'src', 'display': display, 'ports': [('all', 'out', 'y')], 'in_chips': False,
                       'read': lambda b, c: (DIALS.get(b.block(c['pos'])[0], (name, 0))[1], width)}, names)
        cat.variants.pop(name, None)   # a two-position dial is not an off/on pair

    sel_names = ['outside (00)', 'inside (01)', 'the greenhouse (10)']
    dial('dial_sel', 'Weather dial (sel, 2 bits)', 2, 3, '#7a818b', lambda k: f'showing {sel_names[k]}')
    dial('dial_house', 'House dial (htarget, 4 bits)', 4, 16, '#c07a45', lambda k: f'keep the house at {k} notches')
    dial('dial_green', 'Greenhouse dial (gtarget, 4 bits)', 4, 16, '#4fbf6a', lambda k: f'keep the greenhouse at {k} notches')
    dial('dial_drift', 'Drift dial (gtol, 2 bits)', 2, 4, '#d9b24a', lambda k: f'the greenhouse may drift {k} notch{"" if k == 1 else "es"} either way')

    # 7-segment displays: one block per pattern
    DISPLAY = {}   # block name -> pattern
    disp_names = []
    for v in range(128):
        bn = 'display' if v == 0 else f'display_{v}'
        DISPLAY[f'outpost:{bn}'] = v; disp_names.append(f'outpost:{bn}')
        api.blocks.define(bn, display='7-segment display (7 bits)', hardness=0.4, drops='display', facing=True, shape='model', connects=['front'],
                          light=6 if v else 0, texture={'top': seg_texture(tx, 0x7F), 'side': PANEL, 'panel': PANEL, 'on': SEG_ON, 'off': SEG_OFF},
                          parts=seg_parts(v))
    cat.add('display', {'kind': 'sink', 'display': '7-segment display', 'ports': [('front', 'in', 'seg')], 'in_chips': False}, disp_names)

    for name, display, bits in (('display_sign', 'Sign display (minus, 1 bit)', 0x40), ('display_tens', 'Tens display (ten, 1 bit)', 0x06)):
        for on in (False, True):
            bn = f'{name}_on' if on else name
            api.blocks.define(bn, display=display, hardness=0.4, drops=name, facing=True, shape='model', connects=['front'], light=6 if on else 0,
                              texture={'top': seg_texture(tx, bits), 'side': PANEL, 'panel': PANEL, 'on': SEG_ON, 'off': SEG_OFF},
                              parts=seg_parts(bits if on else 0))
        cat.add(name, {'kind': 'sink', 'display': display, 'ports': [('front', 'in', 'a')], 'in_chips': False}, [f'outpost:{name}', f'outpost:{name}_on'])

    def show_displays():
        s = board.sim
        if not s: return
        reg = board.world.reg.B
        for c in comps('display'):
            v = s.read(s.ins[c['part']][0])[0] & 127 if s.ins[c['part']] else 0
            name, meta = board.block(c['pos'])
            want = disp_names[v]
            if name != want and name in DISPLAY: board.world.set_block(*c['pos'], reg[want], meta)

    # ===================== Lab 4: heating =====================
    machine('furnace', 'House furnace', 'FUR', '#ff8a3d', pic(lambda t: (t.rect(4, 4, 11, 12, 'G'), t.rect(5, 8, 10, 11, 'o'), t.rect(6, 9, 9, 10, 'y')),
                                                               {'G': '#5b616b', 'o': '#ff6a2d', 'y': '#ffe27a'}))
    machine('heater', 'Greenhouse heater', 'HTR', '#ff8a3d', pic(lambda t: [t.rect(4, y, 11, y, 'o') for y in (4, 6, 8, 10, 12)],
                                                                {'o': '#ff6a2d'}))
    machine('vents', 'Greenhouse vents', 'VNT', '#9fd3ff', pic(lambda t: [t.rect(3, y, 12, y + 1, 's') for y in (3, 6, 9, 12)],
                                                              {'s': '#cfd3d8'}), light=0)
    light('frost', 'Frost light', '#7fd0ff')

    def temps():
        """The temperatures now, in notches (floats): outside, in the house, in the greenhouse."""
        s = st()
        out = s['forced'].get('otemp', outdoor_temp())
        if s['houseTemp'] is None: s['houseTemp'] = float(max(out, 8))
        if s['greenTemp'] is None: s['greenTemp'] = float(max(out, 10))
        h, g = s['houseTemp'], s['greenTemp']
        return {'out': out, 'house': s['forced'].get('itemp', h), 'green': s['forced'].get('gtemp', g)}

    def heat_step(dt):
        s = st(); t = temps()
        out = t['out']
        day = (sol_now() % 1)
        sun = max(0.0, math.sin(2 * math.pi * day)) if room.weather not in ('rain', 'storm', 'snow') else 0.0   # morning to evening
        h, g = s['houseTemp'], s['greenTemp']
        h += (out - h) * (1 - math.exp(-dt / HOUSE_TAU))
        if device_on('furnace'): h += FURNACE_RATE * dt
        vent = VENT_FACTOR if device_on('vents') else 1.0
        g += (out - g) * (1 - math.exp(-dt * vent / GREEN_TAU))
        g += SUN_RATE * sun * dt
        if device_on('heater'): g += HEATER_RATE * dt
        s['houseTemp'] = max(-15.0, min(15.0, h)); s['greenTemp'] = max(-15.0, min(15.0, g))

    # ===================== Lab 5: daylight =====================
    src('daylight', 'Daylight sensor (day, 1 bit)', 1, lambda c: int((sol_now() % 1) < 0.5 if 'day' not in st()['forced'] else st()['forced']['day']),
        pic(lambda t: (t.rect(6, 6, 9, 9, 'y'), [t.px(x, y, 'y') for x, y in ((7, 3), (8, 3), (7, 12), (8, 12), (3, 7), (3, 8), (12, 7), (12, 8), (4, 4), (11, 4), (4, 11), (11, 11))]),
            {'y': '#ffd23f'}))

    # ===================== Lab 6: fishing =====================
    def line(): return st()['line']
    src('bait_box', 'Bait box (bait, 1 bit)', 1, lambda c: int(st()['bait'] > 0),
        pic(lambda t: (t.rect(3, 5, 12, 12, 'm'), t.rect(3, 5, 12, 5, 'M'), t.rect(6, 8, 9, 9, 'p')), {'m': '#7a5a36', 'M': '#a07850', 'p': '#e08aa0'}),
        on_use=lambda x, y, z, w: refill_bait())
    src('fish_store', 'Fish store (full, 1 bit)', 1, lambda c: int(st()['fish'] >= STORE_MAX),
        pic(lambda t: (t.rect(3, 4, 12, 12, 'm'), t.rect(5, 7, 10, 9, 's'), t.px(11, 7, 's'), t.px(11, 9, 's')), {'m': '#7a5a36', 's': '#9fb4c2'}),
        on_use=lambda x, y, z, w: take_fish())
    src('line_out', 'Line sensor (out, 1 bit)', 1, lambda c: int(line()['pos'] >= LINE_LEN),
        pic(lambda t: (t.rect(3, 12, 12, 12, 'b'), t.rect(11, 4, 11, 12, 'w'), t.rect(10, 4, 12, 4, 'r')), {'b': '#3f76e4', 'w': '#eeece4', 'r': '#e04a3f'}))
    src('line_in', 'Line sensor (linein, 1 bit)', 1, lambda c: int(line()['pos'] <= 0),
        pic(lambda t: (t.rect(4, 4, 11, 11, 's'), t.rect(6, 6, 9, 9, 'k'), t.rect(7, 7, 8, 8, 'w')), {'s': '#cfd3d8', 'k': '#2b2f37', 'w': '#eeece4'}))
    src('float_sensor', 'Float sensor (bite, 1 bit)', 1, lambda c: int(line()['pos'] >= LINE_LEN and (line()['bite'] > 0 or line()['nibble'] > 0)),
        pic(lambda t: (t.rect(3, 10, 12, 12, 'b'), t.rect(6, 5, 9, 7, 'r'), t.rect(6, 8, 9, 9, 'w')), {'b': '#3f76e4', 'r': '#e04a3f', 'w': '#eeece4'}))
    src('hook_sensor', 'Hook sensor (fish, 1 bit)', 1, lambda c: int(line()['hooked']),
        pic(lambda t: (t.rect(8, 3, 8, 10, 's'), t.rect(5, 10, 8, 10, 's'), t.rect(5, 8, 5, 9, 's')), {'s': '#cfd3d8'}))
    machine('arm', 'Casting arm', 'ARM', '#5fe08a', pic(lambda t: [t.px(4 + i, 12 - i, 'm') for i in range(9)], {'m': '#a07850'}))
    machine('reel', 'Reel', 'REL', '#5fe08a', pic(lambda t: (t.rect(4, 4, 11, 11, 's'), t.rect(6, 6, 9, 9, 'k')), {'s': '#cfd3d8', 'k': '#2b2f37'}))
    machine('chute', 'Store chute', 'CHU', '#5fe08a', pic(lambda t: [t.rect(3 + i, 4 + i, 12 - i, 4 + i, 's') for i in range(0, 5)], {'s': '#cfd3d8'}))
    machine('cutter', 'Line cutter', 'CUT', '#e05555', pic(lambda t: ([t.px(4 + i, 4 + i, 's') for i in range(8)], [t.px(11 - i, 4 + i, 's') for i in range(8)]), {'s': '#cfd3d8'}))

    def refill_bait():
        s = st(); p = api.actor()
        if s['bait'] >= BAIT_MAX:
            if p: api.chat('The bait box is full.', to=p)
            return True
        s['bait'] = BAIT_MAX
        if p: api.chat(f'You dig up worms by the shore and fill the bait box ({BAIT_MAX} baits).', to=p)
        return True

    def take_fish():
        s = st(); p = api.actor()
        n = s['fish']
        s['fish'] = 0; s['fishMeals'] += n
        if p: api.chat(f'You clean {n} fish and put {n} meal{"" if n == 1 else "s"} in the food store.' if n else 'The fish store is empty.', to=p)
        return True

    def fish_step():
        """One second of the fishing machine."""
        s = st(); L = line()
        cast, reel, chute, cut = device_on('arm'), device_on('reel'), device_on('chute'), device_on('cutter')
        if cut and L['pos'] > 0:
            L.update(pos=0, snag=False, hooked=False, bite=0, nibble=0)
            s['bait'] = max(0, s['bait'] - 1)
            note('The line cutter cut a snagged line free. A new hook and bait went on.')
            return
        if cast and L['pos'] < LINE_LEN and not reel:
            if frozen():
                return   # the line just bounces off the ice
            L['pos'] = LINE_LEN if L['pos'] >= LINE_LEN - 3 else L['pos'] + 3
            if L['pos'] >= LINE_LEN:
                L.update(snag=rng.random() < 0.12, hooked=False, bite=0, nibble=0, next=rng.randint(3, 14))
            return
        if reel and L['pos'] > 0:
            if L['pos'] >= LINE_LEN and L['bite'] > 0: L['hooked'] = True
            L['bite'] = L['nibble'] = 0
            if not L['snag']: L['pos'] -= 1
            return
        if chute and L['pos'] <= 0 and L['hooked']:
            if s['fish'] < STORE_MAX: s['fish'] += 1
            L['hooked'] = False
            s['bait'] = max(0, s['bait'] - 1)
            return
        if L['pos'] >= LINE_LEN:   # waiting in the water
            if L['bite'] > 0:
                L['bite'] -= 1
                if L['bite'] == 0: L['next'] = rng.randint(4, 14)   # the fish took the bait and swam off
            elif L['nibble'] > 0: L['nibble'] -= 1
            else:
                L['next'] -= 1
                if L['next'] <= 0:
                    if rng.random() < 0.55: L['bite'] = 8
                    else: L['nibble'] = rng.randint(1, 2); L['next'] = rng.randint(2, 8)

    # ===================== running =====================
    def tick(b):
        t = room.world.tick_count
        show_displays()
        if t % 20 == 0:
            heat_step(1.0)
            fish_step()

    board.devices.append(tick)

    def status_lines():
        s = st(); t = temps(); L = line()
        where = 'in' if L['pos'] <= 0 else 'out' if L['pos'] >= LINE_LEN else 'part way'
        return [f'Temperatures: outside {round(t["out"])} · house {round(t["house"])} · greenhouse {round(t["green"])} notches',
                f'Fishing: bait {s["bait"]}/{BAIT_MAX} · fish store {s["fish"]}/{STORE_MAX} · line {where}'
                + (' (snagged)' if L['snag'] and L['pos'] > 0 else '') + (' · fish on the hook' if L['hooked'] else '')]

    def set_temp(which, v):
        s = st()
        if which == 'house': s['houseTemp'] = float(max(-15, min(15, v)))
        elif which == 'green': s['greenTemp'] = float(max(-15, min(15, v)))

    return {'status': status_lines, 'temps': temps, 'set_temp': set_temp, 'refill_bait': refill_bait,
            'fish_meals': lambda: st()['fishMeals']}
