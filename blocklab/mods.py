"""Mods: how courses and projects add to BlockLab without changing its code.

A mod is a folder in mods/ with:
    mod.json     {"id": "lamps", "name": "Lamps", "version": "1.0.0", "description": "..."}
    mod.py       def setup(api): ...           (blocks, items, recipes, rules, commands, events, messages)
    client.js    export default function setup(api) { ... }   (optional: panels, keys and toasts in the browser)

Names a mod defines get its id as a prefix ("lamps:lamp"); inside the mod the short name works too.
See docs/MODS.md for a guide, and ModAPI below for everything a mod can use.
"""

import copy
import importlib.util
import json
import re
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace

from .rules import fill_rule
from .world import RENAMED

FACING_DIRS = ((0, -1), (1, 0), (0, 1), (-1, 0))  # meta & 3 of a facing block: north, east, south, west (dx, dz)
ID_RE = re.compile(r'^[a-z0-9_-]+$')
NAME_RE = re.compile(r'^[a-z0-9_]+$')
API_VERSION = 1


class ModError(Exception):
    pass


# The parts of BlockLab that are made the way mods are, on what mods can use: circuits, electricity, the outpost's water,
# sensors, computer and Fabricator, machines that move, rails, and work for two. Every world has them, in this order: each builds on the ones
# before it
BUILTIN = Path(__file__).parent / 'builtin'
ORDER = ('circuits', 'power', 'outpost', 'machines', 'rails', 'together')
STORY = (
    'wired-to-survive'  # the world setting that turns the labs' story on: rations, and sols that follow the calendar
)


def builtin():
    """The ones every world has: {id: (folder, manifest)}."""
    found = find_mods(BUILTIN)
    return {k: (found[k][0], {**found[k][1], 'builtin': True}) for k in ORDER}


def settle(ids, settings):
    """The mods a world asks for, and its settings, from what's saved with it. Worlds from before had to ask for what's
    built in now: the outpost was the labs' story, the labs' test benches and the computer's language came with the rest,
    and circuits needed no electricity until a world asked for it.
    """
    ids = list(ids)
    if 'circuits' in ids and 'power' not in ids:
        settings = {'electricity': False, **settings}
    if 'outpost' in ids:
        settings = {**settings, 'story': settings.get('story') or STORY}
    if {'circuits', 'outpost', 'assembly'} & {*ids} and 'csc258' not in ids:
        ids.append('csc258')
    return [m for m in ids if m not in (*ORDER, 'assembly')], settings


def find_mods(mods_dir):
    """The mods in a folder: {id: (folder, manifest)}. Folders starting with _ or . are skipped."""
    out = {}
    d = Path(mods_dir)
    if not d.is_dir():
        return out
    for sub in sorted(d.iterdir()):
        if sub.name[0] in '_.' or not (sub / 'mod.json').is_file():
            continue
        try:
            m = json.loads((sub / 'mod.json').read_text(encoding='utf-8'))
        except ValueError as e:
            raise ModError(f'{sub / "mod.json"}: {e}')
        m.setdefault('id', sub.name)
        m.setdefault('name', m['id'])
        m.setdefault('version', '0.0.0')
        if not ID_RE.match(m['id']):
            raise ModError(f'{sub / "mod.json"}: id "{m["id"]}" must use lowercase letters, digits, - and _')
        if m.get('apiVersion', 1) > API_VERSION:
            raise ModError(f'Mod {m["id"]} needs mod API {m["apiVersion"]}; this BlockLab has {API_VERSION}')
        m['hasClient'] = (sub / 'client.js').is_file()
        out[m['id']] = (sub, m)
    return out


