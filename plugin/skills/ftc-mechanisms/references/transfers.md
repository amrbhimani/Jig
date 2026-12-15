# Transfers and belts

Moving a game piece inside the robot: from the intake to storage, to a scorer, or from one gripper to another. Most transfer problems are clearance problems (fins rubbing structure, a piece wedging) and timing problems (two mechanisms in the wrong pose at the hand-off).

## Contents
1. Common layouts
2. Sizing: belt length, tooth count, wrap, surface speed
3. Failure modes
4. Checks and helpers

## 1. Common layouts

| Layout | How it moves the piece | Good for | Watch |
|---|---|---|---|
| Belt with fins, cleats or paddles | fins push the piece along a channel or ramp | pieces that roll or slide; long or curved paths | fin tips on **both** runs and both wraps; one piece per pocket |
| Roller stages (wheels or stars on several shafts) | each stage grips and passes the piece on | short paths, changes of direction | every wheel's full-turn sweep; gaps between stages where a piece stalls |
| Passive ramp or chute | gravity | cheap, no motor | slow and unreliable when the piece must rise; a stopped piece cannot be flung by soft fins |
| Belt or rollers on one side, rails or a V-channel on the other | squeezes the piece against a fixed guide | mixed sizes | compression range across piece sizes |
| Gripper-to-gripper hand-off | intake claw passes to a scoring claw | single pieces that need a set orientation | both mechanisms at their hand-off poses together; timing in code |

General rules (from the team's transfer rebuilds; see the failure table):
- Speed should rise along the path (intake slower than transfer slower than scorer), so pieces separate instead of bunching.
- Hold a piece at a gate or stopper only where the next stage can start it from rest: a piece waiting against a stopper has no speed, and soft fins may not move it.
- With a toothed belt, drive one shaft only. If both shafts already have their own drive, key one pulley and let the other spin free on a round bore, or the belt fights the two drives.

## 2. Sizing

All formulas below are geometry; quote the inputs (pulley tooth counts, pitch, centre distance) from `ftc-parts` and from measurement.

**Pitch diameter** of a timing pulley: `D = N × p / π` (N teeth, pitch p).

**Belt length for two pulleys** at centre distance C:
- Equal pulleys: `L = 2C + N × p` exactly (the belt wraps half of each pulley).
- Unequal pulleys (D1 < D2): `L ≈ 2C + π (D1 + D2) / 2 + (D2 − D1)² / (4C)`. This is the standard approximation; for a fit-critical printed belt, compute the exact tangent path instead.
- **Teeth on the belt** = L / p, rounded to a whole number. Then recompute C for that count and check the difference is what the tensioning allows.

**Worked example (equal pulleys).** Example inputs: two 16-tooth 5 mm pitch (HTD 5M) pulleys, centre distance 107.50 mm (in real use, measured between bearing bores):
`L = 2 × 107.50 + 16 × 5 = 295.0 mm`, so `295.0 / 5 = 59` teeth exactly. A guessed 58-tooth belt would be 5 mm short of the path.

**Wrap angle on the smaller pulley:** `θ = 180° − 2 asin((D2 − D1) / (2C))`. Small wrap means fewer teeth engaged and more chance of skipping; if it is small, add an idler to increase it. Check the belt vendor's guidance for minimum teeth in mesh.

**Fin tip radius** (for `belt_clearance`): pitch radius + backing thickness outside the pitch line + fin length. Measure the backing from the belt drawing or the printed model.

**Surface speed** of a roller or belt: `v = π D n / 60` (D in m, n in rpm, v in m/s). For a belt, use the pulley's pitch diameter.

**Tension.** A toothed belt drives through its teeth and needs only enough tension not to skip. Use the vendor's tensioning method for bought belts. Printed (TPU) belts: the rules are in `ftc-cad`'s `references/printed-belts.md`, with general printing in `ftc-print`. The short version from one team's design log: a ring belt printed 2% short on fixed centres was so tight the motor would not turn; their rule became 0.5% short by default, with a strip test of the spool before going further, and a slot or idler wherever tension depends on a material property.

## 3. Failure modes

| Failure | Cause | Prevent it with |
|---|---|---|
| Fins rub a wall, deck or plate; the motor slows | fin tip path never swept, or only the working run checked | `belt_clearance` on both runs, hidden bodies included |
| Fins carry a piece on their tips and pinch it on a roof | too many fins, pocket smaller than the piece | one piece per pocket: pocket length along the belt ≥ piece size plus clearance, computed from the fin count and belt length |
| Fins too short to reach the piece | fin length chosen before measuring the channel | measure the channel, then size the fin |
| Rollers or stars sweep into the deck or the floor tiles | full-turn sweep never checked against structure or the tile plane | `spin_clearance` per shaft, including the tile plane |
| Fins clash with another mechanism in its working pose | checked against the other mechanism parked in the wrong pose | pose matrix (SKILL.md 4.3) |
| Belt too wide for the gap between bearings | width not measured against the space | measure the gap; allow clearance both sides |
| Belt stalls the motor | belt too tight on fixed centres; or a free pulley pinched axially between spacers | tension rule above; axial clearance on every free-spinning pulley; spin test by hand |
| Two pieces wedge side by side | channel wider than one piece but narrower than two with clearance | size the channel from the piece size range |

## 4. Checks and helpers

| Check | How |
|---|---|
| Fin, cleat and paddle tips, both runs, both wraps | `belt_clearance(p1, p2, axis_dir, tip_radius, half_width, visible_only=False)`; unequal pulleys: `belt_clearance2` (spec in `helpers-needed.md`); until then, `spin_clearance` on each pulley at its own tip radius plus `belt_clearance` with the larger tip radius as a conservative bound |
| Every roller, star and wheel | `spin_clearance` per shaft; clip partial walls to the roller's span |
| Pulley centre distances and belt tooth counts | measure shaft centres from bearing bores (not shaft bodies, which can be misplaced in team CAD), then compute L and teeth as above |
| Hand-off | both mechanisms at their hand-off poses; `interference` and `nearest` between them; then `motion_sweep` of each approach path |
| Piece path | channel width and height from the piece size range; a check that the piece is in contact with something driven at every point of the path |
| Gates and stoppers | where each piece waits, what starts it again, and the state of the piece at each mechanism it meets (start and end) |
| Code | motor speeds per stage, gate timing, sensor positions per slot, jam detection (current or beam break) |
