"""How things are laid out on a workbench. The sawbench, the mason's bench, the carpenter's bench, the anvil, the dye
vat and the quern have a grid like the worktable's, and every recipe made on one has a shape on it. The shape comes
from what's being made, so that a door is laid out the same way in every wood.

In a shape, a capital is the recipe's first ingredient (A), its second (B) and so on. What isn't listed here is laid out
in rows. Where two recipes have the same shape of the same thing (a plate or two rods from one ingot), the bench lets the
player choose which to make.
"""

import re

BENCHES = ('sawbench', 'masons_bench', 'carpenters_bench', 'anvil', 'dye_vat', 'quern')

# (bench, what's made: a pattern for its whole name, the shape)
SHAPES = [
    (b, re.compile(rf'(?:{name})$'), shape.split('/'))
    for b, name, shape in (
        ('sawbench', r'.*_slab', 'AAA'),
        ('sawbench', r'.*_stairs', 'A./AA'),
        ('sawbench', r'.*_carpet', 'AA'),
        ('masons_bench', r'.*_slab', 'AAA'),
        ('masons_bench', r'.*_stairs', 'A./AA'),
        ('masons_bench', r'.*_bricks|(red_)?sandstone', 'AA/AA'),
        ('masons_bench', r'.*glass_pane', 'AAA'),
        ('masons_bench', r'concrete', 'BAB/C.C'),
        ('masons_bench', r'.*_concrete', '.A./ABA/.A.'),
        ('carpenters_bench', r'.*_door', 'AAB/AA./AAB'),
        ('carpenters_bench', r'.*_trapdoor', 'AAA/.B.'),
        ('carpenters_bench', r'.*_fence', 'ABA/.B.'),
        ('carpenters_bench', r'.*_fence_gate', 'BAB/BAB'),
        ('carpenters_bench', r'.*_table', 'AAA/B.B/B.B'),
        ('carpenters_bench', r'.*_chair', 'B../BAA/B.B'),
        ('carpenters_bench', r'.*_bench', 'AAA/B.B'),
        ('carpenters_bench', r'.*_shelves', 'AAA/.../AAA'),
        ('carpenters_bench', r'.*_chest', 'AAA/A.A/AAA'),
        ('carpenters_bench', r'.*_shutter', 'A/A'),
        ('carpenters_bench', r'ladder', 'A.A/AAA/A.A'),
        ('carpenters_bench', r'sign', 'A/B'),
        ('carpenters_bench', r'barrel', 'ABA/A.A/ABA'),
        ('carpenters_bench', r'(.*_)?bed', 'BBB/AAA'),
        ('carpenters_bench', r'wooden_pail', 'ABA/.A.'),
        ('carpenters_bench', r'bucket', 'ABA'),
        ('carpenters_bench', r'.*_armchair', 'BCB/ACA/B.B'),
        ('carpenters_bench', r'bookshelf', 'AAA/B.B/AAA'),
        ('carpenters_bench', r'potted_.*', 'B/A'),
        ('carpenters_bench', r'picture', '.A./ABA/.A.'),
        ('carpenters_bench', r'wall_map', 'BAB'),
        ('carpenters_bench', r'snowshoes', 'ABA/B.B/ABA'),
        ('carpenters_bench', r'antlers', 'A.A/.A./.B.'),
        ('carpenters_bench', r'dried_herbs', '.B./AAA'),
        ('carpenters_bench', r'dried_fish', 'ABA'),
        ('carpenters_bench', r'fishing_net', 'AAA/AAA'),
        ('carpenters_bench', r'fir_wreath', '.A./A.A/B.B'),
        ('carpenters_bench', r'coiled_rope', 'AAA/A.A'),
        ('carpenters_bench', r'hand_saw', 'AA/BB'),
        ('carpenters_bench', r'crossed_oars', 'A.A/.B./A.A'),
        ('carpenters_bench', r'deer_hide', 'BAB'),
        ('carpenters_bench', r'straw_mat', 'AA/AA'),
        ('carpenters_bench', r'window_box', 'BC/AA'),
        ('carpenters_bench', r'wood_pile', 'AA'),
        ('carpenters_bench', r'crate', 'AA/AA'),
        ('carpenters_bench', r'sack', 'A.A/A.A/.A.'),
        ('carpenters_bench', r'tool_rack', '.C./.A./BBB'),
        ('carpenters_bench', r'birdhouse', 'A/A/B'),
        ('carpenters_bench', r'weathervane', 'B/A'),
        ('carpenters_bench', r'stone_lantern', 'A/B/A'),
        ('carpenters_bench', r'cairn', 'A/A'),
        ('anvil', r'.*_pickaxe', 'AAA/.B./.B.'),
        ('anvil', r'.*_axe', 'AA/AB/.B'),
        ('anvil', r'.*_shovel', 'A/B/B'),
        ('anvil', r'.*_hoe', 'AA/.B/.B'),
        ('anvil', r'.*_block', 'AAA/AAA/AAA'),
        ('anvil', r'iron_door', 'AA/AA/AA'),
        ('anvil', r'iron_trapdoor', 'AAA'),
        ('anvil', r'.*lantern', 'A/C/B'),
        ('anvil', r'stove', 'AAA/A.A/B.B'),
        ('dye_vat', r'.*_wool', 'A/B'),
        ('quern', r'.*_oil', 'AA/AA'),
    )
]


def shape(r):
    """The rows of a bench's recipe, as on the worktable: names, and None for nothing."""
    for bench, name, rows in SHAPES:
        if r['station'] == bench and name.match(r['out'][0]):
            return [[None if c == '.' else r['in']['ABC'.index(c)][0] for c in row] for row in rows]
    left = [item for item, n in r['in'] for _ in range(n)]
    return [left[i : i + 3] for i in range(0, len(left), 3)]


def add(reg):
    """Give each of the benches' recipes its shape."""
    for r in reg.recipes:
        if r.get('station') in BENCHES and 'pattern' not in r:
            r['pattern'] = shape(r)
