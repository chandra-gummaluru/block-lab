"""Builds sites/power-test.json, a small world for trying out circuits that need electricity (mods/power). No lab uses it.

    python tools/build_power.py

One room on flat land: a coal generator, a battery, a meter, and a light that's on when its switch is and it's dark outside (switch AND NOT day)."""
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
from blocklab.room import Room

F = 40                      # the floor. Everything stands on F + 1
X1, Z1 = 13, 9              # the room: x from 0 to X1, z from 0 to Z1, its walls outside that
WALL = 1 << 2               # fixed to the wall to its north


def build(r):
    w = r.world
    for cx in range(-3, 4):
        for cz in range(-3, 4): w.chunk(cx, cz)
    def put(x, y, z, name, meta=0): w.set_block(x, y, z, w.reg.B[name], meta)
    for x in range(-2, X1 + 3):
        for z in range(-2, Z1 + 3):
            for y in range(F + 1, F + 9): put(x, y, z, 'air')
    for x in range(-1, X1 + 2):
        for z in range(-1, Z1 + 2):
            put(x, F, z, 'planks'); edge = x in (-1, X1 + 1) or z in (-1, Z1 + 1); corner = x in (-1, X1 + 1) and z in (-1, Z1 + 1)
            for y in range(F + 1, F + 5):
                if corner: put(x, y, z, 'log')
                elif edge: put(x, y, z, 'cobblestone' if y == F + 1 else 'planks')
            put(x, F + 5, z, 'planks')
    for x in (*range(9, 12),): put(x, F + 3, -1, 'glass')                               # windows
    for z in (3, 4, 5, 6): put(-1, F + 2, z, 'glass'); put(-1, F + 3, z, 'glass'); put(X1 + 1, F + 2, z, 'glass'); put(X1 + 1, F + 3, z, 'glass')
    for x in (6, 7):                                                                     # a doorway
        for y in (F + 1, F + 2): put(x, y, Z1 + 1, 'air')
    y = F + 1
    # the generator, the battery and the meter by the wall, with the cable going along to the circuit and up to the light
    put(1, y, 0, 'power:generator'); put(2, y, 0, 'power:cable'); put(3, y, 0, 'power:battery'); put(4, y, 0, 'power:cable')
    for z in range(4): put(5, y, z, 'power:cable')
    put(5, y + 1, 0, 'power:cable', WALL); put(5, y + 2, 0, 'power:cable', WALL); put(4, y + 2, 0, 'power:meter')
    # switch AND NOT day
    put(6, y + 2, 0, 'power:light', WALL); put(6, y + 1, 0, 'circuits:wire', WALL); put(6, y, 0, 'circuits:wire'); put(6, y, 1, 'circuits:wire')
    put(6, y, 2, 'power:and'); put(7, y, 2, 'power:and_b'); put(6, y, 3, 'power:not')
    put(6, y, 4, 'circuits:wire'); put(6, y, 5, 'circuits:wire'); put(6, y, 6, 'power:daylight')
    for x, z in ((7, 3), (8, 3), (9, 3), (9, 4), (9, 5)): put(x, y, z, 'circuits:wire')
    put(9, y, 6, 'circuits:switch_on')
    r.set_box((1, y, 0), [{'item': 'coal', 'count': 8}])
    put(11, y, 0, 'oak_chest'); size = w.reg.blocks[w.reg.B['oak_chest']].extra['container']
    things = [('coal', 64), ('power:generator', 4), ('power:battery', 4), ('power:meter', 4), ('power:cable', 64), ('power:light', 16), ('power:daylight', 4), ('circuits:switch', 16), ('circuits:wire', 64), ('circuits:cross', 32),
              *((f'power:{g}', 16) for g in ('and', 'or', 'xor', 'nand', 'nor', 'xnor', 'not', 'dff')), ('circuits:clock', 4), ('pliers', 1)]
    things = [(n, c) for n, c in things if n in w.reg.items]
    r.set_box((11, y, 0), [{'item': n, 'count': c} for n, c in things[:size]] + [None] * (size - len(things)))


def main(out=ROOT / 'sites' / 'power-test.json'):
    r = Room(Path(tempfile.mkdtemp()), ROOT / 'mods', log=lambda *a: None)
    r.open('power-test', create={'seed': 258, 'mode': 'creative', 'mods': ['circuits', 'power'], 'settings': {'worldType': 'flat', 'weather': False, 'animals': False, 'predators': False, 'spawn': [7.5, F + 1, 7.5]}})
    build(r)
    for _ in range(40): r.tick()
    d = r.to_json(); d['title'] = 'Power test'; d['players'] = {}; d['tick'] = 0; d['dayTime'] = 0.4
    Path(out).write_text(json.dumps(d, separators=(',', ':')), encoding='utf-8')
    return r


if __name__ == '__main__':
    r = main(); p = ROOT / 'sites' / 'power-test.json'; print(f'{p.name}: {p.stat().st_size // 1024} KB', r.world.signs, r.mods.mods['circuits'].circuits.problems)
