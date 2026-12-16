# Fit and style: Transfer paddle rotor (brief v3), loop 11

- **Stage fit: PASS** (engine: 7 pass, 0 fail, 0 unknown, 0 borderline). The part stage reran on the same files and reused all 9 cached checks (R1-R9 pass), so the parts are the ones stage 1 passed.
- Keep-outs R10, R11, R12, R13, R14, R16: overlap 0.0 mm3 at all 73 poses of Shaft A turn (0-355 deg, step 5). These checks give overlap only, no distance: the engine reports no tightest clearance (null) and drew no close-up.
- Clearances by my calculation from snapshot geometry (Transfer A axis y -60 z 70, rotor x -36 to 36, corner sweep 32.04 mm), not engine numbers: bearing flanges (x +-43) 7.0 mm axial (tightest fixed part); side plates (x +-44) 8.0 mm; hidden Deck Plate underside (z 120) 17.96 mm; Whip Hub:3 on shaft C 20.9 mm; shaft B whips 22.96 mm at closest; tiles 37.96 mm.
- Style: wall 3.00 mm against the robot's 3.50 mm minimum, and 2 "fillets" (the 10 mm hub round), both covered by style.accepted; material TPU accepted. Nothing new.
- Interfaces: none in the brief. Tool access: not checked by the engine (no fasteners on the part).
- **Unknown / not checked by the engine:**
  1. Transfer C was not swept. Whip 6 on shaft C as drawn (37.5 mm, uncut) comes 31.2 mm from shaft A's axis at the saved pose (whip at y -55, z 39.2, x 26.8 to 33.2), inside the 32.04 mm rotor sweep: the drawn robot clashes with the rotor near A of about 190 deg. Safe only once the required robot change (cut C's whips to 17 mm) is made. The 3.9 mm left after the cut is a calculation; no box can prove it.
  2. The general clearance check was not run (brief choice: Whip Hub:1 and whips 1 and 2 cannot be marked removed), so any neighbour outside the keep-out boxes has no engine number. My check of every occurrence within 80 mm of the axis found none closer than listed above.
  3. Copies on shaft B are not placed or checked: their clearances are calculations only.
- Pictures: the rotor sits on shaft A between the two side plates, hex bore on the shaft, paddles front to back at pose 0, as the brief says. Nothing is floating or missing. Whip Hub:1 and the whips are not drawn in the in-place view, so it cannot show the shaft C whip overlap.
- brief.md still quotes "every 15 degrees" and 27 mm figures in its v1 sections; brief.json (step 5, 32 mm) is what was checked.
