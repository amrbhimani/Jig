# Rules check

The checklist other skills call ("run the rules check") before a robot-level design is called done, and whenever a change touches size, reach, actuators or parts. A single printed bracket that changes none of these needs only items 6 and 7.

Before starting, do steps 1 and 2 of `SKILL.md`: know the season, the current manual version, and that the snapshot matches it. Every limit below comes from the snapshot or the manual, never from this file: rule numbers in brackets are the 2026-27 (BIOBUZZ, TU13) ones, given so you can find the row, and they move between seasons.

## How to measure in Fusion

- **Envelope** = the box around every visible solid body of the robot, along the robot's own axes (forward, sideways, up). With the `ftc-cad` helpers, `fcad.all_bodies()` lists them; union their bounding boxes. Fusion's `boundingBox` is aligned to the world axes and can be slightly loose on curved bodies, so it errs large: fine for a pass, but if a result fails or is tight by less than a millimetre or two, measure the extreme faces directly. If the robot is not square to the world axes, use each body's `orientedMinimumBoundingBox` or rotate a copy.
- **Ground** = the plane where the wheels touch the tiles. Height limits are from the field surface.
- **Configurations** = set each joint or slide to the position being checked (joint limits, or move the components), measure, then put them back. Never leave the team's robot document in a changed pose; work in a copy if the ftc-cad rules say so.
- **Hidden bodies** are not on the robot for this check unless the team says they are. Say which you excluded.
- Bodies the CAD does not have (wires, zip ties, signs, game pieces) are not in the measurement. Say so in the report.

## The checklist

For each item: measure, compare with the limit from the snapshot (rule, value, manual version), and give a status from `SKILL.md` step 4.

### 1. Starting configuration [R102, R103, G304]

- Put every mechanism in its starting pose. Envelope must fit the starting volume. Pre-loaded game pieces may stick out; nothing else may.
- Check the pose is held without pushing on the sizing box: by a mechanical latch or stop while powered off, or by motors and servos holding position after init. If held by motors, note the thermal risk the manual mentions (motors stalled for minutes).
- Check the robot can carry or touch the required pre-loads in this pose [G304.G: exactly 4 POLLEN in 2026-27].
- Interchangeable mechanisms: check every set the team will bring.

### 2. Expansion envelope [R105, G416]

- Set every mechanism to its **mechanical** limit (hard stop, last slide stage fully out, end of pivot travel). A software limit does not count [R105.B, QA44]. No hard stop in the CAD = FAIL, with the missing stop named.
- Mechanisms not mechanically linked: extend all of them together, including ones that reach out on opposite sides.
- Rotating mechanisms (turrets, arms that swing sideways): check the envelope through the full sweep in steps small enough to catch the worst point, not only the end positions.
- Compare length, width and height with the expansion volume. In 2026-27 the horizontal limits are two different numbers (18 in. and 24 in.); report which robot axis you put against which, and see the open question on orientation in the snapshot.
- Height from the field surface, wheels on the tiles.
- Flexible parts (surgical-tubing flaps, compliant wheels, belts) count at their furthest reach.
- Parts designed to come off the robot are not allowed [R105.C].

### 3. Actuators [R501, R502, R503, I302]

- List every motor and servo in the CAD, across every configuration the team will use at one event. Compare with the count limits.
- Each motor must be on the legal motor list (by part number). Each servo must meet the power and stall-current limits, or be on the pre-approved list in the Inspection Quick Reference. Linear servos have their own current limit.
- Motors and servos must not be modified beyond what the rule allows (mounting brackets, output shaft and leads may be; the case and internals may not) [R504]. A printed part that requires cutting a servo case is a FAIL.
- Solenoids, electromagnets and relays are not allowed [R506].

### 4. COTS and fabricated parts [R301, R302, R303, R304, R305]

- Any bought mechanism made to complete a game task is not allowed, except a COTS drive chassis and official StarterBot mechanisms [R301].
- Any COTS mechanism with more than one degree of freedom is not allowed (listed exceptions: ratchets, omni and mecanum wheels, dead-wheel odometry kits, U-joints and flexible couplers, ball joints and rod ends) [R303]. A COTS wrist-plus-gripper is the usual case. A team-built mechanism from COTS parts is fine.
- No current-season game pieces or replicas of them in the robot [R305]. A printed ball used as a roller or bumper counts.
- Printed and machined parts are fabricated items; check them under items 5 and 6.

### 5. Safety and field damage [R201, R202, R203, R204, R801]

- Sharp edges and points on any exposed surface, including printed parts and cut channel ends. Judgement item: list any you find with location.
- Surfaces that touch game pieces or tiles must not gouge, tear or routinely mark them; traction surfaces must not damage tiles.
- Nothing that can fall off or spill (loose ballast, unsecured parts, liquids, excess lubricant).
- Game pieces must come out of the robot, and the robot off field elements, with power off [R203]. Check the intake and any hooks can be back-driven or released by hand.
- No mechanism that grabs the floor or sucks itself down [R204].
- Air: in 2026-27 only sealed, factory-charged COTS gas springs and dampers, and air-filled COTS wheels [R801]. No pneumatic actuators, no blowers or vacuum. (This changed from 2025-26, when gas springs were banned.)
- Stored energy (springs, tubing): check the current snapshot for any rule; either way, list it so the team can tell inspectors.

### 6. Electrical layout that the CAD decides [R401-R403, R603, R606, R612]

Check these only if the CAD shows the electronics; otherwise NOT CHECKED.

- **Robot signs:** at least two mounting places on surfaces at least 90 degrees apart, visible to field staff, big enough for the minimum sign size, supported by the frame [R401, R402]. Check they stay visible and inside the envelope in every configuration.
- **Main power switch:** reachable by the team, away from fast-moving parts and pinch points, protected from robot-to-robot hits [R603].
- **Hubs and fuses:** can be made visible for inspection; controller status lights visible (strongly encouraged in every match configuration) [R606].
- **Rotating or sliding electrical joints** on power or control paths (slip rings, sliding contacts): must be unmodified COTS. Custom ones are not allowed (added in TU08, 2026-27) [R612].
- The frame must not carry current [R605].

### 7. Game-piece handling [G407 and the season's game rules]

Not construction rules, but the CAD decides them:

- How many game pieces the robot can hold at once vs. the control limit [G407: 4 in 2026-27]. Teams are encouraged to design so the robot cannot take in more.
- Anything that would grab, grasp or hang from field elements [G415].
- Shapes that could tip or entangle other robots (wedges, hooks) [G420].

## Report format

```
Rules check: <robot / design name>, <date>
Season <season> (<game>), manual <version> (<date>), snapshot <file> checked <date>

| # | Rule | Limit (source) | Measured (how) | Margin | Status |
|---|------|----------------|----------------|--------|--------|
| 2 | BIOBUZZ R105.A height | 29 in. / 736.5 mm (TU13) | 712.0 mm, lift at hard stop, from wheel contact plane | 24.5 mm | PASS |

Not in the CAD: <wires, signs, ...>
Open questions for the team: <rule, words in question, both readings, suggest Q&A>
```

Give both inches and millimetres: the manual's imperial numbers are the official ones, and the CAD is in millimetres.
