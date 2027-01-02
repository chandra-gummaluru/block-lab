"""The chips of Labs 2 to 6, made only from what the notes in mods/csc258/clues say: for test_clues.py. C is a chip being drawn;
a value is a list of its bits, each a net, the lowest first.
"""


class C:
    def __init__(self, ins, outs, draw):
        self.parts, self.n, self.inputs = [], 0, []
        v = {}
        for name in sorted(ins):
            w = ins[name]
            self.inputs.append({'name': name, 'w': w, 'part': len(self.parts)})
            v[name] = self.bits(self.add('src', [], {'w': w}), w)
        out = draw(self, **{k.replace('in', 'in_') if k == 'in' else k: b for k, b in v.items()})
        self.outputs = [{'name': k, 'w': outs[k], 'net': self.wide(out[k])} for k in sorted(outs)]
        self.netlist = {'nets': self.n, 'parts': self.parts, 'inputs': self.inputs, 'outputs': self.outputs}

    def add(self, k, i, p=None, outs=1):
        o = list(range(self.n, self.n + outs))
        self.n += outs
        self.parts.append({'k': k, 'i': i, 'o': o, 'p': p or {}})
        return o[0] if outs == 1 else o

    def bits(self, net, w):
        return [net] if w == 1 else self.add('split', [net], {'n': w}, w)[::-1]

    def wide(self, bits):
        return bits[0] if len(bits) == 1 else self.add('merge', bits[::-1], {'n': len(bits)})

    def const(self, v, w=1):
        return [self.add('const', [], {'v': v >> i & 1, 'w': 1}) for i in range(w)]

    def no(self, a):
        return self.add('not', [a])

    def all(self, *a):
        for b in a[1:]:
            a = (self.add('and', [a[0], b]),)
        return a[0]

    def any(self, *a):
        for b in a[1:]:
            a = (self.add('or', [a[0], b]),)
        return a[0]

    def xor(self, a, b):
        return self.add('xor', [a, b])

    def mux(self, a, b, s):
        """a when s is 0, b when it's 1, of any width."""
        n = self.no(s)
        return [self.any(self.all(x, n), self.all(y, s)) for x, y in zip(a, b)]

    def plus(self, a, b, c):
        out = []
        for x, y in zip(a, b):
            h = self.xor(x, y)
            out.append(self.xor(h, c))
            c = self.any(self.all(x, y), self.all(h, c))
        return out, c

    def less(self, a, b, w=7):
        """a < b in two's complement, with room enough that nothing overflows: b - a's sign, the other way round."""
        wide = lambda x: x + [x[-1]] * (w - len(x))
        d, _ = self.plus(wide(a), [self.no(x) for x in wide(b)], self.const(1)[0])
        return d[-1]

    def table(self, a, rows, w):
        """What a table says: rows[value of a], w bits."""
        out = []
        for i in range(w):
            hits = [
                self.all(*(x if v >> k & 1 else self.no(x) for k, x in enumerate(a)))
                for v, r in enumerate(rows)
                if r >> i & 1
            ]
            out.append(self.any(*hits) if hits else self.const(0)[0])
        return out

    def same(self, a, v):
        return self.all(*(x if v >> k & 1 else self.no(x) for k, x in enumerate(a)))

    def hold(self, d, clk):
        """A register of D flip-flops. d(q) says what it takes in next."""
        q = [self.n + i for i in range(d.w)]
        self.n += d.w
        for i, x in enumerate(d(q)):
            self.parts.append({'k': 'dff', 'i': [x, clk], 'o': [q[i]], 'p': {}})
        return q


def w(n):
    def mark(f):
        f.w = n
        return f

    return mark


# ----- Lab 2 -----
def house(c, a):
    return [c.no(a[3])], [c.all(*a)]


def garden(c, a):
    return [c.no(a[2])], [c.all(*a)]


def sources(c, lvl3, mud4, clg4, ice4, wet3):
    b = c.any(*lvl3)
    return [b], [c.no(c.any(b, *mud4, *clg4, *ice4, *wet3))]


def pump(c, hneeds, hfull, gneeds, gfull, barrelok, lakeok):
    (hn,), (hf,), (gn,), (gf,), (b,), (l,) = hneeds, hfull, gneeds, gfull, barrelok, lakeok
    any_ = c.any(b, l)
    to_house = c.any(hn, c.all(c.no(gn), c.no(hf)))
    wanted = c.any(to_house, gn, c.no(gf))
    return [c.all(any_, wanted)], [c.all(hn, c.no(any_))], [to_house]


def valves(c, pmp1, tohouse, barrelok):
    (p,), (h,), (b,) = pmp1, tohouse, barrelok
    return [c.all(p, h)], [c.all(p, c.no(h))], [c.all(p, b)], [c.all(p, c.no(b))]


def water(c, lvl1, lvl2, lvl3, mud4, clg4, ice4, wet3):
    b, l = sources(c, lvl3, mud4, clg4, ice4, wet3)
    p, low, to = pump(c, *house(c, lvl1), *garden(c, lvl2), b, l)
    return dict(zip(('pmp1', 'low1', 'vlv1', 'vlv2', 'vlv3', 'vlv4'), (p, low, *valves(c, p, to, b))))


