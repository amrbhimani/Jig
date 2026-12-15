# Motor and servo performance, and how to size with it

Performance numbers (speed, torque, current, power) for the motors and servos FTC mechanisms are usually built with, each from the vendor's page, and the sizing method and margins the other reference files use. Dimensions of the same parts (mounting patterns, shaft sizes) are in `ftc-parts`.

All vendor values below were fetched on 2026-12-15. "Derived" columns are arithmetic on the vendor values, shown so they can be checked: 1 kg·cm = 0.0980665 N·m; rad/s = rpm × 2π / 60; servo rad/s = (π/3) / (s per 60°). Vendors revise products: if a page now says something different, use the page and update the row with the date.

## Contents
1. goBILDA 5203 Yellow Jacket motors
2. REV motors
3. Servos
4. Control system limits that affect sizing
5. The sizing method
6. Default margins and where they come from
7. Encoder counts for the code
8. Gaps

## 1. goBILDA 5203 Yellow Jacket planetary motors

Every ratio: 12 VDC nominal, no-load current 0.25 A, stall current 9.2 A (each product page). Series page: https://www.gobilda.com/yellow-jacket-planetary-gear-motors/

| Ratio | Part no. | No-load speed (rpm) | Stall torque (kg·cm) | Derived: stall torque (N·m) | Derived: free speed (rad/s) | Derived: peak power τ_s ω_f / 4 (W) | Encoder PPR at output shaft |
|---|---|---|---|---|---|---|---|
| 1:1 | 5203-2402-0001 | 6,000 | 1.47 | 0.144 | 628.3 | 22.6 | 28 |
| 3.7:1 | 5203-2402-0003 | 1,620 | 5.4 | 0.530 | 169.6 | 22.5 | 103.8 |
| 5.2:1 | 5203-2402-0005 | 1,150 | 7.9 | 0.775 | 120.4 | 23.3 | 145.1 |
| 13.7:1 | 5203-2402-0014 | 435 | 18.7 | 1.834 | 45.6 | 20.9 | 384.5 |
| 19.2:1 | 5203-2402-0019 | 312 | 24.3 | 2.383 | 32.7 | 19.5 | 537.7 |
| 26.9:1 | 5203-2402-0027 | 223 | 38.0 | 3.727 | 23.4 | 21.8 | 751.8 |
| 50.9:1 | 5203-2402-0051 | 117 | 68.4 | 6.708 | 12.3 | 20.5 | 1,425.1 |
| 71.2:1 | 5203-2402-0071 | 84 | 93.6 | 9.179 | 8.8 | 20.2 | 1,993.6 |
| 99.5:1 | 5203-2402-0100 | 60 | 133.2 | 13.062 | 6.3 | 20.5 | 2,786.2 |
| 139:1 | 5203-2402-0139 | 43 | 185 | 18.142 | 4.5 | 20.4 | 3,895.9 |
| 188:1 | 5203-2402-0188 | 30 | 250 | 24.517 | 3.1 | 19.3 | 5,281.1 |

Product page URL pattern: `https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-<ratio>-ratio-24mm-length-8mm-rex-shaft-<rpm>-rpm-3-3-5v-encoder/` (the 1:1 page is `.../5203-series-yellow-jacket-motor-1-1-ratio-24mm-length-8mm-rex-shaft-6000-rpm-3-3-5v-encoder/`).

Notes:
- Use the vendor's output-shaft torque directly. Do not multiply the 1:1 motor's torque by the ratio: the published figures do not follow one efficiency (1.47 × 19.2 = 28.2 kg·cm against 24.3 published; 1.47 × 5.2 = 7.6 against 7.9 published).
- The peak-power column is the standard DC-motor result (maximum power at half stall torque and half free speed), the same basis the FTC tech tip in section 3 uses. Every ratio lands near 20-23 W at 12 V, so a mechanism needing more mechanical power than that at its peak needs two motors, whatever the ratio.

## 2. REV motors

