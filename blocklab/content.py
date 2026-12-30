"""BlockLab's real-world materials, generated as families: each material comes in several forms (a stone as a natural
block, rubble, polished, bricks, and each of those as a slab, stairs and a wall), with recipes for the workstation that
makes each form, and a texture description the browser paints (a pattern and a base colour).

Everything here is real: wood species, rock types, fired clay, concrete, glass, dyes made from real plants and minerals.
Block names are stable (saved worlds store names), so families can grow; ids are just positions in the list.

Workstation recipes are {"station": name, "in": [[item, count], ...], "out": [item, count]}. The crafting table keeps
its shaped recipes (recipes.json).
"""

from . import kitchen

# ----- wood: real species. The first five grow in the world already (their logs exist under these names). -----
WOODS = [
    # name, display, log block (existing) or None, bark colour, plank colour, planks block name (existing) or None
    ('oak', 'Oak', 'log', '#6b4a2e', '#b58d66', 'planks'),
    ('birch', 'Birch', 'birch_log', '#e6dfd1', '#d9c391', None),
    ('spruce', 'Spruce', 'spruce_log', '#4a3524', '#8a6440', None),
    ('mahogany', 'Mahogany', 'jungle_log', '#5a3a26', '#8e4a32', None),
    ('acacia', 'Acacia', 'acacia_log', '#6e6258', '#b8643a', None),
    ('pine', 'Pine', None, '#5c4632', '#d6b27a', None),
    ('maple', 'Maple', None, '#7a6a5a', '#dcc09a', None),
    ('cherry', 'Cherry', None, '#4e2e2a', '#b86e52', None),
    ('walnut', 'Walnut', None, '#3e2e24', '#6e4c34', None),
    ('ash', 'Ash', None, '#8a8070', '#d8c8a4', None),
    ('beech', 'Beech', None, '#8e8a84', '#d2a882', None),
    ('cedar', 'Cedar', None, '#7a4a32', '#c0784c', None),
    ('teak', 'Teak', None, '#6a5640', '#a87a46', None),
    ('larch', 'Larch', None, '#5e4434', '#c89060', None),
]

# ----- rock: real rock types. 'stone' (the grey rock the world is made of) keeps its existing blocks. -----
STONES = [
    # name, display, colour, existing natural / rubble / bricks blocks
    ('stone', 'Stone', '#8c8c8c', ('stone', 'cobblestone', 'stone_bricks')),
    ('granite', 'Granite', '#a0746a', None),
    ('diorite', 'Diorite', '#c8c6c2', None),
    ('andesite', 'Andesite', '#848786', None),
    ('basalt', 'Basalt', '#45474c', None),
    ('limestone', 'Limestone', '#d6ceb4', None),
    ('sandstone', 'Sandstone', '#d8c48e', None),
    ('red_sandstone', 'Red Sandstone', '#b8643c', None),
    ('marble', 'Marble', '#e8e6e2', None),
    ('slate', 'Slate', '#4e5662', None),
    ('shale', 'Shale', '#6a625a', None),
]

# Real colours of dyed things, and the real source of each dye (all from things already in the world).
DYES = [
    ('white', 'White', '#f0eee8', 'limestone'),  # lime: burnt limestone
    ('black', 'Black', '#25232a', 'coal'),  # carbon black
    ('red', 'Red', '#b8352e', 'flower_red'),  # poppy-like red flowers
    ('yellow', 'Yellow', '#e8c234', 'flower_yellow'),
    ('blue', 'Blue', '#3a5cb8', 'flower_blue'),  # woad / cornflower
    ('green', 'Green', '#4e7a34', 'cactus'),
    ('brown', 'Brown', '#7a5232', 'nuts'),  # walnut hulls
    ('orange', 'Orange', '#e0782c', None),  # red + yellow
    ('purple', 'Purple', '#7a3e9a', None),  # red + blue
    ('grey', 'Grey', '#808080', None),  # black + white
    ('light_blue', 'Light Blue', '#7aaee0', None),  # blue + white
    ('pink', 'Pink', '#e894ac', None),  # red + white
]
# Metals: real ores (and the mineral each comes from), pure metals and alloys. colour, ore mineral colour, the
# pickaxe tier needed to mine the ore, and tools: None (too soft or too precious) or (tier, speed, durability).
METALS = [
    # name, display, colour, ore (mineral colour, tier, depth range, display) or None for alloys, tools
    ('copper', 'Copper', '#c8784a', ('#3e9a6a', 2, (24, 80), 'Copper Ore'), (2, 4.5, 100)),  # malachite, green
    ('tin', 'Tin', '#c4c8cc', ('#5a4a42', 2, (8, 56), 'Tin Ore'), None),  # cassiterite, dark brown
    ('zinc', 'Zinc', '#a6b0ba', ('#9a8a5a', 2, (8, 56), 'Zinc Ore'), None),  # sphalerite, resin brown
    ('lead', 'Lead', '#6c7380', ('#a0a8b4', 2, (4, 44), 'Lead Ore'), None),  # galena, silvery cubes
    ('silver', 'Silver', '#d8dce4', ('#e8ecf2', 3, (4, 36), 'Silver Ore'), None),
    ('gold', 'Gold', '#e8c040', ('#f0c830', 3, (2, 30), 'Gold Ore'), None),
    ('iron', 'Iron', '#c8c8d0', None, None),  # ore and tools already exist
    ('bronze', 'Bronze', '#b07a3c', None, (3, 5.5, 220)),  # copper and tin
    ('brass', 'Brass', '#d4ae48', None, None),  # copper and zinc
    ('steel', 'Steel', '#98a2b0', None, (4, 8, 500)),  # iron and carbon
]
ALLOYS = {  # furnace: what goes in for one batch, and how many ingots come out
    'bronze': ([('copper_ingot', 3), ('tin_ingot', 1)], 4),
    'brass': ([('copper_ingot', 2), ('zinc_ingot', 1)], 3),
    'steel': ([('iron_ingot', 1), ('coal', 1)], 1),  # carbon from coal, as in a cementation furnace
}
WIRE = ('copper', 'iron')  # wire that something is made with
# and wire that nothing is: still there for whoever has some, but not on any list
OLD_WIRE = ('steel', 'silver', 'gold', 'brass')
NAILS = ('iron', 'steel', 'copper')

# Furniture and fixtures: each is a few boxes, in sixteenths of a block, drawn with the back of the thing at -z (the
# far side as you place it). model: boxes; open: the boxes when opened (doors, gates); door: two blocks tall; flip:
# placed against a ceiling it hangs from the top (trapdoors); wall: hangs on the wall you click (ladders).
# paint: which texture each box wears

