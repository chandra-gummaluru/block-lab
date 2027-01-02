# Workshop manual | #6e2b2d

=== 1 | Materials
The scrap from the plane is on a shelf over the workshop. When it's gone:

| | |
|---|---|
| Copper, iron, coal | the cave. Smelt the first two. |
| Quartz, clay | the cave |
| Gold | the deepest part of the cave. Smelt it. |
| Glass | sand from the shore, smelted |

The pliers give back half of what a part was made of.

One piece of coal smelts eight pieces, if they go in together.

=== 1 | Wiring
- **To cross a wire**, right-click it with wire in your hand and carry on laying on the other side.
- **To join or branch wires**, right-click where they meet with a soldering iron. A silver dot shows the join.
- **To carry on a wire you laid earlier**, right-click its end with wire in your hand first.
- **To take out a wire or a part**, break it with pliers.

Two wires side by side don't join, even though they touch.

Inputs have silver terminals, and outputs have copper ones.

=== 2 | Chips
1. Build the circuit with a pin for each input and output. R names a pin, and sets how many bits it has.
2. Put a Circuit Chipper down so that it touches the circuit, and right-click it.
3. A chip needs the materials of every part in it. If you don't have them on you, make a schematic instead and print it.

When you place a chip, its inputs face you. The pins are in alphabetical order from left to right.

If you change the circuit and use the same name again, every chip with that name changes too.

=== 3 | Wide values
![A 4-bit splitter and a 4-bit combiner](splitter-combiner.png)

A gate works on every bit at once: two 5-bit values into an AND gate give 5 bits.

But 1 bit meets only the lowest bit of a wide value. To use it on all five, copy it into all five first: wire it to every input of a 5-bit combiner.
