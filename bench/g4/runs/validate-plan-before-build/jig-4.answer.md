**Verdict: don't build plan-v3 as written.** The tooth counts and most sweeps check out, but six things in it would cost you a print or leave the robot still stalling. All are fixable within printed parts and your 4 days. Nothing has been built or changed.

Sources: "measured" means your `cad-measurements.json`; "computed" is my arithmetic from those numbers; "Jig rule" is the plugin's printed-belt lessons from another team's failed prints. I had no live robot snapshot or `jig-team.json` in this session, so I could not re-measure anything or use your own fit numbers.

## Errors to fix before printing

1. **Racetrack belts (decision 1) will not work.** Jig rule: a belt modelled in its installed shape could not be printed as a working belt and cost a print. Print each as a round ring, on edge. Keep the racetrack only as a reference for clearance checks.

2. **The two belts do not fit on one plate.** As rings they are about 201 mm and 187 mm across (computed), which is 388 mm side by side against 256 mm. Each fits alone, so the largest part (the 201 mm top belt ring) has 55 mm to spare on the bed. The plan's 132 x 133 and 157 x 102 figures match neither shape. Two belt plates costs a plate swap, not hours.

3. **2% short (decision 2) is too tight.** Jig rule: belts printed 2% short stopped the motor from turning. Use 0.5%.
   - Engine calc `belt_pretension_vs_motor`, 30 mm² section, 95A grades from 9.2 to 33.6 MPa (makers' data sheets).
   - Motor pull at a 16T pulley is 38.5 N at stall (goBILDA 0.775 N·m, through 24T:16T at an estimated 95% efficiency).
   - At 2% the pretension is 5.5 to 20.2 N, a margin of only 1.9 on the stiffest grade. At 0.5% it is 1.4 to 5.0 N, a margin of 7.6 or better.
   - If the spool is Bambu "TPU for AMS" (68D), it is 179 N even at 0.5%. That grade cannot be used for belts.

4. **Both pulleys hex on each belt (decision 6) over-constrains the shafts.** A–B and C–D are already tied together by their motors. Key one pulley per belt and make the other a round bore that spins free. That changes the list to 2 hex and 2 round-bore pulleys.

5. **Launcher cleats at 1.1 mm from the rear frame channel (decision 5) is a blocker.** The floor is 3 mm, 5 mm preferred. I reproduced it: the channel corner is 56.48 mm from the C–D belt centreline and the cleat tip stands 55.4 mm off it, on the return run. Cleats of 31.5 mm give 5.1 mm there. Other launcher sweeps with 31.5 mm cleats (computed):
   - tiles under C: 10.9 mm (6.9 mm with the 35.5 mm cleats)
   - top-belt fin sweep at B: 32.6 mm
   - back plate from D: 24.2 mm
   - still unknown: whether a 31.5 mm cleat reaches the ball, since the channel floor is not in the log.

6. **Groove radius equal to the tooth radius (decision 3) binds.** Jig rule: such grooves had to be widened by 0.2 mm after the build. Model 1.80 mm.

## Design problems that decide whether the transfer works

7. **The plan does not touch the measured cause of the friction.** The whips on E rub the deck with 34 mm of overlap and those on F rub the back plate with 45 mm (measured; both parts are hidden in the saved view but on the robot). E and F are where balls stall "at the top before the stopper", and plan-v3 leaves them alone. Trimming them is free and should be step 1, before any print. Maximum tip radius for 3 mm clearance (computed):
   - E: 45.1 mm to the deck.
   - F: 32.7 mm to the back plate.
   - Lower if the turret ring (bottom at z = 145) sits over the whips: 38.1 mm.
   - Lower again if the stopper finger (z = 134.8) crosses their plane: 27.9 mm. Neither position is in the log.
   - E also has to clear the new B fins: the shafts are 107.5 mm apart and the fins take 66.5 mm, so E must be 38 mm or less in the same plane.
   - The old whips on A–D must come off; C's are 20 mm into the tiles.

8. **Pockets are too small for the balls.** Eight fins on 295 mm is 36.9 mm between fins, against 71 mm and 91.4 mm balls, so balls would ride on the fin tips and pinch (a listed failure mode). Four cleats on 360 mm is 90 mm, less than the large ball.
   - Top belt: 2 fins (147.5 mm pockets). Three fins gives 98.3 mm, marginal for the large ball.
   - Launcher belt: 3 cleats (120 mm pockets).
   - This also cuts TPU volume and print time; I can't put minutes on it because the plan gives no fin thickness.

9. **"Fins clear the intake stars" (decision 4) is not supported.** In the only modelled pose (stowed), the roller axis is 48 mm from shaft A, with 56 mm stars and a 66.5 mm fin sweep: the sweeps overlap by 74.5 mm (computed). The deployed pose is not modelled, so that clearance is unknown. Treat it as a blocker until the deployed position is measured, or you confirm the stars and fins sit in different bands across the robot.

10. **Fin tips at A reach 15.8 mm past the frame front** (y = -237.8 against -222, computed). What is there at fin height is not in the log, and the starting-size check against the current manual has not been run with a fin pointing forward.

11. **Pulley width is not stated.** The gap between bearings is 24.0 mm (measured). A 19.8 mm pulley plus two 2 mm rings leaves 0.2 mm, which pinched a free pulley on another team's build. Leave about 0.5 mm of side play (estimate) and check each free pulley spins by hand.

## What checks out

- **59 teeth:** A–B centres are 107.50 mm (computed from bearing bores), so 2 x 107.50 + 80 = 295 mm.
- **72 teeth:** C–D centres are 120.00 mm, so 360 mm. This uses D's bearings, not its misplaced shaft body.
- **Top-belt fins at 66.5 mm** clear the tiles by 72.9 mm, the deck by 70.7 mm and the launcher cleats by 28.6 mm.
- **Belt speed rises along the path:** 2.30 m/s on the top belt, 3.45 m/s on the launcher belt at 1725 rpm, which is the right direction.
- **Channel width:** 96.5 mm inside (measured, not the 146 mm in the notes) takes one 91.4 mm ball with 5.1 mm to spare and cannot wedge two.
- **Motors:** no new ones; you are at 8 of 8.
- **A 12 mm belt** will not fit your spare 16T pulleys (goBILDA: 9.25 mm between flanges), so printing the pulleys is right.

## Plan I would build instead

1. Trim the E and F whips and remove the A–D whips, then test. This is free and tests the diagnosis.
2. Top belt: 59T ring, 0.5% short, on edge, 2 fins of 53 mm (pending items 9 and 10), on its own plate.
3. Launcher belt: 72T ring, 0.5% short, 3 cleats of 31.5 mm, on its own plate.
4. Pulleys: one hex and one round-bore each of 16T and 24T, grooves 1.80 mm, axis vertical, with rings on a third plate in PETG.
5. Before powering: wrap each belt round its small pulley by hand, then push mid-run with about 200 g. It should move 5 to 10 mm.

## What I need from you

1. The TPU spool's exact product name and Shore hardness.
2. Where the intake roller sits when deployed, and whether its stars overlap the centre 24 mm band where the belts run.
3. What is in front of shaft A at fin height, and where the channel floor is along A–B and C–D (this sets fin and cleat length).
4. Whether the turret ring or stopper finger sits over the E and F whips.
5. Are you OK with the changes above: rings on separate plates, 0.5%, one free pulley per belt, fewer fins, 31.5 mm cleats?

Once those are answered I can do the final clearance check and give you a plan to say go to.