# ----- Lab 3: the segments on sheet 1 -----
LIT = '012345 12 01346 01236 1256 02356 023456 012 0123456 012356'.split()
DIGITS = [sum(1 << int(s) for s in d) for d in LIT]
PLACES = [sum(1 << int(s) for s in d) for d in ('2346', '4', '02345')]


def mux4(c, a, b, c_, d, s):
    return c.mux(c.mux(a, b, s[0]), c.mux(c_, d, s[0]), s[1])


def signmag(c, t):
    n = t[4]
    m, _ = c.plus([c.xor(x, n) for x in t], c.const(0, 5), n)
    return [n], m[:4]


def tensones(c, v):
    ten = c.all(v[3], c.any(v[2], v[1]))
    less, _ = c.plus(v, c.const(6, 4), c.const(0)[0])  # taking away 10 is adding 6, in 4 bits
    return [ten], c.mux(v, less, ten)


def station(c, sel1, tmp1, tmp2, tmp3):
    neg, mag = signmag(c, mux4(c, tmp3, tmp1, tmp2, tmp2, sel1))
    ten, ones = tensones(c, mag)
    return {'lbl1': c.table(sel1, PLACES, 7), 'sgn1': neg, 'ten1': ten, 'one1': c.table(ones, DIGITS, 7)}


# ----- Lab 4 -----
def addsub(c, a, b, sub):
    (s,) = sub
    b = [c.xor(x, s) for x in b]
    y, _ = c.plus(a, b, s)
    over = c.all(c.no(c.xor(a[4], b[4])), c.xor(a[4], y[4]))
    return {'y': y, 'zero': [c.no(c.any(*y))], 'neg': [y[4]], 'ovf': [over]}


def househeat(c, tmp1, set1):
    return [c.less(tmp1, set1 + c.const(0))]


def greenheat(c, tmp2, tmp3, set2, dft2):
    zero = c.const(0)
    warmest, _ = c.plus(set2 + zero * 3, dft2 + zero * 5, zero[0])
    coldest, _ = c.plus(set2 + zero * 3, [c.no(x) for x in dft2 + zero * 5], c.const(1)[0])
    return {
        'htr2': [c.less(tmp2, coldest)],
        'vnt2': [c.all(c.less(warmest, tmp2), c.less(tmp3, tmp2))],
        'frs2': [tmp2[4]],
    }


# ----- Lab 5: the call, written out from sheet 1 -----
short, long_, gap = '1', '111', '0'
S, O = gap.join([short] * 3), gap.join([long_] * 3)
CALL = (gap * 3).join([S, O, S]).ljust(40, '0')


def counter(c, inc, clr, clk):
    def next_(q):
        up, _ = c.plus(q, c.const(0, 4), inc[0])
        return [c.all(x, c.no(clr[0])) for x in up]

    return c.hold(w(4)(next_), clk[0])


def divider(c, run, clk):
    n = counter(c, run, [c.no(run[0])], clk)
    return [c.all(run[0], n[0], n[1])]  # (it never gets past 3: on 3 it starts again)


def divider_(c, run, clk):
    """A counter4 that's cleared on 3 as well."""

    def next_(q):
        up, _ = c.plus(q, c.const(0, 4), run[0])
        end = c.any(c.no(run[0]), c.all(q[0], q[1]))
        return [c.all(x, c.no(end)) for x in up]

    n = c.hold(w(4)(next_), clk[0])
    return [c.all(run[0], n[0], n[1])]


def shift8(c, in_, d, load, shift, clk):
    return c.hold(w(8)(lambda q: c.mux(c.mux(q, in_ + q[:7], shift[0]), d, load[0])), clk[0])


def ring(c, load, shift, clk):
    bits = [int(b) for b in CALL]
    call = [c.const(b)[0] for b in bits]
    return c.hold(w(40)(lambda q: c.mux(c.mux(q, q[1:] + q[:1], shift[0]), call, load[0])), clk[0])[:1]


def sos(c, day3, swt1, clk):
    run = c.all(swt1[0], c.no(day3[0]))
    bit = ring(c, [c.no(run)], divider_(c, [run], clk), clk)
    return {'bcn3': [c.all(run, bit[0])]}


# ----- Lab 6 -----
def nextstate(c, s, bai5, ful5, ice4, out5, lin5, flt5, fsh5, n):
    (bai,), (ful,), (ice,), (out,), (lin,), (flt,), (fsh,) = bai5, ful5, ice4, out5, lin5, flt5, fsh5
    at = [c.same(s, k) for k in range(7)]
    no = c.no
    go = {
        1: [c.all(at[0], bai, no(ful), no(ice)), c.all(at[1], no(out))],
        2: [c.all(at[1], out), c.all(at[2], no(flt), no(c.same(n, 14))), c.all(at[3], no(flt))],
        3: [c.all(at[2], flt), c.all(at[3], flt, no(c.same(n, 2)))],
        4: [c.all(at[2], no(flt), c.same(n, 14)), c.all(at[3], flt, c.same(n, 2)), c.all(at[4], no(lin), no(c.same(n, 11)))],
        5: [c.all(at[4], lin, fsh)],
        6: [c.all(at[4], no(lin), c.same(n, 11))],
    }  # fmt: skip
    to = {k: c.any(*v) for k, v in go.items()}
    return [c.any(*(to[k] for k in to if k >> i & 1)) for i in range(3)]


