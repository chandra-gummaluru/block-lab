=== water-first | Crew notebook | Who gets water first
What we agreed:

- Rain first. The lake only when the barrel is empty.
- If the house tank is low or empty, it gets the water, until it's OK.
- Then the garden, if it's low or empty, until it's OK.
- Then the house until it's full, and then the garden until it's full.
- If nobody needs any, or there's none to be had, the pump stays off.

If the house is low or empty and there's nothing to fill it from, we want a light on `low1`, beside the tank.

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

=== coal-saving | Crew notebook | Saving coal
The generator's fire burns half a piece every sol, even if all it does is run a few gates. The battery loses nothing. So run on the battery, and only let the generator in when it's getting low.

`bat1` says how many bars are lit, 3 bits, 0 to 6. A 1 on `brk1` cuts the generator off.

Cut it off while there are 3 bars or more. That's the chip `powerctl`, with `bat1` in and `brk1` out. Leave the lever up.

*Why isn't it a 1 that joins it? Think of what every gate puts out when the power fails.*
