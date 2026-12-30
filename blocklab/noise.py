"""Seeded value noise and fractal sums for world generation.

Every function has two forms that give identical results: a plain one for single numbers, and one ending in
_v that works on whole numpy arrays at once (used to generate a chunk's 256 columns or 32,768 cells together).
The arithmetic copies the original JavaScript exactly (32-bit integer hashing, the same order of floating-point
operations), so a seed makes the same world it always has.
"""

import math
import numpy as np

M32 = 0xFFFFFFFF
INV32 = 1.0 / 4294967296.0


def hash3(x, y, z, s):
    """A fixed random number in [0, 1) for an integer position and seed."""
    h = ((x * 374761393) ^ (y * 668265263) ^ (z * 1274126177) ^ (s * 1442695041)) & M32
    h = ((h ^ (h >> 13)) * 1274126177) & M32
    h ^= h >> 16
    return h * INV32


def hash3_v(x, y, z, s):
    x = np.asarray(x, dtype=np.int64)
    y = np.asarray(y, dtype=np.int64)
    z = np.asarray(z, dtype=np.int64)
    s = np.int64(s) if np.isscalar(s) else np.asarray(s, dtype=np.int64)
    h = ((x * 374761393) & M32) ^ ((y * 668265263) & M32) ^ ((z * 1274126177) & M32) ^ ((s * 1442695041) & M32)
    h = ((h ^ (h >> 13)) * 1274126177) & M32
    h ^= h >> 16
    return h.astype(np.float64) * INV32


def fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def lerp(a, b, t):
    return a + (b - a) * t


def clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def smooth(a, b, x):
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def smooth_v(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def noise2(x, z, s):
    xi, zi = math.floor(x), math.floor(z)
    u, v = fade(x - xi), fade(z - zi)
    a, b = hash3(xi, 0, zi, s), hash3(xi + 1, 0, zi, s)
    c, d = hash3(xi, 0, zi + 1, s), hash3(xi + 1, 0, zi + 1, s)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def noise2_v(x, z, s):
    xf, zf = np.floor(x), np.floor(z)
    xi, zi = xf.astype(np.int64), zf.astype(np.int64)
    u, v = fade(x - xf), fade(z - zf)
    a, b = hash3_v(xi, 0, zi, s), hash3_v(xi + 1, 0, zi, s)
    c, d = hash3_v(xi, 0, zi + 1, s), hash3_v(xi + 1, 0, zi + 1, s)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def noise3(x, y, z, s):
    xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
    u, v, w = fade(x - xi), fade(y - yi), fade(z - zi)
    x00 = lerp(hash3(xi, yi, zi, s), hash3(xi + 1, yi, zi, s), u)
    x10 = lerp(hash3(xi, yi + 1, zi, s), hash3(xi + 1, yi + 1, zi, s), u)
    x01 = lerp(hash3(xi, yi, zi + 1, s), hash3(xi + 1, yi, zi + 1, s), u)
    x11 = lerp(hash3(xi, yi + 1, zi + 1, s), hash3(xi + 1, yi + 1, zi + 1, s), u)
    return lerp(lerp(x00, x10, v), lerp(x01, x11, v), w)


def noise3_v(x, y, z, s):
    xf, yf, zf = np.floor(x), np.floor(y), np.floor(z)
    xi, yi, zi = xf.astype(np.int64), yf.astype(np.int64), zf.astype(np.int64)
    u, v, w = fade(x - xf), fade(y - yf), fade(z - zf)
    x00 = lerp(hash3_v(xi, yi, zi, s), hash3_v(xi + 1, yi, zi, s), u)
    x10 = lerp(hash3_v(xi, yi + 1, zi, s), hash3_v(xi + 1, yi + 1, zi, s), u)
    x01 = lerp(hash3_v(xi, yi, zi + 1, s), hash3_v(xi + 1, yi, zi + 1, s), u)
    x11 = lerp(hash3_v(xi, yi + 1, zi + 1, s), hash3_v(xi + 1, yi + 1, zi + 1, s), u)
    return lerp(lerp(x00, x10, v), lerp(x01, x11, v), w)


def fbm2(x, z, octaves, s):
    total, amp, f, norm = 0.0, 1.0, 1.0, 0.0
    for i in range(octaves):
        total += noise2(x * f, z * f, s + i * 101) * amp
        norm += amp
        amp *= 0.5
        f *= 2
    return total / norm


def fbm2_v(x, z, octaves, s):
    total, amp, f, norm = 0.0, 1.0, 1.0, 0.0
    for i in range(octaves):
        total = total + noise2_v(x * f, z * f, s + i * 101) * amp
        norm += amp
        amp *= 0.5
        f *= 2
    return total / norm


def js_round(v):
    """JavaScript's Math.round: halves round up."""
    return math.floor(v + 0.5)


class Rng:
    """The seeded random numbers every world rule uses (mulberry32, same sequence as the JavaScript version).
    Use world.random(), never Python's random module, so a world run can be repeated exactly."""

    def __init__(self, seed=1):
        self.state = seed & M32

    def __call__(self):
        a = (self.state + 0x6D2B79F5) & M32
        self.state = a
        t = ((a ^ (a >> 15)) * (1 | a)) & M32
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & M32)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) * INV32

    def get_state(self):
        a = self.state
        return a - 0x100000000 if a & 0x80000000 else a  # as a signed 32-bit number, like the JavaScript saves

    def set_state(self, s):
        self.state = int(s) & M32
