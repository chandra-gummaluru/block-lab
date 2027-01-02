"""What each lab has to find, open and get done: where its notes hang, what opens its case, and its goals. See clues.py.

A goal's check is fn(v, mem, p): v is what there is to see (clues.View), mem is kept for that goal from one look to the
next (once a second), and p is how far they are. It gives back True when it's done, and until then a few words about how far along
it is, or False.
"""

LABS = {
    1: 'Off Course',
    2: 'Collecting Water',
    3: 'Monitoring the Weather',
    4: 'Heating',
    5: 'SOS',
    6: 'Fishing',
    7: 'Mining Robot',
}

# what the world says when a lab is done
ENDS = {
    1: 'The house has a light. From up here somebody could see it, if anybody came. But the plane\'s water won\'t last, and the pump in the cellar is standing still.',
    2: 'The tanks look after themselves. Now it\'s getting colder, and nobody knows how cold: the sensors are out there, but there\'s nothing to read them on.',
    3: 'You can see how cold it is. That doesn\'t make it any warmer.',
    4: 'The house and the greenhouse keep themselves warm. At night, something passes very high over the valley.',
    5: 'The beacon calls all night by itself. It may take a while for somebody to answer, and the plane\'s food is running low.',
    6: 'There\'ll be fish all winter. The coal is another matter.',
    7: 'The robot is digging, and you never have to go out in the cold for coal again. All that\'s left is to wait for a plane.',
}

# ----- where the notes hang: the block the paper is in, and what it's on: N, E, S or W, the wall on that side -----
N, E, S, W = 1, 2, 3, 4
PLACES = {
    # Lab 1: the cellar, the house, the loft
    'generator': ('label', (5, 51, -28), N),
    'breaker': ('label', (6, 51, -28), N),
    'battery': ('label', (7, 51, -28), N),
    'cables': ('note', (-6, 51, -26), W),
    'codes': ('note', (5, 51, -20), S),
    'fabricator': ('label', (3, 58, -23), E),
    'manual-11': ('note', (4, 59, -30), E),
    'manual-12': ('note', (-4, 59, -22), W),
    'sensor': ('label', (1, 58, -19), N),
    'light-rule': ('note', (3, 62, -21), E),
    'wires': ('note', (-1, 59, -21), S),
    'gates': ('note', (1, 59, -21), S),
    'keys': ('note', (-2, 59, -21), S),
    'materials': ('note', (8, 51, -26), E),
    # Lab 2: the cellar and the pump room, the shore
    'names': ('note', (-5, 51, -28), N),
    'tanks': ('label', (-8, 51, -26), E),
    'barrel': ('label', (6, 59, -19), N),
    'lake': ('label', (-13, 51, -27), N),
    'valves': ('label', (-12, 51, -27), N),
    'water-first': ('note', (-14, 51, -25), W),
    'chips': ('note', (3, 51, -26), E),
    'bench': ('label', (4, 60, -30), E),
    'water-parts': ('note', (-3, 51, -28), N),
    'water-control': ('note', (-3, 51, -20), S),
    'place-chip': ('note', (1, 51, -28), N),
    'coal-saving': ('note', (-5, 51, -20), S),
    # Lab 3: the back wall of the house, the weather station
    'notches': ('note', (-3, 60, -31), N),
    'temperature': ('label', (-1, 60, -57), N),
    'dial': ('label', (-1, 60, -31), N),
    'display': ('label', (1, 60, -31), N),
    'digits': ('note', (5, 60, -57), N),
    'readings': ('note', (3, 60, -31), N),
    'wide': ('note', (3, 60, -57), N),
    'station-parts': ('note', (1, 60, -57), N),
    'station-place': ('note', (2, 60, -38), S),
    # Lab 4: the greenhouse and the terrace
    'heat': ('note', (18, 61, -24), E),
    'stove': ('label', (-4, 60, -26), W),
    'greenhouse-heater': ('label', (12, 59, -18), S),
    'vents': ('label', (18, 61, -19), E),
    'drift': ('note', (12, 61, -20), W),
    'overflow': ('note', (28, 62, -33), N),
    'heat-parts': ('note', (30, 62, -33), N),
    'heat-control': ('note', (29, 62, -21), S),
    # Lab 5: the loft, the lookout
    'morse': ('note', (-1, 64, -23), W),
    'timing': ('note', (-19, 64, -53), N),
    'flipflop': ('label', (-18, 63, -53), N),
    'ring': ('note', (-22, 63, -53), N),
    'sos-parts': ('note', (-20, 64, -53), N),
    'night-only': ('note', (-3, 62, -23), W),
    'sos-place': ('note', (-16, 63, -37), S),
    # Lab 6: the yard
    'by-hand': ('note', (-24, 57, -23), N),
    'bait': ('label', (-27, 57, -23), N),
    'float': ('label', (-20, 58, -23), N),
    'reel': ('label', (-18, 58, -23), N),
    'states': ('note', (-26, 57, -23), N),
    'counting': ('note', (-25, 57, -23), N),
    'fish-parts': ('note', (-19, 58, -23), N),
    'fish-place': ('note', (-27, 58, -23), N),
    # Lab 7: by the computer, and down by the robot
    'bus': ('label', (-4, 59, -24), W),
    'robot': ('label', (15, 5, -18), N),
    'robot-orders': ('note', (16, 5, -15), E),
    'camera': ('note', (13, 5, -18), N),
    'registers': ('note', (-2, 59, -31), N),
    'screen': ('note', (4, 59, -31), N),
    'manual-20': ('note', (-4, 59, -21), W),
    'calls': ('note', (2, 62, -21), S),
    'robot-parts': ('note', (0, 60, -31), N),
}
CASE_AT = {  # where each case stands, and which way it faces (0 north, 1 east, 2 south, 3 west)
    1: ((-1, 58, -31), 2),
    2: ((-14, 50, -27), 1),
    3: ((10, 59, -55), 3),
    4: ((35, 61, -31), 3),
    5: ((-27, 62, -50), 1),
    6: ((-14, 56, -21), 3),
    7: ((3, 62, -22), 3),
}


