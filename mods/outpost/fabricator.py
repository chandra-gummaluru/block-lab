"""The Fabricator: every circuit part is printed from materials, and taking a part out gives back only half.

It has a slot for a schematic, nine for materials and one for what it made. The built-in schematics come in a
chest, and the first materials in another; the Circuit Chipper makes one for any circuit, and a chip works as its
own. It has no buttons: a computer it's plugged into (computer.py) tells it to start, with 4 bits, and it answers
with 4 bits that say what it's doing. A chip takes the materials for every part inside it, once, when it's made (by
the Circuit Chipper, or here); it comes out whole. Breaking a part gives half its materials back, rounded down (so
a wire, an eighth of a copper, gives nothing back).

The economy applies to players in survival mode. Staff building a template in creative mode pay nothing.
"""

import math

import appliances

MATERIALS = ('copper', 'clay', 'iron', 'quartz', 'glass', 'gold')
# The world's own metals (smelted in the workshop's furnace), its clay and glass; quartz is the outpost's own
ITEM_OF = {
    'copper': 'copper_ingot',
    'clay': 'clay',
    'iron': 'iron_ingot',
    'quartz': 'outpost:quartz',
    'glass': 'glass',
    'gold': 'gold_ingot',
}
MATERIAL_OF = {v: k for k, v in ITEM_OF.items()}

# From Lab 1's table of parts. Wire is printed 8 at a time for 1 copper, crossovers 4 at a time.
COSTS = {
    'wire': {'copper': 1 / 8},
    'cross': {'copper': 1 / 4},
    'const': {'copper': 1},
    'conduit': {'copper': 1 / 4, 'iron': 1 / 4},
    'cover_plate': {'iron': 1 / 4},
    'terminal': {'copper': 1, 'iron': 1},
    'not': {'copper': 1, 'clay': 1},
    'nand': {'copper': 2, 'clay': 1},
    'nor': {'copper': 2, 'clay': 1},
    'and': {'copper': 3, 'clay': 2},
    'or': {'copper': 3, 'clay': 2},
    'xor': {'copper': 4, 'clay': 2, 'quartz': 1},
    'xnor': {'copper': 5, 'clay': 3, 'quartz': 1},
    'tap': {'copper': 1, 'iron': 1},
    'join': {'copper': 1, 'iron': 1},
    'split': {'copper': 1, 'iron': 1},
    'merge': {'copper': 1, 'iron': 1},
    'switch': {'copper': 1, 'iron': 1},
    'pin_in': {'copper': 1, 'iron': 1},
    'pin_out': {'copper': 1},
    'lamp': {'copper': 1, 'glass': 1, 'quartz': 1},
    'clock': {'copper': 2, 'gold': 1, 'quartz': 1},
    'dff': {'copper': 4, 'clay': 2, 'gold': 1},
    'pipe': {'iron': 1 / 8},
    'valve': {'iron': 1, 'copper': 2},
    'intake': {'iron': 2},
    'tank': {'iron': 2, 'glass': 1},
    'display': {'copper': 2, 'glass': 1, 'quartz': 1},
    'dial': {'copper': 1, 'iron': 1},
    'light': {'copper': 1, 'glass': 1, 'quartz': 1},
    'cable': {'copper': 1 / 8, 'clay': 1 / 8},
    'battery': {'copper': 4, 'iron': 4, 'clay': 2},
    'daylight': {'copper': 1, 'glass': 1, 'quartz': 1},
    'iron': {'copper': 1, 'iron': 1},
    'radio': {'copper': 4, 'gold': 1, 'quartz': 2},
    'disk': {'copper': 1, 'iron': 1},
    'wireless': {'copper': 3, 'gold': 1, 'quartz': 1},
}
# What the Fabricator can print: (item, how many, cost key, shown as), in groups
GROUPS = [
    (
        'Wires',
        [
            ('circuits:wire', 8, 'wire', 'Copper wire'),
            ('circuits:cross', 4, 'cross', 'Crossover'),
            ('circuits:conduit', 4, 'conduit', 'Conduit'),
            ('circuits:cover_plate', 4, 'cover_plate', 'Cover plate'),
            ('circuits:splitter', 1, 'split', 'Splitter'),
            ('circuits:combiner', 1, 'merge', 'Combiner'),
        ],
    ),
    (
        'Gates',
        [
            ('circuits:not', 1, 'not', 'NOT gate'),
            ('circuits:and', 1, 'and', 'AND gate'),
            ('circuits:or', 1, 'or', 'OR gate'),
            ('circuits:nand', 1, 'nand', 'NAND gate'),
            ('circuits:nor', 1, 'nor', 'NOR gate'),
            ('circuits:xor', 1, 'xor', 'XOR gate'),
            ('circuits:xnor', 1, 'xnor', 'XNOR gate'),
        ],
    ),
    (
        'Inputs and outputs',
        [
            ('circuits:switch', 1, 'switch', 'Switch'),
            ('circuits:const', 1, 'const', 'Constant'),
            ('circuits:lamp', 1, 'lamp', 'Lamp'),
            ('circuits:pin_in', 1, 'pin_in', 'Input pin'),
            ('circuits:pin_out', 1, 'pin_out', 'Output pin'),
            ('outpost:dial', 1, 'dial', 'Dial'),
            ('outpost:display', 1, 'display', '7-segment display'),
        ],
    ),
    ('Memory', [('circuits:dff', 1, 'dff', 'D flip-flop'), ('circuits:clock', 1, 'clock', 'Clock')]),
    (
        'Machines',
        [
            ('circuits:chipper', 1, None, 'Circuit Chipper'),
            ('circuits:tester', 1, None, 'Chip tester'),
            ('outpost:radio', 1, 'radio', 'Radio'),
        ],
    ),
    (
        'Extras',
        [
            ('outpost:disk', 1, 'disk', 'Blank disk'),
            ('circuits:transmitter', 1, 'wireless', 'Transmitter'),
            ('circuits:receiver', 1, 'wireless', 'Receiver'),
        ],
    ),
    (
        'Water',
        [
            ('outpost:pipe', 8, 'pipe', 'Pipe'),
            ('outpost:valve', 1, 'valve', 'Valve'),
            ('outpost:tank', 1, 'tank', 'Tank'),
        ],
    ),
]
MENU = {item: (item, count, key, shown) for _, group in GROUPS for item, count, key, shown in group}
# from before there were conduits: worlds that began with one have its schematic
MENU['circuits:terminal'] = ('circuits:terminal', 1, 'terminal', 'Terminal')
plan_of = lambda item: f'outpost:schematic_{item.split(":")[1]}'  # a part -> its schematic
PLANS = {plan_of(item): item for item in MENU}
# what's in the chest beside it: a few of each, to share
CHEST = [
    {'item': plan, 'count': 4}
    for plan, item in PLANS.items()
    if item not in {'circuits:terminal', 'circuits:tester', *(x[0] for x in dict(GROUPS)['Extras'])}
]

