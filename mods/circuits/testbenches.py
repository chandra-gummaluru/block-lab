"""Test benches for the chip tester.

Each bench names the chip's inputs and outputs (with widths) and gives a model: a function from input values to the
outputs it should give. An output the model leaves out (or sets to None) doesn't matter for that input.
Combinational benches try every input combination when there are at most 2**16 of them, and otherwise a fixed,
repeatable sample. Sequential benches give 'steps' instead: inputs to set, clock pulses, and outputs to expect.
"""
import random


def bench(inputs, outputs, model=None, steps=None, about='', extra=()):
    """extra: input values always tried, on top of the sample (the edge cases a random sample might miss)."""
    return {'in': inputs, 'out': outputs, 'model': model, 'steps': steps, 'about': about, 'extra': list(extra)}


# ----- Lab 2: Collecting Water -----
def _house(v): return {'hneeds': int(v['htlvl'] <= 7), 'hfull': int(v['htlvl'] == 15)}
def _garden(v): return {'gneeds': int(v['gtlvl'] <= 3), 'gfull': int(v['gtlvl'] == 7)}


def _sources(v):
    barrel = int(v['rblvl'] > 0)
    lake = int(not barrel and not v['muddy'] and not v['clogged'] and not v['frozen'] and not v['raining'])
    return {'barrelok': barrel, 'lakeok': lake}


def _pump(v):
    supply = v['barrelok'] or v['lakeok']
    if v['hneeds']: target = 1
    elif v['gneeds']: target = 0
    elif not v['hfull']: target = 1
    elif not v['gfull']: target = 0
    else: target = None
    pump = int(bool(supply) and target is not None)
    return {'pump': pump, 'warning': int(bool(v['hneeds']) and not supply), 'tohouse': target if pump else None}


def _valves(v):
    p, h, b = v['pump'], v['tohouse'], v['barrelok']
    return {'housevalve': p & h, 'gardenvalve': p & (1 - h), 'barrelvalve': p & b, 'lakevalve': p & (1 - b)}


def _water(v):
    s = {**_house(v), **_garden(v), **_sources(v)}
    p = _pump(s)
    valves = _valves({'pump': p['pump'], 'tohouse': p['tohouse'] or 0, 'barrelok': s['barrelok']})
    return {'pump': p['pump'], 'warning': p['warning'], **valves}


BENCHES = {
    'lab2_mux': bench({'a': 1, 'b': 1, 's': 1}, {'y': 1}, lambda v: {'y': v['b'] if v['s'] else v['a']},
                      about='a 2-to-1 multiplexer: y is a when s is 0, and b when s is 1'),
    'lab2_demux': bench({'x': 1, 's': 1}, {'y0': 1, 'y1': 1}, lambda v: {'y0': v['x'] & (1 - v['s']), 'y1': v['x'] & v['s']},
                        about='a 1-to-2 demultiplexer'),
    'lab2_house': bench({'htlvl': 4}, {'hneeds': 1, 'hfull': 1}, _house, about='whether the house tank needs water, and whether it is full'),
    'lab2_garden': bench({'gtlvl': 3}, {'gneeds': 1, 'gfull': 1}, _garden, about='the same for the garden tank'),
    'lab2_sources': bench({'rblvl': 3, 'muddy': 1, 'clogged': 1, 'frozen': 1, 'raining': 1}, {'barrelok': 1, 'lakeok': 1}, _sources,
                          about='whether the barrel has water, and whether the lake can be used'),
    'lab2_pump': bench({'hneeds': 1, 'hfull': 1, 'gneeds': 1, 'gfull': 1, 'barrelok': 1, 'lakeok': 1}, {'pump': 1, 'warning': 1, 'tohouse': 1}, _pump,
                       about='whether the pump runs, the warning light, and where the water goes'),
    'lab2_valves': bench({'pump': 1, 'tohouse': 1, 'barrelok': 1}, {'housevalve': 1, 'gardenvalve': 1, 'barrelvalve': 1, 'lakevalve': 1}, _valves,
                         about='which valves to open'),
    'lab2_waterctl': bench({'htlvl': 4, 'gtlvl': 3, 'rblvl': 3, 'muddy': 1, 'clogged': 1, 'frozen': 1, 'raining': 1},
                           {'pump': 1, 'warning': 1, 'housevalve': 1, 'gardenvalve': 1, 'barrelvalve': 1, 'lakevalve': 1}, _water,
                           about='the whole water controller'),
}


