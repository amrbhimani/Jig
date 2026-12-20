# Sensor mount, two parts

Status: rehearsal of parallel builders (spec 6.4), derived from the engine example `rail-sensor-mount` (the rail cover strip left out). Frozen by the director.

## Purpose
Hold a small distance sensor 100 mm above the tiles on the right drive rail, facing inward. Two new parts, each built by its own builder at the same time: a bracket bolted to the rail, and a plate the sensor screws to, bolted to the bracket's tab through two shared M3 holes (interface IF1).

## Frames
Robot frame (snapshot S1): mm, z up, origin on the tile top under the robot centre.

| Part | Part frame | Print orientation |
|---|---|---|
| Sensor bracket (sensor-bracket) | origin on the rail top between the four M4 holes, axes as the robot's (x across, y back, z up), base face on z = 0. Base 36 x 32 x 4 mm from (-16, -16, 0), its four M4 holes (R9) running along z; an upright tab 4 mm thick on the -x edge (x -16 to -12) rising to z 40; two gussets 16 x 4 x 16 mm on the base behind the tab, one at each y edge | base down |
| Sensor plate (sensor-plate) | origin on the plate's tab-side face between its two holes, axes as the robot's; the plate (3 x 28 x 20 mm) lies on the -x side of x = 0, centred on y and z | plate face down |

## Dimensions and their sources
| Number | Value | Source |
|---|---|---|
| rail top face | z 72 | S1 snapshot |
| rail grid | 4 mm holes, 8 mm pitch | S1 snapshot, S2 goBILDA drawing |
| M4 / M3 clearance holes | 4.4 / 3.4 mm | S3 team fit test |
| sensor height, facing | 100 mm, inward | S4 user |
| bed | 256 x 256 x 256 mm | S5 team config |
| volume range | planned +-10% | S6 derived |
| PETG density | 1.27 g/cm3 | S7 datasheet |
| sensor holes, 30 N knock | 16 mm apart | S8 sensor datasheet |
| shared holes in each part's frame | bracket (-16, +-8, 28) on the tab's outer face, plate (0, +-8, 0) on its tab-side face, axis x, through: each builder's view gives them under `interfaces` | S9 derived from IF1 |

## Shared interface
IF1, plate to bracket tab: M1 at robot (128, -8, 100) and M2 at (128, 8, 100), axis +x, 3.4 mm in both parts. Each builder's view of the brief gives these holes in its own part's frame (`interfaces`); the fit stage checks that they line up. No part-stage requirement repeats them, nor the four rail holes of R9.

## Must not touch
Nothing that moves within 3 mm of the new parts through the lift's travel (0-300 mm). Tool access: a 6 mm ball driver 30 mm long reaches each M4 head from above; a 5 mm stubby key 20 mm long reaches the M3 heads.

## Loads
30 N sideways on one M4 base hole of the bracket (4 mm bolt in the 4.4 mm hole at -8, -8), safety factor 2 (S8).

## Style differences accepted
M3 fasteners on the bracket tab and plate: the sensor's own holes are M3; the robot uses M4.
