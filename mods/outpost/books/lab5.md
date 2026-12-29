# Lab 5: SOS

Planes sometimes pass high over the valley at night, and the beacon you set up on the deck in Lab 1 is the only way they'll know you're here. You could flash SOS on it by hand, but nobody can stay up all night, every night, in case a plane goes by. The beacon has to signal by itself.

SOS in Morse code is three short flashes, three long flashes, then three short flashes again. Time is measured in *units*. A short flash lasts 1 unit and a long flash lasts 3, with 1 unit of dark between flashes in the same letter and 3 units of dark between letters. After each SOS, the beacon stays dark for a while before it starts again. That makes a pattern 40 units long, which repeats all night:

![The SOS pattern, 40 units long.](sos-pattern.png)

Written as bits, 1 for light and 0 for dark, from unit 0 to unit 39:

```
1010100011101110111000101010000000000000
```

The beacon light is already on the deck, and the switch from Lab 1 is inside the house. A daylight sensor behind the house tells you when it's dark. You'll add a clock to time the flashes, which you can print at the Fabricator.

Everything is already cabled to the lookout on the hill, where you'll build the SOS circuit. To get there, take the path round the back of the house and carry on up the hill. The cover plates are in the rocks on either side:

![The daylight sensor, switch and clock cabled to the SOS circuit.](sos-cabling.png)

There's no power there yet, so start with that. Lay power cable over the ground from the outlet on the back wall of the house to the one in the stone post, at the near side of the lookout. That takes about 15 pieces, or fewer if you start from cable you've already laid.

## The Inputs

| Sensor | Signal | Bits | What each value means |
|---|---|---|---|
| Daylight sensor | `day3` | 1 | 1 during the day, 0 at night |
| Switch | `swt1` | 1 | 1 to let the beacon run, 0 to keep it off |
| Clock | `clk` | 1 | ticks steadily. Everything in the circuit changes on a tick: when `clk` goes from 0 to 1. Press R while looking at the clock to set how fast it ticks. |

## The Problem

Design the circuit that flashes SOS on the beacon light:

- While the switch is on and it's dark, flash the SOS pattern over and over, without stopping.
- One unit of the pattern lasts 4 ticks of the clock.
- During the day, or while the switch is off, keep the light off, and get ready to start again from the beginning of the pattern.

![The SOS circuit you'll build.](sos.png)

Unlike everything you've built so far, this circuit has to remember. Whether the light should be on depends on where it is in the pattern, and that depends on everything that has happened since it started. That memory lives in flip-flops, which take in a new value only on a tick of the clock and hold it until the next. A D flip-flop takes `d` at the back of its left block and `clk` at the back of its right one, and puts out `q` at the front; it works on values of any width, so one flip-flop can hold a whole 8-bit value.

The pattern itself can live in a shift register: a row of flip-flops that pass their values along one place on each step. Join the end of the row back to the start, and the pattern goes round and round.

## Your Tasks

Don't build the circuit as one big tangle of gates. Make these smaller parts one at a time, working down the table, and use the parts you've made to build the next ones. There's room for that at the lookout:

1. Build the part, with an input pin for each input and an output pin for each output.
2. Make it a chip, and check that it passes its test bench in the chip tester.
3. Take it down with your pliers, to make room for the next part. You get back half of its materials, as always, so work the design out on paper first.

Only the last one, `sos`, gets wired to the cover plates.

A test bench works the clock for you, so leave the clock out of your chips: give each one a `clk` input pin instead.

| Chip | Inputs | Outputs | What it works out | Test bench |
|---|---|---|---|---|
| `reg8` | `d` (8 bits), `load`, `clk` | `q` (8 bits) | a register: on each tick, `q` takes the value of `d` if `load` is 1, and keeps its value otherwise. Build it from a D flip-flop and a 2-to-1 multiplexer like your `mux2`, 8 bits wide. | `lab5_reg` |
| `counter4` | `inc`, `clr`, `clk` | `n` (4 bits) | a counter: on each tick, `n` goes back to 0 if `clr` is 1, goes up by 1 (from 15 back to 0) if `inc` is 1, and otherwise stays the same. Use your `adder5` from Lab 4 to add the 1. | `lab5_counter` |
| `divider` | `run`, `clk` | `step` | `step` is 1 for one tick in every 4 while `run` is 1, so the pattern moves on once per unit. Build it from a `counter4` that counts while `run` is 1 and goes back to 0 while it's 0. `step` is 1 when `run` is 1 and the count is 3. | `lab5_divider` |
| `shift8` | `in`, `d` (8 bits), `load`, `shift`, `clk` | `q` (8 bits), `out` | a shift register: on each tick, it takes the value of `d` if `load` is 1. Otherwise, if `shift` is 1, every bit moves up one place, `in` comes in at the bottom (bit 0), and the top bit (bit 7) leaves through `out`. `out` is always bit 7 of `q`. | `lab5_shift` |
| `ring40` | `load`, `shift`, `clk` | `bit` | five `shift8`s joined into a ring 40 bits long. `load` fills it with the SOS pattern, `shift` moves it on one unit, and `bit` is the unit at the front. | `lab5_ring` |
| `sos` | `day3`, `swt1`, `clk` | `bcn3` | the whole circuit: a `divider` and a `ring40`, wired together | `lab5_sos` |

For `ring40`, number the five `shift8`s 1 to 5 from the front. Each one's `in` comes from the `out` of the one after it, and the last one's `in` comes from the first one's `out`. Its `bit` is the first one's `out`. Loading puts unit 0 of the pattern at the front, so the first `shift8` holds units 0 to 7, with unit 0 in bit 7, the second holds units 8 to 15, and so on:

| `shift8` | Units | Value to load |
|---|---|---|
| 1 | 0 to 7 | 10101000 (0xA8) |
| 2 | 8 to 15 | 11101110 (0xEE) |
| 3 | 16 to 23 | 11100010 (0xE2) |
| 4 | 24 to 31 | 10100000 (0xA0) |
| 5 | 32 to 39 | 00000000 (0x00) |

Each chip is small enough to reason about on its own, and when something goes wrong you'll know which chip to look in.

## Putting It in Place

Once `sos` passes its test bench:

1. In the house, look at your switch and wire from Lab 1. The switch is on the plate for its own cable, `swt1`, and the wire joins it to `bcn3`, the cable for the beacon light. With pliers, take out the wire right above the switch. The switch is now connected only to its own cable, and the light only to its own.
2. Take the chip and a clock up to the lookout, and clear the floor. Stand with your back to the input plates (`day3` and `swt1`), facing the output (`bcn3`) and the lake.
3. Place the chip in the middle, in line with `bcn3`. It's 3 blocks long and runs to your right. Its first pin is `clk`, then `day3`, then `swt1`.
4. The clock has no cable. Place it right behind the `clk` pin, facing the same way as the chip.
5. Lay a straight line of wire from each plate to its pin: 3 lines of 7, so print 24.
6. Give it power: run cable from the outlet, at the end of the input plates, to the left end of the chip. That takes 8 pieces.
7. Turn the switch in the house on, and wait for night.

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] every chip in the table passing its test bench in the chip tester
- [ ] `sos` placed and wired to the daylight sensor, the switch, the clock and the beacon light
- [ ] the beacon flashing SOS at night, with the right timing: short, long and pause
- [ ] the pattern repeating over and over, with the long pause between calls
- [ ] the beacon staying dark during the day, and while the switch is off
- [ ] the pattern starting from the beginning when you turn the switch back on

Everyone in the group should be ready to explain how any of the chips works.
