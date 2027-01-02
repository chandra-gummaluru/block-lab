=== heat | Crew notebook | What the greenhouse does
The house and the greenhouse both drift toward the temperature outside, faster the bigger the difference is. The greenhouse goes much faster: it's all glass. On a clear night it freezes, and on a sunny afternoon it cooks.

The heaters take a while to warm anything up.

If it ever goes below zero in here, we want a light outside by the door (`frs2`), so somebody comes to cover the plants.

=== stove | Machine labels | Heating stove
**HEATING STOVE**

`fur1`: 1 lights it. It warms the house.

Light it whenever it's colder in here than the dial on `set1` says.

*Dial: 0 to 15 notches, 4 bits.*

=== greenhouse-heater | Machine labels | Greenhouse heater
**GREENHOUSE HEATER**

`htr2`: 1 turns it on.

The dial for how warm it should be goes on the wall, on `set2`: 0 to 15 notches, 4 bits. The one on the other side of the water, `dft2`, is for the drift.

=== vents | Machine labels | Roof vents
**ROOF VENTS**

`vnt2`: 1 opens them.

They let in the air from outside. If that's as warm as it is in here, or warmer, they don't help. Keep them shut.

=== drift | Crew notebook | Leaving it alone
If the heater goes on every time it's one notch too cold, it never rests. So there's a dial for how far the greenhouse may drift from its setting, up or down, before anything happens: 0 to 3 notches, 2 bits. (R sets how far a dial goes.)

Set to 8 with a drift of 2, it's left alone from 6 to 10. At 5 the heater comes on, and at 11 the vents open, if they'd help.

=== overflow | Drawings: heating | Sheet 1: comparing
Every decision here is a comparison, and a comparison is a subtraction: take one from the other and look at the result.

5 bits hold −16 to 15.

How far apart can a reading and a setting be? Work that out before you trust the sign.

=== heat-parts | Drawings: heating | Sheet 2: the parts
| Chip | In | Out |
|---|---|---|
| `fulladder` | `a`, `b`, `cin` | `s`, `cout` |
| `adder5` | `a`, `b` (5 each), `cin` | `s` (5), `cout` |
| `addsub` | `a`, `b` (5 each), `sub` | `y` (5), `zero`, `neg`, `ovf` |
| `househeat` | `tmp1` (5), `set1` (4) | `fur1` |
| `greenheat` | `tmp2`, `tmp3` (5 each), `set2` (4), `dft2` (2) | `htr2`, `vnt2`, `frs2` |
| `heatctl` | all six | `fur1`, `htr2`, `vnt2`, `frs2` |

- `addsub`: `a + b` when `sub` is 0, and `a − b` when it's 1. `zero`: the result is 0. `neg`: its top bit. `ovf`: it overflowed, as two's complement.
- `heatctl` is `househeat` and `greenheat` side by side.

=== heat-control | Drawings: heating | Sheet 3: where it goes
Stand with your back to the inputs. `heatctl` goes in the middle of the terrace, 6 blocks long, with its first pin in line with `dft2` and `frs2`. Print 56 wires, and 6 pieces of power cable from the outlet.

The outlet has power only once there's cable over the ground to the one in the stone post, from the outlet by the front door of the house. That's about 30 pieces.
