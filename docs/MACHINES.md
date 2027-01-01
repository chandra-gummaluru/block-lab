# Machines

Machines (`blocklab/builtin/machines`) make groups of blocks move: water wheels, windmills, pulleys, lifts, carts and boats. Wheels can also
lift water into troughs and make electricity. At rest a machine is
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
| Wind | At least 4 wool blocks as sails, in the open with nothing above. In clear weather the wind drops now and then and sails stop for a minute or two; in rain and storms there's always enough. `/machines` says how it's blowing. |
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

### Lifting water: troughs

A turning wheel with buckets lifts water. Its rim has to reach water at the bottom, and a **trough** has to be one or two
blocks to the side of it, near the top. A ready-made water wheel has buckets; a wheel you build needs pails on it.

- Water runs along troughs that touch, and down to a trough or an empty pail that's beside the last one and one lower.
- When the wheel stops, the troughs dry up. So to set a problem where the water has to be got going, leave the wheel's
  brake on (right-click it), or jam a block inside it.
- Running water in a trough waters soil within 4 blocks, and you can drink or fill flasks and pails from it.

### Electricity: the generator

Put a **generator** on a windmill's or water wheel's shaft. It lights up while it's turning. (A motor can't turn one.)

That's enough for most things: circuits get their power from a coal generator or a battery (see [MODS.md](MODS.md)). `/machines power on` (staff) makes every circuit in the world work only while a
generator is turning: when it stops, every wire reads 0, and flip-flops keep what they remember until the power is back.
In the template, the command reaches every group's copy too. `/machines power off` goes back. The chip tester and the
computer don't need power.

## Pulleys

1. Hang a **pulley** from a beam, its front facing where the crank will be. Whatever is right under it hangs on its rope.
2. Put a **crank** lower down, within 6 blocks. Right-click it to let the rope out, and again to wind it in; right-click
   while it's moving to stop. (Right-clicking the pulley does the same, without a crank.)

It lifts anything loose: up to 27 joined blocks, but not chests. With nothing on it, the hook goes down, and picks up what it
lands on when it comes up. It stops at the ground, at the water, and above anyone standing underneath. A wire touching the
pulley or the crank takes over: `01` up, `10` down, `00` stop.

**Pails** (made at the carpenter's bench) fill when water reaches them, however it gets there: on a rope, on a lift, from a
trough, placed beside water, or dipped in by hand. A full one fills 4 flasks.

`/machines well` (staff) builds a stone well in front of you, with a pail, a pulley and a crank. `/machines well X Y Z`
builds it with its middle on that ground block, and `/machines well undo` puts back what was there.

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

## Rowing boats

A **rowing boat** (5 planks and 2 sticks) seats four, and a **cargo boat** (a rowing boat and a chest) seats two and has a hold of 27 slots. Right-click
water to put one down: it needs three blocks of open water each way. Right-click it to get in, and the first one in rows. Right-click the hold to open it.
Hit it while nobody is in it to pick it up, with whatever was in the hold. They never turn into blocks.

## Carts and boats made of blocks

1. Build it as one joined piece, up to 11 blocks each way and 160 blocks, touching nothing but the ground or water.
2. Add a **driver's seat**, facing forward. More seats carry passengers.
3. For land, add at least two **cart wheels**. Without wheels it's a boat, and has to be on water.
4. Right-click the seat to drive: **W** and **S** for speed, **A** and **D** to turn, **Shift** to get out.

A cart climbs steps one block high. When the last person gets out it turns to the nearest right angle and becomes
blocks again. If there's no room, it waits where it is, and you can get back in. What's in a chest on board goes along with it.

## Conveyor belts, hoppers and sorters

Things on the ground are the same ones for everybody: throw something to somebody and they can pick it up.

- A **conveyor belt** carries what's dropped on it the way you were looking when you placed it: round corners onto another belt, up onto one that's a
  block higher, and off the end. Things wait in line when something is in the way. A belt that leads to a chest, a barrel, a furnace or a hopper puts
  things in it. Wire: `01` forward, `10` back, `00` stop. A wire at any belt of a line runs the whole line.
- A **hopper** takes in what falls on it, and whatever is in the box over it, and passes it on underneath: into a box, onto a belt, or
  out onto the ground. From a furnace it takes only what's done. A furnace that a hopper fills starts by itself, when it has eight pieces of ore or
  no more has come for five seconds. Wire: `0` stops it. It waits while somebody has the box open.
- A **sorter** in a line of belts sends things straight on, left or right. Right-click it and put one of each kind in its squares: what's in the
  left three goes left, what's in the right three goes right. Or run it by a circuit: `00` straight on, `01` left, `10` right.
- An **item sensor** beside a belt, facing it, puts out a 1 while something is in front of it. Right-click it to choose what it looks for.

They're in `blocklab/builtin/machines/belts.py`, and things on the ground in `blocklab/drops.py`.

## Pistons

A **piston** pushes what's in front of it one block along: up to eight blocks in a row, and whoever and whatever is in the way. A 1 on its wire pushes, a 0
draws back, with the nearest block. Without a wire, right-click it. Placed on a floor it pushes up. It doesn't move chests, machines, doors or other
parts that hold something.

## Rails

Rails (`blocklab/builtin/rails`) join the ones beside them and bend by themselves, also a block up or down.

- Put a **rail cart** or a **handcar** on a rail. Right-click to get in, **Shift** to get out, left-click an empty one to pick it up. A cart with a load
  can't be sat in: a right-click gives it a shove.
- The handcar is for two: press **Space** in turn. Together it reaches 10 blocks a second, alone about 3.
- A **rail switch** goes straight on or to a side: right-click it, or a wire (1 turns off). A cart that comes in from the side runs through.
- A **rail station** stops a cart. A 1 on its wire, or a right-click, sends it on.
- A **rail sensor** gives a 1 while a cart is on the rail in front of it.
- A **hopper** one or two blocks above a cart that stands still fills it (9 stacks), and one right under it empties it.

Carts run on for a long way, slow down uphill, and stop at each other and at the end of the track.

## Commands

`/machines` lists what's moving. Staff can use `/machines stop` to turn everything back into blocks.
