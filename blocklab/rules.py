"""The built-in block rules: water flow, falling sand, plants needing ground, grass spreading, berries growing back.

Each rule is a function rule(world, x, y, z), attached to a block in install(). Mods add rules the same way.
"""

FLAT4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
WATER_DELAY = 5  # ticks between steps of flowing water
# how likely a crop is to grow when its turn comes, by the soil it's in
GROWS = {'farmland_wet': 1.0, 'farmland': 0.3, 'farmland_poor_wet': 0.4, 'farmland_poor': 0.12}
SPROUTED = 1  # the meta of a mushroom that came up after rain, and will go again


def fill_rule(reg, full):
    """on_update for a block that holds water (a pail): water above it or beside it turns it into the block named
    `full`.
    """

    def fill(w, x, y, z):
        water = reg.B['water']
        if w.get_block(x, y + 1, z) == water or any(w.get_block(x + dx, y, z + dz) == water for dx, dz in FLAT4):
            w.set_block(x, y, z, reg.B[full], w.get_meta(x, y, z))

    return fill


def install(reg):
    B, blocks, solid, cross, opaque = reg.B, reg.blocks, reg.solid, reg.cross, reg.opaque
    water = B['water']

    def can_fall_into(id):
        return id == 0 or id == water or cross[id]

    # sand and gravel fall
    def fall_check(w, x, y, z):
        if y > 0 and can_fall_into(w.get_block(x, y - 1, z)):
            w.schedule_tick(x, y, z, 2)

    def fall(w, x, y, z):
        id = w.get_block(x, y, z)
        if y > 0 and can_fall_into(w.get_block(x, y - 1, z)):
            if w.set_block(x, y, z, 0):
                w.set_block(x, y - 1, z, id)

    for n in ('sand', 'red_sand', 'gravel'):
        blocks[B[n]].on_update, blocks[B[n]].on_tick = fall_check, fall

    # pails fill when water reaches them
    for b in blocks:
        if b.extra.get('fills'):
            b.on_update = fill_rule(reg, b.extra['fills'])

    # plants need ground under them
    def needs_ground(w, x, y, z):
        if not solid[w.get_block(x, y - 1, z)]:
            w.set_block(x, y, z, 0)

    for n in (
        'tall_grass',
        'flower_red',
        'flower_yellow',
        'flower_blue',
        'dead_bush',
        'berry_bush',
        'berry_bush_empty',
        'campfire',
        'campfire_out',
        'torch',
        'bluebell',
        'foxglove',
        'daisy',
        'lupine',
        'heather',
        'clover',
        'bracken',
        'young_fir',
        'raspberry_bush',
        'raspberry_bush_empty',
        'blueberry_bush',
        'blueberry_bush_empty',
        'mushroom_brown',
        'mushroom_red',
        'wild_carrot',
        'wild_potato',
        'fallen_apple',
        'nut_pile',
    ):
        blocks[B[n]].on_update = needs_ground

    def needs_ground_or_cattail(w, x, y, z):
        b = w.get_block(x, y - 1, z)
        if not solid[b] and b != B['cattail']:
            w.set_block(x, y, z, 0)

    for n in ('fern', 'shrub', 'cattail'):
        blocks[B[n]].on_update = needs_ground_or_cattail

    def vine(w, x, y, z):  # vines hang from something above, or cling to a trunk beside them
        up = w.get_block(x, y + 1, z)
        if up == B['vine'] or (up and not cross[up] and not blocks[up].liquid):
            return
        if any(solid[w.get_block(x + dx, y, z + dz)] for dx, dz in FLAT4):
            return
        w.set_block(x, y, z, 0)

    blocks[B['vine']].on_update = vine

    def hangs(w, x, y, z):  # from whatever is over it
        if w.get_block(x, y + 1, z) in (0, water):
            w.set_block(x, y, z, 0)

    def on_bark(w, x, y, z):  # sap
        a, b = ((0, -1), (1, 0), (0, 1), (-1, 0))[w.get_meta(x, y, z) & 3]
        if not w.block_name(x + a, y, z + b).endswith('log'):
            w.set_block(x, y, z, 0)

    def stands(w, x, y, z):
        if w.get_block(x, y - 1, z) in (0, water):
            w.set_block(x, y, z, 0)

    for n, rule in (
        ('sapling', stands),
        ('apple_sapling', stands),
        ('pear_sapling', stands),
        ('cherry_sapling', stands),
        ('sap', on_bark),
        ('stalactite', hangs),
        ('wild_hive', hangs),
        ('stalagmite', stands),
        ('burrow', stands),
        ('den', stands),
    ):
        if n in B:
            blocks[B[n]].on_update = rule

    def lily(w, x, y, z):  # floats on water
        if w.get_block(x, y - 1, z) != water:
            w.set_block(x, y, z, 0)

    blocks[B['lily_pad']].on_update = lily

    def berries_regrow(w, x, y, z):
        if w.random() < 0.2:
            w.set_block(x, y, z, B['berry_bush'])

    blocks[B['berry_bush_empty']].on_random_tick = berries_regrow

    def regrow(full):
        def f(w, x, y, z):
            if w.random() < 0.2:
                w.set_block(x, y, z, full)

        return f

    for b in blocks:
        if b.extra.get('regrows'):
            b.on_random_tick = regrow(B[b.extra['regrows']])

    def dirt(w, x, y, z):  # grass spreads onto lit dirt next to it
        if opaque[w.get_block(x, y + 1, z)]:
            return
        dx, dy, dz = int(w.random() * 3) - 1, int(w.random() * 3) - 1, int(w.random() * 3) - 1
        if w.get_block(x + dx, y + dy, z + dz) == B['grass']:
            w.set_block(x, y, z, B['grass'])

    blocks[B['dirt']].on_random_tick = dirt

    def grass(w, x, y, z):  # grass dies under cover; now and then something sprouts on it
        above = w.get_block(x, y + 1, z)
        if opaque[above]:
            w.set_block(x, y, z, B['dirt'])
            return
        if above == 0 and w.damp and w.random() < 0.004:  # mushrooms come up after rain, in twos and threes
            k = w.biome_at(x, z)['key']
            if any(s in k for s in ('forest', 'taiga', 'swamp', 'jungle')):
                kind = B['mushroom_brown' if w.random() < 0.8 else 'mushroom_red']
                for dx, dz in ((0, 0), (int(w.random() * 3) - 1, 1), (1, int(w.random() * 3) - 1)):
                    if w.get_block(x + dx, y, z + dz) == B['grass'] and w.get_block(x + dx, y + 1, z + dz) == 0:
                        w.set_block(x + dx, y + 1, z + dz, kind, SPROUTED)
                return
        if above != 0 or w.random() > 0.0015:
            return
        k, r = w.biome_at(x, z)['key'], w.random()
        if any(s in k for s in ('forest', 'taiga', 'swamp')):
            pick = (
                'mushroom_brown'
                if r < 0.25
                else 'mushroom_red'
                if r < 0.32
                else ('fallen_apple' if k == 'forest' else 'nut_pile')
                if r < 0.42
                else 'tall_grass'
            )
        else:
            pick = (
                'wild_carrot'
                if r < 0.06
                else 'wild_potato'
                if r < 0.1
                else 'flower_yellow'
                if r < 0.18
                else 'tall_grass'
            )
        wild = getattr(reg, 'wild_crops', {}).get(k)
        # a wild crop: harvest it for seeds
        if wild and w.random() < 0.12:
            pick = wild[int(w.random() * len(wild))]
        w.set_block(x, y + 1, z, B[pick])

    blocks[B['grass']].on_random_tick = grass

    def nuts(w, x, y, z):  # a squirrel comes for them (farm.py)
        if w.on_nuts and w.random() < 0.5:
            w.on_nuts(x, y, z)

    blocks[B['nut_pile']].on_random_tick = nuts

    def mushroom(w, x, y, z):  # the ones that came up in the rain don't last once it's dry
        if w.get_meta(x, y, z) == SPROUTED and not w.damp and w.random() < 0.2:
            w.set_block(x, y, z, 0)

    for n in ('mushroom_brown', 'mushroom_red'):
        blocks[B[n]].on_random_tick = mushroom

    # Farming. Tilled soil is wet when there's water within 4 blocks (at its level or one below); crops grow on it,
    # much faster when it's wet. Bare dry soil goes back to dirt after a while.
    if 'farmland' in B:
        dry, wet = B['farmland'], B['farmland_wet']
        # (tired soil: farm.py)
        poor, poor_wet = B['farmland_poor'], B['farmland_poor_wet']

        def watered(w, x, y, z):
            for dy in (0, -1, 1):
                for dz in range(-4, 5):
                    for dx in range(-4, 5):
                        b = w.get_block(x + dx, y + dy, z + dz)
                        # (a trough stands on the ground beside the field)
                        if b == water and dy < 1 or b in reg.wet_blocks:
                            return True
            return False

        def soil_update(w, x, y, z):
            if opaque[w.get_block(x, y + 1, z)]:
                w.set_block(x, y, z, B['dirt'])
                return
            now = w.get_block(x, y, z)
            pair = (poor, poor_wet) if now in (poor, poor_wet) else (dry, wet)
            want = pair[watered(w, x, y, z)]
            if now != want:
                w.set_block(x, y, z, want)

        def soil_tick(w, x, y, z):
            soil_update(w, x, y, z)
            if w.get_block(x, y, z) == dry and w.get_block(x, y + 1, z) == 0 and w.random() < 0.1:
                w.set_block(x, y, z, B['dirt'])

        for b in (dry, wet, poor, poor_wet):
            blocks[b].on_update, blocks[b].on_random_tick = soil_update, soil_tick

        ground = {dry, wet, poor, poor_wet, B['grass'], B['dirt']}

        def crop_needs_soil(w, x, y, z):
            if w.get_block(x, y - 1, z) not in ground:
                w.set_block(x, y, z, 0)

        def crop_grow(w, x, y, z):
            below = w.get_block(x, y - 1, z)
            nxt = blocks[w.get_block(x, y, z)].extra.get('crop')
            if nxt and w.random() < GROWS.get(blocks[below].name, 0):
                w.set_block(x, y, z, B[nxt])

        for b in blocks:
            if 'crop' in b.extra:
                b.on_update = crop_needs_soil
                if b.extra['crop']:
                    b.on_random_tick = crop_grow

    # Water. meta 0 = source, 1..7 = flowing (distance from a source), 8 = falling
    def water_update(w, x, y, z):
        w.schedule_tick(x, y, z, WATER_DELAY)

    def water_tick(w, x, y, z):
        m = w.get_meta(x, y, z)
        if m != 0:  # flowing water must be fed from above or from a lower level beside it
            want = -1
            if w.get_block(x, y + 1, z) == water:
                want = 8
            else:
                for dx, dz in FLAT4:
                    if w.get_block(x + dx, y, z + dz) == water:
                        nm = w.get_meta(x + dx, y, z + dz)
                        lvl = 1 if nm in (0, 8) else nm + 1
                        if lvl <= 7 and (want == -1 or lvl < want):
                            want = lvl
            if want == -1:
                w.set_block(x, y, z, 0)
                return
            if want != m:
                w.set_block(x, y, z, water, want)
                return
        below = w.get_block(x, y - 1, z) if y > 0 else B['bedrock']
        if below == 0 or cross[below]:
            w.set_block(x, y - 1, z, water, 8)
            return
        if below == water and m != 0:
            return
        nxt = 1 if m in (0, 8) else m + 1
        if nxt > 7:
            return
        for dx, dz in FLAT4:
            n = w.get_block(x + dx, y, z + dz)
            if n == 0 or cross[n]:
                w.set_block(x + dx, y, z + dz, water, nxt)
            elif n == water:
                nm = w.get_meta(x + dx, y, z + dz)
                if nm not in (0, 8) and nm > nxt:
                    w.set_block(x + dx, y, z + dz, water, nxt)

    blocks[water].on_update, blocks[water].on_tick = water_update, water_tick
