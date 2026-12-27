"""Circuits: wires, gates, switches, lamps, pins, chips and a chip tester, for CSC258.

Keys (client.js): I shows what you're looking at and the values on it, R changes the settings of the part you're
looking at (a pin's name and width, a constant's value...), G opens the chips menu (save the circuit you're looking
at as a chip, choose a chip to place, delete one). Right-click a switch or a 1-bit input pin to flip it, and a chip
tester to test the chip sitting on it.

How it works: board.py turns the blocks into a circuit, sim.py runs it, testbenches.py checks chips.
"""
import re
import textures as tx
from blocklab import kit
from board import Board, Catalog, DIRS4, key, unkey, build, row, side_vec, to_chip, SIX
from sim import ChipInstance, ChipError, chip_parts_used, count_parts
import testbenches

WIRES = ('copper', 'red', 'blue', 'green', 'yellow', 'purple')
GATES = {'and': 'AND', 'or': 'OR', 'xor': 'XOR', 'nand': 'NAND', 'nor': 'NOR', 'xnor': 'XNOR'}
NAME_RE = re.compile(r'^[a-z][a-z0-9_]{0,31}$')
ROWS = {'splitter': 'split', 'combiner': 'merge'}      # parts that are a row of blocks, one for each bit, and what the simulator calls them
MAX_BITS = 16
CONFIGURABLE = ('pin_in', 'pin_out', 'const', 'tap', 'clock')


