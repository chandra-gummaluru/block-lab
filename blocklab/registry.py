"""Blocks, items and recipes: loaded from the JSON files in data/, extended by mods, and sent to every browser
that connects (so the definitions live in one place only).

Block ids are positions in the block list (air is 0). New blocks go at the end, so saved worlds keep their numbers;
world files also store block names, so a world still loads if the list changes.
"""

import json
from pathlib import Path

DATA = Path(__file__).parent / 'data'
MAX_BLOCKS = 4096  # block ids are 16-bit in chunks and on the wire; this just sizes the lookup tables


class BlockDef:
    """One kind of block. Rules are functions rule(world, x, y, z):
    on_update       this block or a neighbour changed
    on_tick         a tick asked for with world.schedule_tick came due
    on_random_tick  picked at random now and then (growth, decay)
    on_use          a player right-clicked it; return True if it did something
    """

    def __init__(
        self,
        id,
        name,
        display='',
        tex=None,
        hardness=1,
        tool=None,
        tier=0,
        drops=None,
        liquid=False,
        transparent=False,
        cross=False,
        flat=False,
        solid=None,
        light=0,
        tint=None,
        tintTop=False,
        shape=None,
        station=None,
        **extra,
    ):
        self.id, self.name, self.display = id, name, display or name.replace('_', ' ').capitalize()
        self.tex, self.hardness, self.tool, self.tier, self.drops = tex, hardness, tool, tier, drops
        self.liquid, self.cross, self.flat = bool(liquid), bool(cross), bool(flat)
        self.transparent = bool(transparent or cross)
        self.shape, self.station = shape, station  # shape: slab, stairs, wall, pane, carpet (None: a full cube)
        self.opaque = not self.transparent and not self.liquid and not shape
        self.solid = (not (self.liquid or self.cross)) if solid is None else bool(solid)
        self.light, self.tint, self.tint_top = light or 0, tint, bool(tintTop)
        self.on_update = self.on_tick = self.on_random_tick = self.on_use = None
        self.mod = extra.pop('mod', None)
        # turned to face where it was placed: meta & 3 = 0 north, 1 east, 2 south, 3 west
        self.facing = bool(extra.pop('facing', False))
        self.tex_data = extra.pop('tex_data', None)  # mods: colours or pixel grids, drawn by the browser
        self.extra = extra

    def to_client(self):
        o = {'name': self.name, 'display': self.display, 'tex': self.tex, 'hardness': self.hardness}
        for k in ('tool', 'tier', 'drops', 'light', 'tint', 'mod'):
            v = getattr(self, k)
            if v not in (None, 0, False):
                o[k] = v
        if self.extra.get('base') not in (None, self.name):
            o['base'] = self.extra['base']
        if self.tint_top:
            o['tintTop'] = True
        for k in ('liquid', 'cross', 'flat'):
            if getattr(self, k):
                o[k] = True
        if self.transparent and not self.cross:
            o['transparent'] = True
        if self.solid != (not (self.liquid or self.cross)):
            o['solid'] = self.solid
        if self.tex_data:
            o['texData'] = self.tex_data
        # right-click goes to the server
        if self.on_use:
            o['usable'] = True
        if self.shape:
            o['shape'] = self.shape
        if self.station:
            o['station'] = self.station
        # furniture and fixtures (content.py)
        for k in (
            'model',
            'container',
            'layout',
            'shows',
            'cooker',
            'climb',
            'burns',
            'sleep',
            'toggle',
            'farmland',
            'crop',
            'fills',
            'empties',
            'holds',
            'wet',
            'sign',
            'map',
            'picks',
        ):
            if self.extra.get(k):
                o[k] = self.extra[k]
        if self.facing:
            o['facing'] = True
        # mod blocks that aren't cubes (see mods.py)
        for k in (
            'form',
            'height',
            'group',
            'connects',
            'feeds',
            'laid',
            'over',
            'parts',
            'plumb',
            'mount',
            'upright',
            'ghost',
            'only',
            'hung',
            'half',
            'runs',
        ):
            if self.extra.get(k) not in (None, False):
                o[k] = self.extra[k]
        return o


