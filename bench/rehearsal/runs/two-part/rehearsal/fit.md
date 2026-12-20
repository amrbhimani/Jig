# Fit report: sensor-bracket, sensor-plate

- Part check: pass (11 pass, all 11 reused from cache, none rerun), so the files are the ones stage 1 passed.
- Fit stage (engine): pass. 6 pass, 0 fail, 0 unknown, 0 borderline, 0 accepted.
- Tightest clearance: R11 (Lift travel, 8 poses, 0-300 mm in 50 mm steps, nearby joints: none). The engine reports clearance of at least 5.0 mm against the 3.0 mm floor. It names no closest part or pose ("closest": null, no findings). So 5.0 mm is a lower bound, not a measured gap.
- R9 (bracket to rail, 4 M4 holes): largest hole offset 0.0 mm, limit 0.2 mm.
- IF1 (plate to bracket, M1 and M2 at robot (128, -8, 100) and (128, 8, 100)): largest hole offset 0.0 mm, limit 0.2 mm.
- R10 tool access (B1-B4 ball driver 30 mm, P1-P2 stubby key 20 mm): pass.
- Failures: none.
- Style: both parts differ only in fasteners (M3 holes, 2 on each part; the robot uses M4). style_accepted "fasteners" covers it. The bracket's 4 M4 holes are on the mount grid; the plate has none (it is not bolted to the rail). Minimum wall: 4.0 mm on the bracket, 3.0 mm on the plate, both above the 2.0 mm floor.
- Unknowns: none marked by the engine.
- Pictures: in placed-in-place.png the bracket sits on the rail top with its tab on the -x edge and the plate on the tab's outer face, nothing floating or missing. closeup-margin.png shows R18 (safety factor 27.20, needs 2), not the R11 clearance, so no picture shows the tightest clearance. I rely on the number only.