# ----- the cases: what opens them, and the parts in them -----
def case(lab, title, card, code, holds, kind='bits'):
    return {'id': f'case{lab}', 'lab': lab, 'title': title, 'card': card, 'kind': kind, 'size': len(code), 'code': code, 'holds': holds}


CASES = {
    c['id']: c
    for c in (
        # when the light is on, for s and d: 00, 01, 10, 11
        case(
            1, 'Equipment case: lighting', 'Four switches, left to right. Set by the rule for the light.', '0010',
            [('power:and', 1), ('power:not', 1), ('power:light', 1), ('circuits:switch', 1), ('circuits:lamp', 1), ('power:wire', 16), ('power:cable', 8)],
        ),
        # vlv1 to vlv4: the barrel's water to the garden, then the lake's to the house
        case(
            2, 'Equipment case: water', 'Four switches, then four more: vlv1 to vlv4, twice. First: barrel 5, house 12, garden 2. Then: barrel 0, house 6, garden 6, and nothing wrong with the lake.', '01101001',
            [('circuits:splitter_1', 11), ('power:wire', 64), ('power:cable', 8), ('circuits:lamp', 1), ('circuits:pin_in', 16), ('circuits:pin_out', 12), ('circuits:chipper', 1)],
        ),
        # 10011 is -13, and its ones digit is a 3
        case(
            3, 'Equipment case: displays', 'Seven switches, segment 6 on the left down to segment 0. Set to the ones digit of 10011.', '1001111',
            [('outpost:dial', 1), ('outpost:display', 4), ('circuits:splitter_1', 9), ('circuits:combiner_1', 12), ('power:wire', 64), ('power:cable', 20)],
        ),
        # -15 - 15 = -30
        case(
            4, 'Equipment case: heating', 'Six switches, the highest bit on the left. Reading: 10001. Setting: 1111. Reading minus setting.', '100010',
            [('outpost:dial', 3), ('circuits:lamp', 1), ('power:xor', 10), ('circuits:splitter_1', 15), ('circuits:combiner_1', 10), ('power:wire', 64), ('power:cable', 32)],
        ),
        # units 16 to 23
        case(
            5, 'Equipment case: signalling', 'Eight switches, unit 16 on the left to unit 23. On is light.', '11100010',
            [('power:dff', 6), ('circuits:clock', 1), ('circuits:const', 5), ('circuits:splitter_1', 8), ('circuits:combiner_1', 8), ('power:wire', 32), ('power:cable', 20)],
        ),
        # cast, wait, strike, wait, strike, reel, cut
        case(
            6, 'Equipment case: fishing', 'Seven digits. The states of the trial run, from the first cast until the line was free.', '1232346',
            [('circuits:clock', 1), ('outpost:display', 1), ('power:dff', 2), ('circuits:splitter_1', 10), ('circuits:combiner_1', 6), ('power:wire', 64), ('power:cable', 32)],
            kind='digits',
        ),
        # row 7, column 7: 7 * 16 + 7 = 119
        case(
            7, 'Equipment case: radio', 'Eight switches, the highest bit on the left. Which byte of a picture is the block right in front of the robot? The first one is 0.', '01110111',
            [('outpost:radio', 1), ('outpost:disk', 2), ('torch', 12), ('ration', 4)],
        ),
    )
}  # fmt: skip

