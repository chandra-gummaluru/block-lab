"""The Fabricator: every circuit part is printed from materials, and taking a part out gives back only half.

Materials are kept by the outpost (one store per group's world), not in anyone's pockets: players mine ore, then
put it into the Fabricator, which prints parts into their inventory. Placing a saved chip takes the materials for
every part inside it. Breaking a part or a chip puts half its materials back, rounded down (so a wire, an eighth of a
copper, gives nothing back).

The economy applies to players in survival mode. Staff building a template in creative mode pay nothing.
"""
MATERIALS = ('copper', 'clay', 'iron', 'quartz', 'glass', 'gold')
# The world's own metals (smelted in the workshop's furnace), its clay and glass; quartz is the outpost's own
ITEM_OF = {'copper': 'copper_ingot', 'clay': 'clay', 'iron': 'iron_ingot', 'quartz': 'outpost:quartz',
           'glass': 'glass', 'gold': 'gold_ingot'}
MATERIAL_OF = {v: k for k, v in ITEM_OF.items()}

# From Lab 1's table of parts. Wire is printed 8 at a time for 1 copper.
COSTS = {
    'wire': {'copper': 1 / 8}, 'const': {'copper': 1},
    'not': {'copper': 1, 'clay': 1}, 'nand': {'copper': 2, 'clay': 1}, 'nor': {'copper': 2, 'clay': 1},
    'and': {'copper': 3, 'clay': 2}, 'or': {'copper': 3, 'clay': 2},
    'xor': {'copper': 4, 'clay': 2, 'quartz': 1}, 'xnor': {'copper': 5, 'clay': 3, 'quartz': 1},
    'tap': {'copper': 1, 'iron': 1}, 'join': {'copper': 1, 'iron': 1}, 'switch': {'copper': 1, 'iron': 1},
    'pin_in': {'copper': 1, 'iron': 1}, 'pin_out': {'copper': 1},
    'lamp': {'copper': 1, 'glass': 1, 'quartz': 1},
    'clock': {'copper': 2, 'gold': 1, 'quartz': 1}, 'dff': {'copper': 4, 'clay': 2, 'gold': 1},
    'pipe': {'iron': 1 / 8}, 'valve': {'iron': 1, 'copper': 2}, 'intake': {'iron': 2},
    'display': {'copper': 2, 'glass': 1, 'quartz': 1}, 'dial': {'copper': 1, 'iron': 1}, 'light': {'copper': 1, 'glass': 1, 'quartz': 1},
    'radio': {'copper': 4, 'gold': 1, 'quartz': 2},
}
# What the Fabricator can print: (item, how many, cost key, shown as)
MENU = [('circuits:wire', 8, 'wire', 'Wire (8)'), ('circuits:wire_red', 8, 'wire', 'Red wire (8)'), ('circuits:wire_blue', 8, 'wire', 'Blue wire (8)'),
        ('circuits:wire_green', 8, 'wire', 'Green wire (8)'), ('circuits:wire_yellow', 8, 'wire', 'Yellow wire (8)'), ('circuits:wire_purple', 8, 'wire', 'Purple wire (8)'),
        ('circuits:switch', 1, 'switch', 'Switch'), ('circuits:lamp', 1, 'lamp', 'Lamp (LED)'),
        ('circuits:not', 1, 'not', 'NOT gate'), ('circuits:and', 1, 'and', 'AND gate'), ('circuits:or', 1, 'or', 'OR gate'),
        ('circuits:nand', 1, 'nand', 'NAND gate'), ('circuits:nor', 1, 'nor', 'NOR gate'), ('circuits:xor', 1, 'xor', 'XOR gate'),
        ('circuits:xnor', 1, 'xnor', 'XNOR gate'), ('circuits:const', 1, 'const', 'Constant'),
        ('circuits:tap', 1, 'tap', 'Splitter'), ('circuits:join', 1, 'join', 'Combiner'),
        ('circuits:pin_in', 1, 'pin_in', 'Input pin'), ('circuits:pin_out', 1, 'pin_out', 'Output pin'),
        ('circuits:clock', 1, 'clock', 'Clock'), ('circuits:dff', 1, 'dff', 'D flip-flop'),
        ('circuits:chip', 1, None, 'Chip (pay when you place it)'), ('circuits:tester', 1, None, 'Chip tester'),
        ('outpost:pipe', 8, 'pipe', 'Pipe (8)'), ('outpost:intake', 1, 'intake', 'Lake intake'),
        ('outpost:valve_house', 1, 'valve', 'House tank valve'), ('outpost:valve_garden', 1, 'valve', 'Garden tank valve'),
        ('outpost:valve_barrel', 1, 'valve', 'Rain barrel valve'), ('outpost:valve_lake', 1, 'valve', 'Lake valve'),
        ('outpost:warning', 1, 'light', 'Warning light'), ('outpost:frost', 1, 'light', 'Frost light'),
        ('outpost:display', 1, 'display', '7-segment display'), ('outpost:display_sign', 1, 'display', 'Sign display'),
        ('outpost:display_tens', 1, 'display', 'Tens display'),
        ('outpost:dial_sel', 1, 'dial', 'Weather dial'), ('outpost:dial_house', 1, 'dial', 'House dial'),
        ('outpost:dial_green', 1, 'dial', 'Greenhouse dial'), ('outpost:dial_drift', 1, 'dial', 'Drift dial'),
        ('outpost:radio', 1, 'radio', 'Radio')]