# With electricity (power mod): gates that need it, wire that's soldered instead of crossovers, and what carries and
# keeps it. The same schematics
ELECTRIC = {
    **{f'circuits:{g}': f'power:{g}' for g in ('wire', 'not', 'and', 'or', 'nand', 'nor', 'xor', 'xnor', 'dff')},
    'circuits:cross': None,
}


def electric_menu():
    """(what it prints, the schematics, what's on the shelves) in a world with electricity."""
    new = {
        'Wires': [('power:cable', 8, 'cable', 'Power cable')],
        'Inputs and outputs': [('power:light', 1, 'light', 'House light')],
        'Extras': [
            ('power:battery', 1, 'battery', 'Battery'),
            ('power:daylight', 1, 'daylight', 'Daylight sensor'),
            ('power:soldering_iron', 1, 'iron', 'Soldering iron'),
        ],
    }
    menu, shelf = {'circuits:terminal': MENU['circuits:terminal']}, []
    for title, group in GROUPS:
        for item, count, key, shown in [*group, *new.get(title, ())]:
            item = ELECTRIC.get(item, item)
            if item is None:
                continue
            menu[item] = (item, count, key, shown)
            # (the radio's is with the disks)
            if title != 'Extras' and item not in ('circuits:tester', 'outpost:radio'):
                shelf.append({'item': plan_of(item), 'count': 4})
    return menu, {plan_of(i): i for i in menu}, shelf


# one person's share, from the plane
STARTING = {'copper': 32, 'clay': 16, 'iron': 8, 'quartz': 4, 'glass': 2, 'gold': 0}


def scrap(stock):
    """Materials, {name: how many}, as slots in a chest."""
    return [
        {'item': ITEM_OF[m], 'count': min(64, n - i)}
        for m in MATERIALS
        for n in [int(stock.get(m, 0))]
        for i in range(0, n, 64)
    ]


