"""Pressure plates: a door beside one opens while someone stands on it, and closes again a moment after everyone's off
it and out of the doorway.
"""

WAIT = 12  # ticks a door stays open after that
DOWN = OPEN = 4  # the bit of a block's meta that says a plate is down, or a door open
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Plates:
    # plate -> when someone was last on it; door -> the same, for the doors they opened
    def __init__(self, room):
        self.room = room
        self.down = {}
        self.doors = {}

    def door(self, at):
        b = self.room.registry.blocks[self.room.world.get_block(*at)]
        return bool((b.extra.get('model') or {}).get('door'))

    def doors_by(self, at):
        """The doors beside a plate, by their lower halves, and the other half of a double door."""
        x, y, z = at
        get = self.room.world.get_meta
        out = set()
        for dx, dz in SIDES:
            d = (x + dx, y, z + dz)
            if not self.door(d) or get(*d) & 8:
                continue
            out.add(d)
            out.update(
                q
                for a, b in SIDES
                if (q := (d[0] + a, y, d[2] + b)) != at
                and self.door(q)
                and get(*q) & 3 == get(*d) & 3
                and not get(*q) & 8
            )
        return out

    def swing(self, at, open_):
        w = self.room.world
        for p in (at, (at[0], at[1] + 1, at[2])):
            if self.door(p) and bool(w.get_meta(*p) & OPEN) != open_:
                w.set_block(*p, w.get_block(*p), w.get_meta(*p) ^ OPEN)

    def tick(self):
        w = self.room.world
        plate = self.room.registry.B['pressure_plate']
        now = w.tick_count
        feet = set()
        for p in self.room.players.values():
            x, y, z = p.pos
            # a little wider than they are, so that a door never closes on anyone
            for a in {int((x + d) // 1) for d in (-0.33, 0.33)}:
                for b in {int((z + d) // 1) for d in (-0.33, 0.33)}:
                    feet.add((a, int((y + 0.01) // 1), b))
        for at in feet:
            if (at[0] >> 4, at[2] >> 4) in w.chunks and w.get_block(*at) == plate:
                if at not in self.down or not w.get_meta(*at) & DOWN:
                    w.set_block(*at, plate, w.get_meta(*at) | DOWN)
                self.down[at] = now
                for d in self.doors_by(at):
                    self.doors[d] = now
                    self.swing(d, True)
        for at in [a for a, t in self.down.items() if now - t > 2]:
            del self.down[at]
            if w.get_block(*at) == plate:
                w.set_block(*at, plate, w.get_meta(*at) & ~DOWN)
        for d in list(self.doors):
            if d in feet:
                self.doors[d] = now
            elif now - self.doors[d] > WAIT:
                del self.doors[d]
                self.swing(d, False)

    def release(self):
        """Everyone has gone, or the world is being put away: nothing's standing on anything."""
        w = self.room.world
        for at in self.down:
            if w.block_name(*at) == 'pressure_plate':
                w.set_block(*at, w.get_block(*at), w.get_meta(*at) & ~DOWN)
        for d in self.doors:
            self.swing(d, False)
        self.down, self.doors = {}, {}