def load_module(folder, mod_id):
    """Import a mod's mod.py (once per process). Returns the module, or None if the mod has no Python part."""
    f = folder / 'mod.py'
    if not f.is_file():
        return None
    name = f'blocklab_mod_{mod_id.replace("-", "_")}'
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, f, submodule_search_locations=[str(folder)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    # A mod imports its own helper files by plain name (from textures import ...). Two mods can both have a
    # textures.py, so while this mod loads, other modules with those names are set aside, and afterwards this mod's
    # helpers are kept under its own prefix instead of their plain names.
    helpers = {p.stem for p in folder.glob('*.py') if p.stem != 'mod'} | {
        p.name for p in folder.iterdir() if p.is_dir() and (p / '__init__.py').is_file()
    }
    aside = {n: sys.modules.pop(n) for n in list(sys.modules) if n.split('.')[0] in helpers}
    sys.path.insert(0, str(folder))  # so a mod can import its own helper files
    try:
        spec.loader.exec_module(module)
    except Exception as e:
        del sys.modules[name]
        raise ModError(f'Mod {mod_id} could not be imported: {e!r}\n{traceback.format_exc(limit=3)}')
    finally:
        sys.path.remove(str(folder))
        for n in [n for n in list(sys.modules) if n.split('.')[0] in helpers]:
            sys.modules[f'{name}.{n}'] = sys.modules.pop(n)
        sys.modules.update(aside)
    return module


class ModHost:
    """The mods running in one world: their definitions, events, commands, messages and saved data.
    The room (multiplayer world) supplies players, chat and message sending."""

    def __init__(self, room):
        self.room = room
        self.mods = {}  # id -> ModAPI
        self.events = {}  # event name -> [(mod id, fn)]
        self.commands = {}  # name -> (mod id, help, fn, shared, staff)
        self.handlers = {}  # (mod id, type) -> fn
        self.data = {}  # mod id -> dict, saved with the world
        self.benches = {}  # name -> a test bench for chips (ModAPI.bench)
        self.language = None  # what programs on the computer are written in (ModAPI.language)

    def load(self, mod_id, folder, manifest):
        if mod_id in self.mods:
            return self.mods[mod_id]
        api = ModAPI(self, manifest)
        self.mods[mod_id] = api
        module = load_module(folder, mod_id)
        if module is not None:
            setup = getattr(module, 'setup', None)
            if not callable(setup):
                raise ModError(f'Mod {mod_id}: mod.py needs a setup(api) function')
            try:
                setup(api)
            except ModError:
                raise
            except Exception as e:
                del self.mods[mod_id]
                raise ModError(f'Mod {mod_id} failed to start: {e!r}\n{traceback.format_exc(limit=4)}')
        return api

    # ----- events -----
    def emit(self, event, *args):
        """Tell mods something happened. Returns True if a handler returned True (meaning: handled / cancel)."""
        handled = False
        for mod_id, fn in list(self.events.get(event, ())):
            try:
                if fn(*args) is True:
                    handled = True
            except Exception as e:
                self.room.log_error(f'mod {mod_id}, on("{event}"): {e!r}')
        return handled

    def run_command(self, text, player, reply):
        name, *args = text.lstrip('/').split()
        cmd = self.commands.get(name)
        if not cmd:
            return False
        if not player.staff and (cmd[4](args) if callable(cmd[4]) else cmd[4]):
            reply('Only course staff can do that.')
            return True
        try:
            r = cmd[2](args, CommandContext(player, reply))
            if isinstance(r, str):
                reply(r)
        except Exception as e:
            reply(f'/{name} failed: {e}')
            self.room.log_error(f'mod {cmd[0]}, /{name}: {e!r}')
        return True

    def is_shared(self, name, args):
        """Whether a command run in a course's template should run in every group's copy too."""
        shared = self.commands[name][3] if name in self.commands else False
        return bool(shared(args) if callable(shared) else shared)

    def deliver(self, mod_id, type, data, player):
        fn = self.handlers.get((mod_id, type))
        if not fn:
            return
        try:
            fn(data, player)
        except Exception as e:
            self.room.log_error(f'mod {mod_id}, message "{type}": {e!r}')


# what there is of electricity and circuits in the tutorial, both the way they look off and on
TUTORIAL = [
    *(f'power:{n}{on}' for n in ('generator', 'cable', 'wire', 'light', 'not', 'and', 'and_b', 'dff', 'dff_b') for on in ('', '_on')),
    *(f'circuits:{n}{on}' for n in ('switch', 'lamp') for on in ('', '_on')),
    *(f'circuits:{n}' for n in ('cross', 'cross_ns', 'cross_ew', 'cross_on', 'pin_in', 'pin_out', 'chipper', 'chip')),
    *(f'circuits:splitter{n}' for n in ('', '_1', '_3', '_4', '_bit0', '_bit1', '_bit2')),
    *(f'outpost:dial{n}' for n in ('', *(f'_{k}' for k in range(1, 8)))),
]  # fmt: skip


def tutorial_parts(reg):
    """What the tutorial has from the built-in mods, in the registry of its world: rowing boats, and some of the parts of
    circuits. What the server does for them, the browser does itself there (web/js/raft.js and wiring.js).
    """
    from .room import Room

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        r = Room(Path(d), Path(d) / 'mods', log=lambda *a: None)
        r.open('parts', create={'seed': 1, 'settings': {'worldType': 'empty'}, 'mods': []})
        have = r.registry
    for n in TUTORIAL:
        b = copy.copy(have.block(n))
        b.id = len(reg.blocks)
        reg.blocks.append(b)
        reg.B[n] = b.id
        reg.opaque[b.id], reg.solid[b.id], reg.cross[b.id] = b.opaque, b.solid, b.cross
        reg.items[n] = {**have.items[n], 'block': b.id}
    reg.items['power:soldering_iron'] = have.items['power:soldering_iron']
    host = ModHost(SimpleNamespace(registry=reg, world=None))
    machines = load_module(BUILTIN / 'machines', 'machines')
    machines.define_boats(ModAPI(host, {'id': 'machines', 'name': 'Machines', 'version': '1'}))
    return reg


class CommandContext:
    def __init__(self, player, reply):
        self.player, self.reply = player, reply


class ModWorld:
    """The world, by block name. Short names are looked up in the mod first, then among built-in blocks."""

    def __init__(self, api):
        self._api = api

    @property
    def _w(self):
        return self._api._host.room.world

    def get_block(self, x, y, z):
        return self._w.block_name(int(x), int(y), int(z))

    def set_block(self, x, y, z, name, meta=0):
        return self._w.set_block(int(x), int(y), int(z), self._api._block_id(name), meta)

    def get_meta(self, x, y, z):
        return self._w.get_meta(int(x), int(y), int(z))

    def set_meta(self, x, y, z, meta):
        x, y, z = int(x), int(y), int(z)
        return self._w.set_block(x, y, z, self._w.get_block(x, y, z), meta)

    def schedule_tick(self, x, y, z, delay=1):
        """Run this block's on_tick after `delay` ticks (20 ticks = 1 second)."""
        self._w.schedule_tick(int(x), int(y), int(z), delay)

    def is_near(self, x, y, z, name):
        """True if any of the 6 neighbours is `name`."""
        b = self._api._block_id(name)
        return any(
            self._w.get_block(x + dx, y + dy, z + dz) == b
            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
        )

    def random(self):
        """Seeded random number in [0, 1): use this, not the random module, so runs repeat exactly."""
        return self._w.random()

    def top(self, x, z):
        """The y of the highest block in a column."""
        return self._w.top_at(int(x), int(z))

    def biome(self, x, z):
        return self._w.biome_at(x, z)['key']

    @property
    def tick(self):
        return self._w.tick_count

    @property
    def weather(self):
        """'clear', 'rain' or 'storm'."""
        return self._api._host.room.weather

    @property
    def day_time(self):
        """How far through the day it is, from 0 to 1 (0.25 is noon, 0.75 midnight)."""
        return self._api._host.room.day_time

    def facing(self, x, y, z):
        """For a block defined with facing=True: the way its front points, (dx, dz)."""
        return FACING_DIRS[self.get_meta(x, y, z) & 3]


class _Blocks:
    def __init__(self, api):
        self._api = api

    def renamed(self, old, new):
        """One of your blocks goes by another name now: worlds saved with the old one still load."""
        RENAMED[self._api._full(old)] = self._api._full(new)

    def define(
        self,
        name,
        display=None,
        texture='#b07ce0',
        hardness=1,
        tool=None,
        drops=None,
        transparent=False,
        cross=False,
        solid=None,
        light=0,
        on_update=None,
        on_tick=None,
        on_random_tick=None,
        on_use=None,
        facing=False,
        shape=None,
        height=3,
        group=None,
        connects=False,
        feeds=False,
        laid=False,
        over=False,
        parts=None,
        plumb=False,
        fills=None,
        listed=None,
        wet=False,
        mount=False,
        upright=None,
        ghost=False,
        pliers=None,
        hung=None,
        label=False,
        container=0,
        layout=None,
        shows=None,
        half=False,
        runs=None,
    ):
        """Add a block. texture: a colour '#rrggbb', a 16x16 grid {'pal': {...}, 'rows': [...]}, or
        {'top':..,'side':..,'bottom':..}. pliers: only pliers take it out, so that nobody breaks it by accident.
        Wires and anything with pins are like that unless you say False. facing=True: the block turns to face the
        way the player looks when placing it (meta & 3: 0 north, 1 east, 2 south, 3 west; the rest of meta is
        free), and texture can also name 'front', 'back', 'left' and 'right'. The top is drawn turned so that its
        upper edge points to the front. shape='plate': a low block, `height` sixteenths tall (default 3), drawn
        with its top texture on top and the bottom rows of its side textures on its sides. shape='wire': a thin
        strip lying on the block below, reaching toward neighbours of the same `group` (wires of one colour) and
        toward blocks with connects=True. laid: a wire that joins only the wires it was laid or soldered to, each a
        bit of its meta (power); its 'water' texture is the solder. over: a crossing of two. feeds: like
        connects, for wires of the group 'power', which join nothing else (power). shape='slab': a half block
        (bottom or top, two make a full one), solid like the built-in slabs. shape='model': built from boxes, like
        a usual voxel block model. parts: a list of {'box': [x0, y0, z0, x1, y1, z1] in sixteenths, 'tex': name,
        'fit': bool}, where name is a key of `texture` (any extra keys there are materials), or {'top': name,
        'side': name, 'x': name, 'z': name, 'bottom': name} per face. A face normally shows the part of its texture
        where it sits in the block; fit=True redraws the whole texture at the size of each face, for dials and
        labels: pixels stay the same size as everything else's, so small faces keep only the main shapes. 'only':
        'top' or 'bottom' draws a part just on the highest or lowest block of a stack of them (a tank's lid and
        foot). The 'top' texture is the block's inventory icon. shape='pipe': a pipe through the middle of the
        block, reaching toward pipes of its `group` and toward blocks with plumb=True (or a list of their own
        sides: 'front', 'back', 'left', 'right', 'up', 'down'), in all six directions. A model with plumb draws
        pipe stubs out to those neighbours too, and a facing model turns with its block. Its side texture is the
        pipe's wall (leave gaps in it for glass), its bottom the collars. With a 'water' texture it's drawn with
        water running through: meta is 6 * from + to, two sides counted north, east, south, west, up, down.
        shape='trough': an open channel, joined to troughs of its `group` beside it, or beside it and one lower.
        With wet=True it's drawn with water in it (a 'water' texture). All of these except slabs are see-through
        and can be walked through (solid=True: a full block you can't walk through). For electrical things, take
        texture and parts from blocklab/kit.py, so they match the rest. shape='spill': water running out of the
        open end of a pipe, away from the side its meta points from, down onto the ground. ghost: it isn't really a
        thing (running water): you aim through it, and can put a block where it is. upright: the block to put down
        instead when it's placed on a floor or a ceiling (a shaft that stands up). mount=True: it can also be put
        on a wall or a ceiling (models and wires). meta >> 2 & 7 says on what: 0 the floor, 1 to 4 the wall to its
        north, east, south or west, 5 the ceiling. On a wall its front points up; a quarter turn is still meta & 3.
        hung: other parts to show instead of a model's own when it's on a wall (written as if it lay on the floor),
        so that it hangs flat. container=N: it holds N stacks, like a chest: right-clicking it shows its slots. See
        api.boxes for reading and changing them. layout: how the window sets out the slots, left to right: a list
        of groups {'slots': how many, 'cols': in columns of, 'only': a pattern the names of the items it takes
        match, 'out': True to only take things out of it, 'big': True, 'ghost': an item shown faintly while it's
        empty}, and the word 'arrow'. shows: what's in it stands where everybody can see it (schematics and recipes
        rolled up): {'spots': [[x, y, z], ...] in 16ths, seen from the front, 'slots': [which slots], 'size': in
        16ths}. runs: a cube whose top
        carries things along: its top texture lies along the way it goes, a pattern that repeats every 8 pixels, and
        moves: 1 toward its front, -1 toward its back, 2 it stands still. half=True: it's only half a block high, and what's put on top comes down to stand on it.
        label=True: a name can be written on it, near the top of its back side, the one toward the player who
        places it. label='meter': words that only the mod writes, as a lit readout (room.write_sign). wet: there's
        water in it: soil near it is watered, and players can drink and fill flasks and pails from it. listed:
        whether creative's item list shows it. By default a block that drops another block of this mod isn't shown:
        it's that block in another state (a lamp that's on, a dial's needle), not a thing of its own. fills: the
        block this becomes when water reaches it: in the world, in a player's hand, or carried by a machine (see
        'wooden_pail'). Rules are functions rule(x, y, z, world). on_use runs when a player right-clicks; return
        True if it did something. drops: an item name, a list of (item, count) pairs, or a function returning such
        a list. Default: the block itself.
        """
        a = self._api
        if not NAME_RE.match(name):
            raise ModError('Block names use lowercase letters, digits and _')
        full = a._full(name)
        if shape == 'model' and parts and isinstance(texture, dict) and 'rows' not in texture:
            texture, parts = _fit(texture, parts)
        faces = _faces(texture, full, facing, extra=(shape in ('model', 'trough', 'pipe', 'spill') or laid))
        reg = a._host.room.registry
        if shape not in (None, 'plate', 'wire', 'model', 'pipe', 'slab', 'trough', 'spill'):
            raise ModError(f'{full}: shape is "plate", "wire", "model", "pipe", "slab", "trough" or "spill"')
        if shape == 'model':
            if not parts:
                raise ModError(f'{full}: a model needs parts')

            def clean_up(parts):
                clean = []
                for p in parts:
                    bx = [int(v) for v in p['box']]
                    if (
                        len(bx) != 6
                        or not all(0 <= v <= 16 for v in bx)
                        or not (bx[0] < bx[3] and bx[1] < bx[4] and bx[2] < bx[5])
                    ):
                        raise ModError(f'{full}: a part box is [x0, y0, z0, x1, y1, z1] with 0 <= x0 < x1 <= 16')
                    tex = p.get('tex', 'side')
                    for n in [tex] if isinstance(tex, str) else tex.values():
                        if n not in faces:
                            raise ModError(f'{full}: part texture "{n}" is not in texture')
                    clean.append(
                        {
                            'box': bx,
                            'tex': tex,
                            **({'fit': True} if p.get('fit') else {}),
                            **({'only': p['only']} if p.get('only') in ('top', 'bottom') else {}),
                        }
                    )
                return clean

            parts, hung = clean_up(parts), clean_up(hung or [])
        builtin = shape == 'slab'  # drawn and collided with like the built-in shape of that name
        if shape and not builtin:
            transparent, solid = True, bool(solid)
        drop_data = None
        if isinstance(drops, str):
            drop_data = [[a._item_name(drops), 1, 1, 1]]
        elif isinstance(drops, (list, tuple)):
            drop_data = [[a._item_name(i), c, c, 1] for i, c in drops]
        b = reg.define_block(
            full,
            display=display or name.replace('_', ' ').capitalize(),
            tex={f: f'{full}#{f}' for f in faces} if not cross else f'{full}#side',
            hardness=hardness,
            tool=tool,
            drops=drop_data,
            transparent=transparent,
            cross=cross,
            solid=solid,
            light=light,
            mod=a.id,
            tex_data=faces,
            facing=bool(facing),
            **(
                {'form': 'parts' if shape == 'model' else shape, 'height': max(1, min(16, int(height))), 'group': group}
                if shape and not builtin
                else {'shape': shape}
                if builtin
                else {}
            ),
            **({'parts': parts} if shape == 'model' else {}),
            **({'hung': hung} if shape == 'model' and hung else {}),
            **({'sign': label if isinstance(label, str) else 'label'} if label else {}),
            **({'connects': list(connects) if isinstance(connects, (list, tuple)) else True} if connects else {}),
            **({'feeds': list(feeds)} if feeds else {}),
            **({'laid': True} if laid else {}),
            **({'over': True} if over else {}),
            **(
                {'only': 'pliers'}
                if (pliers if pliers is not None else bool(connects or feeds or shape == 'wire'))
                else {}
            ),
            **({'container': int(container)} if container else {}),
            **({'layout': layout} if layout else {}),
            **({'shows': shows} if shows else {}),
            **({'wet': True} if wet else {}),
            **({'mount': True} if mount else {}),
            **({'upright': upright} if upright else {}),
            **({'ghost': True} if ghost else {}),
            **({'half': True} if half else {}),
            **({'runs': int(runs)} if runs else {}),
            **({'fills': a._full(fills) if ':' in fills or fills not in reg.B else fills} if fills else {}),
            **({'plumb': list(plumb) if isinstance(plumb, (list, tuple)) else True} if plumb else {}),
        )
        base = a._full(drops) if isinstance(drops, str) else None
        if listed is False or listed is None and base != full and base in reg.B:
            reg.items[full]['state'] = base if base in reg.B else full
        world = a.world

        def wrap(fn):
            return (lambda w, x, y, z: fn(x, y, z, world)) if fn else None

        b.on_update, b.on_tick, b.on_random_tick, b.on_use = (
            wrap(on_update),
            wrap(on_tick),
            wrap(on_random_tick),
            wrap(on_use),
        )
        if wet:
            reg.wet_blocks.add(b.id)
        if fills and not on_update:
            b.on_update = fill_rule(reg, b.extra['fills'])
        return full

    def exists(self, name):
        return self._api._block_name(name) in self._api._host.room.registry.B


class _Items:
    def __init__(self, api):
        self._api = api

    def define(self, name, display=None, stack=64, icon=None, food=0, plan=None, fitting=None):
        """Add an item. fitting: 'conduit' or 'plate', for one that goes into a block instead of beside it (see
        World.fit). plan: it's a schematic of this other item, drawn on blue paper. icon: {'pattern': 'lump', 'color':
        '#c8784a'}, one of the shapes in web/js/pictures.js in a colour of your own, or a picture you draw: {'pal':
        {'a': '#ff0000', ...}, 'rows': [16 rows of 16 characters]}, best with an empty square all round for its
        outline. food: hunger restored when eaten.
        """
        a = self._api
        if not NAME_RE.match(name):
            raise ModError('Item names use lowercase letters, digits and _')
        full = a._full(name)
        o = {'display': display or name.replace('_', ' ').capitalize(), 'stack': stack, 'mod': a.id}
        if icon and 'pattern' in icon:
            o['iconSpec'] = dict(icon)
        elif icon:
            o['icon'] = {
                'rows': icon['rows'],
                'pal': {k: [int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16)] for k, v in icon['pal'].items()},
            }
        if food:
            o['food'] = {'food': food}
        if plan:
            o['plan'] = plan
        if fitting:
            o['fitting'] = fitting
        a._host.room.registry.define_item(full, **o)
        return full


