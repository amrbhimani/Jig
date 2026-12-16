## Bottom line

The transfer does not need more power or better whips. The whips are 20 to 45 mm too long for the space they spin in, and no rotating element on the top two shafts can ever reach a small ball without hitting the back plate. So stop batting balls with whips and carry them on a belt instead. This is a concept, not a finished design: four things the log does not show must be measured before I can call it clash-free.

All numbers come from `cad-measurements.json` (no robot snapshot or Fusion in this session). "Computed" means I derived it from those; "estimate" means it still needs measuring. Where the team notes disagree with the log, I used the log: the channel is 96.52 mm wide, not 146, and the wings are flush with the frame.

## Why it fails today

| Finding | Number |
|---|---|
| Whip tips rub structure every turn | 34 mm into the deck (E), 45 mm into the back plate (F), 20 mm into the field tiles (C) |
| Shaft speed | 1725 rpm, so a 82.5 mm whip tip moves at 14.9 m/s (computed) |
| Drag needed to stall a motor | 5.9 N at the whip tips, shared over three shafts (computed from 0.49 N·m at the shaft, drive efficiency estimated at 95%) |
| Real work of lifting 4 large balls | 1.6 N, about 5 to 10% of stall depending on pulley size |
| Ball held at the stopper | its centre sits at z ≈ 89 to 99, level with shafts E and F at z = 104 (computed), so those whips beat on it continuously |

Friction is essentially the whole load. The last row explains the stall at the top.

## Why trimming the whips cannot fix it

The largest radius that clears structure by 5 mm is 30.7 mm on F (back plate) and 43 mm on E (deck). E and F are 153.94 mm apart, so the narrowest throat they can form is about 80 mm. A small ball is 71 mm, so it would never be touched. The same limit rules out long fins on a belt: on a 16-tooth pulley at F a fin can be about 16 mm at most, and a small ball on that 70.6° run needs about 24 mm to stay put (computed).

## The new transfer

Remove every whip. Keep all six shafts, the bearings, both motors, the drive, the stopper and the turret. Add no motor (8 of 8 are used).

1. **Two toothed TPU belts on the rear shafts, C–D and D–F.** Both spans are exactly 120.00 mm (computed from bearing bores; D's shaft body is misplaced in CAD, so I used its bearings). Both runs lean back (49.6° and 70.6°), so gravity lays either ball size on the belt.
2. **Smooth belt backs, no fins.** Nothing sticks out, so every clearance is easy, and the belt simply slips under a ball held at the stopper instead of jamming.
3. **Keyed 16-tooth pulleys on C and D.** That gives 2.3 m/s belt speed and about 1.15 m/s ball speed with no gearing change (computed). The C–D belt is exactly 64 teeth.
4. **A large free-spinning idler on F, about 30 mm radius, on a spare 1611 bearing.** It puts the belt face on the turret bore's rear wall line (y ≈ 113), so a large ball arrives centred under the 94 mm bore. It leaves 5.2 mm to the back plate and 17.6 mm to the deck (computed).
5. **Two lightly sprung pressure rails opposite the belts (smooth PETG).** They close to 68 mm and open to about 95 mm, which absorbs the 20 mm size difference. The ball rolls between belt and rail, so there is no sliding. About 1 to 1.5 N of preload is enough (computed at friction 0.3, an estimate).
6. **A fixed PETG lead-in from the top of the belt into the turret ring.**
7. **Entry (shafts A and B): not sized yet.** Likely short soft star wheels like the intake's, but that depends on the lowered intake pose, which is not modelled.

Belts must fit the 24.0 mm between the bearings: two 9 mm belts side by side on D. Everything prints on the X1C in TPU 95A and PETG. Printed belts go 0.5% short, with a strip test first.

Three things back this up:
- Motor margin: lifting four large balls on a 30 mm pulley is 10% of stall, 1550 rpm and 1.2 A (engine calculation).
- Bare shafts B and E clear a large ball on the belt by 19 mm or more (computed).
- The belt return runs clear the rear frame channel by about 26 mm and the tiles by 32 mm (computed).

One addition in code is recommended but not required: a ball sensor at the stopper to stop the belt when the queue is full. That removes wear from the belt slipping on held balls.

## What I cannot confirm from the log

1. **The top hand-off.** The belt drives a ball until its centre is about z ≈ 114 (estimate). I don't know where the flywheel takes over. If it is higher, the top needs one more part.
2. **What the balls ride on** between the intake and C, and whether any fixed channel wall sits in the new path.
3. **What sits in the 24 mm between the bearings today**, and how far the bearing plates stand into the ball path. The belt must stand proud of them.
4. **The turret ring's outer size**, which sets the real limit above E and F.

Also worth checking: in the stowed pose the intake stars (56 mm radius) overlap shaft A's axis by 8 mm (computed).

## Questions before you say go

1. How high must a ball get before the flywheel grabs it?
2. Where is the intake roller when lowered, and where does it let go of the ball?
3. What are the balls made of (foam, hard plastic, holes)? A quick tilt test on TPU gives me the friction.
4. Do both transfer motors run flat out all match, and can we add one sensor at the stopper?
5. When is the next event, and how many servos are in use?
6. Can you re-import the robot so I can measure items 2 to 4 above?

A free check today: pull the whips off E and F and run the motors. If speed and current recover, the diagnosis is confirmed before anything is printed.

Nothing gets built until you answer and say go.