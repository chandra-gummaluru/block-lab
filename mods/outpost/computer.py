"""The computer from the cockpit, what plugs into it, and the mining robot (Lab 7).

Right-clicking the computer opens a small shell. Its screen and keyboard touch it (or join it by bus cable).
Everything else plugs into a serial bus: a row of blocks that starts against the computer and makes one long chip,
with a socket on each block for the device that touches it (or that bus cable joins to it). The computer knows a
device by its socket's number, counting from 0 at the computer: `dev` lists them, and `dev -# 1 run` tells number 1
to run. The disk drive, the Fabricator (fabricator.py), a chip tester (circuits mod) and a radio plug in.

The computer runs MIPS (mips.py), about INSTR_PER_TICK instructions every game tick. A program is written in the
shell's editor and lives on a disk; every disk with a name is an item of its own.

Memory-mapped I/O (the addresses in Lab 7's book):
    RXREADY 0xFFFF0000  RXDATA 0xFFFF0004  TXREADY 0xFFFF0008  TXDATA 0xFFFF000C
    KBREADY 0xFFFF0010  KBDATA 0xFFFF0014  SCREEN 0xFFFF8000 (64 x 64 words, 0x00RRGGBB, row by row)

The robot sits in the mine. When the computer's radio has the robot's link address, the robot sends a picture of
the 16 x 16 blocks around it (0xFF, then 256 block codes) every few seconds, one byte every BYTE_EVERY
instructions, and follows the one-byte commands it's sent: 1 forward, 2 back, 3 turn left, 4 turn right, 5 dig.
"""

import base64
import re
import random
from mips import Program, CPU, AsmError, CpuError
from blocklab import kit
import appliances

INSTR_PER_TICK = 10000
BYTE_EVERY = 2500  # instructions between bytes from the robot
GAP = 200000  # instructions between the end of one picture and the start of the next
TX_BUSY = 1000  # instructions the radio takes to send a byte
DISK_NAME = re.compile(r'^[a-zA-Z0-9_-]{1,16}$')
MAX_SOCKETS = 16
RX = 0xFFFF0000
RXD = 0xFFFF0004
TXR = 0xFFFF0008
TXD = 0xFFFF000C
KB = 0xFFFF0010
KBD = 0xFFFF0014
SCREEN, SCREEN_END = 0xFFFF8000, 0xFFFF8000 + 64 * 64 * 4
COLOURS = [0x101018, 0x808080, 0x866043, 0x262626, 0xD8AF93, 0xE0744A, 0x3F76E4, 0xF2D02C]
AIR, STONE, DIRT, COAL, IRON, COPPER, WATER, ROBOT = range(8)
KEYS = {ord('w'): 1, ord('s'): 2, ord('a'): 3, ord('d'): 4, ord(' '): 5}
FACING = ((0, -1), (1, 0), (0, 1), (-1, 0))  # meta & 3: north, east, south, west


class Devices:
    """What the CPU sees at 0xFFFF0000 and up. The same class runs the real computer and the test benches."""

    def __init__(self):
        self.cpu = None
        self.rx_ready, self.rx_data = 0, 0
        self.kb_ready, self.kb_data = 0, 0
        self.keys = []  # keys waiting to be typed
        self.tx_busy_until = 0
        self.sent = []  # (instruction count, byte) the program sent
        self.sent_busy = 0  # bytes written while the radio was still busy (lost)
        self.screen = [0] * 4096
        self.screen_dirty = True
        self.overruns = 0  # bytes from the robot that replaced one nobody had read
        self.has_keyboard = self.has_radio = True

    def now(self):
        return self.cpu.count if self.cpu else 0

    def receive(self, byte):
        if self.rx_ready:
            self.overruns += 1
        self.rx_ready, self.rx_data = 1, byte & 0xFF

    def press(self, key):
        if len(self.keys) < 8:
            self.keys.append(key & 0xFF)
        self._next_key()

    def _next_key(self):
        if not self.kb_ready and self.keys:
            self.kb_ready, self.kb_data = 1, self.keys.pop(0)

    def read(self, addr):
        if addr == RX:
            return self.rx_ready if self.has_radio else 0
        if addr == RXD:
            self.rx_ready = 0
            return self.rx_data if self.has_radio else 0
        if addr == TXR:
            return int(self.has_radio and self.now() >= self.tx_busy_until)
        if addr == KB:
            self._next_key()
            return self.kb_ready if self.has_keyboard else 0
        if addr == KBD:
            v = self.kb_data
            self.kb_ready = 0
            self._next_key()
            return v if self.has_keyboard else 0
        if SCREEN <= addr < SCREEN_END:
            return self.screen[(addr - SCREEN) >> 2]
        if addr in (TXD,):
            return 0
        raise CpuError(f'nothing to read at address 0x{addr:08X}')

    def write(self, addr, v, size=4):
        if SCREEN <= addr < SCREEN_END:
            i = (addr - SCREEN) >> 2
            if size == 4:
                self.screen[i] = v & 0xFFFFFF
            else:
                sh = 8 * (addr & 3)
                m = ((1 << (8 * size)) - 1) << sh
                self.screen[i] = ((self.screen[i] & ~m) | (v << sh)) & 0xFFFFFF
            self.screen_dirty = True
            return
        if addr == TXD:
            if not self.has_radio:
                return
            if self.now() < self.tx_busy_until:
                self.sent_busy += 1
                return
            self.sent.append((self.now(), v & 0xFF))
            self.tx_busy_until = self.now() + TX_BUSY
            return
        if addr in (RX, RXD, TXR, KB, KBD):
            raise CpuError(f'address 0x{addr:08X} can only be read')
        raise CpuError(f'nothing to write at address 0x{addr:08X}')

    def rgb(self):
        out = bytearray(4096 * 3)
        for i, c in enumerate(self.screen):
            out[3 * i] = c >> 16 & 255
            out[3 * i + 1] = c >> 8 & 255
            out[3 * i + 2] = c & 255
        return bytes(out)


