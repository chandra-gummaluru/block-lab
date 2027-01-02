=== bus | Machine labels | Serial bus
**SERIAL BUS**

One socket for each device, counted from the computer, starting at 0. A light means there's something in it.

Put a device on top of a free socket and it's plugged in.

=== manual-20 | Computer manual | Page 20
**Programs**

A program lives on a disk. Put a disk in the drive and give the drive its words:

| Word | |
|---|---|
| `open` | write the program, or paste it in. Esc goes back. |
| `save`, and a name | put it on the disk |
| `run` | start it. Ctrl+C stops it. |
| `test`, and a name | check it. On its own: every test there is. |
| `eject` | take the disk out |

It runs MIPS the way MARS does: code at `0x00400000`, data at `0x10010000`, no delay slots. It starts at `main`, and runs about 200,000 instructions a second.

=== robot | Machine labels | Mining robot
**MINING ROBOT**

Has a radio built in. Two radios can hear each other when they have the same link address. Right-click the robot to read this one's.

Not waterproof. If it gets wet, right-click it to reset it.

=== robot-orders | Robot manual | Orders
One byte for each order:

| | |
|---|---|
| 1 | forward |
| 2 | back |
| 3 | turn left |
| 4 | turn right |
| 5 | dig in front |

We drive with `w`, `s`, `a`, `d`, and the space bar to dig. Ignore every other key.

Never send it forward into water.

=== camera | Robot manual | Pictures
![What the camera sees, and the colours to draw it in](camera.png)

Every few seconds it sends a picture: `0xFF` to say that one is starting, then 256 bytes, one for each block, row by row from the top left. The robot is always in row 8, column 7, counting from 0, and faces the top.

| Code | Block | Colour |
|---|---|---|
| 0 | air | `0x101018` |
| 1 | stone | `0x808080` |
| 2 | dirt | `0x866043` |
| 3 | coal | `0x262626` |
| 4 | iron | `0xD8AF93` |
| 5 | copper | `0xE0744A` |
| 6 | water | `0x3F76E4` |
| 7 | robot | `0xF2D02C` |

No block is ever `0xFF`. If one comes in the middle of a picture, the rest of that picture is lost: start again with the new one.

=== registers | Computer manual | Page 21
**Where the devices are in memory**

| Address | Name | |
|---|---|---|
| `0xFFFF0000` | `RXREADY` | read: 1 when a byte has come in |
| `0xFFFF0004` | `RXDATA` | read: that byte. Sets `RXREADY` to 0. |
| `0xFFFF0008` | `TXREADY` | read: 1 when the radio can take a byte |
| `0xFFFF000C` | `TXDATA` | write: a byte to send |
| `0xFFFF0010` | `KBREADY` | read: 1 when a key was pressed |
| `0xFFFF0014` | `KBDATA` | read: its ASCII code. Sets `KBREADY` to 0. |
| `0xFFFF8000` | `SCREEN` | write: the first pixel |

A byte comes in about every 2,500 instructions. If nobody has read the last one by then, it's gone.

=== screen | Computer manual | Page 22
**The screen**

64 by 64 pixels, one word each, row by row from the top left. A colour is `0x00RRGGBB`.

A picture from the robot is 16 by 16 blocks. To fill the screen, each block is a square of 4 by 4 pixels.

=== calls | Computer manual | Page 23
**Subroutines**

Arguments in `$a0` to `$a3`, the result in `$v0`, back with `jr $ra`.

If you use `$ra` or any of `$s0` to `$s7`, save it on the stack first and put it back before you return. The tests check.

Something that has to be remembered from one call to the next belongs in memory.

=== robot-parts | Drawings: robot | The program
| Subroutine | Takes | Gives back |
|---|---|---|
| `colour` | a block's code | its colour |
| `fill_block` | a column, a row, a colour | |
| `draw_picture` | | |
| `receive` | a byte from the robot | 1 if it finished a picture, 0 if not |
| `key_to_cmd` | a key | the order, or 0 |
| `send` | an order | |
| `main` | | |

- Keep the 256 blocks of a picture in memory at `buffer`, a byte each.
- `fill_block` fills the 4 by 4 pixels of one block. `draw_picture` does all 256 in `buffer`.
- `receive` starts a picture at `0xFF`. Any other byte goes in the next place in `buffer`.
- `send` waits for the radio. It doesn't send a *forward* if the block in front, in `buffer`, is water.
- `main` keeps checking the radio and the keyboard, over and over. If it stops to wait for one, it misses the other.
