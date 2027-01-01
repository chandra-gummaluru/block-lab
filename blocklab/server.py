"""The BlockLab server: serves the game to browsers and runs the world.

    python -m blocklab                  play alone (this computer only), worlds in ./worlds
    python -m blocklab --host           host a shared world that others on your network can join
    python -m blocklab --course DIR     run a course's server: staff and students sign in, each group plays in its
                                        own copy of each world (see docs/COURSE.md)
    python -m blocklab --help           all the options

Playing alone, the browser picks, creates and deletes worlds. Hosting, the world is fixed (--world) and
everyone who opens the address joins it.
"""

import asyncio
import hashlib
import json
import re
from pathlib import Path

from aiohttp import web, WSMsgType

from .room import Room, PROTOCOL_VERSION, TICK, encode_chunk
from .registry import Registry
from .world import Chunk
from .worldgen import ChunkMaker, Generator
from . import books, mods
from .mods import ModError, tutorial_parts
from .land import LANDS
from .course import CourseError, BUILTIN_COMMANDS, same_section
import base64
import shutil
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / 'web'


def page_version(*folders):
    """A fingerprint of everything a browser runs. A page that was open before an update has another one, and loads
    itself again.
    """
    h = hashlib.sha256()
    for f in sorted(
        p
        for d in map(Path, folders)
        for p in [*d.glob('index.html'), *d.glob('style.css'), *d.glob('js/*.js'), *d.glob('*/client.js')]
    ):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:16]


WORLD_NAME_RE = re.compile(r'^[\w -]{1,40}$')


