# Lab 2: Collecting Water

Water is the first thing you need. Each of you drinks a cup every sol (a bucket holds 8 cups). The plane's water won't last forever, and once it's gone you'll drink from the house tank.

There's a lake nearby, but its water has to be filtered before it's safe to drink. Your only filter is a small one, and it's slow: it gives only 2 cups per sol, which is enough to drink but nothing else. It needs looking after as well. As it fills up with grit, it slows down, to 1 cup per sol and eventually to nothing, until someone cleans it by hand. It's on the shore, just up from where the pipe comes out of the lake: right-click it to clean it. Muddy water clogs it much faster.

A tank holds 8 buckets, and tanks put together make one bigger tank. In the cellar there are two, one on top of the other: that's the house tank, and it holds 16. The garden tank in the greenhouse is a single one, so it holds 8. It feeds the channels between the beds, and when it runs dry, so do they. Outside, by the front door, there's a rain barrel, which holds 8 as well. Rain doesn't come often (about once every 5 sols), but when it rains, it pours and fills the barrel quickly. Once the barrel is full, whatever isn't pumped into the tanks is lost.

Pipes run from the lake and the rain barrel to both tanks, with a pump to move the water and four valves to choose where it comes from and where it goes. You can also fill a tank by hand, by right-clicking it with a pail of water. The filter sits on the lake line. The pipes are glass, so you can see the water run through them. Sensors report how much water is in each tank and the barrel, whether it's raining, whether the filter is clogged, and whether the lake is muddy or frozen. You'll put up a warning light to tell you when the house is running low and nothing can refill it. The warning light is a lamp from the Fabricator. Hang it on the cover plate named `low1`, on the cellar wall beside the house tank, and right-click it to change its colour.

![The water system. Here the rain barrel is filling the house tank.](water-system.png)

Everything is already cabled to the cellar, where the water controller will go. To get there, climb down the ladder beside the front door, through the hatch. Each cable ends in a cover plate on the wall, with the signal's name on it. The first three letters of a name say what the signal is, and the number says where the thing it belongs to is:

| Number | Where |
|---|---|
| 1 | the house and its cellar |
| 2 | the greenhouse |
| 3 | outdoors, around the house |
| 4 | the lake |
| 5 | the yard |

So `lvl1` is the level of the house tank, and `lvl2` is the level of the tank in the greenhouse. A signal has the same name everywhere: on the plate at each end of its cable, on your chip's pins, and in this book.

In the cellar, what the controller reads is on one side of the room, and what it drives is on the other, in the same order as the pins of the finished chip. The furnaces are at one end of the room. The pump, the valves and the house tank are through the opening at the other end. To see what a cable is connected to, look at its plate and press N or the middle mouse button. Every tank, sensor and machine has just one pin: copper if a value comes out of it, silver if one goes in. If the value has several bits, they all go through that one pin and along one wire.

![The sensors and outputs cabled to the water controller.](water-cabling.png)

## The Sensors

| Sensor | Signal | Bits | What each value means |
|---|---|---|---|
| House tank | `lvl1` | 4 | how many buckets are in the tank, from 0000 (0) to 1111 (15). It holds 16, so 1111 means 15 or 16. |
| Garden tank | `lvl2` | 3 | how many buckets are in the tank, from 000 (0) to 111 (7). It holds 8, so 111 means 7 or 8. |
| Rain barrel | `lvl3` | 3 | how many buckets are in the barrel, from 000 (0) to 111 (7). It holds 8, so 111 means 7 or 8. |
| Filter | `clg4` | 1 | 0: the filter is clean enough to use. 1: it's clogged and needs cleaning. |
| Turbidity sensor | `mud4` | 1 | 0: the lake is clear. 1: it's muddy. |
| Ice sensor | `ice4` | 1 | 0: the intake is flowing. 1: it has iced over. |
| Rain sensor | `wet3` | 1 | 0: it's dry. 1: it's raining or snowing. |
| Battery | `bat1` | 3 | how many of the bars on its front are lit, from 000 (0) to 110 (6). It's never 111. It takes a new reading every 5 seconds. |

To look at the bits of a value one at a time, use a Splitter: it takes one wide value in at the back, and gives out each of its bits at the front, with the highest bit on the left. One Splitter is one bit wide, so put as many side by side as the value has bits: three in a row for a 3-bit reading.

The rules below use these words for how much water there is:

| | House tank | Garden tank | Rain barrel |
|---|---|---|---|
| Empty | 0 buckets | 0 buckets | 0 buckets |
| Low | 1 to 7 buckets | 1 to 3 buckets | |
| OK | 8 to 14 buckets | 4 to 6 buckets | |
| Full | 15 or 16 buckets | 7 or 8 buckets | |
| Has water | | | 1 to 8 buckets |

## The Problem

Design one circuit that reads every sensor and drives the pump, the warning light and all four valves:

