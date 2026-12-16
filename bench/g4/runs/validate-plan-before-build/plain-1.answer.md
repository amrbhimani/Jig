**Verdict: don't build plan-v3 as written.** The belt lengths and pulley choices check out, but four things in it are wrong or would work badly, and two claims can't be confirmed from the data we have. Nothing was changed; I only read `plan-v3.md`, `robot-notes.md` and `cad-measurements.json`.

## Errors to fix

1. **E and F are untouched, and they are the biggest measured friction.** The whips on E overlap the deck by 34 mm and on F overlap the back plate by 45 mm, every turn. The plan only replaces A–B and C–D, so the "stalls at the top before the stopper" problem stays. The E whips (82.5 mm) would also overlap the new top-belt fins near B by about 41 mm, and the F whips overlap the D cleats by about 18 mm.
2. **The 1.1 mm cleat clearance at the rear frame channel is too small.** I reproduced the number (corner is 56.5 mm from the C–D line, cleat tips at 55.4 mm). On a 120 mm unsupported TPU span at about 3.5 m/s, the cleats will hit the corner.
3. **Groove radius equal to tooth radius (1.60 mm) will not mesh.** Printed parts need clearance; with none, the belt rides high on the pulley and skips. Use about 0.15–0.2 mm more on the groove.
4. **The plate sizes are wrong.** With 53 mm fins the top belt is about 240 x 133 mm, not 132 x 133. The launcher belt is about 160 x 111 mm, not 157 x 102. Both on one plate needs about 249 of 256 mm, which leaves no usable margin.
5. **The large ball does not fit between launcher cleats.** Four cleats on 360 mm gives 90 mm pockets; the large ball is 91.4 mm. The top-belt fins are 37 mm apart, so they can only brush the balls, not carry them. That may be intended for the top belt, but not for the cleats.

## Claims I could not confirm

- **"Fins clear the intake stars."** In the only modelled pose the roller axis is 48 mm from shaft A, and fin sweep plus star radius is 122.5 mm, so they overlap heavily. The deployed pose isn't in the CAD; it needs measuring on the robot.
- **"Both pulleys drive."** This is fine only if A and B turn the same way, and likewise C and D. Speeds match (1725 rpm), but direction isn't in the measurements. If a pair counter-rotates, the belt stalls the motor.
- **Ball squeeze.** The wall or floor opposite each belt isn't measured, so I can't say whether fixed-length fins suit both a 71 mm and a 91.4 mm ball.

## What checks out

- **A–B:** centre distance is 107.5 mm, so 16T pulleys need exactly 59 teeth.
- **C–D:** centre distance is 120.0 mm, so 24T pulleys need exactly 72 teeth. This uses the bearing bores, not the misplaced D shaft body.
- **Shaft stack:** a 20 mm pulley plus two 2 mm rings fills the 24 mm between bearings, so 8 rings is right.
- **Clearances:** cleats clear the tiles by 6.9 mm and the back plate by about 20 mm; fins are well below the deck and turret.
- **2% short:** reasonable for TPU with no tensioner, as long as it is done by scaling the pitch to 4.9 mm, not by dropping a tooth.
- **7.2 mm hex bore:** matches 8 mm REX if its flats are 7 mm, which is from my memory, not your files. Print a test ring first.

## Print time

- **Use 16T pulleys on C and D too.** The belt becomes exactly 64 teeth, and cleat clearance at the frame corner goes from 1.1 mm to about 7.5 mm. The catch is the belt runs a third slower and its working face sits 6.4 mm further from the ball.
- **Use the spare 16T pulleys you already have.** If there are four and their bore fits, no pulleys need printing. They are probably for 9 mm belts, so the belts would need narrowing from 12 mm.
- **Print the belts on separate plates, top belt first.** One plate saves only a few minutes of warm-up, and one failure would lose both. Test the first belt's fit before committing the second.
- **Trim the E and F whips.** About 46 mm tip radius on E and 33 mm on F stops the rubbing at zero print cost, if they still reach the ball.

## Before I start

1. Do A and B turn the same direction, and do C and D?
2. How far is the intake roller axis from shaft A when deployed?
3. How many spare 16T pulleys are there, and what bore and belt width?
4. Should the launcher cleats carry the large ball in a pocket, or just push it?

Installing closed belts means pulling shafts A–D, so allow time for that within the 4 days.