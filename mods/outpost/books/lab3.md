# Lab 3: Monitoring the Weather

Winter is coming, and before you can keep the house warm and the greenhouse alive, you need to know how cold it is, inside and out. Temperature is measured in *notches*. Water freezes at 0 notches: above that, rain falls and the lake flows; below it, it snows and the lake ices over.

There are three temperature sensors: one outside, one inside the house and one in the greenhouse. On the back wall of the house, across from the door, is an empty temperature display: five cover plates in a row, beside the indoor temperature sensor. Print a dial and four 7-segment displays at the Fabricator, and hang them on it, from left to right:

- the dial on `sel1`, to choose which temperature to show
- a display on `lbl1`, to say which one you're looking at
- displays on `sgn1`, `ten1` and `one1`, for the reading itself: the minus sign, the tens and the ones

Everything is already cabled to the weather station, a wide clearing behind the house, where you'll build your circuit. To get there, take the path round the back of the house to the mast with a white flag. The cover plates are in the rocks on either side of the clearing:

![The sensors, dial and displays cabled to the weather station.](weather-cabling.png)

There's no power there yet, so start with that. Take some power cable from the chest in the cellar, and lay it over the ground from the outlet on the back wall of the house to the one in the stone post, at the near side of the clearing. That takes about 9 pieces. The light on both outlets in the clearing turns green.

## The Sensors and the Dial

| Sensor | Signal | Bits | What each value means |
|---|---|---|---|
| Outdoor temperature sensor | `tmp3` | 5 | the temperature in notches, in two's complement: 00000 is 0, 01111 is 15, 11111 is −1 and 10001 is −15. It always reads between −15 and 15. |
| Indoor temperature sensor | `tmp1` | 5 | the same, for inside the house |
| Greenhouse temperature sensor | `tmp2` | 5 | the same, for inside the greenhouse |
| Dial | `sel1` | 2 | the dial's position: 00 for outside, 01 for inside, 10 for the greenhouse. Press R on the dial and set it to go up to 2, so it has only three positions and never reads 11. Right-click it to turn it. |

## The Displays

A 7-segment display has seven segments, numbered 0 to 6. It faces you when you place it, and takes one 7-bit value from a wire behind it: bit *i* of that value lights segment *i*.

![The seven segments of a display, numbered 0 to 6.](seven-segment.png)

The sign display and the tens display are the same part, but each takes a single bit. Right-click a display once to make it a sign display: a 1 lights its minus (segment 6). Right-click it again for a tens display: a 1 lights its 1 (segments 1 and 2).

Show the digits and the labels with these segments:

| Shows | Segments lit | Value (6 down to 0) |
|---|---|---|
| 0 | 0, 1, 2, 3, 4, 5 | 0111111 |
| 1 | 1, 2 | 0000110 |
| 2 | 0, 1, 3, 4, 6 | 1011011 |
| 3 | 0, 1, 2, 3, 6 | 1001111 |
| 4 | 1, 2, 5, 6 | 1100110 |
| 5 | 0, 2, 3, 5, 6 | 1101101 |
| 6 | 0, 2, 3, 4, 5, 6 | 1111101 |
| 7 | 0, 1, 2 | 0000111 |
| 8 | all seven | 1111111 |
| 9 | 0, 1, 2, 3, 5, 6 | 1101111 |
| o (outside) | 2, 3, 4, 6 | 1011100 |
| i (inside) | 4 | 0010000 |
| G (greenhouse) | 0, 2, 3, 4, 5 | 0111101 |

## The Problem

Design one circuit that reads all three temperature sensors and the dial, and drives the displays:

- Turn the dial to pick which temperature is showing.
- The display beside the dial shows which one you're looking at: o for outside, i for inside and G for the greenhouse. (A lowercase g would look just like a 9.)
- Readings are written the ordinary way, in tens and ones: 12 is a 1 and a 2. No one wants to see 07, so leave the tens display dark for anything under 10.
- Below freezing, light the sign display's minus and show how many notches below zero it is: −15 is a minus, a 1 and a 5. Otherwise, including at 0, leave the sign display dark.

