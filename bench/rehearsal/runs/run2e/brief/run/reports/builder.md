# Builder report: Finger rotor, shaft A (brief v3)

Status: pass (part stage, 10 of 10). Loops used this pass: 1 (engine loop counter now 12). Tokens used 335267 of 400000.

Part file: <scratch>/rehearsal/run2/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml
- Change from v2 build: finger_reach 43.9 -> 46.3 mm (brief v3 params). No other edit.
- Engine: volume 16714.3 mm3, bbox [-36, -46.3, 0] to [36, 46.3, 15] (72 x 92.6 x 15 mm), 1 body, 20 faces, mass 20.39 g at 1.22 g/cm3.
- Tightest: R7 bed contact 1856 mm2 (limit 1600); R2 volume 16714 mm3 (15000..17800); R8 min wall 2.92 mm (approximate upper bound; brief states 2.80 at the hex corners) vs 2.0 floor.

Requirements not met: none.
Assumptions left open by the brief: none new (hex flats face +-Z as in v2; fingers run from the axis and overlap the hub).
