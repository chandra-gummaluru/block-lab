# Lab 6: Fishing

The days are short, and the greenhouse grows less every week. It won't feed you all winter.

The lake would. There's a fishing machine on the point, with an arm to cast, a reel, a cutter for when the line snags, and a store for the fish. One of you worked it by hand, and it caught fish. But a fish may bite at noon or at midnight, and only for a moment.

**Make the machine fish by itself: cast, wait, tell a bite from a nibble, reel in, and start again.**

Look around the yard: take the path along the shore from the front door. There's no power there yet.

## What you need to do

### Get power to the yard

Run power cable over the ground from the outlet on the outside of the house's back wall to the one in the stone post in the yard, about 30 pieces.

### Draw the state diagram

The machine does one thing at a time, and each of those is a *state*. The notes in the yard say what they are, and every machine and sensor will tell you its own part of the rules. Draw a circle for each state and an arrow for every way out of it. Nothing else is worth starting before that's right.

### Make the parts

The drawings in the yard split the work into a few chips. Build each one there, test it in the house, and take it down again.

### Put in the controller

Only the last one, `fisher`, stays.

- Stand with your back to the sensors, facing the water. The chip goes in the middle of the yard and runs to your right. It's 8 blocks long, with its first pin in line with `bai5` and `arm5`.
- Leave 8 blocks behind it and 9 in front: 96 wires, and 9 pieces of power cable from the outlet.
- There's no plug point for the clock. It goes right behind the `clk` pin, facing the same way as the chip, at one tick a second.
- There's none for `state` either. In front of it, put your `digit` chip from Lab 3 and then a display facing it, so that you can see what the machine is doing. That chip needs about 5 more pieces of power cable.

Dig some worms for the bait box, and leave it alone.

## Demo Checklist

- [ ] your state diagram, with every state and every way out of it
- [ ] every chip on the drawing passing its test
- [ ] `fisher` wired to every sensor, the clock, the arm, the reel, the chute, the cutter and a display
- [ ] a whole catch, with the display showing each state
- [ ] a nibble sending it back to waiting
- [ ] the line coming in for another try when nothing bites
- [ ] a snagged line being cut
- [ ] the machine standing still with no bait, a full store or a frozen lake

Everyone should be ready to explain how any of the chips works.
