"""Lab 7: the computer from the cockpit, its screen, keyboard and radio, and the mining robot.

The computer runs MIPS (mips.py). Devices on its bus are found automatically: the screen, the keyboard and a radio,
joined to the computer by bus cable (or touching it). Programs are pasted into the computer's window (right-click
the computer) and run there, about INSTR_PER_TICK instructions every game tick.

Memory-mapped I/O (the addresses in Lab 7's book):
    RXREADY 0xFFFF0000  RXDATA 0xFFFF0004  TXREADY 0xFFFF0008  TXDATA 0xFFFF000C
    KBREADY 0xFFFF0010  KBDATA 0xFFFF0014  SCREEN 0xFFFF8000 (64 x 64 words, 0x00RRGGBB, row by row)

The robot sits in the mine. When the computer's radio has the robot's link address, the robot sends a picture of
the 16 x 16 blocks around it (0xFF, then 256 block codes) every few seconds, one byte every BYTE_EVERY
instructions, and follows the one-byte commands it's sent: 1 forward, 2 back, 3 turn left, 4 turn right, 5 dig.
"""
import base64
import random
from mips import Program, CPU, AsmError, CpuError

INSTR_PER_TICK = 10000
BYTE_EVERY = 2500             # instructions between bytes from the robot
GAP = 200000                  # instructions between the end of one picture and the start of the next
TX_BUSY = 1000                # instructions the radio takes to send a byte
RX, RXD, TXR, TXD, KB, KBD = 0xFFFF0000, 0xFFFF0004, 0xFFFF0008, 0xFFFF000C, 0xFFFF0010, 0xFFFF0014
SCREEN, SCREEN_END = 0xFFFF8000, 0xFFFF8000 + 64 * 64 * 4
COLOURS = [0x101018, 0x808080, 0x866043, 0x262626, 0xD8AF93, 0xE0744A, 0x3F76E4, 0xF2D02C]
AIR, STONE, DIRT, COAL, IRON, COPPER, WATER, ROBOT = range(8)
KEYS = {ord('w'): 1, ord('s'): 2, ord('a'): 3, ord('d'): 4, ord(' '): 5}
FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))     # meta & 3: north, east, south, west


class Devices:
    """What the CPU sees at 0xFFFF0000 and up. The same class runs the real computer and the test benches."""

    def __init__(self):
        self.cpu = None
        self.rx_ready, self.rx_data = 0, 0
        self.kb_ready, self.kb_data = 0, 0
        self.keys = []                 # keys waiting to be typed
        self.tx_busy_until = 0
        self.sent = []                 # (instruction count, byte) the program sent
        self.sent_busy = 0             # bytes written while the radio was still busy (lost)
        self.screen = [0] * 4096
        self.screen_dirty = True
        self.overruns = 0              # bytes from the robot that replaced one nobody had read
        self.has_screen = self.has_keyboard = self.has_radio = True

    def now(self): return self.cpu.count if self.cpu else 0

    def receive(self, byte):
        if self.rx_ready: self.overruns += 1
        self.rx_ready, self.rx_data = 1, byte & 0xFF

    def press(self, key):
        if len(self.keys) < 8: self.keys.append(key & 0xFF)
        self._next_key()

    def _next_key(self):
        if not self.kb_ready and self.keys: self.kb_ready, self.kb_data = 1, self.keys.pop(0)

    def read(self, addr):
        if addr == RX: return self.rx_ready if self.has_radio else 0
        if addr == RXD:
            self.rx_ready = 0; return self.rx_data if self.has_radio else 0
        if addr == TXR: return int(self.has_radio and self.now() >= self.tx_busy_until)
        if addr == KB:
            self._next_key(); return self.kb_ready if self.has_keyboard else 0
        if addr == KBD:
            v = self.kb_data; self.kb_ready = 0; self._next_key(); return v if self.has_keyboard else 0
        if SCREEN <= addr < SCREEN_END: return self.screen[(addr - SCREEN) >> 2]
        if addr in (TXD,): return 0
        raise CpuError(f'nothing to read at address 0x{addr:08X}')

    def write(self, addr, v, size=4):
        if SCREEN <= addr < SCREEN_END:
            i = (addr - SCREEN) >> 2
            if size == 4: self.screen[i] = v & 0xFFFFFF
            else:
                sh = 8 * (addr & 3); m = ((1 << (8 * size)) - 1) << sh
                self.screen[i] = ((self.screen[i] & ~m) | (v << sh)) & 0xFFFFFF
            self.screen_dirty = True; return
        if addr == TXD:
            if not self.has_radio: return
            if self.now() < self.tx_busy_until: self.sent_busy += 1; return
            self.sent.append((self.now(), v & 0xFF)); self.tx_busy_until = self.now() + TX_BUSY; return
        if addr in (RX, RXD, TXR, KB, KBD): raise CpuError(f'address 0x{addr:08X} can only be read')
        raise CpuError(f'nothing to write at address 0x{addr:08X}')

    def rgb(self):
        out = bytearray(4096 * 3)
        for i, c in enumerate(self.screen): out[3 * i] = c >> 16 & 255; out[3 * i + 1] = c >> 8 & 255; out[3 * i + 2] = c & 255
        return bytes(out)


