# Transfer paddle rotor

Status: approved v3 on 2026-12-15 by the user ("OK, do it your way. Go.")   (brief.json is the contract; this file explains it)

## Purpose
Balls stall halfway up the transfer and the motor slows. The surgical-tubing whips push about
0.14 N each (estimate) and move at 0.59 m/s: too soft and too slow to carry a 71 mm ball. This
part is a one-piece TPU 95A rotor with two stiff paddles that replaces a Whip Hub and its two
whips on a transfer shaft. One copy is printed first and tested on shaft A; the same file is
printed again for shafts B and C only if the test works.

## Frame
Robot frame of the snapshot jig-test-robot version 42 (saved 2026-12-01): mm, origin on the tile
top under the robot centre, x across, y front (-) to back (+), z up.

Part frame (the builder models in it, the checks test in it): hex bore axis on +z through the
origin, bed face z = 0, top face z = 72, the two paddles along +x and -x, 3 mm thick in y.

## Parts
| Part (id) | Material | Mounts to (occurrence, holes) | Print orientation | Notes |
|---|---|---|---|---|
| Paddle rotor (paddle-rotor) | Bambu TPU 95A | slides on the 8 mm REX shaft A in place of Whip Hub:1 (x -36 to 36); turns with Transfer A | shaft axis vertical, z = 0 face on the bed | hex bore through the full length; Whip Hub:1 and whips 1 and 2 come off |

## Dimensions and their sources
| Number | Value | Source |
|---|---|---|
| Shaft A axis | y -60, z 70, along x | S1 snapshot, bearing bores in both side plates |
| Space on the shaft | x -36 to 36 (72 mm), where Whip Hub:1 is | S1 snapshot |
| Side plate inner faces | x -44 and 44 | S1 snapshot |
| Deck Plate underside (hidden, on the robot) | z 120 | S1 snapshot |
| Shaft C axis, shaft B axis | y -10 z 36; y 40 z 70 | S1 snapshot, bearing bores |
| Shaft | 8 mm REX, 8 mm across flats | S2 goBILDA |
| Hex bore | 8.15 mm across flats | S3 team fit coupon, printed in PETG (not tested in TPU) |
| Length, hub, paddles | 72 mm, 20 mm hub, 2 paddles 3 mm thick, tips at 27 mm radius | S4 user-approved plan |
| Paddle free length | 17 mm (27 - 10) | S5 derived |
| Ball bends a paddle | 3 mm | S5 planned interference, an estimate |
| Section and volume | about 359 mm2, about 25900 mm3, +-15% | S8 derived |
| Density | 1.22 g/cm3 | S7 Bambu datasheet |

## Must not touch
Checked by the pipeline, through a full turn of shaft A every 15 degrees:
- within 5 mm of the Deck Plate underside (R10) and of the tiles (R11);
- within 5 mm of either Transfer Side Plate (R12, R13);
- the 35 mm square round shaft C's axis (R14).

By calculation from the measured axes, not checked by the pipeline:
- tips 23 mm under the deck on shafts A and B (50 - 27), 9 mm above the tiles on shaft C (36 - 27);
- rotors on A and C, or B and C, 6.5 mm apart at any angle (60.47 - 27 - 27);
- rotors on A and B 46 mm apart (100 - 54).

The pipeline's general clearance check is not used: the rotor sits exactly where Whip Hub:1 is
drawn, and the engine has no way to mark a robot part as removed, so it would report the old
hub as a clash.

## Loads
- A paddle bent 3 mm by the ball: about 2.7 N at the tip (fin_bending, Bambu TPU 95A), safety
  factor 2 on the root (R15). The 3 mm bend is an estimate.
- Motor: two paddles loaded, doubled, is 0.3 N m: 9% of the Core Hex's 3.2 N m stall.
- Not checked: the TPU hex bore's strength. The engine's hex bore calculation has no TPU data,
  so it is unknown, not fine. Test: twist the first print on the shaft by hand.

## Shared interfaces
None.

## Style differences accepted
Material: TPU 95A where the robot's printed parts are PETG, because the paddles must flex.
Wall: 3.0 mm paddles where the robot's thinnest printed wall is 3.5 mm, because the paddles must flex (user, after the fit stage).
Fillets: the part has none; the engine counts the hub's round surface between the paddles as 2 fillets (user, after the fit stage).

## Risks the user accepted
1. Reach: tips at 27 mm where the whips reach 45 mm. Whether a paddle touches the ball anywhere
   but the pocket between A and B is unknown: the CAD shows no ball path. Watch the first copy on shaft A.
2. A and B turn the same way; a ball between them is pushed up on one side and down on the other.
3. Nothing in the CAD drives shaft C; a rotor there does nothing unless it is driven on the robot.
4. The 8.15 mm hex bore was fitted in PETG; TPU prints tighter. The first copy is the fit test.

## Changed from the plan the user saw
The design is unchanged. Three things about how it is checked:
1. The brief covers the first rotor, on shaft A. Copies for B and C are the same file; their
   clearances are calculated above, not checked by the pipeline.
2. Clearances are checked as keep-out boxes, not the general clearance check (see above).
3. The TPU hex bore's strength cannot be calculated by the engine: unknown until the hand test.

Version 2 (2026-12-15): the wall and fillet style differences were added to the accepted list after the fit stage; the part is unchanged. The user skipped the reviewer on R15 (safety factor 69, flagged only for the large bend) to stay inside the token budget.

Version 3 (2026-12-15), edit approved by the user ("Make the paddles 5 mm longer", then "Option 1"):
- Paddle tips 27 -> 32 mm radius (free length 17 -> 22 mm). Size 64 x 20 x 72 mm, about 28000 mm3, about 34 g.
- Push at a 3 mm bend falls from about 2.7 N to about 1.3 N (fin_bending); both rough.
- Rotors go on shafts A and B only. No rotor on shaft C: two 32 mm rotors on shafts 60.465 mm apart would overlap by 3.5 mm.
- Required on the robot, not a printed part: cut the two shaft C whips to 17 mm. Their tips then reach 24.5 mm from
  shaft C: 3.9 mm from the rotor sweep (60.465 - 32.04 - 24.5, calculated) and 11.5 mm above the tiles.
  As drawn (37.5 mm, tips at 45 mm) they overlap the 32 mm rotor's sweep by 16.5 mm. The planner missed this
  overlap (11.5 mm with the 27 mm rotor) in versions 1 and 2.
- Clearances by calculation at 32 mm: deck 18 mm from A or B; rotors on A and B 36 mm apart; side plates 8 mm.
- Checks: the turn of shaft A is now sampled every 5 degrees; R16 added (the rotor stays out of the nearest part of
  the cut C whips' sweep). A box cannot prove the 3.9 mm; that number is a calculation.
- All numbers above that quote 27 mm, 17 mm free length, 23 mm to the deck or 6.5 mm between rotors are superseded.
