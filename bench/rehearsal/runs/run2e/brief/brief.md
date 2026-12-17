# Finger rotor, shaft A

Status: approved v3 on 2026-12-16 by the user (v2 adds the accepted wall; v3 makes the fingers 2.4 mm longer); v4 and v5 frozen by the director for the rehearsal (v4: R5 names the engine material; v5: R22 measures the bore on the part) (changes 1 to 3 below shown and approved; brief.json is the contract; this file explains it)

## Purpose
Balls stall halfway up the transfer. The surgical-tubing whips push about 0.06 N at a 10 mm bend (estimate), too little to move a stopped 71 mm ball. This one-piece TPU 95A rotor replaces Whip Hub:1 and its two whips on shaft A with two fingers that push about 0.43 N at a 5 mm bend. One copy, tested on shaft A before a second is made for shaft B. Event in 4 days: printing only.

## Frame
Robot frame: snapshot `competition/robot` v42 (saved 2026-12-01), mm, z up, origin on the tile top under the robot centre, x along the transfer shafts.

Part frame (the builder models in this): bed face on z = 0. Shaft axis along +x through y = 0, z = 7.5. Hub from x = -36 to x = 36, 15 mm square (y -7.5..7.5, z 0..15). Hex bore 8.15 mm across flats along the whole axis. Finger 1: x -35..-25, from the hub out to y = +46.3, z 0..6. Finger 2: x 1..11, from the hub out to y = -46.3, z 0..6. Placement: part origin at robot (0, -60, 62.5), axes parallel, moving with shaft A.

Feature names the contract uses: the feature that makes finger 1 is called `Finger 1` and its length is driven by the parameter `finger_reach`; the cut that makes the hex bore is called `Hex bore` (R22 measures its across-flats size on it).

## Parts
| Part (id) | Material | Mounts to (occurrence, holes) | Print orientation | Notes |
|---|---|---|---|---|
| Finger rotor A (`finger-rotor-a`) | Bambu TPU 95A | slides on shaft A (8 mm REX, 120 mm) in place of Whip Hub:1, between the two bearings | lying on a hub face, both fingers flat on the bed, no supports | about 16.7 cm3, about 20.4 g |

## Dimensions and their sources
| Number | Value | Source |
|---|---|---|
| Shaft A axis | along x through y -60, z 70 | measured, bearing bores in the side plate (S1) |
| Hub envelope | 72 x 15 x 15 mm | measured, Whip Hub:1 (S1) |
| Finger positions along the shaft | x -30 and x 6 | measured, whips 1 and 2 (S1) |
| Hex bore | 8.15 mm across flats | team fit coupon in PETG; not yet tried in TPU (S4) |
| Finger section | 6 mm thick (bending direction) x 10 mm wide | approved plan (S5) |
| Finger reach | 46.3 mm from the axis; swept radius 46.90 mm | user edit (+2.4 mm); clears the deck by 3.10 mm, derived (S10) |
| Deck underside | z 120, hidden in the saved view | measured (S2) |
| Shaft C whip sweep | 45.11 mm about y -10, z 36, at x -6 and x 30 | measured (S3) |
| Shaft B whip sweep | reaches y -5.11 | measured (S3) |
| TPU modulus | 9.2 MPa | Bambu TPU 95A datasheet (S7) |
| Density | 1.22 g/cm3 | 95A HF datasheet, stand-in (S7) |

## Must not touch
Checked through a full turn of shaft A in 5 deg steps:
- the deck underside and turret bearing ring: 3 mm (R11; was 5 mm before the longer fingers);
- bearing flanges and side plates: 3 mm (R12, R13);
- the tiles: 5 mm (R14);
- the sweep of shaft C's two whips, with 3 mm added in x and in radius (R15 to R18). Finger 2 passes 3.8 mm in x from the whip at x -6;
- the sweep of shaft B's whips: 3 mm (R19).
The general clearance check is off because the old hub and whips are still in the snapshot.

## Loads
| Load | Value | Source | Factor |
|---|---|---|---|
| Finger bent 5 mm by the ball | about 0.43 N per finger | fin_bending, planned interference | 2 on root stress |
| Finger folded 15 mm by a jammed ball | about 1.2 N per finger | fin_bending | 2 on root stress |
| Torque through the hex bore | 0.15 N m (covers both fingers folded 15 mm, 0.11 N m) | derived | 2 against a 0.92 MPa contact limit (10% strain, a judgement) |

## Shared interfaces
None.

## Style differences accepted
Material: TPU 95A (the fingers must flex).
Wall: 2.80 mm between the hex bore corners and the hub face, under the robot's thinnest printed wall (3.50 mm). The user accepted it to keep the 15 mm hub; it passes the 2.0 mm floor and the bore load factor is 4.7.

## Risks the user accepted
- Finger 2 passes 3.8 mm from shaft C's whip sweep: above the 3 mm floor, under the 5 mm preferred. Watch for the whip slapping the finger.
- The TPU hex bore is sized for the fingers' own load (0.15 N m, factor 4.7), not for the Core Hex stall torque of 3.2 N m (factor 0.2): if the rotor ever jams solid it will slip on the shaft rather than hold. The team's print notes prefer a rigid core for a TPU bore.
- Whip stiffness and ball mass are estimates; the finger forces are beyond small-deflection theory and are rough until the first rotor is tested.
- The 2.80 mm hub wall at the hex corners is thinner than any printed wall on the robot (3.50 mm). Watch for the hub splitting along the shaft.
- The finger checks (R20, R21) were flagged for review because the bends are beyond small-deflection theory; the user chose to skip the reviewer and test the printed rotor instead.
- The hex fit (8.15 mm) was proven in PETG, not TPU.
- The intake's lowered pose is not modelled; clearance to it there is unknown.

- Fingers 2.4 mm longer at the user's request (they asked for 5 mm, which left 0.53 mm under the deck): 3.10 mm under the deck instead of 5.46 mm, giving up the 5 mm preferred clearance, and about 17% less push (0.43 N against 0.52 N at a 5 mm bend).

## Changed from the plan the user saw
1. Print orientation: lying on a hub face, not shaft-axis vertical. Axis-vertical would leave the finger at x 6 hanging 37 mm above the bed and need supports under TPU. Layers still run along the fingers.
2. Because of 1, the fingers are flush with one hub face (their outer face 7.5 mm off the shaft axis) instead of centred on the axis. Reach is 43.9 mm so the swept radius stays 44.54 mm (plan: 44.5 mm).
4. Edit, 2026-12-16: finger reach 43.9 to 46.3 mm (swept radius 44.54 to 46.90 mm); deck keep-out from 5 mm to 3 mm.
3. The stall-torque question on the TPU hex bore is now answered (see risks).
