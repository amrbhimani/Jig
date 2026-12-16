**Verdict: don't build plan-v3 as written.** The tooth counts and bore size are right, but two clearances fail, four decisions repeat mistakes that the printed-belt rules record as having already cost a print or stalled a motor, and the plan leaves shafts E and F rubbing. Nothing was built or changed.

There is no robot snapshot or team config in this folder, so I could not re-measure. Every robot number below comes from `cad-measurements.json` plus my arithmetic. Belt tension and bore stress were run with the Jig engine.

## What checks out

| Item | Check | Result |
|---|---|---|
| Top belt, 59 teeth | A–B centres 107.50 mm, 16T both ends: 2 × 107.50 + 80 = 295.0 mm | 59 teeth exactly |
| Launcher belt, 72 teeth | C–D centres 120.00 mm, 24T both ends: 240 + 120 = 360.0 mm | 72 teeth exactly |
| Hex bore 7.2 mm | REX is 7.0 mm across flats; PETG bore at motor stall (0.52 N·m at the shaft) | Safety factor 16; 7.2 is a starting fit, not from a coupon |
| 12 mm belt width | 24.0 mm between bearings | Fits |
| Launcher cleats vs tiles | Lowest tip z = -156.1, tiles at -163 | 6.9 mm clear |
| Top fins vs launcher cleats | B–C centres 150.5 mm against 66.5 + 55.4 mm | 28.6 mm clear |
| Deck, back plate, turret ring | Against both belts' tip sweeps | All clear by more than 60 mm in height, 20 mm to the back plate |

Shaft D's centre is taken from its bearings, which is correct; its shaft body is misplaced in the CAD.

## Blockers

1. **Launcher cleats, return run (decision 5).** I reproduce the plan's 1.1 mm: the frame channel corner is 56.5 mm from the belt line and the cleat tips reach 55.4 mm. That is under the 3 mm floor, and TPU cleats grow at speed. Cleats of 31.5 mm give 5.1 mm here and 10.9 mm to the tiles.

2. **"Fins clear the intake stars" (decision 4) is not supported.** The roller axis is 48 mm from shaft A in the stowed pose, the fin sweep is 66.5 mm and the stars are 56 mm. The two sweeps overlap by 74.5 mm, and the fins reach 18.5 mm past the roller axis. Whether they actually touch depends on where the stars sit across the robot relative to the 12 mm belt, which is not measured. The deployed pose is not modelled at all. This is unknown, not clear.

## Design errors

3. **Belts modelled as racetracks (decision 1).** A belt modelled in its installed shape cannot be printed as a working belt. Model each as a round ring, printed on edge with the width vertical. Keep the racetrack as a reference-only model for clearance checks.

4. **One plate for both belts.** As rings they are about 201 mm and 179 mm across (187 mm with the current cleats), so each needs its own plate. This costs a plate swap, not hours: print time comes from volume. I also cannot reproduce the plan's footprints. From its own geometry the racetracks would be about 241 × 133 and 231 × 111 mm, not 132 × 133 and 157 × 102.

5. **2% short (decision 2).** Belts printed 2% short were so tight the motor would not turn. Use 0.5%, and do not shrink the fin height with it.

   | Belt | Motor pull at pulley | Tension at 2% | Margin at 2% | Tension at 0.5% | Margin at 0.5% |
   |---|---|---|---|---|---|
   | Top (16T) | 40.5 N | 5.5–20.2 N | 2.0 | 1.4–5.0 N | 8.0 |
   | Launcher (24T) | 27.0 N | 5.5–20.2 N | 1.3 | 1.4–5.0 N | 5.4 |

   The range covers 95A spools from softest to stiffest; margins are for the stiffest, against a target of 3. Pull is at motor stall, and each motor also drives two other shafts. If the spool is Bambu "TPU for AMS" (Shore 68D), tension is about 180 N even at 0.5%, so that grade cannot be used.

6. **Groove radius 1.60 mm, equal to the tooth (decision 3).** Printed grooves at exactly the tooth radius had to be widened after the build. Model 1.80 mm.

7. **Both pulleys hex on each belt (decision 6).** Both shafts are already driven, so two keyed pulleys tie them together through the belt, and the hex positions will not line up with the tooth phase. Key one pulley per belt and give the other a round bore. The free pulley needs real side play: a 19.8 mm pulley with two 2 mm rings in a 24.0 mm gap leaves only 0.2 mm. The plan does not state the pulley width.

8. **Too many fins for the balls.** Each ball needs its own pocket, or it rides on the fin tips and gets pinched.
   - Top belt: 8 fins on 295 mm is a 36.9 mm pocket, against 71 and 91.4 mm balls. Two fins give 147.5 mm; three give 98.3 mm, which is tight for the large ball.
   - Launcher belt: 4 cleats on 360 mm is 90 mm, less than the 91.4 mm ball. Three cleats give 120 mm.
   - Fewer fins also cuts TPU print time, roughly 5 minutes per top-belt fin at 3.6 mm³/s if fins are 1.6 mm thick (my estimate; the plan gives no thickness).

## Gaps in the plan

- **E and F are untouched.** Their whips still dig 34 mm into the deck and 45 mm into the back plate every turn. That is the friction complaint, and it sits right where balls stall before the stopper. The belts only remove C's 20 mm rub on the tiles.
- **Whips left on E and F would hit the new belts** if they share the belt's plane: the sweeps overlap by 41.5 mm (E against the top-belt fins) and 17.9 mm (F against the launcher cleats).
- **Channel floor and roof are not in the measurement log.** Without them I cannot check that the fins reach both ball sizes or that the tips clear the channel. The earlier checks cover only the deck, back plate, tiles, frame corner and turret ring.
- **Rotation direction of A against B, and C against D, is not recorded.** If a pair counter-rotates, a belt joining them stalls the motor.
- **Speed.** At 1725 rpm the belts run at 2.3 m/s (top) and 3.45 m/s (launcher), with top fin tips near 12 m/s round the pulleys. The order is right (speed rises along the path), but the flexing of long TPU fins at that speed is untested.
- **Rules.** No motor is added (8 of 8 already) and the outline does not change. I did not check the current manual.

## Changes I would make for v4

1. Ring belts on edge, one plate each; pulleys and rings on a third plate.
2. 0.5% short, groove radius 1.80 mm.
3. One hex and one round-bore pulley per belt, with thinner rings on the free one.
4. Launcher cleats 31.5 mm, three of them; top belt two or three fins.
5. A decision on E and F: shorten or remove their whips. This is cutting tubing, no printing.

## What I need from you before "go"

1. The TPU spool's exact product name and Shore hardness.
2. Where the intake stars sit across the robot relative to the centre belt, and the deployed roller position. A tape measure on the real robot will do.
3. Whether A and B, and C and D, turn the same way.
4. The channel floor and roof positions along both belts, or a snapshot import so I can measure them.
5. What you want done with the whips on E and F, and whether any whips stay on A to D beside the belts.
6. Whether the spare 16T pulleys on hand are wide enough for a 12 mm belt. If so, A and B need no printed pulleys.