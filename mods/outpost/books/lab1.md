# Lab 1: Off Course

On the way to a research expedition, your plane's computer failed over the mountains. With no instruments, the plane drifted far off course, and no one was able to track it. You got it down beside a lake in a remote valley. No one was hurt, but the plane is broken beyond repair. The mountains are far too dangerous to cross on foot, and they block any radio signal.

Your best hope is to be seen by another plane. A bright light flashing SOS could catch a pilot's eye, but very few planes fly over the valley at this time of year, so it could be months before anyone spots you. It's late fall, and winter is coming fast. You'll need to survive until help arrives.

From the plane, you've salvaged:

- the Fabricator, a portable printer that makes circuit parts from raw materials
- some basic tools: an axe, a pickaxe, a shovel and three pairs of pliers
- the plane's broken electronics, scrapped for parts (some copper, iron, clay, quartz and glass)
- the cockpit's screen and keyboard, which still work
- the plane's flight computer, a tiny computer that runs MIPS
- the plane's beacon light, which still works
- the plane's emergency rations of water and food

The beacon light, the tools and some torches are in the chest beside the front door. The Fabricator, the computer, its screen and its keyboard are set up inside, with the scrapped parts on the shelves over them. The rations are in the kitchen. When you're tired of those, cook: put a recipe from the shelf in the stove or the oven, add what it asks for and a piece of coal, and turn the dial.

## Your Outpost

In the days after the crash, you threw together a small house by the lake from logs, turf and a scrap of the plane. This is what's where:

| Place | How to get there | What's there |
|---|---|---|
| The house | the front door, facing the lake | On the right as you come in, the workshop, in a row along the wall: the computer, with the screen on top of it and the keyboard in front, and then the disk drive, the Fabricator and the chip tester, standing on a long black chip that plugs them into the computer. In the wall over them are five shelves, from left to right: disks, scrapped parts, and three of schematics. On the left, the kitchen: a chest of food, a counter, a stove, an oven, and a shelf of recipes. The one with the chimney, between the stove and the oven, is the heating stove, which warms the house. The back wall is for everything about temperature. The book stand is by the door. |
| The loft | the ladder beside the front door | Your beds, each with a shelf to keep things on, and a door out to the deck. |
| The beacon deck | the door at the end of the loft | A deck on the side of the roof, where the beacon light goes. |
| The porch | outside, along the front of the house | The chest from the plane, and a rain barrel. |
| The cellar | the hatch in the floor, along the right wall of the house | Two furnaces for smelting, an anvil, a crafting table, and chests for ore, coal and what you make. At the other end, the house tank, the pump and the pipes. |
| The greenhouse | next to the house, on the way to the cave | Where your food grows, in long beds with channels of water between them. The heating terrace is on its far side. |
| The weather station | the path round the back of the house, to the mast with a white flag | A wide clearing in the woods, among the weather instruments. |
| The lookout | the same path, on up the hill | High ground, with a view of the lake. |
| The yard | the path along the shore | A gravelly clearing by the water, with the fishing machine on the point in front of it. |
| The cave | the path from the front door, past the greenhouse | A dark opening at the foot of a rocky hill. It goes a long way down, so bring a torch. |

There's nothing else here but the lake for water, and the forest all around for wood and food.

You keep a log of the days and number them. You call them *sols*: one sol is a whole day and night in the valley, and passes in 20 minutes of real time. Your world keeps running even when nobody is online, so sols keep passing and the outpost keeps using its supplies. Press O at any time to see the sol, your supplies and the weather.

Nights are dark, and so are the cellar and the cave. There are no lamps at the outpost, so someone has to carry a torch: there are 24 in the chest beside the front door. A torch lights the first time you hold it and burns for 5 minutes from then on, even if you put it away. The bar under it shows how much is left. It lights the way for everyone near you, so one person in your group can carry it for the others. When you run out, make 4 more from a piece of coal and a stick.

