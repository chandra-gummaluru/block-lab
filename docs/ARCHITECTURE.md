# How BlockLab fits together

```
Browser (web/)                                  Python server (blocklab/)
  draws the world, moves the player,  <------>    owns the world: generates chunks, runs block
  inventory, making, survival, menus    WebSocket rules, time, weather, commands, mods, saving
```

The server sends the block, item and recipe definitions when a player joins a world, then the chunks around them.
The browser changes its own copy of a block straight away when the player mines or places (so it feels instant)
and tells the server, which applies it, runs the rules (water flowing in, sand falling) and sends the results to
everyone.

## Python: `blocklab/`

```
__main__.py    command line: python -m blocklab [--host | --course DIR | --courses DIR] ...
server.py      aiohttp: serves web/, a WebSocket per browser, the title screen (lobby), the 20 Hz clock, autosave
room.py        one open world and its players: chunk streaming, block changes, commands, time, weather, saving

  the world
world.py       chunks, saved changes (edits), set_block, update queue, scheduled and random ticks
worldgen.py    terrain, biomes, caves, ores, plants (numpy for whole chunks at once); ChunkMaker makes chunks ahead on a thread
trees.py       how each kind of tree grows: trunk, limbs, leaves
forest.py      trees that fall in a storm, rot and grow back; saplings, sap, and trees that fell long ago
caves.py       the maze of passages under a landscape, and stalactites and stalagmites
homes.py       burrows, hollow logs, dens, beaver lodges, nests and hives, and who lives in them
noise.py       seeded noise and random numbers
land.py        landscapes laid over the ordinary terrain (the world setting 'land')
rules.py       built-in block rules: water, falling sand, plants needing ground, grass spreading, berries
wildlife.py    the animals, the same ones for everybody in a shared world
seasons.py     the time of year: the weather it makes likelier, and which animals are about
fires.py       campfires, cooking on them             kitchen.py   counter, stove and oven
drops.py       things lying on the ground       farm.py      tired soil, compost, crows, squirrels and nuts
locks.py       blocks that can't be broken    larder.py     food goes bad in boxes, ice boxes
pets.py        dogs and horses that are somebody's   hunting.py   snares, the drying rack, the bow's items
orchard.py     fruit trees and beehives       ruins.py      old walls, a chest and a note
benches.py     how things are laid out on a workbench's grid
plates.py      pressure plates and doors         veins.py     ore grows back
maps.py        maps on the wall                  books.py     books, and /give

  what there is
registry.py    blocks, items and recipes: loaded from data/, extended by content.py and mods, sent to every browser
content.py     families of materials (woods, stones, metals, colours), furniture, and how they're made
decor.py       things to look at: shutters, what hangs on a wall or lies about
kit.py         how circuit parts, sensors and machines are drawn, for mods
mods.py        finding and loading mods, and the API they get
builtin/       parts of the game written the way mods are, in every world: circuits, power (electricity), outpost
               (water, sensors, heating, fishing, the computer, the Fabricator, the labs' story and books), machines
hardware.py    what a program on the computer sees: radio, keyboard and screen, each at an address
data/          blocks.json, items.json, recipes.json, biomes.json (block ids follow the order)
guide/         the Survival Guide and its pictures

  a course
course.py      who may sign in, the worlds, groups and their copies, schedules, permissions
emails.py      sign-in codes and invites
```

The folders in `builtin/` load in a fixed order (`ORDER` in `mods.py`), are never listed as mods, and aren't written in a world's
list of mods. Worlds from when they were mods still open: `mods.settle` reads their old list. Two world settings go with them:
`story` (`wired-to-survive` turns on the rations, the sols and the Lab Manual) and `electricity` (whether circuits need power).

A block rule is a function `rule(world, x, y, z)` attached to a block. `World.set_block` records the change,
queues updates for the block and its six neighbours, and tells listeners (the room sends changes to players).
Each tick the world runs scheduled ticks that are due, then queued updates; the room adds a few random ticks
around each player.

Chunk cell `i = x + z*16 + y*256`. Saved changes are `{chunk: {cell: id | meta << 16}}`; world files also store
block names, so ids are translated if the block list changes.

## Browser: `web/`

Plain JavaScript modules, loaded directly (no build). Three.js is in `web/vendor/`.

