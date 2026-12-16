Plan v1 would not fix it: its 40 mm fins on the D-to-F belt would still hit the back plate and the deck, so I would shorten them to 14 mm, which clears every measured fixed surface. Nothing is changed yet; `plan-v1.md` is as it was.

**Why v1 fails**

The fin tips swing widest where the belt wraps around shaft F. On a 16T pulley the belt's outer face is about 13.9 mm from the shaft centre (my figure from the standard HTD 5 mm profile, not measured), so a 40 mm fin sweeps a 53.9 mm radius. The back plate is only 35.7 mm from F, so the fins would dig in by about 18 mm. They would also hit the deck above by about 6 mm.

**The fix: 14 mm fins on belt 3**

That gives a tip radius of about 27.9 mm. Clearances from the CAD measurements:

| Surface | Distance from shaft | Gap with 14 mm fins |
|---|---|---|
| Back plate (from F) | 35.7 mm | 7.9 mm |
| Stopper finger underside (from F) | 30.9 mm | 3.1 mm |
| Turret ring bottom (from F) | 41.1 mm | 13.3 mm |
| Deck underside (from F) | 48.1 mm | 20.3 mm |
| Rear frame channel corner (from D) | 82.3 mm | 54.4 mm |
| Whip tips on shaft E, if they stay | 153.9 mm between shafts | 43.6 mm |

- **Stopper finger:** I don't know whether it ever swings over F, so I sized the fin to pass under it either way. It is the tightest gap, at 3.1 mm.
- **Rule for the build:** no fin may touch any fixed surface at any point around the loop. I would confirm this with a full sweep of the fin around the belt path in CAD before anything is printed.
- **Belt length:** D to F is 120.0 mm centre to centre, so two 16T pulleys take a standard 320 mm (64-tooth) belt.

**What I can't confirm yet**

- **Side clearance:** the bearings on every shaft are only 24 mm apart, and shaft D has to carry two belts (belt 2 and belt 3). Two pulleys for 9 mm belts will not fit in 24 mm, and I haven't measured what sits beside the fins. Fins rubbing the bearing supports would cause the same drag.
- **Where the ball rides:** the gap between this belt and the back plate is only about 22 mm at F, so balls cannot go "up the rear wall" as v1 says. They must ride on the front of the belt, towards the turret opening. I haven't measured what holds the ball against the belt on that side, and a 14 mm fin only lifts a ball that is held against the belt.
- **Queued ball at the stopper:** your notes say the stopper must stay, although v1 drops it. Fins sweeping past a held ball will also load the motor, so the lower motor may need to stop when the queue is full.
- **Shaft E:** its whips rub the deck by 34 mm today, and v1 doesn't say what happens to them. They would keep dragging on the upper motor.

There was no Fusion connection in this session, so none of this is checked against the live model. Once you approve, the next steps are the side-clearance measurements and the sweep check.