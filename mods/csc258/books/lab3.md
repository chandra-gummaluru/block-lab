# Lab 3: Monitoring the Weather

It's getting colder. In the morning there's ice on the barrel, and one night soon the greenhouse will freeze with everything in it. Nobody knows how close it is.

There are temperature sensors outside, in the house and in the greenhouse, and their cables run to the weather station, the clearing behind the house by the mast with the white flag. They also run to the back wall of the house, where there are five plates in a row with nothing on them.

**Make it possible to read how cold it is in all three places from inside the house, in numbers that anybody can read.**

Look on the back wall, and out at the weather station. There's no power there yet.

## What you need to do

### Get power to the weather station

There's an outlet on the outside of the house's back wall, and one in the stone post at the weather station. Run power cable over the ground between them, about 9 pieces.

### Hang up the dial and the displays

They go on the five plug points in a row on the back wall inside. From left to right: the dial (`sel1`), a letter for the place (`lbl1`), the minus sign (`sgn1`), the tens (`ten1`) and the ones (`one1`). The weather manual, at the weather station, says how you'd like to read it.

### Make the parts

The weather manual splits the work into small chips. Build each one in the clearing, test it in the house, and take it down again. Everything a display shows, down to which segments make a 3, is for you to work out from the picture of the segments.

### Put in the station

Only the last one, `station`, stays. The sensors and the dial come in on one side of the clearing, and the displays go out on the side facing the house.

- Stand with your back to the sensors. The chip goes in the middle and runs to your right. It's 4 blocks long, and its first pin is in line with `sel1` and `lbl1`.
- Leave 8 blocks behind it and 9 in front: 72 wires, and 9 pieces of power cable from the outlet.

## Demo Checklist

- [ ] every chip in the manual passing its test
- [ ] `station` wired to all three sensors, the dial and the four displays
- [ ] the dial changing the reading, with o, i or G beside it
- [ ] a reading under 10 with the tens dark, and one of 10 or more with a 1
- [ ] a reading below freezing with a minus sign
- [ ] 0 with no minus sign

Everyone should be ready to explain how any of the chips works.
