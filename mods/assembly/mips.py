"""A small MIPS computer: an assembler for the assembly MARS accepts (the parts CSC258 uses), and a CPU to run it.

Memory follows MARS's default layout: code at 0x00400000, data at 0x10010000, the stack just below 0x7FFFF000,
and memory-mapped devices from 0xFFFF0000. Words are little-endian, as in MARS. There are no branch delay slots.

Devices: give the CPU an object with read(addr) -> int and write(addr, value) for addresses from 0xFFFF0000; the
CPU calls them for every lw/sw/lb/sb there (always with the word's address and a whole word for sw).
"""

import re
from blocklab.hardware import Fault

TEXT, DATA, STACK_TOP, MMIO = 0x00400000, 0x10010000, 0x7FFFEFFC, 0xFFFF0000
DATA_SIZE = 0x40000  # 256 KiB of data and heap
STACK_SIZE = 0x40000
STACK_LO = 0x7FFFF000 - STACK_SIZE
M32 = 0xFFFFFFFF


class AsmError(Exception):
    def __init__(self, line, msg):
        super().__init__(f'Line {line}: {msg}' if line else msg)
        self.line = line


class CpuError(Fault):
    pass


REGS = {
    n: i
    for i, n in enumerate(
        [
            'zero',
            'at',
            'v0',
            'v1',
            'a0',
            'a1',
            'a2',
            'a3',
            't0',
            't1',
            't2',
            't3',
            't4',
            't5',
            't6',
            't7',
            's0',
            's1',
            's2',
            's3',
            's4',
            's5',
            's6',
            's7',
            't8',
            't9',
            'k0',
            'k1',
            'gp',
            'sp',
            'fp',
            'ra',
        ]
    )
}
REGS['s8'] = 30


def reg(tok, line):
    t = tok.strip()
    if not t.startswith('$'):
        raise AsmError(line, f'"{t}" should be a register, like $t0')
    t = t[1:]
    if t.isdigit() and int(t) < 32:
        return int(t)
    if t in REGS:
        return REGS[t]
    raise AsmError(line, f'no register called ${t}')


# opcodes the CPU runs (each assembled instruction is a tuple (op, a, b, c))
OPS = [
    'add',
    'addu',
    'sub',
    'subu',
    'and',
    'or',
    'xor',
    'nor',
    'slt',
    'sltu',
    'sll',
    'srl',
    'sra',
    'sllv',
    'srlv',
    'srav',
    'jr',
    'jalr',
    'mult',
    'multu',
    'div',
    'divu',
    'mfhi',
    'mflo',
    'mthi',
    'mtlo',
    'mul',
    'addi',
    'addiu',
    'andi',
    'ori',
    'xori',
    'slti',
    'sltiu',
    'lui',
    'lw',
    'lh',
    'lhu',
    'lb',
    'lbu',
    'sw',
    'sh',
    'sb',
    'beq',
    'bne',
    'blez',
    'bgtz',
    'bltz',
    'bgez',
    'j',
    'jal',
    'syscall',
    'break',
    'nop',
]
OP = {n: i for i, n in enumerate(OPS)}
R3 = {'add', 'addu', 'sub', 'subu', 'and', 'or', 'xor', 'nor', 'slt', 'sltu', 'sllv', 'srlv', 'srav', 'mul'}
SHIFT = {'sll', 'srl', 'sra'}
IMM = {'addi', 'addiu', 'andi', 'ori', 'xori', 'slti', 'sltiu'}
MEM = {'lw', 'lh', 'lhu', 'lb', 'lbu', 'sw', 'sh', 'sb'}
BR2 = {'beq', 'bne'}
BR1 = {'blez', 'bgtz', 'bltz', 'bgez'}
PSEUDO_BR = {
    'blt': ('slt', False, 'bne'),
    'bgt': ('slt', True, 'bne'),
    'ble': ('slt', True, 'beq'),
    'bge': ('slt', False, 'beq'),
    'bltu': ('sltu', False, 'bne'),
    'bgtu': ('sltu', True, 'bne'),
    'bleu': ('sltu', True, 'beq'),
    'bgeu': ('sltu', False, 'beq'),
}

