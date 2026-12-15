# Intakes

Getting game pieces off the floor (or a wall, or a stack) and under control. Active intakes (spinning rollers, wheels, tubing, flaps) and claws (grippers that close on one piece). Intakes fail on the mouth (pieces stall, two pieces wedge, the intake rides up on a piece), on durability (they stick out and get hit), and on the poses they share with the rest of the robot.

## Contents
1. Choosing active or claw
2. Active intake layouts
3. Sizing, with worked examples
4. Failure modes
5. Checks and helpers
6. Proven designs to look at

## 1. Choosing active or claw

gm0 (https://gm0.org/en/latest/docs/common-mechanisms/design-tradeoffs.html): active intakes (continuous rotation) should be prioritised over passive intakes and grippers. gm0 on claws (https://gm0.org/en/latest/docs/common-mechanisms/passive-intake-claw.html): claws use only servos, suit large, unwieldy or oddly shaped pieces that active intakes cannot control, and usually both collect and score because handing the piece on is hard; they are slower than intakes and more exposed to defence.

| Choose an active intake when | Choose a claw when |
|---|---|
| pieces are small or round, many are collected, orientation does not matter | one piece at a time, its orientation matters, or it is placed precisely |
| the robot drives over pieces ("touch it, own it") | the piece has a grip feature or an awkward shape |
| a transfer or indexer takes the piece on | the same gripper scores it (often on an arm and wrist: `arms-and-wrists.md`) |

## 2. Active intake layouts

From gm0's intake pages (https://gm0.org/en/latest/docs/common-mechanisms/active-intake/types-of-intakes.html and .../principles-of-an-intake.html):

| Type | Behaviour and notes |
|---|---|
| Compliant wheels | forgive variation in piece angle and intake angle; can be fixed or spring-loaded (spring-loaded "guarantees that the intake wheel will always be in contact"); lower durometer for more grip; best on flat-faced pieces, weak on balls; slower and higher torque than tubing |
| Surgical tubing | gm0: run at 800-1000+ rpm, or polyurethane tubing at 100-250 rpm inserted in the surgical tubing; handles several and odd-shaped pieces but can over-collect; tubing diameter and length change behaviour |
| Rubber-band roller | bands between sprockets or wheels form a bendable roller; good with balls, poor with cubes |
| Printed TPU flaps or stars | low-rpm flaps; gm0 recommends them only for teams experienced with printing |
| Horizontal versus vertical rollers | horizontal: wider, several pieces, smaller pieces; vertical: one piece at a time, more control, large pieces |

Other gm0 principles: an intake that sticks out past the frame must either survive hits (very robust) or be flexible and spring back; it should collect a consistent number of pieces each time; its speed must match where the pieces go next (too fast ejects, too slow jams); funnel pieces along the same path each time; use clear material where the driver must see the piece; route pieces from collection to deposit along the shortest path, ideally one or two straight lines.

Common additions on competitive robots (section 6): intake on a horizontal slide for reach; a pivot that raises the intake to stow it inside the starting size; one-way flaps; a colour or distance sensor at the mouth.

## 3. Sizing

### Roller surface speed against drive speed

Surface speed `v_s = π D n / 60` (D in m, n in rpm). Treat a round piece as rolling without slip between the tile and a roller touching it roughly opposite the tile (an approximation; the contact angle below says how far from opposite). Its centre moves at the average of the two surface speeds. With the robot approaching at v_d and the roller's contact surface moving inward at v_s relative to the robot:
- relative to the robot the piece moves inward at `(v_d + v_s) / 2`;
- relative to the field it moves at `(v_s − v_d) / 2` toward the robot, so with `v_s < v_d` the robot plows the piece ahead of it along the floor while it enters;
- once the robot stops, the piece moves in at only `v_s / 2`.
The team research this project grew from used `v_s ≥ 2-3 × v_d` as a design target; treat that as a starting point to test, not a law.

**Example.** A 72 mm wheel at 1,150 rpm (5203 5.2:1): `v_s = π × 0.072 × 1150 / 60 = 4.34 m/s`. Robot approach at the goBILDA Strafer V7's stated free speed, 5.57 ft/s = 1.70 m/s (which `π × 0.104 × 312 / 60` reproduces). Ratio 2.55; the piece enters at `(1.70 + 4.34) / 2 = 3.02 m/s` relative to the robot. The same wheel on a 435 rpm motor gives 1.64 m/s, slower than the robot: pieces still enter relative to the robot, but each one is shoved forward along the floor before the robot overtakes it, and once the robot stops a piece moves in at only 0.82 m/s.

### Roller height and contact angle

For a roller of radius R at axle height h touching a piece of radius r resting on the floor, with local compression δ, the contact normal is at angle φ above horizontal:
`sin φ = (h − r) / (r + R − δ)`.
φ > 0 means the roller presses the piece down and in rather than pushing it along. Example inputs R = 36 mm, r = 45 mm, h = 75 mm, δ = 5 mm give `asin(30 / 76) = 23.2°`. With several piece sizes, compute φ for each: a roller height that grips the small piece may only push the large one. A floating or sprung intake (the whole roller bar pivots) handles a size range; check the float's travel covers the largest piece.

### Compression

Compression is the overlap between the roller's free radius and the piece. It is set by prototype, not by formula: build a test with two or three spacings and measure pull-in. Record the chosen value with "measured on prototype, <date>" as its source.

### Claw grip

See `arms-and-wrists.md` section 2, "claw grip": `N = m (g + a) / (2 μ) × SF` per pad, then servo torque from the finger geometry.

### Motor

Intake rollers spin continuously at a modest torque: the motor's free speed sets the surface speed (above), and stall current matters when a piece jams. Check the jam case: if the intake can stall, the code should detect it (current or speed) and reverse.

## 4. Failure modes

| Failure | Cause | Prevent it with |
|---|---|---|
| Roller or star sweeps into the floor tiles or the frame | full-turn sweep never checked against the tile plane and structure | `spin_clearance` per shaft, with the tile plane as a body |
| Intake clashes with the transfer or another mechanism in its lowered pose | checked with the intake parked raised | pose matrix (SKILL.md 4.3) with the intake at its real operating pose |
| Pieces are shoved ahead along the floor before entering, or stall once the robot stops | surface speed under drive speed; contact angle ≤ 0 (roller pushes instead of pressing down and in) | section 3 |
| Two pieces wedge at the throat | throat wider than one piece but too narrow for two | throat width from the piece size range; funnel walls steep to the travel; one powered stage at the throat |
| Intake rides up on a large piece | rigid roller set for the small piece | floating or sprung intake; softer roller |
| Tubing or bands come off and tangle | unretained tubing | retain both ends; shroud; spares (gm0 notes intakes break easily at high rpm) |
| Intake breaks on contact | sticks out past the frame and is rigid | robust or flexible design (gm0); a stiff front bar ahead of the roller |
| Over-collection beyond a possession limit | intake keeps running | physical capacity limit, sensor at the mouth, code stops or reverses (check the limit in `ftc-rules`) |
| Robot starts oversize | intake's start pose not defined inside the starting size | pivot or retract to a defined start pose; `envelope` at it |

## 5. Checks and helpers

| Check | How |
|---|---|
| Every roller, wheel, star and flap, full turn, against structure and the tile plane | `spin_clearance(axis_pt, axis_dir, tip_radius, half_len, visible_only=False)` per shaft; clip partial walls to the roller's span; report "beside it" separately |
| Intake pivot or slide through its range | `motion_sweep` (spec in `helpers-needed.md`); fallback `spin_clearance` about the pivot or a keep-out body |
| Lowered, raised and stowed poses against the rest of the robot, and against the transfer and other mechanisms in their poses | `set_pose` + `interference` (pose matrix) |
| Piece path | where each piece starts and stops at every mechanism it meets (gates, sensors, the transfer), for each piece size |
| Start and extended size | `envelope(poses=[stowed, deployed])` against `ftc-rules` |
| Surface speed, contact angle, claw grip | section 3 calculations with stated inputs |
| Code | roller speed and direction, jam detection and reverse, sensor positions in each pose, the pivot's servo positions, the stowed pose the code starts in |

## 6. Proven designs to look at

From roboftc.github.io (fetched 2026-12-15):

| Robot | Intake | Link |
|---|---|---|
| 23511 Seattle Solvers, Riptide (2024-25) | active roller intake on a bare motor with one-way flaps and a REV colour sensor, on 3-stage intake slides; replaced an earlier virtual four-bar plus claw | https://roboftc.github.io/robots/riptide.html (Onshape linked) |
| 11285 Patent Pending, Knock Out (2024-25) | active intake on a 3-stage SAR230 extension, pivot on 2 Axon Max servos, goBILDA 1620 rpm roller motor | https://roboftc.github.io/robots/knockout.html (Onshape linked) |
| 16010 Astra Machina, Explorer (2025-26) | compliant-wheel intake on a 435 rpm Yellow Jacket with a 14T:10T stage | https://roboftc.github.io/robots/explorer.html |
| 30030 Exodus (2025 CAD competition) | TPU star sweepers | https://roboftc.github.io/robots/exodus.html (Onshape linked) |
| 23511 Seattle Solvers, Cypher (2025-26) | static roller intake on 2 geared-down 6000 rpm motors | https://roboftc.github.io/robots/cypher.html (Onshape linked) |
