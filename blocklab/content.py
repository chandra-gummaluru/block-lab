"""BlockLab's real-world materials, generated as families: each material comes in several forms (a stone as a natural
block, rubble, polished, bricks, and each of those as a slab, stairs and a wall), with recipes for the workstation that
makes each form, and a texture description the browser paints (a pattern and a base colour).

Everything here is real: wood species, rock types, fired clay, concrete, glass, dyes made from real plants and minerals.
Block names are stable (saved worlds store names), so families can grow; ids are just positions in the list.

Workstation recipes are {"station": name, "in": [[item, count], ...], "out": [item, count]}. The crafting table keeps
its shaped recipes (recipes.json).
"""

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
    ('white', 'White', '#f0eee8', 'limestone'),      # lime: burnt limestone
    ('black', 'Black', '#25232a', 'coal'),           # carbon black
    ('red', 'Red', '#b8352e', 'flower_red'),         # poppy-like red flowers
    ('yellow', 'Yellow', '#e8c234', 'flower_yellow'),
    ('blue', 'Blue', '#3a5cb8', 'flower_blue'),      # woad / cornflower
    ('green', 'Green', '#4e7a34', 'cactus'),
    ('brown', 'Brown', '#7a5232', 'nuts'),           # walnut hulls
    ('orange', 'Orange', '#e0782c', None),           # red + yellow
    ('purple', 'Purple', '#7a3e9a', None),           # red + blue
    ('grey', 'Grey', '#808080', None),               # black + white
    ('light_blue', 'Light Blue', '#7aaee0', None),   # blue + white
    ('pink', 'Pink', '#e894ac', None),               # red + white
]
# Metals: real ores (and the mineral each comes from), pure metals and alloys. colour, ore mineral colour, the
# pickaxe tier needed to mine the ore, and tools: None (too soft or too precious) or (tier, speed, durability).
METALS = [
    # name, display, colour, ore (mineral colour, tier, depth range, display) or None for alloys, tools
    ('copper', 'Copper', '#c8784a', ('#3e9a6a', 2, (24, 80), 'Copper Ore'), (2, 4.5, 100)),       # malachite, green
    ('tin', 'Tin', '#c4c8cc', ('#5a4a42', 2, (8, 56), 'Tin Ore'), None),                         # cassiterite, dark brown
    ('zinc', 'Zinc', '#a6b0ba', ('#9a8a5a', 2, (8, 56), 'Zinc Ore'), None),                       # sphalerite, resin brown
    ('lead', 'Lead', '#6c7380', ('#a0a8b4', 2, (4, 44), 'Lead Ore'), None),                       # galena, silvery cubes
    ('silver', 'Silver', '#d8dce4', ('#e8ecf2', 3, (4, 36), 'Silver Ore'), None),
    ('gold', 'Gold', '#e8c040', ('#f0c830', 3, (2, 30), 'Gold Ore'), None),
    ('iron', 'Iron', '#c8c8d0', None, None),                                                    # ore and tools already exist
    ('bronze', 'Bronze', '#b07a3c', None, (3, 5.5, 220)),                                        # copper and tin
    ('brass', 'Brass', '#d4ae48', None, None),                                                   # copper and zinc
    ('steel', 'Steel', '#98a2b0', None, (4, 8, 500)),                                            # iron and carbon
]
ALLOYS = {   # furnace: what goes in for one batch, and how many ingots come out
    'bronze': ([('copper_ingot', 3), ('tin_ingot', 1)], 4),
    'brass': ([('copper_ingot', 2), ('zinc_ingot', 1)], 3),
    'steel': ([('iron_ingot', 1), ('coal', 1)], 1),      # carbon from coal, as in a cementation furnace
}
WIRE = ('copper', 'iron', 'steel', 'silver', 'gold', 'brass')
NAILS = ('iron', 'steel', 'copper')
TREE_SPECIES = {   # which real trees grow where the world's tree shapes are (worlds with geology)
    'oak': ['log', 'maple_log', 'ash_log', 'beech_log', 'walnut_log', 'cherry_log'],
    'spruce': ['spruce_log', 'pine_log', 'cedar_log', 'larch_log'],
    'jungle': ['jungle_log', 'teak_log'],
}

