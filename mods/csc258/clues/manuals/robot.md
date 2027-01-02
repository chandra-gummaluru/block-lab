# Robot manual | #4a4540

=== 7 | The robot
@outpost:robot

=== 7 | Orders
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

=== 7 | Pictures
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
