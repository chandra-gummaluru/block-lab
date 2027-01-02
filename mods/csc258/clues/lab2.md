=== names | Wiring diagram | What the names mean
The letters say what it is, and the number says where:

| | |
|---|---|
| 1 | the house and its cellar |
| 2 | the greenhouse |
| 3 | outdoors, by the house |
| 4 | the lake |
| 5 | the yard |

A chip's pins have the same names as the cables they go to.

What comes in is on the wall by the generator. What goes out is on the wall across from it.

=== tanks | Machine labels | Tanks
**WATER TANKS**

| | House | Garden |
|---|---|---|
| Name | `lvl1` | `lvl2` |
| Holds | 16 buckets | 8 buckets |
| Bits | 4 | 3 |
| Empty | 0 | 0 |
| Low | 1 to 7 | 1 to 3 |
| OK | 8 to 14 | 4 to 6 |
| Full | 15, 16 | 7, 8 |

The value is the number of whole buckets. It has no room for the last one, so a full tank reads all 1s.

=== barrel | Machine labels | Rain barrel
**RAIN BARREL**

Holds 8 buckets. `lvl3`, 3 bits: how many are in it. A full one reads 111.

Fills fast when it rains. What doesn't fit runs off.

The rain sensor is `wet3`: 1 while it rains or snows.

=== lake | Machine labels | Lake line
**FILTER, INTAKE AND SENSORS**

| | |
|---|---|
| `mud4` | 1: the lake is muddy |
| `clg4` | 1: the filter is clogged |
| `ice4` | 1: the intake is frozen |

Don't pump if any of them is 1, or in the rain: it washes mud in.

The filter is on the shore. Right-click it to clean it.

=== valves | Machine labels | Pump and valves
**PUMP AND VALVES**

| | |
|---|---|
| `pmp1` | pump |
| `vlv1` | to the house tank |
| `vlv2` | to the garden tank |
| `vlv3` | from the rain barrel |
| `vlv4` | from the lake |

1 runs the pump, or opens a valve.

While the pump runs, open one source and one tank. Two sources: the barrel drains into the lake. Two tanks: neither fills.

While it's off, keep every valve shut.

=== water-first | Crew notebook | Who gets water first
What we agreed:

- Rain first. The lake only when the barrel is empty.
- If the house tank is low or empty, it gets the water, until it's OK.
- Then the garden, if it's low or empty, until it's OK.
- Then the house until it's full, and then the garden until it's full.
- If nobody needs any, or there's none to be had, the pump stays off.

If the house is low or empty and there's nothing to fill it from, we want a light on `low1`, beside the tank.

=== chips | Wiring handbook | Chips
A circuit that works can become a single part, a **chip**:

1. Give it an input pin for each input and an output pin for each output. R sets a pin's name and how many bits it has.
2. Print a Circuit Chipper, which costs nothing, and put it against the circuit. Right-click it and give the chip a name.
3. It makes a chip if you're carrying the materials for every part in it. Or ask for a schematic, which is free, and print the chip from that.

A chip's pins are in alphabetical order, from left to right as you place it: inputs toward you, outputs away. It takes power at either end, like a gate.

Use the Chipper again with the same name, and every chip of that name changes.

A **splitter** takes a wide value apart into bits, and a **combiner** puts bits together. Each is one bit wide: put them side by side, with the highest bit on the left.

=== bench | Machine labels | Chip tester
**CHIP TESTER**

Put a chip in it, and give it the word from the computer: `test`, and the name of a test. On its own, the word lists every test there is.

Green: the chip does what it should. Red: it doesn't, and the computer says where it went wrong.

The pins have to have the names on the drawing.

=== water-parts | Drawings: water | Sheet 1: the parts
| Chip | In | Out |
|---|---|---|
| `mux2` | `a`, `b`, `s` | `y` |
| `demux2` | `x`, `s` | `y0`, `y1` |
| `housestate` | `lvl1` (4) | `hneeds`, `hfull` |
| `gardenstate` | `lvl2` (3) | `gneeds`, `gfull` |
| `sources` | `lvl3` (3), `mud4`, `clg4`, `ice4`, `wet3` | `barrelok`, `lakeok` |

- `mux2`: `y` is `a` when `s` is 0, and `b` when it's 1.
- `demux2`: `x` goes to `y0` when `s` is 0, and to `y1` when it's 1. The other one is 0.
- *needs*: low or empty.
- *ok*: there's water to be had there. The lake isn't ok while there's any in the barrel.

=== water-control | Drawings: water | Sheet 2: the controller
| Chip | In | Out |
|---|---|---|
| `pumpctl` | `hneeds`, `hfull`, `gneeds`, `gfull`, `barrelok`, `lakeok` | `pmp1`, `low1`, `tohouse` |
| `valvectl` | `pmp1`, `tohouse`, `barrelok` | `vlv1`, `vlv2`, `vlv3`, `vlv4` |
| `waterctl` | `lvl1`, `lvl2`, `lvl3`, `mud4`, `clg4`, `ice4`, `wet3` | `pmp1`, `low1`, `vlv1` to `vlv4` |

`tohouse` is 1 when the water is for the house, and 0 when it's for the garden.

`waterctl` is all the others, wired together. It reads 14 bits. Don't try to write out that truth table.

=== place-chip | Drawings: water | Sheet 3: where it goes
The plates are in the order of the chip's pins.

Stand with your back to the inputs. The chip goes in the middle of the room and runs to your right, with its first pin in line with the first plate. Then every wire is a straight line.

- `waterctl` starts in line with `clg4` and `low1`. It's 7 blocks long.
- `powerctl` goes right after it, in line with `bat1` and `brk1`. Power goes through from one to the other.

That takes 15 lines of 4 wires, and 5 pieces of power cable from the outlet.

=== coal-saving | Crew notebook | Saving coal
The generator's fire burns half a piece every sol, even if all it does is run a few gates. The battery loses nothing. So run on the battery, and only let the generator in when it's getting low.

`bat1` says how many bars are lit, 3 bits, 0 to 6. A 1 on `brk1` cuts the generator off.

Cut it off while there are 3 bars or more. That's the chip `powerctl`, with `bat1` in and `brk1` out. Leave the lever up.

*Why isn't it a 1 that joins it? Think of what every gate puts out when the power fails.*