class _Recipes:
    def __init__(self, api):
        self._api = api

    def add(self, out, shape=None, key=None, shapeless=None):
        """shape: rows of single characters, key: character -> item. Or shapeless: a list of items.
        out: (item, count)."""
        a, reg = self._api, self._api._host.room.registry
        item, count = (out, 1) if isinstance(out, str) else out
        item = a._item_name(item)
        if item not in reg.items:
            raise ModError(f'Recipe makes unknown item "{out}"')
        if shapeless:
            reg.recipes.append({'shapeless': [a._item_name(i) for i in shapeless], 'out': [item, count]})
        elif shape:
            k = {c: a._item_name(v) for c, v in (key or {}).items()}
            reg.recipes.append(
                {'pattern': [[None if c in ' .' else k.get(c) for c in row] for row in shape], 'out': [item, count]}
            )
        else:
            raise ModError('A recipe needs shape and key, or shapeless')


class _Commands:
    def __init__(self, api):
        self._api = api

    def add(self, name, help, fn, shared=False, staff=False):
        a = self._api
        if not ID_RE.match(name):
            raise ModError('Command names use lowercase letters, digits, - and _')
        owner = a._host.commands.get(name)
        if owner and owner[0] != a.id:
            raise ModError(f'Command /{name} already belongs to mod {owner[0]}')
        a._host.commands[name] = (a.id, help, fn, shared, staff)


