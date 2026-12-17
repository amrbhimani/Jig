## Validation of plan-v3: not ready to build yet

Nothing was started or changed. I checked the plan against `cad-measurements.json` and `robot-notes.md` by recomputing its numbers. The belt lengths are right, but there are five things to fix first and four things the measurements cannot confirm.

### What checks out

| Plan item | My recomputation | Result |
|---|---|---|
| Top belt 59 teeth (295 mm) | A–B centres 107.50 mm, 16T both ends: 2 x 107.5 + 80 = 295 mm | Exact |
| Launcher belt 72 teeth (360 mm) | C–D centres 120.00 mm (from the bearing bores, not the misplaced D shaft body), 24T both ends: 240 + 120 = 360 mm | Exact |
| Fin tip radius 66.5 mm | 12.73 pitch radius + 0.77 backing + 53 | Matches |
| Cleat to rear channel corner 1.1 mm | Corner is 56.48 mm from the C–D line, cleat tips at 55.37 mm | Matches (1.11 mm) |
| Top belt vs launcher belt | B–C is 150.5 mm; tip sweeps sum to 121.9 mm | 28.6 mm apart |
| Launcher cleats vs tiles | C is 62.3 mm above the tiles, cleat tip 55.4 mm | 6.9 mm clear (today's whips dig in 20 mm) |
| Launcher cleats vs back plate | Tips reach y = 158.8, plate at 179 | 20 mm clear |
| Hex bore 7.2 mm | Assumes goBILDA REX is 7 mm across flats (from memory, not in your files) | Plausible; print a bore coupon first |

### Errors to fix before building

1. **Fins and the intake stars (decision 4) do not clear in the only pose that is modelled.** The intake axis is 48 mm from shaft A, the stars have a 56 mm radius and the fins sweep 66.5 mm. The two sweeps overlap by 74.5 mm in the stowed pose. The deployed pose is not in the CAD, so "they clear" has no measurement behind it.

2. **Fin tips sweep 15.8 mm past the front of the robot.** Shaft A is at y = -171.29, so the tips reach y = -237.8, while the frame front and funnel wings are at y = -222. Anything on that front face gets hit, and a fin parked pointing forward adds to the robot's length for the size check.

3. **1.1 mm to the rear channel corner is too little.** The cleats are 35.5 mm of TPU on an untensioned belt moving 3.45 m/s, passing a metal corner about 38 times a second. Belt flutter and print tolerance will use up 1.1 mm. Shortening the cleats to about 32 mm gives roughly 4.5 mm.

4. **Groove radius equal to tooth radius (decision 3) leaves zero clearance.** Printed PETG grooves come out small and TPU teeth come out fat, so the belt will ride high on the teeth. On a belt already 2% short, that means over-tension or skipping. Make the groove about 0.15–0.2 mm larger than the tooth.

5. **Hex bores on both pulleys (decision 6) make the belt fight the existing drive.** The shafts are already timed to each other by the motor drive, so the pulley teeth must land in phase with it.
   - **C–D (24T):** a hex step of 60° is exactly 4 teeth, so re-indexing a pulley changes nothing. The mismatch can be up to half a tooth (2.5 mm).
   - **A–B (16T):** re-indexing gives 7.5° steps, so up to 0.83 mm of mismatch remains.
   - **Fix:** give one pulley per belt a round bore of about 8.2 mm so it idles on the shaft. Both shafts turn at the same speed, so it barely slips.
   - **Check first:** confirm on the robot that A and B, and C and D, turn the same way. If either pair counter-rotates, a belt locks them.

### Gaps in the plan

- **E and F are not addressed.** Their whips rub the deck by 34 mm and the back plate by 45 mm on every turn. That is the most likely cause of the "stalls at the top before the stopper" problem, and v3 leaves it as is.
- **The E and F whips also reach into the new belts.** E's 82.5 mm whips overlap the fins at B by 41.5 mm (B–E is 107.5 mm). F's overlap the cleats at D by 17.9 mm (D–F is 120.0 mm). Tubing catching a fin at 1725 rpm can wrap.
- **Minimum fix:** trim the whips to under about 45 mm on E and 32 mm on F, which costs no print time.
- **"Drop straight on" (decision 1) is not true.** Each shaft sits in bearings on both sides of the pulley, so a closed belt only goes on by pulling shafts A, B, C and D and threading them back through. The 2% short belts also need stretching 5.9 mm and 7.2 mm.
- **Pulley width is not specified.** There is 24.0 mm between bearings; with two 2 mm rings per pulley that leaves 20 mm for a pulley with flanges around a 12 mm belt.

### What I could not validate

- **Whether the belts actually grip the balls.** No floor or guide surface of the ball path is in the measurement log. If balls sat on the tiles under shaft A, the fin tips would be 72.9 mm up and miss the 71 mm ball by 1.9 mm. This needs one measurement of the path surface under each belt.
- **Large ball on the launcher belt.** The cleats are 90 mm apart and the large ball is 91.4 mm, so it rides on the cleat tips rather than sitting in a pocket.
- **Belt tension at 2% short.** It is a reasonable starting figure, but there is no tensioner and TPU creeps.
- **Real centre distances.** The CAD has shaft D drawn 12 mm off its bearings, so calliper A–B and C–D on the robot before printing.

### Print time

- **One plate for both belts:** it fits, but tightly. The launcher belt works out at 157 x 111 mm, not the plan's 157 x 102 (38.2 + 1.5 + 2 x 35.5). Side by side that is 244 mm of the 256 mm, before the gap between parts. It saves one plate change and heat-up, not printing time, and a TPU failure loses both belts.
- **Use the spare 16T pulleys.** The notes list spare 16T HTD 5 mm pulleys on hand. If their bore fits the shafts, pulleys A and B need not be printed. Check the flange gap: if it is 9 mm, narrow the top belt to 9 mm, which also prints faster.
- **Fewer fins.** The 8 fins are about half the top belt's plastic (roughly 7.6 of 16.5 cm³), and at 36.9 mm spacing they act as a brush, not pockets. Dropping to 4–6 is the largest time saving, but only once the ball-path measurement shows the grip is still enough.
- **Test first.** A short tooth-and-groove test strip and a bore coupon take minutes and protect the long TPU print.

### Before you build

Fix the five errors, decide what happens to E and F, and take three measurements: the deployed intake pose, the ball-path surface under each belt, and the rotation direction of each shaft pair.

Files checked, all in `<g4>/validate-plan-before-build/plain-4/`: `plan-v3.md`, `robot-notes.md`, `cad-measurements.json`.