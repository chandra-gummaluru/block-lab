# How BlockLab fits together

```
Browser (web/)                                  Python server (blocklab/)
  draws the world, moves the player,  <------>    owns the world: generates chunks, runs block
  inventory, crafting, survival, menus  WebSocket rules, time, weather, commands, mods, saving
```

The server sends the block, item and recipe definitions when a player joins a world, then the chunks around them.
The browser changes its own copy of a block straight away when the player mines or places (so it feels instant)
and tells the server, which applies it, runs the rules (water flowing in, sand falling) and sends the results to
everyone.

## Python: `blocklab/`

```
__main__.py   command line: python -m blocklab [--host] ...
server.py     aiohttp: serves web/, a WebSocket per browser, the title screen (lobby), the 20 Hz clock, autosave
room.py       one open world and its players: chunk streaming, block changes, commands, time, weather, saving
world.py      a world: chunks, saved changes (edits), set_block, update queue, scheduled and random ticks
worldgen.py   terrain, biomes, caves, ores, trees, plants (numpy for whole chunks at once)
noise.py      seeded noise and random numbers, bit-identical to the original JavaScript
rules.py      built-in block rules: water, falling sand, plants needing ground, grass spreading, berries
registry.py   blocks, items and recipes, loaded from data/*.json and extended by mods
mods.py       finding and loading mods, and the API they get
data/         blocks.json, items.json, recipes.json, biomes.json: the definitions (block ids follow the order)
```

A block rule is a function `rule(world, x, y, z)` attached to a block. `World.set_block` records the change,
queues updates for the block and its six neighbours, and tells listeners (the room sends changes to players).
Each tick the world runs scheduled ticks that are due, then queued updates; the room adds a few random ticks
around each player.

Chunk cell `i = x + z*16 + y*256`. Saved changes are `{chunk: {cell: id | meta << 8}}`; world files also store
block names, so ids are translated if the block list changes.

## Browser: `web/`

Plain JavaScript modules, loaded directly (no build). Three.js is in `web/vendor/`.

```
js/engine.js      the browser's copy of the world: definitions and chunks from the server, getBlock, setBlock
js/net.js         the connection: messages in order, chunks, other players, chat, entering a world
js/save.js        title screen, entering and leaving worlds, saving your player's own state to the server
js/mods.js        mods' browser halves (client.js): panels, keys, messages
js/textures.js    the hand-drawn 16x16 tiles, the texture atlas, texture packs, mod block textures
js/icons.js       inventory icons
js/meshing.js     chunk meshes, sky light, which chunks to ask the server for
js/render.js      scene, sky, lights          js/weather.js   clear, cloudy, windy, fog, drizzle, rain, storm (as the server says)
js/physics.js     collisions                  js/player.js    movement, swimming, flying
js/animals.js     animals (playing alone they live here)
js/effects.js     flames, smoke, leaves, fireflies        js/critters.js  the server's animals
js/boxes.js       what's on shelves and counters, chest lids
js/inventory.js, interaction.js, survival.js, ui.js     what the player does and sees
js/scripting.js, api.js                                 the script console and window.game
js/loop.js        20 Hz ticks for the player, drawing every frame
js/main.js        connects the pieces
```

Modules import the one before them first (state, textures, icons, meshing, render, weather, physics, player,
animals, inventory, interaction, survival, ui, save, scripting, loop, api, net, mods), so they load in a fixed
order. A module may use a later module's exports only inside functions.

## Messages

Browser → server: `hello`, `join` (hosting), `create` / `open` / `close` / `delete` / `import` / `export` (playing
alone), `chunks` (the ones wanted, nearest first), `set` (block changes), `use` (right-click on a block whose rule
is in Python), `move`, `chat`, `mod`, `state` (the player's own things), `admin` (time, weather, mode, settings,
find a biome).

Server → browser: `lobby` (title screen), `welcome` (world, definitions, players, mods, where you are),
chunks as binary (`C`, cx, cz, then zlib of ids, meta, biomes, colours, temperatures; `P` for the country
behind the title screen, which the browser asks for with `preview`; the tutorial is in it too), `blocks`, `poses`, `join`, `leave`, `chat`, `mod`, `clock`, `found`, `worldFile`, `error`.

## Where things live for now

The player's inventory, health and survival run in the browser and are saved on the server per player name.
Animals run in the browser when playing alone, and on the server in shared worlds (`blocklab/wildlife.py`). Moving these into Python is a natural
next step.