![The weather station you'll build.](station.png)

The circuit takes 17 input bits: a truth table of 131,072 rows, far too big to write out.

## Your Tasks

Don't build the station as one big tangle of gates. Make these smaller parts one at a time, working down the table, and use the parts you've made to build the next ones. There's room for that in the clearing:

1. Build the part, with an input pin for each input and an output pin for each output.
2. Make it a chip, and check that it passes its test bench in the chip tester.
3. Take it down with your pliers, to make room for the next part. You get back half of its materials, as always, so work the design out on paper first.

Only the last one, `station`, gets wired to the cover plates.

| Chip | Inputs | Outputs | What it works out | Test bench |
|---|---|---|---|---|
| `mux4` | `a`, `b`, `c`, `d` (5 bits each), `s` (2 bits) | `y` (5 bits) | a 4-to-1 multiplexer: `y` is `a` when `s` is 0, `b` when it's 1, `c` when it's 2 and `d` when it's 3. Build it from three 2-to-1 multiplexers like your Lab 2 `mux2`, made 5 bits wide. | `lab3_mux4` |
| `signmag` | `t` (5 bits) | `neg`, `mag` (4 bits) | splits a temperature into its sign (`neg` is 1 below zero) and how many notches it is from zero | `lab3_signmag` |
| `tensones` | `v` (4 bits) | `ten`, `ones` (4 bits) | splits a number from 0 to 15 into its tens (`ten` is 1 for 10 and up) and its ones digit, 0 to 9 | `lab3_tensones` |
| `digit` | `v` (4 bits) | `d` (7 bits) | which segments to light to show `v` as 0 to 9. `v` is never more than 9, so it doesn't matter what it does for 10 to 15. | `lab3_digit` |
| `label` | `s` (2 bits) | `l` (7 bits) | which segments to light to show o, i or G. `s` is never 3, so it doesn't matter what it does then. | `lab3_label` |
| `station` | `sel1`, `tmp3`, `tmp1`, `tmp2` | `lbl1` (7 bits), `sgn1`, `ten1`, `one1` (7 bits) | the whole display board: the chips above, wired together. `lbl1` drives the display beside the dial, `sgn1` the sign display, `ten1` the tens display and `one1` the ones display. | `lab3_station` |

A Combiner puts single bits together into one wide value: it has an input for each bit at the back, and one wide output at the front. A Splitter does the opposite: it takes one wide value in at the back, and gives out each of its bits at the front. One block is one bit: put several side by side and they join into one, with the highest bit on the left. The bars on top climb toward it, and the notch is at the low end. Taking a block out makes it narrower. As with a chip, the pins are next to each other, and wires laid side by side from them stay apart. You'll need these parts to build the 7-bit outputs from single bits, and to take the bits of a reading apart.

![A 4-bit splitter and a 4-bit combiner, from the side with a leg for each bit.](splitter-combiner.png)

Gates work on every bit of a wide value at once: an AND gate with two 5-bit inputs gives a 5-bit output. But a 1-bit value meets only the lowest bit of a wider one, so to use a select bit with 5-bit values, first copy it into all five bits: wire it to all five inputs of a 5-bit Combiner (five in a row).

Each chip is small enough to reason about on its own, and when something goes wrong you'll know which chip to look in.

## Putting It in Place

Once `station` passes its test bench, clear the floor of the weather station and wire the chip up the way you did in Lab 2:

1. Stand with your back to the input plates (`sel1` to `tmp3`), facing the outputs (`lbl1` to `ten1`) and the house.
2. Place the chip in the middle of the clearing, in line with `sel1` and `lbl1`. It's 4 blocks long and runs to your right. Leave 8 blocks behind it and 9 in front.
3. Lay a straight line of wire from each plate to its pin: 4 lines of 8 and 4 lines of 9, so print 72.
4. Give it power: run cable from the outlet, at the end of the input plates, to the left end of the chip. That takes 9 pieces.

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] every chip in the table passing its test bench in the chip tester
- [ ] `station` placed and wired to all three temperature sensors, the dial and all four displays
- [ ] the dial changing the reading, with o, i or G beside it to match
- [ ] a reading under 10 with the tens display dark, and one of 10 or more with a 1
- [ ] a reading below freezing with the minus sign, such as −15 shown as a minus, a 1 and a 5
- [ ] 0 shown with no minus sign

Everyone in the group should be ready to explain how any of the chips works.