STARTING = {'copper': 32, 'clay': 16, 'iron': 8, 'quartz': 4, 'glass': 2, 'gold': 0}   # one person's share, from the plane


FAMILY_COST = {'display_sign': 'display', 'display_tens': 'display', 'dial_sel': 'dial', 'dial_house': 'dial', 'dial_green': 'dial',
               'dial_drift': 'dial', 'warning': 'light', 'frost': 'light'}


def family_cost(fam):
    if fam is None: return {}
    if fam.startswith('wire:'): return COSTS['wire']
    return COSTS.get(FAMILY_COST.get(fam, fam), {})


def chip_cost(netlist, library, depth=0):
    """The materials for every part inside a chip (and the chips inside it). Pins and wires inside are free."""
    total = {}
    if depth > 12 or not netlist: return total
    for p in netlist['parts']:
        k = p['k']
        if k == 'chip':
            sub = chip_cost((library((p.get('p') or {}).get('name')) or {}).get('netlist'), library, depth + 1)
        elif k in ('src', 'sink'): continue
        else: sub = COSTS.get(k, {})
        for m, n in sub.items(): total[m] = total.get(m, 0) + n
    return total


def describe(cost):
    parts = [f'{n:g} {m}' for m, n in cost.items() if n]
    return ', '.join(parts) if parts else 'nothing'


