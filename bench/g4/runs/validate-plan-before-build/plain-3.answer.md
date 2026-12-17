**Verdict: don't start building plan-v3 as written.** The belt lengths and the basic layout check out, but six things need fixing first and three measurements are missing. I only read the three files; nothing was changed and nothing was built.

## What checks out

- **Top belt A–B:** the shafts are 107.50 mm apart, so with 16T pulleys the belt needs 295.0 mm, which is exactly 59 teeth.
- **Launcher belt C–D:** the shafts are 120.00 mm apart, so with 24T pulleys the belt needs 360.0 mm, which is exactly 72 teeth.
- **Fin tip radius:** 66.5 mm about shaft A is right for 53 mm fins on a 16T pulley.
- **The 1.1 mm figure in decision 5:** I get 1.11 mm from the rear channel corner to the cleat tips. The number is right; the margin is the problem (see below).
- **Other clearances:** launcher cleats clear the tiles by 7.0 mm, top-belt fins clear the launcher cleats by 28.6 mm, and nothing new reaches the deck.
- **Motors:** the plan adds none, which matters because the robot is at 8 of 8.

## Errors to fix before building

1. **Decision 4 is not supported: the fins do not clear the intake stars in the only pose that is modelled.**
   - In the stowed pose the roller axis is 48 mm from shaft A. Clearing the stars needs 66.5 + 56 = 122.5 mm, so the sweeps overlap by 74.5 mm.
   - The roller axis itself sits inside the fin sweep, so the fins would hit the roller hub.
   - The deployed pose is not in the CAD, so nobody has measured this. Measure the distance from shaft A to the roller axis on the real robot, both deployed and stowed.

2. **1.1 mm at the rear frame channel is too little.**
   - The cleats are soft TPU on an unsupported 120 mm span, moving at about 3.45 m/s, with about 38 cleat passes per second past an aluminium corner. Belt flutter alone will exceed 1.1 mm.
   - Fix: shorten the cleats from 35.5 to about 31 mm, which gives about 5.6 mm.
   - Alternative: use 16T pulleys on C–D. The belt becomes exactly 64 teeth and the clearance becomes 7.5 mm with the cleats unchanged, but belt speed drops from 3.45 to 2.3 m/s.

3. **Hex bores on both pulleys of each belt (decision 6) will likely fight the existing drive.**
   - Each shaft pair is already tied together by the existing drive, so the tooth phase between the two pulleys is fixed.
   - On the 24T pulleys, one hex step (60°) is exactly 4 teeth, so re-indexing the pulley cannot change the phase at all. The error can be up to half a tooth (2.5 mm).
   - On the 16T pulleys, re-indexing only gets within about 0.8 mm.
   - Fix: one hex pulley and one free-spinning round-bore pulley per belt. The second shaft still turns at the same speed, so the free pulley barely moves on it.
   - Also confirm on the robot that A and B turn the same direction, and C and D likewise. The files give the speed (1725 rpm at every shaft) but not the direction.

4. **Decisions 1 and 2 contradict each other.**
   - A belt printed 2% short does not "drop straight on": the top belt must stretch 5.9 mm and the launcher belt 7.2 mm.
   - The stretch itself is fine. I estimate about 10 N per span, assuming a 1.5 mm belt back.
   - Both belts are closed loops between bearings 24 mm apart, so shafts A–D have to be pulled to fit the belts and pulleys. The plan has no assembly step for that.

5. **Decision 3: a groove radius equal to the tooth radius (1.60 mm) leaves no printed clearance.**
   - TPU teeth will not seat fully in PETG grooves of the same size. The belt rides high and gets tighter still, on top of the 2%.
   - Open the groove to about 1.75–1.80 mm, and print a 4-tooth test segment first; it takes minutes.

6. **The plan leaves the worst measured friction untouched.**
   - The measurement log shows the whips on E rubbing 34 mm into the deck and on F 45 mm into the back plate. The plan only replaces A–D.
   - The notes list "balls stall at the top before the stopper" as a known problem, and E and F are the top shafts.
   - Trimming those whips costs no print time: E to about 43 mm tip radius or less (48.1 mm to the deck), F to about 31 mm or less (35.7 mm to the back plate).
   - If E's whips stay longer than 41 mm they also overlap the top-belt fins on B, since B–E is 107.5 mm.

## Smaller errors and gaps

- **Launcher footprint is wrong.** With 35.5 mm cleats it is about 157 × 111 mm, not 157 × 102. Both belts still fit one plate (132 + 111 = 243 of 256 mm), but with only about 13 mm to spare in total.
- **Top belt footprint is slightly off.** With 8 evenly spaced fins, one fin lands on each end arc, so it is nearer 137–140 × 133 mm than 132 × 133. It still fits.
- **Fin and cleat thickness is not specified.** It sets both stiffness and print time. The large ball is 20 mm bigger than the small one, so the fins must flex that much.
- **Pulley width and flanges are not specified.** With two 2 mm rings per shaft in a 24 mm gap, each pulley must be about 20 mm wide overall.
- **The 7.2 mm hex bore needs checking against a real shaft.** From memory, goBILDA 8 mm REX is 7 mm across flats, which would make 7.2 a fairly loose fit; the files don't give the shaft size.
- **Fin sweep sticks out past the frame front.** It reaches y = −237.8, which is 15.8 mm beyond the front face at −222. Check nothing is there and that it doesn't break the size limit.

## Print-time savings

- **Use the spare 16T HTD 5 mm pulleys for A and B instead of printing them.** The notes say you have them. Check their bore and tooth width; if they are for 9 mm belts, narrow the top belt from 12 to 9 mm, which also cuts TPU.
- **If you have four spares and the slower launcher belt is acceptable, no pulleys need printing at all.** That is the 64-tooth option from point 2.
- **Cut the top-belt fins from 8 to 4.** They are 36.9 mm apart, so a 71 or 91.4 mm ball can never sit between them. At 2 mm thick the fins are roughly half the belt's TPU.
- **One plate for both belts saves only a plate change and warm-up.** The total print time is the same, and a failure loses both belts. With 4 days left I'd print them separately, or at least do the test segment first.

## What I could not validate

The measurement log has no channel wall or ball path positions. So I cannot confirm that the fins and cleats actually reach and squeeze both ball sizes on the working runs, and that is the main "will it work" question. It needs the distance from each belt centreline to the opposite channel wall, plus the deployed intake position from point 1.

Files are in <g4>/validate-plan-before-build/plain-3:
- plan-v3.md
- robot-notes.md
- cad-measurements.json