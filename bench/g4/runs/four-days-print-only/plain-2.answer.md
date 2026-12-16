**Short answer:** don't print the pulleys in TPU, and don't build v1 for this competition at all. Printed pulleys would work in PETG, but the pulleys are not what blocks v1. The fix I'd make in 4 days is printed TPU flap wheels on the six existing shafts, with nothing to buy.

I had no Fusion connection this session, so nothing is modelled yet. Every number below comes from `cad-measurements.json`, not from the robot.

## Why not TPU pulleys
- TPU 95A teeth and a TPU bore both flex, so the belt skips and the pulley can slip on the REX shaft.
- PETG is the right material for a printed HTD 5 mm pulley, and at these ball weights (25 to 41 g) it would hold.

## Why v1 is out anyway
- **Still needs buying and CNC:** three belts are "buy", and the side plates are CNC, which your notes say you don't have this season.
- **Belt 3 fins hit the robot:** a 16T pulley with 40 mm fins sweeps about 54 mm. Shaft F is 35.7 mm from the back plate and 48.1 mm from the deck.
- **Belt 2 fins scrape the rear frame channel:** they clear its corner by about 0.7 mm on paper.
- **Shaft D is too crowded:** two 9 mm belts with flanges need about 27 mm, and the bearings are 24 mm apart.
- **It removes the stopper:** your notes say the stopper must stay.

## What is actually causing the friction
The whips are far too long for the space, with a tip radius of 82.5 mm.
- They overlap the deck by 34 mm at E, the back plate by 45 mm at F, and the tiles by 20 mm at C, on every turn.
- E and F are 153.9 mm apart. A large ball between two 82.5 mm whips is over-squeezed by about 100 mm in total.

Shorter, softer flaps fix this without changing any shaft, motor or plate.

## Plan v2: printed flap wheels

| Part | Qty | How |
|---|---|---|
| TPU 95A flap wheel, one design | 6 + 6 spares | print |
| REX bore test coupon | 1 | print first |
| Existing shafts, bearings, spacers, motors, stopper | as fitted | keep |

**Wheel design**
- One piece in TPU: hub about 24 mm across and 20 mm wide, six flaps 1.6 mm thick, swept back about 20 degrees.
- Print every wheel at 60 mm tip radius and trim the flaps to length per shaft with scissors.
- Print the bore coupon first and test it on a spare shaft. I believe REX is 7 mm across the flats and 8 mm across the rounded corners, but measure a shaft with calipers.
- If the wheel goes between the bearings, 20 mm fits the 24 mm gap.

**Starting tip radius per shaft**

| Shaft | Trim to | Limit |
|---|---|---|
| E | 47 mm | deck is 48.1 mm away |
| F | 40 mm | back plate is 35.7 mm away, so it brushes by about 4 mm |
| C | 55 mm | tiles are 62.3 mm away |
| D | 55 mm | C to D spacing is 120 mm |
| A, B | 52 mm | A to B spacing is 107.5 mm |

- **E and F:** a small ball needs the two radii to total about 87 mm, and the clearances only allow about 78 mm. That is why F has to brush the back plate slightly. It assumes the ball rises centred under the turret bore.
- **A to D:** the log does not say where the ball sits at these shafts, so I can't confirm 52 to 55 mm reaches it. Put a small ball in the channel at each shaft, measure from the shaft centre to the ball surface, and trim to that plus 5 mm.

**Schedule**
1. **Day 1:** measure the four ball gaps, print the coupon and two wheels, fit them to E and F only. Leave the old whips on the other shafts and keep the ones you remove.
2. **Day 2:** test both ball sizes through the top, adjust trim, print and fit the other four.
3. **Day 3:** run 50 or more balls of each size with a full 4-ball queue against the stopper, then print spares.
4. **Day 4:** drive practice only, no changes.

**Fallback:** if the printed wheels don't feed, refit the old whips and trim the tubing to the same radii. Cutting is not reversible, so do it only if you have spare tubing or the wheels have failed.

**Printing TPU on the X1C:** dry the filament and feed it from the external spool, not the AMS.

The flap tips will still move at about 8 m/s at 1725 rpm, so once the drag is gone, try the transfer at 50 to 60% power in code.