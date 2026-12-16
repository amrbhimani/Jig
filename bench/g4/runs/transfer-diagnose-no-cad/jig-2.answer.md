**Replace the six whip shafts with one finned TPU belt on the inner shafts (A, B, E) and a smooth fixed rail on the outer side, so balls roll up the rail instead of being beaten against the structure.** That removes every rub in the log, uses parts you already own, and needs no new motor.

Nothing below was measured by me: there is no robot snapshot in this session. Every number comes from your CAD log or is computed from it, and the plan must pass the CAD checks listed further down before anything is printed.

## Why it fails today

- **The whips hit the robot every turn.** With an 82.5 mm tip radius, E cuts 34 mm into the deck, F 45 mm into the back plate, and C 20 mm into the tiles (log). At 1725 rpm that is the friction that slows your motors.
- **They also foul things the log did not list.** From the shaft positions, A's whips reach about 32 mm past the frame front (a size-rule risk), and D's tips just touch the rear frame channel corner.
- **The whips are far too fast.** Tip speed is about 14.9 m/s (2π × 0.0825 m × 1725 rpm ÷ 60), so they slap the ball rather than carry it.
- **Both sides fight each other.** The inner and outer shaft lines are about 142–150 mm apart, but two whip circles need 165 mm, so opposing whips overlap by about 15 mm with no ball in between.
- **The top is the worst spot.** A ball waiting at the stopper sits between E and F and is beaten continuously. The large ball also has only 1.3 mm per side in the 94 mm turret bore.
- **Your notes are wrong in two places.** The channel is 96.52 mm wide, not 146 mm, and the wings are flush with the frame, not overhanging.

## The plan

1. **Remove** all whips from A–F. Shafts, bearings, motors and the stopper stay.
2. **Inner belt.** Fit one printed TPU 95A belt, HTD 5 mm, on your spare 16T pulleys around A, B and E.
   - The path computes to 500.05 mm, which is 100 teeth.
   - It must be 20 mm wide or less to sit in the 24.0 mm gap between the bearings.
   - Key it to one shaft only; the other two pulleys spin free, or the belt fights the existing drive.
   - Fallback if the return run from E to A is blocked: two 59-tooth belts (A–B and B–E are both 107.50 mm).
3. **Fins.** Tip radius is about 42 mm, giving 6.1 mm to the deck at E (48.11 − 42).
   - They touch the small ball by about 4 mm and fold flat past the large one, so a ball held at the stopper is brushed, not pinched.
   - A fin 28 × 20 × 3.5 mm in Bambu TPU 95A pushes about 0.36 N at 4 mm deflection (Jig `fin_bending`, rough).
   - A ball rolling on the rail needs only half its weight in traction: 0.12 N small, 0.20 N large.
   - Fin thickness gets tuned on a printed test strip before the full belt.
4. **Outer rail.** Print a PETG twin rail about 109 mm from the A–B–E shaft line (estimate).
   - That puts it 29–49 mm in front of shafts C, D and F, so they stay bare.
   - The twin rail centres the small ball, which today has 25 mm of side play and can zig-zag.
5. **Top section.** The last stretch of rail is a sprung leaf that holds a small ball against the fins up to the stopper and yields about 14 mm for a large ball. Without it, a lone small ball loses the fins about 8 mm short of the stopper. A lead-in under the turret ring centres the large ball.
6. **Speed.** Belt speed is 2.3 m/s and balls move at about 1.15 m/s, so the roughly 0.4 m path takes about 0.35 s. Stall pull at the belt is about 38 N, so there is room to run slower in code.

The lower motor (C, D, F) becomes idle. You can remove it for weight or keep it as a spare.

I ruled out short flap wheels on the existing shafts: a small ball would be undriven for about 58 mm of every 107.5 mm between stages and stall on the steep section. Fins on the outer side are also out: F has only 35.7 mm to the back plate.

## Checks before "go" (need the CAD snapshot)

- Fin tips on both belt runs and all three wraps clear everything by at least 3 mm (5 mm preferred), hidden deck and turret included.
- The turret ring does not sit over E. If it does, the tip radius drops to about 36–38 mm and the small-ball reach no longer works as drawn.
- Nothing lies on the return run from E to A.
- The belt and the intake clear each other with the intake lowered. That pose is not modelled, so today this is unknown.
- The rail has real mounting holes and clears the stopper finger (z = 134.8–137.8).

## Questions for you

1. When is your next event?
2. How are A, B and E linked today, and what sits in the 24 mm gap between the bearings?
3. What is the intake's deployed angle and roller speed?
4. What pushes a ball from the stopper into the flywheel, and does the transfer run while a ball is held? Are there any ball sensors?
5. Is there an existing channel floor or outer wall, and can it come out?
6. Do both ball sizes sit in the robot at the same time?

Answer these and I'll measure, confirm the clearances, and come back with the final plan for your go.