DYE_MIX = {'orange': ('red', 'yellow'), 'purple': ('red', 'blue'), 'grey': ('black', 'white'), 'light_blue': ('blue', 'white'), 'pink': ('red', 'white')}


def build(reg):
    """Add every family to the registry (after the base JSON)."""
    g = _Gen(reg)
    g.stations()
    g.woods()
    g.stones()
    g.clay()
    g.dyes()
    g.wool_and_glass()
    g.concrete()
    g.metals()
    return g


class _Gen:
    def __init__(self, reg):
        self.reg = reg

    # helpers
    def block(self, name, display, tex_data=None, **o):
        """A block whose faces the browser paints from tex_data: {top, side, bottom} each a pattern spec
        ({'pattern': ..., 'color': ...}) or 'tile:<name>' to reuse a built-in texture."""
        if name in self.reg.B: return self.reg.blocks[self.reg.B[name]]
        if tex_data:
            faces = {'top': tex_data['top'], 'side': tex_data.get('side', tex_data['top']), 'bottom': tex_data.get('bottom', tex_data['top'])}
            o['tex_data'] = faces
            o['tex'] = {f: f'{name}#{f}' for f in ('top', 'side', 'bottom')}
        return self.reg.define_block(name, display=display, **o)

    def item(self, name, display, icon=None, **o):
        if name in self.reg.items: return
        self.reg.define_item(name, display=display, **({'iconSpec': icon} if icon else {}), **o)

    def tag(self, item, tag):
        """Recipes that ask for <tag> also take this item (any planks where planks are needed)."""
        if item != tag: self.reg.items[item].setdefault('tags', []).append(tag)

    def recipe(self, station, ins, out, n=1, time=0):
        """time: seconds per batch for stations that work on their own (furnace, kiln); the rest are instant."""
        r = {'station': station, 'in': [[i, c] for i, c in ins], 'out': [out, n]}
        if time: r['time'] = time
        self.reg.recipes.append(r)

    def icon_from(self, base, colours):
        """An item picture copied from a base item with its metal colours swapped (a copper pickaxe from the iron one)."""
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
        self.block('sawbench', 'Sawbench', T({'pattern': 'sawbench_top', 'color': '#b58d66'}, {'pattern': 'bench_side', 'color': '#b58d66'}),
                   hardness=2.5, tool='axe', station='sawbench')
        self.block('masons_bench', "Mason's Bench", T({'pattern': 'mason_top', 'color': '#8c8c8c'}, {'pattern': 'bench_side', 'color': '#9a9a9a'}),
                   hardness=3, tool='pickaxe', tier=1, station='masons_bench')
        self.block('kiln', 'Kiln', T({'pattern': 'kiln_top', 'color': '#a8583a'}, {'pattern': 'kiln_side', 'color': '#a8583a'}),
                   hardness=3, tool='pickaxe', tier=1, station='kiln', light=0)
        self.block('furnace', 'Furnace', T({'pattern': 'furnace_top', 'color': '#7a7a7a'}, {'pattern': 'furnace_side', 'color': '#7a7a7a'}),
                   hardness=3.5, tool='pickaxe', tier=1, station='furnace')
        self.block('dye_vat', 'Dye Vat', T({'pattern': 'vat_top', 'color': '#8a6440'}, {'pattern': 'vat_side', 'color': '#8a6440'}),
                   hardness=2, tool='axe', station='dye_vat')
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
                self.block(log, f'{disp} Log', {'top': {'pattern': 'log_top', 'color': plank, 'rim': bark}, 'side': {'pattern': 'bark', 'color': bark}},
                           hardness=2, tool='axe')
            else:
                b = self.reg.blocks[self.reg.B[log]]
                if name == 'mahogany': b.display = 'Mahogany Log'      # the jungle tree is a mahogany
                elif name == 'oak': b.display = 'Oak Log'
            if not planks:
                planks = f'{name}_planks'
                self.block(planks, f'{disp} Planks', {'top': {'pattern': 'planks', 'color': plank}, 'side': {'pattern': 'planks', 'color': plank}},
                           hardness=2, tool='axe')
                tex = {'top': {'pattern': 'planks', 'color': plank}, 'side': {'pattern': 'planks', 'color': plank}}
            else:
                self.reg.blocks[self.reg.B[planks]].display = 'Oak Planks'
                tex = {'top': 'tile:planks', 'side': 'tile:planks'}
            self.recipe('sawbench', [(log, 1)], planks, 6)          # a saw wastes less than an axe: 6, not 4
            self.tag(planks, 'planks'); self.tag(log, 'log')
            if not self.reg.B.get(log) or log not in ('log', 'birch_log', 'spruce_log', 'jungle_log', 'acacia_log'):
                self.reg.recipes.append({'shapeless': [log], 'out': [planks, 4]})   # by hand at the table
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
            light = _shade(col, 1.12); dark = _shade(col, 0.8)
            if existing:
                natural, rubble, bricks = existing
                polished = 'polished_stone'
                self.block(polished, 'Polished Stone', {'top': {'pattern': 'polished', 'color': col}, 'side': {'pattern': 'polished', 'color': col}},
                           hardness=1.5, tool='pickaxe', tier=1)
                tex = lambda b: {'top': f'tile:{b}', 'side': f'tile:{b}'}
                texes = {rubble: tex('cobblestone'), polished: {'top': {'pattern': 'polished', 'color': col}, 'side': {'pattern': 'polished', 'color': col}},
                         bricks: tex('stone_bricks')}
                bases = {rubble: 'cobblestone', polished: 'polished_stone', bricks: 'stone_brick'}
            else:
                natural, rubble, polished, bricks = name, f'{name}_rubble', f'polished_{name}', f'{name}_bricks'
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
            dn = {rubble: f'{disp} Rubble' if not existing else 'Cobblestone', polished: f'Polished {disp}', bricks: f'{disp} Brick' if not existing else 'Stone Brick'}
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
        self.block('clay', 'Clay', {'top': {'pattern': 'clay', 'color': '#9aa4b0'}, 'side': {'pattern': 'clay', 'color': '#9aa4b0'}},
                   hardness=0.6, tool='shovel')
        brick = {'top': {'pattern': 'bricks_clay', 'color': '#a0523a'}, 'side': {'pattern': 'bricks_clay', 'color': '#a0523a'}}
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
            if src: self.recipe('dye_vat', [(src, 1)], f'{name}_dye', 2)
        for out, (a, b) in DYE_MIX.items():
            self.recipe('dye_vat', [(f'{a}_dye', 1), (f'{b}_dye', 1)], f'{out}_dye', 2)

    # ----- wool and carpets, glass and panes, dyed in the vat or coloured in the furnace -----
    def wool_and_glass(self):
        self.reg.blocks[self.reg.B['wool']].display = 'White Wool'
        self.block('white_carpet', 'White Carpet', {'top': 'tile:wool', 'side': 'tile:wool'}, shape='carpet', hardness=0.1)
        self.recipe('sawbench', [('wool', 2)], 'white_carpet', 3)   # cut on the bench
        self.block('glass_pane', 'Glass Pane', {'top': 'tile:glass', 'side': 'tile:glass'}, shape='pane', hardness=0.3, transparent=True)
        self.recipe('masons_bench', [('glass', 3)], 'glass_pane', 8)
        for name, disp, col, src in DYES:
            if name == 'white': continue
            spec = {'top': {'pattern': 'wool', 'color': col}, 'side': {'pattern': 'wool', 'color': col}}
            self.block(f'{name}_wool', f'{disp} Wool', spec, hardness=0.8)
            self.block(f'{name}_carpet', f'{disp} Carpet', spec, shape='carpet', hardness=0.1)
            self.recipe('dye_vat', [('wool', 1), (f'{name}_dye', 1)], f'{name}_wool', 1)
            self.recipe('sawbench', [(f'{name}_wool', 2)], f'{name}_carpet', 3)
            gspec = {'top': {'pattern': 'glass', 'color': col}, 'side': {'pattern': 'glass', 'color': col}}  # noqa
            self.block(f'{name}_glass', f'{disp} Stained Glass', gspec, hardness=0.3, transparent=True)
            self.block(f'{name}_glass_pane', f'{disp} Stained Glass Pane', gspec, shape='pane', hardness=0.3, transparent=True)
            self.recipe('furnace', [('glass', 4), (f'{name}_dye', 1), ('fuel', 1)], f'{name}_glass', 4, time=10)
            self.recipe('masons_bench', [(f'{name}_glass', 3)], f'{name}_glass_pane', 8)
        # glass is sand melted in a furnace, and iron is smelted there: both need fuel
        self.recipe('furnace', [('sand', 2), ('fuel', 1)], 'glass', 2, time=8)
        self.recipe('furnace', [('red_sand', 2), ('fuel', 1)], 'glass', 2, time=8)
        self.recipe('kiln', [('cobblestone', 1), ('fuel', 1)], 'stone', 1, time=10)   # rubble fired back into solid stone

    # ----- metals: ores smelted in the furnace, alloyed, and worked on the anvil -----
    def metals(self):
        # fuel: coal, or charcoal made by burning wood slowly in a kiln
        self.item('charcoal', 'Charcoal', icon=self.icon_from('coal', {'k': [48, 44, 42], 'K': [96, 88, 80]}))
        self.tag('coal', 'fuel'); self.tag('charcoal', 'fuel')
        self.recipe('kiln', [('log', 2)], 'charcoal', 2, time=20)
        # the anvil: hammered from iron, a smith's workstation
        self.block('anvil', 'Anvil', {'top': {'pattern': 'anvil_top', 'color': '#5a5e68'}, 'side': {'pattern': 'anvil_side', 'color': '#5a5e68'}},
                   hardness=5, tool='pickaxe', tier=2, station='anvil', transparent=True)
        self.shaped(['III', ' I ', 'III'], {'I': 'iron_ingot'}, 'anvil')
        rgb = lambda h, k=1.0: [max(0, min(255, int(int(h[i:i + 2], 16) * k))) for i in (1, 3, 5)]
        for name, disp, col, ore, tools in METALS:
            ingot = f'{name}_ingot'
            if name != 'iron':
                self.item(ingot, f'{disp} Ingot', icon=self.icon_from('iron_ingot', {'h': rgb(col), 'H': rgb(col, 1.18), 'd': rgb(col, 0.68)}))
            if ore:
                mineral, tier, (lo, hi), odisp = ore
                raw = f'raw_{name}'
                self.item(raw, f'Raw {disp}', icon=self.icon_from('raw_iron', {'k': rgb(mineral, 0.85), 'K': rgb(mineral, 1.2)}))
                self.block(f'{name}_ore', odisp, {'top': {'pattern': 'ore', 'color': mineral}, 'side': {'pattern': 'ore', 'color': mineral}},
                           hardness=3, tool='pickaxe', tier=tier, drops=[[raw, 1, 1, 1]])
                self.reg.ore_veins.append((f'{name}_ore', lo, hi, {'copper': 0.79, 'silver': 0.9, 'gold': 0.92}.get(name, 0.83)))
                self.recipe('furnace', [(raw, 1), ('fuel', 1)], ingot, 1, time=10)
            elif name == 'iron':
                self.recipe('furnace', [('raw_iron', 1), ('fuel', 1)], ingot, 1, time=10)
            else:
                ins, n = ALLOYS[name]
                self.recipe('furnace', ins + [('fuel', 1)], ingot, n, time=14)
            # worked on the anvil: plates and rods, wire drawn from rods, nails
            self.item(f'{name}_plate', f'{disp} Plate', icon={'pattern': 'plate', 'color': col})
            self.item(f'{name}_rod', f'{disp} Rod', icon={'pattern': 'rod', 'color': col})
            self.recipe('anvil', [(ingot, 1)], f'{name}_plate', 1)
            self.recipe('anvil', [(ingot, 1)], f'{name}_rod', 2)
            if name in WIRE:
                self.item(f'{name}_wire', f'{disp} Wire', icon={'pattern': 'wire', 'color': col})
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
                        if dur: t['dur'] = dur
                        self.item(tname, f'{disp} {kind.title()}', icon=self.icon_from(f'iron_{kind}', {'h': rgb(col), 'H': rgb(col, 1.2)}), stack=1, tool=t)
                    self.recipe('anvil', [(ingot, n), ('stick', 2)], tname, 1)
        # solder: tin and lead, melted together; for joining wires and pipes
        self.item('solder', 'Solder', icon={'pattern': 'wire', 'color': '#b8bcc4'})
        self.recipe('furnace', [('tin_ingot', 1), ('lead_ingot', 1), ('fuel', 1)], 'solder', 4, time=8)

    # ----- concrete: cement, sand and gravel, cast into blocks; pigments colour it -----
    def concrete(self):
        cols = [('grey', 'Concrete', '#9c9a96')] + [(n, f'{d} Concrete', c) for n, d, c, _ in DYES if n in ('white', 'black', 'red', 'yellow', 'blue', 'green', 'brown', 'orange')]
        for name, disp, col in cols:
            full = 'concrete' if name == 'grey' else f'{name}_concrete'
            spec = {'top': {'pattern': 'concrete', 'color': col}, 'side': {'pattern': 'concrete', 'color': col}}
            self.block(full, disp, spec, hardness=1.8, tool='pickaxe', tier=1)
            kw = dict(hardness=1.8, tool='pickaxe', tier=1)
            self.block(f'{full}_slab', f'{disp} Slab', spec, shape='slab', **kw)
            self.block(f'{full}_stairs', f'{disp} Stairs', spec, shape='stairs', **kw)
            self.recipe('masons_bench', [(full, 1)], f'{full}_slab', 2)
            self.recipe('masons_bench', [(full, 3)], f'{full}_stairs', 4)
            if name == 'grey': self.recipe('masons_bench', [('cement', 1), ('sand', 2), ('gravel', 2)], 'concrete', 4)
            else: self.recipe('masons_bench', [('concrete', 4), (f'{name}_dye', 1)], full, 4)


def _shade(hexcol, k):
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(v * k))) for v in (r, g, b))


STATIONS = {
    'sawbench': ('Sawbench', 'Cuts logs into planks, and planks into slabs, stairs and sticks.'),
    'masons_bench': ("Mason's Bench", 'Cuts stone into polished blocks, bricks, slabs, stairs and walls; mixes concrete.'),
    'kiln': ('Kiln', 'Fires clay into bricks and terracotta, burns limestone into lime and cement, and wood into charcoal. Needs fuel (coal or charcoal) and time.'),
    'furnace': ('Furnace', 'Melts sand into glass, smelts ore into metal and makes alloys. Needs fuel (coal or charcoal) and time.'),
    'dye_vat': ('Dye Vat', 'Makes dyes from plants and minerals, and dyes wool.'),
    'anvil': ('Anvil', 'Hammers ingots into plates, rods, wire, nails, tools and blocks of metal.'),
}