# ----- the goals -----
GOALS = []
LAMPS = ('lamp', 'lamp_red', 'lamp_green', 'lamp_blue')


def goal(lab, id, text, check=None, after=(), ask=None, answers=()):
    GOALS.append({'lab': lab, 'id': id, 'text': text, 'check': check, 'after': list(after), 'ask': ask, 'answers': answers})


def opened(n):
    return lambda v, mem, p: f'case{n}' in p['open']


def tests(*benches):
    """All of these test benches passed."""

    def check(v, mem, p):
        got = v.passed(*benches)
        return len(got) == len(benches) or f'{len(got)} of {len(benches)} pass their test'

    return check


def holds(ok, mem, seconds):
    """Whether it has been so for this long, without a break."""
    mem['held'] = mem.get('held', 0) + 1 if ok else 0
    return mem['held'] >= seconds


# Lab 1
def breaker_off(v, mem, p):
    off = all(not v.lit(c) for c in v.parts('power:breaker'))
    return holds(v.power and off and not v.mod('power').power['grid']['mains']['generator'], mem, 5)


def switched(v, mem, lights, seen_as, want, told):
    """A light that goes by a switch: for each switch in the house, what has been seen so far. want: {what's seen: lit}."""
    if not v.power or not lights:
        return False
    best = 0
    tried = mem.setdefault('tried', {})
    here = set()
    for s in v.parts('switch'):
        if not v.in_house(s):
            continue
        k = ','.join(map(str, s['pos']))
        here.add(k)
        t = tried.setdefault(k, {'ok': [], 'bad': 0})
        now = seen_as(int(v.lit(s)))
        if all(int(v.lit(l)) == want[now] for l in lights):
            t['bad'] = 0
            if now not in t['ok']:
                t['ok'].append(now)
        else:
            t['bad'] += 1
            if t['bad'] > 2:  # (it takes a moment to get through the gates)
                t['ok'] = []
        best = max(best, len(t['ok']))
    for k in [k for k in tried if k not in here]:
        del tried[k]
    return best == len(want) or (f'{best} of {len(want)} {told}' if best else False)


def beacon(v, mem, p):
    # (only the one out on the deck)
    lights = [c for c in v.parts('beacon') if v.room.world.conduits.get((c['pos'][0], c['pos'][1] - 1, c['pos'][2]), {}).get('p')]
    return switched(v, mem, lights, lambda s: str(s), {'0': 0, '1': 1}, 'seen: on, and off')


def house_light(v, mem, p):
    lights = [c for c in v.parts('power:light') if v.in_house(c)]
    day = int(v.day)
    return switched(v, mem, lights, lambda s: f'{s}{day}', {'00': 0, '01': 0, '10': 1, '11': 0}, 'seen working: switch on and off, by day and by night')


