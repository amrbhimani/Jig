# Review: Finger rotor, shaft A

**Verdict: does not work as built. The concept as briefed works with risk.** The built part is not the briefed part: a feature the brief never asked for (`Bore relief`, 10 mm round, 50 mm deep from the +x end) removes the hex from x -14 to 36.

**R22 (hex bore, FAIL confirmed).** I re-probed the built shape at (x, 4.9, 7.5): material at x -30 and -15, none at x -13, 0, 30. The hex grips 22 mm, not 72. Rerun of `hex_bore_printed` at 22 mm: 0.639 MPa against 0.92, factor 1.44 against the required 2 (72 mm gives 4.71; 31 mm is the shortest that passes, 2.03). The engine's pass is the right sum on the wrong length: it takes `engagement_mm` from the brief and never measures it (`measured` is empty), and R3 probes the bore wall only at x 0 with y 5.5, which a 5 mm radius relief also satisfies. The 0.15 N m load is believable for the fingers' own push. Not covered by the number: the 0.92 MPa limit is a judgement, the 8.15 mm fit is untested in TPU (a loose bore digs in at the corners), and finger 2 (x 1 to 11) now sits on a 2.5 mm wall tube 15 mm from the nearest hex, so its push winds the hub up in torsion (my estimate, about 4 degrees at 1.5 N; not computed by the engine).

**R20 (5 mm bend, borderline).** Factor 94.7 on root stress; sizes match the part. The borderline status comes from the large-deflection warning (bend is 14% of length), not the margin: the message "within 20% of the required 2" is wrong and should be fixed in the engine. Root strength is not the question. The open question is whether 0.52 N moves a stopped ball: ball mass and friction are estimates in the brief, and the force is rough.

**R21 (15 mm bend, borderline).** Factor 31.6 on root stress, same warning (41% of length, so 1.5 N is rough). Root strain is 10.2%, right at the brief's own 10% judgement: a finger left folded by a jammed ball may take a set, which the stress check does not cover. This load also sets R22's torque, so R22's factor is no better known than this force.

**Recommendations (smallest changes).**
1. Brief: add four R3 points, "inside", at (-30, 4.9, 7.5), (6, 4.9, 7.5), (20, 4.9, 7.5), (30, 4.9, 7.5), text "hex along the whole hub, no relief". Builder then deletes `Bore relief`. Effect: R22 1.44 to 4.71; volume 15375 to about 16425 mm3 (matches S8's 16430, inside R2); finger 2 is back on the hex.
2. No change to R20 or R21 sizes. Leave the stall-torque risk as accepted.
3. Tests on the robot with the first print: (a) slide the rotor on the real shaft by hand and check for rotational play (TPU fit); (b) put a stopped ball mid-transfer and see if one finger pass moves it; (c) hold a finger folded 15 mm for a minute and check it springs back straight; (d) after 20 cycles look for whitening at the roots and rounding in the bore.

Note: Glob was unavailable, so I listed the run folder once with `find`. I did not open `builder.md`.
