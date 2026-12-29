# Lab 6: Fishing

As the days get shorter, the greenhouse grows less and less, and it won't feed you through the winter on its own. But the lake is full of fish, and every fish you catch becomes a meal.

Fishing takes patience, though. A fish might bite at noon or at midnight, and a bite lasts only a moment. Someone would have to sit on the jetty watching the float day and night, all winter, and nobody can. So you'll build a machine by the lake that fishes by itself: it casts, waits, strikes when a fish bites, reels it in, puts it in the store, and starts again.

To get to the fishing machine, take the path along the shore from the front door. It leads to the yard, a gravelly clearing with a point of land in front of it. On the point there's a fishing machine, with a casting arm, a reel and a cutter for snagged lines, and a chute into a fish store. The bait box is on the bank behind the yard, on the side away from the house. Sensors tell you whether the line is out or reeled in, whether the float has gone under, and whether there's a fish on the hook. The ice sensor from Lab 2 tells you when the lake has frozen. You'll put up a clock to time each step, and a 7-segment display that shows which step the machine is on. You can print the clock and the display at the Fabricator.

Right-click the bait box to dig up worms and fill it. Right-click the fish store to clean the fish in it and put them in the food store as meals.

Everything is already cabled to the yard, where you'll build the controller. The cover plates are in the rocks, with the inputs at the back and the outputs by the water, in the order of the chip's pins:

![Everything cabled to the fishing controller in the yard.](fishing-cabling.png)

There's no power there yet, so start with that. Lay power cable over the ground from the outlet on the back wall of the house, or from cable you've already laid, to the one in the stone post, at the near side of the yard. From the house that takes about 30 pieces.

## The Sensors

| Sensor | Signal | Bits | What each value means |
|---|---|---|---|
| Bait box | `bai5` | 1 | 1 when there's bait left |
| Fish store | `ful5` | 1 | 1 when the store is full |
| Ice sensor | `ice4` | 1 | 1 when the lake has iced over, as in Lab 2 |
| Line sensor | `out5` | 1 | 1 when the line has been cast and has landed in the water |
| Line sensor | `lin5` | 1 | 1 when the line is fully reeled in (the same kind of sensor: right-click one to choose which it looks for) |
| Float sensor | `flt5` | 1 | 1 while the float is pulled under |
| Hook sensor | `fsh5` | 1 | 1 when there's a fish on the hook |
| Clock | `clk` | 1 | ticks steadily. Everything in the controller changes on a tick. Leave it at its usual speed, one tick a second (a period of 20), or the machine will be too quick for the fish. |

## The States

The machine works through one cast at a time. These are its states, and the display shows the number of the one it's in:

| State | Name | What the machine does |
|---|---|---|
| 0 | Idle | waits, with everything off |
| 1 | Cast | swings the casting arm to throw the line out |
| 2 | Wait | watches the float |
| 3 | Strike | checks whether a bite is real |
| 4 | Reel | winds the line in |
| 5 | Store | drops the fish into the store and puts fresh bait on the hook |
| 6 | Cut | cuts a snagged line free |

## The Problem

Design the controller that moves the machine from state to state and drives the arm, the reel, the chute, the cutter and the display. Some moves depend on how long the machine has been in a state: `n` is the number of ticks it has already spent there, 0 on its first tick, 1 on its second, and so on.

- In Idle, keep everything off. Once there's bait, room in the store, and the lake isn't frozen, move to Cast.
- In Cast, swing the casting arm. Once the line is out, move to Wait.
- In Wait, keep everything off. If the float goes under, move to Strike. If nothing has bitten by the machine's 15th tick in Wait (when `n` is 14), move to Reel and try again.
- In Strike, keep everything off. Plenty of fish nibble without taking the bait, so only a float that stays under for 3 ticks counts as a bite: if it's still under on the third tick (when `n` is 2), move to Reel. If the float comes back up before that, return to Wait.
- In Reel, run the reel. Once the line is in, move to Store if there's a fish on the hook, or back to Idle if not. If the line still isn't in on the 12th tick (when `n` is 11), it's snagged: move to Cut.
- In Store, open the chute for one tick, then return to Idle.
- In Cut, run the cutter for one tick, then return to Idle.

