# Lab 4: Heating

Now you can see how cold it is, and it isn't good.

The house only has to be warm enough to live in. The greenhouse is harder. Once the food from the plane is gone, all you eat will grow in there. It can freeze on a clear night and cook on a sunny afternoon, and nobody can watch it day and night.

There's a stove that heats the house, a heater in the greenhouse, and vents in its roof. Each of them burns as much coal as any other machine while it's on.

**Make the house and the greenhouse keep themselves at the temperature you set, without burning more coal than it takes.**

Look around the greenhouse, at the stove in the house, and on the terrace: the shelf of rock on the far side of the greenhouse, where all the cables end. There's no power there yet.

## What you need to do

### Get power to the terrace

There's an outlet by the front door of the house and one in the stone post on the terrace. Run power cable over the ground between them, about 30 pieces.

### Hang up the dials and the frost light

- The dial for the house (`set1`) goes on the back wall, inside.
- The two for the greenhouse go on its end wall: how warm it should be (`set2`, 0 to 15), and how far it may drift (`dft2`, 0 to 3).
- The frost light (`frs2`) goes outside, beside the greenhouse door.

### Make the parts

The heating manual, on the terrace, splits the work into small chips. Build each one there, test it in the house, and take it down again. Every decision here is a comparison, so most of the work is one good subtractor.

It also says how the greenhouse behaves, and when you want it left alone.

### Put in the controller

Only the last one, `heatctl`, stays.

- Stand with your back to the sensors and dials. The chip goes in the middle of the terrace and runs to your right. It's 6 blocks long, and its first pin is in line with `dft2` and `frs2`.
- That takes 56 wires, and 6 pieces of power cable from the outlet.

## Demo Checklist

- [ ] every chip in the manual passing its test
- [ ] `heatctl` wired to the three sensors, the three dials, the stove, the heater, the vents and the frost light
- [ ] the stove lit when the house is colder than its dial, and off once it isn't
- [ ] the greenhouse left alone while it's within its drift
- [ ] its heater on when it's too cold, and its vents open when it's too warm, but only if it's colder outside
- [ ] the frost light on below freezing
- [ ] the right answer with the greenhouse at −15 and its dial at 15

Everyone should be ready to explain how any of the chips works.