def outputs(c, s):
    return {'arm5': [c.same(s, 1)], 'rel5': [c.same(s, 4)], 'cht5': [c.same(s, 5)], 'cut5': [c.same(s, 6)]}


def same3(c, a, b):
    return [c.no(c.any(*(c.xor(x, y) for x, y in zip(a, b))))]


def fisher(c, clk, **v):
    s = [c.n + i for i in range(3)]
    c.n += 3
    n = [c.n + i for i in range(4)]
    c.n += 4
    nxt = nextstate(c, s, n=n, **v)
    stay = same3(c, s, nxt)[0]
    up, _ = c.plus(n, c.const(0, 4), c.const(1)[0])
    for q, d in zip(s + n, nxt + [c.all(x, stay) for x in up]):
        c.parts.append({'k': 'dff', 'i': [d, clk[0]], 'o': [q], 'p': {}})
    return {**outputs(c, s), 'state': s}


def named(f, *names):
    def draw(c, **v):
        out = f(c, **v)
        return dict(zip(names, out if isinstance(out, tuple) else (out,)))

    return draw


HOW = {
    'lab2_mux': ('mux2', lambda c, a, b, s: {'y': c.mux(a, b, s[0])}),
    'lab2_demux': ('demux2', lambda c, x, s: {'y0': [c.all(x[0], c.no(s[0]))], 'y1': [c.all(x[0], s[0])]}),
    'lab2_house': ('housestate', named(lambda c, lvl1: house(c, lvl1), 'hneeds', 'hfull')),
    'lab2_garden': ('gardenstate', named(lambda c, lvl2: garden(c, lvl2), 'gneeds', 'gfull')),
    'lab2_sources': ('sources', named(sources, 'barrelok', 'lakeok')),
    'lab2_pump': ('pumpctl', named(pump, 'pmp1', 'low1', 'tohouse')),
    'lab2_valves': ('valvectl', named(valves, 'vlv1', 'vlv2', 'vlv3', 'vlv4')),
    'lab2_waterctl': ('waterctl', water),
    'lab2_power': ('powerctl', lambda c, bat1: {'brk1': [c.any(bat1[2], c.all(bat1[1], bat1[0]))]}),
    'lab3_mux4': ('mux4', lambda c_, a, b, c, d, s: {'y': mux4(c_, a, b, c, d, s)}),
    'lab3_signmag': ('signmag', named(signmag, 'neg', 'mag')),
    'lab3_tensones': ('tensones', named(tensones, 'ten', 'ones')),
    'lab3_digit': ('digit', lambda c, v: {'d': c.table(v, DIGITS, 7)}),
    'lab3_label': ('label', lambda c, s: {'l': c.table(s, PLACES, 7)}),
    'lab3_station': ('station', station),
    'lab4_fulladder': ('fulladder', lambda c, a, b, cin: dict(zip(('s', 'cout'), (lambda r: (r[0], [r[1]]))(c.plus(a, b, cin[0]))))),
    'lab4_adder5': ('adder5', lambda c, a, b, cin: dict(zip(('s', 'cout'), (lambda r: (r[0], [r[1]]))(c.plus(a, b, cin[0]))))),
    'lab4_addsub': ('addsub', addsub),
    'lab4_house': ('househeat', named(househeat, 'fur1')),
    'lab4_greenhouse': ('greenheat', greenheat),
    'lab4_heating': ('heatctl', lambda c, tmp1, tmp2, tmp3, set1, set2, dft2: {'fur1': househeat(c, tmp1, set1), **greenheat(c, tmp2, tmp3, set2, dft2)}),
    'lab5_reg': ('reg8', lambda c, d, load, clk: {'q': c.hold(w(8)(lambda q: c.mux(q, d, load[0])), clk[0])}),
    'lab5_counter': ('counter4', named(counter, 'n')),
    'lab5_divider': ('divider', named(divider_, 'step')),
    'lab5_shift': ('shift8', lambda c, **v: (lambda q: {'q': q, 'out': q[7:]})(shift8(c, **v))),
    'lab5_ring': ('ring40', named(ring, 'bit')),
    'lab5_sos': ('sos', sos),
    'lab6_next': ('nextstate', named(nextstate, 'next')),
    'lab6_outputs': ('outputs', outputs),
    'lab6_same': ('same3', named(same3, 'eq')),
    'lab6_fisher': ('fisher', fisher),
}  # fmt: skip


def chip(bench, b):
    """(its name, its netlist)."""
    name, draw = HOW[bench]
    return name, C(b['in'], b['out'], draw).netlist
