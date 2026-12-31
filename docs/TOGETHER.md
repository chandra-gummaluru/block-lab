# Work for two

Some jobs go better with two people, and a few need them. They're in `blocklab/builtin/together`, and each can be done alone too, only slower.

- **The long saw.** Right-click it with a log in your hand, and then pull (right-click) in turn, one at each end. Ten good pulls make 10 planks out of a
  log; the sawbench makes 6 and the worktable 4. It jams when both pull at once. Alone it takes about half a minute.
- **Heavy things.** A **boulder**, or a **heavy crate** with everything in it. One looks at it and presses **G**, the other does the same from the other side, and
  they walk with it. **G** puts it down. It falls when they get more than 6 blocks apart. Alone, press **G** again to shove it a block along.
- **Down, not dead.** With somebody else in the world, a player who would have died lies there for a minute. Somebody who
  right-clicks them with a bandage gets them up again. **Give up** ends it at once.
- **The forge.** Stand **bellows** beside a **forge**, and right-click the forge with up to four iron ingots (and a piece of coal). One works the bellows,
  the other hits the forge with a **hammer** while the heat is between 55 and 95. That gives as much steel, from one coal; a worn metal tool comes
  out as new. Hammered too hot, it's spoiled a little. Alone, run between the two.
- **The deep shaft.** A **winch** hangs its rope down the hole in front of it, up to 60 blocks. One right-clicks the loop and hangs on it; the other holds
  right-click on the winch to let them down, with **Shift** to bring them up. Alone, **S** goes down and **W** climbs, slowly. **Shift** lets go.
- **Keys turned together.** A **key switch** is a 1 only while somebody holds right-click on it, and nobody can hold two. A **strong gate** opens on a 1,
  with all the gates joined to it. Put two keys apart and an AND between them and the gate, and it takes two people.
- **A big fish.** About one bite in eight. Somebody else beside you right-clicks with a **landing net**. Alone: twelve turns of the reel, but not while it
  pulls; the third mistake snaps the line. It cuts up into 6 raw fish.

`mod.py` has the saw, heavy things and rescue; `jobs.py` the rest.
