# Physics stage: Finger rotor, shaft A

Stage status: review (0 fail, 2 borderline flagged, 1 pass, 0 unknown). Brief sha256 1a53eaf6...f757, brief version 1.

Checks (factor computed / required, governing check, status):
- R20 fin_bending, 5 mm bend: root_bending_stress 0.31 MPa vs 29.6 allowed, SF 94.7 / 2.0, governing root_bending_stress, borderline (engine flag: tip deflection 14% of length, beyond small-deflection theory).
- R21 fin_bending, 15 mm fold: root_bending_stress 0.94 MPa vs 29.6 allowed, SF 31.6 / 2.0, governing root_bending_stress, borderline (engine flag: tip deflection 41% of length, beyond small-deflection theory).
- R22 hex_bore_printed, 0.15 N m: bore_bearing_pressure 0.195 MPa vs 0.92 allowed, SF 4.71 / 2.0, governing bore_bearing_pressure, pass (corner shear SF 29.6).

Reviewer list (run/stage-physics.json to_reviewer): R20, R21.
Note for reviewer: both flags come from the large-deflection warning, not from the margin. The margins are far above factor 2, but the force numbers are rough (the brief says test the first fin). The engine message for R20 and R21 says "within 20% of the required 2", which is wrong for SF 94.7 and 31.6; treat it as an engine text bug.

Gaps: the Core Hex stall torque of 3.2 N m appears in brief.md (Risks) with a stated factor of 0.2, but has no load_* requirement in brief.json. Reported, not computed. The lowered intake pose is not a load and is not a physics check; brief.md already lists it as unknown.

Assumptions (first two, from the engine): small-deflection beam theory with fixed root and tip force normal to the fin; TPU modulus is the small-strain datasheet value (9.2 MPa). Bore: contact estimate, no published test for printed polygon bores; allowable 0.92 MPa is a Jig judgement.
