Plan v1 as written would rub at the top of the D-to-F belt, and shorter fins alone don't fix it. My fix is to move that belt's top pulley forward and down, off shaft F. Nothing has been checked in Fusion (no connection this session), and I have not edited `plan-v1.md`.

**What v1 does at F**

A 16T pulley with the belt on it is about 13.9 mm in radius (from standard HTD 5 mm dimensions, not measured), so 40 mm fins sweep a circle of about 53.9 mm around F.

| Surface near F | Room from F axis | Fin overlap in v1 |
|---|---|---|
| Back plate (y = 179) | 35.7 mm | 18 mm |
| Turret ring bottom (z = 145) | 41.1 mm | 13 mm, if the ring extends over F |
| Deck underside (z = 152) | 48.1 mm | 6 mm |

The fins would also drag on the back plate along roughly the top 45 mm of the return run. The deck and turret are hidden in the saved CAD view, which is probably how v1 missed them. The bottom end is fine: around D the fins clear the rear frame channel by about 28 mm.

**Why shorter fins alone don't work**

- **Limit at F:** to clear the back plate by 5 mm, fins can be at most about 16 mm long.
- **Reach needed:** the large ball has to be centred at y = 67 to pass the 94 mm turret bore. At F's height the belt face is then about 17 mm from the large ball and 27 mm from the small one.
- **Result:** fins that clear the wall never touch the ball. F is simply too close to the back plate for a finned belt.

**The fix**

1. **Move the top pulley.** Put it on a new shaft at roughly y = 120, z = 76, about 23 mm forward and 28 mm lower than F. With 40 mm fins, that gives these clearances:

   | Surface | Clearance |
   |---|---|
   | Back plate | 5 mm |
   | Turret ring | 15 mm |
   | Deck | 22 mm |
   | Stopper finger | 5 mm |

   The fin tips then reach the ball's centre line at y = 66, so they push from underneath instead of wedging the ball sideways.
2. **Set a hard rule for all three belts.** The full swept outline of belt plus fins must clear every fixed surface by at least 5 mm, checked with the deck and turret unhidden. Fins stay at least 5 mm narrower than the 96.5 mm channel on each side.
3. **Mount the new shaft without CNC.** The notes say there is no CNC access this season, so the new bearing holes go in printed PETG bearing plates, not v1's aluminium side plates.
4. **Pick the exact position to suit a stock belt.** D to the new shaft is about 87 mm, which is close to a 255 mm HTD belt on 16T pulleys. I have not confirmed that length is sold in 9 mm width.

**What I still need to measure in CAD before this is final**

- Where the stopper finger sits front-to-back, and its swing. The 5 mm clearance above assumes the worst case.
- The turret ring's outer diameter.
- The real pulley-plus-belt radius.
- The ball's actual path between D and the turret. I only know it at the top, from the bore.
- Whether two pulleys fit on shaft D. Bearing faces are 24 mm apart, and belts 2 and 3 both land on D; two 9 mm belt pulleys with flanges probably do not fit between them.

Separately, v1 drops the stopper, but your notes say it must stay; the clearances above assume it stays.

If you want, I can write this up as plan v2.