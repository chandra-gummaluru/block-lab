# Heating manual | #8a4a2a

=== 4 | What the greenhouse does
The house and the greenhouse both drift toward the temperature outside, faster the bigger the difference is. The greenhouse goes much faster: it's all glass. On a clear night it freezes, and on a sunny afternoon it cooks.

The heaters take a while to warm anything up.

If the greenhouse ever goes below zero, we want a light outside by its door (`frs2`), so somebody comes to cover the plants.

=== 4 | Leaving it alone
If the heater goes on every time it's one notch too cold, it never rests. So there's a dial for how far the greenhouse may drift from its setting, up or down, before anything happens: 0 to 3 notches, 2 bits. (R sets how far a dial goes.)

Set to 8 with a drift of 2, it's left alone from 6 to 10. At 5 the heater comes on, and at 11 the vents open, if they'd help.

=== 4 | Comparing
Every decision here is a comparison, and a comparison is a subtraction: take one from the other and look at the result.

5 bits hold −16 to 15.

How far apart can a reading and a setting be? Work that out before you trust the sign.

=== 4 | The parts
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

=== 4 | The machines
@outpost:furnace
@outpost:heater
@outpost:vents
