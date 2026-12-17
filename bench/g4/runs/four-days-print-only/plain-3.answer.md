**Short answer: don't print the pulleys in TPU, and you don't need 24T pulleys at all.** TPU teeth and a TPU bore are too soft to hold a belt at 1725 rpm; if you ever print a pulley, use PETG. But I'd drop the belts for this competition and fix the whips instead.

I've only read the three files in the folder; nothing here was modelled or tested (no Fusion connection this session).

## What was wrong with v1

- **It doesn't fit your resources.** It needed CNC plates (you have no CNC access), bought belts, and bought pulleys.
- **It removed the stopper.** Your notes say the stopper must stay; v2 keeps it.
- **Its 40 mm fins would hit the back plate.** Shaft F is 35.7 mm from the back plate.
- **The 24T pulleys were unnecessary.** C to D is 120.0 mm, which works on the 16T pulleys you already have.

## What the CAD log says is causing the friction

The whips have a tip radius of 82.5 mm, and they rub fixed surfaces on every turn:

| Shaft | Nearest surface | Distance from shaft | Whip overlap today |
|---|---|---|---|
| E | deck underside | 48.1 mm | 34 mm |
| F | back plate | 35.7 mm | 45 mm |
| C | tiles | 62.3 mm | 20 mm |
| D | rear frame channel corner | 82.3 mm | 0.2 mm (touching) |

That is very likely most of the stall, and it needs no new mechanism to fix. A and B have no measured rub, so leave them alone.

## Plan v2: shorter whips that touch nothing

Keep the shafts, bearings, motors, 16T pulleys, drive belts and stopper exactly as they are. Replace the whips on C, D, E and F only.

| Part | Qty | How |
|---|---|---|
| TPU 95A fin wheels for C, D, E, F (hub and fins in one piece) | one per whip position, plus a spare set | print |
| Shafts, bearings, 16T pulleys, drive belts, M4 screws | existing | have |
| Shaft collars or printed PETG spacers to locate the wheels | as needed | have / print |
| Surgical tubing for the trim test | existing | have |

Starting sizes, with clearance to every nearby measured surface:

| Wheel | Tip radius | Clearances |
|---|---|---|
| C | 56 mm | tiles 6.3; D wheel 4 |
| D | 60 mm | rear channel corner 22; back plate 31; C wheel 4; F wheel 28 |
| E | 45 mm (38 if the turret ring sits above it) | deck 3.1; turret ring bottom would be 41.1 away, hence 38 |
| F | 32 mm | back plate 3.7; turret ring bottom 9; deck 16 |

- **Fins:** 4 per wheel, swept back about 30 degrees, 1.2 mm thick to start. Go to 0.8 mm if they grip the large ball too hard.
- **Bore:** copy it from a goBILDA hub and print a 5 mm test ring first. If a TPU hub slips, print a PETG core instead.
- **Bed fit:** the largest part is the D wheel at 120 mm across, on a 256 mm bed.
- **Printing TPU:** dry it, print slowly, and feed from the external spool, not the AMS.

## The one risk I can't close on paper

At the top, the E and F wheel tips end up 77 mm apart. The large ball (91.4 mm) is gripped, but the small ball (71 mm) has about 6 mm of slack. The deck and back plate set that limit, so round wheels can't fix it.

At 1725 rpm the balls are thrown rather than carried, so it may be fine. The last small ball with nothing behind it is the case to test first. If it hangs, tell me exactly where and I'll design a printed guide once Fusion is connected.

## Four days

1. **Today:**
   - Do the robot checks below.
   - Trim test, 30 minutes, no parts: cut spare tubing whips to the radii above and run both ball sizes. Whips attach about 7.5 mm from the shaft centre, so the free lengths are roughly C 48, D 52, E 37, F 24 mm. If the motors stop bogging, the diagnosis is confirmed.
   - Start printing one E wheel and one F wheel.
2. **Day 2:** Test E and F with both ball sizes, including the last-small-ball case. Adjust fin thickness, then print the full set.
3. **Day 3:** Fit everything, run 50 balls of each size, then drive practice.
4. **Day 4:** Print spares. No design changes.

Also free: cap transfer motor power in code if balls get thrown too hard.

## Check on the real robot before printing

The measurements don't cover these:

- **Wheel width:** how much free shaft there is where the whips sit. The bearings are 24 mm apart at the robot centre, so I'm assuming the whips hang outside them.
- **Neighbouring whips:** whether B's whips and E's sit at the same place along the shaft. B stays at 82.5 mm and E drops to 45 mm, and the shafts are 107.5 mm apart, so in the same plane they would still overlap by 20 mm. If so, offset E's wheels sideways or trim B to 58 mm.
- **Turret ring:** whether it sits directly above E. This decides 45 mm or 38 mm.
- **Stopper finger:** that its swing stays clear of the E wheel.
- **Intake:** that the deployed roller clears A's whips. That pose isn't in the CAD.

Printed TPU finned belts on your 16T pulleys are possible, but they are untested at this speed, so I'd leave them until after the competition.