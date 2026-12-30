"""The circuit simulator. Plain Python: it knows nothing about blocks or worlds, so it can be tested on its own.

A circuit is a list of parts and the nets (wires) between them. Every value on a net is a pair (value, width): an
unsigned integer and how many bits it has. Undriven nets read as (0, 1).

The simulator is event-driven: when a net changes, the parts reading it are queued, and each queued part is worked
out in turn and passes its new outputs on straight away. Working parts out one at a time (rather than all at once)
lets feedback circuits such as latches made of NAND gates settle the way real ones do. A circuit that never settles
(an inverter feeding itself) just uses up its budget of steps each tick and carries on next tick.

Parts ('kind', what it reads, what it drives):
    and or xor nand nor xnor   a, b            y        bitwise, as wide as the wider input
    not                        a               y
    const                      -               y        params: v, w
    src                        -               y        a value set from outside (switch, input pin, sensor, clock)
    sink                       any number      -        read from outside (lamp, output pin, pump)
    tap                        a               y        bits lo..hi of a (params: lo, hi)
    join                       hi, lo          y        hi above lo: (hi << width of lo) | lo
    split                      a               n bits   the bits of a, one on each output, the highest first (params: n)
    merge                      n bits          y        its inputs side by side as one n-bit value, the first the highest (params: n)
    dff                        d, clk          q        a D flip-flop: takes d when clk goes from 0 to 1
    chip                       its inputs      its outputs   a saved circuit (params: name)
"""

from collections import deque

EMPTY = (0, 1)
MAX_W = 64


def mask(w):
    return (1 << w) - 1


def fit(v, w):
    w = max(1, min(MAX_W, int(w)))
    return (int(v) & mask(w), w)


class ChipError(Exception):
    pass


class Sim:
    """nets: how many nets. parts: list of dicts {'k': kind, 'p': params, 'i': [net or -1], 'o': [net or -1]}.
    library(name) -> a chip's netlist (for parts of kind 'chip'). states: optional {part index: state} to start from."""

    def __init__(self, nets, parts, library=None, depth=0):
        if depth > 12:
            raise ChipError('Chips are nested more than 12 deep (does a chip contain itself?)')
        self.n = nets
        self.val = [EMPTY] * nets
        self.parts = parts
        self.kind = [p['k'] for p in parts]
        self.params = [p.get('p') or {} for p in parts]
        self.ins = [list(p.get('i') or []) for p in parts]
        self.outs = [list(p.get('o') or []) for p in parts]
        self.state = [None] * len(parts)
        self.last = [[EMPTY] * len(o) for o in self.outs]  # each part's latest outputs
        self.readers = [[] for _ in range(nets)]
        self.drivers = [[] for _ in range(nets)]  # (part, output index)
        for c, ins in enumerate(self.ins):
            for n in ins:
                if n >= 0 and c not in self.readers[n]:
                    self.readers[n].append(c)
        for c, outs in enumerate(self.outs):
            for k, n in enumerate(outs):
                if n >= 0:
                    self.drivers[n].append((c, k))
        self.conflict = [len(d) > 1 for d in self.drivers]  # more than one part drives this net
        for c, k in enumerate(self.kind):
            if k == 'chip':
                name = self.params[c].get('name')
                net = library(name) if library else None
                if net is None:
                    raise ChipError(f'No chip named "{name}"')
                self.state[c] = ChipInstance(net, library, depth + 1)
            elif k == 'src':
                self.state[c] = fit(self.params[c].get('v', 0), self.params[c].get('w', 1))
            elif k == 'dff':
                self.state[c] = {'q': EMPTY, 'clk': 0}
        self.wired = {}  # what the inputs of a machine with no electricity are really on
        self.queue = deque(range(len(parts)))
        self.queued = bytearray([1]) * len(parts)
        self.unsettled = False

    # ----- from outside -----
    def set_source(self, c, v, w=None):
        """Change what a 'src' part puts out."""
        old = self.state[c]
        new = fit(v, old[1] if w is None else w)
        if new != old:
            self.state[c] = new
            self._queue(c)

    off = False  # no electricity: every wire reads 0, and memory is kept until it's back
    # parts with no electricity of their own (power mod): they put out 0, and forget what they held
    dead = frozenset()

    def set_dead(self, c, dead):
        """Cut a part's electricity, or give it back."""
        if dead == (c in self.dead):
            return
        self.dead = self.dead | {c} if dead else self.dead - {c}
        if self.kind[c] == 'sink':  # a machine: as if nothing came in on its wire
            if dead:
                self.wired[c] = self.ins[c]
                self.ins[c] = [-1] * len(self.ins[c])
            else:
                self.ins[c] = self.wired.pop(c)
        if dead and self.kind[c] == 'dff':
            self.state[c] = {'q': EMPTY, 'clk': 0}
        elif dead and self.kind[c] == 'chip':
            old = self.state[c]
            self.state[c] = ChipInstance(old.netlist, *old.made_with)
        self._queue(c)

    def read(self, n):
        if self.off:
            return 0, max(1, self._read(n)[1])
        return self._read(n)

    def _read(self, n):
        return self.val[n] if 0 <= n < self.n else EMPTY

    def _queue(self, c):
        if not self.queued[c]:
            self.queued[c] = 1
            self.queue.append(c)

    # ----- running -----
    def run(self, budget=20000):
        """Work out queued parts until nothing changes or the budget runs out. Returns True if it settled."""
        q, val = self.queue, self.val
        while q and budget > 0:
            budget -= 1
            c = q.popleft()
            self.queued[c] = 0
            outs = self._eval(c)
            for k, n in enumerate(self.outs[c]):
                o = outs[k]
                self.last[c][k] = o
                if n < 0:
                    continue
                if self.conflict[n]:  # several drivers: they are ORed together, and the net is marked as a mistake
                    v, w = 0, 1
                    for d, dk in self.drivers[n]:
                        dv, dw = self.last[d][dk]
                        v |= dv
                        w = max(w, dw)
                    o = (v, w)
                if val[n] != o:
                    val[n] = o
                    for r in self.readers[n]:
                        if not self.queued[r]:
                            self.queued[r] = 1
                            q.append(r)
        self.unsettled = bool(q)
        return not q

    def _in(self, c, i):
        ins = self.ins[c]
        if i >= len(ins) or ins[i] < 0:
            return EMPTY
        return self.val[ins[i]]

    def _eval(self, c):
        k = self.kind[c]
        if c in self.dead:
            return [(0, w) for _, w in self.last[c]]
        if k in GATES:
            (a, wa), (b, wb) = self._in(c, 0), self._in(c, 1)
            w = max(wa, wb)
            return [(GATES[k](a, b, mask(w)), w)]
        if k == 'not':
            a, w = self._in(c, 0)
            return [(~a & mask(w), w)]
        if k == 'const':
            p = self.params[c]
            return [fit(p.get('v', 0), p.get('w', 1))]
        if k == 'src':
            return [self.state[c]]
        if k == 'sink':
            return []
        if k == 'tap':
            p = self.params[c]
            lo, hi = int(p.get('lo', 0)), int(p.get('hi', 0))
            if hi < lo:
                lo, hi = hi, lo
            a, _ = self._in(c, 0)
            return [fit(a >> lo, hi - lo + 1)]
        if k == 'join':
            (h, wh), (l, wl) = self._in(c, 0), self._in(c, 1)
            return [fit((h << wl) | l, wh + wl)]
        if k == 'split':
            a, _ = self._in(c, 0)
            n = int(self.params[c]['n'])
            return [(a >> (n - 1 - i) & 1, 1) for i in range(n)]
        if k == 'merge':
            n = int(self.params[c]['n'])
            v = 0
            for i in range(n):
                v = v << 1 | self._in(c, i)[0] & 1
            return [(v, n)]
        if k == 'dff':
            st = self.state[c]
            d, (clk, _) = self._in(c, 0), self._in(c, 1)
            clk &= 1
            if clk and not st['clk']:
                st['q'] = d
            st['clk'] = clk
            return [st['q']]
        if k == 'chip':
            inst = self.state[c]
            return inst.step([self._in(c, i) for i in range(len(inst.inputs))])
        return [EMPTY] * len(self.outs[c])


