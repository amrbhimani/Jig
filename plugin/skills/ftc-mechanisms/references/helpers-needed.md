# Helpers the mechanism checks need

For the `ftc-cad` helper library (`fcad.py`). The mechanism checks in this skill need six things the library does not do yet. Each spec gives the signature, the behaviour, the failure rules and a test. Until a helper exists, the reference files give a fallback that uses only the current helpers; the fallback is slower or more conservative, never less safe.

House rules these specs assume (they match the existing helpers):
- Inputs and printed output in mm and degrees. Fusion's cm and radians stay inside the helper.
- Bodies chosen by regex on `label()` (occurrence path + body name), like `find_bodies`.
- `exclude` regex and `visible_only` behave as in `spin_clearance`. Hidden bodies are still on the robot, so mechanism checks default to `visible_only=False`.
- Every result prints how many bodies it checked. **A check that measured 0 bodies raises**, it never returns an empty pass (a part file was active instead of the assembly; see the active-document rule in `ftc-cad`).
- Measurements print to 0.01 mm.
- One heavy call stays under the Fusion MCP's call timeout (about 60 s, per `ftc-cad`'s `references/fusion-api-gotchas.md`): helpers that can run long take a `time_budget_s` and return where to resume.

Tolerances in the tests below (0.001 mm, 0.01 mm, 0.05 mm, 1e-6 cm) are acceptance choices for the helpers, not measured values.

| # | Helper | Needed for | Fallback today |
|---|---|---|---|
| 1 | `joints_report()` | every mechanism: find the joints, their limits, the ones with none | read joints by hand in a script |
| 2 | `set_pose()` / `restore_pose()` | checking any mechanism at both ends of travel | move occurrences by hand, restore by hand |
| 3 | `motion_sweep()` | exact clearance of arms, wrists, slides and linked stages through the whole range | keep-out envelope bodies + `interference` / `nearest` |
| 4 | `extent()` / `envelope()` | starting and extended size against the game manual | ray casts from outside; never `boundingBox` |
| 5 | `gravity_torque()` | arm and wrist sizing from the CAD's real mass | hand calculation from a weighed part |
| 6 | `belt_clearance2()` | fins or cleats on a belt between two **different** pulleys | `spin_clearance` on each pulley + `belt_clearance` with the larger tip radius |

---

## 1. `joints_report(pattern=None)`

**Read-only.** Lists every joint and as-built joint in the design (root and sub-components, through occurrence proxies), optionally filtered by regex on the joint name or the occurrences it connects.

For each joint print and return: name, type (revolute, slider, cylindrical, pin-slot, planar, ball, rigid), the two occurrences, the motion axis in root coordinates (point + direction, mm), the current value (degrees or mm), whether min and max limits are enabled and their values, and whether the joint is suppressed. Also list motion links (`design.rootComponent.motionLinks` or the equivalent collection), with their ratio.

End with two warnings:
- **No limits:** every revolute or slider joint without both limits. An arm joint with no limits cannot be checked for travel or starting size, and it hides whether the real robot has a hard stop.
- **Rigid-only mechanism:** a named moving part (matches `pattern`) joined only rigidly, so it cannot be driven at all.

**Test:** scratch document with a block on a revolute joint limited to −30°…+120° and a second block on a slider with no limits. Expect both joints listed with the right axis (to 0.01 mm) and values, and exactly one "no limits" warning, for the slider.

---

## 2. `set_pose(values)` and `restore_pose()`

`values` is a dict from joint name to value (deg or mm), for example `{'Arm pivot': 95, 'Slide stage 1': 240}`. Linked joints follow through their motion links.

Behaviour:
- **Changes the document, so it calls the write guard first** (only the team's work copy, never the team's own files), even though the change is undone.
- Before the first move, store every affected joint's current value (and, for transform mode below, every affected occurrence's `transform2`) in a module-level stack, so `restore_pose()` puts them back exactly.
- Joint mode: set `jointMotion.rotationValue` or `slideValue`, then `design.computeAll()` (or the lightest compute that updates the occurrences). Refuse a value outside the joint's enabled limits unless `allow_past_limits=True`, and say so.
- **Transform mode** for mechanisms with no joints: `set_pose_transform(occ_pattern, axis_pt_mm, axis_dir, angle_deg=None, slide_mm=None)` rotates or translates the matching occurrences (proxies from root) about one axis. Several calls stack (stage 2 moves with stage 1, then its own travel).
- Never saves. Print the pose set and the measured position of one reference point on each moved occurrence, so the caller can see it moved.
- `restore_pose()` pops the stack, restores values and transforms, recomputes, and checks they match the stored values to 1e-6 cm; raises if not. Callers wrap their checks in `try/finally: restore_pose()`.

