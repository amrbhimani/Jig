**Verdict: don't build plan-v3 as written.** Six things in it would cost a print or leave the transfer jammed. Four more cannot be checked from the files I have. Nothing has been built or changed.

My numbers come from `cad-measurements.json` (the team's CAD log) plus arithmetic on it. There was no robot snapshot or `jig-team.json` in this folder, so I could not re-measure anything myself.

## What checks out

- **Tooth counts are right.** A–B centres are 107.50 mm, so 16T/16T gives 295.0 mm, which is 59 teeth. C–D centres are 120.00 mm, so 24T/24T gives 360.0 mm, which is 72 teeth.
- **Fin tip radius is consistent.** 66.5 mm matches a 16T pulley with 53 mm fins.
- **Most fixed surfaces are clear.** Launcher cleats clear the tiles by 6.9 mm and the back plate by 20 mm. The two belts clear each other by about 28 mm. The top belt is nowhere near the deck or tiles.
- **Channel width is fine.** The 96.52 mm channel takes the 91.4 mm ball with 5.1 mm to spare. The "146 mm" in the notes is wrong.
- **No rules issue.** No motors are added (8 of 8 already used) and the outline does not change.

## Errors in the plan

| # | Plan says | Problem | Fix |
|---|---|---|---|
| 1 | Belts printed in the racetrack shape | A belt modelled stretched between its pulleys does not print as a working belt; this exact mistake has already cost a team a print. | Print each belt as a round ring, on edge. Keep the racetrack only as a reference for clearance checks. |
| 2 | Both belts on one plate (132 x 133 and 157 x 102 mm) | As rings they are about 201 mm and 187 mm across, so they cannot share a 256 mm plate. I also could not reproduce the plan's footprints even for the racetrack shape. | One plate per belt. A second plate costs a plate swap, not hours. |
| 3 | Belts 2% short | Tension is 5.5–20 N for 95A grades (engine `printed_belt_pretension`, 30 mm² section). The motor can pull about 41 N at stall on a 16T pulley (0.775 N·m goBILDA stall figure, through 24T:16T), and it shares that across three shafts. The stiffest 95A grade leaves a margin of 2.0 against the 3 I asked for. A 2%-short belt has already stalled a motor. | Print 0.5% short (1.4–5 N). |
| 4 | Launcher cleats 35.5 mm, 1.1 mm from the rear channel corner | I get 1.11 mm too. That is under the 3 mm floor, and TPU cleats at 1725 rpm will touch. This is a known clash, so it blocks the build. | 31.5 mm cleats give 5.1 mm at the corner and 10.9 mm to the tiles. |
| 5 | Groove radius 1.60 mm, same as the belt teeth | Zero clearance. Printed grooves at the exact tooth radius had to be widened after a build. | 1.80 mm (starting value, not tested on your printer). |
| 6 | Both pulleys hex on each belt | A toothed belt between two shafts the motor already drives ties them together and fights the drive. | One hex and one round free-spinning bore per belt. |

## Likely errors that need your decision

- **Too many fins on the top belt.** 8 fins on 295 mm gives 36.9 mm pockets against 71 and 91.4 mm balls. Balls will ride on the fin tips and get pinched, which is the friction you are trying to remove. 3 fins gives 98 mm pockets, and 2 gives 147 mm.
- **Launcher pockets are too small.** 4 cleats on 360 mm gives 90 mm pockets, under the 91.4 mm large ball. 3 cleats gives 120 mm.
- **Fewer fins also print faster.** Each 53 mm fin is roughly 6 minutes of TPU, assuming 2 mm thick; the plan gives no fin thickness.
- **Spacer rings may pinch the free pulley.** The plan gives no pulley width. If it is 19.8 mm, two 2 mm rings leave 0.2 mm in the 24.0 mm bearing gap, which drags like an over-tight belt. Leave about 1 mm total side play (estimate).
- **The 7.2 mm hex bore is a starting value.** It is the 7.0 mm goBILDA REX plus 0.2 mm, with no fit coupon on record. A small test bore takes minutes and should come before four pulleys.
- **Check the TPU spool label.** If it is Bambu "TPU for AMS" (Shore 68D) rather than a true 95A, even 0.5% short gives about 180 N and the belt will not turn.

## Gaps in the plan

- **"Fins clear the intake stars" is not supported.** The only modelled pose is stowed, with the roller axis 48 mm from shaft A. Fins reach 66.5 mm and stars 56 mm, so the sweeps overlap by 74.5 mm; the fins reach past the roller axis itself. The deployed pose is not in the CAD, so clearance there is unknown, not fine.
- **Shafts E and F are not in the plan.** Their whips are the worst measured rubbing: 34 mm into the deck and 45 mm into the back plate, every turn. That is also the zone where balls stall before the stopper. Belts on A–B and C–D leave this untouched.
- **Trimming E and F is free and can be done today.** It tests the friction diagnosis before any printing. A 30 mm tip radius clears by:
  - back plate: 5.7 mm
  - deck: 18.1 mm
  - turret ring bottom: 11.1 mm
  - top-belt fins at B: 11 mm
  - launcher cleats at D: 34 mm or more
  - stopper finger: 0.9 mm if it passes directly over E or F (its position along the robot is not in the log); if it does, trim to 25 mm.
- **Whether the fins reach the balls is unknown.** The channel floor and roof positions are not in the log, so I cannot say a 53 mm fin, a 31.5 mm cleat or a 30 mm whip reaches a ball without squeezing it.
- **1725 rpm is fast.** The belts run at 2.3 m/s (top) and 3.45 m/s (launcher), which rises along the path as it should. But fin tips reach about 12 m/s going round the pulley. Slowing the transfer in code is free.

## Questions before "go"

1. Where does the intake roller axis sit when deployed, relative to shaft A? Or can someone model that pose?
2. What do you want on E and F: trimmed whips, or something else? Where does the stopper finger sit along the robot?
3. Where are the channel floor and roof relative to the belt runs?
4. What does the TPU spool label say (product name and Shore hardness)?
5. What speed does the code run the transfer at, and can it be lowered?
6. Are you OK with 3 fins on the top belt and 3 cleats at 31.5 mm on the launcher, instead of 8 and 4 at 35.5 mm?

Once those are answered I'll restate the corrected plan in full for your go.