# a campfire: a ring of stones, a bed of embers, and four logs across it (the flames are the browser's: effects.js)
_RING = [
    [1, 0, 1, 4, 2.5, 4],
    [6, 0, 0, 9, 2, 2.5],
    [11, 0, 1, 15, 3, 4],
    [13.5, 0, 6, 16, 2, 9.5],
    [12, 0, 12, 15, 2.5, 15],
    [6.5, 0, 13.5, 10, 3, 16],
    [1, 0, 12, 4, 2, 15],
    [0, 0, 6, 2.5, 3, 10],
]
_LOGS = [[3, 0.8, 4.5, 13, 3.3, 7], [3, 0.8, 9, 13, 3.3, 11.5], [4.5, 3.3, 3, 7, 5.6, 13], [9, 3.3, 3, 11.5, 5.6, 13]]
_BED = [*_RING, [2.5, 0, 2.5, 13.5, 0.8, 13.5]]
_ENDS = [[4, 0.8, 6.5, 9, 2.4, 8.3], [7.5, 0.8, 8.2, 12, 2.2, 9.8]]  # burnt down to a couple of ends
# two more laid across the top, and so on up
_MORE = [[3.4, 5.6, 4.6, 12.6, 7.7, 6.8], [3.4, 5.6, 9.2, 12.6, 7.7, 11.4]]
_FULL = [*_MORE, [4.9, 7.7, 3.8, 7, 9.6, 12.2], [9, 7.7, 3.8, 11.1, 9.6, 12.2], [4.2, 9.6, 7, 11.8, 11.4, 9]]
# stages: how it looks for each value of meta >> 2. For a fire that's how much wood is on it: some, hardly any, more,
# all it can take (fires.py)
FIRE = {
    'boxes': [*_BED, *_LOGS],
    'stages': [[*_BED, *_LOGS], [*_BED, *_ENDS], [*_BED, *_LOGS, *_MORE], [*_BED, *_LOGS, *_FULL]],
    'paint': ['side'] * 8 + ['embers'] + ['log'] * 10,
}
PRESS = {'boxes': [[1, 0, 1, 15, 1, 15]], 'open': [[1, 0, 1, 15, 0.4, 15]]}
DOOR = {'boxes': [[0, 0, 0, 16, 16, 3]], 'open': [[0, 0, 0, 3, 16, 16]], 'door': True}
TRAPDOOR = {'boxes': [[0, 0, 0, 16, 3, 16]], 'open': [[0, 0, 0, 16, 16, 3]], 'flip': True}
GATE = {
    'boxes': [[0, 0, 7, 2, 15, 9], [14, 0, 7, 16, 15, 9], [2, 6, 7, 14, 9, 9], [2, 12, 7, 14, 15, 9]],
    'open': [[0, 0, 7, 2, 15, 9], [14, 0, 7, 16, 15, 9], [0, 6, 9, 2, 15, 15], [14, 6, 9, 16, 15, 15]],
    'gate': True,
}
LADDER = {
    'boxes': [
        [1, 0, 0, 3, 16, 2],
        [13, 0, 0, 15, 16, 2],
        [3, 2, 0, 13, 3, 1],
        [3, 6, 0, 13, 7, 1],
        [3, 10, 0, 13, 11, 1],
        [3, 14, 0, 13, 15, 1],
    ],
    'wall': True,
}
# a sign hangs on the wall you click, or stands on a post on the ground ('head'); what's written on it is kept with
# the world (World.signs)
SIGN = {
    'boxes': [[0, 3, 0, 16, 13, 1]],
    'head': [[0, 6, 7, 16, 16, 9], [7, 0, 7, 9, 6, 9]],
    'wall': True,
    'stands': True,
}
# a name plate: a small sign, hung just over what it names
PLATE = {'boxes': [[1, 0, 0, 15, 6, 1]], 'wall': True}
TABLE = {
    'boxes': [
        [0, 13, 0, 16, 16, 16],
        [1, 0, 1, 3, 13, 3],
        [13, 0, 1, 15, 13, 3],
        [1, 0, 13, 3, 13, 15],
        [13, 0, 13, 15, 13, 15],
    ]
}
CHAIR = {
    'boxes': [
        [2, 7, 2, 14, 9, 14],
        [2, 9, 2, 14, 16, 4],
        [2, 0, 2, 4, 7, 4],
        [12, 0, 2, 14, 7, 4],
        [2, 0, 12, 4, 7, 14],
        [12, 0, 12, 14, 7, 14],
    ]
}
BENCH = {'boxes': [[0, 7, 3, 16, 9, 13], [1, 0, 4, 3, 7, 12], [13, 0, 4, 15, 7, 12]]}
# shelf: it hangs over what's under it, except right on a slab
SHELVES = {
    'boxes': [
        [0, 0, 0, 1, 16, 16],
        [15, 0, 0, 16, 16, 16],
        [1, 0, 0, 15, 16, 1],
        [1, 0, 1, 15, 1, 16],
        [1, 5, 1, 15, 6, 16],
        [1, 10, 1, 15, 11, 16],
        [1, 15, 1, 15, 16, 16],
    ],
    'shelf': True,
}
# open: what's left when the lid's up, which swings on its back edge (the browser's boxes.js)
CHEST = {
    'boxes': [[1, 0, 1, 15, 14, 15]],
    'open': [
        [1, 0, 1, 15, 1, 15],
        [1, 1, 1, 2, 9, 15],
        [14, 1, 1, 15, 9, 15],
        [2, 1, 1, 14, 9, 2],
        [2, 1, 14, 14, 9, 15],
    ],
    'lid': [1, 9, 1, 15, 14, 15],
}
BARREL = {
    'boxes': [[0, 0, 0, 16, 16, 16]],
    'open': [
        [0, 0, 0, 16, 1, 16],
        [0, 1, 0, 2, 14, 16],
        [14, 1, 0, 16, 14, 16],
        [2, 1, 0, 14, 14, 2],
        [2, 1, 14, 14, 14, 16],
    ],
    'lid': [0, 14, 0, 16, 16, 16],
}
# what's in it, where you can see it: spots for the middle of each thing's foot, seen from the front; slots: which
# slots, in order; pack: no gaps between them
ON_SHELVES = {'spots': [[x, y, 11] for y in (11, 6, 1) for x in (3.4, 8, 12.6)], 'slots': list(range(9)), 'size': 3.9}
BOOKCASE = {
    'boxes': [
        [0, 0, 0, 1, 16, 16],
        [15, 0, 0, 16, 16, 16],
        [1, 0, 0, 15, 16, 1],
        [1, 0, 1, 15, 1, 16],
        [1, 7.5, 1, 15, 8.5, 16],
        [1, 15, 1, 15, 16, 16],
    ],
    'shelf': True,
}
# books: they stand close together, in rows this high up, with this many slots in each
ON_BOOKSHELF = {
    'spots': [[2.6 + 2.7 * i, y, 13.6] for y, n in ((8.5, 5), (1, 4)) for i in range(n)],
    'slots': list(range(9)),
    'size': 2.6,
    'books': [[8.5, 5], [1, 4]],
}
ON_TOP = {'slots': [*range(7, 13), *range(1, 7)], 'pack': True, 'lie': True}
# bed: two blocks long, like a door is two blocks tall: boxes for the foot, head for the half with the pillow (meta
# 8), further on.
# paint: which texture each box wears, by its number in boxes and in head (the rest wear the block's own).
BED = {
    'boxes': [
        [0, 0, 14, 16, 10, 16],
        [0, 3, 0, 16, 5, 14],
        [1, 5, 0, 15, 7, 14],
        [0, 7, 0, 16, 9, 14],
        [0, 5, 0, 1, 7, 14],
        [15, 5, 0, 16, 7, 14],
    ],
    'paint': ['wood', 'wood', 'sheet', 'top', 'top', 'top'],
    'head': [
        [0, 0, 0, 16, 14, 2],
        [0, 3, 2, 16, 5, 16],
        [1, 5, 2, 15, 8, 9],
        [3, 8, 3, 13, 10, 8],
        [0, 5, 9, 16, 9, 16],
        [0, 7, 8, 16, 10, 11],
    ],
    'headPaint': ['wood', 'wood', 'sheet', 'sheet', 'top', 'sheet'],
    'bed': True,
}
BEDROLL = {
    'boxes': [[1, 0, 0, 15, 2, 16], [2, 2, 0, 14, 4, 14]],
    'paint': ['mat', 'top'],
    'head': [[1, 0, 0, 15, 2, 16], [2, 2, 8, 14, 4, 16], [3, 2, 2, 13, 5, 7], [2, 2, 7, 14, 5, 10]],
    'headPaint': ['mat', 'top', 'sheet', 'sheet'],
    'bed': True,
}
# the horn points away from you when you put it down: a foot, a waist, the face on top, and the horn, a little lower
# and thinner to its tip
ANVIL = {
    'boxes': [
        [2, 0, 3, 14, 3, 13],
        [3, 3, 4, 13, 4, 12],
        [5, 4, 5, 11, 8, 11],
        [4, 8, 4, 12, 9, 13],
        [3, 9, 4, 13, 14, 16],
        [4, 10, 2, 12, 14, 4],
        [5, 11, 1, 11, 14, 2],
        [6, 12, 0, 10, 14, 1],
    ]
}
ARMCHAIR = {
    'boxes': [
        [1, 3, 2, 15, 7, 15],
        [1, 3, 0, 15, 16, 4],
        [0, 3, 3, 3, 11, 15],
        [13, 3, 3, 16, 11, 15],
        [3, 7, 4, 13, 9, 15],
        [1, 0, 1, 3, 3, 3],
        [13, 0, 1, 15, 3, 3],
        [1, 0, 12, 3, 3, 14],
        [13, 0, 12, 15, 3, 14],
    ],
    'paint': ['top'] * 4 + ['seat'] + ['wood'] * 4,
}
_POT = [[5, 0, 5, 11, 5, 11], [4, 5, 4, 12, 7, 12], [5, 7, 5, 11, 7.4, 11]]
POTTED_FLOWER = {
    'boxes': [
        *_POT,
        [7.5, 7, 7.5, 8.5, 12, 8.5],
        [4.5, 8, 7, 7.5, 9, 9],
        [8.5, 9.4, 7, 11.5, 10.4, 9],
        [7, 8.6, 8.5, 9, 9.6, 11.5],
        [6.9, 12, 5.4, 9.1, 13.3, 10.6],
        [5.4, 12, 6.9, 10.6, 13.3, 9.1],
        [7.2, 12.8, 7.2, 8.8, 14, 8.8],
    ],
    'paint': ['side', 'side', 'soil'] + ['leaf'] * 4 + ['bloom', 'bloom', 'heart'],
}
POTTED_FERN = {
    'boxes': [
        *_POT,
        [7, 7, 7, 9, 13, 9],
        [3, 9, 7, 7, 10.2, 9],
        [9, 10, 7, 13, 11.2, 9],
        [7, 9.6, 3, 9, 10.8, 7],
        [7, 8.8, 9, 9, 10, 13],
        [2, 7.6, 7.2, 3.6, 9.4, 8.8],
        [12.4, 8.6, 7.2, 14, 10.4, 8.8],
        [7.2, 8.2, 2, 8.8, 10, 3.6],
        [7.2, 7.4, 12.4, 8.8, 9.2, 14],
        [5, 12, 6, 11, 13.2, 10],
        [6.5, 13, 6.5, 9.5, 15.4, 9.5],
    ],
    'paint': [
        'side',
        'side',
        'soil',
        'leaf',
        'bloom',
        'leaf',
        'bloom',
        'leaf',
        'leaf',
        'bloom',
        'leaf',
        'bloom',
        'bloom',
        'leaf',
    ],
}
CHART = {'boxes': [[0, 0, 0, 16, 16, 1]], 'wall': True}
PICTURE = {'boxes': [[1, 2, 0, 15, 14, 1]], 'wall': True}
LANTERN = {'boxes': [[5, 0, 5, 11, 8, 11], [6, 8, 6, 10, 10, 10]]}

# Crops: name, display, how it grows (the picture), leaf colour, crop colour, what you harvest, its display, food,
# and whether you plant seeds or the crop itself (seed potatoes, onion sets, bean seeds). Where it grows wild.
CROPS = [
    ('wheat', 'Wheat', 'grain', '#7a9a40', '#d8b850', 'wheat', 'Wheat', None, 'seeds', ('plains',)),
    ('barley', 'Barley', 'grain', '#80a048', '#d0b868', 'barley', 'Barley', None, 'seeds', ('plains', 'meadow')),
    ('oats', 'Oats', 'grain', '#7aa050', '#d8cc98', 'oats', 'Oats', None, 'seeds', ('plains', 'taiga')),
    ('rye', 'Rye', 'grain', '#6e9048', '#b8a868', 'rye', 'Rye', None, 'seeds', ('taiga', 'plains')),
    (
        'maize',
        'Maize',
        'stalk',
        '#4e9038',
        '#f0c838',
        'maize',
        'Maize Cob',
        {'food': 2, 'spoil': 5, 'cook': 'roasted_maize'},
        'seeds',
        ('savanna', 'jungle'),
    ),
    (
        'sunflower',
        'Sunflower',
        'sunflower',
        '#4e9038',
        '#f0c020',
        'sunflower_seeds',
        'Sunflower Seeds',
        {'food': 1, 'cook': 'roasted_sunflower_seeds'},
        'self',
        ('plains', 'savanna'),
    ),
    ('potato', 'Potato', 'root', '#4a8a3a', '#c8a060', 'potato', None, None, 'self', ()),
    ('carrot', 'Carrot', 'root', '#5a9a3a', '#e8802a', 'carrot', None, None, 'self', ()),
    (
        'onion',
        'Onion',
        'root',
        '#6aa848',
        '#d8a868',
        'onion',
        'Onion',
        {'food': 1, 'spoil': 20},
        'self',
        ('plains', 'forest'),
    ),
    (
        'garlic',
        'Garlic',
        'root',
        '#70a850',
        '#ece4d4',
        'garlic',
        'Garlic',
        {'food': 1, 'spoil': 30},
        'self',
        ('forest', 'plains'),
    ),
    (
        'sugar_beet',
        'Sugar Beet',
        'root',
        '#4e8a40',
        '#e8dcc0',
        'sugar_beet',
        'Sugar Beet',
        {'food': 1, 'spoil': 15},
        'seeds',
        ('plains',),
    ),
    (
        'cabbage',
        'Cabbage',
        'leafy',
        '#78a860',
        '#a8d088',
        'cabbage',
        'Cabbage',
        {'food': 3, 'spoil': 10},
        'seeds',
        ('forest', 'taiga'),
    ),
    (
        'lettuce',
        'Lettuce',
        'leafy',
        '#80c050',
        '#a8dc70',
        'lettuce',
        'Lettuce',
        {'food': 2, 'drink': 1, 'spoil': 4},
        'seeds',
        ('plains', 'forest'),
    ),
    (
        'tomato',
        'Tomato',
        'bush',
        '#4a8a3a',
        '#d8402a',
        'tomato',
        'Tomato',
        {'food': 2, 'drink': 1, 'spoil': 6},
        'seeds',
        ('jungle', 'savanna'),
    ),
    # raw kidney beans really are toxic
    (
        'beans',
        'Beans',
        'bush',
        '#4e9040',
        '#8a3a2a',
        'beans',
        'Kidney Beans',
        {'food': 1, 'poison': [0.6, 15]},
        'self',
        ('jungle', 'savanna'),
    ),
    (
        'peas',
        'Peas',
        'bush',
        '#5aa040',
        '#78c048',
        'peas',
        'Peas',
        {'food': 2, 'spoil': 5},
        'self',
        ('forest', 'plains'),
    ),
    (
        'pumpkin',
        'Pumpkin',
        'vine',
        '#4a8a3a',
        '#e07a20',
        'pumpkin',
        'Pumpkin',
        {'food': 2, 'spoil': 30},
        'seeds',
        ('savanna', 'plains'),
    ),
    ('flax', 'Flax', 'flower', '#6a9a50', '#7a90e0', 'flax_seeds', 'Flax Seeds', None, 'self', ('plains',)),
]
STAGES = 4  # a crop is 4 blocks: seedling, growing, nearly ready, ready to harvest

