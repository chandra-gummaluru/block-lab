# Blocks, items and how things are made

BlockLab's items are real things, made the way they're made in real life. Most of them are generated from
**families** in `blocklab/content.py`: a real material (a wood species, a rock type, a dye colour) in each of the
forms it comes in (a natural block, polished, bricks, a slab, stairs, a wall...). Adding one material adds all its
forms, their textures and their recipes.

## Where things come from

| File | What's in it |
|---|---|
| `blocklab/data/blocks.json`, `items.json` | The hand-made basics: terrain, plants, food, tools, clothing. |
| `blocklab/data/recipes.json` | Worktable recipes (a pattern on the 3x3 grid, or any arrangement). |
| `blocklab/content.py` | The material families, the workstations and their recipes. |
| `blocklab/decor.py` | Shutters and other things to look at. |
| `blocklab/builtin/*/mod.py` | Circuits, electricity, water, sensors, the computer, machines. |
| `mods/*/mod.py` | What mods add. See the mod guide. |

## Workstations

Each workstation makes its own kind of thing. The sawbench, the mason's bench, the carpenter's bench, the anvil, the dye
vat and the quern have a grid like the worktable's, and each recipe has a shape on it (`blocklab/benches.py`; a mod's recipe that has none is laid out in
rows). **Recipes** lists what a bench or the worktable makes. Picking one shows it see-through in the grid, and a click on a square fills it in. A bench
takes a second or two for each thing. Where one shape makes several things, arrows under the result choose.

| Workstation | Made from | Makes |
|---|---|---|
| Sawbench | planks, sticks | planks from logs (6 per log), slabs, stairs, sticks, carpets |
| Mason's bench | cobblestone, planks | polished stone, bricks, slabs, stairs and walls of every rock; glass panes; concrete |
| Kiln | clay | bricks from clay, and terracotta from clay and sand; quicklime and cement from limestone; stone from rubble; charcoal from logs |
| Furnace | cobblestone | glass from sand; metal from ore; bronze, brass, steel and solder; stained glass |
| Carpenter's bench | planks, sticks | doors, trapdoors, fences, gates, tables, chairs, benches, shelves and chests in every wood; bookshelves, ladders, signs, name plates, barrels, beds, armchairs, potted plants, pictures, maps, and the decorations below |
| Quern | cobblestone, a stick | flour, rye flour, cornmeal, rolled oats, pearl barley; sunflower and linseed oil |
| Kitchen counter | cobblestone, planks | dough, pastry, butter, cake batter, salad, sandwiches |
| Brick oven | 8 bricks | bread, rye bread, cornbread, pies, cake; roasts meat, fish and potatoes (fuel and time) |
| Stove | iron plates and rods (anvil) | soups, stews, porridge, boiled beans, sugar from beets, popcorn, fried eggs, boiled water (fuel and time) |
| Anvil | 7 iron ingots | plates, rods, wire, nails, tools, blocks of metal (and back to ingots), iron doors and trapdoors, lanterns |
| Dye vat | planks | dyes from flowers, cactus, coal, nuts and limestone; dyed wool; mixed colours |

The kitchen counter, the brick oven and the stove have slots (`blocklab/kitchen.py`): a recipe card, the ingredients, and what's made. The counter starts by
itself and takes four seconds for each. The oven and the
stove also take coal or charcoal (a piece lasts 40 seconds) and have a dial that turns them on. They make as many as there are ingredients for, even with
nobody watching, and turn themselves off when that's done or the fuel is gone. Every dish has a card, `recipe_<dish>`, made at the carpenter's bench from planks.

A **pressure plate** (2 cobblestone) opens the doors beside it while somebody stands on it, and closes them again when they've gone through (`blocklab/plates.py`).

