## What is wrong today

Most of the friction is the whips rubbing the robot, not the balls. The plan below fixes that, but four things must be measured before any CAD, and until they are I can't call it flawless.

Diagnosis, from the CAD log (the arithmetic is mine):

- **Whips hit fixed structure every turn.** The 82.5 mm tip radius overlaps the deck by 34 mm at E, the back plate by 45 mm at F and the tiles by 20 mm at C. C and D also reach the rear frame channel corner (82.5 and 82.3 mm away). That loads both motors constantly.
- **Far too fast.** 1725 rpm at 82.5 mm is about 15 m/s at the tip.
- **Whips hit each other.** Every neighbouring shaft pair is 107.5 to 160.7 mm apart, less than two whip lengths (165 mm).
- **The channel is 96.5 mm wide, not 146.** The large ball has 2.6 mm per side, so any proud screw head or bowed rail pinches it.
- **The queue is flogged.** The ball held at the stopper sits between E and F while they keep spinning.

## The constraint that shapes the fix

The two balls differ by 20.4 mm, so no rigid gap grips both; every pinch needs about 24 mm of give. A spinning part has room for that at A to D but not at the top:

- E can be at most about 36 mm radius (turret ring 41.1 mm above it).
- F can be at most about 32 mm (back plate 35.7 mm behind it).
- That leaves an 86 mm gap between them, so a 71 mm ball is never gripped there.

This is why the old whips were made long enough to hit things.

## The new transfer

I read the path as running between A, B, E (inside of the J) and C, D, F (outside). The motor grouping and the turret bore sitting midway between E and F both point that way; please confirm.

1. **Fin wheels on A to E.** Each is a PETG hub clamped on the REX shaft with swept-back TPU 95A fins that fold as a ball passes. Nothing that spins touches anything but a ball.

| Shaft | Tip radius | Nearest obstacle | Clearance |
|---|---|---|---|
| A | 50 mm | B's wheel | 7.5 mm |
| B | 50 mm | A's wheel | 7.5 mm |
| C | 38 mm | tiles | 24 mm |
| D | 60 mm | frame channel corner, C's wheel | 22 mm |
| E | 36 mm | turret ring | 5 mm |
| F | bare shaft | none | n/a |

   - Hubs are about 16 mm radius, so fins fold enough for the large ball.
   - Pinch gaps are 62.5 mm at B–C and 64.7 mm at D–E: the small ball is squeezed 6 to 8 mm and the large ball folds the fins.
   - Shaft F and its pulley stay in place so the belt path does not change.

2. **Sprung backing flap at the top, opposite E.** A rigid PETG flap is hinged at its lower end (about z = 50) and pulled forward by an elastic band.
   - Back stop at y ≈ 113, flush with the turret bore edge, so a large ball is centred in the bore.
   - Forward stop at y ≈ 93, so a small ball is squeezed 2 to 3 mm against E.
   - The top edge stays below z = 131 to clear the stopper finger.
   - It is passive: no motor or servo, which matters with 8 of 8 motors used.

3. **A fixed PETG ramp and guides.** The ramp climbs at 21°, parallel to the A–B line and 116 mm from it, with smooth walls between wheels and countersunk screws. The large ball keeps at least 2.5 mm per side.

4. **Slow down and stop when full.** Run both motors under velocity control at about 500 to 600 rpm at the shafts (2 to 3.5 m/s surface speed). Add a beam-break at the stopper to stop the transfer once the top ball is seated.

## Measure before CAD

1. **Flywheel pick-up height.** The E wheel can only lift a ball centre to about z = 135, where the old whips reached about z = 200. If the flywheel needs the ball higher, the top stage needs a different feeder. This is the biggest risk.
2. **Turret ring outer diameter.** If the ring does not overhang E, E can grow to about 42 mm.
3. **Intake deployed pose.** It sets where the ramp starts and whether A at 50 mm reaches the hand-off; in the stowed pose the 56 mm stars already overlap shaft A.
4. **Wheel layout across the channel.** The bearings are 24 mm apart on the centre plane, which suggests each wheel must be two halves either side of them. That costs 3 to 4 mm of reach, so radii need a final trim.

Also check shaft directions, ball squash stiffness (sets fin thickness), real rail gap along the channel, and mounting holes on the back plate for the flap.

## Known soft spot

A lone small ball coasts about 50 mm between A and B on the ramp. At 600 rpm it has roughly 2.5 times the speed needed, and if it stalls it rolls back to A. If testing shows stalls, a 14 mm hump in the ramp mid-span closes the gap.

## Order of work

1. **Free test first:** trim the existing whips to E 36, C 50, D 70 mm tip radius and strip F, then run empty and compare motor current. This confirms the diagnosis before printing anything. Small balls will stall at the top until the flap exists.
2. Take the four measurements.
3. In CAD, do a 2D sweep of both ball sizes along the path before modelling any part; my reach check was on the centreline only.
4. Print one wheel pair and the flap, bench-test with both balls, then build the rest.

Nothing was changed in CAD or in the folder.