# Writing mods

A mod adds things to BlockLab without changing BlockLab's own code: blocks, items, recipes, block rules, chat
commands, and panels on screen. Anything specific to one course (a robot for an AI course, a grading check) belongs in a mod,
so the core stays the same for everyone.

`mods/` has one: `csc258`, with the language programs on the computer are written in (MIPS), and the test benches for CSC258's labs, and
a version of the labs to work out from manuals, locked cases and goals (`clues.py`; see COURSE.md). Circuits, electricity, the outpost's water, sensors,
computer and Fabricator, and machines are part of BlockLab. They're in `blocklab/builtin/`, written the way a mod is, and every world has them.

Mods are written in **Python** and run on the server, where the world lives. A mod can also have a small
**JavaScript** file for things on screen (a panel, a key), which runs in each player's browser.

## A first mod

Copy `docs/example-mods/hello` to `mods/<your-id>` and edit it. A mod is a folder:

`mods/beacon/mod.json`

```json
{
  "id": "beacon",
  "name": "Beacon",
  "version": "1.0.0",
  "description": "A pad that lights up while someone stands on it."
}
```

`mods/beacon/mod.py`

```python
def setup(api):
    api.blocks.define('pad', display='Beacon Pad', texture='#3d8ee8')
    api.blocks.define('pad_lit', display='Beacon Pad (lit)', texture='#ffe27a', light=15, drops='pad')

    @api.on('tick')
    def light_pads(tick):
        for p in api.players():
            x, y, z = (int(v // 1) for v in p.pos)
            if api.world.get_block(x, y - 1, z) == 'beacon:pad':
                api.world.set_block(x, y - 1, z, 'pad_lit')
```

Then start BlockLab. Playing alone, new worlds get every mod in `mods/` (choose under **Mods** on the title
screen); a saved world keeps the mods it was made with. Hosting, the server runs every mod in `mods/`, or only
some: `python -m blocklab --host --mods beacon,csc258`. Restart BlockLab after changing a mod.

`docs/example-mods/switches` is a bigger worked example: levers, wire that carries a weakening signal, lamps, recipes, saved
counts, a chat command, and a panel (in `client.js`) that asks the server for numbers.

## Names

Everything a mod defines is named `<mod id>:<name>`, so two mods can both have a `lamp`. Inside your mod, short
names find your own things first, then BlockLab's (`'lamp'` means `'switches:lamp'` inside the switches mod, and
`'stone'` is still stone). Other mods' things need the full name. `api.world.get_block` always returns full names.

## Electrical parts

`blocklab/kit.py` draws every circuit part, sensor, display and machine from the same pieces. Parts look like the real component
on a green circuit board: a gate is a black chip with legs, a light is an LED, a switch is a toggle. Machines are steel cabinets.
Silver terminals are inputs and copper ones are outputs. Use it for yours too, so they match:

```python
from blocklab import kit
api.blocks.define('buzzer', shape='model', facing=True, mount=True, connects=kit.JOINS['in'], **kit.module(kit.sprite(ROWS), {'back': 'in'}))      # a chip with legs; ROWS is a 12x12 picture
api.blocks.define('oven', shape='model', solid=True, facing=True, connects=kit.JOINS['in'], **kit.cabinet(kit.FLAME, kit.AMBER, on=False, ports={'back': 'in'}))   # a full-size machine
```

A device has **one pin**, however many bits its value has: an output at the front, an input at the back, and a cable can also reach it through the
floor. `kit.JOINS['in']` and `kit.JOINS['out']` are what `connects` should be, `kit.PORT[...]` what the circuit catalogue's `ports` should be, and
`kit.pin('in', parts)` draws the terminal. `mount=True` lets a part go on walls and ceilings too. `hung=[...]` gives other boxes to
show when it's on a wall, written as if it lay on the floor, for something that should hang flat. `label=True` lets players write a name on a block.