class Transmitter:
    """The robot's side of the radio: a stream of pictures, one byte every BYTE_EVERY instructions."""

    def __init__(self, picture_fn, rng=None):
        self.picture_fn = picture_fn
        self.queue = []
        self.wait = BYTE_EVERY
        self.glitch = 0  # how many of the next pictures to cut short
        self.rng = rng or random.Random()

    def due(self, ran):
        """Instructions ran since last time: returns the bytes that arrive, in order."""
        out = []
        self.wait -= ran
        while self.wait <= 0:
            if not self.queue:
                pic = self.picture_fn()
                if pic is None:
                    self.wait = GAP
                    break
                q = [0xFF] + list(pic)
                if self.glitch or self.rng.random() < 0.04:  # interference: part of a picture never arrives
                    self.glitch = max(0, self.glitch - 1)
                    q = q[: self.rng.randint(40, 200)]
                self.queue = q
            out.append(self.queue.pop(0))
            self.wait += BYTE_EVERY if self.queue else GAP
        return out


def picture_of(world, pos, facing):
    """The robot camera's 16 x 16 picture: row 8, column 7 is the robot, facing the top."""
    fx, fz = FACING[facing & 3]
    rx, rz = -fz, fx  # to the robot's right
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
    if name == 'outpost:robot':
        return ROBOT
    if n in ('air', 'cave_air', 'torch', 'lantern') or n.endswith('_carpet'):
        return AIR
    if 'water' in n:
        return WATER
    if n in ('coal_ore',):
        return COAL
    if n in ('iron_ore',):
        return IRON
    if n in ('copper_ore',):
        return COPPER
    if n in ('dirt', 'grass', 'gravel', 'sand', 'clay', 'farmland', 'mud', 'red_sand') or n.endswith('dirt'):
        return DIRT
    return STONE


# ===================== the test benches for Lab 7 =====================
def _fresh(source):
    p = Program(source)
    d = Devices()
    c = CPU(p, d)
    d.cpu = c
    return p, c, d


def _call(c, label, args):
    """Call a subroutine, and check that it keeps $sp and $s0-$s7 the way the conventions say."""
    rng = random.Random(len(args) * 7 + sum(args))
    saved = [rng.getrandbits(32) for _ in range(8)]
    for i, v in enumerate(saved):
        c.r[16 + i] = v
    sp = c.r[29]
    v = c.call(label, args)
    problems = []
    if c.r[29] != sp:
        problems.append(f'{label} did not put $sp back the way it was')
    bad = [f'$s{i}' for i in range(8) if c.r[16 + i] != saved[i]]
    if bad:
        problems.append(f'{label} changed {", ".join(bad)} without putting them back')
    return v, problems


def _buffer(p, c):
    if 'buffer' not in p.labels:
        raise CpuError('there is no label "buffer" (256 bytes, one per block)')
    return p.labels['buffer']


def bench_colour(source):
    p, c, d = _fresh(source)
    lines = []
    for code in range(8):
        v, prob = _call(c, 'colour', [code])
        lines += prob
        if v != COLOURS[code]:
            lines.append(f'colour({code}) gave 0x{v:06X}, not 0x{COLOURS[code]:06X}')
    return lines, 8


def bench_fill(source):
    p, c, d = _fresh(source)
    lines, n = [], 0
    for col, row, colour in (
        (0, 0, 0x123456),
        (15, 15, 0xE0744A),
        (7, 8, 0xF2D02C),
        (3, 12, 0x3F76E4),
        (12, 1, 0x000001),
    ):
        d.screen = [0xABCDEF] * 4096
        _, prob = _call(c, 'fill_block', [col, row, colour])
        lines += prob
        n += 1
        want = [0xABCDEF] * 4096
        for y in range(4 * row, 4 * row + 4):
            for x in range(4 * col, 4 * col + 4):
                want[64 * y + x] = colour
        wrong = [i for i in range(4096) if d.screen[i] != want[i]]
        if wrong:
            i = wrong[0]
            lines.append(
                f'fill_block({col}, {row}, 0x{colour:06X}): pixel ({i % 64}, {i // 64}) is 0x{d.screen[i]:06X}, not 0x{want[i]:06X}'
                f' ({len(wrong)} pixels wrong)'
            )
    return lines, n


