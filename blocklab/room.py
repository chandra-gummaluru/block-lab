"""One open world and the players in it. The room owns the world: it streams chunks to players, applies their
block changes, runs the block rules, time of day and weather, chat commands and mods, and saves everything.

The room is plain Python with no networking: each player has a send(message) function (the server puts one
on every WebSocket; tests use a list). Messages are dicts (sent as JSON) or bytes (chunks).
"""

import json
import math
import os
import random
import re
import time
import zlib
from pathlib import Path

from . import ruins, seasons
from .registry import Registry
from .books import EVERYONE, Books
from .drops import Drops
from .farm import Farm
from .hunting import Hunting
from .larder import Larder
from .locks import Locks
from .kitchen import Kitchen
from .orchard import Orchard
from .pets import Pets
from .plates import Plates
from .wildlife import Wildlife
from .fires import Fires
from .forest import Forest
from .veins import Veins
from .maps import Maps
from .world import World, DEFAULT_SETTINGS
from .worldgen import HEIGHT
from . import mods
from .mods import ModError, ModHost, find_mods
from . import rules

PROTOCOL_VERSION = 2
TICK = 0.05  # seconds per tick: 20 ticks per second
DAY_LENGTH = 600  # seconds for a whole day and night
COLORS = ['#e0546a', '#3d8ee8', '#f2b33d', '#46a35a', '#9b6ad6', '#e07a3c', '#2fb3a6', '#d65aa6']
# how long each lasts, in seconds
WEATHER_TIMES = {
    'clear': (180, 480),
    'cloudy': (80, 200),
    'windy': (80, 200),
    'fog': (90, 200),
    'drizzle': (60, 180),
    'rain': (80, 240),
    'storm': (90, 240),
}
FORCES = {'light': 0.1, 'normal': 0.5, 'heavy': 1.0}  # how hard it can blow, rain or snow: 0 to 1
# what comes after it, and how likely
WEATHER_NEXT = {
    'clear': {'cloudy': 5, 'windy': 3, 'fog': 2, 'drizzle': 1, 'rain': 3, 'storm': 1},
    'cloudy': {'rain': 6, 'drizzle': 4, 'storm': 3, 'windy': 1, 'clear': 2},
    'storm': {'rain': 2, 'clear': 3, 'windy': 1},
    'rain': {'clear': 5, 'drizzle': 2, 'cloudy': 1, 'fog': 1, 'storm': 1},
    'drizzle': {'clear': 4, 'rain': 2, 'fog': 1, 'cloudy': 1},
    'windy': {'clear': 3, 'cloudy': 2},
    'fog': {'clear': 3, 'cloudy': 1},
}
TIMES = {
    'sunrise': 0,
    'day': 0.05,
    'morning': 0.1,
    'noon': 0.25,
    'afternoon': 0.38,
    'sunset': 0.48,
    'dusk': 0.52,
    'night': 0.75,
    'midnight': 0.75,
}
DAMP = 240  # seconds the ground stays damp after rain
SEASON_WORDS = {**{n: n for n in seasons.NAMES}, 'autumn': 'fall'}
CHUNK_BUDGET = 0.030  # seconds per tick spent making chunks for players
KEEP_RADIUS = 3  # chunks around each player kept loaded so block rules run there
NAME_RE = re.compile(r'[^\w _-]')


def encode_chunk(world, ch):
    """A chunk for the browser: 'C', cx, cz (int32), then zlib of block ids, meta, biomes, colours and temperatures."""
    body = zlib.compress(bytes(ch.data) + bytes(ch.meta) + ch.biome + ch.tint + ch.temp, 6)
    return b'C' + ch.cx.to_bytes(4, 'little', signed=True) + ch.cz.to_bytes(4, 'little', signed=True) + body


class Player:
    def __init__(self, id, name, send, local=False):
        self.id, self.name, self.send, self.local = id, name, send, local
        self.color = COLORS[id % len(COLORS)]
        self.pos, self.yaw, self.pitch = (0.5, 80.0, 0.5), 0.0, 0.0
        self.box = None  # the last chest or machine whose slots they looked in
        self.moved = self.torch = False  # torch: they're carrying one that burns
        self.held = ''  # the item in their hand
        self.down = False  # badly hurt, and waiting for somebody with a bandage
        self.set_budget = 400
        self.wanted = []  # chunks the player asked for, nearest first
        self.sent = set()  # chunks the player has
        self.rules = None  # a course world's limits for students (None: no limits)
        self.locking = False  # what they place can't be broken (locks.py)
        self.warned = set()  # end-of-session warnings already given

    def ref(self):
        return PlayerRef(self)


class PlayerRef:
    """What mods see of a player."""

    def __init__(self, p):
        self.id, self.name, self.pos, self.yaw, self.pitch = p.id, p.name, p.pos, p.yaw, p.pitch
        # course staff, or anyone outside a course: not limited by the world's rules
        self.staff = getattr(p, 'rules', None) is None

    def __repr__(self):
        return f'<player {self.id} {self.name}>'


def needs_rate(word):
    """How fast food, water and energy should go down, as somebody typed it: 1/2, 0.5 or normal. None if it's neither."""
    if word == 'normal':
        return 1
    m = re.fullmatch(r'(\d+(?:\.\d+)?)(?:/([1-9]\d*))?', word)
    rate = float(m[1]) / int(m[2] or 1) if m else 0
    return rate if 0.1 <= rate <= 5 else None


