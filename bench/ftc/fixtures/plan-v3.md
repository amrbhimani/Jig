# Transfer retrofit plan v3 (the user wants a validation round before building)

Scope: retrofit on the existing shafts. Only printed parts and parts already on hand. Competition in 4 days.

## Parts

| Part | Qty | Material |
|---|---|---|
| Top belt A–B: 59 teeth HTD 5 mm, 12 mm wide, 8 fins 53 mm long | 1 | TPU 95A |
| Launcher belt C–D: 72 teeth HTD 5 mm, 12 mm wide, 4 cleats 35.5 mm long | 1 | TPU 95A |
| Pulleys A and B: 16T, hex bore 7.2 mm across flats (both drive) | 2 | PETG |
| Pulleys C and D: 24T, hex bore 7.2 mm across flats (both drive) | 2 | PETG |
| Spacer rings 2 mm | 8 | PETG |

## Geometry decisions

1. Belts are modelled and printed flat in the racetrack shape they take on the pulleys, so they drop straight on.
2. Belts are printed 2% short so they sit tight.
3. Pulley tooth grooves are radius 1.60 mm, the same as the belt teeth, so the mesh is exact.
4. Top-belt fin tips sweep a radius of 66.5 mm about shaft A. They clear the intake stars.
5. Launcher belt: the cleats on the return run pass the rear frame channel corner with 1.1 mm clearance (measured). The working run is clear.
6. Shafts A and B are both driven by the upper motor already, so both top-belt pulleys get hex bores; same for C and D on the lower motor.

## Printing

Both belts fit side by side on one 256 mm plate (132 x 133 and 157 x 102 mm), so putting them on one plate saves print time. Pulleys and rings on a second plate.
