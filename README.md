# BlockLab

A voxel sandbox for teaching: a world of blocks to build in, explore, script and extend. Original art and code;
nothing is taken from any commercial game.

BlockLab has two halves:

| Part | Language | What it does |
| --- | --- | --- |
| `blocklab/` | **Python** | The server. It owns the world: terrain generation, block rules (water, falling sand, growth), time of day, weather, saving, multiplayer, chat commands and mods. |
| `web/` | HTML, CSS, JavaScript | The game in the browser: drawing the world, walking, mining and placing, inventory, making things, survival, menus. No build step: the browser loads these files as they are. |
| `mods/` | Python (+ optional JavaScript) | Additions a world can have or not. `csc258` has MIPS assembly for the computer, test benches for CSC258's labs, and a version of the labs to work out like an escape room. Circuits, electricity, water, the computer and machines are part of BlockLab (`blocklab/builtin/`). See [docs/MODS.md](docs/MODS.md). |

Playing alone works the same way as multiplayer: the Python server runs on your computer, and your browser talks
to it.

## Quick start

- **Windows:** double-click `run.bat`.
- **Mac or Linux:** run `./run.sh` in a terminal.

The first time, it installs what BlockLab needs (Python packages, into your user folder, not this one). Then it
asks: **1** play alone, or **2** host a shared world. Your browser opens the game. Press Ctrl+C in the window to
stop; the world is saved.

When hosting, it prints the address other people on your network open in their browser (for example
`http://192.168.1.20:8787`). They type a name and press **Join**.

You need Python 3.10 or newer. On Windows, `run.bat` offers to install it if it's missing.

## Running it yourself

```
pip install -r requirements.txt
python -m blocklab                          play alone (this computer only)
python -m blocklab --host --world class1    host a shared world on your network
python -m blocklab --help                   every option
```

Options for hosting: `--world NAME` (made if it doesn't exist), `--seed`, `--mode survival|creative`,
`--motd "message"`, `--port 8787`, `--mods csc258` (which mods to allow; default: all in `mods/`).

Worlds are saved as JSON files in `worlds/`. Playing alone, the title screen lists them, and you can make, open and
delete worlds there, or open a world file from somewhere else.

## Running it for a course

One server per course: staff sign in with a password, students sign in with their institutional email and an emailed one-time
code, and each group gets its own copy of each world, which staff can enter by group ID.

```
python -m blocklab --course ~/blocklab-csc258 --setup     once: make the course folder and your owner account
python -m blocklab --course ~/blocklab-csc258             run it
```

The full guide (roster, groups, email, HTTPS, labs) is in [docs/COURSE.md](docs/COURSE.md).

## Playing

| | |
| --- | --- |
| Mouse | Look around (click the world to capture the mouse) |
| W A S D, Shift, Space | Move, sprint, jump or swim |
| Left click / right click | Mine / place a block, eat, use |
| E | Inventory, with a small grid to make things (in creative: every item) |
| Enter or T | Chat and commands: `/help`, `/who`, `/time noon`, `/weather rain` (or `clear`, `cloudy`, `windy`, `fog`, `drizzle`, `storm`; add `light` or `heavy`), `/give me torch 5`, `/season winter` (or `spring`, `summer`, `fall`), plus any from mods |
| ` (backquote) | Script console, with an API reference and examples |
| F3, Esc | Debug info, pause |

## Scripting in the browser

The console (`) runs JavaScript against a `game` object: `game.setBlock(x, y, z, 'stone')`,
`game.observe()`, `game.control({ forward: true })`, `game.on('tick', ...)` and more. The reference is in the
console. Block changes made by scripts go to the server like a player's.

## Tests

```
python -m unittest discover tests
```

The engine tests include fingerprints of chunks made by the original JavaScript version, so world generation
stays exactly the same: a seed always makes the same world.

## More

- [docs/MODS.md](docs/MODS.md): writing mods
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how the code fits together
- [docs/CONTENT.md](docs/CONTENT.md): the blocks, items and what they do
- [docs/MACHINES.md](docs/MACHINES.md): machines that turn and travel
- [docs/COURSE.md](docs/COURSE.md), [docs/TEAMS.md](docs/TEAMS.md): running a course
