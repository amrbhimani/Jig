**Verdict: do not build plan-v3 as written.** The belt lengths and the motor count are right, but I found 4 blockers and 6 errors. Nothing was started or changed.

Sources: every robot number is from `cad-measurements.json` (I had no robot snapshot or Fusion connection, so I measured nothing new). Clearances are my arithmetic on those logged points in the side view, not an engine sweep. Part sizes are from the Jig parts and print references; calculations are named.

## What checks out

- **Top belt, 59 teeth:** A–B centres are 107.50 mm (logged bearing bores), so 2 × 107.50 + 16 × 5 = 295 mm = 59 teeth exactly.
- **Launcher belt, 72 teeth:** C–D centres are 120.00 mm, so 240 + 24 × 5 = 360 mm = 72 teeth exactly. This uses D's bearings, not its shaft body, which sits 12 mm off in the CAD.
- **Hex bore 7.2 mm:** goBILDA 8 mm REX is 7 mm across flats, so 7.2 mm is a sensible starting fit.
- **12 mm belt width:** fits the 24.0 mm gap between bearings.
- **Speed:** at 1725 rpm the top belt runs 2.30 m/s and the launcher belt 3.45 m/s, so speed rises along the path.
- **Motors:** none added; the robot is already at 8 of 8.
- **Launcher belt, other surfaces:** cleat tips clear the tiles by about 6.5 mm and the back plate by about 35 mm.
- **Top belt, hidden parts:** fin tips clear the deck by about 70 mm.

## Blockers

1. **Decision 4 is wrong: the fins do not clear the intake stars in the only pose that is modelled.**
   - The roller axis is 48 mm from shaft A when stowed, the star radius is 56 mm and the fin tip radius is 66.5 mm.
   - That is 74.5 mm of overlap, and the fins reach past the roller axis itself.
   - The deployed pose is not in the CAD, so clearance there is unknown. With 53 mm fins the roller axis must be at least 125.5 mm from shaft A when lowered (66.5 + 56 + 3).

2. **Top-belt fins stick 15.8 mm past the frame front.** Shaft A is 50.7 mm behind the front face (y = -222) and the fins sweep 66.5 mm. Staying 3 mm inside needs a tip radius of 47.7 mm or less, which is fins of about 34 mm. What sits in that path, and the effect on starting size, are unknown.

3. **Decision 5: 1.1 mm at the rear frame channel is a rub.** The rule is 3 mm minimum, 5 mm preferred, soft parts included; my arithmetic gives about 0.7–1.1 mm. Cleats of 31.5 mm instead of 35.5 mm give 5.1 mm there and about 10.5 mm to the tiles.

4. **The plan says nothing about shafts E and F, where the measured friction is.**
   - E's whips cut 34 mm into the deck and F's 45 mm into the back plate, every turn. That matches "balls stall at the top".
   - If those whips stay, they also hit the new belts: E's overlap the top-belt fins at B by 41.5 mm, and F's overlap the launcher cleats at D by 18.3 mm.
   - Trimming is free and tests the diagnosis before any print. E needs a tip radius of 43 mm or less (deck is 48.1 mm above it); F needs 30.7 mm or less (back plate is 35.7 mm away).
   - Clearance from E to the stopper finger and turret ring is unknown; their positions over E are not logged.

## Design errors

5. **Decision 2, 2% short, is too tight.**
   - Engine calc `belt_pretension_vs_motor`, 30 mm² section, any 95A grade: pretension is 5.5–20.2 N.
   - Against that, the motor can pull 40.5 N at a 16T pulley and 27.0 N at a 24T pulley. This assumes the whole 0.516 N·m stall torque at one shaft (0.7747 N·m × 16/24), although each motor drives three shafts.
   - Safety factor is 2.0 and 1.3 against a required 3, so it fails. A 2%-short belt has stalled a motor before.
   - At 0.5% short, pretension is 1.4–5.0 N and the safety factor is 8.0 and 5.4, so it passes.
   - If the spool is Bambu "TPU for AMS" (68D), 2% short is 714 N. Check the label.

6. **Decision 1, racetrack shape, is wrong and contradicts decision 2.** A belt printed in its installed shape cannot also be 2% short, and a belt modelled installed has already cost a team a print. Print each belt as a round ring, on edge, with fin height not scaled.

7. **Decision 3, grooves at exactly 1.60 mm, will bind.** Printed grooves at the tooth radius had to be widened by 0.2 mm after a build. Model 1.80 mm.

8. **Decision 6, both pulleys hex, over-constrains each belt.** The two shafts are already tied by the motor drive, so the belt fights it. Use one hex and one round free-spinning bore per belt. The 24T pair cannot be re-clocked at all, because a 60° hex step is exactly 4 teeth.

9. **Fin count gives pockets smaller than the balls.**
   - Top belt: 8 fins on 295 mm is 36.9 mm pockets, against 71 and 91.4 mm balls. Balls ride on the fin tips and pinch.
   - Launcher belt: 4 cleats on 360 mm is 90 mm, under the 91.4 mm ball.
   - 3 fins (98 mm pockets) and 3 cleats (120 mm) fit one ball per pocket and print faster.
   - Fin thickness is not in the plan, and the distance from belt to channel floor is not in the log, so the right fin length is unknown.

10. **Spacer stack is not specified.** The plan gives no pulley width. A 19.8 mm pulley with two 2 mm rings leaves 0.2 mm in the 24.0 mm gap and pinches a free pulley. Leave about 0.5–1 mm total (my estimate).

## Printing

- **The one-plate claim is wrong.** I could not reproduce 132 × 133 and 157 × 102 mm. As rings the belts are about 202 mm and 187 mm across (179 mm with 31.5 mm cleats). Each fits the 256 mm bed alone; both together do not.
- **Two plates cost a plate swap, not hours.** Time comes from volume.
- **Where the time saving is:** fewer fins. My estimate, assuming 2 mm thick fins at the 3.6 mm³/s TPU 95A flow limit:

  | Belt | As planned | With 3 fins / 3 shorter cleats |
  |---|---|---|
  | Top | about 19 cm³, 90 min | about 13 cm³, 60 min |
  | Launcher | about 15 cm³, 68 min | about 13.5 cm³, 62 min |

- **Feed:** TPU 95A must come from the external spool, not the AMS, and should be dried first.
- **Pulleys:** PETG is a separate plate anyway. You have spare 16T HTD pulleys; a goBILDA 16T is only 9.25 mm between flanges, so using one needs a 9 mm belt. That saves at most one printed pulley.

## Before I revise the plan

1. With the intake lowered, how far is the roller centre from shaft A on the real robot?
2. Do the whips on E and F stay, get trimmed, or come off?
3. How far is the channel floor from shafts A–B and C–D (what the ball is pressed against)?
4. What is on the TPU spool label (product name and Shore hardness)?
5. What bore do your spare 16T pulleys have?
6. What is at the frame front in line with the belt, and how long is the robot at the start of a match?

Not checked: the current game manual (size, 4-ball limit) and any fit-coupon numbers for your printer.

**Decision for you:** I'd trim the E and F whips first (free, about an hour, and it tests the friction diagnosis), then revise to a v4 with ring belts 0.5% short, 3 fins and 3 cleats, 31.5 mm cleats, 1.80 mm grooves and one keyed pulley per belt. The catch is that top-belt fin length stays open until questions 1, 3 and 6 are answered. Want me to write v4 on that basis?