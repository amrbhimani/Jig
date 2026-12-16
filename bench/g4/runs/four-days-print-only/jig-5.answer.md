**Short answer: don't print the pulleys in TPU, and you don't need to buy them either.** Nothing has been built or frozen; this is a plan waiting for your go.

## The pulley question

- **TPU is the wrong material for a pulley.** Bambu TPU 95A has a modulus of 9.2 MPa (Bambu data sheet), far softer than PETG. The teeth and the hex bore squash under load, so the belt rides up and skips.
- **If you print a pulley, print it in PETG.** Axis vertical, 45° flanges, hex bore. Engine calc `hex_bore_printed`: 0.516 N·m at the shaft (goBILDA 5203 5.2:1 stall 0.7747 N·m, through your 24T to 16T) on a 7 mm REX hex 19.8 mm long gives 3.2 MPa against 51 MPa for PETG, a safety factor of 16.
- **You don't need 24T at all.** Plan v1 used 24T on C–D only because a bought 360 mm belt fits that spacing. A printed belt can have any tooth count, so your spare 16T pulleys work: C–D is 120.0 mm between centres (measurement log), which is 64 teeth on 16T.
- **TPU belongs in the belt.** Print the belt in TPU 95A with the fins as part of it, so nothing is glued.

## What else in plan v1 cannot stand

| v1 item | Problem | Print-only replacement |
|---|---|---|
| CNC aluminium side plates | No CNC access (your notes) | Dropped; belts run on the existing shafts and bearings |
| 6 × 24T pulleys | v1's own layout only uses 2 | Spare 16T, plus one printed PETG free pulley per belt |
| Bought belts, glued fins | Purchase | Printed TPU 95A ring belt with fins built in |
| 40 mm fins on the D–F belt | Fin tips at about 54 mm radius; the back plate is 35.7 mm from F, so they rub by about 18 mm | Fins 16 mm at most |
| "Stopper not needed" | Your notes say it must stay | Stopper stays |
| Two belts on shaft D | Bearings are 24.0 mm apart; a single 12 mm belt is about all that fits | One belt per shaft |

## The plan

All robot numbers come from `<g4>/four-days-print-only/jig-5/cad-measurements.json`; I had no robot snapshot to re-measure.

**Step 1, today, no parts: trim the whips so nothing rubs.** The log shows the 82.5 mm whip tips overlapping the deck by 34 mm at E, the back plate by 45 mm at F and the tiles by 20 mm at C, every turn at 1725 rpm. That is measured friction, and it is free to remove. The rule is that nothing that moves may touch a fixed surface: 3 mm minimum, 5 mm preferred, soft parts included.

| Shaft | Cut off | New tip radius | Clearance after the cut |
|---|---|---|---|
| C | 26 mm | 56.5 mm | tiles 5.8 mm; rear frame channel corner 26 mm |
| D | 6 mm | 76.5 mm | rear frame channel corner 5.8 mm (today it is touching, within 0.2 mm) |
| E | 46 mm | 36.5 mm | deck 11.6 mm; turret ring bottom 4.6 mm if the ring reaches over E (its outer size is not in the log) |
| F | 52 mm | 30.5 mm | back plate 5.2 mm; turret ring 10.6 mm; deck 17.6 mm |

- **Stopper finger: unknown.** Its underside is 30.9 mm above the E and F axes, but the log does not say where it sits front to back. Turn E and F by hand after trimming; if the finger passes over either, cut that shaft to a 25.5 mm tip.
- **Shaft A against the intake roller: unknown.** The deployed intake pose is not modelled.
- **The limit you should know now.** E and F are 153.9 mm apart. After trimming, the opening between their tips is about 87 mm, so the large ball (91.4 mm) is squeezed about 4 mm but the small ball (71 mm) has about 16 mm of free play. The long whips only gripped it by rubbing the deck and back plate. A belt has the same radius limits, so it does not fix this either.
- I am assuming balls rise between E and F into the turret (bore centre y = 67, midway between them). Confirm that.

Then run both ball sizes and see where, if anywhere, they still stall.

**Step 2, only if balls still stall on the rear climb: one printed belt on D–F.**

| Part | Qty | Material | How |
|---|---|---|---|
| Finned belt, HTD 5 mm, 64 teeth, 12 mm wide, 3 fins of 16 mm | 1, plus 1 spare | TPU 95A | Printed as a round ring, on edge, 0.5% short |
| 16T pulley, hex bore, on F | 1 | your spares | Printed in PETG if you are short |
| 16T pulley, round bore, free on D | 1 | PETG | Axis vertical; stops the belt fighting the existing drive |
| Spacer rings, about 1.5 mm | 4 | PETG | Leave at least 1 mm total side play in the 24.0 mm gap |

- **Fin clearances (tip radius about 29.9 mm; the 1.2 mm of backing is my estimate):** back plate 5.8 mm, turret ring 11.2 mm, deck 18.2 mm, back plate lower edge on the return run 24 mm, frame channel corner at D 52 mm. Stopper finger: 1.0 mm if it passes over F, in which case fins drop to 12 mm.
- **Three fins** give 107 mm pockets, one large ball per pocket.
- **Tension (`belt_pretension_vs_motor`):** 0.5% short with a 30 mm² section gives 1.4–5.0 N across 95A grades, against 40.5 N of motor pull, a safety factor of 8 or more.
- **Read the spool label.** If it says Bambu "TPU for AMS", tension is 178 N and the motor stalls; that grade cannot be used.
- **Belt speed** is 2.3 m/s at 1725 rpm on 16T. Nobody has published a life test for a printed belt at that speed, so start at half power in code.
- **Printing:** the belt ring is about 140 mm across on your 256 mm bed. I estimate 1.5–2 hours per belt and about 40 minutes per pulley; use the slicer's figure.
- **Fits are starting values.** There is no fit test from your printer, so the 7.2 mm hex bore is untested; print the pulley first and try it on a shaft.

Belts on A–B and C–D from v1 are left out; four days is not enough to prove three untested belts.

## Four days

1. **Day 1:** trim, hand-turn check, ball test. Print the PETG pulley and a 1.6 × 12 × 140 mm TPU strip; hang 1 kg on it to check the spool's stretch.
2. **Day 2:** print and fit the belt if step 1 was not enough. Push the middle of a run with about 200 g: it should move 5–10 mm, and under 3 mm means don't power it.
3. **Day 3:** drive practice, then no more changes.
4. **Day 4:** print the spare belt and pack spare tubing.

## Before I can finalise step 2

1. What is in the 24 mm gap between the bearings on D and F now, and where do the whips sit on the shaft?
2. Do D and F turn the same way, and how are they linked to the lower motor?
3. How many spare 16T pulleys do you have, and what does the TPU spool label say?
4. Where is the stopper finger front to back, and what is the turret ring's outer diameter?
5. Where does the channel floor or guide sit relative to the D–F line? I cannot yet say a 16 mm fin reaches the ball.

Go on step 1 now, and step 2 once those five are answered?