# ----- Lab 3: Monitoring the Weather -----
DIGITS = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]   # bit i lights segment i
LABELS = [0x5C, 0x10, 0x3D]                                              # o, i, G


def signed(v, w):
    return v - (1 << w) if v >> (w - 1) & 1 else v


def _signmag(v):
    t = signed(v['t'], 5)
    if t == -16: return {}
    return {'neg': int(t < 0), 'mag': abs(t)}


def _tensones(v):
    return {'ten': int(v['v'] >= 10), 'ones': v['v'] % 10}


def _station(v):
    if v['sel'] == 3: return {}
    t = signed([v['otemp'], v['itemp'], v['gtemp']][v['sel']], 5)
    if t == -16: return {}
    m = abs(t)
    return {'l': LABELS[v['sel']], 'minus': int(t < 0), 'ten': int(m >= 10), 'd': DIGITS[m % 10]}


# ----- Lab 4: Heating -----
def _addsub(v):
    a, b = v['a'], v['b'] ^ (31 if v['sub'] else 0)
    total = a + b + v['sub']
    y = total & 31
    sa, sb, sy = a >> 4, b >> 4, y >> 4
    return {'y': y, 'zero': int(y == 0), 'neg': sy, 'ovf': int(sa == sb and sy != sa)}


def _househeat(v):
    t = signed(v['itemp'], 5)
    if t == -16: return {}
    return {'furnace': int(t < v['htarget'])}


def _greenheat(v):
    g, o = signed(v['gtemp'], 5), signed(v['otemp'], 5)
    if g == -16 or o == -16: return {}
    lo, hi = v['gtarget'] - v['gtol'], v['gtarget'] + v['gtol']
    return {'gheater': int(g < lo), 'vents': int(g > hi and o < g), 'frost': int(g < 0)}


def _heating(v):
    h, g = _househeat(v), _greenheat(v)
    return {**h, **g} if h and g else {}


def _heat_edges():
    """Comparisons that overflow 5 bits: the coldest and warmest readings against the highest and lowest targets."""
    out = []
    for g in (-15, -14, -1, 0, 14, 15):
        for o in (-15, 0, 15):
            for target in (0, 1, 14, 15):
                for tol in (0, 3):
                    out.append({'gtemp': g & 31, 'otemp': o & 31, 'gtarget': target, 'gtol': tol, 'itemp': g & 31, 'htarget': target})
    return out


# ----- Lab 5: SOS -----
SOS = '1010100011101110111000101010000000000000'   # 40 units: S, gap, O, gap, S, then the pause
assert len(SOS) == 40


def _steps_reg():
    out = [{'set': {'d': 0, 'load': 1}, 'clock': 1, 'expect': {'q': 0}, 'say': 'load 0'}]
    for i, d in enumerate((0xA5, 0x3C, 0xFF, 0x01, 0x80)):
        out.append({'set': {'d': d, 'load': 1}, 'clock': 1, 'expect': {'q': d}, 'say': f'load {d:#04x}'})
        out.append({'set': {'d': d ^ 0xFF, 'load': 0}, 'clock': 2, 'expect': {'q': d}, 'say': 'load 0: keep it'})
    out.append({'set': {'d': 0x42, 'load': 1}, 'expect': {'q': 0x80}, 'say': 'no tick yet: nothing changes'})
    return out


