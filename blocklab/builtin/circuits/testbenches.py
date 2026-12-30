"""Runs a test bench on a chip, for the chip tester.

Each bench names the chip's inputs and outputs (with widths) and gives a model: a function from input values to the
outputs it should give. An output the model leaves out (or sets to None) doesn't matter for that input.
Combinational benches try every input combination when there are at most 2**14 of them, and otherwise a fixed,
repeatable sample. Sequential benches give 'steps' instead: inputs to set, clock pulses, and outputs to expect.
The benches themselves come from mods (ModAPI.bench).
"""

import random


def vectors(b, limit=1 << 14, sample=3000):
    names = list(b['in'])
    widths = [b['in'][n] for n in names]
    total = 1
    for w in widths:
        total <<= w
    if total <= limit:
        for i in range(total):
            v, rest = {}, i
            for n, w in zip(names, widths):
                v[n] = rest & ((1 << w) - 1)
                rest >>= w
            yield v
    else:
        for v in b.get('extra', ()):
            yield {n: v.get(n, 0) for n in names}
        rng = random.Random(258)
        for _ in range(sample):
            yield {n: rng.getrandbits(w) for n, w in zip(names, widths)}


def run(b, chip_factory, max_fail=5):
    """Run bench b on a fresh copy of a chip. Returns (passed, lines)."""
    inst = chip_factory()
    have_in = {p['name']: p['w'] for p in inst.inputs}
    have_out = {p['name']: p['w'] for p in inst.outputs}
    lines, bad = [], False
    for n, w in b['in'].items():
        if n not in have_in:
            lines.append(f'The chip has no input named {n} ({w} bit{"s" if w > 1 else ""})')
            bad = True
        elif have_in[n] != w:
            lines.append(f'Input {n} should be {w} bit{"s" if w > 1 else ""}, not {have_in[n]}')
            bad = True
    for n, w in b['out'].items():
        if n not in have_out:
            lines.append(f'The chip has no output named {n} ({w} bit{"s" if w > 1 else ""})')
            bad = True
        elif have_out[n] != w:
            lines.append(f'Output {n} should be {w} bit{"s" if w > 1 else ""}, not {have_out[n]}')
            bad = True
    for n in have_in:
        if n not in b['in']:
            lines.append(f'The chip has an extra input {n}: the bench will leave it at 0')
    if bad:
        return False, lines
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
        vals = {n: 0 for n in order_in}  # inputs keep their values from step to step
        for i, st in enumerate(b['steps']):
            count += 1
            vals.update(st.get('set', {}))
            for _ in range(st.get('clock', 0)):
                inst.step([(vals.get(n, 0) if n != 'clk' else 0, have_in[n]) for n in order_in])
                inst.step([(vals.get(n, 0) if n != 'clk' else 1, have_in[n]) for n in order_in])
            got = dict(
                zip(
                    order_out,
                    (o[0] for o in inst.step([(vals.get(n, 0) if n != 'clk' else 0, have_in[n]) for n in order_in])),
                )
            )
            wrong = [n for n, x in st.get('expect', {}).items() if got.get(n) != x]
            if wrong:
                fails += 1
                if fails <= max_fail:
                    lines.append(
                        f'Step {i + 1} ({st.get("say", "")}): '
                        + ', '.join(f'{n} should be {st["expect"][n]} but is {got[n]}' for n in wrong)
                    )
    if fails > max_fail:
        lines.append(f'...and {fails - max_fail} more')
    lines.insert(0, f'Passed all {count} checks.' if not fails else f'Failed {fails} of {count} checks.')
    return not fails, lines
