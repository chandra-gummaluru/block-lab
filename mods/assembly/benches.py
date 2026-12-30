"""The test benches for Lab 7: `dev -# 0 test` on the computer runs one on the program on the disk."""

import random
from mips import Program, CPU, AsmError, CpuError
from blocklab.hardware import (
    AIR,
    BYTE_EVERY,
    COAL,
    COLOURS,
    COPPER,
    DIRT,
    GAP,
    IRON,
    KEYS,
    ROBOT,
    STONE,
    WATER,
    Devices,
    Fault,
)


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


def run(name, source):
    """Returns (passed, lines)."""
    label, fn = BENCHES[name]
    try:
        p = Program(source)
        if label not in p.labels:
            return False, [f'There is no label "{label}" in the program.']
        lines, n = fn(source)
    except AsmError as e:
        return False, [f'The program doesn\'t assemble: {e}']
    except Fault as e:
        return False, [f'The program stopped with an error: {e}']
    head = f'Passed all {n} checks.' if not lines else f'Failed: {len(lines)} problem{"s" if len(lines) > 1 else ""}.'
    return not lines, [head] + lines[:8]


BENCHES = {
    'lab7_colour': ('colour', bench_colour),
    'lab7_fill': ('fill_block', bench_fill),
    'lab7_draw': ('draw_picture', bench_draw),
    'lab7_receive': ('receive', bench_receive),
    'lab7_keys': ('key_to_cmd', bench_keys),
    'lab7_send': ('send', bench_send),
    'lab7_robot': ('main', bench_robot),
}