**Test:** in a scratch document with a jointed arm and an un-jointed block: set the arm to 90°, translate the block 50 mm, measure a vertex of each, restore, measure again. Expect the vertices back at their first positions to within 0.001 mm and the document's joint values unchanged. Also check that a value past a limit is refused.

---

## 3. `motion_sweep(moving, motion, start, end, against=None, exclude=None, visible_only=False, step=None, need_mm=3.0, time_budget_s=45, resume=None)`

The exact-sweep check for anything that moves through a range: an arm through its angle range, a wrist through its rotation, a slide through its travel, a cascade with all stages linked. `spin_clearance` covers a full turn about one axis and `belt_clearance` covers belt fins; nothing yet covers a partial rotation or a translation.

Arguments:
- `moving`: regex for the bodies that move (the arm, its claw, the carriage and everything mounted on it).
- `motion`: one of
  - `('joint', 'Arm pivot')`: drive a joint; linked joints follow.
  - `('rotate', axis_pt_mm, axis_dir)`: rotate `moving` about an axis (transform mode).
  - `('slide', axis_dir)`: translate `moving` along a direction.
  - `('stages', [(pattern, axis_dir, ratio), ...])`: several groups translating together, each by `ratio` × the swept value (cascade: stage k moves k × the first stage's travel; continuous: each stage travels its own full range in turn, so sweep each stage separately).
- `start`, `end`: range in deg or mm.
- `against`: regex for the bodies to check against (default: every body not in `moving` and not excluded).
- `step`: sample spacing; default chosen from the error bound below so that one pass uses about 20 samples.
- `need_mm`: the clearance the design needs (3 mm minimum, 5 mm preferred; see SKILL.md).

**Method (sampled, with a proven bound, then refined).** At each sample, measure the exact minimum distance from every moving body to every candidate body with `measureManager.measureMinimumDistance` (bounding-box prefilter first, padded by the bound). Between two samples a point of the moving set cannot get closer to anything than the sampled distance minus:
- rotation by Δθ (radians) about an axis: `R_max × Δθ / 2`, where `R_max` is the largest distance from the axis to any point of the moving bodies (take it from `extent` about the axis, not from a bounding box). The bound comes from the chord: a point at radius R between two positions Δθ apart is at most `2R sin(Δθ/4) ≤ RΔθ/2` from the nearer one.
- translation by Δs: `Δs / 2`; for linked stages, use the largest `ratio × Δs / 2`.

So each interval has a guaranteed lower bound `min(d_i, d_i+1) − bound`. Refine (halve the interval) only where that lower bound is under `need_mm` and the sampled distances are not already a clash, until either a sample is under `need_mm` (a real violation, reported with its pose) or the lower bound clears `need_mm` everywhere. Clashes at a sample (distance 0) are confirmed with `analyzeInterference` on that pose and reported with the overlap volume.

**Output**, in the style of `spin_clearance`:
- header: moving bodies, range, samples taken, bodies checked, time;
- worst clearance per body pair, with the pose (deg or mm) where it happens and the point on each body;
- a line `PROVEN >= x mm over the whole range` or `VIOLATION at pose y: z mm between A and B`;
- the two end poses reported separately, because the checklist asks for both ends by name.

**Pose handling:** uses `set_pose` / `restore_pose` internally and always restores in `finally`, timeout included. With `time_budget_s` exceeded it restores the pose, prints the intervals left, and returns a `resume` token (the remaining intervals); calling again with `resume=` continues.

**Performance target:** an arm of 3 bodies against 60 nearby bodies over 180° in under 45 s, or resumable.

**Tests:**
1. **Analytic arm:** scratch document, the moving body a 10 mm diameter sphere whose centre is 195 mm from the pivot axis (on a thin bar from the pivot, both in `moving`), and a fixed 10 mm sphere centred 215 mm from the axis in the sweep plane at 37.3° (between default samples). Sweep 0-90°. Expected minimum 215 − 195 − 5 − 5 = 10.00 mm at 37.3°, reported within 0.05 mm. Also expect the coarse pass alone to read more than 10 mm there, which proves refinement ran.
2. **Thin edge:** replace the cube with a 0.5 mm thick plate edge-on to the sweep. Expect it found (the failure mode of ray-cast sweeps: one team's design log records rays 15° apart reading 7.9 mm where the exact distance was 3.9 mm).
3. **Slide:** a carriage translating 0-300 mm with a post placed 2 mm from its path at 173 mm. Expect a 2.00 mm violation at 173 mm.
4. **Cascade:** two stages with ratio 1 and 2; an obstacle that only stage 2 reaches past 120 mm of input travel. Expect the hit on stage 2 at the right input value.
5. **Restore:** after each test, joint values and transforms equal the starting ones (as in helper 2), including after a forced timeout (`time_budget_s=1`).
6. **Zero bodies:** run with an `against` pattern that matches nothing: expect an exception, not a pass.

---

## 4. `extent(bodies, direction, frame=None)` and `envelope(bodies=None, frame=None, poses=None)`

`extent` returns the exact maximum and minimum of `bodies` along a direction, and which body and point sets each. `envelope` returns the robot's size in the robot frame: length (forward), width (left-right) and height (up), each as max − min, with the body that sets each of the six faces.

Why it is needed: Fusion's `boundingBox` on a body or occurrence is axis-aligned in world coordinates and is loose around curved and rotated geometry. One team's design log records a loose box making a ramp read 3.3 in proud of the frame when it was flush. Starting-size checks need exact numbers.

Method: for each direction, make a large thin temporary box (`TemporaryBRepManager`) far outside the robot, normal to the direction, and take `measureMinimumDistance` from it to each body: `extent = plane position − minimum distance`. Six measurements per body, prefiltered by bounding box. Only the outermost candidates need the exact measure.

`frame`: robot origin and forward/up directions (mm). Default: the design's X, Y, Z, with a printed reminder to pass the robot frame if the robot is not modelled square to the origin.

`poses`: optional list of named `set_pose` dicts; `envelope` measures each and restores, giving the starting configuration and each extended pose in one table.

Print in mm and inches (game manuals state limits in inches), to 0.01. The limits themselves come from `ftc-rules`, not from this helper.

**Test:** scratch document, a 100 mm cylinder rotated 30° about Z and a box. Expect extents equal to the analytic values within 0.01 mm, where `boundingBox` reads larger. Then check a robot copy: the reported size must match a hand ray-cast measurement within 0.05 mm.

---

## 5. `gravity_torque(moving, pivot_pt_mm, pivot_axis, up=(0, 0, 1), masses=None, payload=None)`

Gravity moment of the moving bodies about a pivot, for sizing an arm or wrist motor or servo against the CAD's real geometry.

- Uses `body.physicalProperties` (mass, centre of mass) for each moving body.
- **Prints each body's material and mass, and warns on default or obviously wrong materials** ("Steel" on a printed part, or every body the same default material). Team CAD often leaves everything at the default material, which makes the mass, and so the torque, wrong by several times.
- `masses`: dict regex → grams, to override with weighed or vendor masses. `payload`: `(mass_g, point_mm)` for the game piece.
- Returns total mass, the CG's distance from the pivot axis, the current-pose torque, and the **worst-case** torque `m g r_cg` (CG horizontal from the pivot), in N·m and kg·cm, and the angle where it happens over the joint's limits if they are set.

**Test:** a 100 g point-like block (set density so its mass is exactly 100 g) 200 mm from a pivot: expect 0.196 N·m (0.1 kg × 9.81 m/s² × 0.2 m) at horizontal and 0 when vertical. Then a body left at default steel: expect the warning.

---

## 6. `belt_clearance2(p1_mm, r1_tip_mm, p2_mm, r2_tip_mm, axis_dir, half_width_mm, exclude=None, visible_only=False, need_mm=3.0)`

The existing `belt_clearance` assumes two equal pulleys, so the fin tips sweep a stadium. With unequal pulleys the tips sweep the convex hull of two circles of the two tip radii, joined by the outer tangent lines.

Method: build that hull as one temporary solid of the belt's width (two cylinders plus the tangent prism, unioned with `TemporaryBRepManager`), then measure exact minimum distance from it to each nearby body, and report "in the path" versus "beside it" by axial position exactly as `belt_clearance` does. A distance of 0 means overlap: confirm the volume with a temporary boolean.

**Test:** pulleys 100 mm apart with tip radii 30 and 50 mm, and a block placed 4 mm outside the upper tangent line at its midpoint. Expect 4.00 mm. With equal radii, expect the same answer as `belt_clearance` within 0.01 mm.

---

## Fallbacks until these exist

- **Partial rotation (arm, wrist):** run `spin_clearance` about the pivot with the arm's full tip radius. A full turn covers more than any partial sweep, so a pass is a pass. If it flags structure that the arm never reaches, model a **keep-out body** (below) for the real angle range instead.
- **Keep-out body:** in the work copy, in a component named `KEEP-OUT <mechanism>`, build a solid that contains the whole swept region: for an arm, revolve its side profile (or a profile that encloses it) through the real angle range; for a slide, extrude the carriage's profile along its travel. Then `interference('KEEP-OUT|<structure regex>')` and `nearest('KEEP-OUT ...', within_mm=10, visible_only=False)`. Delete it or suppress it afterwards, and say that it was there.
- **Both ends of travel:** move the joint by hand in a script (`jointMotion.rotationValue`), run `interference`, put it back, and print the value before and after so the restore is visible.
- **Envelope:** cast rays inward from outside the robot along each axis (as the team did for the channel width) at several heights; never use bounding boxes.
