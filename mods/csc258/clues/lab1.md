=== generator | Machine labels | Generator
**COAL GENERATOR**

Fuel: coal or charcoal.

Gives 500 watts for one sol (a whole day and night) from each piece.

Keeping the fire going takes another 250 watts, for as long as it's giving any power at all.

Connect through the breaker.

=== breaker | Machine labels | Breaker
**BREAKER**

Lever up: the generator is joined to the battery and the house.

Lever down: it's cut off. The house runs on the battery, if there's anything in it.

Trips by itself in a hard landing.

=== battery | Machine labels | Battery
**BATTERY**

Holds as much as 2 pieces of coal give. The bars on the front show how full it is.

Right-click it to see what's using power, and how long it will last at that rate.

=== fabricator | Machine labels | Fabricator
**FABRICATOR**

Prints parts from a schematic and raw materials. A schematic isn't used up.

There are no controls on this unit. It takes its orders from a computer, over the bus it stands on. Reports come back as 4 bits: see page 13.

=== sensor | Machine labels | Flight case, packing list
**PACKED IN THIS CHEST**

- beacon light, 1: gives light while its input is 1
- daylight sensor, 1: puts out 1 bit. Works anywhere, indoors too.
- pliers, 3: the only thing that takes out a wire or a part. You get half the materials back.
- soldering iron, 2
- torches, 24

*What does the sensor put out at night? Somebody spilled coffee on that line. Wire it to something and find out.*

=== manual-11 | Computer manual | Page 11
**Talking to devices**

Everything that stands on the long black bus is a *device*. Type

`dev`

on its own, and the computer lists them, each with a number.

To give one of them an order, start with

`dev -#`

then its number, and then *(continued on page 12)*

=== manual-12 | Computer manual | Page 12
**Orders**

...the word for what it should do. Each device knows its own words:

| Device | Words |
|---|---|
| Fabricator | `run`, `stop` |
| Disk drive | `open`, `save`, `run`, `test`, `eject` |
| Chip tester | `test` |
| Radio | `link`, `send`, `read` |

`run` can have a number after it, to do something that many times.

With no word at all, a device says how it's doing.

=== codes | Computer manual | Page 13
**What the Fabricator says**

It sends 4 bits every 2 seconds.

| Bits | Meaning |
|---|---|
| `0000` | ready |
| `0001` | printing |
| `0010` | done |
| `0011` | no schematic |
| `0100` | not enough material |
| `0101` | no room for what it made |

=== cables | Wiring diagram | The cables in the walls
Every cable in the house ends in a cover plate, and both ends have the same name on them. What goes in at one end comes out at the other.

| Cable | One end | The other |
|---|---|---|
| `swt1` | right wall | lookout |
| `bcn3` | right wall | roof deck, and the lookout |
| `lgt1` | back wall, low | back wall, high |

*Look at a plate and press N to see what its cable is joined to.*

Power cable, the black one with a yellow stripe, has outlets of its own. A green light means it has power.

=== wires | Wiring handbook | Wires
Each piece of wire joins the one laid before it. The last one joins the terminal it reaches. Two wires side by side don't join.

- **Crossing:** click a wire with wire in your hand, and carry on from the other side. They don't touch.
- **Joining, or branching:** use the soldering iron where they meet. A silver dot means they're joined.
- **Carrying on:** click the end of a wire with wire in your hand.

Wire also goes on walls and ceilings. A small gap between two pieces means they aren't joined.

=== gates | Wiring handbook | Gates and parts
**Silver** terminals are inputs. **Copper** ones are outputs.

![An AND gate: an input at the back of each block, the output at the front of the left one, and power on its left](and-gate.png)

A part's output points away from you when you place it.

Gates need power: there's a brass socket on each side, and power goes straight through to the next gate. A green light means it has power. A gate takes 1 watt. A house light takes 500 while it's on.

=== keys | Wiring handbook | Seeing what's going on
| Key | |
|---|---|
| I | what a part or wire carries right now |
| N | what it is, and what it's joined to |
| R | the settings of a part |
| O | the outpost: time, weather, supplies |
| J | this notebook |

Click a switch to flip it.

=== materials | Crew notebook | Where to find things
The scrap from the plane is on a shelf over the workshop. When it's gone:

| | |
|---|---|
| Copper, iron, coal | the cave. Smelt the first two. |
| Quartz, clay | the cave |
| Gold | the deepest part of the cave. Smelt it. |
| Glass | sand from the shore, smelted |

One piece of coal smelts eight pieces, if they go in together.

=== light-rule | Crew notebook | The light
We can't leave the light on. It takes as much as any machine, and we dig every piece of coal ourselves.

It should be on when its switch is on and it's dark. At any other time it should be off.

I locked the good parts in the case by the back wall, with the rule for the light as the code, so I can't forget it. I wrote out the truth table: `s` for the switch in the first column and `d` for the daylight sensor in the second, counting up from 00. Four rows, so four switches.