TOKEN_SPLIT = re.compile(r',(?![^(]*\))')
LABEL_RE = re.compile(r'^([A-Za-z_.$][\w.$]*)\s*:')


def strip_comment(line):
    out, q = [], None
    for ch in line:
        if q:
            out.append(ch)
            if ch == q:
                q = None
        elif ch in '"\'':
            q = ch
            out.append(ch)
        elif ch == '#':
            break
        else:
            out.append(ch)
    return ''.join(out).strip()


def unescape(s):
    return s.encode('latin-1', 'backslashreplace').decode('unicode_escape')


class Program:
    """An assembled program: text (instructions), data bytes, and labels."""

    def __init__(self, source):
        self.labels = {}
        self.text = []  # (op, a, b, c, source line)
        self.data = bytearray()
        self.eqv = {}
        self._assemble(source)

    # ----- numbers and expressions -----
    def number(self, tok, line, labels=True):
        t = tok.strip()
        if t in self.eqv:
            t = self.eqv[t]
        m = re.fullmatch(r"'(\\?.)'", t)
        if m:
            return ord(unescape(m.group(1)))
        try:
            return int(t, 0)
        except ValueError:
            pass
        m = re.fullmatch(r'([A-Za-z_.$][\w.$]*)\s*([+-])\s*(\w+)', t)
        if labels and m and m.group(1) in self.labels:
            off = self.number(m.group(3), line, False)
            return self.labels[m.group(1)] + (off if m.group(2) == '+' else -off)
        if labels and t in self.labels:
            return self.labels[t]
        if labels and self._pass == 1:
            return 0
        raise AsmError(line, f'"{t}" is not a number' + (' or a label' if labels else ''))

    # ----- the two passes -----
    def _lines(self, source):
        for n, raw in enumerate(source.replace('\r', '').split('\n'), 1):
            s = strip_comment(raw)
            while True:
                m = LABEL_RE.match(s)
                if not m:
                    break
                yield n, ('label', m.group(1))
                s = s[m.end() :].strip()
            if s:
                yield n, ('stmt', s)

    def _assemble(self, source):
        # label addresses can change the size of the code before them (li of a label), so go round until they settle
        for self._pass in range(1, 6):
            seg, pc, data = 'text', TEXT, bytearray()
            text, labels = [], {}
            for line, (kind, s) in self._lines(source):
                if kind == 'label':
                    if s in labels:
                        raise AsmError(line, f'the label "{s}" is used twice')
                    labels[s] = pc if seg == 'text' else DATA + len(data)
                    continue
                parts = s.split(None, 1)
                op, rest = parts[0].lower(), (parts[1] if len(parts) > 1 else '')
                if op.startswith('.'):
                    if op == '.text':
                        seg = 'text'
                    elif op == '.data':
                        seg = 'data'
                    elif op in ('.globl', '.global', '.extern', '.set', '.ent', '.end'):
                        pass
                    elif op == '.eqv':
                        k, v = rest.split(None, 1) if ' ' in rest.strip() else rest.split(',', 1)
                        self.eqv[k.strip()] = v.strip().rstrip(',').strip()
                    elif seg != 'data':
                        raise AsmError(line, f'{op} goes in the .data section')
                    else:
                        self._directive(op, rest, data, line)
                    continue
                if seg != 'text':
                    raise AsmError(line, 'instructions go in the .text section')
                for ins in self._instruction(op, rest, pc, line):
                    text.append(ins + (line,))
                    pc += 4
            settled = self._pass > 1 and labels == self.labels
            self.labels, self.text, self.data = labels, text, data
            if settled:
                break
        if not self.text:
            raise AsmError(0, 'there are no instructions')

    def _directive(self, op, rest, data, line):
        def align(n):
            while len(data) % n:
                data.append(0)

        if op in ('.word', '.half', '.byte'):
            size = {'.word': 4, '.half': 2, '.byte': 1}[op]
            if size > 1:
                align(size)
            for tok in [t for t in rest.split(',') if t.strip()]:
                tok = tok.strip()
                m = re.fullmatch(r'(.+):\s*(\w+)', tok)  # value : count
                vals = (
                    [self.number(m.group(1), line)] * self.number(m.group(2), line, False)
                    if m
                    else [self.number(tok, line)]
                )
                for v in vals:
                    data += (v & ((1 << (8 * size)) - 1)).to_bytes(size, 'little')
        elif op == '.space':
            data += bytes(self.number(rest, line, False))
        elif op == '.align':
            align(1 << self.number(rest, line, False))
        elif op in ('.ascii', '.asciiz'):
            m = re.fullmatch(r'\s*"(.*)"\s*', rest)
            if not m:
                raise AsmError(line, f'{op} needs a string in double quotes')
            data += unescape(m.group(1)).encode('latin-1')
            if op == '.asciiz':
                data.append(0)
        else:
            raise AsmError(line, f'MARS directive {op} isn\'t supported here')

    def _mem_operand(self, tok, line):
        """'8($sp)', '($t0)', 'label', 'label+4', 'label($t1)' -> (base reg or None, offset)."""
        t = tok.strip()
        m = re.fullmatch(r'(.*?)\(\s*(\$\w+)\s*\)', t)
        if m:
            off = m.group(1).strip()
            return reg(m.group(2), line), (self.number(off, line) if off else 0)
        return None, self.number(t, line)

    def _instruction(self, op, rest, pc, line):
        a = [t.strip() for t in TOKEN_SPLIT.split(rest)] if rest.strip() else []

        def need(n):
            if len(a) != n:
                raise AsmError(line, f'{op} takes {n} operand{"s" if n != 1 else ""}, not {len(a)}')

        def target(tok):
            return self.number(tok, line)

        def li(r, v):
            v &= M32
            sv = v - (1 << 32) if v >> 31 else v
            if -32768 <= sv <= 32767:
                return [(OP['addiu'], r, 0, sv)]
            if v <= 0xFFFF:
                return [(OP['ori'], r, 0, v)]
            out = [(OP['lui'], 1 if r != 1 else r, 0, v >> 16)]
            if v & 0xFFFF:
                out.append((OP['ori'], r, 1 if r != 1 else r, v & 0xFFFF))
            elif r != 1:
                out.append((OP['addu'], r, 1, 0))
            return out

        def wide_li(r, v):  # always two instructions (for addresses that aren't known in pass 1)
            v &= M32
            return [(OP['lui'], 1, 0, v >> 16), (OP['ori'], r, 1, v & 0xFFFF)]

        if op == 'nop':
            need(0)
            return [(OP['sll'], 0, 0, 0)]
        if op == 'syscall':
            return [(OP['syscall'], 0, 0, 0)]
        if op == 'break':
            return [(OP['break'], 0, 0, 0)]
        if op in R3:
            need(3)
            return (
                [(OP[op], reg(a[0], line), reg(a[1], line), reg(a[2], line))]
                if not (op == 'mul' and not a[2].startswith('$'))
                else li(1, self.number(a[2], line)) + [(OP['mul'], reg(a[0], line), reg(a[1], line), 1)]
            )
        if op in SHIFT:
            need(3)
            return [(OP[op], reg(a[0], line), reg(a[1], line), self.number(a[2], line, False) & 31)]
        if op in IMM:
            need(3)
            v = self.number(a[2], line)
            if (
                op in ('andi', 'ori', 'xori')
                and not 0 <= v <= 0xFFFF
                or op not in ('andi', 'ori', 'xori')
                and not -32768 <= v <= 32767
            ):
                # MARS turns these into li $at then the register form
                rop = {
                    'addi': 'add',
                    'addiu': 'addu',
                    'andi': 'and',
                    'ori': 'or',
                    'xori': 'xor',
                    'slti': 'slt',
                    'sltiu': 'sltu',
                }[op]
                return li(1, v) + [(OP[rop], reg(a[0], line), reg(a[1], line), 1)]
            return [(OP[op], reg(a[0], line), reg(a[1], line), v)]
        if op == 'lui':
            need(2)
            return [(OP['lui'], reg(a[0], line), 0, self.number(a[1], line) & 0xFFFF)]
        if op in ('mult', 'multu', 'div', 'divu') and len(a) == 2:
            return [(OP[op], reg(a[0], line), reg(a[1], line), 0)]
        if op == 'div' and len(a) == 3:
            return [(OP['div'], reg(a[1], line), reg(a[2], line), 0), (OP['mflo'], reg(a[0], line), 0, 0)]
        if op == 'divu' and len(a) == 3:
            return [(OP['divu'], reg(a[1], line), reg(a[2], line), 0), (OP['mflo'], reg(a[0], line), 0, 0)]
        if op in ('rem', 'remu'):
            need(3)
            return [
                (OP['div' if op == 'rem' else 'divu'], reg(a[1], line), reg(a[2], line), 0),
                (OP['mfhi'], reg(a[0], line), 0, 0),
            ]
        if op in ('mfhi', 'mflo', 'mthi', 'mtlo'):
            need(1)
            return [(OP[op], reg(a[0], line), 0, 0)]
        if op in MEM:
            need(2)
            base, off = self._mem_operand(a[1], line)
            if base is not None and -32768 <= off <= 32767:
                return [(OP[op], reg(a[0], line), base, off)]
            # label or large offset: $at = upper half (+ base), then the access with the lower half
            lo = off & 0xFFFF
            lo = lo - 0x10000 if lo & 0x8000 else lo
            hi = ((off - lo) >> 16) & 0xFFFF
            out = [(OP['lui'], 1, 0, hi)]
            if base is not None:
                out.append((OP['addu'], 1, 1, base))
            return out + [(OP[op], reg(a[0], line), 1, lo)]
        if op in BR2:
            need(3)
            if not a[1].startswith('$'):
                return li(1, self.number(a[1], line)) + [(OP[op], reg(a[0], line), 1, target(a[2]))]
            return [(OP[op], reg(a[0], line), reg(a[1], line), target(a[2]))]
        if op in BR1:
            need(2)
            return [(OP[op], reg(a[0], line), 0, target(a[1]))]
        if op in ('j', 'jal'):
            need(1)
            return [(OP[op], target(a[0]), 0, 0)]
        if op == 'jr':
            need(1)
            return [(OP['jr'], reg(a[0], line), 0, 0)]
        if op == 'jalr':
            return [(OP['jalr'], 31 if len(a) == 1 else reg(a[0], line), reg(a[-1], line), 0)]
        # ----- pseudo-instructions -----
        if op == 'li':
            need(2)
            return li(reg(a[0], line), self.number(a[1], line))
        if op == 'la':
            need(2)
            base, off = self._mem_operand(a[1], line)
            if base is not None:
                return (
                    [(OP['addiu'], reg(a[0], line), base, off)]
                    if -32768 <= off <= 32767
                    else li(1, off) + [(OP['addu'], reg(a[0], line), base, 1)]
                )
            return wide_li(reg(a[0], line), off)
        if op == 'move':
            need(2)
            return [(OP['addu'], reg(a[0], line), reg(a[1], line), 0)]
        if op == 'not':
            need(2)
            return [(OP['nor'], reg(a[0], line), reg(a[1], line), 0)]
        if op in ('neg', 'negu'):
            need(2)
            return [(OP['subu'], reg(a[0], line), 0, reg(a[1], line))]
        if op == 'abs':
            need(2)
            d, s = reg(a[0], line), reg(a[1], line)
            return [(OP['sra'], 1, s, 31), (OP['xor'], d, s, 1), (OP['subu'], d, d, 1)]
        if op in ('subi', 'subiu'):
            need(3)
            return li(1, self.number(a[2], line)) + [(OP['subu'], reg(a[0], line), reg(a[1], line), 1)]
        if op in ('sge', 'sgt', 'sle', 'seq', 'sne', 'sgeu', 'sgtu', 'sleu'):
            need(3)
            d, s = reg(a[0], line), reg(a[1], line)
            out = []
            if a[2].startswith('$'):
                t = reg(a[2], line)
            else:
                out += li(1, self.number(a[2], line))
                t = 1
            u = 'sltu' if op.endswith('u') else 'slt'
            if op in ('sgt', 'sgtu'):
                return out + [(OP[u], d, t, s)]
            if op in ('sle', 'sleu'):
                return out + [(OP[u], d, t, s), (OP['xori'], d, d, 1)]
            if op in ('sge', 'sgeu'):
                return out + [(OP[u], d, s, t), (OP['xori'], d, d, 1)]
            if op == 'seq':
                return out + [(OP['xor'], d, s, t), (OP['sltiu'], d, d, 1)]
            return out + [(OP['xor'], d, s, t), (OP['sltu'], d, 0, d)]
        if op == 'b':
            need(1)
            return [(OP['beq'], 0, 0, target(a[0]))]
        if op == 'beqz':
            need(2)
            return [(OP['beq'], reg(a[0], line), 0, target(a[1]))]
        if op == 'bnez':
            need(2)
            return [(OP['bne'], reg(a[0], line), 0, target(a[1]))]
        if op in PSEUDO_BR:
            need(3)
            cmp, swap, br = PSEUDO_BR[op]
            s = reg(a[0], line)
            out = []
            if a[1].startswith('$'):
                t = reg(a[1], line)
            else:
                out += li(1, self.number(a[1], line))
                t = 1
            x, y = (t, s) if swap else (s, t)
            return out + [(OP[cmp], 1, x, y), (OP[br], 1, 0, target(a[2]))]
        raise AsmError(line, f'"{op}" is not an instruction this computer knows')


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