goal(1, 'power', 'Nothing in the house works. Get the power on.', lambda v, mem, p: holds(v.power, mem, 2))
goal(1, 'quiet', 'Keep the house running with the generator cut off.', breaker_off, ['power'])
goal(1, 'beacon', 'Get the plane\'s beacon light shining from the roof deck, and turn it on and off from inside the house.', beacon, ['power'])
ONE = [['', '?'], ['0', '0'], ['1', '1']]
goal(
    1, 'sensor', 'Find out what the daylight sensor says.', None, ['power'],
    [{'name': 'day', 'label': 'By day', 'type': 'select', 'options': ONE}, {'name': 'night', 'label': 'At night', 'type': 'select', 'options': ONE}],
    [{'name': 'day', 'is': '1'}, {'name': 'night', 'is': '0'}],
)  # fmt: skip
goal(1, 'case1', 'There\'s a locked case by the back wall. See what\'s in it.', opened(1), ['power'])
goal(1, 'light', 'Light the house, but only when its switch is on and it\'s dark.', house_light, ['sensor'])
goal(
    1, 'coal', 'Work out what the light costs in coal over 10 sols, with the generator always running and nothing else on.', None, ['light'],
    [{'name': 'all', 'label': 'If it\'s never turned off', 'type': 'number'}, {'name': 'night', 'label': 'If it\'s on every night, and only at night', 'type': 'number'}],
    [{'name': 'all', 'is': '15'}, {'name': 'night', 'is': '10'}],
)  # fmt: skip


# Lab 2
def water_runs(v, mem, p):
    if not v.passed('lab2_waterctl'):
        return False
    return holds(v.follows('lab2_waterctl'), mem, 10)


goal(2, 'case2', 'There\'s a locked case in the pump room. See what\'s in it.', opened(2))
goal(2, 'parts2', 'Make the parts on the drawings in the cellar.', tests('lab2_mux', 'lab2_demux', 'lab2_house', 'lab2_garden', 'lab2_sources', 'lab2_pump', 'lab2_valves'))
goal(2, 'whole2', 'Put them together into one controller.', tests('lab2_waterctl'), ['parts2'])
goal(2, 'water', 'Make the tanks fill by themselves, from wherever there\'s water.', water_runs, ['whole2'])
goal(2, 'low', 'Hang up a light that warns you when the house is about to run dry.', lambda v, mem, p: v.on('low1', *LAMPS, 'warning') and v.driven('low1'))
goal(2, 'battery', 'Stop the generator from burning coal while the battery has plenty.', lambda v, mem, p: bool(v.passed('lab2_power')) and holds(v.follows('lab2_power'), mem, 5))


# Lab 3
def powered(at):
    return lambda v, mem, p: v.outlet(at)


def displays(v, mem, p):
    n = sum(v.on(k, *DISPLAYS) for k in ('lbl1', 'sgn1', 'ten1', 'one1')) + v.on('sel1', 'dial')
    return n == 5 or f'{n} of 5 in place'


DISPLAYS = ('display', 'display_sign', 'display_tens')


def station(v, mem, p):
    if not v.passed('lab3_station'):
        return False
    at = v.value('sel1')
    if not holds(v.follows('lab3_station'), mem, 2):
        return f'{len(mem.get("read", []))} of 3 places read' if mem.get('read') else False
    mem['read'] = sorted({*mem.get('read', []), at})
    return len([x for x in mem['read'] if x < 3]) == 3 or f'{len(mem["read"])} of 3 places read'


goal(3, 'power3', 'There\'s no power out at the weather station. Get some there.', powered((4, 59, -57)))
goal(3, 'case3', 'There\'s a locked case at the weather station. See what\'s in it.', opened(3))
goal(3, 'board', 'Something is missing from the back wall of the house: five plates, and nothing on them.', displays)
goal(3, 'parts3', 'Make the parts on the drawing at the weather station.', tests('lab3_mux4', 'lab3_signmag', 'lab3_tensones', 'lab3_digit', 'lab3_label'))
goal(3, 'whole3', 'Put them together into one station.', tests('lab3_station'), ['parts3'])
goal(3, 'weather', 'Read how cold it is outside, in the house and in the greenhouse, from your chair.', station, ['whole3', 'board'])


# Lab 4
def dials(v, mem, p):
    n = sum(v.on(k, 'dial') for k in ('set1', 'set2', 'dft2')) + v.on('frs2', *LAMPS, 'frost')
    return n == 4 or f'{n} of 4 in place'


goal(4, 'power4', 'There\'s no power on the terrace. Get some there.', powered((32, 61, -33)))
goal(4, 'case4', 'There\'s a locked case on the terrace. See what\'s in it.', opened(4))
goal(4, 'dials', 'Put up what you need to say how warm it should be, and to be warned of frost.', dials)
goal(4, 'parts4', 'Make the parts on the drawing at the terrace.', tests('lab4_fulladder', 'lab4_adder5', 'lab4_addsub', 'lab4_house', 'lab4_greenhouse'))
goal(4, 'whole4', 'Put them together into one controller.', tests('lab4_heating'), ['parts4'])
goal(4, 'heating', 'Make the house and the greenhouse keep themselves as warm as the dials say.', lambda v, mem, p: holds(v.follows('lab4_heating'), mem, 10), ['whole4', 'dials'])