DYE_MIX = {
    'orange': ('red', 'yellow'),
    'purple': ('red', 'blue'),
    'grey': ('black', 'white'),
    'light_blue': ('blue', 'white'),
    'pink': ('red', 'white'),
}


def build(reg):
    """Add every family to the registry (after the base JSON)."""
    g = _Gen(reg)
    g.stations()
    g.woods()
    g.stones()
    g.clay()
    g.dyes()
    g.turf()
    g.wool_and_glass()
    g.concrete()
    g.metals()
    g.furniture()
    g.farming()
    g.kitchen()
    g.homely()
    return g


class _Gen:
    def __init__(self, reg):
        self.reg = reg

    # helpers
    def block(self, name, display, tex_data=None, **o):
        """A block whose faces the browser paints from tex_data: {top, side, bottom} each a pattern spec
        ({'pattern': ..., 'color': ...}) or 'tile:<name>' to reuse a built-in texture."""
        if name in self.reg.B:
            return self.reg.blocks[self.reg.B[name]]
        if tex_data:
            # and any more a model's boxes wear
            faces = {
                **tex_data,
                'side': tex_data.get('side', tex_data['top']),
                'bottom': tex_data.get('bottom', tex_data['top']),
            }
            o['tex_data'] = faces
            o['tex'] = {f: f'{name}#{f}' for f in faces}
        return self.reg.define_block(name, display=display, **o)

    def item(self, name, display, icon=None, **o):
        if name in self.reg.items:
            return
        self.reg.define_item(name, display=display, **({'iconSpec': icon} if icon else {}), **o)

    def tag(self, item, tag):
        """Recipes that ask for <tag> also take this item (any planks where planks are needed)."""
        if item != tag:
            self.reg.items[item].setdefault('tags', []).append(tag)

    def wild_plants(self):
        """What grows wild besides the first few plants of blocks.json. The browser draws them (WILD in textures.js)."""
        plant = lambda name, disp, drops=None, **o: self.reg.define_block(
            name, display=disp, tex=name, hardness=0, cross=True, **({'drops': drops} if drops else {}), **o
        )
        for name, disp in (
            ('bluebell', 'Bluebells'),
            ('foxglove', 'Foxglove'),
            ('daisy', 'Daisies'),
            ('lupine', 'Lupines'),
            ('heather', 'Heather'),
            ('clover', 'Clover'),
        ):
            plant(name, disp)
        plant('bracken', 'Bracken', [['plant_fiber', 1, 2, 0.4]])
        plant('young_fir', 'Young Fir', [['stick', 1, 2, 0.7]])
        for name, item, disp, col, hi in (
            ('raspberry', 'raspberries', 'Raspberries', (206, 44, 84), (255, 150, 170)),
            ('blueberry', 'blueberries', 'Blueberries', (70, 84, 170), (150, 170, 240)),
        ):
            self.reg.define_item(
                item,
                display=disp,
                icon={
                    'rows': [
                        '',
                        '',
                        '',
                        '.....rr...rr....',
                        '....rRrr.rRrr...',
                        '....rrrr.rrrr...',
                        '.....rrrrrrr....',
                        '..rr..rRrr..rr..',
                        '.rRrr.rrrr.rRrr.',
                        '.rrrr..rr..rrrr.',
                        '..rr.rr..rr.rr..',
                        '....rRrrrRrr....',
                        '....rrrrrrrr....',
                        '.....rr..rr.....',
                    ],
                    'pal': {'r': list(col), 'R': list(hi)},
                },
                food={'food': 2, 'drink': 1, 'spoil': 3},
            )
            self.tag(item, 'berries')  # wherever berries will do
            plant(
                f'{name}_bush',
                f'{disp[:-3]}y Bush',
                [[item, 1, 3, 1], [f'{name}_bush', 1, 1, 1]],
                picks=[item, f'{name}_bush_empty'],
            )
            plant(
                f'{name}_bush_empty', f'Picked {disp[:-3]}y Bush', [[f'{name}_bush', 1, 1, 1]], regrows=f'{name}_bush'
            )
            self.reg.items[f'{name}_bush_empty']['state'] = f'{name}_bush'
        self.block('moss', 'Moss', {'top': 'tile:moss', 'side': 'tile:moss'}, shape='carpet', hardness=0.1)

    def recipe(self, station, ins, out, n=1, time=0):
        """time: seconds per batch for stations that work on their own (furnace, kiln); the rest are instant."""
        r = {'station': station, 'in': [[i, c] for i, c in ins], 'out': [out, n]}
        if time:
            r['time'] = time
        self.reg.recipes.append(r)

    def icon_from(self, base, colours):
        """An item picture copied from a base item with its metal colours swapped (a copper pickaxe from the iron
        one).
        """
        ic = self.reg.items[base]['icon']
        return {'rows': ic['rows'], 'pal': {k: colours.get(k, v) for k, v in ic['pal'].items()}}

    def shaped(self, pattern, key, out, n=1):
        self.reg.recipes.append({'pattern': [[key.get(ch) for ch in row] for row in pattern], 'out': [out, n]})

    def forms(self, base, display, tex, station, hardness, tool, tier=0, wall=True, **o):
        """Slab, stairs (and wall) of a full block, made at a workstation."""
        kw = dict(hardness=hardness, tool=tool, tier=tier, **o)
        self.block(f'{base}_slab', f'{display} Slab', tex, shape='slab', **kw)
        self.block(f'{base}_stairs', f'{display} Stairs', tex, shape='stairs', **kw)
        self.recipe(station, [(base, 1)], f'{base}_slab', 2)
        self.recipe(station, [(base, 3)], f'{base}_stairs', 4)
        if wall:
            self.block(f'{base}_wall', f'{display} Wall', tex, shape='wall', **kw)
            self.recipe(station, [(base, 1)], f'{base}_wall', 1)

    # ----- workstations: real ones, each making its own kind of thing -----
    def stations(self):
        T = lambda top, side, bottom=None: {'top': top, 'side': side, 'bottom': bottom or top}
        self.block(
            'sawbench',
            'Sawbench',
            T({'pattern': 'sawbench_top', 'color': '#b58d66'}, {'pattern': 'bench_side', 'color': '#b58d66'}),
            hardness=2.5,
            tool='axe',
            station='sawbench',
        )
        self.block(
            'masons_bench',
            "Mason's Bench",
            T({'pattern': 'mason_top', 'color': '#8c8c8c'}, {'pattern': 'bench_side', 'color': '#9a9a9a'}),
            hardness=3,
            tool='pickaxe',
            tier=1,
            station='masons_bench',
        )
        self.block(
            'kiln',
            'Kiln',
            T({'pattern': 'kiln_top', 'color': '#a8583a'}, {'pattern': 'kiln_side', 'color': '#a8583a'}),
            hardness=3,
            tool='pickaxe',
            tier=1,
            station='kiln',
            light=0,
        )
        self.block(
            'furnace',
            'Furnace',
            T({'pattern': 'furnace_top', 'color': '#7a7a7a'}, {'pattern': 'furnace_side', 'color': '#7a7a7a'}),
            hardness=3.5,
            tool='pickaxe',
            tier=1,
            station='furnace',
        )
        self.block(
            'dye_vat',
            'Dye Vat',
            T({'pattern': 'vat_top', 'color': '#8a6440'}, {'pattern': 'vat_side', 'color': '#8a6440'}),
            hardness=2,
            tool='axe',
            station='dye_vat',
        )
        # made at the crafting table from things you can gather early
        self.shaped(['PPP', 'S S'], {'P': 'planks', 'S': 'stick'}, 'sawbench')
        self.shaped(['CCC', 'P P'], {'C': 'cobblestone', 'P': 'planks'}, 'masons_bench')
        self.shaped(['CCC', 'C C', 'CCC'], {'C': 'cobblestone'}, 'furnace')
        self.shaped(['KKK', 'K K', 'KKK'], {'K': 'clay'}, 'kiln')
        self.shaped(['P P', 'P P', 'PPP'], {'P': 'planks'}, 'dye_vat')

    # ----- wood -----
    def woods(self):
        for name, disp, log, bark, plank, planks in WOODS:
            if not log:
                log = f'{name}_log'
                self.block(
                    log,
                    f'{disp} Log',
                    {
                        'top': {'pattern': 'log_top', 'color': plank, 'rim': bark},
                        'side': {'pattern': 'bark', 'color': bark},
                    },
                    hardness=2,
                    tool='axe',
                )
            else:
                b = self.reg.blocks[self.reg.B[log]]
                # the jungle tree is a mahogany
                if name == 'mahogany':
                    b.display = 'Mahogany Log'
                elif name == 'oak':
                    b.display = 'Oak Log'
            if not planks:
                planks = f'{name}_planks'
                self.block(
                    planks,
                    f'{disp} Planks',
                    {'top': {'pattern': 'planks', 'color': plank}, 'side': {'pattern': 'planks', 'color': plank}},
                    hardness=2,
                    tool='axe',
                )
                tex = {'top': {'pattern': 'planks', 'color': plank}, 'side': {'pattern': 'planks', 'color': plank}}
            else:
                self.reg.blocks[self.reg.B[planks]].display = 'Oak Planks'
                tex = {'top': 'tile:planks', 'side': 'tile:planks'}
            self.recipe('sawbench', [(log, 1)], planks, 6)  # a saw wastes less than an axe: 6, not 4
            self.tag(planks, 'planks')
            self.tag(log, 'log')
            if not self.reg.B.get(log) or log not in ('log', 'birch_log', 'spruce_log', 'jungle_log', 'acacia_log'):
                self.reg.recipes.append({'shapeless': [log], 'out': [planks, 4]})  # by hand at the table
            kw = dict(hardness=2, tool='axe')
            self.block(f'{name}_slab', f'{disp} Slab', tex, shape='slab', **kw)
            self.block(f'{name}_stairs', f'{disp} Stairs', tex, shape='stairs', **kw)
            self.recipe('sawbench', [(planks, 1)], f'{name}_slab', 2)
            self.recipe('sawbench', [(planks, 3)], f'{name}_stairs', 4)
        # every kind of plank works where the crafting table asks for planks: the table recipes stay with oak planks,
        # and the sawbench turns any planks into sticks too
        for name, disp, log, bark, plank, planks in WOODS:
            self.recipe('sawbench', [(planks or f'{name}_planks', 1)], 'stick', 4)

    # ----- rock -----
    def stones(self):
        for name, disp, col, existing in STONES:
            if existing:
                natural, rubble, bricks = existing
                polished = 'polished_stone'
                self.block(
                    polished,
                    'Polished Stone',
                    {'top': {'pattern': 'polished', 'color': col}, 'side': {'pattern': 'polished', 'color': col}},
                    hardness=1.5,
                    tool='pickaxe',
                    tier=1,
                )
                tex = lambda b: {'top': f'tile:{b}', 'side': f'tile:{b}'}
                texes = {
                    rubble: tex('cobblestone'),
                    polished: {
                        'top': {'pattern': 'polished', 'color': col},
                        'side': {'pattern': 'polished', 'color': col},
                    },
                    bricks: tex('stone_bricks'),
                }
                bases = {rubble: 'cobblestone', polished: 'polished_stone', bricks: 'stone_brick'}
            else:
                natural = name
                rubble = f'{name}_rubble'
                polished = f'polished_{name}'
                bricks = f'{name}_bricks'
                spec = lambda p: {'top': {'pattern': p, 'color': col}, 'side': {'pattern': p, 'color': col}}
                self.block(natural, disp, spec('rock'), hardness=1.5, tool='pickaxe', tier=1, drops=[[rubble, 1, 1, 1]])
                self.block(rubble, f'{disp} Rubble', spec('cobble'), hardness=2, tool='pickaxe', tier=1)
                self.block(polished, f'Polished {disp}', spec('polished'), hardness=1.5, tool='pickaxe', tier=1)
                self.block(bricks, f'{disp} Bricks', spec('bricks'), hardness=1.5, tool='pickaxe', tier=1)
                texes = {rubble: spec('cobble'), polished: spec('polished'), bricks: spec('bricks')}
                bases = {rubble: f'{name}_rubble', polished: f'polished_{name}', bricks: f'{name}_brick'}
            # the mason cuts: rough stone into polished blocks and bricks
            self.recipe('masons_bench', [(natural, 1)], polished, 1)
            self.recipe('masons_bench', [(natural, 1)], bricks, 1)
            self.recipe('masons_bench', [(rubble, 1)], bricks, 1)
            dn = {
                rubble: f'{disp} Rubble' if not existing else 'Cobblestone',
                polished: f'Polished {disp}',
                bricks: f'{disp} Brick' if not existing else 'Stone Brick',
            }
            for full, base in bases.items():
                kw = dict(hardness=2 if full == rubble else 1.5, tool='pickaxe', tier=1)
                self.block(f'{base}_slab', f'{dn[full]} Slab', texes[full], shape='slab', **kw)
                self.block(f'{base}_stairs', f'{dn[full]} Stairs', texes[full], shape='stairs', **kw)
                self.block(f'{base}_wall', f'{dn[full]} Wall', texes[full], shape='wall', **kw)
                self.recipe('masons_bench', [(full, 1)], f'{base}_slab', 2)
                self.recipe('masons_bench', [(full, 3)], f'{base}_stairs', 4)
                self.recipe('masons_bench', [(full, 1)], f'{base}_wall', 1)
        # sand cemented by pressure is sandstone; at the bench, sand is packed and cut into blocks
        self.recipe('masons_bench', [('sand', 4)], 'sandstone', 1)
        self.recipe('masons_bench', [('red_sand', 4)], 'red_sandstone', 1)

    # ----- clay: dug from riverbanks, fired in a kiln into bricks and terracotta -----
    def clay(self):
        self.block(
            'clay',
            'Clay',
            {'top': {'pattern': 'clay', 'color': '#9aa4b0'}, 'side': {'pattern': 'clay', 'color': '#9aa4b0'}},
            hardness=0.6,
            tool='shovel',
        )
        brick = {
            'top': {'pattern': 'bricks_clay', 'color': '#a0523a'},
            'side': {'pattern': 'bricks_clay', 'color': '#a0523a'},
        }
        self.block('bricks', 'Bricks', brick, hardness=2, tool='pickaxe', tier=1)
        self.recipe('kiln', [('clay', 1), ('fuel', 1)], 'bricks', 1, time=12)
        self.recipe('kiln', [('clay', 1), ('fuel', 1)], 'terracotta', 1, time=12)
        for b, disp in (('brick', 'Brick'),):
            kw = dict(hardness=2, tool='pickaxe', tier=1)
            self.block('brick_slab', 'Brick Slab', brick, shape='slab', **kw)
            self.block('brick_stairs', 'Brick Stairs', brick, shape='stairs', **kw)
            self.block('brick_wall', 'Brick Wall', brick, shape='wall', **kw)
            self.recipe('masons_bench', [('bricks', 1)], 'brick_slab', 2)
            self.recipe('masons_bench', [('bricks', 3)], 'brick_stairs', 4)
            self.recipe('masons_bench', [('bricks', 1)], 'brick_wall', 1)
        # lime and cement: limestone burnt in a kiln is quicklime; with clay it makes cement
        self.item('quicklime', 'Quicklime', icon={'pattern': 'powder', 'color': '#f2efe6'})
        self.item('cement', 'Cement', icon={'pattern': 'powder', 'color': '#a8a49c'})
        self.recipe('kiln', [('limestone', 1), ('fuel', 1)], 'quicklime', 2, time=15)
        self.recipe('kiln', [('quicklime', 1), ('clay', 1), ('fuel', 1)], 'cement', 2, time=15)
        for t in ('terracotta', 'terracotta_red', 'terracotta_light'):
            disp = self.reg.blocks[self.reg.B[t]].display
            tex = {'top': f'tile:{t}', 'side': f'tile:{t}'}
            self.block(f'{t}_slab', f'{disp} Slab', tex, shape='slab', hardness=1.25, tool='pickaxe', tier=1)
            self.block(f'{t}_stairs', f'{disp} Stairs', tex, shape='stairs', hardness=1.25, tool='pickaxe', tier=1)
            self.recipe('masons_bench', [(t, 1)], f'{t}_slab', 2)
            self.recipe('masons_bench', [(t, 3)], f'{t}_stairs', 4)

    # ----- dyes: from real plants and minerals, ground and steeped in the dye vat -----
    def dyes(self):
        for name, disp, col, src in DYES:
            self.item(f'{name}_dye', f'{disp} Dye', icon={'pattern': 'dye', 'color': col})
            if src:
                self.recipe('dye_vat', [(src, 1)], f'{name}_dye', 2)
        for out, (a, b) in DYE_MIX.items():
            self.recipe('dye_vat', [(f'{a}_dye', 1), (f'{b}_dye', 1)], f'{out}_dye', 2)

    # ----- turf: grass on every side, for roofs -----
    def turf(self):
        tex = {'top': 'tile:grass_top', 'side': 'tile:grass_top'}
        kw = dict(hardness=0.6, tool='shovel', tint='grass', drops='dirt')
        self.block('turf', 'Turf', tex, **kw)
        self.block('turf_slab', 'Turf Slab', tex, shape='slab', **kw)
        self.block('turf_stairs', 'Turf Stairs', tex, shape='stairs', **kw)

    # ----- wool and carpets, glass and panes, dyed in the vat or coloured in the furnace -----
    def wool_and_glass(self):
        self.reg.blocks[self.reg.B['wool']].display = 'White Wool'
        self.block(
            'white_carpet', 'White Carpet', {'top': 'tile:wool', 'side': 'tile:wool'}, shape='carpet', hardness=0.1
        )
        self.recipe('sawbench', [('wool', 2)], 'white_carpet', 3)  # cut on the bench
        self.block(
            'glass_pane',
            'Glass Pane',
            {'top': 'tile:glass', 'side': 'tile:glass'},
            shape='pane',
            hardness=0.3,
            transparent=True,
        )
        self.recipe('masons_bench', [('glass', 3)], 'glass_pane', 8)
        for name, disp, col, src in DYES:
            if name == 'white':
                continue
            spec = {'top': {'pattern': 'wool', 'color': col}, 'side': {'pattern': 'wool', 'color': col}}
            self.block(f'{name}_wool', f'{disp} Wool', spec, hardness=0.8)
            self.block(f'{name}_carpet', f'{disp} Carpet', spec, shape='carpet', hardness=0.1)
            self.recipe('dye_vat', [('wool', 1), (f'{name}_dye', 1)], f'{name}_wool', 1)
            self.recipe('sawbench', [(f'{name}_wool', 2)], f'{name}_carpet', 3)
            gspec = {'top': {'pattern': 'glass', 'color': col}, 'side': {'pattern': 'glass', 'color': col}}  # noqa
            self.block(f'{name}_glass', f'{disp} Stained Glass', gspec, hardness=0.3, transparent=True)
            self.block(
                f'{name}_glass_pane', f'{disp} Stained Glass Pane', gspec, shape='pane', hardness=0.3, transparent=True
            )
            self.recipe('furnace', [('glass', 4), (f'{name}_dye', 1), ('fuel', 1)], f'{name}_glass', 4, time=10)
            self.recipe('masons_bench', [(f'{name}_glass', 3)], f'{name}_glass_pane', 8)
        # glass is sand melted in a furnace, and iron is smelted there: both need fuel
        self.recipe('furnace', [('sand', 2), ('fuel', 1)], 'glass', 2, time=8)
        self.recipe('furnace', [('sand', 8), ('fuel', 1)], 'glass', 8, time=14)
        self.recipe('furnace', [('red_sand', 2), ('fuel', 1)], 'glass', 2, time=8)
        # rubble fired back into solid stone
        self.recipe('kiln', [('cobblestone', 1), ('fuel', 1)], 'stone', 1, time=10)

    # ----- metals: ores smelted in the furnace, alloyed, and worked on the anvil -----
    def metals(self):
        # fuel: coal, or charcoal made by burning wood slowly in a kiln
        self.item('charcoal', 'Charcoal', icon=self.icon_from('coal', {'k': [48, 44, 42], 'K': [96, 88, 80]}))
        self.tag('coal', 'fuel')
        self.tag('charcoal', 'fuel')
        self.recipe('kiln', [('log', 2)], 'charcoal', 2, time=20)
        # the anvil: hammered from iron, a smith's workstation
        self.block(
            'anvil',
            'Anvil',
            {
                'top': {'pattern': 'anvil_top', 'color': '#5a5e68'},
                'side': {'pattern': 'anvil_side', 'color': '#5a5e68'},
            },
            shape='model',
            model=ANVIL,
            hardness=5,
            tool='pickaxe',
            tier=2,
            station='anvil',
        )
        self.shaped(['III', ' I ', 'III'], {'I': 'iron_ingot'}, 'anvil')
        rgb = lambda h, k=1.0: [max(0, min(255, int(int(h[i : i + 2], 16) * k))) for i in (1, 3, 5)]
        for name, disp, col, ore, tools in METALS:
            ingot = f'{name}_ingot'
            if name != 'iron':
                self.item(
                    ingot,
                    f'{disp} Ingot',
                    icon=self.icon_from('iron_ingot', {'h': rgb(col), 'H': rgb(col, 1.18), 'd': rgb(col, 0.68)}),
                )
            if ore:
                mineral, tier, (lo, hi), odisp = ore
                raw = f'raw_{name}'
                self.item(
                    raw,
                    f'Raw {disp}',
                    icon=self.icon_from('raw_iron', {'k': rgb(mineral, 0.85), 'K': rgb(mineral, 1.2)}),
                )
                self.block(
                    f'{name}_ore',
                    odisp,
                    {'top': {'pattern': 'ore', 'color': mineral}, 'side': {'pattern': 'ore', 'color': mineral}},
                    hardness=3,
                    tool='pickaxe',
                    tier=tier,
                    drops=[
                        [raw, *{'copper': (2, 4), 'tin': (1, 3), 'zinc': (1, 3), 'lead': (1, 2)}.get(name, (1, 1)), 1]
                    ],
                )
                self.reg.ore_veins.append(
                    (f'{name}_ore', lo, hi, {'copper': 0.79, 'silver': 0.9, 'gold': 0.92}.get(name, 0.83))
                )
                # a full load makes the most of the coal
                self.recipe('furnace', [(raw, 1), ('fuel', 1)], ingot, 1, time=10)
                self.recipe('furnace', [(raw, 8), ('fuel', 1)], ingot, 8, time=16)
            elif name == 'iron':
                self.recipe('furnace', [('raw_iron', 1), ('fuel', 1)], ingot, 1, time=10)
                self.recipe('furnace', [('raw_iron', 8), ('fuel', 1)], ingot, 8, time=16)
            else:
                ins, n = ALLOYS[name]
                self.recipe('furnace', ins + [('fuel', 1)], ingot, n, time=14)
            # worked on the anvil: plates and rods, wire drawn from rods, nails
            self.item(f'{name}_plate', f'{disp} Plate', icon={'pattern': 'plate', 'color': col})
            self.item(f'{name}_rod', f'{disp} Rod', icon={'pattern': 'rod', 'color': col})
            self.recipe('anvil', [(ingot, 1)], f'{name}_plate', 1)
            self.recipe('anvil', [(ingot, 1)], f'{name}_rod', 2)
            if name in WIRE + OLD_WIRE:
                self.item(f'{name}_wire', f'{disp} Wire', icon={'pattern': 'wire', 'color': col})
            if name in OLD_WIRE:
                self.reg.items[f'{name}_wire']['state'] = 'iron_wire'
            if name in WIRE:
                self.recipe('anvil', [(f'{name}_rod', 1)], f'{name}_wire', 4)
            if name in NAILS:
                self.item(f'{name}_nails', f'{disp} Nails', icon={'pattern': 'nails', 'color': col})
                self.recipe('anvil', [(f'{name}_rod', 1)], f'{name}_nails', 8)
            # a block of the metal, for building and storing it
            spec = {'top': {'pattern': 'metal', 'color': col}, 'side': {'pattern': 'metal', 'color': col}}
            self.block(f'{name}_block', f'Block of {disp}', spec, hardness=5, tool='pickaxe', tier=2)
            self.recipe('anvil', [(ingot, 9)], f'{name}_block', 1)
            self.recipe('anvil', [(f'{name}_block', 1)], ingot, 9)
            # tools, forged on the anvil: the head from ingots, the handle from sticks
            if tools or name == 'iron':
                tier, speed, dur = tools or (3, 6, None)
                for kind, n in (('pickaxe', 3), ('axe', 3), ('shovel', 1)):
                    tname = f'{name}_{kind}'
                    if name != 'iron':
                        t = {'type': kind, 'tier': tier, 'speed': speed}
                        if dur:
                            t['dur'] = dur
                        self.item(
                            tname,
                            f'{disp} {kind.title()}',
                            icon=self.icon_from(f'iron_{kind}', {'h': rgb(col), 'H': rgb(col, 1.2)}),
                            stack=1,
                            tool=t,
                        )
                    self.recipe('anvil', [(ingot, n), ('stick', 2)], tname, 1)
        # solder: tin and lead, melted together; for joining wires and pipes
        self.item('solder', 'Solder', icon={'pattern': 'wire', 'color': '#b8bcc4'})
        self.recipe('furnace', [('tin_ingot', 1), ('lead_ingot', 1), ('fuel', 1)], 'solder', 4, time=8)

        # pliers: what takes electrical parts and pipes out again (mods.py: pliers). They don't wear out
        self.item(
            'pliers',
            'Pliers',
            stack=1,
            tool={'type': 'pliers', 'tier': 1, 'speed': 4, 'dur': 0},
            icon={
                'pal': {
                    'h': [214, 216, 224],
                    'm': [150, 154, 166],
                    'd': [84, 88, 100],
                    'r': [204, 62, 48],
                    'k': [138, 34, 28],
                },
                'rows': [
                    '',
                    '.....hm..hm.....',
                    '....hmm..hmd....',
                    '....hmd..hmd....',
                    '....hmmdhmmd....',
                    '.....hmmmmd.....',
                    '......hddm......',
                    '.....rmmmmr.....',
                    '....rrk..rrk....',
                    '...rrk....rrk...',
                    '...rk......rk...',
                    '..rrk......rrk..',
                    '..rk........rk..',
                    '..rk........rk..',
                    '..kk........kk..',
                    '',
                ],
            },
        )
        self.shaped(['I I', ' I ', 'S S'], {'I': 'iron_ingot', 'S': 'stick'}, 'pliers')

    # ----- furniture and fixtures: made at the carpenter's bench, metal ones on the anvil -----
    def furniture(self):
        self.block(
            'carpenters_bench',
            "Carpenter's Bench",
            {
                'top': {'pattern': 'carpenter_top', 'color': '#a07850'},
                'side': {'pattern': 'bench_side', 'color': '#8a6440'},
            },
            hardness=2.5,
            tool='axe',
            station='carpenters_bench',
        )
        self.shaped(['SPS', 'PPP', 'S S'], {'P': 'planks', 'S': 'stick'}, 'carpenters_bench')
        wood = dict(hardness=2, tool='axe')
        for name, disp, log, bark, plank, planks in WOODS:
            planks = planks or f'{name}_planks'
            tex = (
                {'top': 'tile:planks', 'side': 'tile:planks'}
                if planks == 'planks'
                else {'top': {'pattern': 'planks', 'color': plank}, 'side': {'pattern': 'planks', 'color': plank}}
            )
            door = {'top': {'pattern': 'door', 'color': plank}, 'side': {'pattern': 'door', 'color': plank}}
            made = [  # block, display, textures, model, extra, ingredients, how many
                ('door', 'Door', door, DOOR, {'toggle': True}, [(planks, 6), ('iron_nails', 2)], 1),
                (
                    'trapdoor',
                    'Trapdoor',
                    {**door, **{f'join_{j}': {'pattern': 'door', 'color': plank, 'join': j} for j in ('l', 'r', 'lr')}},
                    TRAPDOOR,
                    {'toggle': True},
                    [(planks, 3), ('iron_nails', 1)],
                    2,
                ),
                ('fence', 'Fence', tex, None, {'shape': 'fence'}, [(planks, 2), ('stick', 2)], 3),
                ('fence_gate', 'Fence Gate', tex, GATE, {'toggle': True}, [(planks, 2), ('stick', 4)], 1),
                ('table', 'Table', tex, TABLE, {}, [(planks, 3), ('stick', 4)], 1),
                ('chair', 'Chair', tex, CHAIR, {}, [(planks, 2), ('stick', 4)], 1),
                ('bench', 'Bench', tex, BENCH, {}, [(planks, 3), ('stick', 2)], 1),
                ('shelves', 'Shelves', tex, SHELVES, {'container': 9, 'shows': ON_SHELVES}, [(planks, 6)], 1),
                (
                    'chest',
                    'Chest',
                    {
                        'top': {'pattern': 'chest_top', 'color': plank},
                        'side': {'pattern': 'chest_side', 'color': plank},
                    },
                    CHEST,
                    {'container': 27},
                    [(planks, 8)],
                    1,
                ),
            ]
            for form, fdisp, t, model, extra, ins, n in made:
                extra = dict(extra)
                if model:
                    extra.update(shape='model', model=model)
                self.block(f'{name}_{form}', f'{disp} {fdisp}', t, **wood, **extra)
                if form in ('door', 'chest'):
                    self.reg.items[f'{name}_{form}']['iconSpec'] = {'pattern': form, 'color': plank}
                self.recipe('carpenters_bench', ins, f'{name}_{form}', n)
        self.block(
            'ladder',
            'Ladder',
            {'top': {'pattern': 'planks', 'color': '#a88458'}, 'side': {'pattern': 'planks', 'color': '#a88458'}},
            shape='model',
            model=LADDER,
            climb=True,
            hardness=1,
            tool='axe',
        )
        self.reg.items['ladder']['iconSpec'] = {'pattern': 'ladder', 'color': '#a88458'}
        self.recipe('carpenters_bench', [('stick', 7)], 'ladder', 3)
        self.block(
            'pressure_plate',
            'Pressure Plate',
            {'top': {'pattern': 'polished', 'color': '#8d8a82'}, 'side': {'pattern': 'polished', 'color': '#8d8a82'}},
            # opens the doors beside it (plates.py)
            hardness=0.5,
            tool='pickaxe',
            shape='model',
            model=PRESS,
            solid=False,
        )
        self.shaped(['CC'], {'C': 'cobblestone'}, 'pressure_plate')
        self.block(
            'sign',
            'Sign',
            {'top': {'pattern': 'sign', 'color': '#c9a56c'}, 'side': {'pattern': 'sign', 'color': '#c9a56c'}},
            hardness=1,
            tool='axe',
            shape='model',
            model=SIGN,
            solid=False,
            sign=True,
        )
        self.recipe('carpenters_bench', [('planks', 1), ('stick', 1)], 'sign', 2)
        self.block(
            'name_plate',
            'Name Plate',
            {'top': {'pattern': 'plate', 'color': '#c9a56c'}, 'side': {'pattern': 'plate', 'color': '#c9a56c'}},
            hardness=0.5,
            tool='axe',
            shape='model',
            model=PLATE,
            solid=False,
            sign='plate',
        )
        self.reg.items['name_plate']['icon'] = {
            'pal': {'e': '#8f7247', 'b': '#dcbd85', 'k': '#4a3420'},
            'rows': [''] * 4
            + ['.eeeeeeeeeeeeee.']
            + ['.ebbbbbbbbbbbbe.'] * 2
            + ['.ebkkbkbkkbkbbe.']
            + ['.ebbbbbbbbbbbbe.'] * 2
            + ['.eeeeeeeeeeeeee.']
            + [''] * 5,
        }
        self.recipe('carpenters_bench', [('planks', 1)], 'name_plate', 4)
        self.block(
            'barrel',
            'Barrel',
            {
                'top': {'pattern': 'barrel_top', 'color': '#9a6c42'},
                'side': {'pattern': 'barrel_side', 'color': '#9a6c42'},
            },
            container=27,
            hardness=2,
            tool='axe',
            shape='model',
            model=BARREL,
        )
        self.recipe('carpenters_bench', [('planks', 6), ('iron_plate', 2)], 'barrel', 1)  # staves held by iron hoops
        # beds: a wooden frame and a wool mattress; sleep in one like a bedroll
        for col, cdisp, wool in [('white', 'White', 'wool')] + [(n, d, f'{n}_wool') for n, d, *_ in DYES]:
            if wool not in self.reg.B:
                continue
            wtex = self.reg.blocks[self.reg.B[wool]].tex_data
            top = wtex['top'] if wtex else 'tile:wool'
            name = 'bed' if col == 'white' else f'{col}_bed'
            self.block(
                name,
                f'{cdisp} Bed' if col != 'white' else 'Bed',
                {
                    'top': top,
                    'side': top,
                    'bottom': 'tile:planks',
                    'wood': 'tile:planks',
                    'sheet': {'pattern': 'wool', 'color': '#f1ede2'},
                },
                shape='model',
                model=BED,
                sleep=True,
                hardness=1,
                tool='axe',
            )
            self.reg.items[name]['iconSpec'] = {'pattern': 'bed', 'color': dict((n, c) for n, _, c, *_ in DYES)[col]}
            self.recipe('carpenters_bench', [('planks', 3), (wool, 3)], name, 1)
        # the bedroll (blocks.json) unrolls to two blocks as well, and lies flat on the ground
        b = self.reg.blocks[self.reg.B['bedroll']]
        roll = {'pattern': 'wool', 'color': '#b8443a'}
        b.tex_data = {
            'top': roll,
            'side': roll,
            'bottom': roll,
            'mat': {'pattern': 'wool', 'color': '#5d6b4a'},
            'sheet': {'pattern': 'wool', 'color': '#f1ede2'},
        }
        b.tex = {f: f'bedroll#{f}' for f in b.tex_data}
        b.shape, b.opaque, self.reg.opaque[b.id] = 'model', False, False
        b.extra.update(model=BEDROLL, sleep=True)
        self.reg.items['bedroll']['iconSpec'] = {'pattern': 'bedroll', 'color': '#b8443a'}
        # metal fixtures from the anvil
        iron = {
            'top': {'pattern': 'metal_door', 'color': '#b8bcc4'},
            'side': {'pattern': 'metal_door', 'color': '#b8bcc4'},
        }
        self.block(
            'iron_door', 'Iron Door', iron, shape='model', model=DOOR, toggle=True, hardness=5, tool='pickaxe', tier=1
        )
        self.block(
            'iron_trapdoor',
            'Iron Trapdoor',
            {**iron, **{f'join_{j}': {**iron['side'], 'join': j} for j in ('l', 'r', 'lr')}},
            shape='model',
            model=TRAPDOOR,
            toggle=True,
            hardness=5,
            tool='pickaxe',
            tier=1,
        )
        self.reg.items['iron_door']['iconSpec'] = {'pattern': 'door', 'color': '#b8bcc4'}
        self.recipe('anvil', [('iron_plate', 6)], 'iron_door', 1)
        self.recipe('anvil', [('iron_plate', 3)], 'iron_trapdoor', 1)
        for metal, mdisp, col in (
            ('iron', 'Iron', '#4a4e56'),
            ('copper', 'Copper', '#b0683e'),
            ('brass', 'Brass', '#c49a3c'),
        ):
            name = 'lantern' if metal == 'iron' else f'{metal}_lantern'
            self.block(
                name,
                f'{mdisp} Lantern',
                {'top': {'pattern': 'lantern', 'color': col}, 'side': {'pattern': 'lantern', 'color': col}},
                shape='model',
                model=LANTERN,
                light=14,
                hardness=1,
                tool='pickaxe',
            )
            self.reg.items[name]['iconSpec'] = {'pattern': 'lantern', 'color': col}
            self.recipe('anvil', [(f'{metal}_plate', 1), ('glass_pane', 1), ('torch', 1)], name, 1)

    # ----- farming: hoes, tilled soil, and crops that grow on it -----
    def farming(self):
        self.reg.items['nut_pile']['state'] = 'nuts'
        HOE = [
            '',
            '......hhhhh.',
            '.....hHHHHHh',
            '..........ss',
            '.........ss',
            '........ss',
            '.......ss',
            '......ss',
            '.....ss',
            '....ss',
            '...ss',
            '..ss',
            '.ss',
        ]
        rgb = lambda h, k=1.0: [max(0, min(255, int(int(h[i : i + 2], 16) * k))) for i in (1, 3, 5)]
        hoes = [
            ('wooden', 'Wooden', '#b58d66', 1, 'planks', 'table'),
            ('stone', 'Stone', '#8c8c8c', 2, 'cobblestone', 'table'),
            ('copper', 'Copper', '#c8784a', 2, 'copper_ingot', 'anvil'),
            ('iron', 'Iron', '#c8c8d0', 3, 'iron_ingot', 'anvil'),
            ('bronze', 'Bronze', '#b07a3c', 3, 'bronze_ingot', 'anvil'),
            ('steel', 'Steel', '#98a2b0', 4, 'steel_ingot', 'anvil'),
        ]
        for name, disp, col, tier, mat, where in hoes:
            self.item(
                f'{name}_hoe',
                f'{disp} Hoe',
                icon={'rows': HOE, 'pal': {'h': rgb(col), 'H': rgb(col, 1.2), 's': [120, 85, 45]}},
                stack=1,
                tool={'type': 'hoe', 'tier': tier, 'speed': 1},
            )
            if where == 'table':
                self.shaped(['MM', ' S', ' S'], {'M': mat, 'S': 'stick'}, f'{name}_hoe')
            else:
                self.recipe('anvil', [(mat, 2), ('stick', 2)], f'{name}_hoe', 1)
        # tilled soil: wet when there's water within 4 blocks; crops grow much faster on wet soil
        for name, disp, col in (('farmland', 'Tilled Soil', '#7a5236'), ('farmland_wet', 'Wet Tilled Soil', '#4e3422')):
            self.block(
                name,
                disp,
                {'top': {'pattern': 'farmland', 'color': col}, 'side': 'tile:dirt', 'bottom': 'tile:dirt'},
                hardness=0.6,
                tool='shovel',
                drops=[['dirt', 1, 1, 1]],
                farmland=True,
            )
        self.reg.items['farmland_wet']['state'] = 'farmland'
        self.reg.items['berry_bush_empty']['state'] = 'berry_bush'
        self.reg.wild_crops = {}  # biome -> mature crops that sprout there now and then
        for name, disp, form, leaf, ripe, crop, cdisp, food, plant, wild in CROPS:
            if crop not in self.reg.items:
                icon = {
                    'pattern': {
                        'grain': 'grain',
                        'stalk': 'cob',
                        'bush': 'round',
                        'vine': 'round',
                        'leafy': 'round',
                        'root': 'round',
                        'sunflower': 'seeds',
                        'flower': 'seeds',
                    }[form],
                    'color': ripe,
                }
                if crop in ('beans', 'peas'):
                    icon['pattern'] = 'pod'
                self.item(crop, cdisp, icon=icon, **({'food': food} if food else {}))
            seed = crop if plant == 'self' else f'{name}_seeds'
            if plant == 'seeds':
                self.item(
                    seed,
                    f'{disp} Seeds',
                    icon={'pattern': 'seeds', 'color': {'pumpkin': '#e8dcb0', 'maize': '#f0c838'}.get(name, '#c8a868')},
                )
            harvest = [[crop, 1, 3, 1]] + ([[seed, 1, 2, 1]] if plant == 'seeds' else [[crop, 1, 2, 1]])
            if name == 'flax':
                harvest = [['plant_fiber', 2, 3, 1], ['flax_seeds', 1, 2, 1]]
            if name == 'sunflower':
                harvest = [['sunflower_seeds', 3, 5, 1]]
            for st in range(STAGES):
                last = st == STAGES - 1
                self.block(
                    f'{name}_crop_{st}',
                    f'{disp}' + (' (ripe crop)' if last else ' (growing)'),
                    {'top': {'pattern': 'crop', 'color': leaf, 'fruit': ripe, 'stage': st, 'form': form}},
                    cross=True,
                    hardness=0,
                    drops=harvest if last else [[seed, 1, 1, 1]],
                    crop=None if last else f'{name}_crop_{st + 1}',
                )
            # a plant in the ground, not an item: what you sow is on the list
            for st in range(STAGES):
                self.reg.items[f'{name}_crop_{st}']['state'] = seed
            self.reg.items[seed]['plant'] = f'{name}_crop_0'
            for b in wild:
                self.reg.wild_crops.setdefault(b, []).append(f'{name}_crop_{STAGES - 1}')
        self.wild_plants()
        # wild grasses are where grain comes from: tall grass now and then has seeds
        tg = self.reg.blocks[self.reg.B['tall_grass']]
        tg.drops = list(tg.drops or []) + [[f'{g}_seeds', 1, 1, 0.06] for g in ('wheat', 'barley', 'oats', 'rye')]
        # flax gives fibre; cooked on a campfire
        self.item(
            'roasted_maize', 'Roasted Maize', icon={'pattern': 'cob', 'color': '#d8a030'}, food={'food': 5, 'spoil': 3}
        )
        self.item(
            'roasted_sunflower_seeds',
            'Roasted Sunflower Seeds',
            icon={'pattern': 'seeds', 'color': '#5a4a3a'},
            food={'food': 2},
        )

    def pail(self, name, disp, color, stack, **o):
        """A pail you can carry, stand on the ground or hang from a rope. fills: what it becomes when water reaches it
        (see rules.py); empties: what's left when it's used up, after `holds` flasks.
        """

        def grid(pal, row):
            return {'pal': pal, 'rows': [row(y) for y in range(16)]}

        staves = lambda y: ''.join('d' if x % 3 == 0 else 'l' if (x * 7 + y * 3) % 11 == 0 else 'a' for x in range(16))
        wood = grid({'a': '#80664a', 'l': '#927757', 'd': '#5a4631'}, staves)
        iron = grid(
            {'a': '#5b626c', 'l': '#727a85'}, lambda y: ''.join('l' if (x + y) % 5 == 0 else 'a' for x in range(16))
        )
        water = grid(
            {'a': '#3b76c8', 'l': '#6fa6e6'}, lambda y: ''.join('l' if (x + 2 * y) % 9 < 2 else 'a' for x in range(16))
        )
        parts = [
            ([4, 0, 4, 12, 1, 12], 'side'),
            ([4, 1, 4, 12, 9, 5], 'side'),
            ([4, 1, 11, 12, 9, 12], 'side'),
            ([4, 1, 5, 5, 9, 11], 'side'),
            ([11, 1, 5, 12, 9, 11], 'side'),
            ([3, 1, 3, 13, 2, 13], 'iron'),
            ([3, 6, 3, 13, 7, 4], 'iron'),
            ([3, 6, 12, 13, 7, 13], 'iron'),
            ([3, 6, 4, 4, 7, 12], 'iron'),
            ([12, 6, 4, 13, 7, 12], 'iron'),
            ([4, 9, 7, 5, 14, 9], 'iron'),
            ([11, 9, 7, 12, 14, 9], 'iron'),
            ([4, 14, 7, 12, 15, 9], 'iron'),
            ([7, 15, 7, 9, 16, 9], 'iron'),
        ]
        if 'empties' in o:
            parts.append(([5, 2, 5, 11, 8, 11], 'water'))
        tex = {'top': wood, 'side': wood, 'bottom': wood, 'iron': iron, 'water': water}
        self.reg.define_block(
            name,
            display=disp,
            tex={f: f'{name}#{f}' for f in tex},
            tex_data=tex,
            hardness=0.3,
            tool='axe',
            transparent=True,
            solid=False,
            form='parts',
            parts=[{'box': b, 'tex': t} for b, t in parts],
            **o,
        )
        self.reg.items[name].update(stack=stack, iconSpec={'pattern': 'pail', 'color': color})

    # ----- the kitchen: real food made the real way -----
    def kitchen(self):
        def food(name, disp, pattern, color, f, **o):
            self.item(name, disp, icon={'pattern': pattern, 'color': color}, food=f, **o)

        def thing(name, disp, pattern, color, **o):
            self.item(name, disp, icon={'pattern': pattern, 'color': color}, **o)

        # workstations
        self.block(
            'quern',
            'Quern',
            {'top': {'pattern': 'quern_top', 'color': '#9a9890'}, 'side': {'pattern': 'polished', 'color': '#9a9890'}},
            hardness=3,
            tool='pickaxe',
            station='quern',
        )
        self.shaped([' S ', 'CCC', 'CCC'], {'S': 'stick', 'C': 'cobblestone'}, 'quern')
        self.block(
            'kitchen_counter',
            'Kitchen Counter',
            {
                'top': {'pattern': 'counter_top', 'color': '#b8b4a8'},
                'side': {'pattern': 'counter_side', 'color': '#8a6440'},
                'front': {'pattern': 'counter_front', 'color': '#8a6440'},
            },
            hardness=2,
            tool='axe',
            facing=True,
            container=13,
            layout=kitchen.layout('recipe_salad', False),
            cooker={'station': 'kitchen_counter'},
            shows={**ON_TOP, 'spots': [[x, 16, z] for z in (11, 5) for x in (3, 8, 13)], 'size': 4.6},
        )
        self.shaped(['CCC', 'P P', 'PPP'], {'C': 'cobblestone', 'P': 'planks'}, 'kitchen_counter')
        for name, top, front, wall, col, hard, card in (
            ('oven', 'bricks_clay', 'oven_side', 'bricks_clay', '#a0583e', 3, 'recipe_bread'),
            ('stove', 'stove_top', 'stove_front', 'stove_side', '#3a3c42', 4, 'recipe_vegetable_soup'),
        ):
            for lit in (False, True):
                p = lambda k: {
                    'pattern': k + ('_on' if lit and k in ('stove_top', 'stove_front', 'oven_side') else ''),
                    'color': col,
                }
                self.block(
                    name + '_on' * lit,
                    {'oven': 'Brick Oven', 'stove': 'Stove'}[name],
                    {'top': p(top), 'side': p(wall), 'front': p(front)},
                    hardness=hard,
                    tool='pickaxe',
                    facing=True,
                    container=14,
                    layout=kitchen.layout(card, True),
                    cooker={'station': name, 'on': name + '_on', 'off': name},
                    **(
                        {
                            'shows': {
                                **ON_TOP,
                                'spots': [[x, 16, z] for z in (11.5, 4.5) for x in (4.5, 11.5)],
                                'size': 5,
                            }
                        }
                        if name == 'stove'
                        else {}
                    ),
                    **({'light': 9, 'drops': [[name, 1, 1, 1]]} if lit else {}),
                )
            self.reg.items[name + '_on']['state'] = name
        self.shaped(['BBB', 'B B', 'BBB'], {'B': 'bricks'}, 'oven')
        self.recipe('anvil', [('iron_plate', 5), ('iron_rod', 2)], 'stove', 1)
        # containers: bowls for soup, a pail for milk
        thing('wooden_bowl', 'Wooden Bowl', 'bowl', '#6e4c30', stack=16)
        self.pail('wooden_pail', 'Wooden Pail', '#3a2a1a', stack=16, fills='water_pail')
        self.pail('water_pail', 'Pail of Water', '#3f7fd0', stack=1, empties='wooden_pail', holds=4)
        self.recipe('carpenters_bench', [('planks', 1)], 'wooden_bowl', 4)
        self.recipe('carpenters_bench', [('planks', 3), ('iron_nails', 1)], 'wooden_pail', 1)
        food(
            'milk_pail',
            'Pail of Milk',
            'pail',
            '#f4f2ea',
            {'food': 2, 'drink': 6, 'spoil': 2, 'empty': 'wooden_pail'},
            stack=1,
        )
        food('ration', 'Food Ration', 'sack', '#a89058', {'food': 8})  # keeps for years
        food(
            'egg',
            'Egg',
            'egg',
            '#e8d4b0',
            {'food': 1, 'spoil': 10, 'cook': 'boiled_egg', 'poison': [0.15, 10]},
            stack=16,
        )
        food('boiled_egg', 'Boiled Egg', 'egg', '#f4ecdc', {'food': 4, 'spoil': 4})
        # milled: the quern
        for src, out, disp, col, n in (
            ('wheat', 'flour', 'Flour', '#f2ece0', 1),
            ('rye', 'rye_flour', 'Rye Flour', '#d8ccb0', 1),
            ('maize', 'cornmeal', 'Cornmeal', '#f0d060', 2),
            ('oats', 'rolled_oats', 'Rolled Oats', '#e0d0a0', 1),
            ('barley', 'pearl_barley', 'Pearl Barley', '#e8dcc0', 1),
        ):
            thing(out, disp, 'sack', col)
            self.recipe('quern', [(src, 1)], out, n)
        thing('sunflower_oil', 'Sunflower Oil', 'dye', '#e8c040')
        self.recipe('quern', [('sunflower_seeds', 4)], 'sunflower_oil', 1)  # pressed
        thing('linseed_oil', 'Linseed Oil', 'dye', '#c8a040')
        self.recipe('quern', [('flax_seeds', 4)], 'linseed_oil', 1)
        # mixed: the counter. 'back' is what you get back (the flask the water was in, the empty pail)
        W, EMPTY = ('flask_clean', 1), ['flask_empty', 1]
        thing('dough', 'Bread Dough', 'dough', '#ece0c8')
        thing('rye_dough', 'Rye Dough', 'dough', '#c8b490')
        thing('pastry', 'Pastry', 'dough', '#f0dcb0')
        thing('butter', 'Butter', 'plate', '#f4dc78', food={'food': 2, 'spoil': 10})
        thing('cake_batter', 'Cake Batter', 'bowl', '#f0d8a0')
        counter = [
            ([('flour', 3), W], 'dough', 1, EMPTY),
            ([('rye_flour', 3), W], 'rye_dough', 1, EMPTY),
            ([('flour', 2), ('butter', 1)], 'pastry', 2, None),
            ([('milk_pail', 1)], 'butter', 2, ['wooden_pail', 1]),
            ([('flour', 2), ('sugar', 2), ('egg', 2), ('milk_pail', 1)], 'cake_batter', 1, ['wooden_pail', 1]),
        ]
        food('salad', 'Salad', 'bowl', '#78b850', {'food': 5, 'spoil': 2, 'empty': 'wooden_bowl'}, stack=1)
        food('sandwich', 'Sandwich', 'sandwich', '#e0b878', {'food': 7, 'spoil': 2})
        counter += [
            ([('lettuce', 1), ('tomato', 1), ('onion', 1), ('wooden_bowl', 1)], 'salad', 1, None),
            ([('bread', 1), ('cooked_meat', 1), ('lettuce', 1)], 'sandwich', 2, None),
        ]
        # baked: the oven
        food('bread', 'Bread', 'loaf', '#c8904a', {'food': 6, 'spoil': 5})
        food('rye_bread', 'Rye Bread', 'loaf', '#8a5a34', {'food': 6, 'spoil': 8})
        food('cornbread', 'Cornbread', 'loaf', '#e8b840', {'food': 5, 'spoil': 4})
        food('apple_pie', 'Apple Pie', 'pie', '#d89860', {'food': 9, 'spoil': 4}, stack=8)
        food('pumpkin_pie', 'Pumpkin Pie', 'pie', '#d07830', {'food': 9, 'spoil': 4}, stack=8)
        food('cake', 'Cake', 'cake', '#f4e0b0', {'food': 12, 'spoil': 3}, stack=1)
        oven = [
            ([('dough', 1)], 'bread', 1, 15),
            ([('rye_dough', 1)], 'rye_bread', 1, 18),
            ([('cornmeal', 2), ('egg', 1)], 'cornbread', 1, 12),
            ([('pastry', 1), ('apple', 3), ('sugar', 1)], 'apple_pie', 1, 20),
            ([('pastry', 1), ('pumpkin', 1), ('sugar', 1), ('egg', 1)], 'pumpkin_pie', 1, 20),
            ([('cake_batter', 1)], 'cake', 1, 25),
            ([('potato', 1)], 'baked_potato', 1, 10),
            ([('raw_meat', 1)], 'cooked_meat', 1, 12),
            ([('raw_fish', 1)], 'cooked_fish', 1, 8),
        ]
        # boiled: the stove
        bowl = lambda n, d, col, f, spoil=3: food(
            n, d, 'bowl', col, {'food': f, 'spoil': spoil, 'empty': 'wooden_bowl'}, stack=1
        )
        bowl('vegetable_soup', 'Vegetable Soup', '#d89040', 8)
        bowl('meat_stew', 'Meat Stew', '#8a4a2a', 11)
        bowl('tomato_soup', 'Tomato Soup', '#c8402a', 7)
        bowl('pea_soup', 'Pea Soup', '#8ab040', 8)
        bowl('porridge', 'Porridge', '#e8dcb8', 7)
        bowl('barley_soup', 'Barley Soup', '#c8b080', 8)
        bowl('boiled_beans', 'Boiled Beans', '#8a3a2a', 6, spoil=4)
        thing('sugar', 'Sugar', 'sack', '#fbfaf6')
        food('popcorn', 'Popcorn', 'seeds', '#fbf4dc', {'food': 3})
        food('fried_egg', 'Fried Egg', 'fried_egg', '#f4c030', {'food': 5, 'spoil': 2})
        B = ('wooden_bowl', 1)
        stove = [
            ([('carrot', 1), ('potato', 1), ('onion', 1), W, B], 'vegetable_soup', 1, 15, EMPTY),
            ([('raw_meat', 1), ('potato', 1), ('carrot', 1), W, B], 'meat_stew', 1, 20, EMPTY),
            ([('tomato', 2), ('onion', 1), W, B], 'tomato_soup', 1, 12, EMPTY),
            ([('peas', 2), ('onion', 1), W, B], 'pea_soup', 1, 12, EMPTY),
            ([('rolled_oats', 2), ('milk_pail', 1), B], 'porridge', 1, 8, ['wooden_pail', 1]),
            ([('pearl_barley', 1), ('cabbage', 1), ('onion', 1), W, B], 'barley_soup', 1, 15, EMPTY),
            ([('beans', 2), W, B], 'boiled_beans', 1, 20, EMPTY),  # boiling makes kidney beans safe
            ([('sugar_beet', 3), W], 'sugar', 2, 20, EMPTY),  # sliced, soaked and boiled down
            ([('maize', 1), ('sunflower_oil', 1)], 'popcorn', 3, 6, None),
            ([('egg', 2), ('butter', 1)], 'fried_egg', 2, 5, None),
            ([('flask_dirty', 1)], 'flask_clean', 1, 6, None),
        ]
        for ins, out, n, back in counter:
            self.recipe('kitchen_counter', ins, out, n)
            if back:
                self.reg.recipes[-1]['back'] = back
        for ins, out, n, t in oven:
            self.recipe('oven', ins + [('fuel', 1)], out, n, time=t)
        for ins, out, n, t, back in stove:
            self.recipe('stove', ins + [('fuel', 1)], out, n, time=t)
            if back:
                self.reg.recipes[-1]['back'] = back
        # the campfire
        fire = self.reg.blocks[self.reg.B['campfire']]
        fire.extra['model'] = FIRE
        fire.tex_data = {
            'top': 'tile:cobblestone',
            'side': 'tile:cobblestone',
            'bottom': 'tile:cobblestone',
            'log': 'tile:log_side',
            'embers': {'pattern': 'embers', 'color': '#e4502a'},
        }
        fire.tex = {f: f'campfire#{f}' for f in fire.tex_data}
        self.reg.items['campfire']['icon'] = {
            'pal': {
                'y': '#ffe066',
                'o': '#ff9a2e',
                'r': '#e4502a',
                'w': '#fff0a8',
                'L': '#986642',
                'l': '#5e3a28',
                's': '#8a8f9c',
                'S': '#5f6470',
            },
            'rows': [
                '',
                '.......y',
                '......yy.y',
                '.....yoy.y',
                '.....yooyy',
                '....yoooy',
                '...yoorroy',
                '...yorrroy',
                '...yorwroy',
                '....orwwo',
                '.LLLLwwwLLLLL',
                '.lllLLLLLllll',
                '.ss.lllll.ss',
                'sSSssSSSssSSs',
                '.SS.SSSS..SS',
            ],
        }
        out = self.block(
            'campfire_out',
            'Campfire',
            {**fire.tex_data, 'embers': {'pattern': 'embers', 'color': '#4a4644'}},
            shape='model',
            model=FIRE,
            solid=False,
            hardness=0.5,
            drops=[['stick', 2, 2, 1]],
        )
        self.reg.items['campfire_out'].update(state='campfire', icon=self.reg.items['campfire']['icon'])
        flint = {'k': '#3c414b', 'd': '#5a616e', 'm': '#7f8896', 'l': '#b9c2ce'}
        self.item('flint', 'Flint')
        self.reg.items['flint']['icon'] = {
            'pal': flint,
            'rows': [
                '',
                '',
                '.........kk',
                '.......kkmlk',
                '......kdmllk',
                '.....kddmlk',
                '....kddmmlk',
                '....kddmlk',
                '...kdddmlk',
                '...kddmmk',
                '..kdddmk',
                '..kddmk',
                '..kddk',
                '...kk',
            ],
        }
        self.item(
            'flint_and_steel', 'Flint and Steel', stack=1, tool={'type': 'flint', 'tier': 1, 'speed': 1, 'dur': 64}
        )
        self.reg.items['flint_and_steel']['icon'] = {
            'pal': {**flint, 's': '#e4e9ef', 'S': '#a4adb9', 'y': '#ffd23f', 'o': '#ff9a24'},
            'rows': [
                '',
                '..SSSSSSSS',
                '.SssssssssS',
                '.SsS....SsS',
                '.SsS.....S',
                '.SsS....y.o',
                '.SsS...o.y..kk',
                '.SsS.....kkkmlk',
                '.SsS....kdmmllk',
                '.SssSSSkddmmlk',
                '..SSSSkddmmlk',
                '......kddmmk',
                '......kddkk',
                '.......kk',
            ],
        }
        self.reg.blocks[self.reg.B['gravel']].drops = [['gravel', 1, 1, 1], ['flint', 1, 1, 0.15]]
        self.shaped(['I ', ' F'], {'I': 'iron_ingot', 'F': 'flint'}, 'flint_and_steel')
        # a card for each dish, which goes in the counter, the oven or the stove like a schematic (kitchen.py)
        for r in [r for r in self.reg.recipes if r.get('station') in ('kitchen_counter', 'oven', 'stove')]:
            it = self.reg.items[r['out'][0]]
            self.item(f'recipe_{r["out"][0]}', f'Recipe: {it["display"]}', dish=r['out'][0], stack=16)
            self.recipe('carpenters_bench', [('planks', 1)], f'recipe_{r["out"][0]}', 1)

    # ----- concrete: cement, sand and gravel, cast into blocks; pigments colour it -----
    def concrete(self):
        cols = [('grey', 'Concrete', '#9c9a96')] + [
            (n, f'{d} Concrete', c)
            for n, d, c, _ in DYES
            if n in ('white', 'black', 'red', 'yellow', 'blue', 'green', 'brown', 'orange')
        ]
        for name, disp, col in cols:
            full = 'concrete' if name == 'grey' else f'{name}_concrete'
            spec = {'top': {'pattern': 'concrete', 'color': col}, 'side': {'pattern': 'concrete', 'color': col}}
            self.block(full, disp, spec, hardness=1.8, tool='pickaxe', tier=1)
            kw = dict(hardness=1.8, tool='pickaxe', tier=1)
            self.block(f'{full}_slab', f'{disp} Slab', spec, shape='slab', **kw)
            self.block(f'{full}_stairs', f'{disp} Stairs', spec, shape='stairs', **kw)
            self.recipe('masons_bench', [(full, 1)], f'{full}_slab', 2)
            self.recipe('masons_bench', [(full, 3)], f'{full}_stairs', 4)
            if name == 'grey':
                self.recipe('masons_bench', [('cement', 1), ('sand', 2), ('gravel', 2)], 'concrete', 4)
            else:
                self.recipe('masons_bench', [('concrete', 4), (f'{name}_dye', 1)], full, 4)

    # ----- what makes a house a home: an armchair, plants in pots, a picture for the wall. Made at the carpenter's
    # bench -----
    def homely(self):
        wood = 'tile:planks'
        for col, disp, wool, c, light in (
            ('red', 'Red', 'red_wool', '#a8483c', '#c46a58'),
            ('green', 'Green', 'green_wool', '#5b7a4a', '#7c9a66'),
        ):
            cloth, seat = ({'pattern': 'wool', 'color': k} for k in (c, light))
            self.block(
                f'{col}_armchair',
                f'{disp} Armchair',
                {'top': cloth, 'side': cloth, 'bottom': wood, 'seat': seat, 'wood': wood},
                shape='model',
                model=ARMCHAIR,
                hardness=1,
                tool='axe',
            )
            self.recipe('carpenters_bench', [('planks', 2), ('stick', 4), (wool, 2)], f'{col}_armchair', 1)
        dark = {'pattern': 'planks', 'color': '#5f4026'}
        self.block(
            'bookshelf',
            'Bookshelf',
            {'top': dark, 'side': dark},
            shape='model',
            model=BOOKCASE,
            container=9,
            shows=ON_BOOKSHELF,
            hardness=1.5,
            tool='axe',
            facing=True,
        )
        self.recipe('carpenters_bench', [('planks', 6), ('stick', 2)], 'bookshelf', 1)
        pot = {'pattern': 'polished', 'color': '#b5653f'}
        soil = {'pattern': 'polished', 'color': '#4a3626'}
        leaf = {'pattern': 'polished', 'color': '#4f8a3c'}
        for name, disp, model, bloom, plant in (
            ('potted_flower', 'Potted Flower', POTTED_FLOWER, '#d9534a', 'flower_red'),
            ('potted_fern', 'Potted Fern', POTTED_FERN, '#6aa84f', 'fern'),
        ):
            self.block(
                name,
                disp,
                {
                    'top': pot,
                    'side': pot,
                    'soil': soil,
                    'leaf': leaf,
                    'bloom': {'pattern': 'polished', 'color': bloom},
                    'heart': {'pattern': 'polished', 'color': '#f0c94a'},
                },
                shape='model',
                model=model,
                hardness=0.3,
                solid=False,
            )
            self.recipe('carpenters_bench', [('clay', 1), (plant, 1)], name, 1)
        view = {
            'pal': {
                'f': '#5a3d26',
                'F': '#7a5636',
                's': '#a9cfe6',
                'c': '#eef4f6',
                'm': '#6d7f95',
                'M': '#8fa1b3',
                'w': '#f4f6f8',
                't': '#3f6b3c',
                'T': '#578a4c',
                'l': '#4c86b8',
                'L': '#7fb0d6',
                'g': '#86a854',
            },
            'rows': [
                'ffffffffffffffff',
                'fFFFFFFFFFFFFFFf',
                'fFFFFFFFFFFFFFFf',
                'fFsssssssscsssFf',
                'fFsccsswsscccsFf',
                'fFsssswMwssssmFf',
                'fFsssmMMMmssmMFf',
                'fFssmMMMMMmmMMFf',
                'fFTtmMMMMMMMMtFf',
                'fFTTTtMMMMtTTTFf',
                'fFtTllLLllllTtFf',
                'fFglllllLLlllgFf',
                'fFggglllllggggFf',
                'fFFFFFFFFFFFFFFf',
                'ffffffffffffffff',
                'ffffffffffffffff',
            ],
        }
        self.block(
            'picture',
            'Picture of the Mountains',
            {'top': view, 'side': view},
            shape='model',
            model=PICTURE,
            hardness=0.3,
            tool='axe',
            solid=False,
        )
        self.reg.items['picture']['iconSpec'] = view
        self.recipe('carpenters_bench', [('stick', 4), ('wool', 1)], 'picture', 1)
        chart = {
            'pal': {
                'f': '#5a3d26',
                'p': '#e9d9b2',
                'q': '#d8c290',
                'g': '#a9b57c',
                'w': '#86aebb',
                'i': '#4a3420',
                'r': '#b0402c',
            },
            'rows': [
                '',
                '',
                'ffffffffffffffff',
                'fppppppppppppppf',
                'fpgggppppppwwwpf',
                'fpggggpppwwwwwpf',
                'fppggpprppwwwwpf',
                'fpppppiippppwwpf',
                'fppppipppppppppf',
                'fpgpiiippppggppf',
                'fpgggpppppggggpf',
                'fppgppppprpggppf',
                'fppppppppppppqqf',
                'ffffffffffffffff',
                '',
                '',
            ],
        }
        self.block(
            'wall_map',
            'Map',
            {'top': {'pattern': 'planks', 'color': '#5a3d26'}, 'side': {'pattern': 'planks', 'color': '#5a3d26'}},
            shape='model',
            model=CHART,
            hardness=0.3,
            tool='axe',
            solid=False,
            map=True,
        )
        self.reg.items['wall_map']['iconSpec'] = chart
        # side by side they make one large map (maps.py)
        self.recipe('carpenters_bench', [('planks', 1), ('plant_fiber', 2)], 'wall_map', 2)


