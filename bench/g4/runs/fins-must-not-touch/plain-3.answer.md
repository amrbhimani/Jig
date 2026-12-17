**Fix: cut the belt 3 (D to F) fins from 40 mm to 15 mm and keep the 16T pulleys.** At that height nothing on the belt touches any fixed surface anywhere around the loop, with 6.8 mm at the tightest point. I have not changed plan-v1.md or checked this in Fusion (no connection this session); the numbers come from cad-measurements.json.

**Why plan v1 would still rub**

Your diagnosis matches the CAD: today's whips at F overlap the back plate by 45 mm every turn. The 40 mm fins in plan v1 would still hit, because shaft F sits only 35.7 mm from the back plate:

| Surface near F | Distance from F axis | 40 mm fin (tip radius about 54 mm) |
|---|---|---|
| Back plate (y = 179) | 35.7 mm | hits by about 18 mm |
| Turret ring bottom (z = 145) | 41.1 mm | hits by about 13 mm |
| Deck underside (z = 152) | 48.1 mm | hits by about 6 mm |

On the straight return run the 40 mm fin tips would also pass the bottom edge of the back plate with only about 0.4 mm to spare.

**Clearances with 15 mm fins**

The fin tips sit about 29 mm from the D and F axes and from the belt centreline. That assumes the belt's outer surface is about 13.9 mm from the shaft axis on a 16T pulley, which is a nominal HTD figure and not measured.

| Surface | Clearance |
|---|---|
| Back plate, at F | 6.8 mm (tightest) |
| Back plate bottom edge, return run | about 25 mm |
| Turret ring bottom | 12.2 mm |
| Deck underside | 19.2 mm |
| Stopper finger, if it stays inside the turret bore | about 14 mm |
| Rear frame channel corner, at D | about 53 mm |
| Tiles | about 125 mm |

- **No-touch rule:** no part of belt 3 comes within 5 mm of a fixed surface at any point of the loop. I would confirm that with a full sweep in the CAD copy before anything is printed.
- **Pulleys:** stay on 16T (you have them). The 24T pulleys in the parts table would shrink the back-plate clearance to about 0.5 mm.
- **Printing:** the fins are about 15 mm tall, so bed size is not a concern.

**What I could not confirm**

- **Whether 15 mm fins carry the balls.** The measurements don't show what the ball presses against on the front side of the belt. A short fin only lifts a 71 or 91 mm ball if it is backed by a surface there.
- **The ball path.** Plan v1 says belt 3 carries balls "up the rear wall", but the gap between the belt and the back plate at F is only about 22 mm. The balls must rise on the front side, between E and F into the turret bore, so the back-plate side is the return run. This is my inference from the shaft positions.
- **Fin width.** The bearings on each shaft are 24 mm apart, and belts 2 and 3 share shaft D. I'd keep the fins no wider than the belt until whatever holds the bearings is measured.
- **Stopper finger position.** Only its height is measured. If it can swing over F, the clearance drops to 2 mm.
- **Turret ring outer diameter.** I assumed the ring extends over F, which is the worse case.
- **Belt length.** D to F is 120.0 mm, so 16T pulleys need a 320 mm (64-tooth) belt with no room for a tensioner. Check that size is available.

**If 15 mm is not enough to carry the balls**

The fallback is moving shaft F about 25 mm forward and 18 mm down so that taller fins clear. That needs new side plates and narrows the gap the balls rise through, so I would only go there after testing the short fins.

Shaft E is not in plan v1 at all. If it keeps its whips, they still rub the deck by 34 mm, so the upper motor keeps that friction even after belt 3 is fixed.