# Lab 5
def apart(v, mem, p):
    a, b = v.net('swt1'), v.net('bcn3')
    return a is not None and b is not None and a != b and v.on('swt1', 'switch')


def calling(v, mem, p):
    """Three short, three long, three short, with the right gaps, on the beacon's cable."""
    runs = []
    for n, t, x in v.trace:
        if n == 'bcn3' and x is not None:
            runs.append((t, x))
    lens = [(b[0] - a[0], a[1]) for a, b in zip(runs, runs[1:])]
    want = [1, 1, 1, 1, 1, 3, 3, 1, 3, 1, 3, 3, 1, 1, 1, 1, 1]
    for i in range(len(lens) - len(want) + 1):
        some = lens[i : i + len(want)]
        if not some[0][1]:
            continue
        unit = sum(l for l, _ in some) / sum(want)
        if unit >= 4 and all(abs(l / unit - k) < 0.35 for (l, _), k in zip(some, want)):
            return True
    return False


goal(5, 'power5', 'There\'s no power at the lookout. Get some there.', powered((-18, 62, -53)))
goal(5, 'case5', 'There\'s a locked case at the lookout. See what\'s in it.', opened(5))
goal(5, 'parts5', 'Make the parts on the drawing at the lookout.', tests('lab5_reg', 'lab5_counter', 'lab5_divider', 'lab5_shift', 'lab5_ring'))
goal(5, 'whole5', 'Put them together into one signaller.', tests('lab5_sos'), ['parts5'])
goal(5, 'apart', 'The switch in the house still works the beacon directly. It should only give the word.', apart)
goal(5, 'sos', 'Make the beacon call for help all night, with nobody at the switch.', calling, ['whole5', 'apart'])


# Lab 6
def caught(v, mem, p):
    """A cast, a fish reeled in, and into the store."""
    if not v.passed('lab6_fisher'):
        return False
    ups = [n for n, t, x in v.trace if x == 1 and n in ('arm5', 'rel5', 'cht5', 'cut5')]
    return any(ups[i : i + 3] == ['arm5', 'rel5', 'cht5'] for i in range(len(ups)))


goal(6, 'power6', 'There\'s no power in the yard. Get some there.', powered((-17, 56, -23)))
goal(6, 'case6', 'There\'s a locked case in the yard. See what\'s in it.', opened(6))
goal(6, 'baited', 'Get some bait into the bait box.', lambda v, mem, p: v.value('bai5') == 1)
goal(6, 'parts6', 'Make the parts on the drawing in the yard.', tests('lab6_next', 'lab6_outputs', 'lab6_same'))
goal(6, 'whole6', 'Put them together into one controller.', tests('lab6_fisher'), ['parts6'])
goal(6, 'fish', 'Catch a fish without touching the machine.', caught, ['whole6', 'baited'])


# Lab 7
def linked(v, mem, p):
    d = v.mod('outpost').data
    at = [k for k, n in d.get('radios', {}).items() if n == (d.get('robot') or {}).get('link')]
    return any(v.room.world.block_name(*map(int, k.split(','))) == 'outpost:radio' for k in at)


def digging(v, mem, p):
    r = v.mod('outpost').data.get('robot') or {}
    if 'had' not in mem:
        mem['had'] = r.get('coal', 0)
    return r.get('coal', 0) > mem['had']


goal(7, 'case7', 'There\'s one more locked case, up in the loft. See what\'s in it.', opened(7))
goal(7, 'linked', 'There\'s a robot somewhere down in the cave. Get the computer talking to it.', linked)
goal(7, 'parts7', 'Write the subroutines on the page on the back wall.', tests('lab7_colour', 'lab7_fill', 'lab7_draw', 'lab7_receive', 'lab7_keys', 'lab7_send'))
goal(7, 'whole7', 'Put them together into one program.', tests('lab7_robot'), ['parts7'])
goal(7, 'dig', 'Dig some coal without leaving the house.', digging, ['whole7', 'linked'])
