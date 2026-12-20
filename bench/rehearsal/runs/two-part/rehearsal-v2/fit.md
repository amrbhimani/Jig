# Fit report: sensor-bracket, sensor-plate

Stage 2 (fit): PASS, 6 pass, 0 fail, 0 unknown, 0 borderline, 0 accepted.
Part stage re-run first: 9 of 9 pass, all reused from cache (0 rerun), so the files are the ones stage 1 passed.

Tightest clearance (R11, Lift travel 0-300 mm, 8 poses, nearby joints included): the engine states "at least 5.0 mm" (search reach 50 mm; limit 3.0 mm). The nearest part found is the Sensor plate vs 1121-0003-0096 Low-Side U-Channel (3 Hole, 96mm), 27.00 mm at the saved pose (Lift 0), points (125, 14, 101.8) and (98, 14, 101.8). No findings, no nearby joints listed.
Note: the 27.00 mm is the nearest part found; the 5.0 mm is the engine's floor for everything else, not a measured part pair.

Failures: none.
R9 (bracket to rail): 4 M4 holes, offset 0.0 mm (limit 0.2), angle 0.0 deg (limit 1.0), 4.4 mm holes on the rail's 4.0 mm grid holes H169, H183, H168, H182.
IF1 (plate to bracket tab): M1 and M2 offset 0.0 mm, angle 0.0 deg, diameter 3.4 mm in both parts (want 3.4).
R10 tool access: B1-B4 clear 30.0 mm of 30; P1, P2 clear 20.0 mm of 20 (nothing blocking; zero margin, as designed).

Style: one difference per part, fasteners M3 vs the robot's M4 (bracket 2 holes, plate 2 holes), covered by style_accepted "fasteners". Min wall 4.0 mm (bracket), 3.0 mm (plate), floor 2.0 mm. Bracket's 4 M4 holes sit on the 8 mm mount grid. The plate's M3 holes are off that grid by nature (accepted).

Unknowns: none.

Pictures: the bracket sits on the rail top with its tab on the -x edge and the plate behind the tab on the outer face; nothing floats or is missing. The close-up shows the 27.00 mm gap to the low-side channel, matching the number. Not checked by numbers: the plate has no hole to the sensor beyond M1/M2 (not in this brief).
