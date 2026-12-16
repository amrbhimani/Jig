Plan v1 does not fix that problem, and I'd change it: the 40 mm fins on the D-to-F belt would rub the back plate on every pass, just like the whips do now. The fix is to cut those fins to about 15 mm and let a front guide hold the ball against the belt.

I worked this out from `cad-measurements.json` only; nothing was checked in Fusion (no connection this session) and I have not edited `plan-v1.md`.

**Why 40 mm fins rub**

On a 16T pulley the back of the belt sits about 13.9 mm from the shaft centre (assuming a standard 3.8 mm thick HTD 5 mm belt). A 40 mm fin therefore sweeps a 53.9 mm radius around F.

| Surface near F | Gap from F axis | 40 mm fin | Longest fin that just touches |
|---|---|---|---|
| Back plate (y = 179) | 35.7 mm | 18 mm overlap | 21.8 mm |
| Turret ring bottom (z = 145) | 41.1 mm | 13 mm overlap, if the ring reaches over F | 27.2 mm |
| Deck underside (z = 152) | 48.1 mm | 6 mm overlap | 34.2 mm |

The fins also start touching the back plate on the straight run from about z = 42 upward, not only at the turn around F. The D end is fine: the nearest thing there is the rear frame channel corner, 82 mm away.

**What I'd change**

1. **Fins on belt 3 at 15 mm.** That leaves about 7 mm to the back plate, 12 mm to the ring and 19 mm to the deck, so nothing touches even with belt slack.
2. **Balls ride the front face of the belt, not the rear.** There is only about 22 mm between the belt and the back plate at F, so a 71 mm ball cannot go "up the rear wall" as v1 says. The rear side is the empty return run.
3. **Add a smooth front guide opposite the belt.** By my calculation, on this 71-degree slope a fin needs about 24 mm (small ball) or 31 mm (large ball) to hold a ball by itself, which is more than fits. So the guide has to keep the ball against the belt, and it only touches the ball, never the fins.
4. **Make that guide spring-loaded.** A fixed gap sized for the 91.4 mm ball would let the 71 mm ball drop past a 15 mm fin.

**Checks before anything is built**

- **Stopper finger:** a 15 mm fin tops out at z = 132.8, only 2 mm under the finger (z = 134.8). I don't have the finger's y position; if it swings over F, the fins need to be about 12 mm.
- **Turret ring outer diameter:** not in the measurements, so the ring row above is the worst case.
- **Front guide position:** the existing channel surfaces in front of D-to-F aren't measured, so I can't yet say where the guide mounts.
- **Final clearance:** once the belt and fins are modelled, sweep them one full turn against the back plate, deck, ring and stopper, with the hidden deck and turret switched on.

**Other issues in v1**

- **C-to-D belt:** its 35 mm fins on 24T pulleys clear the rear frame channel corner by only about 1 mm and the tiles by about 7 mm, so it needs the same treatment.
- **Stopper:** v1 drops it, but your notes say it must stay.
- **Side plates:** v1 calls for CNC plates, but the notes say there is no CNC access in season.

Should I write this up as plan v2 with 15 mm fins and a sprung front guide on D-to-F?