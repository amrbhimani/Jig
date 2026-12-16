**Short answer:** plan-v1's D-to-F belt would not fix the rubbing. With 40 mm fins the tips would still hit the back plate by about 18 mm on every pass. The fix is to cut the fins to 12 mm (16 mm at most), so nothing that moves touches a fixed surface.

The rule: nothing that moves may touch a fixed surface, 3 mm minimum, 5 mm preferred, soft fins included.

All robot numbers below are from `cad-measurements.json`, not a fresh snapshot; there is no Fusion connection in this session. Belt and pulley sizes are goBILDA's.

## Why 40 mm fins rub

- The fin tips swing round the top pulley at 53.9 mm from shaft F's centre. That is 12.73 mm pulley pitch radius (16T) + 1.17 mm of belt back + 40 mm of fin.
- Shaft F sits only 35.7 mm in front of the back plate (shaft at y = 143.27, plate face at y = 179.0).

| Surface near F | Distance from F's centre | 40 mm fins (plan-v1) | 16 mm fins | 12 mm fins |
|---|---|---|---|---|
| Back plate | 35.7 mm | rubs, 18.2 mm overlap | 5.8 mm clear | 9.8 mm clear |
| Deck underside (hidden in the saved view, but on the robot) | 48.1 mm | rubs, 5.8 mm overlap | 18.2 mm clear | 22.2 mm clear |
| Turret ring bottom, if the ring reaches back over F | 41.1 mm | rubs, 12.8 mm overlap | 11.2 mm clear | 15.2 mm clear |
| Stopper finger, if it swings over F | 30.9 mm | rubs, 23.0 mm overlap | 1.0 mm, too tight | 5.0 mm clear |
| Rear frame channel corner (from D's centre) | 82.3 mm | 28.4 mm clear | 52.4 mm clear | 56.4 mm clear |

- **Along the straight run:** the belt leans toward the back plate as it rises, so the tightest point is at the F pulley; the table covers the worst case.
- **12 mm is the safe default:** it clears everything by at least 5 mm even if the ring and stopper finger turn out to be directly above F.
- **16 mm is the ceiling:** it works only if the finger never comes further back than about y = 123.

## The plan

1. **Free test first: trim the existing whips on F.** Cut them so the tip is no more than 30 mm from the shaft centre. Today they reach 82.5 mm and dig 45 mm into the back plate every turn. If the motor speeds up, the diagnosis is confirmed before anything is printed.
2. **Belt 3 (D to F) with 12 mm TPU fins**, on the 16T pulleys you already own. The fins must be narrower than 86 mm, to stay 5 mm off each rail of the 96.52 mm channel.
3. **Fallback if short fins do not carry the ball:** keep 40 mm fins but move the top pulley off F to a new shaft. Its centre would need to be at least 58.9 mm from the back plate and from the ring, so y ≤ 120.1 and z ≤ 86.1. That means new holes in the side plates, so it is a bigger change.

## What I could not check

- **Stopper finger and ring position:** the log gives the finger's height and the ring's bore, but not where the finger swings or the ring's outer edge.
- **Whether a 12 mm fin carries the balls:** the 71 mm and 91.4 mm balls ride on the front of this belt, and the log has no measurement of what faces the belt there. Step 1 and one test fin would answer it.
- **Shaft D side room:** belts 2 and 3 share shaft D. Two 12 mm wide pulleys exactly fill the 24.0 mm between the bearings, and belt 2's 24T pulley width is not in my data. The two belts' fins also need to be kept apart sideways.
- **How much drag the rubbing causes:** I have not calculated it because the whip stiffness is not measured.

## Other problems in plan-v1

- It lists CNC side plates, but your notes say there is no CNC access in season.
- It drops the stopper, which your notes say must stay.
- The whips on E (34 mm into the deck) and C (20 mm into the tiles) rub the same way and load the same two motors.

## Questions

1. When is your next event?
2. Can you tell me where the stopper finger swings, and the turret ring's outer diameter? Or re-import the robot so I can measure them.
3. What is in front of the D-to-F run that the ball rolls against?
4. Go on step 1 (trim F's whips to 30 mm) and a 12 mm test fin?