class Transmitter:
    """The robot's side of the radio: a stream of pictures, one byte every BYTE_EVERY instructions."""

    def __init__(self, picture_fn, rng=None):
        self.picture_fn = picture_fn
        self.queue = []
        self.wait = BYTE_EVERY
        self.glitch = 0          # how many of the next pictures to cut short
        self.rng = rng or random.Random()

    def due(self, ran):
        """Instructions ran since last time: returns the bytes that arrive, in order."""
        out = []
        self.wait -= ran
        while self.wait <= 0:
            if not self.queue:
                pic = self.picture_fn()
                if pic is None: self.wait = GAP; break
                q = [0xFF] + list(pic)
                if self.glitch or self.rng.random() < 0.04:   # interference: part of a picture never arrives
                    self.glitch = max(0, self.glitch - 1)
                    q = q[:self.rng.randint(40, 200)]
                self.queue = q
            out.append(self.queue.pop(0))
            self.wait += BYTE_EVERY if self.queue else GAP
        return out


def picture_of(world, pos, facing):
    """The robot camera's 16 x 16 picture: row 8, column 7 is the robot, facing the top."""
    fx, fz = FACING[facing & 3]
    rx, rz = -fz, fx      # to the robot's right
    x0, y, z0 = pos
    out = []
    for row in range(16):
        for col in range(16):
            fwd, right = 8 - row, col - 7
            x, z = x0 + fx * fwd + rx * right, z0 + fz * fwd + rz * right
            world.chunk(x >> 4, z >> 4)
            out.append(block_code(world.block_name(x, y, z)))
    return out


def block_code(name):
    n = name.split(':')[-1]
    if name == 'outpost:robot': return ROBOT
    if n in ('air', 'cave_air', 'torch', 'lantern') or n.endswith('_carpet'): return AIR
    if 'water' in n: return WATER
    if n in ('coal_ore',): return COAL
    if n in ('iron_ore',): return IRON
    if n in ('copper_ore',): return COPPER
    if n in ('dirt', 'grass', 'gravel', 'sand', 'clay', 'farmland', 'mud', 'red_sand') or n.endswith('dirt'): return DIRT
    return STONE


# ===================== the test benches for Lab 7 =====================
def _fresh(source):
    p = Program(source)
    d = Devices()
    c = CPU(p, d); d.cpu = c
    return p, c, d


def _call(c, label, args):
    """Call a subroutine, and check that it keeps $sp and $s0-$s7 the way the conventions say."""
    rng = random.Random(len(args) * 7 + sum(args))
    saved = [rng.getrandbits(32) for _ in range(8)]
    for i, v in enumerate(saved): c.r[16 + i] = v
    sp = c.r[29]
    v = c.call(label, args)
    problems = []
    if c.r[29] != sp: problems.append(f'{label} did not put $sp back the way it was')
    bad = [f'$s{i}' for i in range(8) if c.r[16 + i] != saved[i]]
    if bad: problems.append(f'{label} changed {", ".join(bad)} without putting them back')
    return v, problems


