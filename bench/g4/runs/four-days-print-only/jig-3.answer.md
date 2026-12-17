**No, don't print the pulleys in TPU, and you don't need the 24T pulleys at all.** The 16T pulleys you already own fit every belt in the plan, and plan v1 had other problems that I've fixed below.

All robot numbers below come from your CAD measurement log (`cad-measurements.json`) or are worked out from it. I could not re-measure the robot this session (no Fusion connection, no snapshot).

## Why not a TPU pulley
- **Too soft.** Bambu TPU 95A has a modulus of 9.2 MPa (Bambu datasheet). The bore would not tear (engine `hex_bore_printed`: 5.1 MPa on the flats at 0.5 N·m against 14.8 MPa allowable), but 5.1 MPa on a 9.2 MPa material is a huge squash, so the bore rounds out on the shaft and the teeth fold under the belt. That last step is my estimate, not a test.
- **If you ever need a printed pulley, use PETG**, printed axis-vertical with a solid bore. The same calculation gives a safety factor of 10.
- **The 24T was never needed.** C to D is 120.0 mm between bearing bores, so a 16T pair takes a 64-tooth belt exactly (2 × 120.0 + 16 × 5 = 320 mm).
- **The 24T also fails clearance.** With v1's 35 mm fins on 24T, the return run passes 1.4 mm from the rear frame channel corner. The floor is 3 mm. On 16T it is 7.8 mm.

## What was wrong in plan v1
| v1 item | Problem | Now |
|---|---|---|
| CNC aluminium side plates | You have no CNC access | Dropped; existing plates and bearings stay |
| Buy pulleys and belts | 4 days out | 16T pulleys you own; belt printed in TPU 95A with fins built in, no glue |
| "Stopper not needed" | Your notes say it must stay | Stopper stays |
| Belt 3, 40 mm fins on D to F | Tips go 18 mm into the back plate, 13 mm into the turret ring bottom and 6 mm into the deck | Fins 16 mm at most |
| Belts 2 and 3 both on shaft D | Two 12 mm pulleys (goBILDA) in a 24.0 mm bearing gap leaves zero side play | One belt per shaft |

## Plan: printed parts and what you own

**Step 1, today, free: trim the tubing whips.** The log shows the whips rub every turn: E 34 mm into the deck, F 45 mm into the back plate, C 20 mm into the tiles. That is measured friction. Nothing that moves may touch a fixed surface: 3 mm minimum, 5 mm preferred, soft parts included.

| Shaft | Trim tip radius to | What sets it | Clearance after |
|---|---|---|---|
| E | 43 mm | Deck, 48.1 mm above the axis | 5.1 mm |
| F | 30 mm | Back plate, 35.7 mm behind the axis | 5.7 mm |
| C | 55 mm | Tiles, 62.3 mm below the axis | 7.3 mm |
| D | 55 mm | Rear frame channel corner, 82.3 mm away (today's 82.5 mm whip just touches it); C's whip | 27 mm to the corner, 10 mm to C's whip |
| A, B | 50 mm | Each other, 107.5 mm apart | 7.5 mm between tips |

- Other gaps between whip sweeps after the trim: B to E 14.5 mm, D to F 35 mm.
- Then run both ball sizes. If they go up, stop there.

**Step 2, print tonight in parallel: one finned TPU belt, D to F**, for the rear lift where the top stall is.
- **Belt:** 64 teeth, HTD 5 mm, 9 mm wide to fit the 9.25 mm between pulley flanges (goBILDA). Print it 0.5 % short, as a round ring on edge, in TPU 95A.
- **Bed fit:** the ring is about 137 mm across with fins, against your 256 mm bed. About 3 hours (estimate).
- **Fins:** 16 mm, which puts the tips 30.3 mm from the pulley axis. Clearances: back plate 5.4 mm, deck 17.8 mm, turret ring bottom 10.8 mm, C's trimmed whip 34.7 mm, rear frame channel corner 52 mm.
- **Pulleys:** two of your spare 16T. The tubing whips come off D and F.
- **Tension:** 1.4 to 5 N depending on the 95A brand, against about 39 N of pull at the shaft (engine `belt_pretension_vs_motor`, with 0.77 N·m motor stall from goBILDA through the 24:16 stage). The safety factor is 7.8 or better.
- **Spool check:** it must be real 95A. Bambu "TPU for AMS" would give 178 N and stall the motor.
- **Before powering:** push the middle of the belt run with about 200 g. It should move 5 to 10 mm; under 3 mm is too tight.

**Not in this plan:** the A to B and C to D belts. A to B cannot be cleared until I know the deployed intake pose, and C to D cannot share shaft D with the lift belt.

## Open risks
- **Small ball at the top.** E and F are 153.9 mm apart. With the deck and back plate limits, the tips leave an 80.6 mm throat. The 91.4 mm ball is gripped by about 11 mm; the 71 mm ball is about 10 mm loose. No whip or fin on these shafts can pinch the small ball without rubbing. It has to be carried from below by the belt fins or the next ball. Whether 16 mm fins reach it depends on what the ball rides against, which is not in the log.
- **Stopper finger.** Its underside is 30.9 mm above the E and F axes. If it swings over F, the 16 mm fins miss it by only 0.6 mm and must drop to 13 mm. If it swings over E, E's whips must drop to 26 mm. Where it swings is unknown.
- **Both belt pulleys are keyed.** D and F are driven by the same motor at the same speed, so it should run, but a belt between two driven shafts can fight the drive. If it does, I'll give you one free-spinning PETG pulley with a round bore, about 1 hour to print (estimate).

## Questions
1. Where does the intake roller sit when deployed, relative to shaft A? In the stowed CAD pose the stars already reach past A's axis.
2. Does the stopper finger pass over shaft E or F at any point in its swing?
3. How many spare 16T pulleys do you have, and is the 24 mm gap between the bearings on D and F empty apart from the whips?
4. Going up the rear, what does the ball ride against opposite shaft F, and how wide is the turret ring outside its 94 mm bore?
5. What does the code run the two transfer motors at, and when?

Step 1 needs no answers, so start trimming now. Go on the D to F belt with 16 mm fins, or answer question 2 first and I'll set the fin length from it?