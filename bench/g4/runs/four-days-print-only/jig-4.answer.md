**Short answer: don't print the pulleys in TPU, and you don't need 24T pulleys at all.** TPU 95A is roughly 100 times softer than PETG, so the teeth and the hex bore would squash under load and the belt would skip. If you ever need a printed pulley, print it in PETG with its axis vertical. This plan uses the 16T pulleys you already have.

Nothing here was checked in the Jig engine against the robot: this folder has no robot snapshot or team settings file. Every robot number is from your CAD measurement log or arithmetic on it. Where your notes and the log disagree (channel width 146 vs 96.52 mm), I used the log.

## What was wrong with plan v1

- **Buying and CNC:** it needed CNC plates, bought pulleys and bought belts. You have no CNC access and four days.
- **Stopper:** it dropped the stopper. Your notes say it must stay, so it stays.
- **Belt 3 fins:** 40 mm fins on D–F would dig about 18 mm into the back plate and about 6 mm into the deck. The back plate is only 35.73 mm from shaft F.
- **Belt 2 fins:** 35 mm fins on 24T pulleys would pass about 1.4 mm from the rear frame channel on the return run.

## Plan v2: nothing bought, nothing machined

The rule throughout: nothing that moves may touch a fixed surface, 3 mm minimum and 5 mm preferred, soft parts included.

### Step 1, today, no printing: trim the whips

The log shows the whips rubbing fixed surfaces every turn. That is the measured cause of the friction, and scissors fix it.

| Shaft | Nearest fixed surface (from shaft axis) | Today | Cut whips to | Clearance after |
|---|---|---|---|---|
| C | tiles, 62.32 mm | 20 mm into tiles | 49 mm | 5.8 mm |
| E | deck, 48.11 mm; turret ring bottom 41.11 mm if the ring reaches over E | 34 mm into deck | 28 mm | 12.6 mm to deck, at least 5.6 mm to ring |
| F | back plate, 35.73 mm | 45 mm into plate | 23 mm | 5.2 mm |
| D | rear frame channel corner, 82.31 mm | touching by about 0.2 mm (my arithmetic, not in the log's list) | 69 mm | 5.8 mm |
| A, B | nothing in the log within reach | no rub listed | leave | n/a |

Lengths assume the whip starts 7.5 mm from the shaft centre (82.5 mm tip radius minus 75 mm length, from the log).

- **Stopper finger:** its underside is 30.9 mm above the E and F axes. If the finger ever swings over E or F, cut those whips to 18 mm instead (5.4 mm clear). The log does not say where it sweeps, so check by eye.
- **Intake:** the roller's deployed position is not in the CAD, so its clearance to shaft A's whips is unknown.
- **What I expect:** the friction goes away and balls are still gripped from the intake up to the D/E level. At the very top the trimmed E and F whips barely reach a small ball: E brushes it by about 1 mm and F misses by about 11 mm. If balls now stop just under the stopper, that is what Step 2 is for.

### Step 2, print only, only if the top still stalls: one finned belt on D–F

| Part | Qty | Material | How |
|---|---|---|---|
| Finned belt, HTD 5 mm, 64 teeth, 9 mm wide, three 16 mm fins | 1 | TPU 95A | Printed as a round ring on edge, 0.5% short (318.4 mm pitch length) |
| 16T pulley, hex bore, on D | 1 | aluminium | From your spares |
| 16T pulley, round free-spinning bore, on F | 1 | PETG | Printed axis vertical, grooves 0.2 mm oversize |
| Spacer rings | as needed | PETG | Printed |

- **Tooth count:** D–F centres are 120.00 mm from the bearing bores, so the path is 2 × 120.00 + 16 × 5 = 320 mm, exactly 64 teeth.
- **Width:** the goBILDA 16T pulley has 9.25 mm between its flanges (goBILDA drawing), so the belt is 9 mm wide, not 12.
- **Fin length:** 16 mm gives a tip radius of 29.76 mm (my arithmetic from HTD and printed-belt dimensions).
  - Back plate: 6.0 mm clear.
  - Deck: 18.4 mm clear.
  - Rear frame channel corner: 52.5 mm clear at D.
  - Stopper finger: only 1.2 mm clear if it passes over F. In that case the fins drop to 12 mm.
  - Turret ring: unknown until I know its outer diameter.
- **Tension:** at 0.5% short, any 95A spool gives 1.4 to 5 N against about 40 N of pull at the pulley, a margin of 8 or more (engine calc `belt_pretension_vs_motor`, using goBILDA's 0.775 N·m stall torque through your 24T:16T drive). Bambu "TPU for AMS" gives about 180 N and would stall the motor, so check the spool label.
- **Why one pulley spins free:** D and F are both already driven by the lower motor. Two keyed pulleys would make the belt fight that drive.
- **Size and time:** the ring is about 136 mm across on a 256 mm bed. Roughly 1 to 1.5 hours for the belt and under an hour for the pulley; both are estimates.
- **Before powering it:** wrap the belt round a 16T pulley by hand, spin the free pulley by hand, then push mid-run with about 200 g. It should move 5–10 mm; under 3 mm is too tight.

Risks you would be accepting: no team has confirmed the 0.5%-short rule with a working belt, and 16 mm fins are short for a 71 mm ball. They nudge a ball that rests against the belt; they do not carry it in a pocket. I can't size anything longer because of the back plate.

I am not proposing belts on A–B or C–D. After trimming, the whips there still grip both ball sizes, and each extra belt is another untested print in four days.

### Schedule

1. **Day 1:** trim, test with both ball sizes, print a TPU test strip from the same spool.
2. **Day 2:** if the top still stalls, print the belt and pulley, fit and test.
3. **Day 3:** drive practice.
4. **Day 4:** no changes.

## Questions before I draw Step 2

1. Does the stopper finger ever swing over shaft E or F?
2. What is the turret ring's outer diameter?
3. How many spare 16T pulleys do you have, and what sits in the 24 mm gap between the bearings on D and F today?
4. What guides the ball between D/F and E (walls, rails), and do D and F turn the same way?
5. Which TPU exactly is on the spool (product name on the label)?
6. Where is the intake roller when deployed, relative to shaft A?

Step 1 needs nothing from me. Go on Step 2 once you've tried the trim?