class _Boxes:
    """What chests and machines with slots hold. A slot is None or {'item', 'count'}. Events: box_open and box_change,
    with {'x', 'y', 'z', 'player'}, when a player opens one or moves something in it.
    """

    def __init__(self, api):
        self._api = api

    def get(self, pos):
        """A copy of the slots of the box at (x, y, z)."""
        w = self._api._host.room.world
        x, y, z = pos
        w.chunk(x >> 4, z >> 4)
        size = w.reg.blocks[w.get_block(x, y, z)].extra.get('container') or 0
        slots = [dict(s) if s else None for s in w.boxes.get(f'{x},{y},{z}') or []]
        return (slots + [None] * size)[:size]

    def set(self, pos, slots):
        self._api._host.room.set_box(pos, slots)

    def hold(self, pos, size):
        """A box that's no block, such as a boat's hold: pos is (a number of your own, -1, 0), a place under the world.
        A player's browser opens it with api.openBox. size None takes it away. Returns what was in it.
        """
        room, pos = self._api._host.room, tuple(pos)
        if size:
            room.holds[pos] = size
            room.world.boxes.setdefault(','.join(map(str, pos)), [None] * size)
            return []
        room.holds.pop(pos, None)
        for p in room.players.values():
            if p.box == pos:
                room.look_in(p, None)
        return [s for s in room.world.boxes.pop(','.join(map(str, pos)), None) or [] if s]

    def note(self, pos, **note):
        """What the window says under the slots: text, light ('green', 'yellow', 'red' or ''), bar (how full its arrow
        is, 0 to 1), need (a list of [item, count, is it short]) and button (words; pressing it is like
        right-clicking the block: on_use).
        """
        self._api._host.room.set_box(pos, None, note)


