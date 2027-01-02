# Lab 5: SOS

Somebody saw a light last night, very high up and moving fast. It was gone before anyone got to the switch.

The beacon on the deck is the only way a plane will ever know you're here. But nobody can sit beside a switch every night until one comes.

**Make the beacon call for help by itself, all night, every night.**

Unlike everything you've built so far, this has to remember where it is.

Look in the loft, and at the lookout: take the path behind the house and carry on up the hill. There's no power there yet.

## What you need to do

### Get power to the lookout

Run power cable over the ground from the outlet on the outside of the house's back wall to the one in the stone post at the lookout, about 15 pieces.

### Make the parts

The drawings at the lookout split the work into small chips. The one that matters most is a ring of 40 bits that goes round and round, one bit for each moment of the call. Write the whole call out in 1s and 0s before you build it. What it has to say, and when, is in the note in the loft.

Leave the clock out of your chips, and give each one a `clk` pin instead. The tester works the clock itself.

### Free the beacon

Since Lab 1 the switch on the wall has been wired straight to the beacon. Take that wire out. From now on the switch only tells the lookout (`swt1`), and the lookout works the beacon (`bcn3`).

### Put in the signaller

Only the last one, `sos`, stays.

- Stand with your back to `day3` and `swt1`, facing the lake. The chip goes in the middle and runs to your right. It's 3 blocks long, with its first pin in line with `bcn3`.
- There's no plug point for the clock. It goes right behind the `clk` pin, facing the same way as the chip.
- That takes 24 wires, and 8 pieces of power cable from the outlet.

Then turn on the switch in the house, and wait for night.

## Demo Checklist

- [ ] every chip on the drawing passing its test
- [ ] `sos` wired to the daylight sensor, the switch, a clock and the beacon
- [ ] the beacon calling at night, with the right timing, over and over
- [ ] the beacon dark by day, and while the switch is off
- [ ] the call starting from the beginning when the switch is turned on again

Everyone should be ready to explain how any of the chips works.