GATES = {
    'and': lambda a, b, m: a & b,
    'or': lambda a, b, m: a | b,
    'xor': lambda a, b, m: a ^ b,
    'nand': lambda a, b, m: ~(a & b) & m,
    'nor': lambda a, b, m: ~(a | b) & m,
    'xnor': lambda a, b, m: ~(a ^ b) & m,
}


class ChipInstance:
    """One copy of a saved chip, with its own state (flip-flops inside it remember their values).

    A netlist is {'nets': N, 'parts': [...], 'inputs': [{'name', 'w', 'part'}], 'outputs': [{'name', 'w', 'net'}]}:
    each input is a 'src' part inside, each output is a net inside."""

    def __init__(self, netlist, library=None, depth=0):
        self.netlist, self.made_with = netlist, (library, depth)
        self.inputs = netlist['inputs']
        self.outputs = netlist['outputs']
        self.sim = Sim(netlist['nets'], netlist['parts'], library, depth)
        self.sim.run(50000)

    def step(self, values):
        s = self.sim
        for port, v in zip(self.inputs, values):
            s.set_source(port['part'], v[0], port['w'])
        s.run(50000)
        return [fit(s.read(o['net'])[0], o['w']) for o in self.outputs]

    def port(self, name):
        for i, p in enumerate(self.inputs):
            if p['name'] == name:
                return 'in', i, p
        for i, p in enumerate(self.outputs):
            if p['name'] == name:
                return 'out', i, p
        return None


def chip_parts_used(netlist, library, seen=None):
    """Names of every chip a netlist uses, however deep."""
    seen = set() if seen is None else seen
    for p in netlist['parts']:
        if p['k'] == 'chip':
            n = (p.get('p') or {}).get('name')
            if n and n not in seen:
                seen.add(n)
                sub = library(n)
                if sub:
                    chip_parts_used(sub, library, seen)
    return seen


def count_parts(netlist, library, depth=0):
    """How many basic parts a chip is made of, counting what's inside the chips it uses."""
    if depth > 12:
        return 0
    total = 0
    for p in netlist['parts']:
        if p['k'] == 'chip':
            sub = library((p.get('p') or {}).get('name'))
            total += count_parts(sub, library, depth + 1) if sub else 0
        elif p['k'] not in ('src',):
            total += 1
    return total