![The fishing controller you'll build.](fisher.png)

This is a finite state machine. The controller keeps the current state in a register of three flip-flops. On every tick, next-state logic works out where to go from the current state and the inputs, and output logic works out what to switch on from the current state alone. Draw the state diagram before you build anything: a circle for each state and an arrow for each move, labelled with what causes it.

Three of the moves depend on `n`. One counter is enough for all of them: count the ticks spent in the current state, and start again from 0 every time the state changes.

## Your Tasks

Don't build the controller as one big tangle of gates. Make these smaller parts one at a time, working down the table, and use the parts you've made to build the next ones. There's room for that in the yard:

1. Build the part, with an input pin for each input and an output pin for each output.
2. Make it a chip, and check that it passes its test bench in the chip tester.
3. Take it down with your pliers, to make room for the next part. You get back half of its materials, as always, so work the design out on paper first.

Only the last one, `fisher`, gets wired to the cover plates.

| Chip | Inputs | Outputs | What it works out | Test bench |
|---|---|---|---|---|
| `nextstate` | `s` (3 bits), `bai5`, `ful5`, `ice4`, `out5`, `lin5`, `flt5`, `fsh5`, `n` (4 bits) | `next` (3 bits) | which state comes after `s`, following the rules above | `lab6_next` |
| `outputs` | `s` (3 bits) | `arm5`, `rel5`, `cht5`, `cut5` | what to switch on in state `s` | `lab6_outputs` |
| `same3` | `a`, `b` (3 bits each) | `eq` | 1 when `a` and `b` are equal, so you can tell when the state is about to change | `lab6_same` |
| `fisher` | `bai5`, `ful5`, `ice4`, `out5`, `lin5`, `flt5`, `fsh5`, `clk` | `arm5`, `rel5`, `cht5`, `cut5`, `state` (3 bits) | the whole controller: a 3-bit state register that starts at 0, a `counter4` from Lab 5 that counts the ticks in each state, and the chips above, wired together | `lab6_fisher` |

`s` is never 7, and `n` never gets past the values the rules above can reach in each state, so it doesn't matter what `nextstate` does then.

Each chip is small enough to reason about on its own, and when something goes wrong you'll know which chip to look in.

## Putting It in Place

Once `fisher` passes its test bench, clear the yard and wire the chip up the way you did in Lab 2:

1. Stand with your back to the input plates (`bai5` to `out5`), facing the outputs (`arm5` to `rel5`) and the water.
2. Place the chip in the middle of the yard, in line with `bai5` and `arm5`. It's 8 blocks long and runs to your right. Leave 8 blocks behind it and 9 in front.
3. Lay a straight line of wire from each plate to its pin: 7 lines of 8 and 4 lines of 9, so print 96.
4. Two of the pins have no cable. There's a gap in the input plates for `clk`: place the clock right behind that pin, facing the same way as the chip. The other is `state`, right after `rel5`. In front of it, place your `digit` chip from Lab 3. Then stand by the water, facing back toward the chips, and place the display right in front of the `digit` chip.
5. Give it power: run cable from the outlet, at the end of the input plates, to the left end of the chip. That takes 9 pieces. The power comes out again at the other end: run 5 more pieces from there, round the corner, to the right side of the `digit` chip.
6. Right-click the bait box to fill it.

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] your state diagram, with every state and every move labelled
- [ ] every chip in the table passing its test bench in the chip tester
- [ ] `fisher` placed and wired to every sensor, the clock, the arm, the reel, the chute, the cutter and the display
- [ ] a whole catch, from Idle through Cast, Wait, Strike, Reel and Store, with the display showing each state
- [ ] a nibble that doesn't last 3 ticks, sending the machine back to Wait
- [ ] the machine reeling in and trying again after 15 ticks without a bite
- [ ] a snagged line being cut after 12 ticks of reeling
- [ ] the machine staying in Idle with no bait, a full store, or a frozen lake

Everyone in the group should be ready to explain how any of the chips works.
