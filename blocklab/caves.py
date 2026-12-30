"""What makes a cave easy to get lost in: a warren of narrow passages, and stone that drips.

The warren is a net of points on three levels, joined by winding passages that fork, meet again, climb from one level
to the next or stop at a dead end. It runs through the big caverns of a land (land.py), so they're all joined many ways.
"""

import numpy as np

from .noise import hash3, hash3_v, noise2_v

STEP = 23  # blocks from one point of the net to the next
LEVELS = (9, 20, 31)
SIDE = 10  # points out from the middle
known = {}  # the ones made already: every copy of a world has the same


def warren(seed, out, reach):
    """Every passage as straight pieces: (starts, ends, half widths, heights) as arrays. out(x, z): how far out a place
    is; there are none past reach.
    """
    if (seed, reach) in known:
        return known[seed, reach]
    S = seed + 733
    roll = lambda i, j, k, n: hash3(i * 8 + k, n, j, S)
    nodes = {}
    for k, level in enumerate(LEVELS):
        for i in range(-SIDE, SIDE + 1):
            for j in range(-SIDE, SIDE + 1):
                x = i * STEP + (roll(i, j, k, 1) - 0.5) * 15 + (STEP / 2 if k == 1 else 0)
                z = j * STEP + (roll(i, j, k, 2) - 0.5) * 15 + (STEP / 2 if k == 1 else 0)
                if float(out(np.array(x), np.array(z))) < reach:
                    nodes[i, j, k] = np.array([x, level + (roll(i, j, k, 3) - 0.5) * 6, z])
    P, Q, W, H = [], [], [], []

    def dig(a, b, i, j, k, n):
        """A winding way from a to b."""
        d = b - a
        long = np.hypot(d[0], d[2])
        side = np.array([-d[2], 0, d[0]]) / (long or 1)
        r = lambda m: roll(i, j, k, n * 16 + m)
        wide, high = 1.45 + 0.75 * r(0) ** 2, 2.6 + 1.3 * r(1)
        way = [a]
        for m in range(1, 4):
            bend = (r(1 + m) - 0.5) * min(20, long * 0.8)
            way.append(a + d * (m / 4) + side * bend + np.array([0, (r(5 + m) - 0.5) * 2, 0]))
        way.append(b)
        for p, q in zip(way, way[1:]):
            P.append(p), Q.append(q), W.append(wide), H.append(high)

    for (i, j, k), a in nodes.items():
        for n, (to, often) in enumerate(
            (
                ((i + 1, j, k), 0.66),
                ((i, j + 1, k), 0.66),
                ((i + 1, j + 1, k), 0.2),
                ((i + 1, j, k + 1), 0.24),  # up a level
                ((i, j - 1, k + 1), 0.24),
            )
        ):
            if to in nodes and roll(i, j, k, 10 + n) < often:
                dig(a, nodes[to], i, j, k, 2 + n)
        if roll(i, j, k, 20) < 0.4:  # one that goes nowhere
            t, far = roll(i, j, k, 21) * 6.283, 9 + 9 * roll(i, j, k, 22)
            dig(a, a + np.array([np.cos(t) * far, 0, np.sin(t) * far]), i, j, k, 8)
        if roll(i, j, k, 23) < 0.2:  # a small room
            P.append(a), Q.append(a + np.array([0.1, 0, 0])), W.append(3.2 + 2 * roll(i, j, k, 24)), H.append(4.0)
    got = known[seed, reach] = np.array(P), np.array(Q), np.array(W), np.array(H)
    return got


def dig_warren(pieces, X, Y, Z, seed):
    """Which of a chunk's blocks (128, 256) are open for the warren."""
    P, Q, W, H = pieces
    air = np.zeros(X.shape, bool)
    x, z = X[0].astype(float), Z[0].astype(float)
    far = 9
    near = (
        (np.minimum(P[:, 0], Q[:, 0]) < x.max() + far)
        & (np.maximum(P[:, 0], Q[:, 0]) > x.min() - far)
        & (np.minimum(P[:, 2], Q[:, 2]) < z.max() + far)
        & (np.maximum(P[:, 2], Q[:, 2]) > z.min() - far)
    )
    if not near.any():
        return air
    # the ground is pushed about a little, so nothing runs straight
    x = x + (noise2_v(x / 11, z / 11, seed + 741) - 0.5) * 5
    z = z + (noise2_v(X[0] / 11, z / 11, seed + 743) - 0.5) * 5
    rough = noise2_v(X[0] / 3.1, Z[0] / 3.1, seed + 747)
    ys = np.arange(X.shape[0])[:, None]
    for i in np.flatnonzero(near):
        p, q = P[i], Q[i]
        dx, dz = q[0] - p[0], q[2] - p[2]
        t = np.clip(((x - p[0]) * dx + (z - p[2]) * dz) / (dx * dx + dz * dz), 0, 1)
        off = np.hypot(x - p[0] - t * dx, z - p[2] - t * dz)
        here = np.flatnonzero(off < W[i] + (rough - 0.4) * 0.9)
        if not len(here):
            continue
        floor = p[1] + t[here] * (q[1] - p[1])
        top = floor + H[i] * (1 - 0.35 * (off[here] / (W[i] + 0.6)) ** 2) + rough[here] * 0.9
        air[:, here] |= (ys >= np.round(floor)) & (ys < np.round(top))
    return air


def drips(data, x0, z0, seed, B, below):
    """Stalactites, with stalagmites under some, in a chunk's caves (data: ids by x + z*16 + y*256). below: the height
    in each column that they stay under.
    """
    if 'stalactite' not in B:
        return
    d = data.reshape(128, 256)
    stone = np.zeros(max(B.values()) + 1, bool)
    stone[
        [B[n] for n in ('stone', 'granite', 'andesite', 'diorite', 'limestone', 'slate', 'marble', 'shale') if n in B]
    ] = 1
    y = np.arange(127)[:, None]
    roof = (d[:-1] == 0) & stone[d[1:]] & (y < below[None, :]) & (y > 4)
    ys, cols = np.nonzero(roof)
    if not len(ys):
        return
    x, z = x0 + (cols & 15), z0 + (cols >> 4)
    damp = noise2_v(x / 13, z / 13, seed + 751)  # they come in groups, where the water gets through
    r = hash3_v(x, ys, z, seed + 753)
    for y, c, k in zip(*(v[r < np.where(damp > 0.62, 0.16, 0.012)].tolist() for v in (ys, cols, r))):
        f = y
        while f > 1 and d[f - 1, c] == 0:
            f -= 1
        high = y - f + 1
        if high < 3 or high > 24:
            continue
        d[y, c] = B['stalactite']
        if stone[d[f - 1, c]] and high > 3 and k * 1e4 % 1 < 0.55:
            d[f, c] = B['stalagmite']
