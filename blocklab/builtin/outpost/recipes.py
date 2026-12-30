"""How to make the things here at a crafting table. In the labs' story the plane brought them, and nobody can make more: they're
in that world's setting `uncraftable`.
"""

HOW = [  # what, how many, the rows, what each letter is
    ('outpost:quartz', 1, ['ss', 'ss'], {'s': 'sand'}),  # most of what sand is
    ('outpost:fabricator', 1, ['pgp', 'cqc', 'pip'], {'g': 'glass', 'c': 'copper_ingot', 'q': 'outpost:quartz'}),
    ('power:generator', 1, ['pcp', 'cfc', 'ppp'], {'c': 'copper_ingot', 'f': 'furnace'}),
    ('power:breaker', 1, ['ptp', 'c c'], {'t': 'stick', 'c': 'copper_ingot'}),
    # the computer and what plugs into it
    ('outpost:computer', 1, ['pcp', 'qgq', 'pcp'], {'c': 'copper_ingot', 'q': 'outpost:quartz', 'g': 'gold_ingot'}),
    ('outpost:screen', 1, ['ggg', 'cqc', ' p '], {'g': 'glass', 'c': 'copper_ingot', 'q': 'outpost:quartz'}),
    ('outpost:keyboard', 1, ['yyy', 'pcp'], {'y': 'clay', 'c': 'copper_ingot'}),
    ('outpost:serial_bus', 4, ['ccc', 'ppp'], {'c': 'copper_ingot'}),
    ('outpost:bus', 4, ['yyy', 'ccc', 'yyy'], {'y': 'clay', 'c': 'copper_ingot'}),
    ('outpost:disk_drive', 1, ['ppp', 'cqc', 'ppp'], {'c': 'copper_ingot', 'q': 'outpost:quartz'}),
    ('outpost:robot', 1, ['pgp', 'cqc', 'i i'], {'g': 'glass', 'c': 'copper_ingot', 'q': 'outpost:quartz'}),
    # water
    ('outpost:pump', 1, [' c ', 'pip', ' p '], {'c': 'copper_ingot'}),
    ('outpost:intake', 1, ['p p', ' p '], {}),
    ('outpost:filter', 1, ['psp', 'plp', 'psp'], {'s': 'sand', 'l': 'charcoal'}),
    ('outpost:rain_barrel', 1, ['n n', 'npn', 'nnn'], {'n': 'planks'}),
    # sensors: something that changes, in a case
    ('outpost:thermometer', 1, ['g', 'c', 'p'], {'g': 'glass', 'c': 'copper_ingot'}),
    ('outpost:sensor_rain', 1, ['c c', 'pqp'], {'c': 'copper_ingot', 'q': 'outpost:quartz'}),
    ('outpost:sensor_ice', 1, ['ccc', 'pqp'], {'c': 'copper_ingot', 'q': 'outpost:quartz'}),
    ('outpost:sensor_mud', 1, ['g g', 'pqp'], {'g': 'glass', 'q': 'outpost:quartz'}),
    # warm and cold
    ('outpost:furnace', 1, ['ppp', 'pfp', 'i i'], {'f': 'furnace'}),
    ('outpost:heater', 1, ['ccc', 'ppp'], {'c': 'copper_ingot'}),
    ('outpost:vents', 1, ['iii', 'pcp'], {'c': 'copper_ingot'}),
    ('outpost:beacon', 1, ['g', 'q', 'p'], {'g': 'glass', 'q': 'outpost:quartz'}),
    # fishing
    ('outpost:arm', 1, ['  i', ' i ', 'pc '], {'c': 'copper_ingot'}),
    ('outpost:reel', 1, ['fif', 'pcp'], {'f': 'plant_fiber', 'c': 'copper_ingot'}),
    ('outpost:cutter', 1, ['i i', ' c ', 'p p'], {'c': 'copper_ingot'}),
    ('outpost:chute', 1, ['p p', 'pcp'], {'c': 'copper_ingot'}),
    ('outpost:bait_box', 1, ['ncn', 'nnn'], {'n': 'planks', 'c': 'copper_ingot'}),
    ('outpost:fish_store', 1, ['npn', 'ncn', 'npn'], {'n': 'planks', 'c': 'copper_ingot'}),
    ('outpost:line_out', 1, ['f', 'c', 'p'], {'f': 'plant_fiber', 'c': 'copper_ingot'}),
    ('outpost:float_sensor', 1, ['n', 'c', 'p'], {'n': 'planks', 'c': 'copper_ingot'}),
    ('outpost:hook_sensor', 1, ['i', 'c', 'p'], {'c': 'copper_ingot'}),
]


def setup_recipes(api):
    for out, n, rows, key in HOW:
        api.recipes.add((out, n), rows, {'p': 'iron_plate', 'i': 'iron_rod', **key})
