=== by-hand | Crew notebook | The trial run
Worked the machine by hand today, one lever at a time.

Cast the line. Waited. The float dipped, but it came straight back up. Waited some more. It went under again, and this time it stayed down, so I reeled in. Halfway, the line caught on something and wouldn't come. Ran the cutter and lost the hook.

I can't do this all winter. Nobody can.

=== states | Machine labels | Fishing machine
**FISHING MACHINE: ONE THING AT A TIME**

| | | |
|---|---|---|
| 0 | Idle | everything off |
| 1 | Cast | `arm5` swings the line out |
| 2 | Wait | everything off, watch the float |
| 3 | Strike | everything off, is it a real bite? |
| 4 | Reel | `rel5` winds it in |
| 5 | Store | `cht5` drops the fish in the store and baits the hook |
| 6 | Cut | `cut5` cuts the line free |

Store and Cut take one tick each, and then it's Idle again.

=== bait | Machine labels | Bait box, store and lake
**BEFORE YOU CAST**

| | |
|---|---|
| `bai5` | 1: there's bait left |
| `ful5` | 1: the fish store is full |
| `ice4` | 1: the lake is frozen |

Don't cast without bait, with a full store, or onto ice.

The bait box is on the bank behind the yard. Right-click it to dig for worms. Right-click the fish store to clean what's in it.

=== float | Machine labels | Float and line sensors
**SENSORS**

| | |
|---|---|
| `out5` | 1: the line is out, in the water |
| `flt5` | 1: the float is under |

Fish nibble. It's only a bite if the float is still under on the 3rd tick of Strike. If it comes up before that, go back to waiting.

If nothing has bitten by the 15th tick of waiting, reel in and try again.

=== reel | Machine labels | Reel
**REEL**

| | |
|---|---|
| `lin5` | 1: the line is all the way in |
| `fsh5` | 1: there's a fish on the hook |

With the line in: a fish goes to the store. No fish, back to the start.

If it isn't in by the 12th tick, it's snagged. Cut it.

=== counting | Drawings: fishing | Sheet 1: counting ticks
Several moves depend on how long the machine has been in its state. Call that `n`: 0 on the first tick in a state, 1 on the second, and so on. So on the 3rd tick, `n` is 2.

One counter does for all of them, if it starts again whenever the state changes.

A register holds the state. From that and the inputs, one circuit works out the next state. From the state alone, another works out what to turn on.

*Draw the state diagram first: a circle for each state, and an arrow for every way out of it.*

=== fish-parts | Drawings: fishing | Sheet 2: the parts
| Chip | In | Out |
|---|---|---|
| `nextstate` | `s` (3), `bai5`, `ful5`, `ice4`, `out5`, `lin5`, `flt5`, `fsh5`, `n` (4) | `next` (3) |
| `outputs` | `s` (3) | `arm5`, `rel5`, `cht5`, `cut5` |
| `same3` | `a`, `b` (3 each) | `eq` |
| `fisher` | `bai5`, `ful5`, `ice4`, `out5`, `lin5`, `flt5`, `fsh5`, `clk` | `arm5`, `rel5`, `cht5`, `cut5`, `state` (3) |

- `same3`: 1 when `a` and `b` are the same.
- `fisher`: a 3-bit register for the state, which starts at 0, a `counter4`, and the three above.
- There is no state 7.

=== fish-place | Drawings: fishing | Sheet 3: where it goes
Stand with your back to the inputs, facing the water. `fisher` goes in the middle of the yard, in line with `bai5` and `arm5`, 8 blocks long. Leave 8 blocks behind it and 9 in front. Print 96 wires.

Two pins have no cable. The clock goes right behind `clk`, facing the same way as the chip: leave it at one tick a second. In front of `state`, put your `digit` chip from the weather station and then a display facing it, to see what the machine is doing.

9 pieces of power cable from the outlet, and 5 more round to `digit`. The outlet has power only once there's cable over the ground to the one in the stone post, from the back wall of the house: about 30 pieces.
