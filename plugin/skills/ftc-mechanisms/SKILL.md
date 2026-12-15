---
name: ftc-mechanisms
description: "Design patterns and pass/fail checks for FTC robot mechanisms: intakes (roller, claw, active), linear slides (cascade and continuous, string and belt rigging), arms and wrists (torque sizing, counterbalance, servo versus motor), drivetrains (mecanum, tank, wheel size, gear ratio) and transfers. Covers choosing and sizing a mechanism from the brief (game piece, reach, speed, cycle time) with worked formulas from motor data, and the checks every mechanism must pass before it is called done: exact clearance through the full range of motion, interference at both ends of travel and in between, starting and extended size, and what the robot code expects. Use it whenever someone designs, sizes, picks a motor, servo or gear ratio for, reviews or checks an FTC intake, slide, lift, elevator, arm, wrist, claw, four-bar, transfer or drivetrain, or asks whether a mechanism will reach, clear, fit or be fast or strong enough, even if they don't say 'mechanism' or 'skill'. Not for a single bracket or spacer with no motion (use ftc-parts and ftc-cad)."
---

# FTC mechanism patterns and checks

Mechanisms fail in CAD review for the same few reasons: a clearance measured with the mechanism parked instead of through its motion, a pose nobody checked (the intake lowered while the transfer runs), a motor picked by feel, or a size limit checked with the arm folded the way it never starts a match. This skill gives a short path from the brief to a sized mechanism, a reference file per mechanism type, and the checks that decide "done".

It sits on top of the other Jig skills:
- `ftc-cad`: the gated process (understand, measure, plan, validate, build, check, export, report) and the helper library (`fcad.py`). Every check below runs inside that process.
- `ftc-parts`: sourced dimensions of bought parts. Motor and servo **dimensions** come from there; their **performance** numbers come from `references/motors-and-servos.md` here.
- `ftc-rules`: this season's size limits, motor and servo counts and any mechanism rules. Never state a limit from this skill or from memory; they change every season.
- `ftc-print`: printed-part strength, orientation and fits.

## The number rule

Every load, speed, ratio, torque, mass or clearance you state is one of:
1. **Quoted** from a source, named in the same sentence ("312 rpm free speed, goBILDA 5203 19.2:1 product page").
2. **Computed** from stated inputs with the formula shown ("τ = 0.45 kg × 9.81 m/s² × 0.20 m = 0.88 N·m").
3. **Measured** in the robot CAD with a helper, to 0.01 mm.
4. Marked **estimate**, with what would replace it.

A remembered number that "everyone knows" (a servo's torque, a slide's travel) is not a source. Look it up in `references/motors-and-servos.md` or the vendor page, or ask.

## 1. From the brief to a mechanism

Write these down before choosing anything. Each one is a number with a source or a measurement:

| Input | Where it comes from |
|---|---|
| Game piece: size, mass, shape, how it lies on the floor, how it can be gripped | game manual via `ftc-rules`; the element supplier's drawing; weigh one |
| Where it is picked up: floor, wall, a feeder, a stack; at what height and distance from the robot | game manual field drawings |
| Where it is scored: height, depth, required orientation, accuracy window | game manual; compute the window (opening minus piece) |
| Required reach: horizontal and vertical distance from the robot's frame edge to each pick and score point | computed from the above and the robot's measured frame |
| Starting size and extension limits, motor and servo budget | `ftc-rules` |
| Cycle time target and how much of it this mechanism may use | the team's strategy; split the cycle into moves |
| What else it meets: other mechanisms, the transfer, sensors, the code's sequence | the robot CAD and the programmers |

Then pick the motion. Most FTC mechanisms are one of these patterns, alone or stacked:

| Need | Usual patterns | Reference |
|---|---|---|
| Collect from the floor, many pieces, orientation does not matter | active roller intake (wheels, tubing, flaps) | `references/intakes.md` |
| Collect one piece, orientation matters or it must be placed precisely | claw or grabber, usually on a wrist | `references/intakes.md`, `references/arms-and-wrists.md` |
| Reach out horizontally into the field (beyond the frame) | horizontal slide, or an arm | `references/linear-slides.md` |
| Lift high, straight up | vertical linear slides (cascade or continuous) | `references/linear-slides.md` |
| Lift and rotate to a scoring angle, moderate height | single-jointed arm, four-bar or virtual four-bar | `references/arms-and-wrists.md` |
| Set the piece's angle at the end | wrist (servo, sometimes differential) | `references/arms-and-wrists.md` |
| Move the piece inside the robot (intake to scorer) | belt, roller or passive transfer; a hand-off between two grippers | `references/transfers.md` |
| Move the robot | mecanum or tank (or swerve), wheel size and ratio | `references/drivetrains.md` |

Prefer the fewest moving parts that meet the brief. Offer more complex versions as options, with what they buy, never as the default.

## 2. Sizing from motor data

