**Short answer: plan v1 does not fix it. Its 40 mm fins on the D to F belt would still rub, in four places. The fix is to cut those fins to 10 mm, which clears everything I have numbers for by at least 7 mm.**

The rule I am designing to: nothing that moves may touch a fixed surface, 3 mm minimum, 5 mm preferred, soft fins included.

I had no robot snapshot or Fusion connection in this session. Every robot number below is calculated by hand from `cad-measurements.json`; the engine's fin sweep has not been run yet.

## Why 40 mm fins fail

The fin tip circles each pulley at 13.9 mm (belt back on a 16T pulley, goBILDA drawing figures) plus the fin length. With 40 mm fins that is 53.9 mm, and shaft F is only 35.7 mm from the back plate.

## Clearances, D to F belt

| Surface | Distance from shaft axis | 40 mm fins (plan v1) | 10 mm fins (proposed) |
|---|---|---|---|
| Back plate (y = 179) | 35.7 mm from F | hits by 18.2 mm | 11.8 mm clear |
| Stopper gate finger (bottom at z = 134.8) | 30.9 mm above F | hits by 23.0 mm | 7.0 mm clear |
| Turret ring bottom (hidden in the saved view) | 41.1 mm above F | hits by 12.8 mm | 17.2 mm clear |
| Deck underside (hidden in the saved view) | 48.1 mm above F | hits by 5.8 mm | 24.2 mm clear |
| Rear frame channel corner | 82.3 mm from D | 28.4 mm clear | 58.4 mm clear |
| Floor tiles | 153.7 mm below D | clear | 129.8 mm clear |

- **Stopper finger:** it sets the limit, and the row assumes it swings over shaft F. Where it sits front to back is not in the log.
- **Longest fin allowed:** 12 mm keeps 5 mm to the finger; 16.8 mm keeps 5 mm to the back plate if the finger is never over F.
- **Stopper stays:** plan v1 says the stopper is not needed, but your team notes say it must stay, so I am keeping it.

## What I would do, in order

1. **Free test first: trim the tubing whips on F.** Today they reach 82.5 mm and dig 45 mm into the back plate (measured). Cut them to about 24 mm tip radius and see if the motor speeds up. E (34 mm into the deck) and C (20 mm into the tiles) rub the same way and need the same trim. The D whip tips also come out 0.2 mm past the rear frame channel corner by my calculation, so check that one for a rub mark.
2. **If the belt is still wanted: D to F belt with 10 mm TPU fins**, not 40 mm.

## What I cannot check yet

- **Whether a 10 mm fin can lift the ball.** It catches a 71 mm ball low, about 44 degrees off the belt face, so it pushes the ball away from the belt as well as up. That only works with a guide surface facing the belt about one ball diameter away. This is the real risk of the fix.
- **Where the ball actually travels.** Plan v1 says "up the rear wall", but only 21.8 mm separates the belt back from the back plate, so no ball fits there. I assume the ball rides the front side of the belt and enters the turret bore.
- **Room on shaft D.** Belt 2 and belt 3 both sit on D. Two goBILDA pulleys at 12 mm each fill the 24.0 mm between the bearings exactly, with no spare.
- **Fin width** against the channel rails, bearing carriers and belt 2's fins beside it. Plan v1 gives no width.

## Questions

1. What faces the D to F belt on its front side where the ball rides: a plate, the E whips, or nothing?
2. Where is the stopper finger front to back when closed and when open? Does it pass over shaft F?
3. How long until your next event? Your notes say no CNC in season, which rules out plan v1's aluminium plates.
4. Can you do the whip trim in step 1 and tell me what the motor does?

Nothing gets built until you say go.