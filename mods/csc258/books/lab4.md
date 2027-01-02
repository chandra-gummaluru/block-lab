# Lab 4: Heating

Now you can see how cold it is, and it isn't good.

The house only has to be warm enough to live in. The greenhouse is harder. Once the food from the plane is gone, all you eat will grow in there. It can freeze on a clear night and cook on a sunny afternoon, and nobody can watch it day and night.

There's a stove that heats the house, a heater in the greenhouse, and vents in its roof. Each of them burns as much coal as any other machine while it's on.

**Make the house and the greenhouse keep themselves at the temperature you set, without burning more coal than it takes.**

Look around the greenhouse, by the stove in the house, and on the terrace: the shelf of rock on the far side of the greenhouse, where all the cables end. There's no power there yet.

## Demo Checklist

- [ ] every chip on the drawing passing its test
- [ ] `heatctl` wired to the three sensors, the three dials, the stove, the heater, the vents and the frost light
- [ ] the stove lit when the house is colder than its dial, and off once it isn't
- [ ] the greenhouse left alone while it's within its drift
- [ ] its heater on when it's too cold, and its vents open when it's too warm, but only if it's colder outside
- [ ] the frost light on below freezing
- [ ] the right answer with the greenhouse at −15 and its dial at 15

Everyone should be ready to explain how any of the chips works.