Pliers (3 iron ingots and 2 sticks, made on the worktable's grid) are the only thing that takes out wires, circuit parts, pipes and machines with pins.

The kiln and the furnace have slots too, with no card: what you put in them says what they make. They burn **fuel** (coal, or charcoal made in the
kiln), a piece for each batch, and take **time**. A batch is 8 pieces of ore if there are 8 in it, or 1. A dial turns them on, and they go on until
there's nothing left to make or no fuel, even with nobody watching. What's in them is saved with the world, and falls out when they're broken.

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

A piece of coal smelts one ore, or eight put in together. Copper ore gives two to four pieces of raw copper, and tin and zinc one to three.

Ore grows back (`blocklab/veins.py`). About half an hour after somebody mines some, new ore of the same kind comes up in the rock
nearby, once nobody is close enough to see it. Silver and gold take an hour or more. The setting is called **Ore grows back**.

## Furniture and fixtures

| Thing | What it does |
|---|---|
| Doors, trapdoors, fence gates | Right-click to open and close. A door is two blocks tall. A trapdoor placed on the top half of a block hangs from the top. Wooden doors need iron nails for the hinges. Trapdoors side by side along their hinges become one wide trapdoor, and open together. |
| Signs | Hang one on a wall, or stand it on the ground, and type what it says (up to 120 characters; Shift+Enter starts a new line). Right-click it to change it. |
| Maps | Hang one on a wall to see the country around it from above. Maps hung side by side join into one large map. Right-click for a close look, with a white marker for you and a dot for everyone else. A world's `map` setting can say what area it shows and which places are named (`blocklab/maps.py`). |
| Name plates | A small sign for one short name, hung on a wall just above what it names. |
| Terminals | Where a cable comes out of a wall: a block that carries one wire from front to back, and down. Its name is written on it (right-click it with nothing to place in your hand). A part hung on it plugs straight in. |
| Fences | Join to each other, to gates and to solid blocks. |
| Ladders | Hang on the wall you click. Walk into one or hold jump to climb; hold shift to stay put. |
| Chests (27 slots), barrels (27), shelves and bookshelves (9) | Right-click to open: what's in them is kept with the world and shared with everyone. Shift-click moves things in and out. Breaking one spills what's in it. |
| Beds | Sleep in one like a bedroll. One per wool colour. |
| Armchairs (red, green), potted flower, potted fern, picture | For looks. A picture hangs on the wall you click. |
| Shutters (every wood) | Hang one on the wall on each side of a window. |
| Window box, tool rack, birdhouse, snowshoes, antlers, dried herbs, dried fish, horseshoe, fishing net, fir wreath, coiled rope, two-man saw, crossed oars | For looks: they hang on the wall you click. |
| Log stool, wood pile, crate, sack, bucket, weathervane, cairn, stone lantern (gives light) | For looks: they stand on the ground. |
| Deer hide, sheepskin, straw mat, stepping stones | For looks: they lie on the ground. |
| Tables, chairs, benches | Furniture. A chair faces you when you place it. |
| Lanterns (iron, copper, brass) | Give light. |
| Torch | Gives light where you put it down or carry it. In a world whose settings have `torchMinutes` (Wired to Survive: 5), torches are only carried: one burns while it's in your hand, that long in all, and lights the way for everyone near you. |

Each is a few boxes (`model` in `content.py`, in sixteenths of a block); adding a new piece of furniture is a list of
boxes and a recipe. The ones for looks are in `decor.py`: a picture of 16 by 16 squares, or a few boxes.

## Farming and food

1. **Till:** right-click grass or dirt with a hoe (wooden or stone from the worktable; copper, iron, bronze or steel from the anvil).
2. **Water:** tilled soil within 4 blocks of water (at its level or one below) turns dark and wet. Crops grow on dry soil
   too, about three times slower.
3. **Sow:** right-click the soil with seeds, or with the crop itself for the ones planted that way (potatoes, carrots,
   onion and garlic sets, beans, peas, sunflower and flax seeds).
4. **Harvest:** break the crop when it's ripe (the fourth stage) for the crop and seeds. Breaking it early gives back the seed.

| Crops | |
|---|---|
| Grain | wheat, barley, oats, rye, maize |
| Roots | potato, carrot, onion, garlic, sugar beet |
| Leaves | cabbage, lettuce |
| Fruit and pods | tomato, kidney beans, peas, pumpkin |
| Seeds and fibre | sunflower (oil), flax (fibre, linseed oil) |

Where seeds come from: tall grass sometimes has wheat, barley, oat or rye seeds, and ripe wild crops now and then
come up on grass in the biome they come from (maize, tomatoes and beans in savanna and jungle; cabbage, garlic and
peas in forests...). In creative mode they're all in the item list.

Every biome has its own animals (`blocklab/data/biomes.json`): polar bears, seals, caribou and arctic foxes where it's cold, moose
in the north, wild horses and bison on the plains, zebras, giraffes, elephants and lions in the savanna, camels and meerkats in the
desert, monkeys in the jungle, llamas in the mountains. To add one: its boxes in `web/js/species.js`, its speed and so on in
`blocklab/wildlife.py`, and its name in the biomes it lives in.

Woodland animals (deer, foxes, rabbits, squirrels, hedgehogs), and bees, butterflies, songbirds and ducks turn up near the players.
In a shared world the server moves them (`blocklab/wildlife.py`), so everyone sees the same ones. After dark most of
them sleep, and the predators come out (the `predators` setting); they stay away from fire and torches.

A **campfire** burns wood (`blocklab/fires.py`): a log lasts 2 minutes, planks 40 seconds, a stick 15 and coal 3 minutes, up to 10 in all. An empty hand
puts it out. A new one isn't burning: a torch or flint and steel (an iron ingot and a flint, which gravel sometimes has in it) lights it. Three things at a
time cook on it, where everybody can see them: food in 8 seconds, water in 6. Half a minute after that food burns and water has boiled away. The animals are turned off with the world's `animals` setting.

**Homes** (`blocklab/homes.py`): burrows (rabbits, foxes, hedgehogs, meerkats), hollow logs (raccoons, squirrels), dens (bears, wolves), beaver
lodges with a dam in shallow water, nests and wild hives. When it rains or storms, animals with a home near go in, and others wait under a
tree. They come out again when it's over. **Bats** live in caves.

Animals: hens (plains, savanna, jungle) lay eggs every few minutes; right-click a grown cow or goat with an empty
wooden pail to milk it (once every two minutes). A pail also fills from any water, by hand or placed beside it. Hens like seeds, cows and sheep like grain.

Real processes: raw kidney beans can make you sick, and boiling them makes them safe; dough needs water (you get the
flask back); soups come in a bowl you keep when you've eaten. Recipes that give something back show a `+` and its
picture.

### Soil, compost, crows and nuts

`blocklab/farm.py`. Three harvests of the same crop in a row make the soil **tired**: it looks pale, crops grow slower on it and give half. Another crop in
between rests it, and peas and beans do it good.

- **Compost** makes tired soil good again, brings a growing crop on by a stage, and halves the time a sapling takes. A **compost bin** (seven planks) makes one
  from any four scraps in 20 seconds: seeds, greens, fruit, plant fibre, rotten and burnt food. A hopper can fill and empty it.
- **Crows** come for a crop when nobody's within 6 blocks, about once in 45 seconds, and take 7 seconds to eat it. A **scarecrow** keeps them off everything within 9
  blocks. There are none in worlds without animals.
- **Squirrels** take piles of nuts and bury them somewhere else. Half of those come up as saplings, a few minutes later.

## Seasons

Spring, summer, fall and winter go round as people play (`blocklab/seasons.py`, `web/js/seasons.js`). How much a place changes depends
on its climate: forests the most, deserts and jungles hardly at all, and where it's cold there's snow all year.

| | Looks | Weather | Animals |
|---|---|---|---|
| Spring | leaves grow back, some trees blossom, flowers | a lot of rain | more than usual |
| Summer | full and green | clear, some storms | the most |
| Fall | leaves turn, fall and lie on the ground; the grass goes brown | wind and fog | fewer |
| Winter | bare trees, snow on the ground, roofs and firs | snow | few; bears, snakes, hedgehogs, frogs, raccoons and turtles sleep |

Rain, snow, storms, wind and fog come at any strength, and change as they go on: from a little snow to a severe blizzard. `/weather storm heavy`
(or `light`) picks one. In snow it's freezing wherever there's no roof, and a blizzard's wind makes it far worse. Songbirds are quiet in winter
and in bad weather, there's no lightning in snow, sap doesn't run, and fireflies are only out in the warm half of the year.

A season lasts 6 days of the game (about an hour), or as many as the world's `seasonDays` says (Wired to Survive: 24, and it starts late
in the fall). The setting `season` is `cycle`, one season it stays at, or `none`. `/season winter` jumps to one.

