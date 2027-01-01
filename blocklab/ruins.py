"""Old ruins in the woods and fields: low walls, a floor with holes in it, and a chest that nobody has opened. What's in the chest is
decided when somebody does. Only in worlds made since there were any (their setting 'ruins').

The notes in them say how something works that's worth trying.
"""

import random

from .noise import hash3

OFTEN = 0.03  # of all chunks, where the ground is flat enough
SIZE = 7

NOTES = [
    ('Two keys', 'Put two key switches far apart and wire both to an AND gate, and the AND gate to a strong gate. Nobody can hold two keys, so it takes two people to open it.'),
    ('Keep the line moving', 'A sensor beside a belt gives a 1 when something passes. Through a NOT gate, it stops the belt before it and lets one thing go at a time.'),
    ('Which way it went', 'A rail sensor sees that a cart passes, but not which way. Two sensors in a row tell you: look at which one was 1 first, and keep that in a flip-flop.'),
    ('Counting carts', 'A counter chip on a rail sensor counts the carts that went by. Two outputs of it make four numbers, enough to send every fourth cart to another track.'),
    ('Good iron', 'Hammer it when the forge glows orange, not when it is white. One of you at the bellows and one with the hammer is much quicker than running between them.'),
    ('Sweet fruit', 'We put a beehive by the pear trees and had twice as many pears. Light a fire beside the hive before you open it.'),
    ('The same field', 'Three harvests of wheat and the soil was tired. Peas or beans did it good, and so did compost. Now we change what we grow each time.'),
    ('Hearing them first', 'The dog knows a wolf is there long before we do. It took three pieces of meat before it came with us.'),
    ('Up the hill', 'A piston in the floor lifts whoever stands on it by one block. Five of them, each a little later than the last, make a slow lift. What tells them when?'),
    ('Winter food', 'Smoked meat keeps twenty times as long as fresh. Hang it over the campfire: that is four times as quick as in the wind.'),
]

# item, how many, and how often
LOOT = [
    ('iron_ingot', 1, 5, 0.6),
    ('steel_ingot', 1, 2, 0.35),
    ('copper_ingot', 1, 4, 0.5),
    ('arrow', 3, 8, 0.4),
    ('compass', 1, 1, 0.3),
    ('charcoal', 2, 6, 0.4),
    ('bandage', 1, 2, 0.3),
    ('apple_sapling', 1, 1, 0.2),
    ('pear_sapling', 1, 1, 0.2),
    ('cherry_sapling', 1, 1, 0.2),
    ('honey', 1, 2, 0.2),
    ('rails:rail', 4, 10, 0.3),
    ('rails:cart', 1, 1, 0.08),
    ('machines:belt', 2, 5, 0.25),
    ('machines:piston', 1, 1, 0.2),
    ('machines:hopper', 1, 1, 0.12),
    ('machines:pulley', 1, 1, 0.12),
    ('together:key_switch', 1, 2, 0.2),
    ('circuits:wire', 4, 12, 0.4),
]


def add(c):
    """The chest, and the notes. c: the Content that's being built (content.py)."""
    c.block(
        'old_chest',
        'Old Chest',
        {'top': {'pattern': 'chest_top', 'color': '#6e5c48'}, 'side': {'pattern': 'chest_side', 'color': '#6e5c48'}},
        hardness=1.5,
        tool='axe',
        container=9,
        facing=True,
    )
    for i, (title, text) in enumerate(NOTES, 1):
        c.item(f'old_note_{i}', f'Old note: {title}', stack=1, note=text)
        c.reg.items[f'old_note_{i}']['icon'] = {
            'pal': {'p': '#d9c79a', 'l': '#eadbb4', 'd': '#b8a270', 'k': '#5a4630'},
            'rows': ['', '...ppppppppp....', '..plllllllppp...', '..plkkkkklpppd..', '..plllllllllpd..', '..plkkkkkkklpd..', '..pllllllllpd...', '..plkkkkklllpd..', '..plllllllllpd..', '..plkkkkkkklpd..', '...pllllllllpd..', '..plkkkklllppd..', '..ppllllllpppd..', '...pppppppppd...', '....ddddddddd...', ''],
        }


def build(gen, d, m, x0, z0, top, bio, B):
    """One in this chunk, maybe. d, m: blocks and their meta [y, z, x]; top: the ground's height [z, x]."""
    S = gen.seed + 4177
    r = lambda k: hash3(x0 >> 4, k, z0 >> 4, S)
    if r(1) > OFTEN * (2 if gen.keys[int(bio[8, 8])] in ('forest', 'birch_forest', 'jungle', 'swamp') else 1):
        return
    a, b = 2 + int(r(2) * 6), 2 + int(r(3) * 6)
    ground = top[b : b + SIZE, a : a + SIZE]
    y = int(ground.min())
    if int(ground.max()) - y > 2:
        return
    here = d[y - 1 : y + 5, b : b + SIZE, a : a + SIZE]
    names = {gen.reg.blocks[i].name for i in set(here.reshape(-1).tolist())}
    # (the lie of the land is enough: no water over it, and no trunk in the way)
    if names & {'water', 'ice'} or any('log' in n for n in names):
        return
    q = lambda i, k, j: hash3(x0 + a + i, k, z0 + b + j, S)
    stones = [B[n] for n in ('cobblestone', 'cobblestone', 'cobblestone', 'stone')]
    for i in range(SIZE):
        for j in range(SIZE):
            h = int(top[b + j, a + i])
            edge = i in (0, SIZE - 1) or j in (0, SIZE - 1)
            for k in range(y + 1, y + 5):
                if k > h and gen.reg.cross[d[k, b + j, a + i]]:
                    d[k, b + j, a + i] = 0
            if not edge:
                if q(i, 1, j) < 0.7:
                    d[h, b + j, a + i] = B['cobblestone'] if q(i, 2, j) < 0.6 else B['planks']
                continue
            corner = i in (0, SIZE - 1) and j in (0, SIZE - 1)
            door = j == 0 and i == SIZE // 2
            high = 0 if door else int(q(i, 3, j) * 3.4) + corner
            for k in range(1, high + 1):
                d[h + k, b + j, a + i] = stones[int(q(i, 4 + k, j) * 4)]
            if high and d[h, b + j, a + i] == B['grass']:
                d[h, b + j, a + i] = B['dirt']  # (as under a tree: worldgen.py)
            if high and q(i, 9, j) < 0.45:
                d[h + high + 1, b + j, a + i] = B['moss']
    cx, cz = a + 1 + int(r(5) * 2) * (SIZE - 3), b + SIZE - 2
    h = int(top[cz, cx])
    d[h, cz, cx] = B['cobblestone']
    d[h + 1, cz, cx], m[h + 1, cz, cx] = B['old_chest'], 0


def loot(room, at):
    """What's in one that nobody has opened: slots."""
    items = room.registry.items
    rng = random.Random(f'{room.world.seed},{at}')
    got = [{'item': f'old_note_{rng.randint(1, len(NOTES))}', 'count': 1}]
    for item, lo, hi, often in LOOT:
        if item in items and rng.random() < often and len(got) < 8:
            got.append({'item': item, 'count': min(items[item].get('stack', 64), rng.randint(lo, hi))})
    slots = got + [None] * (9 - len(got))
    rng.shuffle(slots)
    return slots
