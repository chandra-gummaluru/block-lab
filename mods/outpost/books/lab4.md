# Lab 4: Heating

Now that you can see how cold it is, you need a way to keep the house warm and the greenhouse at the right temperature. The house is the easy part: it just has to stay warm enough to live in. The greenhouse is harder. Once the plane's food runs out, everything you eat will grow in there, and it can freeze on a clear night and overheat on a sunny afternoon. You can't watch it around the clock, so the heating has to look after itself.

There is a furnace to warm the house (the heating stove under the chimney, not one of the furnaces in the cellar), a heater to warm the greenhouse, and vents in the greenhouse roof to let outside air in. To set how warm each place should be, you'll put up three dials: one for the house, one for the greenhouse, and a drift dial for how far the greenhouse may stray from its setting before anything happens. You'll also put up a lamp as a frost light, to warn you whenever it's freezing in the greenhouse. Print the dials and the lamp at the Fabricator. The house dial goes on `set1`, at the left end of the back wall of the house, beside the indoor temperature sensor. The other two go in the greenhouse, on the far wall, either side of the water: the greenhouse dial on `set2` and the drift dial on `dft2`. The lamp goes on `frs2`, outside the greenhouse, beside its door.

The furnace, the heater and the vents each use as much power as any other machine, for as long as they're on. Left on all day and night, they would use up 3 pieces of coal every sol, on top of what keeps the generator's fire going.

Everything is already cabled to the terrace, a shelf of rock on the far side of the greenhouse where you'll build the heating controller. To get there, take the path from the front door past the greenhouse, turn left along its far side, and go up the steps on your right. The cover plates are in the rocks on either side:

![The sensors, dials and outputs cabled to the heating controller.](heating-cabling.png)

There's no power there yet, so start with that. Lay power cable over the ground from the outlet beside the front door to the one in the stone post, at the near side of the terrace, the same way you walk there. That takes about 30 pieces.

## The Sensors and Dials

| Sensor | Signal | Bits | What each value means |
|---|---|---|---|
| Indoor temperature sensor | `tmp1` | 5 | the temperature inside the house in notches, in two's complement, from −15 to 15, as in Lab 3 |
| Greenhouse temperature sensor | `tmp2` | 5 | the same, inside the greenhouse |
| Outdoor temperature sensor | `tmp3` | 5 | the same, outside |
| House dial | `set1` | 4 | the temperature the house should be kept at. It has 16 positions, from 0 to 15 notches. |
| Greenhouse dial | `set2` | 4 | the temperature the greenhouse should be kept at. It has 16 positions, from 0 to 15 notches. |
| Drift dial | `dft2` | 2 | how many notches the greenhouse may drift either side of its target before anything happens. It has 4 positions, from 0 to 3 notches. |

Right-click a dial to turn it to its next position. A new dial goes from 0 to 15. Press R on the drift dial and set it to go up to 3, so that its value has 2 bits.

## How Heat Moves

The temperature outside changes all the time. It's colder at night and in rain or snow, and warmer during the day. The house and the greenhouse always drift toward the temperature outside, and the bigger the difference, the faster they drift. The greenhouse changes much faster than the house: its glass walls don't hold heat well, and on a sunny day the sun warms it even when it's cold outside. Opening the vents lets outside air in, which cools it down when it's colder outside.

The furnace warms the house and the heater warms the greenhouse, but neither is instant.

## The Problem

Design one circuit that reads all three temperature sensors and the three dials, and drives the furnace, the greenhouse heater, the vents and the frost light:

- Light the furnace whenever it's colder inside the house than the house dial says.
- Leave the greenhouse alone while it's within the drift dial's reach of its target, either way.
- If the greenhouse is colder than that, light its heater.
- If the greenhouse is warmer than that, open the vents, but only if it's colder outside than in the greenhouse. If it's warmer outside, opening them won't help, so leave them shut.
- Whenever it's below freezing in the greenhouse, turn on the frost light so someone comes out to cover the plants.

![The heating controller you'll build.](heating.png)

The circuit takes 25 input bits, far too many for a truth table. Every decision here is a comparison between two numbers, and you'll make every comparison the way a computer does: subtract one number from the other and look at the result. Watch out for overflow: 5 bits hold only −16 to 15, and some of these subtractions go further than that.

## Your Tasks

Don't build the heating as one big tangle of gates. Make these smaller parts one at a time, working down the table, and use the parts you've made to build the next ones. There's room for that on the terrace:

1. Build the part, with an input pin for each input and an output pin for each output.
2. Make it a chip, and check that it passes its test bench in the chip tester.
3. Take it down with your pliers, to make room for the next part. You get back half of its materials, as always, so work the design out on paper first.

Only the last one, `heatctl`, gets wired to the cover plates.

| Chip | Inputs | Outputs | What it works out | Test bench |
|---|---|---|---|---|
| `fulladder` | `a`, `b`, `cin` | `s`, `cout` | adds three bits | `lab4_fulladder` |
| `adder5` | `a`, `b` (5 bits each), `cin` | `s` (5 bits), `cout` | adds two 5-bit numbers | `lab4_adder5` |
| `addsub` | `a`, `b` (5 bits each), `sub` | `y` (5 bits), `zero`, `neg`, `ovf` | `a + b` when `sub` is 0 and `a − b` when `sub` is 1, and whether the result is zero, whether it's negative (its top bit), and whether it overflowed, reading `a` and `b` as two's complement | `lab4_addsub` |
| `househeat` | `tmp1`, `set1` | `fur1` | whether to light the furnace | `lab4_house` |
| `greenheat` | `tmp2`, `tmp3`, `set2`, `dft2` | `htr2`, `vnt2`, `frs2` | what the greenhouse needs | `lab4_greenhouse` |
| `heatctl` | all six inputs | `fur1`, `htr2`, `vnt2`, `frs2` | the whole heating: the two chips above, wired together | `lab4_heating` |

Each chip is small enough to reason about on its own, and when something goes wrong you'll know which chip to look in.

## Putting It in Place

Once `heatctl` passes its test bench, clear the terrace and wire the chip up the way you did in Lab 2:

1. Stand with your back to the input plates (`dft2` to `tmp3`), facing the outputs (`frs2` to `vnt2`).
2. Place the chip in the middle of the terrace, in line with `dft2` and `frs2`. It's 6 blocks long and runs to your right.
3. Lay a straight line of wire from each plate to its pin: 10 lines of 5, so print 56.
4. Give it power: run cable from the outlet, at the end of the input plates, to the left end of the chip. That takes 6 pieces.

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] every chip in the table passing its test bench in the chip tester
- [ ] `heatctl` placed and wired to the three temperature sensors, the three dials, the furnace, the greenhouse heater, the vents and the frost light
- [ ] the furnace lit when the house is colder than the house dial, and off once it reaches it
- [ ] the greenhouse left alone while it's within the drift dial of its target
- [ ] the greenhouse heater lit when it drifts too far below its target
- [ ] the vents opening when it drifts too far above its target and it's colder outside, and staying shut when it's warmer outside
- [ ] the frost light on whenever it's below freezing in the greenhouse
- [ ] a comparison that would overflow 5 bits, such as a greenhouse at −15 with a target of 15, still giving the right answer

Everyone in the group should be ready to explain how any of the chips works.
