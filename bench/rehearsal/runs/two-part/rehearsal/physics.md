# Physics report: sensor-mount (stage 3)

Stage status: PASS (1 check, 1 pass, 0 fail, 0 unknown, 0 borderline)

- R18 (sensor-bracket, load_bolt_bearing: 30 N sideways on one M4 hole, SF 2): bearing stress 1.875 MPa, factor 27.2 computed / 2.0 required, governing check bearing_stress, status pass. Sizes match the part: hole H3 at (-8, -8, 2) with diameter 4.4 mm; base thickness 4.0 mm (inside at z 3.9, outside at z 4.1, probed at x -10, 0 and 15). The calc's bolt diameter 4.0 comes from the brief, as the brief gives it.
- First assumptions: measured on the built part (hole 4.40, thickness 4.00); loaded in the plane of the layers.
- Caveat for the reviewer (not a fail): the limit is the PETG tensile allowable as a stand-in, since no printed-plastic bearing test was found; margin is 12.6x, so it does not change the result.

Reviewer list (to_reviewer): none.

Gaps: none. Every load in brief.md (30 N knock on the M4 base hole, SF 2) has a requirement (R18). The sensor's 100 g mass is not a load requirement in brief.json or brief.md; I did not compute it.

Stage JSON: /private/tmp/claude-501/s/070196696289/scratchpad/np/team/jig/briefs/sensor-mount/run/stage-physics.json
