# Lab 2: Collecting Water

The water from the plane won't last. Each of you drinks a cup every sol, and the garden needs more than all of you together.

There's rain now and then, and a whole lake at the door. There are tanks, pipes, a pump and four valves, and sensors on all of it. What's missing is something to run it. At the moment that's whoever goes down to the cellar in the dark.

![The water system](water-system.png)

**Build something that keeps both tanks filled by itself, never wastes rain, and never pumps dirty water. And while you're down there, stop the generator from burning coal it doesn't need to.**

Everything you need is in the cellar and the pump room beside it. The chip tester is upstairs, by the computer.

## What you need to do

### Make the parts

There's too much here for one big tangle of gates. The water manual, on the cellar wall, splits it into small parts, each of them a chip. Build one on the cellar floor, make it a chip, test it upstairs, and take it down to make room for the next. Later ones are made out of earlier ones.

What you've all agreed on, such as who gets water first, is on the wall of the pump room.

### Put in the controller

Only the last two go on the walls for good: `waterctl`, and `powerctl` for the generator.

The sensors come in through the plug points on the wall by the generator, and the pump and the valves are on the wall across from it. Both are in the order of the chips' pins, so every wire can be a straight line:

- Stand with your back to the sensors. The chips go in the middle of the room and run to your right.
- `waterctl` is 7 blocks long and starts in line with `clg4` and `low1`.
- `powerctl` goes right after it, in line with `bat1` and `brk1`. Power passes from one to the other.
- That's 15 lines of 4 wires, and 5 pieces of power cable from the outlet.

### Hang up the warning light

Beside the house tank is a plug point for a light, the other end of `low1`.

## Demo Checklist

- [ ] every chip in the manual passing its test
- [ ] `waterctl` in the cellar, wired to every sensor, the pump, the valves and the warning light
- [ ] the house tank filling from the barrel, and from the lake once the barrel is empty
- [ ] the garden tank filling only once the house tank is OK, then the house to full, then the garden to full
- [ ] the lake left alone when it's muddy, frozen or raining, or the filter is clogged
- [ ] the pump stopping when both tanks are full
- [ ] the warning light on when the house needs water and there's none to be had
- [ ] `powerctl` cutting the generator off while the battery has 3 bars or more

Everyone should be ready to explain how any of the chips works.