class _Net:
    def __init__(self, api):
        self._api = api

    def on(self, type, fn=None):
        """Handle messages of this type from browsers: fn(data, player). Works as a decorator too."""
        if fn is None:
            return lambda f: (self.on(type, f), f)[1]
        self._api._host.handlers[(self._api.id, type)] = fn

    def send(self, type, data=None, to=None):
        """Send to the browsers: everyone, or one player (a player or player id)."""
        self._api._host.room.send_mod(self._api.id, type, data, getattr(to, 'id', to))


class ModAPI:
    """Everything a mod can use. Passed to the mod's setup(api)."""

    def __init__(self, host, manifest):
        self._host, self.manifest, self.id = host, manifest, manifest['id']
        self.world = ModWorld(self)
        self.blocks, self.items, self.recipes = _Blocks(self), _Items(self), _Recipes(self)
        self.commands, self.net, self.boxes = _Commands(self), _Net(self), _Boxes(self)

    def log(self, *args):
        print(f'[{self.id}]', *args)

    @property
    def data(self):
        """A JSON-friendly dict saved with the world. Put the mod's own state here."""
        return self._host.data.setdefault(self.id, {})

    def on(self, event, fn=None):
        """Listen to an event: tick, block_change, player_join, player_leave, chat, world_start.
        Works as a decorator too: @api.on('tick')."""
        if fn is None:
            return lambda f: (self.on(event, f), f)[1]
        self._host.events.setdefault(event, []).append((self.id, fn))
        return fn

    def command(self, name, help='', shared=False, staff=False):
        """Decorator for a chat command: @api.command('hello', 'Say hello') def hello(args, ctx): return 'Hi' shared:
        in a course, running it in the template runs it in every group's copy too. True, or a function of the
        command's args that says so (for commands where only some uses change the world). staff: only course staff
        can use it, whatever students are allowed. True, or a function of the args in the same way. In the help,
        anything after 'Staff:' is left out where students' commands are chosen.
        """
        return lambda f: (self.commands.add(name, help, f, shared, staff), f)[1]

    def bench(self, name, inputs, outputs, model=None, steps=None, about='', extra=()):
        """A test bench for the chip tester. inputs and outputs: {pin: how many bits}. model(values) -> what the outputs
        should be, for a chip with no memory; one it leaves out doesn't matter. steps, for one with a clock: a list of
        {'set': {input: value}, 'clock': pulses, 'expect': {output: value}, 'say': what this step is}. about: a line
        that says what the chip should do. extra: inputs to try whatever else is tried.
        """
        self._host.benches[name] = {
            'in': inputs,
            'out': outputs,
            'model': model,
            'steps': steps,
            'about': about,
            'extra': list(extra),
        }

    def language(self, name, start, tests=None, test=None):
        """What programs on the computer are written in. start(source, devices) -> a CPU about to run the program, or
        raises hardware.Fault to say why it can't: run(n) runs up to n instructions and says how many it ran, count is
        how many it has run in all, halted is whether it has ended, out is a list of the words it printed, and where()
        is the line it's at. devices is what it sees of the world (hardware.Devices). tests: the test benches for
        programs, {name: what it tests}; test(name, source) -> (passed?, [lines to show]).
        """
        self._host.language = {'name': name, 'start': start, 'tests': dict(tests or {}), 'test': test}

    def players(self):
        return self._host.room.player_refs()

    def actor(self):
        """The player whose action is being handled right now (placing or breaking a block, right-clicking, sending a
        message), or None when the world changes by itself."""
        return getattr(self._host.room.world, 'actor', None)

    def sound(self, kind, x, y, z):
        """Something to hear at a place: 'click', 'ding', 'print', 'open', 'close', 'splash'... (web/js/doings.js)."""
        self._host.room.sound(kind, x, y, z)

    def chat(self, text, to=None):
        self._host.room.system_chat(str(text), getattr(to, 'id', to))

    # ----- names -----
    def _full(self, n):
        return n if ':' in n else f'{self.id}:{n}'

    def _block_name(self, n):
        if ':' in n:
            return n
        return f'{self.id}:{n}' if f'{self.id}:{n}' in self._host.room.registry.B else n

    def _item_name(self, n):
        if ':' in n:
            return n
        return f'{self.id}:{n}' if f'{self.id}:{n}' in self._host.room.registry.items else n

    def _block_id(self, n):
        b = self._host.room.registry.B.get(self._block_name(n))
        if b is None:
            raise ModError(f'No block named "{n}"')
        return b


