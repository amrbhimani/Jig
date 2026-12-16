# Physics stage: Finger rotor, shaft A (brief v1)

Stage status: review (1 pass, 2 borderline, 0 fail, 0 unknown). Run: `check brief.json --stage physics --parts parts --snapshot team/robots/test-robot/snapshot --run-dir run`, loop 8.

| id | check | factor computed / required | governing check | status |
|---|---|---|---|---|
| R20 | fin_bending, 5 mm bend | 94.7 / 2 (root stress 0.31 of 29.6 MPa) | root_bending_stress | borderline (engine: tip deflection 14% of length, beyond small-deflection theory) |
| R21 | fin_bending, 15 mm fold | 31.6 / 2 (root stress 0.94 of 29.6 MPa) | root_bending_stress | borderline (engine: tip deflection 41% of length, beyond small-deflection theory) |
| R22 | hex_bore_printed, 0.15 N m | 4.71 / 2 (bore bearing pressure 0.195 of 0.92 MPa); corner shear 29.6 / 2 | bore_bearing_pressure | pass |

Assumptions (from the engine): small-deflection cantilever, root fixed, tip force normal to the fin, TPU modulus is the small-strain value (R20, R21). Printed polygon bore has no published model or test: contact estimate, allowables given by the caller (R22).

Reviewer list (`to_reviewer`): R20, R21. Both margins are far above the required 2; the flag comes from the large-deflection warning on the force, so the fin needs a test.

Gaps: none against the brief.md Loads table (all three loads have requirements). Not computed: motor stall torque 3.2 N m through the TPU hex bore (factor 0.2). brief.md records it as a risk the user accepted; no load requirement exists for it in brief.json. Reviewer to confirm that acceptance still stands.

No inputs were changed. builder.md was not opened.
