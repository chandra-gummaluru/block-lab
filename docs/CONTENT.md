# Blocks, items and how things are made

BlockLab's items are real things, made the way they're made in real life. Most of them are generated from
**families** in `blocklab/content.py`: a real material (a wood species, a rock type, a dye colour) in each of the
forms it comes in (a natural block, polished, bricks, a slab, stairs, a wall...). Adding one material adds all its
forms, their textures and their recipes.

## Where things come from

| File | What's in it |
|---|---|
| `blocklab/data/blocks.json`, `items.json` | The hand-made basics: terrain, plants, food, tools, clothing. |
| `blocklab/data/recipes.json` | Crafting-table recipes (a pattern on the 3x3 grid, or any arrangement). |
| `blocklab/content.py` | The material families, the workstations and their recipes. |
| `mods/*/mod.py` | Course-specific blocks and items (circuits, sensors...). See the mod guide. |

## Workstations

Each workstation makes its own kind of thing. Right-click one to see what it can make from what you're carrying.

| Workstation | Made from | Makes |
|---|---|---|
| Sawbench | planks, sticks | planks from logs (6 per log), slabs, stairs, sticks, carpets |
| Mason's bench | cobblestone, planks | polished stone, bricks, slabs, stairs and walls of every rock; glass panes; concrete |
| Kiln | clay | bricks and terracotta from clay; quicklime and cement from limestone; stone from rubble; charcoal from logs |
| Furnace | cobblestone | glass from sand; metal from ore; bronze, brass, steel and solder; stained glass |
| Anvil | 7 iron ingots | plates, rods, wire, nails, tools, and blocks of metal (and back to ingots) |
| Dye vat | planks | dyes from flowers, cactus, coal, nuts and limestone; dyed wool; mixed colours |

The kiln and furnace burn **fuel** (coal, or charcoal made in the kiln) and take **time**: the screen shows how long one
batch takes. Press Start and the items go in; you can walk away, and when it's done anyone can open it and Take what
it made. Each one does one job at a time. Jobs are saved with the world, and breaking the furnace loses what was in it.
In creative mode they work instantly.

## Metals

| Metal | Where it comes from | Pickaxe needed | Tools |
|---|---|---|---|
| Copper | copper ore (malachite, green), y 24–80 | stone | copper: tier 2, between stone and iron |
| Tin, zinc, lead | their ores, y 4–56 | stone | none (too soft) |
| Silver, gold | their ores, deep (gold below y 30) | iron | none |
| Iron | iron ore | stone | iron: tier 3 |
| Bronze | furnace: 3 copper + 1 tin → 4 | | bronze: tier 3, tougher than iron |
| Brass | furnace: 2 copper + 1 zinc → 3 | | none |
| Steel | furnace: iron + coal (carbon) | | steel: tier 4, the best |
| Solder | furnace: tin + lead → 4 | | |

Ores come in small veins; one kind is common in a region and another in the next, so go looking. Tools are forged on
the anvil: 3 ingots and 2 sticks for a pickaxe or axe, 1 and 2 for a shovel.

## Adding a material

Metals are one line in `METALS` (and `ALLOYS` for an alloy's recipe). Ore depths there decide where veins form.


Add a line to a family in `content.py`, for example a wood:

```python
('olive', 'Olive', None, '#6e6a50', '#c8b88a', None),   # name, display, existing log, bark colour, plank colour, existing planks
```

That gives Olive Log, Olive Planks, Olive Slab and Olive Stairs, their textures (painted from those colours) and their
sawbench recipes. Rocks, dyes and concrete colours work the same way.

Block names are what saved worlds store, so never rename one: add new ones instead.

## Shapes

Blocks can be full cubes or one of these shapes: `slab` (bottom, top, or two slabs make a full block), `stairs`
(facing away from you when placed), `wall` and `pane` (they join what's beside them), and `carpet`. Shapes are drawn,
collided with and aimed at as their real boxes, and you step up onto slabs and stairs without jumping.

## Textures

Generated blocks describe their faces as a pattern and one real colour, e.g. `{'pattern': 'bricks', 'color': '#a0746a'}`.
The game paints the pattern in five shades of that colour. Patterns: `planks`, `log_top`, `bark`, `rock`, `cobble`,
`polished`, `bricks`, `bricks_clay`, `clay`, `wool`, `glass`, `concrete`, `ore` (the colour is the mineral's),
`metal`, and the workstations' own. `'tile:<name>'`
reuses a built-in texture.

## Worlds

New worlds have real geology: granite, diorite, andesite, limestone, slate, shale and marble bodies in the stone,
basalt deep down, sandstone under deserts and beaches, clay under shallow water, and veins of copper, tin, zinc, lead,
silver and gold ore. Their trees are real species in groves: oak, maple, ash, beech, walnut and cherry in broadleaf
woods; spruce, pine, cedar and larch in the north; mahogany and teak in the jungle. Worlds made before this keep their
plain stone, so their untouched terrain doesn't change.
