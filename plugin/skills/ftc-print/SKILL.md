---
name: ftc-print
description: "How to design 3D-printed parts for an FTC robot so they fit the first time and survive a season, on any team's printer: the fit-coupon calibration loop (print, measure, record per printer and material in the team config, model from those numbers), orientation and load paths, walls versus infill, material choice (PLA, PETG, ABS/ASA, CF nylon, TPU), heat-set inserts, printed TPU belts, and how printed parts fail on robots. Every number has a source or is marked as a starting value. Use it whenever a part will be 3D printed: designing a bracket, mount, hub, pulley, spacer, arm, guide or TPU part; choosing material, orientation, infill or walls; sizing a hole, bore, bearing seat or insert hole; fastening to a printed part; or judging whether a printed part will fit, hold or break, even if the user doesn't say 'print' or 'skill'. Not for vendor part sizes (ftc-parts) or game-rule limits (ftc-rules)."
---

# Printing parts for an FTC robot

Printed robot parts fail in two ways. They **don't fit**, because the printer, the filament and the hole's direction all change the size that comes out, and a remembered "add 0.2 mm" is right only for whoever remembered it. Or they **break**, nearly always along a layer line, at a screw, or after weeks of load or heat, because the part was oriented for the printer rather than for the load. This skill handles both: a calibration loop that turns a team's own test print into the numbers the model uses, and rules for orientation, material and fastening, each with its reason and source.

## When this applies

Any part that will be printed for the robot, from the first sketch: brackets, motor and servo mounts, hubs, pulleys and gears, spacers, arms and claws, guides and funnels, sensor mounts, wire management, TPU belts, flaps, intake wheels and bumpers. Also questions like "will this hold?", "what infill?", "PLA or PETG?", "how big should this hole be?".

Use it together with:
- **ftc-parts** for the size of the metal part a printed part meets (shaft across flats, bearing OD, insert length). This skill adds the fit allowance on top. Never mix the two in one number.
- **ftc-cad** for the gated design process, the Fusion helpers and the team config file.
- **ftc-rules** for what the game manual allows (size, materials, game-piece contact).

## Read first

