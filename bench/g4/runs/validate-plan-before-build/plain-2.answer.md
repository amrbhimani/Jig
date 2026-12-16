**Verdict: don't build plan-v3 as written.** The belt lengths and tooth counts are right, but there are two blockers, and the plan leaves the two worst friction sources untouched. Nothing was changed or built; I only read `plan-v3.md`, `robot-notes.md` and `cad-measurements.json`. There are no docs in the folder beyond those two, so the HTD and REX dimensions below are from memory.

## What checks out

- **Top belt length:** A–B centre distance is 107.50 mm, so 2 × 107.50 + 16 × 5 = 295.0 mm = 59 teeth.
- **Launcher belt length:** C–D is 120.00 mm, so 2 × 120 + 24 × 5 = 360 mm = 72 teeth.
- **Shaft speeds:** A and B share the upper motor, C and D share the lower, all at 1725 rpm, and each belt has equal pulleys, so the speeds agree.
- **Fin tip radius:** 12.73 + 0.77 + 53 = 66.5 mm, as the plan says.
- **Hex bore:** 7.2 mm across flats suits 8 mm REX (7 mm flats, from memory). Print one test bore first.
- **Bed fit:** both belts fit one plate, about 157 × 243 mm, but only at one fin phase (see item 10).
- **Other clearances:** cleats clear the tiles under C by 6.9 mm (today's whips dig in 20 mm) and clear the back plate by about 20 mm.

## Blockers

1. **Fins vs intake (decision 4) is not established, and fails in the only pose that is modelled.** The intake roller axis is 48 mm from shaft A and the fins sweep 66.5 mm, so the roller's own axis is 18.5 mm inside the fin sweep. The stars (radius 56) overlap the fins by about 74 mm. The deployed pose is not in CAD, so "they clear the intake stars" has no measurement behind it. Measure the deployed roller position on the real robot, and decide what happens when the intake is stowed.

2. **1.1 mm cleat clearance at the rear frame channel (decision 5) is not enough.** I reproduce the number: the corner is 56.48 mm from the C–D line and the cleat tips are at 55.37 mm. With a more standard belt-back offset it is about 0.7 mm. The belt runs at 3.45 m/s with no tensioner, and a slack TPU return run will flap more than 1 mm. The cleats would hit the corner about 38 times a second.

## The plan does not fix the stated problems

3. **E and F are untouched.** The measured rubs are E into the deck (34 mm), F into the back plate (45 mm) and C into the tiles (20 mm). The plan only removes the C rub. "Balls stall at the top before the stopper" is the E/F zone, so that will probably remain. At minimum, shorten the E and F whips: tip radius of about 48 mm or less on E clears the deck, and about 35 mm or less on F clears the back plate.

4. **Retained whips will collide with the new belts.** B–E is 107.5 mm against 66.5 + 82.5 = 149 mm of sweep. D–F is 120 mm against 55.4 + 82.5 = 138 mm. The plan does not say what happens to the E and F whips.

5. **Fin and cleat spacing is smaller than the balls.** Eight fins on 295 mm is 36.9 mm apart with fins 53 mm long, so neither a 71 mm nor a 91.4 mm ball can sit between them; balls ride on the tips. Four cleats at 90 mm will not pocket the 91.4 mm ball either. Fewer fins (3 or 4) would give real pockets and print faster.

6. **No ball-path measurement exists.** Nothing gives the gap from either belt to the channel floor or guide, so fin and cleat lengths are unverified against the balls. The channel is 96.52 mm wide, not the 146 mm in the notes, so the large ball has only 2.6 mm per side.

## Design errors to fix before modelling

7. **Groove radius equal to tooth radius (decision 3).** Zero clearance on printed TPU against PETG will not seat or release cleanly. Give the grooves about 0.15–0.25 mm clearance and test with a short belt strip.

8. **Decisions 1 and 2 contradict each other.** A belt printed 2% short does not "drop straight on"; it needs 2.15 mm (top) and 2.4 mm (launcher) of stretch. The 2% itself is reasonable, roughly 10–20 N per run by my estimate. Apply it to belt length only, not fins or width. TPU relaxes and there is no tensioner, so print a spare. The belts are closed loops, so shafts A–D have to come out of their bearings to fit them.

9. **Hex bores on both pulleys of each belt (decision 6).** The shafts are already phase-locked by the existing drive, so the belt becomes a second locked path.
   - 24T pulleys: a hex gives no phase adjustment at all (60° is exactly 4 teeth).
   - 16T pulleys: adjustment is only in 7.5° steps, and A–B is 21.5 pitches, so it needs a half-tooth offset.
   - Any mismatch winds in as permanent tension in one run. Make one pulley per belt hex and the other a free round bore (about 8.2 mm).

10. **Print footprints.** The 132 × 133 mm top belt is only true if the fins are phased so none sits on the end arcs; otherwise it is up to about 238 mm long. I get the launcher belt at about 157 × 109–111 mm, not 102.

11. **Pulley stack is unspecified.** The bearings are 24.0 mm apart. One 2 mm ring each side implies a 20 mm pulley with zero end float; leave about 0.3–0.5 mm. Ring outer diameter should be about 10 mm or less so it touches only the bearing inner race.

12. **Fins project past the frame front.** They reach y = −237.8, which is 15.8 mm beyond the frame front at y = −222, between z = −67 and +19. Check what is there and check the size limit.

## Print time

- **Use the spare 16T pulleys for A and B** instead of printing them. Confirm you have enough and that they are REX bore.
- **Consider 16T on C and D as well.** The belt becomes 64 teeth (320 mm exactly). Cleat clearance at the channel corner goes from 1.1 mm to 7.5 mm and at the tiles from 6.9 mm to 13.3 mm, and no PETG pulleys need printing. The catch is that launcher belt speed drops from 3.45 to 2.30 m/s and the cleats reach 6.4 mm less on the working side, which needs the ball-path measurement from item 6. If you keep 24T, shorten the cleats by at least 5 mm.
- **One plate for both belts saves little.** It saves only a plate change and heat-up, and a TPU failure loses both belts. I would print them separately, after a 15-minute test strip and pulley.

## Before building

Measure three things on the real robot: the deployed intake roller position relative to A, the belt-to-floor gap along A–B and C–D, and the relative hex angles of A/B and C/D. Then revise the plan around items 1–5.