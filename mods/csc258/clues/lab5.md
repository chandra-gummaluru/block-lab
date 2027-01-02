=== morse | Crew notebook | SOS
I've seen lights up there twice now, both times in the middle of the night. They're much too high to see us, unless the beacon calls.

SOS in Morse code: three short, three long, three short.

Nobody can sit at that switch every night. It has to call by itself.

=== night-only | Crew notebook | When to call
Only when it's dark, and only while the switch in the house is on.

When it's turned on again it should start from the beginning. Half an SOS is no use to anybody.

The switch is wired straight to the light now. Once the circuit is up at the lookout, the switch should only reach `swt1`, and the light should only hear from `bcn3`.

=== timing | Drawings: beacon | Sheet 1: timing
Everything is counted in *units*.

| | Units |
|---|---|
| short flash | 1 |
| long flash | 3 |
| dark between flashes of one letter | 1 |
| dark between letters | 3 |

The whole call is 40 units long, and starts at unit 0 with a flash. Whatever is left at the end is dark, and then it starts again.

One unit is 4 ticks of the clock.

=== flipflop | Machine labels | D flip-flop and clock
**D FLIP-FLOP**

Takes in `d` when the clock goes from 0 to 1, and holds it until the next time. `d` is at the back on the left, the clock at the back on the right, and the output at the front on the left. It takes a value of any width.

**CLOCK**

Ticks by itself. R sets how fast.

=== ring | Drawings: beacon | Sheet 2: the ring
A shift register passes its bits along one place at a time. Join its end to its beginning, and the pattern goes round and round.

Five of 8 bits make 40. Number them 1 to 5 from the front. The `in` of each comes from the `out` of the one after it, and the last one's comes from the first.

Unit 0 has to be at the front when it starts: bit 7 of number 1. So number 1 holds units 0 to 7, number 2 holds 8 to 15, and so on.

*What to load in each of them? Write the whole pattern out in 1s and 0s, and cut it in five.*

=== sos-parts | Drawings: beacon | Sheet 3: the parts
| Chip | In | Out |
|---|---|---|
| `reg8` | `d` (8), `load`, `clk` | `q` (8) |
| `counter4` | `inc`, `clr`, `clk` | `n` (4) |
| `divider` | `run`, `clk` | `step` |
| `shift8` | `in`, `d` (8), `load`, `shift`, `clk` | `q` (8), `out` |
| `ring40` | `load`, `shift`, `clk` | `bit` |
| `sos` | `day3`, `swt1`, `clk` | `bcn3` |

- `reg8`: takes in `d` if `load` is 1, and keeps what it has if not.
- `counter4`: back to 0 if `clr` is 1. If not, up by 1 if `inc` is 1, and from 15 back to 0.
- `divider`: `step` is 1 for one tick in every 4 while `run` is 1, the one when the count is 3. It counts from 0 again when `run` goes off.
- `shift8`: takes in `d` if `load` is 1. If not, and `shift` is 1, every bit moves up one, `in` comes in at bit 0, and bit 7 is what's on `out`.
- `ring40`: `load` fills it with the call, `shift` moves it on one unit, `bit` is the one at the front.

No clocks inside a chip: give it a `clk` pin. The tester works the clock itself.

=== sos-place | Drawings: beacon | Sheet 4: where it goes
Stand with your back to the inputs, facing the lake. `sos` goes in the middle, in line with `bcn3`, 3 blocks long. Its pins are `clk`, `day3`, `swt1`.

There's no cable for the clock. Put it right behind its pin, facing the same way as the chip.

Print 24 wires, and 8 pieces of power cable from the outlet. The outlet has power only once there's cable over the ground to the one in the stone post, from the outlet on the back wall of the house: about 15 pieces.
