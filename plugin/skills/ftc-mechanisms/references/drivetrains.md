# Drivetrains

The base everything else sits on. Drivetrain mistakes are mostly choices made for top speed the robot never reaches, CG left high or off-centre, and the drivetrain's own parts (wheels, belts, odometry pods) fouling the frame or the mechanisms that share its space.

## Contents
1. Layouts
2. Wheels, ratio and speed, with worked examples
3. Acceleration, tipping and CG
4. Failure modes
5. Checks and helpers
6. Proven designs to look at

## 1. Layouts

Sources: gm0 drivetrain pages, https://gm0.org/en/latest/docs/common-mechanisms/drivetrains/index.html , .../tank.html , .../holonomic.html

| Layout | Notes (source) |
|---|---|
| Mecanum | Rollers at 45°, so strafing is slower than driving forward. gm0: rollers should point toward the robot's centre forming an X (not a rhombus) when viewed from above, which turns significantly faster; wheels must each be powered, so there is no redundancy; lower pushing power and more wheel slip |
| Tank, 4WD | gm0: close to or exactly square; usually two traction and two omni wheels, because four traction wheels scrub in turns; tips more easily than 6WD/8WD with a high CG |
| Tank, 6WD drop centre | gm0: drop from more than 1/16 in up to 1/4 in, about 1/8 in recommended; heavier robots (over 25 lb) do slightly better with more than 1/8 in; weight roughly 50-50 front to back, more at the back is better |
| X-drive | gm0: four omni wheels at 45° at the corners; moves √2 times faster than a normal layout with the same gearing; awkward packaging often forces direct drive; easily pushed |
| H-drive | gm0: all omni, separate strafe wheel(s); may need suspension to keep all wheels down |
| Swerve | not covered by gm0; rare in FTC but used by some top robots (section 6) |

General gm0 guidance: stick to simple drivetrains (4 or 6 wheel tank, or mecanum); use 4 or more motors ("there has not been a game in FTC history where the top robots needed >4 motors for the drivetrain", design-tradeoffs page); use planetary gearboxes, not spur gearboxes, especially for robots over about 30 lb; avoid direct drive, prefer belt; parallel-plate drive pods 3 in wide or less leave room for mechanisms.

## 2. Wheels, ratio and speed

### Wheels

| Wheel | Size | Part no. | Source |
|---|---|---|---|
| goBILDA mecanum, 70A rollers | 96 mm | 3213-3606-0002 | https://www.gobilda.com/96mm-mecanum-wheel-set-70a-durometer-bearing-supported-rollers/ |
| goBILDA GripForce mecanum, 40A rollers | 104 mm | 3625-0202-0104 | https://www.gobilda.com/gripforce-mecanum-wheel-set-o104mm-40a-durometer-rollers/ |
| goBILDA mecanum, 70A | 140 mm | 3213-3606-0003 | https://www.gobilda.com/140mm-mecanum-wheel-set-70a-durometer-bearing-supported-rollers/ |
| REV mecanum | 75 mm, 40 mm wide, 179 g each | REV-45-1655 | https://docs.revrobotics.com/duo-build/motion/wheels |
| REV DUO Grip Wheel | 90 mm, 25 mm wide, 5 mm hex | REV-41-1267 | same |
| goBILDA omni | 32, 48, 72, 96 mm | 3624-4008-0032, -0048, 3624-0014-0072, -0096 | https://www.gobilda.com/omni-wheels/ |

gm0 (holonomic page) highly recommends mecanum wheels between 3 and 4 in diameter; 6 in wheels cost more with no significant benefit. Wheel widths not listed here: measure from the vendor STEP (`ftc-parts` rule).

### Ratio and speed

Free speed at the wheel: `v = π D n / 60`, with n the wheel's free rpm (motor free rpm divided by any external reduction).

gm0 (drivetrain index): a solid drivetrain's free speed is 4.5-6 ft/s; with 4 in wheels any ratio from 16:1 to 20:1 is reasonable (19.2:1 is popular), with 3 in wheels 12:1 to 15:1 (13.7:1 is convenient); 40:1 and 60:1 motors are almost always too slow.