class Server:
    def __init__(
        self,
        *,
        single,
        world,
        worlds_dir,
        mods_dir,
        mod_ids=None,
        seed=None,
        mode='survival',
        motd='',
        log=print,
        open_url=None,
        course=None,
    ):
        self.single, self.open_url = single, open_url
        self.course, self.mods_dir, self.mod_ids = course, mods_dir, mod_ids
        self.rooms = {}  # course: (world id, group) -> Room, loaded while someone is in it
        self.room = Room(worlds_dir, mods_dir, single=single, motd=motd, mod_ids=mod_ids, log=log)
        self.maker = self.room.maker = ChunkMaker()
        self.log = log
        self.create = {'seed': seed, 'mode': mode}
        # the title screen's backdrop: a fixed world, with nothing from mods but rowing boats, for the tutorial
        self.preview_reg = tutorial_parts(Registry.load())
        self.preview_gen = Generator(self.preview_reg, 2024, geology=True, trees='natural')
        self.preview_cache = {}
        if course:
            for w in course.worlds():
                course.settle_books(w['id'], self.room.mods_on_disk())
            single = self.single = False
        elif not single:  # hosting: the world is open from the start
            exists = self.room.world_file(world).exists()
            self.room.open(world, create=None if exists else self.create)

    # ----- web -----
    @staticmethod
    async def _no_stale_files(request, response):
        # Browsers must check for a newer copy of every game file (cheap: unchanged files answer 304). Without this a
        # browser can mix a new page with old cached scripts after an update, and the game fails to start.
        if request.path.endswith(('/', '.js', '.html', '.css', '.json', '.woff2')):
            # "private" keeps Cloudflare from storing them: for files it stores, it tells browsers to keep them for 4
            # hours
            response.headers['Cache-Control'] = 'private, no-cache'

    def app(self, prefix=''):
        """The web app. With a prefix such as '/f26/csc258' everything is served under that path, so several courses can
        share one site (the proxy in front passes the path through unchanged)."""
        prefix = '/' + prefix.strip('/') if prefix.strip('/') else ''
        app = web.Application(client_max_size=64 * 1024 * 1024)
        app.router.add_get('/ws', self.ws)
        app.router.add_get('/status', self.status)
        app.router.add_get('/favicon.ico', lambda r: web.Response(status=204))
        app.router.add_get('/mods/{id}/client.js', self.mod_client)
        app.router.add_get('/mods/{id}/assets/{file}', self.mod_asset)
        self.version = page_version(WEB, self.mods_dir)
        page = lambda: (
            (WEB / 'index.html')
            .read_text(encoding='utf-8')
            .replace('<head>', f'<head>\n<meta name="blocklab-version" content="{self.version}">', 1)
        )
        app.router.add_get(
            '/', lambda r: web.Response(text=page(), content_type='text/html', headers={'Cache-Control': 'no-cache'})
        )
        app.router.add_static('/', WEB, show_index=False, append_version=False)
        app.on_response_prepare.append(self._no_stale_files)
        app.on_startup.append(self._start)
        app.on_shutdown.append(self._stop)
        if not prefix:
            return app
        root = web.Application(client_max_size=64 * 1024 * 1024)

        async def to_slash(request):
            raise web.HTTPFound(prefix + '/' + (f'?{request.query_string}' if request.query_string else ''))

        root.router.add_get(prefix, to_slash)
        root.add_subapp(prefix, app)
        return root

    async def status(self, request):
        if self.course:
            return web.json_response(
                {
                    'course': self.course.name,
                    'protocol': PROTOCOL_VERSION,
                    'rooms': [{'world': w, 'group': g, 'players': len(r.players)} for (w, g), r in self.rooms.items()],
                }
            )
        r = self.room
        return web.json_response(
            {
                'world': r.name,
                'players': [p.name for p in r.players.values()],
                'single': self.single,
                'tick': r.world.tick_count if r.world else None,
                'protocol': PROTOCOL_VERSION,
            }
        )

    async def mod_client(self, request):
        mod_id = request.match_info['id']
        found = self.room.available_mods.get(mod_id) or self.room.mods_on_disk().get(mod_id)
        if not found or not (found[0] / 'client.js').is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(
            found[0] / 'client.js', headers={'Content-Type': 'text/javascript', 'Cache-Control': 'private, no-cache'}
        )

    async def mod_asset(self, request):
        """A file from a mod's assets/ folder (pictures for books and panels). Only plain file names, only that
        folder.
        """
        mod_id, name = request.match_info['id'], request.match_info['file']
        if not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,80}', name) or '..' in name:
            raise web.HTTPNotFound()
        found = self.room.available_mods.get(mod_id) or self.room.mods_on_disk().get(mod_id)
        f = found and found[0] / 'assets' / name
        if not f or not f.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(f, headers={'Cache-Control': 'max-age=3600'})

    # ----- one WebSocket per browser -----
    async def ws(self, request):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=32 * 1024 * 1024)
        await ws.prepare(request)
        outbox = asyncio.Queue()
        outbox.put_nowait(json.dumps({'t': 'version', 'version': self.version}))

        def send(msg):
            outbox.put_nowait(msg if isinstance(msg, (bytes, str)) else json.dumps(msg, separators=(',', ':')))

        async def writer():
            while True:
                m = await outbox.get()
                if m is None:
                    return
                try:
                    if isinstance(m, bytes):
                        await ws.send_bytes(m)
                    else:
                        await ws.send_str(m)
                except (ConnectionResetError, RuntimeError):
                    return

        wtask = asyncio.create_task(writer())
        player = None
        local = request.remote in ('127.0.0.1', '::1')
        conn = {}  # course: who this browser is signed in as, and where they are
        # the country behind the title screen: chunks still to send, and the task that sends them
        behind, making = [], []
        try:
            async for raw in ws:
                if raw.type != WSMsgType.TEXT:
                    continue
                try:
                    msg = json.loads(raw.data)
                except ValueError:
                    continue
                if not isinstance(msg, dict):
                    continue
                t = msg.get('t')
                if t == 'preview':
                    behind.extend(msg['want'][:64] if isinstance(msg.get('want'), list) else [])
                    del behind[:-1200]
                    if not making or making[-1].done():
                        making.append(asyncio.create_task(self.send_previews(behind, send)))
                    continue
                if t == 'guide?':
                    send(books.guide_alone())
                    continue
                # they're leaving the title screen
                if t in ('join', 'open', 'create', 'import'):
                    behind.clear()
                if self.course:
                    if t == 'hello' and msg.get('version') != PROTOCOL_VERSION:
                        send(
                            {
                                't': 'error',
                                'message': f'The server speaks version {PROTOCOL_VERSION} and this page {msg.get("version")}. Reload the page.',
                            }
                        )
                        break
                    conn.setdefault('send', send)
                    conn.setdefault('local', local)
                    try:
                        self.course_message(conn, msg)
                    except CourseError as e:
                        send({'t': 'error', 'message': str(e), 'keep': True})
                    except Exception as e:
                        self.log('[error] course', t, repr(e))
                        send({'t': 'error', 'message': 'Something went wrong on the server.', 'keep': True})
                    continue
                if t == 'hello':
                    if msg.get('version') != PROTOCOL_VERSION:
                        send(
                            {
                                't': 'error',
                                'message': f'The server speaks version {PROTOCOL_VERSION} and this page {msg.get("version")}. Reload the page.',
                            }
                        )
                        break
                    if self.single and not local:
                        send(
                            {
                                't': 'error',
                                'message': 'This BlockLab is playing alone. Ask the host to start it with --host.',
                            }
                        )
                        break
                    send(self.lobby())
                    if self.single and player is None:
                        player = self.room.join('You', send, local, welcome=False)
                    continue
                if player is None:  # hosting: joining the shared world
                    if t == 'join':
                        player = self.room.join(msg.get('name', ''), send, local)
                    continue
                if t == 'leave' and not self.single:
                    self.room.leave(player)
                    player = None
                    send(self.lobby())
                    continue
                if self.single and msg.get('t') in (
                    'worlds',
                    'crafts',
                    'create',
                    'open',
                    'delete',
                    'import',
                    'export',
                    'close',
                ):
                    self.lobby_message(msg, send)
                else:
                    try:
                        self.room.handle(player, msg)
                    except Exception as e:
                        self.log('[error] handling', msg.get('t'), repr(e))
        finally:
            behind.clear()
            if player:
                self.room.leave(player)
            if conn.get('player'):
                conn['room'].leave(conn['player'])
            outbox.put_nowait(None)
            await wtask
        return ws

    # ----- playing alone: choosing worlds -----
    def lobby(self):
        """What the title screen shows: playing alone, your worlds and the mods for new ones; hosting, the shared
        world.
        """
        found = self.room.mods_on_disk()
        m = {
            't': 'lobby',
            'single': self.single,
            'registry': self.preview_reg.to_client(),
            'mods': [
                {
                    'id': k,
                    'name': m['name'],
                    'version': m['version'],
                    'description': m.get('description', ''),
                    'example': bool(m.get('example')),
                }
                for k, (_, m) in found.items()
                if not m.get('builtin')
            ],
        }
        if self.single:
            m['worlds'] = self.room.list_worlds()
        else:
            m.update(
                {
                    'world': self.room.name,
                    'motd': self.room.motd,
                    'players': [p.name for p in self.room.players.values()],
                }
            )
        return m

    async def send_previews(self, behind, send):
        """Send these, nearest first, made on a thread of their own, so that nobody who's playing waits for them."""
        while behind:
            await self.send_preview(behind.pop(0), send)

    async def send_preview(self, c, send):
        """One chunk of the country behind the title screen, which the tutorial is in too."""
        try:
            cx, cz = int(c[0]), int(c[1])
        except (TypeError, ValueError, IndexError, KeyError):
            return
        if (cx, cz) not in self.preview_cache:
            if len(self.preview_cache) > 1500:
                self.preview_cache.clear()
            ch = Chunk(cx, cz, *await asyncio.to_thread(self.preview_gen.generate, cx, cz))
            ch.refresh_tops()
            self.preview_cache[(cx, cz)] = b'P' + encode_chunk(None, ch)[1:]
        send(self.preview_cache[(cx, cz)])

    def lobby_message(self, msg, send):
        t, r = msg['t'], self.room
        try:
            if t == 'worlds':
                send(self.lobby())
                return
            if t == 'crafts':
                send(self.crafts())
                return
            name = str(msg.get('name') or '').strip()
            if t == 'create':
                if not name:
                    n = 1
                    while r.world_file(f'World {n}').exists():
                        n += 1
                    name = f'World {n}'
                if not WORLD_NAME_RE.match(name):
                    raise ValueError('World names use letters, digits, spaces, - and _')
                r.open(
                    name,
                    create={
                        'seed': msg.get('seed'),
                        'mode': msg.get('mode', 'survival'),
                        'settings': msg.get('settings'),
                        'mods': msg.get('mods'),
                    },
                )
            elif t == 'open':
                if not r.world_file(name).exists():
                    raise ValueError(f'No world called "{name}"')
                r.open(name)
            elif t == 'import':
                data = msg.get('data')
                if not isinstance(data, dict) or data.get('format') != 'blocklab-world':
                    raise ValueError('That is not a BlockLab world file')
                if not name or not WORLD_NAME_RE.match(name):
                    name = 'Imported world'
                base, n = name, 2
                while r.world_file(name).exists():
                    name, n = f'{base} {n}', n + 1
                r.worlds_dir.mkdir(parents=True, exist_ok=True)
                r.world_file(name).write_text(json.dumps(data), encoding='utf-8')
                r.open(name)
            elif t == 'export':
                if r.world:
                    r.save()
                    send({'t': 'worldFile', 'name': r.name, 'data': r.to_json()})
                return
            elif t == 'close':
                r.close()
                send(self.lobby())
                return
            elif t == 'delete':
                if name == r.name:
                    r.close()
                f = r.world_file(name)
                if f.exists():
                    f.unlink()
                send(self.lobby())
        except (ValueError, ModError) as e:
            send({'t': 'error', 'message': str(e), 'keep': True})

    # ----- a course: signing in, the lobby, and each group's copy of each world -----
    def course_lobby(self, conn):
        c, s = self.course, conn.get('session')
        found = self.room.mods_on_disk()
        m = {
            't': 'lobby',
            'single': False,
            'registry': self.preview_reg.to_client(),
            'course': {'name': c.name, 'user': None},
            'mods': [
                {
                    'id': k,
                    'name': mm['name'],
                    'version': mm['version'],
                    'description': mm.get('description', ''),
                    'example': bool(mm.get('example')),
                }
                for k, (_, mm) in found.items()
                if not mm.get('builtin')
            ],
        }
        if not s:
            return m
        m['course']['user'] = {'email': s['email'], 'name': s['name'], 'role': s['role']}
        online = {}
        for (w, g), r in self.rooms.items():
            online.setdefault(w, {})[g] = len(r.players)
        worlds = []
        for w in c.worlds():
            if w.get('hidden') and s['role'] == 'student':
                continue
            if s['role'] == 'student':
                group = c.groups(w['id']).get(s['email'])
                mine = w.get('by') == s['email']
                # (what other students made for themselves is theirs)
                if w.get('by') and not mine and not group:
                    continue
                section = c.sections(w['id']).get(group, '')
                acc = c.access(w['id'], section=section)
                worlds.append(
                    {
                        'id': w['id'],
                        'title': w.get('title', w['id']),
                        'group': group,
                        'section': section,
                        'open': acc['open'],
                        'when': acc['text'],
                        **({'mine': True, 'groups': [{'id': g['id'], 'members': g['members']} for g in c.group_list(w['id'])]} if mine else {}),
                    }
                )
            else:
                gl = c.group_list(w['id'])
                worlds.append(
                    {
                        'id': w['id'],
                        'title': w.get('title', w['id']),
                        'hidden': bool(w.get('hidden')),
                        'by': c.student_name(w['by']) if w.get('by') else None,
                        'groups': len(gl),
                        'started': sum(g['started'] for g in gl),
                        'online': sum(online.get(w['id'], {}).values()),
                        'rules': c.rules(w['id']),
                        'uncraftable': c.world_uncraftable(w['id']),
                        'needs': c.world_needs(w['id']),
                        'schedule': c.schedule_text(w['id']),
                        'when': c.access(w['id'])['text'],
                        'timezone': c.tz_name(w['id']),
                        'mods': c.world_mods(w['id']),
                        'land': c.world_land(w['id']),
                        'made': c.template_made(w['id']),
                        'sections': sorted({g['section'] for g in gl if g['section']}),
                        'noSection': sum(not g['section'] for g in gl),
                        'events': w.get('events') or [],
                        'books': c.book_list(w['id'], found),
                    }
                )
        m['course']['worlds'] = worlds
        allowed = c.student_settings()
        m['course']['tutorial'] = s['role'] != 'student' or allowed['tutorial']
        if s['role'] == 'student':
            m['course']['can'] = {k: allowed[k] for k in ('worlds', 'groups')}
        else:
            m['course']['students'] = allowed
            m['course']['sections'] = c.course_sections()
            m['course']['commands'] = [
                {'name': k, 'help': v} for k, v in BUILTIN_COMMANDS.items()
            ] + self.mod_commands()
        if s['role'] == 'owner':
            m['course']['staff'] = c.staff_list()
            m['course']['email'] = c.email_settings()
            m['course']['timezone'] = c.tz_name()
        return m

    def student_message(self, conn, s, msg):
        """What a student can do besides play, if the course lets them: make worlds of their own, and say who's in those."""
        c, t, me = self.course, msg['t'], s['email']
        send = conn['send']
        wid = str(msg.get('world', ''))
        if t == 'worldCreate':
            c.may_make_world(me)
            title = ' '.join(str(msg.get('title', '')).split())[:60]
            if not title:
                raise CourseError('Give the world a name.')
            land = (msg.get('settings') or {}).get('worldType') if isinstance(msg.get('settings'), dict) else None
            wid = self.make_world(
                title,
                {
                    'mode': 'creative' if msg.get('mode') == 'creative' else 'survival',
                    'settings': {'worldType': land if land in ('normal', 'flat', 'empty') else 'normal'},
                },
                by=me,
                hidden=False,
            )
            c.set_group(wid, me, 'g01')
            note = f'Made "{title}".'
        elif t == 'worldDelete':
            title = c.own_world(wid, me).get('title', wid)
            open_ = [(k, r) for k, r in self.rooms.items() if k[0] == wid]
            if any(r.players for _, r in open_):
                raise CourseError('Someone is playing in that world right now.')
            for k, r in open_:
                r.close()
                self.rooms.pop(k)
            c.delete_world(wid)
            note = f'Deleted "{title}".'
        elif t == 'groupSet':
            email = str(msg.get('email', '')).strip()
            group = str(msg.get('group', '')).strip()
            c.own_group(wid, me, email, group)
            note = f'{email} is in group {group}.'
        elif t == 'groupRemove':
            c.own_world(wid, me)
            if not c.student_settings()['groups']:
                raise CourseError('Only course staff can do that.')
            if str(msg.get('email', '')).strip().lower() == me:
                raise CourseError('You made this world, so you stay in it.')
            c.remove_from_groups(wid, msg.get('email', ''))
            note = f'Took {msg.get("email")} out of it.'
        else:
            raise CourseError('Only course staff can do that.')
        self.log(f'[course] {me} (student): {note}')
        send({'t': 'notice', 'message': note})
        send(self.course_lobby(conn))

    def make_world(self, title, msg, **extra):
        """A new world of the course, from a world file (msg['data']) or made from its settings. extra: more to keep in
        its world.json. Returns its id.
        """
        c = self.course
        wid = c.new_world_id(title)
        wd = c.world_dir(wid)
        data = msg.get('data')
        # the browser's, to start with
        try:
            zone = c.clean_tz(msg.get('timezone'))
        except CourseError:
            zone = None
        if c.cfg.get('timezone') or not zone:
            zone = c.tz_name()
        if data is not None:  # from a world file
            if not isinstance(data, dict) or data.get('format') != 'blocklab-world':
                raise CourseError('That is not a BlockLab world file.')
            wd.mkdir(parents=True, exist_ok=True)
            (wd / 'template.json').write_text(json.dumps(data), encoding='utf-8')
        else:
            r = Room(wd, self.mods_dir, mod_ids=self.mod_ids, log=self.log)
            r.open(
                'template',
                create={
                    'seed': msg.get('seed'),
                    'mode': msg.get('mode', 'survival'),
                    'settings': msg.get('settings'),
                    'mods': msg.get('mods'),
                },
            )
            # note its mods' commands
            self.rooms[('__new__', '')] = r
            self.mod_commands()
            self.rooms.pop(('__new__', ''))
            r.close()
        c.save_world(
            wid,
            {
                'title': title,
                'hidden': True,
                'created': time.time(),
                'timezone': zone,
                'rules': {
                    'mode': msg.get('mode', 'survival') if msg.get('mode') in ('creative', 'survival') else None
                },
                **extra,
            },
        )
        return wid

    def mod_commands(self):
        """Chat commands that mods add and students can be allowed to use, each with its mod (for the permissions
        form).
        """
        # remembered once any world with the mod has been loaded
        known = self.__dict__.setdefault('known_commands', {})
        made = self.__dict__.setdefault('known_crafts', {})

        def note(r):
            for n, cm in (getattr(getattr(r, 'mods', None), 'commands', None) or {}).items():
                known.setdefault(n, (cm[0], cm[1], cm[4]))
            if r.world is not None:
                reg = r.registry
                for out in {rec['out'][0] for rec in reg.recipes} - made.keys():
                    if out in reg.items and reg.items[out].get('listed', True):
                        made[out] = reg.items[out].get('display', out).split(' (')[0]

        for r in [self.room, *self.rooms.values()]:
            note(r)
        found = self.room.mods_on_disk()
        # no world with these mods has been open since the server started: ask the mods themselves
        missing = [m for m in found if m not in self.__dict__.setdefault('asked_mods', set())]
        self.asked_mods.update(missing)
        extra = [m for m in missing if not found[m][1].get('builtin')]
        for m in extra or missing[:1]:
            try:
                with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
                    r = Room(Path(d), self.mods_dir, log=lambda *a: None)
                    settings = {'worldType': 'empty', 'story': mods.STORY}
                    r.open('ask', create={'seed': 1, 'settings': settings, 'mods': [m] if m in extra else []})
                    note(r)
                    r.world = None
            except Exception as e:
                self.log(f'[mods] could not list the commands of {m}: {e!r}')
        return [
            {'name': n, 'help': re.sub(r'\s*Staff: .*$', '', h, flags=re.S), 'mod': None if m in mods.ORDER else m}
            for n, (m, h, staff) in sorted(known.items())
            if n not in BUILTIN_COMMANDS and staff is not True
        ]

    def crafts(self):
        """Everything there's a recipe for, by name: to choose what can't be made in a world."""
        self.mod_commands()
        # the title screen's registry has none of the mods' things, and staff choose by their pictures
        all_ = sorted(k for k, m in self.room.mods_on_disk().items() if not m[1].get('builtin'))
        if getattr(self, 'craft_reg', (None,))[0] != all_:
            reg = None
            for some in (all_, []):
                try:
                    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
                        r = Room(Path(d), self.mods_dir, log=lambda *a: None)
                        settings = {'worldType': 'empty', 'story': mods.STORY}
                        r.open('ask', create={'seed': 1, 'settings': settings, 'mods': some})
                        reg, r.world = r.registry.to_client(), None
                    break
                except Exception as e:
                    self.log(f'[mods] could not show what {some} add: {e!r}')
            self.craft_reg = (all_, reg)
        return {
            't': 'crafts',
            'items': sorted(self.known_crafts.items(), key=lambda x: x[1]),
            'registry': self.craft_reg[1],
        }

    def kick(self, r, p, message):
        """Send a student back to the title screen (their group's copy stays saved)."""
        conn = getattr(p, 'conn', None)
        r.leave(p)
        if not r.players:
            r.idle_since = time.time()
        if conn and conn.get('player') is p:
            conn['player'] = conn['room'] = None
            conn['send']({'t': 'kicked', 'message': message})
            conn['send'](self.course_lobby(conn))

    def push_rules(self, wid, rules):
        """A world's rules changed: every loaded copy, and the students playing in it, get them now."""
        for (rw, g), r in self.rooms.items():
            if rw != wid:
                continue
            if (r.uncraftable_here, r.needs_here) != (rules['uncraftable'], rules['needs']):
                r.uncraftable_here, r.needs_here = rules['uncraftable'], rules['needs']
                if r.world is not None:
                    r.clock()
            for p in r.players.values():
                if p.rules is None:
                    continue
                p.rules = rules
                p.send({'t': 'rules', 'rules': rules, 'mode': rules.get('mode') or r.mode})

    def books_changed(self, wid):
        """A world's books changed: whoever is reading sees it as it is now."""
        for (rw, g), r in self.rooms.items():
            if rw == wid and r.world is not None:
                r.broadcast({'t': 'bookChanged'})

    def with_books(self, r, wid, group):
        """What a copy has to know about its course: its books, and what can't be made."""
        c = self.course
        r.books.own, r.books.edits = c.own_books(wid), c.book_edits(wid)
        r.books.course, r.books.settings = True, lambda: c.book_settings(wid)
        rules = c.rules(wid)
        r.uncraftable_here, r.needs_here = rules['uncraftable'], rules['needs']
        r.group = group
        return r

    def rekey_rooms(self, wid, carried):
        """Copies that are open stay open under their new group's name, so nobody opens the same copy twice."""
        for og, ng in carried.items():
            r = self.rooms.pop((wid, og), None)
            if r is not None:
                self.rooms[(wid, ng)] = r
                r.group = ng

    def run_events(self, now=None):
        """Make the scheduled changes whose time has come. Opening and closing happen once, for the whole
        world; commands run in every loaded copy now, and in the others when they're next loaded."""
        c = self.course
        now = time.time() if now is None else now
        for w in c.worlds():
            wid = w['id']
            try:
                due = c.due_events(wid, now)
            except Exception as e:
                self.log(f'[error] events of {wid}: {e!r}')
                continue
            for ev in due:
                if ev.get('done'):
                    continue
                if ev['action'] in ('open', 'close'):
                    w2 = c.world(wid)
                    w2['hidden'] = ev['action'] == 'close'
                    c.save_world(wid, w2)
                    self.log(
                        f'[course] {wid}: {"opened to" if ev["action"] == "open" else "closed to"} students, as scheduled for {ev["at"]}'
                    )
                elif ev['action'] == 'groups':
                    self.rekey_rooms(wid, c.switch_groups(wid, ev['groups'], ev.get('sections')))
                    self.log(f'[course] {wid}: switched to the teams for {ev.get("label") or ev["at"]}, as scheduled')
                c.mark_done(wid, ev['id'], now)
            for (rw, g), r in list(self.rooms.items()):
                if rw == wid:
                    self.room_events(wid, r, due, now)

    def room_events(self, wid, r, due=None, now=None):
        """Run the scheduled commands, and the commands staff ran in the template, that this copy hasn't had yet,
        oldest first.
        """
        if r.world is None:
            return
        c = self.course
        now = time.time() if now is None else now
        if due is None:
            due = c.due_events(wid, now)
        mine = c.sections(wid).get(r.group) if r.group else None
        todo = [
            (c.event_time(wid, ev), ev['id'], ev['commands'], None, f'the commands scheduled for {ev["at"]}')
            for ev in due
            if ev['action'] == 'commands' and (not ev.get('section') or mine and same_section(mine, ev['section']))
        ]
        todo += [
            (tc['at'], tc['id'], [tc['command']], tc['pos'], f'{tc["command"]}, from the template')
            for tc in c.template_commands(wid)
        ]
        for at, eid, cmds, pos, what in sorted(todo, key=lambda x: x[:2]):
            if eid in r.events_done:
                continue
            r.events_done.append(eid)
            stale = now - at > 1800
            for cmd in cmds:
                # an announcement half an hour late is no use
                if stale and cmd.split()[0] == '/say':
                    continue
                try:
                    r.run_scheduled(cmd, pos)
                except Exception as e:
                    self.log(f'[error] {cmd} in {wid}/{r.name}: {e!r}')
            r.dirty = True
            self.log(f'[course] {wid} / {r.name}: ran {what}')
        if len(r.events_done) > 400:  # forget the ones that are gone, so the ones that aren't never run twice
            known = {e['id'] for e in c.events(wid)} | {tc['id'] for tc in c.template_commands(wid)}
            r.events_done = [i for i in r.events_done if i in known]

    def share_locks(self, wid):
        """What's locked in the template changed: the groups' copies that are open go by it at once."""
        t = self.rooms.get((wid, ''))
        for (rw, g), copy in list(self.rooms.items()):
            if t and rw == wid and g:
                copy.locks.replace(t.locks.to_json())

    def share_template_command(self, wid, p, r, text):
        """Staff ran a command in the template: run it in every group's copy too (the ones that aren't open get it when
        they're next opened). Copies made from the template later already have it."""
        entry = self.course.add_template_command(wid, text, p.pos, p.name)
        r.events_done.append(entry['id'])
        r.dirty = True
        for (rw, g), copy in list(self.rooms.items()):
            if rw == wid and g:
                self.room_events(wid, copy)
        started = [g['id'] for g in self.course.group_list(wid) if g['started']]
        if not started:
            return
        live = sum((wid, g) in self.rooms for g in started)
        rest = len(started) - live
        note = f'Also done in every group\'s copy: {live} open now' + (
            f'; the other {rest} get it when they\'re next opened.' if rest else '.'
        )
        if text.split()[0] == '/say':
            note = f'Sent to the {live} {"copy that is" if live == 1 else "copies that are"} open now.'
        p.send({'t': 'chat', 'from': '', 'text': note})

    def enforce_schedules(self):
        """Warn students 5 and 1 minutes before a session ends, then send them out."""
        now = time.time()
        cache = {}
        for (wid, group), r in list(self.rooms.items()):
            if not group:
                continue
            for p in list(r.players.values()):
                if p.rules is None:
                    continue
                if (wid, group) not in cache:
                    try:
                        cache[wid, group] = self.course.access(wid, now, self.course.sections(wid).get(group, ''))
                    except CourseError:
                        cache[wid, group] = {'open': False, 'closes': None, 'text': ''}
                acc = cache[wid, group]
                if not acc['open']:
                    self.kick(
                        r,
                        p,
                        'This world is closed now. Your group\'s work is saved.'
                        + (f' {acc["text"]}.' if acc['text'] and acc['text'] != 'Closed' else ''),
                    )
                    continue
                left = (acc['closes'] - now) / 60 if acc['closes'] else None
                for mins in (5, 1):
                    if left is not None and left <= mins and mins not in p.warned:
                        p.warned.add(mins)
                        word = 'minute' if mins == 1 else 'minutes'
                        p.send(
                            {
                                't': 'chat',
                                'from': '',
                                'text': f'This session ends in {mins} {word}. Your work saves automatically.',
                            }
                        )
                        p.send({'t': 'toast', 'message': f'Session ends in {mins} {word}'})

    def course_room(self, wid, group):
        """The Room for one group's copy of a world (or the template, group None), loading or making it as needed."""
        key = (wid, group or '')
        r = self.rooms.get(key)
        if r:
            return r
        c = self.course
        w = c.world(wid)
        wd = c.world_dir(wid)
        if group is None:
            r = Room(
                wd,
                self.mods_dir,
                mod_ids=self.mod_ids,
                log=self.log,
            )
            self.with_books(r, wid, None).open('template')
        else:
            copies = wd / 'copies'
            copies.mkdir(parents=True, exist_ok=True)
            name = c.copy_name(wid, group)
            f = copies / f'{name}.json'
            if not f.exists():
                shutil.copyfile(wd / 'template.json', f)
                self.log(f'[course] {wid}: made a copy for group {group}')
            r = Room(copies, self.mods_dir, mod_ids=self.mod_ids, log=self.log)
            self.with_books(r, wid, str(group)).open(name)
        if group is None:
            r.locks.on_change = lambda: self.share_locks(wid)
        else:
            t = self.rooms.get((wid, ''))
            r.locks.replace(t.locks.to_json() if t else c.world_locks(wid))
        r.title = w.get('title', wid)
        r.idle_since = None
        r.maker = self.maker
        r.tz = c.tz(wid)
        self.rooms[key] = r
        try:
            self.room_events(wid, r)
        except Exception as e:
            self.log(f'[error] scheduled changes for {wid}: {e!r}')
        return r

    def course_message(self, conn, msg):
        c, t, send = self.course, msg.get('t'), conn['send']
        s = conn.get('session')
        # expired or removed meanwhile
        if s and not c.session(conn.get('token')):
            s = conn['session'] = None

        def signed_in(token, sess):
            conn['token'], conn['session'] = token, sess
            send({'t': 'session', 'token': token})
            send(self.course_lobby(conn))

        # signed out or in: these work from the title screen
        if t == 'hello':
            sess = c.session(msg.get('session'))
            if sess:
                conn['token'], conn['session'] = msg.get('session'), sess
            send(self.course_lobby(conn))
            return
        if conn.get('player'):  # in a world
            p, r = conn['player'], conn['room']
            if t == 'leave':
                r.leave(p)
                conn['player'] = conn['room'] = None
                if not r.players:
                    r.idle_since = time.time()
                send(self.course_lobby(conn))
                return
            try:
                r.handle(p, msg)
            except Exception as e:
                self.log('[error] handling', t, repr(e))
            text = str(msg.get('text', '')).strip()[:240] if t == 'chat' else ''
            if text.startswith('/') and p.rules is None and r.world is not None:
                wid = next((w for (w, g), x in self.rooms.items() if x is r and not g), None)  # in the template?
                if wid and r.for_every_copy(text):
                    try:
                        self.share_template_command(wid, p, r, text)
                    except Exception as e:
                        self.log(f'[error] sharing {text} from the template of {wid}: {e!r}')
            return
        if t == 'codeRequest':
            c.send_code(msg.get('email'))
            send({'t': 'codeSent', 'email': str(msg.get('email', '')).strip()})
            return
        if t == 'codeVerify':
            signed_in(*c.check_code(msg.get('email'), msg.get('code')))
            return
        if t == 'staffSignIn':
            signed_in(*c.staff_sign_in(msg.get('email'), msg.get('password')))
            return
        if t == 'inviteInfo':
            inv = c.invite_info(msg.get('token'))
            send({'t': 'invite', 'email': inv['email']})
            return
        if t == 'inviteAccept':
            signed_in(*c.accept_invite(msg.get('token'), msg.get('name'), msg.get('password')))
            return
        if t == 'worlds':
            send(self.course_lobby(conn))
            return
        if not s:
            raise CourseError('Sign in first.')
        if t == 'signOut':
            c.sign_out(conn.get('token'))
            conn['token'] = conn['session'] = None
            send(self.course_lobby(conn))
            return
        staff, owner = s['role'] in ('staff', 'owner'), s['role'] == 'owner'
        if t == 'join':
            wid = str(msg.get('world', ''))
            w = c.world(wid)
            if staff:
                group = msg.get('group')
                if group in (None, '', '__template__'):
                    group = None
                elif str(group) not in {g['id'] for g in c.group_list(wid)}:
                    raise CourseError(f'No group "{group}" in {w.get("title", wid)}.')
            else:
                if w.get('hidden'):
                    raise CourseError('That world is not open yet.')
                group = c.groups(wid).get(s['email'])
                if group is None:
                    raise CourseError(f'You are not in a group for {w.get("title", wid)}. Contact your course staff.')
                acc = c.access(wid, section=c.sections(wid).get(group, ''))
                if not acc['open']:
                    raise CourseError(
                        f'{w.get("title", wid)} is closed right now.'
                        + (f' {acc["text"]}.' if acc['text'] != 'Closed' else '')
                    )
            r = self.course_room(wid, None if group is None else str(group))
            if group is None:
                c.start_template(wid)
            # already in there from another tab, or from a connection that dropped a moment ago: that one goes, so
            # there's one of you with one set of things
            for p in list(r.players.values()):
                if getattr(p, 'email', None) == s['email']:
                    self.kick(r, p, 'You joined this world from another window, so this one has left it.')
            conn['room'], conn['player'] = (
                r,
                r.join(
                    s['name'] if staff else c.student_name(s['email']),
                    send,
                    local=staff,
                    rules=None if staff else c.student_rules(wid),
                    key=s['name'],
                ),
            )
            conn['player'].email = s['email']
            conn['player'].conn = conn
            return
        if not staff:
            self.student_message(conn, s, msg)
            return
        if t == 'crafts':
            send(self.crafts())
            return
        if t in ('groupSet', 'groupRemove', 'groupsUpload', 'groupSection'):
            wid = str(msg.get('world', ''))
            c.world(wid)
            if t == 'groupSet':
                email, group = str(msg.get('email', '')).strip(), str(msg.get('group', '')).strip()
                old = c.set_group(wid, email, group)
                note = (
                    f'Moved {email} from {old} to {group}.' if old and old != group else f'{email} is in group {group}.'
                )
            elif t == 'groupSection':
                section = c.set_section(wid, msg.get('group'), msg.get('section'))
                note = (
                    f'Group {msg.get("group")} is in section {section}.'
                    if section
                    else f'Group {msg.get("group")} has no section now.'
                )
            elif t == 'groupRemove':
                c.remove_from_groups(wid, msg.get('email', ''))
                note = f'Took {msg.get("email")} out of the groups.'
            elif isinstance(msg.get('data'), dict) and msg['data'].get('format') == 'blocklab-teams':
                now_title, later, carried = c.import_teams(wid, msg['data'])
                self.rekey_rooms(wid, carried)
                note = f'The groups are now the teams for {now_title}.' + (
                    f' Scheduled: the teams for {", ".join(later)}, each at its start.' if later else ''
                )
            else:
                n, bad = c.import_groups(wid, msg.get('data'), replace=bool(msg.get('replace')))
                note = f'{"Replaced the groups with" if msg.get("replace") else "Added"} {n} students.' + (
                    f' Skipped {len(bad)} entries that were not an email and a group ID.' if bad else ''
                )
            self.log(f'[course] {s["email"]}: {note}')
            send({'t': 'notice', 'message': note})
            msg = {'t': 'groups', 'world': wid, 'edited': True}
            t = 'groups'
        if t == 'groups':
            wid = str(msg.get('world', ''))
            c.world(wid)
            live = {g: len(r.players) for (w, g), r in self.rooms.items() if w == wid}
            gl = [{**g, 'online': live.get(g['id'], 0)} for g in c.group_list(wid)]
            send({'t': 'groups', 'world': wid, 'groups': gl})
            # the student list shows their groups
            if msg.get('edited') is True:
                send({'t': 'students', 'students': c.students()})
            return
        if t in ('students', 'studentsAdd', 'studentRemove', 'studentSection'):  # the server's students; any staff
            note = None
            if t == 'studentsAdd':
                n = c.add_students(msg.get('text', ''))
                note = (
                    f'Added {n} {"student" if n == 1 else "students"}.'
                    if n
                    else 'They were all students already. Their names are up to date.'
                )
            elif t == 'studentSection':
                sec = c.set_student_section(msg.get('email', ''), msg.get('section'))
                note = f'{msg.get("email")} is in section {sec}.' if sec else f'{msg.get("email")} has no section now.'
            elif t == 'studentRemove':
                email = str(msg.get('email', '')).strip()
                c.remove_student(email)
                note = f'Removed {email}.'
                for r in list(self.rooms.values()):
                    for p in list(r.players.values()):
                        if ((getattr(p, 'conn', None) or {}).get('session') or {}).get('email') == email.lower():
                            self.kick(r, p, 'You were taken off the class list. Contact your course staff.')
            if note:
                self.log(f'[course] {s["email"]}: {note}')
                send({'t': 'notice', 'message': note})
            send({'t': 'students', 'students': c.students()})
            # the sections there are, and the groups that have none
            if t in ('studentsAdd', 'studentSection'):
                send(self.course_lobby(conn))
            return
        if t == 'copyReset':  # throw a group's copy away; the next join starts again from the template
            wid, group = str(msg.get('world', '')), str(msg.get('group', ''))
            c.world(wid)
            r = self.rooms.get((wid, group))
            if r and r.players:
                raise CourseError(f'Group {group} is playing in that world right now.')
            if r:
                self.rooms.pop((wid, group))
                r.close()
            f = c.world_dir(wid) / 'copies' / f'{c.copy_name(wid, group)}.json'
            if f.exists():
                f.rename(f.with_suffix(f'.reset-{int(time.time())}.json.bak'))
            send({'t': 'notice', 'message': f'Group {group} starts fresh from the template next time.'})
            return
        # a world's books; any staff
        if t in (
            'bookSave',
            'chapterGet',
            'chapterSave',
            'chapterMove',
            'bookPicture',
            'bookRemove',
            'bookRestore',
        ):
            wid = str(msg.get('world', ''))
            w, found = c.world(wid), self.room.mods_on_disk()
            bid, ch, note = msg.get('book'), msg.get('chapter'), ''
            if t == 'chapterGet':
                b = next((b for b in c.shelf(wid, found) if b.id == bid), None)
                text = b and b.text(ch)
                if text is None:
                    raise CourseError('That chapter isn\'t here any more.')
                send(
                    {
                        't': 'chapter',
                        'world': wid,
                        'book': bid,
                        'chapter': ch,
                        'text': text,
                        'pictures': b.pictures(text),
                    }
                )
                return
            if t == 'bookSave':
                bid = c.save_book(wid, bid, msg.get('title'), msg.get('color'))
                note = '' if msg.get('book') else 'Added.'
            elif t == 'chapterSave':
                ch = c.save_chapter(wid, bid, ch, msg.get('text'), found)
                note = 'Saved.'
            elif t == 'chapterMove':
                c.move_chapter(wid, bid, ch, 1 if msg.get('by') == 1 else -1)
            elif t == 'bookPicture':
                try:
                    data = base64.b64decode(str(msg.get('data', '')), validate=True)
                except ValueError:
                    raise CourseError('That picture didn\'t arrive whole. Try again.')
                send(
                    {
                        't': 'bookPicture',
                        'world': wid,
                        'book': bid,
                        'name': c.save_picture(wid, bid, msg.get('name'), data, found),
                    }
                )
                return
            elif ch and ':' in str(bid):
                c.delete_volume(wid, bid, ch, found, t == 'bookRemove')
                note = 'Deleted.' if t == 'bookRemove' else 'It\'s back.'
            elif t == 'bookRemove' and ch:
                c.remove_chapter(wid, bid, ch)
                note = 'Removed.'
            elif t in ('bookRemove', 'bookRestore'):
                c.delete_book(wid, bid, found, t == 'bookRemove')
                note = 'Deleted.' if t == 'bookRemove' else 'It\'s back.'
            self.log(f'[course] {s["email"]} changed the books of {wid} ({t}: {bid}{"/" + str(ch) if ch else ""})')
            self.books_changed(wid)
            if note:
                send({'t': 'notice', 'message': note})
            send({**self.course_lobby(conn), 'did': {'t': t, 'book': bid, 'chapter': ch}})
            return
        if t == 'worldSet':  # any staff: title, whether students see it, and the rules
            wid = str(msg.get('world', ''))
            w = c.world(wid)
            if 'title' in msg:
                w['title'] = str(msg['title']).strip()[:60] or w.get('title', wid)
            if 'hidden' in msg:
                w['hidden'] = bool(msg['hidden'])
            if 'timezone' in msg:
                w['timezone'] = c.clean_tz(msg['timezone'])
            c.save_world(wid, w)
            for (rw, g), r in self.rooms.items():
                if rw == wid:
                    r.tz = c.tz(wid)
            if isinstance(msg.get('rules'), dict):
                c.set_rules(wid, msg['rules'])
                self.push_rules(wid, c.student_rules(wid))
            if isinstance(msg.get('books'), dict):
                c.set_books(wid, msg['books'])
            if isinstance(msg.get('events'), list):
                c.set_events(wid, msg['events'])
                self.run_events()
            self.log(f'[course] {s["email"]} changed the settings of {wid}')
            if 'rules' in msg or 'title' in msg or 'events' in msg:
                send({'t': 'notice', 'message': 'Saved.'})
            send(self.course_lobby(conn))
            return
        if not owner:
            raise CourseError('Only the server owner can do that.')
        if t == 'worldMods':  # turn mods on or off in a world, and in every group's copy of it
            wid = str(msg.get('world', ''))
            w = c.world(wid)
            available = self.room.mods_on_disk()
            asked = set(msg.get('mods') or []) - {*mods.ORDER, *c.world_mods(wid)}
            want = [m for m in available if m in asked]
            drop = [m for m in c.world_mods(wid) if m in (msg.get('off') or [])]
            if not want and not drop:
                raise CourseError('This world already has that mod.' if msg.get('mods') else 'That mod isn\'t in this world.')
            open_ = [(k, r) for k, r in self.rooms.items() if k[0] == wid]
            if any(r.players for _, r in open_):
                raise CourseError(
                    f'Someone is in {w.get("title", wid)} right now. Change its mods when nobody is playing.'
                )
            for k, r in open_:
                r.close()
                self.rooms.pop(k)
            did = []
            for how, ids in (
                ('Added', want and c.turn_on_mods(wid, {m: available[m][1]['version'] for m in want})),
                ('Removed', drop and c.turn_off_mods(wid, drop)),
            ):
                if ids:
                    self.log(f'[course] {s["email"]} {how.lower()} mods in {wid}: {", ".join(ids)}')
                    names = ', '.join(available[m][1]['name'] if m in available else m for m in ids)
                    did.append(f'{how} {names}')
            send({'t': 'notice', 'message': f'{". ".join(did)}, in the template and every group\'s copy.'})
            send(self.course_lobby(conn))
            return
        # lay mountains and caves over a world's template, and (copies) over the groups that have started
        if t == 'worldLand':
            wid = str(msg.get('world', ''))
            w = c.world(wid)
            land = str(msg.get('land', ''))
            copies = msg.get('copies') is True
            if land not in LANDS:
                raise CourseError('There is no such landscape.')
            open_ = [(k, r) for k, r in self.rooms.items() if k[0] == wid and (copies or not k[1])]
            if any(r.players for _, r in open_):
                raise CourseError(
                    f'Someone is in {w.get("title", wid)}{"" if copies else chr(39) + "s template"} right now. Do this when nobody is.'
                )
            for k, r in open_:
                r.close()
                self.rooms.pop(k)
            if not c.turn_on_land(wid, land, copies):
                raise CourseError('It already has them.')
            self.log(f'[course] {s["email"]} laid {land} over {wid}{" and its copies" if copies else ""}')
            send(
                {
                    't': 'notice',
                    'message': f'{LANDS[land]} added to the template{" and every group that has started" if copies else ". Groups that have already started are unchanged"}.',
                }
            )
            send(self.course_lobby(conn))
            return
        if t == 'templateReplace':  # a world file in place of the template
            wid = str(msg.get('world', ''))
            w = c.world(wid)
            data = msg.get('data')
            if not isinstance(data, dict) or data.get('format') != 'blocklab-world':
                raise CourseError('That is not a BlockLab world file.')
            open_ = [(k, r) for k, r in self.rooms.items() if k[0] == wid and not k[1]]
            if any(r.players for _, r in open_):
                raise CourseError(f"Someone is in {w.get('title', wid)}'s template right now. Do this when nobody is.")
            for k, r in open_:
                r.close()
                self.rooms.pop(k)
            c.replace_template(wid, data)
            self.log(f'[course] {s["email"]} uploaded a new template for {wid}')
            send(
                {
                    't': 'notice',
                    'message': 'The new template is in. Groups that have already started are unchanged.',
                }
            )
            send(self.course_lobby(conn))
            return
        if t == 'courseSet':
            was = c.student_settings()
            c.set_info(msg.get('name'), msg.get('timezone'), msg.get('sections'), msg.get('students'))
            if c.student_settings() != was:
                for wid in {w for w, _ in self.rooms}:
                    self.push_rules(wid, c.student_rules(wid))
            self.log(f'[course] {s["email"]} changed the course settings')
            send({'t': 'notice', 'message': 'Course settings saved.'})
            send(self.course_lobby(conn))
            return
        if t == 'emailSet':
            c.set_email(msg.get('settings'))
            self.log(f'[course] {s["email"]} changed the email settings ({c.mailer.cfg.get("method")})')
            send({'t': 'notice', 'message': 'Email settings saved.'})
            send(self.course_lobby(conn))
            return
        if t == 'emailTest':
            loop, to = asyncio.get_running_loop(), s['email']

            def run():
                try:
                    c.test_email(to)
                    out = {'t': 'notice', 'message': f'Test email sent to {to}. Check your inbox (and spam).'}
                except CourseError as e:
                    out = {'t': 'error', 'message': str(e), 'keep': True}
                loop.call_soon_threadsafe(send, out)

            send({'t': 'notice', 'message': f'Sending a test email to {to}…'})
            loop.run_in_executor(None, run)
            return
        if t == 'worldCreate':
            title = str(msg.get('title', '')).strip()[:60]
            if not title:
                raise CourseError('Give the world a title.')
            self.make_world(title, msg)
            send({'t': 'notice', 'message': f'Made "{title}". It is hidden from students until you show it.'})
            send(self.course_lobby(conn))
            return
        if t == 'worldDelete':
            wid = str(msg.get('world', ''))
            title = c.world(wid).get('title', wid)
            if ' '.join(str(msg.get('name', '')).split()).lower() != ' '.join(title.split()).lower():
                raise CourseError(f'Type the world\'s name, {title}, to delete it.')
            open_ = [(k, r) for k, r in self.rooms.items() if k[0] == wid]
            if any(r.players for _, r in open_):
                raise CourseError('Someone is playing in that world right now.')
            for k, r in open_:
                r.close()
                self.rooms.pop(k)
            c.delete_world(wid)
            self.log(f'[course] {s["email"]} deleted the world {wid}')
            send({'t': 'notice', 'message': f'Deleted "{title}".'})
            send(self.course_lobby(conn))
            return
        if t == 'invite':
            c.invite(msg.get('email'), s['name'], msg.get('role', 'staff'))
            send({'t': 'notice', 'message': f'Invite sent to {str(msg.get("email", "")).strip()}.'})
            send(self.course_lobby(conn))
            return
        if t == 'staffRole':
            c.set_role(msg.get('email'), msg.get('role'), s['email'])
            self.log(f'[course] {s["email"]} made {msg.get("email")} {msg.get("role")}')
            send(self.course_lobby(conn))
            return
        if t == 'removeStaff':
            c.remove_staff(msg.get('email'), s['email'])
            self.log(f'[course] {s["email"]} removed {msg.get("email")}')
            send(self.course_lobby(conn))
            return
        raise CourseError('Unknown request.')

    # ----- the clock -----
    async def _start(self, app):
        self._ticker = asyncio.create_task(self._tick_loop())
        if self.open_url:  # the browser opens once the server is listening
            import webbrowser

            asyncio.get_running_loop().call_later(0.5, lambda: webbrowser.open(self.open_url))

    async def _stop(self, app):
        self._ticker.cancel()
        for r in self.rooms.values():
            r.save()
        if self.rooms:
            self.log(f'{len(self.rooms)} world copies saved.')
        if self.room.world is not None:
            self.room.save()
            self.log(f'World "{self.room.name}" saved.')

    async def _tick_loop(self):
        loop = asyncio.get_running_loop()
        next_t = loop.time()
        while True:
            rooms = list(self.rooms.items()) if self.course else [(None, self.room)]
            for key, r in rooms:
                try:
                    r.tick()
                except Exception as e:
                    self.log('[error] tick:', repr(e))
            now = loop.time()
            # each world is saved every 30 seconds if it has changed: one at a time, so many groups' worlds don't hold
            # everyone up at once
            for key, r in rooms:
                if not getattr(r, 'dirty', False):
                    r.saved_at = None
                elif getattr(r, 'saved_at', None) is None:
                    r.saved_at = now
                elif now - r.saved_at > 30:
                    r.save()
                    r.saved_at = None
                    break
            if self.course and now - getattr(self, '_last_sched', 0) > 5:
                self._last_sched = now
                try:
                    self.run_events()
                    self.enforce_schedules()
                except Exception as e:
                    self.log('[error] schedules:', repr(e))
            if self.course:  # copies nobody has been in for 2 minutes are saved and put away
                for key, r in rooms:
                    if r.players:
                        r.idle_since = None
                    elif (r.idle_since or 0) and time.time() - r.idle_since > 120:
                        r.close()
                        self.rooms.pop(key, None)
                        self.log(f'[course] put away {key[0]} / {key[1] or "template"}')
                    elif not r.idle_since:
                        r.idle_since = time.time()
            next_t += TICK
            # fell far behind (a slow chunk): don't try to catch up
            if next_t < now - 1:
                next_t = now
            await asyncio.sleep(max(0, next_t - loop.time()))