def _buffer(p, c):
    if 'buffer' not in p.labels: raise CpuError('there is no label "buffer" (256 bytes, one per block)')
    return p.labels['buffer']


def bench_colour(source):
    p, c, d = _fresh(source)
    lines = []
    for code in range(8):
        v, prob = _call(c, 'colour', [code])
        lines += prob
        if v != COLOURS[code]: lines.append(f'colour({code}) gave 0x{v:06X}, not 0x{COLOURS[code]:06X}')
    return lines, 8


def bench_fill(source):
    p, c, d = _fresh(source)
    lines, n = [], 0
    for col, row, colour in ((0, 0, 0x123456), (15, 15, 0xE0744A), (7, 8, 0xF2D02C), (3, 12, 0x3F76E4), (12, 1, 0x000001)):
        d.screen = [0xABCDEF] * 4096
        _, prob = _call(c, 'fill_block', [col, row, colour]); lines += prob; n += 1
        want = [0xABCDEF] * 4096
        for y in range(4 * row, 4 * row + 4):
            for x in range(4 * col, 4 * col + 4): want[64 * y + x] = colour
        wrong = [i for i in range(4096) if d.screen[i] != want[i]]
        if wrong:
            i = wrong[0]
            lines.append(f'fill_block({col}, {row}, 0x{colour:06X}): pixel ({i % 64}, {i // 64}) is 0x{d.screen[i]:06X}, not 0x{want[i]:06X}'
                         f' ({len(wrong)} pixels wrong)')
    return lines, n


