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

The beacon light, the tools and the rations are in the chest beside the front door. The Fabricator, the computer, its screen and its keyboard are set up inside, and the scrapped parts are already in the Fabricator.

## Your Outpost

In the days after the crash, you threw together a small house by the lake from logs, turf and a scrap of the plane, with a stone cellar dug out underneath it: the hatch is in the floor, in the far right corner as you come in. You sleep in the loft over the door. Along its front wall is a workbench with a furnace for smelting, and next to it is a little greenhouse. A path along the shore leads to a stone-walled yard by the water, and in front of it a point of land with a short jetty at its tip. There's nothing else here but the lake for water, the forest all around for wood and food, and a huge cave (copper, iron, coal and more). To get to the cave, follow the path from the front door past the greenhouse. It ends at a timbered opening in the rocks, with a lantern beside it.

You keep a log of the days and number them. You call them *sols*: one sol is a whole day and night in the valley, and passes in 20 minutes of real time. Your world keeps running even when nobody is online, so sols keep passing and the outpost keeps using its supplies. Press O at any time to see the sol, your supplies and the weather.

Each lab gets one part of the outpost ready for winter. Only this lab's book can be read right now. The next one opens when its lab starts.

## Building Circuits

Every part has to be printed by the Fabricator from materials you've gathered, so a wrong design costs you resources. Right-click the Fabricator to print parts, or to put in materials you've mined and smelted. To take out a wire, a part or a pipe, hold a pair of pliers and break it as usual. Nothing else will do it, so you can't knock one loose by accident. If you remove a part after placing it, you get only half of its materials back, rounded down. Plan on paper first and keep your circuits small.

![What the Fabricator needs to print each part.](parts.png)

Every part has inputs, where signals come in, and outputs, where its result goes out. Inputs have silver terminals and outputs have copper ones, both on the parts and in the pictures in this book. An AND gate, for example, takes one input on its left side and one on its right, and sends its output out the front:

![An AND gate, with a wire on each terminal.](and-gate.png)

Wires and parts can go on the floor, on a wall or on a ceiling: click where you want them. Wires join any wire they touch, so leave a gap between two wires that carry different signals. Where two wires have to cross, use a crossover: one wire goes straight over the other without touching it. Crossovers can also sit side by side, which keeps signals apart where they come out of a chip right next to each other. The Fabricator prints 4 crossovers for 1 copper.

These keys help while you build:

| Key | What it does |
|---|---|
| I | Shows the part or wire you're looking at, and the values on it. |
| R | Changes the settings of the part you're looking at: a pin's name and width, a constant's value, a clock's speed. |
| G | Chips: save the circuit you're looking at as a chip, choose a chip to place, or delete one. |
| O | The outpost's status: the sol, supplies, tanks, temperatures and materials. |
| B | This book. You can also read it at the book stand in the house. |

Right-click a switch to flip it. Once you build a circuit, you can save it as a chip, which you can place again and again. Its input pins become the chip's inputs, going into its back, and its output pins become its outputs, coming out of its front, both in alphabetical order from left to right. You'll still need the materials for every part inside it, but you won't have to rebuild it. Save every chip you build: later labs are much easier when you can reuse them.

To test a chip, place it on top of a chip tester and right-click the tester. Choose the test bench for that chip, and the tester lights green if the chip passes or red if it doesn't.

## Your Task

Your first job is a small one. Take the plane's beacon light up onto the roof of the house, run a wire down inside, and connect it to a switch on the back wall, so you can flash the light on and off by hand. You'll need to make the wire and the switch with the Fabricator. It's not much of a signal yet, but in a later lab you'll connect it to a circuit that flashes SOS on its own.

![The beacon light on the roof, wired to a switch inside the house.](beacon.png)

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] the beacon light placed on the roof of the house
- [ ] a switch inside the house, wired to the light
- [ ] the light turning on and off as you flip the switch

Everyone in the group should be ready to explain how the switch controls the light.
