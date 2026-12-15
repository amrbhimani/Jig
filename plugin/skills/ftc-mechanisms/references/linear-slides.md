# Linear slides

Vertical lifts and horizontal extensions: drawer-style slides, extrusion slides, linear-bearing rails, belt or string driven, rigged continuous or cascade. Slides fail on rigging (string off its pulley, slack on retract), on stiffness (racking, sag at full extension) and on the things that move with them (cables, the end effector hitting the frame at some point of the travel).

## Contents
1. Slide hardware
2. Rigging: continuous versus cascade, string versus belt
3. Sizing, with a worked example
4. Failure modes
5. Checks and helpers
6. Proven designs to look at

## 1. Slide hardware

gm0's linear-motion guide (https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/index.html) says reach over 18 in is necessary for nearly all games, over 24 in is preferred, and some games need 36 in or more; it recommends linear extension over arms for newer teams. Check the season's real reach from the brief (SKILL.md section 1).

| Hardware | Notes (source) |
|---|---|
| goBILDA Viper-Slide kits (belt-driven) | 60-tooth GT2 pulley, 2 mm GT2 belt, 120 mm of travel per motor revolution; recommended motor 5203 13.7:1 (435 rpm). 2-stage 336 mm kit (3210-0003-0002): 384 mm retracted, 874 mm extended, 490 mm travel (the page's description says 488). 4-stage 240 mm kit (3210-0004-0004): 288 → 984 mm, 696 mm travel (table says 698). 4-stage 336 mm kit (3210-0003-0004): 384 → 1360 mm, 976 mm travel (table says 979), stated about 1.2 s to extend at 13.7:1. Load rating and rigging style not stated. Pages: https://www.gobilda.com/2-stage-viper-slide-kit-belt-driven-336mm-slides/ , https://www.gobilda.com/4-stage-viper-slide-kit-belt-driven-240mm-slides/ , https://www.gobilda.com/4-stage-viper-slide-kit-belt-driven-336mm-slides/ |
| goBILDA single steel Viper-Slides | 240 mm length, 174 mm travel (2500-0010-0240); 336 mm length, 244 mm travel, 243 g (2500-0014-0336). https://www.gobilda.com/linear-slides |
| Drawer slides (MiSUMI SAR2/SAR3, steel cabinet slides) | gm0: mount paired slides facing each other to reduce sag, especially horizontally; MiSUMI rails 200/300/400 mm (SAR220/230/240, SAR320/330/340), M3 pattern compatible with REV 15 mm extrusion; steel balls wear aluminium rails and add play over time (https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/drawer-slides.html) |
| Extrusion slides (REV Linear Motion Kit, V-wheel on extrusion) | gm0: the REV 15 mm kit tends to bind and flex under load, needs cross-beams to keep alignment, light/medium loads only; newer teams should use kits made for FTC (https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/extrusion-slides.html). REV Linear Motion Kit v2 is REV-45-1507, UHMWPE cord with surgical-tubing return (https://docs.revrobotics.com/duo-build/linear-motion-kit) |
| Linear-bearing rails (MGN) | gm0 recommends only MGN7, MGN9 and MGN12, and says a pair of MGN12 is enough to lift a 40 lb (20 kg) robot (https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/linear-bearing-slides.html) |
| Lead screws | gm0: high force, compact, but "extremely slow" (https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/lead-screws.html) |

Overlap between stages at full extension: no vendor or gm0 figure was found. Measure each stage's engaged length at full extension in CAD (`extent` along the slide axis, section 5) and compare with the slide maker's own minimum if it publishes one; if not, report the overlap and say it is unrated.

## 2. Rigging

Source for this section unless marked: gm0 rigging page, https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/rigging.html

| | Continuous | Cascade |
|---|---|---|
| Strings | one extension string through every stage, plus a retraction string | one string per stage, for extension and for retraction |
| Order of motion | gm0: "the last stage always extends and retracts before the other stages" | all stages move at once; stage k moves k times as fast as stage 1 relative to the base |
| Final-stage speed | equals the spool line speed | N × spool line speed (N moving stages) |
| Force at the spool | the weight of what is moving (worst when stage 1 lifts everything above it) | weighted sum `Σ k × m_k (g + a_k)`: at least N times the top stage's load, plus each lower stage's share (section 3: 45.9 N against the payload's own 13.2 N) |
| Ratio | works with a relatively low ratio | gm0: adding stages raises the ratio needed: a 1-stage lift at 3:1 that gains 2 stages needs (2+1)/1 × 3 = 9:1 |
| Tensioning | separate extension and retraction strings are much easier to tension | every string must stay tensioned; tedious with many stages |

More from gm0's rigging page:
- Rig the extension string with the slide fully retracted and the retraction string with it fully extended. Clamp string under a bolt rather than tying it, so tension can be adjusted.
- Continuous: wind extension and retraction strings in opposite directions on two spools of the **same diameter** on one axis; size the spool so the string never overlaps itself when fully wound, because overlap changes the diameter, the speed and the tension.
- Retraction: free-floating retraction (last stage straight to the spool) only on purely vertical slides; slides that extend outside the frame need retraction rigged along the slides, kept parallel to them, or the stages bend. With cascade extension and continuous retraction, the cascade spool must be N times smaller than the retraction spool.
- gm0 does not recommend elastic (surgical tubing) retraction: it slows extension, its force varies with extension, and the spool can unwind.
- gm0 strongly recommends at least one spring tensioner per slide set, at the far end of the string run, because the string path's length changes as the slide extends.
- Changing gearbox ratio from G1 to G2 with the same result: new spool diameter = old × G1 / G2 (gm0's example: 2 in at 3.7:1 becomes about 1.48 in at 5:1).
- **Belt versus string:** belts never need re-tensioning, rarely stretch and run a 1:1 loop, but their pulleys are at least twice as thick and larger in diameter, so each stage gets thicker. String can overlap on a spool and desync.
- CTRL ALT FTC says the difference in gravity feedforward between continuous and cascade rigging is generally negligible (https://www.ctrlaltftc.com/feedforward-control).

## 3. Sizing

Method and motor data: `motors-and-servos.md` sections 5 and 6.

Force at the spool by virtual work (power in = power out), ignoring friction: with each stage k moving at speed v_k and acceleration a_k, `F_spool × v_spool = Σ m_k (g + a_k) v_k` for a vertical lift (drop the g for horizontal, add friction). Cascade: `v_k = k v_spool`, `a_k = k a_spool`, so `F_spool = Σ k m_k (g + k a_spool)`. Continuous: the moving group travels at the spool speed, so `F_spool = m_moving (g + a)`, worst when stage 1 moves and carries everything.

### Worked example: 3-stage vertical lift

Inputs (illustrative; replace with the CAD's checked masses): stages 1 and 2 0.15 kg each, stage 3 plus end effector and piece 0.75 kg; required travel 700 mm in 0.6 s.

Final stage, triangular profile: peak speed `2 × 0.70 / 0.6 = 2.33 m/s`, acceleration `4 × 0.70 / 0.6² = 7.78 m/s²`.

| | Cascade, N = 3 | Continuous (worst: stage 1 moving with everything) |
|---|---|---|
| Spool line speed, acceleration | 0.778 m/s, 2.59 m/s² | 2.33 m/s, 7.78 m/s² |
| Spool string travel | 233 mm | 700 mm |
| Peak force at the spool | `1×0.15×(9.81+2.59) + 2×0.15×(9.81+5.19) + 3×0.75×(9.81+7.78)` = 45.9 N | `1.05 × (9.81 + 7.78)` = 18.5 N |
| Holding force | `9.81 × (0.15 + 0.30 + 2.25)` = 26.5 N | `9.81 × 1.05` = 10.3 N |
| Peak mechanical power `F v` | 35.7 W | 43.1 W |

Both need more than one 5203's peak power (19-23 W at 12 V, `motors-and-servos.md` section 1), so **two motors**, or a slower move. Rigging trades force for speed; it does not change the power the move needs.

Choosing the spool for cascade with two 5203 5.2:1 (1,150 rpm, 120.4 rad/s free, 0.775 N·m stall each): for the peak to sit at 50% of free speed, `r = 0.778 / (0.5 × 120.4) = 12.9 mm`; take r = 13.0 mm.
- Speed: `0.778 / 0.013 = 59.8 rad/s`, 49.7% of free speed. Torque per motor at peak: `45.9 × 0.013 / 2 = 0.299 N·m` (39% of stall). The motor line allows `0.775 × (1 − 59.8 / 120.4) = 0.390 N·m` at that speed, 30% more than needed at 12 V.
- At 11 V (estimate of loaded voltage): free speed and stall both × 11/12, available ≈ 0.325 N·m against 0.299 needed: margin almost gone. Expect a slower move than 0.6 s on a sagging battery, or lower the acceleration, or add counterbalance.
- Holding: `26.5 × 0.013 / 2 = 0.172 N·m` per motor (22% of stall), about `0.25 + 0.22 × 8.95 = 2.2 A` per motor for as long as it holds. Bungee counter-springing, as on two of the robots in section 6, cuts this.

Cross-check against a vendor figure: the goBILDA 4-stage 336 mm Viper kit moves 976 mm at 120 mm per revolution, 8.13 revolutions; at 13.7:1 (435 rpm = 7.25 rev/s free) that is 1.12 s at free speed. goBILDA states about 1.2 s, consistent with running a little under free speed.

## 4. Failure modes

| Failure | Cause | Prevent it with (source) |
|---|---|---|
| String slips off a pulley | string not pulled straight into the pulley | align string paths; pulleys on the same side of the slide set (gm0 rigging; REV kit docs) |
| Speed and tension change with extension; slack appears | string overlapping on the spool; string path length changing with extension | spool wide enough for no overlap; spring tensioner (gm0 rigging) |
| Free-floating retraction tangles | retraction string unguided | only on purely vertical slides (gm0 rigging) |
| Stages bend or bind | retraction not parallel to the slides; extrusion slides without cross-beams; overtightened slider plates | rig parallel; cross-beams; snug, not overtightened, bolts (gm0; REV kit docs) |
| Sag at full horizontal extension | single slide, or slides not facing each other; too little overlap | paired slides facing each other (gm0 drawer slides); measure overlap |
| Wires catch on robots or game pieces, or pull out | cable run not designed for the travel | drag chain, coil cord or badge-holder retractor sized for the full travel; gm0 notes coil cords and badge retractors tangle more than drag chain |
| Two slides on one lift fight each other | two motors or two sides not synchronised | one spool shaft driving both sides, or matched rigging; check motor directions in code |
| End effector hits the frame or another mechanism at some point of the travel | only the end positions checked | `motion_sweep` along the travel (section 5) |

## 5. Checks and helpers

| Check | How |
|---|---|
| Travel limits defined: hard stops at both ends, joint limits in CAD match them | `joints_report()`; slider joints with no limits are findings |
| Clearance of every moving stage and everything on the carriage over the whole travel | `motion_sweep(moving, ('stages', [(stage1, dir, 1), (stage2, dir, 2), ...]), 0, travel)` for cascade; for continuous, sweep each stage in turn with the others at their real positions. Until it exists: a keep-out body extruded along the travel, then `interference` and `nearest` |
| Interference at retracted, extended and every named pose, including other mechanisms in their poses | `set_pose` + `interference`, pose matrix (SKILL.md 4.3) |
| Overlap between stages at full extension | `extent` of each stage along the slide axis at full extension; overlap = engaged length |
| String or belt path | every pulley in line with its run; spool width for no overlap at full wind; tensioner present |
| Size at start and at full extension | `envelope(poses=[retracted, extended])` against `ftc-rules` |
| Force, speed, motor count | section 3 calculation shown with inputs |
| Cable length over the travel | cable path length at both ends; drag chain or retractor present |
| Code | counts per mm (`motors-and-servos.md` section 7, spool circumference or belt pitch × teeth), soft limits inside the hard stops, home switch or current-based homing, gravity feedforward `PID + Kg` with Kg tuned until the slide holds (CTRL ALT FTC), both motors' directions |

## 6. Proven designs to look at

From roboftc.github.io (fetched 2026-12-15):

| Robot | Slides | Link |
|---|---|---|
| 11285 Patent Pending, Knock Out (2024-25) | two 5-stage MiSUMI SAR230 slides strung continuously, 2 goBILDA 1150 rpm motors, counter-sprung with bungee; 3-stage SAR230 intake extension | https://roboftc.github.io/robots/knockout.html (Onshape linked) |
| 30030 Exodus (2025 CAD competition) | dual 3-stage SAR230 continuous vertical lift on 2 goBILDA bare motors, bungee counter-sprung | https://roboftc.github.io/robots/exodus.html (Onshape linked) |
| 23511 Seattle Solvers, Riptide (2024-25) | 3-stage 16 in deposit slides and 3-stage 12 in intake slides each side | https://roboftc.github.io/robots/riptide.html (Onshape linked) |
| 20077 Indubitables, Eclipse and Horizon (2024-25) | SAR230/SAR220 slides driven by GT2 belt; intake slides moved by a two-bar linkage | https://roboftc.github.io/robots/horizon.html |
