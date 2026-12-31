#!/usr/bin/env python3
"""Draws the pictures of the lab books (blocklab/builtin/outpost/books/*.png) and of the Survival Guide (blocklab/guide/*.png)
again, out of the game's own blocks.

Run it from the project's folder after changing how a part looks, what it costs or what it's called:

    pip install playwright && playwright install chromium
    python3 tools/book_pictures.py            (or: python3 tools/book_pictures.py parts beacon ... for just those)

It starts BlockLab by itself, opens it in a browser nobody sees, and takes the pictures there: see
tools/book_pictures.js, which says what is in each.
"""

import asyncio, base64, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPOST = ROOT / 'blocklab' / 'builtin' / 'outpost'
sys.path[:0] = [str(ROOT), str(OUTPOST)]
PORT = 8797
# What Lab 7's picture from the robot's camera shows: a code for each block, row by row
CAMERA = [
    '1111111111111111',
    '1111122211111111',
    '1111220022111111',
    '1112200002211311',
    '1122000000221331',
    '1120000000022111',
    '1200000000002111',
    '1200000000000211',
    '1200000700000211',
    '1120000000002111',
    '1112000000021111',
    '1114400000211111',
    '1114441112111551',
    '1111441111115551',
    '1166611111111511',
    '1166661111111111',
]
KINDS = [
    ('air', '#101018'),
    ('stone', '#808080'),
    ('dirt', '#866043'),
    ('coal', '#262626'),
    ('iron', '#D8AF93'),
    ('copper', '#E0744A'),
    ('water', '#3F76E4'),
    ('robot', '#F2D02C'),
]


def site():
    """The house, the cellar and the valley of the world the labs are in, as they are: for the pictures at the start of
    Lab 1.
    """
    from blocklab.room import Room

    tmp = Path(tempfile.mkdtemp())
    shutil.copy(ROOT / 'sites' / 'wired-to-survive-hut.json', tmp / 'hut.json')
    r = Room(tmp, ROOT / 'mods', log=lambda *a: None)
    r.open('hut')
    w, name = r.world, lambda *p: w.reg.blocks[w.get_block(*p)].name

    def cut(x0, y0, z0, x1, y1, z1):
        return [
            [x - x0, y - y0, z - z0, name(x, y, z), w.get_meta(x, y, z)]
            for x in range(x0, x1 + 1)
            for y in range(y0, y1 + 1)
            for z in range(z0, z1 + 1)
            if name(x, y, z) != 'air'
        ]

    m = w.settings['map']
    x0, z0, x1, z1 = m['area']
    names, ids, high = {}, [], []
    for cz in range(z0 >> 4, (z1 >> 4) + 1):
        for cx in range(x0 >> 4, (x1 >> 4) + 1):
            w.chunk(cx, cz)
    for z in range(z0, z1):
        for x in range(x0, x1):
            y = next(y for y in range(127, 0, -1) if (b := w.reg.blocks[w.get_block(x, y, z)]).name != 'air' and not b.cross)
            ids.append(names.setdefault(name(x, y, z), len(names)))
            high.append(y)
    out = {
        'air': cut(-22, 48, -35, 25, 68, 12),
        'outside': cut(-9, 56, -34, 9, 69, -15),
        'inside': cut(-5, 57, -32, 5, 60, -20),
        'cellar': cut(-14, 49, -29, 9, 52, -19),
        'map': {
            'x': x0, 'z': z0, 'w': x1 - x0, 'h': z1 - z0, 'names': list(names), 'ids': ids, 'high': high,
            'places': m['places'],
        },
    }
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def data():
    from fabricator import COSTS, ITEM_OF, MENU
    from devices import SEGMENTS

    names = {
        'display': '7-segment display',
        'pipe': '8 pipes',
        'wire': '8 wires',
        'cable': '8 power cables',
        'cross': '4 crossovers',
        'splitter': '4 splitters',
        'combiner': '4 combiners',
        'conduit': '4 conduits',
        'cover_plate': '4 cover plates',
        'const': 'constant',
        'intake': 'lake intake',
    }
    parts = []
    for item, count, key, shown in MENU.values():
        # (terminals aren't used any more, the wireless parts aren't in the labs, and a disk isn't a block)
        if key in (None, 'terminal', 'wireless', 'disk'):
            continue
        cost = {m: round(n * count) for m, n in COSTS[key].items()}
        name = names.get(item.split(':')[1]) or (
            shown if shown.split()[0].isupper() else shown[0].lower() + shown[1:]
        ).replace('d flip', 'D flip').replace(' (LED)', '')
        parts.append({'block': item, 'name': name, 'cost': cost})
    return {'parts': parts, 'items': ITEM_OF, 'segments': SEGMENTS, 'camera': CAMERA, 'kinds': KINDS, 'site': site()}


async def draw():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        chrome = shutil.which('google-chrome') if not os.environ.get('PLAYWRIGHT_BUNDLED') else None
        b = await p.chromium.launch(
            executable_path=chrome,
            args=[
                '--no-sandbox',
                '--use-gl=angle',
                '--use-angle=swiftshader',
                '--enable-unsafe-swiftshader',
                '--ignore-gpu-blocklist',
            ],
        )
        pg = await b.new_page(viewport={'width': 600, 'height': 500})
        errors = []
        pg.on('pageerror', lambda e: errors.append(str(e)))
        await pg.goto(f'http://localhost:{PORT}/')
        await pg.wait_for_timeout(2500)
        await pg.evaluate(
            "game.newWorld({seed:5,mode:'creative',name:'pictures',worldType:'flat',weather:false,animals:false,daylight:false,season:'none',mods:['outpost']})"
        )
        await pg.evaluate(
            "Promise.all([import('/js/engine.js'), import('/js/state.js')]).then(([e, s]) => { window.near = () => s.G.online && [-1, 0, 1].every(x => [-1, 0, 1].every(z => e.getChunk(x, z))); })"
        )
        # the ground the parts are set up over
        await pg.wait_for_function('window.near()', timeout=90000)
        await pg.wait_for_timeout(2000)
        out = await pg.evaluate((ROOT / 'tools' / 'book_pictures.js').read_text(encoding='utf-8'), data())
        await b.close()
        if errors:
            print('The page said:', *errors[:3], sep='\n  ')
        return out


def main(only):
    worlds = tempfile.mkdtemp()
    server = subprocess.Popen(
        [sys.executable, '-m', 'blocklab', '--no-browser', '--port', str(PORT), '--worlds-dir', worlds],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(2)
        pictures = asyncio.run(draw())
    finally:
        server.terminate()
        server.wait()
        shutil.rmtree(worlds, ignore_errors=True)
    for name, url in pictures.items():
        if only and name not in only:
            continue
        (ROOT / 'blocklab' / f'{name}.png' if '/' in name else OUTPOST / 'books' / f'{name}.png').write_bytes(
            base64.b64decode(url.split(',')[1])
        )
        print('drew', name)


if __name__ == '__main__':
    main(set(sys.argv[1:]))
