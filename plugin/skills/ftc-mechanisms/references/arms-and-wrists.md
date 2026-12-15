# Arms and wrists

A rotating joint that carries a load: a single-pivot arm, a four-bar or virtual four-bar, a wrist that sets the end effector's angle, and the claw at the end. Arms fail on holding torque, on backlash at the tip, and on collisions partway through their swing.

## Contents
1. Common layouts
2. Sizing, with worked examples (arm, wrist, claw)
3. Counterbalance
4. Servo or motor
5. Failure modes
6. Checks and helpers
7. Proven designs to look at

## 1. Common layouts

| Layout | What it does | Notes (source) |
|---|---|---|
| Single-jointed arm | end effector moves on an arc; its angle changes with the arm unless a wrist corrects it | gm0 says single-jointed arms are limited to about 16 in of reach, short of the reach most games want; drive the arm through a gear, chain or belt rather than directly on the motor shaft, for a larger reduction and to keep load off the gearbox; a suddenly stopped arm can break a motor's gearbox or tip the robot (https://gm0.org/en/latest/docs/common-mechanisms/arms.html) |
| Four-bar | parallel links keep the end bar at a fixed angle | gm0: the parallel bars restrict a four-bar to under 180° of travel (under 90° either way); speed and force vary with angle, greatest when the bars are perpendicular (https://gm0.org/en/latest/docs/common-mechanisms/linkages.html) |
| Virtual four-bar | a chain or belt between a fixed sprocket/pulley at the base and one at the end keeps the end effector's angle | gm0: can travel more than 180° and takes less space than a real four-bar (same page) |
| Double-reverse four-bar | straight-line lift with a fixed end-effector angle | gm0: large space needs, both sides must be driven equally, not widely used in FTC (same page) |
| Arm on a slide | slide gives reach, a short arm or wrist sets the angle at the end | common on recent competitive robots (section 7) |
| Wrist | one servo pitches (or rolls) the end effector | size like a short arm (section 2) |
| Differential wrist | two servos drive a bevel or belt differential: moving together gives pitch, moving opposite gives roll | each servo carries part of both motions, so pitch range and roll range share each servo's travel; check both extremes together |
| Multi-axis arm | several powered joints in series | gm0 highly discourages these for inexperienced teams: accuracy, backlash and packaging problems with little benefit over slides (arms page) |

gm0 also recommends linear extension over arms for newer teams (https://gm0.org/en/latest/docs/common-mechanisms/linear-motion-guide/index.html).

## 2. Sizing

Method and motor data: `motors-and-servos.md` sections 5 and 6. Masses in the examples are **illustrative inputs**; replace them with weighed parts or the CAD's mass after checking its materials.

### Gravity torque

`τ_g(θ) = g × (Σ m_i r_i) × cos θ`, where r_i is each mass's CG distance from the pivot and θ is the arm's angle from horizontal. The worst case is horizontal: `τ_max = g Σ m_i r_i`. For a four-bar, the end effector's mass acts at the coupler's position, and the drive torque also depends on the link angles; compute it at several poses or from the CAD's joint drive.

### Worked example: arm

Inputs: arm with claw and wrist 0.40 kg, CG 0.18 m from the pivot; game piece 0.10 kg at 0.32 m.

`τ_max = 9.81 × (0.40 × 0.18 + 0.10 × 0.32) = 9.81 × 0.104 = 1.020 N·m`

| Option | Stall torque at output | τ_max / stall | Verdict against the defaults (30% motor, 40% servo) |
|---|---|---|---|
| 5203 50.9:1 (68.4 kg·cm) | 6.708 N·m | 15% | passes; holding current ≈ 0.25 + 0.15 × 8.95 = 1.6 A; free speed 117 rpm, about 99 rpm available while lifting this load (117 × (1 − 0.15)) |
| 5203 19.2:1 (24.3 kg·cm) + 3:1 belt, η = 0.95 (estimate) | 2.383 × 3 × 0.95 = 6.79 N·m | 15% | passes; same torque, external reduction keeps load off the gearbox (gm0 arms page) |
| 5203 26.9:1 (38.0 kg·cm) direct | 3.727 N·m | 27% | just inside 30%; no room for a heavier piece |
| Axon MAX MK2 at 4.8 V (28 kg·cm), stand-in for a 5 V hub port | 2.746 N·m | 37% | inside 40%, but its 3,600 mA stall exceeds a hub servo pair's 2 A: needs a servo power module |
| goBILDA 2000 Torque at 4.8 V (17.2 kg·cm) | 1.687 N·m | 60% | fails; add a reduction or counterbalance |

### Backlash at the tip

Tip error = L × Δθ (Δθ in radians). One degree of play at 0.30 m is 0.30 × π/180 = 5.24 mm; at 0.45 m, 7.85 mm. Compare with the scoring window (opening minus piece, from the game manual). If the play is a large share of the window: shorten the arm, preload it (gravity, a spring, approaching the target from one side), move the reduction nearer the joint (a belt or chain stage at the joint rather than all the reduction in the gearbox), or use a wrist with a locating feature.

### Worked example: wrist

Inputs: claw 0.12 kg plus piece 0.10 kg, combined CG 0.06 m from the wrist axis.
`τ = 9.81 × 0.22 × 0.06 = 0.129 N·m`. goBILDA 2000 Speed at 4.8 V: 0.775 N·m stall, so 17%: passes. Check the worst pose of the **wrist relative to gravity**, which is not the same as the wrist's own angle: it depends on the arm angle too. Sweep the combination.

### Worked example: claw grip

For two pads squeezing a piece, each with friction coefficient μ (measure it: tilt test, μ = tan of the slip angle), the normal force per pad to hold a piece of mass m under acceleration a is `N = m (g + a) / (2 μ) × SF`.
Inputs: m = 0.10 kg, a = 5.0 m/s² (an input: take the drivetrain's acceleration limit from the code), μ = 0.5 (estimate until measured), SF = 2. `N = 0.10 × 14.81 / 1.0 × 2 = 2.96 N`. With the pad 0.05 m from the servo axis (example input) on a direct-drive finger, that finger's servo needs `2.96 × 0.05 = 0.148 N·m`; this is per servo when one finger closes against a fixed pad or each finger has its own servo. One servo driving both fingers directly (for example through meshed gears) needs `2 × 0.148 = 0.296 N·m`. A linkage changes this by its mechanical advantage at the closed position; compute that from the CAD's link geometry at the gripping pose.

Size the claw opening from the piece's largest size in any orientation it can arrive in, plus the positioning error of whatever brings it there.

## 3. Counterbalance

Holding torque that a spring carries is torque the motor does not have to.

- **Ideal spring balance:** a zero-free-length spring from a point a above the pivot to a point b along the arm balances a mass m with CG at r **at every angle** when `k a b = m g r`. Example with the arm above (m g r summed = 1.020 N·m) and example inputs a = 0.05 m, b = 0.10 m: `k = 1.020 / (0.05 × 0.10) = 204 N/m`. Real springs and surgical tubing have free length, so the balance is exact only at one or two angles: compute spring torque against gravity torque at each pose and size the motor for the largest difference.
- **Bungee or surgical tubing on a lift:** used on competitive slides (section 7). Its force changes with stretch, so check the net force at both ends of travel.
- **Constant-force springs** give near-constant force on a linear axis; check the vendor's force and travel.
- The counterbalance's anchor points and the spring itself must be swept with the arm (section 6): a spring that crosses a shaft or rubs a plate partway through the swing is a common miss.

## 4. Servo or motor

| Choose a servo when | Choose a motor with encoder when |
|---|---|
| travel fits inside the servo's range (300° goBILDA, 350° Axon, 270° REV Smart Robot Servo; `motors-and-servos.md` section 3) | continuous rotation or more travel than a servo has |
| torque fits the servo margin at the real voltage | the load needs a larger reduction or holds for long periods |
| a motor port is better spent elsewhere | speed or position must be controlled along the move, not only at the end |

gm0 notes that end-effector arms need little power and are often servo-driven, and that servos on arms need careful mounting because collisions load them as a lever (arms page). Never command a servo against a hard stop: stop short of it, or it stalls and draws stall current for as long as it is held there.

## 5. Failure modes

| Failure | Cause | Prevent it with |
|---|---|---|
| Arm sags or cannot hold | gravity torque near stall; mass from a default CAD material | section 2 with real masses; counterbalance |
| Tip misses the scoring window | backlash × arm length | section 2 backlash; preload |
| Arm or claw hits the frame, a slide or another mechanism partway through the swing | only the end poses checked, or a static gap | `motion_sweep` over the whole range (section 6) |
| Arm has no hard stop; CAD joint has no limits | stop never designed | joint limits that match a real stop; starting-size check at the real start pose |
| Arm swings past the start pose and breaks the size limit | start pose not defined | define the start pose; `envelope` at it |
| Gearbox damage | arm driven directly on the motor shaft, then stopped hard or hit | external reduction stage; protect the gearbox from side loads (gm0) |
| Hub servo port browns out | high-torque servo stalling on a 2 A servo pair | servo power module; never stall a servo |
| Wire pulled at the pivot | cable length not checked over the swing | route along the pivot axis; service loop; check length at both ends |

## 6. Checks and helpers

| Check | How |
|---|---|
| Joint limits match the real hard stops; start pose defined | `joints_report()` (spec in `helpers-needed.md`); until then read joints in a script |
| Clearance of arm, wrist, claw and counterbalance over the whole angle range | `motion_sweep(moving, ('joint', name), start, end, visible_only=False)`; until it exists, `spin_clearance` about the pivot at the arm's largest radius (conservative: a full turn), then a keep-out body for the real range if that flags structure the arm never reaches |
| Wrist through its range at each arm pose | `motion_sweep` of the wrist joint, repeated at the arm's start, intermediate and end poses |
| Interference at both ends and at every named pose, against the whole robot and other mechanisms in their poses | `set_pose` + `interference`, per the pose matrix in SKILL.md 4.3 |
| Starting and extended size | `envelope(poses=[start, each score pose])`; limits from `ftc-rules` |
| Torque | `gravity_torque(moving, pivot, axis)` with materials checked, or weighed masses; section 2 calculation shown |
| Backlash | tip error = L × Δθ against the scoring window |
| Code | counts per degree (`motors-and-servos.md` section 7); soft limits inside the hard stops; feedforward `power = Kcos × cos(θ)` with θ from horizontal (CTRL ALT FTC, https://www.ctrlaltftc.com/feedforward-control); servo positions per pose; the start pose the code initialises to |

## 7. Proven designs to look at

From roboftc.github.io (fetched 2026-12-15; the site warns its CAD may have small inconsistencies):

| Robot | Arm or wrist design | Link |
|---|---|---|
| 11285 Patent Pending, Knock Out (2024-25) | deposit arm on 2 servos with a wrist on 1 Axon Mini, on top of continuous-rigged slides | https://roboftc.github.io/robots/knockout.html (Onshape linked) |
| 20077 Indubitables, Eclipse and Horizon (2024-25) | dual-servo arm (Horizon: 36:40 gearing), differential wrist and claw, on slides | https://roboftc.github.io/robots/eclipse.html , https://roboftc.github.io/robots/horizon.html |
| 30030 Exodus (2025 CAD competition) | claw on a virtual four-bar | https://roboftc.github.io/robots/exodus.html (Onshape linked) |
| 23511 Seattle Solvers, Riptide (2024-25) | arm and wrist on the deposit slides; early intake was a virtual four-bar with a claw | https://roboftc.github.io/robots/riptide.html (Onshape linked) |