1. **The team config** (`jig-team.json`, described in ftc-cad's `references/team-config.md`). Take `printer.*`, `materials.*` and `fits_mm.*` from it. If `fits_mm` has no value for a feature you need, you are on a starting value: say so in the plan and offer the coupon (below).
2. The reference file for the question:

| Question | Read |
|---|---|
| Which material for this part? Heat, impact, creep, stiffness, drying | `references/materials.md` |
| Which way up? Walls or infill? Where will it break? Worked examples: bracket, hub, pulley, belt, arm | `references/orientation-and-loads.md` |
| How big to model a hole, bore, hex, bearing seat, slot or pin before the team has coupon numbers | `references/fits.md` |
| Threads in plastic: heat-set inserts, nut traps, screws into plastic | `references/inserts.md` |
| TPU parts and printed belts | `references/tpu.md` (belt geometry is in ftc-cad's `references/printed-belts.md`) |
| A printed part broke, wore, crept, or came loose | `references/failure-modes.md` |

## The rules

Each rule's numbers and sources are in the reference file named after it.

1. **Fits come from the team's own coupon, not from a table.** Printed holes come out a different size from the model, by an amount that depends on the printer, nozzle, slicer settings, material and whether the hole is vertical or horizontal. Published clearances are search ranges for the coupon. Until the team has printed it, use the starting values in `references/fits.md` and label them "starting value, not tested on this printer" wherever you quote them.

2. **Keep the vendor size and the fit allowance apart.** One user parameter for the metal part (from ftc-parts, with its source row), one for the allowance (from the team config, with its coupon date), and the modelled feature as their sum. Then a new coupon result changes one number and the vendor number stays true.
   ```
   RexAF      = 7 mm              // ftc-parts gobilda.md, 8mm REX across flats
   RexHexFit  = 0.2 mm            // jig-team.json fits_mm.rex8_hex_drive_af 7.2 - 7.0, coupon PETG <date>
   HexBoreAF  = RexAF + RexHexFit
   ```

3. **Find the load path before choosing the orientation.** Trace where the force enters the part (screw, shaft, game piece, impact), where it leaves, and what bends or shears in between. Then orient the part so that path runs along the layers, never across them: a printed part is markedly weaker pulling layers apart than along a line (`references/orientation-and-loads.md`). If no single orientation suits every load, split the part and bolt it together, or put the weak direction where the load is smallest. Choose the orientation before modelling the details, because chamfers, teardrops and bed faces depend on it.

4. **Strength comes from walls, not infill.** Load-bearing parts get more perimeters before they get more infill; the outer shell carries bending and the area round a screw carries bearing load. Leave enough wall round every hole and insert.

5. **Choose material by the failure you are avoiding.** PETG is the usual default for robot structure: it softens about 10-20 °C higher than PLA, is tougher in notched impact along the layers, and prints on an open printer. PLA is stiff and prints easily but creeps most under constant load and softens at temperatures a parked car can reach. ABS/ASA and nylon or carbon-fibre nylon for heat and toughness, if the printer can run them. TPU for anything that should flex or grip. Numbers: `references/materials.md`.

6. **Design for the printer you have.** One flat face on the bed. No overhang steeper than the printer can bridge or overhang unsupported; chamfer under overhangs instead of filleting. Chamfer, don't fillet, the bottom edges (a fillet on the bed edge is an overhang, and a chamfer hides elephant's foot). Teardrop or flat-roof horizontal holes. Walls in whole multiples of the line width. Fit the part on the bed in its print orientation (`printer.bed_mm`).

7. **Put threads in plastic with inserts, not the plastic itself.** Anything that will be unscrewed more than a few times, or that clamps hard, gets a heat-set insert or a captured nut. A through-bolt with a nut on metal beats both for high loads. Size insert holes from the insert maker's table (ftc-parts `standards.md`) and then the coupon. See `references/inserts.md`.

8. **Spread clamping loads.** A tightened screw clamps far harder than most people expect (over 1500 N for an M3 at 1 N·m), and plastic creeps under it, so the joint loosens. Use a washer, a larger flange, or a metal plate; don't overtighten into plastic.

9. **Model flexible parts in their relaxed shape.** A belt is printed as a round ring, a flap or flexure straight. The installed shape goes in a separate reference-only model for clearance checks, never exported. A team lost a print to a belt modelled stretched.

10. **Leave room for moving parts.** Anything that moves past structure gets at least 3 mm clearance, 5 mm preferred, checked over its whole travel. This is a team rule from a part that missed by 1.1 mm, not a published number.

11. **Say what every number is.** When you state a fit, strength or temperature, say whether it is sourced (give the source), a starting value, or tested by this team (give the coupon or test and its date). A plan that hides which numbers are guesses gets a team to print a part that cannot work.

## The calibration loop

Do this once per printer, per material and nozzle, and again after anything that changes the size of printed features (new nozzle size, a different filament brand, changed slicer flow or compensation settings).

1. **Print the fit coupon.** `scripts/fit_coupon.py` builds it in Fusion as a new, unsaved document. Pick the preset for the team's hardware: `gobilda` (M3 and M4 clearance, 8 mm REX hex, 8 mm round, 14 mm bearing seat), `rev` (M3 clearance, 5 mm hex, round over hex, 9 mm bearing seat), `inserts` (M3 and M4 insert holes in bosses, 6 mm D-shaft), `horizontal` (holes printed sideways, teardrop). Run `python3 scripts/fit_coupon.py <preset>` first to see its size and the results template. Print it in the team's real settings for robot parts (material, layer height, walls), flat, with no supports.
2. **Try the real parts,** not calipers alone: the team's screws, shafts, bearings and inserts in each hole. For each row, write which size gives each fit the team uses:
   - clearance: the screw drops through by hand, no wobble you can feel
   - drive (hex, D): slides on by hand with no rotational play
   - free spin: turns freely on the shaft with no wobble you can feel
   - press (bearing): pushes in by thumb or vice and stays when shaken
   - insert: the insert melts in straight to flush with no plastic pushed into its thread, and the wall doesn't bulge
   Measure the holes with calipers too and note it: the difference between modelled and measured size tells you whether the printer prints holes small, and by how much.
3. **Record it in the team config,** `fits_mm`, as the modelled size that fit, with a `source` line naming coupon, material, printer, nozzle, layer height and date. For materials other than the team default use `fits_mm.by_material["<material>"]`. Log anything surprising in the team's lessons log.
4. **Model from those numbers,** as rule 2: vendor parameter + allowance parameter. When you report the design, say the fits came from the coupon of that date.
5. **Check the first real part.** If a real part's fit differs from the coupon, the coupon's orientation, wall count or layer height probably differed from the part's. Print a coupon row in the part's real orientation, and update the value.

## Team config

ftc-print reads these from the team config. The ftc-cad session owns the file format; this list is what this skill needs from it.

| Key | Used for |
|---|---|
| `printer.name`, `printer.nozzle_mm`, `printer.slicer` | which coupon results apply; wall thickness in whole line widths |
| `printer.bed_mm` | bed fit in print orientation |
| `materials.default`, `materials.available` | material choice, which coupon results apply |
| `fits_mm.m3_clear`, `m4_clear` | clearance holes, vertical |
| `fits_mm.m4_clear_horiz` | clearance holes printed sideways |
| `fits_mm.rex8_hex_drive_af`, `rex8_round_free`, `rex8_round_free_horiz` | goBILDA 8 mm REX bores |
| `fits_mm.rev5_hex_drive_af`, `rev5_round_free` | REV 5 mm hex bores |
| `fits_mm.bearing14_press`, `bearing9_press` | bearing seats |
| `fits_mm.insert_m3_hole`, `insert_m4_hole` | heat-set insert holes |
| `fits_mm.d6_drive` | 6 mm D-shaft bore (round diameter; flat kept 0.5 mm deep) |
| `fits_mm.groove_extra_r` | printed groove for a printed tooth. **Allowance, not a modelled size** (see below) |
| `fits_mm.source` | coupon, material, printer, nozzle, layer height, date |
| `fits_mm.by_material.<material>` | the same keys for a non-default material |
| `tpu.grade`, `tpu.shore`, `tpu.strip_test_stretch_mm` (proposed) | TPU stiffness for belt tension (see `references/tpu.md`) |

Each `fits_mm` number is the **modelled** size in mm that gave the wanted fit, not the allowance, with one exception: `groove_extra_r` is an allowance (extra radius added to the nominal groove radius), because ftc-cad's `timing_pulley.py` reads it that way. No coupon row measures it yet; it comes from a printed pulley meeting a printed belt.

## Before calling a printed part done

1. The print orientation is chosen for the load path, and the plan says which way the layers run and why.
2. Every fit feature uses a team-config value or is labelled a starting value.
3. Vendor sizes and fit allowances are separate user parameters, and the sketch is driven by them.
4. Walls round holes and inserts meet the minimums in `references/inserts.md` and `references/orientation-and-loads.md`.
5. A flat bed face at Z = 0, no unsupported overhangs or a stated support plan, bottom edges chamfered, horizontal holes teardropped.
6. It fits the bed (`printer.bed_mm`) in print orientation.
7. The report gives material, walls, infill, layer height, orientation and quantity, and which numbers are untested.