# What the 4 bits on its socket mean
START, STOP = 0b0001, 0b0010
READY, PRINTING, DONE, NO_PLAN, SHORT, FULL = range(6)
SAYS = {
    READY: 'ready',
    PRINTING: 'printing',
    DONE: 'done',
    NO_PLAN: 'no schematic in it',
    SHORT: 'not enough material',
    FULL: 'no room for what it made',
}
ORDERS = {START: 'start printing', STOP: 'stop'}
PRINT_TICKS = 40  # one printing takes 2 seconds, and that's how often it says what it's doing
PLAN, STUFF, OUT = 0, range(1, 10), 10  # its slots


FAMILY_COST = {
    'display_sign': 'display',
    'display_tens': 'display',
    'dial_sel': 'dial',
    'dial_house': 'dial',
    'dial_green': 'dial',
    'dial_drift': 'dial',
    'warning': 'light',
    'frost': 'light',
    'lamp_red': 'lamp',
    'splitter': 'split',
    'combiner': 'merge',
    'lamp_green': 'lamp',
    'lamp_blue': 'lamp',
    'valve_house': 'valve',
    'valve_garden': 'valve',
    'valve_barrel': 'valve',
    'valve_lake': 'valve',
    'house_tank': 'tank',
    'garden_tank': 'tank',
}


def family_cost(fam):
    if fam is None:
        return {}
    if fam.startswith('wire:'):
        return COSTS['wire']
    if fam.startswith('power:'):
        fam = fam[6:]
    return COSTS.get(FAMILY_COST.get(fam, fam), {})


def chip_cost(netlist, library, depth=0):
    """The materials for every part inside a chip (and the chips inside it). Pins and wires inside are free."""
    total = {}
    if depth > 12 or not netlist:
        return total
    for p in netlist['parts']:
        k = p['k']
        if k == 'chip':
            sub = chip_cost((library((p.get('p') or {}).get('name')) or {}).get('netlist'), library, depth + 1)
        elif k in ('src', 'sink'):
            continue
        else:
            sub = COSTS.get(k, {})
        for m, n in sub.items():
            total[m] = total.get(m, 0) + n
    return total


def describe(cost):
    parts = [f'{n:g} {m}' for m, n in cost.items() if n]
    return ', '.join(parts) if parts else 'nothing'


