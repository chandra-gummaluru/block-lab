"""Start BlockLab:  python -m blocklab [--host | --course DIR | --courses DIR] [options]"""

import argparse
import socket
import sys
from pathlib import Path

from aiohttp import web

from .server import Server, ROOT
from .mods import ModError
from .course import Course, CourseError, setup as course_setup
import getpass
import ssl


def lan_addresses():
    """This computer's addresses on the local network (best guess)."""
    out = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        out.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            out.add(a[4][0])
    except OSError:
        pass
    return sorted(a for a in out if not a.startswith('127.'))


def find_courses(root):
    """Every course folder under root (any folder with a course.json), with the web path it is served at."""
    root = Path(root).expanduser().resolve()
    return sorted(
        ('/' + f.parent.relative_to(root).as_posix(), f.parent)
        for f in root.rglob('course.json')
        if f.parent != root and 'worlds' not in f.parent.relative_to(root).parts
    )


def courses_app(root, make_server, log=print):
    """One web app serving every course under root at its own path, plus a page listing them at /."""
    import html

    app = web.Application(client_max_size=64 * 1024 * 1024)
    listed = []
    for path, folder in find_courses(root):
        try:
            course = Course(folder)
        except CourseError as e:
            log(f'  Skipping {folder}: {e}')
            continue
        srv = make_server(course, path)

        async def to_slash(request, path=path):
            raise web.HTTPFound(path + '/' + (f'?{request.query_string}' if request.query_string else ''))

        app.router.add_get(path, to_slash)  # before the course itself, or the course's file server answers it
        app.add_subapp(path, srv.app())
        listed.append((path, course.name))
        log(
            f'  {path:<20} {course.name}  ({len(course.roster())} on the roster, email by {course.mailer.cfg.get("method", "console")})'
        )

    async def index(request):
        items = (
            ''.join(f'<li><a href="{html.escape(p)}/">{html.escape(n)}</a></li>' for p, n in listed)
            or '<li>No courses yet.</li>'
        )
        return web.Response(
            content_type='text/html',
            text=f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>BlockLab</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><style>body{{font:16px system-ui,sans-serif;background:#26262c;color:#eee;
max-width:520px;margin:12vh auto;padding:0 20px}}h1{{color:#e8b84a;font-size:22px}}a{{color:#eee}}li{{margin:8px 0}}</style></head>
<body><h1>BlockLab courses</h1><ul>{items}</ul></body></html>''',
        )

    app.router.add_get('/', index)
    web_dir = Path(__file__).resolve().parent.parent / 'web'
    for name in ('favicon.svg', 'favicon-32.png', 'apple-touch-icon.png'):
        if (web_dir / name).exists():
            app.router.add_get('/' + name, lambda r, f=web_dir / name: web.FileResponse(f))
    app.router.add_get(
        '/favicon.ico',
        lambda r: (
            web.FileResponse(web_dir / 'favicon-32.png')
            if (web_dir / 'favicon-32.png').exists()
            else web.Response(status=204)
        ),
    )
    return app, len(listed)


def run_courses(a, mod_ids, ssl_ctx):
    print(f'\n  BlockLab: every course in {Path(a.courses).expanduser()} on port {a.port}.')

    def make(course, path):
        tag = f'[{path}]'
        return Server(
            single=False,
            world=None,
            worlds_dir=a.worlds_dir,
            mods_dir=a.mods_dir,
            mod_ids=mod_ids,
            course=course,
            log=lambda *x: print(tag, *x, flush=True),
        )

    app, n = courses_app(a.courses, make)
    if not n:
        print('  No courses found yet. Make one with:  python -m blocklab --course <that folder>/f26/csc258 --setup')
    print('  To add a course, make it with --setup, then restart this server.')
    print('  Press Ctrl+C to stop. Every copy is saved when you stop, and every 30 seconds.\n')
    web.run_app(app, host=a.bind, port=a.port, print=None, access_log=None, ssl_context=ssl_ctx)


def add_mods(course_dir, mods_dir, world_id, ids):
    """Add mods to a course world's template and its group copies (the server must be stopped)."""
    import json
    from .mods import find_mods

    available = find_mods(mods_dir)
    ids = [m.strip() for m in ids.split(',') if m.strip()]
    unknown = [m for m in ids if m not in available]
    if unknown:
        print(f'No such mods in {mods_dir}: {", ".join(unknown)}')
        sys.exit(1)
    wd = Path(course_dir) / 'worlds' / world_id
    files = [wd / 'template.json', *sorted((wd / 'copies').glob('*.json'))]
    files = [f for f in files if f.exists()]
    if not files:
        print(f'No world "{world_id}" in {course_dir} (look in its worlds folder for the id)')
        sys.exit(1)
    for f in files:
        d = json.loads(f.read_text(encoding='utf-8'))
        have = {m['id'] for m in d.get('mods', [])}
        d.setdefault('mods', []).extend({'id': m, 'version': available[m][1]['version']} for m in ids if m not in have)
        f.write_text(json.dumps(d), encoding='utf-8')
        print(f'{f}: mods {", ".join(m["id"] for m in d["mods"])}')


def main(argv=None):
    sys.setswitchinterval(0.001)  # terrain is made on a thread of its own, and the worlds mustn't wait for it
    ap = argparse.ArgumentParser(prog='python -m blocklab', description='Run BlockLab: a voxel sandbox for teaching.')
    ap.add_argument(
        '--host', action='store_true', help='host a shared world others on your network can join (default: play alone)'
    )
    ap.add_argument('--port', type=int, default=8787)
    ap.add_argument('--world', default='default', help='hosting: which world to run (made if it does not exist)')
    ap.add_argument('--seed', help='hosting: seed for a new world')
    ap.add_argument(
        '--mode', default='survival', choices=['survival', 'creative'], help='hosting: game mode for a new world'
    )
    ap.add_argument(
        '--mods', help='comma-separated mod ids to allow (default: every mod in the mods folder); "" for none'
    )
    ap.add_argument('--worlds-dir', default=str(ROOT / 'worlds'))
    ap.add_argument('--mods-dir', default=str(ROOT / 'mods'))
    ap.add_argument('--motd', default='', help='hosting: message shown to players when they join')
    ap.add_argument('--no-browser', action='store_true', help="don't open a browser")
    ap.add_argument(
        '--course',
        metavar='DIR',
        help="run a course's server from this folder: staff and students sign in, each group gets its own copy of each world",
    )
    ap.add_argument(
        '--courses',
        metavar='DIR',
        help='run every course in this folder from one server, each at its own path: '
        'DIR/f26/csc258 is served at /f26/csc258. Make each course with --course DIR/f26/csc258 --setup',
    )
    ap.add_argument(
        '--setup', action='store_true', help='with --course: make a new course folder and its owner account, then stop'
    )
    ap.add_argument(
        '--bind', default=None, help='address to listen on (default: everywhere when hosting or running a course)'
    )
    ap.add_argument(
        '--prefix', default='', help="serve under this path, e.g. /f26/csc258, so several courses can share one site"
    )
    ap.add_argument('--cert', help='HTTPS certificate file (PEM); with --key, the server uses HTTPS')
    ap.add_argument('--key', help='HTTPS private key file (PEM)')
    ap.add_argument(
        '--add-mods',
        nargs=2,
        metavar=('WORLD', 'MODS'),
        help='with --course: turn on mods (comma-separated ids) in a world that already exists, for its template and '
        'every group copy, then stop. Run it while the server is stopped.',
    )
    a = ap.parse_args(argv)
    if a.add_mods:
        if not a.course:
            print('--add-mods needs --course DIR')
            sys.exit(1)
        return add_mods(a.course, a.mods_dir, *a.add_mods)

    mod_ids = None if a.mods is None else [m.strip() for m in a.mods.split(',') if m.strip()]
    ssl_ctx = None
    if a.cert or a.key:
        ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ssl_ctx.load_cert_chain(a.cert, a.key)
    scheme = 'https' if ssl_ctx else 'http'

    if a.courses and not a.setup:
        return run_courses(a, mod_ids, ssl_ctx)

    if a.course:
        if a.setup:
            return setup_course(a.course)
        try:
            course = Course(a.course)
        except CourseError as e:
            print(e)
            sys.exit(1)
        srv = Server(
            single=False, world=None, worlds_dir=a.worlds_dir, mods_dir=a.mods_dir, mod_ids=mod_ids, course=course
        )
        print(f'\n  {course.name}: BlockLab course server on port {a.port}.')
        print(f'  Course folder: {course.dir}')
        print(f'  Students and staff open {course.base_url() or scheme + "://<this machine>:" + str(a.port)}')
        print(
            f'  Roster: {len(course.roster())} emails. Email codes are sent by: {course.mailer.cfg.get("method", "console")}.'
        )
        if not ssl_ctx and a.bind not in ('127.0.0.1', 'localhost'):
            print(
                '  Note: without --cert/--key this is plain HTTP; put it behind HTTPS (see docs/COURSE.md) before real use.'
            )
        print('  Press Ctrl+C to stop. Every copy is saved when you stop, and every 30 seconds.\n')
        web.run_app(srv.app(a.prefix), host=a.bind, port=a.port, print=None, access_log=None, ssl_context=ssl_ctx)
        return

    try:
        srv = Server(
            single=not a.host,
            world=a.world,
            worlds_dir=a.worlds_dir,
            mods_dir=a.mods_dir,
            mod_ids=mod_ids,
            seed=a.seed,
            mode=a.mode,
            motd=a.motd,
            open_url=None if a.no_browser else f'{scheme}://localhost:{a.port}',
        )
    except ModError as e:
        print(e)
        sys.exit(1)

    url = f'http://localhost:{a.port}'
    print()
    if a.host:
        print(f'  Hosting "{a.world}". Players on your network open one of these, then choose Join:')
        for ip in lan_addresses():
            print(f'      http://{ip}:{a.port}')
        print('  You can play too, in the browser that opens now.')
    else:
        print(f'  BlockLab is running at {url} (this computer only).')
    print(f'  Worlds are saved in {Path(a.worlds_dir).resolve()}')
    print('  Press Ctrl+C here to stop. The world is saved when you stop, and every 30 seconds.\n')
    web.run_app(
        srv.app(a.prefix),
        host=a.bind or (None if a.host else '127.0.0.1'),
        port=a.port,
        print=None,
        access_log=None,
        ssl_context=ssl_ctx,
    )


def setup_course(folder):
    """Ask a few questions and make a course folder with the owner's staff account."""
    print(f'\n  Setting up a BlockLab course in {Path(folder).resolve()}\n')
    ask = lambda q, d='': input(f'  {q}{f" [{d}]" if d else ""}: ').strip() or d
    import os

    name = ask(
        'Course name, shown under the logo (e.g. CSC258 Winter 2027)', os.environ.get('BLOCKLAB_DEFAULT_NAME', '')
    )
    roster = ask('Roster file on this machine (a CSV or a list with one email per line)')
    url = os.environ.get('BLOCKLAB_DEFAULT_URL') or ask(
        'Address students will open (e.g. https://blocklab.example.edu)'
    )
    email = ask('Your email (you are the server owner)')
    your_name = ask('Your name', email.split('@')[0])
    while True:
        pw = getpass.getpass('  Your password (8+ characters): ')
        if len(pw) >= 8 and pw == getpass.getpass('  Again: '):
            break
        print('  Those did not match or were too short. Try again.')
    try:
        c = course_setup(
            folder, name=name, owner_email=email, owner_name=your_name, password=pw, roster=roster, url=url
        )
    except CourseError as e:
        print(e)
        sys.exit(1)
    if not os.environ.get('BLOCKLAB_DEFAULT_URL'):
        print(f'\n  Done. Start it with:  python -m blocklab --course {folder}')
    print(f'  Then edit {c.dir / "course.json"} to set how sign-in codes are emailed (see docs/COURSE.md).\n')


if __name__ == '__main__':
    main()
