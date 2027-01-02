# Water manual | #3d5a5c

=== 2 | Who gets water first
What we agreed:

- Rain first. The lake only when the barrel is empty.
- If the house tank is low or empty, it gets the water, until it's OK.
- Then the garden, if it's low or empty, until it's OK.
- Then the house until it's full, and then the garden until it's full.
- If nobody needs any, or there's none to be had, the pump stays off.

If the house is low or empty and there's nothing to fill it from, we want a light on `low1`, beside the tank.

=== 2 | The parts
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

=== 2 | The controller
| Chip | In | Out |
|---|---|---|
| `pumpctl` | `hneeds`, `hfull`, `gneeds`, `gfull`, `barrelok`, `lakeok` | `pmp1`, `low1`, `tohouse` |
| `valvectl` | `pmp1`, `tohouse`, `barrelok` | `vlv1`, `vlv2`, `vlv3`, `vlv4` |
| `waterctl` | `lvl1`, `lvl2`, `lvl3`, `mud4`, `clg4`, `ice4`, `wet3` | `pmp1`, `low1`, `vlv1` to `vlv4` |

`tohouse` is 1 when the water is for the house, and 0 when it's for the garden.

`waterctl` is all the others, wired together. It reads 14 bits. Don't try to write out that truth table.

=== 2 | Tanks and pipes
@outpost:house_tank
@outpost:garden_tank
@outpost:rain_barrel
@outpost:gauge
@outpost:pump
@outpost:valve
@outpost:filter
@outpost:intake

=== 2 | Sensors
@outpost:sensor_mud
@outpost:sensor_ice
@outpost:sensor_rain
@outpost:sensor_filter