After dark the animals of the valley go to sleep, and the wolves and bears come out. They keep away from fire and torches, and they don't come indoors. The campfire in front of the house burns wood: right-click it with a log to add some, or with an empty hand to put it out. The flint and steel in the chest beside the front door lights it again.

Each lab gets one part of the outpost ready for winter. Only this lab's book can be read right now. The next one opens when its lab starts.

## Building Circuits

Every part has to be printed by the Fabricator from materials you've gathered, so a wrong design costs you resources. It prints from schematics. The ones for all the basic parts are on the three shelves nearest the window: take the ones you need, and leave the rest for your group.

The Fabricator has a slot for a schematic, nine slots for materials, and one where the finished parts come out. It has no buttons: the computer tells it when to start. To print a part:

1. Right-click the Fabricator and put the schematic in the slot on the left. Under the slots you'll see what one printing takes. Put at least that much in the slots in the middle.
2. Right-click the computer. You get a line to type commands on. Type `dev` and press Enter to list the devices plugged into the computer. Each has a number, and the Fabricator is number 1.
3. Type `dev -# 1 run` to print once, or `dev -# 1 run 3` to print three times.
4. Go back to the Fabricator and take the parts out of the slot on the right. The schematic isn't used up, so take it out too when you're done.

The computer and the Fabricator talk to each other in 4-bit numbers, and the computer shows you each one. It sends `0001` to start printing and `0010` to stop. Every 2 seconds the Fabricator answers with what it's doing:

| Bits | What the Fabricator is saying |
|---|---|
| `0000` | ready |
| `0001` | printing |
| `0010` | done |
| `0011` | there's no schematic in it |
| `0100` | there isn't enough material |
| `0101` | there's no room for what it made: take it out, and it carries on |

Type `help` to see every command the computer knows.

The scrapped parts from the plane are on the shelf to the left of the schematics, for your whole group to use. When those run out, you'll have to gather more:

| Material | Where it comes from |
|---|---|
| Copper, iron | Mine the ore in the cave, then smelt it in a furnace. Copper is the easiest to find. |
| Quartz | Mine the ore in the cave. It doesn't need smelting. |
| Gold | Mine the ore in the deepest parts of the cave, then smelt it. |
| Glass | Smelt sand from the lake shore. |
| Clay | Dig it out of the walls and floor of the cave. |

The furnaces are in the cellar. They burn coal, which is also in the cave. A piece of coal smelts one ore, or eight if you put them in together, so wait until you have a full load.

The cave holds far more than you'll need, but some of it takes a while to find. The ore you mine slowly grows back in the rock nearby while you're away, the rare kinds slowest of all.

![What the Fabricator needs to print each part.](parts.png)

To take out a wire or a part, hold a pair of pliers and break it as usual. Nothing else will do it, so you can't knock one loose by accident, and pliers are no use on anything else. Pipes come out like any other block. You get back only half of the materials in a part or a pipe, rounded down, so a wire gives you nothing. Plan on paper first and keep your circuits small.

Every part has inputs, where signals come in, and outputs, where its result goes out. Inputs have silver terminals and outputs have copper ones, both on the parts and in the pictures in this book. An AND gate, for example, takes one input on its left side and one on its right, and sends its output out the front:

![An AND gate, with a wire on each terminal.](and-gate.png)

Wires and parts can go on the floor, on a wall or on a ceiling: click where you want them. Wires join any wire they touch, so leave a gap between two wires that carry different signals. Where two wires have to cross, use a crossover: one wire goes straight over the other without touching it. Crossovers can also sit side by side, which keeps signals apart where they come out of a chip right next to each other. The Fabricator prints 4 crossovers for 1 copper.

A wire can also go through a wall, a floor or any other solid block, in a conduit. Right-click a side of a block with a conduit in your hand: the wire goes in on that side and comes out on the one across from it. To turn a corner, right-click another side to open it, and right-click an open side to close it. A conduit joins whatever touches its open sides and nothing else, so two of them can go through blocks right next to each other. While you hold a conduit or pliers, you can see the wires inside the blocks around you.

