# Power manual | #8a6a35

=== 1 | The machines
@power:generator
@power:breaker
@power:battery
@power:daylight

=== 1 | What uses it
| | |
|---|---|
| a machine, while it's on | 500 watts |
| a gate, all the time | 1 watt |
| wires, switches, sensors, small lamps | nothing |

Machines are the lights, the pump, the heaters, the Fabricator while it prints and the computer while somebody uses it. So one piece of coal runs one machine for one sol.

When the coal and the battery run out, everything stops at once. Every gate puts out 0 until the power is back.

=== 1 | Outlets and cables
Power comes out at the outlets. The light on one is green when it has power.

Power cable is black with a yellow stripe, and the stripe is bright when there's power in it. It joins any other cable that it touches, but never a copper wire.

A gate has a brass socket on its left and another on its right, and power goes straight through. When gates stand side by side, only the first needs a cable.

The places outdoors have outlets of their own, one of them in a stone post. They get nothing until you run cable to the post from an outlet on the outside of the house. There's one by the front door and one on the back wall.

=== 2 | Saving coal
The generator's fire burns half a piece every sol, even if all it does is run a few gates. The battery loses nothing. So run on the battery, and only let the generator in when it's getting low.

`bat1` says how many bars are lit, 3 bits, 0 to 6. A 1 on `brk1` cuts the generator off.

We want it cut off while there are 3 bars or more. That's the chip `powerctl`, with `bat1` in and `brk1` out. Leave the lever up.

*Why isn't it a 1 that joins it? Think of what every gate puts out when the power fails.*