Smaller things that come with it:

- **Ice** grows out from the shore in winter. It's only drawn on: the water under it is still water, so you fall through, and labs that
  use the lake work as before.
- **Geese** fly south in the fall and north in early spring, in any world with seasons. When they come, where, how many and in what shape is
  random (`web/js/geese.js`), a flock every few minutes or so, and everyone in a world sees the same one.
- **Ivy** (`walnut_stairs_ivy`, `walnut_stairs_ivy_thin`) grows over a wooden roof. It turns in the fall and is bare in winter like the trees.
- **Northern lights** on clear winter nights, and all year where it's always cold. Look north.
- **Mist** lies over the water in the morning, most of it in spring and fall.
- **Footprints** in snow, sand and mud, of people and animals. They fade in about three minutes, sooner when it snows, and aren't saved.
- **Mushrooms** come up in the woods while the ground is damp (`DAMP` in `blocklab/room.py`) and go again when it's dry. The ones that
  were there before, or that somebody planted, stay.
- **Young animals** come along with many of the grown ones in spring, ducklings too.
- **The woods** (`blocklab/forest.py`): in wind and storms a wild tree falls now and then, away from people and never onto anything they built. Its
  leaves go in a day of the game, then moss and mushrooms come and the wood rots, and after about two weeks a tree stands there again. Saplings,
  which leaves sometimes drop, grow where they're planted. Some trunks have **sap**: its resin makes torches. The setting `treesFall` turns the
  falling off.