**Electricity** is in `blocklab/builtin/power`. Circuits need it, except in worlds saved before there was any (the world setting `electricity`). A part says how many watts it uses in the catalogue
(`'watts'`), and `feeds=['left', 'right']` in `blocks.define` says where power cable joins it, as `connects` does for signals. A part can be several
blocks wide: name its other blocks in the catalogue's `'rest'`, and give a port a fourth value, which of its blocks it's on. In a world that says so
(`data['mains']` of `power`), the outpost's machines are on the house's wiring, the biggest cable in its walls and ground, with no cable of their own. A power outlet is a conduit marked as power (`'w': True`) with a plate, and has power
only if it's joined to something. Something that isn't in a circuit asks `board.mains.on()`
whether there's power, and says it's using some with `board.mains.use(name, ticks)`.
A texture can give colours that are different while the house has no power: `{'pal': {...}, 'rows': [...], 'dead': {'g': '#20262f'}}`, for a screen or a light
(`kit.power_light(on)` is a machine's little light). Cable goes up and down steps a block high. A breaker joins its two sides, or cuts them apart by its lever or by
a 1 on its pin, and a battery puts out how full it is (0 to 6, 3 bits).

Copper wire (`power:wire`) joins only what it was laid or soldered to: see `blocklab/builtin/power/wires.py`. `"example": true` in `mod.json` keeps a mod
out of new worlds unless it's turned on, and `"before": [...]` loads it before others.

Make one general thing, not one for each place. There's a single tank, valve, temperature sensor and dial: two tanks together are a bigger tank, a
temperature sensor reads the place it's in, and pressing R names a part or changes its settings.

For anything more particular, build it from boxes: `blocklab/builtin/outpost/appliances.py` has a stove, a heater, louvres, a pump, a 3D printer and more to copy from.
`kit.portrait(parts, texture)` draws the inventory picture from the model. Keep one pixel to a sixteenth of a block, so everything has the same amount of detail.

There's also `kit.light(colour, on)`, `kit.switch(on)`, `kit.dial(colour, position, positions)`, and the shared colours and `MATERIALS`.

## The API (mod.py)

Everything comes through the `api` object passed to `setup(api)`.

### Blocks, items, recipes

```python
api.blocks.define('name',
    display='Shown Name',              # 'Valve (right-click to turn it)': what's in brackets shows only when a player asks what a placed block is
    texture='#a1b2c3',                 # a colour: drawn as a lightly textured block
    # or a 16x16 pixel grid: {'pal': {'a': '#3a3e45', 'b': '#ff8a4a'}, 'rows': [16 strings of 16 characters]}
    #   ('.' or a character not in pal is see-through)
    # or per face: {'top': ..., 'side': ..., 'bottom': ...}
    hardness=1, tool='pickaxe',        # how long it takes to break, and which tool is fast
    drops='other_item',                # or [('item', count), ...]; default: the block itself
    transparent=False, cross=False, solid=True, light=0,
    pliers=True,                       # only pliers take it out (wires and anything with pins are like that unless you say False)
    on_update=fn,                      # this block or a neighbour changed
    on_tick=fn,                        # a tick asked for with world.schedule_tick came due
    on_random_tick=fn,                 # now and then, at random (growth, decay)
    on_use=fn)                         # a player right-clicked it
# each rule is fn(x, y, z, world)
# also: shape='trough' (an open channel; with wet=True there's water in it), fills='other_block' (what it becomes when water
# reaches it, like a pail), listed=True/False (whether creative's item list shows it). A block that drops another block of
# your mod is taken to be that block in another state (a lamp that's on), so it isn't listed on its own.
api.blocks.exists('name')
api.blocks.renamed('old_name', 'new_name')   # worlds saved with the old one open with the new one

api.items.define('name', display='...', stack=64, food=0, icon={'pal': {'a': '#ff0000'}, 'rows': [...]})
#   or a shape the game has, in any colour: icon={'pattern': 'ingot', 'color': '#c87a4a'} (the shapes: web/js/pictures.js)
#   plan='circuits:and' instead of an icon draws it as a schematic of that item

api.recipes.add(('lever', 1), shape=['s', 'c'], key={'s': 'stick', 'c': 'cobblestone'})
api.recipes.add(('wire', 8), shapeless=['coal', 'iron_ingot'])
```

Every block is also an item.

### Machines with slots

`container=N` makes a block hold N stacks, like a chest: right-clicking it shows them. `layout` sets out the window, left to right:

```python
api.blocks.define('press', container=3, layout=[
    {'slots': 1, 'only': '^(clay|iron_ingot)$', 'ghost': 'clay'}, 'arrow', {'slots': 2, 'cols': 1, 'out': True, 'big': True}])

@api.on('box_change')          # somebody moved something in it (box_open: somebody looked)
def changed(e):
    at = (e['x'], e['y'], e['z'])
    slots = api.boxes.get(at)                  # a list: None, or {'item', 'count'}
    api.boxes.set(at, slots)                   # everybody who has it open sees it
    api.boxes.note(at, text='Ready', light='green', bar=0.5, need=[['clay', 2, False]])      # the lines under the slots
```

With `shows={'spots': [[8, 5, 8]], 'slots': [0], 'size': 5}` what's in those slots also stands where everybody can see it: spots in 16ths of a block,
seen from the front.

### The world

```python
api.world.get_block(x, y, z)                  # 'stone', 'switches:lamp', ...
api.world.set_block(x, y, z, 'name', meta=0)  # meta: a number 0-255 stored with the block
api.world.get_meta(x, y, z) / set_meta(x, y, z, meta)
api.world.schedule_tick(x, y, z, delay)       # run the block's on_tick after `delay` ticks (20 per second)
api.world.is_near(x, y, z, 'name')            # is any of the 6 neighbours that block?
api.world.top(x, z) / api.world.biome(x, z)   # highest block in a column; biome key ('forest', ...)
api.world.random()                            # seeded random number in [0, 1)
api.world.tick                                # ticks since the world began
```

The world is 128 blocks high; sea level is 40. Use `api.world.random()` rather than Python's `random` in
anything that changes the world: it is seeded with the world, so a run can be repeated exactly.

### Events, commands, players

```python
@api.on('tick')                 # fn(tick)
@api.on('block_change')         # fn(e): e['x'], e['y'], e['z'], e['from'], e['to'], e['meta'], e['cause']
@api.on('player_join')          # fn(player)      also 'player_leave'
@api.on('chat')                 # fn(player, text); return True to stop the message being shown
@api.on('world_start')          # fn()

@api.command('score', 'Show the score')     # players type /score in chat
def score(args, ctx):
    return f'Score for {ctx.player.name}: {api.data.get("score", 0)}'   # returned text is the reply

# in a course, a command that changes the world: running it in the template runs it in every group's copy too.
# shared can also be a function of args, for commands where only some uses change the world
# staff=True: only course staff can use it (or a function of its args, for commands where only some uses are for staff)
@api.command('flood', 'Staff: fill the valley', shared=True, staff=True)
def flood(args, ctx): ...

api.players()                   # [player]: player.id, player.name, player.pos (x, y, z)
api.chat('text', to=None)       # to everyone, or to one player
api.log('debugging output')     # printed in the server window
api.sound('ding', x, y, z)      # heard by whoever is near (the kinds are in web/js/doings.js)
```

`/help` (or any unknown command) lists every command with its help text.

### A language for the computer

```python
from blocklab.hardware import Fault

def start(source, devices):          # a program from the disk; devices: the radio, keyboard and screen (hardware.Devices)
    ...                              # raise Fault('why') if it can't run
    return cpu                       # run(n) -> how many it ran, and count, halted, out, where()

api.language('MIPS assembly', start, tests={'bench': 'what it tests'}, test=lambda name, source: (passed, lines))
```

Without a mod that does this the computer still works, but can't run programs. `mods/csc258` is the one to copy from.

### A test bench for the chip tester

```python
api.bench('adder', inputs={'a': 4, 'b': 4}, outputs={'sum': 5}, about='Adds a and b.',
          model=lambda v: {'sum': v['a'] + v['b']})
```

`model` is for a chip with no memory. One with a clock has `steps`: a list of
`{'set': {input: value}, 'clock': pulses, 'expect': {output: value}, 'say': 'what this step is'}`. Without a mod that adds some, the tester has
no benches.

### Saved data

`api.data` is a dict saved with the world. Keep it JSON-friendly (numbers, strings, lists, dicts).

### Messages between Python and the browser

```python
@api.net.on('ask')                         # a browser sent {'type': 'ask'}
def ask(data, player):
    api.net.send('answer', {'n': 42}, to=player)   # to one player; leave out `to` for everyone
```

A mod's own files can be imported in `mod.py` (`from textures import LEVER`), as `switches` does.

## The browser half (client.js, optional)

```js
export default function setup(api) {
  const panel = api.panel('Scores');               // a box on the right of the screen; panel.el is an HTML element
  api.net.on('answer', data => { panel.el.textContent = `The answer is ${data.n}`; });
  api.key('KeyG', () => { panel.toggle(); api.net.send('ask'); }, 'Show scores');   // W A S D E F T are taken
}
```

`api` here has: `panel(title)` (with `el`, `show()`, `hide()`, `toggle()`, `visible`, `setTitle()`),
`key(code, fn, help)`, `toast(text)`, `net.on(type, fn)` / `net.send(type, data)` (to and from your mod.py),
`book()` (an open pixel-art book with pages that turn: `api.book().show({ id, title, html })`, see `web/js/book.js`), `me()` (position, view, inventory), `target()` (the block being looked at), `give(item, count)`, `settings()` (the world's).

## Moving machines (client.js)

`api.machines` draws groups of blocks that move, and carries players on them. `blocklab/builtin/machines` is built on it.

```js
const body = api.machines.body([[0, 0, 0, 'planks', 0], [1, 0, 0, 'planks', 0]], { pivot: [0.5, 0.5, 0.5], solid: false });
api.machines.onTick(dt => body.place([10.5, 60, 4.5], [0, angle += dt, 0]));   // where its pivot is, and its turns in radians
```

`solid: true` makes it something to stand on, carried along as it moves (only for bodies that don't turn). Take the blocks
out of the world in `mod.py` first, keep them in `api.data` so they're saved, and put them back when it stops.

## Books

A mod can bring books. List them in its `mod.json`, and put a Markdown file for each chapter in the folder, with the pictures they use:

```json
"books": [{"id": "manual", "title": "Lab Manual", "folder": "books", "color": "#3f76e4", "volumes": true}]
```

Chapters go in the order of their file names, and the first line of each is its title. With `volumes`, each chapter is a book of
its own; without it, they're all one book. With `open`, everybody gets it when they first join. With `story`, it's only in worlds whose `story` setting is that. In a course,
staff give books to students (`/give`, or on the Schedule), and the server sends one only to a group that has been given it. Don't put its pictures
in `assets/`: anyone can fetch those.

## Good to know

- **A world remembers its mods.** If a mod is missing when the world is opened, its blocks turn into air. Renaming
  a block has the same effect, so treat block names as permanent once students have saved worlds.
- **Errors** in a mod's block rule switch that rule off and are printed in the server window. A mod that fails in
  `setup` stops BlockLab from opening that world, with the reason.
- Mods are trusted code: they run with the same access as BlockLab. Only run mods you or your course staff wrote.

## What moves, for client.js

`api.machines` also has `onUse(fn)`, `onHit(fn)` and `onRide(fn)`, which any number of mods can use: the first that returns true has done it.
`others()` is where the other players are, `burden(k)` slows the player down (1 is as usual), and `onBigFish(fn)` is told when something big bites.
`api.takeHeld(n)` takes from the player's hand and says what it was, with its wear.

A block defined with `runs=` has a top that moves (a conveyor belt). On the server, `room.drops.put(item, count, at)` leaves something on the ground for
everybody, and `room.drops.tops[block name]` is a function for what lies on that block.