| Wheel | Wheel rpm (5203, 1:1 to the wheel) | Computed free speed |
|---|---|---|
| 104 mm | 312 (19.2:1) | 1.70 m/s, 5.57 ft/s (matches goBILDA's stated 5.57 ft/s for the Strafer V7) |
| 104 mm | 435 (13.7:1) | 2.37 m/s, 7.77 ft/s |
| 96 mm | 312 (19.2:1) | 1.57 m/s, 5.15 ft/s (goBILDA states "over 5.14 ft/sec" for the Strafer V6) |
| 96 mm | 435 (13.7:1) | 2.19 m/s, 7.17 ft/s |
| 75 mm | 312 (hypothetical pairing for comparison, not a kit) | 1.23 m/s, 4.02 ft/s |

Free speed is an upper bound; on a short field a robot spends most of a move accelerating and braking. Pick the ratio for the time of the typical move, not the top speed. If the team has a drivetrain simulation, use it; otherwise stay inside gm0's range and check acceleration (section 3).

Motor data and the operating-point check: `motors-and-servos.md`. Four 5203s at stall draw 4 × 9.2 = 36.8 A in total from the battery (vendor stall current). Compare that with the robot's main fuse rating (from `ftc-rules`): a pushed robot sits near stall, so the code should limit drive current or power after a short time.

## 3. Acceleration, tipping and CG

- **Traction limit:** `a ≤ μ g`, where μ is the wheel-on-tile friction coefficient. For mecanum the effective forward value is lower than a traction wheel's because the rollers only carry force along their axes. Measure μ with a tilt test (put the robot or a wheel module on a tile, tilt until it slides, μ = tan of the angle) rather than quoting a remembered value.
- **Tip limit:** `a ≤ g × x / h`, where h is the CG height and x the horizontal distance from the CG to the wheel contact line the robot would tip over (half the wheelbase for a centred CG). Example inputs x = 0.16 m, h = 0.12 m give 13.1 m/s²; raising the CG to 0.25 m (an arm or lift extended) gives 6.3 m/s². If the tip limit falls below the traction limit, the robot tips before it slips: limit acceleration in code, at least while the mechanism is extended.
- **CG location:** compute it from the CAD with correct materials (`gravity_torque`-style mass check: default materials make the CG wrong), or by weighing each wheel's load on scales. Mecanum assumes similar load on all four wheels; an off-centre CG makes strafing curve.

## 4. Failure modes

| Failure | Cause | Prevent it with |
|---|---|---|
| Wheel, belt or pulley rubs the frame or a plate | wheel envelope never swept; belt run inside the wheel envelope | `spin_clearance` per wheel at its outer radius (for mecanum, the roller tips), against everything nearby |
| Robot turns slowly or strafes badly | mecanum mounted as a rhombus instead of an X | check roller orientation from above in CAD (gm0) |
| Odometry pods overlap each other or a wheel, or lose contact | pods placed after the drivetrain was packed | place pods early; check clearance and spring travel; exactly the pods the localisation needs |
| Robot drags on field features or its own parts touch the tiles | ground clearance never measured | lowest point of every part above the tile plane (`extent` downward); field features from the game manual |
| Robot tips when an arm or lift is out | CG high; acceleration not limited | section 3 with the mechanism extended |
| Robot drifts when strafing | CG off-centre; uneven wheel load | section 3 CG check |
| Fuse or brownout when pushed | four motors near stall | current or power limiting in code |
| Gearbox damage | direct drive taking wheel side loads and impacts | belt or gear stage; shafts supported on both sides (gm0 direct-drive page) |

## 5. Checks and helpers

| Check | How |
|---|---|
| Every wheel's outer radius, full turn | `spin_clearance(wheel_axis_pt, axis_dir, wheel_radius, half_width, visible_only=False)` per wheel |
| Drive belts and pulleys inside the frame, clear of wheels and mechanisms | `interference` over the drive module; `nearest` on each belt |
| Ground clearance | `extent(all bodies, down)` against the tile plane; list the lowest parts |
| Frame size and starting size | `envelope()` against `ftc-rules` |
| CG height and position | CAD mass properties with materials checked, or weighed |
| Odometry pods | position from the robot centre measured to 0.1 mm, clearance to wheels and frame, contact with the tile plane at rest |
| Mechanisms over the drivetrain | pose matrix (SKILL.md 4.3): intake lowered, slides extended, arm down, each against wheels, belts and pods |
| Code | wheel diameter, counts per mm (`motors-and-servos.md` section 7), track width and wheelbase, motor directions for the roller handedness, odometry pod offsets from the robot centre, acceleration and current limits |

## 6. Proven designs to look at

| Robot or kit | Drivetrain | Link |
|---|---|---|
| goBILDA Strafer Chassis Kit V7 (3209-0001-0007) | 104 mm GripForce mecanum, 4 × 5203 19.2:1 (312 rpm), stated 5.57 ft/s, 4269 g | https://www.gobilda.com/strafer-chassis-kit-104mm-gripforce-mecanum-wheels/ |
| REV Mecanum Drivetrain Kit V2 (REV-45-2470) | 75 mm mecanum, HD Hex with UltraPlanetary | https://docs.revrobotics.com/duo-build/mecanum-drivetrain-v2 |
| 23511 Seattle Solvers, Riptide (2024-25) | mecanum, parallel plates, 12.25 × about 11.5 in, 435 rpm motors on 1:1 belts | https://roboftc.github.io/robots/riptide.html |
| 11285 Patent Pending, Knock Out (2024-25) | parallel-plate dead-axle mecanum, about 13 × 14 in | https://roboftc.github.io/robots/knockout.html |
| 16010 Astra Machina, Explorer (2025-26) | parallel-plate dead-axle drive geared to 312 rpm (24:18) | https://roboftc.github.io/robots/explorer.html |
| 23511 Seattle Solvers, Cypher (2025-26) | coaxial swerve | https://roboftc.github.io/robots/cypher.html |
