**Short answer:** don't print the pulleys in TPU, and you don't need 24T pulleys at all. Print the belts in TPU 95A (fins printed as part of the belt), print the few pulleys you need in PETG, and use your spare 16T pulleys for the rest. Nothing to buy, nothing to CNC.

Nothing is built yet. All robot numbers below come from `cad-measurements.json`; there is no robot snapshot or Fusion connection in this session, so I have not re-measured anything or run a full sweep.

## Why not TPU pulleys
- **Strength is fine, stiffness is not.** A TPU 95A hex bore at motor stall (0.516 N·m at the shaft) sees 5.3 MPa against a 29.6 MPa limit. But 95A TPU is only 9–34 MPa stiff, so the teeth and bore squash, the belt rides up and skips, and the bore wobbles at 1725 rpm.
- **PETG does the job with a large margin.** The same bore in PETG, 22 mm long, sees 2.9 MPa against 51 MPa (safety factor 17.8). It also prints much faster than TPU.

## What was wrong with plan v1
| v1 item | Problem | v2 |
|---|---|---|
| CNC aluminium side plates | You have no CNC access. | Dropped; the existing bearings already carry the shafts. |
| 6 bought 24T pulleys | On C–D with 35 mm fins, the tips pass 1.4 mm from the rear frame channel corner (floor is 3 mm). | 16T everywhere; the same fins clear by 7.7 mm. |
| 3 bought belts, 24 glued fins | Purchase, and 8 fins per belt leaves 37–40 mm pockets for 71–91 mm balls. | Printed TPU belts with 2–3 fins each. |
| Belt 3 (D–F), 40 mm fins | Tips go 18.0 mm into the back plate and 5.6 mm into the deck, which is the same rubbing you have today. | Fins 17 mm at most. |
| Two pulleys on shaft D | 12 + 12 mm in a 24.0 mm gap leaves zero side play. | One printed double pulley, 22.5 mm wide. |
| "Stopper not needed" | Your notes say it must stay to keep a queued ball off the flywheel. | Stopper stays. |

## Plan v2
**Step 0, today, no printing: trim the whips.** The measured cause of the friction is whips rubbing every turn: E into the deck by 34 mm, F into the back plate by 45 mm, C into the tiles by 20 mm. Trim to a tip radius of 43 mm on E, 30 mm on F and 57 mm on C. This is your fallback if the belts don't work out. Whether trimmed whips still reach the balls is unknown; test it on the robot.

**Step 1: printed belts on the v1 layout (A–B, C–D, D–F).**

| Part | Qty | Material | Details |
|---|---|---|---|
| Belt 1, A–B | 1 | TPU 95A | 59 teeth (centres 107.50 mm), 9 mm wide, 2 fins × 40 mm |
| Belt 2, C–D | 1 | TPU 95A | 64 teeth (centres 120.00 mm), 3 fins × 35 mm |
| Belt 3, D–F | 1 | TPU 95A | 64 teeth (centres 120.00 mm), 3 fins × 17 mm |
| Double 16T pulley for D, hex bore | 1 | PETG | 7.2 mm across flats, drives belts 2 and 3 |
| Free 16T pulleys for B, C, F, round bore | 3 | PETG | 8.3 mm bore, spin free on the shaft |
| Keyed 16T pulley on A | 1 | your spare | goBILDA, 12 mm wide |
| Spacer rings | as needed | PETG | leave about 0.75 mm side play per side |

- **Belts:** modelled as round rings, printed on edge, 0.5% short, one per plate (about 140–175 mm across). Fins are 4 mm thick at the root.
- **Pulleys:** printed with the axis vertical and 45° flanges, so no supports. The hex and round bore sizes are starting values; print one pulley first and try it on a spare shaft.
- **E:** keeps its whips, trimmed to 43 mm tip radius.
- **Print time:** my estimate is 1.5–2.5 h per belt and under 1 h per pulley; use the slicer's figure.

## The numbers behind it
- **Belt tension:** printed 0.5% short, a 95A belt pulls 1.0–3.7 N against 40.5 N the motor can make at a 16T pulley (margin 11× or better).
- **Spool grade:** if the spool is Bambu "TPU for AMS" (Shore 68D), the same belt pulls 131 N and the motor will not turn it. Read the spool label before printing.
- **Fin stiffness:** a 2 mm fin gives only 0.04–0.14 N at 10 mm of bend; the large ball weighs 0.41 N. A 4 mm fin gives 0.15–0.56 N at 5 mm of bend, which is marginal on a soft spool. Print one test fin first.
- **Clearances against the logged surfaces:** belt 2 clears the frame channel by 7.7 mm and the tiles by 13.6 mm; belt 3 clears the back plate by 5.0 mm.
- **Speed:** at 1725 rpm the belt runs 2.3 m/s and fin tips reach about 8.8 m/s on the wraps. That throws a ball rather than carrying it. Plan to cap transfer power in code and start around 40–50%.

## Open risks
1. **Unproven at this speed.** I found no load or life test of a printed TPU timing belt, and the 0.5%-short rule has not yet been confirmed on a working belt.
2. **Belt 1 against the intake.** The roller axis sits 48 mm from shaft A when stowed, with a 56 mm star radius, and the deployed pose is not in the CAD. Measure from shaft A to the nearest star tip with the intake down; the 40 mm fins need at least 59 mm.
3. **Belt 3's 17 mm fins may not reach the ball.** The ball cannot pass behind this belt (35.7 mm from F to the back plate, against a 71 mm small ball), so the front run carries it. Where the ball sits there is not in the log.
4. **Only the logged surfaces are checked.** Channel rails and floors are not in the log. Before printing belts, cut cardboard discs at each tip radius (54, 49 and 31 mm) and hold them on each shaft.
5. **Rules:** no motors added (8 of 8 used) and the outline is unchanged. I did not check the current manual this session.

## Four days
- **Day 1:** trim whips and test; read the spool label; print the pulleys and a test fin; do the cardboard check.
- **Day 2:** print the belts and fit belt 2 first. Before powering: every free pulley spins by hand, and a 200 g push mid-run moves the belt 5–10 mm.
- **Day 3:** tune power and drive. Decide by the end of the day: belts or trimmed whips.
- **Day 4:** no changes; print a spare of each belt.

## What I need from you
1. With the whips off, is the 24 mm gap between the bearings empty on A, B, C, D and F, or do the drive pulleys sit there?
2. Do A and B turn the same way, and do C, D and F turn the same way?
3. What is the exact TPU spool (product name and Shore hardness)?
4. How many spare 16T pulleys do you have?
5. Can the code cap transfer motor power?
6. Where exactly do balls stall "partway up"?

Go on this plan, or go on step 0 only?