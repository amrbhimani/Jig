**Short answer: no, don't print the pulleys in TPU, and you don't need the 24T pulleys at all.** A pulley has to hold a hex bore and tooth shape under torque; TPU 95A is the soft material (Young's modulus 9.2 MPa, Bambu TPU 95A data sheet), so the bore rounds out and the belt skips. Pulleys print in PETG; TPU is for the belt and fins. Better still, use the 16T HTD 5 mm pulleys you already own (robot-notes.md).

Plan v1 also had four other problems for a team four days out. I should not have proposed them:

- **CNC side plates:** you have no CNC. Dropped; the existing shafts and bearings stay where they are.
- **Bought belts and pulleys:** dropped.
- **"Stopper not needed":** wrong. Your notes say it must stay; it stays.
- **Belt 3 clashed as drawn:** 40 mm fins round shaft F reach about 54 mm from the axis, and the back plate is 35.7 mm away (measurement log). That is about 18 mm into the plate.

All robot numbers below are from `cad-measurements.json`. Nothing was built or checked by the engine this turn; the clearances are my arithmetic from that log.

## Plan v2

The rule throughout: nothing that moves may touch a fixed surface, 3 mm minimum, 5 mm preferred, soft parts included.

### Step 1 (free, today): trim the whips that rub

The log shows the whips (tip radius 82.5 mm) driving into fixed surfaces every turn: 34 mm into the deck at E, 45 mm into the back plate at F, 20 mm into the tiles at C. That is a measured cause of the friction and the motor slowdown. Trim before printing anything.

| Shaft | Nearest surface | Distance from axis | Cut whip to | Clearance after |
|---|---|---|---|---|
| E | deck underside (hidden in the saved view, but on the robot) | 48.1 mm | 35 mm | 5.6 mm |
| F | back plate | 35.7 mm | 23 mm | 5.2 mm |
| C | tiles | 62.3 mm | 49 mm | 5.8 mm |

Cut lengths assume the whip root sits 7.5 mm from the axis (82.5 mm tip minus 75 mm length).

Other clearances after trimming:
- **F to deck:** 17.6 mm.
- **E and F to the turret ring bottom (z = 145):** 41.1 mm above both axes, so clear only if the ring does not sit directly over a shaft. The ring's outer size is not in the log: unknown.
- **Stopper finger (z = 134.8):** 30.9 mm above the E and F axes. Its front-to-back position is not in the log: unknown. Check it by hand before spinning.
- **A, B, D:** no rubbing was measured, so leave them.

Trim one shaft, run balls, then the next. The unknown is whether shorter whips still reach the balls, because the channel floor and walls are not in the log.

Also worth a look: the channel is 96.5 mm wide (measured; the notes say 146), so the 91.4 mm large ball has only 2.6 mm per side.

### Step 2 (only if balls still stall after trimming): finned TPU belts on your 16T pulleys

| Part | Qty | How |
|---|---|---|
| Finned belt, D to F (rear lift), 64 teeth, 9 mm wide, fins printed as part of the belt | 1 | TPU 95A |
| Finned belt, A to B, 59 teeth, 9 mm wide | 1 | TPU 95A, only after question 2 is answered |
| 16T HTD 5 mm pulleys | 4 | own stock; any shortfall printed in PETG |
| Spacers | as needed | PETG |

- **Belt lengths:** D to F is 120.0 mm between centres and A to B is 107.5 mm. On 16T pulleys that is exactly 320 mm (64 teeth) and 295 mm (59 teeth).
- **Fin limit on the D to F belt:** 16 mm. The belt's back sits about 13.9 mm from the F axis (goBILDA pitch diameter 25.46 mm plus the backing), so a 16 mm fin tips out at 29.9 mm, leaving 5.8 mm to the back plate. That is short against a 71 mm ball; it works as a cleat only if the ball is held against the belt. This is the main risk of the belt option.
- **C keeps its trimmed whips.** v1's C to D belt is dropped: two 12 mm pulleys side by side on D exactly fill the 24.0 mm between its bearings, with zero side play. D's whips come off. The gap between C's whip tips and D's fin tips is about 33 mm.
- **16T is fine here.** The usual advice against pulleys under 24 teeth is for bought fibreglass-cord belts; a printed TPU belt has no cords.

Print rules, from the plugin's print reference (one team's lessons, not all confirmed):
- Model the belt as a relaxed round ring and print it on edge.
- Print it 0.5 % short, never more than 1 %. At 0.5 % a 9 mm belt pulls roughly 1 to 4 N (estimate, for 95A grades of 9.2 to 33.6 MPa).
- Key one pulley per belt (hex bore) and let the other spin free.
- Any printed pulley: PETG, axis vertical, 45° flanges, grooves 0.2 mm wider than the belt tooth.
- Bore sizes are starting values until you print a fit coupon; you have no team fit numbers on file.

**Bed fit:** the largest part is the A to B belt, about 176 mm across with 40 mm fins, against your 256 mm bed. The D to F ring is about 134 mm.

**Schedule (estimate):**
1. Day 1: trim and test, plus a TPU strip test and fit coupon.
2. Day 2: print belts.
3. Day 3: fit and test.
4. Day 4: spare.

## What I need from you

1. After trimming, do balls still stall, and at which shaft?
2. Where is the intake roller when deployed? In the stowed pose its stars (radius 56 mm) sweep within 48 mm of shaft A, so I can't size fins on A.
3. How many spare 16T pulleys do you have, and which TPU exactly? Bambu "TPU for AMS" is about 100 times stiffer than 95A and changes the belt.
4. Where does the ball ride past D and F: on the front side of the belt or between the belt and the back plate? And where do the stopper finger and turret ring sit relative to E and F?

Go on step 1? Step 2 waits for your answers and your go.