=== programs | how a program talks to the devices
It runs MIPS the way MARS does: code at 0x00400000, data at 0x10010000, no
delay slots. It starts at main, about 200,000 instructions a second.

0xFFFF0000  read   1 when a byte has come in by radio
0xFFFF0004  read   that byte (and the one above goes back to 0)
0xFFFF0008  read   1 when the radio can take a byte
0xFFFF000C  write  a byte to send
0xFFFF0010  read   1 when a key was pressed
0xFFFF0014  read   its ASCII code (and the one above goes back to 0)
0xFFFF8000  write  the first pixel of the screen

A byte comes in about every 2,500 instructions. One that nobody has read by
then is gone.

=== screen | the pixels on the screen
64 by 64 pixels, one word each, row by row from the top left. A colour is
0x00RRGGBB.

=== calls | what a subroutine may change
Arguments in $a0 to $a3, the result in $v0, and back with jr $ra.

If it uses $ra or any of $s0 to $s7, it saves them on the stack first and puts
them back before it returns. The tests check.

Something to remember from one call to the next belongs in memory.
