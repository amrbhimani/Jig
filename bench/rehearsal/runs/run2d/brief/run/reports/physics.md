# Physics check: Finger rotor, shaft A

Stage status: FAIL (R22 sizes do not match the built part). Engine stage status: review (R20, R21 borderline; R22 pass at the brief's sizes).

- R20 fin_bending, 5 mm bend, root stress: SF 94.73 / required 2. Governing root_bending_stress. Engine status borderline because the tip deflection is 14% of length (beyond small-deflection theory). Sizes match the part: free length 36.4, thickness 6, width 10 (probed).
- R21 fin_bending, 15 mm bend, root stress: SF 31.58 / required 2. Borderline because the tip deflection is 41% of length. Sizes match the part (probed).
- R22 hex_bore_printed, torque 0.15 N m: as briefed (engagement 72) SF 4.71 / 2, pass. SIZE MISMATCH: the built bore engages the shaft over 22 mm, not 72. A round 10 mm bore (feature `Bore relief`, plane at x 36, cut 50 mm reverse) removes the hex from x -14 to 36. Probes at (x, 4.9, 7.5): material at x -35, -30, -20, -15; none at x -13, -5, 0, 10, 20, 30, 35. Diagnostic rerun at engagement 22 mm: bore_bearing_pressure 0.639 MPa, SF 1.44 / 2, FAIL (corner shear SF 9.04, pass). Not written into the brief.

Other size checks: volume 15375 mm3 (R2 range 15000-17800); bbox 72 x 87.8 x 15 (R1 matches); R3 probe points all as stated; finger 1 x -35..-25 and finger 2 x 1..11 match.

Reviewer list: R22 (fail, size mismatch), R20 and R21 (borderline; the engine message "within 20% of the required 2" is wrong at SF 94 and 32, the status comes from the large-deflection warning).

Gaps: none in the brief.md Loads table (all three have requirements). Not a requirement: motor stall torque 3.2 N m through the TPU bore, which brief.md accepts as a risk (SF 0.2 by the brief's own figure). Not computed here.