class Registry:
    def __init__(self):
        self.blocks = [BlockDef(0, 'air', 'Air', transparent=True, solid=False, hardness=0)]
        self.blocks[0].opaque = False
        self.B = {'air': 0}
        self.items = {}
        self.recipes = []
        self.biomes = []
        self.wet_blocks = set()  # blocks with water in them (troughs): they water the soil near them
        self.opaque = bytearray(MAX_BLOCKS)
        self.solid = bytearray(MAX_BLOCKS)
        self.cross = bytearray(MAX_BLOCKS)

    @classmethod
    def load(cls, data_dir=DATA):
        r = cls()
        blocks = json.loads((data_dir / 'blocks.json').read_text())
        for b in blocks['blocks']:
            r.define_block(b.pop('name'), **b)
        for name, food in blocks.get('blockFood', {}).items():
            r.items[name]['food'] = food
        for it in json.loads((data_dir / 'items.json').read_text())['items']:
            r.define_item(it.pop('name'), **it)
        r.recipes = json.loads((data_dir / 'recipes.json').read_text())['recipes']
        r.biomes = json.loads((data_dir / 'biomes.json').read_text())['biomes']
        from . import content

        r.ore_veins = []  # (ore block, lowest y, highest y): placed by world generation
        content.build(r)  # the real-world material families: woods, rocks, clay, dyes, glass, concrete
        return r

    def define_block(self, name, **o):
        if name in self.B:
            raise ValueError(f'Block "{name}" already exists')
        if len(self.blocks) >= MAX_BLOCKS:
            raise ValueError(f'No room for more blocks ({MAX_BLOCKS} at most)')
        b = BlockDef(len(self.blocks), name, **o)
        self.blocks.append(b)
        self.B[name] = b.id
        self.opaque[b.id], self.solid[b.id], self.cross[b.id] = b.opaque, b.solid, b.cross
        self.items[name] = {'name': name, 'display': b.display, 'block': b.id, **({'mod': b.mod} if b.mod else {})}
        return b

    def define_item(self, name, **o):
        if name in self.items:
            raise ValueError(f'Item "{name}" already exists')
        o.setdefault('display', name.replace('_', ' ').capitalize())
        self.items[name] = {'name': name, **o}
        return self.items[name]

    def block(self, name_or_id):
        return self.blocks[name_or_id] if isinstance(name_or_id, int) else self.blocks[self.B[name_or_id]]

    def names(self):
        return [b.name for b in self.blocks]

    def to_client(self):
        """Everything a browser needs to draw and use blocks and items."""
        from .content import STATIONS

        return {
            'blocks': [b.to_client() for b in self.blocks[1:]],
            'items': list(self.items.values()),
            'recipes': self.recipes,
            'biomes': self.biomes,
            'stations': {k: {'name': n, 'about': a} for k, (n, a) in STATIONS.items()},
        }

    def fits(self, want, have):
        """Does the item `have` satisfy a recipe slot asking for `want`? (exactly, or through a tag)"""
        return want == have or (have is not None and want in self.items.get(have, {}).get('tags', ()))

    def _shapeless_fits(self, wants, haves):
        left = list(haves)
        # exact names first, then tags
        for w in sorted(wants, key=lambda w: w in ('planks', 'log')):
            k = next((i for i, h in enumerate(left) if self.fits(w, h)), None)
            if k is None:
                return False
            left.pop(k)
        return True

    def match_recipe(self, grid, size):
        """grid: size*size item names (or None). Returns the recipe that makes something from it, or None.
        A recipe naming the exact items wins over one that only matches through tags (any planks)."""
        cells = [(i % size, i // size, g) for i, g in enumerate(grid) if g]
        if not cells:
            return None
        xs, ys = [c[0] for c in cells], [c[1] for c in cells]
        x0, y0, w, h = min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        items = sorted(c[2] for c in cells)
        for strict in (True, False):
            fits = (lambda a, b: a == b) if strict else self.fits
            for r in self.recipes:
                # made at a workstation, not on the worktable's grid
                if 'station' in r:
                    continue
                if 'shapeless' in r:
                    if len(r['shapeless']) != len(items):
                        continue
                    if strict and sorted(r['shapeless']) == items:
                        return r
                    if not strict and self._shapeless_fits(r['shapeless'], items):
                        return r
                    continue
                p = r['pattern']
                if len(p) != h or max(len(row) for row in p) != w:
                    continue
                for mirror in (False, True):  # a pattern also works mirrored left to right
                    want = lambda y, x: (lambda row, i: row[i] if i < len(row) else None)(
                        p[y], w - 1 - x if mirror else x
                    )
                    if all(fits(want(y, x), grid[(y + y0) * size + x + x0]) for y in range(h) for x in range(w)):
                        return r
        return None
