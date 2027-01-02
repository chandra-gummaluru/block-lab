=== power:generator | Coal generator
Burns coal or charcoal. One piece gives 500 watts for a whole sol, a day and a night.

Keeping the fire going takes another 250 watts, for as long as it gives any power at all.

It's joined to the house through the breaker.

=== power:breaker | Breaker
Lever up: the generator is joined to the battery and the house.

Lever down: it's cut off, and the house runs on the battery, if there's anything in it.

It trips by itself in a hard landing. A 1 on `brk1` cuts the generator off too, with the lever up.

=== power:battery | Battery
Holds as much as 2 pieces of coal give, and loses nothing. The bars on the front show how full it is.

Right-click it to see what's using power, and how long it will last at that rate.

=== power:daylight | Daylight sensor
Puts out 1 bit. It works anywhere, indoors too.

=== outpost:beacon | Beacon light
Gives light while its input is 1. It needs power.

=== outpost:fabricator | Fabricator
Prints parts from a schematic and raw materials. A schematic isn't used up.

There are no controls on it. It's on the computer's bus, so ask the computer.

=== outpost:computer | Computer
Right-click it to use it. Everything standing on the black bus beside it is plugged in to it.

=== outpost:serial_bus | Serial bus
One socket for each device, counted from the computer, starting at 0. A light means there's something in it.

Put a device on top of a free socket and it's plugged in.

=== circuits:tester | Chip tester
Checks whether a chip does what it should. Right-click it with the chip in your hand, and start the test from the computer.

The chip's pins need the names that the manual gives them.

=== outpost:disk_drive | Disk drive
Holds one disk, and a disk holds one program. Right-click it with a disk in your hand. The rest is done from the computer.

=== outpost:radio | Radio
Two radios hear each other when they have the same link address. It sends and receives one byte at a time.

=== outpost:house_tank | House tank
Holds 16 buckets. Up to 7 is low, 8 to 14 is OK, and 15 is as good as full.

=== outpost:garden_tank | Garden tank
Holds 8 buckets. Up to 3 is low, 4 to 6 is OK, and 7 is as good as full.

=== outpost:gauge | Level gauge
Says how many whole buckets are in the tank. It has no room for the last one, so a full tank reads all 1s.

=== outpost:rain_barrel | Rain barrel
Holds 8 buckets, and fills fast when it rains. What doesn't fit runs off.

=== outpost:pump | Pump
1 runs it. It moves water from whichever source is open to whichever tank is open.

Two tanks open at once: neither fills. While it's off, keep every valve shut.

=== outpost:valve | Valve
1 opens it. You can turn it by hand too.

Never open the barrel and the lake together: the barrel drains into the lake.

=== outpost:filter | Water filter
Everything from the lake goes through it. It clogs in the end. Right-click it to clean it.

=== outpost:intake | Lake intake
Don't pump when it's frozen over, when the lake is muddy, or in the rain: it washes mud in.

=== outpost:sensor_mud | Turbidity sensor
1 when the lake is muddy.

=== outpost:sensor_ice | Ice sensor
1 when the lake is frozen.

=== outpost:sensor_rain | Rain sensor
1 while it rains or snows.

=== outpost:sensor_filter | Filter gauge
1 when the filter is clogged.

=== outpost:thermo | Temperature sensor
5 bits, in two's complement, from -15 to 15. `01111` is 15, `00000` is 0, and `11111` is -1.

=== outpost:dial | Dial
Right-click it to turn it. R sets how far it goes, 15 at most, and its pin has as many bits as that takes.

=== outpost:display | 7-segment display
![The segments and their numbers](seven-segment.png)

Takes 7 bits. Bit 0 lights segment 0, and so on up to bit 6.

Right-click it to change what it is: a whole digit, a minus sign (1 bit), or a 1 for the tens (1 bit).

=== outpost:furnace | Heating stove
1 lights it. It heats the house.

=== outpost:heater | Heater
1 turns it on. It takes a while to warm anything up.

=== outpost:vents | Roof vents
1 opens them, and lets in the air from outside. If that's as warm as it is in here, or warmer, they don't help.

=== outpost:bait_box | Bait box
1 while there's bait left in it. Right-click it to dig for worms.

=== outpost:fish_store | Fish store
1 when it's full. Right-click it to take out what's in it and clean it.

=== outpost:arm | Casting arm
1 swings the line out.

=== outpost:reel | Reel
1 winds the line in. If it isn't in after 12 ticks, it's snagged, and has to be cut.

=== outpost:chute | Store chute
1 for one tick drops the fish in the store and puts new bait on the hook.

=== outpost:cutter | Line cutter
1 for one tick cuts the line free.

=== outpost:line_out | Line sensor
1 when the line is out, in the water.

=== outpost:line_in | Line sensor
1 when the line is all the way in.

=== outpost:float_sensor | Float sensor
1 while the float is under.

Fish nibble. It's only a bite if the float stays under for 3 ticks.

=== outpost:hook_sensor | Hook sensor
1 when there's a fish on the hook.

=== outpost:robot | Mining robot
Has a radio built in. Right-click it to see its link address.

It isn't waterproof. If it gets wet, right-click it to reset it.
