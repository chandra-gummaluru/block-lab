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
# parts that are a row of blocks, one for each bit, and what the simulator calls them
ROWS = {'splitter': 'split', 'combiner': 'merge'}
MAX_BITS = 16
CONFIGURABLE = ('pin_in', 'pin_out', 'const', 'tap', 'clock', 'transmitter', 'receiver')


def setup(api):
    cat = Catalog()
    room = api._host.room
    forms = {}  # (player id, form id) -> callback(values, button)
    counter = [0]

    def library(name):
        return api.data.setdefault('chips', {}).get(name)

    board = Board(api, cat, library)
    api.circuits = board  # so other mods (the story's devices) can reach the board
    board.textures = tx

    # ===== blocks =====
    # Parts look like the real ones, on a square of circuit board, with terminals where wires join (output to the
    # front, copper; inputs silver): see blocklab/kit.py. Wires lie flat on the ground, reaching toward wires with the
    # same band and parts with a contact on that side.
    def plate(name, display, symbol, ports, **kw):
        """ports: {side: 'in'|'out'} for a facing part. The wire-joining sides come from it."""
        api.blocks.define(
            name,
            display=display,
            facing=True,
            shape='model',
            hardness=0.3,
            mount=True,
            connects=[s for s in ports],
            **kit.part(symbol, ports),
            **kw,
        )

    # Plain copper wire is the one everybody uses. The banded ones are only here for circuits built before the
    # crossover: they aren't on any list.
    for colour in WIRES:
        n = 'wire' if colour == 'copper' else f'wire_{colour}'
        disp = 'Copper wire' if colour == 'copper' else f'Copper wire ({colour} band)'
        api.blocks.define(
            n,
            display=disp,
            texture={
                'top': tx.cable(colour, False),
                'side': tx.cable(colour, False),
                'bottom': tx.cable(colour, False, True),
            },
            hardness=0.1,
            mount=True,
            shape='wire',
            group=colour,
            listed=None if colour == 'copper' else False,
        )
        api.blocks.define(
            f'{n}_on',
            display=f'{disp}, carrying a 1',
            texture={
                'top': tx.cable(colour, True),
                'side': tx.cable(colour, True),
                'bottom': tx.cable(colour, True, True),
            },
            hardness=0.1,
            mount=True,
            drops=n,
            shape='wire',
            group=colour,
        )
        cat.add(f'wire:{colour}', {'kind': 'wire', 'display': disp, 'ports': []}, [f'circuits:{n}', f'circuits:{n}_on'])

    # The crossover: one wire lies flat, the other hops over it
    looks = {}
    for ns in (False, True):
        for ew in (False, True):
            n = {
                (False, False): 'cross',
                (True, False): 'cross_ns',
                (False, True): 'cross_ew',
                (True, True): 'cross_on',
            }[ns, ew]
            looks[ns, ew] = f'circuits:{n}'
            api.blocks.define(
                n,
                display='Crossover (two wires that don\'t touch)',
                hardness=0.1,
                mount=True,
                drops='cross',
                shape='model',
                connects=['front', 'back', 'left', 'right'],
                over=True,
                feeds=['front', 'back', 'left', 'right'],
                texture=tx.crossing(ns, ew),
                parts=[
                    {'box': [0, 0, 6, 16, 1, 10], 'tex': 'ew'},
                    {'box': [6, 0, 0, 10, 1, 3], 'tex': 'ns'},
                    {'box': [6, 0, 13, 10, 1, 16], 'tex': 'ns'},
                    {'box': [6, 0, 3, 10, 5, 4], 'tex': 'ns'},
                    {'box': [6, 0, 12, 10, 5, 13], 'tex': 'ns'},
                    {'box': [6, 4, 4, 10, 5, 12], 'tex': 'ns'},
                ],
            )
    cat.add('cross', {'kind': 'cross', 'display': 'Crossover', 'ports': [], 'looks': looks}, list(looks.values()))

    # A conduit carries a wire through a block, and a cover plate makes a plug point of a side of one, with a name
    # (see World.fit). They're items, not blocks of their own; this one is only here for its pictures: the plate with
    # its contact, off and on, a blank one, its edge, and a bare hole
    api.blocks.define('fittings', facing=True, listed=False, texture=tx.fittings())
    api.items.define('conduit', display='Conduit (a wire through a block)', fitting='conduit', icon=tx.CONDUIT_ICON)
    api.items.define('cover_plate', display='Cover plate', fitting='plate', icon=tx.PLATE_ICON)

    # A terminal: what cables came out of a wall through before that. Only here for worlds that have them
    api.blocks.define(
        'terminal',
        display='Terminal (a cable comes out here)',
        listed=False,
        hardness=0.5,
        facing=True,
        label=True,
        connects=['front', 'back', 'down'],
        texture=tx.terminal(),
    )
    cat.add('terminal', {'kind': 'through', 'display': 'Terminal', 'ports': []}, ['circuits:terminal'])

    for g, label in GATES.items():
        plate(g, f'{label} gate', g, {'left': 'in', 'right': 'in', 'front': 'out'})
        cat.add(
            g,
            {
                'kind': g,
                'display': f'{label} gate',
                'ports': [('left', 'in', 'a'), ('right', 'in', 'b'), ('front', 'out', 'y')],
            },
            [f'circuits:{g}'],
        )
    plate('not', 'NOT gate', 'not', {'back': 'in', 'front': 'out'})
    cat.add(
        'not',
        {'kind': 'not', 'display': 'NOT gate', 'ports': [('back', 'in', 'a'), ('front', 'out', 'y')]},
        ['circuits:not'],
    )

    def flip_switch(x, y, z, w):
        name = w.get_block(x, y, z)
        w.set_block(x, y, z, 'switch' if name == 'circuits:switch_on' else 'switch_on', w.get_meta(x, y, z))
        return True

    for n, on in (('switch', False), ('switch_on', True)):
        api.blocks.define(
            n,
            display='Switch (on)' if on else 'Switch',
            hardness=0.3,
            mount=True,
            on_use=flip_switch,
            shape='model',
            facing=True,
            connects=kit.JOINS['out'],
            drops='switch',
            **kit.switch(on),
        )
    cat.add(
        'switch',
        {'kind': 'src', 'display': 'Switch', 'ports': kit.PORT['out'], 'in_chips': False},
        ['circuits:switch', 'circuits:switch_on'],
    )

    # The lamp comes in four colours: right-click it for the next. Each is a pair of blocks, but only the first is on
    # any list.
    COLOURS = ('', '_red', '_green', '_blue')

    def next_colour(x, y, z, w):
        n = w.get_block(x, y, z)[len('circuits:lamp') :]
        on = n.endswith('_on')
        c = n[:-3] if on else n
        w.set_block(x, y, z, f"lamp{COLOURS[(COLOURS.index(c) + 1) % 4]}{'_on' if on else ''}", w.get_meta(x, y, z))
        return True

    for c, colour in zip(COLOURS, (kit.AMBER, kit.RED, kit.GREEN, kit.ICE)):
        for on in (False, True):
            api.blocks.define(
                f"lamp{c}{'_on' if on else ''}",
                display=f"Lamp ({c[1:]})"
                if c
                else 'Lamp (LED, lit)'
                if on
                else 'Lamp (LED; right-click for its colour)',
                hardness=0.3,
                mount=True,
                on_use=next_colour,
                drops='lamp' if on or c else None,
                light=12 if on else 0,
                shape='model',
                facing=True,
                connects=kit.JOINS['in'],
                **kit.light(colour, on),
            )
        cat.add(
            f'lamp{c}',
            {'kind': 'sink', 'display': 'Lamp', 'ports': kit.PORT['in'], 'in_chips': False},
            [f'circuits:lamp{c}', f'circuits:lamp{c}_on'],
        )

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
    # A splitter takes one n-bit value apart into n single bits, and a combiner puts n single bits together into one
    # n-bit value. Each is a row of n blocks, going to the right from the one you place, the highest bit first. Every
    # block has a name of its own for each size and bit (they look different); the item is the first of a 2-bit one.
    for fam, kind in ROWS.items():
        name = lambda n: fam if n == 2 else f'{fam}_{n}'
        shown = (
            'Splitter (one n-bit input to n single bits)'
            if kind == 'split'
            else 'Combiner (n single bits to one n-bit output)'
        )
        one = 'front' if kind == 'split' else 'back'
        for n in range(2, MAX_BITS + 1):
            api.blocks.define(
                name(n),
                display=shown if n == 2 else fam.capitalize(),
                hardness=0.3,
                facing=True,
                mount=True,
                shape='model',
                drops=None if n == 2 else fam,
                on_use=lambda x, y, z, w: resize_ask(api.actor(), (x, y, z)),
                connects=['front', 'back'],
                **kit.bits(kind, n - 1, n),
            )
        # the rest of the row: how it looks depends on the size too. The ones named bit are from before it did.
        for i, n, b in [(i, n, f'{fam}_{n}_{i}') for n in range(2, MAX_BITS + 1) for i in range(n - 1)] + [
            (i, MAX_BITS, f'{fam}_bit{i}') for i in range(MAX_BITS - 1)
        ]:
            api.blocks.define(
                b,
                display=fam.capitalize(),
                hardness=0.3,
                facing=True,
                mount=True,
                shape='model',
                drops=fam,
                on_use=lambda x, y, z, w: resize_ask(api.actor(), (x, y, z)),
                connects=[one],
                **kit.bits(kind, i, n),
            )
        size = {f'circuits:{name(n)}': n for n in range(2, MAX_BITS + 1)}
        bit = {(n, i): f'circuits:{fam}_{n}_{i}' for n in range(2, MAX_BITS + 1) for i in range(n - 1)}
        old = [f'circuits:{fam}_bit{i}' for i in range(MAX_BITS - 1)]
        cat.add(
            fam,
            {'kind': kind, 'display': fam.capitalize(), 'ports': [], 'size': size, 'bits': bit, 'old': old},
            [*size, *bit.values(), *old],
        )
    # the ones from before: any range of bits, and two values of any width. Only here for circuits built with them.
    plate('tap', 'Splitter (takes some bits)', 'tap', {'back': 'in', 'front': 'out'}, listed=False)
    cat.add(
        'tap',
        {'kind': 'tap', 'display': 'Splitter', 'ports': [('back', 'in', 'a'), ('front', 'out', 'y')]},
        ['circuits:tap'],
    )
    plate(
        'join',
        'Combiner (puts two values together)',
        'join',
        {'left': 'in', 'right': 'in', 'front': 'out'},
        listed=False,
    )
    cat.add(
        'join',
        {
            'kind': 'join',
            'display': 'Combiner',
            'ports': [('left', 'in', 'hi'), ('right', 'in', 'lo'), ('front', 'out', 'y')],
        },
        ['circuits:join'],
    )
    api.blocks.define(
        'clock',
        display='Clock',
        hardness=0.3,
        mount=True,
        shape='model',
        facing=True,
        connects=kit.JOINS['out'],
        **kit.part('clock', {'front': 'out'}),
    )
    cat.add(
        'clock', {'kind': 'src', 'display': 'Clock', 'ports': [(('front', 'down'), 'out', 'clk')]}, ['circuits:clock']
    )
    plate('dff', 'D flip-flop', 'dff', {'back': 'in', 'left': 'in', 'front': 'out'})
    cat.add(
        'dff',
        {
            'kind': 'dff',
            'display': 'D flip-flop',
            'ports': [('back', 'in', 'd'), ('left', 'in', 'clk'), ('front', 'out', 'q')],
        },
        ['circuits:dff'],
    )

    # Wireless: what's on a transmitter's wire comes out of every receiver set to the same channel, a tick later. A
    # channel has one transmitter.
    air = {}  # channel -> (value, bits), as sent this tick

    def tune(x, y, z, w):
        configure(api.actor(), (x, y, z))
        return True

    for n, d, k, kind in (('transmitter', 'Transmitter', 'out', 'sink'), ('receiver', 'Receiver', 'in', 'src')):
        way = 'in' if kind == 'sink' else 'out'
        api.blocks.define(
            n,
            display=d,
            hardness=0.3,
            mount=True,
            shape='model',
            facing=True,
            connects=kit.JOINS[way],
            on_use=tune,
            **kit.aerial(k),
        )
        cat.add(
            n,
            {
                'kind': kind,
                'display': d,
                'ports': kit.PORT[way],
                'in_chips': False,
                'says': lambda c: f'Channel {c["p"].get("ch", 1)}',
                **({'read': lambda b, c: air.get(c['p'].get('ch', 1), (0, 1))} if kind == 'src' else {}),
            },
            [f'circuits:{n}'],
        )

    def send_all(b):
        air.clear()
        if not b.sim or not b.built or b.sim.off:
            return
        for c in b.built['comps']:
            if c['family'] == 'transmitter':
                air[c['p'].get('ch', 1)] = max((b.sim.read(n) for n in b.sim.ins[c['part']]), default=(0, 1))

    board.devices.append(send_all)

    def channels(fam):
        """The channels in use by every transmitter (or receiver): where it is -> its channel."""
        return {
            k: board.params(unkey(k)).get('ch')
            for k in board.parts()
            if cat.of(board.block(unkey(k))[0]) == fam and board.params(unkey(k)).get('ch')
        }

    api.blocks.define(
        'chip',
        display='Chip',
        facing=True,
        hardness=0.5,
        drops=[],
        shape='model',
        connects=['front', 'back'],
        feeds=['left', 'right'],
        **kit.chip(),
    )
    cat.add('chip', {'kind': 'chipbody', 'display': 'Chip', 'ports': []}, ['circuits:chip'])

    for state in ('idle', 'pass', 'fail'):
        n = 'tester' if state == 'idle' else f'tester_{state}'
        api.blocks.define(
            n,
            display='Chip tester',
            hardness=0.5,
            pliers=True,
            drops='tester',
            on_use=lambda x, y, z, w: tester_menu(api.actor(), (x, y, z)) or True,
            container=1,
            layout=[{'slots': 1, 'only': r'^circuits:chip\.', 'big': True, 'ghost': 'circuits:chip'}],
            light=6 if state != 'idle' else 0,
            shape='model',
            solid=True,
            **kit.tester(state),
        )

    # =====
    # the Circuit Chipper: turns a circuit that touches it into a chip, or a schematic to print one from
    def use_chipper(x, y, z, w):
        chipper_menu(api.actor(), (x, y, z))
        return True

    api.blocks.define(
        'chipper',
        display='Circuit Chipper',
        hardness=0.5,
        pliers=True,
        on_use=use_chipper,
        shape='model',
        solid=True,
        **kit.cabinet(
            [
                '.a.a..a.a.',
                '.a.a..a.a.',
                'aaaaaaaaaa',
                'a........a',
                'a..bbbb..a',
                'a..bbbb..a',
                'a........a',
                'aaaaaaaaaa',
                '.a.a..a.a.',
                '.a.a..a.a.',
            ],
            '#e8b84a',
        ),
    )

    # Every design is an item of its own, so chips stack, go in chests and get handed round like anything else
    chip_item = lambda n: f'circuits:chip.{n}'
    plan_item = lambda n: f'circuits:schematic.{n}'

    def add_design(name):
        room.new_item(
            chip_item(name),
            display=f'{name} chip',
            stack=16,
            block=room.registry.B['circuits:chip'],
            mod='circuits',
            label=name,
        )
        room.new_item(
            plan_item(name), display=f'{name} schematic', stack=16, plan='circuits:chip', mod='circuits', label=name
        )

    @api.on('world_start')
    def saved_designs():
        for n in sorted(api.data.setdefault('chips', {})):
            add_design(n)

    # ===================== recipes (survival) =====================
    # There's one copper wire: what the anvil draws from a rod is this one
    reg = api._host.room.registry
    if 'copper_wire' in reg.items:
        reg.items['copper_wire']['state'] = 'circuits:wire'
        for rec in reg.recipes:
            if rec.get('out', [None])[0] == 'copper_wire':
                rec['out'][0] = 'circuits:wire'
    api.recipes.add(('wire', 8), shapeless=['iron_ingot', 'stick'])
    api.recipes.add(('cross', 1), shapeless=['wire', 'wire'])
    api.recipes.add(('conduit', 2), shapeless=['wire', 'iron_ingot'])
    api.recipes.add(('cover_plate', 2), shapeless=['iron_ingot', 'stick'])
    api.recipes.add(('switch', 1), shape=['s', 'c'], key={'s': 'stick', 'c': 'cobblestone'})
    api.recipes.add(('lamp', 2), shape=['g', 'c', 'g'], key={'g': 'glass', 'c': 'coal'})

    # ===================== keeping track of circuit blocks =====================
    @api.on('block_change')
    def changed(e):
        fa, fb = cat.of(e['from']), cat.of(e['to'])
        if fa is None and fb is None:
            return
        pos = (e['x'], e['y'], e['z'])
        parts = board.parts()
        if fb:
            parts[key(*pos)] = 1
        elif key(*pos) in parts:
            del parts[key(*pos)]
            api.data.get('params', {}).pop(key(*pos), None)  # its name and settings go with it
        if fa != fb:
            board.dirty = True
        if fb == 'chip' and fa != 'chip' and e['cause'] == 'player' and (e['meta'] >> 2) == 0:
            place_chip(e.get('player'), pos, e['meta'] & 3)
        elif fa == 'chip' and fb != 'chip':
            remove_chip(pos, e.get('player') if e['cause'] == 'player' else None)
        if fb in ROWS and fa != fb and e['cause'] == 'player' and e['to'] == f'circuits:{fb}':
            place_row(e.get('player'), fb, pos, e['meta'])
        elif fa in ROWS and fa != fb and not busy:
            remove_row(pos)
        if fb in CONFIGURABLE and fa != fb and e.get('player') is not None:
            configure(e['player'], pos)

    @api.on('conduit_change')
    def fitted(e):
        board.dirty = True

    # ----- splitters and combiners: a row of blocks. Where each one is: data['rows'], first block -> [family, meta,
    # how many bits] -----
    busy = []

    def rows():
        return api.data.setdefault('rows', {})

    def quietly(blocks):
        """Set blocks as the row's own doing: not the player's, and without the row looking at itself."""
        w = board.world
        was = w.cause
        w.cause = 'script'
        busy.append(1)
        try:
            for p, b, m in blocks:
                w.set_block(*p, w.reg.B[b] if b else 0, m)
        finally:
            w.cause = was
            busy.pop()

    def row_at(pos):
        return next((k for k, (fam, meta, n) in rows().items() if tuple(pos) in row(unkey(k), meta, n)), None)

    def lay_row(at, fam, meta, n):
        """Make the row at this first block n long. Returns a reason if there's no room for it."""
        w = board.world
        had = rows().get(key(*at))
        old = set(row(at, meta, had[2])) if had else {at}
        new = row(at, meta, n)
        if any(w.get_block(*s) != 0 for s in new if s not in old):
            return (
                f'A {n}-bit {fam} is {n} blocks long: it needs {n - 1} empty block{"s" if n > 2 else ""} to its right.'
            )
        spec = cat.specs[fam]
        first = next(b for b, k in spec['size'].items() if k == n)
        quietly(
            [(s, None, 0) for s in old - set(new)]
            + [(s, spec['bits'][n, n - 1 - i] if i else first, meta) for i, s in enumerate(new)]
        )
        rows()[key(*at)] = [fam, meta, n]
        board.dirty = True

    def wire_width(at, side, meta):
        """How many bits the wire on one side of a block has now, or 0 if there's no wire."""
        d = side_vec(side, meta)
        n = board.built['wire_net'].get(tuple(a + b for a, b in zip(at, d))) if board.built else None
        return board.sim.read(n)[1] if n is not None and board.sim else 0

    def place_row(player, fam, pos, meta):
        # a splitter on the end of a wide wire starts at that wire's size
        want = wire_width(pos, 'back', meta) if fam == 'splitter' else 0
        why = lay_row(pos, fam, meta, min(MAX_BITS, max(2, want))) if want > 2 else 'try 2'
        if why:
            why = lay_row(pos, fam, meta, 2)
        if why:
            quietly([(pos, None, 0)])
            if player:
                api.chat(why, to=player)
                api.net.send('back', {'item': f'circuits:{fam}'}, to=player)
            return
        resize_ask(player, pos)

    def remove_row(pos):
        k = row_at(pos)
        if k is None:
            return
        fam, meta, n = rows().pop(k)
        board.dirty = True
        quietly([(s, None, 0) for s in row(unkey(k), meta, n) if s != tuple(pos) and cat.of(board.block(s)[0]) == fam])

    def resize_ask(player, pos):
        k = row_at(pos)
        if k is None or player is None:
            return True
        fam, meta, n = rows()[k]
        split = fam == 'splitter'

        def done(v, b):
            if b != 'Save' or k not in rows():
                return
            why = lay_row(unkey(k), fam, meta, num(v.get('n'), 2, MAX_BITS, n))
            if why:
                tell(player, fam.capitalize(), [why])

        ask(
            player,
            {
                'title': fam.capitalize(),
                'text': (
                    'Takes one value apart into its bits: one wide input at the back, and an output for each bit at the front.'
                    if split
                    else 'Puts single bits together into one value: an input for each bit at the back, and one wide output at the front.'
                )
                + ' It\'s one block long for each bit, with the highest bit on the left.',
                'fields': [
                    {
                        'name': 'n',
                        'label': f'Bits (2 to {MAX_BITS})',
                        'value': n,
                        'type': 'number',
                        'min': 2,
                        'max': MAX_BITS,
                    }
                ],
                'buttons': ['Save', 'Cancel'],
            },
            done,
        )
        return True

    def chip_len(name):
        rec = library(name)
        if not rec:
            return 0
        n = rec['netlist']
        return max(len(n['inputs']), len(n['outputs']), 1)

    def place_chip(player, pos, f):
        w = board.world
        item = room.placing or ''
        name = item.split('.', 1)[1] if item.startswith('circuits:chip.') else None
        if not name or not library(name):
            w.set_block(*pos, 0)
            if player:
                api.chat('This chip is blank. A Circuit Chipper makes one from a circuit.', to=player)
            return
        n = chip_len(name)
        rx, rz = DIRS4[(f + 1) & 3]
        segs = [(pos[0] + rx * i, pos[1], pos[2] + rz * i) for i in range(n)]
        if any(w.get_block(*s) != 0 for s in segs[1:]):
            w.set_block(*pos, 0)
            api.chat(
                f'Chip "{name}" is {n} blocks long: it needs {n - 1} empty block{"s" if n > 2 else ""} to its right.',
                to=player,
            )
            if player:
                api.net.send('back', {'item': item}, to=player)
            return
        api.data.setdefault('chipAt', {})[key(*pos)] = {'name': name, 'f': f, 'n': n}
        cid = w.reg.B['circuits:chip']
        for i, s in enumerate(segs[1:], 1):
            w.set_block(*s, cid, f | (i << 2))
        board.dirty = True

    def remove_chip(pos, player=None):
        recs = api.data.setdefault('chipAt', {})
        for k, rec in list(recs.items()):
            a = unkey(k)
            rx, rz = DIRS4[(rec['f'] + 1) & 3]
            segs = [(a[0] + rx * i, a[1], a[2] + rz * i) for i in range(rec['n'])]
            if pos in segs:
                del recs[k]
                # it comes out whole
                if player is not None:
                    api.net.send('back', {'item': chip_item(rec['name'])}, to=player)
                for s in segs:
                    if s != pos and board.world.block_name(*s) == 'circuits:chip':
                        board.world.set_block(*s, 0)
                board.dirty = True
                return

    @api.on('tick')
    def tick(t):
        board.tick()

    # ===================== dialogs =====================
    def ask(player, spec, then):
        if player is None:
            return
        counter[0] += 1
        forms[(player.id, counter[0])] = then
        api.net.send('ask', {**spec, 'id': counter[0]}, to=player)

    def tell(player, title, lines):
        ask(player, {'title': title, 'lines': lines, 'buttons': ['OK']}, lambda v, b: None)

    # for other mods' parts
    board.tell, board.give_back = tell, lambda player, item: api.net.send('back', {'item': item}, to=player)

    @api.net.on('answer')
    def answer(data, player):
        fn = forms.pop((player.id, (data or {}).get('id')), None)
        if fn and data.get('button') is not None:
            fn(data.get('values') or {}, data.get('button'))

    def num(v, lo, hi, default):
        try:
            n = int(str(v).strip(), 0)
        except (TypeError, ValueError):
            return default
        return max(lo, min(hi, n))

    def configure(player, pos):
        name, meta = board.block(pos)
        fam = cat.of(name)
        p = board.params(pos)
        if fam in ROWS:
            resize_ask(player, pos)
        elif fam == 'pin_in' or fam == 'pin_out':
            fields = [
                {'name': 'name', 'label': 'Name', 'value': p.get('name', ''), 'placeholder': 'e.g. lvl1'},
                {'name': 'w', 'label': 'Width (bits)', 'value': p.get('w', 1), 'type': 'number', 'min': 1, 'max': 32},
            ]
            if fam == 'pin_in':
                fields.append(
                    {'name': 'v', 'label': 'Value', 'value': str(p.get('v', 0)), 'placeholder': '5, 0b0101 or 0x5'}
                )

            def done(v, b):
                nm = str(v.get('name', '')).strip().lower()
                if nm and not NAME_RE.match(nm):
                    api.chat('Pin names use lowercase letters, digits and _, and start with a letter.', to=player)
                    return
                w = num(v.get('w'), 1, 32, 1)
                upd = {'name': nm, 'w': w}
                if fam == 'pin_in':
                    upd['v'] = num(v.get('v'), 0, (1 << w) - 1, 0)
                board.set_params(pos, **upd)

            ask(
                player,
                {
                    'title': 'Input pin' if fam == 'pin_in' else 'Output pin',
                    'text': 'Pins become a chip\'s inputs and outputs when you save the circuit as a chip. Right-click a 1-bit input pin to flip it.',
                    'fields': fields,
                    'buttons': ['Save', 'Cancel'],
                },
                done,
            )
        elif fam == 'const':
            ask(
                player,
                {
                    'title': 'Constant',
                    'fields': [
                        {'name': 'v', 'label': 'Value', 'value': str(p.get('v', 0))},
                        {
                            'name': 'w',
                            'label': 'Width (bits)',
                            'value': p.get('w', 1),
                            'type': 'number',
                            'min': 1,
                            'max': 32,
                        },
                    ],
                    'buttons': ['Save', 'Cancel'],
                },
                lambda v, b: (lambda w: board.set_params(pos, w=w, v=num(v.get('v'), 0, (1 << w) - 1, 0)))(
                    num(v.get('w'), 1, 32, 1)
                ),
            )
        elif fam == 'tap':
            ask(
                player,
                {
                    'title': 'Splitter',
                    'text': 'Takes bits lo to hi of the value coming in at the back (bit 0 is the lowest).',
                    'fields': [
                        {
                            'name': 'lo',
                            'label': 'Lowest bit',
                            'value': p.get('lo', 0),
                            'type': 'number',
                            'min': 0,
                            'max': 63,
                        },
                        {
                            'name': 'hi',
                            'label': 'Highest bit',
                            'value': p.get('hi', 0),
                            'type': 'number',
                            'min': 0,
                            'max': 63,
                        },
                    ],
                    'buttons': ['Save', 'Cancel'],
                },
                lambda v, b: board.set_params(pos, lo=num(v.get('lo'), 0, 63, 0), hi=num(v.get('hi'), 0, 63, 0)),
            )
        elif fam in ('transmitter', 'receiver'):
            sends = fam == 'transmitter'
            used = {c: k for k, c in channels('transmitter').items() if k != key(*pos)}
            free = next(c for c in range(1, 1000) if c not in used)
            now = p.get('ch') or (free if sends else max(used, default=1))
            if p.get('ch') is None:
                board.set_params(pos, ch=now)

            def done(v, b):
                c = num(v.get('ch'), 1, 999, now)
                if sends and c in {c for k, c in channels('transmitter').items() if k != key(*pos)}:
                    tell(player, 'Transmitter', [f'Channel {c} already has a transmitter.'])
                    return
                board.set_params(pos, ch=c)

            ask(
                player,
                {
                    'title': fam.capitalize(),
                    'text': 'Sends what\'s on its wire to every receiver on the same channel.'
                    if sends
                    else 'Puts out what the transmitter on the same channel sends.',
                    'fields': [
                        {
                            'name': 'ch',
                            'label': 'Channel (1 to 999)',
                            'value': now,
                            'type': 'number',
                            'min': 1,
                            'max': 999,
                        }
                    ],
                    'buttons': ['Save', 'Cancel'],
                },
                done,
            )
        elif fam == 'clock':
            ask(
                player,
                {
                    'title': 'Clock',
                    'text': 'How many ticks one whole cycle takes (20 ticks = 1 second). It is 1 for the first half of each cycle.',
                    'fields': [
                        {
                            'name': 'period',
                            'label': 'Period (ticks)',
                            'value': p.get('period', 20),
                            'type': 'number',
                            'min': 2,
                            'max': 72000,
                        }
                    ],
                    'buttons': ['Save', 'Cancel'],
                },
                lambda v, b: board.set_params(pos, period=num(v.get('period'), 2, 72000, 20)),
            )
        elif fam is not None and cat.specs[fam]['kind'] in (
            'src',
            'sink',
        ):  # a device: what to call it, and any settings of its own
            spec = cat.specs[fam]

            def save(v, b):
                if b != 'Save':
                    return
                nm = str(v.get('name', '')).strip()[:60]
                board.set_params(
                    pos, **({'name': nm} if nm or p.get('name') else {}), **(spec['save'](v) if 'save' in spec else {})
                )

            ask(
                player,
                {
                    'title': spec.get('display', fam),
                    'text': spec.get('about', 'Name it, so that its wire says what it\'s for.'),
                    'fields': [
                        {'name': 'name', 'label': 'Name', 'value': p.get('name', ''), 'placeholder': 'e.g. House tank'},
                        *(spec['fields'](p) if 'fields' in spec else []),
                    ],
                    'buttons': ['Save', 'Cancel'],
                },
                save,
            )
        elif fam is not None:
            api.chat(f'{cat.specs[fam].get("display", fam)} has no settings.', to=player)

    @api.net.on('configure')
    def on_configure(data, player):
        try:
            pos = tuple(int(data[k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError):
            return
        configure(player, pos)

    @api.net.on('probe')
    def on_probe(data, player):
        try:
            pos = tuple(int(data[k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError):
            pos = None
        lines = board.describe(pos) if pos else None
        if board.problems:
            lines = (lines or []) + ['', 'Problems in this world\'s circuits:'] + board.problems[:4]
        api.net.send('probe', {'lines': lines}, to=player)

    @api.net.on('name')
    def on_name(data, player):  # middle click or N: what this is, and what it says now, in one line
        try:
            pos = tuple(int(data[k]) for k in 'xyz')
        except (TypeError, KeyError, ValueError):
            return
        lines = [l for l in board.describe(pos) or [] if not l.startswith(('Inputs,', 'Outputs,'))]
        if lines:
            api.net.send('name', {'text': ' · '.join(lines[:3])}, to=player)

    # ----- chips -----
    def chip_summary(name):
        rec = library(name)
        n = rec['netlist']
        ins = ', '.join(f'{p["name"]}' + (f'({p["w"]})' if p['w'] > 1 else '') for p in n['inputs'])
        outs = ', '.join(f'{p["name"]}' + (f'({p["w"]})' if p['w'] > 1 else '') for p in n['outputs'])
        return f'{name}: in {ins or "-"} → out {outs or "-"}'

    def circuit_at(pos):
        """Every circuit block joined to the ones that touch this place: {pos: (block, meta)}."""
        parts, blocks, through = board.parts(), {}, board.world.conduits
        beside = lambda p: [(tuple(a + b for a, b in zip(p, d)), i) for i, d in enumerate(SIX)]
        # what there is of a circuit on that side
        here = lambda q, i: key(*q) in parts or q in through and through[q]['o'] >> (i ^ 1) & 1
        todo = [q for q, i in beside(pos) if key(*q) in parts]
        seen = set(todo)
        held = {}
        while todo and len(seen) < 6000:
            p = todo.pop()
            if p in through and key(*p) not in parts:
                held[p] = through[p]['o']
                new = [q for q, i in beside(p) if held[p] >> i & 1 and q not in seen and here(q, i)]
                seen.update(new)
                todo += new
                continue
            nm, meta = board.block(p)
            fam = cat.of(nm)
            if fam is None or not cat.specs[fam].get('in_chips', True):
                continue
            blocks[p] = (nm, meta)
            for q, i in beside(p):
                if q not in seen and here(q, i):
                    seen.add(q)
                    todo.append(q)
        return blocks, held

    def pins(ps):
        return ', '.join(p['name'] + (f' ({p["w"]} bits)' if p['w'] > 1 else '') for p in ps) or 'none'

    def chipper_menu(player, pos):
        blocks, held = circuit_at(pos)
        saved = sorted(api.data.setdefault('chips', {}))

        def old_design(v, b):
            if v.get('chip') in api.data['chips']:
                hand_over(player, plan_item(v['chip']))

        if not blocks:
            ask(
                player,
                {
                    'title': 'Circuit Chipper',
                    'lines': ['No circuit is touching it.'],
                    **(
                        {
                            'fields': [{'name': 'chip', 'label': 'Saved designs', 'type': 'select', 'options': saved}],
                            'buttons': ['Make a schematic', 'Cancel'],
                        }
                        if saved
                        else {'buttons': ['OK']}
                    ),
                },
                old_design,
            )
            return
        netlist, problems = to_chip(
            build(blocks, cat, board.params, library, board.chip_at, mode='chip', conduits=held), cat, ''
        )
        if problems:
            tell(player, 'Circuit Chipper', problems)
            return
        cost = next((f(netlist) for f in board.chip_price), '')

        def go(v, b):
            name = str(v.get('name', '')).strip().lower()
            why = check(name, netlist)
            if why:
                tell(player, 'Circuit Chipper', why)
                return
            if name in api.data['chips'] and api.data['chips'][name]['netlist'] != netlist:
                ask(
                    player,
                    {
                        'title': 'Circuit Chipper',
                        'text': f'There is already a chip called {name}. Replace it? Every {name} chip changes to this circuit.',
                        'buttons': ['Replace', 'Cancel'],
                    },
                    lambda v2, b2: (
                        keep(player, name, netlist),
                        api.chat(f'Every {name} chip is now the new circuit.', to=player),
                    ),
                )
                return
            keep(player, name, netlist)
            if b == 'Make a chip' and board.chip_making:
                board.chip_making(player, name)
            else:
                hand_over(player, (chip_item if b == 'Make a chip' else plan_item)(name))

        ask(
            player,
            {
                'title': 'Circuit Chipper',
                'lines': [f'Inputs: {pins(netlist["inputs"])}', f'Outputs: {pins(netlist["outputs"])}']
                + ([f'Materials for a chip: {cost}'] if cost else []),
                'fields': [{'name': 'name', 'label': 'Name', 'placeholder': 'e.g. mux2'}],
                'buttons': ['Make a chip', 'Make a schematic', 'Cancel'],
            },
            go,
        )

    def check(name, netlist):
        if not NAME_RE.match(name):
            return ['Chip names use lowercase letters, digits and _, and start with a letter.']
        lib = lambda n: (library(n) or {}).get('netlist')
        if name in chip_parts_used(netlist, lib):
            return [f'"{name}" can\'t contain itself']
        try:
            ChipInstance(netlist, lib)
        except ChipError as e:
            return [str(e)]

    def keep(player, name, netlist):
        api.data['chips'][name] = {
            'netlist': netlist,
            'by': player.name if player else '',
            'tick': board.world.tick_count,
            'parts': count_parts(netlist, lambda n: (library(n) or {}).get('netlist')),
        }
        add_design(name)
        board.dirty = True

    def hand_over(player, item, count=1):
        api.net.send('give', {'item': item, 'count': count}, to=player)

    board.chip_item, board.plan_item = chip_item, plan_item

    # ----- the chip tester -----
    def set_tester(pos, state):
        n = {'idle': 'tester', 'pass': 'tester_pass', 'fail': 'tester_fail'}[state]
        board.world.set_block(*pos, board.world.reg.B[f'circuits:{n}'])

    def tested(pos):
        """The name of the chip in the tester (or standing on top of it), or None."""
        item = ((api.boxes.get(pos) or [None])[0] or {}).get('item', '')
        if item.startswith('circuits:chip.') and library(item[14:]):
            return item[14:]
        got = board.chip_at((pos[0], pos[1] + 1, pos[2]))
        return got[1]['name'] if got else None

    answered = {}  # tester -> the chip its answer is about

    @api.on('box_open')
    @api.on('box_change')
    def tester_box(e):
        pos = (e['x'], e['y'], e['z'])
        state = board.block(pos)[0]
        if not state.startswith('circuits:tester'):
            return
        chip = tested(pos)
        # another chip: the last answer isn't about it
        if state != 'circuits:tester' and answered.get(pos) != chip:
            set_tester(pos, 'idle')
        api.boxes.note(
            pos,
            text=f'Chip: {chip}' if chip else 'Put a chip in',
            **({'button': 'Choose a test bench'} if chip else {}),
        )

    def tester_menu(player, pos):
        name = tested(pos)
        if board.mains and not board.mains.on():
            tell(player, 'Chip tester', ['There\'s no power.'])
            return
        if not name:
            tell(player, 'Chip tester', ['Put a chip in the tester first.'])
            return
        benches = sorted(testbenches.BENCHES)
        guess = next((b for b in benches if b.endswith('_' + name) or b.split('_', 1)[-1] == name), benches[0])
        ask(
            player,
            {
                'title': f'Test "{name}"',
                'fields': [
                    {'name': 'bench', 'label': 'Test bench', 'type': 'select', 'options': benches, 'value': guess}
                ],
                'buttons': ['Run', 'Cancel'],
            },
            lambda v, b: run_bench(player, pos, name, v.get('bench')),
        )

    def bench(player, pos, chip, bname):
        """Run a test bench on a chip, and show the answer on the tester. Returns (passed, lines)."""
        b, rec = testbenches.BENCHES[bname], library(chip)
        lib = lambda n: (library(n) or {}).get('netlist')
        try:
            ok, lines = testbenches.run(b, lambda: ChipInstance(rec['netlist'], lib))
        except ChipError as e:
            ok, lines = False, [str(e)]
        if board.mains:
            board.mains.use(('tester', pos), 40)
        set_tester(pos, 'pass' if ok else 'fail')
        answered[pos] = chip
        results = api.data.setdefault('benchResults', {})
        results[f'{chip}:{bname}'] = {'ok': ok, 'tick': board.world.tick_count, 'by': player.name if player else ''}
        return ok, lines

    # for a computer the tester is plugged into (outpost mod)
    board.tested, board.bench, board.benches = tested, bench, testbenches.BENCHES

    def run_bench(player, pos, chip, bname):
        b = testbenches.BENCHES.get(bname)
        if not b or not library(chip):
            return
        ok, lines = bench(player, pos, chip, bname)
        tell(
            player,
            f'{bname} on "{chip}": {"PASS" if ok else "FAIL"}',
            [b['about']] + lines if b.get('about') else lines,
        )

    # ===================== commands =====================
    @api.command('chips', 'List the chips saved in this world')
    def list_chips(args, ctx):
        chips = sorted(api.data.get('chips', {}))
        return (
            '\n'.join(chip_summary(c) for c in chips)
            if chips
            else 'No chips saved yet. Build a circuit with pins, and put a Circuit Chipper beside it.'
        )

    @api.command('benches', 'List the chip tester\'s test benches')
    def list_benches(args, ctx):
        return '\n'.join(f'{n}: {b["about"]}' for n, b in sorted(testbenches.BENCHES.items()))
