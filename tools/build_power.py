"""Builds sites/power-test.json, a small world for trying out circuits that need electricity (mods/power). No lab uses it.

    python tools/build_power.py

One room on flat land: a coal generator, a battery, a light that's on when its switch is and it's dark outside (switch AND NOT day), and a half adder,
with wires that branch (soldered) and cross (not)."""
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
from blocklab.room import Room

F = 40                      # the floor. Everything stands on F + 1
X1, Z1 = 22, 9              # the room: x from 0 to X1, z from 0 to Z1, its walls outside that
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
    for x in (*range(9, 12), *range(15, 19)): put(x, F + 3, -1, 'glass')                               # windows
    for z in (3, 4, 5, 6): put(-1, F + 2, z, 'glass'); put(-1, F + 3, z, 'glass'); put(X1 + 1, F + 2, z, 'glass'); put(X1 + 1, F + 3, z, 'glass')
    for x in (6, 7):                                                                     # a doorway
        for y in (F + 1, F + 2): put(x, y, Z1 + 1, 'air')
    y = F + 1
    class P: id = 1; name = 'builder'
    def lay(*cells):
        """Copper wire, one piece after another, as a player lays it: (x, z), or (x, y, z) on the wall to the north."""
        for c in cells:
            w.cause, w.actor = 'player', P
            w.set_block(*(c if len(c) == 3 else (c[0], y, c[1])), w.reg.B['power:wire'], WALL if len(c) == 3 else 0)
            w.cause, w.actor = 'script', None
    wires = r.mods.mods['power'].wires
    # the generator and the battery by the wall, with the cable going along to the circuit and up to the light
    put(1, y, 0, 'power:generator'); put(2, y, 0, 'power:cable'); put(3, y, 0, 'power:battery'); put(4, y, 0, 'power:cable')
    # an outlet by the chest, with cable inside the wall from the one behind the battery's
    for x in range(4, 20): w.set_conduit((x, y, -1), {'o': (1 if x < 19 else 0) | (2 if x > 4 else 0) | (16 if x in (4, 19) else 0), 'p': {4: ['', 0]} if x == 19 else {}, 'w': True})
    for z in range(4): put(5, y, z, 'power:cable')
    put(5, y + 1, 0, 'power:cable', WALL); put(5, y + 2, 0, 'power:cable', WALL)
    # switch AND NOT day
    put(6, y + 2, 0, 'power:light', WALL); lay((6, 1), (6, 0), (6, y + 1, 0))
    put(6, y, 2, 'power:and'); put(7, y, 2, 'power:and_b'); put(6, y, 3, 'power:not')
    lay((6, 4), (6, 5)); put(6, y, 6, 'power:daylight'); lay((7, 3), (7, 4), (7, 5))
    put(7, y, 6, 'circuits:switch_on')
    # a half adder: a goes to both gates, and so does b. Each branch is soldered, and a's goes over b
    put(13, y, 2, 'power:xor'); put(14, y, 2, 'power:xor_b'); put(17, y, 2, 'power:and'); put(18, y, 2, 'power:and_b')
    for x in range(8, 13): put(x, y, 2, 'power:cable')
    for x in (15, 16): put(x, y, 2, 'power:cable')
    lay((13, 3), (13, 4), (13, 5), (13, 6)); lay((14, 3), (14, 4), (14, 5), (14, 6)); put(13, y, 7, 'circuits:switch_on'); put(14, y, 7, 'circuits:switch')
    put(14, y, 4, 'circuits:cross'); lay((17, 3), (17, 4), (16, 4), (15, 4)); lay((18, 3), (18, 4), (18, 5), (18, 6), (17, 6), (16, 6), (15, 6))
    E, W_ = (1, 0, 0), (-1, 0, 0); wires['join']((13, y, 4), E); wires['join']((15, y, 4), W_); wires['join']((14, y, 6), E)
    lay((13, 1)); lay((17, 1)); put(13, y, 0, 'circuits:lamp'); put(17, y, 0, 'circuits:lamp_green')
    r.set_box((1, y, 0), [{'item': 'coal', 'count': 8}])
    put(20, y, 0, 'oak_chest'); size = w.reg.blocks[w.reg.B['oak_chest']].extra['container']
    things = [('coal', 64), ('power:generator', 4), ('power:battery', 4), ('power:cable', 64), ('power:light', 16), ('power:daylight', 4), ('circuits:switch', 16), ('power:wire', 64), ('power:soldering_iron', 1),
              *((f'power:{g}', 16) for g in ('and', 'or', 'xor', 'nand', 'nor', 'xnor', 'not', 'dff')), ('circuits:clock', 4), ('pliers', 1)]
    things = [(n, c) for n, c in things if n in w.reg.items]
    r.set_box((20, y, 0), [{'item': n, 'count': c} for n, c in things[:size]] + [None] * (size - len(things)))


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