def setup(api):
    cat = Catalog()
    selected = {}          # player name -> chip name they chose to place
    forms = {}             # (player id, form id) -> callback(values, button)
    counter = [0]

    def library(name):
        return api.data.setdefault('chips', {}).get(name)

    board = Board(api, cat, library)
    api.circuits = board   # so other mods (the story's devices) can reach the board
    board.textures = tx

    # ===================== blocks =====================
    # Parts look like the real ones, on a square of circuit board, with terminals where wires join (output to the front, copper; inputs silver): see
    # blocklab/kit.py. Wires lie flat on the ground, reaching toward wires with the same band and parts with a contact on that side.
    def plate(name, display, symbol, ports, **kw):
        """ports: {side: 'in'|'out'} for a facing part. The wire-joining sides come from it."""
        api.blocks.define(name, display=display, facing=True, shape='model', hardness=0.3, mount=True, connects=[s for s in ports], **kit.part(symbol, ports), **kw)

    # Plain copper wire is the one everybody uses. The banded ones are only here for circuits built before the crossover: they aren't on any list.
    for colour in WIRES:
        n = 'wire' if colour == 'copper' else f'wire_{colour}'
        disp = 'Copper wire' if colour == 'copper' else f'Copper wire ({colour} band)'
        api.blocks.define(n, display=disp, texture={'top': tx.cable(colour, False), 'side': tx.cable(colour, False), 'bottom': tx.cable(colour, False, True)}, hardness=0.1, mount=True, shape='wire', group=colour,
                          listed=None if colour == 'copper' else False)
        api.blocks.define(f'{n}_on', display=f'{disp}, carrying a 1', texture={'top': tx.cable(colour, True), 'side': tx.cable(colour, True), 'bottom': tx.cable(colour, True, True)}, hardness=0.1, mount=True, drops=n, light=4,
                          shape='wire', group=colour)
        cat.add(f'wire:{colour}', {'kind': 'wire', 'display': disp, 'ports': []}, [f'circuits:{n}', f'circuits:{n}_on'])

    # The crossover: one wire lies flat, the other hops over it
    looks = {}
    for ns in (False, True):
        for ew in (False, True):
            n = {(False, False): 'cross', (True, False): 'cross_ns', (False, True): 'cross_ew', (True, True): 'cross_on'}[ns, ew]
            looks[ns, ew] = f'circuits:{n}'
            api.blocks.define(n, display='Crossover (two wires that don\'t touch)', hardness=0.1, mount=True, drops='cross', light=4 if ns or ew else 0, shape='model',
                              connects=['front', 'back', 'left', 'right'], texture=tx.crossing(ns, ew), parts=[
                                  {'box': [0, 0, 6, 16, 1, 10], 'tex': 'ew'},
                                  {'box': [6, 0, 0, 10, 1, 3], 'tex': 'ns'}, {'box': [6, 0, 13, 10, 1, 16], 'tex': 'ns'},
                                  {'box': [6, 0, 3, 10, 5, 4], 'tex': 'ns'}, {'box': [6, 0, 12, 10, 5, 13], 'tex': 'ns'},
                                  {'box': [6, 4, 4, 10, 5, 12], 'tex': 'ns'}])
    cat.add('cross', {'kind': 'cross', 'display': 'Crossover', 'ports': [], 'looks': looks}, list(looks.values()))

    # A terminal: where a cable comes out of a wall, with its name on it
    api.blocks.define('terminal', display='Terminal (a cable comes out here)', hardness=0.5, facing=True, label=True, connects=['front', 'back', 'down'], texture=tx.terminal())
    cat.add('terminal', {'kind': 'through', 'display': 'Terminal', 'ports': []}, ['circuits:terminal'])

    for g, label in GATES.items():
        plate(g, f'{label} gate', g, {'left': 'in', 'right': 'in', 'front': 'out'})
        cat.add(g, {'kind': g, 'display': f'{label} gate', 'ports': [('left', 'in', 'a'), ('right', 'in', 'b'), ('front', 'out', 'y')]}, [f'circuits:{g}'])
    plate('not', 'NOT gate', 'not', {'back': 'in', 'front': 'out'})
    cat.add('not', {'kind': 'not', 'display': 'NOT gate', 'ports': [('back', 'in', 'a'), ('front', 'out', 'y')]}, ['circuits:not'])

    def flip_switch(x, y, z, w):
        name = w.get_block(x, y, z)
        w.set_block(x, y, z, 'switch' if name == 'circuits:switch_on' else 'switch_on', w.get_meta(x, y, z))
        return True
    for n, on in (('switch', False), ('switch_on', True)):
        api.blocks.define(n, display='Switch (on)' if on else 'Switch', hardness=0.3, mount=True, on_use=flip_switch, shape='model', facing=True, connects=kit.JOINS['out'],
                          drops='switch', **kit.switch(on))
    cat.add('switch', {'kind': 'src', 'display': 'Switch', 'ports': kit.PORT['out'], 'in_chips': False}, ['circuits:switch', 'circuits:switch_on'])

    # The lamp comes in four colours: right-click it for the next. Each is a pair of blocks, but only the first is on any list.
    COLOURS = ('', '_red', '_green', '_blue')
    def next_colour(x, y, z, w):
        n = w.get_block(x, y, z)[len('circuits:lamp'):]; on = n.endswith('_on'); c = n[:-3] if on else n
        w.set_block(x, y, z, f"lamp{COLOURS[(COLOURS.index(c) + 1) % 4]}{'_on' if on else ''}", w.get_meta(x, y, z)); return True
    for c, colour in zip(COLOURS, (kit.AMBER, kit.RED, kit.GREEN, kit.ICE)):
        for on in (False, True):
            api.blocks.define(f"lamp{c}{'_on' if on else ''}", display=f"Lamp ({c[1:]})" if c else 'Lamp (LED, lit)' if on else 'Lamp (LED; right-click for its colour)', hardness=0.3, mount=True, on_use=next_colour,
                              drops='lamp' if on or c else None, light=12 if on else 0, shape='model', facing=True, connects=kit.JOINS['in'], **kit.light(colour, on))
        cat.add(f'lamp{c}', {'kind': 'sink', 'display': 'Lamp', 'ports': kit.PORT['in'], 'in_chips': False}, [f'circuits:lamp{c}', f'circuits:lamp{c}_on'])

    def use_pin(x, y, z, w):
        p = board.params((x, y, z))
        if int(p.get('w', 1)) == 1:
            board.set_params((x, y, z), v=1 - int(p.get('v', 0)))
        else:
            configure(api.actor(), (x, y, z))
        return True
    plate('pin_in', 'Input pin', 'pin_in', {'front': 'out'}, on_use=use_pin)
    cat.add('pin_in', {'kind': 'src', 'display': 'Input pin', 'ports': [('front', 'out', 'y')]}, ['circuits:pin_in'])
    plate('pin_out', 'Output pin', 'pin_out', {'back': 'in'})
    cat.add('pin_out', {'kind': 'sink', 'display': 'Output pin', 'ports': [('back', 'in', 'a')]}, ['circuits:pin_out'])
    plate('const', 'Constant', 'const', {'front': 'out'})
    cat.add('const', {'kind': 'const', 'display': 'Constant', 'ports': [('front', 'out', 'y')]}, ['circuits:const'])
    # A splitter takes one n-bit value apart into n single bits, and a combiner puts n single bits together into one n-bit value. Each is a row
    # of n blocks, going to the right from the one you place, the highest bit first. Every block has a name of its own for each size and bit
    # (they look different); the item is the first of a 2-bit one.
    for fam, kind in ROWS.items():
        name = lambda n: fam if n == 2 else f'{fam}_{n}'
        shown = 'Splitter (one n-bit input to n single bits)' if kind == 'split' else 'Combiner (n single bits to one n-bit output)'
        one = 'front' if kind == 'split' else 'back'
        for n in range(2, MAX_BITS + 1):
            api.blocks.define(name(n), display=shown if n == 2 else fam.capitalize(), hardness=0.3, facing=True, mount=True, shape='model', drops=None if n == 2 else fam, on_use=lambda x, y, z, w: resize_ask(api.actor(), (x, y, z)),
                              connects=['front', 'back'], **kit.bits(kind, n - 1, n))
        # the rest of the row: how it looks depends on the size too. The ones named bit are from before it did.
        for i, n, b in [(i, n, f'{fam}_{n}_{i}') for n in range(2, MAX_BITS + 1) for i in range(n - 1)] + [(i, MAX_BITS, f'{fam}_bit{i}') for i in range(MAX_BITS - 1)]:
            api.blocks.define(b, display=fam.capitalize(), hardness=0.3, facing=True, mount=True, shape='model', drops=fam, on_use=lambda x, y, z, w: resize_ask(api.actor(), (x, y, z)),
                              connects=[one], **kit.bits(kind, i, n))
        size = {f'circuits:{name(n)}': n for n in range(2, MAX_BITS + 1)}; bit = {(n, i): f'circuits:{fam}_{n}_{i}' for n in range(2, MAX_BITS + 1) for i in range(n - 1)}; old = [f'circuits:{fam}_bit{i}' for i in range(MAX_BITS - 1)]
        cat.add(fam, {'kind': kind, 'display': fam.capitalize(), 'ports': [], 'size': size, 'bits': bit, 'old': old}, [*size, *bit.values(), *old])
    # the ones from before: any range of bits, and two values of any width. Only here for circuits built with them.
    plate('tap', 'Splitter (takes some bits)', 'tap', {'back': 'in', 'front': 'out'}, listed=False)
    cat.add('tap', {'kind': 'tap', 'display': 'Splitter', 'ports': [('back', 'in', 'a'), ('front', 'out', 'y')]}, ['circuits:tap'])
    plate('join', 'Combiner (puts two values together)', 'join', {'left': 'in', 'right': 'in', 'front': 'out'}, listed=False)
    cat.add('join', {'kind': 'join', 'display': 'Combiner', 'ports': [('left', 'in', 'hi'), ('right', 'in', 'lo'), ('front', 'out', 'y')]}, ['circuits:join'])
    api.blocks.define('clock', display='Clock', hardness=0.3, mount=True, shape='model', facing=True, connects=kit.JOINS['out'], **kit.part('clock', {'front': 'out'}))
    cat.add('clock', {'kind': 'src', 'display': 'Clock', 'ports': [(('front', 'down'), 'out', 'clk')]}, ['circuits:clock'])
    plate('dff', 'D flip-flop', 'dff', {'back': 'in', 'left': 'in', 'front': 'out'})
    cat.add('dff', {'kind': 'dff', 'display': 'D flip-flop', 'ports': [('back', 'in', 'd'), ('left', 'in', 'clk'), ('front', 'out', 'q')]}, ['circuits:dff'])

    api.blocks.define('chip', display='Chip', facing=True, hardness=0.5, drops=[], shape='model', connects=['front', 'back'], **kit.chip())
    cat.add('chip', {'kind': 'chipbody', 'display': 'Chip', 'ports': []}, ['circuits:chip'])

    def use_tester(x, y, z, w):
        tester_menu(api.actor(), (x, y, z)); return True
    for state in ('idle', 'pass', 'fail'):
        n = 'tester' if state == 'idle' else f'tester_{state}'
        api.blocks.define(n, display='Chip tester', hardness=0.5, pliers=True, drops='tester', on_use=use_tester, light=6 if state != 'idle' else 0, shape='model', solid=True,
                          **kit.tester(state))

    # ===================== recipes (survival) =====================
    # There's one copper wire: what the anvil draws from a rod is this one
    reg = api._host.room.registry
    if 'copper_wire' in reg.items:
        reg.items['copper_wire']['state'] = 'circuits:wire'
        for rec in reg.recipes:
            if rec.get('out', [None])[0] == 'copper_wire': rec['out'][0] = 'circuits:wire'
    api.recipes.add(('wire', 8), shapeless=['iron_ingot', 'stick'])
    api.recipes.add(('cross', 1), shapeless=['wire', 'wire'])
    api.recipes.add(('terminal', 1), shapeless=['wire', 'iron_ingot'])
    api.recipes.add(('switch', 1), shape=['s', 'c'], key={'s': 'stick', 'c': 'cobblestone'})
    api.recipes.add(('lamp', 2), shape=['g', 'c', 'g'], key={'g': 'glass', 'c': 'coal'})

    # ===================== keeping track of circuit blocks =====================
    @api.on('block_change')
    def changed(e):
        fa, fb = cat.of(e['from']), cat.of(e['to'])
        if fa is None and fb is None: return
        pos = (e['x'], e['y'], e['z'])
        parts = board.parts()
        if fb: parts[key(*pos)] = 1
        elif key(*pos) in parts: del parts[key(*pos)]; api.data.get('params', {}).pop(key(*pos), None)      # its name and settings go with it
        if fa != fb: board.dirty = True
        if fb == 'chip' and fa != 'chip' and e['cause'] == 'player' and (e['meta'] >> 2) == 0:
            place_chip(e.get('player'), pos, e['meta'] & 3)
        elif fa == 'chip' and fb != 'chip':
            remove_chip(pos, e.get('player') if e['cause'] == 'player' else None)
        if fb in ROWS and fa != fb and e['cause'] == 'player' and e['to'] == f'circuits:{fb}': place_row(e.get('player'), fb, pos, e['meta'])
        elif fa in ROWS and fa != fb and not busy: remove_row(pos)
        if fb in CONFIGURABLE and fa != fb and e.get('player') is not None:
            configure(e['player'], pos)

    # ----- splitters and combiners: a row of blocks. Where each one is: data['rows'], first block -> [family, meta, how many bits] -----
    busy = []
    def rows(): return api.data.setdefault('rows', {})

    def quietly(blocks):
        """Set blocks as the row's own doing: not the player's, and without the row looking at itself."""
        w = board.world; was = w.cause; w.cause = 'script'; busy.append(1)
        try:
            for p, b, m in blocks: w.set_block(*p, w.reg.B[b] if b else 0, m)
        finally: w.cause = was; busy.pop()

    def row_at(pos):
        return next((k for k, (fam, meta, n) in rows().items() if tuple(pos) in row(unkey(k), meta, n)), None)

    def lay_row(at, fam, meta, n):
        """Make the row at this first block n long. Returns a reason if there's no room for it."""
        w = board.world; had = rows().get(key(*at)); old = set(row(at, meta, had[2])) if had else {at}; new = row(at, meta, n)
        if any(w.get_block(*s) != 0 for s in new if s not in old): return f'A {n}-bit {fam} is {n} blocks long: it needs {n - 1} empty block{"s" if n > 2 else ""} to its right.'
        spec = cat.specs[fam]; first = next(b for b, k in spec['size'].items() if k == n)
        quietly([(s, None, 0) for s in old - set(new)] + [(s, spec['bits'][n, n - 1 - i] if i else first, meta) for i, s in enumerate(new)])
        rows()[key(*at)] = [fam, meta, n]; board.dirty = True

    def wire_width(at, side, meta):
        """How many bits the wire on one side of a block has now, or 0 if there's no wire."""
        d = side_vec(side, meta); n = board.built['wire_net'].get(tuple(a + b for a, b in zip(at, d))) if board.built else None
        return board.sim.read(n)[1] if n is not None and board.sim else 0

    def place_row(player, fam, pos, meta):
        want = wire_width(pos, 'back', meta) if fam == 'splitter' else 0             # a splitter on the end of a wide wire starts at that wire's size
        why = lay_row(pos, fam, meta, min(MAX_BITS, max(2, want))) if want > 2 else 'try 2'
        if why: why = lay_row(pos, fam, meta, 2)
        if why:
            quietly([(pos, None, 0)])
            if player: api.chat(why, to=player); api.net.send('back', {'item': f'circuits:{fam}'}, to=player)
            return
        resize_ask(player, pos)

    def remove_row(pos):
        k = row_at(pos)
        if k is None: return
        fam, meta, n = rows().pop(k); board.dirty = True
        quietly([(s, None, 0) for s in row(unkey(k), meta, n) if s != tuple(pos) and cat.of(board.block(s)[0]) == fam])

    def resize_ask(player, pos):
        k = row_at(pos)
        if k is None or player is None: return True
        fam, meta, n = rows()[k]; split = fam == 'splitter'
        def done(v, b):
            if b != 'Save' or k not in rows(): return
            why = lay_row(unkey(k), fam, meta, num(v.get('n'), 2, MAX_BITS, n))
            if why: tell(player, fam.capitalize(), [why])
        ask(player, {'title': fam.capitalize(), 'text': ('Takes one value apart into its bits: one wide input at the back, and an output for each bit at the front.' if split else
                                                         'Puts single bits together into one value: an input for each bit at the back, and one wide output at the front.')
                     + ' It\'s one block long for each bit, with the highest bit on the left.', 'fields': [{'name': 'n', 'label': f'Bits (2 to {MAX_BITS})', 'value': n, 'type': 'number'}],
                     'buttons': ['Save', 'Cancel']}, done)
        return True

    def chip_len(name):
        rec = library(name)
        if not rec: return 0
        n = rec['netlist']
        return max(len(n['inputs']), len(n['outputs']), 1)

    def place_chip(player, pos, f):
        w = board.world
        name = selected.get(player.name) if player else None
        if not name or not library(name):
            w.set_block(*pos, 0)
            if player: api.chat('Choose a chip to place first: press G.', to=player)
            return
        n = chip_len(name)
        rx, rz = DIRS4[(f + 1) & 3]
        segs = [(pos[0] + rx * i, pos[1], pos[2] + rz * i) for i in range(n)]
        if any(w.get_block(*s) != 0 for s in segs[1:]):
            w.set_block(*pos, 0)
            api.chat(f'Chip "{name}" is {n} blocks long: it needs {n - 1} empty block{"s" if n > 2 else ""} to its right.', to=player)
            return
        for hook in board.chip_placing:
            why = hook(player, name)
            if why:
                w.set_block(*pos, 0); api.chat(why, to=player); return
        api.data.setdefault('chipAt', {})[key(*pos)] = {'name': name, 'f': f, 'n': n}
        cid = w.reg.B['circuits:chip']
        for i, s in enumerate(segs[1:], 1): w.set_block(*s, cid, f | (i << 2))
        board.dirty = True

    def remove_chip(pos, player=None):
        recs = api.data.setdefault('chipAt', {})
        for k, rec in list(recs.items()):
            a = unkey(k); rx, rz = DIRS4[(rec['f'] + 1) & 3]
            segs = [(a[0] + rx * i, a[1], a[2] + rz * i) for i in range(rec['n'])]
            if pos in segs:
                del recs[k]
                if player is not None:
                    for hook in board.chip_removed: hook(player, rec['name'])
                for s in segs:
                    if s != pos and board.world.block_name(*s) == 'circuits:chip': board.world.set_block(*s, 0)
                board.dirty = True
                return

    @api.on('tick')
    def tick(t):
        board.tick()

    # ===================== dialogs =====================
    def ask(player, spec, then):
        if player is None: return
        counter[0] += 1
        forms[(player.id, counter[0])] = then
        api.net.send('ask', {**spec, 'id': counter[0]}, to=player)

    def tell(player, title, lines):
        ask(player, {'title': title, 'lines': lines, 'buttons': ['OK']}, lambda v, b: None)

    @api.net.on('answer')
    def answer(data, player):
        fn = forms.pop((player.id, (data or {}).get('id')), None)
        if fn and data.get('button') is not None: fn(data.get('values') or {}, data.get('button'))

    def num(v, lo, hi, default):
        try: n = int(str(v).strip(), 0)
        except (TypeError, ValueError): return default
        return max(lo, min(hi, n))

    def configure(player, pos):
        name, meta = board.block(pos)
        fam = cat.of(name)
        p = board.params(pos)
        if fam in ROWS: resize_ask(player, pos)
        elif fam == 'pin_in' or fam == 'pin_out':
            fields = [{'name': 'name', 'label': 'Name', 'value': p.get('name', ''), 'placeholder': 'e.g. htlvl'},
                      {'name': 'w', 'label': 'Width (bits)', 'value': p.get('w', 1), 'type': 'number'}]
            if fam == 'pin_in': fields.append({'name': 'v', 'label': 'Value', 'value': str(p.get('v', 0)), 'placeholder': '5, 0b0101 or 0x5'})
            def done(v, b):
                nm = str(v.get('name', '')).strip().lower()
                if nm and not NAME_RE.match(nm):
                    api.chat('Pin names use lowercase letters, digits and _, and start with a letter.', to=player); return
                w = num(v.get('w'), 1, 32, 1)
                upd = {'name': nm, 'w': w}
                if fam == 'pin_in': upd['v'] = num(v.get('v'), 0, (1 << w) - 1, 0)
                board.set_params(pos, **upd)
            ask(player, {'title': 'Input pin' if fam == 'pin_in' else 'Output pin',
                         'text': 'Pins become a chip\'s inputs and outputs when you save the circuit as a chip. Right-click a 1-bit input pin to flip it.',
                         'fields': fields, 'buttons': ['Save', 'Cancel']}, done)
        elif fam == 'const':
            ask(player, {'title': 'Constant', 'fields': [{'name': 'v', 'label': 'Value', 'value': str(p.get('v', 0))},
                                                          {'name': 'w', 'label': 'Width (bits)', 'value': p.get('w', 1), 'type': 'number'}],
                         'buttons': ['Save', 'Cancel']},
                lambda v, b: (lambda w: board.set_params(pos, w=w, v=num(v.get('v'), 0, (1 << w) - 1, 0)))(num(v.get('w'), 1, 32, 1)))
        elif fam == 'tap':
            ask(player, {'title': 'Splitter', 'text': 'Takes bits lo to hi of the value coming in at the back (bit 0 is the lowest).',
                         'fields': [{'name': 'lo', 'label': 'Lowest bit', 'value': p.get('lo', 0), 'type': 'number'},
                                    {'name': 'hi', 'label': 'Highest bit', 'value': p.get('hi', 0), 'type': 'number'}], 'buttons': ['Save', 'Cancel']},
                lambda v, b: board.set_params(pos, lo=num(v.get('lo'), 0, 63, 0), hi=num(v.get('hi'), 0, 63, 0)))
        elif fam == 'clock':
            ask(player, {'title': 'Clock', 'text': 'How many ticks one whole cycle takes (20 ticks = 1 second). It is 1 for the first half of each cycle.',
                         'fields': [{'name': 'period', 'label': 'Period (ticks)', 'value': p.get('period', 20), 'type': 'number'}], 'buttons': ['Save', 'Cancel']},
                lambda v, b: board.set_params(pos, period=num(v.get('period'), 2, 72000, 20)))
        elif fam is not None and cat.specs[fam]['kind'] in ('src', 'sink'):     # a device: what to call it, and any settings of its own
            spec = cat.specs[fam]
            def save(v, b):
                if b != 'Save': return
                nm = str(v.get('name', '')).strip()[:60]; board.set_params(pos, **({'name': nm} if nm or p.get('name') else {}), **(spec['save'](v) if 'save' in spec else {}))
            ask(player, {'title': spec.get('display', fam), 'text': spec.get('about', 'Name it, so that its wire says what it\'s for.'),
                         'fields': [{'name': 'name', 'label': 'Name', 'value': p.get('name', ''), 'placeholder': 'e.g. House tank'}, *(spec['fields'](p) if 'fields' in spec else [])],
                         'buttons': ['Save', 'Cancel']}, save)
        elif fam is not None:
            api.chat(f'{cat.specs[fam].get("display", fam)} has no settings.', to=player)

    @api.net.on('configure')
    def on_configure(data, player):
        try: pos = tuple(int(data[k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError): return
        configure(player, pos)

    @api.net.on('probe')
    def on_probe(data, player):
        try: pos = tuple(int(data[k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError): pos = None
        lines = board.describe(pos) if pos else None
        if board.problems: lines = (lines or []) + ['', 'Problems in this world\'s circuits:'] + board.problems[:4]
        api.net.send('probe', {'lines': lines}, to=player)

    @api.net.on('name')
    def on_name(data, player):         # middle click or N: what this is, and what it says now, in one line
        try: pos = tuple(int(data[k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError): return
        lines = [l for l in board.describe(pos) or [] if not l.startswith(('Inputs,', 'Outputs,'))]
        if lines: api.net.send('name', {'text': ' · '.join(lines[:3])}, to=player)

    # ----- chips -----
    def chip_summary(name):
        rec = library(name); n = rec['netlist']
        ins = ', '.join(f'{p["name"]}' + (f'({p["w"]})' if p['w'] > 1 else '') for p in n['inputs'])
        outs = ', '.join(f'{p["name"]}' + (f'({p["w"]})' if p['w'] > 1 else '') for p in n['outputs'])
        return f'{name}: in {ins or "-"} → out {outs or "-"}'

    @api.net.on('chips')
    def chips_menu(data, player):
        chips = sorted(api.data.setdefault('chips', {}))
        target = None
        try: target = tuple(int(data['target'][k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError): pass
        lines = [chip_summary(c) for c in chips] or ['No chips saved yet.']
        if selected.get(player.name): lines.append(f'Placing: {selected[player.name]}')
        def pick(v, b):
            if b == 'Save a chip': save_dialog(player, target)
            elif b == 'Place a chip': place_dialog(player)
            elif b == 'Delete a chip': delete_dialog(player)
        ask(player, {'title': 'Chips', 'lines': lines, 'buttons': ['Save a chip', 'Place a chip', 'Delete a chip', 'Close']}, pick)

    def save_dialog(player, target):
        if not target or cat.of(board.block(target)[0]) is None:
            tell(player, 'Save a chip', ['Look at any block of the circuit you want to save (a wire, gate or pin), then press G.']); return
        ask(player, {'title': 'Save as a chip', 'text': 'Saves every circuit block joined to the one you are looking at. '
                                                        'Its input pins become the chip\'s inputs and its output pins its outputs, in alphabetical order.',
                     'fields': [{'name': 'name', 'label': 'Chip name', 'placeholder': 'e.g. mux2'}], 'buttons': ['Save', 'Cancel']},
            lambda v, b: save_chip(player, target, str(v.get('name', '')).strip().lower()))

    def save_chip(player, start, name):
        if not NAME_RE.match(name):
            tell(player, 'Save as a chip', ['Chip names use lowercase letters, digits and _, and start with a letter.']); return
        parts = board.parts()
        seen, todo, blocks = {start}, [start], {}
        while todo and len(seen) < 6000:
            p = todo.pop()
            nm, meta = board.block(p)
            fam = cat.of(nm)
            if fam is None or not cat.specs[fam].get('in_chips', True): continue
            blocks[p] = (nm, meta)
            for dx, dy, dz in SIX:
                q = (p[0] + dx, p[1] + dy, p[2] + dz)
                if q not in seen and key(*q) in parts: seen.add(q); todo.append(q)
        built = build(blocks, cat, board.params, library, board.chip_at, mode='chip')
        netlist, problems = to_chip(built, cat, name)
        used = chip_parts_used(netlist, lambda n: (library(n) or {}).get('netlist'))
        if name in used: problems.append(f'"{name}" can\'t contain itself')
        if not problems:
            try: ChipInstance(netlist, lambda n: (library(n) or {}).get('netlist'))
            except ChipError as e: problems.append(str(e))
        if problems:
            tell(player, f'Couldn\'t save "{name}"', problems); return
        old = library(name)
        api.data['chips'][name] = {'netlist': netlist, 'by': player.name if player else '', 'tick': board.world.tick_count,
                                   'parts': count_parts(netlist, lambda n: (library(n) or {}).get('netlist'))}
        board.dirty = True
        lines = [chip_summary(name), f'{len(blocks)} blocks, {api.data["chips"][name]["parts"]} basic parts.']
        if old: lines.append('This replaced the chip saved before under that name; chips already placed use the new version.')
        lines.append('To place it: press G, choose Place a chip, then place a Chip block.')
        tell(player, f'Saved chip "{name}"', lines)

    def place_dialog(player):
        chips = sorted(api.data.setdefault('chips', {}))
        if not chips: tell(player, 'Place a chip', ['No chips saved yet.']); return
        def done(v, b):
            selected[player.name] = v.get('chip')
            n = chip_len(v.get('chip'))
            api.chat(f'Now place a Chip block to make a "{v.get("chip")}". It is {n} block{"s" if n > 1 else ""} long, going to the right; '
                     'inputs go into its back, outputs come out of its front.', to=player)
        ask(player, {'title': 'Place a chip', 'fields': [{'name': 'chip', 'label': 'Chip', 'type': 'select', 'options': chips,
                                                           'value': selected.get(player.name) or chips[0]}], 'buttons': ['Choose', 'Cancel']}, done)

    def delete_dialog(player):
        chips = sorted(api.data.setdefault('chips', {}))
        if not chips: tell(player, 'Delete a chip', ['No chips saved yet.']); return
        def done(v, b):
            name = v.get('chip')
            placed = [k for k, r in api.data.get('chipAt', {}).items() if r['name'] == name]
            inside = [c for c in chips if c != name and name in chip_parts_used(library(c)['netlist'], lambda n: (library(n) or {}).get('netlist'))]
            if placed or inside:
                tell(player, f'Can\'t delete "{name}"', ([f'It is placed in the world {len(placed)} time{"s" if len(placed) > 1 else ""}.'] if placed else [])
                     + ([f'These chips use it: {", ".join(inside)}'] if inside else [])); return
            del api.data['chips'][name]
            tell(player, 'Deleted', [f'Chip "{name}" is gone.'])
        ask(player, {'title': 'Delete a chip', 'fields': [{'name': 'chip', 'label': 'Chip', 'type': 'select', 'options': chips}],
                     'buttons': ['Delete', 'Cancel']}, done)

    # ----- the chip tester -----
    def set_tester(pos, state):
        n = {'idle': 'tester', 'pass': 'tester_pass', 'fail': 'tester_fail'}[state]
        board.world.set_block(*pos, board.world.reg.B[f'circuits:{n}'])

    def tester_menu(player, pos):
        above = (pos[0], pos[1] + 1, pos[2])
        got = board.chip_at(above)
        if not got:
            tell(player, 'Chip tester', ['Put a chip on top of the tester, then right-click the tester.']); return
        name = got[1]['name']
        benches = sorted(testbenches.BENCHES)
        guess = next((b for b in benches if b.endswith('_' + name) or b.split('_', 1)[-1] == name), benches[0])
        ask(player, {'title': f'Test "{name}"', 'fields': [{'name': 'bench', 'label': 'Test bench', 'type': 'select', 'options': benches, 'value': guess}],
                     'buttons': ['Run', 'Cancel']}, lambda v, b: run_bench(player, pos, name, v.get('bench')))

    def run_bench(player, pos, chip, bname):
        b = testbenches.BENCHES.get(bname)
        rec = library(chip)
        if not b or not rec: return
        lib = lambda n: (library(n) or {}).get('netlist')
        try: ok, lines = testbenches.run(b, lambda: ChipInstance(rec['netlist'], lib))
        except ChipError as e: ok, lines = False, [str(e)]
        set_tester(pos, 'pass' if ok else 'fail')
        results = api.data.setdefault('benchResults', {})
        results[f'{chip}:{bname}'] = {'ok': ok, 'tick': board.world.tick_count, 'by': player.name if player else ''}
        tell(player, f'{bname} on "{chip}": {"PASS" if ok else "FAIL"}', [b['about']] + lines if b.get('about') else lines)

    # ===================== commands =====================
    @api.command('chips', 'List the chips saved in this world')
    def list_chips(args, ctx):
        chips = sorted(api.data.get('chips', {}))
        return '\n'.join(chip_summary(c) for c in chips) if chips else 'No chips saved yet. Build a circuit with pins, look at it and press G.'

    @api.command('benches', 'List the chip tester\'s test benches')
    def list_benches(args, ctx):
        return '\n'.join(f'{n}: {b["about"]}' for n, b in sorted(testbenches.BENCHES.items()))
