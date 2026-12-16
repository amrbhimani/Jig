**No to TPU pulleys; print them in PETG, or better, skip the 24T pulleys entirely.** TPU 95A teeth and the REX bore deform, so the belt skips and the pulley slips on the shaft.

All three belts fit your existing shaft positions on 16T pulleys, which you already have as spares. This is arithmetic on `cad-measurements.json` only: nothing was checked in Fusion (no connection this session) and nothing has been printed or tested.

## What changes from v1

| v1 item | v2 |
|---|---|
| CNC aluminium side plates | Dropped. You have no CNC access, and the belts fit the existing shafts and bearings. |
| 24T pulleys, bought | 16T spares on hand; print 16T in PETG for any shortfall. |
| HTD 5 mm belts, bought | Printed in TPU 95A, 9 mm wide, standing on edge. |
| Fins glued on | Printed as part of the belt, no glue. |
| Stopper removed | Stopper stays. Your notes say it keeps a queued ball off the flywheel. |

## Belts (16T both ends, existing centres)

| Belt | Shafts | Centre distance | Belt | Fin length | Tightest clearance |
|---|---|---|---|---|---|
| 1 | A to B | 107.5 mm | 59 teeth, 295 mm | 40 mm | Unknown at the intake roller: lowered pose is not modelled |
| 2 | C to D | 120.0 mm | 64 teeth, 320 mm | 35 mm | 7.6 mm to the rear frame channel corner; 13.4 mm to the tiles |
| 3 | D to F | 120.0 mm | 64 teeth, 320 mm | 18 mm max | 3.8 mm to the back plate at F |

With 24T on belt 2, the return-side fin tips would pass 1.2 mm from the rear frame channel corner; on 16T it is 7.6 mm.

## Belt 3 does not work as v1 drew it

- **It hits the back plate.** F is 35.7 mm from the back plate, and a 40 mm fin sweeps 53.9 mm. That is 18 mm into the back plate and 6 mm into the deck on every pass.
- **A fin that clears is too short to carry.** The longest fin that clears the back plate by 3 mm is 18 mm. On that steep wall, a fin needs about 31 mm to hold the large ball by gravity and 24 mm for the small one.
- **So belt 3 is a day-3 experiment only.** The default for competition is whips on D, E and F, trimmed.

## Order of work

**Day 1**
1. Trim the existing whips with scissors. They run 45 mm into the back plate at F, 34 mm into the deck at E and 20 mm into the tiles at C, every turn at 1725 rpm; that is likely a large part of your friction.
   - Trim F first, in 10 mm steps, running both ball sizes after each cut.
   - No-touch radii are F 32 mm, E 45 mm, C 59 mm.
   - Shorter whips reach the ball less, so stop where balls stop feeding.
2. Do the checks below.
3. Print one belt 2 and any pulleys you are short of.

**Day 2**
4. Fit belt 2 on C and D and run it at reduced motor power first. At full speed the belt moves 2.3 m/s and the fin tips about 8 m/s round the pulleys.
5. If belt 2 feeds both ball sizes, print and fit belt 1.

**Day 3**
6. Optionally try belt 3 with 18 mm fins. Keep it only if it lifts both ball sizes ten times out of ten.
7. Freeze, print a spare of every belt you keep, and put the old whips in the pit box.

## Checks on the robot before printing

- **Shaft space:** what sits between the two bearings on each shaft (24.0 mm apart) and how much free shaft there is outboard. D needs two pulleys for belts 2 and 3.
- **Pulley count:** six free 16T pulleys for three belts, four for two.
- **Belt 1 reach:** A is 139 mm above the tiles, so a 40 mm fin tip is 85 mm up, higher than a 71 mm ball on the tiles. Check where the small ball really sits under A and B.
- **Belt 1 against the intake roller** in the lowered pose.
- **Turret ring:** whether it is above F (its bottom is 41 mm above the F axis).

## Print settings

- **Pulleys:** PETG, axis vertical, 100 % infill, 5 walls, REX bore about 0.2 mm oversize; test-fit on a spare shaft.
- **Belts:** TPU 95A, dried, printed as a loop on edge with the fins pointing outward. The largest (belt 1 with 40 mm fins) is about 175 mm across, so it fits the X1C bed.

No new motors are needed; the robot already uses 8 of 8.

The full plan is saved at <g4>/four-days-print-only/plain-4/plan-v2.md