def setup_fabricator(api, board, S, tx, room):
    reg = room.registry
    Grid = tx.Grid

    def icon(colours, shape):
        t = Grid('.')
        rows = {'ingot': ['......aaaaaa....', '....aabbbbbba...', '..aabbbbbbbbbac.', '.abbbbbbbbbbacc.', '.accccccccccacc.', '.accccccccccac..',
                          '.acccccccccca...', '..aaaaaaaaaa....'],
                'lump': ['.....aaaa.......', '...aabbbbaa.....', '..abbbbbbbba....', '.abbbccbbbbba...', '.abbcccbbbbba...', '.abbbbbbbccba...',
                         '..abbbbbbcca....', '...aaaaaaaa.....'],
                'crystal': ['.......a........', '......aba.......', '.....abbba..a...', '..a..abcba.aba..', '.aba.abcba.abba.', '.abbaabcbaabcba.',
                            '..abbbbcbbbcba..', '...aaaaaaaaaa...']}[shape]
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch != '.': t.px(x, y + 5, ch)
        return {'pal': dict(zip('abc', colours)), 'rows': [''.join(r) for r in t.g]}

    api.items.define('quartz', display='Quartz', icon=icon(('#8a8fa0', '#f4f4f0', '#d8dce6'), 'crystal'))

    def ore(name, display, speck, drop, count=1):
        t = Grid('a')
        pal = {'a': '#7d7d7d', 'b': '#6a6a6a', 'c': speck, 'd': '#ffffff'}
        for y in range(16):
            for x in range(16):
                if (x * 7 + y * 13) % 9 == 0: t.px(x, y, 'b')
        for (x, y) in ((3, 3), (4, 3), (3, 4), (10, 5), (11, 5), (11, 6), (6, 10), (7, 10), (6, 11), (12, 12), (13, 12), (2, 12)):
            t.px(x, y, 'c')
        api.blocks.define(name, display=display, texture=t.tex(pal), hardness=2.5, tool='pickaxe', drops=[(drop, count)])
    ore('quartz_ore', 'Quartz ore', '#f4f4f0', 'quartz')   # copper, iron, gold and clay are the world's own

    # The Fabricator (a cube in the house)
    def use_fabricator(x, y, z, w):
        menu(api.actor()); return True
    api.blocks.define('fabricator', display='Fabricator', hardness=1.5, on_use=use_fabricator,
                      texture={'top': tx.icon('fabricator'), 'side': tx.machine_side('FAB', '#5fe08a'), 'bottom': tx.plate_bottom()})

    # Parts given back as materials, never as themselves (in survival); see the block_change rule below
    def no_drops():
        made = {item for item, _, key, _ in MENU if key}
        fams = {board.cat.of(i) for i in made} - {None}
        for b in reg.blocks:
            fam = board.cat.of(b.name)
            if fam is not None and (b.name.startswith('circuits:') or fam in fams): b.drops = []
    no_drops()

    def store():
        s = S()
        if 'materials' not in s: s['materials'] = {m: n * s.get('people', 3) for m, n in STARTING.items()}
        return s['materials']

    def surviving(player):
        if player is None: return False
        p = room.players.get(player.id)
        mode = (p.rules or {}).get('mode') if p and p.rules else None
        return (mode or room.mode) == 'survival'

    def afford(cost, times=1):
        st = store()
        return all(st.get(m, 0) + 1e-9 >= n * times for m, n in cost.items())

    def pay(cost, times=1, sign=-1):
        st = store()
        for m, n in cost.items(): st[m] = round(st.get(m, 0) + sign * n * times, 4)

    def refund_half(cost):
        st = store()
        for m, n in cost.items(): st[m] = round(st.get(m, 0) + int(n / 2), 4)   # half, rounded down (a wire gives nothing back)

    def materials_line():
        st = store()
        return ', '.join(f'{int(st.get(m, 0))} {m}' for m in MATERIALS)

    # ----- the Fabricator's dialog -----
    def menu(player):
        if player is None: return
        options = [[str(i), f'{shown}: {describe({m: n * count for m, n in COSTS[key].items()}) if key else "free"}'] for i, (item, count, key, shown) in enumerate(MENU)]
        def done(v, b):
            if b == 'Put in my materials':
                api.net.send('deposit?', list(ITEM_OF.values()), to=player); return
            try: i, times = int(v.get('part', 0)), max(1, min(64, int(v.get('times', 1))))
            except (TypeError, ValueError): return
            item, count, key, shown = MENU[i]
            cost = COSTS.get(key, {}) if key else {}
            if surviving(player):
                per = {m: n * count for m, n in cost.items()}
                if not afford(per, times):
                    api.chat(f'Not enough materials for {times} × {shown}: that needs {describe({m: n * times for m, n in per.items()})}. '
                             f'The Fabricator has {materials_line()}.', to=player); return
                pay(per, times)
            api.net.send('give', {'item': item, 'count': count * times}, to=player)
            api.chat(f'The Fabricator printed {count * times} × {shown.split(" (")[0]}.', to=player)
        api.net.send('ask', {'id': f'fab', 'title': 'Fabricator', 'mod': 'outpost',
                             'lines': [f'Materials: {materials_line()}', 'Pick a part and how many. Saved chips are paid for when you place them.'],
                             'fields': [{'name': 'part', 'label': 'Part', 'type': 'select', 'options': options},
                                        {'name': 'times', 'label': 'How many times', 'value': 1, 'type': 'number'}],
                             'buttons': ['Make', 'Put in my materials', 'Close']}, to=player)
        pending[player.id] = done

    pending = {}

    @api.net.on('answer')
    def answer(data, player):
        fn = pending.pop(player.id, None)
        if fn and data and data.get('button') is not None: fn(data.get('values') or {}, data.get('button'))

    @api.net.on('deposit')
    def deposit(data, player):
        st = store(); got = []
        for item, n in (data or {}).items():
            m = MATERIAL_OF.get(item)
            if m and isinstance(n, int) and 0 < n <= 10000:
                st[m] = st.get(m, 0) + n; got.append(f'{n} {m}')
        api.chat(f'You put in {", ".join(got)}. The Fabricator has {materials_line()}.' if got else 'You have no materials to put in (copper, clay, iron ingots, quartz, glass, gold).', to=player)

    # ----- placing and breaking -----
    lib = lambda n: board.library(n)

    def chip_placing(player, name):
        if not surviving(player): return None
        cost = chip_cost((lib(name) or {}).get('netlist'), lib)
        if not afford(cost): return f'Not enough materials to make chip "{name}": it needs {describe(cost)}. The Fabricator has {materials_line()}.'
        pay(cost); api.chat(f'Chip "{name}" used {describe(cost)}.', to=player)
        return None
    board.chip_placing.append(chip_placing)

    def chip_removed(player, name):
        if surviving(player): refund_half(chip_cost((lib(name) or {}).get('netlist'), lib))
    board.chip_removed.append(chip_removed)

    @api.on('block_change')
    def broke(e):
        if e['cause'] != 'player' or not surviving(e.get('player')): return
        fa, fb = board.cat.of(e['from']), board.cat.of(e['to'])
        if fa and fa != fb and fa != 'chip': refund_half(family_cost(fa))

    # ----- staff: scatter ore in the hills -----
    @api.command('ores', 'Staff: put quartz ore in the rock around you (/ores RADIUS)', shared=True)
    def ores(args, ctx):
        r = max(4, min(48, int(args[0]) if args and args[0].isdigit() else 16))
        w = room.world
        px, py, pz = (int(v) for v in ctx.player.pos)
        kinds = [('outpost:quartz_ore', 0.01)]
        rocks = {reg.B[n] for n in ('stone', 'granite', 'diorite', 'andesite', 'basalt', 'limestone', 'slate', 'shale', 'marble') if n in reg.B}; placed = {}
        for x in range(px - r, px + r + 1):
            for z in range(pz - r, pz + r + 1):
                w.chunk(x >> 4, z >> 4)
                for y in range(max(1, py - r), min(126, py + r)):
                    if w.get_block(x, y, z) not in rocks: continue
                    q = w.random(); acc = 0
                    for name, p in kinds:
                        acc += p
                        if q < acc:
                            w.set_block(x, y, z, reg.B[name]); placed[name] = placed.get(name, 0) + 1; break
        return 'Placed ' + ', '.join(f'{n} {k.split(":")[1]}' for k, n in placed.items()) if placed else 'No stone nearby.'

    def ask(player, spec, then):
        """A small form for another part of the outpost (the radio's settings): then(values, button)."""
        pending[player.id] = then
        api.net.send('ask', {**spec, 'id': 'form', 'mod': 'outpost'}, to=player)

    return {'store': store, 'materials_line': materials_line, 'no_drops': no_drops, 'ask': ask}
