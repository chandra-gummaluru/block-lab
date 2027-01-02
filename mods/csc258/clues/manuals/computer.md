# Computer manual | #33435e

=== 1 | The machines
@outpost:computer
@outpost:serial_bus
@outpost:fabricator
@circuits:tester

=== 1 | Commands
Right-click the computer and type. Enter sends it.

| | |
|---|---|
| `help` | every command there is |
| `dev` | what's plugged in, and its number |
| `help -# 1` | what device 1 is, and the words it knows |
| `dev -# 1` | ask device 1 how it's doing |
| `dev -# 1 run` | tell it to do something: here, to run |

Devices answer in 4 bits. What they mean is in that device's `help`.

=== 1 | Printing a part
1. Put a schematic in the slot on the left of the Fabricator. Under it you see what one printing takes.
2. Put the materials in the middle.
3. Tell it to start, on the computer.
4. Take out the parts on the right, and the schematic too: it isn't used up.

=== 1 | Testing a chip
Put the chip in the tester and ask the computer for `help` on the tester. It knows a test for every chip in the manuals, and says what went wrong if one fails.

=== 7 | More devices
@outpost:disk_drive
@outpost:radio

=== 7 | Programs
The computer runs MIPS the way MARS does: code at `0x00400000`, data at `0x10010000`, no delay slots. It starts at `main`, about 200,000 instructions a second.

A program reads and writes the devices at these addresses:

| | |
|---|---|
| `0xFFFF0000` | read: 1 when a byte has come in by radio |
| `0xFFFF0004` | read: that byte. The one above goes back to 0. |
| `0xFFFF0008` | read: 1 when the radio can take a byte |
| `0xFFFF000C` | write: a byte to send |
| `0xFFFF0010` | read: 1 when a key was pressed |
| `0xFFFF0014` | read: its ASCII code. The one above goes back to 0. |
| `0xFFFF8000` | write: the first pixel of the screen |

A byte comes in about every 2,500 instructions. One that nobody has read by then is gone.

=== 7 | The screen
64 by 64 pixels, one word each, row by row from the top left. A colour is `0x00RRGGBB`.

=== 7 | Subroutines
Arguments go in `$a0` to `$a3`, and the result in `$v0`. `jr $ra` goes back.

If a subroutine uses `$ra` or any of `$s0` to `$s7`, it saves them on the stack first and puts them back before it returns. The tests check.

Something to remember from one call to the next belongs in memory.

=== 7 | The robot's program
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
