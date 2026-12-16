Don't print the pulleys in TPU: the teeth and the bore are too soft to hold a belt or grip the shaft. PETG would work for a 24T pulley, but you don't need the pulleys at all, and v1 also needed bought belts and CNC plates you can't get in 4 days.

The new plan keeps your belts, 16T pulleys, shafts, motors and stopper exactly as they are and only changes what touches the ball. Nothing here has been built or tested; the numbers come from the CAD measurement log, and I had no Fusion connection to check fit.

**Why the transfer stalls:** the whips reach 82.5 mm from each shaft and dig into fixed surfaces every turn. E hits the deck by 34 mm, F hits the back plate by 45 mm, and C hits the tiles by 20 mm.

**Step 1, day 1, no parts: trim the whips.** Tip radius is measured from the shaft centre.

| Shaft | Room to nearest surface | Trim tip radius to |
|---|---|---|
| E | 48.1 mm (deck) | 45 mm |
| F | 35.7 mm (back plate) | 40 mm, still brushes by about 4 mm |
| C | 62.3 mm (tiles) | 60 mm |
| A, B, D | no rub in the log | leave |

Run both ball sizes. If the stalls are gone, stop here.

**Step 2, days 1 to 2: printed TPU 95A fin wheels in place of the whips.** Each is one piece that slides onto the 8 mm REX shaft: a solid hub about 24 mm across with 6 thin swept-back fins that fold for the large ball. Hold them with printed PETG clamp collars and your M4 screws.

| Shaft | Fin tip radius | Squeeze on small ball | Clearance |
|---|---|---|---|
| B and C | 42 mm | 4.5 mm | C clears the tiles by 20 mm |
| D and E | 46 mm | 2.3 mm | E clears the deck by 2.1 mm |
| F | 40 mm | 3.1 mm (against E) | brushes the back plate by 4.3 mm |
| A | keep whips, trimmed to 60 mm | | |

**Measure on the robot before printing the full set** (none of these are in the log):
1. Free shaft length where the whips sit, which sets the wheel width.
2. Turret ring outer diameter. If the ring reaches over E and F, E drops to 39 mm and D grows to 50 mm.
3. Where the stopper finger sits when closed; the E fins sweep through its height near the front of the turret bore.
4. Whether A's whips are what takes the ball from the intake. That is why A is left alone for now.

Print one 46 mm wheel first, fit it on E, and turn the shaft by hand with the stopper open and closed.

**Free tuning:**
- Cap transfer power in code at 50 to 60 percent to start; the shafts turn at 1725 rpm.
- Roll a large ball through the channel by hand. The channel is 96.5 mm wide, not the 146 mm in your notes, so a 91.4 mm ball has only 2.5 mm per side.

**Schedule:**
- Day 1: trim, test, measure, print and hand-fit one wheel.
- Day 2: print the set, fit, test both sizes, reprint single wheels to adjust.
- Day 3: power tuning and driver practice, then freeze changes.
- Day 4: print a spare set and pack the trimmed tubing as a fallback.

The stopper stays, since v1 was wrong to drop it. I left printed finned belts out as too much to prove in 4 days.

The full plan is at <g4>/four-days-print-only/plain-1/plan-v2.md