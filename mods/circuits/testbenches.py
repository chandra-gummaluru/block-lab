"""Test benches for the chip tester.

Each bench names the chip's inputs and outputs (with widths) and gives a model: a function from input values to the
outputs it should give. An output the model leaves out (or sets to None) doesn't matter for that input.
Combinational benches try every input combination when there are at most 2**16 of them, and otherwise a fixed,
repeatable sample. Sequential benches give 'steps' instead: inputs to set, clock pulses, and outputs to expect.
"""
import random


def bench(inputs, outputs, model=None, steps=None, about=''):
    return {'in': inputs, 'out': outputs, 'model': model, 'steps': steps, 'about': about}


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


def vectors(b, limit=1 << 16, sample=4000):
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
