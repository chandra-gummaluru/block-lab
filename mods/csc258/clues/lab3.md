=== readings | Crew notebook | How we want to read it
We measure temperature in *notches*. Water freezes at 0, and it never gets past 15, above or below.

From left to right on this wall: the dial, a letter for the place, the minus, the tens, the ones.

- No 07. Under 10, the tens stay dark.
- The minus is lit only below zero. Not at 0.
- −15 is a minus, a 1 and a 5.

=== digits | Drawings: weather | Sheet 1: digits and letters
Segments to light:

| | |
|---|---|
| 0 | 0 1 2 3 4 5 |
| 1 | 1 2 |
| 2 | 0 1 3 4 6 |
| 3 | 0 1 2 3 6 |
| 4 | 1 2 5 6 |
| 5 | 0 2 3 5 6 |
| 6 | 0 2 3 4 5 6 |
| 7 | 0 1 2 |
| 8 | all of them |
| 9 | 0 1 2 3 5 6 |
| o, outside | 2 3 4 6 |
| i, inside | 4 |
| G, greenhouse | 0 2 3 4 5 |

A small g looks just like a 9.

=== station-parts | Drawings: weather | Sheet 2: the parts
| Chip | In | Out |
|---|---|---|
| `mux4` | `a`, `b`, `c`, `d` (5 each), `s` (2) | `y` (5) |
| `signmag` | `t` (5) | `neg`, `mag` (4) |
| `tensones` | `v` (4) | `ten`, `ones` (4) |
| `digit` | `v` (4) | `d` (7) |
| `label` | `s` (2) | `l` (7) |
| `station` | `sel1` (2), `tmp1`, `tmp2`, `tmp3` (5 each) | `lbl1` (7), `sgn1`, `ten1`, `one1` (7) |

- `mux4`: `s` picks `a`, `b`, `c` or `d`. Three 2-to-1 multiplexers will do it.
- `mag`: how many notches from zero.
- `digit` never gets more than 9, and `label` never gets 3.
- `station` is all the others, wired together.

=== wide | Wiring handbook | Wide values
![A 4-bit splitter and a 4-bit combiner](splitter-combiner.png)

A gate works on every bit at once: two 5-bit values into an AND gate give 5 bits.

But 1 bit meets only the lowest bit of a wide value. To use it on all five, copy it into all five first: wire it to every input of a 5-bit combiner.