- **Sounds:** birdsong (most of it early in the morning), ducks, geese, crickets and frogs on warm nights, an owl, a wolf far off, running
  water, a crackling fire; steps, digging, doors and chests; and machines, quietly and only from close by. In a cave there's none of what's
  outside, only drips, bats and echoes. The **Sound** slider in the pause menu sets how loud they are, along with the rest.

## What can't be made

A world's setting `uncraftable` is a list of items that no worktable or workstation makes there. Playing alone, click their pictures when you make
the world (**More settings**); in a course, under the world's **Permissions**. Wired to Survive comes with one: what the plane brought, and
lanterns.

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

Each tree grows from its own rules (`blocklab/trees.py`: oaks young and old, birches, firs, pines, jungle trees, acacias, bushes) with room
around it, and is whole wherever it stands. Worlds made before this keep the old, simpler trees.

## Animals that belong to somebody

Three meals win over a stray dog (meat) or a wild horse (its favourite food). From then on it's one of the server's animals in every kind of world, and it's
saved with it (`blocklab/pets.py`, `web/js/pets.js`).

- A dog comes along. Its owner right-clicks it to have it stay. It barks when a predator is within 32 blocks, and says which side it's on.
- Anybody can ride a horse: right-click, and Shift to get off. It runs 9.5 blocks a second and goes up steps by itself.
- Nobody can hurt either of them. Two of a kind have young, like wild ones.

## Hunting, and food that keeps

- **Tracks.** Every few minutes an animal 20 to 50 blocks off leaves a trail that starts near you, on any soft ground (`web/js/tracks.js`). It lasts three minutes.
- **The bow** (`web/js/bow.js`): hold right-click to draw it, 0.9 s for a full shot. An arrow does 2 to 8 damage, and four out of five can be picked up again.
- **A snare** catches something every five minutes or so while nobody is within 7 blocks, where rabbits live; three times as often with a carrot,
  berries or other bait (`blocklab/hunting.py`).
- **The drying rack** takes a minute for each piece of meat or fish, and 15 seconds with a lit campfire under it or beside it. Smoked food keeps 20 times as long as raw.

## Fruit trees and bees

`blocklab/orchard.py`. A fruit (apple, pear or cherry) and a compost make a young tree. It's grown after a day, and then goes round: rest (a quarter of a day),
bloom, fruit, rest. In winter it waits. Nine of its leaves bear at a time, 18 with a beehive within 12 blocks. A right-click picks 1 or 2. What nobody picks
falls after a day and a half.

A beehive fills in 8 minutes by day with a dozen flowers within 8 blocks, faster with more (up to twice), and gives 3 honey. Opening it hurts, unless a lit campfire is within
3 blocks. Honey is tagged `sugar`.

## Compass, field maps and ruins

- **The compass** shows a strip with the directions and x and z while it's in either hand (`web/js/maps.js`).
- **A field map** shows only the chunks within 2 of where a player has been with one in their bag, and up to 24 places they've named. Each player has their own
  (`blocklab/maps.py`: `charts`, saved with the world).
- **Ruins** (`blocklab/ruins.py`): about one in every 50 to 100 chunks of dry, fairly flat ground. The chest in it is filled when it's first opened: a note
  (`NOTES`, an idea to try) and some of `LOOT`. Only in worlds with the setting `ruins`, which new ones have and older ones don't.

## Food that goes bad

A food's `spoil` is how long it lasts, in units of 10 minutes of being carried. In survival worlds with the setting `spoilage`, food ages
in inventories (`web/js/survival.js`) and in every box (`blocklab/larder.py`), and turns into rotten food. In a chest or any other box it ages half as fast, in an
ice box with ice a sixth, and in a refrigerator with power a fifteenth. Boxes far from everybody go on too. Nothing ages while nobody is in the world, or in a course's
template. Stacks that are put together get the average of their ages.

- **Ice box**: 12 slots and one for ice. A piece of ice lasts 20 minutes, a snow block 5. No electricity.
- **Refrigerator** (`power:fridge`): 18 slots, 100 W, on whenever it has power. A 1 on its pin turns it off. It makes a piece of ice every 5 minutes, up to 8.
- **Ice** comes from ice blocks (2 each), or a refrigerator.

