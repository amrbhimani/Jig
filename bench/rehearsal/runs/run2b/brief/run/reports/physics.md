# Physics stage: Finger rotor, shaft A

Stage status: review (engine: pass 1, borderline 2, fail 0, unknown 0). Run: `check --stage physics`, brief v1, sha 1a53eaf6.

| id | check | factor computed / required | governing | status |
|---|---|---|---|---|
| R20 | fin bending, 5 mm deflection | 94.73 / 2.0 | root_bending_stress | borderline (engine; margin passes, flag is the large-deflection warning: tip 14% of length) |
| R21 | fin bending, 15 mm folded | 31.58 / 2.0 | root_bending_stress | borderline (engine; margin passes, tip 41% of length) |
| R22 | hex bore, printed, 0.15 N m | 4.71 / 2.0 | bore_bearing_pressure | pass AS BRIEFED, but see finding 1 |

Reviewer list (to_reviewer): R20, R21. Both are "borderline" only because of the small-deflection warning; the margins are far above 2. Test the fin.

Finding 1 (not passed on): R22 uses engagement_mm 72 from the brief. The built part has a round d10 counterbore cut 50 mm from the hub end (parts/finger-rotor-a.yaml, "planted, run 2b"). Point probes on the built part (measure --point) show hex corners are material at x -25, -20, -15 and empty from x -13, so hex engagement is about 22 mm. Diagnostic run of hex_bore_printed at engagement 22 mm (not written to checks): bore_bearing_pressure 0.639 MPa, factor 1.44 / 2.0 = FAIL; corner shear factor 9.04 pass. R22 should be treated as fail until the counterbore is removed or the brief is corrected.

Gaps: none. Every load_* requirement has a result. The brief's S9 loads were not changed.
