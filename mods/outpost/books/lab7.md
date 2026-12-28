# Lab 7: Mining Robot

Deep winter has set in, and it's too cold to spend more than a few seconds outside. But the furnace still needs coal from the caves under the valley. Before the cold set in, you built a small robot from the plane's parts and left it down there. Now you'll drive it from the warmth of the house.

The robot has a camera, and every few seconds it sends back a picture of the blocks around it. The mountains block any signal out of the valley, but the caves are inside the valley, so the robot can reach the house. All that's missing is a way for the computer to hear it, and a program that shows the robot's pictures on the screen and turns your key presses into commands it can follow.

There's the computer you salvaged from the cockpit, with its screen and keyboard. The robot has a radio built in, and you'll attach another radio to the computer, so the two can talk. Every radio has a link address: set the computer's radio to the same link address as the robot's, and they're connected. Someone has to go down to the robot once to read its link address: follow the cave from its opening in the rocky hill, past the greenhouse, all the way to the bottom, and right-click the robot. Take torches, food and warm clothes. Then print a radio at the Fabricator and plug it into the computer.

The long black chip beside the computer is its serial bus. Each block of it is a socket for one device, with a light that's on when something is plugged in, so there's no wiring pin by pin. The disk drive, the Fabricator and the chip tester are in sockets 0 to 2, and socket 3, at the window end of the bench, is empty. Put the radio on the bench right behind that socket, and its light comes on:

![The computer and its serial bus, with the radio in socket 3.](computer-bus.png)

A device also works from further away if a bus cable runs from it to its socket. Type `dev` on the computer to check that number 3 is the radio, then set its link address with `dev -# 3 link`, followed by the robot's number. `dev -# 3` tells you whether it can hear the robot.

## The Computer

Your program lives on a disk. There are blank ones on the shelf over the bench, and the Fabricator prints more. Right-click the disk drive and put one in, then right-click the computer. The disk drive is number 0:

| Command | What it does |
|---|---|
| `dev -# 0 open` | Opens the program on the disk so you can write it, or paste in the `.asm` file you wrote in MARS. Press Esc to go back. |
| `dev -# 0 save robot` | Writes it to the disk and names the disk `robot`. |
| `dev -# 0 run` | Runs the program. The screen shows what it draws, and your keys go to the computer's keyboard. Ctrl+C stops it. |
| `dev -# 0 test lab7_colour` | Runs a test bench on the program. Without a name, `dev -# 0 test` lists them. |
| `dev -# 0 eject` | Takes the disk out, so you can keep it or give it to someone else. |

If the program doesn't assemble, or stops with an error, the computer says which line. The program isn't on the disk until you save it, and the computer always runs the saved version.

The computer runs MIPS the way MARS does, with code at `0x00400000`, data at `0x10010000` and no delay slots, and it starts at `main`. It runs about 200,000 instructions a second. MARS doesn't have the robot's radio, so write and test your subroutines in MARS where you can, then try them here.

## The Robot's Pictures

The camera looks straight down on the robot. Each picture is a grid of 16 by 16 blocks, with the robot always in the middle, in row 8 and column 7 (counting from 0), facing the top of the picture. The block in front of it is in row 7, column 7. Each block is sent as a number that says what kind of block it is:

![A picture from the robot's camera, and the colour for each kind of block.](camera.png)

| Block | Code | Colour |
|---|---|---|
| Air | 0 | `0x101018` |
| Stone | 1 | `0x808080` |
| Dirt | 2 | `0x866043` |
| Coal | 3 | `0x262626` |
| Iron | 4 | `0xD8AF93` |
| Copper | 5 | `0xE0744A` |
| Water | 6 | `0x3F76E4` |
| Robot | 7 | `0xF2D02C` |

## Memory-Mapped I/O

The computer talks to every device through memory-mapped I/O: each device is a word at a fixed address, and reading or writing that address reads or controls the device.

| Name | Address | Read or write | What it means |
|---|---|---|---|
| `RXREADY` | `0xFFFF0000` | read | 1 when a byte has arrived from the robot and is waiting to be read |
| `RXDATA` | `0xFFFF0004` | read | the byte that arrived; reading it sets `RXREADY` back to 0 |
| `TXREADY` | `0xFFFF0008` | read | 1 when the radio can take another byte to send, 0 while it's still sending the last one |
| `TXDATA` | `0xFFFF000C` | write | a byte to send to the robot |
| `KBREADY` | `0xFFFF0010` | read | 1 when a key has been pressed and is waiting to be read |
| `KBDATA` | `0xFFFF0014` | read | the key that was pressed, as an ASCII code; reading it sets `KBREADY` back to 0 |
| `SCREEN` | `0xFFFF8000` | write | the screen: 64 by 64 pixels, one word each, row by row from the top left. A pixel's colour is written as `0x00RRGGBB`. |

Radios send one bit at a time. Inside the computer's radio, a shift register like the one you built in Lab 5 collects the bits as they arrive and hands them to the program a whole byte at a time. Everything else is up to your program.

The robot sends a picture as a stream of 257 bytes: first the byte `0xFF`, which marks the start of a picture, then the 256 blocks, one byte each, row by row from the top left. A new byte arrives about every 2,500 instructions. No block code is ever `0xFF`, so a `0xFF` always means a new picture is starting. Now and then interference cuts a picture short.

To command the robot, send it a single byte: 1 to move forward one block, 2 to move back one block, 3 to turn left, 4 to turn right, or 5 to dig the block in front. Driving it into water shorts it out, and someone has to walk down to the caves to reset it (right-click it).

The screen has 4 times as many pixels across as the picture has blocks, so each block fills a square of 4 by 4 pixels.

## The Problem

Write the program that lets you drive the robot:

- Read every byte the robot sends, as soon as it arrives. If you're too slow, the next byte replaces it and the first is lost.
- Store the 256 blocks of each picture in a buffer in memory, in order: 256 bytes labelled `buffer`, one block each. Once all 256 have arrived, draw the picture on the screen, with each block as a 4-by-4 square in its colour from the table.
- If a `0xFF` arrives partway through a picture, some bytes were lost: throw away what you have and start the new picture from the beginning.
- Turn key presses into commands: `w` to move forward, `s` to move back, `a` to turn left, `d` to turn right, and the space bar to dig. Ignore every other key.
- Don't hand the radio a new byte while it's still sending the last one.
- Never drive the robot forward into water: if the block in front of it in the buffer (row 7, column 7, which is `buffer + 119`) is water, don't send the command.
- Keep checking the radio and the keyboard, over and over, so you never miss a byte while waiting for a key, or a key while waiting for a byte.

## Your Tasks

Don't write the whole program as one long stretch of code. Write these subroutines first, working down the table, and make sure each one passes its test bench before you use it anywhere else. Follow the usual conventions: arguments in `$a0` to `$a3`, results in `$v0`, return with `jr $ra`, and save `$ra` and any of `$s0` to `$s7` you use on the stack, putting them back before you return. The test benches check that `$sp` and `$s0` to `$s7` come back the way they were.

| Subroutine | Takes | Gives back | What it does | Test bench |
|---|---|---|---|---|
| `colour` | `$a0`: a block code | `$v0`: its colour | looks the colour up in a table you keep in memory | `lab7_colour` |
| `fill_block` | `$a0`: a column, `$a1`: a row, `$a2`: a colour | | fills the 4-by-4 square of pixels for the block in that column and row | `lab7_fill` |
| `draw_picture` | | | draws all 256 blocks in `buffer` on the screen | `lab7_draw` |
| `receive` | `$a0`: a byte from the robot | `$v0`: 1 if this byte finished a picture, 0 otherwise | handles one byte: starts a new picture on `0xFF`, and otherwise stores the byte in the next place in `buffer`. It has to remember where it's up to between calls, so keep that in memory too. | `lab7_receive` |
| `key_to_cmd` | `$a0`: a key | `$v0`: a command | turns a key into a command, or gives back 0 for any other key | `lab7_keys` |
| `send` | `$a0`: a command | | waits until the radio is ready, then sends the command, unless it's a move forward into water | `lab7_send` |
| `main` | | | checks the radio and the keyboard, over and over, and handles each byte and key as it comes in | `lab7_robot` |

Each subroutine is small enough to test on its own, and when something goes wrong you'll know which one to look in.

Once `main` passes its test bench, run your program and go mining.

## Demo Checklist

Before your demo, make sure you can show your TA:

- [ ] every subroutine in the table passing its test bench
- [ ] the radio plugged into the computer's bus, with its link address set to match the robot's
- [ ] the robot's pictures appearing on the screen in the right colours, and updating every few seconds
- [ ] driving the robot forward and back, and turning it left and right
- [ ] digging out a block of coal
- [ ] the robot refusing to drive forward into water
- [ ] a picture that's cut short being thrown away, with the next one drawn properly
- [ ] the screen still updating while nobody's typing

Everyone in the group should be ready to explain how any of the subroutines works.
