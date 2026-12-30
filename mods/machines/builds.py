"""Things the machines mod can build for you: each is {(dx, dy, dz): (block, meta)} around the ground block in its
middle.
"""

DEPTH = 10  # how far the shaft goes down, and
WATER = 3  # how deep the water in it is

SOFT = {'grass', 'dirt'}


def _pick(x, y, z, *choices):  # the same stone in the same place every time
    h = (x * 374761393 ^ y * 668265263 ^ z * 1274126177) & 0x7FFFFFFF
    return choices[(h ^ h >> 13) * 1103515245 % 1009 % len(choices)]


def well(look):
    """A round stone well with a slate roof: a pail on a rope over a pulley, and a crank on the rim. look(dx, dy, dz)
    says what's there now.
    """
    out = {}
    disc = [(x, z) for x in range(-2, 3) for z in range(-2, 3) if abs(x) + abs(z) < 4]
    shaft = {(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)}
    stone = lambda x, y, z: _pick(
        x, y, z, 'cobblestone', 'cobblestone', 'slate_rubble', 'cobblestone', 'andesite_rubble'
    )
    for x in range(-3, 4):  # clear the space above
        for z in range(-2, 3):
            for y in range(1, 8):
                out[x, y, z] = ('air', 0)
    for x in range(-4, 5):  # worn ground around it
        for z in range(-4, 5):
            if (x, z) in disc or x * x + z * z > 17 or look(x, 0, z) not in SOFT:
                continue
            out[x, 0, z] = (
                _pick(x, 5, z, 'gravel', 'cobblestone', 'gravel', 'andesite_rubble')
                if x * x + z * z < 11 or _pick(x, 9, z, 0, 1)
                else look(x, 0, z),
                0,
            )
            # the grass on top
            if look(x, 1, z) not in ('air', 'water') and (x, 1, z) not in out and look(x, 2, z) == 'air':
                out[x, 1, z] = ('air', 0)
    for x, z in disc:
        out[x, -DEPTH - 1, z] = (stone(x, -DEPTH, z), 0)
        for y in range(-DEPTH, 2):
            out[x, y, z] = (
                (stone(x, y, z), 0) if (x, z) not in shaft else ('water', 0) if y < WATER - DEPTH else ('air', 0)
            )
    # a way out for anyone who falls in
    for y in range(WATER - DEPTH, 2):
        out[0, y, 1] = ('ladder', 2)
    for x in (-2, 2):
        for z in (-1, 1):
            for y in (2, 3, 4):
                out[x, y, z] = ('spruce_fence', 0)
            out[x, 5, z] = ('spruce_planks', 0)
        out[x, 5, 0] = ('spruce_planks', 0)
        out[x, 6, 0] = ('spruce_planks', 0)
    # the beam the pulley hangs from
    for x in (-1, 0, 1):
        out[x, 5, 0] = ('spruce_planks', 0)
    for x in range(-3, 4):
        for z, m in ((1, 0), (-1, 2)):
            out[x, 5, 2 * z] = ('slate_brick_stairs', m)
            out[x, 6, z] = ('slate_brick_stairs', m)
        out[x, 7, 0] = ('slate_brick_slab', 0)
    out[-2, 2, 0] = ('lantern', 0)
    out[0, 3, 0] = ('wooden_pail', 0)
    out[0, 4, 0] = ('machines:pulley', 1)
    out[2, 2, 0] = ('machines:crank', 3)
    return out