def bench_draw(source):
    p, c, d = _fresh(source)
    buf = _buffer(p, c)
    rng = random.Random(7)
    lines = []
    for t in range(2):
        codes = [rng.randrange(8) for _ in range(256)]
        for i, k in enumerate(codes): c.store(buf + i, 1, k)
        d.screen = [0xABCDEF] * 4096
        _, prob = _call(c, 'draw_picture', []); lines += prob
        wrong = [i for i in range(4096) if d.screen[i] != COLOURS[codes[(i // 64 // 4) * 16 + (i % 64) // 4]]]
        if wrong:
            i = wrong[0]
            lines.append(f'pixel ({i % 64}, {i // 64}) is 0x{d.screen[i]:06X}, but its block is code {codes[(i // 256) * 16 + (i % 64) // 4]} '
                         f'({len(wrong)} pixels wrong)')
    return lines, 2


def bench_receive(source):
    p, c, d = _fresh(source)
    buf = _buffer(p, c)
    rng = random.Random(9)
    lines, n = [], 0

    def feed(bs, done_at, say):
        nonlocal n
        for k, b in enumerate(bs):
            v, prob = _call(c, 'receive', [b]); n += 1
            for x in prob:
                if x not in lines: lines.append(x)
            want = 1 if k == done_at else 0
            if v != want:
                lines.append(f'{say}: receive gave {v} for byte {k} (0x{b:02X}), not {want}'); return False
        return True

    pic1 = [rng.randrange(8) for _ in range(256)]
    if feed([0xFF] + pic1, 256, 'a whole picture'):
        got = [c.byte(buf + i) for i in range(256)]
        if got != pic1: lines.append(f'after a whole picture, buffer byte {next(i for i in range(256) if got[i] != pic1[i])} is wrong')
    pic2 = [rng.randrange(8) for _ in range(256)]
    if feed([0xFF] + pic2[:90], -1, 'a picture cut short') and feed([0xFF] + pic2, 256, 'the picture after it'):
        got = [c.byte(buf + i) for i in range(256)]
        if got != pic2: lines.append('after a cut-short picture and a whole one, the buffer doesn\'t hold the whole one')
    return lines, n


def bench_keys(source):
    p, c, d = _fresh(source)
    lines = []
    for k in range(128):
        v, prob = _call(c, 'key_to_cmd', [k])
        for x in prob:
            if x not in lines: lines.append(x)
        if v != KEYS.get(k, 0): lines.append(f'key_to_cmd({k}{" " + repr(chr(k)) if 32 <= k < 127 else ""}) gave {v}, not {KEYS.get(k, 0)}')
    return lines, 128


def bench_send(source):
    p, c, d = _fresh(source)
    buf = _buffer(p, c)
    lines, n = [], 0
    for cmd, front, busy in ((1, STONE, 0), (1, WATER, 0), (3, WATER, 0), (5, COAL, 3000), (2, WATER, 5000), (1, AIR, 4000), (4, STONE, 0)):
        for i in range(256): c.store(buf + i, 1, AIR)
        c.store(buf + 7 * 16 + 7, 1, front)
        d.sent = []; d.sent_busy = 0
        d.tx_busy_until = c.count + busy
        _, prob = _call(c, 'send', [cmd]); n += 1
        for x in prob:
            if x not in lines: lines.append(x)
        want = [] if cmd == 1 and front == WATER else [cmd]
        got = [b for _, b in d.sent]
        say = f'send({cmd}) with {["air", "stone", "dirt", "coal", "iron", "copper", "water"][front]} in front' + (' and the radio busy' if busy else '')
        if d.sent_busy: lines.append(f'{say}: it wrote TXDATA while the radio was still busy, so the byte was lost')
        elif got != want: lines.append(f'{say}: sent {got or "nothing"}, not {want or "nothing"}')
    return lines, n


def bench_robot(source):
    """main, against a pretend robot: four pictures (the second cut short), and keys pressed while it runs."""
    p, c, d = _fresh(source)
    rng = random.Random(11)
    pics = []
    for k in range(4):
        q = [rng.choice((AIR, STONE, DIRT, COAL, IRON, COPPER)) for _ in range(256)]
        q[8 * 16 + 7] = ROBOT
        q[7 * 16 + 7] = WATER if k == 2 else STONE
        pics.append(q)
    events = []          # (instruction count, kind, value)
    t = 5000
    for k, q in enumerate(pics):
        stream = [0xFF] + q
        if k == 1: stream = stream[:120]
        for b in stream: events.append((t, 'byte', b)); t += BYTE_EVERY
        t += GAP - BYTE_EVERY
    end = t
    keys = [(700000, 'w'), (750000, 'x'), (1000000, 'a'), (2050000, 'w'), (2100000, ' '), (2900000, 'd')]
    events += [(w, 'key', ord(k)) for w, k in keys]
    checks = [(690000, 0, 'the first picture'), (1300000, 0, 'the first picture still, after the second was cut short'),
              (2040000, 2, 'the third picture'), (end, 3, 'the last picture')]
    events += [(w, 'check', (k, say)) for w, k, say in checks]
    events.sort(key=lambda e: (e[0], e[1] != 'byte'))
    lines, n = [], 0
    c.reset()
    for when, kind, v in events:
        while c.count < when and not c.halted:
            c.run(when - c.count)
        if c.halted:
            lines.append('main stopped: it should keep checking the radio and the keyboard forever'); break
        if kind == 'byte': d.receive(v)
        elif kind == 'key': d.press(v)
        else:
            k, say = v; n += 1
            want = [COLOURS[pics[k][(i // 256) * 16 + (i % 64) // 4]] for i in range(4096)]
            wrong = sum(1 for i in range(4096) if d.screen[i] != want[i])
            if wrong: lines.append(f'the screen should show {say}, but {wrong} of its 4096 pixels are wrong')
    got = [b for _, b in d.sent]
    n += 1
    if got != [1, 3, 5, 4]:
        lines.append(f'pressing w, x, a, then w with water in front, space and d should send 1, 3, 5, 4; it sent {", ".join(map(str, got)) or "nothing"}')
    if d.overruns: lines.append(f'{d.overruns} byte{"s" if d.overruns > 1 else ""} from the robot arrived before the one before was read, and were lost')
    if d.sent_busy: lines.append('it wrote TXDATA while the radio was still busy')
    return lines, n


def run_bench7(name, source):
    """Returns (passed, lines)."""
    label, fn = BENCHES7[name]
    try:
        p = Program(source)
        if label not in p.labels: return False, [f'There is no label "{label}" in the program.']
        lines, n = fn(source)
    except AsmError as e: return False, [f'The program doesn\'t assemble: {e}']
    except CpuError as e: return False, [f'The program stopped with an error: {e}']
    head = f'Passed all {n} checks.' if not lines else f'Failed: {len(lines)} problem{"s" if len(lines) > 1 else ""}.'
    return not lines, [head] + lines[:8]


BENCHES7 = {'lab7_colour': ('colour', bench_colour), 'lab7_fill': ('fill_block', bench_fill), 'lab7_draw': ('draw_picture', bench_draw),
            'lab7_receive': ('receive', bench_receive), 'lab7_keys': ('key_to_cmd', bench_keys), 'lab7_send': ('send', bench_send),
            'lab7_robot': ('main', bench_robot)}


# ===================== in the world =====================
def setup_computer(api, board, tx, ctx):
    room = api._host.room
    note, ask = ctx['note'], ctx['ask']
    live = {}            # computer key -> {'cpu', 'dev', 'tx', 'error', 'watch': set of player ids, 'sent': n handled}
    SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    k_ = lambda p: f'{p[0]},{p[1]},{p[2]}'
    unk = lambda k: tuple(int(v) for v in k.split(','))

    def D():
        d = api.data
        d.setdefault('computers', {}); d.setdefault('radios', {})
        d.setdefault('robot', {'pos': None, 'link': random.randint(10, 99), 'broken': False, 'coal': 0, 'iron': 0, 'copper': 0})
        return d

    # ----- blocks -----
    def pic(draw, pal):
        t = tx.Grid('k'); t.frame('F', 0); t.frame('f', 1); t.rect(2, 2, 13, 13, 'k'); draw(t)
        return t.tex({'f': '#9aa0a8', 'F': '#6c727b', 'k': '#2b2f37', **pal})

    def use_computer(x, y, z, w):
        p = api.actor()
        if p is not None: open_window(p, (x, y, z))
        return True
    api.blocks.define('computer', display='Computer (MIPS)', hardness=1.0, on_use=use_computer,
                      texture={'top': pic(lambda t: (t.rect(4, 4, 11, 9, 'g'), t.rect(5, 11, 10, 11, 's')), {'g': '#5fe08a', 's': '#cfd3d8'}),
                               'side': tx.machine_side('CPU', '#5fe08a'), 'bottom': tx.plate_bottom()})
    api.blocks.define('screen', display='Screen (64 x 64)', hardness=0.8, on_use=lambda x, y, z, w: use_screen(x, y, z),
                      texture={'top': pic(lambda t: t.rect(3, 3, 12, 12, 'b'), {'b': '#1d2b4a'}), 'side': pic(lambda t: t.rect(3, 3, 12, 12, 'b'), {'b': '#1d2b4a'})})
    api.blocks.define('keyboard', display='Keyboard', hardness=0.5, shape='plate', height=2, on_use=lambda x, y, z, w: use_screen(x, y, z),
                      texture={'top': pic(lambda t: [t.rect(3 + 2 * i, 4 + 3 * j, 3 + 2 * i, 5 + 3 * j, 's') for i in range(5) for j in range(3)], {'s': '#cfd3d8'}),
                               'side': '#2b2f37'})

    def use_radio(x, y, z, w):
        p = api.actor()
        if p is None: return True
        key = k_((x, y, z))
        cur = D()['radios'].get(key, 0)
        def done(v, b):
            try: n = max(0, min(255, int(str(v.get('link', '0')).strip(), 0)))
            except ValueError: api.chat('A link address is a number from 0 to 255.', to=p); return
            D()['radios'][key] = n
            api.chat(f'The radio\'s link address is now {n}.' + (' It can hear the robot.' if n == D()['robot']['link'] else ''), to=p)
        ask(p, {'title': 'Radio', 'text': 'Two radios with the same link address can talk to each other.',
                'fields': [{'name': 'link', 'label': 'Link address', 'value': str(cur), 'type': 'number'}], 'buttons': ['Save', 'Cancel']}, done)
        return True
    api.blocks.define('radio', display='Radio', hardness=0.8, on_use=use_radio,
                      texture={'top': pic(lambda t: (t.rect(7, 2, 8, 9, 's'), t.rect(4, 10, 11, 13, 'g')), {'s': '#cfd3d8', 'g': '#5b616b'}),
                               'side': tx.machine_side('RAD', '#ffe27a'), 'bottom': tx.plate_bottom()})
    api.blocks.define('bus', display='Bus cable', hardness=0.1, shape='wire', group='bus', texture='#6b6f78')

    def use_robot(x, y, z, w):
        p = api.actor(); r = D()['robot']
        if r['broken']:
            r['broken'] = False
            api.chat('You dry the robot off and reset it. It is working again.', to=p)
        elif p is not None:
            api.chat(f'The mining robot. Its radio\'s link address is {r["link"]}. Mined so far: {r["coal"]} coal, {r["iron"]} iron, {r["copper"]} copper.', to=p)
        return True
    body = '#e0b92c'
    api.blocks.define('robot', display='Mining robot', hardness=2.0, facing=True, shape='model', on_use=use_robot,
                      texture={'top': '#f2d02c', 'side': body, 'body': body, 'dark': '#2b2f37', 'eye': '#9fd3ff'},
                      parts=[{'box': [2, 0, 2, 14, 3, 14], 'tex': 'dark'},
                             {'box': [3, 3, 3, 13, 11, 13], 'tex': 'body'},
                             {'box': [5, 11, 5, 11, 15, 11], 'tex': 'body'},
                             {'box': [6, 12, 4, 10, 14, 5], 'tex': 'eye'}])

    # ----- the robot -----
    moving = {'on': False}

    @api.on('block_change')
    def robot_moved(e):
        if moving['on']: return
        r = D()['robot']
        if e['to'] == 'outpost:robot':
            r['pos'] = [e['x'], e['y'], e['z']]
        elif e['from'] == 'outpost:robot' and r['pos'] == [e['x'], e['y'], e['z']]:
            r['pos'] = None
        if e['to'] in ('outpost:computer',) or e['from'] in ('outpost:computer',):
            k = k_((e['x'], e['y'], e['z']))
            if e['from'] == 'outpost:computer': live.pop(k, None); D()['computers'].pop(k, None)

    def robot_facing():
        r = D()['robot']
        return room.world.get_meta(*r['pos']) & 3 if r['pos'] else 0

    def robot_picture():
        r = D()['robot']
        if not r['pos'] or r['broken'] or api.world.get_block(*r['pos']) != 'outpost:robot': return None
        return picture_of(room.world, tuple(r['pos']), robot_facing())

    def robot_do(cmd):
        r = D()['robot']; w = api.world
        if not r['pos'] or r['broken'] or w.get_block(*r['pos']) != 'outpost:robot': return
        x, y, z = r['pos']; f = w.get_meta(x, y, z) & 3
        fx, fz = FACING[f]
        moving['on'] = True
        try:
            if cmd in (1, 2):
                s = 1 if cmd == 1 else -1
                to = (x + s * fx, y, z + s * fz)
                code = block_code(w.get_block(*to))
                if code in (AIR, WATER):
                    w.set_block(x, y, z, 'air')
                    w.set_block(*to, 'outpost:robot', f)
                    r['pos'] = list(to)
                    if code == WATER:
                        r['broken'] = True
                        note('The mining robot drove into water and shorted out. Someone has to go and reset it (right-click it).')
            elif cmd in (3, 4):
                w.set_meta(x, y, z, (f + (3 if cmd == 3 else 1)) % 4)
            elif cmd == 5:
                to = (x + fx, y, z + fz)
                name = w.get_block(*to)
                code = block_code(name)
                if code not in (AIR, WATER, ROBOT) and name != 'bedrock':
                    w.set_block(*to, 'air')
                    for ore, k in (('coal', COAL), ('iron', IRON), ('copper', COPPER)):
                        if code == k: r[ore] += 1
        finally:
            moving['on'] = False

    # ----- the bus -----
    def bus_devices(pos):
        """What's on the computer's bus: {'screen', 'keyboard', 'radio' (its position)}."""
        w = room.world
        seen, todo, found = {pos}, [pos], {}
        while todo and len(seen) < 400:
            p = todo.pop()
            for d in SIX:
                q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if q in seen: continue
                seen.add(q)
                n = w.block_name(*q)
                if n == 'outpost:bus': todo.append(q)
                elif n == 'outpost:screen': found.setdefault('screen', q)
                elif n == 'outpost:keyboard': found.setdefault('keyboard', q)
                elif n == 'outpost:radio': found.setdefault('radio', q)
        return found

    # ----- running programs -----
    def comp(key):
        c = live.get(key)
        if c is None:
            c = live[key] = {'cpu': None, 'dev': Devices(), 'tx': Transmitter(robot_picture), 'error': '', 'watch': set(), 'sent': 0, 'bus': {}, 'bus_t': -999}
            saved = D()['computers'].get(key)
            if saved and saved.get('running') and saved.get('source'): load(key, saved['source'], quiet=True)
        return c

    def load(key, source, quiet=False):
        c = comp(key) if key in live else None
        c = live.get(key) or comp(key)
        D()['computers'][key] = {'source': source[:200000], 'running': False}
        c['error'] = ''; c['cpu'] = None
        dev = Devices(); c['dev'] = dev; c['sent'] = 0
        try:
            p = Program(source)
            cpu = CPU(p, dev); dev.cpu = cpu
            if 'main' not in p.labels: c['error'] = 'There is no label "main": the computer starts there.'; return
            c['cpu'] = cpu
            D()['computers'][key]['running'] = True
        except AsmError as e:
            c['error'] = f'It doesn\'t assemble. {e}'

    def stop(key, why=''):
        c = live.get(key)
        if c and c['cpu']: c['cpu'] = None
        if key in D()['computers']: D()['computers'][key]['running'] = False
        if c and why: c['error'] = why

    def tick(b):
        t = room.world.tick_count
        for key in list(D()['computers']):
            c = comp(key)
            if t - c['bus_t'] >= 20:
                c['bus'] = bus_devices(unk(key)); c['bus_t'] = t
                if room.world.block_name(*unk(key)) != 'outpost:computer':
                    live.pop(key, None); D()['computers'].pop(key, None); continue
            dev, cpu = c['dev'], c['cpu']
            dev.has_screen, dev.has_keyboard = 'screen' in c['bus'], 'keyboard' in c['bus']
            radio = c['bus'].get('radio')
            dev.has_radio = radio is not None
            linked = radio is not None and D()['radios'].get(k_(radio), 0) == D()['robot']['link']
            if cpu and not cpu.halted:
                left = INSTR_PER_TICK
                try:
                    while left > 0:
                        ran = cpu.run(min(left, BYTE_EVERY))
                        left -= max(ran, 1)
                        for byte in c['tx'].due(max(ran, 1)):
                            if linked: dev.receive(byte)
                        if cpu.halted: break
                    if cpu.halted: stop(key, 'The program ended (syscall 10). The computer is stopped.')
                except CpuError as e:
                    line = cpu.where()
                    stop(key, f'The program stopped with an error{f" at line {line}" if line else ""}: {e}')
                new, c['sent'] = dev.sent[c['sent']:], len(dev.sent)
                for _, byte in new:
                    if linked: robot_do(byte)
                del dev.sent[:-50]; c['sent'] = min(c['sent'], len(dev.sent))
            if c['watch'] and t % 4 == 0: push(key, c)

    board.devices.append(tick)

    def state_of(key, c):
        cpu = c['cpu']
        return {'running': bool(cpu and not cpu.halted), 'error': c['error'], 'out': ''.join(cpu.out)[-2000:] if cpu else '',
                'bus': sorted(c['bus']), 'linked': bool(c['bus'].get('radio') and D()['radios'].get(k_(c['bus']['radio']), 0) == D()['robot']['link'])}

    def push(key, c, force=False):
        dev = c['dev']
        msg = {'pos': key, **state_of(key, c)}
        if (dev.screen_dirty or force) and 'screen' in c['bus']:
            msg['screen'] = base64.b64encode(dev.rgb()).decode('ascii'); dev.screen_dirty = False
        for pid in list(c['watch']):
            if pid in room.players: api.net.send('pc', msg, to=pid)
            else: c['watch'].discard(pid)

    def open_window(player, pos):
        key = k_(pos)
        D()['computers'].setdefault(key, {'source': '', 'running': False})
        c = comp(key)
        c['bus'] = bus_devices(pos); c['bus_t'] = room.world.tick_count
        c['watch'].add(player.id)
        api.net.send('pcOpen', {'pos': key, 'source': D()['computers'][key].get('source', ''), 'benches': list(BENCHES7)}, to=player)
        push(key, c, force=True)

    def use_screen(x, y, z):
        """Right-clicking the screen or keyboard opens the computer they're on."""
        w = room.world
        seen, todo = {(x, y, z)}, [(x, y, z)]
        while todo and len(seen) < 400:
            p = todo.pop()
            for d in SIX:
                q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if q in seen: continue
                seen.add(q); n = w.block_name(*q)
                if n == 'outpost:computer':
                    pl = api.actor()
                    if pl is not None: open_window(pl, q)
                    return True
                if n == 'outpost:bus': todo.append(q)
        pl = api.actor()
        if pl is not None: api.chat('This isn\'t on a computer\'s bus.', to=pl)
        return True

    def key_of(data):
        k = str((data or {}).get('pos', ''))
        return k if k in D()['computers'] else None

    @api.net.on('pcLoad')
    def pc_load(data, player):
        key = key_of(data)
        if key is None: return
        load(key, str(data.get('source', '')))
        push(key, live[key], force=True)

    @api.net.on('pcStop')
    def pc_stop(data, player):
        key = key_of(data)
        if key is None: return
        stop(key, 'Stopped.')
        push(key, comp(key), force=True)

    @api.net.on('pcKey')
    def pc_key(data, player):
        key = key_of(data)
        if key is None: return
        c = comp(key)
        if 'keyboard' in c['bus']:
            try: c['dev'].press(int(data.get('key')) & 0x7F)
            except (TypeError, ValueError): pass

    @api.net.on('pcClose')
    def pc_close(data, player):
        key = key_of(data)
        if key and key in live: live[key]['watch'].discard(player.id)

    @api.net.on('pcTest')
    def pc_test(data, player):
        key = key_of(data)
        name = str((data or {}).get('bench', ''))
        if key is None or name not in BENCHES7: return
        source = str(data.get('source', '')) or D()['computers'][key].get('source', '')
        ok, lines = run_bench7(name, source)
        api.data.setdefault('benchResults7', {})[name] = {'ok': ok, 'tick': room.world.tick_count, 'by': player.name}
        api.net.send('pcTest', {'pos': key, 'bench': name, 'ok': ok, 'lines': lines}, to=player)

    def status_lines():
        r = D()['robot']
        if not r['pos']: return []
        return [f'Mining robot: link address {r["link"]}' + (' · in the water, needs a reset' if r['broken'] else '')
                + f' · mined {r["coal"]} coal, {r["iron"]} iron, {r["copper"]} copper']

    def glitch():
        for c in live.values(): c['tx'].glitch = 1

    def fix():
        D()['robot']['broken'] = False

    return {'status': status_lines, 'glitch': glitch, 'fix_robot': fix}
