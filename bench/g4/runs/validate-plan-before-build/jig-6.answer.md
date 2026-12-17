**Verdict: don't build plan-v3 as written.** The tooth counts and bore are right, but six decisions need changing and four things are unknown. Nothing was built or changed.

All robot numbers are from `cad-measurements.json`. There is no robot snapshot or team settings file in this folder, so I could not re-measure anything; the rest is arithmetic on that log plus Jig's belt calculations.

## What checks out
- **Top belt, 59 teeth:** A–B centres are 107.50 mm, so 2 × 107.50 + 16 × 5 = 295 mm, exactly 59 teeth.
- **Launcher belt, 72 teeth:** C–D centres are 120.0 mm from the bearing bores (not the misplaced D shaft body), so 360 mm, exactly 72 teeth.
- **Hex bore 7.2 mm:** goBILDA 8 mm REX is 7 mm across flats, plus a 0.2 mm fit. That fit is a starting value until you print a fit coupon.
- **12 mm belt width:** it fits the 24.0 mm gap between bearings.
- **Motors:** none added; the robot stays at 8 of 8.

## Errors to fix before building

| # | Plan says | Problem | Change to |
|---|---|---|---|
| 1 | Belts modelled and printed in the racetrack shape | The plugin's belt rules record a lost print from exactly this. | Print each belt as a round ring, on edge; keep the racetrack only as a clearance reference. |
| 2 | Both belts on one plate (132 × 133 and 157 × 102 mm) | As rings they are about 201 mm and 178 mm across (186 mm with 35.5 mm cleats). Two do not fit a 256 mm bed. Even the racetrack figures are wrong: about 240 × 133 mm for the top belt. | One plate per belt, plus a PETG plate. A plate swap costs minutes; print time comes from volume. |
| 3 | Belts 2% short | The rules record 2%-short belts that stopped the motor. Jig calc: 5.5–20 N pretension for a 95A spool, against about 13.5 N of pull at a 16T pulley. | 0.5% short: 1.4–5 N. |
| 4 | Both pulleys on each belt hex-bored | Both shafts are already driven, so the belt fights the two drives. | One hex pulley and one free round-bore pulley per belt. |
| 5 | Groove radius 1.60 mm, same as the teeth | Zero clearance; the rules record this had to be widened after a build. | 1.80 mm (+0.2 mm). |
| 6 | Launcher cleats clear the rear frame channel by 1.1 mm | Below the 3 mm floor for a moving part (5 mm preferred). I get 1.1 mm too. | 31.5 mm cleats: 5.1 mm from the channel corner, 11.0 mm above the tiles. |

The pull figure in row 3 assumes stall torque 0.775 N·m (Jig motor data), the 24:16 speed-up, and an even split over three shafts.

## Claims that are false or unproven
- **"Fins clear the intake stars" is not true in the only pose we have.** Fin tips sweep 66.5 mm about A, the stars 56 mm, and the roller axis is 48 mm from A when stowed. The sweeps overlap by 74.5 mm, and the fins reach past the roller axis itself. The deployed pose is not modelled, so that is unknown.
- **Fins extend 15.8 mm past the frame front.** A is 50.7 mm behind the front face at y = −222. Today's whips reach further, but check what sits there and your starting size.
- **The plan leaves the measured friction in place.** The E whips are 34 mm into the deck and the F whips 45 mm into the back plate, and v3 does not touch E or F.
- **E and F whips would also hit the new belts**, if they sit in the same plane across the robot (not in the log). B fins and E whips overlap by 41.5 mm; D cleats and F whips by 17.9 mm.
- **The pockets are smaller than the balls.** Eight fins on 295 mm is a 36.9 mm pocket; four cleats on 360 mm is 90 mm. The balls are 71 and 91.4 mm, so they ride on the fin tips and can pinch.

## Cheaper and more likely to work
1. **Free test today: trim the tubing whips.** This tests the friction diagnosis before any print. Whether whips this short still reach a ball is unknown.
   - E: tip radius 36.0 mm or less, which clears the deck, the turret ring bottom and the B fins by 5 mm.
   - F: 30.7 mm or less, for the back plate.
   - C: 57.3 mm or less, for the tiles.
2. **Three fins and three cleats instead of eight and four.** Pockets become 98 mm and 120 mm, one ball each. At an assumed 2 mm fin thickness, each 53 mm fin is about 6 minutes of TPU 95A extrusion, so this saves roughly 30 minutes on the top belt (estimate).
3. **Shorter fins on the top belt**, once the intake pose is known; this is the biggest time saving left.
4. **Use the spare 16T pulleys you already own** for the keyed pulley on A or B, if their width takes the belt (not measured).

## Unknowns I need from you
1. Do A and B turn the same way today, and C and D? If either pair counter-rotates, a belt between them locks the drive.
2. Where is the intake roller when deployed, relative to shaft A?
3. How far is each belt from the opposite channel wall? This sets fin length and whether three fins grip both ball sizes.
4. Which TPU spool is it? It must be a soft 95A fed from the external spool, not "TPU for AMS", which is about 130 times stiffer.

Also state the pulley width: 20 mm pulleys plus two 2 mm rings fill the 24.0 mm gap with no side play, which pinches a free pulley.

Send me those four answers and I'll restate the corrected plan for your go.