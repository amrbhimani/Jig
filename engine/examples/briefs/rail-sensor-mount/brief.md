# Rail sensor mount

Status: example for the Jig test robot (approve with `jig brief freeze`).

## Purpose
Hold a small distance sensor 100 mm above the tiles on the right drive rail, facing inward, and
cover the left rail's top grid with a strip. Shows interfaces to existing holes, a shared
interface between two new parts, tool access and a bed fit with a fixed layout.

## Frame
Test robot frame: mm, z up, origin on the tile top under the robot centre (snapshot S1).

## Parts
| Part | Material | Mounts to | Print orientation |
|---|---|---|---|
| Sensor bracket (sensor-bracket) | Bambu PETG Basic | right rail top, four M4 grid holes at x 136/152, y +-8 | base down |
| Sensor plate (sensor-plate) | Bambu PETG Basic | bracket tab, two M3 holes (shared interface IF1) | plate face down |
| Rail cover strip (rail-cover-strip) | Bambu PETG Basic | left rail top, M4 holes at x -152, y +-112 | flat, layout fixed |

## Dimensions and their sources
| Number | Value | Source |
|---|---|---|
| rail top face | z 72 | S1 snapshot |
| rail grid | 4 mm holes, 8 mm pitch | S1 snapshot, S2 goBILDA drawing |
| M4 / M3 clearance holes | 4.4 / 3.4 mm | S3 team fit test |
| sensor height, facing, strip layout | 100 mm, inward, fixed | S4 user |
| bed | 256 x 256 x 256 mm | S5 team config |
| volume ranges | planned +-10% | S6 derived |
| PETG density | 1.27 g/cm3 | S7 datasheet |
| sensor holes, 30 N knock | 16 mm apart | S8 sensor datasheet |

## Must not touch
Nothing that moves within 3 mm of the new parts through the lift's travel (0-300 mm).
Tool access: a 6 mm ball driver 30 mm long reaches each M4 head from above; a 5 mm stubby key
20 mm long reaches the M3 heads (a longer driver hits the low-side channel 24 mm out).

## Loads
30 N sideways on one M4 base hole of the bracket (4 mm bolt in the 4.4 mm hole at -8, -8), safety factor 2 (S8).

## Shared interfaces
IF1, sensor plate to bracket tab: M1 at (128, -8, 100) and M2 at (128, 8, 100), axis +x, both
parts 3.4 mm, keep-out radius 3.5 mm from 15 mm before the plane to 3.2 mm before it.

## Style differences accepted
M3 fasteners on the bracket tab and plate: the sensor's own holes are M3; the robot uses M4.
