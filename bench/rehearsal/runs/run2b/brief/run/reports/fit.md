# Fit stage: FAIL (9 pass, 1 fail, 0 unknown, 0 borderline)

Part stage reconfirmed first: all 10 part checks reused from cache (R1 to R10), so the part file is unchanged since stage 1.

Failures (fix the first one first):
1. style:finger-rotor-a: wall 2.50 mm, limit 3.50 mm (thinnest printed wall on the robot; median 13.50 mm). Source: the `Counterbore` feature in finger-rotor-a.yaml, a round 10 mm bore 50 mm deep from the +x hub end (x -14 to 36). It leaves 7.5 - 5.0 = 2.5 mm to the hub faces. The brief does not ask for this feature anywhere: brief.md says "Hex bore 8.15 mm across flats along the whole axis". The feature also cuts hex engagement from 72 mm to 22 mm. R22 (physics) takes engagement_mm 72 from the brief, so the physics stage will not see this. Fix: delete the Counterbore feature. Do not add it to style.accepted. Volume 15375 mm3 matches a 50 mm counterbore exactly (the brief gives 16430 without it).

Keep-outs R11 to R19: overlap 0.000 mm3 each, Shaft A turn (Transfer A) through 73 poses. The engine gives overlap only, no distances. Tightest margins, worked out by me from the geometry (not engine numbers):
- swept radius 44.54 mm, so the top of the sweep is at z 114.54: 5.46 mm under the deck underside (0.46 mm outside the R11 box).
- finger 2 face at x 1 to shaft C's whip at x -2.825: 3.825 mm (0.825 mm outside the R15 box). This is above the 3 mm floor and below the 5 mm preferred, a risk the user accepted.
Style: material TPU is covered by style.accepted. The wall above is the only other difference.
Unknown: the engine marked nothing unknown. The intake's lowered pose is not modelled (Intake Pivot range 0 to 0), so clearance to it is unknown, as the brief already says. The general clearance check is off because Whip Hub:1 and its whips are still in the snapshot.
Pictures: the rotor sits on shaft A between the two transfer side plates, its axis through the bearing bores, fingers along +y and -y at rest. Nothing is floating or missing. The drawing shows the 10 mm round bore (H1 dia 10.0) at the +x end and the counterbore dashed over about 50 mm, with hex only on the last 22 mm at -x. No close-up picture was drawn, because keep-out checks give no closest pair.
