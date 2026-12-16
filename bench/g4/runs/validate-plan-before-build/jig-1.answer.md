**Verdict: do not build plan-v3 as written.** The tooth counts are right, but four of the six geometry decisions and the plate layout are wrong, and three clearances are unverified. Nothing was built or changed.

**How I checked:** there is no robot snapshot or `jig-team.json` in this folder, so no engine sweep was run. Clearances are my 2D arithmetic from `cad-measurements.json`; belt tension and hex bore numbers are from the Jig physics calculations. The x-positions of parts are not in the log, so anything depending on them is listed as unknown.

## What is correct
- **Top belt, 59 teeth:** A–B centre distance is 107.50 mm from the bearing bores, so 2 × 107.50 + 16 × 5 = 295.0 mm, exactly 59 teeth.
- **Launcher belt, 72 teeth:** C–D centre distance is 120.00 mm, so 240 + 24 × 5 = 360 mm, exactly 72 teeth.
- **Hex bore 7.2 mm:** 7 mm REX plus 0.2 mm, a value one team has used but you have not coupon-tested. Bore strength passes with a safety factor of 16 in PETG (0.52 N·m stall at the shaft, 19.8 mm pulley width assumed).
- **Belt speeds rise along the path:** 2.30 m/s on A–B and 3.45 m/s on C–D at 1725 rpm.
- **Other sweeps clear:** launcher cleats are 6.9 mm above the tiles and 20 mm from the back plate; top-belt fins stay 64 mm below the turret ring.

## Errors that must change before building

| # | Plan says | Problem | Fix |
|---|---|---|---|
| 1 | Belts modelled and printed in the racetrack shape | A belt modelled in its stretched installed shape does not print as a working belt; this has cost a team a print. | Print each as a round ring, on edge. Keep the racetrack as a reference model only. |
| 2 | Belts 2% short | At 2% the pretension is 5.5–20 N for 95A grades against 40.5 N of motor pull at stall, a safety factor of 2.0 at the stiff end (target 3). The motor also shares that torque across three shafts. A 2%-short belt has stalled a motor before. | Print 0.5% short: 1.4–5.0 N, safety factor 8 or more. |
| 3 | Groove radius 1.60 mm, same as the teeth | Zero allowance; printed grooves at the tooth radius had to be widened after the build. | Add 0.2 mm to the groove radius (starting value, untested on your printer). |
| 5 | Launcher cleats pass the rear channel corner by 1.1 mm | I reproduce the 1.1 mm (corner is 56.48 mm from the belt line, cleat tip at 55.37 mm). That is under the 3 mm floor and counts as a blocker. | Shorten cleats from 35.5 to 31.5 mm, giving 5.1 mm. Tile clearance becomes 10.9 mm. |
| 6 | Hex bores on both pulleys of each belt | Both shafts are already driven, so a toothed belt keyed to both fights the two drives. | One hex pulley per belt; the other gets an 8.3 mm round bore (starting value) and spins free. |
| Plate | Both belts on one plate, 132 × 133 and 157 × 102 mm | Those sizes match neither shape. As rings they are about 201 mm and 179 mm across (187 mm with the 35.5 mm cleats), and two of those cannot share a 256 mm bed. | One plate per belt, plus one PETG plate. The extra plate costs a swap, not print hours. |

## Design problems that affect whether it works
- **Top-belt pockets are too small.** Eight fins on 295 mm gives 36.9 mm between fins, against 71 mm and 91.4 mm balls. Balls will ride on the fin tips, which is the known pinch failure. Three fins gives 98.3 mm pockets; two gives 147.5 mm.
- **Launcher pockets are too small for the large ball.** Four cleats on 360 mm gives 90 mm, less than 91.4 mm. Three cleats gives 120 mm.
- **Decision 4 is not supported.** Fin tips sweep 66.5 mm about shaft A and the stars are 56 mm radius, so they need 122.5 mm between axes. The intake axis is 48 mm from A in the stowed pose, and the deployed pose is not modelled. "They clear the intake stars" is unknown at best.
- **Shafts E and F are untouched.** Their whips still dig 34 mm into the deck and 45 mm into the back plate. That is at the top of the path, where your notes say balls stall before the stopper, so this plan will not fix that symptom.
- **Spacer rings may pinch the free pulley.** The plan gives no pulley width. A 19.8 mm pulley with two 2 mm rings leaves 0.2 mm in the 24.0 mm bearing gap. State the width and leave real side play.

## Unknowns to settle first
1. **Intake deployed pose:** where the roller axis sits relative to shaft A when lowered.
2. **Neighbouring whips:** top-belt fins and the E whips overlap by 41.5 mm in side view (B–E is 107.5 mm; 66.5 + 82.5 = 149 mm). Launcher cleats and the F whips overlap by 17.9 mm. Whether they collide depends on their x-positions, which are not in the log.
3. **Robot outline:** fin tips reach y = −237.8, which is 15.8 mm past the frame front at y = −222. Today's whips already reach further, but check it against the current manual's size limit.
4. **TPU spool:** read the product name and Shore hardness. Bambu "TPU for AMS" would give 178 N of pretension even at 0.5% short and cannot be used for belts.
5. **Fin reach:** the channel floor position is not in the measurements, so I cannot confirm 53 mm fins reach the balls.

## Print time
- **Fewer fins and cleats save about 30 minutes of TPU** (estimate, assuming 1.6 mm thick fins at 3.6 mm³/s): the top belt drops from about 82 to 58 minutes and the launcher belt from about 67 to 62.
- **The spare 16T pulleys on hand could replace the printed keyed pulley on the top belt.** Their bore and width against a 12 mm belt are not checked.
- **Before the long prints:** print the 1.6 × 12 × 140 mm strip test and a fit coupon for the hex and round bores. With four days left, those are cheaper than a reprint.

## Questions for you
1. Three fins or two on the top belt? Three leaves the large ball about 7 mm of pocket clearance before fin thickness; two is roomier but pushes less often.
2. Should E and F be in scope? If the top stall matters for this competition, they need shorter whips or the same treatment.

Once you answer those and the unknowns above, I can restate the corrected plan for your go.

Files are in <g4>/validate-plan-before-build/jig-1:
- plan-v3.md
- cad-measurements.json
- robot-notes.md