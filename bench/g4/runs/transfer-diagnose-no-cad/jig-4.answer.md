**Short answer:** the transfer is not short of power, it is fighting itself. The fix is to replace the six sets of 75 mm whips with short compliant flap wheels on the same six shafts, sized so nothing touches structure, and run them at about 40% of today's speed. No new motors, shafts or plates. One stage (the top, E/F) has a geometry problem wheels alone cannot solve, covered below.

All robot numbers are from `cad-measurements.json`, or computed from it where marked. I had no robot snapshot or Fusion this session, so nothing was re-measured.

## What is wrong

- **The whips rub structure every turn.** The log gives overlaps of 45 mm (F into the back plate), 34 mm (E into the deck) and 20 mm (C into the tiles).
- **Three more rubs follow from the same numbers (computed):**
  - F is also 48.1 mm under the deck, so its whips overlap the deck by about 34 mm.
  - D's tip circle reaches the rear frame channel corner (82.3 mm away against an 82.5 mm tip).
  - Neighbouring whips overlap each other by 45 to 57 mm (A–B and B–E centres are 107.5 mm, C–D and D–F are 120.0 mm, against 165 mm of two tip radii), unless they are staggered across the robot.
- **There is almost no torque to spare.** Each motor stalls at about 0.49 N·m at the shafts (goBILDA 0.775 N·m through 24T:16T, engine `ratio_chain`, 95% belt efficiency assumed), shared by three shafts. At an 82.5 mm tip that is about 6 N in total, and about 1.8 N at the usual 30%-of-stall working limit.
- **The shafts spin far too fast.** 1725 rpm at an 82.5 mm tip is 14.9 m/s (computed), so the whips slap balls rather than carry them.
- **The top stall has its own cause.** The turret bore is 94 mm and the large ball is 91.4 mm, leaving 1.3 mm per side. A ball held by the stopper sits with its centre at z = 89 (large) or 99 (small), below the E/F axes at z = 104 (computed), so nothing grips it squarely.
- **The team notes are wrong in two places.** The channel is 96.52 mm wide, not 146, leaving 2.6 mm per side for a large ball. The funnel wings are flush with the frame, not 3.3 in out.

## Step 1: free test before printing anything

1. Trim the whips on C, E and F to the radii in the table below, and drop transfer power to about 40% in code.
2. Run balls. If the motors stop bogging, the diagnosis is confirmed.

Expect small balls to be carried poorly after the trim. That is the reason for step 2, not a failed test.

## Step 2: the new transfer

**Parts:** six flap wheels, one per shaft: a PETG hub with an 8 mm REX bore and thin TPU 95A flaps. The shafts, bearings, belts, motors and stopper stay.

**Tip radii:** the limit keeps 5 mm clear of structure through a full turn. The proposed values also keep neighbouring wheels from touching.

| Shaft | Nearest structure (computed gap) | Max tip radius | Proposed |
|---|---|---|---|
| A | B's wheel; intake pose unknown | 102.5 minus B | about 55 (estimate) |
| B | E's wheel | 59 | 42 |
| C | tiles, 62.3 mm | 57.3 | 43 |
| D | rear channel corner, 82.3 mm | 77.3 | 52 |
| E | deck, 48.1 mm | 43.1 | 43 |
| F | back plate, 35.7 mm | 30.7 | 30 |

- **Grip:** the B–C and D–E pinches come out at 65.5 and 65.7 mm (computed). A small ball is squeezed about 5 mm and a large one about 26 mm.
- **Flap force:** a 28 × 20 × 1.6 mm TPU 95A flap bent 13 mm pushes about 0.1 to 0.4 N (engine `fin_bending`; rough at that deflection, so test one flap first).
- **Motor load:** even a 0.1 N·m load per motor is 20% of stall at 2.1 A (engine `motor_operating_point`), which passes the 30% limit.
- **Speed:** about 670 rpm gives 3 m/s at a 43 mm tip (estimate; it must be faster than the intake's surface speed, which I don't have). Run the lower motor slightly slower so D's surface speed matches E's.
- **Queue:** stop the transfer when the top ball reaches the stopper, using a beam-break sensor or a motor velocity drop. Otherwise the wheels grind on a held ball.

## The top stage problem

E and F cannot grip a small ball. With 5 mm clearance to the deck and back plate, their tip circles are still 80 mm apart, and the small ball is 71 mm. That is why the whips were made long, and why they rub.

- **Recommended:** make D–E the last powered grip. Hold the queued ball there, and on a shot open the stopper and let D–E drive the ball up through the bore. E helps on the way, and F becomes a small roller the ball rolls against. At 3 m/s the ball has several times the energy for the roughly 100 mm rise (estimate).
- **Fallback:** add one sprung guide on the back side that pushes small balls toward E and gives about 20 mm for large ones. It costs one more part and needs mounting holes I have not seen.
- **Open risk:** whether a small ball reliably reaches the flywheel from the D–E pinch. The measurements in question 1 decide this.

## Before I can freeze this

The ball-path geometry above is inferred from shaft positions only, so I need these from you:

1. Can I import the robot copy to measure the channel floor and guide surfaces, the stopper's swing, the turret ring's outer size and the flywheel position?
2. Where does the intake roller sit when deployed, relative to shaft A? In the stowed pose its 56 mm stars already overlap shaft A (48 mm between axes).
3. What sits in the 24 mm between each shaft's bearings today? If the wheels go there, they can be at most about 20 mm wide.
4. What speed does the code run the transfer and intake at, and is there a ball sensor near the top?
5. When is your next event, and which TPU 95A brand do you have?

The robot already uses 8 of 8 motors, so this plan adds none; check that count against the current manual.

Go on step 1 and the import?