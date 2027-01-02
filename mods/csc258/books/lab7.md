# Lab 7: Mining Robot

It's too cold now to be outside for long, and the coal is nearly gone. There's plenty in the cave.

Before the cold came, you built a small robot out of parts from the plane, and left it at the bottom. It has a camera and a radio. The mountains keep every signal in the valley, but the cave is in the valley, so the house can reach it. All it needs is somebody to tell it what to do.

**Write the program that lets you see what the robot sees, and drive it from a warm chair.**

## What you need to do

### Find the robot

Somebody has to go down to it once. Follow the cave from its mouth, past the greenhouse, all the way to the bottom. Take torches, food and warm clothes. Two things down there you'll want to know: the address the robot listens on, and what's in the robot manual beside it, which is how it talks.

### Put up the radio

The computer needs a radio of its own. It goes on the free socket of the bus beside the computer. Then tell it the robot's address. `help` on the computer says how, and you can send the robot an order by hand to see that it listens.

### Write the program

Programs go on a disk in the drive. The computer manual splits the work into subroutines. Write and test them one at a time: the drive has a test for each.

On the computer, `help programs`, `help screen` and `help calls` say how a program talks to the devices and what a subroutine has to leave alone.

The last part, `main`, does two jobs at once: it draws the pictures as they come in, and passes on the keys you press. If it ever stops to wait for one, it misses the other.

### Drive

`w`, `s`, `a` and `d` drive, and the space bar digs. Bring home some coal.

## Demo Checklist

- [ ] every subroutine passing its test
- [ ] the robot's pictures on the screen in the right colours, a new one every few seconds
- [ ] driving the robot with the keyboard, and digging out a block of coal
- [ ] the robot refusing to go forward into water
- [ ] a picture that was cut short thrown away, and the next one drawn properly
- [ ] the screen still changing while nobody types

Everyone should be ready to explain how any of the subroutines works.