Where a wire comes out of a block, you can put a cover plate over it and give it a name. Wires and parts go straight onto the plate. All the cables at the outpost run through its walls and the ground like this, and each one ends in cover plates with the signal's name on them. To take out a plate or a conduit, use pliers. You get it back whole.

These keys help while you build:

| Key | What it does |
|---|---|
| I | Shows the part or wire you're looking at, and the values on it. |
| R | Changes the settings of the part you're looking at: a pin's name and width, a constant's value, a clock's speed. |
| N | Says what you're looking at, and what the wire on it is connected to. |
| O | The outpost's status: the sol, supplies, tanks and temperatures. |
| B | This book. You can also read it at the book stand in the house. |

Right-click a switch to flip it.

## Where to Build

Each lab has its own place, where the signals it needs are waiting on cover plates: the cellar, the weather station, the terrace, the lookout and the yard. The floor there is clear, so you have room to build each part of your circuit, turn it into a chip, and clear it away before you start the next one. At the end, the finished chip goes in the same place, wired to the plates.

## Chips

Once a circuit works, you can turn it into a chip: a single part you can place again and again, inside bigger circuits too. Make a chip out of every circuit you build, because later labs are much easier when you can reuse them.

1. **Build the circuit**, with an input pin for each input and an output pin for each output. Look at each pin and press R to name it, and to set how many bits it has.
2. **Put a Circuit Chipper beside it**, touching any wire or part of the circuit. The Fabricator prints Chippers for free, from the schematic on the shelf. Right-click it, give the chip a name, and choose **Make a chip**. A chip needs the materials for every part inside it, and you have to be carrying them. If you aren't, choose **Make a schematic** instead, which is free, and print the chip from it in the Fabricator.
3. **Test it.** Right-click the chip tester, beside the Fabricator, and put the chip in it. It's number 2 on the computer: type `dev -# 2 test` for the list of test benches, then the name of the one you want, as in `dev -# 2 test lab2_mux`. The computer says what went wrong if the chip fails. The tester lights green if the chip passes and red if it doesn't.
4. **Make copies.** Put the chip, or its schematic, in the Fabricator, just as you would for any other part.

If the test fails, fix the circuit you built and use the Chipper again with the same name. Every chip with that name changes to the new circuit, including the ones you've already placed.

When you place a chip, its inputs face you and its outputs point away from you. The pins are in alphabetical order from left to right, and the chip gets longer to your right, one block for each pin. Pliers take a chip out whole, so you can use it somewhere else.

## Your Task

Your first job is a small one: set the plane's beacon light up on the deck on the roof and wire it to a switch inside the house, so you can flash the light on and off by hand. It's not much of a signal yet, but in a later lab you'll connect it to a circuit that flashes SOS on its own.

1. Take the beacon light and a pair of pliers from the chest beside the front door.
2. Take the schematics for a switch and for copper wire from the shelves over the Fabricator. Put the switch's in the Fabricator, with 1 copper and 1 iron from the shelf of scrapped parts. Then type `dev -# 1 run` on the computer, and take the switch out. Do the same with the wire's, which takes 1 copper and prints 8 wires.
3. On the right wall of the house, past the hatch, there's a sign that says Beacon. Next to it are two cover plates, one above the other. The lower one, `swt1`, is for the switch: put your switch on it. The upper one, `bcn3`, is one end of the beacon's cable.
4. Join the two: put a wire on the wall right above the switch, and another on the `bcn3` plate.
5. Go up to the loft and out onto the deck. The other end of the beacon's cable is a cover plate in the floor, also called `bcn3`. Place the beacon light on it.
6. Go back in and flip the switch.

![The beacon light on the deck, wired to a switch inside the house.](beacon.png)

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] the beacon light placed on the deck on the roof
- [ ] a switch inside the house, wired to the light
- [ ] the light turning on and off as you flip the switch

Everyone in the group should be ready to explain how the switch controls the light.