def _steps_counter():
    out = [{'set': {'inc': 0, 'clr': 1}, 'clock': 1, 'expect': {'n': 0}, 'say': 'clear'}]
    for k in range(1, 20):
        out.append({'set': {'inc': 1, 'clr': 0}, 'clock': 1, 'expect': {'n': k % 16}, 'say': f'count to {k % 16}'})
    out.append({'set': {'inc': 0, 'clr': 0}, 'clock': 3, 'expect': {'n': 3}, 'say': 'inc 0: hold'})
    out.append({'set': {'inc': 1, 'clr': 1}, 'clock': 1, 'expect': {'n': 0}, 'say': 'clr wins over inc'})
    return out


def _steps_divider():
    out = [{'set': {'run': 0}, 'clock': 2, 'expect': {'step': 0}, 'say': 'run 0'}]
    out.append({'set': {'run': 1}, 'expect': {'step': 0}, 'say': 'run 1, before any tick'})
    for t in range(1, 13):
        out.append({'clock': 1, 'expect': {'step': int(t % 4 == 3)}, 'say': f'tick {t} of running'})
    out.append({'set': {'run': 0}, 'expect': {'step': 0}, 'say': 'run back to 0'})
    out.append({'clock': 1, 'expect': {'step': 0}, 'say': 'one tick with run 0'})
    out.append({'set': {'run': 1}, 'clock': 2, 'expect': {'step': 0}, 'say': 'run again: starts from 0'})
    out.append({'clock': 1, 'expect': {'step': 1}, 'say': 'third tick of running again'})
    return out


def _steps_shift():
    out, q = [], 0
    def go(set_, clock, say):
        nonlocal q
        for _ in range(clock):
            if set_.get('load'): q = set_['d']
            elif set_.get('shift'): q = ((q << 1) | set_['in']) & 0xFF
        out.append({'set': dict(set_), 'clock': clock, 'expect': {'q': q, 'out': q >> 7}, 'say': say})
    go({'d': 0b10110010, 'load': 1, 'shift': 0, 'in': 0}, 1, 'load 10110010')
    go({'d': 0, 'load': 0, 'shift': 0, 'in': 1}, 2, 'hold')
    for k, b in enumerate((1, 0, 0, 1, 1, 0, 1, 1, 1, 0)):
        go({'d': 0, 'load': 0, 'shift': 1, 'in': b}, 1, f'shift in {b}')
    go({'d': 0x5A, 'load': 1, 'shift': 1, 'in': 1}, 1, 'load wins over shift')
    return out


def _steps_ring():
    out = [{'set': {'load': 1, 'shift': 0}, 'clock': 1, 'expect': {'bit': int(SOS[0])}, 'say': 'load the pattern'}]
    out.append({'set': {'load': 0, 'shift': 0}, 'clock': 3, 'expect': {'bit': int(SOS[0])}, 'say': 'shift 0: hold'})
    for k in range(1, 85):
        out.append({'set': {'load': 0, 'shift': 1}, 'clock': 1, 'expect': {'bit': int(SOS[k % 40])}, 'say': f'unit {k % 40} of the pattern'})
    out.append({'set': {'load': 1, 'shift': 1}, 'clock': 1, 'expect': {'bit': int(SOS[0])}, 'say': 'load again: back to the start'})
    return out


