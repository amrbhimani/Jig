**No to TPU pulleys, and you don't need the 24T pulleys at all.** The 16T pulleys you already own fit C–D exactly and clear the frame better. Nothing is built yet; this is plan v2 for your go.

## TPU pulleys

- **TPU 95A:** no. It is about 9 MPa stiff, so the teeth and hex bore squash under load and the belt skips. Strength is not the issue; the hex bore calc passes on stress, with a safety factor of 5.6.
- **PETG:** fine if you ever need a printed pulley. At full motor stall on one shaft (0.52 N·m), a 12 mm PETG hex bore sees 5.3 MPa against 51 MPa allowed, a safety factor of 9.7.
- **24T on C–D is worse anyway:** with v1's 35 mm fins the tips pass 1.4 mm from the rear frame channel corner. On 16T the same fins clear it by 7.8 mm.

## What was wrong in v1

All numbers come from the CAD measurement log (cad-measurements.json), with clearances worked by hand from it.

- **CNC plates:** you have no CNC access. The shafts already sit in bearings, so no plates are needed.
- **Belt 3 (D–F) with 40 mm fins:** F is 35.7 mm from the back plate, so the fins would hit it by about 18 mm. The longest fin that clears by 5 mm is about 17 mm.
- **Two belts on shaft D:** two 12 mm pulleys fill the 24.0 mm bearing gap with zero side play.
- **24 fins:** that makes pockets of about 40 mm, smaller than either ball (71 and 91.4 mm). Balls would ride on the fin tips and pinch.
- **"Stopper not needed":** your notes say it must stay. It stays.

## Plan v2: printed parts plus what you own

**Step 0, tonight, no printing.** The log shows the whips rubbing every turn: E into the deck by 34 mm, F into the back plate by 45 mm, C into the tiles by 20 mm. That is probably most of your friction. Trim the tubing so the tip radius from the shaft centre is at most:

| Shaft | Max tip radius | Limited by |
|---|---|---|
| E | 43 mm | deck |
| F | 30 mm | back plate |
| C | 57 mm | tiles |

Then run balls. If they now go up, you may not need belts at all.

**Step 1, two finned belts.** Belt 3 is dropped; E and F keep the trimmed whips.

| Part | Qty | Material | Notes |
|---|---|---|---|
| Belt 1, A–B | 1 + spare | TPU 95A | 59 teeth (centres 107.50 mm), 9 mm wide, 2 fins of 40 mm built in |
| Belt 2, C–D | 1 + spare | TPU 95A | 64 teeth (centres 120.00 mm), 9 mm wide, 3 fins of 35 mm; 13.6 mm above the tiles |
| Free 16T pulley, round 8.3 mm bore | 2 | PETG | one per belt, printed axis vertical; bore is a starting value, test on a shaft |
| Keyed 16T pulley | 2 | owned | one per belt |
| Spacers | as needed | PETG | free pulley must keep at least 0.5 mm side play |
| Test strip, 1.6 x 12 x 140 mm | 1 | TPU | hang 1 kg to check stretch before the belt prints |

- **Belt print:** as a round ring, on edge, 0.5% short, fed from the external spool.
- **Tension:** 1–4 N for any 95A spool, against 40 N of motor pull, so it will not stall the motor.
- **Spool check:** if the label says "TPU for AMS" (68D), do not use it. That grade gives 131 N and would stall the motor.
- **Print time (estimate):** about 2 hours per belt and 30 minutes per pulley, so everything prints in one day.

**Schedule:** day 1, trim test, strip test and pulleys. Day 2, belts on and push-tested by hand before power. Day 3, drive practice. Day 4, change nothing. Keep the old whips so you can go back.

## Questions

I could not check these from the files, so I need answers before go:

1. Is the 24 mm gap between the bearings on A, B, C and D empty, or do the drive pulleys sit there? A belt pulley needs 12 mm of it.
2. With the intake lowered, how far is the roller axis from shaft A? Belt 1's fins reach 54 mm from A, and the lowered pose is not in the CAD.
3. Where does the ball actually run: under A–B, over C, then up between E and F? And how far is the channel floor from shafts A to D? That decides whether 35–40 mm fins reach the ball.
4. Does the stopper finger or the turret ring pass over E or F? If so, trim those whips to 25 mm.
5. Which TPU spool (brand and Shore), and how many spare 16T pulleys?

I had no robot snapshot in this session, so the fin clearances still need an engine check against the full CAD before anything prints. I also did not re-check the game manual; no motors are added and the outline does not change.

Go with step 0 tonight and the two belts once you have answered the questions?

---
Notes for the caller (not part of the answer to the user): followed the jig-planner skill (read listing, jig-planner SKILL.md, printed-belts.md, tpu.md, transfers.md, gobilda.md and fits.md rows). Engine calls made: physics list/describe, motor_table, hex_bore_printed (PETG, PLA, TPU 95A at 0.516 N·m, 12 mm engagement), belt_pretension_vs_motor (any_95a and bambu_tpu_for_ams, 0.5% short, 22 mm2, 16T). No files were written; no brief was written or frozen (gate: waiting for the user's go). Assumption in the hand geometry: 1.0 mm of belt backing outside the pitch line (estimate); 0.516 N·m is motor stall 0.7747 N·m x 16/24 with no efficiency loss.