# Lab 2: Collecting Water

The water from the plane won't last. Each of you drinks a cup every sol, and the garden needs more than all of you together.

There's rain now and then, and a whole lake at the door. There are tanks, pipes, a pump and four valves, and sensors on all of it. What's missing is something to run it. At the moment that's whoever goes down to the cellar in the dark.

![The water system](water-system.png)

**Build something that keeps both tanks filled by itself, never wastes rain, and never pumps dirty water. And while you're down there, stop the generator from burning coal it doesn't need to.**

Everything you need is in the cellar and the pump room beside it, by the chip tester in the house, and by the rain barrel at the front door.

## Demo Checklist

- [ ] every chip on the drawings passing its test
- [ ] `waterctl` in the cellar, wired to every sensor, the pump, the valves and the warning light
- [ ] the house tank filling from the barrel, and from the lake once the barrel is empty
- [ ] the garden tank filling only once the house tank is OK, then the house to full, then the garden to full
- [ ] the lake left alone when it's muddy, frozen or raining, or the filter is clogged
- [ ] the pump stopping when both tanks are full
- [ ] the warning light on when the house needs water and there's none to be had
- [ ] `powerctl` cutting the generator off while the battery has 3 bars or more

Everyone should be ready to explain how any of the chips works.
