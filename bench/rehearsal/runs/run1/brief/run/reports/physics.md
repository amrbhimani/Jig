# Physics stage: Transfer paddle rotor

Stage status: review (0 pass, 0 fail, 0 unknown, 1 borderline). Run: `jig check --stage physics`, brief v3, sha256 e333d995... Run folder: <run>/team/jig/briefs/paddle-rotor/run

| id | check | factor computed / required | governing check | status |
|---|---|---|---|---|
| R15 | fin_bending, paddle-rotor, TPU 95A, 22 x 3 x 72 mm, 3 mm deflection | 115.35 / 2.0 | root_bending_stress: 0.26 MPa vs 29.6 MPa allowed | borderline |

R15 notes:
- Tip force 1.26 N; modulus 9.2 MPa (datasheet small-strain value). Hand re-check of the formula with these inputs gives the same stress (3 E t d / (2 L^2)).
- The margin is far above the required factor of 2. The status is borderline because of the engine warning: tip deflection is 14% of the length, beyond small-deflection theory (a Jig judgement, not a sourced limit). The force is rough; the fin needs a test.
- The engine message says "within 20% of the required 2", which does not match 115.35. The status follows the deflection warning, not the factor. Flagging the wording for the reviewer. No input was changed.

Assumptions (R15): small-deflection beam theory, root fully fixed, force at the tip normal to the fin; TPU stiffness is not linear, so the small-strain modulus is used. The 3 mm bend that sets the load is an estimate (S5), not a measurement.

Reviewer list (to_reviewer): R15.

Gaps (reported, not computed):
1. Motor load in brief.md (Loads): two paddles loaded, doubled, 0.3 N m, 9% of the Core Hex 3.2 N m stall. No load_* requirement in brief.json.
2. TPU hex bore strength: stated unknown in brief.md; no requirement and no engine calculation (no TPU data for the hex bore calc). Hand twist test on the first print is the only check.
