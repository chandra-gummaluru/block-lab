# Fishing manual | #34503a

=== 6 | The trial run
Worked the machine by hand today, one lever at a time.

Cast the line. Waited. The float dipped, but it came straight back up. Waited some more. It went under again, and this time it stayed down, so I reeled in. Halfway, the line caught on something and wouldn't come. Ran the cutter and lost the hook.

I can't do this all winter. Nobody can.

=== 6 | The states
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

=== 6 | Counting ticks
Several moves depend on how long the machine has been in its state. Call that `n`: 0 on the first tick in a state, 1 on the second, and so on. So on the 3rd tick, `n` is 2.

One counter does for all of them, if it starts again whenever the state changes.

A register holds the state. From that and the inputs, one circuit works out the next state. From the state alone, another works out what to turn on.

*Draw the state diagram first: a circle for each state, and an arrow for every way out of it.*

=== 6 | The parts
| Chip | In | Out |
|---|---|---|
| `nextstate` | `s` (3), `bai5`, `ful5`, `ice4`, `out5`, `lin5`, `flt5`, `fsh5`, `n` (4) | `next` (3) |
| `outputs` | `s` (3) | `arm5`, `rel5`, `cht5`, `cut5` |
| `same3` | `a`, `b` (3 each) | `eq` |
| `fisher` | `bai5`, `ful5`, `ice4`, `out5`, `lin5`, `flt5`, `fsh5`, `clk` | `arm5`, `rel5`, `cht5`, `cut5`, `state` (3) |

- `same3`: 1 when `a` and `b` are the same.
- `fisher`: a 3-bit register for the state, which starts at 0, a `counter4`, and the three above.
- There is no state 7.

=== 6 | The machines
@outpost:arm
@outpost:reel
@outpost:chute
@outpost:cutter

=== 6 | Sensors
@outpost:bait_box
@outpost:fish_store
@outpost:line_out
@outpost:line_in
@outpost:float_sensor
@outpost:hook_sensor