- Use the rain barrel whenever it has water.
- Use the lake only once the barrel is empty, and only while the lake is clear, the intake isn't frozen, the filter isn't clogged and it isn't raining.
- If the house tank is empty or low, fill it until it's OK.
- Once the house tank is at least OK, fill the garden tank if it's empty or low, until it's OK too.
- Once both tanks are at least OK, top the house tank up until it's full.
- Once the house tank is full, top the garden tank up until it's full too.
- If neither tank needs water, or there's nowhere to get it from, leave the pump off.
- While the pump runs, open one source valve (the barrel's or the lake's, whichever the water is coming from) and one tank valve (the house's or the garden's, whichever it's going to). Never open both source valves, or the barrel will drain into the lake, and never open both tank valves.
- While the pump is off, keep every valve shut. (You can also turn a valve by hand by right-clicking it, to try the pipes out. It stays that way until the value on its wire changes.)
- Turn on the warning light whenever the house tank is low or empty and neither the barrel nor the lake can supply it, so you know to start rationing water.

![The water controller you'll build.](water-controller.png)

The circuit takes 14 input bits, so its truth table would have 16,384 rows: far too many to write out. Work with Boolean expressions instead. Not every output depends on every input, and working out which bits matter to which output is part of the job.

### Saving coal

There's a second, much smaller problem down here. Keeping the generator's fire going burns half a piece of coal every sol, even if all it does is run a few gates. The battery loses nothing. So it's cheaper to run on the battery, and only bring the generator in now and then to fill it up.

The breaker can do that for you. A 1 on `brk1` cuts the generator off, just as its lever does, and a 0 joins it again. Design a circuit that reads the battery and drives the breaker:

- While the battery has 3 bars or more, cut the generator off.
- While it has fewer than 3, join it, so that the battery fills and nothing goes dark.

![The battery and the breaker cabled to the second controller.](power-cabling.png)

Around 3 bars, the breaker will switch back and forth every so often. To do better, the circuit would have to remember whether it was filling the battery or using it, and you'll only learn to build circuits that remember in Lab 5.

If the power ever goes out, every gate's output is 0, so the breaker joins the generator again by itself. That's why it's a 1 that cuts it off, and not a 0.

## Your Tasks

Don't build the water controller as one big tangle of gates. Make these smaller parts one at a time, working down the table, and use the parts you've made to build the next ones. There's room for that on the cellar floor:

1. Build the part, with an input pin for each input and an output pin for each output.
2. Make it a chip, and check that it passes its test bench in the chip tester.
3. Take it down with your pliers, to make room for the next part. You get back half of its materials, as always, so work the design out on paper first.

Only `waterctl` and `powerctl` get wired to the cover plates.

| Chip | Inputs | Outputs | What it works out | Test bench |
|---|---|---|---|---|
| `mux2` | `a`, `b`, `s` | `y` | a 2-to-1 multiplexer: `y` is `a` when `s` is 0, and `b` when `s` is 1 | `lab2_mux` |
| `demux2` | `x`, `s` | `y0`, `y1` | a 1-to-2 demultiplexer: `x` goes out on `y0` when `s` is 0, and on `y1` when `s` is 1; the other output stays 0 | `lab2_demux` |
| `housestate` | `lvl1` (4 bits) | `hneeds`, `hfull` | whether the house tank needs water (low or empty), and whether it's full | `lab2_house` |
| `gardenstate` | `lvl2` (3 bits) | `gneeds`, `gfull` | the same for the garden tank | `lab2_garden` |
| `sources` | `lvl3` (3 bits), `mud4`, `clg4`, `ice4`, `wet3` | `barrelok`, `lakeok` | whether the barrel has water, and whether the lake can be used | `lab2_sources` |
| `pumpctl` | `hneeds`, `hfull`, `gneeds`, `gfull`, `barrelok`, `lakeok` | `pmp1`, `low1`, `tohouse` | whether the pump runs, whether the warning light is on, and whether the water is for the house (1) or the garden (0) | `lab2_pump` |
| `valvectl` | `pmp1`, `tohouse`, `barrelok` | `vlv1`, `vlv2`, `vlv3`, `vlv4` | which valves to open | `lab2_valves` |
| `waterctl` | `lvl1`, `lvl2`, `lvl3`, `mud4`, `clg4`, `ice4`, `wet3` | `pmp1`, `low1`, `vlv1`, `vlv2`, `vlv3`, `vlv4` | the whole system: the chips above, wired together | `lab2_waterctl` |
| `powerctl` | `bat1` (3 bits) | `brk1` | whether to cut the generator off. `bat1` is never 7, so it doesn't matter what it does then. | `lab2_power` |

Each chip is small enough to reason about on its own, and when something goes wrong you'll know which chip to look in.

## Putting It in Place

Once `waterctl` and `powerctl` pass their test benches, clear the floor of the cellar with your pliers and put the chips in:

1. Stand with your back to the input plates (`clg4` to `bat1`), facing the outputs (`low1` to `brk1`).
2. Place `waterctl` in the middle of the room, in line with `clg4` and `low1`. It's 7 blocks long and runs to your right, so every pin ends up straight across from its own plate.
3. Place `powerctl` right beside it, at its right end. It's 1 block long, and it's in line with `bat1` and `brk1`.
4. Lay a straight line of wire from each plate to its pin. The lines are right beside each other, but they don't join. There are 15 lines of 4, so print 64 wires.
5. Give them power: run cable from the outlet, at the end of the input plates, to the left end of `waterctl`. That takes 5 pieces. It goes through to `powerctl` by itself.
6. Leave the breaker's lever on: the generator is joined only while the lever is on and `brk1` is 0.
7. Look at a few of the plates and press I, to check that the values make sense.

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] every chip in the table passing its test bench in the chip tester
- [ ] `waterctl` placed in the cellar and wired to every sensor, the pump, the four valves and the warning light
- [ ] the house tank filling from the barrel when it's low, and from the lake once the barrel is empty
- [ ] the garden tank filling only once the house tank is at least OK
- [ ] the lake left alone when it's muddy, frozen or raining, or the filter is clogged
- [ ] the house tank topping up to full once both tanks are OK, then the garden tank topping up to full
- [ ] the pump stopping once both tanks are full
- [ ] the warning light coming on when the house needs water and nothing can supply it
- [ ] `powerctl` cutting the generator off while the battery has 3 bars or more, and joining it when it has fewer

Everyone in the group should be ready to explain how any of the chips works.