Every powered joint is sized the same way. The formulas are standard mechanics; the motor numbers come from `references/motors-and-servos.md`.

1. **Load.** Force or torque the mechanism needs at its worst point: gravity at the worst angle, plus friction, plus the force to accelerate it. Use real masses (weighed parts, vendor masses, or CAD with correct materials; check the materials, because team CAD is often left at a default).
2. **Speed.** The speed it needs to finish its move in its share of the cycle. For a move of distance d in time t with a symmetric accelerate-then-decelerate profile, peak speed is 2d/t and acceleration is 4d/t².
3. **Convert to the motor shaft** through the ratio and the drum, spool, pulley or wheel radius r: linear speed v = ω r, force F = τ / r. Through a reduction G with efficiency η: τ_out = G η τ_motor, ω_out = ω_motor / G.
4. **Check the operating point** against the DC motor line: τ(ω) = τ_stall (1 − ω / ω_free). The motor must make the needed torque at the needed speed, with margin, at the battery voltage you expect under load, not the nominal voltage.
5. **Check holding and heat.** A mechanism that holds against gravity draws current all the time it holds. Prefer counterbalance, a brake, a hard stop or a self-locking linkage to holding a motor near stall.

The margins this skill uses by default (gravity torque as a share of stall torque, operating point as a share of free speed) are in `references/motors-and-servos.md` with where they come from. They are design choices: say so when you use them, and use the team's own if they have one (look in the team's lessons log and `jig-team.json`, described in `ftc-cad`'s `references/team-config.md`; don't add keys to that file without the user).

## 3. Mechanism types

| File | Holds |
|---|---|
| `references/intakes.md` | active intakes and claws: layouts, surface speed, contact angle, grip |
| `references/linear-slides.md` | slide hardware, continuous versus cascade, string versus belt, lift sizing |
| `references/arms-and-wrists.md` | arms, four-bars, wrists, claws: torque, backlash, counterbalance, servo versus motor |
| `references/drivetrains.md` | mecanum and tank, wheels, ratio, acceleration, CG |
| `references/transfers.md` | belts, rollers, hand-offs; belt length and tooth count |
| `references/motors-and-servos.md` | sourced motor and servo performance, control-system limits, sizing method, default margins, encoder counts |
| `references/helpers-needed.md` | specs for the helpers the checks need that `fcad.py` lacks, and fallbacks until they exist |

Each reference file has the same parts: layouts, sizing with a worked example, failure modes, the checks with their helpers, and proven designs to look at.

**Intakes** (`references/intakes.md`). Roller intakes (compliant wheels, surgical tubing, flaps) for "touch it, own it" floor pickup; claws for single pieces that must be placed in an orientation. Size the roller's surface speed against the drive speed, the compression against the piece's size range, and the claw's grip against the piece's mass and the robot's acceleration. Main failures: pieces stalling at the mouth, two pieces wedging, tubing or bands coming loose and tangling, the intake lifting off a piece it should grip.

**Linear slides** (`references/linear-slides.md`). Continuous versus cascade rigging, string versus belt, number of stages and overlap, spool sizing, retraction and tension. Size the spool and motor for the final stage's force times the rigging's multiplier. Main failures: string jumping its pulley, slack on retract, stages racking, too little overlap at full extension, cable runs too short for the travel.

**Arms and wrists** (`references/arms-and-wrists.md`). Single pivot, four-bar and virtual four-bar, wrists and differential wrists. Size from gravity torque at the worst angle, decide servo versus motor, add counterbalance where holding torque is large. Main failures: an arm that cannot hold itself, backlash at the tip larger than the scoring window, a wrist that hits the arm or the frame partway through its rotation, no hard stops.

**Drivetrains** (`references/drivetrains.md`). Mecanum versus tank, wheel size, gear ratio from a target speed and acceleration, ground clearance, where the wheels and modules sit against everything else. Main failures: ratio picked for top speed (robots rarely reach it on a short field), CG high or off-centre, odometry pods fouling, belts and pulleys inside the wheel envelope.

**Transfers and belts** (`references/transfers.md`). Moving a piece from intake to scorer: belts with fins, roller stages, passive ramps, hand-offs between two grippers. Check every fin and cleat on both runs, the hand-off pose of both mechanisms together, and belt tension.

## 4. The checks (a mechanism is not done until all pass)

Run these inside `ftc-cad`'s "validate" and "check" steps, in the team's work copy of the robot, never in the team's own files. Name each result with its number in the report. A check that measured 0 bodies is a failed check, not a pass.

### 4.1 Define the poses and the travel