def _steps_sos():
    out = [{'set': {'day': 1, 'on': 1}, 'clock': 3, 'expect': {'light': 0}, 'say': 'day: dark'}]
    out.append({'set': {'day': 0, 'on': 0}, 'clock': 3, 'expect': {'light': 0}, 'say': 'night, switch off: dark'})
    def night(ticks, say):
        for t in range(ticks):
            out.append({'set': {'day': 0, 'on': 1}, 'clock': 0 if t == 0 else 1, 'expect': {'light': int(SOS[(t // 4) % 40])},
                        'say': f'{say}, tick {t} (unit {(t // 4) % 40})'})
    night(4 * 40 + 24, 'night, switch on')
    out.append({'set': {'day': 0, 'on': 0}, 'clock': 2, 'expect': {'light': 0}, 'say': 'switch off part way'})
    night(30, 'switch on again: from the start')
    out.append({'set': {'day': 1, 'on': 1}, 'clock': 2, 'expect': {'light': 0}, 'say': 'morning'})
    night(12, 'night again: from the start')
    return out


# ----- Lab 6: Fishing -----
IDLE, CAST, WAIT, STRIKE, REEL, STORE, CUT = range(7)


def next_state(v):
    s, n = v['s'], v['n']
    if s == IDLE: return CAST if v['bait'] and not v['full'] and not v['frozen'] else IDLE
    if s == CAST: return WAIT if v['out'] else CAST
    if s == WAIT:
        if v['bite']: return STRIKE
        if n > 14: return None
        return REEL if n == 14 else WAIT
    if s == STRIKE:
        if not v['bite']: return WAIT
        if n > 2: return None
        return REEL if n == 2 else STRIKE
    if s == REEL:
        if v['linein']: return STORE if v['fish'] else IDLE
        if n > 11: return None
        return CUT if n == 11 else REEL
    if s in (STORE, CUT): return IDLE
    return None


def _outputs(v):
    s = v['s']
    if s == 7: return {}
    return {'cast': int(s == CAST), 'reel': int(s == REEL), 'store': int(s == STORE), 'cut': int(s == CUT)}


def _steps_fisher():
    """A long run against the reference machine, with inputs that change the way the dock's sensors do."""
    rng = random.Random(6)
    s, n = IDLE, 0
    out = []
    ins = {'bait': 1, 'full': 0, 'frozen': 0, 'out': 0, 'linein': 1, 'bite': 0, 'fish': 0}
    plan = ([('quiet', 6)] + [('catch', 1)] * 3 + [('nibble', 1), ('nobite', 1), ('snag', 1), ('nobait', 1), ('full', 1), ('frozen', 1)]
            + [('random', 1)] * 6)
    script = []
    for kind, k in plan:
        for _ in range(k): script.append(kind)
    for kind in script:
        for t in range(rng.randint(40, 60)):
            # what the sensors would say this tick, given the machine's state and the scenario
            ins.update(bait=int(kind != 'nobait'), full=int(kind == 'full'), frozen=int(kind == 'frozen'))
            if s == CAST: ins.update(out=int(t % 3 == 2), linein=0)
            elif s in (WAIT, STRIKE):
                ins.update(out=1, linein=0)
                if kind == 'catch': ins['bite'] = int(s == STRIKE or n >= 4)
                elif kind == 'nibble': ins['bite'] = int(s == WAIT and n in (2, 9)) or int(s == STRIKE and n < 1)
                elif kind == 'random': ins['bite'] = int(rng.random() < 0.35)
                else: ins['bite'] = 0
            elif s == REEL:
                ins.update(out=0, bite=0, linein=int(kind != 'snag' and n >= 3), fish=int(kind == 'catch' or (kind == 'random' and rng.random() < 0.6)))
            else: ins.update(out=0, linein=1, bite=0)
            nxt = next_state({**ins, 's': s, 'n': n})
            n = 0 if nxt != s else (n + 1) & 15
            s = nxt
            out.append({'set': dict(ins), 'clock': 1, 'expect': {'state': s, **_outputs({'s': s})}, 'say': f'{kind}: tick {t}'})
    return out


BENCHES.update({
    'lab3_mux4': bench({'a': 5, 'b': 5, 'c': 5, 'd': 5, 's': 2}, {'y': 5}, lambda v: {'y': [v['a'], v['b'], v['c'], v['d']][v['s']]},
                       about='a 4-to-1 multiplexer for 5-bit values: y is a, b, c or d as s is 0, 1, 2 or 3'),
    'lab3_signmag': bench({'t': 5}, {'neg': 1, 'mag': 4}, _signmag, about='a temperature\'s sign, and how far it is from zero'),
    'lab3_tensones': bench({'v': 4}, {'ten': 1, 'ones': 4}, _tensones, about='a number from 0 to 15 split into tens and ones'),
    'lab3_digit': bench({'v': 4}, {'d': 7}, lambda v: {'d': DIGITS[v['v']]} if v['v'] < 10 else {},
                        about='the segments that show v as a digit, 0 to 9'),
    'lab3_label': bench({'s': 2}, {'l': 7}, lambda v: {'l': LABELS[v['s']]} if v['s'] < 3 else {},
                        about='the segments that show o, i or G'),
    'lab3_station': bench({'gtemp': 5, 'itemp': 5, 'otemp': 5, 'sel': 2}, {'d': 7, 'l': 7, 'minus': 1, 'ten': 1}, _station,
                          about='the whole weather station'),
    'lab4_fulladder': bench({'a': 1, 'b': 1, 'cin': 1}, {'cout': 1, 's': 1},
                            lambda v: {'s': (v['a'] + v['b'] + v['cin']) & 1, 'cout': (v['a'] + v['b'] + v['cin']) >> 1}, about='a full adder'),
    'lab4_adder5': bench({'a': 5, 'b': 5, 'cin': 1}, {'cout': 1, 's': 5},
                         lambda v: {'s': (v['a'] + v['b'] + v['cin']) & 31, 'cout': (v['a'] + v['b'] + v['cin']) >> 5}, about='a 5-bit adder'),
    'lab4_addsub': bench({'a': 5, 'b': 5, 'sub': 1}, {'neg': 1, 'ovf': 1, 'y': 5, 'zero': 1}, _addsub,
                         about='a + b or a - b, with the zero, negative and overflow flags'),
    'lab4_house': bench({'htarget': 4, 'itemp': 5}, {'furnace': 1}, _househeat, about='whether to light the furnace'),
    'lab4_greenhouse': bench({'gtarget': 4, 'gtemp': 5, 'gtol': 2, 'otemp': 5}, {'frost': 1, 'gheater': 1, 'vents': 1}, _greenheat,
                             about='the greenhouse heater, the vents and the frost light', extra=_heat_edges()),
    'lab4_heating': bench({'gtarget': 4, 'gtemp': 5, 'gtol': 2, 'htarget': 4, 'itemp': 5, 'otemp': 5},
                          {'frost': 1, 'furnace': 1, 'gheater': 1, 'vents': 1}, _heating, about='the whole heating controller',
                          extra=_heat_edges()),
    'lab5_reg': bench({'clk': 1, 'd': 8, 'load': 1}, {'q': 8}, steps=_steps_reg(), about='an 8-bit register with load'),
    'lab5_counter': bench({'clk': 1, 'clr': 1, 'inc': 1}, {'n': 4}, steps=_steps_counter(), about='a 4-bit counter with clear'),
    'lab5_divider': bench({'clk': 1, 'run': 1}, {'step': 1}, steps=_steps_divider(), about='step: 1 for one tick in every 4 while run is 1'),
    'lab5_shift': bench({'clk': 1, 'd': 8, 'in': 1, 'load': 1, 'shift': 1}, {'out': 1, 'q': 8}, steps=_steps_shift(), about='an 8-bit shift register'),
    'lab5_ring': bench({'clk': 1, 'load': 1, 'shift': 1}, {'bit': 1}, steps=_steps_ring(), about='the 40-unit SOS pattern going round a ring'),
    'lab5_sos': bench({'clk': 1, 'day': 1, 'on': 1}, {'light': 1}, steps=_steps_sos(), about='the whole SOS circuit'),
    'lab6_next': bench({'bait': 1, 'bite': 1, 'fish': 1, 'frozen': 1, 'full': 1, 'linein': 1, 'n': 4, 'out': 1, 's': 3}, {'next': 3},
                       lambda v: {'next': next_state(v)}, about='the fishing machine\'s next state'),
    'lab6_outputs': bench({'s': 3}, {'cast': 1, 'cut': 1, 'reel': 1, 'store': 1}, _outputs, about='what to switch on in each state'),
    'lab6_same': bench({'a': 3, 'b': 3}, {'eq': 1}, lambda v: {'eq': int(v['a'] == v['b'])}, about='whether two 3-bit values are equal'),
    'lab6_fisher': bench({'bait': 1, 'bite': 1, 'clk': 1, 'fish': 1, 'frozen': 1, 'full': 1, 'linein': 1, 'out': 1},
                         {'cast': 1, 'cut': 1, 'reel': 1, 'state': 3, 'store': 1}, steps=_steps_fisher(), about='the whole fishing controller'),
})


def vectors(b, limit=1 << 14, sample=3000):
    names = list(b['in'])
    widths = [b['in'][n] for n in names]
    total = 1
    for w in widths: total <<= w
    if total <= limit:
        for i in range(total):
            v, rest = {}, i
            for n, w in zip(names, widths): v[n] = rest & ((1 << w) - 1); rest >>= w
            yield v
    else:
        for v in b.get('extra', ()): yield {n: v.get(n, 0) for n in names}
        rng = random.Random(258)
        for _ in range(sample): yield {n: rng.getrandbits(w) for n, w in zip(names, widths)}


def run(b, chip_factory, max_fail=5):
    """Run bench b on a fresh copy of a chip. Returns (passed, lines)."""
    inst = chip_factory()
    have_in = {p['name']: p['w'] for p in inst.inputs}
    have_out = {p['name']: p['w'] for p in inst.outputs}
    lines, bad = [], False
    for n, w in b['in'].items():
        if n not in have_in: lines.append(f'The chip has no input named {n} ({w} bit{"s" if w > 1 else ""})'); bad = True
        elif have_in[n] != w: lines.append(f'Input {n} should be {w} bit{"s" if w > 1 else ""}, not {have_in[n]}'); bad = True
    for n, w in b['out'].items():
        if n not in have_out: lines.append(f'The chip has no output named {n} ({w} bit{"s" if w > 1 else ""})'); bad = True
        elif have_out[n] != w: lines.append(f'Output {n} should be {w} bit{"s" if w > 1 else ""}, not {have_out[n]}'); bad = True
    for n in have_in:
        if n not in b['in']: lines.append(f'The chip has an extra input {n}: the bench will leave it at 0')
    if bad: return False, lines
    order_in = [p['name'] for p in inst.inputs]
    order_out = [p['name'] for p in inst.outputs]
    fails, count = 0, 0
    if b['model']:
        for v in vectors(b):
            count += 1
            got = dict(zip(order_out, (o[0] for o in inst.step([(v.get(n, 0), have_in[n]) for n in order_in]))))
            want = b['model'](v)
            wrong = [n for n, x in want.items() if x is not None and n in got and got[n] != x]
            if wrong:
                fails += 1
                if fails <= max_fail:
                    ins = ', '.join(f'{n}={v[n]:0{b["in"][n]}b}' if b['in'][n] > 1 else f'{n}={v[n]}' for n in b['in'])
                    lines.append(f'With {ins}: ' + ', '.join(f'{n} should be {want[n]} but is {got[n]}' for n in wrong))
    if b['steps']:
        vals = {n: 0 for n in order_in}   # inputs keep their values from step to step
        for i, st in enumerate(b['steps']):
            count += 1
            vals.update(st.get('set', {}))
            for _ in range(st.get('clock', 0)):
                inst.step([(vals.get(n, 0) if n != 'clk' else 0, have_in[n]) for n in order_in])
                inst.step([(vals.get(n, 0) if n != 'clk' else 1, have_in[n]) for n in order_in])
            got = dict(zip(order_out, (o[0] for o in inst.step([(vals.get(n, 0) if n != 'clk' else 0, have_in[n]) for n in order_in]))))
            wrong = [n for n, x in st.get('expect', {}).items() if got.get(n) != x]
            if wrong:
                fails += 1
                if fails <= max_fail: lines.append(f'Step {i + 1} ({st.get("say", "")}): ' + ', '.join(f'{n} should be {st["expect"][n]} but is {got[n]}' for n in wrong))
    if fails > max_fail: lines.append(f'...and {fails - max_fail} more')
    lines.insert(0, f'Passed all {count} checks.' if not fails else f'Failed {fails} of {count} checks.')
    return not fails, lines
