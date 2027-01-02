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
