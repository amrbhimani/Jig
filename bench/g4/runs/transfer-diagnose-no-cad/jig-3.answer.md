## Transfer plan: stop the whips rubbing first, then fit short flap rollers

**The transfer is not short of power; it is rubbing the robot on every turn.** The measured cause can be removed for free, so that is step 1, and the new transfer is step 2. Nothing has been built or changed in Fusion.

Every robot number below comes from `cad-measurements.json` ("log") or is computed from it. I had no robot snapshot or `jig-team.json` in this session, so I re-measured nothing myself.

### What is wrong

| Finding | Number | Source |
|---|---|---|
| Whips are far longer than the room around three shafts | Tip radius 82.5 mm. E has 48.1 mm to the deck, F has 35.7 mm to the back plate, C has 62.3 mm to the tiles | log positions, computed |
| Those whips overlap structure every turn | E into deck 34 mm, F into back plate 45 mm, C into tiles 20 mm | log, exact |
| Both motors carry a rubbing shaft | Upper motor drives E; lower motor drives C and F | notes |
| Shafts turn very fast | 1725 rpm, so 14.9 m/s at the whip tip | log; v = 2πrn/60 |
| Whips on neighbouring shafts hit each other if they share a plane | A–B and B–E centres are 107.5 mm, against 165 mm for two whips | computed from log axes |
| A's whips reach past the frame front | y = −253.8 against frame front y = −222, so 31.8 mm outside | computed |
| The motors have plenty of force | 0.49 N·m at each shaft train at stall, about 11 N at a 43 mm radius, against a large ball weighing 0.41 N | Jig `ratio_chain` with goBILDA 5203 5.2:1 data, 95% belt efficiency assumed |

Three corrections to the team notes matter for the design:
- **Channel width:** it is 96.52 mm, not 146 mm. One large ball (91.4 mm) has 5.1 mm of total side room, so the transfer is strictly single file.
- **Hidden parts:** the deck (underside z = 152) and the turret ring (bottom z = 145, bore 94 mm) are hidden in the saved view but are on the robot. The large ball has only 2.6 mm of room in the turret bore.
- **Shaft D:** its body is drawn 12 mm off its bearings. I used the bearing bores.

All 8 motors are used, so the fix cannot add one.

### Step 1: free test, no printing

1. **Trim the tubing whips** to the tip radii in the table below and offset neighbours so they cannot touch.
2. **Cut the speed in code** to about 40% (about 3 m/s at the tip) and tune upward. The speed should rise from intake to transfer to shooter.
3. **Stop both transfer motors when the top ball is at the stopper**, so nothing grinds on a held ball. The stopper stays.

If stalls partway up disappear, the diagnosis is confirmed before any print.

### Step 2: the new transfer

Keep all six shafts, bearings, both motors and the 24T:16T drive. Replace only the whips.

**Part 1: six TPU 95A flap rollers on the existing 8 mm REX shafts.** These are short, stiff flaps on a hub instead of 75 mm tubing.

| Shaft | Tip radius | Clearance to the nearest logged structure |
|---|---|---|
| A | 42 mm | 8.7 mm inside the frame front |
| B | 42 mm | nothing logged nearby |
| C | 42 mm | 20.3 mm above the tiles |
| D | 47 mm | 35.3 mm to the rear channel corner |
| E | 42 mm | 6.1 mm to the deck |
| F | 30 mm | 5.7 mm to the back plate, 18.1 mm to the deck |

- All clearances are above the 5 mm preferred floor.
- Neighbouring rollers no longer overlap; the closest pair has a 23.5 mm gap.
- Flap stiffness needs a coupon test. A 1.6 mm × 20 mm × 28 mm flap gives only 0.05–0.19 N at 6 mm deflection (Jig `fin_bending`, 95A range), which is too soft to lift a ball. Start at about 3 mm thick, roughly 0.3–1.2 N by scaling that result with thickness cubed (my estimate, not an engine run).

**Part 2: PETG guide skids between the rollers.** The ball should roll on a smooth fixed surface with flap tips standing 2–3 mm proud, rather than being thrown across gaps. Their shape cannot be fixed yet, because the log has no measurement of the existing J-channel walls.

### How the balls fit

| Pinch | Gap between flap tips | Small ball (71 mm) | Large ball (91.4 mm) |
|---|---|---|---|
| B–C, bottom of the J | 66.5 mm | squeezed 4.5 mm | squeezed 24.9 mm, shared by the two rollers |
| E–F, under the turret | 81.9 mm | **10.9 mm loose** | squeezed 9.5 mm |

### The one open problem

At E–F a small ball is not gripped. The deck and back plate cap E and F at 43.1 mm and 30.7 mm for 5 mm clearance, and the large ball needs the full 94 mm throat there. No roller size fixes this, and it probably explains the stalls before the stopper.

The fix is a sprung guide on the back side below the turret ring. It would press a small ball onto E's flaps and move back about 13 mm for a large ball. I have not designed or checked it. Step 1 will show whether it is needed.

### Ruled out

- **Finned belt:** a fin must be about 35 mm long to carry a small ball. Round the pulleys there is room for about 16 mm at F and 28 mm at E, so it would rub the same surfaces again.
- **Gearing change or extra motor:** torque is not the problem, and all 8 motors are used.

### Unknown until measured

- **Intake deployed pose.** It is not modelled. In the stowed pose its axis is 48 mm from shaft A with a 56 mm star radius, so A's roller size is provisional.
- **Existing channel walls and mounting holes** for the guides.
- **What sits in the 24 mm between each shaft's bearings**, and so how wide each roller can be.
- **Where the flywheel first grips a ball.** Shorter flaps push a small ball up only to about z = 116 at its centre (computed), so the hand-off height must be checked.
- **Size and motor rules.** These need checking against the current manual, not the notes.

### Questions for you

1. When is the next event?
2. What does the code run the transfer at now, and is there a sensor at the top slot?
3. What is the intake's deployed angle and speed?
4. Can I get a robot snapshot (`/jig:import-robot`) to measure the unknowns above?

Go on step 1 now, with step 2 briefed once the unknowns are measured?