def setup_fabricator(api, board, S, tx, room):
    reg = room.registry
    Grid = tx.Grid
    menu, plans, shelf = electric_menu() if 'power' in api._host.mods else (MENU, PLANS, CHEST)

    def icon(colours, shape):
        t = Grid('.')
        rows = {
            'ingot': [
                '......aaaaaa....',
                '....aabbbbbba...',
                '..aabbbbbbbbbac.',
                '.abbbbbbbbbbacc.',
                '.accccccccccacc.',
                '.accccccccccac..',
                '.acccccccccca...',
                '..aaaaaaaaaa....',
            ],
            'lump': [
                '.....aaaa.......',
                '...aabbbbaa.....',
                '..abbbbbbbba....',
                '.abbbccbbbbba...',
                '.abbcccbbbbba...',
                '.abbbbbbbccba...',
                '..abbbbbbcca....',
                '...aaaaaaaa.....',
            ],
            'crystal': [
                '.......a........',
                '......aba.......',
                '.....abbba..a...',
                '..a..abcba.aba..',
                '.aba.abcba.abba.',
                '.abbaabcbaabcba.',
                '..abbbbcbbbcba..',
                '...aaaaaaaaaa...',
            ],
        }[shape]
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch != '.':
                    t.px(x, y + 5, ch)
        return {'pal': dict(zip('abc', colours)), 'rows': [''.join(r) for r in t.g]}

    api.items.define('quartz', display='Quartz', icon=icon(('#8a8fa0', '#f4f4f0', '#d8dce6'), 'crystal'))

    def ore(name, display, speck, drop, count=1):
        t = Grid('a')
        pal = {'a': '#7d7d7d', 'b': '#6a6a6a', 'c': speck, 'd': '#ffffff'}
        for y in range(16):
            for x in range(16):
                if (x * 7 + y * 13) % 9 == 0:
                    t.px(x, y, 'b')
        for x, y in (
            (3, 3),
            (4, 3),
            (3, 4),
            (10, 5),
            (11, 5),
            (11, 6),
            (6, 10),
            (7, 10),
            (6, 11),
            (12, 12),
            (13, 12),
            (2, 12),
        ):
            t.px(x, y, 'c')
        api.blocks.define(
            name, display=display, texture=t.tex(pal), hardness=2.5, tool='pickaxe', drops=[(drop, count)]
        )

    ore('quartz_ore', 'Quartz ore', '#f4f4f0', 'quartz')  # copper, iron, gold and clay are the world's own

    for plan, item in plans.items():
        api.items.define(plan.split(':')[1], display=f'{menu[item][3]} schematic', stack=16, plan=item)

    api.blocks.define(
        'fabricator',
        pliers=True,
        display='Fabricator',
        hardness=1.5,
        shape='model',
        solid=True,
        facing=True,
        container=11,
        layout=[
            {'slots': 1, 'only': r'schematic|^circuits:chip\\.', 'big': True, 'ghost': 'outpost:schematic_and'},
            {'slots': 9, 'cols': 3, 'only': '^(' + '|'.join(MATERIAL_OF) + ')$'},
            'arrow',
            {'slots': 1, 'out': True, 'big': True},
        ],
        shows={'spots': [[8, 5, 8]], 'slots': [10], 'size': 5},
        **appliances.fabricator(),
    )

    # Parts given back as materials, never as themselves (in survival); see the block_change rule below
    def no_drops():
        made = {item for item, _, key, _ in menu.values() if key}
        fams = {board.cat.of(i) for i in made} - {None} | set(FAMILY_COST)
        for b in reg.blocks:
            fam = board.cat.of(b.name)
            if fam is not None and (b.name.startswith('circuits:') or fam in fams):
                b.drops = []

    no_drops()

    def surviving(player):
        if player is None:
            return False
        p = room.players.get(player.id)
        mode = (p.rules or {}).get('mode') if p and p.rules else None
        return (mode or room.mode) == 'survival'

    # ----- what it can print -----
    lib = lambda n: board.library(n)

    def design(item):
        """The design a chip or a schematic is of, or None for anything else."""
        kind, _, name = str(item).partition('.')
        return name if kind in ('circuits:chip', 'circuits:schematic') and board.library(name) else None

    def plan_for(item):
        """(what it prints, how many at once, the materials for one printing) for a schematic or a chip, or None for
        anything else.
        """
        if item in plans:
            made, n, key, _ = menu[plans[item]]
            cost = {m: c * n for m, c in COSTS.get(key, {}).items()}
        elif name := design(item):
            made, n, cost = board.chip_item(name), 1, chip_cost(board.library(name)['netlist'], lib)
        else:
            return None
        return made, n, {m: math.ceil(c - 1e-9) for m, c in cost.items() if c}

    # ----- printing -----
    jobs = {}  # where it is -> {'item': the schematic, 'left', 'of', 't': ticks so far, 'free', 'say'}
    state = {}  # where it is -> the last thing it said

    def is_fab(at):
        return api.world.get_block(*at) == 'outpost:fabricator'

    def slots(at):
        return api.boxes.get(at)

    def count(have, m):
        return sum(s['count'] for i in STUFF for s in [have[i]] if s and s['item'] == ITEM_OF[m])

    def stuck(have, free):
        """Why it can't print once more, or None."""
        plan = plan_for((have[PLAN] or {}).get('item'))
        if not plan:
            return NO_PLAN
        item, n, cost = plan
        out = have[OUT]
        if not free and any(count(have, m) < c for m, c in cost.items()):
            return SHORT
        if out and (out['item'] != item or out['count'] + n > room.registry.items[item].get('stack', 64)):
            return FULL
        return None

    def show(at, have=None):
        have = have or slots(at)
        job = jobs.get(at)
        plan = plan_for((have[PLAN] or {}).get('item'))
        now = state.get(at, READY)
        if not job and not (now == DONE and have[OUT]):
            now = state[at] = stuck(have, False) or READY
        wired = board.wired(at) if board.wired else False
        off = board.mains and not board.mains.on()
        text = (
            'No power'
            if off
            else SAYS[now].capitalize()
            + (f' {job["of"] - job["left"] + 1} of {job["of"]}' if job and job['of'] > 1 else '')
        )
        api.boxes.note(
            at,
            text=text if wired else 'Not plugged into a computer',
            light='red'
            if off
            else {PRINTING: 'yellow', READY: 'green', DONE: 'green', NO_PLAN: ''}.get(now, 'red')
            if wired
            else '',
            bar=round(job['t'] / PRINT_TICKS, 1) if job else 0,
            need=[[ITEM_OF[m], c, count(have, m) < c] for m, c in plan[2].items()] if plan else [],
        )

    def tell(at, job, now):
        """It says what it's doing, to whoever asked for the job."""
        state[at] = now
        job['say'](
            now,
            f'{SAYS[now]}'
            + (f' {job["of"] - job["left"] + 1} of {job["of"]}' if now == PRINTING and job['of'] > 1 else ''),
        )

    def start(at, times, player, say):
        have = slots(at)
        free = not surviving(player)
        why = stuck(have, free)
        job = {'item': (have[PLAN] or {}).get('item'), 'left': times, 'of': times, 't': 0, 'free': free, 'say': say}
        if why is None:
            jobs[at] = job
            why = PRINTING
        tell(at, job, why)
        show(at)

    def stop(at, say=None):
        jobs.pop(at, None)
        state[at] = READY
        show(at)

    def status(at):
        """The 4 bits it's sending now, and what they mean."""
        have = slots(at)
        if at not in jobs:
            state[at] = stuck(have, False) or READY
        job = jobs.get(at)
        now = state.get(at, READY)
        show(at, have)
        return now, SAYS[now] + (f' {job["of"] - job["left"] + 1} of {job["of"]}' if job and job['of'] > 1 else '')

    def tick(b):
        for at, job in list(jobs.items()):
            if not is_fab(at):
                del jobs[at]
                continue
            if board.mains:
                # it carries on when the power's back
                if not board.mains.on():
                    show(at)
                    continue
                board.mains.use(('fabricator', at), 5)
            job['t'] += 1
            if job['t'] % 4 == 0:
                show(at)
            if job['t'] < PRINT_TICKS:
                continue
            have = slots(at)
            # somebody took it out, or put in another
            if (have[PLAN] or {}).get('item') != job['item']:
                del jobs[at]
                tell(at, job, NO_PLAN if not have[PLAN] else READY)
                show(at)
                continue
            why = stuck(have, job['free'])
            if why == FULL:  # it waits until somebody makes room
                job['t'] = PRINT_TICKS
                if state.get(at) != FULL:
                    tell(at, job, FULL)
                    show(at)
                continue
            if why:
                del jobs[at]
                tell(at, job, why)
                show(at)
                continue
            item, n, cost = plan_for(job['item'])
            for m, c in ({} if job['free'] else cost).items():
                for i in STUFF:
                    s = have[i]
                    if not c or not s or s['item'] != ITEM_OF[m]:
                        continue
                    k = min(c, s['count'])
                    s['count'] -= k
                    c -= k
                    if not s['count']:
                        have[i] = None
            have[OUT] = {'item': item, 'count': n + (have[OUT]['count'] if have[OUT] else 0)}
            job['left'] -= 1
            job['t'] = 0
            if job['left']:
                api.boxes.set(at, have)
                tell(at, job, PRINTING)
            else:
                del jobs[at]
                api.boxes.set(at, have)
                tell(at, job, DONE)
            show(at, have)

    board.devices.append(tick)

    @api.on('box_open')
    def opened(e):
        at = (e['x'], e['y'], e['z'])
        if is_fab(at):
            unpack(at)
            show(at)

    @api.on('box_change')
    def changed(e):
        at = (e['x'], e['y'], e['z'])
        if is_fab(at):
            show(at)

    def unpack(at):
        """The first time it's used in a world without them: a chest with its schematics beside it, and one with the
        scrapped parts from the plane.
        """
        w = room.world
        x, y, z = at
        fresh = not S().get('schematics')

        def chest(what):
            for dx, dy, dz in (
                (1, 0, 0),
                (-1, 0, 0),
                (0, 0, 1),
                (0, 0, -1),
                (2, 0, 0),
                (-2, 0, 0),
                (0, 0, 2),
                (0, 0, -2),
            ):
                p = (x + dx, y + dy, z + dz)
                if w.get_block(*p) == 0 and reg.blocks[w.get_block(p[0], p[1] - 1, p[2])].solid:
                    w.set_block(*p, reg.B['spruce_chest'])
                    w.boxes[','.join(map(str, p))] = [dict(s) for s in what]
                    return True

        if fresh and chest(shelf):
            S()['schematics'] = True
        if S().get('unpacked'):
            return
        what = scrap(S().get('materials', {}))
        # a world that began before they had a shelf, or no room for a chest: they go in its own slots
        if not (fresh and chest(what)):
            have = slots(at)
            room_for = [i for i in STUFF if not have[i]]
            if len(room_for) < len(what):
                return
            for i, s in zip(room_for, what):
                have[i] = dict(s)
            api.boxes.set(at, have)
        S()['unpacked'] = True
        S().pop('materials', None)

    # ----- the Circuit Chipper makes one from what's in the player's pack, which their side knows: it asks for it
    # -----
    @api.net.on('make')
    def make(data, player):
        data = data or {}
        plan = plan_for(data.get('plan')) if design(data.get('plan')) else None
        mine = data.get('mine') if isinstance(data.get('mine'), dict) else {}
        if not plan:
            return
        take = {ITEM_OF[m]: c for m, c in plan[2].items()} if surviving(player) else {}
        if any(not isinstance(mine.get(i), int) or mine[i] < n for i, n in take.items()):
            api.net.send('give', {'item': data['plan'], 'count': 1}, to=player)
            api.chat(
                'You aren\'t carrying enough materials for a chip, so here\'s its schematic. The Fabricator can print from it.',
                to=player,
            )
            return
        api.net.send('give', {'item': plan[0], 'count': plan[1], 'take': take}, to=player)

    pending = {}

    @api.net.on('answer')
    def answer(data, player):
        fn = pending.pop(player.id, None)
        if fn and data and data.get('button') is not None:
            fn(data.get('values') or {}, data.get('button'))

    # ----- placing and breaking -----

    # the Circuit Chipper makes one the same way, which takes knowing what's in the player's pack: their side asks for
    # it
    board.chip_making = lambda player, name: api.net.send('chip', board.plan_item(name), to=player)
    board.chip_price.append(lambda netlist: describe(chip_cost(netlist, lib)))

    @api.on('block_change')
    def broke(e):
        if e['cause'] != 'player' or not surviving(e.get('player')):
            return
        fa, fb = board.cat.of(e['from']), board.cat.of(e['to'])
        if fa and fa != fb and fa != 'chip':
            for m, n in family_cost(fa).items():  # half, rounded down (a wire gives nothing back)
                if int(n / 2):
                    api.net.send('give', {'item': ITEM_OF[m], 'count': int(n / 2)}, to=e['player'])

    # ----- staff: scatter ore in the hills -----
    @api.command('ores', 'Staff: put quartz ore in the rock around you (/ores RADIUS)', shared=True, staff=True)
    def ores(args, ctx):
        r = max(4, min(48, int(args[0]) if args and args[0].isdigit() else 16))
        w = room.world
        px, py, pz = (int(v) for v in ctx.player.pos)
        kinds = [('outpost:quartz_ore', 0.01)]
        rocks = {
            reg.B[n]
            for n in ('stone', 'granite', 'diorite', 'andesite', 'basalt', 'limestone', 'slate', 'shale', 'marble')
            if n in reg.B
        }
        placed = {}
        for x in range(px - r, px + r + 1):
            for z in range(pz - r, pz + r + 1):
                w.chunk(x >> 4, z >> 4)
                for y in range(max(1, py - r), min(126, py + r)):
                    if w.get_block(x, y, z) not in rocks:
                        continue
                    q = w.random()
                    acc = 0
                    for name, p in kinds:
                        acc += p
                        if q < acc:
                            w.set_block(x, y, z, reg.B[name])
                            placed[name] = placed.get(name, 0) + 1
                            break
        return (
            'Placed ' + ', '.join(f'{n} {k.split(":")[1]}' for k, n in placed.items()) if placed else 'No stone nearby.'
        )

    def ask(player, spec, then):
        """A small form for another part of the outpost (the radio's settings): then(values, button)."""
        pending[player.id] = then
        api.net.send('ask', {**spec, 'id': 'form', 'mod': 'outpost'}, to=player)

    return {
        'no_drops': no_drops,
        'ask': ask,
        'start': start,
        'stop': stop,
        'status': status,
        'busy': lambda at: at in jobs,
        'START': (START, ORDERS[START]),
        'STOP': (STOP, ORDERS[STOP]),
    }