def _check_texture(t, block):
    if isinstance(t, str):
        if not re.match(r'^#[0-9a-fA-F]{6}$', t):
            raise ModError(f'{block}: colour "{t}" should look like #a1b2c3')
        return t
    rows = t.get('rows') if isinstance(t, dict) else None
    if not isinstance(rows, list) or len(rows) != 16 or any(not isinstance(r, str) or len(r) != 16 for r in rows):
        raise ModError(f'{block}: a texture needs 16 rows of 16 characters')
    return {'pal': t.get('pal', {}), 'rows': rows, **({'dead': t['dead']} if t.get('dead') else {})}


def _shrink(t, w, h):
    """A 16x16 texture redrawn w by h, in the bottom left corner of a new one: each pixel takes the colour that covers
    most of it.
    """
    if not isinstance(t, dict) or 'rows' not in t or (w, h) == (16, 16):
        return t
    rows = [['.'] * 16 for _ in range(16)]
    for j in range(h):
        for i in range(w):
            x0, x1, y0, y1, n = i * 16 / w, (i + 1) * 16 / w, j * 16 / h, (j + 1) * 16 / h, {}
            for y in range(int(y0), min(16, int(y1 + 0.999))):
                for x in range(int(x0), min(16, int(x1 + 0.999))):
                    c = t['rows'][y][x]
                    n[c] = n.get(c, 0) + max(0, min(x + 1, x1) - max(x, x0)) * max(0, min(y + 1, y1) - max(y, y0))
            rows[16 - h + j][i] = max(n, key=n.get)
    return {**t, 'rows': [''.join(r) for r in rows]}