| Item | Value | Part no. | Source |
|---|---|---|---|
| HD Hex Motor (bare): free speed, stall torque, stall current, no-load current, max output power | 6000 rpm; 0.105 N·m; 8.5 A; 400 mA; 15 W | REV-41-1291 | https://www.revrobotics.com/rev-41-1291/ ; https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor |
| HD Hex encoder | 28 counts per revolution at the motor | REV-41-1291 | product page |
| UltraPlanetary cartridges, nominal → actual | 3:1 → 84:29 (2.89:1); 4:1 → 76:21 (3.61:1); 5:1 → 68:13 (5.23:1) | REV-41-1601/1602/1603 | https://docs.revrobotics.com/rev-crossover-products/ultraplanetary/cartridge-details |
| HD Hex + UltraPlanetary examples (REV's table) | 5:1 nominal: 5.23:1, 1147 rpm, 0.55 N·m; 20:1 nominal: 18.9:1, 317 rpm, 1.98 N·m; 60:1 nominal: 54.8:1, 109.5 rpm, 5.75 N·m | not stated on the page | HD Hex doc page above |
| Core Hex Motor: free speed, stall torque, stall current | 125 rpm; 3.2 N·m; 4.4 A (72:1 built in) | REV-41-1300 | https://www.revrobotics.com/rev-41-1300/ ; https://docs.revrobotics.com/duo-build/motion/motors/core-hex-motor |
| Core Hex encoder | 4 counts/rev at the motor, 288 at the output | REV-41-1300 | same |

Always use the **actual** UltraPlanetary ratio in calculations and in the code, not the nominal one. Other cartridge stacks: compute the product of the actual ratios; REV's combined table is an image and was not transcribed.

## 3. Servos

Ratings depend on voltage. **A REV Control Hub or Expansion Hub servo port supplies 5 V typical** (section 4), not 6 V; a servo power module can supply more (check the module's own spec). Size with the row for the voltage the servo will really get; where a 5 V row does not exist, use the 4.8 V row as the conservative choice.

### goBILDA 2000 Series Dual Mode (300° default travel; 5-turn versions travel 1800°)

| Variant | Part no. | s/60° at 4.8 / 6.0 / 7.4 V | Stall torque kg·cm at 4.8 / 6.0 / 7.4 V | Stall current mA at 4.8 / 6.0 / 7.4 V | Derived: stall N·m at 4.8 V |
|---|---|---|---|---|---|
| Torque | 2000-0025-0002 | 0.25 / 0.20 / 0.17 | 17.2 / 21.6 / 25.2 | 2,000 / 2,500 / 3,000 | 1.687 |
| Speed | 2000-0025-0003 | 0.11 / 0.09 / 0.07 | 7.9 / 9.3 / 10.8 | 2,000 / 2,500 / 3,000 | 0.775 |
| Super Speed | 2000-0025-0004 | 0.055 / 0.043 / 0.035 | 4.0 / 4.7 / 5.4 | 2,000 / 2,500 / 3,000 | 0.392 |

Sources: https://www.gobilda.com/2000-series-dual-mode-servo-25-2-torque/ , https://www.gobilda.com/2000-series-dual-mode-servo-25-3-speed/ , https://www.gobilda.com/2000-series-dual-mode-servo-25-4-super-speed/ . 5-turn versions (same electrical figures): 2000-0025-0502/0503/0504.

### Axon (goBILDA pages), 350° travel

| Servo | Part no. | s/60° at 4.8 / 6.0 / 7.4 / 8.4 V | Stall torque kg·cm at 4.8 / 6.0 / 7.4 / 8.4 V | Stall current mA at 4.8 / 6.0 / 7.4 / 8.4 V | Source |
|---|---|---|---|---|---|
| Axon MAX MK2 | 2004-0025-0002 | 0.14 / 0.12 / 0.10 / 0.09 | 28 / 34 / 39 / 45 | 3,600 / 4,000 / 4,300 / 4,600 | https://www.gobilda.com/axon-max-servo-mk2/ |
| Axon MINI MK2 | 2004-0025-0001 | 0.11 / 0.09 / 0.08 / 0.07 | 20 / 25 / 30 / 33 | 3,200 / 3,800 / 4,300 / 4,400 | https://www.gobilda.com/axon-mini-servo-mk2/ |

Both pages state a maximum mechanical output power of 7.5 W at 6.0 V.

### REV Smart Robot Servo (REV-41-1097), 270° range

13.5 kg·cm (1.32 N·m derived; the tech tip rounds it to 1.33) and 0.13 s/60° at 6 V, 2.0 A stall (https://docs.revrobotics.com/rev-crossover-products/servo/srs). The FTC tech tip lists 0.14 s/60° and 2.1 A for the same servo; REV's own page wins.

### Servo power (FTC tech tip)

The FTC "Calculating Motor and Servo Power" tech tip (https://ftc-docs.firstinspires.org/tech_tips/tech-tips/tech-tip-motor-servo-power/tech-tip-motor-servo-power.html) gives `servo max mechanical power (W) = 0.25 × stall torque (N·m) × no-load speed (rad/s)` as an approximation, and says motors are rated for continuous output while servos are designed for intermittent operation. If the season's manual sets a servo power or current limit, `ftc-rules` has it; check any servo against it with this formula.

## 4. Control system limits that affect sizing

From https://docs.revrobotics.com/duo-control/control-system-overview/control-hub-basics and .../expansion-hub-basics (same values on both):

| Item | Value |
|---|---|
| Motor port | 10 A continuous, 20 A absolute maximum (limited in the end by the battery fuse) |
| Servo port voltage | 5 V typical |
| Servo port current | 2 A total per port pair (0-1, 2-3, 4-5); 5 A total across all servo and +5 V ports |
| Hub input voltage | 8 V minimum, 12 V typical, 15 V maximum |

Consequences worth checking on every design:
- **A stalled Axon draws more than a hub servo pair can supply** (3,600 mA at 4.8 V against 2 A per pair). Two servos on one pair that load each other, or one high-torque servo, need a servo power module or a check that they never stall.
- Two goBILDA servos stalled together on one pair (2,000 mA each at 4.8 V) also exceed the pair's 2 A.
- A 5203 at stall draws 9.2 A, under the 10 A port rating, so a port will not stop a stalled motor from overheating. Holding loads should not rely on stall.

## 5. The sizing method

For one powered joint or axis:

1. **Load at the mechanism.** Gravity at the worst pose + friction + inertia. For a rotating joint, gravity torque `τ_g = g Σ m_i r_i cos θ` with r_i the horizontal-reach distance of each mass's CG from the pivot. For a linear axis, force `F = Σ m_i (g + a_i)` along the travel (vertical), or `Σ m_i a_i` + friction (horizontal).
2. **Speed at the mechanism.** For a move of d in time t with a triangular profile: peak speed `2d/t`, acceleration `4d/t²`.
3. **Through the transmission.** Ratio G (motor turns per output turn), efficiency η per stage (an input: state it, and mark it an estimate unless measured). Drum, spool or pulley pitch radius r for a linear axis: `v = ω r`, `F = τ / r`.
4. **Operating point.** The DC motor line: `τ_available(ω) = τ_stall × (1 − ω / ω_free)`. The required (τ, ω) must sit below the line with margin. Peak power needed is `F v` (or `τ ω`); compare with the peak-power column (section 1). If the need is above one motor's peak power, no ratio fixes it: add a motor or slow the move.
5. **Voltage.** Vendor figures are at 12 V. In the DC motor model both free speed and stall torque scale with voltage, so at a loaded battery voltage V multiply both by V/12. Pick V from the team's logged bus voltage under load; if none exists, state the value used and mark it an estimate.
6. **Holding.** Current while holding a torque τ_h: `I ≈ I_free + (τ_h / τ_stall) × (I_stall − I_free)`. For a 5203: `0.25 + (τ_h/τ_stall) × 8.95` A.
7. **Servo.** Required torque against stall torque at the voltage the servo really gets (section 3), and check the stall current against the port (section 4).

Worked examples: `arms-and-wrists.md` section 2 (arm, wrist, claw), `linear-slides.md` section 3 (cascade versus continuous lift), `drivetrains.md` section 2.

## 6. Default margins and where they come from

These are design choices, not vendor ratings. Say so when you apply them, and use the team's own if they have them.

| Default | Value | Basis |
|---|---|---|
| Motor gravity or holding torque | ≤ 30% of stall torque at the worst pose | Leaves most of the torque for acceleration and for battery sag; at 30% a 5203 draws about 0.25 + 0.30 × 8.95 = 2.9 A (section 5, step 6). The team research this project grew from used 25-30%. |
| Servo gravity or holding torque | ≤ 40% of stall torque at the real supply voltage | Servos are made for intermittent operation (FTC tech tip); hub servo current is limited (section 4). |
| Peak-speed operating point | about 40-60% of free speed | Maximum power is at 50% of free speed (DC motor line), so a peak operating point near there uses the motor's power best. |
| Loaded battery voltage | state it; mark it an estimate until logged | See section 5, step 5. |

## 7. Encoder counts for the code

- Counts per output revolution: the vendor's "PPR at output shaft" (goBILDA, section 1) or counts per revolution at the output (REV, section 2).
- Through an external reduction G_ext between motor output and mechanism: counts per mechanism revolution = counts per motor-output revolution × G_ext.
- Counts per degree = counts per mechanism revolution / 360. Counts per mm on a spool or pulley = counts per spool revolution / (2π r) (string) or / (teeth × pitch) (belt).
- Verify on the robot: turn the output exactly one revolution (or move the slide a measured distance) and read the count. Give the programmers both the computed and the measured figure.

## 8. Gaps

- goBILDA 5203 stall torque in N·m is not stated on the pages; the N·m column is converted.
- REV Core Hex free current and power: not found.
- REV UltraPlanetary combined-stage table: image only; compute from actual cartridge ratios.
- Servo ratings at exactly 5 V: not published by goBILDA; the 4.8 V row is used as the conservative stand-in.
- Servo power module output voltage and current: not fetched; read the module's own page before relying on it.
- No vendor continuous-duty or thermal rating for the 5203 was found; the holding margin above stands in for one.