class CPU:
    def __init__(self, program, devices=None):
        self.p = program
        self.code = [t[:4] for t in program.text]
        self.lines = [t[4] for t in program.text]
        self.data = bytearray(DATA_SIZE)
        self.data[: len(program.data)] = program.data
        self.stack = bytearray(STACK_SIZE)
        self.dev = devices
        self.reset()

    def reset(self, entry=None):
        self.r = [0] * 32
        self.r[29] = STACK_TOP
        self.r[28] = 0x10008000
        self.hi = self.lo = 0
        self.pc = self.p.labels.get('main', TEXT) if entry is None else entry
        self.halted = False
        self.out = []  # what syscalls printed
        self.count = 0

    # ----- memory -----
    def _where(self, addr, size):
        if DATA <= addr and addr + size <= DATA + DATA_SIZE:
            return self.data, addr - DATA
        if STACK_LO <= addr and addr + size <= STACK_LO + STACK_SIZE:
            return self.stack, addr - STACK_LO
        raise CpuError(f'address 0x{addr:08X} is outside memory')

    def load(self, addr, size, signed=False):
        addr &= M32
        if addr % size:
            raise CpuError(f'address 0x{addr:08X} is not a multiple of {size}')
        if addr >= MMIO:
            if not self.dev:
                raise CpuError(f'nothing at address 0x{addr:08X}')
            w = self.dev.read(addr & ~3) & M32
            v = (w >> (8 * (addr & 3))) & ((1 << (8 * size)) - 1)
        else:
            mem, i = self._where(addr, size)
            v = int.from_bytes(mem[i : i + size], 'little')
        if signed and v >> (8 * size - 1):
            v -= 1 << (8 * size)
        return v & M32

    def store(self, addr, size, v):
        addr &= M32
        if addr % size:
            raise CpuError(f'address 0x{addr:08X} is not a multiple of {size}')
        if addr >= MMIO:
            if not self.dev:
                raise CpuError(f'nothing at address 0x{addr:08X}')
            self.dev.write(addr, v & ((1 << (8 * size)) - 1), size)
            return
        mem, i = self._where(addr, size)
        mem[i : i + size] = (v & ((1 << (8 * size)) - 1)).to_bytes(size, 'little')

    def word(self, addr):
        return self.load(addr, 4)

    def byte(self, addr):
        return self.load(addr, 1)

    # ----- running -----
    def where(self):
        i = (self.pc - TEXT) >> 2
        return self.lines[i] if 0 <= i < len(self.lines) else None

    def run(self, n):
        """Run up to n instructions. Returns how many ran. Raises CpuError on a mistake."""
        code, r = self.code, self.r
        pc = self.pc
        ran = 0
        try:
            while ran < n:
                i = (pc - TEXT) >> 2
                if pc & 3 or not 0 <= i < len(code):
                    if pc == 0xDEAD0000:
                        self.halted = True
                        break
                    raise CpuError(f'the program jumped to 0x{pc:08X}, where there is no code')
                op, a, b, c = code[i]
                ran += 1
                pc += 4
                if op == 27:  # addi
                    v = s32(r[b]) + c
                    if not -0x80000000 <= v <= 0x7FFFFFFF:
                        raise CpuError('addi overflowed (use addiu)')
                    r[a] = v & M32
                elif op == 28:
                    r[a] = (r[b] + c) & M32  # addiu
                elif op == 35:  # lw
                    ad = (r[b] + c) & M32
                    if DATA <= ad < DATA + DATA_SIZE - 3 and not ad & 3:
                        j = ad - DATA
                        r[a] = int.from_bytes(self.data[j : j + 4], 'little')
                    else:
                        r[a] = self.load(ad, 4)
                elif op == 40:  # sw
                    ad = (r[b] + c) & M32
                    if DATA <= ad < DATA + DATA_SIZE - 3 and not ad & 3:
                        j = ad - DATA
                        self.data[j : j + 4] = r[a].to_bytes(4, 'little')
                    else:
                        self.store(ad, 4, r[a])
                elif op == 43:  # beq
                    if r[a] == r[b]:
                        pc = c
                elif op == 44:  # bne
                    if r[a] != r[b]:
                        pc = c
                elif op == 1:
                    r[a] = (r[b] + r[c]) & M32  # addu
                elif op == 10:
                    r[a] = (r[b] << c) & M32  # sll
                elif op == 8:  # slt
                    r[a] = int(s32(r[b]) < s32(r[c]))
                elif op == 29:
                    r[a] = r[b] & c  # andi
                elif op == 30:
                    r[a] = r[b] | c  # ori
                elif op == 34:
                    r[a] = (c << 16) & M32  # lui
                elif op == 39:  # lbu
                    ad = (r[b] + c) & M32
                    if DATA <= ad < DATA + DATA_SIZE:
                        r[a] = self.data[ad - DATA]
                    else:
                        r[a] = self.load(ad, 1)
                elif op == 42:
                    self.store((r[b] + c) & M32, 1, r[a])  # sb
                elif op == 49:
                    pc = a  # j
                elif op == 50:
                    r[31] = pc
                    pc = a  # jal
                elif op == 16:
                    pc = r[a]  # jr
                elif op == 3:
                    r[a] = (r[b] - r[c]) & M32  # subu
                elif op == 4:
                    r[a] = r[b] & r[c]
                elif op == 5:
                    r[a] = r[b] | r[c]
                elif op == 6:
                    r[a] = r[b] ^ r[c]
                elif op == 7:
                    r[a] = ~(r[b] | r[c]) & M32
                elif op == 9:
                    r[a] = int(r[b] < r[c])  # sltu
                elif op == 11:
                    r[a] = r[b] >> c  # srl
                elif op == 12:
                    r[a] = (s32(r[b]) >> c) & M32  # sra
                elif op == 13:
                    r[a] = (r[b] << (r[c] & 31)) & M32
                elif op == 14:
                    r[a] = r[b] >> (r[c] & 31)
                elif op == 15:
                    r[a] = (s32(r[b]) >> (r[c] & 31)) & M32
                elif op == 0:  # add
                    v = s32(r[b]) + s32(r[c])
                    if not -0x80000000 <= v <= 0x7FFFFFFF:
                        raise CpuError('add overflowed (use addu)')
                    r[a] = v & M32
                elif op == 2:  # sub
                    v = s32(r[b]) - s32(r[c])
                    if not -0x80000000 <= v <= 0x7FFFFFFF:
                        raise CpuError('sub overflowed (use subu)')
                    r[a] = v & M32
                elif op == 26:
                    r[a] = (s32(r[b]) * s32(r[c])) & M32  # mul
                elif op == 31:
                    r[a] = r[b] ^ c
                elif op == 32:
                    r[a] = int(s32(r[b]) < c)  # slti
                elif op == 33:
                    r[a] = int(r[b] < (c & M32))  # sltiu
                elif op == 36:
                    r[a] = self.load((r[b] + c) & M32, 2, True)
                elif op == 37:
                    r[a] = self.load((r[b] + c) & M32, 2)
                elif op == 38:
                    r[a] = self.load((r[b] + c) & M32, 1, True)
                elif op == 41:
                    self.store((r[b] + c) & M32, 2, r[a])
                elif op == 45:
                    if s32(r[a]) <= 0:
                        pc = c
                elif op == 46:
                    if s32(r[a]) > 0:
                        pc = c
                elif op == 47:
                    if s32(r[a]) < 0:
                        pc = c
                elif op == 48:
                    if s32(r[a]) >= 0:
                        pc = c
                elif op == 17:
                    t = r[b]
                    r[a] = pc
                    pc = t  # jalr
                elif op == 18:
                    v = s32(r[a]) * s32(r[b])
                    self.lo, self.hi = v & M32, (v >> 32) & M32
                elif op == 19:
                    v = r[a] * r[b]
                    self.lo, self.hi = v & M32, (v >> 32) & M32
                elif op in (20, 21):
                    x, y = (s32(r[a]), s32(r[b])) if op == 20 else (r[a], r[b])
                    if y == 0:
                        raise CpuError('division by zero')
                    q = abs(x) // abs(y) * (1 if (x < 0) == (y < 0) else -1)
                    self.lo, self.hi = q & M32, (x - q * y) & M32
                elif op == 22:
                    r[a] = self.hi
                elif op == 23:
                    r[a] = self.lo
                elif op == 24:
                    self.hi = r[a]
                elif op == 25:
                    self.lo = r[a]
                elif op == 51:  # syscall
                    self.pc = pc
                    r[0] = 0
                    if self.syscall():
                        self.halted = True
                        break
                    pc = self.pc
                elif op == 52:
                    raise CpuError('break')
                r[0] = 0
        finally:
            self.pc = pc
            self.count += ran
        return ran

    def syscall(self):
        """Returns True if the program should stop."""
        r = self.r
        v = r[2]
        if v == 10 or v == 17:
            return True
        if v == 1:
            self.out.append(str(s32(r[4])))
        elif v == 11:
            self.out.append(chr(r[4] & 0xFF))
        elif v == 34:
            self.out.append(f'0x{r[4]:08x}')
        elif v == 35:
            self.out.append(f'{r[4]:032b}')
        elif v == 36:
            self.out.append(str(r[4]))
        elif v == 4:
            a, s = r[4], []
            while len(s) < 1000:
                b = self.load(a, 1)
                if not b:
                    break
                s.append(chr(b))
                a += 1
            self.out.append(''.join(s))
        elif v == 30:
            r[4] = (self.count // 1000) & M32
            r[5] = 0  # "milliseconds": a thousand instructions each
        elif v == 32:
            pass  # sleep: nothing to wait for here
        elif v == 41:
            r[4] = (self.count * 2654435761) & M32  # a random int
        elif v == 42:
            r[4] = (self.count * 2654435761) % max(1, r[5])
        else:
            raise CpuError(f'system call {v} is not available on this computer')
        if len(self.out) > 200:
            del self.out[:-200]
        return False

    def call(self, label, args=(), budget=2_000_000):
        """Call a subroutine as jal would, with $a0.. set; run until it returns. Returns $v0."""
        if label not in self.p.labels:
            raise CpuError(f'there is no label "{label}"')
        r = self.r
        for i, v in enumerate(args):
            r[4 + i] = v & M32
        r[31] = 0xDEAD0000
        self.pc = self.p.labels[label]
        self.halted = False
        left = budget
        while not self.halted and left > 0:
            left -= self.run(min(left, 100000))
        if not self.halted:
            raise CpuError(f'{label} did not return within {budget:,} instructions')
        if self.pc != 0xDEAD0000:
            raise CpuError(f'{label} ended the program instead of returning (jr $ra)')
        return r[2]