List every pose the mechanism reaches in a match, with its joint values: start (as the robot sits at inspection), each pickup, each hand-off, each score, the extremes of travel, and anything it does at the end of the match. Run `joints_report()` (see `references/helpers-needed.md`; until it exists, read the joints in a script).
- Every moving joint has limits that match a **real hard stop** or a software limit the code enforces. A joint with no limits is a finding: say which stop the real robot has, or that it has none.
- Whether a software limit is enough depends on the season's rules: an extension or size limit may have to be enforced physically (the 2026-27 manual requires that; `ftc-rules` has the rule and its number). Where it must, the hard stop is what the size check in 4.4 measures, not the code's soft limit.
- Each pose comes from the brief's numbers (reach, height, angle), not from where the CAD happens to be parked.

### 4.2 Clearance through the whole range of motion (exact sweeps, not static gaps)

A static gap says nothing about a moving part: on one team's robot (their design log) a wheel that cleared a plate by 7.9 mm as parked cleared it by only 3.7 mm through a full turn. Measure the worst case over the motion:

| What moves | Helper |
|---|---|
| Anything spinning a full turn about one axis (roller, star, flywheel, wheel) | `spin_clearance` |
| Fins, cleats or paddles on a belt between equal pulleys, both runs and both wraps | `belt_clearance` (unequal pulleys: `belt_clearance2`, spec in `helpers-needed.md`) |
| An arm or wrist through its angle range; a slide through its travel; linked cascade stages | `motion_sweep` (spec in `helpers-needed.md`). Until it exists: `spin_clearance` about the pivot as a conservative test, or a keep-out body with `interference` and `nearest` |

Rules:
- Include hidden bodies (`visible_only=False`) and exclude only what is really gone, by regex. Hidden parts are still on the robot.
- **Clearance to structure: 3 mm minimum, 5 mm preferred** for moving parts, measured exactly. These are this project's defaults, chosen to cover printed-part tolerance and frame flex; a known clash or anything under 3 mm is a blocker that needs a fix or an explicit "build anyway".
- For a roller that spans only part of a wall, clip the wall to the roller's span before measuring and report what sits beside it separately; otherwise the closest point is the wall's corner beside the roller, not anything in its path.
- Check the return run of every belt, not only the working run.
- Check the parts that sweep toward the floor against the field tile plane too.

### 4.3 Interference at both ends of travel and in between

Run `interference` with the mechanism at each end of its travel and at every named pose, against the whole robot. Then do it as a **pose matrix**: every pair of mechanisms that can move at the same time, each in each of its poses. The classic miss is one mechanism checked against the other parked where the CAD happens to leave it, when in a match the other one is lowered, extended or turned. Restore every pose afterwards and say so.

### 4.4 Size: starting configuration and extension

Measure the robot's exact size in the starting pose and in every extended pose (`envelope()`, spec in `helpers-needed.md`; until it exists, ray casts from outside, never bounding boxes, which read large around rotated and curved parts). Then compare with this season's limits from `ftc-rules`, which also says how the robot is measured (sizing box, what counts as extension, what may change after the start). Report each margin in mm and inches. Flag any margin of a few millimetres or less (this skill's judgement, not a rule): real frames are rarely built exactly to CAD.

### 4.5 Torque and speed from motor data

Show the calculation from section 2 for each powered joint: load at the worst point, speed needed, ratio, motor operating point, margin, holding current. Take masses from the CAD only after checking materials (`gravity_torque()` warns on default materials). If a margin is under the default, say so and give the fix (bigger reduction, counterbalance, second motor, shorter arm).

### 4.6 What the robot code expects

Hand the programmers a short table, and check the CAD against what the code already assumes:
- Encoder counts per degree or per mm at the mechanism (encoder counts per output revolution × ratio, divided by degrees or by the spool's travel per revolution).
- Soft limits in code units, matching the hard stops in 4.1, with the margin between them.
- The starting pose the code initialises to, and whether that pose is inside the starting size from 4.4.
- Servo positions for each pose and the servo's travel range.
- Gravity feedforward constant if the joint holds a load (the form is in the arm and slide reference files).
- Which motors are linked (two motors on one slide must run in the same direction at the mechanism), and any belt or gear between encoder and output.
- Sensors the mechanism depends on (limit switch at home, beam break at the intake) and where they sit in each pose.

### 4.7 Report

For each check: the helper used, the number, pass or fail, and the pose. Then list everything that changed since the approved plan. Numbers that are estimates stay marked as estimates.

## Common mistakes this skill exists to stop

- Proposing a moving part without sweeping it: rollers and fins that rub a wall, a plate, the deck or the floor tiles.
- Checking one mechanism against another in the wrong pose (the intake's real lowered pose, the arm's real start pose).
- Leaving a known clash open and building anyway, or mentioning it only after the build.
- Stating a clearance, count or length before it is measured. In an options list, mark every unmeasured number "estimate".
- Guessing tooth counts or belt lengths instead of computing them from measured centre distances.
- Driving two shafts with one toothed belt when both are already driven: it over-constrains them. Key one pulley and let the other spin free, or drive only one shaft.
- Trusting a doc's number over the CAD, or a bounding box over a measured face.
- Sizing a motor from a mass the CAD invented with its default material.
