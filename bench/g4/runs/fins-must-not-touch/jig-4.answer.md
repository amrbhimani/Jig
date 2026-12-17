**Short answer: the 40 mm fins in plan-v1 would rub exactly as the whips do now, so I am changing belt 3 (D to F) to 16 mm fins, 2 per belt, and before printing anything, I'd have you trim the F whips today to prove the diagnosis.**

The rule I am designing to: nothing that moves may touch a fixed surface, 3 mm minimum, 5 mm preferred, soft TPU fins included.

Where the numbers come from: robot dimensions are from `cad-measurements.json`; there is no robot snapshot or Fusion connection in this session, so I have not re-measured them. Belt and pulley sizes are goBILDA's. The clearances are my geometry from those two.

## Why plan-v1 fails between D and F

- **Space at F:** the F axis is 35.7 mm from the back plate (plate face y = 179.0, F at y = 143.27).
- **Fin tip radius:** a 16T pulley with the belt on it is 13.9 mm to the belt's back (goBILDA: pitch diameter 25.46 mm, backing 1.74 mm, pitch-line offset 0.57 mm). A 40 mm fin puts the tip at 53.9 mm.
- **Result:** the tip goes 18.2 mm into the back plate on every pass around F.
- **"Up the rear wall" cannot happen:** a 71 mm ball does not fit in 35.7 mm, so the balls must ride the front run of belt 3. The rear run is only the return side.
- **Too many fins:** 24 fins over 3 belts is 8 per belt. D to F is 120.0 mm, so the belt is 64 teeth (320 mm) and the pockets would be 40 mm, smaller than either ball.

## The fix, with clearances

| Surface near belt 3 | Plan-v1, 40 mm fins | 16 mm fins (tip radius 29.9 mm) |
|---|---|---|
| Back plate (y = 179.0) | 18.2 mm overlap | 5.8 mm clear |
| Turret ring bottom (z = 145.0, hidden in the saved view) | 12.8 mm overlap if the ring reaches over F | 11.2 mm clear |
| Deck underside (z = 152.0, hidden in the saved view) | 5.8 mm overlap | 18.2 mm clear |
| Stopper finger (underside z = 134.8) | 23.0 mm overlap if it passes over F | 1.0 mm if it passes over F; 12.7 mm if it stays inside the turret bore (y up to 114) |
| Rear frame channel corner, near D | 28.4 mm clear | 52.4 mm clear |
| Tiles, below D | 99.8 mm clear | 123.8 mm clear |
| E whip sweep (tip radius 82.5 mm) | 17.5 mm clear | 41.5 mm clear |

- **Stopper finger is the open item.** The log gives its height but not where it swings. If it passes over the F pulley in the belt's lane, 16 mm fins fail the 3 mm rule and the fins drop to 12 mm (5.0 mm to the finger, 9.8 mm to the plate).
- **Fin count:** 2 fins, 32 teeth apart, gives 160 mm pockets, so one ball per pocket for both the 71 mm and 91.4 mm balls. Four fins would give 80 mm pockets, too small for the large ball.
- **Parts:** this uses your spare 16T pulleys and printed TPU 95A fins. No CNC plates are needed for this section, which matters because your notes say there is no CNC access.

## Step 1, free, today

Trim the F whips from 75 mm to 22 mm long. That takes the tip radius from 82.5 mm to 29.5 mm and leaves 6.2 mm to the back plate, where the log shows 45 mm of overlap now. If the lower motor speeds up, the diagnosis is confirmed before anything is printed.

Two more things I found near D and F from the log's positions (computed, not in the log):
- The D and F whip sweeps overlap each other by 45 mm (two 82.5 mm radii on shafts 120.0 mm apart).
- The D whip tips reach the rear frame channel corner (82.3 mm away against an 82.5 mm tip radius).

The E whips (34 mm into the deck) and C whips (20 mm into the tiles) need the same trim, but they are outside D to F.

## Unknown, not "fine"

1. **What the ball rolls against opposite belt 3.** A 16 mm fin pushes a ball below its centre, so it only works if a guide holds the ball against the belt. I have no measurement of that surface.
2. **Pulley width on shaft D.** The bearing faces are 24.0 mm apart, and two goBILDA pulleys at 12 mm each (belts 2 and 3) leave zero side clearance. A pinched pulley is another way to slow the motor. This needs measuring, or a dual-belt 16T pulley.
3. **Drive on D and F.** Both are already driven by the lower motor. With a toothed belt between them, one pulley must spin free or the belt fights the drive.
4. **Fin flex at speed.** Every transfer shaft turns at 1725 rpm per the log. My clearances assume a straight fin; how much a TPU fin leans at that speed is untested.

Nothing is built yet, and the stopper stays, as your notes require.

## Questions before I finalise

1. Where does the stopper finger swing: does it ever pass above the F pulley?
2. What is on the front side of the D to F run for the ball to roll against?
3. When is your next event?
4. Can you do the F whip trim and tell me whether the motor speeds up?