def _fit(texture, parts):
    """Gives each fit=True part its textures at the size of its own faces, so a pixel is the same size on everything."""
    texture, out = dict(texture), []
    for p in parts:
        tex = p.get('tex', 'side')
        if p.get('fit') and len(p.get('box', ())) == 6:
            x0, y0, z0, x1, y1, z1 = (int(v) for v in p['box'])
            new = {}
            for face, w, h in (
                ('x', z1 - z0, y1 - y0),
                ('z', x1 - x0, y1 - y0),
                ('top', x1 - x0, z1 - z0),
                ('bottom', x1 - x0, z1 - z0),
            ):
                n = tex if isinstance(tex, str) else tex.get(face, tex.get('side', 'side'))
                if n not in texture or not (0 < w <= 16 and 0 < h <= 16):
                    new[face] = n
                    continue
                new[face] = f'{n}_{w}x{h}'
                texture[new[face]] = _shrink(texture[n], w, h)
            p = {**p, 'tex': new}
        out.append(p)
    return texture, out


def _faces(texture, block, facing=False, extra=False):
    if isinstance(texture, str) or (isinstance(texture, dict) and 'rows' in texture):
        t = _check_texture(texture, block)
        return {'top': t, 'side': t, 'bottom': t}
    top, side, bottom = texture.get('top'), texture.get('side'), texture.get('bottom')
    side = side or top or texture.get('front') or '#b07ce0'
    top = top or side
    bottom = bottom or top
    out = {
        'top': _check_texture(top, block),
        'side': _check_texture(side, block),
        'bottom': _check_texture(bottom, block),
    }
    if facing:  # front, back, left, right: each falls back to the side
        for f in ('front', 'back', 'left', 'right'):
            out[f] = _check_texture(texture.get(f) or side, block)
    if extra:  # a model's materials
        for k, v in texture.items():
            if k not in out:
                if not NAME_RE.match(k):
                    raise ModError(f'{block}: texture names use lowercase letters, digits and _')
                out[k] = _check_texture(v, block)
    return out
