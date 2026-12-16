# Transfer fin and drive hub

Status: example for the Jig test robot (approve with `jig brief freeze`).

## Purpose
A stiff PETG fin on the shaft A whip hub that pushes the ball, and a printed hub that takes the
transfer drive torque from an 8 mm REX hex shaft. Shows clearance through a named motion and the
joints near it, a cantilever load and a hex bore load.

## Frame
Test robot frame: mm, z up, origin on the tile top under the robot centre (snapshot S1).

## Parts
| Part | Material | Mounts to | Print orientation |
|---|---|---|---|
| Transfer fin (fin) | Bambu PETG Basic | whip hub A, 7.5 mm above shaft A's axis; turns with Transfer A | on its side |
| Drive hub (drive-hub) | Bambu PETG Basic | not placed: the test robot draws its shafts round | bore axis up |

## Dimensions and their sources
| Number | Value | Source |
|---|---|---|
| shaft A axis, hub radius, deck underside | y -60 z 70, 7.5 mm, z 120 | S1 snapshot |
| hex shaft | 8 mm across the flats | S2 goBILDA drawing |
| fin size and place, ball push, hub size | 36.5 x 6 x 3 mm at x 15-21; 2 N; 24 mm x 15 mm | S3 user |
| torque at the hub | 2.0 N m | S4 derived (motor stall through 24T:16T) |
| hub volume range | 5350-6550 mm3 | S6 derived |

## Must not touch
3 mm from anything as shaft A turns (0-330 deg every 30 deg) and while the other transfer
shafts turn. The fin tip passes 6 mm under the deck at 0 deg.

## Loads
2 N at the fin tip, safety factor 2. 2.0 N m through the hex bore, safety factor 2.

## Changed from the plan the user saw
Nothing.