STATIONS = {
    'sawbench': ('Sawbench', 'Cuts logs into planks, and planks into slabs, stairs and sticks.'),
    'masons_bench': (
        "Mason's Bench",
        'Cuts stone into polished blocks, bricks, slabs, stairs and walls; mixes concrete.',
    ),
    'kiln': (
        'Kiln',
        'Fires clay into bricks and terracotta, burns limestone into lime and cement, and wood into charcoal. Needs fuel (coal or charcoal) and time.',
    ),
    'furnace': (
        'Furnace',
        'Melts sand into glass, smelts ore into metal and makes alloys. Needs fuel (coal or charcoal) and time.',
    ),
    'dye_vat': ('Dye Vat', 'Makes dyes from plants and minerals, and dyes wool.'),
    'carpenters_bench': (
        "Carpenter's Bench",
        'Makes doors, trapdoors, fences, gates, ladders, tables, chairs, benches, shelves, chests, barrels and beds.',
    ),
    'quern': ('Quern', 'Two millstones turned by hand: grinds grain into flour and meal, and presses oil from seeds.'),
    'kitchen_counter': (
        'Kitchen Counter',
        'Mixes dough and pastry, churns butter, and puts together salads and sandwiches. Put in a recipe and what it asks for.',
    ),
    'oven': (
        'Brick Oven',
        'Bakes bread, pies and cakes, and roasts meat. Put in a recipe, what it asks for and some fuel, and turn the dial.',
    ),
    'stove': (
        'Stove',
        'A pot on an iron stove: soups, stews, porridge, sugar, and boiled water. Put in a recipe, what it asks for and some fuel, and turn the dial.',
    ),
    'anvil': ('Anvil', 'Hammers ingots into plates, rods, wire, nails, tools and blocks of metal.'),
}