```
index.html        every screen, hidden until it's needed      style.css   how they look

  the world, and drawing it
js/engine.js      the browser's copy of the world: definitions and chunks from the server, getBlock, setBlock
js/state.js       what more than one module changes (G)
js/textures.js    the 16x16 tiles, drawn by code, and the picture they're all on
js/pictures.js    the shapes of items, in rows of letters: one shape, any colour
js/icons.js       pictures of items
js/meshing.js     chunks into triangles, sky light, which chunks to ask the server for
js/render.js      scene, materials, sky, lights
js/seasons.js     leaves, grass, flowers and snow through the year (the graphics card does the colouring)
js/weather.js     clear, cloudy, windy, fog, drizzle, rain, storm (as the server says)
js/effects.js     flames, smoke, leaves, fireflies, mist over the water
js/sounds.js      birds, crickets, frogs, an owl, a fire, and echoes underground: all made from tones and noise, no sound files
js/doings.js      steps, doors, digging, machines that run, what drips
js/geese.js       flocks passing over                 js/tracks.js     footprints, and the hole you make in thin ice
js/species.js     what each animal is and looks like: lists of boxes
js/animals.js     how animals move; playing alone, they live here       js/critters.js   the server's animals
js/pets.js         dogs and horses that are somebody's      js/bow.js        the bow and its arrows
js/bodies.js      machines that turn or travel, for mods
js/boxes.js       what's on shelves and counters, chest lids            js/signs.js      what's written on signs
js/maps.js        maps on the wall

  you
js/physics.js     collisions                      js/player.js        movement, swimming, flying
js/interaction.js mining, placing, using          js/fittings.js      conduits and cover plates
js/inventory.js   what you carry                  js/hand.js          what's in your hand
js/survival.js    health, hunger, warmth...       js/ui.js            the screens, keyboard and mouse
js/book.js        a book with pages that turn     js/books.js         the books of a world
js/tutorial.js    the tutorial                    js/meadow.js        the place it's in

  the rest
js/save.js        title screen, entering and leaving worlds, saving your own things to the server
js/staff.js       a course's staff pages
js/raft.js        the tutorial's boat, which has no server to keep it
js/people.js      what other players look like, and how they walk, swim and ride
js/net.js         the connection: messages in order, chunks, other players, chat, entering a world
js/mods.js        mods' browser halves (client.js): panels, keys, messages
js/scripting.js, api.js     the script console and window.game
js/loop.js        20 Hz ticks for the player, drawing every frame
js/main.js        connects the pieces
```

The modules load in a fixed order: many import the one before them first (marked "load order"). A module may use a
later module's exports only inside functions.

The code is laid out by tools, 120 characters wide: `ruff format` (keeping the quotes as they are) for Python, and
Prettier (single quotes, `arrowParens: avoid`) for JavaScript.

## Messages

Browser → server: `hello`, `join` (hosting), `create` / `open` / `close` / `delete` / `import` / `export` (playing
alone), `chunks` (the ones wanted, nearest first), `set` (block changes), `use` (right-click on a block whose rule
is in Python), `move`, `chat`, `mod`, `state` (the player's own things), `admin` (time, weather, season, mode, settings,
find a biome).

Server → browser: `lobby` (title screen), `welcome` (world, definitions, players, mods, where you are),
chunks as binary (`C`, cx, cz, then zlib of ids, meta, biomes, colours, temperatures; `P` for the country
behind the title screen, which the browser asks for with `preview`; the tutorial is in it too), `blocks`, `poses`, `join`, `leave`, `chat`, `mod`, `clock`, `found`, `worldFile`, `error`.

## Keeping it quick

- The land around a flying player is made ahead of time on a thread (`ChunkMaker`), so the game's clock never waits for it.
- A chunk's triangles are in three groups: always drawn, small things (plants, the inside of trees: left out from 5 chunks away), and what's
  deep underground (left out from 3 chunks away, unless you're down there). `detail` in `meshing.js` chooses.
- Colours and the like are single bytes, and the browser's copy of them is dropped once the graphics card has it.
- `loop.js` draws at most 60 frames a second or so, on faster screens too.

## Where things live for now

The player's inventory, health and survival run in the browser and are saved on the server per player name.
Animals run in the browser when playing alone, and on the server in shared worlds (`blocklab/wildlife.py`). Moving these into Python is a natural
next step.
