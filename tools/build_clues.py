"""Builds sites/wired-to-survive-clues.json: the hut (tools/build_hut.py), with the labs as something to work out (mods/csc258/clues.py).

    python tools/build_clues.py

Every note hangs on a wall near what it's about, and every lab has its case (mods/csc258/labs.py says where). None of them can be broken.
The generator's breaker has tripped.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from blocklab.room import Room

HUT, OUT = (ROOT / 'sites' / f'wired-to-survive-{n}.json' for n in ('hut', 'clues'))
WALL = {1: (0, -1), 2: (1, 0), 3: (0, 1), 4: (-1, 0)}


def main(out=OUT):
    tmp = Path(tempfile.mkdtemp())
    d = json.loads(HUT.read_text(encoding='utf-8'))
    d['settings']['story'] = 'wired-to-survive-clues'
    (tmp / 'w.json').write_text(json.dumps(d), encoding='utf-8')
    r = Room(tmp, ROOT / 'mods', log=print)
    r.open('w')
    w, B = r.world, r.registry.B
    labs = sys.modules['blocklab_mod_csc258.labs']
    mod = r.mods.mods['csc258']
    notes, cases, cells, wrong = {}, {}, [], []
    for cx in range(-7, 7):
        for cz in range(-5, 5):
            w.chunk(cx, cz)

    def put(at, name, meta):
        if w.block_name(*at) not in ('air', 'cave_air', 'tall_grass', 'fern', 'clover', 'daisy'):
            wrong.append((name, at, w.block_name(*at)))
        w.set_block(*at, B[f'csc258:{name}'], meta)
        cells.append(at)

    for id in mod.clues['notes']:  # (the breaker box and its list are two of them)
        if id not in labs.PLACES:
            wrong.append(('no place for', id))
            continue
        name, at, side = labs.PLACES[id]
        back = (at[0] + WALL[side][0], at[1], at[2] + WALL[side][1])
        if not w.reg.solid[w.get_block(*back)] or (w.conduits.get(back) or {}).get('p'):
            wrong.append(('nothing to hang on', id, back, w.block_name(*back)))
        if at in [tuple(map(int, k.split(','))) for k in notes]:
            wrong.append(('two notes', id, at))
        put(at, name, side << 2)
        notes[','.join(map(str, at))] = id
    for n, (at, face) in labs.CASE_AT.items():
        under = (at[0], at[1] - 1, at[2])
        if not w.reg.blocks[w.get_block(*under)].solid:
            wrong.append(('nothing to stand on', n, w.block_name(*under)))
        put(at, 'case', face)
        cases[','.join(map(str, at))] = f'case{n}'
    extra = set(labs.PLACES) - set(mod.clues['notes'])
    if wrong or extra:
        raise SystemExit('\n'.join(map(str, [*wrong, *extra])))
    mod.data.update(notes=notes, cases=cases)
    mod.data.pop('progress', None)
    r.locks.put(cells, True)
    # a world starts with Lab 1's. The others come out when their lab does, and are locked there already
    mod.clues['set_out']()
    # the landing tripped it
    r.mods.mods['power'].data.setdefault('open', {})['6,50,-28'] = True
    w.set_block(6, 50, -28, B['power:breaker'], w.get_meta(6, 50, -28))
    was = d
    d = r.to_json()
    d.update(title='Wired to Survive: find out how', players={}, tick=0, **{k: was[k] for k in ('dayTime', 'year', 'weather')})
    for k in ('epoch', 'lastSol', 'log', 'mudUntil'):
        d['modData'].get('outpost', {}).pop(k, None)
    d['modData']['csc258'].pop('progress', None)
    Path(out).write_text(json.dumps(d, separators=(',', ':')), encoding='utf-8')
    shutil.rmtree(tmp)
    return d


if __name__ == '__main__':
    main()
    print(f'{OUT.name}: {OUT.stat().st_size // 1024} KB')
