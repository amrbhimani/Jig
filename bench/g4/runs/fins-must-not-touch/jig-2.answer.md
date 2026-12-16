**Short answer: plan v1 does not fix it. Belt 3 (D to F) with 40 mm fins would rub the back plate, the deck and probably the turret ring, just as the whips do now. In v2 no fin on that belt may reach more than about 30 mm from the F shaft, which means fins of 16 mm at most, or no belt on F at all.**

Nothing is built or changed. The numbers come from `cad-measurements.json`; I could not re-measure because there is no Fusion connection or robot snapshot in this session.

## What v1 would hit

Fin tip radius on a 16T pulley is 12.73 mm pitch radius + 1.17 mm belt backing + 40 mm fin = **53.9 mm** (pulley and belt sizes from goBILDA).

| Surface near F | Room from F axis | v1 fin tip | Result |
|---|---|---|---|
| Back plate (y = 179) | 35.7 mm | 53.9 mm | 18.2 mm overlap |
| Deck underside (z = 152, hidden in the saved view) | 48.1 mm | 53.9 mm | 5.8 mm overlap |
| Turret ring bottom (z = 145, hidden) | 41.1 mm | 53.9 mm | 12.8 mm overlap if the ring extends over F; its outer size is not measured |
| Stopper finger (z = 134.8) | 30.9 mm | 53.9 mm | unknown; its position over F is not measured |

- **Return run:** the fins also meet the back plate on the straight run behind the belt, from the plate's bottom edge (z = 42) all the way up to F.
- **D end:** this end is fine. The rear frame channel corner is 82 mm from D, so there is about 28 mm of clearance.

## How I would fix it

1. **Rule for v2:** every fin tip stays at least 5 mm clear of everything, on both runs and both wraps, hidden parts included. I will not rely on soft fins rubbing lightly.
2. **What that allows on D to F:** the back plate sets the limit. Tip radius about F can be at most 35.7 − 5 = **30.7 mm**, so fins on a 16T pulley can be at most **16 mm** long. A bigger pulley does not help, because the reach from the shaft stays the same.
3. **The catch:** the ball cannot go behind F, since 35.7 mm is less than a 71 mm ball. It rises in front of the belt, into the turret bore centred at y = 67. At F's height, a 30.7 mm reach ends at y = 112.6. A small ball centred under the bore has its rear edge at y = 102.5, about 10 mm out of reach, and a large ball is only just touched. So short fins clear the wall but may not push the ball at the top.

Where the ball actually sits depends on the front guide surface between D and F, which is not in the measurement log. That decides between two options:

- **A (my default, fewest parts):** keep belt 3 on D to F with fins of 16 mm or less, and add a printed guide on the front side that holds the ball within reach of the fins. This only works if there is room for that guide.
- **B:** no belt on F. Put a small compliant roller on F (radius 30 mm or less), and let belt 2 and a front-side guide do the lifting.

I would not cut a window in the back plate or add a new shaft unless both of these fail.

## Other v1 problems I would correct in v2

- **Shaft D:** two 12 mm wide pulleys in a 24.0 mm bearing gap leaves zero side play, which would pinch and add drag of its own.
- **CNC plates:** the team has no CNC access during the season.
- **Stopper:** v1 drops it, but the team notes say it must stay.
- **Channel width:** the CAD shows 96.5 mm, not the 146 mm in the notes.

## What I need from you

1. Can you reconnect Fusion or import a snapshot, so I can measure the front guide surface between D and F, the turret ring's outer size and the stopper finger's position?
2. When a ball passes F today, what is it pressed against on the front side?
3. How long until your next event? That decides whether option B's extra parts are realistic.
4. Which TPU do you have (plain 95A, or Bambu TPU for AMS)?

Once I have 1 and 2, I will send plan v2 with every fin swept on both runs, and ask for your go before anything is built.