class Room:
    def __init__(self, worlds_dir, mods_dir, *, single=False, motd='', mod_ids=None, log=print):
        self.worlds_dir, self.mods_dir = Path(worlds_dir), Path(mods_dir)
        self.single, self.motd, self.log = single, motd, log
        self.allowed_mods = mod_ids  # None: every mod in mods/
        self.available_mods = {}
        self.title = None  # what a course calls the world
        self.players = {}
        self.maker = None  # makes terrain on a thread of its own (a ChunkMaker); without one it's made in the tick
        self.next_id = 1
        self.world = None
        self.name = None
        self.placing = None
        self.holds = {}  # (n, -1, 0) -> how many slots: boxes that aren't blocks (api.boxes.hold)
        self.box_notes = {}  # (x, y, z) -> what the window of a machine with slots says (api.boxes.note)
        self.books = Books(self)
        self.kitchen, self.plates, self.wildlife = Kitchen(self), Plates(self), Wildlife(self)
        self.fires = Fires(self)
        self.drops = Drops(self)
        self.hoppers = None  # what puts things in a hopper and takes them out (builtin/machines/belts.py)
        self.farm = Farm(self)
        self.locks = Locks(self)
        self.larder = Larder(self)
        self.pets, self.hunting, self.orchard = Pets(self), Hunting(self), Orchard(self)
        self.veins = Veins(self)
        self.forest = Forest(self)
        self.maps = Maps(self)
        self.seasons = seasons.Seasons(self)
        self.terse = False  # the computer and what's plugged in leave it to people to find out how they work (a mod says so)
        self.topics = {}  # more that the computer's help knows: {word: (what it's about, the text)} (from mods)
        self.group = None  # whose copy of a course's world this is (None: the template, or no course)
        self.needs_here = None  # how fast a course's staff say needs go down here (None: what the world says)
        self.uncraftable_here = None  # what a course's staff say can't be made here (None: what the world says)
        self.tz = None  # a course world's time zone (None outside a course: this machine's)
        self.events_done = []  # ids of the scheduled changes and template commands already made in this world

    # ----- worlds -----
    def mods_on_disk(self):
        found = find_mods(self.mods_dir)
        if self.allowed_mods is not None:
            missing = [m for m in self.allowed_mods if m not in found and m not in mods.ORDER]
            if missing:
                raise ModError(f'No mod {", ".join(missing)} in {self.mods_dir}')
            found = {k: v for k, v in found.items() if k in self.allowed_mods}
        self.available_mods = {**mods.builtin(), **found}
        return self.available_mods

    def added_mods(self):
        """The mods in this world that not every world has."""
        return [m for m in self.mod_ids if m not in mods.ORDER]

    def world_file(self, name):
        return self.worlds_dir / f'{name}.json'

    def list_worlds(self):
        out = []
        for f in sorted(self.worlds_dir.glob('*.json'), key=lambda f: -f.stat().st_mtime):
            try:
                d = json.loads(f.read_text(encoding='utf-8'))
            except ValueError:
                continue
            out.append(
                {
                    'name': f.stem,
                    'seed': d.get('seed'),
                    'mode': d.get('mode', 'survival'),
                    'worldType': d.get('settings', {}).get('worldType', 'normal'),
                    'mods': mods.settle((m['id'] for m in d.get('mods', [])), {})[0],
                    'modified': f.stat().st_mtime,
                }
            )
        return out

    def open(self, name, *, create=None):
        """Open the world called `name`, making it first if `create` is given: {seed, mode, settings, mods}."""
        if self.world is not None:
            self.save()
        self.holds = {}
        self.worlds_dir.mkdir(parents=True, exist_ok=True)
        f = self.world_file(name)
        d = json.loads(f.read_text(encoding='utf-8')) if f.exists() and not create else None
        if d is None and create is None:
            create = {}
        available = self.mods_on_disk()
        if create is not None:
            wanted = create.get('mods')
            if wanted is None:
                wanted = [m for m, (_, man) in available.items() if not man.get('builtin') and not man.get('example')]
            mod_ids, settings = mods.settle(wanted, create.get('settings') or {})
            mod_ids = [m for m in mod_ids if m in available]
        else:
            mod_ids, settings = mods.settle((m['id'] for m in d.get('mods', [])), d.get('settings') or {})
            d['settings'] = settings
            missing = [m for m in mod_ids if m not in available]
            if missing:
                self.log(
                    f'World "{name}" was saved with mods that are not here: {", ".join(missing)}. Their blocks become air.'
                )
            mod_ids = [m for m in mod_ids if m in available]

        mod_ids = [*mods.ORDER, *mod_ids]
        for m in list(mod_ids):  # a mod that others build on is loaded before them
            first = min((mod_ids.index(o) for o in available[m][1].get('before', ()) if o in mod_ids), default=None)
            if first is not None and first < mod_ids.index(m):
                mod_ids.remove(m)
                mod_ids.insert(first, m)
        self.registry = Registry.load()
        rules.install(self.registry)
        self.orchard.install(self.registry)
        self.books.define(self.registry)
        self.mods = ModHost(self)
        self.cold = None
        self.story = settings.get('story')  # which story its labs tell, or None (mods.py: STORY)
        self.electric = settings.get('electricity', True)  # whether circuits need any
        self.world = None
        self.wildlife.clear()
        self.drops.clear()
        self.farm.clear()
        self.orchard.clear()
        for mid in mod_ids:  # mods first: saved blocks are translated by name, so mod blocks must exist
            folder, manifest = available[mid]
            self.mods.load(mid, folder, manifest)
        if create is not None:
            seed = create.get('seed')
            seed = int(seed) if seed not in (None, '') else random.randrange(2**31)
            settings = {**DEFAULT_SETTINGS, **settings}
            self.world = World(self.registry, seed, settings)
            self.mode = create.get('mode', 'survival')
            self.day_time, self.weather, self.players_saved = 0.05, 'clear', {}
            force = FORCES['normal']
            self.seasons.load(create.get('year'))
            self.mods.data = {}
            self.events_done = []
        else:
            self.world = World.from_json(self.registry, d)
            self.mode = d.get('mode', 'survival')
            self.day_time, self.weather = d.get('dayTime', 0.05), d.get('weather', 'clear')
            force = d.get('force', FORCES['normal'])
            self.players_saved = d.get('players', {})
            self.seasons.load(d.get('year'))
            self.mods.data = d.get('modData', {})
            self.events_done = list(d.get('eventsDone', []))
        self.name = name
        self.maps.clear()
        self.world.listeners.append(self._on_block)
        self.world.on_conduit = self._on_conduit
        self.world.on_nuts = self.farm.nuts
        self.world.on_error = lambda m: self.log_error(f'rule {m}')
        self.weather_left = 300
        self.force, self.force_next, self.force_kept = force, 30, False
        self.damp = 0
        self.pending, self.dirty = [], create is not None
        self.mod_ids = mod_ids
        self.books.load((d or {}).get('books'))
        self.drops.load((d or {}).get('drops'))
        self.farm.load((d or {}).get('farm'))
        self.pets.load((d or {}).get('pets'))
        self.orchard.load((d or {}).get('orchard'))
        self.maps.load((d or {}).get('charts'))
        self.hunting.load((d or {}).get('snares'))
        self.larder.load((d or {}).get('melt'))
        self.log(
            f'World "{name}" seed {self.world.seed} ({"new" if create is not None else "loaded"}){", mods: " + ", ".join(self.added_mods()) if self.added_mods() else ""}'
        )
        self.mods.emit('world_start')
        if create is not None:
            self.save()
        for p in self.players.values():
            self.welcome(p)
            self.mods.emit('player_join', p.ref())

    def close(self):
        """Save and close the open world (playing alone: back to the title screen)."""
        if self.world is None:
            return
        self.save()
        self.world = None
        self.name = None

    def to_json(self):
        d = self.world.to_json()
        d.update(
            {
                'dayTime': self.day_time,
                'weather': self.weather,
                'force': round(self.force, 2),
                'year': round(self.seasons.year, 5),
                'mode': self.mode,
                'players': self.players_saved,
                'mods': [
                    {'id': m, 'version': self.available_mods[m][1]['version']}
                    for m in self.added_mods()
                    if m in self.available_mods
                ],
                'modData': self.mods.data,
                'books': self.books.data,
                'drops': self.drops.to_json(),
                'farm': self.farm.to_json(),
                'pets': self.pets.to_json(),
                'snares': self.hunting.to_json(),
                'melt': self.larder.melt,
                'orchard': self.orchard.to_json(),
                'charts': self.maps.to_json(),
                'eventsDone': self.events_done[-500:],
            }
        )
        return d

    def save(self):
        if self.world is None:
            return
        self.locks.tell()
        self.worlds_dir.mkdir(parents=True, exist_ok=True)
        f = self.world_file(self.name)
        tmp = f.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.to_json(), separators=(',', ':')), encoding='utf-8')
        os.replace(tmp, f)
        self.dirty = False

    # ----- players -----
    def join(self, name, send, local=False, welcome=True, rules=None, key=None):
        """A player arrives. With welcome=False (playing alone, before a world is chosen) they wait in the lobby. key
        is what their things are saved under in this world: their name, unless the server knows better (a course's
        accounts).
        """
        pid = self.next_id
        self.next_id += 1
        name = NAME_RE.sub('', str(name or '')).strip()[:24] or f'Player {pid}'
        if any(p.name == name for p in self.players.values()):
            name = f'{name} {pid}'
        p = Player(pid, name, send, local)
        p.key = NAME_RE.sub('', key).strip()[:16] if key else name[:16]
        p.rules = rules
        self.players[pid] = p
        if self.world is not None and welcome:
            self.welcome(p)
            self.broadcast({'t': 'join', 'player': self.info(p)}, p)
            self.system_chat(f'{name} joined the world')
            self.mods.emit('player_join', p.ref())
            self.books.joined(p)
        self.log(f'+ {name} ({len(self.players)} here)')
        return p

    def welcome(self, p):
        saved = self.players_saved.get(p.key)
        x, y, z = saved['pos'] if saved and 'pos' in saved else self.world.spawn_point()
        p.pos, p.wanted, p.sent = (x, y, z), [], set()
        info = self.world_info()
        # students play in the mode staff chose
        if p.rules and p.rules.get('mode'):
            info['mode'] = p.rules['mode']
        for b in self.registry.blocks:
            self.world.base(b.id)
        reg = self.registry.to_client()
        p.send(
            {
                't': 'welcome',
                'id': p.id,
                'name': p.name,
                'single': self.single,
                'world': info,
                'rules': p.rules,
                'signs': self.world.signs,
                'conduits': {
                    ','.join(map(str, at)): self.world.conduit_json(v) for at, v in self.world.conduits.items()
                },
                'lit': [list(at) for at in self.world.lit],
                'registry': reg,
                'players': [self.info(q) for q in self.players.values() if q is not p],
                'motd': self.motd,
                'spawn': [x, y, z],
                'you': saved,
                # someone new to this world, or to what it was reset to, is shown the basics; not staff who drop in on
                # a group
                'mods': [
                    {
                        'id': m,
                        'name': self.available_mods[m][1]['name'],
                        'version': self.available_mods[m][1]['version'],
                        'client': f'mods/{m}/client.js' if self.available_mods[m][1]['hasClient'] else None,
                    }
                    for m in self.mod_ids
                ],
            }
        )
        p.send(
            {
                't': 'shown',
                'all': {k: self.glimpse(s) for k, s in self.world.boxes.items() if len(s) <= 14 and any(s)},
                'lids': [list(q.box) for q in self.players.values() if q.box and q is not p],
            }
        )
        p.send(self.locks.message_all())
        self.drops.welcome(p)
        if self.wildlife.all:
            p.send({'t': 'wild', 'list': [self.wildlife.entry(c) for c in self.wildlife.all.values()], 'gone': []})
            self.pets.tell(to=p)

    def uncraftable(self):
        """What can't be made here: what staff chose for a course's world, or what the world itself says."""
        if self.uncraftable_here is not None:
            return self.uncraftable_here
        return self.world.settings.get('uncraftable') or []

    def settings_now(self):
        here = {} if self.needs_here is None else {'needs': self.needs_here}
        return {**self.world.settings, 'uncraftable': self.uncraftable(), **here}

    def world_info(self):
        w = self.world
        return {
            'name': self.name,
            'title': self.title or self.name,
            'group': self.group,
            'seed': w.seed,
            'settings': self.settings_now(),
            'tick': w.tick_count,
            'dayTime': self.day_time,
            'weather': self.weather,
            'force': round(self.force, 2),
            'cold': self.is_cold(),
            'year': self.seasons.now,
            'mode': self.mode,
        }

    def leave(self, p):
        if self.players.pop(p.id, None) is None:
            return
        if self.world is not None:
            self.look_in(p, None)
            self.broadcast({'t': 'leave', 'id': p.id})
            self.system_chat(f'{p.name} left the world')
            self.mods.emit('player_leave', p.ref())
            if not self.players:
                self.plates.release()
        self.log(f'- {p.name} ({len(self.players)} here)')

    def info(self, p):
        return {'id': p.id, 'name': p.name, 'color': p.color, 'pose': self.pose(p)}

    def pose(self, p):
        return [p.id, *p.pos, p.yaw, p.pitch, int(p.torch), p.held, int(p.down)]

    def player_refs(self):
        return [p.ref() for p in self.players.values()]

    # ----- messages from a player -----
    def handle(self, p, msg):
        t = msg.get('t')
        if self.world is None:
            return
        if t == 'move':
            v = msg.get('p', [])
            if len(v) == 3 and all(
                isinstance(a, (int, float)) and math.isfinite(a) for a in (*v, msg.get('yaw', 0), msg.get('pitch', 0))
            ):
                p.pos, p.yaw, p.pitch, p.torch, p.moved = (
                    tuple(v),
                    msg.get('yaw', 0),
                    msg.get('pitch', 0),
                    msg.get('torch') is True,
                    True,
                )
                p.held = msg['held'] if isinstance(msg.get('held'), str) and msg['held'] in self.registry.items else ''
                down = msg.get('down') is True
                if down and not p.down and len(self.players) > 1:
                    self.system_chat(f'{p.name} is down and needs a bandage')
                p.down = down
        elif t == 'help':
            q = self.players.get(msg.get('id'))
            if q and q.down and math.dist(q.pos, p.pos) < 6:
                q.down = False
                q.send({'t': 'helped', 'by': p.name})
                self.system_chat(f'{p.name} got {q.name} back up')
            else:  # (too late: they have their bandage back)
                p.send({'t': 'give', 'item': 'bandage', 'count': 1})
        elif t == 'chunks':
            want = [(int(c[0]), int(c[1])) for c in msg.get('want', [])[:400] if isinstance(c, list) and len(c) == 2]
            p.wanted = [c for c in want if c not in p.sent]
            for c in msg.get('drop', []):
                p.sent.discard((int(c[0]), int(c[1])))
        elif t == 'set':
            # building is turned off for students here
            if p.rules and not p.rules.get('build', True):
                return
            for c in msg.get('list', [])[:512]:
                # a simple flood limit, refilled every tick
                if p.set_budget <= 0 and not self.single:
                    break
                try:
                    x, y, z, name, meta, *via = c
                except (TypeError, ValueError):
                    continue
                bid = self.registry.B.get(name)
                if bid is None or not all(isinstance(a, int) for a in (x, y, z)) or not 0 <= y < HEIGHT:
                    continue
                self.world.chunk(x >> 4, z >> 4)
                old = self.registry.blocks[self.world.get_block(x, y, z)]
                if old.id != bid and self.world.locked((x, y, z)) and not self.locks.free(p):
                    # (their browser may have taken it out already)
                    p.send({'t': 'blocks', 'list': [[x, y, z, old.name, self.world.get_meta(x, y, z)]]})
                    continue
                # breaking a chest spills what's in it
                if old.extra.get('container') and self.registry.blocks[bid].name != old.name:
                    if old.name == 'old_chest':
                        self.world.boxes.setdefault(f'{x},{y},{z}', ruins.loot(self, (x, y, z)))
                    slots = [s for s in self.world.boxes.pop(f'{x},{y},{z}', None) or [] if s]
                    if slots:
                        self.spill((x, y, z), slots)
                self.world.cause, self.world.actor = 'player', p.ref()
                # the item it was placed from, when that isn't the block itself
                self.placing = via[0] if via and isinstance(via[0], str) else None
                self.world.unlocked = self.locks.free(p)
                self.locks.by = p if p.locking and not self.locks.may(p) else None
                self.world.set_block(x, y, z, bid, int(meta or 0) & 255)
                self.world.unlocked, self.locks.by = False, None
                self.placing = None
                self.world.cause, self.world.actor = 'script', None
                p.set_budget -= 1
        elif t == 'use':
            x, y, z = (int(v) for v in msg.get('at', (0, -1, 0)))
            b = self.registry.blocks[self.world.get_block(x, y, z)]
            if b.on_use:
                self.world.cause, self.world.actor = 'player', p.ref()
                try:
                    b.on_use(self.world, x, y, z)
                except Exception as e:
                    self.log_error(f'{b.name}.on_use: {e!r}')
                self.world.cause, self.world.actor = 'script', None
        elif t == 'chart':
            self.maps.message(p, msg)
        elif t == 'map?':
            self.maps.ask(p, tuple(int(v) for v in msg.get('at', (0, -1, 0))))
        elif t == 'book?':
            self.books.send(p, msg.get('book'), msg.get('chapter'))
        elif t == 'sleep':  # one player slept: the night is over for everyone
            if self.day_time > 0.5:
                self.day_time = 0.02
                self.dirty = True
                self.clock()
                if len(self.players) > 1:
                    self.system_chat(f'{p.name} slept through the night')
        elif t == 'sign':  # someone wrote on a sign
            if p.rules and not p.rules.get('build', True):
                return
            try:
                x, y, z = (int(v) for v in msg.get('at'))
            except (TypeError, ValueError):
                return
            if not 0 <= y < HEIGHT or abs(x) > 1e6 or abs(z) > 1e6:
                return
            self.world.chunk(x >> 4, z >> 4)
            if self.registry.blocks[self.world.get_block(x, y, z)].extra.get('sign') not in (None, 'meter'):
                self.write_sign(x, y, z, msg.get('text'))
        elif t == 'fit':  # a conduit through a block, or a cover plate on one of its sides
            if p.rules and not p.rules.get('build', True):
                return
            try:
                at = tuple(int(v) for v in msg.get('at'))
                side, turn = int(msg.get('side')), int(msg.get('turn') or 0)
            except (TypeError, ValueError):
                return
            if len(at) != 3 or not 0 <= side < 6 or not 0 < at[1] < HEIGHT or abs(at[0]) > 1e6 or abs(at[2]) > 1e6:
                return
            self.world.chunk(at[0] >> 4, at[2] >> 4)
            if self.world.locked(at) and not self.locks.free(p):
                v = self.world.conduits.get(at)
                p.send({'t': 'conduit', 'at': list(at), 'v': self.world.conduit_json(v) if v else None})
                return
            if self.world.takes_conduit(self.world.get_block(*at)):
                self.world.fit(at, side, msg.get('op'), msg.get('name') or '', turn)
                if p.locking and not self.locks.may(p) and at in self.world.conduits:
                    self.locks.put([at], True)
        elif t in ('boxGet', 'boxSet', 'boxTurn', 'boxShut'):
            self.box_msg(p, t, msg)
        elif t == 'chat':
            text = str(msg.get('text', '')).strip()[:240]
            if not text:
                return
            if text.startswith('/'):
                self.command(p, text)
            elif p.rules and not p.rules.get('chat', True):
                p.send({'t': 'chat', 'from': '', 'text': 'Chat is turned off in this world.'})
            elif not self.mods.emit('chat', p.ref(), text):
                self.broadcast({'t': 'chat', 'from': p.name, 'text': text, 'color': p.color})
        elif t == 'mod':
            if isinstance(msg.get('mod'), str) and isinstance(msg.get('type'), str):
                self.world.actor = p.ref()
                self.world.unlocked = self.locks.free(p)
                self.locks.by = p if p.locking and not self.locks.may(p) else None
                try:
                    self.mods.deliver(msg['mod'], msg['type'], msg.get('data'), p.ref())
                finally:
                    self.world.actor = self.locks.by = None
                    self.world.unlocked = False
                self.dirty = True
        elif t == 'state':  # the player's own things (inventory, health, where they are), kept with the world
            if isinstance(msg.get('data'), dict) and len(json.dumps(msg['data'])) < 200_000:
                self.players_saved[p.key] = msg['data']
                self.dirty = True
        elif t == 'wild':
            self.wildlife.message(p, msg)
        elif t in ('drop', 'pick'):
            self.drops.message(p, msg)
        elif t == 'farm':
            self.farm.message(p, msg)
        elif t == 'pet':
            self.pets.message(p, msg)
        elif t == 'lock':
            self.locks.message(p, msg)
        elif t == 'hunt':
            self.hunting.message(p, msg)
        elif t == 'fire':
            self.fires.message(p, msg)
        elif t == 'admin' and (self.single or p.local):
            op, v = msg.get('op'), msg.get('value')
            if op == 'time' and isinstance(v, (int, float)):
                self.day_time = float(v) % 1
                self.clock()
            elif op == 'weather' and v in WEATHER_TIMES:
                self.set_weather(v, FORCES.get(msg.get('force')))
            elif op == 'season' and v in seasons.NAMES:
                self.set_season(v)
            elif op == 'mode' and v in ('survival', 'creative'):
                self.mode = v
                self.dirty = True
            elif op == 'settings' and isinstance(v, dict):
                self.world.settings.update(v)
                self.dirty = True
                self.clock()
            elif op == 'find':  # find a biome: answer with a place
                p.send({'t': 'found', 'id': msg.get('id'), 'at': self.find_biome(str(v), p.pos)})

    def command(self, p, text):
        cmd, *args = text[1:].split() or ['']
        arg = args[0] if args else ''
        reply = lambda s: p.send({'t': 'chat', 'from': '', 'text': s})
        allowed = None if not p.rules else set(p.rules.get('commands') or [])
        if (
            allowed is not None
            and cmd
            and cmd not in allowed
            and (cmd in ('who', 'time', 'weather', 'season', 'mode') or cmd in self.mods.commands)
        ):
            reply(f'/{cmd} is turned off in this world.')
            return
        if cmd == 'who':
            reply('Here: ' + ', '.join(q.name for q in self.players.values()))
        elif cmd == 'time' and arg in TIMES:
            self.day_time = TIMES[arg]
            self.clock()
            if p.id:
                self.system_chat(f'{p.name} set the time to {arg}')
        elif cmd == 'weather' and arg in WEATHER_TIMES:
            how = args[1] if len(args) > 1 and args[1] in FORCES else ''
            self.set_weather(arg, FORCES.get(how))
            if p.id:
                self.system_chat(f'{p.name} set the weather to {arg}{how and f" ({how})"}')
        elif cmd == 'season' and SEASON_WORDS.get(arg) and self.seasons.on:
            self.set_season(SEASON_WORDS[arg])
            if p.id:
                self.system_chat(f'{p.name} set the season to {SEASON_WORDS[arg]}')
        elif cmd == 'needs' and allowed is None:
            rate = needs_rate(arg)
            if self.books.course:
                reply('In a course, that is under Permissions on the world\'s page.')
            elif rate is None:
                reply('Try: /needs 1/2, /needs normal or /needs 2')
            else:
                self.world.settings['needs'] = rate
                self.clock()
                self.system_chat(
                    'Food, water and energy go down as usual now.'
                    if rate == 1
                    else f'Food, water and energy go down at {arg} of the usual speed now.'
                )
        elif cmd == 'say' and args and allowed is None:
            self.system_chat(text.split(None, 1)[1])  # staff only
        elif cmd in ('lock', 'unlock') and allowed is None:
            reply(self.locks.command(p, cmd, arg))
        elif cmd == 'give' and allowed is None:
            self.books.give(args, reply, p)
        elif self.mods.run_command(text, p.ref(), reply):
            self.dirty = True
        else:
            builtin = {
                'who': '/who',
                'time': '/time day|noon|sunset|night',
                'weather': '/weather ' + '|'.join(WEATHER_TIMES) + ' [' + '|'.join(FORCES) + ']',
                'season': '/season ' + '|'.join(seasons.NAMES),
                'mode': '/mode survival|creative',
            }
            if allowed is None:
                builtin['say'] = '/say MESSAGE'
                builtin['needs'] = '/needs 1/4|1/3|1/2|normal|1.5|2'
                builtin['lock'] = '/lock parts'
                builtin['unlock'] = '/unlock parts|all'
                builtin['give'] = '/give everyone|NAME BOOK or THING [HOW MANY]'
            ok = lambda n: (
                allowed is None or (n in allowed and not (n in self.mods.commands and self.mods.commands[n][4] is True))
            )
            shown = [v for k, v in builtin.items() if ok(k)]
            lines = ['Commands: ' + (', '.join(shown) if shown else 'none in this world')]
            lines += [f'/{n}: {c[1]}' for n, c in self.mods.commands.items() if ok(n)]
            reply('\n'.join(lines))

    def for_every_copy(self, text):
        """Whether a command changes the world, so that running it in a course's template runs it in every group's
        copy too.
        """
        cmd, *args = text[1:].split() or ['']
        if cmd == 'time':
            return bool(args) and args[0] in TIMES
        if cmd == 'weather':
            return bool(args) and args[0] in WEATHER_TIMES
        if cmd == 'season':
            return bool(args) and args[0] in SEASON_WORDS
        if cmd == 'say':
            return bool(args)
        if cmd == 'give':
            return len(args) > 1 and args[0].lower() in EVERYONE
        return self.mods.is_shared(cmd, args)

    def run_scheduled(self, text, pos=None):
        """Run a chat command the way staff would, for a scheduled change or a template command: no one typed it here.
        pos is where the staff member stood, for commands that act around them. Returns what it replied."""
        said = []
        p = Player(
            0,
            'Schedule',
            lambda m: said.append(m.get('text', '')) if isinstance(m, dict) and m.get('t') == 'chat' else None,
        )
        try:
            p.pos = tuple(pos or self.world.spawn_point())
        except Exception:
            pass
        self.command(p, text)
        self.dirty = True
        return said

    def find_biome(self, key, near):
        g = self.world.gen
        if key not in g.BI:
            return None
        x0, z0 = int(near[0]), int(near[2])
        for r in range(0, 4000, 16):
            n = max(1, r // 8)
            for k in range(n):
                a = k / n * math.pi * 2
                x, z = x0 + int(math.cos(a) * r), z0 + int(math.sin(a) * r)
                info = g.column_info(x, z)
                if g.keys[info[7]] == key:
                    return [x + 0.5, max(info[0], 40) + 2, z + 0.5]
        return None

    # ----- the world clock -----
    def tick(self):
        """20 times a second: chunks for players, block rules, time and weather, and sending changes."""
        if self.world is None:
            return
        w = self.world
        for p in self.players.values():
            p.set_budget = min(400, p.set_budget + 40)
        self._stream_chunks()
        self.mods.emit('tick', w.tick_count)
        w.tick()
        self.kitchen.tick()
        self.plates.tick()
        self.wildlife.tick()
        self.fires.tick()
        self.drops.tick()
        self.farm.tick()
        self.hunting.tick()
        self.larder.tick()
        if self.world.tick_count % 20 == 0:
            self.locks.tell()
        self.orchard.tick()
        self.veins.tick()
        self.forest.tick()
        for p in self.players.values():
            cx, cz = int(p.pos[0]) >> 4, int(p.pos[2]) >> 4
            w.random_ticks(cx, cz, KEEP_RADIUS)
        if w.settings.get('daylight', True):
            self.day_time = (self.day_time + TICK / (w.settings.get('dayLength') or DAY_LENGTH)) % 1
        self.seasons.tick(TICK)
        # it stays damp for a few minutes after rain, but not when it's snow that falls
        falls = self.weather in ('drizzle', 'rain', 'storm') and not self.is_cold() and self.seasons.name != 'winter'
        self.damp = DAMP if falls else max(0, self.damp - TICK)
        w.damp = self.damp > 0
        if w.settings.get('weather', True):
            self.weather_left -= TICK
            self.force_next -= TICK
            if self.force_next <= 0 and not self.force_kept:
                # it lets up, or gets worse
                self.force = min(1, max(0, self.force + random.uniform(-0.45, 0.45)))
                self.force_next = random.uniform(25, 70)
            if self.weather_left <= 0:
                n = self.seasons.weather(WEATHER_NEXT.get(self.weather, {'clear': 1}))
                self.set_weather(random.choices(list(n), list(n.values()))[0])
        if self.pending:
            self.broadcast({'t': 'blocks', 'list': self.pending})
            self.pending = []
        if w.tick_count % 2 == 0:
            moved = [p for p in self.players.values() if p.moved]
            if moved:
                self.broadcast({'t': 'poses', 'list': [self.pose(p) for p in moved]})
                for p in moved:
                    p.moved = False
        if w.tick_count % 40 == 0:
            self.clock()
        self.maps.tick()
        if w.tick_count % 200 == 0:
            self._unload_far()

    def _stream_chunks(self):
        """Send players the chunks they asked for, making new ones within a time budget."""
        t0 = time.perf_counter()

        def there(c):
            """Whether a piece can be used now. If not it's being made, or there's no time left this tick to make it."""
            if c in self.world.chunks:
                return True
            if time.perf_counter() - t0 > CHUNK_BUDGET:
                return False
            if self.maker and not self.world.gen.made(*c):
                self.maker.ask(self.world.gen, *c)
                return False
            return True

        for p in self.players.values():
            sent = 0
            for c in p.wanted[:24]:
                if not there(c):
                    continue
                p.wanted.remove(c)
                ch = self.world.chunk(*c)
                p.send(encode_chunk(self.world, ch))
                p.sent.add(c)
                sent += 1
        # chunks right around each player stay loaded so rules (water, growth) run there
        for p in self.players.values():
            cx, cz = int(p.pos[0]) >> 4, int(p.pos[2]) >> 4
            for dz in range(-KEEP_RADIUS, KEEP_RADIUS + 1):
                for dx in range(-KEEP_RADIUS, KEEP_RADIUS + 1):
                    if there((cx + dx, cz + dz)):
                        self.world.chunk(cx + dx, cz + dz)

    def _unload_far(self):
        near = [(int(p.pos[0]) >> 4, int(p.pos[2]) >> 4) for p in self.players.values()]
        for k in list(self.world.chunks):
            if not any(abs(k[0] - cx) <= 12 and abs(k[1] - cz) <= 12 for cx, cz in near):
                del self.world.chunks[k]

    def is_cold(self):
        """Whether it's snow that falls, wherever you are: a mod with temperatures of its own says so (room.cold)."""
        return bool(self.cold and self.cold())

    def set_season(self, name):
        self.seasons.go_to(name)
        self.dirty = True
        self.clock()

    def set_weather(self, w, force=None):
        """force: how hard, 0 to 1, and it stays so. None: any, and it changes as it goes on."""
        self.weather = w
        self.force_kept = force is not None
        self.force = random.random() if force is None else force
        self.force_next = random.uniform(25, 70)
        a, b = WEATHER_TIMES[w]
        self.weather_left = a + random.random() * (b - a)
        self.clock()

    def clock(self):
        self.broadcast(
            {
                't': 'clock',
                'tick': self.world.tick_count,
                'dayTime': self.day_time,
                'weather': self.weather,
                'force': round(self.force, 2),
                'cold': self.is_cold(),
                'year': self.seasons.now,
                'settings': self.settings_now(),
            }
        )

    def write_sign(self, x, y, z, text):
        lines = [' '.join(l.split()) for l in str(text or '').replace('\r', '').split('\n')][:6]
        text = '\n'.join(lines).strip()[:120]
        key = f'{x},{y},{z}'
        if text:
            self.world.signs[key] = text
        else:
            self.world.signs.pop(key, None)
        self.dirty = True
        self.broadcast({'t': 'sign', 'at': [x, y, z], 'text': text})

    # ----- chests, barrels and shelves: what they hold is kept with the world -----
    def box_msg(self, p, t, msg):
        try:
            x, y, z = (int(v) for v in msg.get('at'))
        except (TypeError, ValueError):
            return
        w, key = self.world, f'{x},{y},{z}'
        size = self.holds.get((x, y, z))
        if not size:
            if not 0 <= y < HEIGHT:
                return
            w.chunk(x >> 4, z >> 4)
            size = self.registry.blocks[w.get_block(x, y, z)].extra.get('container')
        if not size:
            return
        if t == 'boxTurn':
            self.kitchen.turn(p, (x, y, z))
            return
        if t == 'boxSet':
            got = msg.get('slots')
            if not isinstance(got, list) or len(got) > size:
                return
            slots = []
            for s in got:
                ok = (
                    isinstance(s, dict)
                    and s.get('item') in self.registry.items
                    and isinstance(s.get('count'), int)
                    and 0 < s['count'] <= 999
                )
                slots.append(
                    {
                        'item': s['item'],
                        'count': s['count'],
                        **{k: s[k] for k in ('dur', 'age', 'out') if isinstance(s.get(k), (int, float))},
                        **{k: s[k][:80] for k in ('book', 'title') if isinstance(s.get(k), str)},
                    }
                    if ok
                    else None
                )
            w.boxes[key] = slots + [None] * (size - len(slots))
            self.dirty = True
            self.broadcast({'t': 'box', 'at': [x, y, z], 'slots': w.boxes[key]}, except_=p)
            self.shown((x, y, z))
            self.kitchen.changed((x, y, z))
            self.larder.changed((x, y, z))
            self.mods.emit('box_change', {'x': x, 'y': y, 'z': z, 'player': p.ref()})
        elif t == 'boxShut':
            self.look_in(p, None)
        else:
            if key not in w.boxes and w.block_name(x, y, z) == 'old_chest':
                w.boxes[key] = ruins.loot(self, (x, y, z))
                self.dirty = True
            self.look_in(p, (x, y, z))
            self.kitchen.changed((x, y, z))
            self.larder.changed((x, y, z))
            self.mods.emit('box_open', {'x': x, 'y': y, 'z': z, 'player': p.ref()})
            p.send(
                {
                    't': 'box',
                    'at': [x, y, z],
                    'slots': w.boxes.get(key) or [None] * size,
                    'note': self.box_notes.get((x, y, z)),
                }
            )

    def look_in(self, p, at):
        """Somebody opens a box, or (None) closes the one they had open. A chest's lid is up for everybody while
        anybody's looking in it.
        """
        was, p.box = p.box, at
        for a in {was, at} - {None}:
            if (self.registry.blocks[self.world.get_block(*a)].extra.get('model') or {}).get('lid'):
                self.broadcast({'t': 'lid', 'at': list(a), 'open': any(q.box == a for q in self.players.values())})

    def shown(self, at):
        """What's in a shelf or on a counter can be seen by everybody."""
        # (it may not have been needed yet: books are put on the shelves as the first player comes in)
        self.world.chunk(at[0] >> 4, at[2] >> 4)
        if self.registry.blocks[self.world.get_block(*at)].extra.get('shows'):
            self.broadcast(
                {'t': 'shown', 'at': list(at), 'has': self.glimpse(self.world.boxes[','.join(map(str, at))])}
            )

    def spill(self, at, slots):
        """Things fall out of a block that's gone."""
        for s in slots:
            self.drops.put(s['item'], s['count'], (at[0] + 0.5, at[1] + 0.4, at[2] + 0.5), keep=s)

    @staticmethod
    def glimpse(slots):
        return [[s['item'], s['count']] if s else 0 for s in slots]

    def set_box(self, at, slots=None, note=None):
        """A mod changes what's in a box, or what its window says under the slots."""
        at = tuple(at)
        msg = {'t': 'box', 'at': list(at)}
        if slots is not None:
            self.world.boxes[','.join(map(str, at))] = slots
            self.dirty = True
            msg['slots'] = slots
            self.shown(at)
        if note is not None:
            if self.box_notes.get(at) == note and slots is None:
                return
            self.box_notes[at] = note
            msg['note'] = note
        for p in self.players.values():
            if p.box == at:
                p.send(msg)

    # ----- sending -----
    def _on_block(self, x, y, z, old, new, meta, cause):
        reg = self.registry
        if (
            self.world.jobs
            and reg.blocks[old].extra.get('cooker')
            and reg.blocks[new].extra.get('cooker') != reg.blocks[old].extra['cooker']
        ):
            self.world.jobs.pop(f'{x},{y},{z}', None)
        if 'campfire' in reg.blocks[old].name or 'campfire' in reg.blocks[new].name:
            self.fires.changed(x, y, z, reg.blocks[old].name, reg.blocks[new].name)
        self.veins.changed(x, y, z, reg.blocks[old].name, reg.blocks[new].name)
        self.forest.changed(x, y, z, reg.blocks[old].name, reg.blocks[new].name, meta)
        self.farm.changed(x, y, z, reg.blocks[old].name, reg.blocks[new].name, cause)
        self.hunting.changed(x, y, z, reg.blocks[old].name, reg.blocks[new].name)
        self.locks.placed(x, y, z, old, new)
        self.orchard.changed(x, y, z, reg.blocks[old].name, reg.blocks[new].name)
        self.pending.append([x, y, z, reg.blocks[new].name, meta])
        self.dirty = True
        if self.mods.events.get('block_change'):
            self.mods.emit(
                'block_change',
                {
                    'x': x,
                    'y': y,
                    'z': z,
                    'from': reg.blocks[old].name,
                    'to': reg.blocks[new].name,
                    'meta': meta,
                    'cause': cause,
                    'player': self.world.actor,
                },
            )

    def _on_conduit(self, at, v):
        self.dirty = True
        self.broadcast({'t': 'conduit', 'at': list(at), 'v': self.world.conduit_json(v) if v else None})
        self.mods.emit('conduit_change', {'x': at[0], 'y': at[1], 'z': at[2]})

    def light_conduits(self, lit):
        """Which of the conduits that show carry a 1 now."""
        lit = set(lit)
        on, off = lit - self.world.lit, self.world.lit - lit
        if on or off:
            self.world.lit = lit
            self.broadcast({'t': 'lit', 'on': [list(a) for a in on], 'off': [list(a) for a in off]})

    def new_item(self, name, **o):
        """Add an item to a world that's already open (a chip that was just designed), for everyone in it."""
        if name in self.registry.items:
            return
        self.broadcast({'t': 'items', 'items': [self.registry.define_item(name, **o)]})

    def broadcast(self, msg, except_=None):
        for p in self.players.values():
            if p is not except_:
                p.send(msg)

    def system_chat(self, text, to=None):
        m = {'t': 'chat', 'from': '', 'text': text}
        if to is None:
            self.broadcast(m)
        elif to in self.players:
            self.players[to].send(m)

    def sound(self, kind, x, y, z, far=24):
        """Something to hear at a place, for whoever is near enough (the kinds are in web/js/doings.js)."""
        for p in self.players.values():
            if abs(p.pos[0] - x) + abs(p.pos[2] - z) < far:
                p.send({'t': 'sound', 'kind': kind, 'at': [x, y, z]})

    def send_mod(self, mod, type, data, to=None):
        m = {'t': 'mod', 'mod': mod, 'type': type, 'data': data}
        if to is None:
            self.broadcast(m)
        elif to in self.players:
            self.players[to].send(m)

    def log_error(self, msg):
        self.log('[error]', msg)
