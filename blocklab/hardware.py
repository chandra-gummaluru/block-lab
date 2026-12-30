"""What a program on the computer sees: the radio, the keyboard and the screen, each at an address of its own.

Memory-mapped I/O (the addresses in Lab 7's book):
    RXREADY 0xFFFF0000  RXDATA 0xFFFF0004  TXREADY 0xFFFF0008  TXDATA 0xFFFF000C
    KBREADY 0xFFFF0010  KBDATA 0xFFFF0014  SCREEN 0xFFFF8000 (64 x 64 words, 0x00RRGGBB, row by row)

The computer that runs the program is in builtin/outpost/computer.py. The language it's written in comes from a mod
(mods/assembly; see ModAPI.language).
"""

import random

BYTE_EVERY = 2500  # instructions between bytes from the robot
GAP = 200000  # instructions between the end of one picture and the start of the next
TX_BUSY = 1000  # instructions the radio takes to send a byte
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


class Fault(Exception):
    """A program did something it can't: str() says what, for the person who wrote it."""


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
        raise Fault(f'nothing to read at address 0x{addr:08X}')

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
            raise Fault(f'address 0x{addr:08X} can only be read')
        raise Fault(f'nothing to write at address 0x{addr:08X}')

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
