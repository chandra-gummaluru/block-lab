# Machines

The `machines` mod makes groups of blocks move: water wheels, windmills, lifts, carts and boats. At rest a machine is
ordinary blocks. When it starts, its blocks are lifted out of the world and move as one; when it stops, they go back
exactly as they were. Everything is saved with the world, even in the middle of a move.

## Wheels: axles and motors

1. Build a wheel: flat, one block thick, up to 12 blocks from its middle, out of wood, fences, slabs, wool or metal.
   Masonry (cobblestone, bricks...) never becomes part of a wheel, so it can brush past a wall or a dam.
2. Put an **axle** against the wheel's middle block, pointing into it. Leave a gap between the wheel and any building.
3. Right-click the axle to let the wheel go, and again to stop it.

| Turned by | |
|---|---|
| Water | Falling or flowing water at the rim. The side it falls on goes down. Still water does nothing. |
| Wind | At least 4 wool blocks as sails, in the open with nothing above. Faster in rain, fastest in a storm. |
| A **motor** | Use it in place of the axle. With no wire it always turns; a wire of 1 turns it one way, 2 the other, 0 stops it. |

A **speed gauge** next to an axle or motor puts out its turns a minute (4 bits, up to 15).

### Ready-made wheels

One block each, drawn as a proper round wheel. Right-click for the brake. Leave the space they turn in clear.

| Block | |
|---|---|
| **Water wheel**, **Large water wheel** | 7 and 10 blocks across. They need falling or flowing water at the rim. |
| **Windmill sails** | 15 blocks across. They need open sky above. |

### Shafts, gears and millstones

These turn with any wheel they're joined to, ready-made or built.

- A **shaft** or **upright shaft** carries the turning along in a line, from the wheel's axle on.
- A **gear** sits on a shaft and is two blocks across. Two gears on parallel shafts mesh when they're two blocks apart,
  and turn opposite ways.
- To turn a corner, put a **gear (upright)** on the shaft, and a **gear (lying flat)** one block further along the shaft and
  one block up or down.
- A **millstone** turns on an upright shaft. Right-click it to grind what a quern does.

## Lifts

1. Dig a shaft. Put a **lift base** at the bottom and **lift platform** plates right above it (up to 9 × 9; put them in the
   top half of their blocks to sit level with a floor). Fences and other things up to 3 blocks high on the platform ride along.
2. At each floor, stand a **call button** on the floor beside the shaft, within 5 blocks of the base. The platform stops
   level with the block the button stands on.
3. Press a call button, or right-click the platform to go to the next floor.

A lift stops for a block in its shaft, and waits if someone is underneath as it comes down.

**Run by a circuit:** touch a wire to the base and the circuit is in charge: `01` up, `10` down, `00` stop at the next
whole block. Then a call button only puts out a 1, from when it's pressed until the lift is there, and a **floor sensor**
(placed like a call button) puts out a 1 while the platform is level with it. That's everything an elevator controller
needs: requests in, position in, motor out.

## Carts and boats

1. Build it as one joined piece, up to 11 blocks each way and 160 blocks, touching nothing but the ground or water.
2. Add a **driver's seat**, facing forward. More seats carry passengers.
3. For land, add at least two **cart wheels**. Without wheels it's a boat, and has to be on water.
4. Right-click the seat to drive: **W** and **S** for speed, **A** and **D** to turn, **Shift** to get out.

A cart climbs steps one block high. When the last person gets out it turns to the nearest right angle and becomes
blocks again. If there's no room, it waits where it is, and you can get back in.

## Commands

`/machines` lists what's moving. Staff can use `/machines stop` to turn everything back into blocks.