def bench_draw(source):
    p, c, d = _fresh(source)
    buf = _buffer(p, c)
    rng = random.Random(7)
    lines = []
    for t in range(2):
        codes = [rng.randrange(8) for _ in range(256)]
        for i, k in enumerate(codes):
            c.store(buf + i, 1, k)
        d.screen = [0xABCDEF] * 4096
        _, prob = _call(c, 'draw_picture', [])
        lines += prob
        wrong = [i for i in range(4096) if d.screen[i] != COLOURS[codes[(i // 64 // 4) * 16 + (i % 64) // 4]]]
        if wrong:
            i = wrong[0]
            lines.append(
                f'pixel ({i % 64}, {i // 64}) is 0x{d.screen[i]:06X}, but its block is code {codes[(i // 256) * 16 + (i % 64) // 4]} '
                f'({len(wrong)} pixels wrong)'
            )
    return lines, 2


def bench_receive(source):
    p, c, d = _fresh(source)
    buf = _buffer(p, c)
    rng = random.Random(9)
    lines, n = [], 0

    def feed(bs, done_at, say):
        nonlocal n
        for k, b in enumerate(bs):
            v, prob = _call(c, 'receive', [b])
            n += 1
            for x in prob:
                if x not in lines:
                    lines.append(x)
            want = 1 if k == done_at else 0
            if v != want:
                lines.append(f'{say}: receive gave {v} for byte {k} (0x{b:02X}), not {want}')
                return False
        return True

    pic1 = [rng.randrange(8) for _ in range(256)]
    if feed([0xFF] + pic1, 256, 'a whole picture'):
        got = [c.byte(buf + i) for i in range(256)]
        if got != pic1:
            lines.append(
                f'after a whole picture, buffer byte {next(i for i in range(256) if got[i] != pic1[i])} is wrong'
            )
    pic2 = [rng.randrange(8) for _ in range(256)]
    if feed([0xFF] + pic2[:90], -1, 'a picture cut short') and feed([0xFF] + pic2, 256, 'the picture after it'):
        got = [c.byte(buf + i) for i in range(256)]
        if got != pic2:
            lines.append('after a cut-short picture and a whole one, the buffer doesn\'t hold the whole one')
    return lines, n


def bench_keys(source):
    p, c, d = _fresh(source)
    lines = []
    for k in range(128):
        v, prob = _call(c, 'key_to_cmd', [k])
        for x in prob:
            if x not in lines:
                lines.append(x)
        if v != KEYS.get(k, 0):
            lines.append(f'key_to_cmd({k}{" " + repr(chr(k)) if 32 <= k < 127 else ""}) gave {v}, not {KEYS.get(k, 0)}')
    return lines, 128


def bench_send(source):
    p, c, d = _fresh(source)
    buf = _buffer(p, c)
    lines, n = [], 0
    for cmd, front, busy in (
        (1, STONE, 0),
        (1, WATER, 0),
        (3, WATER, 0),
        (5, COAL, 3000),
        (2, WATER, 5000),
        (1, AIR, 4000),
        (4, STONE, 0),
    ):
        for i in range(256):
            c.store(buf + i, 1, AIR)
        c.store(buf + 7 * 16 + 7, 1, front)
        d.sent = []
        d.sent_busy = 0
        d.tx_busy_until = c.count + busy
        _, prob = _call(c, 'send', [cmd])
        n += 1
        for x in prob:
            if x not in lines:
                lines.append(x)
        want = [] if cmd == 1 and front == WATER else [cmd]
        got = [b for _, b in d.sent]
        say = f'send({cmd}) with {["air", "stone", "dirt", "coal", "iron", "copper", "water"][front]} in front' + (
            ' and the radio busy' if busy else ''
        )
        if d.sent_busy:
            lines.append(f'{say}: it wrote TXDATA while the radio was still busy, so the byte was lost')
        elif got != want:
            lines.append(f'{say}: sent {got or "nothing"}, not {want or "nothing"}')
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
    events = []  # (instruction count, kind, value)
    t = 5000
    for k, q in enumerate(pics):
        stream = [0xFF] + q
        if k == 1:
            stream = stream[:120]
        for b in stream:
            events.append((t, 'byte', b))
            t += BYTE_EVERY
        t += GAP - BYTE_EVERY
    end = t
    keys = [(700000, 'w'), (750000, 'x'), (1000000, 'a'), (2050000, 'w'), (2100000, ' '), (2900000, 'd')]
    events += [(w, 'key', ord(k)) for w, k in keys]
    checks = [
        (690000, 0, 'the first picture'),
        (1300000, 0, 'the first picture still, after the second was cut short'),
        (2040000, 2, 'the third picture'),
        (end, 3, 'the last picture'),
    ]
    events += [(w, 'check', (k, say)) for w, k, say in checks]
    events.sort(key=lambda e: (e[0], e[1] != 'byte'))
    lines, n = [], 0
    c.reset()
    for when, kind, v in events:
        while c.count < when and not c.halted:
            c.run(when - c.count)
        if c.halted:
            lines.append('main stopped: it should keep checking the radio and the keyboard forever')
            break
        if kind == 'byte':
            d.receive(v)
        elif kind == 'key':
            d.press(v)
        else:
            k, say = v
            n += 1
            want = [COLOURS[pics[k][(i // 256) * 16 + (i % 64) // 4]] for i in range(4096)]
            wrong = sum(1 for i in range(4096) if d.screen[i] != want[i])
            if wrong:
                lines.append(f'the screen should show {say}, but {wrong} of its 4096 pixels are wrong')
    got = [b for _, b in d.sent]
    n += 1
    if got != [1, 3, 5, 4]:
        lines.append(
            f'pressing w, x, a, then w with water in front, space and d should send 1, 3, 5, 4; it sent {", ".join(map(str, got)) or "nothing"}'
        )
    if d.overruns:
        lines.append(
            f'{d.overruns} byte{"s" if d.overruns > 1 else ""} from the robot arrived before the one before was read, and were lost'
        )
    if d.sent_busy:
        lines.append('it wrote TXDATA while the radio was still busy')
    return lines, n


def run_bench7(name, source):
    """Returns (passed, lines)."""
    label, fn = BENCHES7[name]
    try:
        p = Program(source)
        if label not in p.labels:
            return False, [f'There is no label "{label}" in the program.']
        lines, n = fn(source)
    except AsmError as e:
        return False, [f'The program doesn\'t assemble: {e}']
    except CpuError as e:
        return False, [f'The program stopped with an error: {e}']
    head = f'Passed all {n} checks.' if not lines else f'Failed: {len(lines)} problem{"s" if len(lines) > 1 else ""}.'
    return not lines, [head] + lines[:8]


BENCHES7 = {
    'lab7_colour': ('colour', bench_colour),
    'lab7_fill': ('fill_block', bench_fill),
    'lab7_draw': ('draw_picture', bench_draw),
    'lab7_receive': ('receive', bench_receive),
    'lab7_keys': ('key_to_cmd', bench_keys),
    'lab7_send': ('send', bench_send),
    'lab7_robot': ('main', bench_robot),
}


# ===================== in the world =====================
def setup_computer(api, board, tx, ctx):
    room = api._host.room
    note, fab = ctx['note'], ctx['fab']
    ask = fab['ask']
    # computer key -> {'cpu', 'dev', 'tx', 'log': [[text, kind]], 'watch': set of player ids, 'sent': n handled}
    live = {}
    SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    k_ = lambda p: f'{p[0]},{p[1]},{p[2]}'
    unk = lambda k: tuple(int(v) for v in k.split(','))

    def D():
        d = api.data
        # a disk's name -> the program on it
        d.setdefault('computers', {})
        d.setdefault('radios', {})
        d.setdefault('programs', {})
        d.setdefault(
            'robot', {'pos': None, 'link': random.randint(10, 99), 'broken': False, 'coal': 0, 'iron': 0, 'copper': 0}
        )
        return d

    # ----- blocks -----
    def use_computer(x, y, z, w):
        p = api.actor()
        if p is not None:
            open_window(p, (x, y, z))
        return True

    api.blocks.define(
        'computer',
        pliers=True,
        display='Computer (MIPS)',
        hardness=1.0,
        on_use=use_computer,
        shape='model',
        solid=True,
        facing=True,
        **appliances.computer(),
    )
    api.blocks.define(
        'screen',
        pliers=True,
        display='Screen (64 x 64)',
        hardness=0.8,
        on_use=lambda x, y, z, w: use_screen(x, y, z),
        shape='model',
        solid=True,
        facing=True,
        **appliances.screen(),
    )
    api.blocks.define(
        'keyboard',
        pliers=True,
        display='Keyboard',
        hardness=0.5,
        on_use=lambda x, y, z, w: use_screen(x, y, z),
        shape='model',
        facing=True,
        **appliances.keyboard(),
    )

    def use_radio(x, y, z, w):
        p = api.actor()
        if p is None:
            return True
        key = k_((x, y, z))
        cur = D()['radios'].get(key, 0)

        def done(v, b):
            try:
                n = max(0, min(255, int(str(v.get('link', '0')).strip(), 0)))
            except ValueError:
                api.chat('A link address is a number from 0 to 255.', to=p)
                return
            D()['radios'][key] = n
            api.chat(
                f'The radio\'s link address is now {n}.'
                + (' It can hear the robot.' if n == D()['robot']['link'] else ''),
                to=p,
            )

        ask(
            p,
            {
                'title': 'Radio',
                'text': 'Two radios with the same link address can talk to each other.',
                'fields': [
                    {'name': 'link', 'label': 'Link address', 'value': str(cur), 'type': 'number', 'min': 0, 'max': 255}
                ],
                'buttons': ['Save', 'Cancel'],
            },
            done,
        )
        return True

    api.blocks.define(
        'radio',
        pliers=True,
        display='Radio',
        hardness=0.8,
        on_use=use_radio,
        shape='model',
        solid=True,
        facing=True,
        **appliances.radio(),
    )
    api.blocks.define('bus', display='Bus cable', hardness=0.1, shape='wire', group='bus', texture=kit.ribbon())

    for on in (False, True):
        api.blocks.define(
            'serial_bus_on' if on else 'serial_bus',
            pliers=True,
            display='Serial bus',
            hardness=0.5,
            shape='model',
            solid=True,
            facing=True,
            connects=['front', 'back'],
            group='bus',
            drops='serial_bus' if on else None,
            **appliances.serial_bus(on),
        )
        api.blocks.define(
            'disk_drive_in' if on else 'disk_drive',
            pliers=True,
            display='Disk drive',
            hardness=0.8,
            shape='model',
            solid=True,
            facing=True,
            drops='disk_drive' if on else None,
            container=1,
            layout=[{'slots': 1, 'only': r'^outpost:disk(\\.|$)', 'big': True, 'ghost': 'outpost:disk'}],
            **appliances.disk_drive(on),
        )
    api.items.define('disk', display='Blank disk', stack=1, icon=appliances.disk())

    def add_disk(name):
        room.new_item(
            f'outpost:disk.{name}',
            display=f'Disk: {name}',
            stack=1,
            mod='outpost',
            label=name,
            icon=room.registry.items['outpost:disk']['icon'],
        )

    @api.on('world_start')
    def saved_disks():
        for n in sorted(D()['programs']):
            add_disk(n)

    def use_robot(x, y, z, w):
        p = api.actor()
        r = D()['robot']
        if r['broken']:
            r['broken'] = False
            api.chat('You dry the robot off and reset it. It is working again.', to=p)
        elif p is not None:
            api.chat(
                f'The mining robot. Its radio\'s link address is {r["link"]}. Mined so far: {r["coal"]} coal, {r["iron"]} iron, {r["copper"]} copper.',
                to=p,
            )
        return True

    body = '#e0b92c'
    api.blocks.define(
        'robot',
        display='Mining robot',
        hardness=2.0,
        facing=True,
        shape='model',
        on_use=use_robot,
        texture={'top': '#f2d02c', 'side': body, 'body': body, 'dark': kit.MATERIALS['dark'], 'eye': kit.ICE},
        parts=[
            {'box': [2, 0, 2, 14, 3, 14], 'tex': 'dark'},
            {'box': [3, 3, 3, 13, 11, 13], 'tex': 'body'},
            {'box': [5, 11, 5, 11, 15, 11], 'tex': 'body'},
            {'box': [6, 12, 4, 10, 14, 5], 'tex': 'eye'},
        ],
    )

    # ----- the robot -----
    moving = {'on': False}

    @api.on('block_change')
    def robot_moved(e):
        if moving['on']:
            return
        r = D()['robot']
        if e['to'] == 'outpost:robot':
            r['pos'] = [e['x'], e['y'], e['z']]
        elif e['from'] == 'outpost:robot' and r['pos'] == [e['x'], e['y'], e['z']]:
            r['pos'] = None
        if e['to'] in ('outpost:computer',) or e['from'] in ('outpost:computer',):
            k = k_((e['x'], e['y'], e['z']))
            if e['from'] == 'outpost:computer':
                live.pop(k, None)
                D()['computers'].pop(k, None)
            if e['to'] == 'outpost:computer':
                D()['computers'].setdefault(k, {'source': '', 'running': False})
        if e['to'] == 'outpost:serial_bus' and e['cause'] == 'player':
            line_up((e['x'], e['y'], e['z']))

    def robot_facing():
        r = D()['robot']
        return room.world.get_meta(*r['pos']) & 3 if r['pos'] else 0

    def robot_picture():
        r = D()['robot']
        if not r['pos'] or r['broken'] or api.world.get_block(*r['pos']) != 'outpost:robot':
            return None
        return picture_of(room.world, tuple(r['pos']), robot_facing())

    def robot_do(cmd):
        r = D()['robot']
        w = api.world
        if not r['pos'] or r['broken'] or w.get_block(*r['pos']) != 'outpost:robot':
            return
        x, y, z = r['pos']
        f = w.get_meta(x, y, z) & 3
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
                        note(
                            'The mining robot drove into water and shorted out. Someone has to go and reset it (right-click it).'
                        )
            elif cmd in (3, 4):
                w.set_meta(x, y, z, (f + (3 if cmd == 3 else 1)) % 4)
            elif cmd == 5:
                to = (x + fx, y, z + fz)
                name = w.get_block(*to)
                code = block_code(name)
                if code not in (AIR, WATER, ROBOT) and name != 'bedrock':
                    w.set_block(*to, 'air')
                    for ore, k in (('coal', COAL), ('iron', IRON), ('copper', COPPER)):
                        if code == k:
                            r[ore] += 1
        finally:
            moving['on'] = False

    # ----- what's plugged in -----
    PLUGS = {
        'outpost:disk_drive': 'disk',
        'outpost:disk_drive_in': 'disk',
        'outpost:fabricator': 'fab',
        'outpost:radio': 'radio',
        **{f'circuits:tester{s}': 'test' for s in ('', '_pass', '_fail')},
    }
    SHOWN = {'disk': 'Disk drive', 'fab': 'Fabricator', 'radio': 'Radio', 'test': 'Chip tester'}
    BUS = ('outpost:serial_bus', 'outpost:serial_bus_on')
    FLAT = ((1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1))
    at_ = lambda p, d, n=1: (p[0] + d[0] * n, p[1] + d[1] * n, p[2] + d[2] * n)

    def name_at(p):
        room.world.chunk(p[0] >> 4, p[2] >> 4)
        return room.world.block_name(*p)

    def reached(starts, want):
        """What the blocks at `starts` are, or what bus cable from them leads to: the first one want(name, pos) likes."""
        seen, todo = set(starts), list(starts)
        while todo and len(seen) < 400:
            p = todo.pop(0)
            n = name_at(p)
            if want(n, p):
                return p
            if n == 'outpost:bus':
                for q in (at_(p, d) for d in SIX):
                    if q not in seen:
                        seen.add(q)
                        todo.append(q)
        return None

    def desk(pos):
        """What stands on the desk beside a computer on the floor: the spots over the slabs that touch it, nearest
        first.
        """
        slab = lambda p: room.registry.blocks[room.world.get_block(*p)].shape == 'slab' and room.world.get_meta(*p) == 0
        todo = [p for p in (at_(pos, d) for d in FLAT) if name_at(p) and slab(p)]
        seen = set(todo)
        for p in todo:
            for q in (at_(p, d) for d in FLAT):
                if q not in seen and len(seen) < 60 and name_at(q) and slab(q):
                    seen.add(q)
                    todo.append(q)
        return [at_(p, (0, 1, 0)) for p in todo]

    def bus_blocks(pos):
        """The row of bus blocks that starts against the computer, or at the end nearest to it on its desk: (its
        direction, the blocks).
        """

        def run(p, d):
            row = []
            while len(row) < MAX_SOCKETS and name_at(at_(p, d, len(row))) in BUS:
                row.append(at_(p, d, len(row)))
            return row

        for d in FLAT:
            row = run(at_(pos, d), d)
            if row:
                return d, row
        first = next((p for p in desk(pos) if name_at(p) in BUS), None)
        return max(((d, run(first, d)) for d in FLAT), key=lambda r: len(r[1])) if first else (None, [])

    def sockets(pos):
        """What's in each socket of a computer's bus, in order: (kind, where it is) or None."""
        d, row = bus_blocks(pos)
        out = []
        taken = set()
        for p in row:
            sides = [at_(p, q) for q in ((0, 1, 0), (d[2], 0, d[0]), (-d[2], 0, -d[0]), (0, -1, 0))]
            got = reached(sides, lambda n, q: n in PLUGS and q not in taken)
            if got:
                taken.add(got)
            out.append((PLUGS[name_at(got)], got) if got else None)
        return out

    def bus_devices(pos):
        """What the computer has: its screen and keyboard, and the first radio on its bus."""
        found = {}
        for k in ('screen', 'keyboard'):
            p = reached([at_(pos, d) for d in SIX] + desk(pos), lambda n, q: n == f'outpost:{k}')
            if p:
                found[k] = p
        found['sockets'] = sockets(pos)
        for s in found['sockets']:
            if s and s[0] == 'radio':
                found.setdefault('radio', s[1])
        return found

    def computers():
        return [unk(k) for k in D()['computers']]

    board.wired = lambda pos: any(s and s[1] == tuple(pos) for c in computers() for s in sockets(c))

    def line_up(p):
        """A bus block just put down turns to run the way its row does."""
        for d in FLAT:
            if name_at(at_(p, d)) in (*BUS, 'outpost:computer'):
                room.world.set_block(*p, room.world.get_block(*p), 0 if d[0] else 1)
                return

    def show_bus(pos, c):
        """The light on each block of the bus is on when there's something in its socket."""
        for p, s in zip(bus_blocks(pos)[1], c['bus'].get('sockets', ())):
            want = BUS[1 if s else 0]
            if name_at(p) != want:
                room.world.set_block(*p, room.registry.B[want], room.world.get_meta(*p))

    @api.on('box_change')
    @api.on('box_open')
    def disk_moved(e):
        p = (e['x'], e['y'], e['z'])
        n = name_at(p)
        if PLUGS.get(n) != 'disk':
            return
        item = disk_in(p)
        want = 'outpost:disk_drive' + ('_in' if item else '')
        if n != want:
            room.world.set_block(*p, room.registry.B[want], room.world.get_meta(*p))
        api.boxes.note(
            p, text=room.registry.items[item]['display'] if item else 'No disk', light='green' if item else ''
        )

    def disk_in(p):
        """The disk in a drive: its item, or None."""
        s = api.boxes.get(p)[0]
        return s['item'] if s and str(s['item']).split('.')[0] == 'outpost:disk' else None

    # ----- running programs -----
    def comp(key):
        c = live.get(key)
        if c is None:
            c = live[key] = {
                'cpu': None,
                'dev': Devices(),
                'tx': Transmitter(robot_picture),
                'log': [],
                'watch': set(),
                'sent': 0,
                'bus': {},
                'bus_t': -999,
            }
            saved = D()['computers'].get(key)
            if saved and saved.get('running') and saved.get('source'):
                load(key, saved['source'], saved.get('name', ''))
        return c

    def load(key, source, name='', quiet=False):
        """Start a program. Returns why it can't, or None."""
        c = live[key]
        rec = D()['computers'][key]
        rec.update(source=source, running=False, name=name)
        dev = Devices()
        c.update(cpu=None, dev=dev, sent=0)
        try:
            p = Program(source)
        except AsmError as e:
            return f'It doesn\'t assemble. {e}'
        if 'main' not in p.labels:
            return 'There\'s no label "main": the computer starts there.'
        c['cpu'] = dev.cpu = CPU(p, dev)
        rec['running'] = True

    def stop(key, why='', kind=''):
        c = live.get(key)
        if c and c['cpu']:
            out = ''.join(c['cpu'].out)[-2000:]
            c['cpu'] = None
            if out:
                say(key, out)
            if why:
                say(key, why, kind)
        if key in D()['computers']:
            D()['computers'][key]['running'] = False
        if c:
            push(key, c, force=True)

    def say(key, text, kind=''):
        """A line (or several) in the computer's shell, for everybody who has it open. kind: 'in' typed, 'bit' a
        signal, 'err' or 'dim'.
        """
        c = live[key]
        new = [[t[:300], kind] for t in str(text).split('\n')]
        c['log'] = (c['log'] + new)[-300:]
        for pid in list(c['watch']):
            if pid in room.players:
                api.net.send('pcLog', {'pos': key, 'lines': new}, to=pid)

    def tick(b):
        t = room.world.tick_count
        for key in list(D()['computers']):
            c = comp(key)
            if t - c['bus_t'] >= 20:
                c['bus'] = bus_devices(unk(key))
                c['bus_t'] = t
                show_bus(unk(key), c)
                if room.world.block_name(*unk(key)) != 'outpost:computer':
                    live.pop(key, None)
                    D()['computers'].pop(key, None)
                    continue
            if board.mains:
                if not board.mains.on():
                    if c['cpu'] or c['watch']:
                        stop(key, 'The power went out.', 'err')
                        for pid in list(c['watch']):
                            api.net.send('pcOff', {'pos': key}, to=pid)
                        c['watch'].clear()
                    continue
                if c['cpu'] or c['watch']:
                    board.mains.use(('computer', key), 5)
            dev, cpu = c['dev'], c['cpu']
            dev.has_keyboard = 'keyboard' in c['bus']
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
                            if linked:
                                dev.receive(byte)
                        if cpu.halted:
                            break
                    if cpu.halted:
                        stop(key, 'The program ended.')
                except CpuError as e:
                    line = cpu.where()
                    stop(key, f'The program stopped with an error{f" at line {line}" if line else ""}: {e}', 'err')
                new, c['sent'] = dev.sent[c['sent'] :], len(dev.sent)
                for _, byte in new:
                    if linked:
                        robot_do(byte)
                del dev.sent[:-50]
                c['sent'] = min(c['sent'], len(dev.sent))
            if c['watch'] and t % 4 == 0:
                push(key, c)

    board.devices.append(tick)

    def state_of(key, c):
        cpu = c['cpu']
        on = bool(cpu and not cpu.halted)
        return {
            'running': on,
            'name': D()['computers'][key].get('name', '') if on else '',
            'out': ''.join(cpu.out)[-2000:] if cpu else '',
        }

    def push(key, c, force=False):
        dev = c['dev']
        msg = {'pos': key, **state_of(key, c)}
        if (dev.screen_dirty or force) and 'screen' in c['bus']:
            msg['screen'] = base64.b64encode(dev.rgb()).decode('ascii')
            dev.screen_dirty = False
        for pid in list(c['watch']):
            if pid in room.players:
                api.net.send('pc', msg, to=pid)
            else:
                c['watch'].discard(pid)

    def open_window(player, pos):
        if board.mains and not board.mains.on():
            api.chat('There\'s no power: the computer won\'t turn on.', to=player)
            return
        key = k_(pos)
        D()['computers'].setdefault(key, {'source': '', 'running': False})
        c = comp(key)
        c['bus'] = bus_devices(pos)
        c['bus_t'] = room.world.tick_count
        c['watch'].add(player.id)
        show_bus(pos, c)
        if not c['log']:
            say(
                key,
                f'{sum(1 for x in c["bus"]["sockets"] if x)} devices on the bus. Type help for the commands.'
                if c['bus']['sockets']
                else 'There\'s no serial bus on this computer. Type help for the commands.',
            )
        api.net.send('pcOpen', {'pos': key, 'log': c['log'], 'words': [w for w, _ in commands(c)]}, to=player)
        push(key, c, force=True)

    def use_screen(x, y, z):
        """Right-clicking the screen or keyboard opens the computer they're on."""
        w = room.world
        seen, todo = {(x, y, z)}, [(x, y, z)]
        while todo and len(seen) < 400:
            p = todo.pop()
            for d in SIX:
                q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if q in seen:
                    continue
                seen.add(q)
                n = w.block_name(*q)
                if n == 'outpost:computer':
                    pl = api.actor()
                    if pl is not None:
                        open_window(pl, q)
                    return True
                if n == 'outpost:bus':
                    todo.append(q)
        # it's on the desk of one that's on the floor
        pl = api.actor()
        on = next((c for c in computers() if (x, y, z) in bus_devices(c).values()), None)
        if on:
            if pl is not None:
                open_window(pl, on)
            return True
        if pl is not None:
            api.chat('This isn\'t plugged into a computer.', to=pl)
        return True

    def key_of(data):
        k = str((data or {}).get('pos', ''))
        return k if k in D()['computers'] else None

    # ----- the shell -----
    def commands(c):
        """What can be typed: [(command, what it does)], for what's plugged in now."""
        out = [('dev', 'list the devices')]
        for i, s in enumerate(c['bus'].get('sockets', ())):
            me = f'dev -# {i}'
            if s:
                out += [
                    (f'{me} {w}'.strip(), does)
                    for w, does in {
                        'disk': [
                            ('open', 'open the program on the disk to edit it'),
                            ('save hello', 'write it to the disk under that name'),
                            ('run', 'run it (Ctrl+C stops it)'),
                            ('test', 'list the test benches for programs'),
                            ('test lab7_colour', 'run one'),
                            ('eject', 'take the disk out'),
                        ],
                        'fab': [
                            ('', 'what the Fabricator is doing'),
                            ('run', 'print once'),
                            ('run 3', 'print three times'),
                            ('stop', 'stop printing'),
                        ],
                        'test': [
                            ('test', 'list the test benches for chips'),
                            ('test lab2_mux', 'run one on the chip in the tester'),
                        ],
                        'radio': [
                            ('link 42', 'set its link address'),
                            ('send 5', 'send a byte'),
                            ('read', 'show the next picture it hears'),
                        ],
                    }[s[0]]
                ]
        return out + [('help', 'show this list'), ('clear', 'clear the screen')]

    def table(rows):
        w = max(len(a) for a, _ in rows) + 2
        return '\n'.join(a.ljust(w) + b for a, b in rows)

    def bits(key, i, way, code, words):
        say(key, f'{"to  " if way == "to" else "from"} dev {i}  {code:04b}  {words}', 'bit')

    def byte_of(text):
        try:
            n = int(text, 0)
        except ValueError:
            return None
        return n if 0 <= n < 256 else None

    def shell(key, player, line):
        c = comp(key)
        c['bus'] = bus_devices(unk(key))
        show_bus(unk(key), c)
        line = ' '.join(line.split())[:200]
        if line == 'clear':
            c['log'] = []
            for pid in c['watch']:
                api.net.send('pcLog', {'pos': key, 'lines': [], 'clear': True}, to=pid)
            return
        say(key, '> ' + line, 'in')
        w = line.split(' ')
        err = lambda t: say(key, t, 'err')
        if not line:
            return
        if c['cpu']:
            return err('A program is running. Ctrl+C stops it.')
        if w[0] == 'help':
            return say(key, table(commands(c)))
        if w[0] != 'dev':
            return err(f'I don\'t know "{line}". Type help for the commands.')
        plugged = c['bus']['sockets']
        if len(w) == 1:
            if not plugged:
                return err('There\'s no serial bus on this computer. Put one against it.')
            for i, s in enumerate(plugged):
                say(key, f'{i}  {SHOWN[s[0]] if s else "empty"}', '' if s else 'dim')
            return
        w = w[2:] if w[1] == '-#' else w[1:]
        if not w or not w[0].isdigit():
            return err('Say which device by its number: dev -# 0. Type dev for the list.')
        i = int(w[0])
        s = plugged[i] if i < len(plugged) else None
        me = f'dev -# {i}'
        if not s:
            return err(f'Nothing is plugged in at {i}. Type dev for the list.')
        verb, rest = (w[1] if len(w) > 1 else ''), ' '.join(w[2:])
        done = {'disk': disk_cmd, 'fab': fab_cmd, 'test': test_cmd, 'radio': radio_cmd}[s[0]](
            key, player, s[1], i, me, verb, rest, err
        )
        if done == 'what?':
            err(
                f'The {SHOWN[s[0]] if s[0] == "fab" else SHOWN[s[0]].lower()} doesn\'t know "{" ".join(w[1:])}". Type help for the commands.'
            )

    def disk_cmd(key, player, at, i, me, verb, rest, err):
        item = disk_in(at)
        rec = D()['computers'][key]
        progs = D()['programs']
        if not item:
            return err('There\'s no disk in the drive.')
        # what's in the editor, if it's this disk's
        name = item.partition('.')[2]
        src = progs.get(name, '')
        buf = rec.get('buf') if rec.get('of') == item else None
        unsaved = buf is not None and buf != src
        if not verb:
            return say(
                key,
                (f'The disk is {name}.' if name else 'The disk is blank.')
                + (' Your changes aren\'t saved.' if unsaved else ''),
            )
        if verb == 'open':
            rec.update(buf=src if buf is None else buf, of=item)
            return api.net.send(
                'pcEdit', {'pos': key, 'source': rec['buf'], 'name': name, 'save': f'{me} save'}, to=player
            )
        if verb == 'save':
            to = rest or name
            if not to:
                return err(f'Give it a name: {me} save hello')
            if not DISK_NAME.match(to):
                return err('A disk\'s name is up to 16 letters, digits, - or _, with no spaces.')
            if buf is None:
                return err(f'There\'s nothing to save. Open the disk first: {me} open')
            if to != name and to in progs:
                return err(f'There\'s another disk called {to}. Pick another name.')
            if name and to != name:
                progs.pop(name, None)
            progs[to] = buf
            add_disk(to)
            rec.update(of=f'outpost:disk.{to}')
            api.boxes.set(at, [{'item': f'outpost:disk.{to}', 'count': 1}])
            disk_moved({'x': at[0], 'y': at[1], 'z': at[2]})
            return say(key, f'Saved {to}: {len(buf.splitlines())} lines.')
        if verb == 'eject':
            if unsaved and rec.get('sure') != buf:
                rec['sure'] = buf
                return err(
                    f'Your changes aren\'t saved. Save them with {me} save, or type {me} eject again to lose them.'
                )
            rec.pop('buf', None)
            rec.pop('sure', None)
            api.boxes.set(at, [None])
            disk_moved({'x': at[0], 'y': at[1], 'z': at[2]})
            api.net.send('give', {'item': item, 'count': 1}, to=player)
            return say(key, f'{room.registry.items[item]["display"]} is out of the drive.')
        if verb == 'run':
            if not name:
                return err(f'The disk is blank. Write a program first: {me} open')
            if unsaved:
                say(key, 'This runs the saved version, without your latest changes.', 'dim')
            why = load(key, src, name)
            if why:
                return err(why)
            c = live[key]
            missing = [k for k in ('screen', 'keyboard') if k not in c['bus']]
            if missing:
                say(key, f'There\'s no {" or ".join(missing)} on this computer.', 'dim')
            return push(key, c, force=True)
        if verb == 'test':
            if not rest:
                return say(key, table([(b, f'tests {label}') for b, (label, _) in BENCHES7.items()]))
            if rest not in BENCHES7:
                return err(f'There\'s no test bench called {rest} here. Type {me} test for the list.')
            if unsaved:
                say(key, 'This tests the saved version, without your latest changes.', 'dim')
            ok, lines = run_bench7(rest, src)
            api.data.setdefault('benchResults7', {})[rest] = {
                'ok': ok,
                'tick': room.world.tick_count,
                'by': player.name,
            }
            return say(key, '\n'.join(lines), '' if ok else 'err')
        return 'what?'

    def fab_cmd(key, player, at, i, me, verb, rest, err):
        if not verb:
            code, words = fab['status'](at)
            return bits(key, i, 'from', code, words)
        if verb == 'run':
            n = int(rest) if rest.isdigit() else 1 if not rest else 0
            if not 1 <= n <= 64:
                return err(f'Say how many times, from 1 to 64: {me} run 3')
            if fab['busy'](at):
                return err(f'It\'s already printing. {me} stop stops it.')
            bits(key, i, 'to', *fab['START'])
            return fab['start'](at, n, player, lambda code, words: key in live and bits(key, i, 'from', code, words))
        if verb == 'stop':
            fab['stop'](at)
            bits(key, i, 'to', *fab['STOP'])
            return bits(key, i, 'from', *fab['status'](at))
        return 'what?'

    def test_cmd(key, player, at, i, me, verb, rest, err):
        chip = board.tested(at)
        if not verb:
            return say(key, f'The chip in it is {chip}.' if chip else 'There\'s no chip in the tester.')
        if verb != 'test':
            return 'what?'
        names = sorted(board.benches)
        if rest not in board.benches:
            some = [b for b in names if rest and b.startswith(rest)] or ([] if rest else names)
            return (
                say(key, table([(b, board.benches[b].get('about', '')) for b in some]))
                if some
                else err(f'There\'s no test bench called {rest} here. Type {me} test for the list.')
            )
        if not chip:
            return err('There\'s no chip in the tester.')
        ok, lines = board.bench(player, at, chip, rest)
        say(key, f'{chip}: ' + '\n'.join(lines), '' if ok else 'err')

    def radio_cmd(key, player, at, i, me, verb, rest, err):
        r = D()['robot']
        link = D()['radios'].get(k_(at), 0)
        hears = link == r['link'] and robot_picture() is not None
        if not verb:
            return say(
                key, f'The radio is on link {link}.' + (' It can hear the robot.' if hears else ' It hears nothing.')
            )
        if verb == 'link':
            n = byte_of(rest)
            if n is None:
                return err(f'A link address is a number from 0 to 255: {me} link 42')
            D()['radios'][k_(at)] = n
            return radio_cmd(key, player, at, i, me, '', '', err)
        if verb == 'send':
            n = byte_of(rest)
            if n is None:
                return err(f'A byte is a number from 0 to 255: {me} send 5')
            if hears:
                robot_do(n)
            return say(key, f'Sent {n:02X} on link {link}.')
        if verb == 'read':
            if not hears:
                return say(key, 'It hears nothing.')
            pic = robot_picture()
            return say(
                key, 'FF\n' + '\n'.join(' '.join(f'{b:02X}' for b in pic[y * 16 : y * 16 + 16]) for y in range(16))
            )
        return 'what?'

    @api.net.on('pcCmd')
    def pc_cmd(data, player):
        key = key_of(data)
        if key is not None:
            comp(key)
            shell(key, player, str(data.get('text', '')))

    @api.net.on('pcBuf')
    def pc_buf(data, player):
        """What's in the editor, when they leave it."""
        key = key_of(data)
        if key is not None and D()['computers'][key].get('of'):
            D()['computers'][key]['buf'] = str(data.get('source', '')).replace('\r\n', '\n')[:200000]

    @api.net.on('pcStop')
    def pc_stop(data, player):
        key = key_of(data)
        if key is not None:
            stop(key, 'Stopped.')

    @api.net.on('pcKey')
    def pc_key(data, player):
        key = key_of(data)
        if key is None:
            return
        c = comp(key)
        if 'keyboard' in c['bus']:
            try:
                c['dev'].press(int(data.get('key')) & 0x7F)
            except (TypeError, ValueError):
                pass

    @api.net.on('pcClose')
    def pc_close(data, player):
        key = key_of(data)
        if key and key in live:
            live[key]['watch'].discard(player.id)

    def status_lines():
        r = D()['robot']
        if not r['pos']:
            return []
        return [
            f'Mining robot: link address {r["link"]}'
            + (' · in the water, needs a reset' if r['broken'] else '')
            + f' · mined {r["coal"]} coal, {r["iron"]} iron, {r["copper"]} copper'
        ]

    def glitch():
        for c in live.values():
            c['tx'].glitch = 1

    def fix():
        D()['robot']['broken'] = False

    return {'status': status_lines, 'glitch': glitch, 'fix_robot': fix}
